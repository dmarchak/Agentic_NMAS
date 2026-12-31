"""routes/sdn_v2.py — OBSERVE › SDN: a network's SDN controllers and their switches' flows
(PHASE8_PLAN 17.1 S11; boards SdnControllers, SdnFlows and SdnPhone, signed off 2026-10-27 under
the Phase 7 mode; docs/fidelity/sdn.md).

A read: the SDN reader's stored value, drawn by modules/sdn_page.py beside the network's
connection list; never a controller call per view. The region redraws when the reader announces
`sdn`. Test connection on a controller's card asks that controller now with what is saved, and
answers in place; it changes nothing. The connections themselves are edited in Settings ›
Integrations (the card's "Edit connection"). The operations below (a flow's Add, Edit and
Remove, a response, a lost response's Re-apply…) are each the flow-operation core's.
"""

import logging
import time

from flask import Blueprint, render_template, request

from modules.outbound import no_store
from routes.device_v2 import _strict

log = logging.getLogger(__name__)

bp = Blueprint("sdn_v2", __name__, url_prefix="/v2/sdn")

TABS = (("controllers", "Controllers"), ("switches", "Switches"), ("flows", "Flows"),
        ("apps", "Apps"), ("policies", "Policies"), ("responses", "Responses"))
#: The tabs `region` draws (`_sdn_view.html`); Switches and Policies have routes of their own.
REGION_TABS = ("controllers", "flows", "apps", "responses")


def _list_name() -> str:
    from modules.nsot import listref
    from routes.list_param import named_list

    return named_list(request) or listref.active().name


def _ctx(tab: str) -> dict:
    from modules import sdn_page

    network = _list_name()
    if tab == "apps":
        from modules import sdn_apps_page

        # Each field by its literal name, so a scan of what the route reads names it.
        g = sdn_apps_page.apps_view(network, {
            "app": (request.args.get("app") or "").strip(),
            "v": (request.args.get("v") or "").strip(),
            "controller": (request.args.get("controller") or "").strip(),
            "receipt": (request.args.get("receipt") or "").strip(),
            "deploy_job": (request.args.get("deploy_job") or "").strip(),
            "preview_job": (request.args.get("preview_job") or "").strip(),
            "export_job": (request.args.get("export_job") or "").strip()})
    elif tab == "responses":
        from modules import sdn_ops_page

        g = sdn_ops_page.responses_view(
            network, (request.args.get("run") or "").strip(), q=request.args.get("q") or "",
            sev=request.args.get("sev") or "", incident=request.args.get("incident") or "")
    else:
        g = (sdn_page.flows_view(network, request.args) if tab == "flows"
             else sdn_page.controllers_view(network))
    # C2325: a network with no controller names the networks that have one, a click away.
    from modules.sdn import connections as SC
    mine = SC.connections(network)
    other = SC.elsewhere(network) if mine["state"] == "none" else []
    # C2003: when this drawing stops being current with no redraw (the reader's page promise).
    return {"g": g, "tabs": TABS, "fresh": sdn_page.redraw_promise(),
            "no_controller": mine["state"] == "none", "elsewhere": other}


@bp.route("", methods=["GET"])
def page():
    """SDN › Controllers (board SdnControllers)."""
    from routes.v2 import _page

    return _page("v2/sdn.html", active_nav="sdn", list_name=_list_name(), **_ctx("controllers"))


@bp.route("/flows", methods=["GET"])
def flows():
    """SDN › Flows (board SdnFlows)."""
    from routes.v2 import _page

    return _page("v2/sdn.html", active_nav="sdn", list_name=_list_name(), **_ctx("flows"))


@bp.route("/apps", methods=["GET"])
def apps():
    """SDN › Apps (board controller-app-deploy, artboards A, B, H and J, signed off by the
    operator 2026-11-07): the network's controllers, the apps each runs by Mercury's record,
    an app's page (`?app=`), a receipt (`?receipt=`). A read."""
    from routes.v2 import _page

    return _page("v2/sdn.html", active_nav="sdn", list_name=_list_name(), **_ctx("apps"))


@bp.route("/view", methods=["GET"])
def region():
    """The page's region alone: re-read when `sdn` is announced, and asked again with a filter.
    Writes nothing. A tab the region does not draw (Switches and Policies have routes of their
    own) is refused, naming it, never drawn as Controllers (C2912)."""
    from flask import Response

    tab = request.args.get("tab") or "controllers"
    if tab not in REGION_TABS:
        return Response(f"The SDN region draws {', '.join(REGION_TABS)}; not {tab!r}.\n",
                        status=400, mimetype="text/plain")
    return _strict(render_template("v2/_sdn_view.html", **_ctx(tab)))


@bp.route("/responses", methods=["GET"])
def responses():
    """SDN › Responses (board SdnResponses): what awaits a person, the mode, the loop, the
    rules. A read."""
    from routes.v2 import _page

    return _page("v2/sdn.html", active_nav="sdn", list_name=_list_name(), **_ctx("responses"))


@bp.route("/log", methods=["GET"])
def log_region():
    """The loop's log panel alone (C1971), for the run the picker names (`?run=<job id>`; the
    newest when none): the whole run, newest line first. A read."""
    from modules import sdn_ops_page

    lg = sdn_ops_page.log_view(_list_name(), (request.args.get("run") or "").strip())
    resp = _strict(render_template("v2/_sdn_log.html", lg=lg))
    # C2052: on Responses the run picked is put in the page's own address (replaced, never
    # pushed: a pick is no new page), its filters kept, so Reload and a copied link open the
    # same run; the newest run is the address with none.
    from urllib.parse import parse_qsl, urlsplit

    from flask import url_for

    here = urlsplit(request.headers.get("HX-Current-URL") or "")
    if request.headers.get("HX-Request") and here.path == url_for("sdn_v2.responses"):
        was = dict(parse_qsl(here.query))
        keep = {k: was[k] for k in ("list", "q", "sev") if was.get(k)}
        newest = (lg.get("runs") or [{}])[0].get("job")
        if lg.get("job") and lg["job"] != newest:
            keep["run"] = lg["job"]
        resp.headers["HX-Replace-Url"] = url_for("sdn_v2.responses", **keep)
    return resp


