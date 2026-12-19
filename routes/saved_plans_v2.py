"""routes/saved_plans_v2.py — saved plans on the incident card (Gate 1b; C3696, C3763;
modules/nsot/saved_plans.py), drawn by `templates/v2/_saved_plans_saves.html`, which the
incident's AI troubleshooting section includes and asks for in place.

- ``card`` (GET): what the incident offers: after a command plan that ran and passed its own
  verify, Save as a self-heal script (its R4 match, previewed on the open incidents, and its
  open parameters) and Save as a reusable action (its name and parameters); the network's
  provisional shapes, each with Approve. The saved fixes its problem matches are the incident
  card's own list, Fixes for this problem, each with Make this fix automatic? (C4301 to
  C4304), never listed here again; after a saved fix's run nothing is offered for saving. A
  read.
- ``save_script``, ``save_action``, ``promote``, ``approve_shape`` (POST): each as the
  verified person, through the one chokepoint (`identity.right_refusal`): the self-healing
  right for a fix with a match and its promotion, the admin right for a fix with none and a
  shape. Each answers with the card, its result or refusal drawn in place. Both saves save
  ONE fix (C3849, `saved_plans.save_fix`): Save with the match ticked, Save as a reusable
  action without one (its network's: sharing is an option, off by default, the operator,
  2026-11-16; no control offers it yet); a run already saved answers its fix.

Its declarations live in their tables (`route_gates.GATES`, `invalidation.DECLARED`,
`operation_stages.STAGES`).
"""

import logging

from flask import Blueprint, render_template, request

from routes.assistant_v2 import _strict

log = logging.getLogger(__name__)

bp = Blueprint("saved_plans_v2", __name__, url_prefix="/v2/saved-plans")


def _list_name() -> str:
    from modules.nsot import listref
    from routes.list_param import named_list

    return named_list(request) or listref.active().name


def _who() -> dict:
    from modules import identity

    return identity.pressing()


def _line(on: dict) -> dict:
    """What the Save's line draws of `saved_plans.runs_on` (C4050): its words, count and
    devices, and the digest its press is bound to; the ids it binds stay the route's."""
    return {"count": on.get("count", 0), "devices": on.get("devices") or [],
            "words": on.get("words") or "", "digest": on.get("digest") or "",
            "manual": bool(on.get("manual"))}


def _draw(network: str, incident: str, code: int = 200, *, show: bool = False, **said):
    from modules.nsot import command_policy, saved_plans

    got = saved_plans.offer(network, incident, **_who())
    # What the card draws, and nothing it does not (the run's id and the problem stay the
    # offer's: a save reads them again).
    c = {k: got[k] for k in ("state", "why", "plan", "match", "optional", "fills", "rights",
                             "unset", "saved", "name", "dismissed", "runs_on", "hold")}
    # What a Save is bound to (C4057): the run, match and fills as drawn, never their values.
    c["drawn"] = got.get("drawn") or ""
    c["runs_on"] = _line(got.get("runs_on") or {})
    c.update(preview={"matched": len((got.get("preview") or {}).get("matched") or []),
                      "read": (got.get("preview") or {}).get("read") or 0},
             list=network, incident=incident, shapes=command_policy.provisional(network),
             said=said, show=bool(show))
    return _strict(render_template("v2/_saved_plans_saves.html", c=c), code)


@bp.route("/<incident>/card", methods=["GET"])
def card(incident):
    """The incident's saves, promotions and shapes, in place; ``show=1`` draws the offer again
    after Not now put it off (its Save this fix…)."""
    return _draw(_list_name(), incident, show=request.args.get("show") == "1")


@bp.route("/<incident>/not-now", methods=["POST"])
def not_now(incident):
    """Not now (board R5's screen 5): the offer to save the incident's verified fix put off for
    this incident, as the verified person: one choice line in its troubleshooting record
    (`fixit.incident.record_save`, ``dont_save``). Saves nothing, sends nothing to a device;
    the card then says so in one line, with Save this fix… to show the offer again."""
    from modules import incident_page
    from modules.fixit import incident as F
    from modules.fixit import section

    network, who = _list_name(), _who()
    if not (who["person"] and who["actor"] and who["actor_verified"] not in ("", "none")):
        return _draw(network, incident, 403, level="danger", words=(
            f"Not recorded: Not now is a verified person's press, and this request is not one "
            f"(its actor is {who['actor'] or 'none'})"))
    found = incident_page.resolve(network, incident)
    inc = (section.incident_of(network, found).get("incident")
           if found.get("found") == "page" else None)
    if inc is None:
        return _draw(network, incident, 409, level="danger",
                     words=f"Not recorded: {incident} has no troubleshooting record to keep it")
    try:
        F.record_save(inc, "dont_save", who["actor"], who["actor_verified"])
    except (F.Refused, OSError, ValueError) as exc:
        return _draw(network, incident, 409, level="danger", words=f"Not recorded: {exc}")
    return _draw(network, incident)


