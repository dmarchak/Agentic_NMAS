"""routes/credential_profiles_v2.py — Source of truth › Credentials › Profiles on v2 (the board
drawn 2026-10-10 under the Phase 7 mode; CUTOVER's "Credential profiles").

The profiles the resolver gives a NetBox inventory's devices (platform, kind, site, default),
each with what it covers, set or not set, never a value; Add a profile…, Edit… and Delete… in
place, each
a verified person's, each recorded (modules/credential_profiles_page.py over the store's one
write path). Installation-wide, as the store is: the page names the network it was opened from
only for the top bar.
"""

import logging

from flask import Blueprint, render_template, request

from routes.device_v2 import _strict

log = logging.getLogger(__name__)

bp = Blueprint("credential_profiles_v2", __name__, url_prefix="/v2/credentials/profiles")


def _ctx(**extra) -> dict:
    from modules import credential_profiles_page as P
    from modules.nsot import scheduled_rotation as SR
    from modules.preview_confirm import confirm_part

    known = P.exists()
    return dict({"v": P.view(), "kinds": P.choices(known), "scopes": P.scope_options(known),
                 "may": confirm_part(request, "configure"),
                 "rot": SR.page_view(), "may_rotate": confirm_part(request, "confirm")},
                **extra)


def _region(code: int = 200, **extra):
    return _strict(render_template("v2/_credential_profiles.html", **_ctx(**extra)), code)


@bp.route("", methods=["GET"])
def page():
    """The Profiles tab; opened on a Rotate due devices run (``rot_job``, ``rot_run``: In
    progress's link, C3601), that run's card in the tab's place; on one device to roll the
    read-only account out to (``ra_roll``, a seed's next step, C3575), that form open. A read:
    nothing is written and no value is read out."""
    from routes.v2 import _credentials_list, _page

    from modules import credential_profiles_page as P

    from modules.nsot import capture_job

    rot_job = capture_job.job_id(request.args.get("rot_job"))
    op = ({"op": _rotate_op(rot_job, (request.args.get("rot_run") or "").strip())}
          if rot_job else {})
    network, roll = _credentials_list(request), (request.args.get("ra_roll") or "").strip()[:80]
    return _page("v2/credentials.html", active_nav="credentials", tab="profiles",
                 list_name=network, known=True,
                 ra_roll={"network": network, "device": roll} if roll else None, ro=P.read_view(),
                 **_ctx(**op), **dict(fleet_ctx(), **accounts_ctx(
                     (request.args.get("q") or "").strip()[:80])), ra_job=capture_job.job_id(request.args.get("ra_job")))


@bp.route("/region", methods=["GET"])
def region():
    """The tab's region alone: re-read when `credentials` is announced, and what Cancel puts
    back."""
    return _region()


@bp.route("/form", methods=["GET"])
def form():
    """Add a profile… (no ``name``) or Edit… (``name``): the form in place, nothing written."""
    from modules import credential_profiles_page as P

    name = (request.args.get("name") or "").strip()
    return _region(op={"state": "form", "name": name,
                       "covers": P.covers(name) if name else {}})


@bp.route("", methods=["POST"])
def save():
    """Save the profile as the verified person, and record it; the result in place."""
    from modules import credential_profiles_page as P
    from modules import identity

    actor = identity.request_actor()
    editing = (request.form.get("name") or "").strip()
    got = P.save(request.form.get("kind", ""), request.form.get("value", ""),
                 request.form.get("username", ""), request.form.get("password", ""),
                 request.form.get("secret", ""), actor=actor,
                 verified=identity.actor_verification(actor), editing=editing)
    if not got["ok"]:
        return _region(400, op={"state": "form", "name": editing, "refused": got["error"],
                                "kind": request.form.get("kind", ""),
                                "value": request.form.get("value", ""),
                                "username": request.form.get("username", ""),
                                "covers": P.covers(editing) if editing else {}})
    return _region(op=dict(got, state="saved", actor=actor))


@bp.route("/delete", methods=["GET"])
def delete_form():
    """Delete…: what the profile covers and where those devices' login comes from after it;
    nothing deleted."""
    from modules import credential_profiles_page as P

    name = (request.args.get("name") or "").strip()
    return _region(op={"state": "delete", "name": name, "covers": P.covers(name)})


@bp.route("/delete", methods=["POST"])
def delete():
    """Delete the profile as the verified person, and record it; the result in place."""
    from modules import credential_profiles_page as P
    from modules import identity

    actor = identity.request_actor()
    name = (request.form.get("name") or "").strip()
    got = P.delete(name, actor=actor, verified=identity.actor_verification(actor))
    if not got["ok"]:
        return _region(409, op={"state": "delete", "name": name, "covers": P.covers(name),
                                "refused": got["error"]})
    return _region(op=dict(got, state="deleted", actor=actor))


