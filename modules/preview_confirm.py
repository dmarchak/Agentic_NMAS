"""The preview-then-confirm contract: one builder, six parts, every time.

Stage 7.1 (NSOT_STAGE7_PLAN.md section 2, pattern 1). Deploy, restore,
onboarding, NetBox import and remove, and bulk intent each had their own
preview, and each dropped something: D4 (the deploy wizard drew the diff
standing in for the program), C27 (the restore preview never drew the lines
to add), the pending banner dropping its list. So there is ONE shape, built
here, and ONE renderer that draws it (v2's `templates/v2/_preview_parts.html`; today's
`static/js/nmas_preview_confirm.js` left with today's index at 7.8, 2026-10-17, P7-27).
Per-screen adapters would be six drifting implementations.

The six parts, in order:
1. **what**: what will happen, each target named;
2. **what_not**: what will NOT happen (residue that stays, targets skipped
   and why, what Remove will not touch);
3. **program**: per target, what is sent, byte for byte;
4. **operands**: per target, the values the confirm is bound to;
5. **gates**: per target, each gate by name with its state;
6. **confirm**: who is confirming, or why they may not.

**The six parts are a FLOOR, not a template** (the operator, 2026-09-27). A
part with nothing to say states that in a sentence, and `build()` refuses a
part that is empty without one: an empty section and a missing section read
the same to a person, and the difference is the whole point.

A gate is one of five states. `at_apply` is its own: a check made at apply
time (the device re-read, the credential compared) has NOT passed at plan
time, and drawing it as passed would be a claim nothing established. So is
`not_reached`: a check that did not run because an earlier step failed is
neither a pass nor "not applicable", and saying either would be a claim.
"""

import json
import logging

from modules import words as W

log = logging.getLogger(__name__)

PARTS =("what", "what_not", "program", "operands", "gates", "confirm")
GATE_STATES = ("pass", "fail", "not_applicable", "at_apply", "not_reached")


class PreviewIncomplete(ValueError):
    """A part is missing, or empty without saying so."""


def gate(name: str, state: str, detail: str = "") -> dict:
    if state not in GATE_STATES:
        raise PreviewIncomplete(f"gate {name!r}: unknown state {state!r}")
    return {"name": name, "state": state, "detail": detail}


def not_read(plan: dict) -> str:
    """An operand the plan did not read, and WHY (the operator, 2026-10-03: a preview drew
    "account ? (privilege ?)" when its preflight stopped before reading, a field that looked
    like a value). The plan's own error or refusals, never a bare "?"."""
    plan = plan or {}
    why = (plan.get("error") or plan.get("reason_not_read")
           or "; ".join(plan.get("refusals") or []) or "the plan stopped before reading it")
    why = str(why)
    return "not read: " + (why if len(why) <= 140 else why[:137] + "…")


def confirm_part(request, action: str = "confirm") -> dict:
    """Who is confirming, from the SAME functions the gate uses, so the
    screen cannot disagree with what apply will do."""
    from modules import identity

    ident = identity.identify(request)
    allowed, reason = identity.may(ident, action)
    # No `actor` field: the apply records the VERIFIED actor from the request,
    # never one the browser echoes back, and the statement names the person.
    # A separate field was carried to every preview and read by nothing.
    # The person by their display name (board E2a, `identity.display_name`): the record the
    # confirm writes keeps the verified identity; the screen names the person.
    shown = identity.display_name(ident.actor)
    if allowed and ident.is_identified:
        return {"may": True, "kind": ident.kind,
                "statement": f"You are confirming as {shown}."}
    return {"may": bool(allowed),
            "kind": ident.kind,
            "statement": ("You may not confirm: " + (reason or "no verified person"))
            if not allowed else f"You are confirming as {shown or 'an unverified caller'}."}


def control_gate(kind: str):
    """A gated control's state, from `may` (Stage 7 acceptance criterion 13): nothing when
    the viewer may perform *kind* (the route's gate kind, `route_gates`), else the attributes
    that draw the control DISABLED WITH ITS REASON (NSOT_AUTHORIZATION.md section 7: never
    hidden, never greyed without why). The same functions the gate calls, once per request
    and kind. Used in the control's own tag with no space before it, since it brings its own:
    ``<button type="submit"{{ gate('confirm') }}>``, so a person's page is byte for byte what
    it was."""
    from html import escape

    class Markup(str):
        """Already-escaped HTML: Jinja's autoescape honours `__html__`."""

        def __html__(self):
            return str(self)

    words = gate_words(kind)
    if not words:
        return Markup("")
    # The reason is DRAWN, on the control itself (`button[data-refused]::after` in
    # nmas-v2.css), never only on hover; no `title`, which a control may already carry.
    return Markup(f' disabled aria-disabled="true" data-refused="{escape(words)}"')


def gate_words(kind: str) -> str:
    """"" when the viewer may perform *kind*, else "Not available to you: <why>": the words
    `control_gate` draws on a button, for a control that cannot draw them on itself (a
    `<select>`, whose `::after` is never drawn; C3557), drawn beside it."""
    try:
        from flask import g, request
        cache = g.setdefault("nmas_gate", {})
        if kind not in cache:
            from modules import identity
            ident = identity.identify(request)
            allowed, reason = identity.may(ident, kind)
            cache[kind] = (allowed, reason or "no verified person")
        allowed, reason = cache[kind]
    except RuntimeError:                          # outside a request: nobody to ask
        allowed, reason = False, "no request, so no verified person"
    return "" if allowed else f"Not available to you: {reason}"


def _why_not(target: dict, what_not: list) -> str:
    """Why a target cannot be selected, in words: its failing gates, else
    what part 2 says about it. A target that cannot be selected and says
    neither is refused, like any other silent part: its box would be greyed
    with no reason (the C70 re-run: the busy gate held the device and the
    deploy wizard's checkbox said nothing)."""
    failing = [f"{g['name']}: {g['detail']}" if g.get("detail") else g["name"]
               for g in target.get("gates") or [] if g.get("state") == "fail"]
    if failing:
        return "; ".join(failing)
    said = [i.get("text", "") for i in what_not
            if i.get("target") == target.get("name") and i.get("text")]
    if said:
        return "; ".join(said)
    raise PreviewIncomplete(f"{target.get('name') or '?'} cannot be selected and "
                            "nothing says why")


def build(*, action: str, summary: str, targets: list, what_not: list,
          nothing_left_out: str, confirm: dict, explain: dict = None,
          titles: dict = None) -> dict:
    """The preview. *targets* is ``[{"name", "state", "selectable",
    "select_data", "program": {"lines", "dangerous", "authorised", "none",
    "notes"}, "operands": [{"name", "value"}], "gates": [gate(...)]}]``;
    *what_not* is ``[{"target", "kind", "text", "lines"}]``. A target that cannot be selected
    may name why itself (``why_not``)."""
    if not summary:
        raise PreviewIncomplete("part 1 (what) has no summary")
    if not targets:
        raise PreviewIncomplete("part 1 (what) names no target")
    if not what_not and not nothing_left_out:
        raise PreviewIncomplete("part 2 (what_not) is empty and does not say so")
    for t in targets:
        name = t.get("name") or "?"
        program = t.get("program") or {}
        if not program.get("lines") and not program.get("none"):
            raise PreviewIncomplete(f"part 3 (program) for {name} is empty and does not say so")
        if program.get("caption") and not program.get("unit"):
            # The count beside a caption says WHAT it counts (the operator,
            # 2026-09-29: "(3 line(s))" over one line sent and two reads, C127's
            # wording defect back in a new preview). Every screen declares it.
            raise PreviewIncomplete(f"part 3 (program) for {name} has a caption and does "
                                    "not say what its count counts (`unit`)")
        if not t.get("operands"):
            raise PreviewIncomplete(f"part 4 (operands) for {name} is empty")
        if not t.get("gates"):
            raise PreviewIncomplete(f"part 5 (gates) for {name} is empty")
    if not (confirm or {}).get("statement"):
        raise PreviewIncomplete("part 6 (confirm) has no statement")
    # A builder that knows the one reason its target cannot be selected says it (`why_not`,
    # B9: a NetBox removal whose cascade was not established); else its failing gates or part 2.
    why_not = {t["name"]: t.get("why_not") or _why_not(t, what_not)
               for t in targets if not t.get("selectable")}
    explain = explain or {}
    unknown = set(explain) - set(PARTS)
    if unknown:
        raise PreviewIncomplete(f"explanations for no such part: {sorted(unknown)}")
    return {"action": action, "parts": list(PARTS),
            # A part's heading where the operation's own words differ (a
            # capture RECORDS; it sends nothing). The parts never change.
            **({"titles": dict(titles)} if titles else {}),
            # {part: [{"concept", "text"}]}: a concept taught at the point of
            # action (section 4), drawn by the renderer in that part.
            "explain": explain,
            "what": {"summary": summary,
                     "targets": [{"name": t["name"], "state": t.get("state", ""),
                                  "selectable": bool(t.get("selectable")),
                                  # Drawn beside the disabled box: a control
                                  # greyed with no reason says "you can't"
                                  # and never says why (the C70 re-run).
                                  "why_not": why_not.get(t["name"], ""),
                                  "select_data": t.get("select_data") or {}}
                                 for t in targets]},
            "what_not": {"items": what_not, "none": "" if what_not else nothing_left_out},
            "targets": [{"name": t["name"], "program": t["program"],
                         "operands": t["operands"], "gates": t["gates"],
                         # A stated reason the person must give for this
                         # target (C310), drawn beside its gates.
                         **({"acknowledge": t["acknowledge"]} if t.get("acknowledge") else {})}
                        for t in targets],
            "confirm": confirm}


#: What the apply compares, stated exactly (register C78). This gate once read
#: "device unchanged since capture: re-read at apply" while the apply re-read
#: only the STORED capture; it then said the device was not compared. Since C78
#: (2026-10-07) both are: the stored capture's hash, and the device's running
#: config, read before anything is sent, against that capture.
CAPTURE_GATE = "device and capture unchanged since this preview"
CAPTURE_GATE_DETAIL = ("the stored capture is re-read at apply, and a change to it "
                       "refuses this device. The device's running config, read before "
                       "anything is sent, is compared with that capture: a device changed "
                       "since its capture is skipped as drifted, with nothing sent. The one "
                       "exception is new hardware: an interface the capture lacks, printing "
                       "only its platform's measured default lines, which this program "
                       "configures, is accepted and named in the receipt")


BUSY_GATE = "no other operation holds this device"

#: C118: what a rollback leaves behind blocks the CHANGE that failed (its
#: lines, while a program would re-send them), never the device.
BLOCKED_CHANGE = "blocked change"
#: The check on every line that must carry a stated reason before it is sent: a dangerous one,
#: a secret re-added, and a line ticked for removal (Mode B). It was "dangerous lines", which
#: read not applicable on a removal with no dangerous line, so Deploy was offered for a
#: program the apply refuses (C1434, the operator's Walk 3, 2026-10-26).
REASON_GATE = "lines needing a reason"


def needs_reason(d: dict) -> list:
    """Every line of plan entry *d* that needs an authorisation with a reason, as the apply's
    `assert_authorised` counts them (`routes.deploy`): its dangerous lines, the secret lines a
    restore re-adds, and the keys of its Mode B removals."""
    return (list(d.get("dangerous") or []) + list(d.get("secret_readded") or [])
            + list((d.get("removals") or {}).get("keys") or []))


def busy_gate(d: dict) -> dict:
    """C99: another operation holding the device is said at the PREVIEW,
    naming it, not first as the apply's refusal. It is checked again at
    apply, where the lock is taken, so a free device reads `at_apply`."""
    busy = d.get("busy") or ""
    return (gate(BUSY_GATE, "fail", busy + " Preview again when it has finished.")
            if busy else
            gate(BUSY_GATE, "at_apply", "nothing holds it now; the apply takes the device "
                                        "and refuses if another operation has it by then"))


def _deploy_gates(d: dict, failed: str) -> list:
    """One gate per reason a deploy can be refused, by name: the same
    conditions `blocking_reasons` states as sentences, plus the two checked
    at apply. A device whose artifact could not be built reached none."""
    from modules.redact import redact_text

    if "template" not in d:
        why = "; ".join(d.get("blocking_reasons") or []) or "not built"
        return [gate("artifact built", "fail", why)] + [
            gate(n, "not_reached", "nothing was built to check")
            for n in ("template approved", "committed intent", "template reproduces the device",
                      "every line modelled or acknowledged", "printable ASCII",
                      REASON_GATE, BLOCKED_CHANGE)]
        # No busy gate: a device that cannot be built reaches no apply, so
        # "the apply takes the device" would be a claim about nothing.
    gaps = d.get("template_gaps") or {}
    gap_words = [f"{n} {w}" for n, w in ((gaps.get("missing"), "line(s) not reproduced"),
                                         (gaps.get("extra"), "line(s) invented"),
                                         (gaps.get("reordered"), "section(s) reordered"))
                 if n]
    fidelity = (f"fidelity {d.get('round_trip_fidelity', 0)}%, modelled "
                f"{d.get('modeled_coverage', 0)}%")
    excluded = d.get("excluded_unrenderable") or []
    if excluded:
        fidelity += f", {W.counted(len(excluded), 'line')} excluded as unrenderable"
    unmodeled = d.get("unmodeled") or []
    unacked = d.get("unacknowledged") or []
    stale = d.get("stale_acknowledgements") or []
    unsendable = d.get("unsendable") or []
    needing = needs_reason(d)
    rolled = d.get("rolled_back")
    built = [
        gate("template approved", "pass" if d.get("template_approved") else "fail",
             f"template {d.get('template')}" + ("" if d.get("template_approved")
                                                 else ": its current version is not approved")),
        gate("committed intent", "fail" if d.get("bootstrap") else "pass",
             "none committed: review and commit extracted host_vars first"
             if d.get("bootstrap") else ""),
        gate("template reproduces the device", "fail" if gap_words else "pass",
             "; ".join(gap_words + [fidelity])),
        gate("every line modelled or acknowledged", "fail" if (unacked or stale) else "pass",
             "; ".join(filter(None, [
                 f"{W.counted(len(unacked), 'unmodelled line')} not acknowledged" if unacked else "",
                 # C1520: each stale line named, masked, and where it is dropped.
                 (f"{W.counted(len(stale), 'stale acknowledgement')}, no longer unmodelled: "
                  + ", ".join(repr(redact_text(l)) for l in stale[:3])
                  + ("…" if len(stale) > 3 else "")
                  + "; Edit on the device's Configuration tab draws each unticked, and writing the "
                  "ticked lines drops it") if stale else "",
                 f"{W.counted(len(unmodeled), 'unmodelled line')}, all acknowledged"
                 if unmodeled and not unacked else ""]))),
        gate("printable ASCII", "fail" if unsendable else "pass",
             "; ".join(unsendable[:2])),
        # None found is a pass, said (C1788): "not applicable" is for a check this platform
        # cannot make, and the program was checked line by line.
        gate(REASON_GATE,
             "pass" if not needing or d.get("authorisation_ok") else "fail",
             "none in this program" if not needing else (
                 d.get("authorisation_error")
                 or f"{len(needing)} given, each with a stated reason")),
        # Named for what it blocks (C118): a CHANGE, never a device. It was
        # "rollback block", and the operator read it as a device block.
        gate(BLOCKED_CHANGE, "fail" if rolled else "pass",
             ("this program re-sends the change that was rolled back at "
              f"{(rolled or {}).get('at', 'an earlier time')}"
              + (f" ({rolled['reason']})" if (rolled or {}).get("reason") else "")
              + ": it is not sent again until that change is gone from intent, or a "
                "retry is authorised. Other changes to this device are not blocked.")
             if rolled else "nothing this program sends is a change that was rolled back"),
    ]
    if failed:
        built.insert(0, gate("program built", "fail", failed))
    return built + [
        busy_gate(d),
        gate(CAPTURE_GATE, "at_apply", CAPTURE_GATE_DETAIL),
        gate("credential unchanged", "at_apply",
             "compared with the capture at apply, before anything connects")]


def _drift_words(drift: dict, replace) -> str:
    """The "intent vs capture" operand in words (C1787): a single-value setting the device
    holds with another value (a description) is one line replaced, never "1 to add, 1 absent
    from intent" beside a Left on the device that says Nothing. The pairs are the plan's own
    (`deploy.classify_diff`'s replace list), bounded by the drift's counts so neither goes below 0."""
    if not drift.get("differs"):
        return "no difference"
    adds, removes = drift.get("adds", 0), drift.get("removes", 0)
    swapped = min(len(replace or []), adds, removes)
    return ", ".join([f"{adds - swapped} to add",
                      *([f"{swapped} replaced"] if swapped else []),
                      f"{removes - swapped} absent from intent (left on the device)",
                      f"{drift.get('reordered', 0)} reordered"])


def _removal_words(rm: dict) -> str:
    """Mode B's selection for one device, in words: what will be removed (the
    program's last lines), what was refused and why, and how many sit in a
    secret position (each still needs its stated reason)."""
    removed, refused = rm.get("removed") or [], rm.get("refused") or []
    if not removed and not refused:
        return "none"
    parts = [f"{len(removed)} removed by the last {W.counted(len(rm.get('removal_commands') or []), 'line')} "
             "of the program: " + "; ".join(
                 " > ".join(list(u.get("chain") or []) + [u["line"].strip()]) for u in removed)]
    if rm.get("secret_position"):
        parts.append(f"{len(rm['secret_position'])} in a secret position")
    if refused:
        parts.append(f"{len(refused)} refused: " + "; ".join(
            f"{r['line'].strip()} ({r['reason']})" for r in refused))
    return ", ".join(parts)


#: What each profile section is, in words, for the scoped plan's groups.
PROFILE_SECTION_WORDS = {"snmp": "SNMP", "syslog": "syslog and the heartbeat", "ntp": "NTP",
                         "management": "management sources (TFTP and the SSH client)",
                         "lldp": "LLDP", "cdp": "CDP", "telemetry": "model-driven telemetry",
                         "ip_sla": "IP SLA"}


def _profile_scope_parts(name: str, sc: dict, scope: str = "profile") -> tuple:
    """The scoped plan's notes (drawn inside the program) and its what-not
    items: each section's lines to send with the connector it comes from,
    the lines already in place, the lines held back, the superseded lines."""
    def _text(rows):
        return [" > ".join(list(r.get("chain") or []) + [r["line"].strip()]) for r in rows]

    send = {(tuple(r["chain"]), r["line"]) for r in sc.get("to_send") or []}
    notes = []
    for section, rows in (sc.get("by_section") or {}).items():
        mine = [r for r in rows if (tuple(r["chain"]), r["line"]) in send]
        if not mine:
            continue
        src = (sc.get("sources") or {}).get(section) or ""
        if scope == "ip_sla" or section == "ip_sla":
            title = f"The IP SLA probes committed to its intent: will be sent ({W.counted(len(mine), 'line')})"
        else:
            title = (f"From the profile's {PROFILE_SECTION_WORDS.get(section, section)} section"
                     + (f" (derived from {src})" if src else "")
                     + f": will be sent ({W.counted(len(mine), 'line')})")
        notes.append({"title": title, "lines": _text(mine)})
    in_sections = {(tuple(x["chain"]), x["line"])
                   for rows in (sc.get("by_section") or {}).values() for x in rows}
    placed = [r for r in sc.get("to_send") or []
              if (tuple(r["chain"]), r["line"]) not in in_sections]
    if placed:
        # A line the whole profile adds that no section ALONE adds (two
        # sections combining): still the profile's, and still sent.
        notes.append({"title": f"From the profile, across sections: will be sent ({len(placed)})",
                      "lines": _text(placed)})
    if sc.get("in_place"):
        notes.append({"title": (f"Already in place: {len(sc['in_place'])} of the profile's line(s) "
                                "are on the device's stored capture, so none is sent"),
                      "lines": _text(sc["in_place"])})
    extra = []
    if sc.get("held_back"):
        extra.append({"target": name, "kind": "held_back",
                      "text": ("Held back: this device's OWN intent would add these lines, and "
                               + ("sending its IP SLA probes" if scope == "ip_sla"
                                  else "deploying its missing templates" if scope == "templates"
                                  else "applying the profile")
                               + " does not send them. Deploy them from a plan of its intent."),
                      "lines": _text(sc["held_back"])})
    if sc.get("superseded"):
        extra.append({"target": name, "kind": "superseded",
                      "text": ("Superseded by the profile: the device holds another line of the "
                               "same kind as one the profile supplies. It stays unless you tick "
                               "it for removal with a stated reason; a kind not measured "
                               "on this platform cannot be ticked, and says why."),
                      "lines": [t + (f"   (cannot be removed: {r['why_not']})" if r.get("why_not")
                                     else "") for t, r in zip(_text(sc["superseded"]),
                                                              sc["superseded"])]})
    return notes, extra


#: What a deploy's or restore's confirm says of the save to startup (C2701): the pipeline's
#: `_stage_save_startup` saves a device only once its verify passed.
SAVE_WAITS_ON_VERIFY = ("The save to startup waits on verify: a device is saved only once its "
                        "verify passes; a failed verify rolls back what landed, and a verify "
                        "that does not pass without failing holds the save until you decide "
                        "(Persist… on its device page saves it).")


def verify_note(commands: list, scope: str = ""):
    """The program part's note saying which verify runs after this program
    and why (the operator, 2026-10-01): the pipeline's own classifier, so
    what the preview says is what runs. None when nothing is sent. Coverage's
    combined deploy (scope `templates`) also reads every sent line back
    (`PipelineContext.read_back_all`), and says so."""
    from modules.nsot import verify_scope

    if not commands:
        return None
    v = verify_scope.classify(commands)
    title = f"Verify after the push: {v['scope'].upper()}, because {v['why']}"
    if scope == "templates":
        title += ("; and every line sent is read back, a line that did not land rolling this "
                  "device's program back as one")
    return {"title": title, "lines": v["forwarding"] or v["sections"]}


def expected_part(effects) -> dict:
    """The plan's Expected effects for one device (C506; board approved 2026-10-06), from
    `expected_effects.for_device`: ``{"derived": [sentence], "unexpected": sentence,
    "unread": why or ""}``; ``derived`` empty when the program implies none."""
    fx = effects or {}
    derived = [f"{n} goes down: the program shuts it." for n in fx.get("down") or []]
    # R5 (2026-10-30): a shut interface can be Mercury's only path to a device; Reload says
    # so for a whole device (`blast_radius`), and the plan says it for the interfaces shut.
    lost = fx.get("reach_lost") or {}
    if lost.get("state") == "known" and lost.get("cut"):
        derived.append(
            f"Mercury loses its path to {', '.join(lost['cut'])}: no other path joins "
            f"{'it' if len(lost['cut']) == 1 else 'them'} to this host once "
            f"{', '.join(fx.get('down') or [])} is down ({lost.get('why', '')}). Verify and "
            "any rollback cannot reach what is cut: name the repair route, a path that does "
            "not cross it, in the reason.")
    elif lost.get("state") == "unknown":
        derived.append("Whether Mercury loses its path to any device once "
                       f"{', '.join(fx.get('down') or [])} is down is not known: "
                       f"{lost.get('why', '')}.")
    for d in fx.get("adjacencies_drop") or []:
        who = d.get("peer") or d.get("address") or d.get("rid") or "a peer"
        proto = {"ripng": "RIPng"}.get(d.get("proto", ""), d.get("proto", "").upper())
        derived.append(f"{proto} to {who} drops: {d.get('why', '')}.")
    derived += [f"{n} comes up: the program brings it up (no shutdown)." for n in fx.get("up")
                or []]
    derived += [f"An OSPF adjacency may form on {m.get('via')}: OSPF is enabled on it. Not "
                "required." for m in fx.get("may_form") or []]
    # C2800: the planned window the apply declares before its push (`pipeline.link_window`),
    # its far ends from committed intent, as the apply derives them again.
    w = fx.get("window") or {}
    window = ""
    if w.get("error"):
        window = (f"The planned window's far ends cannot be told: committed intent could not be "
                  f"read ({w['error']}), so the apply refuses before it sends anything.")
    elif w.get("interfaces"):
        ends = ", ".join(f"{f[0]} {f[1]}" for f in w.get("far_ends") or [])
        cut = list(w.get("unreachable") or [])
        if ends or cut:
            window = (f"A planned window is declared before the push for "
                      f"{', '.join(w['interfaces'])}"
                      + (f", covering the far end of each in committed intent: {ends}" if ends
                         else "; committed intent names no far end of them")
                      # C2274: the devices it cuts off are expected unreachable while it runs.
                      + (f"; {', '.join(cut)} {'is' if len(cut) == 1 else 'are'} expected "
                         "unreachable until the run ends, and raised if still cut off after "
                         "it" if cut else "") + ".")
        else:
            window = (f"No planned window is declared for {', '.join(w['interfaces'])}: "
                      "committed intent names no far end of them.")
    return {"derived": derived, "window": window,
            # C506 phase 4: what verify will check, each naming its object (`verify_checks`).
            "checks": list(fx.get("checks") or []),
            "unexpected": ("Anything else is unexpected and still fails verify: an interface "
                           "the program does not touch going down is read again after a short "
                           "settle and, if it stands, fails at once, without waiting for BGP's "
                           "hold time."),
            "unread": fx.get("unread") or ""}


def deploy_preview(devices: list, request, scope: str = "") -> dict:
    """The deploy plan's per-device entries, as the six parts. With *scope*
    ``profile`` (P.9 step b) it is "Apply monitoring profile": the profile's
    lines grouped by section, what is already in place, what the device's own
    intent would add and this action holds back, and what the profile
    supersedes on the device."""
    targets, what_not = [], []
    for d in devices:
        name = d.get("device", "?")
        blocked = not d.get("deployable")
        unauthorised = bool(needs_reason(d)) and d.get("authorisation_ok") is False
        failed = d.get("refused") or d.get("error") or ""
        state = ("blocked" if blocked else "refused" if failed
                 else "not_authorised" if unauthorised else "deployable")
        commands = d.get("commands") or []
        if blocked:
            none = "Nothing is sent to this device: it is blocked (see its gates)."
        elif failed:
            none = f"Nothing is sent to this device: {failed}"
        else:
            none = ("Nothing will be sent: the device already has every IP SLA probe its intent "
                    "defines." if scope == "ip_sla" else
                    "Nothing will be sent: the device already has every line the profile "
                    "supplies and every IP SLA probe its intent defines." if scope == "templates"
                    else
                    "Nothing will be sent: the device already has every line the profile "
                    "supplies." if d.get("profile_scope") else
                    "Nothing will be sent: the device already has every line.")
            if d.get("unrendered"):
                # Never "every line" while a profile section is dropped by the template (C565).
                none = ("Nothing will be sent: the device already has every line its template "
                        "renders. Not every profile section is rendered: see below.")
        for u in d.get("unrendered") or []:
            what_not.append({"target": name, "kind": "unrendered", "text": u["text"],
                             "lines": []})
        # A running IP SLA operation re-created (deleted, defined from intent,
        # rescheduled), with the definition it replaces: before any other note.
        notes = list(d.get("recreates") or [])
        a = d.get("attribution")
        sc = d.get("profile_scope")
        if sc:
            # Added AFTER the re-creates (C297: an assignment here dropped them,
            # so a scoped plan re-creating an operation never drew what it
            # replaces).
            scoped_notes, extra = _profile_scope_parts(name, sc, scope)
            notes.extend(scoped_notes)
            what_not.extend(extra)
        if a and (d.get("to_add") or []):
            notes.append({"title": "Where the added lines come from"
                                   + ("" if a.get("attributable", True)
                                      else " (could not be attributed)"),
                          "intent_commit": a.get("intent_commit", ""),
                          "intent_subject": a.get("intent_subject", ""),
                          "note": a.get("note", ""),
                          "from_profile": a.get("from_profile") or [],
                          "from_layers": a.get("from_layers") or [],
                          "from_this_edit": a.get("from_this_edit") or [],
                          "pre_existing": a.get("pre_existing") or [],
                          "departures": a.get("departures") or []})
        removing = {u["line"].strip() for u in ((d.get("removals") or {}).get("removed") or [])}
        chosen = set((d.get("removals") or {}).get("ids") or [])
        removable = [{"id": c["id"], "text": " > ".join(list(c["chain"]) + [c["line"].strip()]),
                      "selected": c["id"] in chosen, "why_not": c.get("why_not", ""),
                      "children": len(c.get("children") or []) if c.get("kind") == "stanza" else 0}
                     for c in (d.get("removable") or [])]
        if d.get("removal_warnings") or removable:
            left = [l for l in (d.get("residue_in_context") or d.get("removal_warnings") or [])
                    if l.strip() not in removing]
            item = {"target": name, "kind": "residue",
                    "text": ("On the device but not in intent. Tick a line to remove it"
                             ": it joins the program and needs your stated reason "
                             "there. An unticked line will NOT be removed."
                             if removable else
                             "On the device but not in intent: will NOT be removed. Remove "
                             "them by hand, or adopt them into the template."),
                    "lines": left}
            if removable:
                item["removable"] = removable
            if removable or [l for l in (d.get("removal_warnings") or [])
                             if l.strip() not in removing]:
                what_not.append(item)
        if d.get("shares_key"):
            # C201, option (b): a line a shared setting key hides from the
            # residue is NAMED with the line it collides with, and not offered.
            what_not.append({
                "target": name, "kind": "shares_key",
                "text": ("On the device and not in intent, but sharing a setting key with a "
                         "line intent keeps, which the device already holds: the tool cannot "
                         "tell the two apart, so this line will NOT be removed and is "
                         "not offered for removal. Mercury has no operation that removes "
                         "it yet."),
                "lines": [" > ".join(list(s.get("chain") or []) + [s["line"].strip()])
                          + f"   (shares a setting key with `{s['with'].strip()}`)"
                          for s in d["shares_key"]]})
        if blocked:
            reasons = "; ".join(d.get("blocking_reasons") or []) or "not deployable"
            what_not.append({"target": name, "kind": "blocked",
                             "text": f"Not sent: {reasons}", "lines": []})
        if failed:
            what_not.append({"target": name, "kind": "refused",
                             "text": f"Not sent: {failed}", "lines": []})
        drift = d.get("intent_drift") or {}
        operands = [
            {"name": "capture hash", "value": d.get("capture_hash") or "none"},
            {"name": "command hash",
             "value": d.get("command_hash") or d.get("command_hash_why") or "none"},
            {"name": "intent commit",
             "value": ((a or {}).get("intent_commit") or d.get("intent_commit") or "none")[:12]},
            *([{"name": "profile commit", "value": (d.get("profile_commit") or "none")[:12]}]
              if d.get("profile_scope") else []),
            {"name": "authorised lines", "value": str(len(d.get("authorised") or []))},
            {"name": "template", "value": d.get("template") or "none"},
            {"name": "platform", "value": d.get("platform") or "unknown"},
            {"name": "intent vs capture", "value": _drift_words(drift, d.get("replace"))},
            {"name": "lines already on the device", "value": str(d.get("unchanged_count", 0))},
            {"name": "removals selected", "value": _removal_words(d.get("removals") or {})},
            {"name": "secrets masked in this preview",
             "value": ", ".join(d.get("masked_refs") or []) or "none"},
        ]
        targets.append({
            "name": name, "state": state,
            "selectable": not (blocked or unauthorised or failed or d.get("busy")),
            "select_data": {"hash": d.get("capture_hash") or "",
                            "command-hash": d.get("command_hash") or ""},
            "program": {"lines": commands, "dangerous": d.get("dangerous") or [],
                        # A restore's secret-position lines it would ADD
                        # (C79), authorised by the same box as a dangerous one.
                        "secret": d.get("secret_readded") or [],
                        # Mode B: each selected removal, keyed as authorised.
                        "removal": list((d.get("removals") or {}).get("keys") or []),
                        "authorised": d.get("authorised") or [],
                        # How often each was authorised here before (C140).
                        "prior": d.get("prior_authorised") or {"state": "ok", "lines": {}},
                        "authorisation_error": d.get("authorisation_error") or "",
                        "none": "" if commands else none, "notes": notes,
                        # Which verify runs after the push, and why.
                        "verify": verify_note(commands, scope),
                        # What the program is meant to do, derived (C506 phase 2): verify
                        # expects each, and none of them rolls back by happening.
                        "expected": expected_part(d.get("expected_effects"))},
            "operands": operands, "gates": _deploy_gates(d, failed)})
    n = len(targets)
    ready = sum(1 for t in targets if t["selectable"])
    # Mode B: "merge-only, never removed" is false the moment a removal is
    # selected, so both sentences say what this program does.
    removing_any = any(((d.get("removals") or {}).get("removed")) for d in devices)
    # Re-creating a running IP SLA operation deletes it first, so "merge-only"
    # alone would be false the moment one is planned.
    n_rc = sum(len(d.get("recreates") or []) for d in devices)
    recreating = (f", re-creating {W.counted(n_rc, 'running IP SLA operation')} intent changes"
                  if n_rc else "")
    return build(
        action="deploy",
        summary=((f"Add the IP SLA probes committed to these devices' intent: only IP SLA lines are "
                  f"sent, merge-only. {ready} of {n} can receive them now, and for each, exactly the "
                  "program shown is sent, in order.") if scope == "ip_sla" else
                 (f"Deploy the missing monitoring templates: each device gets ONE program, every "
                  f"template it is missing, sent, verified and rolled back as one; nothing else "
                  f"in its intent is sent. {ready} of {n} can receive theirs now, one at a time "
                  "in the order shown.") if scope == "templates" else
                 (f"Apply the network's monitoring profile to the devices you tick: only the "
                  f"profile's lines are sent, "
                  + ("plus the removals you selected" if removing_any else "merge-only")
                  + recreating
                  + f". {ready} of {n} can receive it now, and for each, exactly the program "
                  "shown is sent, in order.") if scope else
                 (f"Deploy to the devices you tick, "
                  + ("merge-only plus the removals you selected" if removing_any
                     else "merge-only")
                  + recreating
                  + f": {ready} of {n} can be "
                  "deployed now, and for each, exactly the program shown is sent, in order.")),
        targets=targets, what_not=what_not,
        nothing_left_out=("Nothing: every planned device can be sent, and no line on "
                          "any device lies outside intent."),
        confirm=dict(confirm_part(request), effect=SAVE_WAITS_ON_VERIFY),
        explain={
            "what_not": [{"concept": "merge-only",
                          "text": ("Lines are added or replaced. A line on the device that "
                                   "intent does not mention is removed ONLY where you "
                                   "selected it, each with your stated reason; every other "
                                   "one is listed here as not removed."
                                   if removing_any else
                                   "Merge-only: lines are added or replaced. A line on the "
                                   "device that intent does not mention is never removed; "
                                   "it is listed here as not removed.")}],
            "confirm": [{"concept": "confirm-by-hash",
                         "text": "You are confirming this exact program. If the device's "
                                 "stored capture or its intent moves before you apply, the "
                                 "apply is refused for that device and nothing is sent to "
                                 "it."}]})