def _refused(network, incident, exc, code=409, lead="Not saved"):
    return _draw(network, incident, 403 if "may not approve" in str(exc)
                 or "does not hold" in str(exc) or "verified person" in str(exc) else code,
                 level="danger", words=f"{lead}: {exc}")


def _already(network, incident, e):
    """A save of a run already saved (C3849: one verified run, one fix): the card, saying the
    fix saved from it, nothing new saved."""
    return _draw(network, incident, level="ok", words=(
        f"Already saved: {e['name']}, saved from this run by "
        f"{e.get('saved_by') or 'a person not recorded'}; nothing new was saved"))


@bp.route("/<incident>/runs-on", methods=["GET"])
def runs_on(incident):
    """The line naming what Save runs on, for the match the Customize… ticks keep and its Dry
    run box, redrawn as they change (C4205): the same match Save sends (`kept_match`). A read."""
    from modules.nsot import saved_plans as S

    network, args = _list_name(), request.args
    o = S.offer(network, incident, **_who())
    if o["state"] != "ready":
        on = {"count": 0, "devices": [], "words": f"Couldn't load: {o['why']}"}
    else:
        on = S.runs_on(network, S.kept_match(o["match"], lambda k: args.get(f"keep_{k}") == "1"),
                       incident, dry_run=args.get("dry_run") == "1", parameters=o["parameters"],
                       commands=o["commands"])
    return _strict(render_template("v2/_saved_plans_runs_on.html", incident=incident,
                                   on=_line(on)))


@bp.route("/<incident>/save-script", methods=["POST"])
def save_script(incident):
    """Save the incident's verified run as a self-heal script, in Dry run: its match the
    problem's fields the person kept (the condition always), its fills the card's."""
    from modules.nsot import saved_plans as S

    network, form = _list_name(), request.form
    o = S.offer(network, incident, **_who())
    if o["state"] != "ready":
        return _draw(network, incident, 409, level="danger", words=f"Not saved: {o['why']}")
    moved = S.drawn_refusal(o, (form.get("drawn") or "").strip())
    if moved:
        return _draw(network, incident, 409, level="danger", words=f"Not saved: {moved}")
    match = S.kept_match(o["match"], lambda k: form.get(f"keep_{k}") == "1")
    # C4050: the other open incidents it runs on are those its line named, or nothing is saved.
    dry_run = form.get("dry_run") == "1"
    on = S.runs_on(network, match, incident, dry_run=dry_run, parameters=o["parameters"],
                   commands=o["commands"])
    posted = (form.get("runs_on") or "").strip()
    if posted != on["digest"]:
        return _draw(network, incident, 409, level="danger", words=(
            f"Not saved: the open incidents Save runs on moved since its line was drawn (drawn "
            f"{posted or 'none'}, now {on['digest']}: {on['words']}); read the card again; "
            "nothing was saved"))
    if on["unread"] and not dry_run:
        # Nothing could be named, so an Automatic save would run on what was never shown.
        return _draw(network, incident, 409, level="danger", words=(
            f"Not saved: {on['words']}, so Save cannot name what it would run on; read the "
            "card again, or tick Dry run under Customize…; nothing was saved"))
    try:
        e = S.save_script(network, run_id=o["run"], name=(form.get("name") or "").strip(),
                          match=match, fills=o["fills"], dry_run=form.get("dry_run") == "1",
                          incident=incident, **_who())
    except S.Refused as exc:
        return _refused(network, incident, exc)
    if e.get("already"):
        return _already(network, incident, e)
    # Its result is the card's own line for what is saved from the run ("Saved: <name>, Dry
    # run", `saved_plans.saved_from`), its form collapsed: the redraw its announcement asks
    # for draws the same line (item 7, the operator, 2026-11-15).
    log.info("saved plans: %s saved as a self-heal script of %s", e["key"], network)
    if e.get("mode") == "auto":
        # C3805, and the retry policy (the operator, 2026-11-16): every open incident it
        # matches whose fixes failed is tried again once, keyed by this save; only those the
        # line named before the press (C4050), never one selected after it.
        from modules.heal import retry
        retry.run_soon(network, "script_saved", script=e["key"],
                       instance=f"{e['key']}:{e.get('saved_at') or ''}", how="saved",
                       by=_who()["actor"], only=on["ids"])
    if e.get("mode") == S.MANUAL and S.automatic_risk(e) and not dry_run:
        # C4306, C4366: saved, but Manual only, said in place (its line said so before the
        # press): its risk is a person's to accept, in its own press.
        return _draw(network, incident, level="ok", words=(
            f"Saved Manual only: {e['name']} "
            + ("can restart the device" if S.restart_risk(e) else
               f"matches {S.port_scope(e)}, not only access ports")
            + ", so it runs by itself only once a person accepts that risk with Promote…"))
    return _draw(network, incident)