@bp.route("/test", methods=["POST"])
def test():
    """Test on a profile's row (C2664): one job signs in to one device the profile gives its
    login to now, with the profile's own login, read-only, and says which device and whether
    it signed in. Answers at once with the run's card in the tab's place."""
    from modules import credential_profiles_page as P
    from modules import identity

    name = (request.form.get("name") or "").strip()
    job = P.start_test(name, identity.request_actor())
    return _region(202, op={"state": "test_running", "job": job, "name": name})


@bp.route("/test/job/<job>", methods=["GET"])
def test_job(job):
    """A profile's Test card for its job: running, its answer (which device, and whether it
    signed in), refused with why, or that the job is not known here."""
    from modules.nsot import capture_job

    name = (request.args.get("name") or "").strip()
    got = capture_job.get(job)
    if got is None:
        return _region(op={"state": "test_unknown", "name": name})
    if got["state"] == "running":
        return _region(op={"state": "test_running", "job": job, "name": name})
    run = got.get("payload") or {}
    if got["state"] == "failed" or run.get("state") != "done":
        return _region(op={"state": "test_refused", "name": name,
                           "error": got.get("error") or run.get("error") or
                           "the test did not finish"})
    return _region(op=dict(run, state="test_done", name=name))


# ---------------------------------------------------------------- the read-only account (H28)

def _read_region(code: int = 200, **op):
    from modules import credential_profiles_page as P
    from modules.preview_confirm import confirm_part

    return _strict(render_template("v2/_credential_read_account.html", ro=P.read_view(),
                                   may=confirm_part(request, "configure"), op=op or None),
                   code)


@bp.route("/read-account", methods=["GET"])
def read_account_region():
    """The Read-only account card alone: re-read when `credentials` is announced, and what
    Cancel puts back. A read: no value is read out."""
    return _read_region()


@bp.route("/read-account/form", methods=["GET"])
def read_account_form():
    """Set the read-only account… (no account yet) or Replace its password… for one profile:
    the form in place, nothing written."""
    from modules import credentials

    name = (request.args.get("name") or "").strip()
    held = credentials.read_accounts().get(name) or {}
    return _read_region(state="form", name=name, username=held.get("username", ""),
                        replace=bool(held))


@bp.route("/read-account", methods=["POST"])
def read_account_save():
    """Set the profile's read-only account as the verified person, and record it; the result
    in place. The password typed is sealed in the store and never drawn again."""
    from modules import credential_profiles_page as P
    from modules import credentials, identity

    actor = identity.request_actor()
    name = (request.form.get("name") or "").strip()
    got = P.save_read(name, request.form.get("username", ""),
                      request.form.get("password", ""), actor=actor,
                      verified=identity.actor_verification(actor))
    if not got["ok"]:
        held = credentials.read_accounts().get(name) or {}
        return _read_region(400, state="form", name=name, refused=got["error"],
                            username=held.get("username") or request.form.get("username", ""),
                            replace=bool(held))
    # The answer's own ok and error are said by the state drawn, never carried beside it.
    return _read_region(**{k: v for k, v in got.items() if k not in ("ok", "error")},
                        state="saved", actor=actor)


# ------------------------------------------- the read-only account on the devices (board R)
# Board R (provisional, operator review pending; the operator, 2026-11-13): the coverage the
# read-account-coverage reader holds, Add the read-only account… through the intent editor's
# one commit path, and the rollout through the batch deploy. modules/nsot/read_account.py.

def fleet_ctx(**chosen) -> dict:
    """The On the devices region's context: the held coverage (never computed here) and its
    age, filtered by *chosen*. The page and the card's own region draw it."""
    from modules.nsot import read_account as RA

    got = RA.held()
    return {"fleet": RA.view(got["value"], **chosen) if got["value"] is not None else None,
            "held_at": got["at"], "held_why": got["why"]}


def accounts_ctx(q: str = "") -> dict:
    """The Accounts on the devices card's context (C3861): the same held read, by account."""
    from modules.nsot import device_accounts as DA
    from modules.nsot import read_account as RA

    got = RA.held()
    return {"accounts": DA.view(got["value"], q) if got["value"] is not None else None,
            "held_at": got["at"], "held_why": got["why"]}


@bp.route("/accounts", methods=["GET"])
def device_accounts():
    """Accounts on the devices: every login account the saved configs hold, each against
    intent; searched, and re-read when the coverage reader announces `read_account`. A read:
    nothing is written, no device is asked."""
    return _strict(render_template("v2/_device_accounts.html", **accounts_ctx(
        (request.args.get("q") or "").strip()[:80])))


def _fleet_region(code: int = 200, **chosen):
    return _strict(render_template("v2/_read_account_coverage.html", **fleet_ctx(**chosen)),
                   code)


def _op(code: int = 200, op=None):
    """The card in place under the coverage: Add's form, preview or result, or the
    rollout's form, preview or run."""
    from modules.preview_confirm import confirm_part

    return _strict(render_template("v2/_read_account_op.html", op=op or {},
                                   may=confirm_part(request, "approve"),
                                   may_send=confirm_part(request, "confirm")), code)