@bp.route("/log/download", methods=["GET"])
def log_download():
    """Download log (C1971): one run of the loop's log as plain text, every line, oldest
    first, named for the network and the run (`<job id>.log`, the job id naming both). A read;
    a run that is not in the log is a 404 naming it."""
    from flask import Response

    from modules.sdn import loop

    got = loop.run_text(_list_name(), (request.args.get("run") or "").strip())
    if got["state"] != "ok":
        return Response(f"No log to download: {got['error']}.\n", status=404,
                        mimetype="text/plain")
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in got["job"])
    return Response(got["text"], mimetype="text/plain",
                    headers={"Content-Disposition": f'attachment; filename="{safe}.log"',
                             "Cache-Control": "no-store"})


@bp.route("/collection/download", methods=["GET"])
def collection_download():
    """Download JSON (C1995): every switch's flows, what they can show and its port rates, as
    the last read kept them. A read of Mercury's store, never a controller call; a network with
    no read kept is a 404 saying so."""
    import json

    from flask import Response

    from modules import sdn_ops_page

    network = _list_name()
    got = sdn_ops_page.collection_json(network)
    if got["state"] != "ok":
        return Response("Nothing to download: " + (
            f"{network}'s last read could not be read ({got['error']})" if got["error"]
            else f"{network}'s SDN controllers have not been read yet") + ".\n", status=404,
            mimetype="text/plain")
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "_"
                   for ch in f"sdn-{network}-{got['read_at']}")
    return Response(json.dumps(got, indent=1, sort_keys=True) + "\n",
                    mimetype="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{safe}.json"',
                             "Cache-Control": "no-store"})


# ───────────────────────────────────────────────────────────────────────────── operations
# PHASE8_PLAN 17.1 S8 and S16 (C1912): every flow Mercury adds, edits or removes, and every
# response, is ONE operation (modules/sdn/flow_ops.py): a preview of the exact requests, a
# confirm bound to their hash as a verified person, the apply holding the switch, Verify,
# rollback, and the record. The card (_sdn_op.html) is drawn in place of the control's slot.

def _op_card(d: dict, status: int = 200):
    return _strict(render_template("v2/_sdn_op.html", d=d)), status


def _refused_beside(words: str, status: int = 409):
    """A refusal of a control whose success redraws the whole region (`hx-target` ``#sdn``,
    outerHTML), drawn after the form that asked (``HX-Retarget: this``, ``HX-Reswap:
    afterend``), never over the region (C2003). An error answer that is a fragment is swapped
    (static/js/nmas_v2.js `neverSilent`), so a one-line refusal swapped as ``#sdn`` replaced the
    page's whole region, its live listener (``nmas:sdn from:body``) and its stale note with it:
    SDN › Responses then never redrew again, and said nothing, until it was loaded again.
    Beside the form, the region and its listener stay, and its next redraw draws the state
    that refused it."""
    resp = _strict(render_template("v2/_sdn_answer.html", refused=words), status)
    resp.headers["HX-Retarget"] = "this"
    resp.headers["HX-Reswap"] = "afterend"
    return resp


def _network_of_form() -> str:
    from routes.list_param import submitted_list

    name, _refusal = submitted_list(request)
    return name or _list_name()


@bp.route("/flow/form", methods=["GET"])
def flow_form():
    """The editor in place (board SdnFlowEdit): Add on a switch, Edit or Remove on a flow. A
    read; the form posts its preview."""
    return _strict(render_template("v2/_sdn_flow_form.html", f={
        "do": request.args.get("do", "add"), "connection": request.args.get("connection", ""),
        "dpid": request.args.get("dpid", ""), "target": request.args.get("target", ""),
        "meter_id": request.args.get("meter_id", ""), "list": _list_name()}))


def _refusal_kept(network: str, plan: dict, what: str) -> dict:
    """A preview the protected set refused, kept as the record of a verified person's press
    (C2944: who and how verified, the switch, what was asked, what refused it): `flow_ops.
    keep_refusal`'s answer, ``{}`` for any other plan. How the person was verified is the
    request's own (`identity.actor_verification`: ``none`` for anyone not verified), and a
    press that is no verified person's is answered as ever and NOT recorded
    (`flow_intent.refusal_not_recorded`), which the card says. Written here, where the press
    is answered: the plan is every preview's, and writes nothing."""
    from modules import identity
    from modules.sdn import flow_ops

    actor = identity.request_actor()
    return flow_ops.keep_refusal(network, plan or {}, what=what, stage="preview", actor=actor,
                                 actor_verified=identity.actor_verification(actor))


@bp.route("/flow/preview", methods=["POST"])
def flow_preview():
    """The preview of a person's Add, Edit or Remove: the exact requests and their hash, read
    from the switch now. It writes nothing but, for a verified person, the record of a
    preview the protected set refused (`_refusal_kept`), which the card names."""
    from modules import sdn_ops_page
    from modules.sdn import flow_form, flow_ops

    network = _network_of_form()
    try:
        ask = flow_form.ask_from_form(request.form)
    except flow_form.FormRefused as exc:
        return _op_card(sdn_ops_page.refused(network, "flow", str(exc)), 400)
    p = flow_ops.plan(network, ask)
    return _op_card(sdn_ops_page.preview(network, "flow", ask, p,
                                         refusal=_refusal_kept(network, p, "flow")),
                    200 if p["ok"] else 409)