#: What a restore's intent half will do, in words (`_intent_preview`'s actions).
_INTENT_WORDS = {
    "restore": "set back to this ref's version by a forward commit",
    "un_onboard": "REMOVED by a forward commit (un-onboarding)",
    "unchanged": "already matches this ref; nothing is committed for it",
    "none": "none at this ref",
}


def _restore_gates(d: dict, failed: str) -> list:
    """The restore's OWN gates, from `RestoreTarget.checks` (the list its
    refusal is computed from), plus what the preview and the apply add.
    Never the deploy's template gates: a restore has no template."""
    out = [gate(c.get("name", "?"), c.get("state", "not_reached"), c.get("detail", ""))
           for c in d.get("checks") or []]
    if not out:
        out = [gate("restore target built", "fail",
                    "; ".join(d.get("blocking_reasons") or []) or "not built")]
    action = (d.get("intent") or {}).get("action", "none")
    # build_targets() refuses a ref whose intent does not round-trip through
    # today's template or names a secret the store lacks, so a target here
    # passed it. An un-onboarding carries no intent, so it was not checked.
    out.append(gate("this ref's intent usable today",
                    "pass" if action in ("restore", "unchanged") else "not_applicable",
                    "round-trips through today's template; every secret it names is "
                    "held" if action in ("restore", "unchanged")
                    else "no intent at this ref to check"))
    flagged = list(d.get("dangerous") or []) + list(d.get("secret_readded") or [])
    out.append(gate("lines needing an authorisation (dangerous, or a secret re-added)",
                    "not_applicable" if not flagged
                    else "pass" if d.get("authorisation_ok") else "fail",
                    "" if not flagged else (d.get("authorisation_error")
                                            or f"{len(flagged)} authorised, each with a "
                                               "stated reason")))
    if failed and d.get("deployable"):
        out.insert(0, gate("program built", "fail", failed))
    return out + [busy_gate(d), gate(CAPTURE_GATE, "at_apply", CAPTURE_GATE_DETAIL)]


def restore_preview(devices: list, skipped: list, *, ref: str, summary: str,
                    scope: str, request) -> dict:
    """The restore preview's per-device entries, as the six parts (7.1).

    Its own adapter over the same builder, for the reason `RestoreTarget`
    has its own short list of blocking reasons: a restore re-applies stored
    configuration, so the deploy's template gates do not apply, and drawing
    them would be a claim about a template nobody used.
    """
    targets, what_not = [], []
    for d in devices:
        name = d.get("device", "?")
        blocked = not d.get("deployable")
        unauthorised = bool(needs_reason(d)) and d.get("authorisation_ok") is False
        failed = "" if blocked else (d.get("error") or "")
        state = ("blocked" if blocked else "refused" if failed
                 else "not_authorised" if unauthorised else "deployable")
        commands = d.get("commands") or []
        if blocked:
            none = "Nothing is sent to this device: it is blocked (see its gates)."
        elif failed:
            none = f"Nothing is sent to this device: {failed}"
        else:
            none = ("Nothing will be sent: the device already matches this ref. It "
                    "is still read back at apply, so the fleet snapshot can count it as "
                    "measured.")
        # A running IP SLA operation the ref defines differently: re-created.
        notes = list(d.get("recreates") or [])
        replace = d.get("replace") or []
        if replace and commands:
            notes.append({"title": "What these lines replace on the device",
                          "lines": [f"{str(r.get('old', '')).strip()}  ->  "
                                    f"{str(r.get('new', '')).strip()}" for r in replace]})
        if d.get("residue"):
            what_not.append({"target": name, "kind": "residue",
                             "text": "On the device but not in this ref: will NOT be "
                                     "removed (a re-apply adds and replaces; it never "
                                     "removes). Removal has ONE home, the Deploy plan "
                                     f"(Remove lines): {name}'s Deploy plan offers each line "
                                     "the device holds and its committed intent lacks, "
                                     "for removal with a stated reason. After this "
                                     "re-apply, that intent is the ref's wherever the "
                                     "ref carries one.",
                             "lines": list(d.get("residue_in_context") or d["residue"])})
        excluded = d.get("excluded_unrenderable") or []
        if excluded:
            what_not.append({"target": name, "kind": "excluded",
                             "text": "Blocks in the stored config that a re-apply cannot "
                                     "send at all (certificates, licence UDI, banners). "
                                     "If one of these drifted, this does not restore it.",
                             "lines": [str(x) for x in excluded]})
        if blocked:
            reasons = "; ".join(d.get("blocking_reasons") or []) or "not deployable"
            what_not.append({"target": name, "kind": "blocked",
                             "text": f"Not sent: {reasons}", "lines": []})
        if failed:
            what_not.append({"target": name, "kind": "refused",
                             "text": f"Not sent: {failed}", "lines": []})
        intent = d.get("intent") or {}
        operands = [
            {"name": "ref", "value": ref},
            {"name": "capture hash", "value": d.get("capture_hash") or "none"},
            {"name": "command hash", "value": d.get("command_hash") or "none"},
            {"name": "authorised lines", "value": str(len(d.get("authorised") or []))},
            {"name": "platform", "value": d.get("platform") or "unknown"},
            {"name": "committed intent",
             "value": _INTENT_WORDS.get(intent.get("action", "none"),
                                        intent.get("detail") or "unknown")},
            {"name": "lines already on the device", "value": str(d.get("unchanged_count", 0))},
        ]
        targets.append({
            "name": name, "state": state,
            "selectable": not (blocked or unauthorised or failed or d.get("busy")),
            "select_data": {"hash": d.get("capture_hash") or "",
                            "command-hash": d.get("command_hash") or ""},
            "program": {"lines": commands, "dangerous": d.get("dangerous") or [],
                        # A restore's secret-position lines it would ADD
                        # (C79), authorised by the same box as a dangerous one.
                        "secret": d.get("secret_readded") or [],
                        "authorised": d.get("authorised") or [],
                        # How often each was authorised here before (C140).
                        "prior": d.get("prior_authorised") or {"state": "ok", "lines": {}},
                        "authorisation_error": d.get("authorisation_error") or "",
                        "none": "" if commands else none, "notes": notes,
                        "verify": verify_note(commands)},
            "operands": operands, "gates": _restore_gates(d, failed)})
    for s in skipped or []:
        what_not.append({"target": s.get("hostname") or "(the ref)", "kind": "skipped",
                         "text": "Not touched: " + s.get("reason", "skipped")
                                 + (f". {s['detail']}" if s.get("detail") else ""),
                         "lines": []})
    if scope:
        what_not.append({"target": "this restore", "kind": "scope", "text": scope,
                         "lines": []})
    if not targets:
        # Every device skipped: the parts still say so, rather than a builder
        # refusal reading as a crash.
        targets.append({"name": "(no device)", "state": "blocked", "selectable": False,
                        "program": {"lines": [], "none": "Nothing is sent: no device "
                                                         "in this restore can be "
                                                         "re-applied."},
                        "operands": [{"name": "ref", "value": ref}],
                        "gates": [gate("a device to restore", "fail",
                                       "every device was skipped; see what will not "
                                       "happen")]})
    return build(
        action="restore",
        summary=summary or f"Re-apply {ref}.",
        targets=targets, what_not=what_not,
        nothing_left_out="Nothing: every device can be re-applied, and nothing on "
                         "any device lies outside this ref.",
        confirm=dict(confirm_part(request), effect=SAVE_WAITS_ON_VERIFY),
        explain={
            "what_not": [{"concept": "merge-only",
                          "text": "A re-apply adds and replaces. A line on the device "
                                  "that the ref does not mention is never removed; it is "
                                  "listed here as not removed."}],
            "confirm": [{"concept": "confirm-by-hash",
                         "text": "You are confirming this exact program for every "
                                 "device marked deployable. If a device's stored capture "
                                 "moves before you apply, it is skipped and nothing is "
                                 "sent to it."}]})


# ---------------------------------------------------------------------------
# The RESULT half (7.1 step 2): what happened, drawn the way what-will-happen
# already is.
# ---------------------------------------------------------------------------

#: The parts of a result, mirroring the preview's.
RESULT_PARTS = ("happened", "did_not", "sent", "checks", "record", "not_watched")

#: The level is COMPUTED here and only drawn by the renderer, because colour is
#: part of the result (the operator, 2026-09-27): a green result on a partial
#: success is a false statement in a different medium. ``success`` needs every
#: target done, every sent program matching its confirmed hash, every check
#: that ran passing, and the record written.
RESULT_LEVELS = ("success", "partial", "failed", "nothing")

OUTCOME_WORDS = {
    "deployed": "done",
    "captured": "recorded as its saved config",
    "unchanged": "unchanged: measured, nothing to record",
    "moved": "refused: it changed since the preview, nothing was recorded",
    "unread": "could not be read, nothing was recorded",
    "refused": "refused: nothing was sent",
    "not_recorded": "read, and not recorded: the save refused its capture",
    "busy": "refused: another operation holds this device, nothing was recorded",
    "skipped_drifted": "skipped: its capture moved since the preview, nothing was sent",
    "failed": "failed",
    "unattempted": "not attempted",
    "skipped_not_selected": "not selected",
}


class ResultIncomplete(ValueError):
    """A result part is missing, or empty without saying so."""


#: The operations a result's next step may OPEN, by key. A key, never a
#: function name from the server: the client maps each to its one opener
#: (`data-nmas-open`), so a result can offer the next operation without the
#: server naming code to run.
NEXT_OPENS = ("breakglass_export", "profile_apply",
              # C541: a rotation left with its persistence not attempted opens the device's
              # Persist card (v2 draws it; today's v1 page draws the words only, the v1 rule).
              "persist")


def build_result(*, action: str, level: str, summary: str, targets: list,
                 did_not: list, nothing_left_out: str, record: dict,
                 not_watched: str, titles: dict = None, next_step: dict = None) -> dict:
    """The result. Floors, as the preview's: a part with nothing to say states
    it, because an empty section and a missing one read the same.

    *next_step* is ``{"text", "open", "args"}``: what to do next, drawn apart,
    never under "What did not happen" (C219: a next step is not a thing that
    failed to occur). ``open`` names an operation in `NEXT_OPENS`."""
    if next_step is not None:
        if not next_step.get("text"):
            raise ResultIncomplete("the next step has no text")
        if next_step.get("open") and next_step["open"] not in NEXT_OPENS:
            raise ResultIncomplete(f"the next step opens an unknown operation "
                                   f"{next_step['open']!r}")
    if level not in RESULT_LEVELS:
        raise ResultIncomplete(f"unknown level {level!r}")
    if not summary:
        raise ResultIncomplete("part 1 (happened) has no summary")
    if not did_not and not nothing_left_out:
        raise ResultIncomplete("part 2 (did_not) is empty and does not say so")
    for t in targets:
        sent = t.get("sent") or {}
        if not sent.get("lines") and not sent.get("none"):
            raise ResultIncomplete(f"part 3 (sent) for {t.get('name')} is empty and does not say so")
        checks = t.get("checks") or {}
        if not checks.get("ran") and not checks.get("why"):
            raise ResultIncomplete(f"part 4 (checks) for {t.get('name')} neither ran nor says why")
    if not (record or {}).get("statement"):
        raise ResultIncomplete("part 5 (record) has no statement")
    if not not_watched:
        raise ResultIncomplete("part 6 (not_watched) is empty")
    # AN OPERATION WHOSE OWN RECORD WAS NOT WRITTEN IS NEVER DRAWN AS DONE (C1221, C1222): its
    # record (``written`` False, set by an operation that writes one) is all that would hold it
    # later, so a result that would be success or nothing is partial, and the result component
    # draws the record's statement saying why.
    if (record or {}).get("written") is False and level in ("success", "nothing"):
        level = "partial"
    return {"action": action, "parts": list(RESULT_PARTS), "level": level,
            **({"titles": dict(titles)} if titles else {}),
            "happened": {"summary": summary,
                         "targets": [{"name": t["name"], "outcome": t.get("outcome", ""),
                                      "words": t.get("words", "")} for t in targets]},
            "did_not": {"items": did_not, "none": "" if did_not else nothing_left_out},
            # A rollback only where the operation has one: an import does not.
            "targets": [{"name": t["name"], "sent": t["sent"], "checks": t["checks"],
                         **({"rollback": t["rollback"]} if "rollback" in t else {}),
                         # The save to startup, where the operation saves (C511).
                         **({"saved": t["saved"]} if "saved" in t else {}),
                         # What verify read, in words (C1270), where the operation verifies.
                         **({"verify_words": t["verify_words"]} if "verify_words" in t else {}),
                         # What the capture guard accepted as new hardware (C1385).
                         **({"new_hardware_words": t["new_hardware_words"]}
                            if t.get("new_hardware_words") else {}),
                         # A verify that did not pass with no rollback run, in words (C1283).
                         **({"not_rolled_back": t["not_rolled_back"]}
                            if t.get("not_rolled_back") else {}),
                         # The paired deploy's link and why this end rolled back (C1909).
                         **({"pair": t["pair"]} if "pair" in t else {}),
                         "stage": t.get("stage", ""),
                         "reason": t.get("reason", ""), "outcome": t.get("outcome", "")}
                        for t in targets],
            "record": record, "not_watched": not_watched,
            **({"next": {"text": next_step["text"], "open": next_step.get("open", ""),
                         "args": dict(next_step.get("args") or {})}} if next_step else {})}


def result_level(rows: list, receipt_ok: bool, breaker_tripped: bool = False) -> str:
    """``success`` only when nothing is left to qualify it. A row whose batch
    has not committed it yet (`receipts.is_pending`) is never done: partial."""
    from modules.nsot.receipts import is_pending

    if not rows:
        return "nothing"
    if any(is_pending(r) for r in rows):
        return "partial"
    done = [r for r in rows if r.get("outcome") == "deployed"]
    if not done:
        return "failed"
    clean = (len(done) == len(rows) and receipt_ok and not breaker_tripped
             and all(r.get("matches_confirmed") is True for r in done if r.get("sent"))
             # A sent row whose verify did not run is not clean either (C994): green "Done"
             # over "Nothing was verified" would be a wrong thing that looks right.
             and all((r.get("checks") or {}).get("ok") is True
                     for r in done if (r.get("checks") or {}).get("ran") or r.get("sent"))
             # Verified and running, not in startup: a reload loses it, so never green (C511);
             # held for a person because verify did not pass (C2701), never green either.
             and not any((r.get("saved_startup") or {}).get("state") in ("not_saved", "held")
                         for r in done))
    return "success" if clean else "partial"


#: What a result says of the save to startup after verify (C511), by the receipt's state.
SAVED_STARTUP_WORDS = {
    "saved": "Saved to startup after verify",
    # C2701: verify did not pass, so the save waits for a person; the detail is verify's words.
    "held": "Held, NOT saved to startup: verify did not pass",
    "not_saved": "Verified and running, NOT saved to startup (a reload loses the change)",
    "not_run": "Not saved to startup",
}

#: The person's decision a held save waits on (C2701), with the controls that exist for it.
#: Persist… saves it; the way back is two steps that each have their own preview (C2739):
#: Revert intent… takes the change out of committed intent, then Restore intent… makes the
#: device exactly that. The words say what a reload would do meanwhile.
HELD_DECISION = ("Persist… on its device page saves it. To roll it back instead, Revert "
                 "intent… there takes the change out of its intent, then Restore intent… "
                 "makes the device match. Until one is done, startup holds the device as it "
                 "was before the change (a reload returns it there)")


def saved_startup_words(saved) -> dict:
    """``{"state", "words"}`` for a receipt row's ``saved_startup``; a row recorded before the
    save was (C511) says so rather than reading as either. A held save (C2701) says verify's
    own words and the decision it waits on: "Held, NOT saved to startup: verify did not pass
    (…); Persist… … saves it, or roll back …"."""
    if not saved:
        return {"state": "unrecorded",
                "words": "Whether it was saved to startup is not in this receipt (recorded "
                         "before the save was)"}
    words = SAVED_STARTUP_WORDS.get(saved.get("state"), saved.get("state") or "")
    detail = saved.get("detail") or ""
    if saved.get("state") == "held":
        return {"state": "held", "words": f"{words} ({detail or 'verify recorded no cause'}); "
                                          + HELD_DECISION}
    return {"state": saved.get("state", ""), "words": words + (f": {detail}" if detail else "")}


def saved_after(row: dict) -> dict:
    """A receipt row's save, in words. "Saved to startup after verify" reads as a verify that
    passed; a verify that did not pass without failing (a read-back miss, a protocol unmet, a
    read not trusted) rolled nothing back and, before C2701, still saved (C1541), so a receipt
    recorded then says that instead. Since C2701 such a save is held (`held`), said by
    `saved_startup_words`; the older receipts keep their words (expand, then contract)."""
    saved = saved_startup_words(row.get("saved_startup"))
    checks = row.get("checks") or {}
    if saved["state"] == "saved" and checks.get("ran") and checks.get("ok") is not True:
        detail = (row.get("saved_startup") or {}).get("detail") or ""
        saved = dict(saved, words="Saved to startup, although verify did not pass: nothing "
                                  "it found rolls the change back" + (f": {detail}" if detail
                                                                       else ""))
    return saved


def verify_words(checks: dict) -> list:
    """What verify read, in words, from a receipt's checks (C1270): its scope (quick or full,
    and why), how many new lines it looked for and read back, each line not read back, and each
    it did not look for and why. Today's renderer drew these; v2's deploy cards draw them from
    here. ``[]`` when verify did not run or recorded neither. Each line not read back is
    masked, as the verdict names it (C1541)."""
    from modules.redact import redact_text

    checks = checks or {}
    out = []
    vs = checks.get("verify_scope") or {}
    if vs.get("scope"):
        out.append(f"Verify was {vs['scope']}" + (f": {vs['why']}" if vs.get("why") else ""))
    out += before_after_words(checks)
    rb = checks.get("read_back")
    if isinstance(rb, dict):
        missing = list(rb.get("missing") or [])
        looked = rb.get("checked")
        # C1848: a `no` line is read as the absence it claims, never "read back": the
        # receipt's `absences` (read_back's, when any was checked) are said apart.
        gone = rb.get("absences") if isinstance(rb.get("absences"), dict) else {}
        gone_n, gone_missing = int(gone.get("checked") or 0), int(gone.get("missing") or 0)
        if looked is not None:
            new = looked - gone_n
            if new or not gone_n:
                out.append(f"{W.counted(new, 'new line')} looked for, "
                           f"{max(new - (len(missing) - gone_missing), 0)} read back")
            if gone_n:
                out.append(f"{W.counted(gone_n, 'removed line')} looked for, "
                           f"{max(gone_n - gone_missing, 0)} confirmed absent")
        out += [f"Not read back: {redact_text(str(line))}" for line in missing]
        # A line skipped for its secret position is masked by the read-back itself
        # (`verify_scope.read_back`).
        out += [f"Not looked for: {s.get('line', '')} ({s.get('why', 'no reason recorded')})"
                for s in rb.get("skipped") or [] if isinstance(s, dict)]
    pt = checks.get("pair_transient")
    if isinstance(pt, dict) and pt.get("words"):
        # The paired deploy (C1964): what of the link this end left to the link's own verify.
        seen = [str(s) for s in pt.get("seen") or []]
        out.append(pt["words"][:1].upper() + pt["words"][1:]
                   + (f" (seen here between the two applies: {'; '.join(seen)})" if seen else ""))
    out += _receipt_lines(checks)
    return out


def before_after_words(checks: dict) -> list:
    """What verify read before the change and after it (C1129: today's Changes tab drew these,
    and no v2 screen did): each routing protocol's neighbours, the route count and the
    interfaces up, "Routes: 14 before, 12 after". A count not read (none kept, or the
    pipeline's -1) says so ("not read"), never 0 or -1; a pair with neither count kept (a
    receipt written before the counts were) has no line. ``[]`` when verify did not run."""
    checks = checks or {}
    if not checks.get("ran"):
        return []

    def n(value):
        return str(value) if isinstance(value, int) and value >= 0 else "not read"

    def kept(pair):
        return isinstance(pair, (list, tuple)) and len(pair) == 2 and tuple(pair) != (None, None)

    out = [f"{str(p).upper()} neighbours: {n(pair[0])} before, {n(pair[1])} after"
           for p, pair in (checks.get("neighbours") or {}).items() if kept(pair)]
    out += [f"{name}: {n(checks[key][0])} before, {n(checks[key][1])} after"
            for key, name in (("routes", "Routes"), ("interfaces_up", "Interfaces up"))
            if kept(checks.get(key))]
    return out


def _not_rolled_back(name: str, row: dict) -> str:
    """C1283: a receipt whose verify did not pass and whose rollback did not run (intent unmet,
    a read not trusted: verify records them and rolls nothing back) leaves what was sent on the
    device; the result cards say so in these words, "" otherwise."""
    checks = row.get("checks") or {}
    if not checks.get("ran") or verify_verdict(checks)["ok"] \
            or (row.get("rollback") or {}).get("performed"):
        return ""
    return f"Nothing was rolled back: what was sent stays on {name}."


def _receipt_lines(checks: dict) -> list:
    """The receipt's lesser verify lines (C1283, those today's renderer drew): the protocols
    checked because intent declares them, BGP watched to its hold time and OSPF to its dead
    interval (`pipeline._watch_bgp_hold`, `_watch_ospf_dead`: held, fell, unreadable or not
    watched and why), route counts read and not compared, and what was still converging."""
    from modules.redact import redact_text

    out = []
    if checks.get("from_intent"):
        out.append("Checked because intent declares "
                   + ("them" if len(checks["from_intent"]) > 1 else "it")
                   + ", not run before the change: " + ", ".join(checks["from_intent"]))
    for key, name, length, words in (("bgp_watch", "BGP", "hold_s", "hold time"),
                                     ("ospf_watch", "OSPF", "dead_s", "dead interval")):
        w = checks.get(key)
        if not isinstance(w, dict) or not w.get("state"):
            continue
        if w["state"] == "skipped":
            out.append(f"{name} not watched to its {words}: {w.get('why') or 'no reason recorded'}")
            continue
        said = {"converged": "held", "failed": "fell",
                "unreadable": "could not be read"}.get(w["state"], w["state"])
        out.append(f"{name} read again {w.get('watched_s', '?')} s after the push, past its "
                   f"{words} of {w.get(length, '?')} s"
                   + (f" ({w['basis']})" if w.get("basis") else "") + f": {said}")
    if checks.get("routes_compared") is False:
        # The receipt keeps no cause (a routing change, a scoped read, a hard failure, the
        # caller's skip: `pipeline`'s `_skip_route`), so none is guessed.
        out.append("Route counts not compared: this run's verify did not check route retention")
    out += [f"Still converging: {redact_text(str(n))}"
            for n in checks.get("pending_convergence") or []]
    # The receipt's own notes on what verify could check (`receipts._checks`): no target
    # intent known, or no routing protocol to compare.
    out += [n[:1].upper() + n[1:] for n in (checks.get("intent_note"),
                                             checks.get("neighbours_note")) if n]
    return out


#: How many missed lines a sentence names before "…" (the pipeline's own issue says five).
READ_BACK_NAMED = 5


def read_back_missed(checks: dict) -> str:
    """The read-back's misses as one sentence, each line MASKED as every other drawn line is:
    "3 sent line(s) did not read back: a; b; c", the first `READ_BACK_NAMED` named and "…"
    after them; "" when nothing was missed or the read-back did not run (C1541, C1542)."""
    from modules.redact import redact_text

    rb = (checks or {}).get("read_back")
    missing = [redact_text(str(m)) for m in (rb.get("missing") or [])] \
        if isinstance(rb, dict) else []
    if not missing:
        return ""
    return (f"{W.counted(len(missing), 'sent line')} did not read back: "
            + "; ".join(missing[:READ_BACK_NAMED])
            + (" …" if len(missing) > READ_BACK_NAMED else ""))


def verify_verdict(checks: dict) -> dict:
    """THE verify verdict a result draws, from the receipt's own decision, ``checks.ok`` (C1541:
    a card read "passed" while the receipt recorded ``ok`` false, because a read-back miss sets
    ``ok`` false and reaches ``issues`` only on Coverage's combined deploy). One decision, the one
    `result_level` takes: passed only when ``ok`` is True.

    ``{"ran", "ok", "words", "causes", "lines"}``: *words* "Verify passed" or "Verify did NOT
    pass"; *causes* each finding, masked: the issues, each protocol intent declares and not up,
    each read that could not be trusted, and the read-back's misses unless an issue already says
    them; a verify that did not pass and recorded no cause says that, never nothing. *lines* is
    the verdict as a card's lines: one line when there is one cause. ``ran`` False (verify did not
    run): no verdict, ``words`` empty."""
    from modules.redact import redact_text

    checks = checks or {}
    if not checks.get("ran"):
        return {"ran": False, "ok": False, "words": "", "causes": [], "lines": []}
    if checks.get("ok") is True:
        return {"ran": True, "ok": True, "words": "Verify passed", "causes": [],
                "lines": ["Verify passed"]}
    issues = [redact_text(str(i)) for i in checks.get("issues") or []]
    causes = issues + [redact_text(str(u)) for u in checks.get("intent_unmet") or []] \
        + [redact_text(str(u)) for u in checks.get("unreadable") or []]
    missed = read_back_missed(checks)
    if missed and not any("did not read back" in i for i in issues):
        causes.append(missed)
    if not causes:
        causes = ["its receipt records no cause for it"]
    words = "Verify did NOT pass"
    lines = [f"{words}: {causes[0]}"] if len(causes) == 1 else [f"{words}:"] + causes
    return {"ran": True, "ok": False, "words": words, "causes": causes, "lines": lines}


def _nothing_sent(row: dict) -> str:
    """A receipt row that sent nothing, in words (C1540): where it stopped and why, when it
    stopped at a stage before the send; else its reason, or that nothing was sent."""
    from modules.nsot.receipts import stages_before_send
    from modules.pipeline import STAGE_WORDS

    # No defaults for the stage or its words: no default is a stage, and every stage has words
    # (`pipeline.STEPS` reads each at import), so either would be a branch nothing can reach.
    stage, reason = row.get("stage"), row.get("reason") or ""
    if stage in stages_before_send():
        label = STAGE_WORDS[stage][0]
        return f"Nothing was sent: it stopped at {label}" + (f", {reason}" if reason else "")
    return reason or "Nothing was sent."


def new_hardware_words(items) -> list:
    """The interfaces the capture guard ACCEPTED as new hardware (C1383), one sentence each,
    from a receipt row's ``new_hardware`` (its lines already masked, `receipts.rows_for`): the
    result card and History's receipt row say what the guard let through (C1385), never a
    "deployed" with no word of it. None when it accepted nothing."""
    return [f"The capture guard accepted {n.get('interface') or 'an interface'} as new "
            f"hardware (its capture lacked it; the platform's default block): "
            + ("; ".join(n.get("lines") or []) or "no lines recorded")
            for n in items or []]


