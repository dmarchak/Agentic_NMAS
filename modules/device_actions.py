"""The device page's actions on v2 (7.3; the operator's mockup, signed off 2026-10-02, the
mockups' "Device actions on v2" page): each operation's card, drawn in place of the tab's
content. The preview, the confirm and the result are the operation's own (the same job, the
same apply, the same builders the JSON routes use); this module only turns them into what one
card draws for ONE device, with the operands a person checks one level down.

Built in the order capture, persist, rotate, deploy with Mode B. Capture first:

- the preview: what it records, what it will not do, the difference from the golden now,
  the operands (the golden now, this read, committed intent), the checks, and the confirm
  bound to this read's hash; a preview that knows nothing would be recorded says so and
  offers no confirm;
- the result: what happened (the commit, who, when), what is still true (intent), what next,
  and every refusal naming the comparison it made and both operands.

Reads only: every value here comes from the job, the apply, or git.
"""

import logging
from modules import words as W
import time

log = logging.getLogger(__name__)

VERIFIED_GATE = "You are a verified person"


def _shown(actor: str) -> str:
    """A person as a card draws them (board E2a): their display name, never their identity."""
    from modules import identity

    return identity.display_name(actor or "")


def _golden_now(repo: str, host: str) -> dict:
    """The device's committed golden now: ``{"commit", "at"}``, or {} when it has none."""
    from modules.nsot import manifest as _m
    from modules.nsot.repo import committed_golden_for, git

    try:
        record = committed_golden_for(repo, _m.find_by_name(repo, host)[1])
    except Exception as exc:                          # noqa: BLE001
        log.warning("device_actions: %s's saved config could not be read: %s", host, exc)
        return {"error": str(exc)}
    commit = record.get("commit") or ""
    if not commit:
        return {}
    rc, out, _ = git(repo, "log", "-1", "--format=%cI", commit)
    return {"commit": commit[:10], "at": out.strip() if rc == 0 else ""}


def _intent_commit(repo: str, host: str) -> dict:
    from modules.nsot import hostvars

    try:
        return hostvars.last_intent_commit(repo, host)
    except Exception as exc:                          # noqa: BLE001
        log.warning("device_actions: %s's intent commit could not be read: %s", host, exc)
        return {"error": str(exc)}


def _operand(target: dict, name: str) -> str:
    return next((o.get("value", "") for o in target.get("operands") or []
                 if o.get("name") == name), "")


#: Capture's steps, on the one stepper (`run_stepper.at_step`): the read is the job; the
#: preview and the record follow it, the record only once a person confirms.
CAPTURE_STEPS = (("read", "Read running config"),
                 ("preview", "Compare with saved"),
                 ("record", "Record once confirmed"))


def capture_card(ref, host: str, job_id: str, got, viewer: dict = None) -> dict:
    """The capture card for *host* from the preview job *got* (`capture_job.get`, or None):
    ``{"state": "reading"|"failed"|"unknown"|"preview", ...}``. *viewer* is who would confirm,
    decided NOW (`preview_confirm.confirm_part`): the preview's own confirm part was decided when
    the read started, and says "nothing to confirm" for a device that equals its golden."""
    card = {"op": "capture", "host": host, "list": ref.name, "job": job_id}
    if got is None:
        return dict(card, state="unknown")
    if got.get("kind") == RECORD_KIND:
        return _record_card(card, host, got)
    if got["state"] == "running":
        from modules import run_stepper
        return dict(card, state="reading", elapsed_s=got.get("elapsed_s"),
                    run=run_stepper.at_step(host, "Save running config progress", CAPTURE_STEPS, 0,
                                            elapsed_s=got.get("elapsed_s"),
                                            note="waits on the device's running configuration"))
    if got["state"] == "failed":
        return dict(card, state="failed", error=got.get("error") or "no reason was recorded")
    preview = (got.get("payload") or {}).get("preview") or {}
    # The preview splits a target: its state and the hash the confirm is bound to are part 1
    # (`what`), its program, operands and gates are its own parts (`targets`).
    target = next((t for t in preview.get("targets") or [] if t.get("name") == host), None)
    chosen = next((t for t in (preview.get("what") or {}).get("targets") or []
                   if t.get("name") == host), None)
    if target is None or chosen is None:
        return dict(card, state="failed",
                    error=f"the preview holds no read of {host}, so nothing can be confirmed")
    what_not = [i for i in preview.get("what_not", {}).get("items") or []
                if i.get("target") == host]
    departs = next((i for i in what_not if i.get("kind") == "departs_from_intent"), None)
    read = chosen.get("state") != "unread"
    viewer = viewer or {"may": False, "statement": "nobody is identified"}
    gates = list(target.get("gates") or [])
    gates.append({"name": VERIFIED_GATE, "state": "pass" if viewer.get("may") else "fail",
                  # The person by name when they may (the mockup); else why not.
                  "detail": (_shown(viewer.get("actor")) if viewer.get("may")
                             and viewer.get("actor") else viewer.get("statement", ""))})
    # A shrink committed intent does not explain is answered by the person's reason, taken on
    # this card (C486): its gate fails until then, and it alone does not withhold the confirm.
    acknowledge = (target.get("acknowledge") or {}).get("prompt", "")
    from modules.preview_confirm import STRUCTURE_GATE
    failing = [g for g in gates if g.get("state") == "fail"
               and not (acknowledge and g.get("name") == STRUCTURE_GATE)]
    if acknowledge:
        # Answered by the reason this card takes (C1857): drawn as checked at confirm, never
        # "fail" beside the confirm it does not withhold.
        gates = [dict(g, state="at_apply",
                      detail=(g.get("detail") or "").replace(
                          "recorded only with your reason below",
                          "your reason below is checked at confirm, and nothing is recorded "
                          "without it"))
                 if g.get("name") == STRUCTURE_GATE and g.get("state") == "fail" else g
                 for g in gates]
    changed = chosen.get("state") == "capturable"
    finished = got.get("finished_at") or time.time()
    card.update(
        state="preview", read=read,
        error=next((i.get("text", "") for i in what_not if i.get("kind") == "unread"), ""),
        changed=changed, diff=list((target.get("program") or {}).get("lines") or []),
        comment_only=changed and bool((target.get("program") or {}).get("comment_only")),
        hash=(chosen.get("select_data") or {}).get("hash", ""),
        read_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(finished)),
        read_in=_operand(target, "read in"),
        intent={"sentence": _operand(target, "committed intent"),
                "departs": departs is not None,
                "lines": list((departs or {}).get("lines") or [])},
        golden=_golden_now(ref.repo_dir, host), intent_commit=_intent_commit(ref.repo_dir, host),
        gates=gates, failing=failing, held=held(gates),
        # The prompt for the reason, which the confirm carries and the save records (C486).
        acknowledge=acknowledge,
        may=bool(read and changed and not failing))
    return card


#: The kind of the job that records a confirmed capture (`capture_record_start`), whose card is
#: the result's; the preview's job is `capture_job.start`'s default kind.
RECORD_KIND = "capture record"
#: It announces the card's key, and what a golden commit moves (`invalidation.ANNOUNCERS`).
RECORD_ANNOUNCE_KEYS = ("capture_preview", "goldens", "remote", "baselines", "drift",
                        "approvals")
RECORD_ANNOUNCER = "capture-record"


def _record_card(card: dict, host: str, got: dict) -> dict:
    """The capture card for a record job (`capture_record_start`): recording, its result (the
    payload, the result card built and masked in the job), or why there is none."""
    if got["state"] == "running":
        from modules import run_stepper
        return dict(card, state="reading", recording=True, elapsed_s=got.get("elapsed_s"),
                    run=run_stepper.at_step(host, "Save running config progress", CAPTURE_STEPS, 2,
                                            elapsed_s=got.get("elapsed_s"),
                                            note="reads it again and records it only if it is "
                                                 "the one you confirmed"))
    payload = got.get("payload") or {}
    if got["state"] == "failed" or payload.get("state") != "result":
        return dict(card, state="failed", error=got.get("error") or "the record did not finish")
    return dict(payload, job=card["job"])


def capture_record_start(ref, host: str, confirmed: str, acknowledged: dict, reason: str, *,
                         shown: str, actor_kind: str) -> str:
    """Record *host*'s confirmed capture as a job (`routes.golden.apply_captures`: the device
    read again, refused if it moved, held, one commit), and return its id. The request answers
    at once with the card that waits for it, as the preview's does. Called in the request: who
    commits is decided here (`identity.request_actor()`, the apply's own default), *shown* and
    *actor_kind* who the card names as recording it. The payload is the result card, masked."""
    from modules import identity
    from modules.nsot import capture_job
    from modules.outbound import mask_payload

    actor = identity.request_actor()

    def work(_job):
        from routes.golden import apply_captures
        got = apply_captures(ref.name, {host: confirmed}, fleet=False, acknowledged=acknowledged,
                             approvals={}, actor=actor)
        return mask_payload(capture_result_card(ref, host, got, confirmed, shown, actor_kind,
                                                reason=reason))
    return capture_job.start(ref.name, f"Record {host}'s running config", actor, work,
                             kind=RECORD_KIND, announce_keys=RECORD_ANNOUNCE_KEYS,
                             announcer=RECORD_ANNOUNCER, device=host, card="capture")


#: A result's outcome -> (its heading chip, its level).
RESULT_WORDS = {"captured": ("Recorded", "ok"),
                "unchanged": ("Unchanged: nothing recorded", "muted"),
                "moved": ("Not recorded", "warn"), "busy": ("Not recorded", "warn"),
                "unread": ("Not recorded", "warn"), "not_recorded": ("Not recorded", "danger")}