@bp.route("/flow/confirm", methods=["POST"])
def flow_confirm():
    """Apply the previewed change as the verified person, bound to the preview's hash."""
    from modules import identity, sdn_ops_page
    from modules.sdn import flow_ops

    network = _network_of_form()
    ask, refused = sdn_ops_page.carried_ask(request.form)
    if refused:
        return _op_card(sdn_ops_page.refused(network, "flow", refused), 400)
    done = flow_ops.apply(network, ask, (request.form.get("hash") or "").strip(),
                          actor=identity.request_actor(),
                          actor_verified=identity.actor_verification(identity.request_actor()),
                          typed=request.form.get("typed", ""))
    return _op_card(sdn_ops_page.result(network, "flow", done),
                    200 if done["outcome"] != "refused" else 409)


@bp.route("/response/<rid>/preview", methods=["POST"])
def response_preview(rid):
    """The preview of a response awaiting a person: its catalogue action built from the
    detection and checked against the evidence, the exact requests and their hash. Writes
    nothing but the record of a preview the protected set refused (`_refusal_kept`).
    *source* is the card's source picker (C2002), refused unless it is one of the
    hosts its port offers (`closed_loop._response_source`)."""
    from modules import sdn_ops_page
    from modules.sdn import closed_loop, loop

    network = _network_of_form()
    row = next((r for r in loop.awaiting(network)["rows"] if r.get("id") == rid), None)
    if row is None:
        return _op_card(sdn_ops_page.refused(network, "response", f"no response {rid} is "
                                                                  "awaiting a person"), 404)
    action = (request.form.get("action") or row.get("action") or "").strip()
    params = {k: request.form.get(k) for k in ("source", "hard_timeout", "rate", "burst", "unit")
              if (request.form.get(k) or "").strip()}
    got = closed_loop.respond_to_threat(network, row["detection"], action, params)
    kept = _refusal_kept(network, got.get("plan"), "response")
    return _op_card(sdn_ops_page.response_preview(network, row, got, refusal=kept),
                    200 if got["ok"] else 409)


@bp.route("/response/<rid>/classify", methods=["POST"])
def response_classify(rid):
    """Classify (PHASE8_PLAN 17.1 S7): a response awaiting a person classified by AI, one
    recorded, capped call as the person who pressed it (`closed_loop.classify_threat`), its
    answer checked in code and kept with the response, its catalogue action proposed. Nothing
    is sent to a switch: the response still waits for a person's preview and confirm."""
    from modules import identity
    from modules.ai import triggers
    from modules.sdn import closed_loop, loop

    network = _network_of_form()
    row = next((r for r in loop.awaiting(network)["rows"] if r.get("id") == rid), None)
    if row is None:
        return _refused_beside(f"no response {rid} is awaiting a person", 404)
    actor = identity.request_actor()
    got = closed_loop.classify_threat(network, row["detection"], actor=actor,
                                      trigger=triggers.person(actor))
    if got["ok"]:
        loop.classified(network, rid, got, actor=actor)
    ctx = _ctx("responses")
    ctx["g"]["classify"] = {"rid": rid, "ok": got["ok"], "error": got.get("error", ""),
                            "detail": got.get("detail", "")}
    return _strict(render_template("v2/_sdn_view.html", **ctx))


@bp.route("/response/confirm", methods=["POST"])
def response_confirm():
    """Apply the previewed response as the verified person (HITL), bound to its hash; the
    awaiting response is closed as confirmed with the operation's id."""
    from modules import identity, sdn_ops_page
    from modules.sdn import closed_loop, loop

    # The person's press, the confirm's time in the response's latency (C2007).
    pressed = time.time()
    network = _network_of_form()
    ask, refused = sdn_ops_page.carried_ask(request.form)
    rid = (request.form.get("rid") or "").strip()
    if refused:
        return _op_card(sdn_ops_page.refused(network, "response", refused), 400)
    actor = identity.request_actor()
    action = (request.form.get("action") or "").strip()
    row = next((r for r in loop.awaiting(network)["rows"] if r.get("id") == rid), {}) \
        if rid else {}
    # The response kept's detection: a source chosen among its port's hosts is held to them
    # again here (C2002, `closed_loop.confirm_source_refusal`).
    done = closed_loop.respond_to_threat(
        network, row.get("detection") or None, action,
        confirm={"ask": ask, "hash": (request.form.get("hash") or "").strip()}, actor=actor,
        actor_verified=identity.actor_verification(actor),
        classified_by=closed_loop.classified_words(row.get("classification"), action),
        override=request.form.get("override", ""))
    # The response's line in the loop's log, as AUTO's is written (`closed_loop.log_response`):
    # the switch, the operation and the entries as Verify read them back.
    logged = closed_loop.log_response(network, done, action=ask.get("action") or action,
                                      who=actor, ask=ask, response_id=rid,
                                      overrode=done.get("overrode") or "")
    if done.get("outcome") == "verified" and rid:
        try:
            loop.resolve(network, rid, "confirmed", actor=actor, operation=done.get("id", ""),
                         action=ask.get("action") or action,
                         actor_verified=identity.actor_verification(actor),
                         latency=loop.latency_of(row, pressed, time.time()))
        except ValueError as exc:
            done["note"] = str(exc)
    if not logged.get("logged"):
        done["note"] = "; ".join(x for x in (done.get("note"), "its line in the loop's log "
                                             f"could not be written ({logged.get('error')})")
                                 if x)
    return _op_card(sdn_ops_page.result(network, "response", done),
                    200 if done.get("outcome") != "refused" else 409)


@bp.route("/reapply/preview", methods=["POST"])
def reapply_preview():
    """Re-apply… on a switch of SDN › Flows (C2018): the preview of putting back exactly a
    response's missing recorded flows and meter, each flow for the time its hard timeout has
    left, read from the switch now. Writes nothing but the record of a preview the protected
    set refused (`_refusal_kept`)."""
    from modules import sdn_ops_page
    from modules.sdn import reapply

    network = _network_of_form()
    got = reapply.preview(network, (request.form.get("connection") or "").strip(),
                          (request.form.get("dpid") or "").strip(),
                          (request.form.get("key") or "").strip())
    kept = _refusal_kept(network, got.get("plan"), "reapply")
    return _op_card(sdn_ops_page.reapply_preview(network, got, refusal=kept),
                    200 if got["ok"] else 409)