def operation_result(rows: list, report: dict, receipt_status: dict, action: str) -> dict:
    """A deploy's or restore's result, built FROM THE RECEIPT ROWS the apply
    has just written, so the screen and the record are one computation.
    Every field is already masked in the rows (`receipts.rows_for`)."""
    from modules.nsot import authorisation as _authorisation
    from modules.nsot import follow_up
    from modules.nsot.receipts import PENDING_WORDS, is_pending

    verb = {"deploy": "deployed"}.get(action, "re-applied")
    receipt_ok = bool((receipt_status or {}).get("ok"))
    targets, did_not = [], []
    for r in rows:
        name = r.get("device", "?")
        outcome = r.get("outcome", "")
        words = OUTCOME_WORDS.get(outcome, outcome.replace("_", " "))
        if is_pending(r):
            # Never "done": the device finished, and its batch's commit is not recorded.
            words = ("sent" if outcome == "deployed" else words) + "; " + PENDING_WORDS
            did_not.append({"target": name, "kind": "commit_pending",
                            "text": "Its batch's saved config commit and the rest of its receipt are "
                                    "NOT recorded: the batch is still running, or its process "
                                    "ended before recording them (then Needs attention names "
                                    "the interrupted operation).", "lines": []})
        sent = r.get("sent")
        matches = r.get("matches_confirmed")
        targets.append({
            "name": name, "outcome": outcome, "words": words,
            "stage": r.get("stage", ""), "reason": r.get("reason", ""),
            "sent": {"lines": r.get("program") if sent else [],
                     "program_hash": r.get("program_hash", ""),
                     "confirmed_hash": r.get("confirmed_hash") or "",
                     "matches": matches,
                     "match_words": ("matches the program you confirmed" if matches is True
                                     else "DOES NOT MATCH the program you confirmed"
                                     if matches is False
                                     else "no confirmed program to compare with"),
                     "none": "" if sent else _nothing_sent(r),
                     # Each authorised line with the person's stated reason
                     # (C140), read back from the receipt: the deliberate
                     # exception and why, where it can be read afterwards.
                     # C1275: a receipt from before reasons were kept holds bare lines;
                     # each is read in the one shape (`authorisation.normalise`), its reason
                     # empty, never drawn as an empty line.
                     "authorised": _authorisation.normalise(r.get("authorised")),
                     "actor": r.get("actor", "")},
            "checks": r.get("checks") or {"ran": False, "why": "no check was recorded"},
            "verify_words": verify_words(r.get("checks")),
            # C1385: what the capture guard let through as new hardware, from the receipt.
            "new_hardware_words": new_hardware_words(r.get("new_hardware")),
            "not_rolled_back": _not_rolled_back(name, r) if sent else "",
            "rollback": r.get("rollback") or {},
            "saved": saved_after(r),
            # The paired deploy (C1908, C1909): the link, its verify, and why this end was
            # rolled back, read back from the receipt. Only on a pair's targets.
            **({"pair": r["pair"]} if r.get("pair") else {}),
        })
        if (r.get("saved_startup") or {}).get("state") == "not_saved":
            did_not.append({"target": name, "kind": "not_saved",
                            "text": SAVED_STARTUP_WORDS["not_saved"] + ": "
                                    + (r["saved_startup"].get("detail") or "no reason")
                                    + ". Save it with Persist, from its Device page.",
                            "lines": []})
        if (r.get("saved_startup") or {}).get("state") == "held":
            # C2701: verify did not pass, so the save waits for a person's decision.
            did_not.append({"target": name, "kind": "held",
                            "text": saved_startup_words(r["saved_startup"])["words"],
                            "lines": []})
        if outcome != "deployed":
            did_not.append({"target": name, "kind": outcome,
                            "text": f"{words}" + (f": {r['reason']}" if r.get("reason") else ""),
                            "lines": []})
        rb = r.get("rollback") or {}
        if rb.get("performed") and rb.get("state") not in ("", "restored", "nothing_to_undo"):
            did_not.append({"target": name, "kind": "not_restored",
                            "text": "The rollback did NOT leave this device as it was "
                                    f"({rb.get('state')}): {rb.get('detail') or 'no detail'}. "
                                    "Read it before anything else is sent to it.",
                            "lines": list(rb.get("remaining") or [])})
        not_undone = (r.get("rollback") or {}).get("not_undone") or []
        if not_undone and r.get("stage") not in ("", "deploy"):
            # C501: a push that COMPLETED (it failed later, at {stage}) rejected no line, so
            # "rejected, never applied" contradicts "it received N lines". Never said; said
            # instead that the device may still hold them.
            did_not.append({"target": name, "kind": "not_restored",
                            "text": "The rollback did not undo these lines, and the push that "
                                    "sent them completed, so the device accepted them: it may "
                                    "still hold them. Read it before anything else is sent to "
                                    "it.", "lines": list(not_undone)})
        elif not_undone:
            did_not.append({"target": name, "kind": "not_undone",
                            "text": "Rejected by the device when pushed, so not undone by the "
                                    "rollback: never applied.", "lines": list(not_undone)})
    # The paired deploy's link (C1908, C1909): a verify that did not pass is said once, by the
    # link, and never drawn green.
    paired = next((r["pair"] for r in rows if r.get("pair")), None)
    if paired and paired.get("verify") != "passed" \
            and not any((r.get("pair") or {}).get("rolled_back_for") for r in rows):
        did_not.append({"target": f"the link {paired.get('link', '')}", "kind": "link_verify",
                        "text": paired.get("verify_words") or "the link was not verified",
                        "lines": []})
    if report.get("breaker_tripped") and not paired:
        did_not.append({"target": "this batch", "kind": "breaker",
                        "text": f"Stopped early: {report.get('breaker_reason', '')}", "lines": []})
    for s in report.get("skipped") or []:
        did_not.append({"target": s.get("hostname") or "(the ref)", "kind": "skipped",
                        "text": "Not touched: " + (s.get("reason") or "skipped"), "lines": []})

    golden = report.get("golden") or {}
    tags = list(golden.get("tags") or [])
    baseline = next((t for t in tags if t.startswith("baseline/")), "")
    commit = golden.get("commit", "")
    # A deploy whose golden was NOT recorded is not a clean deploy (C310: five
    # vty deploys drew green while the shrink guard refused every capture, and
    # the record said "nothing succeeded, or no capture changed").
    golden_refused = {r.get("device"): r.get("reason", "") for r in golden.get("refused") or []}
    golden_failed = golden.get("ok") is False
    if golden_failed:
        golden_refused = golden_refused or {d: golden.get("error") or "the saved config save failed"
                                            for d in golden.get("devices") or []}
    for name, why in golden_refused.items():
        did_not.append({"target": name, "kind": "golden_not_recorded",
                        "text": "The change is on the device and its saved config was NOT recorded: "
                                + (why or "no reason was recorded")
                                + ". Save its running config from its device page to record it.",
                        "lines": []})
    recorded_devices = [d for d in golden.get("devices") or [] if d not in golden_refused]
    # C3586: a device recorded at a saved config that departs from its committed intent is on
    # the screen, never under a green finish (the read-only account's rollout recorded six
    # routers departing, each saved with `Intent-Match: no`, and said nothing). The save judged
    # each capture (`repo.save_golden`'s `intent`, kept by the batch as `intent_match`).
    departs = {d: m for d, m in (golden.get("intent_match") or {}).items()
               if d in recorded_devices and (m or {}).get("state") == "differs"}
    from modules.nsot.intent_match import explain as _explain_departure
    for name, m in sorted(departs.items()):
        did_not.append({"target": name, "kind": "departs_intent", "text": (
            f"Not at its intent: what was sent is on the device, and its saved config "
            f"{_explain_departure(m)}. Its Configuration tab shows the lines and the ways to bring "
            "the two together."), "lines": []})
    statement = (f"Saved config commit {commit[:12]} records the captures of "
                 f"{', '.join(recorded_devices) or 'no device'}."
                 if commit and recorded_devices else
                 "GOLDEN NOT RECORDED for " + ", ".join(golden_refused) + "."
                 if golden_refused else
                 "No saved config commit: nothing succeeded, or no capture changed.")
    statement += (f" Fleet snapshot {baseline} was tagged." if baseline else
                  " No fleet snapshot tag: " + "; ".join(golden.get("baseline_reasons") or
                                                   ["not earned"]) + ".")
    if receipt_ok:
        statement += (f" Receipt: {W.counted(receipt_status.get('written', 0), 'device row')} recorded, "
                      "each with the program sent and the checks that ran.")
    else:
        statement += (" RECEIPT NOT WRITTEN: " + str((receipt_status or {}).get("error") or
                                                     "no receipt was reported")
                      + ". The change happened and its record did not.")
    record ={"commit": commit, "tags": tags, "baseline": baseline,
              "receipt": {"ok": receipt_ok, "written": (receipt_status or {}).get("written", 0),
                          "error": (receipt_status or {}).get("error", "")},
              "statement": statement}

    done = sum(1 for r in rows if r.get("outcome") == "deployed" and not is_pending(r))
    summary = (f"{done} of {W.counted(len(rows), 'device')} {verb}. {W.counted(len(rows), 'device')} accounted "
               "for: every device in the batch appears here.")
    level = result_level(rows, receipt_ok, bool(report.get("breaker_tripped")))
    if (golden_refused or departs) and level == "success":
        level = "partial"
    if paired and paired.get("verify") != "passed" and level == "success":
        level = "partial"
    return build_result(
        action=action,
        level=level,
        summary=summary,
        targets=targets, did_not=did_not,
        nothing_left_out="Nothing: every device was done, and the rollback had nothing to leave.",
        record=record, not_watched=follow_up.result_words(rows))


def onboard_preview(plan: dict, bootstrap_config: str, confirm: dict) -> dict:
    """Onboarding's review, drawn by the preview component (7.1). Replaces
    `onboardReviewHtml`, a second renderer. Its sentences are kept: every
    refusal at once with the count, advisories as notes that never block,
    "Nothing has been created yet", and the startup config it will boot,
    which is downloaded or served and SENT nowhere (C127)."""
    plan = plan or {}
    host = plan.get("hostname") or "(no name)"
    reasons = list(plan.get("blocking_reasons") or [])
    notes = list(plan.get("advisories") or [])
    from modules.nsot.ztp import ZTP_SOURCES

    source = plan.get("address_source") or "static"
    iface = plan.get("manager_interface") or "(no interface)"
    if source in ("dhcp",) + ZTP_SOURCES:
        address = f"{plan.get('address_claim') or source.upper()} on {iface}"
    elif plan.get("mgmt_mask"):
        address = f"{plan.get('mgmt_ip')} {plan.get('mgmt_mask')} on {iface}"
    else:
        address = plan.get("mgmt_ip") or ""
    n = len(reasons)
    if n:
        summary = (f"{n} reason{'' if n == 1 else 's'} this device cannot be onboarded, all of "
                   f"them, so they can be fixed in one pass: each is a failed gate below. "
                   f"Nothing has been created yet.")
    else:
        summary = (f"Create {host} in {plan.get('list') or 'its list'}: its one-time credential, "
                   f"its identity and intent in one commit"
                   # Only `ztp` writes one: the out-of-band static path touches no Kea.
                   + (", its Kea reservation" if source == "ztp" else "")
                   + ", and the startup config it will boot. Nothing reaches a device.")
    # Refusals FIRST, then the notes: an advisory must never push a refusal
    # off the top of the panel, nor read like one (4C.8's rule, kept).
    what_not = [{"target": host, "kind": "refused", "lines": [],
                 "text": "Not created: " + r} for r in reasons] + [
        {"target": host, "kind": "nothing_yet", "lines": [],
         "text": "Nothing has been created yet. This is what will be. Every step before Create "
                 "is a read: you can go Back from here without undoing anything."},
        {"target": host, "kind": "phase_two", "lines": [],
         "text": "No device is reached, nothing enters the inventory and nothing is created in "
                 "NetBox: phase 2 (Verify) does those, once the device answers."},
        {"target": host, "kind": "credential", "lines": [],
         "text": "The real bootstrap credential is not shown: the one in the startup config is "
                 "a placeholder. The real one-time credential is generated when you press "
                 "Create and is never sent to the browser."},
    ] + [{"target": host, "kind": "advisory", "lines": [],
          "text": "Worth knowing (this does not block onboarding): " + note} for note in notes]
    config = (bootstrap_config or "").splitlines()
    gates = ([gate("refused", "fail", r) for r in reasons] if reasons else
             [gate("every check the plan makes", "pass", "")])
    gates.append(gate("the plan rebuilt at Create", "at_apply",
                      "Create rebuilds the plan from the stores and refuses if anything moved"))
    target = {
        "name": host, "state": "blocked" if reasons else "ready", "selectable": not reasons,
        "program": {"lines": config, "dangerous": [], "authorised": [],
                    "authorisation_error": "",
                    "caption": ("The startup config this device will boot with. It is downloaded "
                                "or served, and sent to no device from here. The credential in it "
                                "is a placeholder: the real one-time bootstrap credential is "
                                "generated when you press Create and is never sent to the browser"),
                    "unit": "line(s) of config, sent to no device",
                    "none": "No startup config: the plan could not render one (its reason is a "
                            "failed gate below).",
                    "notes": []},
        "operands": [
            {"name": "Name", "value": host},
            {"name": "Platform", "value": plan.get("platform") or ""},
            {"name": "Role", "value": plan.get("role") or "not chosen"},
            {"name": "List", "value": f"{plan.get('list') or ''} ({plan.get('source_kind') or ''})"},
            {"name": "Management IP", "value": address},
            {"name": "Gateway", "value": plan.get("manager_gateway") or
             "none: Mercury is on this subnet"},
            {"name": "Template", "value": plan.get("template") or "(none bound)"},
            # C1199: Add device resolves no credential, it creates one (onboard's
            # bind_credentials_step at Create); "(not resolved)" read as a failure.
            {"name": "Credential source", "value": plan.get("cred_source") or
             "a one-time bootstrap credential, generated at Create and held as this "
             "device's own until Verify rotates it"},
            {"name": "NetBox", "value": plan.get("netbox_note") or
             "created in phase 2, from the first capture"},
            {"name": "Adds to inventory", "value": plan.get("inventory_note") or
             "after it answers"},
        ],
        "gates": gates,
    }
    return build(action="onboard", summary=summary, targets=[target], what_not=what_not,
                 nothing_left_out="", confirm=confirm,
                 titles={"program": "What will be created (on no device)"})


def onboard_verify_preview(plan: dict, confirm: dict) -> dict:
    """Verify's preview (P.9 step c), from `onboard.phase_two_plan()`: what
    phase 2 sends besides the rotation (the RW removal and the network's
    monitoring profile, masked), what it does not do, and the fingerprint the
    confirm sends back. Phase 2 recomputes the fingerprint from its own capture
    and sends nothing at all if it moved."""
    plan = plan or {}
    host = plan.get("device") or "(no name)"
    prof = plan.get("profile") or {}
    rw = plan.get("rw") or {}
    sending = [l for l in prof.get("masked") or [] if l.strip() != "exit"]
    if not prof.get("applies"):
        prof_words = "not apply the monitoring profile (" + (prof.get("why") or "it does not "
                                                               "apply") + ")"
    elif not sending:
        prof_words = "send no monitoring-profile line (" + (prof.get("why") or "it holds them") + ")"
    else:
        prof_words = (f"apply the network's monitoring profile ({W.counted(len(sending), 'line')}: "
                      + ", ".join(sorted((prof.get("by_section") or {}).keys())) + ")")
    summary = (f"Verify {host}: it answered at {plan.get('mgmt_ip') or '?'}. Phase 2 will rotate "
               f"its bootstrap credential, remove "
               f"{W.counted(len(rw.get('remove') or []), 'read-write community line')}, {prof_words}, save it, record its first saved config, create its "
               f"NetBox record and add it to the inventory.")
    what_not = [
        {"target": host, "kind": "credential", "lines": [],
         "text": "The rotation's program is its own and is not drawn: its password is "
                 "generated on the host and never sent to the browser."},
        {"target": host, "kind": "merge_only", "lines": [],
         "text": "Nothing else on the device is removed: only the read-write community "
                 "lines below. The profile's lines are added beside what the device holds."},
    ]
    if prof.get("unmodeled"):
        what_not.append({"target": host, "kind": "unmodeled", "lines": list(prof["unmodeled"]),
                         "text": "Lines the template does not model are left exactly as they "
                                 "are; a monitoring line in this list will sit beside the "
                                 "profile's"})
    if not prof.get("applies") and prof.get("why"):
        what_not.append({"target": host, "kind": "profile", "lines": [],
                         "text": "The monitoring profile is not applied: " + prof["why"]})
    # C1402: each section a person declined for this device is left out, named with its reason.
    for section, reason in sorted((prof.get("declined") or {}).items()):
        what_not.append({"target": host, "kind": "declined", "lines": [],
                         "text": f"The profile's {section} section is not sent: it is declined "
                                 f"for {host}" + (f" ({reason})" if reason else "")})
    lines = list(rw.get("remove") or []) + list(prof.get("masked") or [])
    gates = [gate("the device answered", "pass", (plan.get("verify") or {}).get("state", "")),
             gate("read with the staged credential", "pass",
                  f"{plan.get('capture_lines') or 0} lines"),
             # Not applied is not a refusal of Verify: the device is onboarded
             # without it, and the coverage row offers Apply afterwards.
             gate("the monitoring profile's program", "pass" if prof.get("applies")
                  else "not_applicable",
                  prof.get("why") or ("computed through " + (prof.get("template") or {}).get(
                      "template", "the network's template") + ", which reproduces the device")),
             _writes_gate(plan.get("writes_allowed", True)),
             gate("the device and the profile unchanged since this preview", "at_apply",
                  "phase 2 reads the device again and sends nothing if what it reads, or the "
                  "profile, moved")]
    # C1194: the Template operand is the network's template the profile's program is computed
    # through; with no profile applying, none is read, which is what it says (it read "(no
    # profile program)", naming the program under the template's label).
    template = ((prof.get("template") or {}).get("template")
                or "not read: no monitoring profile applies to this device")
    target = {
        "name": host, "state": "ready", "selectable": True,
        "select_data": {"list": plan.get("list") or "", "fingerprint": plan.get("fingerprint")},
        "program": {"lines": lines, "dangerous": [], "authorised": [], "authorisation_error": "",
                    "caption": "What phase 2 sends besides the rotation: the read-write "
                               "community removal, then the monitoring profile's lines",
                    "unit": "line(s) sent", "notes": [],
                    "none": "Nothing besides the rotation: no read-write community to remove "
                            "and no profile line to send."},
        "operands": [
            {"name": "Address", "value": plan.get("mgmt_ip") or ""},
            {"name": "Platform", "value": plan.get("platform") or ""},
            {"name": "Role", "value": plan.get("role") or "none"},
            {"name": "Template", "value": template},
            {"name": "Profile sections", "value": ", ".join(
                f"{k} ({len(v)})" for k, v in sorted((prof.get("by_section") or {}).items()))
             or "none"},
            {"name": "Profile sections declined", "value": ", ".join(
                sorted(prof.get("declined") or {})) or "none"},
            {"name": "Read-write communities kept", "value": str(rw.get("keep") or 0)},
        ],
        "gates": gates,
    }
    return build(action="onboard_verify", summary=summary, targets=[target],
                 what_not=what_not, nothing_left_out="", confirm=confirm,
                 titles={"program": "What Verify sends"})


def _netbox_forget_result(row: dict, record_status: dict = None) -> dict:
    """Stop tracking (today's Just stop tracking, v2's Stop tracking: C954), drawn from the
    ROW that records it: which entries Mercury's created record dropped, and that NetBox was
    sent nothing. A row written before the entries were recorded says only that it forgot."""
    name = row.get("list") or "the list"
    forgotten = row.get("forgotten") or []

    def _line(o):
        return f"{o.get('endpoint', '')} #{o.get('id')} {o.get('name', '')}".strip()
    if not row.get("ok"):
        level = "failed"
        why = (row.get("error") or "no reason").rstrip(". ")
        summary = (f"Nothing was forgotten for {name}: {why}. Mercury's record and NetBox are "
                   "as they were.")
    elif forgotten:
        level = "success"
        summary = (f"Mercury forgot {W.counted(len(forgotten), 'object')} it created for {name}. Nothing "
                   "was deleted from NetBox: they stay there with their nmas-managed tag, and "
                   "Remove can never act on them again.")
    elif "forgotten" in row:
        level = "nothing"
        summary = (f"Nothing was deleted from NetBox, and Mercury's record held nothing for "
                   f"{name} to forget.")
    else:
        level, summary = "nothing", (f"Nothing was deleted from NetBox. Mercury no longer "
                                     f"records the objects it created for {name}.")
    target = {"name": name,
              "outcome": {"success": "deployed"}.get(level, level),
              "words": {"success": "no longer tracked", "failed": "not forgotten",
                        "nothing": "nothing forgotten"}[level],
              "sent": {"lines": [_line(o) for o in forgotten], "program_hash": "",
                       "caption": f"{W.counted(len(forgotten), 'record entry', 'record entries')} forgotten",
                       "none": "Nothing was forgotten, and nothing was sent to NetBox."},
              "checks": {"ran": False, "ok": bool(row.get("ok")), "statements": [],
                         "why": "nothing was sent to NetBox, so there is nothing to read back"}}
    rs = record_status or {"ok": True}
    statement = (f"Recorded {row.get('at', '?')} by {row.get('actor') or 'an unrecorded actor'} "
                 "in the removal record, with each entry forgotten; NetBox's changelog holds "
                 "nothing, since nothing was sent to it." if rs.get("ok") else
                 f"THE REMOVAL RECORD WAS NOT WRITTEN: {rs.get('error') or 'no reason'}. "
                 "Mercury's created record has changed; nothing else holds which entries.")
    return build_result(
        action="netbox_forget", level=level, summary=summary, targets=[target],
        did_not=[{"target": name, "kind": "netbox",
                  "text": "Nothing was deleted from NetBox: every object stays there with its "
                          "nmas-managed tag. Delete them in NetBox itself if they should go."}],
        nothing_left_out="",
        record={"commit": "", "tags": [], "baseline": "", "statement": statement,
                "written": _record_written(record_status)},
        not_watched="NetBox is not read: what it holds is unchanged by this.",
        titles={"sent": "What Mercury forgot", "checks": "What was read back"})


def netbox_removal_result(row: dict, record_status: dict = None) -> dict:
    """A NetBox Remove, drawn by the result component (7.1, C121), from the
    ROW that records it, so the result at apply and the one read back later
    are one computation. Its level comes from `complete`: a removal NetBox
    refused part of was drawn in green."""
    def _line(o):
        return f"{o.get('endpoint', '')} #{o.get('id')} {o.get('name', '')}".strip()
    deleted, skipped, failed = (row.get("deleted") or [], row.get("skipped") or [],
                                row.get("failed") or [])
    name = row.get("list") or "the list"
    if row.get("forget_only"):
        return _netbox_forget_result(row, record_status)
    if not row.get("ok"):
        level, summary = "failed", f"The removal for {name} did not run: {row.get('error') or 'no reason'}"
    elif failed:
        level = "partial" if deleted else "failed"
        summary = (f"{W.counted(len(deleted), 'object')} deleted from NetBox for {name}; NetBox REFUSED "
                   f"{len(failed)}, which are still there.")
    elif deleted:
        level, summary = "success", f"{W.counted(len(deleted), 'object')} deleted from NetBox for {name}."
    else:
        level, summary = "nothing", (row.get("message") or
                                     f"Nothing Mercury created for {name} was left to delete.")
    back = row.get("read_back")
    still = (back or {}).get("still_there") or []
    unread = (back or {}).get("unreadable") or []
    if back and (still or unread) and level == "success":
        level = "partial"
    if still:
        summary += (f" Read back, {W.counted(len(still), 'object')} NetBox should no longer "
                    "hold is still there.")
    elif unread:
        summary += (f" {W.counted(len(unread), 'object')} could not be read back, so whether "
                    "it went is not known.")
    did_not = []
    if failed:
        did_not.append({"target": name, "kind": "refused",
                        "text": "Not deleted: NetBox refused the delete, or the object could "
                                "not be read (each reason says which). They may still be in "
                                "NetBox, and Mercury still records them:",
                        "lines": [f"{_line(o)}: {o.get('reason') or 'no reason'}" for o in failed]})
    if still:
        did_not.append({"target": name, "kind": "refused",
                        "text": "Still in NetBox when read back after the removal (deleted: "
                                "NetBox accepted the delete; taken: the preview said it would "
                                "go with one):",
                        "lines": [f"{_line(o)} ({o.get('as')})" for o in still]})
    if unread:
        did_not.append({"target": name, "kind": "refused",
                        "text": "Not read back, so whether it went is not known:",
                        "lines": [f"{_line(o)} ({o.get('as')}): {o.get('reason') or 'no reason'}"
                                  for o in unread]})
    if skipped:
        did_not.append({"target": name, "kind": "skipped",
                        "text": "Left alone: no nmas-managed tag, so treated as a person's:",
                        "lines": [_line(o) for o in skipped]})
    target = {"name": name,
              "outcome": {"success": "deployed", "partial": "partial"}.get(level, level),
              "words": {"success": "removed", "partial": "partly removed",
                        "failed": "not removed", "nothing": "nothing deleted"}[level],
              "sent": {"lines": [_line(o) for o in deleted], "program_hash": "",
                       "caption": f"{W.counted(len(deleted), 'object')} deleted",
                       "none": "Nothing was deleted from NetBox."},
              "checks": {"ran": bool(deleted or failed), "ok": not (failed or still or unread),
                         "statements": [f"NetBox accepted {W.counted(len(deleted), 'delete')} and "
                                        f"refused {len(failed)}"] + _read_back_words(back),
                         "why": "no delete was sent"}}
    rs = record_status or {"ok": True}
    statement = (f"Recorded {row.get('at', '?')} by {row.get('actor') or 'an unrecorded actor'} "
                 "in the removal record; NetBox's own changelog holds each delete."
                 if rs.get("ok") else
                 f"THE REMOVAL RECORD WAS NOT WRITTEN: {rs.get('error') or 'no reason'}. "
                 "The removal happened; only NetBox's changelog holds it.")
    return build_result(
        action="netbox_remove", level=level, summary=summary, targets=[target],
        did_not=did_not, nothing_left_out="Nothing: every object Mercury created was removed.",
        record={"commit": "", "tags": [], "baseline": "", "statement": statement,
                "written": _record_written(record_status)},
        not_watched=(("NetBox cascades a delete through relationships: it was read again for "
                      "each object deleted and each the preview said would go with them, by id, "
                      "so an object taken beyond the relationships Mercury measured is not seen.")
                     if back else
                     ("NetBox cascades a delete through relationships: the preview named "
                      "what else would go, and nothing re-reads NetBox after the removal.")),
        titles={"sent": "What was deleted from NetBox", "checks": "What NetBox answered"})


def _read_back_words(back) -> list:
    """The read-back's statement (C150), both operands: how many were read and how many of them
    NetBox no longer holds. None for a row recorded before the read-back existed."""
    if not back:
        return []
    return [f"Read back after the removal: {W.counted(back.get('read') or 0, 'object')} "
            f"({back.get('deleted') or 0} deleted, {back.get('taken') or 0} the preview said "
            f"would go with them); {back.get('gone') or 0} gone, "
            f"{len(back.get('still_there') or [])} still there, "
            f"{len(back.get('unreadable') or [])} not read"]


def _writes_gate(allowed) -> dict:
    """The NetBox master switch's gate, the same in every preview whose confirm writes there."""
    return gate("NetBox writes permitted for this instance", "pass" if allowed else "at_apply",
                "the saved switch is on" if allowed else
                "the saved switch is OFF: the 'turn NetBox writes on with this confirm' box below "
                "turns it on when you confirm, and without it the confirm is refused")


def _nb_gates(d: dict, what: str) -> list:
    """The gates every NetBox write shares, in the words of what each
    establishes (netbox_authz, netbox_guard). None has passed at preview
    except the dry run itself: the rest are checked when Confirm is pressed."""
    minutes = max(1, round((d.get("expires_in") or 300) / 60))
    return [
        gate(f"a dry run of the real {what} against the real NetBox", "pass",
             "this preview ran the same code with every write captured; nothing was written"),
        _writes_gate(d.get("writes_allowed")),
        gate("NetBox unchanged since this preview", "at_apply",
             "the plan is recomputed when you confirm and its hash compared; if NetBox "
             "moved, nothing is written and you are asked to preview again"),
        gate("a one-shot confirmation", "at_apply",
             f"valid {W.counted(minutes, 'minute')}, once, for this plan only; it never leaves "
             "NetBox open for writes"),
    ]


def _nb_line(verb: str, o: dict) -> str:
    oid = o.get("id")
    ident = f" #{oid}" if isinstance(oid, int) and oid > 0 else ""
    payload = o.get("payload") or {}
    # A device type is named by its model, not a `name` (the dry run's label
    # reads name, address, prefix, display).
    label = o.get("name") or payload.get("model") or payload.get("slug") or ""
    return f"{verb} {o.get('endpoint', '')}{ident} {label}".rstrip()


def _nb_value(value) -> str:
    """One before or after of an update's change, as `netbox_guard.changed_fields` recorded
    it (`record_value`: masked, or past its size cap only its size and digest), so the preview
    draws what the record will hold and nothing more (C1036)."""
    from modules.netbox_guard import UNKNOWN_BEFORE
    if isinstance(value, dict) and value.get("summarised"):
        return f"{value.get('bytes', '?')} bytes (sha256 {value.get('sha256', '')})"
    if value == UNKNOWN_BEFORE:
        return "unknown (not in NetBox's record)"
    if value is None:
        return "none"
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def netbox_import_preview(d: dict, confirm: dict, *, all_lists: bool = False) -> dict:
    """The NetBox import's preview, drawn by the component (7.1). Replaces
    the safety modal's own body, which drew two count tables: what it
    creates and updates is now each object by name, and an update names each
    field it changes with its before and after (C1036: "changes scope_id,
    scope_type" could not be judged), as the modification record will hold
    them: masked, and a value past the record's size cap only by its size and
    digest (`netbox_guard.record_value`), so no config is drawn."""
    plan = d.get("plan") or {}
    # C1017: "every network", as the card's heading says it (it said "every device list").
    name = "every network" if all_lists else (d.get("list") or "the list")
    if d.get("device") and not all_lists:
        # Scoped to one device (C1344: its NetBox tab, or its Needs attention row).
        name = f"{d['device']} in {name}"
    creates, updates = plan.get("creates") or [], plan.get("updates") or []

    def _update_line(o):
        # What the PATCH CHANGES, from the object as NetBox holds it (C135):
        # "sets tags" over tags the device already had read as a change, and
        # the operator could not tell a real one from a re-send.
        ch = o.get("changed", False)
        if ch == {}:
            return _nb_line("update", o) + ": changes nothing (not sent: every value already held)"
        if isinstance(ch, dict):
            return _nb_line("update", o) + ": changes " + ", ".join(
                f"{k} {_nb_value((ch[k] or {}).get('before'))} \u2192 "
                f"{_nb_value((ch[k] or {}).get('after'))}" for k in sorted(ch))
        keys = ", ".join(sorted(o.get("payload") or {}))
        return (_nb_line("update", o) + ": sets " + keys
                + (" (what it changes is UNKNOWN: the object could not be read)"
                   if ch is None else ""))

    real = [o for o in updates if o.get("changed", False) != {}]
    noop = len(updates) - len(real)
    n = len(creates) + len(real)
    lines = [_nb_line("create", o) for o in creates] + [_update_line(o) for o in updates]
    summary = (f"Import {name} ({W.counted(d.get('device_count', 0), 'device')}) into NetBox: create "
               f"{W.counted(len(creates), 'object')} and change {len(real)}"
               + (f"; {W.counted(noop, 'more update')} change nothing and are not sent" if noop else "")
               + "." if n else
               f"Import {name} ({W.counted(d.get('device_count', 0), 'device')}): nothing to create or "
               "update. NetBox already matches.")
    what_not = [
        {"target": name, "kind": "no_delete", "lines": [],
         "text": "Nothing is deleted: an import only creates and updates. Remove is its own "
                 "operation."},
        {"target": name, "kind": "no_device", "lines": [],
         "text": "No device is reached: the import reads each device's committed saved config "
                 "config, not the device, and its cables from LLDP as the Topology reader "
                 "last stored it."},
        {"target": name, "kind": "provenance", "lines": [],
         "text": "An object it UPDATES is not tagged nmas-managed and is never made removable: "
                 "the tag marks only what Mercury creates. Each update's before and after goes to "
                 "the modification record. A device's `tags` update carries only its routing-"
                 "protocol tags (bgp, ospf, rip, cdp), merged with what it holds."},
    ]
    what_not += _nb_skipped(d.get("skipped"))
    what_not += _nb_cables(d.get("cables_by_list") if all_lists else
                           ({d.get("list") or "": d["cables"]} if d.get("cables") else {}))
    target = {
        # C1118: with nothing to create or change, Import is not offered (a cable it makes is a
        # create, so one still to make keeps it).
        "name": name, "state": "ready" if n else "unchanged", "selectable": bool(n),
        "why_not": "" if n else "NetBox already matches: nothing to create or change",
        "program": {"lines": lines, "dangerous": [], "authorised": [],
                    "authorisation_error": "", "notes": [],
                    "caption": "What NetBox will be told to create and update. Nothing is "
                               "sent to a device",
                    "unit": "change(s) to NetBox",
                    "none": "Nothing: NetBox already holds what the saved configs describe."},
        "operands": [
            {"name": "List", "value": name},
            {"name": "Devices", "value": str(d.get("device_count", 0))},
            {"name": "Creates", "value": str(len(creates))},
            {"name": "Updates", "value": str(len(updates))},
            {"name": "Plan hash", "value": (d.get("plan_hash") or "")[:16]},
        ],
        "gates": _nb_gates(d, "import"),
    }
    return build(action="netbox_import_all" if all_lists else "netbox_import",
                 summary=summary, targets=[target], what_not=what_not,
                 nothing_left_out="", confirm=confirm,
                 titles={"program": "What will be written to NetBox"})