@bp.route("/<incident>/save-action", methods=["POST"])
def save_action(incident):
    """Save the incident's verified run as a reusable action (an admin's)."""
    from modules.nsot import saved_plans as S

    network, form = _list_name(), request.form
    o = S.offer(network, incident, **_who())
    if o["state"] != "ready":
        return _draw(network, incident, 409, level="danger", words=f"Not saved: {o['why']}")
    moved = S.drawn_refusal(o, (form.get("drawn") or "").strip())
    if moved:
        return _draw(network, incident, 409, level="danger", words=f"Not saved: {moved}")
    try:
        e = S.save_action(network, run_id=o["run"], name=(form.get("name") or "").strip(),
                          words=(form.get("words") or "").strip(), incident=incident,
                          **_who())
    except S.Refused as exc:
        return _refused(network, incident, exc)
    if e.get("already"):
        return _already(network, incident, e)
    # Its result is the card's line "Saved: <name>, in the catalog" (`saved_from`), as above.
    log.info("saved plans: %s saved as a reusable action", e["key"])
    return _draw(network, incident)


@bp.route("/<incident>/promote", methods=["POST"])
def promote(incident):
    """Promote a saved script from Dry run to Auto (self-healing rights). Pressed as Make this
    fix automatic? on the incident's card (``view=fixit``, C4304: Fixes for this problem's row,
    or the Fixed card's saved fix), the same promotion answers on that card, drawn again in
    place (`fixit_v2._section`): one promote path, two places it answers."""
    from modules.nsot import saved_plans as S

    network, form = _list_name(), request.values
    on_card = form.get("view") == "fixit"
    try:
        e = promote_bound(network, (form.get("key") or "").strip(),
                          (form.get("runs_on") or "").strip(), incident,
                          accepted=(form.get("risk") or "").strip())
    except S.Refused as exc:
        if on_card:
            return _on_card(network, incident, 403 if "does not hold" in str(exc)
                            or "verified person" in str(exc) else 409,
                            refused=f"Not made automatic: {exc}")
        return _refused(network, incident, exc, lead="Not promoted")
    if on_card:
        return _on_card(network, incident, done=(
            f"Made automatic: {e['name']} now runs by itself on every incident it matches, "
            "while self-healing is in Auto"))
    return _draw(network, incident, level="ok", words=(
        f"Promoted {e['name']}: when its match holds it runs, while self-healing is in Auto"))


def _on_card(network: str, incident: str, code: int = 200, **answer):
    """The incident's card drawn again with *answer* (`fixit_v2._section`), its page's own."""
    from modules import incident_page
    from routes.fixit_v2 import _missing, _section

    found = incident_page.resolve(network, incident)
    if found.get("found") != "page":
        return _missing(incident, found)
    return _section(network, found, code, **answer)