@bp.route("/reapply/confirm", methods=["POST"])
def reapply_confirm():
    """Apply the previewed re-apply as the verified person (HITL), bound to its hash and held
    to the records again (`reapply.confirm`); recorded as a re-apply of the response, with
    its line in the loop's log."""
    from modules import identity, sdn_ops_page
    from modules.sdn import closed_loop, reapply

    network = _network_of_form()
    ask, refused = sdn_ops_page.carried_ask(request.form)
    if refused:
        return _op_card(sdn_ops_page.refused(network, "reapply", refused), 400)
    actor = identity.request_actor()
    done = reapply.confirm(network, ask, (request.form.get("hash") or "").strip(), actor=actor,
                           actor_verified=identity.actor_verification(actor))
    if done.get("outcome") != "refused":
        # Something was sent: its line in the loop's log, as a response's is written.
        logged = closed_loop.log_response(
            network, done, action=f"re-apply of {(ask.get('reapply') or {}).get('action')}",
            who=actor, ask=ask)
        if not logged.get("logged"):
            done["note"] = ("its line in the loop's log could not be written "
                            f"({logged.get('error')})")
    return _op_card(sdn_ops_page.result(network, "reapply", done),
                    200 if done.get("outcome") != "refused" else 409)


@bp.route("/watch/<wid>/propose", methods=["POST"])
def watch_propose(wid):
    """Rate-limit this source… on a watched large-packet stream (C2313's condition, the
    operator's decision of 2026-11-03, option (i)): the watching row made a response awaiting
    a person (`loop.propose_from_watch`), its action the rate limit, its parameters the
    catalogue's defaults, its why naming the verified person who pressed it; the watching row
    closed as proposed by a person. Checked as the flood rule's response under the network's
    policy (the stream is the flood rule's held candidate). Nothing is sent and no AI is
    asked: the response is then previewed and confirmed by hash as any is. Refused beside the
    control, naming why; made, the region drawn with the new response open."""
    from modules import identity
    from modules.sdn import loop

    network = _network_of_form()
    actor = identity.request_actor()
    try:
        made = loop.propose_from_watch(network, wid, actor=actor,
                                       actor_verified=identity.actor_verification(actor),
                                       actor_kind=identity.request_identity().kind)
    except loop.ProposalRefused as exc:
        return _refused_beside(str(exc))
    ctx = _ctx("responses")
    ctx["g"]["incidents"]["open"] = made["response"]["id"]
    return _strict(render_template("v2/_sdn_view.html", **ctx))


@bp.route("/watch/<wid>/tripwire", methods=["POST"])
def watch_tripwire(wid):
    """Watch its ports… on a watched High packet rate (Lab 9 A, the operator's go of 2026-11-20
    after the step-4 measurement): the preview of Mercury's tripwire for the row's source
    (`closed_loop.tripwire_ask`: one flow per TCP port a scan touches, to the subnet NetBox
    records the source in, going on by the switch's own goto, for 120 s), drawn as a person's
    flow change on SDN › Flows' card: the exact requests and their hash, read from the switch
    now; Send is the flow editor's confirm (`flow_confirm`), verified and recorded. A source
    touching six or more of them is then called a scan of high confidence
    (`detect._tripwire_scans`). Writes nothing but, for a verified person, the record of a
    preview the protected set refused (`_refusal_kept`)."""
    from modules import sdn_ops_page
    from modules.sdn import closed_loop, flow_ops, loop

    network = _network_of_form()
    # A watching row, or a flood incident awaiting a person (a scan over 50 pps meets the
    # flood rule after its 30 s hold, so its watching row has joined the flood by then).
    row = next((r for r in loop.watching(network)["rows"] + loop.awaiting(network)["rows"]
                if r.get("id") == wid), None)
    # The page's own answer (`tripwire_of`): the row's detection, or on an incident a watching
    # row joined, the watch's (the Lab 9 demo rehearsal, 2026-12-01).
    offer, watched_d = sdn_ops_page.tripwire_of(
        row or {}, loop.watch_detections(network) if row and row.get("began_as") else {})
    if row is None or not offer["offered"]:
        return _op_card(sdn_ops_page.refused(
            network, "flow", f"no watched row or flood incident {wid} is open on {network}: "
                             "it ended, joined an incident or was dismissed, or is not one a "
                             "tripwire answers"), 409)
    got = closed_loop.tripwire_ask(network, watched_d)
    if not got["ok"]:
        return _op_card(sdn_ops_page.refused(network, "flow", got["error"]), 409)
    p = flow_ops.plan(network, got["ask"])
    if p["ok"]:
        p = dict(p, words=[got["words"]] + list(p["words"]))
    return _op_card(sdn_ops_page.preview(network, "flow", got["ask"], p,
                                         refusal=_refusal_kept(network, p, "flow")),
                    200 if p["ok"] else 409)


@bp.route("/response/<rid>/dismiss", methods=["POST"])
def response_dismiss(rid):
    """Dismiss a response awaiting a person, with their reason; nothing is sent."""
    from modules import identity
    from modules.sdn import loop

    network = _network_of_form()
    try:
        actor = identity.request_actor()
        loop.resolve(network, rid, "dismissed", actor=actor, why=request.form.get("reason", ""),
                     actor_verified=identity.actor_verification(actor))
    except ValueError as exc:
        return _refused_beside(str(exc))
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


# ───────────────────────────────────────── Lab 9 B3, board F: link failure and the matrix