def _chosen(args) -> dict:
    return {k: (args.get(k) or "").strip() for k in ("q", "network", "platform", "state")} | {
        "open_group": (args.get("open") or "").strip()}


@bp.route("/read-account/fleet", methods=["GET"])
def read_account_fleet():
    """On the devices: the held coverage, filtered and searched; re-read when the coverage
    reader announces `read_account`. A read: nothing is written, no device is asked."""
    return _fleet_region(**_chosen(request.args))


@bp.route("/read-account/close", methods=["GET"])
def read_account_close():
    """Cancel: the card's place empty again, nothing changed."""
    return _op()


@bp.route("/read-account/add", methods=["GET"])
def read_account_add_form():
    """Add the read-only account…: the devices to tick, from the held coverage; nothing
    written. ``tick`` (all-not-yet, network:<name>, platform:<words>) ticks a group."""
    from modules.nsot import read_account as RA

    tick = (request.args.get("tick") or "").strip()
    return _op(op={"state": "add_form", "c": RA.candidates(), "tick": tick})


@bp.route("/read-account/add/preview", methods=["POST"])
def read_account_add_preview():
    """The Add's preview: per ticked device the intent change and the lines a deploy will
    send, masked, and the devices refused by name. Writes nothing. With ``mode=update`` (the
    form's own hidden field, sent by Update the read-only account's lines…), Update's
    preview instead (C3583): each line its intent holds in another form, old -> new. It reads
    and validates every ticked device's intent, so it runs as a job (C3529), its card drawn
    at once and redrawn with the preview when the job ends (`read_account_add_previewed`)."""
    from modules import identity
    from modules.nsot import read_account as RA

    picks = RA.picks_of(request.form.getlist("device"))
    reason = " ".join((request.form.get("reason") or "").split())
    update = request.form.get("mode") == "update"
    if not picks:
        # Refused at once: nothing to read (the preview's own words for it).
        p = RA.update_preview(picks) if update else RA.add_preview(picks)
        p.pop("ok")
        return _op(400, op={"state": "update_preview" if update else "add_preview", "p": p,
                            "reason": reason, "picked": []})
    job = RA.preview_start(picks, reason, identity.request_actor(), update=update)
    return _op(op={"state": "add_previewing", "job": job, "update": update,
                   "count": len(picks)})


@bp.route("/read-account/add/preview/<job>", methods=["GET"])
def read_account_add_previewed(job):
    """The Add's (or Update's) preview for its job: still reading, the preview, or why there is
    none. Re-read when the job announces `fleet_change`; reopened from In progress."""
    from modules.nsot import capture_job
    from modules.nsot import read_account as RA

    got = capture_job.get(job)
    if got is None:
        return _op(op={"state": "add_unknown", "job": job})
    if got["state"] == "running":
        return _op(op={"state": "add_previewing", "job": job,
                       "update": got.get("kind") == RA.PREVIEW_KINDS[True]})
    _opened(job)
    out = got.get("payload") or {}
    if got["state"] == "failed" or "preview" not in out:
        return _op(op={"state": "add_unknown", "job": job,
                       "error": got.get("error") or "the preview did not finish"})
    p = dict(out["preview"])
    code = 200 if p.pop("ok") else 400        # said by the status and by `p.error`
    return _op(code, op={"state": "update_preview" if out.get("update") else "add_preview",
                         "p": p, "reason": out.get("reason", ""),
                         "picked": out.get("picked") or []})


@bp.route("/read-account/add", methods=["POST"])
def read_account_add():
    """Commit the previewed Add as the verified person with their reason: refused, nothing
    written, unless the preview made again has the confirmed hash; one commit per network.
    With ``mode=update``, the previewed Update the read-only account's lines (C3583), the
    same way (`read_account.update_commit`). The preview is made again for every ticked
    device, so it runs as a job (C3529), its answer drawn when it ends
    (`read_account_added`)."""
    from modules import identity
    from modules.nsot import read_account as RA

    picks = RA.picks_of(request.form.getlist("device"))
    reason = " ".join((request.form.get("reason") or "").split())
    update = request.form.get("mode") == "update"
    job = RA.commit_start(picks, request.form.get("hash") or "", reason,
                          identity.request_actor(), update=update)
    return _op(op={"state": "adding", "job": job, "update": update, "count": len(picks)})