def netbox_removal_preview(d: dict, confirm: dict, *, forget_offered: str = "") -> dict:
    """NetBox Remove's preview, drawn by the component (7.1). What the
    database takes WITH each delete (the cascade, `netbox_cascade`) is drawn
    only when there is some, as before: a clean, proven preview adds no
    alarm, or the operator learns to click through it. A cascade that could
    not be established is its own statement, never "nothing".

    *forget_offered*: the words of the stop-tracking control the screen drawing this has
    (v2's Remove card's "Stop tracking instead…", C954), so the preview names it as the other
    choice. Empty: the screen has none, and the preview says so rather than naming a button
    that is not there (C935). Today's NetBox dialog's "Just stop tracking" left with it at 7.8
    (2026-10-17)."""
    name = d.get("list") or "the list"
    deleted, skipped = d.get("deleted") or [], d.get("skipped") or []
    retained = d.get("retained") or []
    # C130: a recorded object NetBox could not be READ is not gone. The
    # preview names it and cannot be confirmed; one that answered 404 is gone,
    # and only a real removal drops it from the record.
    unreadable, gone = d.get("failed") or [], d.get("gone") or []
    cascade = d.get("cascade") or {}
    foreign, taken = cascade.get("foreign") or [], cascade.get("taken") or []
    unproven = cascade.get("unproven") or []
    # What the database takes that is ALREADY in the delete list is not more
    # (the operator, R2a: "5 further object(s)" read as five MORE when all five
    # were interfaces and addresses listed above).
    listed = {(o.get("endpoint"), o.get("id")) for o in deleted}
    own = [o for o in taken if not o.get("foreign")]
    own_new = [o for o in own if (o.get("endpoint"), o.get("id")) not in listed]
    own_listed = len(own) - len(own_new)

    def _via(o):
        return f"{o.get('endpoint', '')} {o.get('name') or o.get('id')} (via {o.get('via', '?')})"

    if deleted:
        summary = (f"{W.counted(len(deleted), 'object')} will be PERMANENTLY deleted from NetBox for "
                   f"{name}. Only objects Mercury created AND tagged nmas-managed are eligible."
                   + (f" NetBox will ALSO delete {W.counted(len(foreign), 'object')} Mercury did not create, "
                      "because they hang off one of these: read them below." if foreign else ""))
    elif gone and not unreadable:
        # C1100: every object Mercury recorded is already gone, so this removal has nothing to
        # delete and cannot be confirmed; the records are cleared by stopping tracking.
        way = (f"'{forget_offered}', previewed on its own, clears them from Mercury's record"
               if forget_offered else
               "stopping tracking (not a choice on this screen) clears them from Mercury's "
               "record")
        summary = (f"Every object Mercury recorded creating for {name} ({len(gone)}) is already "
                   f"gone from NetBox, so this removal has nothing to delete and cannot be "
                   f"confirmed: {way}.")
    else:
        summary = d.get("message") or f"Nothing Mercury created for {name} is left to delete."
    if unreadable:
        # The headline leads with what blocks it: "nothing left to delete"
        # over objects that could not be read is the wrong thing looking right.
        summary = (f"This removal cannot be confirmed: {W.counted(len(unreadable), 'object')} Mercury recorded "
                   f"for {name} could not be read from NetBox (not gone). " + summary)
    notes = []
    if foreign:
        notes.append({"title": f"ALSO DELETED BY NETBOX: {W.counted(len(foreign), 'object')} Mercury did NOT "
                               "create. They carry no nmas-managed tag, so the provenance check "
                               "would leave them alone; it protects an object, and this travels "
                               "a relationship.",
                      "lines": [_via(o) for o in foreign]})
    if own_new:
        notes.append({"title": f"Also removed by NetBox with these: {W.counted(len(own_new), 'further object')} "
                               "NOT in the list above, all of them Mercury's own.",
                      "lines": [_via(o) for o in own_new]})
    what_not = []
    if not deleted:
        what_not.append({"target": name, "kind": "nothing", "lines": [],
                         "text": "Nothing to delete: " + summary})
    if skipped:
        what_not.append({"target": name, "kind": "skipped",
                         # Removal needs BOTH the record and the tag. These
                         # lack one, and the reason on each line says which.
                         "text": f"Left alone ({len(skipped)}): removal needs an object Mercury "
                                 "recorded creating AND NetBox shows tagged nmas-managed; these "
                                 "are not both, so they are treated as a person's:",
                         "lines": [f"{_nb_line('keep', o)} ({o.get('reason') or ''})"
                                   for o in skipped]})
    if retained:
        # C1040: kept on purpose, so counted with Left alone and named ("Left alone 0" left out
        # the Switch role Mercury created and never deletes).
        what_not.append({"target": name, "kind": "retained",
                         "text": f"Kept ({len(retained)}): Mercury created these, and a removal "
                                 "never deletes them, since any device may name them:",
                         "lines": [f"{_nb_line('keep', o)} ({o.get('reason') or ''})"
                                   for o in retained]})
    if unreadable:
        what_not.insert(0, {"target": name, "kind": "unreadable",
                            "text": f"Could NOT be read from NetBox ({len(unreadable)}), which is "
                                    "not the same as gone: nothing will be deleted or forgotten "
                                    "for them, and this preview cannot be confirmed until they "
                                    "can be read:",
                            "lines": [f"{_nb_line('read', o)}: {o.get('reason') or ''}"
                                      for o in unreadable]})
    if gone:
        what_not.append({"target": name, "kind": "gone",
                         "text": f"Already gone from NetBox ({len(gone)}, it answered 404). A real "
                                 "removal drops them from Mercury's record; this preview wrote "
                                 "nothing:",
                         "lines": [_nb_line("gone", o) for o in gone]})
    if unproven:
        what_not.append({"target": name, "kind": "unproven",
                         "text": "This preview could NOT establish what some of these deletions "
                                 "take with them, which is not the same as nothing:",
                         "lines": list(unproven)})
    what_not += [
        {"target": name, "kind": "updated", "lines": [],
         "text": "Nothing Mercury only UPDATED is deleted: removal needs an object Mercury created."},
        {"target": name, "kind": "no_device", "lines": [],
         "text": "No device is reached and nothing in git changes."},
        {"target": name, "kind": "forget", "lines": [],
         "text": (f"'{forget_offered}' is the other choice, previewed on its own: it deletes "
                  "nothing, and Mercury forgets what it created for this network, so NetBox "
                  "keeps every object (with its nmas-managed tag) and Remove can never act on "
                  "them again." if forget_offered else
                  "Stopping tracking (deleting nothing, and having Mercury forget what it "
                  "created for this network) is not a choice on this screen: the choice here "
                  "is Remove, or Close to leave NetBox as it is.")},
    ]
    gates = _nb_gates(d, "removal")
    if not deleted:
        cascade_gate = gate("what the database takes with each delete, asked of NetBox",
                            "not_applicable", "nothing is deleted")
    elif not d.get("cascade"):
        # Absent is not empty: a preview that never asked must not say "nothing".
        cascade_gate = gate("what the database takes with each delete, asked of NetBox",
                            "not_reached", "NOT asked: nothing is known about what goes with "
                                           "these deletes, which is not the same as nothing")
    elif unproven:
        cascade_gate = gate("what the database takes with each delete, asked of NetBox",
                            "not_reached", "NOT established for some deletes: see what will "
                                           "not happen")
    else:
        cascade_gate = gate("what the database takes with each delete, asked of NetBox",
                            "pass", (f"asked: {W.counted(len(taken) - own_listed, 'further object')} go "
                                     "with them" if len(taken) > own_listed else
                                     "asked: nothing beyond the list above goes with them")
                            + (f"; {own_listed} of what NetBox takes with them is already "
                               "listed above" if own_listed else ""))
    gates.insert(1, cascade_gate)
    gates.insert(1, gate("every recorded object read from NetBox", "fail" if unreadable else "pass",
                         f"{len(unreadable)} could not be read: not gone, and not forgotten"
                         if unreadable else "read, or answered 404 (gone)"))
    # B9 (C932, raised to B by the operator in W2): Remove is offered only when what the deletes
    # take with them is ESTABLISHED. Not asked, or asked and not answered for some, is not
    # "nothing", and a delete whose consequence is unknown is not confirmed by a person who
    # cannot read it. The reason names the comparison and both operands.
    unknown = bool(deleted) and cascade_gate["state"] != "pass"
    why_not = ""
    if unreadable:
        why_not = (f"every object Mercury recorded for {name} must be read from NetBox, and "
                   f"{len(unreadable)} could not be (not gone, and not forgotten)")
    elif unknown and not d.get("cascade"):
        why_not = (f"what NetBox's database takes with each of the {W.counted(len(deleted), 'delete')} must "
                   f"be established, and NetBox was not asked for any of the {len(deleted)}: not "
                   "asked is not the same as nothing")
    elif unknown:
        counted = {}
        for reason in unproven:
            counted[str(reason)] = counted.get(str(reason), 0) + 1
        said = "; ".join(f"{r} (×{n})" if n > 1 else r for r, n in counted.items())
        why_not = (f"what NetBox's database takes with each of the {W.counted(len(deleted), 'delete')} must "
                   f"be established, and {W.counted(len(unproven), 'answer')} could not be: {said}. Not "
                   "established is not the same as nothing")
    elif not deleted:
        why_not = summary.rstrip(".")
    if unknown and not unreadable:
        # The headline leads with what blocks it, as for an unreadable object.
        summary = ("This removal cannot be confirmed: what NetBox takes with these deletes is "
                   "not established. " + summary)
    target = {
        "name": name,
        "state": "blocked" if unreadable or unknown else "ready" if deleted else "unchanged",
        "selectable": bool(deleted) and not unreadable and not unknown, "why_not": why_not,
        "program": {"lines": [_nb_line("delete", o) for o in deleted], "dangerous": [],
                    "authorised": [], "authorisation_error": "", "notes": notes,
                    "caption": "What NetBox will be told to delete",
                    "unit": "object(s) to delete in NetBox",
                    "none": "Nothing: " + summary},
        "operands": [
            {"name": "List", "value": name},
            {"name": "Deletes", "value": str(len(deleted))},
            {"name": "Left alone", "value": str(len(skipped) + len(retained))},
            {"name": "Taken with them by NetBox", "value":
             f"{len(taken)} ({len(foreign)} Mercury did not create)"},
            {"name": "Plan hash", "value": (d.get("plan_hash") or "")[:16]},
        ],
        "gates": gates,
    }
    return build(action="netbox_remove", summary=summary, targets=[target],
                 what_not=what_not, nothing_left_out="", confirm=confirm,
                 titles={"program": "What will be deleted from NetBox"},
                 explain={"what_not": [{"concept": "provenance-limits-remove",
                                        "text": "Removal is limited by provenance: Mercury "
                                                "deletes only an object it recorded creating AND "
                                                "NetBox shows tagged nmas-managed. An object it "
                                                "did not create, or whose tag is gone, is left "
                                                "alone, named below with why."}]})


def _kept_in(store: str, file_name: str) -> str:
    """Where a records *store* keeps its records now, in words (C1364: after a move to the
    records database the preview still named the file): its file, or the database's table.
    An unreadable switch reads as the file, as `records_db.backend` does."""
    from modules import records_db

    try:
        on_db = records_db.backend(store) == records_db.POSTGRES
    except Exception:   # noqa: BLE001 - the words fall back to the file, as the store does
        log.warning("records store %s: its backend could not be read", store, exc_info=True)
        on_db = False
    return "on the records database" if on_db else file_name


def netbox_forget_preview(d: dict, confirm: dict) -> dict:
    """v2's Stop tracking (C954), drawn by the component (7.1): it deletes nothing in NetBox,
    and Mercury forgets every object its created record holds for the network
    (`netbox_ops.forget_plan`). Each object is named, with the counts by type leading (the
    list collapses where it is drawn when it is long), and where the data survives is said:
    NetBox keeps every object, and the removal record keeps the entries forgotten."""
    name = d.get("list") or "the network"
    forgets = d.get("forgets") or []
    n = len(forgets)
    by_type: dict = {}
    for o in forgets:
        by_type[o.get("endpoint", "")] = by_type.get(o.get("endpoint", ""), 0) + 1
    counts = ", ".join(f"{ep} {c}" for ep, c in sorted(by_type.items()))
    minutes = max(1, round((d.get("expires_in") or 300) / 60))
    if forgets:
        summary = (f"Deletes nothing in NetBox. Mercury forgets {W.counted(n, 'object')} it created for "
                   f"{name}, which keep their nmas-managed tag in NetBox and which Remove can "
                   "never act on again.")
    else:
        summary = (f"Mercury's record holds nothing it created in NetBox for {name}: there is "
                   "nothing to forget.")
        confirm = dict(confirm, may=False, statement=f"Nothing to confirm: Mercury's record "
                                                     f"holds nothing for {name}.")
    what_not = [
        {"target": name, "kind": "netbox", "lines": [],
         "text": "Nothing is sent to NetBox: every object stays there as it is, with its "
                 "nmas-managed tag, and NetBox's changelog records nothing."},
        {"target": name, "kind": "survives", "lines": [],
         "text": f"Where the data survives: NetBox keeps every object. Mercury's created-object "
                 f"record ({_kept_in('netbox_created', 'netbox_created_ids.json')}) drops these "
                 f"{n} entries, and the removal record "
                 f"({_kept_in('netbox_removals', 'netbox_removals.jsonl')}) keeps who forgot them, "
                 "when, and each entry, "
                 "read again under this network's Removals on this page."},
        {"target": name, "kind": "never_again", "lines": [],
         "text": "Mercury cannot take this back: an import afterwards finds these objects in "
                 "NetBox and updates them, and an update never records an object as created, "
                 "so Remove never deletes them. Delete them in NetBox itself if they should go."},
        {"target": name, "kind": "last_import", "lines": [],
         "text": f"{name}'s last import result is cleared from this page."},
        {"target": name, "kind": "other_records", "lines": [],
         "text": (f"What Mercury updated ({_kept_in('netbox_modified', 'netbox_modified.json')}) "
                  f"and adopted ({_kept_in('netbox_adopted', 'netbox_adopted.json')}) is not "
                  "changed: neither was ever removable.")},
        {"target": name, "kind": "no_device", "lines": [],
         "text": "No device is reached and nothing in git changes."},
        {"target": name, "kind": "remove", "lines": [],
         "text": "Remove from NetBox… is the other choice: it deletes these objects from NetBox."},
    ]
    gates = [
        gate("Mercury's created-object record, read", "pass",
             f"{W.counted(n, 'entry', 'entries')} for {name}; NetBox is not asked"),
        gate("NetBox writes permitted for this instance", "not_applicable",
             "nothing is written to NetBox: this changes Mercury's own record"),
        gate("Mercury's record unchanged since this preview", "at_apply",
             "read again when you confirm and its hash compared; if it changed, nothing is "
             "forgotten and you are asked to preview again"),
        gate("no other NetBox write holds this network", "at_apply",
             "an import or removal running for it refuses this, naming who"),
        gate("a one-shot confirmation", "at_apply",
             f"valid {W.counted(minutes, 'minute')}, once, for exactly these entries"),
    ]
    target = {
        "name": name, "state": "ready" if forgets else "unchanged", "selectable": bool(forgets),
        "program": {"lines": [_nb_line("forget", o) for o in forgets], "dangerous": [],
                    "authorised": [], "authorisation_error": "", "notes": [],
                    "caption": "What Mercury forgets", "unit": "record entr(ies) forgotten",
                    "none": "Nothing: " + summary},
        "operands": [
            {"name": "Network", "value": name},
            {"name": "Forgets", "value": str(n)},
            {"name": "By type", "value": counts or "none"},
            {"name": "Deletes in NetBox", "value": "0"},
            {"name": "Plan hash", "value": (d.get("plan_hash") or "")[:16]},
        ],
        "gates": gates,
    }
    return build(action="netbox_forget", summary=summary, targets=[target],
                 what_not=what_not, nothing_left_out="", confirm=confirm,
                 titles={"program": "What Mercury forgets (nothing is deleted from NetBox)"})


def _on(o: dict, words: str = "on") -> str:
    """The interface an address is on, in brackets after *words*; empty when not known."""
    return f" ({words} {o['interface']})" if o.get("interface") else ""


def _free_lines(d: dict) -> list:
    """Free's writes (C1504), one line each, in the order they are sent: the record's primaries
    cleared, then each delete, then each unassign, each address with the interface it is on."""
    plan, holder = d.get("plan") or {}, d.get("holder") or {}
    updates = plan.get("updates") or []
    lines = [f"update dcim/devices #{holder.get('id')} {holder.get('name', '')}: clears "
             "primary_ip4, primary_ip6"] if updates else []
    lines += [f"delete ipam/ip-addresses #{o['id']} {o['name']}{_on(o)}: tagged nmas-managed "
              "and recorded as created by Mercury" for o in plan.get("deletes") or []]
    lines += [f"unassign ipam/ip-addresses #{o['id']} {o['name']}{_on(o)}: kept in NetBox, "
              "assigned to nothing" for o in updates[1:]]
    return lines


def netbox_free_preview(d: dict, confirm: dict) -> dict:
    """Free <address> from <record>… (C1504), drawn by the component (7.1): the IP addresses a
    Decommissioning NetBox record holds, one of them the management address an import needs,
    freed as Retire frees a record's (`retire.free_netbox_addresses`): its primaries cleared,
    Mercury's deleted, the rest unassigned and kept. *d* is `netbox_ops.dry_run`'s ``free``."""
    holder, plan = d.get("holder") or {}, d.get("plan") or {}
    name, hid = holder.get("name") or "the record", holder.get("id")
    address, device = d.get("address") or "the address", d.get("device") or ""
    deletes, unassigns = plan.get("deletes") or [], (plan.get("updates") or [])[1:]
    minutes = max(1, round((d.get("expires_in") or 300) / 60))
    summary = (f"Free {address} from {name} (NetBox device {hid}, Decommissioning), a record "
               "retired before Retire freed its addresses: clear its primary addresses, delete "
               f"{W.counted(len(deletes), 'address', 'addresses')} Mercury created on it and unassign {len(unassigns)}"
               f", so {'the import of ' + device if device else 'an import'} can be given "
               f"{address}.")
    what_not = [
        {"target": name, "kind": "record_kept", "lines": [],
         "text": f"{name} itself is kept, Decommissioning, with its name and history: only its "
                 "IP addresses leave it."},
        {"target": name, "kind": "survives", "lines": [],
         "text": "Where the data survives: each unassigned address stays in NetBox's IPAM, "
                 "assigned to nothing, and its before (the interface it was on) is in Mercury's "
                 "modification record "
                 f"({_kept_in('netbox_modified', 'netbox_modified.json')}). Only an "
                 "address Mercury created "
                 "(tagged nmas-managed AND in its created-object record) is deleted; this "
                 "card's record keeps each one and the interface it was on."},
        {"target": name, "kind": "not_import", "lines": [],
         "text": ("The import is not run: preview the import of " + device + " again after "
                  "this, and confirm it there.") if device else
                 "The import is not run: preview it again after this, and confirm it there."},
        {"target": name, "kind": "others", "lines": [],
         "text": "No other record's addresses are touched, and no working record's ever: a "
                 "record that is not Decommissioning is refused at the confirm."},
        {"target": name, "kind": "no_device", "lines": [],
         "text": "No device is reached and nothing in git changes."},
    ]
    gates = [
        gate("the record holding the address, read", "pass",
             f"{name} (NetBox device {hid}) is Decommissioning and holds {address}"),
        _writes_gate(d.get("writes_allowed")),
        gate("NetBox unchanged since this preview", "at_apply",
             f"the record is read again when you confirm: if it is no longer Decommissioning, "
             f"no longer holds {address}, or its addresses changed, nothing is written and you "
             "are asked to preview again"),
        gate("no other NetBox write holds this network", "at_apply",
             "an import or removal running for it refuses this, naming who"),
        gate("a one-shot confirmation", "at_apply",
             f"valid {W.counted(minutes, 'minute')}, once, for this plan only"),
    ]
    target = {
        "name": name, "state": "ready", "selectable": True,
        "program": {"lines": _free_lines(d), "dangerous": [], "authorised": [],
                    "authorisation_error": "", "notes": [],
                    "caption": "What will be written to NetBox",
                    "unit": "write(s) to NetBox",
                    "none": "Nothing: the record holds no address."},
        "operands": [
            {"name": "Record", "value": f"{name} (NetBox device {hid})"},
            {"name": "Status", "value": "Decommissioning"},
            {"name": "Address", "value": address},
            {"name": "Deletes", "value": str(len(deletes))},
            {"name": "Unassigns", "value": str(len(unassigns))},
            {"name": "Plan hash", "value": (d.get("plan_hash") or "")[:16]},
        ],
        "gates": gates,
    }
    return build(action="netbox_free", summary=summary, targets=[target], what_not=what_not,
                 nothing_left_out="", confirm=confirm,
                 titles={"program": "What will be written to NetBox"})


def netbox_free_result(row: dict, record_status: dict = None) -> dict:
    """Free (C1504), drawn by the result component (7.1) from the job's record of it
    (`netbox_jobs.free`): each address deleted or unassigned, and what NetBox held on the
    record when it was read back. Success only when the read-back found none."""
    holder = row.get("holder") or {}
    name = holder.get("name") or "the record"
    address = row.get("address") or "the address"
    deleted, unassigned = row.get("deleted") or [], row.get("unassigned") or []
    left = row.get("left")

    def on(o):
        return _on(o, "was on")
    # The result component draws the summary and what did not happen, so the summary names
    # each address written (the card's only place for them).
    wrote = "; ".join(filter(None, [
        ("deleted " + ", ".join(o["address"] for o in deleted)) if deleted else "",
        ("unassigned " + ", ".join(o["address"] for o in unassigned) + ", kept in NetBox")
        if unassigned else ""])) or "nothing written to an address"
    if row.get("ok"):
        level = "success"
        summary = (f"{address} is free: {name} read back holding no IP address ({wrote}). "
                   "Preview the import again to give it to "
                   + (row.get("device") or "the device") + ".")
    else:
        level = "partial" if (deleted or unassigned) else "failed"
        summary = (f"{address} was not freed from {name}: {row.get('error') or 'no reason'} "
                   f"({wrote}).")
    did_not = [{"target": name, "kind": "record_kept", "lines": [],
                "text": f"{name} itself was kept, Decommissioning, with its name and history."},
               {"target": name, "kind": "not_import", "lines": [],
                "text": "The import was not run: preview it again, and confirm it there."}]
    if left:
        did_not.append({"target": name, "kind": "left",
                        "text": f"Still on {name} when NetBox was read back:", "lines": left})
    target = {"name": name,
              "outcome": {"success": "deployed"}.get(level, level),
              "words": {"success": "freed", "partial": "partly freed",
                        "failed": "not freed"}[level],
              "sent": {"lines": ([f"deleted {o['address']}{on(o)}" for o in deleted]
                                 + [f"unassigned {o['address']}{on(o)}" for o in unassigned]),
                       "program_hash": "", "caption": "What was written to NetBox",
                       "none": "No address was deleted or unassigned."},
              "checks": {"ran": left is not None, "ok": left == [],
                         "statements": [f"{name} read back holding "
                                        + (", ".join(left) if left else "no IP address")]
                         if left is not None else [],
                         "why": "NetBox could not be read back"}}
    rs = record_status or {"ok": True}
    statement = (f"Recorded {row.get('at', '?')} by {row.get('actor') or 'an unrecorded actor'} "
                 "in this card's record (the NetBox job), each address with the interface it "
                 "was on; the record's and each unassigned address's before in Mercury's "
                 "modification record; NetBox's changelog holds each write."
                 if rs.get("ok") else
                 f"THE JOB RECORD WAS NOT WRITTEN: {rs.get('error') or 'no reason'}. The writes "
                 "happened; the modification record and NetBox's changelog hold them.")
    return build_result(
        action="netbox_free", level=level, summary=summary, targets=[target], did_not=did_not,
        nothing_left_out="",
        record={"commit": "", "tags": [], "baseline": "", "statement": statement,
                "written": _record_written(record_status)},
        not_watched="NetBox is read back once, here; nothing watches the record afterwards.",
        titles={"sent": "What was written to NetBox", "checks": "What NetBox held after"})


def _status_words(value: str) -> str:
    from modules.netbox_ops import STATUSES

    return STATUSES.get(value or "", value or "no status")


def netbox_status_preview(d: dict, confirm: dict) -> dict:
    """Set status (C4422), drawn by the component (7.1): one NetBox device record's status, from
    what NetBox holds now to the status chosen. *d* is `netbox_ops.dry_run`'s ``status``."""
    rec, device = d.get("record") or {}, d.get("device") or "the device"
    rid, was, to = rec.get("id"), _status_words(rec.get("status")), _status_words(d.get("status"))
    minutes = max(1, round((d.get("expires_in") or 300) / 60))
    summary = f"Set {device}'s NetBox status from {was} to {to} (NetBox device {rid})."
    what_not = [
        {"target": device, "kind": "status_only", "lines": [],
         "text": "Only the record's status changes: its name, interfaces, addresses, cables and "
                 "every other field are left as NetBox holds them."},
        {"target": device, "kind": "survives", "lines": [],
         "text": f"Where the data survives: the status before ({was}) is in Mercury's "
                 "modification record "
                 f"({_kept_in('netbox_modified', 'netbox_modified.json')}) and NetBox's "
                 "changelog."},
        {"target": device, "kind": "no_device", "lines": [],
         "text": "No device is reached, nothing in git changes, and Mercury's own view of the "
                 "device (its inventory, intent and monitoring) is unchanged."},
    ]
    gates = [
        gate("the device's NetBox record, read", "pass",
             f"NetBox device {rid} is named {device}, its status {was}"),
        _writes_gate(d.get("writes_allowed")),
        gate("NetBox unchanged since this preview", "at_apply",
             f"the record is read again when you confirm: if its status is no longer {was}, "
             "nothing is written and you are asked to preview again"),
        gate("no other NetBox write holds this network", "at_apply",
             "an import or removal running for it refuses this, naming who"),
        gate("a one-shot confirmation", "at_apply",
             f"valid {W.counted(minutes, 'minute')}, once, for this plan only"),
    ]
    target = {
        "name": device, "state": "ready", "selectable": True,
        "program": {"lines": [f"update dcim/devices #{rid} {device}: status {rec.get('status')}"
                              f" -> {d.get('status')}"],
                    "dangerous": [], "authorised": [], "authorisation_error": "", "notes": [],
                    "caption": "What will be written to NetBox", "unit": "write(s) to NetBox",
                    "none": "Nothing."},
        "operands": [{"name": "Record", "value": f"{device} (NetBox device {rid})"},
                     {"name": "Status now", "value": was}, {"name": "Status set", "value": to},
                     {"name": "Plan hash", "value": (d.get("plan_hash") or "")[:16]}],
        "gates": gates,
    }
    return build(action="netbox_status", summary=summary, targets=[target], what_not=what_not,
                 nothing_left_out="", confirm=confirm,
                 titles={"program": "What will be written to NetBox"})


def netbox_status_result(row: dict, record_status: dict = None) -> dict:
    """Set status (C4422), drawn by the result component (7.1) from the job's record of it
    (`netbox_jobs.set_status`): the status written and the status NetBox read back. Success
    only when the read-back holds the status set."""
    device = row.get("device") or "the device"
    rid = (row.get("record") or {}).get("id")
    was, to, now = (_status_words(row.get("from")), _status_words(row.get("to")),
                    row.get("now"))
    if row.get("ok"):
        level = "success"
        summary = f"{device}'s NetBox status is {to} (was {was}), read back from NetBox."
    else:
        level = "failed"
        summary = (f"{device}'s NetBox status was not set to {to}: "
                   f"{row.get('error') or 'no reason'}.")
    target = {"name": device, "outcome": {"success": "deployed"}.get(level, level),
              "words": {"success": "set", "failed": "not set"}[level],
              "sent": {"lines": [f"update dcim/devices #{rid} {device}: status "
                                 f"{row.get('from')} -> {row.get('to')}"],
                       "program_hash": "", "caption": "What was written to NetBox",
                       "none": "Nothing was written."},
              "checks": {"ran": now is not None, "ok": now == row.get("to"),
                         "statements": [f"NetBox device {rid} read back {_status_words(now)}"]
                         if now is not None else [],
                         "why": "NetBox could not be read back"}}
    rs = record_status or {"ok": True}
    statement = (f"Recorded {row.get('at', '?')} by {row.get('actor') or 'an unrecorded actor'} "
                 "in this card's record (the NetBox job); the status before in Mercury's "
                 "modification record; NetBox's changelog holds the write."
                 if rs.get("ok") else
                 f"THE JOB RECORD WAS NOT WRITTEN: {rs.get('error') or 'no reason'}. The write "
                 "happened; the modification record and NetBox's changelog hold it.")
    return build_result(
        action="netbox_status", level=level, summary=summary, targets=[target],
        did_not=[{"target": device, "kind": "status_only", "lines": [],
                  "text": "Only the record's status was written; no device was reached."}],
        nothing_left_out="",
        record={"commit": "", "tags": [], "baseline": "", "statement": statement,
                "written": _record_written(record_status)},
        not_watched="NetBox is read back once, here; nothing watches the record afterwards.",
        titles={"sent": "What was written to NetBox", "checks": "What NetBox held after"})


def _management_words(value: str) -> str:
    from modules.netbox_ops import MANAGEMENT

    return MANAGEMENT.get(value or "", value or "unknown")


def netbox_management_preview(d: dict, confirm: dict) -> dict:
    """Set management (C2617), drawn by the component (7.1): one device's observe-only mark in
    NetBox, from what holds now to the one chosen, and what Mercury may do with the device
    after. *d* is `netbox_ops.dry_run`'s ``management``."""
    from modules.inventory.management import FROM_ASSIGNED, KEY_WORDS, OBSERVE

    rec, device = d.get("record") or {}, d.get("device") or "the device"
    rid, to = rec.get("id"), _management_words(d.get("status"))
    was = _management_words(rec.get("status"))
    minutes = max(1, round((d.get("expires_in") or 300) / 60))
    others = list(d.get("others") or [])
    after = (f"Mercury then reads {device}, captures it and reports its drift, and refuses every "
             "change to it: a deploy, a restore, self-healing, a reload."
             if d.get("status") == OBSERVE else
             f"Mercury may then change {device}: a deploy, a restore or a reload a person "
             "confirms, and self-healing as its network's policy allows.")
    what_not = [
        {"target": device, "kind": "in_force", "lines": [], "text": after},
        {"target": device, "kind": "status_only", "lines": [],
         "text": "Only this mark changes, in the record's own local config context data: "
                 + (f"what else that holds ({', '.join(others)}) is sent back as it is"
                    if others else "it holds nothing else")
                 + ", and every other field is left as NetBox holds it."},
        {"target": device, "kind": "survives", "lines": [],
         "text": "Where the data survives: the local config context data before is in Mercury's "
                 "modification record "
                 f"({_kept_in('netbox_modified', 'netbox_modified.json')}) and NetBox's "
                 "changelog."},
        {"target": device, "kind": "no_device", "lines": [],
         "text": "No device is reached and nothing in git changes."},
    ]
    if rec.get("from") == FROM_ASSIGNED:
        what_not.insert(1, {
            "target": device, "kind": "overrides", "lines": [],
            "text": f"{was} comes from {FROM_ASSIGNED}. The device's own mark wins over it, "
                    "for this device alone."})
    gates = [
        gate("the device's NetBox record, read", "pass",
             f"NetBox device {rid} is named {device}; {was}: {rec.get('from')}"),
        _writes_gate(d.get("writes_allowed")),
        gate("NetBox unchanged since this preview", "at_apply",
             "the record is read again when you confirm: if its mark or its local config "
             "context data changed, nothing is written and you are asked to preview again"),
        gate("no other NetBox write holds this network", "at_apply",
             "an import or removal running for it refuses this, naming who"),
        gate("a one-shot confirmation", "at_apply",
             f"valid {W.counted(minutes, 'minute')}, once, for this plan only"),
    ]
    target = {
        "name": device, "state": "ready", "selectable": True,
        "program": {"lines": [f"update dcim/devices #{rid} {device}: local config context data, "
                              f"{KEY_WORDS} {rec.get('status')} -> {d.get('status')}"],
                    "dangerous": [], "authorised": [], "authorisation_error": "", "notes": [],
                    "caption": "What will be written to NetBox", "unit": "write(s) to NetBox",
                    "none": "Nothing."},
        "operands": [{"name": "Record", "value": f"{device} (NetBox device {rid})"},
                     {"name": "Management now", "value": was},
                     {"name": "Management set", "value": to},
                     {"name": "Plan hash", "value": (d.get("plan_hash") or "")[:16]}],
        "gates": gates,
    }
    return build(action="netbox_management",
                 summary=f"Set {device} from {was} to {to} in NetBox (device {rid}).",
                 targets=[target], what_not=what_not, nothing_left_out="", confirm=confirm,
                 titles={"program": "What will be written to NetBox"})