@bp.route("/link/<lid>/verify", methods=["POST"])
def link_verify(lid):
    """Verify the reroute on a link-failure card (board F; `link_failure.verify_now`): the
    trace over the controller's flow tables, every host pair; its outcome kept on the card as
    the person's. The stored read, or, when that read is from before the failure, the SDN
    reader's own read again now, bounded (a person's press, never a page load). Reads only:
    nothing is sent to a controller or switch but the reader's reads."""
    from modules import identity
    from modules.sdn import link_failure

    network = _network_of_form()
    row = next((r for r in link_failure.open_rows(network)["rows"] if r.get("id") == lid), None)
    if row is None:
        return _refused_beside(f"no link-failure card {lid!r} is open on {network}")
    got = link_failure.verify_now(network, row.get("detection") or {},
                                  by=identity.request_actor())
    link_failure.record_verify(network, lid, got, actor=identity.request_actor())
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


@bp.route("/link/<lid>/dismiss", methods=["POST"])
def link_dismiss(lid):
    """Dismiss a link-failure card with a reason; the link stays detected until the controller
    lists it again. Nothing is sent."""
    from modules import identity
    from modules.sdn import link_failure

    network = _network_of_form()
    try:
        actor = identity.request_actor()
        link_failure.close(network, lid, "dismissed", actor=actor,
                           why=request.form.get("reason", ""),
                           actor_verified=identity.actor_verification(actor))
    except ValueError as exc:
        return _refused_beside(str(exc))
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


@bp.route("/capabilities/read", methods=["POST"])
def capabilities_read():
    """Read again what each switch can do (board F's capability matrix, `capability.read`):
    each switch's description, meter features and table features through its controller,
    reads only, kept for the matrix and the responses' fallback."""
    from modules.sdn import capability

    got = capability.read(_network_of_form())
    if not got["ok"]:
        return _refused_beside(f"the capability matrix could not be read: {got['error']}")
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


@bp.route("/mode", methods=["POST"])
def mode_set():
    """Turn AUTO on (a verified person, a reason, an expiry, the allowed risk), start a dry run
    (C2012: a reason, the risk it is judged at), or turn either off, for this network (17.4).
    Recorded."""
    import time

    from modules import identity
    from modules.sdn import modes

    network = _network_of_form()
    actor = identity.request_actor()
    try:
        if request.form.get("mode") == "auto":
            hours = float(request.form.get("hours") or 0)
            modes.turn_on(network, actor=actor,
                          actor_verified=identity.actor_verification(actor),
                          reason=request.form.get("reason", ""),
                          until=time.time() + hours * 3600,
                          allowed_risk=request.form.get("risk", "low"))
        elif request.form.get("mode") == "dry_run":
            modes.start_dry_run(network, actor=actor,
                                actor_verified=identity.actor_verification(actor),
                                reason=request.form.get("reason", ""),
                                allowed_risk=request.form.get("risk", "low"))
        else:
            modes.turn_off(network, actor=actor,
                           actor_verified=identity.actor_verification(actor),
                           why=request.form.get("reason", ""))
    except (ValueError, modes.ModeRefused) as exc:
        return _refused_beside(str(exc))
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


@bp.route("/declared/add", methods=["POST"])
def declared_add():
    """Declare a host this network's responses never target, or activity to expect from one
    (C2010, C2019, C2262; `declared.declare`), or approve a rule for AUTO (C2013,
    `declared.approve`), as the verified person with their reason."""
    from modules import identity
    from modules.sdn import declared

    network = _network_of_form()
    f, actor = request.form, identity.request_actor()
    who = {"actor": actor, "actor_verified": identity.actor_verification(actor),
           "reason": f.get("reason", ""), "owner": f.get("owner", ""), "days": f.get("days")}
    try:
        if f.get("kind") == "auto":
            declared.approve(network, f.get("rule", ""), risk=f.get("risk", ""), **who)
        else:
            declared.declare(network, f.get("kind", ""), f.get("address", ""),
                             rules=f.getlist("rule"), **who)
    except declared.DeclaredRefused as exc:
        return _refused_beside(str(exc))
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


@bp.route("/declared/<did>/end", methods=["POST"])
def declared_end(did):
    """End one declaration now (`declared.end`), as the verified person."""
    from modules import identity
    from modules.sdn import declared

    network, actor = _network_of_form(), identity.request_actor()
    try:
        declared.end(network, did, actor=actor,
                     actor_verified=identity.actor_verification(actor))
    except declared.DeclaredRefused as exc:
        return _refused_beside(str(exc))
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


@bp.route("/policy", methods=["POST"])
def policy_set():
    """Set this network's response policy (the Lab 8 walk's objective 3.1): for each rule, its
    default and the other catalogue actions allowed, from the rules' form on Responses.
    Refused, beside Save, naming why (an action that does not answer its rule, a rule with
    none, the policy moved since the form drew it); saved, the region drawn again. Recorded
    in the network's settings record as the verified person."""
    import json

    from flask import make_response

    from modules import identity
    from modules.sdn import closed_loop

    network = _network_of_form()
    value = {}
    for rule in closed_loop.RULES:
        default = (request.form.get(f"{rule}_default") or "").strip()
        also = [a.strip() for a in request.form.getlist(f"{rule}_allowed") if a.strip()]
        value[rule] = ([default] if default else []) + [a for a in also if a != default]
    raw = (request.form.get("loaded") or "").strip()
    try:
        loaded = raw if raw == "unreadable" else json.loads(raw) if raw else None
    except ValueError:
        loaded = None
    if not (loaded == "unreadable" or isinstance(loaded, dict)):
        return _strict(render_template("v2/_sdn_answer.html", refused=(
            "the form carried no policy as the page drew it, so a change made since could not "
            "be told from yours; nothing was saved: load the page again"))), 409
    actor = identity.request_actor()
    try:
        closed_loop.save_policy(network, value, actor=actor,
                                actor_verified=identity.actor_verification(actor),
                                loaded=loaded)
    except closed_loop.PolicyRefused as exc:
        return _strict(render_template("v2/_sdn_answer.html", refused=str(exc))), 409
    resp = make_response(_strict(render_template("v2/_sdn_view.html", **_ctx("responses"))))
    # The answer replaces the region (the rules now draw the policy saved), not the slot
    # beside Save that a refusal is drawn in.
    resp.headers["HX-Retarget"] = "#sdn"
    resp.headers["HX-Reswap"] = "outerHTML"
    return resp