@bp.route("/read-account/added/<job>", methods=["GET"])
def read_account_added(job):
    """The Add's (or Update's) commit for its job: still committing, its refusal over the
    preview made again, or what it committed and the rollout it offers. Re-read when the job
    announces `fleet_change`; reopened from In progress."""
    from modules.nsot import capture_job
    from modules.nsot import read_account as RA

    got = capture_job.get(job)
    if got is None:
        return _op(op={"state": "add_unknown", "job": job})
    if got["state"] == "running":
        return _op(op={"state": "adding", "job": job,
                       "update": got.get("kind") == RA.COMMIT_KINDS[True]})
    _opened(job)
    out = got.get("payload") or {}
    if got["state"] == "failed" or "commits" not in out:
        return _op(op={"state": "add_unknown", "job": job,
                       "error": got.get("error") or out.get("error")
                       or "the commit did not finish"})
    update = bool(out.get("update"))
    if not out["ok"] and not out["commits"]:
        p = dict(out.get("preview") or {"error": out.get("error", "")})
        p.pop("ok", None)
        return _op(409, op={"state": "update_preview" if update else "add_preview", "p": p,
                            "reason": out.get("reason", ""), "picked": out.get("picked") or [],
                            "refused": out["error"]})
    done = [c for c in out["commits"] if c["commit"]]
    roll = None
    if done:
        # The coverage reads again only once its reader has been woken by the commit, so the
        # devices just committed are offered with those it held as waiting already.
        net = done[0]["network"]
        roll = _rollout_form(net, sorted(set(RA.pending_of(net)) | set(done[0]["devices"])))
    # C3531: each further network committed is offered its own rollout, with the devices just
    # committed named, as the first's form is (the coverage has not read them yet).
    more = [{"network": c["network"], "devices": list(c["devices"])} for c in done[1:]]
    return _op(op={"state": "added", "commits": out["commits"], "error": out["error"],
                   "actor": got["actor"], "roll": roll, "more": more, "updated": update,
                   "source": RA.UPDATE_SOURCE if update else RA.SOURCE})


def _rollout_form(network: str, devices=None, canary: str = "", size=None, named=(),
                  options=None) -> dict:
    from modules.nsot import listref
    from modules.nsot import read_account as RA

    pending = RA.pending_of(network)
    chosen = [d for d in (devices if devices is not None else pending)]
    # The network whose devices the form offers is always one of its choices: a network on
    # disk the registry has not caught up with (`listref.exists`) is never drawn as another
    # network's devices under the select's first name.
    names = listref.names()
    if network and network not in names:
        names = [network] + names
    return {"network": network, "networks": names,
            "devices": chosen, "canary": canary, "size": size or RA.WAVE,
            "wave_max": RA.WAVE_MAX, "named": [d for d in named if d],
            "options": RA.fleet_change_options(options), "settle_max": RA.SETTLE_MAX}


@bp.route("/read-account/rollout", methods=["GET"])
def read_account_rollout_form():
    """Roll it out: the network, its devices whose intent names the account and whose golden
    does not hold it (the held coverage), the canary and the wave size; nothing sent. The
    network is the one named (``network``, else the page's ``list``); with none named, the
    active network when it has devices waiting, else the first network (by name) the held
    coverage has devices waiting in: a measured default, so the coverage bar's Roll it out…
    opens on the devices it counts, never on an empty network. ``device`` names the devices
    instead (a seed's next step: the coverage has not read its commit yet)."""
    from modules.nsot import listref
    from modules.nsot import read_account as RA

    network = (request.args.get("network") or request.args.get("list") or "").strip()
    if not network:
        active = listref.active().name
        waiting = sorted({r["network"] for r in (RA.held()["value"] or {}).get("devices") or []
                          if r.get("state") == "pending"})
        network = active if active in waiting or not waiting else waiting[0]
    named = [d for d in request.args.getlist("device") if d.strip()]
    return _op(op={"state": "roll_form", "roll": _rollout_form(network, named or None)})


def _size(form) -> int:
    from modules.nsot import read_account as RA
    try:
        return max(1, min(RA.WAVE_MAX, int(form.get("size") or RA.WAVE)))
    except ValueError:
        return RA.WAVE


@bp.route("/read-account/rollout/plan", methods=["POST"])
def read_account_rollout_plan():
    """Start the rollout's one preview as a job (every chosen device's program through the
    deploy's own plan) and answer with its card at once. Sends nothing, writes nothing."""
    from modules import identity
    from modules.nsot import read_account as RA

    network = (request.form.get("network") or "").strip()
    devices = [d for d in request.form.getlist("device") if d.strip()]
    canary = (request.form.get("canary") or "").strip()
    size = _size(request.form)
    named = request.form.getlist("management")
    options = RA.fleet_change_options(request.form)
    roll = _rollout_form(network, devices, canary, size, named, options)
    if not devices:
        return _op(400, op={"state": "roll_form", "roll": roll,
                                      "refused": "no device is chosen: tick one to roll out"})
    job = RA.plan_start(network, devices, canary, size, identity.request_actor(), named,
                        options)
    return _op(op={"state": "roll_planning", "job": job, "roll": roll})


