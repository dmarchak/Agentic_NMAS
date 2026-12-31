"""The read screens on v2 (C547 and C548; NSOT_READS.md, boards A to E, signed off 2026-10-08).

Ask the device is the device page's last tab (board A). Every read goes through the reads
engine (`modules/nsot/reads.py`): the allowlist first, the device held while read, masked,
capped, recorded. A run is a job; the card listens for `reads`, never a timer.
"""

import logging
from modules import words as W

from flask import Blueprint, redirect, render_template, request, url_for
from modules.outbound import no_store

from routes.device_v2 import _device_or_404, _strict

log = logging.getLogger(__name__)

bp = Blueprint("reads_v2", __name__, url_prefix="/v2")


def _card(ref, dev, **kw):
    from modules import reads_page
    return reads_page.ask(ref.name, dev["hostname"], **kw)


# The card alone (GET) is `device_v2.ask`, the tab bar's address for every tab.


@bp.route("/device/<name>/ask/check", methods=["GET"])
def ask_check(name):
    """Run, and why the command as typed cannot run (or what it costs). Asks no device."""
    from modules import reads_page
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    command, reason = request.args.get("command", ""), request.args.get("reason", "")
    _ref, dev = found
    c = {"check": reads_page.check(command, 1, reason, drivers=(dev.get("device_type", ""),)),
         "state": "idle", "host": name,
         "reason": reads_page.reason_part([command], reason)}
    html = render_template("v2/_ask_check.html", c=c)
    # C582: the reason field follows the command (out of band), but never redraws itself
    # while it is the field being typed in (C573's lesson): its own input asks `part=run`.
    if request.args.get("part") != "run":
        html += render_template("v2/_ask_reason.html", c=c, oob=True)
    return _strict(html)


@bp.route("/device/<name>/ask", methods=["POST"])
@no_store
def ask_run(name):
    """Start the read as a job, as the verified person, or refuse it with nothing sent (the
    refusal recorded). Answers the card (htmx), or the device page at its card."""
    from modules import identity
    from modules.nsot import reads
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    command = (request.form.get("command") or "").strip()
    reason = (request.form.get("reason") or "").strip()
    got = reads.start(ref.name, [dev["hostname"]], [command], identity.request_actor(),
                      reason=reason)
    if not request.headers.get("HX-Request"):
        return redirect(url_for("device_v2.device", name=name, tab="ask", list=ref.name,
                                job=got.get("job", ""), run=got.get("run", ""),
                                command=command))
    c = _card(ref, dev, command=command, job=got.get("job", ""), run_id=got.get("run", ""),
              reason=reason)
    # A refusal is the card's answer (drawn in place, recorded), so it answers 200 like a run.
    return _strict(render_template("v2/_ask.html", c=c))


# =========================================================================== Show commands
# Boards B to E (C548): OBSERVE › Show commands, many devices at once, on the same engine.

def _list() -> str:
    from modules.nsot import listref
    from routes.list_param import named_list
    return named_list(request) or (request.form.get("list") or "").strip() or listref.active().name


def _pick_args(src) -> dict:
    rows = [c for c in src.getlist("command")]
    remove = src.get("remove", "")
    if remove.isdigit() and int(remove) < len(rows):
        rows.pop(int(remove))
    if src.get("add") and len(rows) < 10:
        rows.append("")
    # The devices Devices' bulk bar sent (C4461): ticked names, or every row shown ticked as
    # Devices' own search and filters (`sel_*`, carried by the card as it is redrawn).
    return {"q": src.get("q", ""), "role": src.get("role", ""),
            "platform": src.get("platform", ""), "site": src.get("site", ""), "commands": rows,
            "reason": (src.get("reason") or "").strip(), "names": src.getlist("device"),
            "selection": {k: src.get(f"sel_{k}", "") for k in ("match", "q", "state",
                                                               "platform")}}


def _with_set(name: str, args: dict, src) -> dict:
    """A saved set chosen (`set`, its card pressed; C4461): its commands fill the rows."""
    set_name = src.get("set", "")
    if set_name:
        from modules.nsot import command_sets
        s = next((x for x in command_sets.committed(name)["sets"] if x["slug"] == set_name), None)
        if s:
            args["commands"] = list(s["commands"])
    return args