@bp.route("/loop", methods=["POST"])
def loop_set():
    """Start or stop the loop on this network (S10). Recorded in its log. A start runs for the
    minutes the form's Run for names (Lab 9 B3, board F: the loop stops by itself at its bound,
    `loop.DEFAULT_RUN_FOR_S` when none is sent)."""
    from modules import identity
    from modules.sdn import loop

    network = _network_of_form()
    actor = identity.request_actor()
    verified = identity.actor_verification(actor)
    try:
        if request.form.get("run") == "start":
            minutes = request.form.get("run_for")
            try:
                run_for = float(minutes) * 60 if minutes else loop.DEFAULT_RUN_FOR_S
            except ValueError:
                raise ValueError(f"the loop runs for a number of minutes, not {minutes!r}") \
                    from None
            loop.start(network, actor=actor, run_for=run_for, actor_verified=verified,
                       interval=float(request.form.get("interval") or loop.DEFAULT_INTERVAL))
        else:
            loop.stop(network, actor=actor, actor_verified=verified)
    except ValueError as exc:
        return _refused_beside(str(exc))
    return _strict(render_template("v2/_sdn_view.html", **_ctx("responses")))


@bp.route("/controller/<name>/test", methods=["POST"])
def controller_test(name):
    """Test connection on a controller's card: its driver's `test()` now, with what is saved,
    drawn in place. Changes nothing; the card's state stays the reader's until its next read."""
    from modules.sdn import connections

    tested = connections.test_saved(_list_name(), name)
    return _strict(render_template("v2/_sdn_answer.html", tested=tested, name=name,
                                   list_name=_list_name()))


# ───────────────────────────────────────────────────────────── the controller app deploy (P6)
# Board nsot-export (C2777; the operator's decision 8 of 2026-11-08, self-signed under the Phase
# 7 mode): SDN › Apps' NSOT export card. One operation (modules/nsot/export_op.py): the preview
# reads NetBox now and draws the export's hash and what it changes; the confirm, bound to that
# hash as a verified person, reads NetBox again and commits the export. The card is drawn in
# place of itself (`#nsot-export`).

def _export_card(x: dict, status: int = 200):
    return _strict(render_template("v2/_sdn_export.html", x=x)), status


def _export_network() -> tuple:
    from routes.list_param import submitted_list

    return submitted_list(request)


@bp.route("/export", methods=["GET"])
def export_card():
    """The NSOT export card at rest (Cancel, Close): the committed export as its history says;
    or, given a *job* (C2860), that preview's or commit's card as its job stands, read again
    when a job starts or ends. A read."""
    from modules.nsot import export_op

    job = (request.args.get("job") or "").strip()
    if job:
        x = export_op.card(job, _list_name(), (request.args.get("preview_job") or "").strip())
        # A job whose answer is a refusal answers 409, as its request did when it ran there.
        return _export_card(x, 409 if x["state_card"] == "refused" else 200)
    return _export_card(dict(export_op.last(_list_name()), state_card="rest"))


@bp.route("/export/preview", methods=["POST"])
def export_preview():
    """Export from NetBox…: the network's export read from NetBox, its hash beside the
    committed one and what it changes by kind (artboards C and D), as a job (C2860): the card
    answers at once, busy, and draws the preview when the job ends. Writes nothing."""
    from modules import identity
    from modules.nsot import export_op

    network, refused = _export_network()
    if refused:
        return _export_card({"state_card": "refused", "network": network, "error": refused},
                            400)
    job = export_op.start_preview(network, identity.request_actor())
    return _export_card(export_op.card(job, network, started=True), 202)


@bp.route("/export/confirm", methods=["POST"])
def export_confirm():
    """Commit the export as the verified person, bound to the preview's hash, as a job
    (C2860): NetBox read again, a moved export or committed file refused naming both
    (artboards E and F). The card answers at once, its Commit busy, and draws the result when
    the job ends."""
    from modules import identity
    from modules.nsot import export_op

    network, refused = _export_network()
    if refused:
        return _export_card({"state_card": "refused", "network": network, "error": refused},
                            400)
    actor = identity.request_actor()
    then_blob = request.form.get("base_blob")
    job = export_op.start_confirm(network, (request.form.get("hash") or "").strip(),
                                  actor=actor, actor_verified=identity.actor_verification(actor),
                                  then_sha=(request.form.get("sha256") or "").strip(),
                                  then_blob=then_blob.strip() if then_blob is not None else None)
    return _export_card(export_op.card(job, network,
                                       (request.form.get("preview_job") or "").strip(),
                                       started=True), 202)


# Board controller-app-deploy (artboards C to H), signed off by the operator 2026-11-07; C2677.
# One operation (modules/apps/deploy_op.py): the preview is `channel.plan` for the controller
# with the chosen set; the confirm, bound to the plan's hash as a verified person, starts the
# job that holds the controller, makes the plan again, declares the window, deploys,
# post-checks, rolls back on a miss and writes the receipt. The card is drawn in place of the
# control's slot, and follows the job by its id on `controller_deploy`.

def _app_card(d: dict, status: int = 200):
    return _strict(render_template("v2/_sdn_app_deploy.html", d=d)), status


def _apps_form():
    """``(network, controller, set, refusal)`` from a preview's or a confirm's form."""
    from modules.apps import deploy_op
    from routes.list_param import submitted_list

    name, refusal = submitted_list(request)
    controller = (request.form.get("controller") or "").strip()
    if refusal:
        return name, controller, {}, refusal
    if not controller:
        return name, controller, {}, "the form names no controller"
    try:
        chosen = deploy_op.parse_set(request.form.get("set") or "")
    except deploy_op.Refused as exc:
        return name, controller, {}, str(exc)
    return name, controller, chosen, ""