def netbox_management_result(row: dict, record_status: dict = None) -> dict:
    """Set management (C2617), drawn by the result component (7.1) from the job's record of it.
    Success only when NetBox read back the mark set and Mercury's inventory holds it."""
    from modules.inventory.management import KEY_WORDS

    device = row.get("device") or "the device"
    rid = (row.get("record") or {}).get("id")
    was, to = _management_words(row.get("from")), _management_words(row.get("to"))
    now, held = row.get("now"), row.get("in_force") or ""
    if row.get("ok"):
        level, summary = "success", (f"{device} is {to} (was {was}), read back from NetBox and "
                                     "in force in Mercury.")
    else:
        level = "partial" if now == row.get("to") else "failed"
        summary = (f"{device} was set to {to} in NetBox, but " if level == "partial" else
                   f"{device} was not set to {to}: ") + f"{row.get('error') or 'no reason'}."
    said = [f"NetBox device {rid} read back {_management_words(now)}"] if now is not None else []
    if said:
        said.append(f"Mercury's inventory holds {_management_words(held)}" if held else
                    "Mercury's inventory does not hold it yet")
    target = {"name": device, "outcome": {"success": "deployed"}.get(level, level),
              "words": {"success": "set", "partial": "set, not in force yet",
                        "failed": "not set"}[level],
              "sent": {"lines": [f"update dcim/devices #{rid} {device}: local config context "
                                 f"data, {KEY_WORDS} {row.get('from')} -> {row.get('to')}"],
                       "program_hash": "", "caption": "What was written to NetBox",
                       "none": "Nothing was written."},
              "checks": {"ran": now is not None, "ok": bool(row.get("ok")), "statements": said,
                         "why": "NetBox could not be read back"}}
    rs = record_status or {"ok": True}
    statement = (f"Recorded {row.get('at', '?')} by {row.get('actor') or 'an unrecorded actor'} "
                 "in this card's record (the NetBox job); the local config context data before "
                 "in Mercury's modification record; NetBox's changelog holds the write."
                 if rs.get("ok") else
                 f"THE JOB RECORD WAS NOT WRITTEN: {rs.get('error') or 'no reason'}. The write "
                 "happened; the modification record and NetBox's changelog hold it.")
    return build_result(
        action="netbox_management", level=level, summary=summary, targets=[target],
        did_not=[{"target": device, "kind": "status_only", "lines": [],
                  "text": "Only the record's management mark was written; no device was "
                          "reached."}],
        nothing_left_out="",
        record={"commit": "", "tags": [], "baseline": "", "statement": statement,
                "written": _record_written(record_status)},
        not_watched="NetBox is read back once, here; the inventory reads the mark again on its "
                    "own interval.",
        titles={"sent": "What was written to NetBox", "checks": "What holds after"})


def _nb_planned_preview(action: str, d: dict, confirm: dict, *, summary: str, lines: list,
                        operands: list, read: list, kept: list) -> dict:
    """The preview of something planned in NetBox (an address, C1634; a device's record,
    C2527): *lines* the writes, *read* what was read and passed, *kept* what is left alone."""
    device = d.get("device") or "the device"
    minutes = max(1, round((d.get("expires_in") or 300) / 60))
    target = {
        "name": device, "state": "ready", "selectable": True,
        "program": {"lines": lines, "dangerous": [], "authorised": [],
                    "authorisation_error": "", "notes": [],
                    "caption": "What will be written to NetBox", "unit": "write(s) to NetBox",
                    "none": "Nothing."},
        "operands": [{"name": n, "value": v} for n, v in operands]
        + [{"name": "Plan hash", "value": (d.get("plan_hash") or "")[:16]}],
        "gates": [gate(name, "pass", words) for name, words in read] + [
            _writes_gate(d.get("writes_allowed")),
            gate("NetBox unchanged since this preview", "at_apply",
                 "what this needs is read again when you confirm: if what would be written "
                 "changed, nothing is written and you are asked to preview again"),
            gate("no other NetBox write holds this network", "at_apply",
                 "an import or removal running for it refuses this, naming who"),
            gate("a one-shot confirmation", "at_apply",
                 f"valid {W.counted(minutes, 'minute')}, once, for this plan only")],
    }
    return build(action=action, summary=summary, targets=[target],
                 what_not=[{"target": device, "kind": "kept", "lines": [], "text": w}
                           for w in ["No device is reached and nothing in git changes.", *kept,
                                     "What is created is tagged and recorded as Mercury's; "
                                     "what is changed keeps its before in Mercury's "
                                     "modification record."]],
                 nothing_left_out="", confirm=confirm,
                 titles={"program": "What will be written to NetBox"})


def _nb_address_lines(plan: dict, device: str, cidr: str, iface: str, family) -> list:
    """The lines of an address planned on *device*'s *iface* (C1634, C2527), from the write's
    own dry run: the interface, the address, and the record's primary."""
    lines = []
    for c in plan.get("creates") or []:
        if c.get("endpoint") == "ipam/ip-addresses":
            lines.append(f"create ipam/ip-addresses: {cidr} on {device} {iface}, active")
        elif c.get("endpoint") == "dcim/interfaces":
            lines.append(f"create dcim/interfaces: {iface} on {device}")
    for u in plan.get("updates") or []:
        # A record made by the same confirm has no id yet.
        which = f" #{u['id']}" if str(u.get("id") or "").isdigit() else ""
        lines.append(f"update ipam/ip-addresses{which} {cidr}: assigned to {device} {iface}"
                     if u.get("endpoint") == "ipam/ip-addresses" else
                     f"update dcim/devices{which} {device}: primary IPv{family} address none -> "
                     f"{cidr}")
    return lines


def _nb_planned_result(action: str, row: dict, record_status, *, done: str, not_done: str,
                       read_back: str, then: str,
                       again: str = "Preview it again to finish it.") -> dict:
    """The result of something planned in NetBox: each write that landed and what NetBox read
    back (*read_back*); *again* is how one that stopped part-way is finished. Success only when that is what was planned; partial when something was
    written and it is not."""
    device, now = row.get("device") or "the device", row.get("now")
    wrote = list(row.get("wrote") or [])
    if row.get("ok"):
        level, summary = "success", f"{done}, read back. Written: {'; '.join(wrote)}."
    else:
        level = "partial" if wrote else "failed"
        summary = (not_done
                   + (f" yet, and part of it was written ({'; '.join(wrote)})" if wrote else "")
                   + f": {row.get('error') or 'no reason'}."
                   + (f" {again}" if wrote else ""))
    target = {"name": device, "outcome": {"success": "deployed"}.get(level, level),
              "words": {"success": "planned", "partial": "partly planned",
                        "failed": "not planned"}[level],
              "sent": {"lines": wrote, "program_hash": "",
                       "caption": "What was written to NetBox", "none": "Nothing was written."},
              "checks": {"ran": now is not None, "ok": now == row.get("to"),
                         "statements": [read_back] if now is not None else [],
                         "why": "NetBox could not be read back"}}
    rs = record_status or {"ok": True}
    statement = (f"Recorded {row.get('at', '?')} by {row.get('actor') or 'an unrecorded actor'} "
                 "in this card's record (the NetBox job); each object created is in Mercury's "
                 "created record; NetBox's changelog holds the writes."
                 if rs.get("ok") else
                 f"THE JOB RECORD WAS NOT WRITTEN: {rs.get('error') or 'no reason'}. The writes "
                 "happened; Mercury's created record and NetBox's changelog hold them.")
    return build_result(
        action=action, level=level, summary=summary, targets=[target],
        did_not=[{"target": device, "kind": "no_device", "lines": [], "text": then}],
        nothing_left_out="",
        record={"commit": "", "tags": [], "baseline": "", "statement": statement,
                "written": _record_written(record_status)},
        not_watched="NetBox is read back once, here; nothing watches the record afterwards.",
        titles={"sent": "What was written to NetBox", "checks": "What NetBox held after"})


def netbox_address_preview(d: dict, confirm: dict) -> dict:
    """Plan an address (C1634), drawn by the component (7.1): a Planned record's management
    address, every object NetBox will hold and the record's primary, from the write's own dry
    run. *d* is `netbox_ops.dry_run`'s ``address``."""
    rec, device = d.get("record") or {}, d.get("device") or "the device"
    rid, cidr, iface = rec.get("id"), d.get("status"), d.get("interface")
    plan, family, held = d.get("plan") or {}, d.get("family"), d.get("held") or {}
    lines = _nb_address_lines(plan, device, cidr, iface, family)
    return _nb_planned_preview(
        "netbox_address", d, confirm, lines=lines,
        summary=f"Plan {cidr} on {device} {iface} as its management address in NetBox (device "
                f"{rid}).",
        operands=[("Record", f"{device} (NetBox device {rid})"), ("Address", cidr),
                  ("Interface", iface)],
        read=[("the device's NetBox record, read",
               f"NetBox device {rid} is named {device}, Planned, with no primary IPv{family} "
               "address"),
              ("the address is free in NetBox",
               f"address {held.get('id')} holds {cidr}"
               + (" unassigned, and is used" if not held.get("held") else f" on {device} already")
               if held else f"NetBox holds no object at {cidr}")],
        kept=["This is the record's plan, which onboarding reads its address from.",
              f"{device}'s other fields, its cables and any interface it has already are left "
              "as NetBox holds them; its status stays Planned."])


def netbox_address_result(row: dict, record_status: dict = None) -> dict:
    """Plan an address (C1634), drawn by the result component (7.1) from the job's record of
    it."""
    device = row.get("device") or "the device"
    rid, to = (row.get("record") or {}).get("id"), row.get("to")
    return _nb_planned_result(
        "netbox_address", row, record_status,
        done=f"{to} is {device}'s management address in NetBox, on {row.get('interface')}",
        not_done=f"{to} is not {device}'s management address in NetBox",
        read_back=f"NetBox device {rid} read back with {row.get('now') or 'no address'} as its "
                  "primary",
        then="No device was reached, and nothing was onboarded: review the onboarding again.")


def netbox_device_preview(d: dict, confirm: dict) -> dict:
    """Plan a device (C2527), drawn by the component (7.1): a device's Planned record and each
    object it needs that NetBox does not hold, from the write's own dry run. *d* is
    `netbox_ops.dry_run`'s ``device``."""
    device, f = d.get("device") or "the device", d.get("fields") or {}
    made = [c for c in (d.get("plan") or {}).get("creates") or []
            if c.get("endpoint") not in ("dcim/devices", "dcim/interfaces",
                                         "ipam/ip-addresses")]
    address = d.get("address") or {}
    cidr, iface = address.get("status"), address.get("interface")
    words = (f"{f.get('role')}, {f.get('manufacturer')} {f.get('model')}, at {f.get('site')}, "
             f"platform {f.get('platform') or 'not known'}, Planned")
    return _nb_planned_preview(
        "netbox_device", d, confirm,
        lines=[f"create {c.get('endpoint')}: {c.get('name') or f.get('model')}" for c in made]
        + [f"create dcim/devices: {device} ({words})"]
        + _nb_address_lines(d.get("plan") or {}, device, cidr, iface, address.get("family")),
        summary=f"Plan {device} in NetBox: {words}"
                + (f", with {cidr} on {iface} as its management address." if cidr else "."),
        operands=[("Name", device), ("Site", f.get("site")), ("Role", f.get("role")),
                  ("Type", f"{f.get('manufacturer')} {f.get('model')}"),
                  ("Platform", f.get("platform") or "not known"),
                  ("Management address", f"{cidr} on {iface}" if cidr else "none yet")],
        read=[("the name is free in NetBox", f"NetBox holds no device named {device}"),
              ("its site, role and type, read",
               f"{len(made)} of what it needs is not in NetBox and is made with it" if made
               else "NetBox holds each of them already")]
        + ([("the address is free in NetBox", f"nothing holds {cidr}")] if cidr else []),
        kept=["The record is a plan: the device is not onboarded, and no configuration of it is "
              "kept.",
              "No cable is planned with it." if cidr else
              "No address, interface or cable is planned with it: a network whose inventory is "
              "NetBox shows the device only once it has an address."])


def netbox_device_result(row: dict, record_status: dict = None) -> dict:
    """Plan a device (C2527), drawn by the result component (7.1) from the job's record of
    it."""
    device = row.get("device") or "the device"
    rid, cidr = (row.get("record") or {}).get("id"), (row.get("fields") or {}).get("address")
    return _nb_planned_result(
        "netbox_device", row, record_status,
        done=f"{device} is Planned in NetBox (device {rid})",
        not_done=f"{device} is not in NetBox" if not rid else
        f"{device} is Planned in NetBox (device {rid}), and {cidr} is not its address",
        **({"again": "Plan its address… finishes it."} if rid and cidr else {}),
        read_back=f"NetBox read back {device}, {row.get('now')}" if row.get("now")
        else f"NetBox holds no device named {device}",
        then=f"{device} was not reached and is not onboarded."
             + {True: f" {row.get('list')}'s inventory, read again from NetBox, holds it.",
                False: f" {row.get('list')}'s inventory, read again from NetBox, does not hold "
                       "it: it lists a device with a management address that its filter takes."
                }.get(row.get("in_inventory"), ""))


#: What phase 1 of onboarding creates, per completed step, in words (C86).
_ONBOARD_STEP_WORDS = {
    "credentials": "the bootstrap credential, staged in the credential store for this device",
    "commit": "the device's identity and committed intent, in one commit",
    "reserve": "the Kea reservation that gives the device its address",
    "render": "the bootstrap config, downloadable from the device's pending row",
}


def onboard_create_result(run: dict, plan) -> dict:
    """Onboarding's Create, drawn by the result component (7.1, C86).

    Create is PHASE 1: it touches no device, and the device it leaves is
    PENDING (in the manifest and in git, not in the inventory, never
    reached). The toast it replaces said "Device onboarded.", the outcome of
    phase 2. So a complete phase 1 is "Partly done", never green: what the
    operator asked for is an onboarded device, and that needs the device
    booted and Verify pressed.
    """
    host = getattr(plan, "hostname", "") or "the device"
    completed = list(run.get("completed") or [])
    failed_at = run.get("failed_at") or ""
    commit = run.get("commit") or ""
    source = getattr(plan, "address_source", "static") or "static"
    # ZTP's reservation record, in the Kea owner's repository (C1243): None where no record was
    # taken (no reservation step, or it failed before writing).
    kept = run.get("reserve_record")
    kea_owner = (kept or {}).get("owner") or "the Kea owner"
    unkept = kept is not None and not kept.get("ok")
    lines = []
    for step in completed:
        words = _ONBOARD_STEP_WORDS.get(step, step)
        if step == "commit" and commit:
            words += f" ({commit[:12]})"
        if step == "reserve":
            # The address the step reserved (C1441: a ZTP plan has no management address until
            # the device answers, so `mgmt_ip` drew "?" beside a row naming the address).
            where = (getattr(plan, "reservation_address", "") or getattr(plan, "mgmt_ip", "")
                     or "?")
            words += f" ({getattr(plan, 'mgmt_mac', '') or '?'} -> {where})"
            if (kept or {}).get("commit"):
                words += f", recorded in {kea_owner}'s repository ({kept['commit'][:12]})"
        lines.append(f"{step}: {words}")
    from modules.nsot.ztp import ZTP_CONSOLE

    if run.get("ok"):
        level = "partial"
        outcome, words = "pending", "created, and PENDING: not reached, not onboarded"
        summary = (f"{host} is created and PENDING, not onboarded: nothing has reached it. "
                   + ("Next: kick-start it through its console (the kick-start types its "
                      "static address, reads it back and copies its bootstrap)"
                      if source == ZTP_CONSOLE else
                      "Next: boot it with its bootstrap config"
                      + (" (it fetches its config over ZTP)" if source == "ztp" else ""))
                   + ", then press Verify on its pending row. Verify is phase 2, and "
                     "only a device the tool has REACHED is onboarded.")
    else:
        level = "failed"
        outcome, words = "failed", f"not created: stopped at {failed_at or 'an unnamed step'}"
        summary = (f"{host} was not created: onboarding stopped at "
                   f"{failed_at or 'an unnamed step'}. "
                   + ("What it had already written is listed below; Abandon removes it."
                      if completed else "Nothing was written."))
    did_not = []
    if not run.get("ok") or failed_at:
        did_not.append({"target": host, "kind": failed_at or "failed",
                        "text": run.get("reason") or "no reason was reported", "lines": []})
    unkept_words = (f"Kea's reservation is written, and its record was NOT committed in "
                    f"{kea_owner}'s repository: {(kept or {}).get('error') or 'no reason'}. "
                    "Nothing was undone; the next ZTP reservation change on that Kea commits "
                    "the whole fragment as its record.")
    if unkept:
        did_not.append({"target": host, "kind": "kea_record", "text": unkept_words,
                        "lines": []})
    did_not.append({"target": host, "kind": "phase_two",
                    "text": "Not reached, not in the inventory, not in NetBox: phase 2 "
                            "(Verify) reaches the device, rotates its credential, records "
                            "its first saved config, creates its NetBox record and promotes it.",
                    "lines": []})
    target = {
        "name": host, "outcome": outcome, "words": words, "stage": failed_at,
        "reason": run.get("reason") or "",
        "sent": {"lines": lines, "program_hash": "",
                 "caption": f"{W.counted(len(lines), 'thing')} created, none of them on a device",
                 "none": "Nothing was created." if not lines else ""},
        "checks": {"ran": False,
                   "why": "phase 1 touches no device; phase 2 (Verify) reaches it and "
                          "checks what it finds"},
    }
    statement = (f"Commit {commit[:12]} records {host} as pending." if commit
                 else "No commit was made.") + " Onboarding takes no fleet snapshot."
    if (kept or {}).get("commit"):
        statement += (f" Its Kea reservation is recorded in {kea_owner}'s repository, commit "
                      f"{kept['commit'][:12]}.")
    elif unkept:
        statement += " " + unkept_words
    # C1178: Create's run record (`routes.onboard._record_create`), said either way.
    ran = run.get("run_record")
    if ran is not None and ran.get("ok"):
        statement += " Its run is recorded in the onboarding runs, which History reads."
    elif ran is not None:
        did_not.append({"target": host, "kind": "run_record", "lines": [],
                        "text": f"Its run was NOT recorded in the onboarding runs: "
                                f"{ran.get('error') or 'no reason'}. History will not list "
                                "it; what it wrote stands."})
    return build_result(
        action="onboard", level=level, summary=summary, targets=[target],
        did_not=did_not, nothing_left_out="",
        record={"commit": commit, "tags": [], "baseline": "", "statement": statement,
                **({"written": False} if unkept else {})},
        not_watched=("Nothing watches a pending device but its pending row: it has not "
                     "been reached, so no heartbeat or drift check covers it yet."),
        titles={"sent": "What was created (on no device)",
                "checks": "What was checked on the device"})


def _record_written(record_status: dict = None) -> bool:
    """Whether the operation's own record was written (``{"ok", "error"}`` from the recorder;
    None when the result is read back from a row already recorded). `build_result` lowers a
    result whose record was not written, and the result component draws why (C1221, C1222)."""
    return bool((record_status or {"ok": True}).get("ok"))


def _run_record_statement(row: dict, rs: dict, tail: str) -> str:
    if not (rs or {"ok": True}).get("ok"):
        return (f"THE RUN RECORD WAS NOT WRITTEN: {(rs or {}).get('error') or 'no reason'}. "
                "The run happened; only this screen shows it.")
    return (f"Recorded {row.get('at', '?')} by {row.get('actor') or 'an unrecorded actor'} in "
            f"the onboarding run record. {tail}")


def onboard_verify_result(row: dict, record_status: dict = None) -> dict:
    """Onboarding's Verify (phase 2), drawn by the result component (7.1),
    from the ROW that records it, so the result at apply and the one read back
    from the pending banner are one computation. It keeps the diagnosis the
    old failure panel drew (`verifyFailureHtml`, removed): "did not answer" is
    never "wrong interface", the causes in the order worth checking, and the
    recovery command. `ok` is every step, promotion last."""
    host = row.get("device") or "the device"
    ip = row.get("mgmt_ip") or "its address"
    steps = row.get("steps") or []
    v = row.get("verify") or {}
    failed = next((st for st in steps if not st.get("ok") and st.get("detail") != "did not run"),
                  None)
    at = (failed or {}).get("step") or ("verify" if not row.get("ok") else "")
    ran = [st["step"] for st in steps if st.get("ok")]
    not_run = [st["step"] for st in steps if st.get("detail") == "did not run"]
    did_not = []
    if row.get("ok"):
        level = "success"
        summary = (f"{host} is onboarded: reached at {ip}, its credential rotated and saved on "
                   "the device, its first saved config recorded, its NetBox record created, and it "
                   "is now in the inventory.")
    elif at == "verify":
        level = "failed"
        summary = (f"{host} did not answer at {ip}: nothing about it has changed, and it is "
                   "still pending. Not answering proves nothing about why; the causes below "
                   "are possibilities, in the order they are worth checking.")
        did_not.append({"target": host, "kind": "did_not_answer", "lines": [],
                        "text": v.get("error") or row.get("reason") or "no reason was reported"})
        causes = v.get("causes") or []
        if causes:
            did_not.append({"target": host, "kind": "causes",
                            "text": "Worth checking, in this order:",
                            "lines": [f"{i}. {c.get('cause', '')}: {c.get('why', '')} "
                                      f"({c.get('where', '')}: {c.get('command', '')})"
                                      for i, c in enumerate(causes, 1)]})
        rec = v.get("recovery") or {}
        if rec.get("available"):
            did_not.append({"target": host, "kind": "recovery",
                            "text": "Locked out? " + (rec.get("note") or ""),
                            "lines": [rec.get("command") or ""]})
        elif rec.get("note"):
            did_not.append({"target": host, "kind": "recovery", "lines": [],
                            "text": rec["note"]})
    else:
        level = "partial" if ran else "failed"
        summary = (f"{host} answered, and phase 2 stopped at {at}: "
                   f"{row.get('reason') or 'no reason was reported'}. It is still PENDING. "
                   f"Steps that ran: {', '.join(ran) or 'none'}. The device may have changed; "
                   "read the steps before trying again.")
    if not row.get("ok") and not_run:
        did_not.append({"target": host, "kind": "not_run",
                        "text": "Did not run, because phase 2 stopped first:",
                        "lines": not_run})
    lines = [f"{st.get('step')}: " + ("done" if st.get("ok") else
                                      "did not run" if st.get("detail") == "did not run"
                                      else "FAILED")
             + (f" ({st['detail']})" if st.get("detail") and st.get("detail") != "did not run"
                else "") for st in steps]
    answered = v.get("state") == "answered" or bool(ran)
    target = {
        "name": host, "stage": at, "reason": row.get("reason") or "",
        "outcome": "deployed" if row.get("ok") else ("partial" if level == "partial" else "failed"),
        "words": "onboarded" if row.get("ok") else f"stopped at {at}",
        "sent": {"lines": lines, "program_hash": "",
                 "caption": "The steps phase 2 ran, in order. Rotate and persist change the "
                            "device; the rest read it or write the record",
                 "none": "No step ran."},
        "checks": {"ran": True, "ok": answered, "words": ["answered", "did not answer"],
                   "statements": [f"reaching the device IS the verification: {host} "
                                  + (f"answered at {ip}" if answered else f"did not answer at {ip}")
                                  + (f" with the {v['credential_source']} credential"
                                     if v.get("credential_source") else "")]},
    }
    # A promoted device with no golden commit of this run's own is not
    # "pending": its golden step found the golden already committed (R1,
    # 2026-09-28: the rotation had committed it first, C147). Said as that,
    # never as the pending sentence, which contradicted the summary above it.
    if row.get("ok") and row.get("golden_commit"):
        tail = (f"Its first saved config is commit {row['golden_commit'][:12]}; its history is "
                "the saved config history, and it is in the inventory.")
    elif row.get("ok"):
        tail = ("Its saved config step made no commit: the repository already held that "
                "saved config, committed earlier. Its history is the saved config history, and it is "
                "in the inventory.")
    else:
        tail = "The device's pending row shows it until the next run."
    return build_result(
        action="onboard_verify", level=level, summary=summary, targets=[target],
        did_not=did_not, nothing_left_out="Nothing: every step of phase 2 ran.",
        record={"commit": row.get("golden_commit", ""), "tags": [], "baseline": "",
                "statement": _run_record_statement(row, record_status, tail),
                "written": _record_written(record_status)},
        not_watched=("Nothing re-reads the device after promotion except what watches every "
                     "device: drift and heartbeats." if row.get("ok") else
                     "Nothing retries: the device stays pending until Verify is pressed again "
                     "or it is abandoned."),
        titles={"sent": "What phase 2 did", "checks": "Whether the device answered"})


def onboard_abandon_result(row: dict, record_status: dict = None) -> dict:
    """Onboarding's Abandon, drawn by the result component (7.1), from the
    row that records it. The toast it replaces said "abandoned; the name is
    free" and showed nothing it removed. `ok` is every step AND the name
    released, and release re-derives the references itself."""
    host = row.get("device") or "the device"
    steps = row.get("steps") or []
    remaining = row.get("remaining") or []
    done = [st for st in steps if st.get("ok")]
    if row.get("ok"):
        level = "success"
        summary = (f"{host} is abandoned: what its onboarding created is removed, and the name "
                   f"'{row.get('released') or host}' is free.")
    elif not steps:
        level = "failed"
        summary = f"{host} was not abandoned: {row.get('error') or 'no reason was reported'}"
    else:
        level = "partial" if done else "failed"
        # The name is released when nothing references it, whatever else remains (a removed
        # reservation whose record did not commit, C1243): said as it is.
        name = (f"the name '{row['released']}' is free" if row.get("released")
                else "the name is not free")
        summary = (f"{host} was NOT fully abandoned: {W.counted(len(remaining), 'step')} {W.plural(len(remaining), 'remains', 'remain')}, and "
                   f"{name}. " + (row.get("error") or ""))


    def step_words(st: dict) -> str:
        # A step's name in words, as its preview draws it ("host key", never "host_key": C4234).
        return str(st.get("step")).replace("_", " ")
    did_not = []
    if remaining:
        did_not.append({"target": host, "kind": "remaining",
                        "text": "Still there, with how to finish each:",
                        "lines": [f"{step_words(r)}: {r.get('detail')}"
                                  + (f" -- to finish: {r['how_to_finish']}"
                                     if r.get("how_to_finish") else "") for r in remaining]})
    target = {
        "name": host, "reason": row.get("error") or "",
        "outcome": "deployed" if row.get("ok") else ("partial" if level == "partial" else "failed"),
        "words": "abandoned" if row.get("ok") else "not fully abandoned",
        "sent": {"lines": [f"{step_words(st)}: {'done' if st.get('ok') else 'NOT done'}"
                           + (f" ({st['detail']})" if st.get("detail") else "") for st in steps],
                 "program_hash": "",
                 "caption": "What abandon removed, in the reverse of the order onboarding "
                            "created it. Nothing reaches the device",
                 "none": "Nothing was removed."},
        "checks": {"ran": bool(steps), "ok": bool(row.get("released")),
                   "words": ["released", "not released"],
                   "why": "abandon refused before any step",
                   "statements": ["the name is released only when nothing references it, "
                                  "re-derived rather than trusted from the steps above"]},
    }
    return build_result(
        action="onboard_abandon", level=level, summary=summary, targets=[target],
        did_not=did_not, nothing_left_out="Nothing: every step ran and the name is free.",
        record={"commit": "", "tags": [], "baseline": "",
                "statement": _run_record_statement(
                    row, record_status, "The removal of its intent is a commit in the list's "
                                        "repository."),
                "written": _record_written(record_status)},
        not_watched=("Nothing re-reads NetBox, Kea or the credential store after the abandon; "
                     "the steps above are what each answered."),
        titles={"sent": "What abandon did", "checks": "Whether the name was released"})


def onboard_run_result(row: dict, record_status: dict = None) -> dict:
    return (onboard_verify_result if row.get("kind") == "verify"
            else onboard_abandon_result)(row, record_status)


def _nb_skipped(groups) -> list:
    """What an import deliberately did not model (a default route as a
    prefix, the addresses in an excluded VRF), as what-did-not-happen items:
    named per class with its devices and its reason, never a failure and
    never a refusal, and never silent (the operator, 2026-09-28: "5 fewer
    writes" must be explained)."""
    out = []
    for g in groups or []:
        devices = ", ".join(g.get("devices") or []) or "no device named"
        out.append({"target": "this import", "kind": "not_modelled", "lines": [],
                    "text": f"Not imported, on purpose: {g.get('what', '?')} on {devices} "
                            f"({g.get('count', 0)}), because {g.get('why', 'no reason recorded')}."})
    return out


def _nb_cables(by_list) -> list:
    """The import's cables from LLDP (C1344), as what-did-not-happen items: why none was
    planned (the Topology reader's LLDP not read, or stale), and each link NOT made a cable
    with why (a neighbour that is not a managed device is reported, never invented; a link
    only one end reports; an end NetBox does not hold yet). A cable it makes is a create in
    the program above, labelled by its two ends."""
    out = []
    for list_name, c in sorted((by_list or {}).items()):
        if not c:
            continue
        where = f" for {list_name}" if list_name else ""
        if c.get("error"):
            out.append({"target": "this import", "kind": "cables_unread", "lines": [],
                        "text": f"No cable is planned{where}: {c['error']}, so which links both "
                                "ends report is not known now. Each device's interfaces and "
                                "addresses are imported as usual."})
            continue
        lines = [f"{x['a']} {x['port_a']} to {x['b']} {x['port_b']}: {x['why']}"
                 for x in c.get("not_made") or []]
        if lines:
            at = c.get("value_at") or "an unrecorded time"
            out.append({"target": "this import", "kind": "cables_not_made", "lines": lines,
                        "text": f"{W.counted(len(lines), 'LLDP link')}{where} are not made cables, each "
                                f"with why (LLDP as the Topology reader read it at {at})."})
    return out


def netbox_sync_result(summary: dict) -> dict:
    """A NetBox import's outcome as a result (C85, 7.1 step 2).

    The import runs on a thread, so its result is the stored summary, read
    whenever the NetBox page is. C8 put `write_failures`, `partial` and
    `complete` into that summary so a partial import could not read as clean;
    the card read `failed` and drew green, so the fix never reached the
    screen. Here `complete` decides the level, every write that did not land
    is named with its device, and a summary that predates C8's counting says
    what landed is UNKNOWN rather than drawing green."""
    s = summary or {}
    failed = list(s.get("failed") or [])
    partial = list(s.get("partial") or [])
    write_failures = list(s.get("write_failures") or [])
    counted = "complete" in s
    targets, did_not = [], []
    for f in failed:
        name = f.get("hostname") or f.get("name") or "?"
        targets.append({"name": name, "outcome": "failed", "words": "not imported",
                        "sent": {"none": "Nothing was written for this device."},
                        "checks": {"ran": False, "why": "an import writes NetBox and checks no device"}})
        did_not.append({"target": name, "kind": "failed",
                        "text": "Not imported: " + str(f.get("error") or f.get("reason") or "the upsert failed"),
                        "lines": []})
    for name in partial:
        mine = [w for w in write_failures if w.get("device") == name]
        targets.append({"name": name, "outcome": "partial",
                        "words": f"partly written: {W.counted(len(mine), 'write')} did not land",
                        "sent": {"none": "Written to NetBox, except the writes named under what did not happen."},
                        "checks": {"ran": False, "why": "an import writes NetBox and checks no device"}})
        did_not.append({"target": name, "kind": "write_failed",
                        "text": f"{W.counted(len(mine), 'write')} did not land",
                        "lines": [f"{w.get('write', '?')}: {w.get('error', '')}" for w in mine]})
    loose = [w for w in write_failures if not w.get("device")]
    if loose:
        did_not.append({"target": "this import", "kind": "write_failed",
                        "text": f"{W.counted(len(loose), 'write')} with no device did not land",
                        "lines": [f"{w.get('write', '?')}: {w.get('error', '')}" for w in loose]})
    # The import's own refusals (a site it adopted and declined to re-parent,
    # a definition it could not ensure). Collected into the summary "because
    # a refusal nobody reads is the same as no refusal", and drawn nowhere
    # until this (found by the fixture that could finally reach a summary).
    for note in s.get("notes") or []:
        did_not.append({"target": "this import", "kind": "declined", "text": str(note),
                        "lines": []})
    did_not += _nb_skipped(s.get("skipped"))
    if not counted:
        did_not.append({"target": "this import", "kind": "uncounted",
                        "text": "This summary predates the counting of individual writes (C8), so "
                                "what landed is unknown. Import again to find out.",
                        "lines": []})
    total, synced = s.get("total", 0), s.get("synced", 0)
    if not total:
        level = "nothing"
    elif s.get("complete") is True:
        level = "success"
    elif synced == 0:
        level = "failed"
    else:
        level = "partial"
    summary_text = (f"{synced} of {W.counted(total, 'device')} imported into NetBox "
                    f"({s.get('created', 0)} created, {s.get('updated', 0)} updated): "
                    + ("everything landed." if s.get("complete") is True
                       else f"{len(partial)} partly written, {len(failed)} not imported."
                       if counted else "whether every write landed is unknown."))
    return build_result(
        action="netbox_import", level=level, summary=summary_text, targets=targets,
        did_not=did_not, nothing_left_out="Nothing: every write landed.",
        record={"statement": f"Stored as the last import of this list, at "
                             f"{s.get('timestamp') or 'an unrecorded time'}, into region "
                             f"{s.get('region') or '?'}, site {s.get('site') or '?'}."},
        not_watched="Nothing re-reads NetBox after an import to check it against what was "
                    "written; the census and the modification record are the checks that "
                    "exist, and they are run by hand.")