@bp.route("/read-account/rollout/plan/<job>", methods=["GET"])
def read_account_rollout_planned(job):
    """The rollout's preview for its job: still planning, the plan, its refusal, or why there
    is none. Re-read when the plan job announces `fleet_change`."""
    from modules.nsot import capture_job

    got = capture_job.get(job)
    plan = (got or {}).get("payload") or {}
    if plan.get("network") and not request.args.get("network"):
        # Reopened from In progress (`ra_job`): the form's values are the plan's own.
        roll = _rollout_form(plan["network"], [d["device"] for d in plan.get("devices") or []]
                             + list(plan.get("unchanged") or [])
                             + [r["device"] for r in plan.get("refused") or []],
                             plan.get("canary", ""), plan.get("size"), plan.get("named") or (),
                             plan.get("options"))
    else:
        roll = _rollout_form((request.args.get("network") or "").strip(),
                             request.args.getlist("device"),
                             (request.args.get("canary") or "").strip(), _size(request.args),
                             request.args.getlist("management"), request.args)
    if got is None:
        return _op(op={"state": "roll_unknown", "job": job, "roll": roll})
    if got["state"] == "running":
        return _op(op={"state": "roll_planning", "job": job, "roll": roll})
    _opened(job)
    if got["state"] == "failed" or not plan.get("ok"):
        return _op(op={"state": "roll_form", "roll": roll, "refused": (
            got.get("error") or plan.get("error") or "the plan did not finish")})
    # Drawn: every field but `ok`, which this branch is (a refused plan is the form's).
    return _op(op={"state": "roll_plan", "plan": {k: v for k, v in plan.items() if k != "ok"},
                   "roll": roll, "elapsed_s": got.get("elapsed_s")})


@bp.route("/read-account/rollout", methods=["POST"])
def read_account_rollout_confirm():
    """The ONE confirm of the whole plan by its hash, its options with it, as a verified
    person: one job makes the plan again, refuses unless its hash is the one confirmed (a
    changed option is a changed hash), then THE engine runs the canary and every wave by
    itself. Answers at once with the run's card."""
    from modules import identity
    from modules.nsot import read_account as RA

    network = (request.form.get("network") or "").strip()
    who = identity.identify(request)
    job = RA.rollout_start(network, [d for d in request.form.getlist("device") if d.strip()],
                           (request.form.get("canary") or "").strip(), _size(request.form),
                           (request.form.get("hash") or "").strip(),
                           actor=identity.request_actor(), actor_kind=getattr(who, "kind", ""),
                           named=request.form.getlist("management"),
                           options=RA.fleet_change_options(request.form))
    return _op(202, op={"state": "roll_running", "job": job, "network": network})


def _opened(job: str) -> None:
    """The job's result was drawn for the person looking: it leaves their "Finished, not opened
    yet" (`capture_job.mark_opened`, the one home)."""
    from modules.nsot import capture_job
    from routes.operations import viewer_key

    try:
        capture_job.mark_opened(job, viewer_key())
    except Exception:                                 # noqa: BLE001 (the list keeps it)
        log.warning("read account: job %s not marked opened", job, exc_info=True)


@bp.route("/read-account/job/<job>", methods=["GET"])
def read_account_job(job):
    """A job this card started, reopened from In progress (``ra_job`` on the page): its card as
    the job's own route draws it, by its kind (the preview, the run, the probe)."""
    from modules.nsot import capture_job
    from modules.nsot import read_account as RA

    kind = ((capture_job.card_jobs() and next((j for j in capture_job.card_jobs()
                                               if j["job"] == job), None)) or {}).get("kind", "")
    if kind in RA.PREVIEW_KINDS.values():
        return read_account_add_previewed(job)
    if kind in RA.COMMIT_KINDS.values():
        return read_account_added(job)
    if kind == "read-only account rollout preview":
        return read_account_rollout_planned(job)
    if kind == "read-only account rollout":
        return read_account_rollout_run(job)
    if kind == "read-only account probe":
        return read_account_probe_job(job)
    from modules.nsot import read_account_replace as RR
    if kind == RR.PREVIEW_KIND:
        return read_account_carry_previewed(job)
    if kind == RR.RUN_KIND:
        return read_account_carried(job)
    return _op(op={"state": "roll_unknown", "job": job, "roll": {"network": ""}})


@bp.route("/read-account/rollout/go-on", methods=["POST"])
def read_account_rollout_go_on():
    """Continue the rollout, after the pause its plan chose: the person's press, as a verified
    person, the rest of the waves from the paused run's own record, by themselves."""
    from modules import identity
    from modules.nsot import capture_job
    from modules.nsot import read_account as RA

    paused = (request.form.get("job") or "").strip()
    run = ((capture_job.get(paused) or {}).get("payload")) or {}
    why = RA.go_on_refusal(run)
    if why:
        return _op(409, op={"state": "roll_refused", "error": why, "job": paused,
                                      "network": run.get("network", "")})
    # C4245: the first press takes the paused job over; a second (another person, another tab,
    # In progress's link) is refused, so the waves left never start twice.
    continued = dict(run, state="continued", continued=True, continued_by="",
                     words="continued: Continue ran the waves left")
    if not capture_job.take_over(paused, "paused", continued):
        return _op(409, op={"state": "roll_refused", "job": paused,
                            "error": RA.go_on_refusal(continued),
                            "network": run.get("network", "")})
    try:
        who = identity.identify(request)
        job = RA.rollout_go_on(run, actor=identity.request_actor(),
                               actor_kind=getattr(who, "kind", ""))
    except Exception:
        # Nothing started: the rollout is paused again, so Continue can be pressed once more.
        capture_job.take_over(paused, "continued", run)
        raise
    capture_job.take_over(paused, "continued", dict(continued, continued_by=job))
    return _op(202, op={"state": "roll_running", "job": job,
                                  "network": run.get("network", "")})