@bp.route("/apps/preview", methods=["POST"])
@no_store
def apps_preview():
    """The plan for the chosen set on the network's controller (artboards C and D): read from
    the controller now, the files staged here from their pins and removed again; nothing is
    sent. *redeploy* (K4) opens the full plan of a set the controller already runs. It runs as
    a job (C2791: a slow controller host could hold the request past the edge proxy's 100 s),
    answering at once with a card that redraws when the job announces `controller_preview`."""
    from modules import identity, sdn_apps_page

    network, controller, chosen, refused = _apps_form()
    if refused:
        return _app_card({"state": "refused", "controller": controller, "network": network,
                          "refusals": [refused]}, 400)
    # The host's three reads go through the reads engine, held and recorded for this person.
    job = sdn_apps_page.preview_start(network, controller, chosen,
                                      actor=identity.request_actor(),
                                      redeploy=request.form.get("redeploy") == "1")
    return _app_card({"state": "reading", "network": network, "job": job,
                      "controller": controller}, 202)


@bp.route("/apps/preview/job/<job>", methods=["GET"])
def apps_preview_job(job):
    """A preview's card by its job: still reading, its plan, or why there is none. Re-read
    when the job announces `controller_preview`; reopened from In progress (``preview_job``
    on the page), which marks it opened. A read."""
    from modules import sdn_apps_page
    from modules.nsot import capture_job
    from routes.operations import viewer_key

    got = capture_job.get(job)
    d = sdn_apps_page.preview_job_card(_list_name(), job, got)
    if got is not None and got["state"] != "running":
        capture_job.mark_opened(job, viewer_key())
    return _app_card(d, {"unread": 409, "refused": 409}.get(d["state"], 200))


@bp.route("/apps/confirm", methods=["POST"])
def apps_confirm():
    """Deploy the previewed set as the verified person, bound to the plan's hash: starts the
    job (it holds the controller for minutes, a restart and every switch's reconnect) and
    answers its running card at once."""
    import json

    from modules import identity, sdn_apps_page
    from modules.apps import deploy_op

    network, controller, chosen, refused = _apps_form()
    confirmed = (request.form.get("hash") or "").strip()
    if not refused and len(confirmed) != 64:
        refused = "the form carries no plan hash, so what you confirmed cannot be told"
    if refused:
        return _app_card({"state": "refused", "controller": controller, "network": network,
                          "refusals": [refused]}, 400)
    try:
        then = json.loads(request.form.get("parts") or "{}")
    except ValueError:
        then = {}
    actor = identity.request_actor()
    job = deploy_op.start(network, controller, chosen, confirmed,
                          then_parts=then if isinstance(then, dict) else {}, actor=actor,
                          actor_verified=identity.actor_verification(actor))
    return _app_card(sdn_apps_page.run_card(job), 202)


# Board app-publish (A to D), self-signed under the Phase 7 mode (C2854 P 1): a Draft's Run its
# tests, and Review and publish…'s preview and confirm, each drawn in the app page's slot.

def _publish_card(p: dict, status: int = 200):
    return _strict(render_template("v2/_sdn_app_publish.html", p=p)), status


def _publish_form():
    """``(network, app, version, refusal)`` from a Run its tests', a preview's or a confirm's
    form."""
    from routes.list_param import submitted_list

    name, refusal = submitted_list(request)
    app = (request.form.get("app") or "").strip()
    version = (request.form.get("version") or "").strip()
    if not refusal and not (app and version):
        refusal = "the form names no app version"
    return name, app, version, refusal


@bp.route("/apps/version/test", methods=["POST"])
def apps_version_test():
    """Run its tests: the version's own tests in the container harness on the network's
    controller Python, from its pinned blobs, the run kept with its record by its hash. Changes
    no device and nothing on the controller."""
    from modules import identity
    from modules.apps import publish_op

    network, app, version, refused = _publish_form()
    if refused:
        return _publish_card({"state": "refused", "network": network, "error": refused}, 400)
    actor = identity.request_actor()
    got = publish_op.run_tests(network, app, version, actor=actor,
                               actor_verified=identity.actor_verification(actor))
    # What the card draws: the record keeps how the person was verified; the card names them.
    if got.get("entry"):
        got["entry"] = {k: v for k, v in got["entry"].items() if k != "actor_verified"}
    return _publish_card({"state": "tested", "network": network, "name": app,
                          "version": version, **got}, 200 if got["ok"] else 409)


@bp.route("/apps/version/publish/preview", methods=["POST"])
@no_store
def apps_publish_preview():
    """Review and publish…: what Publish would record for this person, bound to a hash.
    Writes nothing."""
    from modules import identity
    from modules.apps import publish_op

    network, app, version, refused = _publish_form()
    if refused:
        return _publish_card({"state": "refused", "network": network, "error": refused}, 400)
    p = publish_op.preview(network, app, version, viewer=identity.request_actor())
    if not p["ok"]:
        return _publish_card({"state": "refused", "network": network, "error": p["error"]},
                             409)
    # What the card draws: a Draft has no publication, and the record keeps how the run's
    # person was verified.
    p.pop("publication", None)
    if p.get("test"):
        p["test"] = {k: v for k, v in p["test"].items() if k != "actor_verified"}
    return _publish_card(dict(p, state="preview"))