@bp.route("/show-commands", methods=["GET"])
def show_commands():
    """The page: a new read (board B) and the network's recent runs. Opened from Devices' bulk
    bar (C4461, board run-pick B) it carries the ticked rows as `device`, or every row shown
    as Devices' `match` with its search and filters, which choose the devices here."""
    from modules import reads_page
    from routes.v2 import _page
    name = _list()
    args = _with_set(name, _pick_args(request.args), request.args)
    if request.args.get("match") == "1":
        args.update(q="", platform="", names=[], selection={
            "match": "1", "q": request.args.get("q", ""), "state": request.args.get("state", ""),
            "platform": request.args.get("platform", "")})
    return _page("v2/show_commands.html", active_nav="show_commands", list_name=name,
                 p=reads_page.pick(name, **args), runs=reads_page.recent_runs(name))


@bp.route("/show-commands/pick", methods=["GET"])
def show_commands_pick():
    """The pick card alone, redrawn as its filters or rows change (asks no device)."""
    from modules import reads_page
    name = _list()
    args = _with_set(name, _pick_args(request.args), request.args)
    return _strict(render_template("v2/_sc_pick.html", p=reads_page.pick(name, **args)))


@bp.route("/show-commands/devices", methods=["GET"])
def show_commands_devices():
    """The devices part alone as the filters change, and Run beside it (out of band): never the
    field being typed in (asks no device)."""
    from modules import reads_page
    p = reads_page.pick(_list(), **_pick_args(request.args))
    return _strict(render_template("v2/_sc_devices.html", p=p)
                   + render_template("v2/_sc_run.html", p=p, oob=True))


@bp.route("/show-commands/check", methods=["GET"])
def show_commands_check():
    """One command row's verdict as typed, and Run (out of band) from the whole form, so a typed
    valid command turns it on at once (asks no device)."""
    from modules import reads_page
    p = reads_page.pick(_list(), **_pick_args(request.args))
    i = request.args.get("i", "0")
    row = p["rows"][int(i)] if i.isdigit() and int(i) < len(p["rows"]) else None
    k = row["check"] if row else reads_page.check(request.args.get("command", ""), 2)
    return _strict(render_template("v2/_sc_check.html", k=k, i=i)
                   + render_template("v2/_sc_reason.html", p=p, oob=True)
                   + render_template("v2/_sc_run.html", p=p, oob=True))


@bp.route("/show-commands/reason", methods=["GET"])
def show_commands_reason():
    """C582: as the reason is typed, every command row's verdict and Run, out of band, from the
    whole form; never the reason field itself, which is the field being typed in (asks no
    device)."""
    from modules import reads_page
    p = reads_page.pick(_list(), **_pick_args(request.args))
    html = "".join(render_template("v2/_sc_check.html", k=row["check"], i=i, oob=True)
                   for i, row in enumerate(p["rows"]))
    return _strict(html + render_template("v2/_sc_run.html", p=p, oob=True))


@bp.route("/show-commands/run", methods=["POST"])
@no_store
def show_commands_run():
    """Start the run as a job, as the verified person, on exactly the devices the card showed:
    refused now (recorded, nothing asked) or the run's page."""
    from modules import identity, reads_page
    from modules.nsot import reads
    name = _list()
    args = _pick_args(request.form)
    p = reads_page.pick(name, **args)
    shown = (request.form.get("fingerprint") or "").strip()
    if shown != p["fingerprint"]:
        # The devices the filters match moved since the card was drawn: what runs must be what
        # the person saw, so nothing is asked and the card is drawn again, naming both.
        p = reads_page.pick(name, **args, error=(
            f"Not run: the devices these filters match changed since the card was drawn "
            f"(fingerprint {shown or 'none'} then, {p['fingerprint']} now: "
            f"{W.counted(len(p['devices']), 'device')} now). Check the list below and Run again."))
        return _strict(render_template("v2/_sc_pick.html", p=p))      # drawn in place
    got = reads.start(name, p["devices"], args["commands"], identity.request_actor(),
                      reason=args["reason"])
    target = url_for("reads_v2.show_commands_result", run_id=got["run"], job=got.get("job", ""),
                     list=name)
    if request.headers.get("HX-Request"):
        from flask import make_response
        r = make_response("", 204)
        r.headers["HX-Redirect"] = target
        return r
    return redirect(target)


def _result_ctx(name, run_id):
    from modules import reads_page
    a = request.args
    return reads_page.result(name, run_id, job=a.get("job", ""), find=a.get("find", ""),
                             text=a.get("text", ""), show=a.get("show", "grouped"),
                             left=a.get("left", ""), right=a.get("right", ""),
                             command=a.get("command", ""), against=a.get("against", ""))