@bp.route("/read-account/rollout/run/<job>", methods=["GET"])
def read_account_rollout_run(job):
    """The rollout's card for its job: running, paused (after the canary, or before a
    management-path device), stopped, done, refused, or why there is none. Running, and once it
    ended, each device on THE stepper, from the batch deploy's own record (`deploy_job.track`,
    `deploy_job.waves_card`); *q* finds a device in a long run."""
    from modules import deploy_job
    from modules.nsot import capture_job

    got = capture_job.get(job)
    network = (request.args.get("network") or "").strip()
    if got is None:
        return _op(op={"state": "roll_unknown", "job": job, "roll": {"network": network}})

    def stepper(net, results=None):
        return deploy_job.waves_card(
            deploy_job.state(job), net, results=results, label="The rollout", key=f"ra-{job}",
            q=request.args.get("q", ""), search_target="#ra-op",
            search=("credential_profiles_v2.read_account_rollout_run",
                    {"job": job, "network": net}))
    if got["state"] == "running":
        return _op(op={"state": "roll_running", "job": job, "network": network,
                       "run": stepper(got.get("list") or network)})
    _opened(job)
    run = got.get("payload") or {}
    if run.get("state") == "continued" and run.get("continued_by") \
            and run["continued_by"] != job:
        # C4245: a paused rollout Continue took over is drawn as its continuation (the waves
        # left), never as paused again or as done.
        return read_account_rollout_run(run["continued_by"])
    if run.get("state") == "continued":
        return _op(op={"state": "roll_running", "job": job, "network": network,
                       "run": stepper(got.get("list") or network)})
    if got["state"] == "failed" or run.get("state") == "refused":
        return _op(op={"state": "roll_refused", "job": job,
                                 "network": run.get("network", ""),
                                 "error": got.get("error") or run.get("error") or
                                 "the run did not finish"})
    # Each device's steps, one level down, while this server keeps their trail.
    steps = stepper(run.get("network") or got.get("list") or network, run.get("results") or [])
    return _op(op={"state": "roll_run", "job": job, "r": _run_view(run),
                   "run": steps if steps and any(x["steps"] for x in steps["rows"]) else None})


def _run_view(run: dict) -> dict:
    """What the run's card draws: each wave with its devices' outcomes in place."""
    plan = run.get("plan") or {}
    results = {r.get("device"): r for r in run.get("results") or []}
    waves = []
    for n, batch in enumerate(plan.get("batches") or []):
        rows = []
        for d in batch:
            r = results.get(d)
            if r is None:
                outcome, why = ("waiting" if n >= run.get("next", 0) else "not attempted"), ""
            else:
                outcome = r.get("outcome") or ""
                why = r.get("reason") or (r.get("verify") or {}).get("summary") or ""
                if outcome == "deployed" and (r.get("verify") or {}).get("ok") is False:
                    outcome = "verify failed"
            rows.append({"device": d, "outcome": outcome, "why": why,
                         # C3586: saved at a config that departs from its intent.
                         "departs": (r or {}).get("departs_intent") or "",
                         "probe": (r or {}).get("probe") or {},
                         "carries": len((plan.get("carries") or {}).get(d) or [])})
        waves.append({"n": n, "kind": ("canary" if n == 0 else "management"
                                        if n in (plan.get("confirm_at") or []) else "wave"),
                      "rows": rows})
    return {"state": run.get("state", ""), "network": run.get("network", ""),
            "stopped": run.get("stopped", ""), "became": run.get("became", ""), "waves": waves,
            "departs": [x["device"] for w in waves for x in w["rows"] if x["departs"]],
            "not_started": run.get("not_started") or [], "told": run.get("told") or {},
            "hash": plan.get("hash", ""),
            "carries": {d: len(v) for d, v in (plan.get("carries") or {}).items()}}


@bp.route("/read-account/probe", methods=["GET"])
def read_account_probe_preview():
    """Probe the read-only account…: the probe's own plan for one device (whom it signs in as,
    every command in order and what is expected, its hash). Touches no device; writes nothing."""
    from modules.nsot import read_account_op as RAO

    p = RAO.preview((request.args.get("network") or "").strip(),
                    (request.args.get("device") or "").strip())
    return _op(200 if p["ok"] else 400, op={"state": "probe_preview", "p": p})