def promote_bound(network: str, key: str, posted: str, incident: str = "", *,
                  accepted: str = ""):
    """THE one path a promotion takes (the card's Promote and a fix page's Set Automatic…,
    C4261): the open incidents it runs on now, as its line named them before the press
    (`saved_plans.promote_line`, *posted* its digest), are read again and a moved or unread
    list refuses before anything changes; then the promotion, *accepted* the digest of the
    risk its press stated and the person accepted (C4366, `saved_plans.promote` reads it again
    under the store's lock), and the retry pass of its open matches whose fixes failed (C3805,
    the retry policy, the operator, 2026-11-16), keyed by this promotion and run only on the
    incidents named (`retry.run`'s *only*, C4050). Returns the promoted fix; raises
    `saved_plans.Refused` naming why."""
    from modules.heal import retry
    from modules.nsot import saved_plans as S

    f = S.scripts(network).get(key) or {}
    press = "Promote" if incident else "Set Automatic"
    # Every open incident it matches, the card's own counted (`saved_plans.promote_line`).
    on = S.runs_on(network, f.get("match") or {"condition": ""}, "", press=press)
    if posted != on["digest"]:
        raise S.Refused(f"the open incidents {press} runs on moved since its line was drawn "
                        f"(drawn {posted or 'none'}, now {on['digest']}: {on['words']}); "
                        "read it again; nothing was changed")
    if on["unread"]:
        raise S.Refused(f"{on['words']}, so {press} cannot name what it would run on; read it "
                        "again; nothing was changed")
    e = S.promote(key, network=network, accepted=accepted, **_who())
    retry.run_soon(network, "script_saved", script=e["key"],
                   instance=f"{e['key']}:{e.get('promoted_at') or ''}", how="promoted",
                   by=_who()["actor"], only=on["ids"])
    return e


def _shapes_draw(network: str, incident: str, code: int = 200, **said):
    """An Approve's answer where it was pressed: the incident's card, or, with no incident,
    the waiting shapes of Self-healing's Fixes tab (C3777)."""
    if incident:
        return _draw(network, incident, code, **said)
    from modules import fix_page

    return _strict(render_template("v2/_fixes_shapes.html", said=said,
                                   w=fix_page.waiting(network, **_who())), code)


@bp.route("/approve-shape", methods=["POST"], defaults={"incident": ""})
@bp.route("/<incident>/approve-shape", methods=["POST"])
def approve_shape(incident):
    """Approve a provisional shape into Mercury's rule for raw lines (an admin's), pressed on
    an incident's card or on Self-healing's Fixes tab, which names no incident."""
    from modules.nsot import command_policy

    network, form = _list_name(), request.form
    got = command_policy.approve_as(network, (form.get("dialect") or "").strip(),
                                    (form.get("shape") or "").strip(), **_who())
    if not got["ok"]:
        return _shapes_draw(network, incident, 403 if "may not approve" in got["words"]
                            or "does not hold" in got["words"] else 409,
                            level="danger", words=f"Not approved: {got['words']}")
    return _shapes_draw(network, incident, level="ok", words=got["words"])


# ── A device's interface view: a saved action on one interface (board saved-plans D) ────────

def _device_draw(network: str, device: str, code: int = 200, *, key: str = "",
                 interface: str = "", run: str = "", choices: dict = None, **said):
    """The device's saved-actions card: the actions a chosen port runs (`saved_plans.
    port_actions`, the one list `device_run` holds them to) and the device's interfaces; with
    *key*, *interface* and each of its *choices*, that action's preview by the runner's own preview
    (asking no device: the program masked, every check, the hash Run is bound to); with *run*,
    the run's state from its own record. Asked from a fix's own page (``view=fix``, its Run…,
    C3849 piece 4), the same answer is drawn on that page's run card instead
    (`routes/fixes_v2.run_answer`): one run path, two places it answers."""
    from modules.nsot import command_plan as CP
    from modules.nsot import privileged, saved_plans

    if request.values.get("view") == "fix":
        from routes import fixes_v2
        return fixes_v2.run_answer(network, key or (request.values.get("key") or "").strip(),
                                   code, device=device,
                                   interface=interface or (request.values.get("interface")
                                                           or "").strip(), run=run, **said)
    c = saved_plans.device_offer(network, device, **_who())
    port = saved_plans.port_actions(network).get(key) if key else None
    # Each choice the action takes: the one asked, else its first (the preview holds it); a
    # choice with none to offer is refused readably (C4), never an IndexError.
    empty = [n for n, of in ((port or {}).get("choices") or {}).items() if not of]
    if empty:
        said = dict(said, level="danger", words=(f"Not offered: {key} takes "
                                                 f"{', '.join(empty)} and offers no choice of "
                                                 "it"))
        port = None
    picked = {n: ((choices or {}).get(n) if (choices or {}).get(n) in of else of[0])
              for n, of in ((port or {}).get("choices") or {}).items()}
    c.update(list=network, device=device, said=said, preview=None, run=None, key=key,
             interface=interface, choices=picked)
    if key and interface and port is not None:
        p = CP.preview(network, key, {"device": device, "interface": interface, **picked})
        c["preview"] = {"ok": p["ok"], "title": p.get("title") or "", "hash": p["hash"],
                        "refusals": list(p.get("refusals") or []),
                        "drawn": dict(p.get("drawn") or {})}
    if run:
        try:
            rec = privileged.get(network, run) or {}
        except (ValueError, OSError):
            rec = {}
        c["run"] = {"id": run, "state": rec.get("state") or "running",
                    "outcome": rec.get("outcome") or "", "why": rec.get("why") or "",
                    "title": rec.get("title") or ""}
    return _strict(render_template("v2/_saved_actions_device.html", c=c), code)