def capture_result_card(ref, host: str, got: dict, confirmed: str, actor: str,
                        actor_kind: str, reason: str = "") -> dict:
    """The result card for *host* from `routes.golden.apply_captures`' answer *got*; *reason*
    is the person's reason for a shrink intent does not explain, when one was given."""
    outcome = next((o for o in got.get("outcomes") or [] if o.get("device") == host),
                   {"device": host, "outcome": "unread",
                    "reason": "the apply returned no outcome for this device"})
    kind = outcome.get("outcome", "unread")
    chip, level = RESULT_WORDS.get(kind, (kind, "warn"))
    save = got.get("save") or {}
    phases = ((got.get("timing") or {}).get("phases_s") or {}).get(host) or {}
    intent = outcome.get("intent") or {}
    if kind == "captured" and intent.get("state") != "match":
        # Recorded, but not at its committed intent: never green over that (C1273), the
        # same judgement `preview_confirm.capture_result` makes ("partial"); the chip leads
        # with the state to act on, which "What next" answers.
        chip = ("Recorded; differs from intent" if intent.get("state") == "differs"
                else "Recorded; intent not compared")
        level = "warn"
    from modules.nsot.intent_match import explain
    return {"op": "capture", "state": "result", "host": host, "list": ref.name,
            "outcome": kind, "chip": chip, "level": level,
            "reason": outcome.get("reason", ""),
            "confirmed": confirmed, "current": outcome.get("current_hash", ""),
            "commit": (save.get("commit") or "")[:10] if kind == "captured" else "",
            "comment_only": kind == "captured" and bool(outcome.get("comment_only")),
            "actor": actor, "verified": actor_kind == "person",
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "read_in": (f"connect {phases.get('connect_s')} s, show running-config "
                        + ("not reached" if phases.get("read_s") is None
                           else f"{phases.get('read_s')} s")) if phases else "not timed",
            # Drawn as recorded only where the commit carries it: a reason sent for a capture
            # that lost nothing is not on the commit, and the card must not say it is.
            "reason_given": reason if any(
                s.startswith(f"Structural-Change: {host} ") and "acknowledged:" in s
                for s in save.get("structural") or []) else "",
            "intent": {"departs": intent.get("state") == "differs",
                       "unknown": intent.get("state") not in ("match", "differs"),
                       "sentence": explain(intent) if intent else "not compared",
                       "lines": list(intent.get("lines") or []),
                       # Which way it departs decides what next (C486): a `-` line is on the
                       # device and not in intent (Mode B takes it off), a `+` line is in
                       # intent and not on the device (a deploy sends it, a restore puts back
                       # an earlier state). `intent_match.explain` reads them the same way.
                       "device_has_extra": any(l.startswith("- ")
                                               for l in intent.get("lines") or []),
                       "device_lacks": any(l.startswith("+ ")
                                           for l in intent.get("lines") or [])}}


def _named(item: dict) -> str:
    """One What will not happen item as the card's words, its lines named after it: the card
    draws the words alone, so an item's lines are said in them, whatever its kind, as the
    preview's own list draws them (`_preview_parts.html`; C1359: a line kept because it shares
    a setting key was said to exist and never which; C853: a revert's kept later commits)."""
    text = item.get("text", "")
    lines = [str(x) for x in item.get("lines") or []]
    if lines:
        return text.rstrip(".") + ": " + "; ".join(lines)
    return text


def _one_target(preview: dict, host: str, viewer: dict) -> dict:
    """The parts of a one-device preview (`preview_confirm.build`) a card draws: part 1's
    state and the data the confirm carries, the target's program, operands and gates, what
    will not happen, and the verified-person check decided NOW from *viewer*."""
    target = next((t for t in preview.get("targets") or [] if t.get("name") == host), {})
    chosen = next((t for t in (preview.get("what") or {}).get("targets") or []
                   if t.get("name") == host), {})
    viewer = viewer or {"may": False, "statement": "nobody is identified"}
    gates = list(target.get("gates") or [])
    gates.append({"name": VERIFIED_GATE, "state": "pass" if viewer.get("may") else "fail",
                  "detail": (_shown(viewer.get("actor")) if viewer.get("may")
                             and viewer.get("actor") else viewer.get("statement", ""))})
    failing = [g for g in gates if g.get("state") == "fail"]
    return {"target": target, "chosen": chosen, "gates": gates, "failing": failing,
            "what_not": [_named(i) for i in (preview.get("what_not") or {}).get("items")
                         or [] if i.get("target") == host],
            "may": bool(chosen.get("selectable")) and not failing}


def persist_card(ref, host: str, preview: dict, viewer: dict) -> dict:
    """The persist card for *host* from `preview_confirm.persist_preview`'s preview. The
    plan contacts no device, so the card is drawn at once, never as a job; ``reads`` asks
    its part to read what saving changes (C886) when the plan could run (`persist_effect`)."""
    t = _one_target(preview, host, viewer)
    program = t["target"].get("program") or {}
    confirm = preview.get("confirm") or {}
    return {"op": "persist", "state": "preview", "host": host, "list": ref.name,
            "summary": (preview.get("what") or {}).get("summary", ""),
            "sent": list(program.get("lines") or []),
            "then": [line for n in program.get("notes") or [] for line in n.get("lines") or []],
            "none": program.get("none", ""),
            "what_not": t["what_not"], "operands": list(t["target"].get("operands") or []),
            "gates": t["gates"], "failing": t["failing"], "may": t["may"],
            "held": held(t["gates"]),
            "reads": bool(t["chosen"].get("selectable")),
            "hash": (t["chosen"].get("select_data") or {}).get("hash", ""),
            "effect": confirm.get("effect", ""), "button": confirm.get("button", "")}


def persist_effect(ref, host: str, job_id: str, got) -> dict:
    """Persist's preview read for its job (`capture_job.get`, or None), as the card's part
    draws it (C886): reading, what startup gains and loses, or why it was not read."""
    part = {"host": host, "list": ref.name, "job": job_id}
    if got is None:
        return dict(part, state="failed", error=(
            "this server holds no record of that read (it expired or the server restarted); "
            "preview again"))
    if got["state"] == "running":
        return dict(part, state="reading")
    if got["state"] == "failed":
        return dict(part, state="failed", error=got.get("error") or "no reason was recorded")
    e = got.get("payload") or {}
    if not e.get("ok"):
        return dict(part, state="failed", error=e.get("error") or "not read")
    # `ok` is the state already ("read"), never drawn twice.
    return dict(part, state="read", e={k: v for k, v in e.items() if k != "ok"})


#: A persist result's state -> (its heading chip, its level).
PERSIST_WORDS = {"persisted": ("Persisted", "ok"),
                 "not_persisted": ("Saved, NOT persisted", "danger"),
                 "refused": ("Refused: nothing was sent", "warn")}