# ---------------------------------------------------------------------------
# Capture (7.1 step 4, register C82 and C89): recording a device's running
# config as its golden is itself an operation, previewed and confirmed. A
# capture BECOMES the golden, so what it is checked against is committed
# INTENT (`intent_match`), and a departure is recorded, marked, and kept out
# of any baseline rather than refused: the record must say what the device
# holds.
# ---------------------------------------------------------------------------

CAPTURE_TITLES = {"program": "What will change in its saved config",
                  "what": "What will be recorded"}
CAPTURE_RESULT_TITLES = {"sent": "What was recorded", "checks": "Checked against committed intent",
                         "happened": "What was recorded"}


def _intent_resolutions(i: dict) -> list:
    from modules.nsot.intent_match import resolutions
    return resolutions(i)


def _intent_sentence(i: dict) -> str:
    from modules.nsot.intent_match import explain
    return explain(i) if i else "not compared"


def _intent_words(i: dict) -> str:
    from modules.nsot.intent_match import words
    return words(i) if i else "not compared"


#: The shrink guard's gate, by name: a card that takes the person's reason knows this one
#: failing gate is answered by the reason (C486).
STRUCTURE_GATE = "structure: no section lost that intent does not explain"


def _structure_gate(structure: dict) -> dict:
    """The shrink guard drawn as a gate (C310): passed when committed intent
    renders the smaller structure, waiting on the person's reason when not."""
    if structure.get("explained"):
        return gate(STRUCTURE_GATE, "pass",
                    f"{structure['lost']}, which is what committed intent renders")
    return gate(STRUCTURE_GATE, "fail",
                f"{structure['lost']}, not explained by committed intent: recorded only "
                "with your reason below")


def _repeats_words(repeats: dict, now: float = None, *, read: bool = True) -> str:
    """C539 (2): "A baseline was taken 2 min ago by X (baseline/…); nothing has changed since:
    another Save All would record the same state." From `routes.golden.last_baseline_if_current`.

    *read*: the caller read every device and none differs from its golden (the capture
    preview). v2's Save plan reads no device (C860), so with ``read=False`` the words claim only
    what it measured: no golden has changed since the baseline, and whether a device has is not
    known there."""
    import time
    from datetime import datetime
    now = time.time() if now is None else now
    try:
        then = datetime.fromisoformat(str(repeats.get("at")).replace("Z", "+00:00")).timestamp()
        mins = max(0, int((now - then) // 60))
        ago = ("just now" if mins < 1 else f"{mins} min ago" if mins < 120
               else f"{mins // 60} h ago" if mins < 2880 else f"{mins // 1440} days ago")
    except (TypeError, ValueError):
        ago = f"at {repeats.get('at') or 'an unrecorded time'}"
    lead = (f"A fleet snapshot was taken {ago} by {repeats.get('actor') or 'someone not recorded'} "
            f"({repeats.get('tag')})")
    if not read:
        return (f"{lead}, and no saved config has changed since. This plan reads no device, so "
                "whether one has changed since is not known here; if none has, this Save "
                "records the same state again.")
    return (f"{lead}; nothing has changed since: every device reads as its "
            "saved config, so another Save all configs would record the same state.")


def capture_preview(entries: list, *, fleet: bool, inventory: list, request=None,
                    not_read: list = None, timing: dict = None, confirm: dict = None,
                    repeats: dict = None) -> dict:
    """*entries*: per device ``{device, read, error, capture_hash, diff,
    changed, intent, platform}`` from reading it now. *not_read*: devices a
    scope left out (they already have a committed golden), named so the
    preview never reads as the whole list. *confirm*: the confirm part,
    decided from the request before the reads ran on their own thread (C188
    step 2); without it, it is decided from *request*."""
    targets, what_not = [], []
    if not_read:
        what_not.append({"target": "devices that already have a saved config", "kind": "scope",
                         "text": (f"{W.counted(len(not_read), 'device')} already have a committed saved config "
                                  f"and are not read or recorded: " + ", ".join(sorted(not_read))
                                  + "."),
                         "lines": []})
    read = [e for e in entries if e.get("read")]
    # C539 (2): a Save All that would repeat the baseline just taken says so first, with when
    # and by whom: only when every device was read and none differs from its golden, and no
    # golden has been committed since that baseline (*repeats*, from the caller).
    if fleet and repeats and entries and len(read) == len(entries) \
            and not any(e.get("changed") for e in read):
        what_not.insert(0, {"target": "this fleet snapshot", "kind": "repeats",
                            "text": _repeats_words(repeats), "lines": []})
    for e in entries:
        name = e["device"]
        intent = e.get("intent") or {}
        if not e.get("read"):
            what_not.append({"target": name, "kind": "unread",
                             "text": "Could not be read, so it is not recorded: "
                                     + (e.get("error") or "no answer"), "lines": []})
        elif intent.get("state") != "match":
            what_not.append({
                "target": name, "kind": "departs_from_intent",
                "text": (_intent_sentence(intent)[0].upper() + _intent_sentence(intent)[1:] + ". "
                         "Recording it makes the saved config a state nobody intended: it will be "
                         "recorded, marked `Intent-Match: no`, and it cannot be part of a fleet snapshot."
                         if intent.get("state") == "differs" else
                         "Cannot be compared with committed intent (" + (intent.get("why") or "?")
                         + "): it will be recorded, marked, and it cannot be part of a fleet snapshot."),
                "lines": list(intent.get("lines") or [])})
        targets.append({
            "name": name,
            "state": ("unread" if not e.get("read") else
                      "capturable" if e.get("changed") else "unchanged"),
            "selectable": bool(e.get("read")) and not e.get("busy"),
            "select_data": {"hash": e.get("capture_hash") or ""},
            "program": {"lines": list(e.get("diff") or []) if e.get("read") else [],
                        # Only comment lines differ from its saved config (C1210): said of
                        # the difference, in the part that carries it to the card.
                        "comment_only": bool(e.get("read") and e.get("comment_only")),
                        # A capture SENDS NOTHING (C127): the diff is what the
                        # golden will become, not a program for the device.
                        "caption": ("The difference between the device now and its saved config. "
                                    "Nothing is sent: confirming records the device as it is"),
                        "unit": "line(s) of difference, none sent",
                        "none": ("Nothing is recorded: it could not be read." if not e.get("read")
                                 else "Unchanged: the device matches its current saved config. Confirming "
                                      "records that it was measured.")},
            "operands": [{"name": "capture hash", "value": e.get("capture_hash") or "none"},
                         {"name": "read in", "value": _read_in_words(timing, name)},
                         {"name": "platform", "value": e.get("platform") or "unknown"},
                         {"name": "committed intent", "value": _intent_sentence(intent),
                          # It decides a fleet capture's outcome: drawn apart,
                          # with its lines and the two ways out, each saying
                          # what it asserts.
                          **({"blocks": "the fleet snapshot",
                              "lines": list(intent.get("lines") or []),
                              "resolutions": _intent_resolutions(intent)}
                             if fleet and e.get("read") and intent.get("state") != "match"
                             else {})}],
            "gates": ([gate("device read", "pass" if e.get("read") else "fail",
                            "" if e.get("read") else (e.get("error") or "no answer")),
                       busy_gate(e)]
                      + ([gate("capture unchanged since this preview", "at_apply",
                               "the device IS re-read at apply, and one that moved is refused")]
                         if e.get("read") else [])
                      + ([_structure_gate(e["structure"])] if e.get("structure") else [])),
            # A shrink committed intent does not explain asks the person for a
            # reason here, recorded on the commit (C310). Never a parameter.
            **({"acknowledge": {
                "prompt": (f"Its structure shrank ({e['structure']['lost']}) and committed "
                           "intent does not explain it. If the device really changed, say why "
                           "(a few words, recorded on the commit as yours)")}}
               if (e.get("structure") or {}) and not e["structure"].get("explained") else {}),
        })
    what_not.append({"target": "the devices", "kind": "scope",
                     "text": "Nothing is sent to any device: a capture reads and records.",
                     "lines": []})
    if fleet:
        reasons = []
        if len(read) < len(inventory):
            reasons.append(f"{W.counted(len(inventory) - len(read), 'inventory device')} could not be read")
        reasons += [f"{e['device']} does not match its committed intent"
                    for e in read if (e.get("intent") or {}).get("state") != "match"]
        what_not.append({"target": "the fleet snapshot", "kind": "baseline",
                         "text": ("No fleet snapshot tag will be taken: " + "; ".join(reasons) + ". A "
                                  "fleet snapshot asserts the network is at its committed intent."
                                  if reasons else
                                  "A fleet snapshot tag is taken only if you confirm EVERY device and "
                                  "each still matches its committed intent at apply."),
                         "lines": []})
    else:
        what_not.append({"target": "the fleet snapshot", "kind": "baseline",
                         "text": "No fleet snapshot tag: capturing part of the fleet never earns one.",
                         "lines": []})
    changed = sum(1 for e in read if e.get("changed"))
    departs = sum(1 for e in read if (e.get("intent") or {}).get("state") != "match")
    confirm = dict(confirm if confirm is not None else confirm_part(request, "approve"))
    # The MODE travels back with the confirm and names the held devices on the
    # in-flight panel ("read for the denial record", never "captured"). It is
    # display only: what the apply does is decided by what it reads.
    confirm["mode"] = "record"
    # WHAT CONFIRMING ACHIEVES, at the confirm (the operator, 2026-09-28): a
    # preview that knows the operation has no effect says so there, and the
    # button says it too, never "Record 9 device(s)" over a save recording none.
    # And a control named for its OUTCOME says the WORK it still does (the
    # operator, the same night): "Record the denial only" was read as "skip
    # the reads", and nine SSH sessions followed.
    still_read = (" Every device is still read at apply: the decision depends on each "
                  "one's state now, and a device that moved since this preview is refused. "
                  "Nothing is sent to any device.")
    reading = f"all {len(read)} devices" if len(read) > 1 else "the device"
    if read and not changed:
        if not fleet:
            confirm.update(may=False, statement=(
                "Nothing to confirm: every selected device matches its saved config, so "
                "nothing would be recorded."))
        elif len(read) == len(inventory) and not departs:
            confirm.update(effect=("No saved config will change: every device matches its saved config. "
                                   "Confirming takes a fleet snapshot at this measured state, and "
                                   "records the decision." + still_read),
                           button=f"Read {reading} and take the fleet snapshot",
                           working=f"Reading {reading} for the fleet snapshot…",
                           mode="baseline_only")
        else:
            blockers = [f"{e['device']} {_intent_sentence(e.get('intent') or {})}"
                        for e in read if (e.get("intent") or {}).get("state") != "match"]
            if len(read) < len(inventory):
                blockers.append(f"{W.counted(len(inventory) - len(read), 'device')} could not be read")
            confirm.update(effect=("Nothing will be recorded as a saved config and no fleet snapshot will be "
                                   "taken: " + "; ".join(blockers) + ". Confirming records only "
                                   "that the fleet was measured and why no fleet snapshot was earned, "
                                   "as a commit that changes nothing." + still_read),
                           button=f"Read {reading} and record the denial only",
                           working=f"Reading {reading} for the denial record…",
                           mode="denial_only")
    return build(
        action="capture",
        summary=(f"Record the running config of {len(read)} of {W.counted(len(entries), 'device')} as "
                 f"their saved configs, in one commit: {changed} differ from their current saved config, "
                 f"{departs} depart from committed intent."
                 + (" " + read_timing_words(timing) if timing else "")),
        targets=targets, what_not=what_not,
        nothing_left_out="Nothing: every device was read and matches its intent.",
        confirm=confirm, titles=CAPTURE_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "You are confirming these captures. Each device is read again "
                                      "at apply, and one whose config moved is refused."}]})


def _read_in_words(timing: dict, name: str) -> str:
    """One device's read time, split where it was measured (C188): the SSH
    connect (with `enable`) against `show running-config`."""
    per = (timing or {}).get("per_device_s", {})
    if name not in per:
        return "not timed"
    p = (timing or {}).get("phases_s", {}).get(name)
    if not p:
        return f"{per[name]} s"
    read = "not reached" if p.get("read_s") is None else f"{p['read_s']} s"
    return f"{per[name]} s (connect {p['connect_s']} s, show running-config {read})"


def read_timing_words(timing: dict) -> str:
    """How long the device reads took, in one sentence (C188): concurrently,
    against what one after another would have cost, and the slowest device,
    since a parallel read is only as fast as its slowest member."""
    if not timing or not timing.get("per_device_s"):
        return ""
    n = len(timing["per_device_s"])
    split = (f", of which connecting {timing['connect_series_s']} s and reading "
             f"{timing['read_series_s']} s" if timing.get("phases_s") else "")
    return (f"Read {W.counted(n, 'device')} {'at once' if timing.get('workers', 1) > 1 else ''} in "
            f"{timing['wall_s']} s (one after another: {timing['series_s']} s{split}); "
            f"slowest {timing['slowest']}, {timing['slowest_s']} s.").replace("  ", " ")


def capture_result(outcomes: list, save: dict, *, fleet: bool, timing: dict = None) -> dict:
    """*outcomes*: per device ``{device, outcome, diff, intent, reason}``;
    *save*: `save_golden()`'s answer, or ``{}`` when nothing was saved."""
    targets, did_not = [], []
    for o in outcomes:
        name, outcome = o["device"], o["outcome"]
        intent = o.get("intent") or {}
        words = OUTCOME_WORDS.get(outcome, outcome)
        recorded = outcome in ("captured", "unchanged")
        targets.append({
            "name": name, "outcome": outcome, "words": words, "reason": o.get("reason", ""),
            "sent": {"lines": list(o.get("diff") or []) if outcome == "captured" else [],
                     "caption": f"{W.counted(len(o.get('diff') or []), 'line')} of its saved config changed",
                     "none": ("Its saved config already matched: measured, nothing to record."
                              if outcome == "unchanged" else "Nothing was recorded.")},
            "checks": ({"ran": True, "ok": intent.get("state") == "match",
                        "statements": ["committed intent: " + _intent_words(intent)],
                        "issues": list(intent.get("lines") or [])}
                       if recorded else
                       {"ran": False, "why": o.get("reason") or "nothing was recorded"}),
        })
        if not recorded:
            did_not.append({"target": name, "kind": outcome,
                            "text": words + (f": {o['reason']}" if o.get("reason") else ""),
                            "lines": []})
        elif intent.get("state") != "match":
            did_not.append({"target": name, "kind": "departs_from_intent",
                            "text": "Recorded, and it departs from committed intent ("
                                    + _intent_words(intent) + "): marked `Intent-Match: no`.",
                            "lines": []})
    for reason in (save or {}).get("baseline_denied") or []:
        did_not.append({"target": "the fleet snapshot", "kind": "no_baseline",
                        "text": "No fleet snapshot tag: " + reason, "lines": []})
    commit = (save or {}).get("commit", "")
    baseline = (save or {}).get("baseline", "")
    decision_only = bool((save or {}).get("decision_only"))
    denied = list((save or {}).get("baseline_denied") or [])
    changed = [o for o in outcomes if o["outcome"] == "captured"]
    unchanged = [o for o in outcomes if o["outcome"] == "unchanged"]
    recorded = changed + unchanged
    # "Recorded" means a golden CHANGED and a commit holds it (the operator,
    # 2026-09-28: "9 of 9 device(s) recorded" was drawn over a Save All that
    # wrote nothing). An unchanged device was MEASURED, and says so.
    if decision_only:
        statement = (f"No saved config changed. Commit {commit[:12]} records the fleet snapshot "
                     f"decision ({'earned' if baseline else 'denied'}), so the reason is kept.")
    elif commit:
        statement = (f"Saved config commit {commit[:12]} records "
                     f"{', '.join((save or {}).get('changed') or [])}. The commit's "
                     "`Intent-Match:` trailer says which captures depart from intent.")
    else:
        statement = "No commit: nothing changed, or nothing was recorded."
    if baseline:
        statement += (f" Fleet snapshot {baseline} was tagged: every device captured and at its "
                      "committed intent.")
    read_part = (f"{len(recorded)} of {W.counted(len(outcomes), 'device')} read: {len(changed)} recorded "
                 f"as a new saved config, {len(unchanged)} unchanged"
                 + (", so no saved config changed" if recorded and not changed else "") + ".")
    if fleet and not baseline:
        # THE THING SAVE ALL WAS RUN FOR leads the result, as the preview led
        # with it: the operator ran it because the panel said to take a
        # current baseline, and the result never said none was taken.
        summary = ("No fleet snapshot was taken: " + ("; ".join(denied) if denied else
                   "not every device was captured") + ". " + read_part)
    else:
        summary = read_part + (f" Fleet snapshot {baseline} taken." if baseline else "")
    # A device that could not be read leads with WHY and what to do (the
    # operator, 2026-09-29): s3's connect failed on a Save All and the result
    # said only "s3 skipped", while the reason sat in a lower row and the log.
    unread = [o for o in outcomes if o["outcome"] == "unread"]
    not_recorded = [o for o in outcomes if o["outcome"] == "not_recorded"]
    if not_recorded:
        # One device's refusal is ITS row, and leads (C310): the others were
        # recorded or measured, and a baseline needs every device.
        summary = (" ".join(f"{o['device']} was not recorded: {o.get('reason')}"
                            for o in not_recorded)
                   + (" A fleet snapshot needs every device. " if fleet else " ")
                   + summary)
    if unread:
        summary = (" ".join(f"{o['device']} could not be read: "
                            f"{o.get('reason') or 'no reason was recorded'}."
                            for o in unread)
                   + (" Nothing was recorded for "
                      + ", ".join(o["device"] for o in unread)
                      + ". When it answers (its status dot on the Device page), "
                      + ("run Save all configs again: a fleet snapshot needs every device read. "
                         if fleet else "capture it again. "))
                   + summary)
    if timing:
        summary += " " + read_timing_words(timing)
    clean = (recorded and len(recorded) == len(outcomes)
             and all((o.get("intent") or {}).get("state") == "match" for o in recorded)
             and (baseline or not fleet) and (save or {}).get("ok", False))
    if not outcomes:
        level = "nothing"
    elif not recorded:
        level = "failed"
    elif clean:
        level = "success"
    elif fleet and not baseline and not changed:
        level = "failed"     # no golden moved and no baseline: nothing it was run for happened
    else:
        level = "partial"
    return build_result(
        action="capture", level=level,
        summary=summary,
        targets=targets, did_not=did_not,
        nothing_left_out="Nothing: every device was recorded and matches its intent.",
        record={"commit": commit, "tags": list((save or {}).get("tags") or []),
                "baseline": baseline, "statement": statement},
        not_watched="A capture records the device at one moment; nothing watches it after. "
                    "The drift check compares the device with this saved config from now on, and the "
                    "Intent-Match trailer is what says whether this saved config is what was intended.",
        titles=CAPTURE_RESULT_TITLES)


# ---------------------------------------------------------------------------
# Seed intent (C148, 7.3's first item): a device's first full intent, from
# its committed golden. Built here so the ONE renderer draws it.
# ---------------------------------------------------------------------------

SEED_TITLES = {"program": "What will be committed as its intent",
               "what": "What will be seeded"}
SEED_RESULT_TITLES = {"sent": "What was committed as intent",
                      "checks": "Can the template reproduce it",
                      "happened": "What was seeded"}

SEED_WORDS = {
    "seeded": "seeded: its intent is committed",
    "refused": "refused: nothing was committed",
    "moved": "refused: its saved config moved since the preview, nothing was committed",
    "busy": "refused: another operation holds this device, nothing was committed",
    "failed": "failed: the commit did not happen, and each file is back as it was",
    "unknown_device": "refused: not in this list, nothing was committed",
}

_INTENT_NOW = {"never_committed": "none committed",
               "bootstrap_only": "only the bootstrap onboarding wrote",
               "full": "full intent (a seed would replace it)"}


def _fidelity_words(e: dict) -> str:
    if e.get("fidelity") is None:
        return "not measured"
    return (f"{e['fidelity']}% round-trip, {e.get('coverage')}% modelled, "
            f"{W.counted(len(e.get('unmodeled') or []), 'unmodelled line')}")


def seed_preview(entries: list, *, request) -> dict:
    """*entries*: `seed.public()` of each device's `entry_for()`."""
    targets, what_not = [], []
    for e in entries:
        name = e["device"]
        state = e.get("intent_state", "")
        ok = not e.get("error")
        if ok and not e.get("reproduced"):
            lines = ([f"not reproduced: {l}" for l in e.get("missing") or []]
                     + [f"rendered, not on the device: {l}" for l in e.get("extra") or []]
                     + [f"unmodelled: {l}" for l in e.get("unmodeled") or []])
            what_not.append({
                "target": name, "kind": "not_reproduced",
                "text": ("The template does not fully model this device ("
                         + _fidelity_words(e) + "). The seed still commits the intent, "
                         "unmodelled lines recorded as such, and a deploy to it stays "
                         "blocked until they are modelled or acknowledged in its intent "
                         "(`unmodeled_ack`)."),
                "lines": lines})
        if ok and state == "full":
            what_not.append({"target": name, "kind": "has_intent",
                             "text": ("Not seeded: it already has full committed intent, and a "
                                      "seed would replace what it SHOULD be with what it IS, "
                                      "erasing any intended change not yet deployed. Change it "
                                      "by editing its intent."),
                             "lines": []})
        targets.append({
            "name": name,
            "state": ("unseedable" if not ok else "has_intent" if state == "full" else "seedable"),
            "selectable": ok and bool(e.get("seedable")) and not e.get("busy"),
            "select_data": {"hash": e.get("hash") or "", "list": e.get("list") or ""},
            "program": {
                "lines": list(e.get("diff") or []) if ok else [],
                "caption": ("The intent document to commit, against what is committed now. "
                            "Nothing is sent to the device: seeding records what it should be"),
                "unit": "line(s) of the document, none sent",
                "none": ("Nothing to commit: " + (e.get("error") or "")) if not ok
                        else "Its committed intent already equals the seed."},
            "operands": [
                {"name": "seed hash", "value": e.get("hash") or "none"},
                {"name": "from saved config", "value": e.get("golden") or "none"},
                {"name": "platform", "value": e.get("platform") or "unknown"},
                {"name": "committed intent now",
                 "value": _INTENT_NOW.get(state, state or not_read(e))},
                {"name": "template", "value": _fidelity_words(e) if ok else "not parsed"},
                {"name": "secrets into the credential store",
                 "value": ", ".join(e.get("secret_refs") or []) or "none"}],
            "gates": ([gate("committed saved config", "pass" if ok else "fail",
                            e.get("golden") and f"commit {e['golden']}" or (e.get("error") or ""))]
                      + ([gate("no full intent to replace",
                               "fail" if state == "full" else "pass",
                               "it has full committed intent: edit it instead"
                               if state == "full" else _INTENT_NOW.get(state, state))]
                         if ok else [])
                      + [busy_gate(e)]
                      + ([gate("saved config unchanged since this preview", "at_apply",
                               "the saved config is parsed again at apply, and a different seed hash "
                               "refuses this device")] if ok else [])),
        })
    what_not.append({"target": "the devices", "kind": "scope",
                     "text": "Nothing is sent to any device, and no saved config changes: a seed "
                             "commits intent read from the saved config.", "lines": []})
    seedable = sum(1 for t in targets if t["selectable"])
    return build(
        action="seed",
        summary=(f"Commit full intent for {seedable} of {W.counted(len(entries), 'device')}, parsed from "
                 f"each one's committed saved config, in one commit. A seeded device's template "
                 f"plan then deploys toward this intent."),
        targets=targets, what_not=what_not,
        nothing_left_out="Nothing: every device can be seeded and its template reproduces it.",
        confirm=confirm_part(request, "approve"), titles=SEED_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "You are confirming this intent. Each saved config is parsed "
                                      "again at apply, and a device whose seed moved is refused."}],
                 "program": [{"concept": "intent",
                              "text": "Intent is what the device SHOULD be. Seeding takes it "
                                      "from what the device IS, once; from then on a change is "
                                      "an edit to intent, deployed from a plan."}]})


# ---------------------------------------------------------------------------
# Propose the network's monitoring profile (P.9 step b; modules/nsot/
# profile_propose.py): a document derived from what the fleet's committed
# intent agrees on, committed as the verified person. Nothing is sent to any
# device: a device receives it when a person applies it (the scoped deploy).
# ---------------------------------------------------------------------------

PROFILE_PROPOSE_TITLES = {"program": "What will be committed as the network's monitoring profile",
                          "what": "What will be proposed"}
# Its result card (`profile_propose_result`) left at 7.8 (2026-10-17, P7-27) with today's
# /templatize/profile/propose/apply, its one caller: Monitoring › Profile's commit draws its own
# result (`templates/v2/_profile.html`).


def _section_words(name: str) -> str:
    return PROFILE_SECTION_WORDS.get(name, name)


def profile_propose_preview(p: dict, diff: list, *, request) -> dict:
    """*p*: `profile_propose.public(propose(...))`; *diff*: `document_diff()`."""
    from modules.nsot.profile_propose import DERIVED

    proposed = [s for s in p["sections"] if s.get("proposed")]
    not_proposed = [s for s in p["sections"] if not s.get("proposed")]
    what_not = [{"target": p["list"], "kind": "scope",
                 "text": ("Nothing is sent to any device. A device receives the profile when a "
                          "person applies it to that device (Apply monitoring profile, a deploy "
                          "scoped to the profile's lines), previewed and confirmed there."),
                 "lines": []}]
    for s in not_proposed:
        what_not.append({"target": p["list"], "kind": "not_proposed",
                         "text": f"Not proposed, {_section_words(s['section'])}: {s.get('why', '')}",
                         "lines": [f"version {v['id']}, held by {', '.join(v['devices'])}: "
                                   + json.dumps(v["value"], sort_keys=True)
                                   for v in s.get("variants") or []]})
    for s in proposed:
        # A flag absent from a device: on by default, off, or not measured
        # (platform_defaults.json), said per platform, never assumed.
        for plat, d in sorted((s.get("defaults") or {}).items()):
            devs = ", ".join(d.get("devices") or [])
            applies = not s.get("platforms") or plat in s["platforms"]
            meaning = {"on": f"it is ON by default there ({d.get('evidence', 'measured')}), so "
                             "they hold it without the line",
                       "off": f"it is OFF by default there ({d.get('evidence', 'measured')}), so "
                              "they do not run it"}.get(
                d["state"], "whether it is on by default there is NOT MEASURED"
                            + (f" (measure on {d['measure_on']})" if d.get("measure_on") else ""))
            what_not.append({"target": plat, "kind": "platform_default",
                             "text": (f"{_section_words(s['section'])} is not written on {devs} "
                                      f"({plat}): {meaning}. "
                                      + ("They inherit the line." if applies and d["state"] != "on"
                                         else "The section is not applied to "
                                              f"{plat}: nothing is added there.")),
                             "lines": []})
    for sk in p.get("skipped") or []:
        what_not.append({"target": sk["device"], "kind": "not_read",
                         "text": f"Not read: {sk['why']}", "lines": []})
    notes = [{"title": ((f"{_section_words(s['section'])}: derived from {s['basis']}; held "
                         f"already by {', '.join(s.get('holders') or []) or 'no device'}")
                        if s.get("connector") else
                        (f"{_section_words(s['section'])}: held alike by "
                         f"{', '.join(s.get('holders') or [])}"
                         + f"; basis: {s.get('basis') or DERIVED[s['section']][0]}"))
                       + (f"; applies to {', '.join(s['platforms'])} only"
                          if s.get("platforms") else ""),
              "lines": ([f"inherited by {', '.join(s['inherit'])}"] if s.get("inherit")
                        else ["no device lacks it"])
                       + [f"secret {ref}: {why}" for ref, why in (s.get("secrets") or {}).items()]}
             for s in proposed]
    for s in proposed:
        # THE CROSS-CHECK (the operator, 2026-09-30): a device configured
        # differently from what the connector needs, named with what it gains
        # and what it keeps. Its own value wins, so what it keeps is the gap.
        if s.get("differs"):
            notes.append({"title": (f"{_section_words(s['section'])}: configured differently "
                                    "from what the connector needs"),
                          "lines": [f"{h} gains: {'; '.join(c['gains']) or 'nothing'}"
                                    + (f" · keeps its own (its value wins): {'; '.join(c['keeps'])}"
                                       if c["keeps"] else "")
                                    for h, c in sorted(s["differs"].items())]})
        if s.get("secret_differs"):
            notes.append({"title": (f"{_section_words(s['section'])}: a device's own stored "
                                    "secret differs from the connector's (values never shown)"),
                          "lines": [f"{d['device']}: {d['ref']} differs; the collector polls with "
                                    "the connector's, so this device would not answer it"
                                    for d in s["secret_differs"]]})
    for s in proposed:
        # A version a PERSON chose (never the tool): who else changes, and how.
        if s.get("chosen"):
            held = next(v["devices"] for v in s["variants"] if v["id"] == s["chosen"])
            notes.append({"title": (f"{_section_words(s['section'])}: you chose version "
                                    f"{s['chosen']}, held by {', '.join(held)}"),
                          "lines": [f"{h} gains: {'; '.join(c['gains']) or 'nothing'}"
                                    + (f" · keeps its own: {'; '.join(c['keeps'])}"
                                       if c["keeps"] else "")
                                    for h, c in sorted((s.get("changes") or {}).items())]})
    for e in p.get("effect") or []:
        lines = [f"gains the {_section_words(x)} section" for x in e["inherits"]]
        lines += [f"{_section_words(sec)}: gains {'; '.join(c['gains']) or 'nothing'}"
                  + (f" · keeps its own: {'; '.join(c['keeps'])}" if c.get("keeps") else "")
                  for sec, c in sorted((e.get("within") or {}).items())]
        if not lines:
            lines = [f"{e['device']}'s own lines change in: {', '.join(e.get('moved') or []) or '?'}"]
        notes.append({"title": f"{e['device']}'s effective intent changes", "lines": lines})
    ok = p["changed"] and bool(proposed)
    target = {
        "name": p["list"],
        "state": "proposable" if ok else "nothing",
        "selectable": ok,
        "select_data": {"hash": p["hash"], "list": p["list"]},
        "program": {"lines": diff if ok else [],
                    "caption": ("The profile document to commit, against what is committed now. "
                                "Nothing is sent to any device"),
                    "unit": "line(s) of the document, none sent",
                    "none": ("Nothing to commit: the proposal equals the committed profile."
                             if not p["changed"] else
                             "Nothing to commit: no section is agreed across the fleet."),
                    "notes": notes},
        "operands": [
            {"name": "proposal hash", "value": p["hash"]},
            {"name": "devices read", "value": str(p["devices_read"])},
            {"name": "sections proposed",
             "value": ", ".join(_section_words(s["section"]) for s in proposed) or "none"},
            {"name": "committed profile now",
             "value": ("blob " + p["profile_blob"][:12]) if p["profile_blob"] else "none"}],
        "gates": [
            gate("at least one section agreed across the fleet", "pass" if proposed else "fail",
                 f"{len(proposed)} of {W.counted(len(p['sections']), 'section')}"),
            gate("the proposal differs from the committed profile",
                 "pass" if p["changed"] else "fail",
                 "a new document" if p["changed"] else "it equals what is committed"),
            gate("intent, stored values and the profile unchanged since this preview", "at_apply",
                 "the proposal is computed again at apply, and a different hash refuses it")],
    }
    return build(
        action="profile_propose",
        summary=(f"Commit {p['list']}'s monitoring profile: {W.counted(len(proposed), 'section')}, "
                 + (f"{sum(1 for s in proposed if s.get('connector'))} derived from the "
                    "connectors and " if any(s.get("connector") for s in proposed) else "")
                 + f"cross-checked against {W.counted(p['devices_read'], 'device')}' committed intent, "
                 "in one commit."),
        targets=[target], what_not=what_not,
        nothing_left_out="Nothing: every section is proposed and every device was read.",
        confirm=confirm_part(request, "approve"), titles=PROFILE_PROPOSE_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "You are confirming this document. The proposal is "
                                      "computed again at apply; if intent, a stored value or the "
                                      "committed profile moved, nothing is committed."}],
                 "program": [{"concept": "intent",
                              "text": "The profile is intent the network shares: a device "
                                      "inherits a section it lacks, and its own value wins "
                                      "where it has one."}]})