@bp.route("/show-commands/run/<run_id:run_id>", methods=["GET"])
def show_commands_result(run_id):
    """A run's page (boards C and D): running with its progress, or its result."""
    from routes.v2 import _page
    name = _list()
    return _page("v2/show_commands_run.html", active_nav="show_commands", list_name=name,
                 r=_result_ctx(name, run_id))


@bp.route("/show-commands/run/<run_id:run_id>/part", methods=["GET"])
def show_commands_result_part(run_id):
    """The run's region alone: re-read on `reads` while running, and as its filters change."""
    name = _list()
    return _strict(render_template("v2/_sc_result.html", r=_result_ctx(name, run_id)))


@bp.route("/show-commands/logging-path", methods=["POST"])
@no_store
def logging_path_run():
    """Test the logging path (board F) as the verified person: on exactly the devices the card
    showed (its fingerprint, as Run), or again on a past test's devices (`again`, with `host`
    narrowing it to those named, each one of that test's). Refused now, drawn in place, or the
    new run's page."""
    from modules import identity, reads_page
    from modules.nsot import logging_path, reads
    name = _list()
    again = request.args.get("again", "")
    if again:
        past = reads.get(name, again) or {}
        known = past.get("devices") or []
        hosts = request.args.getlist("host") or known
        stray = [h for h in hosts if h not in known]
        why = (f"{name} holds no test {again}." if not past else
               f"{', '.join(stray)} was not tested in {again} (its devices: "
               f"{', '.join(known)})." if stray else "")
        got = {"refused": why} if why else logging_path.start(name, hosts,
                                                               identity.request_actor())
        if got.get("refused"):
            r = _result_ctx(name, again)
            r["error"] = got["refused"]
            return _strict(render_template("v2/_sc_result.html", r=r))
    else:
        # System health's card (C4461, board run-pick C): every device of the network, as
        # drawn; a refusal is drawn in that card, in place.
        lp = reads_page.logging_card(name)
        shown = (request.form.get("fingerprint") or "").strip()
        if shown != lp["fingerprint"]:
            return _strict(render_template("v2/_lp_card.html", lp=reads_page.logging_card(
                name, error=(f"Not tested: {name}'s devices changed since the card was drawn "
                             f"(fingerprint {shown or 'none'} then, {lp['fingerprint']} now: "
                             f"{W.counted(lp['devices'], 'device')} now). Test again to test these."))))
        got = logging_path.start(name, reads_page.device_names(name), identity.request_actor())
        if got.get("refused"):
            return _strict(render_template("v2/_lp_card.html", lp=reads_page.logging_card(
                name, error=f"Not tested: {got['refused']}")))
    target = url_for("reads_v2.show_commands_result", run_id=got["run"], job=got.get("job", ""),
                     list=name)
    if request.headers.get("HX-Request"):
        from flask import make_response
        resp = make_response("", 204)
        resp.headers["HX-Redirect"] = target
        return resp
    return redirect(target)


@bp.route("/show-commands/run/<run_id:run_id>/ignore", methods=["POST"])
def show_commands_ignore(run_id):
    """Record the columns the person ticked to ignore when grouping one command's answers
    (board C2, C580), as the verified person, then draw the run's region again. Nothing is asked
    of any device; the answers are kept whole."""
    from modules import identity, reads_page
    name = _list()
    why = reads_page.ignore(name, run_id, request.form.get("command", ""),
                            request.form.getlist("column"), identity.request_actor())
    r = _result_ctx(name, run_id)
    r["error"] = why
    return _strict(render_template("v2/_sc_result.html", r=r))


@bp.route("/show-commands/sets", methods=["POST"])
def show_commands_save_set():
    """Commit the card's commands as a saved set, as the verified person (R3), and redraw the
    card saying so, or why not."""
    from modules import identity, reads_page
    from modules.nsot import command_sets
    name = _list()
    args = _pick_args(request.form)
    got = command_sets.save(name, request.form.get("set_name", ""), args["commands"],
                            identity.request_actor(), request.form.get("set_description", ""))
    p = reads_page.pick(name, **args,
                        message=(f"Saved as {request.form.get('set_name', '').strip()!r}, "
                                 f"committed to {name}'s repository ({got.get('path')})."
                                 if got["ok"] else ""), error="" if got["ok"] else got["error"])
    return _strict(render_template("v2/_sc_pick.html", p=p))