@bp.route("/apps/version/publish/confirm", methods=["POST"])
def apps_publish_confirm():
    """Publish the previewed version as the verified person, bound to the preview's hash, with
    the reason typed: checked again inside the record's lock and kept with the version's
    record."""
    from modules import identity
    from modules.apps import publish_op

    network, app, version, refused = _publish_form()
    confirmed = (request.form.get("hash") or "").strip()
    if not refused and len(confirmed) != 64:
        refused = "the form carries no preview hash, so what you confirmed cannot be told"
    if refused:
        return _publish_card({"state": "refused", "network": network, "error": refused}, 400)
    actor = identity.request_actor()
    done = publish_op.apply(network, app, version, confirmed, actor=actor,
                            actor_verified=identity.actor_verification(actor),
                            reason=request.form.get("reason") or "")
    outcome = done.pop("outcome")
    done.pop("reviewer_verified", None)
    return _publish_card(dict(done, state=outcome, network=network, name=app,
                              version=version), 200 if outcome == "published" else 409)


# Board authoring-from-words (D and F, and G for a new version, C2905), self-signed under the
# Phase 7 mode ("I-2 W 2", "C2905 W 1"; the operator's decision of 2026-11-10): Add an app as
# a Draft…, Mercury's one write path to a code repository (modules/apps/draft_write.py), a new
# app or a new version of a registered one, drawn in its card's place on SDN › Apps.

def _draft_card(d: dict, status: int = 200):
    return _strict(render_template("v2/_sdn_app_draft.html", d=d)), status


def _draft_refused(network: str, words: str, status: int, moved: bool = False):
    return _draft_card({"state": "refused", "network": network, "error": words,
                        "moved": moved}, status)


@bp.route("/apps/draft", methods=["GET"])
def apps_draft_card():
    """The control at rest (Cancel, Close), or its folder picker (``?open=form``): the code
    repository's setting read, nothing else. A read."""
    from modules.apps import draft_write

    want = "form" if request.args.get("open") == "form" else "rest"
    return _draft_card(draft_write.control(_list_name(), want))


@bp.route("/apps/draft/preview", methods=["POST"])
@no_store
def apps_draft_preview():
    """Preview adding the chosen folder as a Draft: each file with its path in the folder (the
    multipart filename static/js/nmas_draft.js sends), the top folder's name the app's; a new
    app, or a new version when the folder holds a version Mercury registered; the exact commit
    read from the repository now and its hash. Writes nothing."""
    from modules import identity
    from modules.apps import draft_write
    from routes.list_param import submitted_list

    network, refused = submitted_list(request)
    if refused:
        return _draft_refused(network, refused, 400)
    uploads = request.files.getlist("file")
    if draft_write.too_many(len(uploads)):
        return _draft_refused(network, draft_write.too_many(len(uploads)), 400)
    # Each read to one byte past a file's cap at most, so an oversized file is refused by its
    # cap without being held whole.
    name, files, why = draft_write.files_from_upload(
        [(f.filename, f.read(draft_write.MAX_FILE_BYTES + 1)) for f in uploads])
    if why:
        return _draft_refused(network, why, 400)
    actor = identity.request_actor()
    p = draft_write.preview(network, name, files, actor=actor,
                            actor_verified=identity.actor_verification(actor))
    if not p["ok"]:
        return _draft_refused(network, p["error"], 409)
    # What the card draws: where git reads from, the verification, the caps and the changes'
    # fingerprint (under the hash the card draws) stay here.
    for key in ("ok", "error", "source", "author_verified", "caps", "changes_sha"):
        p.pop(key, None)
    return _draft_card(dict(p, state="preview"))


@bp.route("/apps/draft/confirm", methods=["POST"])
def apps_draft_confirm():
    """Add the previewed Draft as the verified person, bound to the preview's hash: the program
    made again inside the copy's lock, the commit built in a throwaway repository and pushed
    fast-forward only, recorded, then fetched so it registers as a Draft."""
    from modules import identity
    from modules.apps import draft_write
    from routes.list_param import submitted_list

    network, refused = submitted_list(request)
    confirmed = (request.form.get("hash") or "").strip()
    name = (request.form.get("name") or "").strip()
    if not refused and len(confirmed) != 64:
        refused = "the form carries no preview hash, so what you confirmed cannot be told"
    files, why = draft_write.files_from_form(request.form.getlist("path"),
                                             request.form.getlist("content"))
    if refused or why:
        return _draft_refused(network, refused or why, 400)
    actor = identity.request_actor()
    done = draft_write.apply(network, name, files, confirmed, actor=actor,
                             actor_verified=identity.actor_verification(actor),
                             then_base=request.form.get("base"),
                             then_files=request.form.get("files_sha"))
    if done["outcome"] != "added":
        return _draft_refused(network, done["error"], 409, moved=done.get("moved", False))
    # What the card draws: the fetch's own words are in the record; the card says registered.
    for key in ("outcome", "error", "moved", "fetch"):
        done.pop(key, None)
    return _draft_card(dict(done, state="added"))


@bp.route("/apps/run/<job>", methods=["GET"])
def apps_run(job):
    """A confirm's card by its job, read again on `controller_deploy`: its steps while it
    runs, then its result from the receipt. A read."""
    from modules import sdn_apps_page

    return _app_card(sdn_apps_page.run_card(job))


@bp.route("/apps/receipt/<rid>.json", methods=["GET"])
def apps_receipt_json(rid):
    """Download the receipt (JSON), artboard H: the whole record as kept, masked again on the
    way out. A read; a receipt the network does not hold is a 404 naming it."""
    import json

    from flask import Response

    from modules import controller_deploy_receipts as deploy_receipts

    r = deploy_receipts.get(_list_name(), rid)
    if r is None:
        return Response(f"No receipt {rid[:40]} in {_list_name()}.\n", status=404,
                        mimetype="text/plain")
    safe = "".join(ch for ch in rid if ch.isalnum())[:40]
    return Response(json.dumps(deploy_receipts.masked(r), indent=2, sort_keys=True) + "\n",
                    mimetype="application/json",
                    headers={"Content-Disposition":
                             f'attachment; filename="controller-deploy-{safe}.json"',
                             "Cache-Control": "no-store"})