def seed_result(outcomes: list, save: dict) -> dict:
    """*outcomes*: `seed.apply()`'s; *save*: `save_host_vars()`'s, or ``{}``."""
    targets, did_not, adds = [], [], False
    for o in outcomes:
        name, outcome = o["device"], o["outcome"]
        e = o.get("entry") or {}
        words = SEED_WORDS.get(outcome, outcome)
        done = outcome == "seeded"
        # The read-only account this seed put in its intent, which the device lacks (C3575).
        account = e.get("read_account") or {}
        account = account if account.get("state") == "added" else None
        adds = adds or bool(done and account)
        targets.append({
            "name": name, "outcome": outcome, "words": words, "reason": o.get("reason", ""),
            "sent": {"lines": list(e.get("diff") or []) if done else [],
                     "caption": "Committed as its intent. Nothing was sent to the device",
                     "none": "Nothing was committed."},
            "checks": ({"ran": True, "ok": bool(e.get("reproduced")),
                        "statements": ["template: " + _fidelity_words(e),
                                       "secrets stored: " + (", ".join(o.get("secrets") or [])
                                                             or "none")],
                        "issues": list(e.get("unmodeled") or []) + list(e.get("missing") or []),
                        "adds_account": account}
                       if done else
                       {"ran": False, "why": o.get("reason") or "nothing was committed"}),
        })
        if not done:
            did_not.append({"target": name, "kind": outcome,
                            "text": words + (f": {o['reason']}" if o.get("reason") else ""),
                            "lines": []})
        elif not e.get("reproduced"):
            did_not.append({"target": name, "kind": "not_reproduced",
                            "text": "Seeded, and the template does not fully model it ("
                                    + _fidelity_words(e) + "): a deploy stays blocked until "
                                    "those lines are modelled or acknowledged.",
                            "lines": list(e.get("unmodeled") or [])})
    commit = (save or {}).get("commit", "")
    seeded = [o for o in outcomes if o["outcome"] == "seeded"]
    statement = (f"Intent commit {commit[:12]} (`Source: seed`, one `Seeded-From:` trailer per "
                 f"device naming its saved config) records {', '.join(o['device'] for o in seeded)}."
                 if commit else "No intent commit: nothing was seeded.")
    clean = (seeded and len(seeded) == len(outcomes)
             and all((o.get("entry") or {}).get("reproduced") for o in seeded))
    level = ("nothing" if not outcomes else "success" if clean
             else "failed" if not seeded else "partial")
    return build_result(
        action="seed", level=level,
        summary=f"{len(seeded)} of {W.counted(len(outcomes), 'device')} seeded.",
        targets=targets, did_not=did_not,
        nothing_left_out="Nothing: every device was seeded and its template reproduces it.",
        record={"commit": commit, "tags": [], "baseline": "", "statement": statement},
        not_watched="A seed records intent once. Nothing was sent, so nothing on the device "
                    "changed; its next deploy plans from this intent, and should propose "
                    + ("the read-only account's lines and nothing else"
                       if adds else "nothing")
                    + " until the intent is edited.",
        titles=SEED_RESULT_TITLES)


# ---------------------------------------------------------------------------
# Retire (7.3): the whole exit, previewed and confirmed. The model is r5's
# retirement commit (3592113): every step, and every thing it deliberately
# does NOT do, drawn before the confirm and again in the result.
# ---------------------------------------------------------------------------

RETIRE_TITLES = {"program": "What retire changes in the record, in order",
                 "what_not": "What retire does NOT do",
                 "what": "What will be retired"}
RETIRE_RESULT_TITLES = {"sent": "What was done", "checks": "The break-glass basis",
                        "happened": "What was retired", "did_not": "What retire did NOT do"}

#: Each refusal the plan can make, as the gate that draws it (plan()'s
#: `refused_by` keys). A key with no gate here would be a reason drawn
#: nowhere, and a test holds the two sets equal.
RETIRE_GATES = (
    ("list", "a list of that name exists", "the list is in the registry"),
    ("reason", "a reason is given", "it goes into the commit, the declaration and the history"),
    ("source", "it can leave the inventory", "its row is Mercury's, or its NetBox record is "
     "one this retirement changes"),
    ("present", "the device is in this list", "it has a row, an identity or files"),
    ("pending", "the device is not pending onboarding", "a pending device is abandoned instead"),
    ("clean", "no uncommitted changes would ride into the commit",
     "host_vars/, golden/ and the manifest are clean"),
    ("credentials", "the credential store can be read", "its override can be cleared"),
    ("netbox_mask", "NetBox holds no credential retire cannot mask",
     "its stored config context is masked, or will be, or holds none"),
    ("host_key", "its SSH host key, and who else has its address, can be read",
     "the key record and every network's inventory were read"),
    ("bindings", "its template bindings can be read",
     "templates/bindings.yml was read: an override of its own leaves in the commit"),
    ("staged", "no staged credential is the only copy of its password",
     "none is staged, or the staged one is the CSV row's"),
    ("reservations", "its Kea reservations can be read, and each removal planned",
     "ZTP's fragment and the DHCP page's files were read; Kea planned each removal"),
    ("leases", "Kea's leases can be read, so every lease left for it is named",
     "Kea's leases in both families were read for its MAC and every address it was known by"),
    ("ztp_subnet", "Mercury's Kea subnets can be read, so a subnet its Add device added for its "
                   "link is found",
     "Mercury's IPv4 subnet file was read for a subnet its Add device added, with what else is "
     "in it"),
    ("tags", "its saved config tags can be listed", "each is archived under retired/ after the commit"),
    ("rolled_back", "the record of rolled-back changes can be read",
     "its block, if any, is archived in the retire record, then cleared"),
    ("approvals", "the approval queue can be read", "its pending items, if any, are withdrawn"),
    ("rotation_policy", "the rotation policies naming it can be changed",
     "every network's inventory was read: no other device has its name"),
    ("topology", "the Topology declarations and layout can be read",
     "its declaration and place, if any, are removed"),
    ("probes", "its read-only account probe records can be listed",
     "its records, kept by its identity or its name, are removed"),
    ("pre_change", "whether its pre-change evidence is kept can be read",
     "the copy of its running config before a deploy, if any, is deleted"),
    ("console", "its console runs and the console path Mercury made can be read",
     "its console port and runs, if any, are removed"),
    ("netbox_record", "Mercury's created-object record can be read",
     "its entry, if any, is marked retired"),
)
BREAKGLASS_GATE = "a break-glass export holds its current credential"


def _shown(actor) -> str:
    """A person as a screen draws them (`identity.display_name`), "you" when none is named
    (C3151: a confirm's record statement read the verified identity whole)."""
    from modules.identity import display_name

    return display_name(actor) if actor else "you"


def _export_where(export: dict) -> str:
    """Where a break-glass export went, in words: a file path as "to <path>", and an export the
    browser downloaded (whose log records "downloaded by <person> at <time>") as that phrase
    (C514: the retire card said "to downloaded by …")."""
    import re

    from modules.identity import display_name

    path = str((export or {}).get("path") or "")
    if not path.startswith("downloaded by "):
        return f"to {path or 'an unrecorded place'}"
    # The log keeps the verified identity; a screen draws the person (C3151).
    m = re.match(r"downloaded by (.+) at (\S+)$", path)
    return f"downloaded by {display_name(m.group(1))} at {m.group(2)}" if m else path


def _retire_step_line(s: dict) -> str:
    return ("done already: " if s.get("done") else "") + s.get("what", "")


def retire_preview(plan: dict, *, busy: str, request) -> dict:
    """*plan*: `retire.plan()`'s. One target, the device."""
    name = plan.get("hostname") or "?"
    refused = plan.get("refused_by") or {}
    bg = plan.get("breakglass_log") or {}
    row_pending = any(s["key"] == "row" and not s["done"] for s in plan.get("steps") or [])
    gates = [gate(title, "fail" if key in refused else "pass",
                  refused.get(key) or ok_detail)
             for key, title, ok_detail in RETIRE_GATES]
    if row_pending and bg.get("from_profile"):
        gates.append(gate(BREAKGLASS_GATE, "not_applicable", bg["statement"]))
    elif row_pending:
        export = bg.get("export") or {}
        gates.append(gate(BREAKGLASS_GATE, "pass" if bg.get("ok") else "fail",
                          (f"the export log: the newest export of {plan.get('list_name')} "
                           f"({export.get('at')}, {_export_where(export)}) recorded its current "
                           "credential; checked again at apply. " + (bg.get("statement") or ""))
                          if bg.get("ok") else (bg.get("why") or "not established")))
    else:
        gates.append(gate(BREAKGLASS_GATE, "not_applicable",
                          "no CSV row: there is no stored credential to lose"))
    gates.append(busy_gate({"busy": busy}))
    gates.append(gate("plan unchanged since this preview", "at_apply",
                      "the plan is computed again at apply, and a different hash refuses "
                      "with nothing done"))
    selectable = bool(plan.get("ok")) and (bool(bg.get("ok")) or not row_pending) and not busy
    what_not = [{"target": name, "kind": "not_doing", "text": n, "lines": []}
                for n in plan.get("not_doing") or []]
    what_not += [{"target": name, "kind": "advisory", "text": "Advisory: " + a, "lines": []}
                 for a in plan.get("advisories") or []]
    if row_pending:
        what_not.append({"target": name, "kind": "basis", "lines": [], "text": (
            "This screen does not open the emergency access backup: it cannot reach a file on "
            "your laptop. It trusts the EXPORT LOG on this host, which records what an export "
            "wrote, and cannot show the file still exists or that its passphrase is known. "
            "On the command line, `nmas-retire --breakglass <file>` opens the record itself.")})
    identity = plan.get("identity") or "none"
    export = bg.get("export") or {}
    target = {
        "name": name,
        "state": "retirable" if selectable else "refused",
        "selectable": selectable,
        "select_data": {"hash": plan.get("hash") or "", "list": plan.get("list_name") or "",
                        "reason": plan.get("reason") or ""},
        "program": {"lines": [_retire_step_line(s) for s in plan.get("steps") or []],
                    "caption": ("Each step is skipped if already done, so a retirement that "
                                "stopped part way is finished by running it again. Nothing is "
                                "sent to the device"),
                    "unit": "change(s) to the record",
                    "none": "Nothing to do: " + "; ".join(plan.get("refusals") or ["no steps"])},
        "operands": [
            {"name": "reason", "value": plan.get("reason") or "none given"},
            {"name": "list", "value": plan.get("list_name") or not_read(plan)},
            {"name": "identity", "value": identity},
            {"name": "management address", "value": plan.get("ip") or "none recorded"},
            {"name": "files removed (kept in history)",
             "value": ", ".join(plan.get("files") or []) or "none"},
            {"name": "break-glass basis",
             "value": ("the export log (not the record): newest export "
                       f"{export.get('at') or 'none'}"
                       + (f", key {export.get('key_fingerprint')}"
                          if export.get("key_fingerprint") else ""))
                      if row_pending else "not needed: no CSV row"},
            {"name": "plan hash", "value": plan.get("hash") or "none"}],
        "gates": gates,
    }
    confirm = confirm_part(request, "approve")
    if selectable:
        files = ", ".join(plan.get("files") or []) or "no files"
        confirm["effect"] = (
            f"Retiring {name} takes it out of management. What SURVIVES: its intent and "
            f"saved config ({files}) stay in history, the parent of the retire commit; "
            + (f"its credential survives ONLY in the break-glass export of "
               f"{export.get('at')} ({_export_where(export)}), since the CSV row is its only "
               "copy here and is deleted last. " if row_pending else "")
            + "To manage it again is onboarding or adopt, not an undo.")
        confirm["button"] = f"Retire {name}"
    return build(
        action="retire",
        summary=(f"Retire {name} from {plan.get('list_name')}: "
                 f"{W.counted(sum(1 for s in plan.get('steps') or [] if not s['done']), 'step')} to do, "
                 "each one a change to the record, in one commit and the row last."),
        targets=[target], what_not=what_not,
        nothing_left_out="Nothing: retire states what it does not do on every run.",
        confirm=confirm, titles=RETIRE_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "You are confirming this plan. It is computed again at "
                                      "apply, and a different one refuses with nothing done."}]})


RETIRE_STEP_WORDS = {"netbox_mask": "masked the credentials NetBox held in its stored config "
                                    "context, read back clean",
                     "override": "cleared its credential overrides, at every address it was "
                                 "known by",
                     "staged": "deleted its staged credential and any adoption sidecar (the "
                               "same password as its CSV row's)",
                     "reservations": "removed its Kea reservations, each recorded in the Kea "
                                     "owner's repository",
                     "leases": "released its Kea leases, each read back and recorded in the "
                               "Kea owner's repository",
                     "ztp_subnet": "removed the Kea subnet its Add device added for its link, "
                                   "nothing else being in it",
                     "commit": "removed its intent, saved config and template override and released "
                               "its identity, in one commit",
                     "tags": "archived its saved config tags under retired/, never offered as a "
                             "restore point",
                     "rolled_back": "archived its rollback block in the retire record and "
                                    "cleared it",
                     "approvals": "withdrew its pending approval-queue items",
                     "rotation_policy": "took it out of the credential-rotation policies "
                                        "naming it",
                     "topology": "removed its Topology declaration and arranged place",
                     "probes": "removed its read-only account probe records",
                     "pre_change": "deleted its pre-change evidence, which held its "
                                   "credentials",
                     "heartbeat": "removed its Grafana heartbeat rule from the generated rules "
                                  "file and named it for deletion; its host step installs both",
                     "telemetry": "removed its Grafana telemetry rules from the generated rules "
                                  "file and named them for deletion; its host step installs "
                                  "both",
                     "console": "removed the console port and cable Mercury made for it, and "
                                "moved its console survey and kick-start records aside; the "
                                "console server's port stays",
                     "netbox_record": "set its NetBox record to Decommissioning and renamed it, "
                                      "and marked Mercury's created-object entry retired",
                     "legacy": "deleted its file from the deprecated golden_configs/ store, "
                               "whose content survives in the repository",
                     "host_key": "forgot the SSH host key Mercury kept for its address, kept "
                                 "in the record's history: the next machine there is a first "
                                 "contact",
                     "row": "deleted its CSV row, last"}


def retire_result(result: dict, plan: dict) -> dict:
    """*result*: `retire.apply()`'s; *plan*: the plan it ran (carried on a
    refusal, or recomputed by the route)."""
    name = (plan or {}).get("hostname") or "?"
    done = list(result.get("done") or [])
    ok = bool(result.get("ok"))
    basis = result.get("breakglass") or {}
    did_not = [{"target": name, "kind": "not_doing", "text": n, "lines": []}
               for n in (result.get("not_doing") or (plan or {}).get("not_doing") or [])]
    if not ok:
        did_not.insert(0, {"target": name, "kind": "stopped",
                           "text": ("Stopped" + (f" at {result['failed_at']}"
                                                 if result.get("failed_at") else "")
                                    + ": " + (result.get("error") or "no reason recorded")
                                    + (". " + result["note"] if result.get("note") else "")),
                           "lines": list(result.get("remaining") or [])})
    for a in result.get("advisories") or []:
        did_not.append({"target": name, "kind": "advisory", "text": "Advisory: " + a,
                        "lines": []})
    level = "success" if ok else ("partial" if done else "failed")
    commit = result.get("commit") or ""
    words = ("retired" if ok else
             "partly retired: run it again to finish" if done else "refused: nothing was done")
    return build_result(
        action="retire", level=level,
        summary=((f"{name} is retired." if ok else
                  f"{name} is PARTLY retired: " + ", ".join(done) + " done, the rest not."
                  if done else f"{name} was not retired: nothing was done.")),
        targets=[{"name": name, "outcome": "retired" if ok else "failed", "words": words,
                  "reason": result.get("error", ""),
                  "sent": {"lines": [RETIRE_STEP_WORDS.get(k, k) for k in done],
                           "caption": "Changes to the record. Nothing was sent to the device",
                           "none": "Nothing was done."},
                  "checks": ({"ran": True, "ok": True,
                              "statements": [basis.get("statement") or ""], "issues": []}
                             if basis.get("basis") else
                             {"ran": False, "why": basis.get("statement")
                              or "the break-glass check was not reached"})}],
        did_not=did_not,
        nothing_left_out="Nothing: every step was done.",
        record={"commit": commit, "tags": [], "baseline": "",
                "statement": (f"Retire commit {commit[:12]} (`Source: retire`, `Retired-Device: "
                              f"{name}`, one `Retire-Step:` trailer per step and one `Not-Done:` "
                              "trailer per thing it did not do) removed its intent, saved config and "
                              "template override; history keeps them."
                              if commit else "No retire commit was made by this run.")},
        not_watched=(f"Nothing in Mercury watches {name} after this: no drift check, capture or "
                     "deploy. "
                     + "NetBox still records it."),
        titles=RETIRE_RESULT_TITLES)


# ---------------------------------------------------------------------------
# Persist (7.3, C164): save the running config on the device and read the
# startup config back, from the Device page. `modules/nsot/persist_op.py`.
# ---------------------------------------------------------------------------

PERSIST_TITLES = {"program": "What persist does, in order",
                  "what_not": "What persist does NOT do",
                  "what": "What will be persisted"}
PERSIST_RESULT_TITLES = {"sent": "What was sent to the device",
                         "checks": "The startup config, read back",
                         "happened": "What was persisted", "did_not": "What persist did NOT do"}

#: What persist sends, ONE producer for the preview and the result, so the two
#: cannot disagree about what the operation does.
PERSIST_SENT = "write memory (the device's own save)"

PERSIST_CHECK_WORDS = {
    "persisted": "the last hourly check read it persisted",
    "not_persisted": "the last hourly check read it NOT persisted",
    "unknown": "the last hourly check could not tell",
    "never": "not checked",
    "unreadable": "the check's record could not be read",
}


def _persist_check_words(c: dict) -> str:
    import time as _time

    words = PERSIST_CHECK_WORDS.get(c.get("state"), c.get("state") or "not checked")
    at = c.get("at")
    age = (f", {int((_time.time() - at) // 60)} min ago" if isinstance(at, (int, float))
           and c.get("state") not in ("never", "unreadable") else "")
    return words + age + (f": {c['detail']}" if c.get("detail") else "")


def persist_preview(plan: dict, *, busy: str, request) -> dict:
    """*plan*: `persist_op.plan()`'s. One target, the device."""
    from modules.nsot.persist_op import GATES

    name = plan.get("hostname") or "?"
    refused = plan.get("refused_by") or {}
    gates = [gate(title, "fail" if key in refused else "pass", refused.get(key) or ok_detail)
             for key, title, ok_detail in GATES]
    gates.append(busy_gate({"busy": busy}))
    gates.append(gate("the device answers and the save reads back", "at_apply",
                      "the plan contacts no device; the apply connects, saves, "
                      "and reads the startup config back, and says what it found"))
    gates.append(gate("plan unchanged since this preview", "at_apply",
                      "the plan is computed again at apply, and a different hash refuses "
                      "with nothing sent"))
    selectable = bool(plan.get("ok")) and not busy
    what_not = [{"target": name, "kind": "not_doing", "text": n, "lines": []}
                for n in plan.get("not_doing") or []]
    target = {
        "name": name,
        "state": "persistable" if selectable else "refused",
        "selectable": selectable,
        "select_data": {"hash": plan.get("hash") or "", "list": plan.get("list_name") or ""},
        # EXACTLY what is sent, as the result will say it (the operator, 2026-09-29:
        # the preview counted two reads as lines, "(3 line(s))", while the result
        # said "Sent to the device: write memory"). The reads and the record are
        # a note beside it.
        "program": {"lines": [PERSIST_SENT],
                    "caption": "Sent to the device",
                    "unit": "line(s) sent",
                    "notes": [{"title": "Then read from the device, and recorded",
                               "lines": [s["what"] for s in plan.get("steps") or []
                                         if s["key"] != "save"]}],
                    "none": "Nothing to do: " + "; ".join(plan.get("refusals") or ["no steps"])},
        "operands": [
            {"name": "list", "value": plan.get("list_name") or not_read(plan)},
            {"name": "management address", "value": plan.get("ip") or "none recorded"},
            {"name": "session driver (Netmiko)",
             "value": plan.get("device_type") or "none recorded"},
            {"name": "config dialect (the inventory's platform)",
             "value": plan.get("dialect") or "none recorded"},
            {"name": "account", "value": plan.get("username") or not_read(plan)},
            {"name": "startup config, last checked",
             "value": _persist_check_words(plan.get("last_check") or {})},
            {"name": "plan hash", "value": plan.get("hash") or "none"}],
        "gates": gates,
    }
    confirm = confirm_part(request, "confirm")
    if selectable:
        confirm["effect"] = (
            f"Saving copies {name}'s running config to its startup config AS IT IS: what the "
            "device boots next is whatever it runs now, including any change not in its "
            "committed intent. It is persisted only if the read-back carries every "
            "`username` line the running config holds.")
        confirm["button"] = f"Save and read back {name}"
    return build(
        action="persist",
        # C3716: what it does first, in the operator's words ("Saves <device>'s running config
        # to startup."); the read-back after it.
        summary=(f"Saves {name}'s running config to startup, then reads startup back and "
                 "checks it carries the credential the device runs with."),
        targets=[target], what_not=what_not,
        nothing_left_out="Nothing: persist states what it does not do on every run.",
        confirm=confirm, titles=PERSIST_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "You are confirming this plan. It is computed again at "
                                      "apply, and a different one refuses with nothing sent."}]})


def persist_result(result: dict, plan: dict, actor: str = "") -> dict:
    """*result*: `persist_op.apply()`'s; *plan*: the plan it ran."""
    name = (plan or {}).get("hostname") or "?"
    state = result.get("state") or "unknown"
    detail = result.get("detail") or "no reason was recorded"
    sent = state != "refused"
    if state == "persisted":
        level, words = "success", "persisted"
        summary = (f"{name} is persisted: its startup config carries every `username` line "
                   "its running config holds, so a reload boots the credential the tool holds.")
    elif state == "not_persisted":
        level, words = "failed", "saved, NOT persisted"
        summary = (f"{name} was saved and the read-back does NOT match: {detail}. A reload "
                   "would boot a credential the tool may not hold. Preview and run it again; "
                   f"if it repeats, `nmas-persist-native {name}` on the host shows the "
                   "device's answer.")
    elif state == "refused":
        level, words = "failed", "refused: nothing was sent"
        summary = f"{name} was not persisted: {detail}"
    else:
        level, words = "failed", "could not be established"
        summary = (f"Whether {name} is persisted could not be established: {detail}. "
                   "Nothing about its startup config is known from this run.")
    did_not = [{"target": name, "kind": "not_doing", "text": n, "lines": []}
               for n in (plan or {}).get("not_doing") or []]
    return build_result(
        action="persist", level=level, summary=summary,
        targets=[{"name": name, "outcome": state, "words": words,
                  "reason": "" if state == "persisted" else detail,
                  "sent": {"lines": [PERSIST_SENT] if sent else [],
                           "caption": "Sent to the device",
                           "none": "Nothing was sent."},
                  "checks": ({"ran": True, "ok": state == "persisted",
                              "statements": [detail], "issues": []}
                             if state in ("persisted", "not_persisted") else
                             {"ran": False, "why": detail})}],
        did_not=did_not,
        nothing_left_out="Nothing: persist states what it does not do on every run.",
        record={"commit": "", "tags": [], "baseline": "",
                "statement": ((f"A persist record (via the Device page, as {actor or 'you'}) "
                               "is written where job health's rotation row reads it; the row "
                               "clears only on a read-back that matched.")
                              if sent else "Nothing was recorded: nothing was sent.")},
        not_watched=(f"Nothing re-reads {name}'s startup config until the hourly startup "
                     "check runs; the running config can change again after this, and that "
                     "check is what notices."),
        titles=PERSIST_RESULT_TITLES)


# ---------------------------------------------------------------------------
# Re-key (C906): the SSH host key a device answers with now, kept in place of the one held,
# after a person has looked at both. `modules/nsot/rekey_op.py`.
# ---------------------------------------------------------------------------

REKEY_TITLES = {"program": "What accepting the new key does, in order",
                "what_not": "What accepting the new key does NOT do",
                "what": "Whose new key will be accepted"}
REKEY_RESULT_TITLES = {"sent": "What was sent to the device",
                       "checks": "The record, read back",
                       "happened": "Whose new key was accepted", "did_not": "What accepting the new key did NOT do"}


def rekey_preview(plan: dict, *, busy: str, request) -> dict:
    """*plan*: `rekey_op.plan()`'s. One target, the device; its two keys are the operands."""
    from modules.nsot.rekey_op import GATES, STEPS

    name = plan.get("hostname") or "?"
    refused = plan.get("refused_by") or {}
    gates = [gate(title, "fail" if key in refused else "pass", refused.get(key) or ok_detail)
             for key, title, ok_detail in GATES]
    gates.append(busy_gate({"busy": busy}))
    gates.append(gate("plan unchanged since this preview", "at_apply",
                      "the key is read again at apply, and a different key, or a record that "
                      "moved, refuses with nothing kept"))
    selectable = bool(plan.get("ok")) and not busy
    held = plan.get("held") or {}
    now = plan.get("now") or {}
    what_not = [{"target": name, "kind": "not_doing", "text": n, "lines": []}
                for n in plan.get("not_doing") or []]
    target = {
        "name": name,
        "state": "rekeyable" if selectable else "refused",
        "selectable": selectable,
        "select_data": {"hash": plan.get("hash") or "", "list": plan.get("list_name") or ""},
        "program": {"lines": [words for _k, words in STEPS],
                    "caption": "In the tool, in order",
                    "unit": "step(s); nothing is sent to the device",
                    "none": "Nothing to do: " + "; ".join(plan.get("refusals") or ["no steps"])},
        "operands": [
            {"name": "list", "value": plan.get("list_name") or not_read(plan)},
            {"name": "management address", "value": plan.get("ip") or "none recorded"},
            {"name": "key Mercury holds",
             "value": (f"{held.get('fingerprint')} ({held.get('type')}), kept "
                       f"{held.get('kept_at') or 'at an unrecorded time'} by "
                       f"{held.get('kept_by') or 'an unrecorded caller'} "
                       f"({held.get('how') or 'how not recorded'})") if held.get("fingerprint")
             else not_read(plan)},
            {"name": "key the device answers with now",
             "value": (f"{now.get('fingerprint')} ({now.get('type')})"
                       if now.get("fingerprint") else not_read(plan))},
            {"name": "since the key was kept", "value": plan.get("restart") or not_read(plan)},
            {"name": "what it logged about its keys",
             "value": plan.get("key_log") or "not read: the key did not change"},
            {"name": "plan hash", "value": plan.get("hash") or "none"}],
        "gates": gates,
    }
    confirm = confirm_part(request, "confirm")
    if selectable:
        confirm["effect"] = (
            f"Accepting it makes {now.get('fingerprint')} the key Mercury trusts for {name}: every "
            "later session signs in to whatever presents it. Confirm only when you know why "
            "it changed: the device was rebuilt or its key generated anew (the restart "
            "recorded since, above, says when).")
        confirm["button"] = f"Keep the new key for {name}"
    return build(
        action="rekey",
        summary=(f"Accept {name}'s new host key: keep the SSH host key it answers with now, "
                 f"{now.get('fingerprint') or 'not read'}, in place of "
                 f"{held.get('fingerprint') or 'the one held'}."),
        targets=[target], what_not=what_not,
        nothing_left_out="Nothing: the re-key states what it does not do on every run.",
        confirm=confirm, titles=REKEY_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "You are confirming these two keys. The key is read "
                                      "again at apply, and a different one refuses with "
                                      "nothing kept."}]})


def rekey_result(result: dict, plan: dict, actor: str = "") -> dict:
    """*result*: `rekey_op.apply()`'s; *plan*: the plan it ran."""
    name = (plan or {}).get("hostname") or "?"
    state = result.get("state") or "unknown"
    detail = result.get("detail") or "no reason was recorded"
    held = (plan or {}).get("held") or {}
    now = (plan or {}).get("now") or {}
    if state == "rekeyed":
        level, words = "success", "new key accepted"
        summary = (f"{name}'s new key is accepted: Mercury now holds {now.get('fingerprint')} for it, and "
                   f"keeps {held.get('fingerprint')} in the record's history.")
    elif state == "not_verified":
        level, words = "failed", "kept, NOT verified"
        summary = (f"The new key was written for {name} and the record, read back, does not "
                   f"hold it: {detail}. Preview again before its next session.")
    else:
        level, words = "failed", "refused: nothing was kept"
        summary = f"{name}'s new key was not accepted: {detail}"
    kept = state in ("rekeyed", "not_verified")
    did_not = [{"target": name, "kind": "not_doing", "text": n, "lines": []}
               for n in (plan or {}).get("not_doing") or []]
    return build_result(
        action="rekey", level=level, summary=summary,
        targets=[{"name": name, "outcome": state, "words": words,
                  "reason": "" if state == "rekeyed" else detail,
                  "sent": {"lines": [], "caption": "Sent to the device",
                           "none": "Nothing was sent: the key was read before any sign-in."},
                  "checks": ({"ran": True, "ok": state == "rekeyed",
                              "statements": [detail], "issues": []} if kept else
                             {"ran": False, "why": detail})}],
        did_not=did_not,
        nothing_left_out="Nothing: the re-key states what it does not do on every run.",
        record={"commit": "", "tags": [], "baseline": "",
                "statement": ((f"Mercury's record of host keys holds the new key, kept by "
                               f"{actor or 'you'}, with the old one in its history; the "
                               "device's History draws it.") if kept else
                              "Nothing was recorded: nothing was kept.")},
        not_watched=(f"Every later session to {name} compares its key with this one, and "
                     "refuses a different key naming both."),
        titles=REKEY_RESULT_TITLES)


# ---------------------------------------------------------------------------
# Rotate (7.3): a device's login credential rotated, recorded and persisted,
# previewed and confirmed, run as a job. `modules/nsot/rotate_op.py`.
# ---------------------------------------------------------------------------

ROTATE_TITLES = {"program": "What rotation sends to the device",
                 "what_not": "What rotation does NOT do",
                 "what": "What will be rotated"}
ROTATE_RESULT_TITLES = {"sent": "What was sent to the device",
                        "checks": "The new credential, verified on a fresh login",
                        "happened": "What the rotation reached",
                        "did_not": "What it did NOT do, or did not finish"}

ROTATE_NOT_DOING = (
    "the template is not changed, so no approval is revoked",
    "no other device and no shared credential profile is changed",
    "the enable secret is not changed: the account's login line only",
    "the old credential stays in git history: after this it is a DEAD credential, and "
    "rotation is what makes that true",
)


#: What keeps a rotation in front of the person once its page closes, by the interface that
#: draws the confirm (C540): only today's layout has the in-flight panel; v2 has the top bar's
#: In progress chip (C537).
ROTATE_KEPT = {
    "today": "the in-flight panel and Needs attention keep it in front of you until it is "
             "persisted.",
    "v2": "the In progress chip in the top bar keeps it in front of you while it runs, and its "
          "result until you open it; Needs attention keeps it there if it stops before it is "
          "persisted.",
}