@bp.route("/read-account/probe", methods=["POST"])
def read_account_probe_confirm():
    """Confirm the probe's hash as a verified person: one job makes the plan again, refuses
    unless its hash is the one confirmed (or inside the backup window), then runs the probe
    holding the device and records it. Answers at once with the run's card."""
    from modules import identity
    from modules.nsot import read_account_op as RAO

    network = (request.form.get("network") or "").strip()
    device = (request.form.get("device") or "").strip()
    job = RAO.start(network, device, (request.form.get("hash") or "").strip(),
                    identity.request_actor())
    return _op(202, op={"state": "probe_running", "job": job, "network": network,
                        "device": device})


@bp.route("/read-account/probe/job/<job>", methods=["GET"])
def read_account_probe_job(job):
    """The probe's card for its job: running, its result (the verdict and each row), refused,
    or why there is none (its record is on History either way)."""
    from modules.nsot import capture_job

    network = (request.args.get("network") or "").strip()
    device = (request.args.get("device") or "").strip()
    got = capture_job.get(job)
    if got is None:
        return _op(op={"state": "probe_unknown", "network": network, "device": device})
    if got["state"] == "running":
        return _op(op={"state": "probe_running", "job": job, "network": network,
                       "device": device})
    run = got.get("payload") or {}
    if got["state"] == "failed" or run.get("state") != "done":
        return _op(op={"state": "probe_refused", "network": network, "device": device,
                       "error": got.get("error") or run.get("error") or
                       "the probe did not finish"})
    return _op(op={"state": "probe_done", "network": network, "device": device,
                   "r": run["rec"], "record": run["record"]})


# ------------------------------- a read-only account's new password, carried (C3427)
# Replace its password… on an account some device holds keeps the new one waiting
# (`credentials.set_read_account_pending`); Carry it to the devices… previews each device's
# rotation and carries it, one confirm, as a job (modules/nsot/read_account_replace.py).

@bp.route("/read-account/carry/preview", methods=["POST"])
def read_account_carry_preview():
    """Carry it to the devices…: the preview of every device holding the account, each one's
    rotation planned from its own line, as a job (it reads each device); its card drawn at once
    and redrawn with the preview when it ends. Sends nothing; writes nothing."""
    from modules import identity
    from modules.nsot import read_account_replace as RR

    profile = (request.form.get("name") or "").strip()
    refused = _nothing_waiting(profile)
    if refused:
        return refused
    job = RR.preview_start(profile, identity.request_actor())
    return _op(op={"state": "carry_previewing", "job": job, "profile": profile})


def _nothing_waiting(profile: str):
    """The preview's refusal, drawn at once with no job started, when *profile* has no new
    read-only password waiting (none named, or none held); else None."""
    from modules import credentials

    if (credentials.read_accounts().get(profile) or {}).get("pending"):
        return None
    return _op(400, op={"state": "carry_preview", "p": {
        "profile": profile or "no profile", "username": "", "devices": [], "already": [],
        "fingerprint": "", "error": (f"{profile}'s read-only account has no new password "
                                     "waiting" if profile else "no profile was named")}})


@bp.route("/read-account/carry/preview/<job>", methods=["GET"])
def read_account_carry_previewed(job):
    """The preview for its job: still reading, the preview with its fingerprint to confirm, its
    refusal, or why there is none. Re-read when the job announces `fleet_change`."""
    from modules.nsot import capture_job

    got = capture_job.get(job)
    if got is None:
        return _op(op={"state": "carry_unknown", "job": job})
    out = got.get("payload") or {}
    if got["state"] == "running":
        return _op(op={"state": "carry_previewing", "job": job, "profile": out.get("profile")})
    _opened(job)
    if got["state"] == "failed" or "plan" not in out:
        return _op(op={"state": "carry_unknown", "job": job,
                       "error": got.get("error") or "the preview did not finish"})
    p = out["plan"]
    return _op(200 if p["ok"] else 400, op={"state": "carry_preview", "p": p})


@bp.route("/read-account/carry", methods=["POST"])
def read_account_carry_confirm():
    """Confirm the preview's fingerprint as a verified person: one job makes the plan again,
    refuses unless its fingerprint is the one confirmed, then rotates each device in order,
    stopping at the first that does not take it, and makes the new password current once every
    device holds it. Answers at once with the run's card."""
    from modules import identity
    from modules.nsot import read_account_replace as RR

    actor = identity.request_actor()
    profile = (request.form.get("name") or "").strip()
    refused = _nothing_waiting(profile)
    if refused:
        return refused
    job = RR.run_start(profile, (request.form.get("hash") or "").strip(), actor,
                       identity.actor_verification(actor))
    return _op(202, op={"state": "carrying", "job": job, "profile": profile})