def persist_result_card(ref, host: str, out: dict, result: dict) -> dict:
    """The result card from `persist_op.apply`'s answer *out* and `persist_result`'s
    *result* (C1155: its words were once today's page's, which left at P7-22)."""
    state = out.get("state") or "unknown"
    chip, level = PERSIST_WORDS.get(state, ("Could not be established", "danger"))
    return {"op": "persist", "state": "result", "host": host, "list": ref.name,
            "outcome": state, "chip": chip, "level": level,
            "summary": (result.get("happened") or {}).get("summary", ""),
            "record": (result.get("record") or {}).get("statement", ""),
            "not_watched": result.get("not_watched", ""),
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def rekey_card(ref, host: str, preview: dict, viewer: dict) -> dict:
    """The re-key card for *host* from `preview_confirm.rekey_preview`'s preview (C906), whose
    plan read the device's key with no credential. The two keys lead: they are the decision."""
    t = _one_target(preview, host, viewer)
    program = t["target"].get("program") or {}
    confirm = preview.get("confirm") or {}
    operands = list(t["target"].get("operands") or [])
    pair = [o for o in operands if o.get("name") in ("key Mercury holds",
                                                     "key the device answers with now")]
    return {"op": "rekey", "state": "preview", "host": host, "list": ref.name,
            "summary": (preview.get("what") or {}).get("summary", ""),
            "steps": list(program.get("lines") or []), "none": program.get("none", ""),
            "key_pair": pair,
            "what_not": t["what_not"],
            "operands": [o for o in operands if o not in pair],
            "gates": t["gates"], "failing": t["failing"], "may": t["may"],
            "held": held(t["gates"]),
            "hash": (t["chosen"].get("select_data") or {}).get("hash", ""),
            "effect": confirm.get("effect", ""), "button": confirm.get("button", "")}


#: A re-key result's state -> (its heading chip, its level).
REKEY_WORDS = {"rekeyed": ("New key accepted", "ok"),
               "not_verified": ("Kept, NOT verified", "danger"),
               "refused": ("Refused: nothing was kept", "warn")}


def rekey_result_card(ref, host: str, out: dict, result: dict) -> dict:
    """The result card from `rekey_op.apply`'s answer *out* and `rekey_result`'s *result*."""
    state = out.get("state") or "unknown"
    chip, level = REKEY_WORDS.get(state, ("Could not be established", "danger"))
    return {"op": "rekey", "state": "result", "host": host, "list": ref.name,
            "outcome": state, "chip": chip, "level": level,
            "summary": (result.get("happened") or {}).get("summary", ""),
            "record": (result.get("record") or {}).get("statement", ""),
            "not_watched": result.get("not_watched", ""),
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def held(gates: list) -> bool:
    """Whether a card was refused because another operation holds its device: it then
    listens for the hold's release (`device_holds`) and reads again."""
    from modules.preview_confirm import BUSY_GATE
    return any(g.get("name") == BUSY_GATE and g.get("state") == "fail" for g in gates or [])


def rotate_card(ref, host: str, preview: dict, viewer: dict) -> dict:
    """The rotate card for *host* from `preview_confirm.rotate_preview`'s preview, whose
    plan read the device's account line LIVE."""
    t = _one_target(preview, host, viewer)
    program = t["target"].get("program") or {}
    confirm = preview.get("confirm") or {}
    return {"op": "rotate", "state": "preview", "host": host, "list": ref.name,
            "summary": (preview.get("what") or {}).get("summary", ""),
            "sent": list(program.get("lines") or []),
            "then": [line for n in program.get("notes") or [] for line in n.get("lines") or []],
            "none": program.get("none", ""),
            "what_not": t["what_not"], "operands": list(t["target"].get("operands") or []),
            "gates": t["gates"], "failing": t["failing"], "may": t["may"],
            "held": held(t["gates"]),
            # When this card was drawn: freed, it shows a rotation that ended since (C537).
            "drawn_at": int(time.time()),
            "fingerprint": (t["chosen"].get("select_data") or {}).get("fingerprint", ""),
            "effect": confirm.get("effect", ""), "button": confirm.get("button", "")}


#: A rotation result's level -> the card's level.
ROTATE_LEVELS = {"success": "ok", "partial": "warn", "failed": "danger"}


#: Every job-backed card and the steps its running state draws (C370, the operator: the
#: signed-off stepper on every job-backed v2 card): ``(module, attribute)`` of the operation's
#: declared STEPS and DETOURS, or a reason it draws none. Persist, deploy and Mode B join as
#: they land as jobs. tests/test_job_stepper.py holds every job card in the templates to this.
JOB_STEPPERS = {
    "rotate": ("modules.nsot.rotate_op", "STEPS", "DETOURS"),
    # The pipeline notes each stage as it STARTS (rotation notes a step once done).
    "deploy": ("modules.pipeline", "STEPS", None, "starts"),
    # A restore runs the same pipeline (`run_targets`), as a job.
    "restore": ("modules.pipeline", "STEPS", None, "starts"),
    "capture": ("one step: the preview's read of the device, which holds nothing and so notes "
                "no progress; its card draws CAPTURE_STEPS on the one stepper, the read running "
                "for the job's own time (`run_stepper.at_step`)"),
    # Reload (P.14): each step noted once done.
    "reload": ("modules.nsot.reload_op", "STEPS", None),
    # Adopt (board G): each step noted once it ends.
    "adopt": ("modules.nsot.adopt", "STEPPER", None),
    # Restore intent (board restore-or-keep G): each step noted as it begins.
    "restore_intent": ("modules.nsot.restore_intent", "STEPPER", "DETOURS", "starts"),
    "heal_run": ("a self-healing run: its own recorded steps, the act's, drawn on the one "
                 "stepper from the run's record once it ends (`run_stepper.from_record`, "
                 "`heal.run_card`); while it applies, the deploy's stages are its hold's"),
    "diagnose": ("one job: the runbook's reads, each device held for the diagnosis only while "
                 "its reads run (DiagnosisLock), noting no step to the device hold; its card "
                 "waits on nmas:diagnosis and draws every step, read and hypothesis once the "
                 "run ends (board H's artboard J)"),
    "read_account_probe": ("one job: the probe's reads and refusals as the read-only account, "
                           "the device held for the run (`read_account_probe.run`), noting no "
                           "step to the hold; its card draws Credentials' probe states "
                           "(`read_account_op.job_view`): running, then the verdict and each "
                           "row once it ends (C3539)"),
}

#: A reload's outcome -> (its heading chip, its level). Only `reloaded` is green.
RELOAD_WORDS = {"reloaded": ("Reloaded and verified", "ok"),
                "differs": ("Back, running something else", "danger"),
                "unverified": ("Back, not verified", "warn"),
                # C2240: verify stops at once on a key Mercury does not hold (C2239's case).
                "host_key_changed": ("Back with a new SSH host key", "danger"),
                "not_back": ("Not back", "danger"),
                "moved": ("Not reloaded: it moved", "warn"),
                "refused": ("Not reloaded: a gate fails", "warn"),
                "unread": ("Not reloaded: unread", "warn"),
                "no_window": ("Not reloaded: no window", "warn"),
                "busy": ("Not reloaded: held", "warn")}
#: Verify again's outcome (C2240) -> (its chip, its level): what the reload's record lacked.
VERIFY_WORDS = {"reloaded": ("Back, verified", "ok"),
                "differs": ("Back, running something else than its saved config", "danger"),
                "unverified": ("Still not verified", "warn"),
                "host_key_changed": ("Back with a new SSH host key", "danger"),
                "busy": ("Not verified: held", "warn")}


def _window_now(list_name: str, host: str):
    """The planned-restart window *host* is inside now, as a running Reload draws it (C1066:
    "declared until" showed only in What happened, after the run): ``{"until", "by"}``, or
    None before the run has declared it. One read of the planned-restart record."""
    from modules import restarts

    held = restarts.holding(host, list_name, time.time())
    if held is None:
        return None
    return {"until": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(held["end"])),
            "by": (held["window"] or {}).get("by") or ""}


def reload_job_card(ref, host: str, job_id: str, got, may: dict = None) -> dict:
    """The Reload card for its job (`capture_job.get`, or None): the preview's read running,
    the preview with its gates and its confirm, the run with its stepper, or the result."""
    card = {"op": "reload", "host": host, "list": ref.name, "job": job_id}
    if got is None:
        return dict(card, state="unknown")
    verify = got.get("kind") == "reload_verify"
    run = got.get("kind") == "reload" or verify
    if got["state"] == "running":
        return dict(card, state="reloading", verify=verify,
                    steps=job_steps("reload_verify" if verify else "reload", ref.name, host),
                    effects=None if verify else _effects(ref, host),
                    window=None if verify else _window_now(ref.name, host)) \
            if run else dict(card, state="reading")
    if got["state"] == "failed":
        return dict(card, state="failed", error=got.get("error") or "no reason was recorded")
    p = got.get("payload") or {}
    if not run:
        if not p.get("ok"):
            return dict(card, state="failed", error=p.get("error") or "not read")
        may = may or {"may": False, "statement": "nobody is identified"}
        return dict(card, state="preview", p=p, may=may,
                    can=bool(may.get("may")) and not p.get("failing"))
    chip, level = (VERIFY_WORDS if verify else RELOAD_WORDS).get(
        p.get("outcome", ""), (f"Not reloaded: {p.get('outcome') or 'no outcome'}", "warn"))
    # A window whose Grafana silence could not be set (the token refused, Grafana down): the
    # reload went ahead and its alerts fired as an outage's would, so the card says so plainly
    # and is never green over it (the operator, 2026-10-17).
    window = p.get("window") or {}
    alerts = ""
    if (window.get("silence") or {}).get("state") == "failed":
        words = window.get("silence_words") or ""
        alerts = ("Grafana's alerts were NOT silenced during this reload: "
                  + (words.split(": ", 1)[1] if words.startswith("Grafana's alerts are NOT "
                                                                  "silenced: ") else
                     words or "no reason was recorded"))
        level = "warn" if level == "ok" else level
    # What happened names each step in the stepper's words (C938: it drew the keys, "wait:").
    from modules.nsot import reload_op
    steps = reload_op.VERIFY_STEPS if verify else reload_op.STEPS
    step_words = {key: words for key, words, *_rest in steps}
    return dict(card, state="result", r=p, chip=chip, level=level, alerts=alerts,
                step_words=step_words,
                effects=(_effects(ref, host, since=window.get("from", ""))
                         if window and not verify else None))


#: Restore intent's result (`restore_intent.RESULTS`) -> (its heading chip, its level). Only
#: `restored` is green; a device left neither at intent nor as it was is red.
RESTORE_INTENT_WORDS = {"restored": ("Restored, verified at intent", "ok"),
                        "not restored": ("Not restored", "warn"),
                        "rolled back": ("Not at intent: rolled back", "warn"),
                        "NOT rolled back": ("Not at intent, NOT rolled back", "danger"),
                        "unverified": ("Replaced, not verified", "danger")}


def restore_intent_job_card(ref, host: str, job_id: str, got, may: dict = None) -> dict:
    """The Restore intent card for its job (`capture_job.get`, or None): the preview's read
    running, the preview with its checks and its confirm, the run with its stepper, or the
    result (board restore-or-keep E and G)."""
    from modules.nsot import restore_intent

    card = {"op": "restore_intent", "host": host, "list": ref.name, "job": job_id}
    if got is None:
        return dict(card, state="unknown")
    run = got.get("kind") == restore_intent.KIND
    if got["state"] == "running":
        return dict(card, state="restoring",
                    steps=job_steps("restore_intent", ref.name, host)) \
            if run else dict(card, state="reading")
    if got["state"] == "failed":
        # *run*: the run's job raised, so what was sent is the receipt's to say, never
        # "nothing was sent".
        return dict(card, state="failed", run=run,
                    error=got.get("error") or "no reason was recorded")
    p = got.get("payload") or {}
    if not run:
        if not p.get("ok"):
            return dict(card, state="failed", error=(p.get("error") or "not read")
                        .removeprefix("Not restored: ").removesuffix(" Nothing was sent.")
                        .rstrip("."))
        may = may or {"may": False, "statement": "nobody is identified"}
        return dict(card, state="preview", p=p, may=may,
                    can=bool(may.get("may")) and not p.get("failing")
                    and not p.get("at_intent"))
    if not p.get("result"):
        # Refused before anything was sent (the device held, its hold unreadable, the run's
        # own read and judge): said as the refusal it is.
        return dict(card, state="refused", error=p.get("error") or "no reason was recorded")
    chip, level = RESTORE_INTENT_WORDS.get(
        p["result"], (f"Not restored: {p['result']}", "warn"))
    if level == "ok" and not ((p.get("receipt") or {}).get("written")
                              and (p.get("golden") or {}).get("ok")):
        # At intent, its record not whole: never green over a partial (the slice 3 review's
        # M2); the steps below say which part.
        chip, level = "Restored, NOT recorded", "warn"
    return dict(card, state="result", r=p, chip=chip, level=level)


def _effects(ref, host: str, since: str = ""):
    """Board PS: the reload's Expected effects, Unexpected during and Overdue
    (`planned_state.expected_effects`), for its window; None when no window is recorded yet
    (the run has not reached its window step) or the record cannot be read."""
    from modules import planned_state

    window = planned_state.window_of(host, ref.name, "reload", since)
    if not window:
        return None
    got = planned_state.expected_effects(window, ref.name)
    # What the card draws, no more (each effect's words already name its devices).
    keep = {"effects": ("what", "predicted_by", "state", "back_by"),
            "unexpected": ("what", "source"), "overdue": ("what", "back_by")}
    return dict({k: [{f: e.get(f) for f in fields} for e in got[k]]
                 for k, fields in keep.items()}, errors=got["errors"])


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def stepper(steps, progress, *, detours=None, now=None, starts=False) -> list:
    """The signed-off stepper's rows (NSOT_GUI_BRIEF 10a) for a running job: the operation's
    DECLARED *steps* (``(key, words, waits, names)``), each done (with how long it took),
    running (since when, what it waits on, the last thing it did) or waiting, read from the
    hold's progress trail (`device_ops.note`: ``{"step", "at", "trail": [[name, at], ...]}``).
    A step is done once its last name is noted; with *starts* (an operation that notes a step
    as it begins, the pipeline), a noted name is the step now running. With no progress (the
    hold not taken yet, or held by another process) the first step runs, from now."""
    now = time.time() if now is None else now
    index = {name: i for i, s in enumerate(steps) for name in s[3]}
    keys = [s[0] for s in steps]
    index.update({name: keys.index(key) for name, key in (detours or {}).items()})
    progress = progress or {}
    trail = progress.get("trail") or ([[progress["step"], progress["at"]]]
                                      if progress.get("at") else [])
    # C887: an operation that notes each step as it begins (`starts`, the pipeline) begins its
    # first step at the first DECLARED step it noted. A batch holds every device from its
    # start, so the trail opens with the hold and "waiting its turn"; counting from there
    # charged the wait for the turn to the first step ("NetBox record 104 s" in the walk W1,
    # 176 s for a batch's third device in an IP SLA send).
    first = next((at for name, at in trail if name in index), None) if starts else None
    begun = first if first is not None else (trail[0][1] if trail else now)
    ends, current, last = {}, 0, ""
    for name, at in trail:
        if name not in index:
            continue
        i = index[name]
        for j in range(i):
            ends.setdefault(j, at)
        last = name
        if name == steps[i][3][-1] and not starts:
            ends[i], current = at, i + 1
        else:
            current = i
    rows, started = [], begun
    for i, (key, words, waits, _names) in enumerate(steps):
        if i < current:
            end = ends.get(i, started)
            # C4597: when it began, from the trail itself, so a stage's time is never rebuilt
            # from the next step's whole second less a rounded duration (a second late).
            rows.append({"key": key, "words": words, "state": "done",
                         "took_s": round(max(0.0, end - started)), "began": _iso(started)})
            started = end
        elif i == current:
            # A step whose waits depend on how it was noted (the pipeline's verify: QUICK or
            # FULL) says the one it was noted under, never a guess.
            noted = last if index.get(last) == i else ""
            said = (waits.get(noted) or next(iter(waits.values()), "")
                    if isinstance(waits, dict) else waits)
            # C741: an operation that notes a step as it BEGINS (`starts`) noted the running
            # step itself, so it is not "last done"; only a finished part of the step is.
            done_part = "" if starts else noted
            rows.append({"key": key, "words": words, "state": "running", "since": _iso(started),
                         "took_s": round(max(0.0, now - started)), "waits": said,
                         "last": done_part})
        else:
            rows.append({"key": key, "words": words, "state": "waiting"})
    return rows


def waited_for_turn(steps, trail) -> int:
    """C887: the seconds a device waited for its turn in a batch, from the hold's first note to
    the first DECLARED step it noted (0 with no declared step noted yet, or none waited)."""
    names = {name for s in steps for name in s[3]}
    first = next((at for name, at in trail or [] if name in names), None)
    if first is None or not trail:
        return 0
    return round(max(0.0, first - trail[0][1]))


def job_steps(op: str, list_name: str, host: str, *, now=None, holder: dict = None) -> list:
    """The stepper rows for *op*'s running job on *host*, from its declared steps and the
    device's hold (*holder* when the caller has read it already: `planned_state` reads every
    hold of a network once); [] for a card that declares why it draws none.
    ``reload_verify`` is the Reload card's Verify again (C2240), its job on the same card,
    its steps its own."""
    import importlib

    from modules.nsot import device_ops

    ref = (("modules.nsot.reload_op", "VERIFY_STEPS", None) if op == "reload_verify"
           else JOB_STEPPERS[op])
    if isinstance(ref, str):
        return []
    mod = importlib.import_module(ref[0])
    holder = (device_ops.holder(list_name, host) if holder is None else holder) or {}
    return stepper(getattr(mod, ref[1]), holder.get("progress"),
                   detours=getattr(mod, ref[2], None) if ref[2] else None, now=now,
                   starts=len(ref) > 3 and ref[3] == "starts")


#: The stages of the operations whose own pages read their steps (C3163):
#: ``op -> (module, its stage table, its steps' table)``.
PAGE_STAGES = {
    "console_survey": ("modules.nsot.console_ztp", "SURVEY_STAGES", "SURVEY_STEPS"),
    "console_kickstart": ("modules.nsot.console_ztp", "KICKSTART_STAGES", "KICKSTART_STEPS"),
    "console_onboard": ("modules.nsot.oob_onboard", "RUN_STAGES", "STEPS"),
    "controller_deploy": ("modules.sdn_apps_page", "RUN_STAGES", "RUN_STEPS"),
}


def job_stages(op: str) -> tuple:
    """*op*'s declared stages (its module's ``STAGES``: ``((key, name, step keys), ...)``,
    `run_stepper.stages`; another page's, `PAGE_STAGES`), or () for an operation
    drawn as its steps alone (C3163)."""
    import importlib

    if op in PAGE_STAGES:
        mod, table, _steps = PAGE_STAGES[op]
        return getattr(importlib.import_module(mod), table)
    ref = JOB_STEPPERS.get(op)
    if not isinstance(ref, tuple):
        return ()
    return tuple(getattr(importlib.import_module(ref[0]), "STAGES", ()) or ())


def rotate_job_card(ref, host: str, job_id: str, got) -> dict:
    """The rotate card for its job (`capture_job.get`, or None): rotating with its stepper,
    its result, or why there is none. The result is `rotate_result`'s words (C1155).
    """
    card = {"op": "rotate", "host": host, "list": ref.name, "job": job_id}
    if got is None:
        return dict(card, state="unknown")
    if got["state"] == "running":
        return dict(card, state="rotating", elapsed_s=got.get("elapsed_s"),
                    steps=job_steps("rotate", ref.name, host))
    if got["state"] == "failed":
        return dict(card, state="failed", error=got.get("error") or "no reason was recorded")
    result = (got.get("payload") or {}).get("result") or {}
    target = ((result.get("happened") or {}).get("targets") or [{}])[0]
    checks = ((result.get("targets") or [{}])[0].get("checks") or {})
    nxt = result.get("next") or {}
    return dict(card, state="result", level=ROTATE_LEVELS.get(result.get("level"), "danger"),
                outcome=target.get("outcome", "unknown"), words=target.get("words", ""),
                summary=(result.get("happened") or {}).get("summary", ""),
                verified=(checks.get("statements") or [checks.get("why", "")])[0],
                did_not=[i.get("text", "") for i in (result.get("did_not") or {}).get("items")
                         or [] if i.get("kind") != "not_doing"],
                record=(result.get("record") or {}).get("statement", ""),
                not_watched=result.get("not_watched", ""),
                next=nxt.get("text", ""), export=nxt.get("open") == "breakglass_export",
                # C541: rotated with its persistence not attempted: the card's button is Persist.
                persist=nxt.get("open") == "persist")


# ---------------------------------------------------------------------------
# Deploy, with Mode B (7.3; the device-actions canvas, boards 5 and 6): the device's whole
# committed intent, merge-only, with a dangerous line's stated reason and the residue a person
# ticks for removal, each reason in the hash; run as a job (`deploy_job`), its stepper the
# pipeline's stages; the result from the receipt the apply wrote.
# ---------------------------------------------------------------------------

def _declare_part(ref, entry: dict, pending: dict) -> dict:
    """The card's declarations (C506 phase 3, the board approved 2026-10-06): what is declared,
    each with what verify will require and its reason, carried as the form's own value between
    plans; what may be declared; and the new declaration being typed, with why it is not one
    yet."""
    import json

    from modules.nsot import expected_effects as fx
    from modules.nsot.convergence import window_for

    effects = entry.get("expected_effects") or {}
    offers = effects.get("offers") or {}

    def requires(d):
        if d.get("kind") == "moves":
            try:
                seconds = window_for(d["proto"], ref.name)["timeout"]
            except Exception:                  # noqa: BLE001
                seconds = None
            return (f"it must re-form on {d['to']} within "
                    + (f"{'OSPFv3' if d['proto'] == 'ospfv3' else 'OSPF'}'s settle window "
                       f"({seconds} s)" if seconds else "its protocol's settle window")
                    + ", or verify fails and the change is rolled back")
        if d.get("kind") == "ends":
            return "its loss is expected, and is not a failure"
        return "a smaller route table is recorded, and is not a failure"

    declared = [{"words": fx.words(d)[0].upper() + fx.words(d)[1:], "reason": d.get("reason", ""),
                 "requires": requires(d), "raw": json.dumps(fx.raw_of(d), sort_keys=True)}
                for d in entry.get("declared") or []]
    moves = [{"id": m["id"], "words": fx.offer_words(m)} for m in offers.get("moves") or []]
    ends = [{"id": e["id"], "words": fx.offer_words(e)} for e in offers.get("ends") or []]
    to = list(offers.get("to") or [])
    return {
        "declared": declared, "moves": moves, "to": to, "ends": ends,
        "routes_declared": any(d.get("kind") == "routes" for d in entry.get("declared") or []),
        "moves_none": ("" if moves and to else
                       "Nothing to move: the program drops no OSPF adjacency whose router-id "
                       "intent gives" if not moves else
                       "Nowhere to move it: the program brings up no interface with OSPF on it"),
        "ends_none": "" if ends else ("Nothing to end: committed intent gives this device no "
                                      "other adjacency with a known identity"),
        "pending": dict({"mv_id": "", "mv_to": "", "mv_why": "", "end_id": "", "end_why": "",
                         "rt_why": "", "problem": "", "open": ""}, **(pending or {})),
        "kinds": dict(fx.DECLARE_WORDS),
    }


def _changes_words(changes: int, lines: int) -> str:
    """C1786: "1 change (3 lines with context)", the operator's words; `lines` alone when
    every line is a change."""
    if not changes:
        return f"{lines} line{'' if lines == 1 else 's'}"
    return (f"{changes} change{'' if changes == 1 else 's'} "
            f"({lines} line{'' if lines == 1 else 's'} with context)")


def _deploy_notes(program: dict) -> list:
    """The deploy program's notes for the card: a plain note's title and lines (a re-created
    IP SLA operation's definition, a scoped plan's groups), and the plan's attribution (C867,
    D4 again: the card kept the title alone): the edit's commit and subject, any warning, and
    the added lines in their three groups, the monitoring profile's apart, each drawn before
    the confirm as today's wizard drew them."""
    out = []
    for n in program.get("notes") or []:
        note = {"title": n.get("title", ""), "lines": list(n.get("lines") or [])}
        if "from_this_edit" in n:
            note.update(attribution=True,
                        intent_commit=n.get("intent_commit") or "",
                        intent_subject=n.get("intent_subject") or "",
                        note=n.get("note") or "",
                        from_profile=list(n.get("from_profile") or []),
                        from_layers=list(n.get("from_layers") or []),
                        from_this_edit=list(n.get("from_this_edit") or []),
                        pre_existing=list(n.get("pre_existing") or []),
                        departures=list(n.get("departures") or []))
        out.append(note)
    # C1283: which verify runs after the push and why (`preview_confirm.verify_note`, the
    # pipeline's own classifier), as the plan's program part carries it.
    v = program.get("verify")
    if v and v.get("title"):
        out.append({"title": v["title"] + ".", "lines": list(v.get("lines") or [])})
    return out


def deploy_card(ref, host: str, entry: dict, preview: dict, viewer: dict, *,
                reasons=None, danger_reasons=None, pending=None) -> dict:
    """The deploy card for *host* from `routes.deploy.plan_devices`'s *entry* and
    `deploy_preview`'s *preview*, both masked (the ticked residue is the plan's own `removals`),
    *reasons* each ticked line's stated reason (by id), *danger_reasons* each dangerous line's (by its
    index in the plan's list): the form carries them and the plan is computed again with them,
    so the confirm binds the program on the screen."""
    reasons, danger_reasons = reasons or {}, danger_reasons or {}
    t = _one_target(preview, host, viewer)
    program = t["target"].get("program") or {}
    removals = entry.get("removals") or {}
    chosen = set(removals.get("ids") or [])
    residue = [{"id": r.get("id", ""),
                "text": " > ".join(list(r.get("chain") or []) + [str(r.get("line", "")).strip()]),
                "why_not": r.get("why_not", ""), "picked": r.get("id") in chosen,
                "reason": reasons.get(r.get("id"), "")}
               for r in entry.get("removable") or []]
    # C1283: how often each dangerous line was authorised on this device before, as the plan
    # read it (`receipts.prior_authorisations`, C140); an unreadable record is said, never
    # read as "never"; an absent one (no receipt yet) is never.
    prior = entry.get("prior_authorised") or {"state": "ok", "lines": {}}

    def before(line):
        if prior.get("state") not in ("ok", "absent"):
            return {"unread": True}
        e = (prior.get("lines") or {}).get(line.strip()) or {}
        return {"count": int(e.get("count") or 0), "last_actor": e.get("last_actor", ""),
                "last_reason": e.get("last_reason", "")}

    dangerous = [{"index": i, "line": line, "reason": danger_reasons.get(i, ""),
                  "before": before(line)}
                 for i, line in enumerate(entry.get("dangerous") or [])]
    waiting = entry.get("authorisation_ok") is False
    # Each line still waiting on its reason, and where that reason is typed (C1434): a ticked
    # removal's in its own Why box, any other line's in its reason box.
    from modules.nsot.authorisation import valid_keys
    from modules.preview_confirm import needs_reason
    given = set(valid_keys(entry.get("authorised") or []))
    ticked = set((entry.get("removals") or {}).get("keys") or [])
    waiting_for = [{"line": k, "where": "its Why box, beside the tick" if k in ticked
                    else "its reason box"}
                   for k in dict.fromkeys(needs_reason(entry)) if k not in given] \
        if waiting else []
    blocking = list(entry.get("blocking_reasons") or [])
    refused = entry.get("refused") or entry.get("error") or ""
    lines = list(program.get("lines") or [])
    # A line waiting on its reason fails the preview's own "dangerous lines" check (ticked
    # removals included), so `t["may"]` decides it; `waiting` only chooses the words.
    may = bool(t["may"]) and not blocking and not refused and bool(lines)
    # One click (C1434, the operator's bar of 2026-10-26): every reason field Deploy needs
    # filled, by its form name. Deploy carries the form and plans again with them before
    # anything is sent, so a Why typed and pressed at once is the Why sent. Only a card whose
    # one failing check is its reasons may be pressed once they are typed.
    from modules.preview_confirm import REASON_GATE
    needs = ([f"dz::{d['index']}" for d in dangerous]
             + [f"why::{r['id']}" for r in residue if r["picked"] and not r["why_not"]])
    reasons_only = (waiting and bool(lines) and not blocking and not refused
                    and bool(t["failing"])
                    and all(g.get("name") == REASON_GATE for g in t["failing"]))
    confirm = preview.get("confirm") or {}
    # The one device, never the batch's "the devices you tick… N of N… for each" (C408).
    removing = any(r["picked"] for r in residue)
    # C1786 (the operator's words, 2026-10-26: "1 change (3 lines with context)"): the draft's
    # one changed line and the program's three (the section it sits in, and the line leaving
    # it) are one change, said as one. The changes are the plan's own: each line intent adds
    # or replaces, and each removal ticked; the rest of the program is their context.
    changes = (len(entry.get("to_add") or [])
               + len((entry.get("removals") or {}).get("removed") or []))
    changes = changes if 0 < changes < len(lines) else 0
    summary = (f"Deploy {host}'s committed intent, merge-only"
               + (", with the lines you ticked for removal" if removing else "")
               + (f": {_changes_words(changes, len(lines))}, sent in order." if lines and changes
                  else f": exactly these {W.counted(len(lines), 'line')} {W.plural(len(lines), 'is', 'are')} sent, in order." if lines
                  # A build that was refused is a refusal, never "nothing to send" (finding
                  # 4b, C2286, 2026-11-01: it read as if the device matched).
                  else ": refused while building the program, so nothing is sent." if refused
                  else ": blocked, so nothing is sent (see its gates)." if blocking
                  else ": nothing to send."))
    # C984: the plan is computed against the saved config, and the apply reads the device
    # again and sends nothing if it has moved (`deploy.device_moved_reason`); a device the
    # last drift check found changed is said here, with Save its running config beside it,
    # never learnt only at apply. The Overview's own reading of that run (`drift_row`), one
    # read of the network's drift record.
    # Asked only of a network that exists: the drift record's path makes its network's folder
    # (`drift_check._state_file`), and a read creates no list (C51).
    from modules.device_page import drift_row
    from modules.nsot import listref
    drift = drift_row(ref, host) if listref.exists(ref.name) else {}
    drifted = ({"text": drift.get("text", ""), "at": drift.get("at") or ""}
               if drift.get("open") else None)
    return {"op": "deploy", "state": "preview", "host": host, "list": ref.name,
            "summary": summary, "drifted": drifted,
            "sent": lines, "none": program.get("none", ""),
            "changes_words": _changes_words(changes, len(lines)) if changes else "",
            "notes": _deploy_notes(program),
            "dangerous": dangerous, "residue": residue,
            # What the program is meant to do, derived (C506 phase 2), and declared (phase 3).
            "expected": program.get("expected") or {},
            "declare": _declare_part(ref, entry, pending),
            "waiting": waiting, "waiting_for": waiting_for,
            "needs": needs, "reasons_only": reasons_only,
            # The check the reasons decide: the page draws it "checking" while a reason
            # typed is planned again (C1847; nmas_v2.js `reasonTyped`).
            "reason_gate": REASON_GATE,
            "authorisation_error": entry.get("authorisation_error", ""),
            "blocking": blocking, "refused": refused,
            "what_not": t["what_not"], "operands": list(t["target"].get("operands") or []),
            "gates": t["gates"], "failing": t["failing"], "may": may,
            "held": held(t["gates"]),
            "effect": confirm.get("effect", ""),
            "confirm": ({"capture_hash": entry.get("capture_hash", ""),
                         "command_hash": entry.get("command_hash", ""),
                         "remove": list(removals.get("ids") or []),
                         "authorise": list(entry.get("authorised") or []),
                         "declare": []} if may else None),
            "command_hash": entry.get("command_hash", "")}


#: A deploy's outcome -> the card's level.
DEPLOY_LEVELS = {"success": "ok", "partial": "warn", "failed": "danger", "nothing": "warn"}


# ---------------------------------------------------------------------------
# Restore from a moment (7.3; the device-actions canvas, boards 9 and 10): choose the moment,
# its preview (THE restore plan, `routes.golden.restore_plan`), run as a job (`deploy_job.
# start_restore`) in the list the preview was drawn in (C396), its result from the receipt.
# ---------------------------------------------------------------------------

#: A moment's credential state -> (badge words, level, why it cannot be chosen or "").
RESTORE_CREDENTIAL = {
    "current": ("credentials current", "ok", ""),
    "silent": ("would add back an account", "danger", ""),
    "refused": ("predates its credentials", "warn", ""),
    "no_golden": ("no saved config for it", "muted", "no saved config for it at this moment"),
    # Beyond the moments drawn, not checked (C399); never drawn unless all are, when all are
    # checked.
    "unchecked": ("credentials not checked", "muted", "its credentials were not checked"),
}
#: How many moments the chooser draws before "Show N more".
RESTORE_SHOWN = 5


def _moment_words(point: dict) -> str:
    if point.get("kind") == "head":
        return "Saved config now"
    when = point.get("created") or "at an unrecorded time"   # drawn by the clock (C3290)
    if point.get("kind") == "baseline":
        return f"Fleet snapshot {when}"
    return f"Its saved config {when}"


def restore_choose_card(ref, host: str, points: list, *, show_all: bool = False,
                        chosen: str = "") -> dict:
    """The chooser (board 9's first card): every moment *host* can be restored from, newest
    first, each with its credential state; a moment that cannot be chosen says why. An
    account a moment would ADD BACK is said here and asked for at the preview, as a stated
    reason (the operator, 2026-10-03), never as typed words."""
    rows = []
    for p in points:
        words, level, why_not = RESTORE_CREDENTIAL.get(p.get("credential"),
                                                       (p.get("credential", "unknown"), "muted",
                                                        "its credential state is unknown"))
        if p.get("bootstrap"):
            from modules.nsot.restore import bootstrap_moment_words
            why_not = bootstrap_moment_words(host)
        from modules.nsot.restore import later_saves_words
        rows.append({"ref": p.get("ref", ""), "words": _moment_words(p),
                     "takes_back": later_saves_words(p.get("later_saves")),
                     "kind": p.get("kind", ""), "subject": p.get("subject", ""),
                     "claim": p.get("claim", ""), "claim_detail": p.get("claim_detail", ""),
                     "badge": words, "level": level, "why_not": why_not,
                     "adds_back": p.get("credential") == "silent",
                     "same_as_now": bool(p.get("same_as_now")) and p.get("kind") != "head"})
    # The golden now, and any moment holding the same golden, sends nothing by construction
    # (the program is a moment's golden against today's), so the newest moment that DIFFERS is
    # ticked first, when there is one.
    first = next((r["ref"] for r in rows if not r["why_not"] and r["kind"] != "head"
                  and not r["same_as_now"]),
                 next((r["ref"] for r in rows if not r["why_not"]), ""))
    shown = rows if show_all else rows[:RESTORE_SHOWN]
    return {"op": "restore", "state": "choose", "host": host, "list": ref.name,
            "moments": shown, "more": len(rows) - len(shown), "show_all": show_all,
            "chosen": chosen if any(r["ref"] == chosen for r in rows) else first}


def restore_card(ref, host: str, moment: str, plan: dict, viewer: dict, *,
                 danger_reasons=None, un_onboard: bool = False) -> dict:
    """The restore preview for *host* at *moment* from `restore_plan`'s *plan*, MASKED: the
    program and what each line replaces, each line needing a stated reason (a dangerous line,
    an account added back) with its reason in the hash, what is left on the device (merge-only),
    the operands and checks, and the confirm bound to the program. A moment that predates the
    device's onboarding asks: leave it as it is, or un-onboard it too."""
    danger_reasons = danger_reasons or {}
    card = {"op": "restore", "host": host, "list": ref.name, "moment": moment,
            "moment_words": "saved config now" if moment == "HEAD" else moment,
            "un_onboard": un_onboard}
    entry = next((d for d in plan.get("devices") or [] if d.get("device") == host), None)
    skip = next((s for s in plan.get("skipped") or [] if s.get("hostname") == host), None)
    if entry is None:
        if skip and skip.get("un_onboardable"):
            return dict(card, state="predates", detail=skip.get("detail", ""))
        return dict(card, state="not_restorable",
                    reason=(skip or {}).get("reason", "this moment holds nothing for it"),
                    detail=(skip or {}).get("detail", ""))
    preview = plan.get("preview") or {}
    t = _one_target(preview, host, viewer)
    program = t["target"].get("program") or {}
    flagged = list(entry.get("dangerous") or []) + list(entry.get("secret_readded") or [])
    secret = set(entry.get("secret_readded") or [])
    reasons = [{"index": i, "line": line, "reason": danger_reasons.get(i, ""),
                "why": ("adds back an account the device does not hold" if line in secret
                        else "a dangerous line")}
               for i, line in enumerate(flagged)]
    blocking = list(entry.get("blocking_reasons") or [])
    refused = entry.get("error") or ""
    lines = list(program.get("lines") or [])
    may = bool(t["may"]) and not blocking and not refused and bool(lines)
    intent = entry.get("intent") or {}
    # This device and this moment, never the fleet restore's "N of M device(s) you selected"
    # (C402); and with nothing to send, one statement: nothing to confirm (C401: the shared
    # preview's "still read back at apply" is the legacy restore's, which confirms it; this
    # card offers no confirm then, board 9).
    words = card["moment_words"]
    if lines:
        summary = (f"Re-apply {host}'s saved config as it was at {words}, and its committed intent "
                   f"with it: {W.counted(len(lines), 'line')} to send, merge-only.")
        none = program.get("none", "")
    elif blocking or refused:
        summary = f"Re-apply {host}'s saved config as it was at {words}: refused, nothing is sent."
        none = program.get("none", "")
    else:
        summary = f"{host} already holds every line of {words}: nothing to send."
        none = f"Nothing to send, so nothing to confirm: {host} already matches {words}."
    from modules.nsot.restore import later_saves_words
    return dict(card, state="preview",
                summary=summary,
                takes_back=later_saves_words(entry.get("later_saves")),
                sent=lines, none=none,
                notes=[{"title": n.get("title", ""), "lines": list(n.get("lines") or [])}
                       for n in program.get("notes") or []],
                reasons=reasons, waiting=entry.get("authorisation_ok") is False,
                authorisation_error=entry.get("authorisation_error", ""),
                residue=list(entry.get("residue_in_context") or entry.get("residue") or []),
                excluded=list(entry.get("excluded_unrenderable") or []),
                intent_words=intent.get("detail", ""), intent_action=intent.get("action", ""),
                blocking=blocking, refused=refused, what_not=t["what_not"],
                operands=list(t["target"].get("operands") or []), gates=t["gates"],
                failing=t["failing"], may=may, held=held(t["gates"]),
                effect=(preview.get("confirm") or {}).get("effect", ""),
                command_hash=entry.get("command_hash", ""),
                confirm=({"capture_hash": entry.get("capture_hash", ""),
                          "command_hash": entry.get("command_hash", ""),
                          "authorise": list(entry.get("authorised") or [])} if may else None))


# ---------------------------------------------------------------------------
# Revert and Retry (7.3; the device-actions canvas, board 11): the two ways out of a rollback,
# each committing or recording only (nothing sent to the device), drawn from the builders
# `preview_confirm.revert_preview`/`retry_preview` and their results (today's routes, which
# shared them, left at 7.8 on 2026-10-17, P7-24).
# ---------------------------------------------------------------------------

#: An intent operation's result level -> the card's level.
INTENT_OP_LEVELS = {"success": "ok", "partial": "warn", "failed": "danger"}


def intent_op_card(op: str, ref, host: str, preview: dict, viewer: dict, *,
                   commits=None, reason: str = "") -> dict:
    """The revert or retry preview card (*op*) for *host* from its six parts (MASKED): what
    would be committed or authorised (none of it sent to the device), what it will not do,
    the operands and checks, and the confirm bound to the preview's hash. A revert carries the
    commits to choose from; a retry its stated reason, required before the confirm."""
    t = _one_target(preview, host, viewer)
    program = t["target"].get("program") or {}
    data = t["chosen"].get("select_data") or t["target"].get("select_data") or {}
    lines = list(program.get("lines") or [])
    need_reason = op == "retry"
    reason_problem = ""
    if need_reason and reason:
        from modules.nsot.authorisation import reason_problem as _problem
        reason_problem = (_problem({"line": "retry the rolled-back change", "reason": reason})
                          or "").split(": ", 1)[-1]
    may = bool(t["may"]) and bool(lines) and not (need_reason and (not reason or reason_problem))
    confirm = preview.get("confirm") or {}
    card = {"op": op, "state": "preview", "host": host, "list": ref.name,
            "summary": (preview.get("what") or {}).get("summary", ""),
            "sent": lines, "caption": program.get("caption", ""), "none": program.get("none", ""),
            "notes": [{"title": n.get("title", ""), "lines": list(n.get("lines") or [])}
                      for n in program.get("notes") or []],
            "commits": list(commits or []),
            "what_not": t["what_not"], "operands": list(t["target"].get("operands") or []),
            "gates": t["gates"], "failing": t["failing"], "held": held(t["gates"]),
            "may": may, "effect": confirm.get("effect", ""),
            "button": confirm.get("button", ""),
            "confirm": ({"hash": data.get("hash", ""), "sha": data.get("sha", "")}
                        if may else None)}
    if need_reason:
        card.update(reason=reason, reason_problem=reason_problem)
    return card


def intent_op_result_card(op: str, ref, host: str, result: dict) -> dict:
    """The revert or retry result card from its `build_result`: what was committed or
    authorised, the check after it (a revert's block measured again), what it did not do, the
    record, and, for a revert whose block still stands, its ways on."""
    happened = next((x for x in (result.get("happened") or {}).get("targets") or []
                     if x.get("name") == host), {})
    target = next((x for x in result.get("targets") or [] if x.get("name") == host), {})
    checks = target.get("checks") or {}
    did_not = [i for i in (result.get("did_not") or {}).get("items") or []
               if i.get("kind") != "not_sent"]
    return {"op": op, "state": "result", "host": host, "list": ref.name,
            "level": INTENT_OP_LEVELS.get(result.get("level"), "danger"),
            "words": happened.get("words", ""),
            "summary": (result.get("happened") or {}).get("summary", ""),
            "checks": list(checks.get("statements") or ([checks["why"]]
                                                        if checks.get("why") else [])),
            # A block's state is the check above, drawn once (C510); `standing` still reads it.
            "did_not": [i.get("text", "") for i in did_not
                        if not str(i.get("kind", "")).startswith("block_")],
            "standing": any(i.get("kind") in ("block_standing", "block_unknown")
                            for i in did_not),
            "record": (result.get("record") or {}).get("statement", ""),
            "not_watched": result.get("not_watched", "")}


#: How many lines of the seeded document the card shows before "… N more" (board 8); the
#: whole document is one click below.
SEED_SHOWN = 8


def seed_card(ref, host: str, preview: dict, viewer: dict, entry: dict) -> dict:
    """The seed card for *host* (board 8) from `preview_confirm.seed_preview`'s preview and
    the device's `seed.public(entry_for(...))` (both MASKED): the intent document that would
    be committed against what is committed now, whether its template reproduces the device
    (an unmodelled line named, and that it blocks a deploy), the device's own lines (named,
    never blocking: C397), what it will not do, the operands and checks, and the confirm bound
    to the seed hash. Nothing is sent to the device."""
    t = _one_target(preview, host, viewer)
    program = t["target"].get("program") or {}
    lines = list(program.get("lines") or [])
    document = entry.get("document") or ""
    confirm = preview.get("confirm") or {}
    # What it will not do: this device's items and the scope's; whether the template
    # reproduces it is its own part of the card, not a thing it "will not do".
    what_not = [i.get("text", "") for i in (preview.get("what_not") or {}).get("items") or []
                if (i.get("target") == host and i.get("kind") != "not_reproduced")
                or i.get("kind") == "scope"]
    return {"op": "seed", "state": "preview", "host": host, "list": ref.name,
            # The one device, never the batch's "N of N device(s)" (C408).
            "summary": f"Commit {host}'s first full intent, parsed from its committed saved config.",
            "sent": lines[:SEED_SHOWN], "more": max(0, len(lines) - SEED_SHOWN),
            "count": len(lines), "document": document,
            "document_lines": len(document.splitlines()),
            "caption": program.get("caption", ""), "none": program.get("none", ""),
            "parsed": not entry.get("error"),
            "reproduced": bool(entry.get("reproduced")),
            "unmodeled": list(entry.get("unmodeled") or []),
            "missing": list(entry.get("missing") or []),
            "extra": list(entry.get("extra") or []),
            "fidelity": entry.get("fidelity"), "coverage": entry.get("coverage"),
            "device_owned": list(entry.get("device_owned") or []),
            "self_signed": any(h.startswith("crypto pki trustpoint TP-self-signed-")
                               for h in entry.get("device_owned") or []),
            "not_compared": list(entry.get("not_compared") or []),
            "golden": entry.get("golden", ""),
            # C3575: the read-only account a new device gets with its first intent
            # (`read_account.for_first_intent`); None where nothing was parsed for one.
            "read_account": entry.get("read_account"),
            "what_not": what_not, "operands": list(t["target"].get("operands") or []),
            "gates": t["gates"], "failing": t["failing"], "may": t["may"],
            "held": held(t["gates"]),
            "hash": (t["chosen"].get("select_data") or {}).get("hash", ""),
            "effect": confirm.get("effect", ""), "button": confirm.get("button", "")}


#: A seed result's level (`seed_result`) -> the card's.
SEED_LEVELS = {"success": "ok", "partial": "warn", "failed": "danger", "nothing": "warn"}


def seed_result_card(ref, host: str, result: dict) -> dict:
    """The seed result card from `preview_confirm.seed_result` (MASKED): what happened and the
    record (the intent commit), what stays true (the template reproduces it, or what blocks a
    deploy until modelled), and, once seeded, its next steps."""
    happened = next((x for x in (result.get("happened") or {}).get("targets") or []
                     if x.get("name") == host), {})
    target = next((x for x in result.get("targets") or [] if x.get("name") == host), {})
    checks = target.get("checks") or {}
    outcome = happened.get("outcome", target.get("outcome", "unknown"))
    return {"op": "seed", "state": "result", "host": host, "list": ref.name,
            "level": SEED_LEVELS.get(result.get("level"), "danger"),
            "outcome": outcome, "seeded": outcome == "seeded",
            "words": happened.get("words", target.get("words", "")),
            "reason": target.get("reason", ""),
            # The one device, never the batch's "N of N device(s) seeded" (C408).
            "summary": f"{host}: {happened.get('words', target.get('words', outcome))}.",
            "reproduced": bool(checks.get("ok")),
            # The account this seed committed with its intent, not on the device yet (C3575).
            "adds_account": checks.get("adds_account"),
            "checks": list(checks.get("statements") or ([checks["why"]]
                                                        if checks.get("why") else [])),
            "issues": list(checks.get("issues") or []),
            "record": (result.get("record") or {}).get("statement", ""),
            # C1157: the intent commit, whose change the card opens in place (History's own
            # commit window, `v2.history_commit`).
            "commit": (result.get("record") or {}).get("commit", ""),
            "not_watched": result.get("not_watched", "")}


def retire_card(ref, host: str, preview: dict, viewer: dict, plan: dict) -> dict:
    """The retire card for *host* (board 12) from `preview_confirm.retire_preview`'s preview
    and `retire.plan()` (both MASKED): the reason, what retire changes in order (each step
    skipped when already done), what is GENERATED and so dropped at its next regeneration,
    what SURVIVES with how it is removed, what it leaves unchanged, the checks (the
    break-glass one pointing at Credentials), and the confirm bound to the plan's hash."""
    from modules.preview_confirm import BREAKGLASS_GATE

    t = _one_target(preview, host, viewer)
    confirm = preview.get("confirm") or {}
    watched = {f"{w['what']}: {w['how']}" for w in plan.get("generated") or []}
    watched |= {f"{w['what']}: {w['how']}" for w in plan.get("survives") or []}
    unchanged = [n for n in plan.get("not_doing") or []
                 if n not in watched and not n.startswith(("NetBox device ", "the approval of "))]
    breakglass = next((g for g in t["gates"] if g.get("name") == BREAKGLASS_GATE), {})
    # C2992: what Retire does, said before it is pressed, from the plan itself: its step for
    # NetBox's record in the plan's own words (what it sets, or that it has nothing to
    # change), with what the plan says it does NOT do there (which "Not changed" leaves to
    # this part), the files that leave the tree and stay in history, and how many steps are
    # still to do.
    nb = next((s for s in plan.get("steps") or [] if s.get("key") == "netbox_record"), {})
    return {"op": "retire", "state": "preview", "host": host, "list": ref.name,
            "reason": plan.get("reason") or "",
            "netbox": {"what": nb.get("what", ""),
                       "not_done": [n for n in plan.get("not_doing") or []
                                    if n.startswith("NetBox device ")]},
            "files": list(plan.get("files") or []),
            "todo": sum(1 for s in plan.get("steps") or [] if not s.get("done")),
            "steps": [{"what": s.get("what", ""), "done": bool(s.get("done"))}
                      for s in plan.get("steps") or []],
            "generated": list(plan.get("generated") or []),
            "survives": list(plan.get("survives") or []),
            "unchanged": unchanged, "advisories": list(plan.get("advisories") or []),
            "operands": list(t["target"].get("operands") or []),
            "gates": t["gates"], "failing": t["failing"], "may": t["may"],
            "held": held(t["gates"]),
            "breakglass_failing": breakglass.get("state") == "fail",
            "hash": (t["chosen"].get("select_data") or {}).get("hash", ""),
            "effect": confirm.get("effect", ""), "button": confirm.get("button", "")}


#: A retire result's level (`retire_result`) -> the card's.
RETIRE_LEVELS = {"success": "ok", "partial": "warn", "failed": "danger"}


def retire_result_card(ref, host: str, result: dict, plan: dict, targets: dict) -> dict:
    """The retire result card from `preview_confirm.retire_result` (MASKED), the plan it ran
    and `retire.targets_after`'s read-back: what happened and the record, what was DROPPED
    (generated, so gone or going, with when), what is still to remove and how, and, once
    retired, that this address now shows its retired record."""
    target = next((x for x in result.get("targets") or [] if x.get("name") == host), {})
    checks = target.get("checks") or {}
    stopped = next((i for i in (result.get("did_not") or {}).get("items") or []
                    if i.get("kind") == "stopped"), None)
    retired = target.get("outcome") == "retired"
    dropped = ([targets["statement"]] if targets.get("statement") else [])
    dropped += [f"{w['what'][0].upper()}{w['what'][1:]}: {w['how']}"
                for w in plan.get("generated") or []
                if not (w["what"] == "Prometheus's scrape targets" and targets.get("statement"))]
    return {"op": "retire", "state": "result", "host": host, "list": ref.name,
            "level": RETIRE_LEVELS.get(result.get("level"), "danger"), "retired": retired,
            "words": target.get("words", ""),
            "summary": (result.get("happened") or {}).get("summary", ""),
            # What was done and what remains are THE stepper's steps (`retire.result_run`).
            "stopped": (stopped or {}).get("text", ""),
            "basis": " ".join(checks.get("statements") or ([checks["why"]]
                                                           if checks.get("why") else [])),
            # Only once the commit landed (the route reads the targets back only then).
            "dropped": dropped if targets else [],
            "targets_state": targets.get("state", ""),
            "survives": list(plan.get("survives") or []),
            "record": (result.get("record") or {}).get("statement", ""),
            "not_watched": result.get("not_watched", "")}


def restore_job_card(ref, host: str, job_id: str, got, moment: str = "") -> dict:
    """The restore card for its job: running with the pipeline's stepper, its result from the
    receipt (the deploy's own reading of it), or why there is none."""
    c = deploy_job_card(ref, host, job_id, got)
    payload = (got or {}).get("payload") or {}
    moment = moment or payload.get("ref", "")
    c.update(op="restore", moment=moment,
             moment_words="saved config now" if moment == "HEAD" else moment)
    # Its save to startup is the deploy card's `saved` line, drawn by the same include
    # (`v2/_op_saved.html`, C2740), so a saved restore says so and a held one is never silent.
    if c.get("state") == "deploying":
        c["state"] = "restoring"
    return c


def _epoch_of(at: str):
    """A record's ``at`` as a time, or None."""
    from modules.restarts import _epoch
    return _epoch(at) if at else None


def kept_card(ref, host: str, run_id: str):
    """``(card, as_job)`` of *host*'s ended deploy, restore, reload, rotation or onboarding
    Verify *run_id*, drawn from its RECORD by its own job's card (C3177: History's Open the card,
    at any age and after any restart; a Verify's by the result its pending page drew), or None
    when no record holds it. ``kept`` on the card: what it offered to do
    next was for then, so it is not offered again (Needs attention offers what still stands)."""
    from modules.nsot import receipts, reload_op

    if run_id.startswith("reload-"):
        row = reload_op.find(ref.repo_dir, host, run_id)
        if row is None:
            return None
        c = reload_job_card(ref, host, "", {
            "state": "done", "payload": row,
            "kind": "reload_verify" if row.get("kind") == "verify_again" else "reload"})
        who = row.get("by")
    elif run_id.startswith("rotation-"):
        from modules.nsot import credential_rotation

        run = credential_rotation.find_run(ref.name, host, run_id)
        if run is None:
            return None
        c = _rotation_card(ref, host, run)
        row = run["persist"] or run["rotate"]
        who = run["rotate"].get("actor")
    elif run_id.startswith("onboard-"):
        from modules.nsot import onboard
        from modules.preview_confirm import onboard_run_result

        row = onboard.find_run(ref.repo_dir, host, run_id)
        if row is None:
            return None
        # Its Verify's result as the pending page drew it, from the same row (C3177).
        r = onboard_run_result(row)
        t = (r.get("targets") or [{}])[0]
        sent, checks = t.get("sent") or {}, t.get("checks") or {}
        c = {"op": "onboard_run", "host": host, "list": ref.name, "state": "result",
             "level": {"success": "ok", "partial": "warn"}.get(r.get("level"), "danger"),
             "chip": next((x.get("words") for x in r["happened"]["targets"]), "").capitalize()
             or ("Onboarded" if row.get("ok") else "Not onboarded"),
             "summary": r["happened"]["summary"], "did_not": [{"text": d.get("text", ""), "lines": d.get("lines") or []}
                         for d in r["did_not"]["items"]],
             "sent_title": (r.get("titles") or {}).get("sent") or "What it did",
             "steps": sent.get("lines") or [], "none": sent.get("none") or "",
             "statements": checks.get("statements") or [],
             # Who and when, drawn in the viewer's zone and by display name (C3290, E2a).
             "at": row.get("at", ""), "by": row.get("actor", ""),
             "record": (f"Saved config commit {row['golden_commit'][:12]} records its first "
                        "capture. " if row.get("golden_commit") else "")
             + "This card is its onboarding record."}
        who = row.get("actor")
    else:
        row = receipts.find(ref.name, host, run_id)
        if not receipts.has_card(row):
            return None
        c = _receipt_card(ref, host, row)
        who = row.get("actor")
    return dict(c, kept=True), {"actor": who, "state": "done", "started_at": None,
                                "finished_at": _epoch_of(row.get("at", ""))}


def _rotation_card(ref, host: str, run: dict) -> dict:
    """The rotation's result card from its record's rows (`credential_rotation.rotation_runs`):
    the live card's own builders, its sentence said of then, and none of what it told a person
    to do next or what stayed in front of them."""
    from modules.nsot import credential_rotation as cr
    from modules.preview_confirm import rotate_result

    result = cr.run_result(run)
    c = rotate_job_card(ref, host, "", {"state": "done", "payload": {
        "result": rotate_result(result, {"device": host, "list_name": ref.name})}})
    commit, via = result["commit"]["commit"], str(run["rotate"].get("via") or "")
    words = cr.recorded_words(result)
    if c["verified"].rstrip(".") in words:
        c["verified"] = ""                 # no verify ran: its reason is in the sentence already
    c.update(summary=words, next="", persist=False, export=False,
             not_watched="",
             record=(f"Commit {commit[:12]} records the new credential. " if commit else
                     "Its record names no commit. ")
             + (f"It was a {via}. " if via.startswith("scheduled rotation") else "")
             + "This card is its rotation record.")
    return c


def _receipt_card(ref, host: str, row: dict) -> dict:
    """The deploy's or the restore's result card from its receipt *row*: the same result
    builder over the same row the live card used. What only the live run knew is not claimed:
    the receipt names its saved config commit, and not why one is absent nor any fleet
    snapshot's tag."""
    from modules.nsot import receipts
    from modules.preview_confirm import operation_result

    action = "deploy" if row.get("action") == "deploy" else "restore"
    got = {"state": "done", "payload": {
        "ref": row.get("source_ref") or "a saved config",
        "result": operation_result([row], {}, {"ok": True, "written": 1}, action)}}
    c = (deploy_job_card if action == "deploy" else restore_job_card)(ref, host, "", got)
    commit = row.get("golden_commit") or ""
    c["record"] = (f"Saved config commit {commit[:12]} records its capture." if commit else
                   "Its receipt names no saved config commit.") + " This card is its receipt."
    if c["level"] == "ok" and c["sent"] and not commit:
        c["level"] = "warn"                # lines sent and no capture recorded: never green
    if row.get("scope"):
        what = receipts.noun(row)          # part of intent: never "Deploy to" (C364)
        c["what"] = what[:1].upper() + what[1:]
    return c


#: The cards a device's page reopens for its job (C537 (3)): each built as its own job route
#: builds it, so the reopened card is the card.
REOPENS = ("rotate", "deploy", "restore", "reload", "diagnose", "heal_run", "resubscribe",
           "capture", "restore_intent")


def job_card(ref, host: str, card: str, job_id: str) -> dict:
    """*card*'s card for job *job_id* on *host*: running with its stepper, its result, or why
    there is none, exactly as that card's job route draws it."""
    from modules import deploy_job
    from modules.nsot import capture_job

    if card == "rotate":
        return rotate_job_card(ref, host, job_id, capture_job.get(job_id))
    if card == "deploy":
        return deploy_job_card(ref, host, job_id, deploy_job.state(job_id))
    if card == "restore":
        return restore_job_card(ref, host, job_id, deploy_job.state(job_id))
    if card == "reload":
        return reload_job_card(ref, host, job_id, capture_job.get(job_id))
    if card == "restore_intent":
        # Who may confirm is decided NOW, as its own job route decides it.
        from flask import request

        from modules.preview_confirm import confirm_part
        return restore_intent_job_card(ref, host, job_id, capture_job.get(job_id),
                                       may=confirm_part(request, "confirm"))
    if card == "diagnose":
        from modules.heal import diagnose_page
        return diagnose_page.job_card(ref.name, host, job_id)
    if card == "read_account_probe":
        # C3539: the read-only account probe Credentials started, drawn on its device's page
        # as Credentials draws it (`read_account_op.job_view`), its level for In progress.
        from modules.nsot import capture_job, read_account_op
        ra = read_account_op.job_view(job_id, ref.name, host)
        verdict = (ra.get("r") or {}).get("result", "")
        return {"op": "read_account_probe", "host": host, "list": ref.name, "ra": ra,
                "job": job_id,
                "page": (capture_job.get(job_id) or {}).get("page") or "",
                "state": {"probe_unknown": "unknown", "probe_running": "running",
                          "probe_refused": "failed"}.get(ra["state"], "result"),
                "error": ra.get("error", ""),
                "level": "ok" if verdict == "PASS" else "danger" if verdict in (
                    "FAIL", "SIGN-IN REFUSED") else "warn",
                "words": f"read-only account {verdict}" if verdict else ""}
    if card == "heal_run":
        from modules.heal import run_card
        return run_card.heal_card(ref.name, host, job_id)
    if card == "resubscribe":
        from modules.heal import run_card
        return run_card.resubscribe_job_card(ref.name, host, job_id)
    if card == "capture":
        # C3601: a capture preview the device's page started, reopened there: its read, its
        # preview, or why there is none, with who may confirm decided NOW, as its own job
        # route decides it (`device_v2.capture_job_card`).
        from flask import request

        from modules import identity
        from modules.preview_confirm import confirm_part
        return capture_card(ref, host, job_id, capture_job.get(job_id),
                            viewer=dict(confirm_part(request, "approve"),
                                        actor=identity.identify(request).actor or ""))
    raise ValueError(f"no card reopens a {card!r} job (REOPENS: {', '.join(REOPENS)})")


def reopened_words(job: dict, viewer: str) -> dict:
    """What a reopened card's banner says about its run (board C): whose run it is and when
    it started, and when it finished once it has, while the person was elsewhere:
    ``{"whose", "started", "finished"}``, the times ISO, drawn in the viewer's zone by the
    page's clock (C3121: one time zone per screen). In the operator's words, 2026-11-11 and
    2026-11-12: "Your run, started 13:01" (another person's: "<name>'s run"), and "no
    "Reopened" label" (C3122, C3162). A self-heal's card says who it is by itself, once
    (C3161), so it carries no banner: ``{}``."""
    from modules import display_names                   # board E2a: a person by display name

    if job.get("card") == "heal_run":
        return {}
    mine = bool(job.get("actor")) and job.get("actor") == viewer
    name = display_names.people(job.get("actor") or "")
    whose = "Your run" if mine else (f"{name}'s run" if name else "A run nobody recorded")
    return {"whose": whose,
            "started": _iso(job["started_at"]) if job.get("started_at") else "",
            "finished": ("" if job.get("state") == "running"
                         else _iso(job["finished_at"]) if job.get("finished_at") else "")}


#: The result's did-not items the deploy card says as its `saved` line instead (C511, C2701).
SAID_AS_SAVED = ("not_saved", "held")


def deploy_job_card(ref, host: str, job_id: str, got) -> dict:
    """The deploy card for its job (`deploy_job.state`, or None): deploying with its stepper,
    its result from the receipt, or why there is none. A failed verify that rolled back
    offers its two ways out (revert intent, retry with a reason)."""
    card = {"op": "deploy", "host": host, "list": ref.name, "job": job_id}
    if got is None:
        return dict(card, state="unknown")
    if got["state"] == "running":
        return dict(card, state="deploying", elapsed_s=got.get("elapsed_s"),
                    steps=job_steps("deploy", ref.name, host))
    if got["state"] == "failed":
        return dict(card, state="failed", error=got.get("error") or "no reason was recorded")
    result = (got.get("payload") or {}).get("result") or {}
    happened = next((x for x in (result.get("happened") or {}).get("targets") or []
                     if x.get("name") == host), {})
    target = next((x for x in result.get("targets") or [] if x.get("name") == host), {})
    sent = target.get("sent") or {}
    checks = target.get("checks") or {}
    rollback = target.get("rollback") or {}
    outcome = happened.get("outcome", "unknown")
    rolled_back = bool(rollback.get("performed"))
    # C1268: the headline says "Rolled back" only when the rollback restored the device
    # (pipeline.ROLLBACK_OK); one that was sent and left lines, could not be read back, or
    # failed names its state there, never under a headline that reads as restored.
    from modules.nsot import receipts
    rollback_badge = receipts.ROLLBACK_WORDS.get(rollback.get("state", ""),
                                                 receipts.ROLLBACK_UNKNOWN)
    words = happened.get("words", outcome.replace("_", " "))
    # C1541: the receipt's own verify decision (`checks.ok`), said first among the checks with
    # each cause, masked: a deploy that landed and whose verify did not pass (a read-back miss,
    # a protocol unmet, a read not trusted) never reads as "done" alone, nor as passed.
    from modules.preview_confirm import verify_verdict
    verdict = verify_verdict(checks)
    if outcome == "deployed" and verdict["ran"] and not verdict["ok"]:
        words += ", and its verify did not pass"
    # C506 phase 3: each declared move as verify found it, and verify's notes (an adjacency
    # nobody declared beside the expected ones; a declared route change), from the receipt.
    declared_lines = [
        (f"As declared: {m.get('move')}, formed at +{m.get('elapsed', 0):.0f} s"
         if m.get("state") == "formed" else
         f"Declared and not found: {m.get('move')} (within {m.get('window')} s)")
        for m in checks.get("declared_moves") or []] + [
        f"Note: {n}" for n in checks.get("notes") or []]
    # C506 phase 4: how the interfaces were compared, and the settle an unexpected loss got.
    ifs = checks.get("interfaces") or {}
    if ifs.get("compared_by") == "name":
        parts = [f"{', '.join(ifs[k])} {w}" for k, w in (
            ("lost_expected", "down, as the program intends"),
            ("came_up", "came up"),
            ("lost_unexpected", "down, which the program did not touch"))
            if ifs.get(k)]
        declared_lines.append("Interfaces compared by name: "
                              + ("; ".join(parts) if parts else "every one as it was") + ".")
    elif ifs.get("compared_by") == "count":
        declared_lines.append("Interfaces counted, not named: the read named none.")
    settle = checks.get("unexpected_settle") or {}
    if settle:
        declared_lines.append(
            f"An unexpected loss was read again after the {settle.get('seconds')} s settle "
            f"({settle.get('basis', 'its basis not recorded')})"
            + ("; verify failed at once, without the routing protocols' windows."
               if checks.get("failed_at_once") else "."))
    return dict(card, state="result", level=DEPLOY_LEVELS.get(result.get("level"), "danger"),
                outcome=outcome, words=words,
                # The one device, never the batch's "N of N device(s) deployed" (C408).
                summary=f"{host}: {words}.",
                sent=list(sent.get("lines") or []), match_words=sent.get("match_words", ""),
                program_hash=sent.get("program_hash", "") if sent.get("lines") else "",  # C1283
                none=sent.get("none", ""), authorised=list(sent.get("authorised") or []),
                checks=list(checks.get("statements") or ([checks["why"]]
                                                         if checks.get("why") else []))
                + verdict["lines"]                           # C1541
                + list(target.get("verify_words") or [])     # C1270
                + list(target.get("new_hardware_words") or [])  # C1385
                + declared_lines
                + ([target["not_rolled_back"]] if target.get("not_rolled_back") else []),  # C1283
                rolled_back=rolled_back, rollback_badge=rollback_badge,
                rollback_state=rollback.get("state", ""),
                rollback_detail=rollback.get("detail", ""),
                # The save to startup after verify (C511), said once: `saved` here, so the
                # not-saved and held (C2701) items are left out of the list below.
                saved=target.get("saved") or {},
                did_not=[i.get("text", "") for i in (result.get("did_not") or {}).get("items")
                         or [] if i.get("target") in (host, "this batch")
                         and i.get("kind") not in SAID_AS_SAVED],
                record=(result.get("record") or {}).get("statement", ""),
                not_watched=result.get("not_watched", ""))