def rotate_preview(plan: dict, *, busy: str, request, drawn_on: str = "today") -> dict:
    """*plan*: `rotate_op.plan()`'s. One target, the device. *drawn_on*: the interface that
    draws the confirm (`ROTATE_KEPT`), so its words name what that interface has."""
    from modules.nsot import credential_rotation as cr

    name = plan.get("device") or "?"
    checks = (plan.get("preflight") or {}).get("checks") or []
    gates = [gate(c["name"].replace("_", " "), "pass" if c["ok"] else "fail",
                  c.get("detail") or "")
             for c in checks] or [gate("preflight ran", "fail",
                                       plan.get("error") or "the preflight did not run")]
    gates.append(busy_gate({"busy": busy}))
    gates.append(gate("the device's account line unchanged since this preview", "at_apply",
                      "the plan's fingerprint binds the account's line and entry kind; the "
                      "rotation reads the device again and refuses a different one with "
                      "nothing sent"))
    selectable = bool(plan.get("ok")) and not busy
    what_not = [{"target": name, "kind": "not_doing", "text": n, "lines": []}
                for n in ROTATE_NOT_DOING]
    if plan.get("discrepancy"):
        what_not.append({"target": name, "kind": "advisory",
                         "text": "Advisory: " + plan["discrepancy"], "lines": []})
    consumers = plan.get("consumers") or []
    target = {
        "name": name,
        "state": "rotatable" if selectable else "refused",
        "selectable": selectable,
        "select_data": {"fingerprint": plan.get("fingerprint") or "",
                        "list": plan.get("list_name") or ""},
        "program": {"lines": list(plan.get("new_program") or []),
                    "notes": [{"title": "Then, in this order (the lockout defence)",
                               "lines": [
                                   "the original session stays open until the new "
                                   "credential is proven",
                                   "verify: a FRESH login with the new credential; only a "
                                   "failed verify reverts, on the held session",
                                   "record: the credential store and devices.csv, and the "
                                   "saved config and intent in one commit, as you",
                                   # C760: the boot-file chain went with C663; the persist
                                   # is the device's save and its read-back, nothing more.
                                   "persist: save on the device and read the startup config "
                                   "back"]}],
                    "none": "Nothing is sent: " + (plan.get("error") or "refused")},
        "operands": [
            {"name": "list", "value": plan.get("list_name") or not_read(plan)},
            {"name": "management address", "value": plan.get("mgmt_ip") or not_read(plan)},
            {"name": "account", "value": (f"{plan['username']} (privilege "
                                          f"{plan.get('privilege') or 'not read'})"
                                          if plan.get("username") else not_read(plan))},
            {"name": "its line now (read live, masked)",
             "value": plan.get("current_form") or not_read(plan)},
            {"name": "entry kind", "value": plan.get("entry_kind") or not_read(plan)},
            {"name": "new password", "value": f"{plan.get('length') or cr.LENGTH} characters, "
                                              "generated at apply, never shown"},
            {"name": "who else logs in as it",
             "value": "; ".join(f"{c.get('name')}: {c.get('action')}" for c in consumers)
                      or "nobody named"},
            {"name": "plan fingerprint", "value": plan.get("fingerprint") or "none"}],
        "gates": gates,
    }
    confirm = confirm_part(request, "confirm")
    if selectable:
        confirm["effect"] = (
            f"After this {name} accepts ONLY the new password. The tool records it before "
            "anything else, and the emergency access backup then holds the OLD one: export it "
            "again. It runs as a job, so this " + ("page can close: " if drawn_on == "v2" else
                                                   "window can close; ")
            + ROTATE_KEPT[drawn_on])
        confirm["button"] = f"Rotate {name}"
    return build(
        action="rotate",
        summary=(f"Rotate {name}'s login credential: a new password generated at apply, "
                 "verified on a fresh login, recorded, and persisted."),
        targets=[target], what_not=what_not,
        nothing_left_out="Nothing: rotation states what it does not do on every run.",
        confirm=confirm, titles=ROTATE_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "You are confirming this plan's fingerprint. The "
                                      "rotation reads the account's line again and refuses "
                                      "a different one."}]})


def _rotate_state_action(state: str, name: str, list_name: str, failed_stage: str = "") -> str:
    """The ONE action for each state a rotation can reach, in words."""
    from modules.nsot import credential_rotation as cr

    if state == cr.ROTATED_UNVERIFIED:
        # C541: the device's own startup config was not shown to carry the credential; its
        # running config holds the only working one. Its remedy is its own save.
        return (f"Do not reload it: {name}'s startup config was not shown to carry the new "
                "credential"
                + (f" (persistence failed at {failed_stage})" if failed_stage else "")
                + ", so its running config holds the only working one. Persist it again: "
                "Persist saves the running config to startup and reads it back.")
    return {
        cr.ROTATED_PERSISTED: ("Export the emergency access backup again: the record you keep holds "
                               "the credential this rotation replaced."),
        # C541: the most dangerous state, its risk named and its ONE action first.
        cr.ROTATED_PENDING_PERSIST: (f"Persist it now: {name} runs the new credential and its "
                                     "startup config still holds the old one, so a reload would "
                                     "boot the old credential. Persist saves the running config "
                                     "to startup and reads it back; then export the break-glass "
                                     "record again."),
        cr.ROTATED_NOT_RECORDED: (f"Do not rotate again or reload it. Run "
                                  f"nmas-rotation-recover {name} --list {list_name}."),
        cr.REVERTED: "Nothing to do: the device is unchanged. Read why the verify failed.",
        cr.REVERT_FAILED: "Recover the device on its console, with the emergency access backup.",
        cr.REVERTED_UNPROVEN: f"Check {name} directly before assuming anything.",
        cr.NOT_STARTED: "Nothing was sent. Read the refusal, fix it, and preview again.",
    }.get(state, "The state above is what is known.")


def _rotate_still_true(state: str, name: str) -> str:
    """What stays in front of a person after this result, by the state reached (C373: one
    fixed sentence said the rotation row stays until a persist reads SAFE, beside a result
    whose own persistence had just read it SAFE; job health's row was already clear)."""
    from modules.nsot import credential_rotation as cr

    if state == cr.ROTATED_PERSISTED:
        return (f"Job health's rotation row for {name} reads SAFE now: this rotation's own "
                "persistence read the startup config back. The break-glass currency row stays "
                "until you export again.")
    if state in (cr.ROTATED_PENDING_PERSIST, cr.ROTATED_UNVERIFIED, cr.ROTATED_NOT_RECORDED):
        return (f"Job health's rotation row for {name} stays until a persist reads SAFE; the "
                "break-glass currency row until you export again.")
    return (f"{name}'s credential is unchanged, so the emergency access backup still holds it; job "
            "health's rotation row names this state until another rotation.")


def rotate_result(result: dict, plan: dict) -> dict:
    """*result*: `rotate_op.run()`'s; *plan*: the plan it ran from."""
    from modules.nsot import credential_rotation as cr

    name = result.get("device") or (plan or {}).get("device") or "?"
    list_name = (plan or {}).get("list_name") or "<its list>"
    state = result.get("state") or "unknown"
    steps = result.get("steps") or []
    pushed = any(s.get("name") == "push" and s.get("ok") for s in steps)
    verify = next((s for s in steps if s.get("name") == cr.VERIFY), None)
    level = {cr.ROTATED_PERSISTED: "success",
             cr.ROTATED_PENDING_PERSIST: "partial"}.get(state, "failed")
    # C541: the remedy for a persistence not attempted or failed is the device's own save,
    # Persist again. Since C663 that save is the whole persistence, whatever stage failed.
    failed_stage = next((s.get("name") for s in result.get("persistence") or []
                         if not s.get("ok")), "")
    own_save = state in (cr.ROTATED_PENDING_PERSIST, cr.ROTATED_UNVERIFIED)
    action = _rotate_state_action(state, name, list_name, failed_stage)
    did_not = []
    for stage in result.get("persistence") or []:
        if not stage.get("ok"):
            did_not.append({"target": name, "kind": "persistence",
                            "text": f"persistence stopped at {stage.get('name')}: "
                                    f"{stage.get('error') or stage.get('detail') or 'no reason'}",
                            "lines": []})
    if result.get("persist_skipped"):
        did_not.append({"target": name, "kind": "persistence",
                        "text": "persist did not run: " + result["persist_skipped"], "lines": []})
    did_not += [{"target": name, "kind": "not_doing", "text": n, "lines": []}
                for n in ROTATE_NOT_DOING]
    commit = ((result.get("commit") or {}).get("commit") or "")
    return build_result(
        action="rotate", level=level, summary=cr.summarise(result, where="browser"),
        targets=[{"name": name, "outcome": state, "words": state.replace("_", " "),
                  "reason": result.get("reason", ""),
                  "sent": {"lines": list((plan or {}).get("new_program") or []) if pushed
                           else [],
                           "caption": "Sent to the device, the new password masked",
                           "none": "Nothing was sent."},
                  "checks": ({"ran": True, "ok": bool(verify.get("ok")),
                              "statements": [verify.get("detail") or ""], "issues": []}
                             if verify else
                             {"ran": False, "why": result.get("reason")
                              or "the rotation stopped before the verify"})}],
        did_not=did_not,
        nothing_left_out="Nothing: every step was done.",
        record={"commit": commit, "tags": [], "baseline": "",
                "statement": ((f"Commit {commit[:12]} records the new credential, as you. "
                               if commit else "No rotation commit was made. ")
                              + "A rotation record of every step is written where job "
                                "health reads it.")},
        not_watched=_rotate_still_true(state, name),
        titles=ROTATE_RESULT_TITLES,
        # The next step in its own slot (C219), and where the rotation leaves the
        # record stale, the export itself (the operator, 2026-09-29).
        # C541: persistence not attempted opens Persist, never the export: the button does what
        # the words say first, and the export follows once the device is safe to reload.
        next_step={"text": action,
                   "open": ("persist" if own_save else
                            "breakglass_export" if state == cr.ROTATED_PERSISTED
                            and list_name != "<its list>" else ""),
                   "args": {"list": list_name, "devices": [name]}})


# ---------------------------------------------------------------------------
# Revert and retry (7.3): the two ways out of a rollback, from the Device
# page. `modules/nsot/intent_ops.py`.
# ---------------------------------------------------------------------------

REVERT_TITLES = {"program": "What will be committed as its intent",
                 "what": "What will be reverted"}
REVERT_RESULT_TITLES = {"sent": "What was committed as intent",
                        "checks": "The rollback block, measured after the commit",
                        "happened": "What was reverted"}
RETRY_TITLES = {"program": "The program the rollback blocked",
                "what": "What will be retried"}
RETRY_RESULT_TITLES = {"sent": "The program now allowed to be sent again",
                       "checks": "What was recorded",
                       "happened": "What was authorised"}

INTENT_OP_WORDS = {
    "reverted": "reverted: the commit's change is undone in its intent",
    "authorised": "authorised: the blocked change may be sent again",
    "refused": "refused: nothing was changed",
    "moved": "refused: it moved since the preview, nothing was changed",
    "busy": "refused: another operation holds this device, nothing was changed",
    "failed": "failed: nothing was changed, and the intent file is as it was committed",
}

_NOT_SENT = ("Nothing is sent to the device: this changes intent and the record only. "
             "The device changes at the next deploy, planned and confirmed as always.")
#: A retry changes the RECORD only (it lifts the block); intent stays as committed (C508: the
#: retry card said "changes intent and the record" and then "Intent is not changed").
_NOT_SENT_RETRY = ("Nothing is sent to the device: this changes the record only (the block is "
                   "lifted). The device changes at the next deploy, planned and confirmed as "
                   "always.")


def _note_words(note) -> str:
    if not note:
        return "none"
    return (f"rolled back {note.get('at') or '?'} against intent "
            f"{note.get('intent_commit') or '?'}: {note.get('reason') or 'no reason recorded'}")


def revert_preview(entry: dict, *, list_name: str, request) -> dict:
    """*entry*: `intent_ops.public(revert_entry())`."""
    name = entry["device"]
    ok = not entry.get("error")
    note = entry.get("note")
    what_not = [{"target": name, "kind": "not_sent", "text": _NOT_SENT, "lines": []},
                {"target": name, "kind": "keeps_later",
                 "text": ("Every later intent commit is kept: only this commit's own change is "
                          "undone." if entry.get("kept") else
                          "It is the most recent intent commit, so no later commit is kept."),
                 "lines": [f"{k['sha']} {k['subject']}" for k in entry.get("kept") or []]},
                # revert-is-forward (NSOT_STAGE7_PLAN section 4): a revert is a new commit, and
                # what the reverted change already put on the device is not taken off by it.
                {"target": name, "kind": "not_removed", "lines": [],
                 "text": (f"A revert takes nothing off {name}: a deploy is merge-only, so a line "
                          "this change already put on the device stays there after the revert "
                          "and after the next deploy. Taking it off is Remove lines (Plan a deploy, "
                          "Left on the device), with your reason.")}]
    if note:
        what_not.append({"target": name, "kind": "block",
                         "text": ("The rollback block is NOT lifted by the revert itself: after "
                                  "the commit the program is computed again, and the block is "
                                  "cleared only if the failed lines are no longer in it."),
                         "lines": list(note.get("commands") or [])})
    if entry.get("conflicts"):
        what_not.append({"target": name, "kind": "conflict",
                         "text": ("Refused: a later commit changed the same setting(s). Decide "
                                  "which edit should win and make that edit in its intent."),
                         "lines": list(entry["conflicts"])})
    # The VLAN check (C2062), drawn only for a revert that puts a VLAN back: its own gate, so a
    # refusal says which check refused it, and a pass where the device's answer came from.
    vlans = entry.get("vlan_database")
    vlan_gates = [gate(f"{name} can hold the VLAN(s) this revert puts back "
                       f"({', '.join(vlans['added'])})", "pass" if vlans["ok"] else "fail",
                       vlans["words"])] if vlans else []
    target = {
        "name": name,
        "state": "revertible" if ok else "refused",
        "selectable": ok and not entry.get("busy"),
        "select_data": {"hash": entry.get("hash") or "", "list": list_name,
                        "sha": entry.get("target") or ""},
        "program": {"lines": list(entry.get("diff") or []) if ok else [],
                    "caption": ("The intent document after the revert, against what is "
                                "committed now. Nothing is sent to the device"),
                    "unit": "line(s) of the document, none sent",
                    "notes": ([{"title": "Each setting, now and after the revert",
                                "lines": [f"{c['path']}: {c['now']} -> {c['after']}"
                                          for c in entry.get("changes") or []]}]
                              if ok else []),
                    "none": "Nothing to commit: " + (entry.get("error") or "")},
        "operands": [
            {"name": "commit to revert",
             "value": (f"{entry['target']} {entry.get('subject') or ''}".strip()
                       if entry.get("target") else not_read(entry))},
            {"name": "later commits kept", "value": str(len(entry.get("kept") or []))},
            {"name": "rollback block", "value": _note_words(note)},
            {"name": "revert hash", "value": entry.get("hash") or "none"}],
        "gates": [gate("the commit's change can be undone",
                       "pass" if ok or entry.get("stage") == "capability" else "fail",
                       "no later commit changed the same settings"
                       if ok or entry.get("stage") == "capability"
                       else entry.get("error") or ""),
                  *vlan_gates,
                  busy_gate(entry),
                  gate("intent unchanged since this preview", "at_apply",
                       "the revert is computed again at apply, and a different hash refuses "
                       "with nothing committed")],
    }
    confirm = confirm_part(request, "approve")
    if target["selectable"]:
        confirm["effect"] = (f"One intent commit for {name} (`Source: revert`) undoes "
                             f"{entry.get('target')}'s change and keeps everything after it. "
                             "The device is not touched; deploy afterwards to converge it.")
        confirm["button"] = f"Revert {entry.get('target')} on {name}"
    return build(
        action="revert", summary=(f"Undo one intent commit's change on {name}: "
                                  f"{entry.get('target') or '?'} "
                                  f"({entry.get('subject') or 'no subject'})."),
        targets=[target], what_not=what_not, nothing_left_out="",
        confirm=confirm, titles=REVERT_TITLES,
        explain={"program": [{"concept": "intent",
                              "text": "A revert says the change was WRONG: intent stops "
                                      "asserting it. A retry says it was right and the failure "
                                      "was elsewhere. They mean opposite things."}]})


#: A committed revert's summary ending, by its block's measured state (C510).
_REVERT_BLOCK_WORDS = {
    "cleared": ", and its rollback block lifted.",
    "gone": ", and its rollback block lifted.",
    "standing": "; its rollback block STANDS.",
    "unknown": "; its rollback block is left standing, unmeasured.",
}


def revert_result(out: dict) -> dict:
    """*out*: `intent_ops.revert_apply()`'s."""
    name, outcome = out["device"], out["outcome"]
    e = out.get("entry") or {}
    done = outcome == "reverted"
    block = out.get("block") or {}
    words = INTENT_OP_WORDS.get(outcome, outcome)
    commit = ((out.get("save") or {}).get("commit") or "") if done else ""
    did_not = [{"target": name, "kind": "not_sent", "text": _NOT_SENT, "lines": []}]
    if not done:
        did_not.insert(0, {"target": name, "kind": outcome,
                           "text": words + (f": {out['reason']}" if out.get("reason") else ""),
                           "lines": []})
    elif block.get("state") in ("standing", "unknown"):
        did_not.insert(0, {"target": name, "kind": "block_" + block["state"],
                           "text": block["text"], "lines": []})
    level = ("failed" if not done else
             "partial" if block.get("state") in ("standing", "unknown") else "success")
    # SAID ONCE (C510): the summary names the block's state in a few words; its measured
    # sentence is the check, drawn once on the card.
    summary = (f"{name}: {e.get('target')}'s change is undone in its intent (commit "
               f"{commit[:12]}){_REVERT_BLOCK_WORDS.get(block.get('state'), '.')}" if done
               else f"{name}: {words}" + (f": {out['reason']}" if out.get("reason") else ""))
    return build_result(
        action="revert", level=level, summary=summary.strip(),
        targets=[{"name": name, "outcome": outcome, "words": words,
                  "reason": out.get("reason", ""),
                  "sent": {"lines": list(e.get("diff") or []) if done else [],
                           "caption": "Committed as its intent. Nothing was sent to the device",
                           "none": "Nothing was committed."},
                  "checks": ({"ran": True, "ok": block.get("state") in ("cleared", "gone", "none"),
                              "statements": [block.get("text") or "no block"], "issues": []}
                             if done else {"ran": False, "why": out.get("reason") or words})}],
        did_not=did_not, nothing_left_out="",
        record={"commit": commit, "tags": [], "baseline": "",
                "statement": (f"Intent commit {commit[:12]} (`Source: revert`, `Reverts:` naming "
                              f"{e.get('target_full') or e.get('target')}) records it."
                              if done else "No intent commit: nothing was reverted.")},
        not_watched=(f"The device is unchanged by this; {name}'s next plan shows what a deploy "
                     "would send to converge it."),
        titles=REVERT_RESULT_TITLES)


def retry_preview(entry: dict, *, list_name: str, request) -> dict:
    """*entry*: `intent_ops.retry_entry()`."""
    from modules.nsot.authorisation import SHAPE_RULE

    name = entry["device"]
    ok = not entry.get("error")
    note = entry.get("note") or {}
    hist = entry.get("history") or {}
    before = ("could not be read: " + hist["unreadable"] if hist.get("unreadable") else
              "never" if not hist.get("count") else
              f"{W.counted(hist['count'], 'time')}, last {hist['last']['at']} by {hist['last']['actor']}: "
              f"{hist['last']['reason']}")
    what_not = [{"target": name, "kind": "not_sent", "text": _NOT_SENT_RETRY, "lines": []},
                {"target": name, "kind": "intent_kept",
                 "text": ("Intent is not changed: the change that failed stays asserted, and the "
                          "next plan offers the program below again."), "lines": []}]
    target = {
        "name": name,
        "state": "retryable" if ok else "refused",
        "selectable": ok and not entry.get("busy"),
        "select_data": {"hash": entry.get("hash") or "", "list": list_name},
        "program": {"lines": list(note.get("commands") or []) if ok else [],
                    "caption": ("The program that failed verification and was rolled back. "
                                "Nothing is sent now: a retry lets the next deploy send it"),
                    "unit": "line(s) blocked, none sent now",
                    "none": "Nothing to retry: " + (entry.get("error") or "")},
        "operands": [
            {"name": "rollback block", "value": _note_words(note) if note else "none"},
            {"name": "applies now", "value": entry.get("applicability") or "not measured"},
            {"name": "retried before on this device", "value": before},
            {"name": "block hash", "value": entry.get("hash") or "none"}],
        "gates": [gate("a rollback block stands", "pass" if ok else "fail",
                       entry.get("applicability") if ok else entry.get("error") or ""),
                  busy_gate(entry),
                  gate("a stated reason", "at_apply", SHAPE_RULE),
                  gate("block unchanged since this preview", "at_apply",
                       "the block is read again at apply, and a different one refuses with "
                       "nothing authorised")],
    }
    confirm = confirm_part(request, "approve")
    if target["selectable"]:
        confirm["effect"] = (f"The block on {name} is lifted, recorded with your reason in the "
                             "retry log. The next plan offers the failed program again, "
                             "and nothing else changes it.")
        confirm["button"] = f"Authorise the retry on {name}"
    return build(
        action="retry", summary=(f"Allow the change rolled back on {name} to be sent again, "
                                 "with a stated reason."),
        targets=[target], what_not=what_not, nothing_left_out="",
        confirm=confirm, titles=RETRY_TITLES,
        explain={"confirm": [{"concept": "confirm-by-hash",
                              "text": "The reason is testimony: it is recorded as said, and the "
                                      "same retry again and again is the pattern worth "
                                      "seeing, so each preview counts the earlier ones."}]})


def retry_result(out: dict) -> dict:
    """*out*: `intent_ops.retry_apply()`'s."""
    name, outcome = out["device"], out["outcome"]
    e = out.get("entry") or {}
    note = e.get("note") or {}
    done = outcome == "authorised"
    words = INTENT_OP_WORDS.get(outcome, outcome)
    rec = out.get("record") or {}
    did_not = [{"target": name, "kind": "not_sent", "text": _NOT_SENT_RETRY, "lines": []}]
    if not done:
        did_not.insert(0, {"target": name, "kind": outcome,
                           "text": words + (f": {out['reason']}" if out.get("reason") else ""),
                           "lines": []})
    return build_result(
        action="retry", level="success" if done else "failed",
        summary=(f"{name}: the rollback block is lifted, and the next plan offers the failed "
                 "program again." if done else
                 f"{name}: {words}" + (f": {out['reason']}" if out.get("reason") else "")),
        targets=[{"name": name, "outcome": outcome, "words": words,
                  "reason": out.get("reason", ""),
                  "sent": {"lines": list(note.get("commands") or []) if done else [],
                           "caption": "Allowed to be sent again. Nothing was sent now",
                           "none": "Nothing was authorised."},
                  "checks": ({"ran": True, "ok": True,
                              "statements": [f"stated reason, as testimony: {rec.get('reason')}",
                                             f"recorded {rec.get('at')} by {rec.get('actor')}"],
                              "issues": []}
                             if done else {"ran": False, "why": out.get("reason") or words})}],
        did_not=did_not, nothing_left_out="",
        record={"commit": "", "tags": [], "baseline": "",
                "statement": ("The retry is recorded in the retry log (`.nsot/retry_log.json`) "
                              "with the block it lifted, the person and the reason."
                              if done else "Nothing was recorded: nothing was authorised.")},
        not_watched=(f"Nothing is sent until {name} is deployed again; that deploy is planned, "
                     "confirmed and verified like any other, and rolls back again if it fails."),
        titles=RETRY_RESULT_TITLES)



# ---------------------------------------------------------------------------
# The break-glass export from the browser (7.3): `modules/breakglass_export.py`.
# The most sensitive action in the tool: every device's credential at once.
# ---------------------------------------------------------------------------

BREAKGLASS_TITLES = {"program": "What the record will hold",
                     "what": "What will be exported"}
BREAKGLASS_RESULT_TITLES = {"sent": "What the record holds",
                            "checks": "Verified before it was sent",
                            "happened": "What was exported"}

BREAKGLASS_NOT_DOING = (
    "the file is never written to this host's disk: it is built, sealed and verified in "
    "memory and sent to your browser, so there is nothing to clean up",
    "the passphrase is never stored, logged or recorded, and appears in no error",
    "this host cannot see where the file goes after it leaves: verify the copy you keep",
    "no device is contacted and no credential is changed",
)


def _breakglass_verify_command(list_name: str) -> str:
    return (f"on the host: nmas-breakglass digests --list {list_name} > digests.json; "
            "beside the record: nmas-breakglass verify <file> --against digests.json")


def breakglass_preview(plan: dict, *, request) -> dict:
    """*plan*: `breakglass_export.export_plan()`'s. One target, the list."""
    from modules.breakglass import MIN_PASSPHRASE

    name = plan.get("list_name") or "?"
    devices = plan.get("devices") or []
    no_pw = [d["hostname"] for d in devices if not d["has_password"]]
    kc = plan.get("key_check") or {}
    gates = [gate("the list holds devices", "pass" if devices else "fail",
                  f"{W.counted(len(devices), 'device')}" if devices else "nothing to recover"),
             gate("the application key can be read and escrowed",
                  "pass" if plan.get("key_fingerprint") else "fail",
                  f"fingerprint {plan.get('key_fingerprint')}" if plan.get("key_fingerprint")
                  else "the key file could not be read"),
             gate("the passphrase, twice, at least " + str(MIN_PASSPHRASE) + " characters",
                  "at_apply", "checked before anything is built; the two must match"),
             gate("credentials unchanged since this preview", "at_apply",
                  "the plan is computed again and a different hash (a rotation) refuses"),
             gate("the finished record opens and verifies", "at_apply",
                  "the sealed bytes are opened with your passphrase: every device, every "
                  "credential and the escrowed key are checked before anything is sent"),
             gate("the reveal is recorded", "at_apply",
                  "who, when, the device count and the file's sha256; nothing is sent "
                  "unrecorded")]
    what_not = [{"target": name, "kind": "not_doing", "text": t, "lines": []}
                for t in BREAKGLASS_NOT_DOING]
    if no_pw:
        what_not.insert(0, {"target": name, "kind": "no_password",
                            "text": "These devices have no stored password and are recorded "
                                    "without one (a known gap, never a surprise in an outage):",
                            "lines": no_pw})
    if kc.get("verdict") not in ("opens", None):
        what_not.insert(0, {"target": name, "kind": "key",
                            "text": (f"The application key opens {kc.get('opened')} of "
                                     f"{W.counted(kc.get('total'), 'stored value')} ({kc.get('verdict')}). "
                                     "It is the key in use, so it is escrowed anyway; resolve "
                                     "the difference before relying on it."), "lines": []})
    target = {
        "name": name, "state": "exportable" if plan.get("ok") else "refused",
        "selectable": bool(plan.get("ok")),
        "select_data": {"hash": plan.get("hash") or "", "list": name},
        "program": {"lines": [f"{d['hostname']}  {d['ip']}  {d['platform']}"
                              + ("" if d["has_password"] else "  (no password)")
                              + ("  + enable secret" if d["has_enable_secret"] else "")
                              for d in devices],
                    "caption": ("Each device's login credential, and the application key, "
                                "sealed with your passphrase. No value is shown here"),
                    "unit": "device(s) in the record",
                    "none": "Nothing to export: " + "; ".join(plan.get("refusals") or [])},
        "operands": [{"name": "list", "value": name},
                     {"name": "devices", "value": str(len(devices))},
                     {"name": "key fingerprint", "value": plan.get("key_fingerprint") or "none"},
                     {"name": "key opens", "value": f"{kc.get('opened')} of "
                                                   f"{W.counted(kc.get('total'), 'stored value')}"},
                     {"name": "credentials hash", "value": plan.get("hash") or "none"}],
        "gates": gates,
    }
    confirm = confirm_part(request, "reveal")
    if target["selectable"]:
        confirm["effect"] = ("The file holds EVERY device's credential in plaintext once opened. "
                             "Keep it where the passphrase cannot be found beside it, and verify "
                             "it where you keep it.")
        confirm["button"] = f"Build, verify and download ({W.counted(len(devices), 'device')})"
    return build(
        action="breakglass_export",
        summary=f"Export {name}'s emergency access backup to this browser, sealed with your passphrase.",
        targets=[target], what_not=what_not, nothing_left_out="",
        confirm=confirm, titles=BREAKGLASS_TITLES)


def breakglass_result(out: dict, list_name: str, actor: str = "") -> dict:
    """*out*: `breakglass_export.export_in_memory()`'s, without its bytes."""
    ok = bool(out.get("ok"))
    v = out.get("verified") or {}
    plan = out.get("plan") or {}
    stage = out.get("stage", "")
    if ok:
        summary = (f"{list_name}'s emergency access backup was built, opened with your passphrase and "
                   f"verified ({W.counted(v.get('devices'), 'device')}, the key opening "
                   f"{W.counted(v.get('key_opens'), 'stored value')}), and sent to this browser. sha256 "
                   f"{out.get('sha256')}.")
    else:
        summary = f"Nothing was sent: {out.get('error') or 'no reason given'}"
    did_not = [{"target": list_name, "kind": "not_doing", "text": t, "lines": []}
               for t in BREAKGLASS_NOT_DOING]
    if ok and not out.get("logged"):
        did_not.insert(0, {"target": list_name, "kind": "not_logged",
                           "text": "The export was NOT logged, so job health cannot tell when "
                                   "this record goes stale.", "lines": []})
    return build_result(
        action="breakglass_export", level="success" if ok and out.get("logged") else
        "partial" if ok else "failed", summary=summary,
        targets=[{"name": list_name, "outcome": "exported" if ok else "refused",
                  "words": "exported and verified" if ok else f"refused at {stage or '?'}",
                  "reason": "" if ok else out.get("error", ""),
                  "sent": {"lines": [d["hostname"] for d in plan.get("devices") or []]
                           if ok else [],
                           "caption": "Sealed in the file, each with its credential",
                           "none": "Nothing was sent."},
                  "checks": ({"ran": True, "ok": True,
                              "statements": [f"opened with your passphrase: "
                                             f"{W.counted(v.get('devices'), 'device')}, each credential as put in",
                                             f"escrowed key {v.get('key_fingerprint')}: opens "
                                             f"{W.counted(v.get('key_opens'), 'stored value')}",
                                             f"file sha256 {out.get('sha256')}"],
                              "issues": []}
                             if ok else {"ran": False, "why": out.get("error") or "refused"})}],
        did_not=did_not, nothing_left_out="",
        record={"commit": "", "tags": [], "baseline": "",
                "statement": (f"A reveal row (who: {_shown(actor)}, when, "
                              f"{W.counted(v.get('devices'), 'device')}, sha256) and the export log (\"downloaded by "
                              f"{_shown(actor)} at {out.get('at')}\", digests only)."
                              if ok else "Nothing was recorded: nothing was sent.")},
        not_watched=("This host cannot see where the file went. Job health's break-glass row "
                     "reads \"current in the record downloaded at T\" and asks you to verify "
                     "the copy you keep."),
        titles=BREAKGLASS_RESULT_TITLES,
        next_step=({"text": "Optional, and worth doing where you keep it: "
                            + _breakglass_verify_command(list_name)} if ok else None))


# ── Heal to intent: a network's heal policy (board H, H1) ─────────────────────────────────────

def _heal_value(key: str, value) -> str:
    from modules.heal import policy as H

    if isinstance(value, list):
        return ", ".join(value) if value else "none"
    if key == H.MODE_KEY:
        return H.MODE_WORDS.get(value, str(value))
    return "none" if value in ("", None) else str(value)


def heal_policy_preview(p: dict, confirm: dict) -> dict:
    """The six parts for a change to one network's heal policy (`heal.policy.plan`): what
    changes, value by value; what it does not do; that nothing is sent to a device; the
    operands the confirm is bound to (the preview's fingerprint); each gate (C2009's, AUTO's
    expiry and kinds, one Tier 1 kind at a time); and who is confirming."""
    from modules.heal import policy as H

    name = p["network"]
    after = p["after"]
    mode = H.MODE_WORDS[after[H.MODE_KEY]]
    rows = [f"{k}: {_heal_value(k, b)} -> {_heal_value(k, a)}" for k, b, a in p["changes"]]
    summary = (f"{name}'s self-healing policy: {mode}"
               + (f" until {after[H.UNTIL_KEY]}, then dry run" if after[H.UNTIL_KEY] else "")
               + (f"; {W.counted(len(rows), 'value')} change" if rows else
                  "; the values stay, and confirming puts them in force"))
    what_not = [{"target": name, "kind": "scope",
                 "text": (f"Only {name}: a heal policy is each network's own and never "
                          "inherited, so no other network's healing changes")},
                {"target": name, "kind": "device",
                 "text": "Nothing is sent to any device by this change"}]
    if p["stopped"]["stopped"]:
        what_not.append({"target": name, "kind": "kill_switch",
                         "text": (f"Nothing heals yet: {p['stopped']['words']}. The policy is "
                                  "saved and takes effect once a person resumes self-healing")})
    if after[H.MODE_KEY] == "auto":
        what_not.append({"target": name, "kind": "production",
                         "text": ("Lab drills never count as production evidence: production "
                                  "keeps its own bar, Production's bar on the Self-healing tab")})
    target = {
        "name": name, "state": mode, "selectable": p["confirmable"],
        "why_not": "; ".join(f"{g['name']}: {g['why']}" for g in p["gates"]
                             if g["state"] == "fail"),
        "select_data": {"list": name, "fingerprint": p["fingerprint"]},
        "program": {"lines": rows, "caption": "Values that change", "unit": "value",
                    "none": "No value changes: confirming puts the values shown in force"},
        "operands": [{"name": "network", "value": name},
                     {"name": "stage", "value": p["stage"].get("words", "")},
                     {"name": "values now", "value": H.policy_fingerprint(p["before"])},
                     {"name": "confirmed now", "value": p["confirmed"].get("fingerprint")
                      or "nothing confirmed"},
                     {"name": "values after", "value": p["policy_fingerprint"]},
                     {"name": "preview", "value": p["fingerprint"]}],
        "gates": [gate(g["name"], g["state"], g["why"]) for g in p["gates"]],
    }
    return build(action="heal_policy", summary=summary, targets=[target], what_not=what_not,
                 nothing_left_out="", confirm=confirm)