@bp.route("/device/<device>/actions", methods=["GET"])
def device_actions(device):
    """The device's saved actions, a preview of one on one interface, or a run's state."""
    a = request.args
    key = (a.get("key") or "").strip()
    return _device_draw(_list_name(), device, key=key,
                        interface=(a.get("interface") or "").strip(),
                        run=(a.get("run") or "").strip(),
                        choices={k[len(f"c__{key}__"):]: (v or "").strip()[:40]
                                 for k, v in a.items() if key and k.startswith(f"c__{key}__")})


@bp.route("/device/<device>/run", methods=["POST"])
def device_run(device):
    """Run a saved action on one interface, as the verified person, bound to its previewed
    hash: the runner's own run as a job (the device held, the preconditions read again, sent,
    verified, rolled back on a failed verify, recorded), its state drawn in place."""
    from modules.nsot import capture_job
    from modules.nsot import command_plan_run as CR
    from modules.nsot import reads, saved_plans

    network, form = _list_name(), request.form
    key, iface = (form.get("key") or "").strip(), (form.get("interface") or "").strip()
    confirmed = (form.get("hash") or "").strip()
    who = _who()
    # A fix's Run… on a chosen port (the operator, 2026-11-16) also names each choice its plan
    # takes (`saved_plans.port_actions`); the runner's preview holds each to its choices.
    port = saved_plans.port_actions(network).get(key)
    # A built-in command plan's Run… on a chosen device (the operator, 2026-11-17: "same as
    # saved fixes"): exactly the parameters its template declares, each held by the runner's
    # preview to its type (an interface and a subscription to committed intent, a choice to
    # its own values); a parameter it does not declare is refused there.
    from modules import fix_page
    from modules.nsot import command_plan as CP
    plan = CP.builtin().get(key) if port is None else None
    if port is None and (plan is None or fix_page.builtin_port(plan) is None):
        return _device_draw(network, device, 409, level="danger",
                            words=f"Not run: {key or 'no action'} is no saved action on one "
                                  "interface, nor a built-in fix Run… can fill")
    values = ({"device": device, **{n: (form.get(n) or "").strip() for n in plan.parameters
                                    if n != "device"}} if plan is not None else
              {"device": device, "interface": iface,
               **{n: (form.get(n) or "").strip() for n in port["choices"]}})
    from modules import identity

    why = identity.right_refusal("run_plan", **who)
    if why:
        return _device_draw(network, device, 403, key=key, interface=iface, level="danger",
                            words=f"Not run: {why}")
    run_id = reads.new_id()

    def work(_job):
        rec = CR.run(network, key, values, run_id=run_id,
                     confirmed=confirmed,
                     reason=(f"built-in fix {key} pressed on {device}" if plan is not None
                             else f"a saved action pressed on {device}"),
                     **who)
        return {"run": rec.get("id"), "state": rec.get("state"),
                "words": CR.OUTCOME_WORDS.get(rec.get("outcome") or "", "")
                or str(rec.get("why") or "")}
    # A page's job (`capture_job.start`'s ``page``), not a device card's: In progress lists it
    # and reopens it at the device's Overview with this run, where its card draws the run's
    # state from its record (`_saved_actions_slot.html` passes the run on).
    from urllib.parse import quote, urlencode
    capture_job.start(network, f"{key} on {device} {iface}", who["actor"], work,
                      kind="saved action", announce_keys=CR.ANNOUNCE_KEYS,
                      announcer=CR.ANNOUNCER,
                      page=(f"/v2/device/{quote(device, safe='')}?"
                            + urlencode({"tab": "overview", "list": network, "run": run_id})))
    return _device_draw(network, device, run=run_id)