@bp.route("/read-account/carry/<job>", methods=["GET"])
def read_account_carried(job):
    """The run's card for its job: running, each device's outcome and whether the new password
    is now current, refused over the preview made again, or why there is none (each device's
    rotation is on its History either way)."""
    from modules.nsot import capture_job

    got = capture_job.get(job)
    if got is None:
        return _op(op={"state": "carry_unknown", "job": job})
    out = got.get("payload") or {}
    if got["state"] == "running":
        return _op(op={"state": "carrying", "job": job, "profile": out.get("profile")})
    _opened(job)
    if got["state"] == "failed" or "result" not in out:
        return _op(op={"state": "carry_unknown", "job": job,
                       "error": got.get("error") or "the run did not finish"})
    if "plan" in out:
        return _op(409, op={"state": "carry_preview", "p": out["plan"],
                            "refused": out["result"]["error"]})
    return _op(op={"state": "carried", "r": out["result"]})


@bp.route("/read-account/drop", methods=["POST"])
def read_account_drop():
    """Drop the new password: the one waiting is forgotten and the current one kept, as the
    verified person, recorded; refused, nothing dropped, while any device already holds it."""
    from modules import credential_profiles_page as P
    from modules import identity

    actor = identity.request_actor()
    got = P.drop_read((request.form.get("name") or "").strip(), actor=actor,
                      verified=identity.actor_verification(actor))
    if not got["ok"]:
        return _read_region(400, state="drop_refused", name=request.form.get("name", ""),
                            error=got["error"])
    return _read_region(**{k: v for k, v in got.items() if k not in ("ok", "error")},
                        state="dropped", actor=actor)


# ---------------------------------------------------------------- scheduled rotation (C724)

@bp.route("/policy", methods=["GET"])
def policy_form():
    """Rotation policy…: the profile's policy in a form in place; nothing written."""
    from modules.nsot import scheduled_rotation as SR

    name = (request.args.get("name") or "").strip()
    return _region(op={"state": "policy", "name": name, "days": SR.DAYS,
                       "policy": SR.policies().get(name) or {}})


@bp.route("/policy", methods=["POST"])
def policy_save():
    """Set the profile's rotation policy as the verified PERSON, and record it (who, when,
    what); the result in place."""
    from modules import identity
    from modules.nsot import scheduled_rotation as SR

    actor = identity.request_actor()
    ident = identity.verified_identity()
    name = (request.form.get("name") or "").strip()
    got = SR.set_policy(name, request.form, actor=actor,
                        verified=identity.actor_verification(actor),
                        person=bool(ident is not None and ident.kind == "person"))
    if not got["ok"]:
        return _region(400, op={"state": "policy", "name": name, "refused": got["error"],
                                "days": SR.DAYS, "policy": dict(request.form)})
    return _region(op=dict(got, state="policy_saved", actor=actor))


@bp.route("/rotate-due", methods=["GET"])
def rotate_due_preview():
    """Rotate due devices now…: the devices it would take and those it leaves, each with why,
    and the hash to confirm. Reads files only; asks no device and changes nothing."""
    from modules.nsot import scheduled_rotation as SR

    return _region(op={"state": "rotate_preview", "p": SR.preview()})


@bp.route("/rotate-due", methods=["POST"])
def rotate_due_confirm():
    """Start the run as a job, as the verified person, bound to the previewed hash (the run
    recomputes it and refuses, naming both, when the due devices moved)."""
    from modules import identity
    from modules.nsot import scheduled_rotation as SR

    confirmed = (request.form.get("hash") or "").strip()
    p = SR.preview()
    if not confirmed or confirmed != p["hash"]:
        return _region(409, op={"state": "rotate_preview", "p": p, "refused": (
            f"the due devices changed since the preview you confirmed ({confirmed or 'none'} "
            f"-> {p['hash']}): nothing was sent; read them again and confirm")})
    if p["no_change"]:
        return _region(409, op={"state": "rotate_preview", "p": p, "refused": (
            f"inside {p['no_change']}: no run starts then; "
            "nothing was sent")})
    job, run_id = SR.start_now(actor=identity.request_actor(), confirmed=confirmed)
    return _region(202, op={"state": "rotating", "job": job, "run": run_id,
                            "r": SR.run_card(run_id)})


@bp.route("/rotate-due/job/<job>", methods=["GET"])
def rotate_due_job(job):
    """The run's card for its job: running on the one stepper, its result, or why there is
    none (this process has no record of it: the run's own record is on the page)."""
    return _region(op=_rotate_op(job, (request.args.get("run") or "").strip()))


def _rotate_op(job: str, run_id: str) -> dict:
    """The run's card's ``op`` for *job*: its card route's, and the tab's opened on the run
    (``rot_job``, ``rot_run``; In progress's link, C3601)."""
    from modules.nsot import capture_job
    from modules.nsot import scheduled_rotation as SR

    got = capture_job.get(job)
    r = SR.run_card(run_id)
    if got is None or r is None:
        return {"state": "rotate_unknown", "job": job, "run": run_id}
    if got["state"] == "failed":
        return {"state": "rotate_failed", "job": job, "run": run_id,
                "error": got.get("error") or "no reason was recorded", "r": r}
    state = "rotating" if got["state"] == "running" else "rotate_done"
    result = ((got.get("payload") or {}).get("result")) or {}
    return {"state": state, "job": job, "run": run_id, "r": r, "result": result}
