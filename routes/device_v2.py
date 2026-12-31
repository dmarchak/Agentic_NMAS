"""routes/device_v2.py — the device page in the redesign: THE SPIKE.

Approved by the operator on 2026-09-30 (NSOT_GUI_BRIEF 9b): the device
page's Overview and Monitoring tab, built in option A (server-rendered Jinja,
htmx for fragments, Alpine's CSP build for local state, one ES5 panel island
over uPlot, no build step), in the real app with real data, to be judged
first on look, smoothness and the phone, then on page weight, the CSP, lines
of code and whether the tests catch a planted defect.

Every route here is a READ. The page and its fragments carry the strict
policy (`csp.STRICT_POLICY`): no inline script, no inline style, no eval.
The device is addressed by NAME in the active list (the brief: an address
moves for a DHCP or ZTP device).
"""

import logging
from modules import words as W
import time

from flask import Blueprint, jsonify, render_template, request
from modules.outbound import no_store

from modules import csp, device_page

log = logging.getLogger(__name__)

bp = Blueprint("device_v2", __name__, url_prefix="/v2")

#: Every view a device page draws, each at its own address (`?tab=<key>`) with its manual
#: section. The UX fork's step 7b (board device-tabs; the interface proposal approved
#: 2026-12-03, "Tabs 8 → 5"): the bar draws five of them (`BAR`), named for the job; Logs is
#: Activity's second view, Neighbours the Overview's Neighbours tile, and Ask the device the
#: command bar at the foot of every view. Old addresses keep working: each opens its view
#: under the tab that holds it (`UNDER`).
TABS = [("overview", "Overview"), ("intent", "Configuration"), ("history", "Activity"),
        ("monitoring", "Performance"), ("netbox", "Inventory"), ("logs", "Logs"),
        ("neighbours", "Neighbours"), ("ask", "Ask the device")]
BAR = ("overview", "intent", "history", "monitoring", "netbox")
UNDER = {"logs": "history", "neighbours": "overview", "ask": "overview"}
BUILT = ("overview", "intent", "history", "monitoring", "logs", "netbox", "neighbours", "ask")


def _strict(resp, code=200):
    from flask import make_response

    r = make_response(resp, code)
    r.headers["Content-Security-Policy"] = csp.STRICT_POLICY
    return r


def _who() -> dict:
    """The name chip: who is looking, through `identity.viewer()`, the same
    `identify()` the gate and `/identity/status` call. Never `request_actor()`,
    which answers only inside a gated request and so drew every person as
    unauthenticated on a GET page (the operator, 2026-09-30)."""
    from modules import identity

    ident = identity.viewer()
    if not ident.is_identified:
        # The installation's local account (modules/local_account.py): where a sign-in is
        # possible the chip links to it; where the installation listens on loopback only, or
        # the setting is on, and it is not possible, the chip says why. Elsewhere, nothing.
        sign_in, local = "", ""
        try:
            from flask import url_for

            from modules import local_account
            st = local_account.state()
            if st["enabled"]:
                sign_in = url_for("settings_v2.installation", tab="access") + "#card-local-account"
            elif st["loopback"] or st["setting"]:
                local = f"Local sign-in is not offered: {st['why']}"
        except Exception:                               # noqa: BLE001 (the chip still draws)
            pass
        return {"identified": False, "name": "Not identified", "initials": "?",
                "why": ident.reason or ident.outcome,
                "note": "you can look; a gated action will refuse",
                "sign_in": sign_in, "local": local}
    # Board E2a: the person's display name (the name they set, else the part of their identity
    # before the "@"; a service by its label), and their initials from it. The verified
    # identity itself is drawn only in a collapsed record (Settings › Installation › Access).
    name = identity.display_name(ident.actor)
    # How they were verified, in the identity's own word (`identity.verification_of`, which
    # fails closed): an identity that does not say is drawn with no claim about it.
    how = {identity.LOCAL_ACCOUNT: "with this installation's local account",
           identity.ACCESS: "through Cloudflare Access"}.get(identity.verification_of(ident), "")
    return {"identified": True, "name": name, "kind": ident.kind,
            "initials": (name or "?")[:2].upper(), "why": "", "note": "", "how": how}


def _page_list() -> str:
    """The network the address names (``?list=``, every way in names it), or ""."""
    from routes.list_param import named_list
    return named_list(request)


def _page_ref():
    """The page's network (C494): the one the address names, else the active one. An unknown
    name raises `listref.UnknownList` (a GET naming one is refused before any view runs)."""
    from modules.nsot import listref

    named = _page_list()
    return listref.resolve(named) if named else listref.active()


def carry_list(endpoint, values):
    """Every device-page URL drawn while serving a page carries that page's network (C494), so
    a link, an hx-get or an hx-post resolves the device where the page found it, never in
    whichever network is active when it is clicked. A URL naming its own list keeps it."""
    from flask import g, has_request_context

    if "list" in values or not has_request_context():
        return
    name = g.get("device_list") or _page_list()
    if name and not _deleted(name):
        values["list"] = name


def _deleted(name: str) -> bool:
    """Whether *name* is a network that was deleted, asked once per request (`carry_list` runs
    on every URL drawn). C1113: a deleted network's page named it on the shell's own requests
    (the Needs attention count, the integrations strip, Update), each then refused, so the
    badge read "?" and the chips were missing; unnamed, they answer as on any page, as the
    page's network rewriter already leaves them (`page_network.install`)."""
    from flask import g

    from modules.network_admin import is_deleted

    known = g.setdefault("_carry_list_deleted", {})
    if name not in known:
        known[name] = is_deleted(name)
    return known[name]


bp.url_defaults(carry_list)


def _device_or_404(name):
    """``((ref, dev), None)`` for *name* in the page's network, or ``(None, refusal)``; the
    refusal names the other networks that hold the device when the address named none."""
    from flask import g

    from modules.nsot import listref

    try:
        ref = _page_ref()
    except listref.UnknownList as exc:
        return None, _strict(render_template("v2/not_found.html", why=str(exc), name=name,
                                             who=_who()), 404)
    try:
        found = device_page.find_device(name, ref=ref)
    except device_page.NoSuchDevice as exc:
        if request.headers.get("HX-Request") and _retired(name):
            # C1418 (Lab 8 step 1, 2026-10-20): a page left open while its device was retired kept
            # asking for its regions and drew "Couldn't load this view" until reloaded. A region
            # of a RETIRED device reloads the page instead, which then draws the retired view.
            resp = _strict("", 200)
            resp.headers["HX-Refresh"] = "true"
            return None, resp
        elsewhere = [] if _page_list() else device_page.networks_holding(name, besides=ref.name)
        return None, _strict(render_template("v2/not_found.html", why=str(exc), name=name,
                                             elsewhere=elsewhere, who=_who()), 404)
    g.device_list = found[0].name
    return found, None


def _overview_ctx(ref, dev, hw=None):
    # C3166: the repository's part (records, the Intent comparison) as the device-overview
    # reader holds it, never read on the request; nothing held is said as not read yet.
    held = device_page.held_overview(ref, dev)
    parts = held["parts"] or device_page.unread_parts(dev, held["why"])
    ctx = {"device": dev, "list_name": ref.name, "answer": device_page.answering(dev, ref.name),
           "records": parts["records"], "checks": device_page.checks(ref, dev, held=parts),
           "hw": hw if hw is not None else device_page.hardware(ref, dev),
           "overview_held": {"at": held["at"], "why": held["why"], "read": bool(held["parts"])}}
    # C's one sentence (Stage 5 step 5), from the same answer, records and checks.
    ctx["said"] = device_page.sentence(dev, ctx["answer"], ctx["records"], ctx["checks"])
    # The health tiles (the UX fork's step 7a, board device-header): the same answer, records
    # and checks, the reachability reader's ring and the adjacencies reader's counts.
    from modules import device_health, neighbours
    ctx["health"] = device_health.tiles(dev, ctx["answer"], ctx["records"], ctx["checks"],
                                        neighbours.held_view(ref, dev), time.time())
    return ctx


def _netbox_ctx(ref, dev):
    from modules import device_netbox
    from modules.readers import netbox_lag
    from modules.netbox_ops import SETTABLE, management_choice
    # C1344: what NetBox lacks of its committed golden, from the reader's stored value; C3166:
    # the record itself is that reader's stored read too, never NetBox on the request.
    # C4422: the statuses Set status writes (every one but Retire's Decommissioning, C4444).
    return {"device": dev, "list_name": ref.name, "nb": device_netbox.held_view(ref, dev),
            "statuses": SETTABLE,
            "management": management_choice(ref.name, dev),
            "lag": netbox_lag.stored_for(ref.name, dev.get("hostname", ""))}


def _logs_ctx(ref, dev):
    from modules import device_logs
    return {"device": dev, "list_name": ref.name, "g": device_logs.held_tab(ref.name, dev)}


def _ask_ctx(ref, dev):
    """Ask the device (C547, board A): the card in the state the address names."""
    from modules import reads_page
    return {"ask": reads_page.ask(ref.name, dev["hostname"],
                                  command=request.args.get("command", ""),
                                  job=request.args.get("job", ""),
                                  run_id=request.args.get("run", ""),
                                  compare=request.args.get("compare", ""))}


def _neighbours_ctx(ref, dev):
    from modules import neighbours
    # C3166: what the adjacencies reader holds, never Prometheus on the request.
    return {"device": dev, "list_name": ref.name, "n": neighbours.held_view(ref, dev)}


def _intent_ctx(ref, dev):
    from routes.intent_v2 import may_commit

    ctx = {"device": dev, "list_name": ref.name, "iv": device_page.intent_view(ref, dev),
           "may_edit": may_commit().get("may"),
           # `?tab=intent&words=…` fills Change it in words, nothing drafted (the toolbar
           # assistant's hand-off, stage 2): the person presses Draft the change there.
           "iw_words": " ".join(request.args.get("words", "").split())[:300]}
    # `?tab=intent&edit=1` opens H's editor in place (Templates board B's "Acknowledge it on
    # the Intent tab"; Edit again after a commit), without script too.
    if request.args.get("edit"):
        from routes.intent_v2 import editor_ctx
        ctx["ed"] = editor_ctx(ref, dev)
    elif request.args.get("normalise"):
        # Normalise the formatting… without script (C1693): the same card its route draws.
        from routes.intent_v2 import normalise_ctx
        ctx["ed"] = normalise_ctx(ref, dev)
    elif ctx["iv"].get("state") not in ("unreadable", "never_committed"):
        # Board H-S's Secret references card below the document; `?set_secret=<ref>` opens
        # Set value… without script.
        from routes.intent_v2 import secrets_ctx
        ctx["secrets"] = secrets_ctx(ref, dev, opened=request.args.get("set_secret", "").strip())
    # The UX fork's step 8a (board device-config): the document as sections, a list beside the
    # chosen one's table, from the masked text above (`intent_sections`, nothing read again);
    # `?view=yaml` draws the document itself, `?sec=<key>` chooses a section.
    from modules import intent_sections
    ctx["view"] = "yaml" if request.args.get("view") == "yaml" else "form"
    ctx["secs"] = intent_sections.sections(ctx["iv"].get("text", "")) \
        if ctx["iv"].get("state") == "committed" else {"parts": [], "error": ""}
    ctx["sec"] = intent_sections.chosen(ctx["secs"], request.args.get("sec", ""))
    return ctx


def _history_ctx(ref, dev):
    """The tab's timeline, filtered by the address's ``kind`` (the operator's walk, 2026-10-18,
    B: a golden older than the newest 30 rows is reached in one click, the reader filtering
    before its cut); a kind it does not know is ignored and said by name."""
    from modules import history_sources as HS

    kinds, kind_error = HS.kind_filter(request.args.getlist("kind"))
    # 15.14 part B: the page's place, Load more's (`before=<time>~<id>`) or a day jumped to
    # (`on=YYYY-MM-DD`), in the address as the History page's are; one that is not a place is
    # not applied and said with the kind's.
    errors = [kind_error] if kind_error else []
    before, err = HS.parse_cursor(request.args.get("before", "").strip())
    if err:
        errors.append(err)
    # The day is the viewer's, in their kept zone (C3466), as the History page's is.
    from routes.v2 import viewer_zone
    on, err = HS.parse_day(request.args.get("on", "").strip(), viewer_zone())
    if err:
        errors.append(err)
    return {"device": dev, "kinds": kinds, "kind_error": "; ".join(errors),
            "h": device_page.history(ref, dev, kinds=kinds, before=HS.place(before, on)),
            "before": request.args.get("before", "").strip() if before else "",
            "on": request.args.get("on", "").strip() if on else "",
            "quick_kinds": HS.QUICK_KINDS}


def _monitored_by(ref, dev) -> dict:
    """What this device is monitored by (P.9 d3; NSOT_GUI_BRIEF 14.3): the
    same cells Monitoring > Coverage draws, this device's row of the grid the
    coverage-fleet reader holds (C3166: never computed on the request, which
    read its saved config), and whether "Apply monitoring profile" is offered.
    Before the reader has read it, ``reading`` says why; a failure to read the
    store is said, never drawn as an empty section."""
    from modules import monitoring_coverage
    host = dev.get("hostname")
    try:
        c = monitoring_coverage.held(ref.name, host=host)
        row = next((d for d in c["devices"] if d["host"] == host), None)
        if c["held"]["reading"] or row is None:
            return {"reading": c["held"]["error"] if c["held"]["reading"] else
                    f"the coverage reader has not read {host} yet"}
        return {"list": ref.name, "columns": c["columns"], "row": row, "profile": c["profile"],
                # whose profile Apply takes, said in its sentence (C1362)
                "inherited_from": c["profile"].get("inherited_from", ""),
                "held": {"at": c["held"]["at"], "error": c["held"]["error"]}}
    except Exception as exc:                      # noqa: BLE001
        log.warning("device_v2: monitored-by for %s could not be computed: %s",
                    dev.get("hostname"), exc)
        return {"error": f"{type(exc).__name__}: {exc}"}


def _monitoring_slot(dev) -> dict:
    """The Monitoring tab as the device page draws it (C3166): a slot asking the tab's own
    route (`monitoring`, which reads Grafana) once the page has drawn, with the dashboard and
    range the address chose, so the page itself waits on no Grafana read."""
    from flask import url_for
    return {"monitoring_slot": url_for(
        "device_v2.monitoring", name=dev.get("hostname", ""),
        dashboard=request.args.get("dashboard") or None, range=request.args.get("range") or None)}


def _monitoring_ctx(ref, dev):
    # C3166: the tab asks Grafana nothing as it draws; its checks (the device variable's
    # listing and the panels that do not apply) are the device-folds reader's.
    hw = device_page.hardware(ref, dev)
    streams = device_page.streams_telemetry(ref, dev)
    return {"device": dev, "mb": _monitored_by(ref, dev), "streams": streams,
            "m": device_page.monitoring(
        dev, ref.name, chosen_uid=request.args.get("dashboard", ""), range_text=request.args.get("range", "1h"),
        streams=streams, model=(hw.get("model") or "", hw.get("model_from") or ""),
        held=device_page.held_checks(ref, dev))}


def _retired(name):
    """``(list ref, record)`` for a device retired from the active list (a read may derive its
    list), from its retire commit (`retire.retired_record`), or None. An unreadable history
    is logged and is not a record."""
    from modules.nsot import retire

    try:
        ref = _page_ref()
        rec = retire.retired_record(ref.repo_dir, name)
    except Exception as exc:                          # noqa: BLE001
        log.warning("device_v2: the retire record could not be read for %s: %s", name, exc)
        return None
    return (ref, rec) if rec else None


def pending_wait(address_source: str) -> str:
    """What a pending device waits for, ONE home (the stepper's waiting step and the page's
    words): a device a person boots, unless the one-decision console run onboarded it, which
    sets it up itself (C1642)."""
    from modules.nsot.ztp import ZTP_CONSOLE

    if address_source == ZTP_CONSOLE:
        return ("its console run types its first-boot lines on its console, copies its "
                "bootstrap config and waits for it to answer")
    return "boot it with its bootstrap config"


def _pending_drawn(p: dict) -> dict:
    """The pending row as its templates are handed it (C1219): its age is drawn as the
    stepper's time at its step (`_pending_facts`' ``took_s``), never by name, so it is not
    passed."""
    return {k: v for k, v in p.items() if k != "age_seconds"}


def _pending_facts(ref, p) -> dict:
    """What today's pending banner drew beside a pending device, read the same way: a ZTP
    device's stage (Kea's running configuration, its lease table, the responder's rows) and
    its last Verify or Abandon, drawn from its recorded row. A failure to read either is said,
    never drawn as nothing to report."""
    from routes.onboard import _run_history

    out = {"ztp": None, "last_run": None, "runs_error": ""}
    if p.get("address_source") == "ztp":
        out["ztp"] = _pending_stage(ref, p)
    runs = _run_history(ref.repo_dir, {p.get("name", "")})
    out["last_run"] = runs["last"].get(p.get("name", ""))
    if runs["state"] == "unreadable":
        out["runs_error"] = runs["error"] or "unreadable"
    # Where it has got to, on the one stepper (board M's five steps; 2026-10-12).
    from modules import run_stepper
    from modules.nsot import onboard
    out.update(_pending_answer(ref, p, (out["ztp"] or {}).get("stage", "")))
    # What it waits for when ZTP's progress says nothing, by how it is onboarded (C1642: a device
    # the one-decision console run onboarded is set up by that run, never booted by a person).
    out["waits"] = pending_wait(p.get("address_source", ""))
    waits = (out["ztp"] or {}).get("summary") or out["waits"]
    if out["answer"]["state"] == "answering":
        waits = "reachable: ready to Verify"
    out["run"] = run_stepper.at_step(p.get("name", ""), f"{p.get('name', '')} onboarding progress",
                                     onboard.LIFECYCLE, onboard.LIFECYCLE_NOW, note=waits)
    out["run"]["rows"][0]["device"] = False      # not in the inventory yet: its page is this one
    # The wait's time counts from its Create, live (C1193; the stepper's own clock).
    out["run"]["rows"][0]["steps"][onboard.LIFECYCLE_NOW]["since"] = p.get("onboarded_at", "")
    out["run"]["rows"][0]["steps"][onboard.LIFECYCLE_NOW]["took_s"] = p.get("age_seconds")
    # The operator's stop rule (W4), as the onboarding-progress reader judged it (C1467: one
    # judgement, counted from when the device asked, never before it has asked).
    out["stop"] = bool(p.get("address_source") == "ztp" and (out["ztp"] or {}).get("stop"))
    out["way"] = {"ztp": "ZTP", "dhcp": "DHCP"}.get(p.get("address_source"), "static")
    return out


def _pending_stage(ref, p) -> dict:
    """A pending ZTP device's stage as the onboarding-progress reader last read it (Kea's
    running configuration, its lease table, the responder's rows; every 10 s), never asked
    here (C3166: no page waits on Kea): ``{"stage", "summary", "read_at"}``. A read made for an
    earlier Create of the name is not this device's (C1476), and no read is said as not read
    yet, never as a stage."""
    from modules.readers import onboarding_progress as OP

    d, why = OP.stored(ref.name, p.get("name", ""))
    if d and p.get("onboarded_at") and d.get("onboarded_at") != p.get("onboarded_at"):
        d, why = None, "its last read was of an earlier Create of the name"
    if not d or not d.get("stage"):
        return {"stage": "not_read", "read_at": "",
                "summary": (f"{why or 'its read holds no stage'}; the onboarding-progress "
                            f"check reads it every {OP.INTERVAL_SECONDS} s")}
    return {"stage": d["stage"], "summary": d.get("summary", ""),
            "read_at": d.get("read_at", ""), "stop": bool(d.get("stop")),
            "asked_at": d.get("asked_at", "")}


def _pending_answer(ref, p, stage: str = "") -> dict:
    """Whether a pending device answers (C1193), from the onboarding-progress reader's store,
    never asked here: ``{"answer": {"state": answering|silent|unread|none, ...}}``. Asked only
    where there is something to answer: a ZTP device that fetched its config, else the
    device's address."""
    from modules.readers import onboarding_progress as OP

    name = p.get("name", "")
    ztp = p.get("address_source") == "ztp"
    if not OP.address(p) or (ztp and stage != "fetched_not_reached"):
        # Nothing to answer yet: no address, or it has not fetched its config (its stage, read
        # now; an answer the reader kept from before it is not this fetch's).
        return {"answer": {"state": "none"}}
    d, why = OP.stored(ref.name, name)
    if d and p.get("onboarded_at") and d.get("onboarded_at") != p["onboarded_at"]:
        # C1509: a read made for an earlier device of the name (its Create differs) is not
        # this device's, as the Devices list's row (`OP.row_words`) already says.
        d, why = None, ("its last read was made before its Create, for an earlier device of "
                        f"the name; its next read is within {OP.INTERVAL_SECONDS} s")
    if d and d.get("answering") is not None:
        return {"answer": {"state": "answering" if d["answering"] else "silent",
                           "address": d.get("address", ""), "claim": d.get("claim", ""),
                           "at": d.get("probed_at", ""), "every": OP.INTERVAL_SECONDS}}
    return {"answer": {"state": "unread", "why": why or (
        f"its first probe is on the reader's next read (every {OP.INTERVAL_SECONDS} s)")}}


def _promoted(name: str, ref) -> bool:
    """Whether *name* is in *ref*'s inventory now (Verify promoted it), read as the page reads a
    device (`device_page.find_device`); a read that fails is not a promotion."""
    try:
        device_page.find_device(name, ref=ref)
    except Exception:                                 # noqa: BLE001 (not found, or unreadable)
        return False
    return True


@bp.route("/device/<name>/pending/progress", methods=["GET"])
def pending_progress(name):
    """A pending device's facts and onboarding progress alone (C1193), read again when
    `pending` is announced. A device no longer pending says so, with where it went."""
    try:
        ref = _page_ref()
        pending = device_page.find_pending(name, ref=ref)
    except Exception as exc:                          # noqa: BLE001 (said in place)
        log.warning("device_v2: pending onboardings could not be read for %s: %s", name, exc)
        return _strict(render_template(
            "v2/_pending_gone.html", name=name, list_name="",
            error=f"the pending onboardings could not be read ({type(exc).__name__})"))
    if not pending:
        if _promoted(name, ref):
            # C1443 (Lab 8 step 5; Lab 9's R8): a pending page left open when Verify promoted its
            # device kept its pending header. Promoted, the page reloads into the device's own
            # view, as a retired device's does (C1418); released by Abandon, it says so here.
            resp = _strict("", 200)
            resp.headers["HX-Refresh"] = "true"
            return resp
        return _strict(render_template("v2/_pending_gone.html", name=name, list_name=ref.name,
                                       error=""))
    ref, p = pending
    return _strict(render_template("v2/_pending_progress.html", p=_pending_drawn(p),
                                   list_name=ref.name,
                                   **_pending_facts(ref, p)))


@bp.route("/device/<name>", methods=["GET"])
def device(name):
    """The whole page, opened on the tab the URL names. A device onboarded
    and not yet reached is in no inventory, so its page is its onboarding
    state (the brief's pending page), never a 404."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        try:
            pending = device_page.find_pending(name, ref=_page_ref())
        except Exception as exc:                      # noqa: BLE001
            log.warning("device_v2: pending onboardings could not be read for %s: %s", name, exc)
            pending = None
        if pending:
            ref, p = pending
            from routes.console_ztp_v2 import pending_console

            return _strict(render_template("v2/pending.html", p=_pending_drawn(p),
                                           list_name=ref.name,
                                           who=_who(),
                                           console=pending_console(ref.name, p.get("name", "")),
                                           **_pending_facts(ref, p)))
        # A device that LEFT shows its retired record (C185; board 12), never a bare 404.
        retired = _retired(name)
        if retired:
            ref, rec = retired
            # C1300: how the person was verified, in History's words (a verified sign-in
            # says nothing more), never the trailer's raw word.
            from modules.history_sources import record_how
            return _strict(render_template("v2/retired.html", r=rec, name=name,
                                           verified_how=record_how(rec),
                                           list_name=ref.name, who=_who()))
        return refusal
    ref, dev = found
    tab = request.args.get("tab", "overview")
    tab = tab if tab in BUILT else "overview"
    ctx = {"device": dev, "list_name": ref.name, "built": BUILT, "tab": tab,
           # The bar's five, and the one drawn chosen: the view's own, or the tab holding it.
           "tabs": [(k, lbl) for k, lbl in TABS if k in BAR], "on_tab": UNDER.get(tab, tab),
           "answer": device_page.answering(dev, ref.name), "who": _who(),
           "hw": device_page.hardware(ref, dev),
           # Revert and Retry are offered only while a rollback block stands (board 11): one
           # read of the record.
           "block": _block_state(ref, dev),
           # Re-key is offered only while a refused SSH host key is held (C2239): one read.
           "rekey": _rekey_held(dev),
           # An observe-only device or a host is offered no change (C2606, C2608).
           "changes": _changes_offered(dev),
           # A run holds the device now: every row that would change it is greyed, with the
           # run (the operator, 2026-11-11); read from the hold the server refuses by.
           "held": _held_now(ref, dev),
           # Verify again is offered only while the last reload ended not verified (C2280).
           "verify_again": _verify_again_offered(ref, dev),
           # A fault drill open on the device: the menu ends it in place of declaring one.
           "drill": _drill_open(ref, dev),
           # Drained by a person (modules/drained.py): the header's badge, the menu's row.
           "drained": _drained_now(ref, dev)}
    ctx.update(_overview_ctx(ref, dev, hw=ctx["hw"]) if tab == "overview" else
               _ask_ctx(ref, dev) if tab == "ask" else
               _intent_ctx(ref, dev) if tab == "intent" else
               _history_ctx(ref, dev) if tab == "history" else
               _neighbours_ctx(ref, dev) if tab == "neighbours" else
               _logs_ctx(ref, dev) if tab == "logs" else
               _netbox_ctx(ref, dev) if tab == "netbox" else _monitoring_slot(dev))
    if tab == "intent" and not ctx.get("ed"):
        # The Interfaces card under the document (board interface-actions).
        ctx.update(_interfaces_ctx(ref, dev))
    # An action's card opened without script (the menu row's href): drawn in place of the
    # tab, starting as the row's own request would.
    op = request.args.get("op")
    ctx["op_card"] = ({"state": "starting", "op": "capture", "host": dev.get("hostname", ""),
                       "list": ref.name, "back": tab} if op == "capture" else
                      _persist_card(ref, dev, tab) if op == "persist" else
                      _rotate_starting(ref, dev, tab) if op == "rotate" else
                      # C3166: Deploy's plan renders intent and reads every capture (0.5 to
                      # 1.7 s a device on the host), so the card's own request plans it once
                      # the page has drawn (`deploy`), never the page.
                      {"state": "starting", "op": "deploy", "host": dev.get("hostname", ""),
                       "list": ref.name, "back": tab,
                       "focus": request.args.get("focus", "")} if op == "deploy" else
                      _restore_card(ref, dev, tab, request.args) if op == "restore" else
                      _revert_card(ref, dev, tab, request.args) if op == "revert" else
                      _retry_card(ref, dev, tab, request.args) if op == "retry" else
                      _seed_card(ref, dev, tab) if op == "seed" else
                      # C3166: Retire's plan asks NetBox, Kea and Prometheus, so the card's
                      # own request plans it once the page has drawn (`retire`), never the page.
                      {"state": "starting", "op": "retire", "host": dev.get("hostname", ""),
                       "list": ref.name, "back": tab,
                       "reason": request.args.get("reason", "")} if op == "retire" else
                      _privileged_card(ref, dev, tab, request.args) if op == "privileged" else
                      # C3166: the key is read by the card's own request once the page has
                      # drawn (`rekey`), never by the page.
                      {"state": "starting", "op": "rekey", "host": dev.get("hostname", ""),
                       "list": ref.name, "back": tab} if op == "rekey" else
                      {"state": "starting", "op": "reload", "host": dev.get("hostname", ""),
                       "list": ref.name, "back": tab} if op == "reload" else
                      _reload_verify_card(ref, dev, tab) if op == "reload_verify" else
                      {"state": "starting", "op": "restore_intent", "host": dev.get("hostname", ""),
                       "list": ref.name, "back": tab} if op == "restore_intent" else
                      _keep_ctx(ref, dev, tab) if op == "keep_device" else
                      _drift_check_card(ref, dev, tab) if op == "drift_check" else
                      _declare_drill_card(ref, dev, tab) if op == "declare_drill" else
                      _planned_restart_card(ref, dev, tab) if op == "planned_restart" else
                      _diagnose_card(ref, dev, tab, _diagnose_fields(request.args, hints=True))
                      if op == "diagnose" else
                      # C537 (3), board C: no card asked for, and this device has an operation
                      # running, or one finished this person has not opened: THAT card; or
                      # the one run Open the result named (``result``, C3081).
                      _reopened(ref, dev, tab, result=request.args.get("result", ""))
                      if not op else None)
    return _strict(render_template("v2/device.html", **ctx))


def _reopened(ref, dev, back, card: str = "", after: float = None, result: str = ""):
    """The card of the job *dev*'s page last started (of *card* when named), when it is
    running, or finished and not yet opened by the person looking (or, given *after*, finished
    since then, opened or not): drawn as its own job route draws it, saying it was reopened,
    and marked opened once its result is drawn. None otherwise, or when the job's result is no
    longer known (the tab is drawn as usual).

    *result* names one run (a kept job's id, or a run's record id): the one Open the result
    was pressed on (`routes/v2.seen_run`, which has marked it seen), drawn whether or not
    it is opened, never the device's newest; a name that matches nothing here falls back to
    the newest, as without it."""
    from modules import device_actions, in_flight
    from modules.nsot import capture_job
    from routes.operations import viewer_key

    host = dev.get("hostname", "")
    if result and not card and after is None:
        named = _named_result(ref, dev, back, result)
        if named is not None:
            return named
    job = capture_job.for_device(ref.name, host, card)
    if job is None:
        # No job kept here (it ended long ago, or Mercury restarted): a run whose RECORD says
        # it ended, that the person looking started and has not opened (`heal.run_card`).
        return _reopened_record(ref, dev, back) if not card and after is None else None
    viewer = viewer_key()
    done = job["state"] != "running"
    if done and ((job["finished_at"] or 0) < after if after is not None
                 else in_flight.job_opened(job, viewer)):
        # The device's newest job is one this person has opened: an older run they started
        # and have not opened may still be known by its record.
        return _reopened_record(ref, dev, back) if not card and after is None else None
    c = device_actions.job_card(ref, host, job["card"], job["job"])
    if c.get("state") == "unknown":
        # C3157: the newest job's card cannot be drawn (its result no longer known): an older
        # run this person started and has not opened may still be known by its record.
        return _reopened_record(ref, dev, back) if not card and after is None else None
    c.update(back=back, ip=dev.get("ip", ""),
             reopened=device_actions.reopened_words(job, viewer))
    if done:
        capture_job.mark_opened(job["job"], viewer)
        _run_opened(c, viewer)
    return c


def _named_result(ref, dev, back, result: str):
    """The card of the one run *result* names on *dev* (a kept job's id, else a run's record
    id, `run_card.named_record`, or a heal's incident or decision id, `run_card.named_heal`),
    drawn as `_reopened` draws one, or None when it names none of them here."""
    from modules import device_actions
    from modules.heal import run_card
    from modules.nsot import capture_job
    from routes.operations import viewer_key

    host, viewer = dev.get("hostname", ""), viewer_key()
    job = next((j for j in capture_job.card_jobs() if j["job"] == result
                and j["list"] == ref.name and j["device"] == host), None)
    if job is not None:
        c = device_actions.job_card(ref, host, job["card"], job["job"])
        if c.get("state") == "unknown":
            return None
        c.update(back=back, ip=dev.get("ip", ""),
                 reopened=device_actions.reopened_words(job, viewer))
        if job["state"] != "running":
            capture_job.mark_opened(job["job"], viewer)
            _run_opened(c, viewer)
        return c
    try:
        # A re-subscribe's record (`privileged`), else a heal's (its step log's entry, by its
        # incident's or a decision's id, `run_card.named_heal`): History's Open the card
        # reopens either from what is kept, at any age and after any restart (C3172).
        found = (run_card.named_record(ref.name, host, result)
                 or run_card.named_heal(ref.name, host, result))
    except Exception as exc:                          # noqa: BLE001 (the tab is drawn as usual)
        log.warning("device_v2: %s's run %s could not be read: %s", host, result, exc)
        return None
    if found is None:
        # A Tier 2 run's record, else a diagnosis's (C3177), each its own card's result.
        tier2 = _tier2_result(ref, dev, back, result)
        if tier2 is not None:
            return tier2
        from modules.heal import diagnose_page
        try:
            # Else a deploy's or a restore's receipt, or a reload's record (C3177).
            found = (diagnose_page.record_card(ref.name, host, result, back)
                     or device_actions.kept_card(ref, host, result))
        except Exception as exc:                      # noqa: BLE001 (the tab is drawn as usual)
            log.warning("device_v2: %s's run %s could not be read: %s", host, result, exc)
            return None
        if found is None:
            return None
    c, as_job = found
    c.update(back=back, ip=dev.get("ip", ""),
             reopened=device_actions.reopened_words(as_job, viewer))
    if c.get("state") != "running":
        run_card.mark_opened(c.get("run") or "", viewer)
    return c


def _tier2_result(ref, dev, back, result: str):
    """The result card of the ended Tier 2 run *result* on *dev* (Run a privileged command…),
    drawn from its record by the card's own result state (`privileged_v2.card`), as
    `_reopened` draws one: History's Open the card on a Tier 2 row, at any age and after any
    restart (C3177). None when *result* names no ended Tier 2 run of *dev*'s (a re-subscribe,
    a re-add and an approved plan's run have homes of their own)."""
    from modules import device_actions
    from modules.nsot import privileged
    from routes.operations import viewer_key

    host = dev.get("hostname", "")
    try:
        rec = privileged.get(ref.name, result)
    except (ValueError, OSError) as exc:              # not a run's id, or unreadable
        log.warning("device_v2: %s's Tier 2 run %s could not be read: %s", host, result, exc)
        return None
    if (not isinstance(rec, dict) or rec.get("device") != host
            or rec.get("key") not in privileged.COMMANDS or rec.get("state") == "running"):
        return None
    c = _privileged_card(ref, dev, back, {"result": result, "key": rec["key"],
                                          "arg": privileged.arg_of(rec)})
    c.update(ip=dev.get("ip", ""),
             reopened=device_actions.reopened_words(privileged.as_job(rec), viewer_key()))
    return c


def _run_opened(c: dict, viewer: str) -> None:
    """A card drawn for a run that keeps a record (a re-subscribe's ``run``): the person
    looking has opened that record's outcome too, so Finished does not list it again from
    the record once its job is forgotten."""
    from modules.heal import run_card

    if isinstance(c.get("run"), str) and c["run"] and c.get("state") == "result":
        run_card.mark_opened(c["run"], viewer)


def _reopened_record(ref, dev, back):
    """The card of a run known only by its record (`run_card.unopened_record`): one the
    person looking started, that ended inside the day, and that they have not opened; drawn
    as its job's card would be, saying it was reopened, and marked opened. None otherwise."""
    from modules import device_actions
    from modules.heal import run_card
    from routes.operations import viewer_key

    host, viewer = dev.get("hostname", ""), viewer_key()
    if not viewer:
        return None
    try:
        found = run_card.reopened_record(ref.name, host, viewer)
    except Exception as exc:                          # noqa: BLE001 (the tab is drawn as usual)
        log.warning("device_v2: %s's finished runs could not be read: %s", host, exc)
        return None
    if found is None:
        return None
    c, as_job = found
    c.update(back=back, ip=dev.get("ip", ""),
             reopened=device_actions.reopened_words(as_job, viewer))
    run_card.mark_opened(c["run"], viewer)
    return c


def _opened(c: dict) -> dict:
    """A job route drew *c*: once it is a result (or a failure), the person looking has
    opened it, and the In progress chip stops listing it for them (C537)."""
    from modules.nsot import capture_job
    from routes.operations import viewer_key

    if c.get("job") and c.get("state") not in ("unknown", "rotating", "deploying",
                                                "restoring", "reloading", "reading"):
        capture_job.mark_opened(c["job"], viewer_key())
        _run_opened(c, viewer_key())
    return c


@bp.route("/device/<name>/heal/job/<job>", methods=["GET"])
def heal_run_job_card(name, job):
    """A self-healing run's card for its job (`heal.run_card.heal_card`): running, its outcome
    with the steps taken, or why there is none. Re-read when the job ends (`in_progress`) and
    on each step (`device_progress`). A READ."""
    from modules.heal import run_card

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = run_card.heal_card(ref.name, dev.get("hostname", ""), job)
    c.update(back=_back(request.args))
    return _strict(render_template("v2/_heal_run.html", c=_opened(c)))


@bp.route("/device/<name>/held", methods=["GET"])
def held_banner(name):
    """The held-device banner alone (`_held_banner.html`), read now: the page re-reads it when
    a job starts or ends, when a hold is released and when the inventory changes, so it
    appears while a run holds the device and goes when the run ends, without a reload. A READ
    of the hold the server refuses by (`in_flight.held_action`), and of the device's
    management state from its inventory row (`_changes_offered`, no NetBox call; C3127)."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    held = _held_now(ref, dev)
    # Only what the banner draws: the device's name, the hold without the menu's reason, and
    # an observe-only device's or a host's state (C3127).
    changes = _changes_offered(dev)
    return _strict(render_template(
        "v2/_held_banner.html", device={"hostname": dev.get("hostname", "")},
        list_name=ref.name, changes={"state": changes["state"], "host": changes["host"]},
        held={k: v for k, v in held.items() if k != "short"} if held else None))


@bp.route("/device/<name>/actions", methods=["GET"])
def actions_menu(name):
    """The Actions menu alone (C507), read now: the page re-reads it on every key that changes
    what it offers (a rollback recorded or lifted, intent, goldens, a deploy, a hold, the
    inventory, the device's state, a fault drill declared or ended), so Revert and Retry
    appear or grey, and Declare a fault drill… becomes End the fault drill, without a
    reload."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_actions_menu.html", device=dev, list_name=ref.name,
                                   tab=_back(request.args), block=_block_state(ref, dev),
                                   rekey=_rekey_held(dev), changes=_changes_offered(dev),
                                   held=_menu_held(ref, dev),
                                   verify_again=_verify_again_offered(ref, dev),
                                   drill=_drill_open(ref, dev)))


# ---------------------------------------------------------------------------
# Drained, MEASURED (C551, the operator 2026-10-06): no host traffic on any interface but the
# management path (`modules/drained.py`). Nobody sets it; the header badge reads it.
# ---------------------------------------------------------------------------

def _drained_now(ref, dev) -> dict:
    """The device's drained verdict as the drained reader holds it, with its words and a hover
    naming when it was measured (and a newer measurement that failed), else None. Read from
    the reader's store, never measured on the request (C3166)."""
    from modules import drained as D
    now = D.state_of(ref.name, dev.get("hostname", ""))
    return dict(now, words=D.words(now), hover=D.held_words(now)) if now else None


@bp.route("/device/<name>/drained", methods=["GET"])
def drained(name):
    """The header's Drained badge alone, re-read as the measurement moves. A READ."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_drained_badge.html", device=dev,
                                   drained=_drained_now(ref, dev)))


@bp.route("/device/<name>/overview", methods=["GET"])
def overview(name):
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_overview.html", **_overview_ctx(ref, dev)))


@bp.route("/device/<name>/drift", methods=["GET"])
def drift(name):
    """What the Overview's Drift row opens onto (C342): the lines the drift run kept, masked,
    the device's own log about its change, and the three choices. A READ, asked when the row
    is opened; a part it cannot read says so in place."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    try:
        d = device_page.drift_detail(ref, dev)
    except Exception as exc:                          # noqa: BLE001
        from modules.redact import redact_text
        log.warning("device_v2: drift detail for %s could not be read: %s", name, exc)
        d = {"host": dev.get("hostname", ""), "list": ref.name,
             "error": redact_text(f"{type(exc).__name__}: {exc}")}
    return _strict(render_template("v2/_drift_detail.html", d=d))


@bp.route("/device/<name>/monitoring", methods=["GET"])
def monitoring(name):
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_monitoring.html", **_monitoring_ctx(ref, dev)))


#: How far back the collector's own log is read for a person (C3836): its newest lines in the
#: last hour, enough to see a restart or a refused session without paging through a day.
COLLECTOR_LOG_S = 3600


@bp.route("/device/<name>/collector", methods=["GET"])
def collector(name):
    """The collector's side of the device's streams (C3720; the operator, 2026-11-16): for each
    subscription its committed intent declares, the collector's sessions from the device's
    addresses on the receiver's port, each with bytes received, sent and acked, the last
    receive, send and ACK, its path MTU and its timer, read now on Mercury's own host
    (`diagnose_stream.device_collector`, the reader the AI's ``collector_sessions`` reads
    through), and each subscription's stream in Prometheus now (`diagnose_stream.series_of`,
    the AI's ``stream_series``). Drawn in the Monitoring tab when a person opens it, never on
    the tab's load: a local read of this host's tables and one instant Prometheus query a
    subscription; no device asked."""
    from modules.heal import diagnose_stream as DS
    from modules.neighbours import committed_intents_of

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    host = dev.get("hostname") or name
    intents, error = committed_intents_of(ref.name)
    rows, why = [], ""
    if error and host not in (intents or {}):
        # Another device's document that does not parse is that file's error, never this
        # device's (as `stream_checks._intent` reads it): only a read that lacks this one is.
        why = f"{ref.name}'s committed intent could not be read ({error})"
    else:
        try:
            rows = DS.device_collector(intents.get(host) or {})
        except Exception as exc:                      # noqa: BLE001 (said in place)
            log.warning("device_v2: %s's collector sessions could not be read: %s", host, exc)
            why = f"the collector's sessions could not be read ({type(exc).__name__})"
        if not rows and not why:
            why = f"{host}'s committed intent declares no telemetry subscription"
    # Each subscription's stream in Prometheus now, by the lost-stream alert's own query: the
    # read the AI's stream_series goes through (`diagnose_stream.series_of`, C3720), one
    # instant query a subscription, asked only when a person opens the sessions.
    for r in rows:
        got = DS.series_of(host, r.get("subscription"))
        r["series"] = {k: got.get(k) for k in ("state", "why")}
    # The collector's own log for the receivers the device's subscriptions name, its newest
    # lines in the last hour, masked: the read the AI's pack makes after a run
    # (`diagnose_stream.collector_logs`, C3836).
    logs = None
    if rows:
        units = {}
        for s in (intents.get(host) or {}).get("telemetry") or []:
            if isinstance(s, dict) and s.get("subscription") is not None:
                rec = DS.receiver_of(s.get("settings") or [])
                if not rec.get("why"):
                    units.setdefault((rec["address"], int(rec["port"])), str(s["subscription"]))
        logs = DS.collector_logs(units, time.time() - COLLECTOR_LOG_S, journal=lambda unit, since:
                                 DS.collector_journal(unit, since, since_words="in the last hour"))
    # The fragment draws inside the device's own page, which names the device: only the
    # sessions and their words are carried (never the inventory row, which it would not draw).
    return _strict(render_template("v2/_collector_sessions.html", rows=rows, why=why, logs=logs,
                                   read_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))


@bp.route("/device/<name>/status", methods=["GET"])
def status(name):
    """The answering badge, or the device's planned state (board PS), re-fetched when the
    reachability reader, a hold, an operation's step or a planned window announces."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_status.html", device=dev,
                                   answer=device_page.answering(dev, ref.name)))


@bp.route("/device/<name>/panel/<uid>/<int:panel_id>", methods=["GET"])
def panel(name, uid, panel_id):
    """One device panel's data, for the browser to draw. Only a panel of that
    dashboard that selects the device, with the dashboard's own query."""
    try:
        ref, dev = device_page.find_device(name)
    except device_page.NoSuchDevice as exc:
        return jsonify({"ok": False, "error": str(exc)}), 404
    payload, code = device_page.panel_data(dev, ref.name, uid, panel_id,
                                           request.args.get("range", "1h"),
                                           streams=device_page.streams_telemetry(ref, dev))
    # The script draws a reading's words as text, with no clock of its own: each instant in
    # them is said here in the viewer's zone, the zone named (C3290, C3416's way).
    if (payload.get("implausible") or {}).get("words"):
        from routes.v2 import times_text
        payload["implausible"] = dict(payload["implausible"],
                                      words=times_text(payload["implausible"]["words"]))
    return jsonify(payload), code


@bp.route("/who", methods=["GET"])
def who():
    """The name chip on its own: a fragment resolving the viewer the same way
    the page does, so a v2 fragment is shown to see the verified identity."""
    return _strict(render_template("v2/_who.html", who=_who()))


@bp.route("/strip", methods=["GET"])
def strip():
    """The top bar's integration health, from the integration-health reader. Judged against
    the reader's promise: a value older than it is drawn STALE, never green (today's status bar
    did, until it left at 7.8; a small green item that stopped updating is the most confidently
    wrong thing a page can show). The unconfigured are named on hover, never only left out."""
    from modules import reader_job

    value, at, why = device_page._cached("integrations")
    # SDN controller connections count in the total beside the integrations (PHASE8_PLAN
    # 17.1 S2), named on hover as each integration is.
    rows = ((value or {}).get("integrations") or []) + ((value or {}).get("controllers") or [])
    configured = [r for r in rows if r.get("state") != "not_configured"]
    unset = [r for r in rows if r.get("state") == "not_configured"]
    down = [r for r in configured if r.get("state") not in ("up", "refused")]
    refused = [r for r in configured if r.get("state") == "refused"]
    promise = ((reader_job.read_cached("integrations").get("doc") or {})
               .get("stale_after_seconds"))
    read_at = reader_job._parse_iso(at) if at else None
    now = time.time()
    stale = bool(value is not None and promise and
                 (read_at is None or now - read_at > promise))
    # C812: a page left open reads the item again once, just past the promise's deadline, so a
    # reader that stops announcing turns its word stale where it stands (one read at a known
    # instant, as the Auto chip's expiry is, never a poll).
    reread_s = (int(promise - (now - read_at)) + 1
                if value is not None and promise and read_at is not None and not stale else 0)
    return _strict(render_template("v2/_strip.html", rows=configured, down=down, refused=refused,
                                   unset=unset, value_at=at, why=why, stale=stale,
                                   promise=promise, read=value is not None,
                                   reread_s=reread_s))


@bp.route("/update-available", methods=["GET"])
def update_available():
    """The top bar's quiet "Update available" (the operator, 2026-10-02): drawn
    only while attention.update_available() says so, from the app-pushed
    reader's stored comparison for THIS running commit; empty otherwise,
    including when the release is a Needs attention row instead."""
    avail = None
    try:
        from modules import attention, reader_job
        from routes import health

        got = reader_job.read_cached("app-pushed")
        v = ((((got.get("doc") or {}).get("last_good") or {}).get("value")) or {}) \
            if got.get("state") == "ok" else {}
        if v and str(v.get("running") or "") == str(health._COMMIT or ""):
            avail = attention.update_available(v)
        if avail:
            # C2337: held, naming why, while the in-app update lacks the safe-deploy script's
            # gates or an SDN loop runs (the Update page's own gates, `update_op.plan`).
            from modules import update_op as U
            if U.kit_refusal():
                # A laptop kit is moved only by `kit repin`: held with that alone, never offered
                # (the updater and the safe-deploy script are the host's, not the kit's).
                return _strict(render_template("v2/_update_available.html",
                                               avail=dict(avail, held=U.KIT_WORDS)))
            runs = U.updater_gates(U.install_state())
            held = [U.SAFE_DEPLOY_WORDS[g] for g in U.SAFE_DEPLOY_GATES if g not in runs]
            loops = U.sdn_loops_running()
            avail = dict(avail, held="; ".join(
                (["the in-app update does not yet run " + ", ".join(held)
                  + " (install this release's updater, a host step)"] if held else [])
                + ([f"an SDN loop runs on {', '.join(loops)}"] if loops else [])))
    except Exception as exc:                            # noqa: BLE001
        # News, never a problem: a failed read draws nothing here, and the
        # Needs attention source says the comparison could not be read.
        log.warning("v2 update indicator failed: %s", exc)
    return _strict(render_template("v2/_update_available.html", avail=avail))


@bp.app_context_processor
def _attention_trigger():
    """What re-reads Needs attention's list, on every v2 page: the background store's own
    announcement (`attention`, made when a recompute moved what the list draws, C3166; every
    source's key reaches the store, `attention.SOURCE_KEYS`, never the page), an
    acknowledgement on this page (its response's `acknowledgements`: the store has already
    re-assembled without the row, `attention_store.mark`, so the person's own press is drawn
    at once), a hold's start and end (`HELD_KEYS`: a row's action greys while a run holds its
    device, read for each request), and a display name's change (board E2a: rows name people
    by display name, for each request). The sidebar's count is pushed
    (`attention_store.PUSH_EVENT`) and reads itself again only on this page's own
    acknowledgement (`COUNT_TRIGGER`)."""
    from modules.in_flight import HELD_KEYS
    keys = ("attention", "acknowledgements") + tuple(HELD_KEYS) + ("people",)
    return {"attention_trigger": ", ".join(f"nmas:{k} from:body" for k in keys),
            "count_trigger": COUNT_TRIGGER}


#: The sidebar count's one listener after its load (C3166): this page's own acknowledgement,
#: whose response names `acknowledgements` (the press re-assembles the held value first). No
#: source's key and no announcement from another page re-reads it: those are pushed.
COUNT_TRIGGER = "nmas:acknowledgements from:body"


@bp.app_context_processor
def _brand():
    """The product's name for every page (`modules.brand`, the one place it is kept)."""
    from modules import brand
    return brand.context()


@bp.route("/attention-count", methods=["GET"])
def attention_count():
    """The sidebar's Needs attention count, asked once as a page loads: the badge the
    background holds (`attention_store.badge`, the same rows the page draws, with their worst
    level), never computed for this request (C3166); "…" before its network's first value.
    After it, the count is pushed over the page's live connection whenever it moves
    (`attention_store.PUSH_EVENT`, drawn in place by nmas_v2.js), never asked again."""
    try:
        from modules import attention_store
        b = attention_store.badge()
        return _strict(render_template("v2/_count.html", badge=b, ok=True,
                                       reading=b is None))
    except Exception as exc:                            # noqa: BLE001
        log.warning("v2 attention count failed: %s", exc)
        return _strict(render_template("v2/_count.html", badge=None, ok=False))


@bp.route("/device/<name>/monitored-by", methods=["GET"])
def monitored_by(name):
    """The Monitoring tab's "Monitored by" section alone, redrawn when the
    goldens or job health move."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_monitored_by.html", device=dev, mb=_monitored_by(ref, dev)))


@bp.route("/device/<name>/history", methods=["GET"])
def history(name):
    """The History tab: one timeline of the device's golden and intent commits
    and its deploy and restore receipts."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_history.html", **_history_ctx(ref, dev)))


@bp.route("/device/<name>/history/more", methods=["GET"])
def history_more(name):
    """The History tab's Load more (15.14 part B): the device's next rows older than the
    address's place (`before`), appended in place under the rows shown, with the next Load
    more; its button pushes the device page's own address with the same place. A read."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_history.html", page_only=True, **_history_ctx(ref, dev)))


@bp.route("/device/<name>/intent", methods=["GET"])
def intent(name):
    """The Intent tab, read-only: the committed document, its last commit, and
    what the monitoring profile adds or the device excludes."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_intent.html", **_intent_ctx(ref, dev)))


# ---------------------------------------------------------------------------
# The Intent tab's Interfaces card (the operator's cost diet, 2026-11-29, C4388;
# docs/design/ai-cost-diet.md 2 items 1 and 2; board interface-actions): Edit description…,
# Shut / No shut and Access VLAN…, each building THE plan a model's change builds
# (`modules/interface_actions.py`), drawn by the plan's own card. Three reads: the card, an
# action's small form, and the plan's card; Approve is the plan card's own
# (`plans_v2.approve`).
# ---------------------------------------------------------------------------

def _interfaces_ctx(ref, dev) -> dict:
    from modules import interface_actions as IA

    return {"ifa": IA.rows(ref, dev.get("hostname", ""))}


@bp.route("/device/<name>/interfaces", methods=["GET"])
def interfaces(name):
    """The Interfaces card alone, from committed intent, re-read when intent changes. A READ."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_interfaces.html", device={"hostname": dev.get(
        "hostname", "")}, **_interfaces_ctx(ref, dev)))


def _interface_args() -> tuple:
    """The request's interface, action and value as sent, never cut: one longer than any action
    takes is refused in place, naming its length and the limit (`interface_actions.too_long`)."""
    return (str(request.args.get("interface") or ""), str(request.args.get("do") or ""),
            str(request.args.get("value") or ""))


def _form_row(rows: dict, interface: str):
    """*interface*'s row of `interface_actions.rows` as its form draws it (its name, its key,
    and the value the field opens with), or None."""
    row = next((r for r in rows["rows"] if r["name"] == interface), None)
    return {k: row[k] for k in ("name", "key", "description", "vlan")} if row else None


def _interface_card(interface: str) -> str:
    """The plan card's id for an interface action: the request's ``card`` when it is one of a
    card's shape (the assistant's answer names its own), else the row's."""
    from modules import interface_actions as IA
    from routes import plans_v2

    asked = plans_v2.card_id(request.args.get("card"))
    return asked if asked != plans_v2.CARD else f"plan-card-ifa-{IA.key_of(interface)[:60]}"


def _form(ref, host: str, interface: str, action: str, value: str, error: str, row=None,
          plan_html: str = ""):
    """The action's form (`_interface_form.html`) with its refusal said in place, or the plan's
    own card in its place (*plan_html*, the plan card's drawing): held from a live redraw either
    way (`data-holds-live`), so intent's announcement never wipes a form or a preview under
    review, its typed reason included."""
    from markupsafe import Markup

    from modules import interface_actions as IA

    return _strict(render_template("v2/_interface_form.html", c={
        "device": host, "list": ref.name, "action": action, "row": row, "value": value,
        "words": IA.ACTIONS.get(action, ("", False))[0], "sets": IA.SETS.get(action, ""),
        "error": error, "plan_html": Markup(plan_html),
        "card": _interface_card(interface) if request.args.get("card") else ""}))


@bp.route("/device/<name>/interfaces/form", methods=["GET"])
def interface_form(name):
    """An action's small form in place under its row (Edit description…, Access VLAN…), its
    field filled with what intent holds, or with *value* (the assistant's pre-filled form). A
    READ: its submit asks the plan's card (`interface_plan`)."""
    from modules import interface_actions as IA

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    interface, action, value = _interface_args()
    host = dev.get("hostname", "")
    rows = IA.rows(ref, host)
    row = _form_row(rows, interface)
    error = IA.too_long(interface, action, value)
    if error:
        pass
    elif row is None:
        error = rows.get("why") or (f"{interface or '(none given)'} is not an interface "
                                    f"{host}'s committed intent holds")
    elif action not in ("description", "access_vlan"):
        error = f"{action or '(none given)'} is not an action that takes a value first"
    return _form(ref, host, interface, action, value, error, row)


@bp.route("/device/<name>/interfaces/plan", methods=["GET"])
def interface_plan(name):
    """THE plan a model's change builds for an interface action (`interface_actions.
    plan_params`: intent's own patch op applied to committed intent, then its deploy), drawn by
    the plan's own card with its preview, hash, reason and Approve, in the form's place; or the
    refusal in place, naming what was compared. A READ: a preview writes nothing and makes no AI
    call."""
    import json

    from modules import interface_actions as IA
    from routes import plans_v2

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    interface, action, value = _interface_args()
    host = dev.get("hostname", "")
    params, why = IA.plan_params(ref, host, action, interface, value)
    if params is None:
        # Said in place, the form drawn again with what was asked, so the value can be put right.
        return _form(ref, host, interface, action, value, why,
                     _form_row(IA.rows(ref, host), interface))
    # The plan's own card (`plans_v2.card`), drawn in the form's place and held as it is.
    card = render_template("v2/_plan_card.html", c=plans_v2.card(ref.name, {
        "plan": IA.PLAN, "card": _interface_card(interface),
        "params": json.dumps(params, sort_keys=True, separators=(",", ":"))}))
    return _form(ref, host, interface, action, value, "", plan_html=card)


@bp.route("/device/<name>/prerequisite/<key>", methods=["GET"])
def prerequisite_offer(name, key):
    """C4470 (board prerequisite-offer): Configure it… under a refusal naming a prerequisite
    configuration draws THE plan configuring it (`prerequisites.offer`: the intent change, then
    its deploy) by the plan's own card with its preview, hash, reason and Approve, in the
    offer's place; or the offer refused in place, naming what was compared. ``close`` is
    Cancel: the offer's place empty, nothing written. A READ: one allowlisted read of the
    device at most, and the preview writes nothing."""
    from modules.nsot import prerequisites as PR

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    host = dev.get("hostname", "")
    o = {"key": key, "device": host, "network": ref.name, "slot": PR.slug(key, host)}
    if request.args.get("close"):
        return _strict(render_template("v2/_prerequisite_offer.html", o=dict(o, state="closed")))
    return prerequisite_drawn(o, ref.name, PR.offer(ref.name, host, key))


def prerequisite_drawn(o: dict, network: str, got: dict):
    """THE fragment for an offer's answer (`_prerequisite_offer.html`): the plan's own card
    (`routes/plans_v2.card`) in the offer's place, or the refusal in place. One drawing for a
    device's offer (C4470) and Monitoring › Profile's offer across devices (C4471)."""
    import json

    from markupsafe import Markup

    from modules.nsot import prerequisites as PR
    from routes import plans_v2

    if not got["ok"]:
        return _strict(render_template("v2/_prerequisite_offer.html",
                                       o=dict(o, state="refused", error=got["refused"])))
    c = plans_v2.card(network, {
        "plan": got["plan"], "card": f"plan-card-prereq-{o['slot']}",
        "params": json.dumps(got["params"], sort_keys=True, separators=(",", ":"))})
    # C4472: each deploy step's other blocks, from the card's own preview (never a second).
    also = []
    for step, drawn in zip(got["params"]["steps"], (c.get("preview") or {}).get("steps") or []):
        if step.get("operation") == "intent-deploy":
            more = PR.others(((drawn.get("drawn") or {}).get("program")) or "", o["key"])
            if more:
                also.append(f"{step['params']['device']}: {', '.join(more)}")
    return _strict(render_template("v2/_prerequisite_offer.html", o=dict(
        o, state="card", words=got["words"], deploy_only=got["deploy_only"],
        refused=got.get("refused") or [], left=got.get("left") or [], per_plan=PR.per_plan(),
        also="; ".join(also), card=Markup(render_template("v2/_plan_card.html", c=c)))))


@bp.route("/device/<name>/intent/changes", methods=["GET"])
def intent_changes(name):
    """The Configuration tab's changes tray previewed (the UX fork's step 8c, board
    device-config E): its changes (``changes``, the tray's JSON) as THE plan an interface
    action makes (`intent_sections.tray_plan`: one compare-and-set intent change, then its
    deploy), drawn by the plan's own card with its preview, hash, reason and Approve under the
    tray, held from a live redraw; or the refusal in place, naming what was compared. A READ:
    a preview writes nothing and makes no AI call."""
    import json

    from markupsafe import Markup

    from modules import intent_sections
    from modules import interface_actions as IA
    from routes import plans_v2

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    params, why = intent_sections.tray_plan(dev.get("hostname", ""),
                                            str(request.args.get("changes") or ""))
    card = "" if params is None else render_template(
        "v2/_plan_card.html", c=plans_v2.card(ref.name, {
            "plan": IA.PLAN, "card": "plan-card-intent-tray",
            "params": json.dumps(params, sort_keys=True, separators=(",", ":"))}))
    return _strict(render_template("v2/_intent_tray_plan.html",
                                   c={"error": why, "plan_html": Markup(card)}))


@bp.route("/device/<name>/ask", methods=["GET"])
def ask(name):
    """Ask the device's card alone (C547, board A), in the state its query names: a picked
    command, a run's job, a run by id, a comparison. Asks no device: Run is a POST
    (`reads_v2.ask_run`)."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_ask.html", c=_ask_ctx(ref, dev)["ask"]))


@bp.route("/device/<name>/neighbours", methods=["GET"])
def neighbours(name):
    """The Neighbours tab (C38): the adjacencies committed intent implies,
    against what the device reports through Prometheus, as the adjacencies
    reader last stored it (C3166: never Prometheus on the request). Opens no
    session to the device."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_neighbours.html", **_neighbours_ctx(ref, dev)))


@bp.route("/device/<name>/logs", methods=["GET"])
def logs(name):
    """The Logs tab: the device's syslog as the logs-tail reader's buffer holds it, heartbeats
    folded, and the buffer's age (C3166: never Loki on the request). Opens no session to the
    device."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_logs.html", **_logs_ctx(ref, dev)))


@bp.route("/device/<name>/netbox", methods=["GET"])
def netbox(name):
    """The NetBox tab, read-only: NetBox's record of the device and who owns
    it by NMAS's own provenance."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    # The record's own re-fetch (htmx names its target, the card `netbox`) redraws the card
    # alone: the import card's slot beside it keeps the card a preview drew there (C1344). The
    # tab's link (target `tab-body`) draws both.
    return _strict(render_template("v2/_netbox.html",
                                   refetch=request.headers.get("HX-Target") == "netbox",
                                   **_netbox_ctx(ref, dev)))


# ---------------------------------------------------------------------------
# The device's actions on v2 (7.3; the mockup signed off 2026-10-02): each operation's card
# drawn in place of the tab's content. The preview, confirm and apply are the operation's
# own (`routes.golden.start_capture_preview`, `apply_captures`); these draw one card.
# ---------------------------------------------------------------------------

def _back(fields) -> str:
    """The tab a card returns to when it is cancelled or closed: the one it replaced."""
    back = (fields.get("back") or "").strip()
    return back if back in BUILT else "overview"


def _named_device(name, list_name, template="v2/_capture.html"):
    """``(ref, dev, refusal)`` for a WRITE path: the device in the list the card carries
    (a write path carries its list; only a read derives the active one)."""
    from flask import g

    from modules.nsot import listref

    if not list_name or not listref.exists(list_name):
        return None, None, _strict(render_template(
            template, c={"state": "refused_list", "host": name,
                                   "list": list_name}), 400)
    page = _page_list()
    if page and page != list_name:
        # The confirm was drawn for one network and sent from a page of another (C494): which
        # device it means is not knowable, so nothing is done, naming both.
        return None, None, _strict(render_template(
            template, c={"state": "failed", "host": name, "list": list_name,
                         "error": (f"this confirm carries the network {list_name!r} its "
                                   f"preview was made in, and was sent from a page of "
                                   f"{page!r}; open {name} in the network you mean and preview "
                                   "again")}), 409)
    g.device_list = list_name
    try:
        ref, dev = device_page.find_device(name, ref=listref.resolve(list_name))
    except device_page.NoSuchDevice as exc:
        return None, None, _strict(render_template(
            template, c={"state": "failed", "host": name, "list": list_name,
                                   "error": str(exc)}), 404)
    return ref, dev, None


@bp.route("/device/<name>/capture", methods=["GET"])
def capture(name):
    """The capture card, starting: drawn in place of the tab, it starts its own read (a
    POST on load), so the card that waits for the read is the one that asked for it."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_capture.html", c={
        "state": "starting", "op": "capture", "host": dev.get("hostname", ""),
        "list": ref.name, "back": _back(request.args)}))


@bp.route("/device/<name>/capture/start", methods=["POST"])
def capture_start(name):
    """Start reading the device for its capture preview, as a job, and answer at once with
    the card that waits for it. A READ of the device: nothing is recorded."""
    from modules.nsot.restore import _devices_of
    from routes.golden import start_capture_preview

    ref, dev, refusal = _named_device(name, request.form.get("list", ""))
    if refusal is not None:
        return refusal
    job = start_capture_preview(ref.name, _devices_of(ref.name), [dev], fleet=False)
    from modules import device_actions
    from modules.nsot import capture_job
    # The same card the job's own route draws (`device_actions.capture_card`), the one stepper
    # with it, so the first paint and every redraw are one model.
    card = device_actions.capture_card(ref, dev.get("hostname", ""), job, capture_job.get(job)
                                       or {"state": "running", "elapsed_s": 0})
    return _strict(render_template("v2/_capture.html", c=dict(card, back=_back(request.form))))


@bp.route("/device/<name>/capture/job/<job>", methods=["GET"])
def capture_job_card(name, job):
    """The capture card for its preview job (reading, the preview, or why there is none) or
    its record job (recording, the result, or why there is none; C3082). Re-read when the job
    announces `capture_preview`."""
    from modules import device_actions, identity
    from modules.nsot import capture_job

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    from modules.preview_confirm import confirm_part
    got = capture_job.get(job)
    c = device_actions.capture_card(ref, dev.get("hostname", ""), job, got,
                                    viewer=dict(confirm_part(request, "approve"),
                                                actor=identity.identify(request).actor or ""))
    if c.get("state") == "result":
        # A record's result drawn for the person looking (C3082): it leaves their "Finished,
        # not opened yet" (`capture_job.mark_opened`, the one home).
        from routes.operations import viewer_key
        capture_job.mark_opened(job, viewer_key())
    c.update(back=_back(request.args), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_capture.html", c=c))


@bp.route("/device/<name>/capture/confirm", methods=["POST"])
def capture_confirm(name):
    """Record the device's golden, as the verified person, bound to the read the preview
    showed (`hash`): the apply reads it again and refuses one that moved. It waits on the
    device, so it runs as a job (C3082, `device_actions.capture_record_start`): the card that
    waits for it is drawn in place of the preview at once, and its result when it ends, from
    the job's route (`capture_job_card`), the page's In progress reopening it there."""
    from modules import device_actions, identity
    from modules.nsot import capture_job
    from routes.golden import acknowledged_reasons

    ref, dev, refusal = _named_device(name, request.form.get("list", ""))
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    confirmed = (request.form.get("hash") or "").strip()
    if not confirmed:
        return _strict(render_template("v2/_capture.html", c={
            "state": "refused_hash", "host": host, "list": ref.name}), 400)
    # The person's reason for a shrink committed intent does not explain, taken on the card
    # (C486), checked as today's capture checks it; the save refuses a shrink without one.
    reason = (request.form.get("reason") or "").strip()
    acknowledged, problem = acknowledged_reasons({host: reason} if reason else {})
    if problem:
        return _strict(render_template("v2/_capture.html", c={
            "state": "refused_reason", "host": host, "list": ref.name, "error": problem,
            "back": _back(request.form)}), 400)
    # Who is drawn as having recorded it: the identity the gate verified (the commit's
    # `Actor:` is written by the apply itself).
    ident = identity.identify(request)
    job = device_actions.capture_record_start(ref, host, confirmed, acknowledged, reason,
                                              shown=ident.actor or "",
                                              actor_kind=ident.kind or "")
    c = device_actions.capture_card(ref, host, job, capture_job.get(job) or {
        "state": "running", "elapsed_s": 0, "kind": device_actions.RECORD_KIND})
    c.update(back=_back(request.form), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_capture.html", c=c))


@bp.route("/device/<name>/persist", methods=["GET"])
def persist(name):
    """The persist card: what saving the running config to startup would do and would not,
    its operands and checks, and the confirm bound to the plan's hash. A READ: the preview
    contacts no device (`persist_op.plan`), so it is drawn at once."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_persist.html",
                                   c=_persist_card(ref, dev, _back(request.args))))


@bp.route("/device/<name>/persist/read", methods=["POST"])
def persist_read(name):
    """Persist's preview read (C886): what the device runs against what it boots, read as a
    job by Reload's own reads and compared by Reload's gate's comparison; the card's part
    waits for its announcement. Reads only, sends nothing that changes the device."""
    from modules import identity
    from modules.nsot import persist_op

    ref, dev, refusal = _named_device(name, request.form.get("list", ""),
                                      "v2/_persist_effect.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    job = persist_op.read_effect_start(ref.name, host, identity.identify(request).actor or "")
    return _strict(render_template("v2/_persist_effect.html", c={
        "state": "reading", "host": host, "list": ref.name, "job": job}))


@bp.route("/device/<name>/persist/read/<job>", methods=["GET"])
def persist_read_job(name, job):
    """The part for its job (`capture_job.get`): still reading, what startup gains and loses,
    or why it could not be read. Re-read when the job announces `persist_read`."""
    from modules import device_actions
    from modules.nsot import capture_job

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_persist_effect.html", c=device_actions.persist_effect(
        ref, dev.get("hostname", ""), job, capture_job.get(job))))


def _privileged_card(ref, dev, back, args):
    """Tier 2's card (routes/privileged_v2.py), drawn in place of the tab when the page opens
    with ``op=privileged`` (the menu row's href, without script)."""
    from routes.privileged_v2 import card
    return dict(card(ref, dev, args, back), op="privileged")


def _persist_card(ref, dev, back):
    """The persist card for *dev*, drawn by the card's route and by the page itself."""
    from modules import device_actions, identity
    from modules.nsot import persist_op
    from modules.nsot.device_ops import busy_text
    from modules.outbound import mask_payload
    from modules.preview_confirm import confirm_part, persist_preview

    host = dev.get("hostname", "")
    preview = persist_preview(persist_op.plan(ref.name, host), busy=busy_text(ref.name, host),
                              request=request)
    c = device_actions.persist_card(ref, host, mask_payload(preview), viewer=dict(
        confirm_part(request, "confirm"), actor=identity.identify(request).actor or ""))
    c.update(back=back, ip=dev.get("ip", ""))
    return c


@bp.route("/device/<name>/persist/confirm", methods=["POST"])
def persist_confirm(name):
    """Save the device's running config to startup and read it back, as the verified person,
    holding the device, bound to the plan the card showed (`hash`): `persist_op.apply`. The
    result is drawn in place of the preview."""
    from modules import device_actions, identity
    from modules.nsot import persist_op
    from modules.outbound import mask_payload
    from modules.preview_confirm import persist_result

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_persist.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    confirmed = (request.form.get("hash") or "").strip()
    if not confirmed:
        return _strict(render_template("v2/_persist.html", c={
            "state": "refused_hash", "host": host, "list": ref.name,
            "back": _back(request.form)}), 400)
    actor = identity.identify(request).actor or ""
    out = persist_op.apply(ref.name, host, actor=actor, confirmed_hash=confirmed)
    c = device_actions.persist_result_card(ref, host, out, mask_payload(
        persist_result(out, out.get("plan") or {}, actor)))
    # The stages it reached, on the one stepper (2026-10-12).
    c.update(back=_back(request.form), ip=dev.get("ip", ""),
             run=persist_op.result_run(host, out) if out.get("state") != "refused" else None)
    return _strict(render_template("v2/_persist.html", c=c))


@bp.route("/device/<name>/rekey", methods=["GET"])
def rekey(name):
    """The re-key card (C906): the SSH host key Mercury holds for the device beside the one it
    answers with now (read with no credential, the key exchange only), what is known of why it
    changed, and the confirm bound to both. Opened from the Needs attention row a refused key
    raises, and from the device page with ``op=rekey``."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_rekey.html", c=_rekey_card(ref, dev, _back(request.args))))


def _rekey_card(ref, dev, back):
    """The re-key card for *dev*, drawn by the card's route and by the page itself."""
    from modules import device_actions, identity
    from modules.nsot import rekey_op
    from modules.nsot.device_ops import busy_text
    from modules.preview_confirm import confirm_part, rekey_preview

    host = dev.get("hostname", "")
    preview = rekey_preview(rekey_op.plan(ref.name, host), busy=busy_text(ref.name, host),
                            request=request)
    c = device_actions.rekey_card(ref, host, preview, viewer=dict(
        confirm_part(request, "confirm"), actor=identity.identify(request).actor or ""))
    c.update(back=back)
    return c


@bp.route("/device/<name>/rekey/confirm", methods=["POST"])
def rekey_confirm(name):
    """Keep the key the device answers with now, as the verified person, holding the device,
    bound to the two keys the card showed (`hash`): the key is read again and a different one
    refuses with nothing kept. The result is drawn in place of the preview."""
    from modules import device_actions, identity
    from modules.nsot import rekey_op
    from modules.preview_confirm import rekey_result

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_rekey.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    confirmed = (request.form.get("hash") or "").strip()
    if not confirmed:
        return _strict(render_template("v2/_rekey.html", c={
            "state": "refused_hash", "host": host, "list": ref.name,
            "back": _back(request.form)}), 400)
    # C2239: why the new key is the device's own, in the shape of a reason, recorded with it.
    from modules.nsot.authorisation import reason_problem
    reason = " ".join((request.form.get("reason") or "").split())
    problem = reason_problem({"reason": reason, "line": f"re-keying {host}"})
    if problem:
        return _strict(render_template("v2/_rekey.html", c={
            "state": "refused_reason", "host": host, "list": ref.name, "error": problem,
            "back": _back(request.form)}), 400)
    actor = identity.identify(request).actor or ""
    out = rekey_op.apply(ref.name, host, actor=actor, confirmed_hash=confirmed, reason=reason)
    c = device_actions.rekey_result_card(ref, host, out,
                                         rekey_result(out, out.get("plan") or {}, actor))
    c.update(back=_back(request.form))
    return _strict(render_template("v2/_rekey.html", c=c))


def _rotate_starting(ref, dev, back):
    return {"state": "starting", "op": "rotate", "host": dev.get("hostname", ""),
            "list": ref.name, "back": back}


@bp.route("/device/<name>/rotate", methods=["GET"])
def rotate(name):
    """The rotate card, starting: it asks for its own preview (a POST on load), whose plan
    reads the device's account line live, so the card says it is reading meanwhile."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_rotate.html",
                                   c=_rotate_starting(ref, dev, _back(request.args))))


@bp.route("/device/<name>/rotate/preview", methods=["POST"])
def rotate_preview(name):
    """The rotation's plan, drawn as the card: the preflight READS the device's account line
    live (`rotate_op.plan`), the program masked, the fingerprint to confirm. Changes nothing."""
    from modules import device_actions, identity
    from modules.nsot import rotate_op
    from modules.nsot.device_ops import busy_text
    from modules.outbound import mask_payload
    from modules.preview_confirm import confirm_part
    from modules.preview_confirm import rotate_preview as _preview

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_rotate.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    preview = _preview(rotate_op.plan(ref.name, host), busy=busy_text(ref.name, host),
                       request=request, drawn_on="v2")
    c = device_actions.rotate_card(ref, host, mask_payload(preview), viewer=dict(
        confirm_part(request, "confirm"), actor=identity.identify(request).actor or ""))
    c.update(back=_back(request.form), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_rotate.html", c=c))


@bp.route("/device/<name>/rotate/confirm", methods=["POST"])
def rotate_confirm(name):
    """Start the confirmed rotation as a job, as the verified person, bound to the plan's
    fingerprint: THE confirm, `rotate_op.confirm_and_start`. The card
    then waits for the job's announcement."""
    from modules import identity
    from modules.nsot import rotate_op

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_rotate.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    back = _back(request.form)
    confirmed = (request.form.get("fingerprint") or "").strip()
    if not confirmed:
        return _strict(render_template("v2/_rotate.html", c={
            "state": "refused_hash", "host": host, "list": ref.name, "back": back}), 400)
    got = rotate_op.confirm_and_start(ref.name, host, confirmed,
                                      actor=identity.identify(request).actor or "",
                                      ident=identity.verified_identity())
    if "error" in got:
        return _strict(render_template("v2/_rotate.html", c={
            "state": "refused", "host": host, "list": ref.name, "back": back,
            "error": got["error"]}), got["status"])
    from modules import device_actions
    return _strict(render_template("v2/_rotate.html", c={
        "state": "rotating", "host": host, "list": ref.name, "back": back,
        "job": got["job"], "steps": device_actions.job_steps("rotate", ref.name, host)}))


@bp.route("/device/<name>/rotate/job/<job>", methods=["GET"])
def rotate_job_card(name, job):
    """The rotate card for its job: rotating, its result, or why there is none. Re-read when
    the job announces `rotation`."""
    from modules import device_actions
    from modules.nsot import capture_job

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = device_actions.rotate_job_card(ref, dev.get("hostname", ""), job, capture_job.get(job))
    c.update(back=_back(request.args), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_rotate.html", c=_opened(c)))


# ---------------------------------------------------------------------------
# Reveal one golden version (decided 2026-10-05: it stays in the GUI, a person, recorded; built
# 2026-10-10): the version in place under its History row, unmasked, the reveal recorded first.
# ---------------------------------------------------------------------------

@bp.route("/device/<name>/golden/reveal", methods=["POST"])
@no_store
def golden_reveal(name):
    """Reveal *name*'s golden at the commit the row names (``ref``), in place, to a verified
    person who gave a reason (C900, the log line's shape); the reveal and its reason are
    recorded in the reveal record before the text is drawn."""
    import re as _re

    from modules import identity, log_reveal, reveal_audit
    from modules.nsot.repo import golden_at
    from modules.redact import redact_text

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    host, sha = dev.get("hostname", ""), (request.form.get("ref") or "").strip()
    c = {"host": host, "sha": sha}
    if not _re.fullmatch(r"[0-9a-f]{7,40}", sha):
        return _strict(render_template("v2/_golden_reveal.html", c=dict(
            c, refused=f"{sha or 'nothing'} is not a commit")), 400)
    text = golden_at(ref.repo_dir, host, sha)
    if text is None:
        return _strict(render_template("v2/_golden_reveal.html", c=dict(
            c, refused=f"{host} has no saved config at {sha[:10]}")), 404)
    ident, refused = identity.require(request, "reveal", operation="golden_config")
    if refused is not None:
        return _strict(render_template("v2/_golden_reveal.html", c=dict(
            c, refused=refused.get("error", "a verified person reveals"))), 403)
    reason = (request.form.get("reason") or "").strip()
    why = log_reveal.reason_refusal(reason)
    if why:
        return _strict(render_template("v2/_golden_reveal.html", c=dict(c, refused=why)), 400)
    entry = reveal_audit.record(actor=ident.actor, kind=ident.kind, what="golden_config",
                                target=host, detail=sha, peer=ident.peer,
                                extra={"list": ref.name, "reason": redact_text(reason)})
    if not entry.get("recorded"):
        # C841: fail closed, as the log line's reveal does: nothing shown unrecorded.
        return _strict(render_template("v2/_golden_reveal.html", c=dict(
            c, refused="the reveal could not be recorded, so nothing is shown: a saved config "
                       "version is never revealed unrecorded")), 503)
    return _strict(render_template("v2/_golden_reveal.html", c=dict(
        c, text=text, by=ident.actor)))


# ---------------------------------------------------------------------------
# Reload (P.14, cutover blocker 6): a preview job that reads the device and judges the six
# gates, then a confirm with a reason that starts the run as a job (modules/nsot/reload_op.py).
# ---------------------------------------------------------------------------

def _reload_card(c: dict, code: int = 200):
    return _strict(render_template("v2/_reload.html", c=c), code)


@bp.route("/device/<name>/reload", methods=["GET"])
def reload_card(name):
    """Reload…: the card, which starts its own read of the device (a POST on load)."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _reload_card({"state": "starting", "host": dev.get("hostname", ""),
                         "list": ref.name, "back": _back(request.args)})


@bp.route("/device/<name>/reload/start", methods=["POST"])
def reload_start(name):
    """Start the preview's read of the device as a job; the card waits for its announcement.
    Reads only."""
    from modules import identity
    from modules.nsot import reload_op

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_reload.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    job = reload_op.preview_start(ref.name, host, identity.identify(request).actor or "")
    return _reload_card({"state": "reading", "host": host, "list": ref.name, "job": job,
                         "back": _back(request.form)})


@bp.route("/device/<name>/reload/job/<job>", methods=["GET"])
def reload_job_card(name, job):
    """The card for its job: the preview, the run with its stepper, its result, or why there
    is none. Re-read when the job announces `reload` (and each step, `device_progress`)."""
    from modules import device_actions
    from modules.nsot import capture_job
    from modules.preview_confirm import confirm_part

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = device_actions.reload_job_card(ref, dev.get("hostname", ""), job, capture_job.get(job),
                                       may=confirm_part(request, "confirm"))
    c.update(back=_back(request.args))
    return _reload_card(_opened(c))


@bp.route("/device/<name>/read-account-probe/job/<job>", methods=["GET"])
def read_account_probe_job_card(name, job):
    """C3539: a read-only account probe Credentials started, as its device's page draws it:
    running, its verdict and record, or why there is none. Re-read when the probe announces
    `read_account_probe` while it runs. A read."""
    from modules import device_actions

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = device_actions.job_card(ref, dev.get("hostname", ""), "read_account_probe", job)
    return _strict(render_template("v2/_read_account_probe.html", c=_opened(c)))


@bp.route("/device/<name>/reload/confirm", methods=["POST"])
def reload_confirm(name):
    """Start the confirmed reload as a job, as the verified person, with the stated reason,
    bound to the preview's fingerprint; the run re-reads the device and refuses one that
    moved."""
    from modules import device_actions, identity
    from modules.nsot import reload_op

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_reload.html")
    if refusal is not None:
        return refusal
    host, back = dev.get("hostname", ""), _back(request.form)
    got = reload_op.confirm_and_start(ref.name, host, (request.form.get("fingerprint") or "")
                                      .strip(), request.form.get("reason", ""),
                                      actor=identity.identify(request).actor or "",
                                      ident=identity.verified_identity())
    if "error" in got:
        return _reload_card({"state": "refused", "host": host, "list": ref.name, "back": back,
                             "error": got["error"]}, got["status"])
    return _reload_card({"state": "reloading", "host": host, "list": ref.name, "back": back,
                         "job": got["job"],
                         "steps": device_actions.job_steps("reload", ref.name, host)})


# ---------------------------------------------------------------------------
# Restore intent (board restore-or-keep E and G; docs/RESTORE_OR_KEEP_DESIGN.md item 2, slice
# 3): a preview job that reads the device and judges its checks, then a confirm with a reason
# that starts the run as a job (modules/nsot/restore_intent.py). The run holds the device up
# to about 9 minutes after a timed replace, so it is never run in a request.
# ---------------------------------------------------------------------------

def _restore_intent_card(c: dict, code: int = 200):
    return _strict(render_template("v2/_restore_intent.html", c=c), code)


@bp.route("/device/<name>/restore-intent", methods=["GET"])
def restore_intent_card(name):
    """Restore intent…: the card, which starts its own read of the device (a POST on load)."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _restore_intent_card({"state": "starting", "host": dev.get("hostname", ""),
                                 "list": ref.name, "back": _back(request.args)})


@bp.route("/device/<name>/restore-intent/start", methods=["POST"])
def restore_intent_start(name):
    """Start the preview's read of the device as a job; the card waits for its announcement.
    Reads only."""
    from modules import identity
    from modules.nsot import restore_intent

    ref, dev, refusal = _named_device(name, request.form.get("list", ""),
                                      "v2/_restore_intent.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    job = restore_intent.preview_start(ref.name, host, identity.identify(request).actor or "")
    return _restore_intent_card({"state": "reading", "host": host, "list": ref.name,
                                 "job": job, "back": _back(request.form)})


@bp.route("/device/<name>/restore-intent/job/<job>", methods=["GET"])
def restore_intent_job_card(name, job):
    """The card for its job: the preview, the run with its stepper, its result, or why there
    is none. Re-read when the job announces `restore_intent` (and each step,
    `device_progress`)."""
    from modules import device_actions
    from modules.nsot import capture_job
    from modules.preview_confirm import confirm_part

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = device_actions.restore_intent_job_card(ref, dev.get("hostname", ""), job,
                                               capture_job.get(job),
                                               may=confirm_part(request, "confirm"))
    c.update(back=_back(request.args))
    return _restore_intent_card(_opened(c))


@bp.route("/device/<name>/restore-intent/confirm", methods=["POST"])
def restore_intent_confirm(name):
    """Start the confirmed restore as a job, as the verified person, with the stated reason,
    bound to the preview's fingerprint; the run reads the device again and refuses one that
    moved."""
    from modules import device_actions, identity
    from modules.nsot import restore_intent

    ref, dev, refusal = _named_device(name, request.form.get("list", ""),
                                      "v2/_restore_intent.html")
    if refusal is not None:
        return refusal
    host, back = dev.get("hostname", ""), _back(request.form)
    got = restore_intent.confirm_and_start(
        ref.name, host, (request.form.get("fingerprint") or "").strip(),
        request.form.get("reason", ""), actor=identity.identify(request).actor or "",
        ident=identity.verified_identity())
    if "error" in got:
        return _restore_intent_card({"state": "refused", "host": host, "list": ref.name,
                                     "back": back, "error": got["error"]}, got["status"])
    return _restore_intent_card({"state": "restoring", "host": host, "list": ref.name,
                                 "back": back, "job": got["job"],
                                 "steps": device_actions.job_steps("restore_intent", ref.name,
                                                                   host)})


# ---------------------------------------------------------------------------
# Keep device (board restore-or-keep A to D; docs/RESTORE_OR_KEEP_DESIGN.md item 3, its screen):
# the device's committed intent taken from its saved config (modules/nsot/keep.py). Its
# preview reads the committed golden and intent, never the device, so it answers in the
# request; the confirm commits intent as the verified person, holding the device, and sends
# nothing to it.
# ---------------------------------------------------------------------------

def _keep_card(c: dict, code: int = 200):
    return _strict(render_template("v2/_keep_device.html", c=c), code)


def _keep_ctx(ref, dev, back) -> dict:
    """Keep device's preview card: `keep.preview`, its checks and who may confirm it."""
    from modules.nsot import keep
    from modules.preview_confirm import confirm_part

    host = dev.get("hostname", "")
    p = keep.preview(ref.name, host)
    # Its status and which check refused are drawn as the card's state and its checks
    # (`keep.checks`), so the card carries neither again.
    return {"op": "keep_device", "state": "preview" if p.get("ok") else "refused",
            "host": host, "list": ref.name, "back": back,
            "p": {k: v for k, v in p.items() if k not in ("status", "refused_by")},
            "checks": keep.checks(p, host), "error": p.get("error", ""),
            "may": confirm_part(request, "approve")}


@bp.route("/device/<name>/keep", methods=["GET"])
def keep_card(name):
    """Keep device…: the preview (`keep.preview`), its checks, and a confirm bound to its hash;
    or why there is nothing to keep, or the stage that refused it. A READ: writes nothing."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _keep_card(_keep_ctx(ref, dev, _back(request.args)))


@bp.route("/device/<name>/keep/confirm", methods=["POST"])
def keep_confirm(name):
    """Commit the keep the person confirmed, bound to the preview's hash and the version of
    intent it merged into, as the verified person, with their one-line reason (the commit's
    subject). Nothing is sent to the device."""
    import json

    from modules import identity
    from modules.nsot import keep

    ref, dev, refusal = _named_device(name, request.form.get("list", ""),
                                      "v2/_keep_device.html")
    if refusal is not None:
        return refusal
    host, back = dev.get("hostname", ""), _back(request.form)
    try:
        bound = json.loads(request.form.get("bound") or "null")
    except ValueError:
        bound = request.form.get("bound")
    got = keep.commit(ref.name, host, request.form.get("hash", ""),
                      request.form.get("base", ""), identity.identify(request).actor or "",
                      summary=(request.form.get("summary") or "").strip(), bound=bound)
    c = {"host": host, "list": ref.name, "back": back, "got": got,
         "checks": keep.checks(got, host, at_confirm=True), "error": got.get("error", "")}
    if not got.get("ok"):
        return _keep_card(dict(c, state="refused", confirm=True), got.get("status") or 409)
    return _keep_card(dict(c, state="kept"))


def _reload_verify_card(ref, dev, back) -> dict:
    """C2240: the Reload card offering Verify again, for the reload whose newest record ended
    not verified (Needs attention's row opens it); says so when there is none."""
    from modules.nsot import reload_op

    host = dev.get("hostname", "")
    c = {"state": "verify_offer", "op": "reload", "host": host, "list": ref.name, "back": back,
         "rec": None, "rec_error": "", "detail": ""}
    try:
        c["rec"] = next((r for r in reload_op.unverified(ref.name) if r.get("device") == host),
                        None)
    except (OSError, ValueError) as exc:
        c["rec_error"] = f"the reload record could not be read: {exc}"
    # Why its verify failed: the record's verify step, the one the row names.
    c["detail"] = next((s.get("detail", "") for s in (c["rec"] or {}).get("steps") or []
                        if s.get("step") == "verify"), "")
    return c


def _drift_check_card(ref, dev, back, got=None) -> dict:
    """Check drift now's card (C2336): offered, or with what its read found."""
    return {"op": "drift_check", "host": dev.get("hostname", ""), "list": ref.name,
            "back": back, "got": got}


@bp.route("/device/<name>/drift/check", methods=["GET"])
def drift_check_card(name):
    """Check drift now's card (C2336), as the Actions menu's row and the drift card ask it in
    place; the device page draws the same card with ``op=drift_check``. Reads nothing."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_drift_check.html",
                                   c=_drift_check_card(ref, dev, _back(request.args))))


@bp.route("/device/<name>/drift/check/now", methods=["POST"])
def drift_check_now(name):
    """Check drift now on one device (C2336): its running configuration read and compared with
    its committed golden, as the drift run does, and recorded on its drift row
    (`drift_check.check_device`); a run of its network in progress refuses it by name. Sends
    nothing to the device but the read."""
    from modules import drift_check as D
    from modules import identity

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_drift_check.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    try:
        got = D.check_device(ref.name, host, by=identity.viewer().actor or "unauthenticated")
    except D.DriftRunning as exc:
        got = {"ok": False, "state": "refused",
               "error": f"a drift check of {ref.name} is running ({exc}); it reads {host} too"}
    except D.DriftStateUnreadable as exc:
        got = {"ok": False, "state": "unreadable", "error": str(exc)}
    import time as _time
    got["at"] = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())
    return _strict(render_template("v2/_drift_check.html",
                                   c=_drift_check_card(ref, dev, _back(request.form), got)))


def _declare_drill_card(ref, dev, back, fields=None, got=None) -> dict:
    """Declare a fault drill…'s card (the operator's decision, 2026-11-11; the incident page's
    board, I1): the device fixed, the expected fault chosen from the fix kinds with an optional
    detail (C3405), the minutes (1 to 15, 10 by default) and a reason, optional; or what the
    declaration answered, a refusal about one field drawn at that field."""
    from modules import fault_drills

    f = fields or {}
    return {"op": "declare_drill", "host": dev.get("hostname", ""), "list": ref.name,
            "back": back, "max": fault_drills.MAX_MINUTES,
            "minutes": f.get("minutes") or fault_drills.DEFAULT_MINUTES,
            "kinds": fault_drills.fault_kinds(), "kind": f.get("kind") or "",
            "detail": f.get("detail") or "", "detail_max": fault_drills.DETAIL_CHARS,
            "reason": f.get("reason") or "", "got": got}


@bp.route("/device/<name>/fault-drill", methods=["GET"])
def fault_drill_card(name):
    """Declare a fault drill…'s card, as the Actions menu's row asks it in place; the device
    page draws the same card with ``op=declare_drill``. Reads nothing."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_declare_drill.html",
                                   c=_declare_drill_card(ref, dev, _back(request.args))))


@bp.route("/fault-drills/declared", methods=["POST"])
def fault_drill_declare():
    """Declare a fault drill BEFORE its fault is injected (`fault_drills.record_declared`, the
    one writer, which `scripts/nmas-fault-drill` calls on the host): one device, the expected
    fault, at most 15 minutes, recorded as the verified caller. Its card's form sends the
    expected fault as a choice (``kind``, one of `fault_drills.fault_kinds`) and an optional
    ``detail`` (C3405), and gets the card back with the answer in place, a refusal about a
    field (no choice made) drawn at that field; a JSON body (``{"list", "device", "minutes",
    "expects" | "kind" and "detail"?, "reason"?, "script"?}``, a script's) gets ``{"ok",
    "record"}`` or ``{"ok": false, "error"}``. Silences, holds and sends nothing."""
    from modules import fault_drills, identity

    as_json = request.is_json
    data = (request.get_json(silent=True) or {}) if as_json else request.form
    device = str(data.get("device") or "")
    # The verified person, through `identity.viewer()` (this file's rule; the route's gate has
    # already refused anyone else): who declared the drill, and how that was established.
    ident = identity.viewer()
    actor = ident.actor if ident.is_identified else ""
    verified = ident.verification if ident.is_identified else ""
    if as_json:
        from modules.nsot import listref
        list_name = str(data.get("list") or "")
        if not listref.exists(list_name):
            return jsonify({"ok": False, "error": f"no network is named {list_name!r}"}), 400
        kind = data.get("kind")
        got = fault_drills.record_declared(
            list_name, device, minutes=data.get("minutes"), expects=str(data.get("expects") or ""),
            by=actor, actor_verified=verified, via="api",
            script=str(data.get("script") or ""), reason=str(data.get("reason") or ""),
            kind=None if kind is None else str(kind), detail=str(data.get("detail") or ""))
        return jsonify(got), (200 if got["ok"] else 409)
    ref, dev, refusal = _named_device(device, data.get("list", ""), "v2/_declare_drill.html")
    if refusal is not None:
        return refusal
    fields = {"minutes": data.get("minutes"), "kind": data.get("kind") or "",
              "detail": data.get("detail") or "", "reason": data.get("reason") or ""}
    got = fault_drills.record_declared(
        ref.name, dev.get("hostname", ""), minutes=fields["minutes"], kind=fields["kind"],
        detail=fields["detail"], by=actor, actor_verified=verified, via="device page",
        reason=fields["reason"], inventory=lambda _n, _d: dev)
    # The card draws the drill's end and the fault; the whole record is History's. A refusal
    # about one field is drawn at it (``field``).
    got = {"ok": got["ok"], "error": got.get("error") or "", "field": got.get("field") or "",
           "record": {k: (got.get("record") or {}).get(k) for k in ("until", "expects")}}
    return _strict(render_template("v2/_declare_drill.html",
                                   c=_declare_drill_card(ref, dev, _back(data), fields, got)),
                   200 if got["ok"] else 409)


def _drill_open(ref, dev) -> dict:
    """The Actions menu's fault-drill row (overnight item 9, 2026-11-12): ``{"id", "until"}``
    of the drill open on the device now, which the row ends; ``{}`` when none is, and Declare
    a fault drill… is offered; ``{"why"}`` when the drills cannot be read, and neither is
    offered (whether one is open cannot be told). One read of the network's drills file."""
    from modules import fault_drills

    try:
        d = fault_drills.open_on(ref.name, dev.get("hostname", ""))
    except Exception as exc:                          # noqa: BLE001 (said on the row)
        return {"why": str(exc)}
    return {"id": d["id"], "until": d.get("until") or ""} if d else {}


@bp.route("/fault-drills/ended", methods=["POST"])
def fault_drill_end():
    """End the fault drill open on a device before its bound (`fault_drills.record_ended`, the
    one writer, which ``scripts/nmas-fault-drill --end`` calls on the host), recorded as the
    verified caller: the Actions menu's End the fault drill, one press (it sends nothing to a
    device and only stops an exemption early). The form names the drill the menu drew
    (``drill``), so a press ends that one or is refused. The answer is drawn where the
    declaration's card draws its answer. Silences, holds and sends nothing."""
    from modules import fault_drills, identity

    data = request.form
    ident = identity.viewer()
    actor = ident.actor if ident.is_identified else ""
    verified = ident.verification if ident.is_identified else ""
    ref, dev, refusal = _named_device(str(data.get("device") or ""), data.get("list", ""),
                                      "v2/_declare_drill.html")
    if refusal is not None:
        return refusal
    got = fault_drills.record_ended(ref.name, str(data.get("drill") or ""), by=actor,
                                    actor_verified=verified, via="device page",
                                    device=dev.get("hostname", ""))
    ended = {"ok": got["ok"], "error": got.get("error") or "",
             "id": (got.get("record") or {}).get("ends") or "",
             "at": (got.get("record") or {}).get("ended_at") or ""}
    c = _declare_drill_card(ref, dev, _back(data))
    c["ended"] = ended
    return _strict(render_template("v2/_declare_drill.html", c=c), 200 if got["ok"] else 409)


def _viewer_actor() -> str:
    """The verified person pressing, through `identity.viewer()` (this file's rule; the route's
    gate has already refused anyone else), as the fault drill's card records its declarer."""
    from modules import identity

    ident = identity.viewer()
    return ident.actor if ident.is_identified else ""


#: Declare a planned restart…'s lengths (C1361, board planned-restart B): minutes and words.
#: Up to four hours here; a longer window, or one for later, is the API's (a day at most).
PLANNED_RESTART_MINUTES = ((15, "15 min"), (30, "30 min"), (60, "1 h"), (120, "2 h"),
                           (240, "4 h"))


def _planned_restart_card(ref, dev, back, fields=None, got=None, ended=None) -> dict:
    """Declare a planned restart…'s card (C1361, board planned-restart): a window starting
    now over the device, for a restart Mercury does not make (a power cycle, a console reload,
    a rebuild), with the far end of each of its links it covers (C2751, read from committed
    intent once), the window holding the device now if one does (which End the window now
    ends), and what the last press answered. Sends nothing to the device."""
    from modules import restarts as R
    from modules.neighbours import restart_far_ends

    host = dev.get("hostname", "")
    f = fields or {}
    far, err = restart_far_ends(ref.name, [host])
    held = R.holding(host, ref.name, time.time())
    window = {}
    if held:
        w = held["window"]
        window = {"id": R.window_id(w), "until": R._iso(held["end"]), "by": w.get("by") or "",
                  "why": w.get("why") or "", "via": w.get("via") or ""}
    try:
        minutes = int(f.get("minutes") or 30)
    except (TypeError, ValueError):
        minutes = 30
    return {"op": "planned_restart", "host": host, "list": ref.name, "back": back,
            "choices": PLANNED_RESTART_MINUTES, "minutes": minutes,
            "far": [f"{d} ({i})" if i else d for d, i in (far or [])], "far_error": err,
            "why": f.get("why") or "", "new_host_keys": bool(f.get("new_host_keys")),
            "end_why": f.get("end_why") or "", "window": window, "got": got, "ended": ended}


@bp.route("/device/<name>/planned-restart", methods=["GET"])
def planned_restart_card(name):
    """Declare a planned restart…'s card, as the More menu's row asks it in place; the device
    page draws the same card with ``op=planned_restart``. Reads committed intent (the far
    ends) and the planned windows; writes nothing."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_planned_restart.html",
                                   c=_planned_restart_card(ref, dev, _back(request.args))))


@bp.route("/planned-restarts/declared", methods=["POST"])
def planned_restart_declare():
    """Declare a planned-restart window over one device starting now (C1361), through
    `restarts.declare`, the API's own path: the far end of each of its links covered, a
    Grafana silence set, recorded as the verified caller with the reason. The form sends
    ``minutes`` (one of `PLANNED_RESTART_MINUTES`), ``why`` and ``new_host_keys``; the card
    comes back with the answer in place, a refusal about the length or the reason drawn at
    that field. Sends nothing to the device."""
    from modules import restarts as R

    data = request.form
    ref, dev, refusal = _named_device(str(data.get("device") or ""), data.get("list", ""),
                                      "v2/_planned_restart.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    fields = {"minutes": data.get("minutes"), "why": (data.get("why") or "").strip(),
              "new_host_keys": data.get("new_host_keys") == "1"}
    lengths = {str(m) for m, _w in PLANNED_RESTART_MINUTES}
    if str(fields["minutes"] or "") not in lengths:
        got = {"ok": False, "field": "minutes", "error": (
            f"the length {fields['minutes'] or 'none'!r} is not one of "
            f"{', '.join(w for _m, w in PLANNED_RESTART_MINUTES)}")}
    elif not fields["why"]:
        got = {"ok": False, "field": "why", "error": "a planned window says why the device "
                                                     "restarts, so History can tell"}
    else:
        start = time.time()
        r = R.declare(ref.name, [host], start, start + int(fields["minutes"]) * 60,
                      by=_viewer_actor(), why=fields["why"], via="device page",
                      new_host_keys=fields["new_host_keys"])
        rec = r.get("record") or {}
        got = {"ok": r["ok"], "field": "", "error": r.get("error") or "",
               "until": rec.get("until") or "", "by": rec.get("by") or "",
               "why": rec.get("why") or "",
               # The far ends as the window recorded them (`restarts.far_ends_of`).
               "far": [f"{x['device']} ({x['interface']})" if x.get("interface")
                       else x["device"] for x in R.far_ends_of(rec)],
               "said": r.get("silence_words") or ""}
    return _strict(render_template("v2/_planned_restart.html",
                                   c=_planned_restart_card(ref, dev, _back(data), fields, got)),
                   200 if got["ok"] else 409)


@bp.route("/planned-restarts/ended", methods=["POST"])
def planned_restart_end():
    """End the planned window holding a device now (C1361; `restarts.end_planned`, the API's
    ``end``, C1389), recorded as the verified caller with the reason: an ended window covers
    no later restart and keeps no later SSH host key. The form names the window its card drew
    (``window``, its id), so a press ends that one or is refused. Sends nothing to the
    device."""
    from modules import restarts as R

    data = request.form
    ref, dev, refusal = _named_device(str(data.get("device") or ""), data.get("list", ""),
                                      "v2/_planned_restart.html")
    if refusal is not None:
        return refusal
    why = (data.get("why") or "").strip()
    if not why:
        ended = {"ok": False, "field": "end_why",
                 "error": "ending a window says why, so History can tell"}
    else:
        r = R.end_planned(ref.name, str(data.get("window") or ""), by=_viewer_actor(),
                          why=why, via="device page")
        ended = {"ok": r["ok"], "field": "", "error": r.get("error") or "",
                 "at": (r.get("ended") or {}).get("ended_at") or "",
                 "said": (r.get("ended") or {}).get("words") or ""}
    return _strict(render_template("v2/_planned_restart.html",
                                   c=_planned_restart_card(ref, dev, _back(data),
                                                           {"end_why": why}, ended=ended)),
                   200 if ended["ok"] else 409)


def _diagnose_card(ref, dev, back, args) -> dict:
    """Diagnose…'s dialog (board H, artboard I; H16): the runbooks, the target chosen, and
    every read the run will make, from intent alone."""
    from modules.heal import diagnose_page
    return diagnose_page.card(ref.name, dev.get("hostname", ""), back, args)


#: The card's fields; a GET's address may carry the hints an alert or a can't-fix row names
#: (H16's second part: which interface, or the other end), which the run's form never sends.
DIAGNOSE_FIELDS = ("runbook", "adjacency", "to", "address")
DIAGNOSE_HINTS = ("interface", "neighbour")


def _diagnose_fields(fields, hints: bool = False) -> dict:
    return {k: (fields.get(k) or "") for k in DIAGNOSE_FIELDS + (DIAGNOSE_HINTS if hints
                                                                 else ())}


@bp.route("/device/<name>/diagnose", methods=["GET"])
def diagnose_card(name):
    """Diagnose… (H16): the dialog in place of the tab, as the Actions menu's row asks it, and
    again as its runbook or target changes; the device page draws the same card with
    ``op=diagnose``. Reads intent only; asks no device."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_diagnose.html", c=_diagnose_card(
        ref, dev, _back(request.args), _diagnose_fields(request.args, hints=True))))


@bp.route("/device/<name>/diagnose/run", methods=["POST"])
@no_store
def diagnose_run(name):
    """Run the diagnosis the card showed (H16), as the verified person, as a job: refused,
    naming why with nothing read, when the target is not one the card offers or its plan moved
    since the card was drawn. Every read is the runbook's, through the reads engine."""
    from modules import identity
    from modules.heal import diagnose_page

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_diagnose.html")
    if refusal is not None:
        return refusal
    host, back = dev.get("hostname", ""), _back(request.form)
    f = _diagnose_fields(request.form)
    target, why = diagnose_page.target_of(host, f["runbook"], f["adjacency"], f["to"],
                                          f["address"])
    got = ({"error": f"Not diagnosed: {why}. Nothing was read."} if target is None else
           diagnose_page.start(ref.name, host, f["runbook"], target,
                               request.form.get("fingerprint", ""),
                               identity.identify(request).actor or ""))
    if "error" in got:
        return _strict(render_template("v2/_diagnose.html", c={
            "op": "diagnose", "state": "refused", "host": host, "list": ref.name, "back": back,
            "error": got["error"]}), 409)
    return _strict(render_template("v2/_diagnose.html", c={
        "op": "diagnose", "state": "running", "host": host, "list": ref.name, "back": back,
        "job": got["job"]}))


@bp.route("/device/<name>/diagnose/job/<job>", methods=["GET"])
def diagnose_job_card(name, job):
    """The diagnosis's card by its job (H16): still running, the diagnosis drawn (artboard J),
    the job's failure, or that this server holds no such job. Re-read when the job announces
    ``diagnosis``."""
    from modules.heal import diagnose_page

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    # One builder for this route and the page's reopened card (C537); drawn, it is opened.
    c = diagnose_page.job_card(ref.name, dev.get("hostname", ""), job, _back(request.args))
    return _strict(render_template("v2/_diagnose.html", c=_opened(c)))


@bp.route("/device/<name>/diagnose/unreachable", methods=["GET"])
def diagnose_unreachable(name):
    """Diagnose… for a device Mercury cannot reach (an alert's card, a can't-fix row; board
    H's artboard I): the dialog of the first of its neighbours by intent, "Can't reach" chosen
    and the device's intended loopback its target (`diagnose_page.unreachable`), as a redirect
    to that device's page. With no neighbour, the device's own dialog. Reads intent only."""
    from flask import redirect, url_for

    from modules.heal import diagnose_page

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    to = diagnose_page.unreachable(ref.name, dev.get("hostname", ""))
    log.info("diagnose: Diagnose… for %s unreachable opens on %s (%s)", name, to["host"],
             to["words"])
    return redirect(url_for("device_v2.device", name=to["host"], list=ref.name, op="diagnose",
                            **to["args"]))


@bp.route("/device/<name>/reload/verify/offer", methods=["GET"])
def reload_verify_offer(name):
    """The Reload card offering Verify again (C2280), as the Actions menu's row asks it in
    place; the device page draws the same card with ``op=reload_verify``. Reads only."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _reload_card(_reload_verify_card(ref, dev, _back(request.args)))


@bp.route("/device/<name>/reload/verify", methods=["POST"])
def reload_verify(name):
    """Verify again (C2240) as a job, as the person who asked: sign in within the verify's
    bound and compare what it runs with its committed golden. Sends nothing but its reads;
    records its row beside the reload's."""
    from modules import device_actions, identity
    from modules.nsot import reload_op

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_reload.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    got = reload_op.verify_again_start(ref.name, host,
                                       actor=identity.identify(request).actor or "",
                                       ident=identity.verified_identity())
    return _reload_card({"state": "reloading", "verify": True, "host": host, "list": ref.name,
                         "back": _back(request.form), "job": got["job"],
                         "steps": device_actions.job_steps("reload_verify", ref.name, host)})


@bp.route("/device/<name>/when-free", methods=["GET"])
def when_free(name):
    """For a card refused because another operation held its device, re-read when a hold
    ends (`device_holds`): 204, nothing redrawn, while the device is still held; once it is
    free, the operation's card drawn again from its start. Reads one lock file."""
    from modules.nsot.device_ops import busy_text

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    if busy_text(ref.name, dev.get("hostname", "")):
        return _strict("", 204)
    op, back = request.args.get("op", ""), _back(request.args)
    if op == "persist":
        return _strict(render_template("v2/_persist.html", c=_persist_card(ref, dev, back)))
    if op == "rotate":
        # C537 (board C): freed by a rotation that ran meanwhile, the card shows what that
        # rotation did (running still, or its result), never a fresh "Rotate" preview.
        try:
            since = float(request.args.get("since") or "")
        except ValueError:
            since = None
        ran = _reopened(ref, dev, back, card="rotate", after=since) if since else None
        return _strict(render_template("v2/_rotate.html",
                                       c=ran or _rotate_starting(ref, dev, back)))
    if op == "deploy":
        # The held card's redraw sends its form (C473): the ticks and reasons survive.
        return _strict(render_template("v2/_deploy.html",
                                       c=_deploy_card(ref, dev, back, request.args)))
    if op == "restore":
        return _strict(render_template("v2/_restore.html",
                                       c=_restore_card(ref, dev, back, request.args)))
    if op == "seed":
        return _strict(render_template("v2/_seed.html", c=_seed_card(ref, dev, back)))
    if op == "retire":
        return _strict(render_template("v2/_retire.html",
                                       c=_retire_card(ref, dev, back, request.args)))
    if op == "revert":
        return _strict(render_template("v2/_revert.html",
                                       c=_revert_card(ref, dev, back, request.args)))
    if op == "retry":
        return _strict(render_template("v2/_retry.html",
                                       c=_retry_card(ref, dev, back, request.args)))
    if op == "rekey":
        return _strict(render_template("v2/_rekey.html", c=_rekey_card(ref, dev, back)))
    return _strict(render_template("v2/_capture.html", c={
        "state": "starting", "op": "capture", "host": dev.get("hostname", ""),
        "list": ref.name, "back": back}))


# ---------------------------------------------------------------------------
# Deploy, with Mode B (7.3; the device-actions canvas, boards 5 and 6)
# ---------------------------------------------------------------------------

def _deploy_form(fields):
    """What the deploy card's form carries: the residue ticked for removal (by id), each
    ticked line's stated reason, and each dangerous line's (by its index in the plan)."""
    getlist = getattr(fields, "getlist", lambda k: [])
    picked = [i for i in getlist("rm") if i]
    reasons = {i: (fields.get(f"why::{i}") or "").strip() for i in picked}
    danger = {}
    for k in list(fields.keys()):
        if k.startswith("dz::") and k[4:].isdigit():
            danger[int(k[4:])] = (fields.get(k) or "").strip()
    return picked, reasons, danger


def _declare_form(fields):
    """What the card's Expected effects carry (C506 phase 3): ``(raw, pending)``. *raw*: each
    declaration already made (a hidden `decl`, less any ticked `undecl`), then each new one
    whose fields are complete and whose reason has the shape of one; *pending*: the new one's
    fields as typed, with why it is not declared yet, so the card keeps them."""
    import json

    from modules.nsot.authorisation import reason_problem

    getlist = getattr(fields, "getlist", lambda k: [])
    dropped = {i for i in getlist("undecl") if i.isdigit()}
    raw = []
    for i, text in enumerate(getlist("decl")):
        if str(i) in dropped:
            continue
        try:
            item = json.loads(text)
        except ValueError:
            continue
        if isinstance(item, dict):
            raw.append(item)
    got = {k: (fields.get(k) or "").strip()
           for k in ("mv_id", "mv_to", "mv_why", "end_id", "end_why", "rt_why")}
    pending = dict(got, problem="", open="")
    for kind, need, why in (("moves", ("mv_id", "mv_to"), "mv_why"),
                            ("ends", ("end_id",), "end_why"), ("routes", (), "rt_why")):
        if not (got[why] or any(got[k] for k in need)):
            continue
        pending["open"] = kind
        missing = [k for k in need if not got[k]]
        problem = ("choose " + (" and ".join({"mv_id": "the adjacency", "mv_to": "where it moves",
                                              "end_id": "the adjacency"}[k] for k in missing))
                   if missing else reason_problem({"line": "this declaration",
                                                   "reason": got[why]}))
        if problem:
            pending["problem"] = problem
            continue
        raw.append({"kind": kind, "reason": got[why],
                    **({"id": got["mv_id"], "to": got["mv_to"]} if kind == "moves" else {}),
                    **({"id": got["end_id"]} if kind == "ends" else {})})
        for k in need + (why,):
            pending[k] = ""
        pending["open"] = ""
    return raw, pending


def _deploy_card(ref, dev, back, fields, focus="", keep: dict = None):
    """The deploy card for *dev*: THE plan (`routes.deploy.plan_devices`, captured configs
    only, no device contacted) planned again with what the form carries, each stated reason
    in the hash, and the confirm built HERE from the unmasked plan's hashes, so it sends
    exactly the program on the screen. *keep*, when given, receives the unmasked plan entry
    (``keep["entry"]``): the change record's facts are computed from it (PHASE8_PLAN 16.11
    item 3), never from the page. A change record the form carries (``cr``, its call's id) is
    drawn again from its call, stale when the program moved (board CR, state 3)."""
    from modules import device_actions, identity
    from modules.nsot.authorisation import key
    from modules.nsot.expected_effects import raw_of
    from modules.outbound import mask_payload
    from modules.preview_confirm import confirm_part, deploy_preview
    from routes.deploy import plan_devices

    host = dev.get("hostname", "")
    picked, reasons, danger = _deploy_form(fields)
    raw_declared, pending = _declare_form(fields)
    remove = {host: picked} if picked else {}
    declare = {host: raw_declared} if raw_declared else {}
    entry = plan_devices(ref.name, [host], remove=remove, declare=declare)[0]
    rm = entry.get("removals") or {}
    authorise = [{"line": k, "reason": reasons[rid]}
                 for rid, k in zip(rm.get("ids") or [], rm.get("keys") or [])
                 if reasons.get(rid)]
    authorise += [{"line": key(line), "reason": danger[i]}
                  for i, line in enumerate(entry.get("dangerous") or []) if danger.get(i)]
    if authorise:
        entry = plan_devices(ref.name, [host], remove=remove,
                             authorise={host: authorise}, declare=declare)[0]
    out = mask_payload({"entry": entry, "preview": deploy_preview([entry], request, scope="")})
    # Each masked secret named by its reference, never its kind (C2293); after masking.
    from modules.nsot import secret_refs
    out = secret_refs.label_by_ref(out, secret_refs.intent_for_names(ref.name, host))
    c = device_actions.deploy_card(
        ref, host, out["entry"], out["preview"],
        viewer=dict(confirm_part(request, "confirm"), actor=identity.identify(request).actor or ""),
        reasons=reasons, danger_reasons=danger, pending=pending)
    if c["may"]:
        rm = entry.get("removals") or {}
        # From the UNMASKED plan, as the hashes are: what is declared is what was hashed.
        c["confirm"] = {"capture_hash": entry.get("capture_hash", ""),
                        "command_hash": entry.get("command_hash", ""),
                        "remove": list(rm.get("ids") or []), "authorise": authorise,
                        "declare": [raw_of(d) for d in entry.get("declared") or []]}
    # The program as drawn, whatever reasons it waits on (C1434): its hash without the
    # authorisations, so Deploy can plan again with the reasons typed since and send only
    # this program; the masked lines name what moved if it did.
    if "commands" in entry:
        from modules.nsot.deploy import command_fingerprint
        rm = entry.get("removals") or {}
        declared = [raw_of(d) for d in entry.get("declared") or []]
        c["shown"] = {"capture_hash": entry.get("capture_hash", ""),
                      "program_hash": command_fingerprint(entry["commands"], [],
                                                          rm.get("ids") or [],
                                                          entry.get("declared") or []),
                      "sent": list(c.get("sent") or []), "remove": list(rm.get("ids") or []),
                      "declare": declared}
    if keep is not None:
        keep["entry"] = entry
    carried_cr = (fields.get("cr") or "").strip() if hasattr(fields, "get") else ""
    if carried_cr and c.get("sent"):
        from modules.ai import change_record
        c["change_record"] = change_record.carried(carried_cr, {
            "network": ref.name, "host": dev.get("hostname", ""),
            "program_hash": c.get("command_hash") or ""})
    c.update(back=back, ip=dev.get("ip", ""))
    if focus == "removal":
        c["focus"] = "removal"
    return c


def _what_moved(shown_json, now, host) -> list:
    """What differs between the program the card drew (*shown_json*, the `shown` its Deploy
    carried) and the plan *now* (`_deploy_card`'s `shown`), in words, each naming both sides;
    ``[]`` when they are one program on one capture. Reasons are not compared: typing them is
    what the press plans again for."""
    import json

    try:
        was = json.loads(shown_json or "")
    except ValueError:
        was = None
    if not isinstance(was, dict) or not now:
        return [f"the card carried no program to compare with the plan for {host} now"]
    if (was.get("capture_hash") == now.get("capture_hash")
            and was.get("program_hash") == now.get("program_hash")):
        return []
    out = []
    if was.get("capture_hash") != now.get("capture_hash"):
        out.append(f"{host}'s captured configuration changed (capture "
                   f"{str(was.get('capture_hash', ''))[:12] or 'none'} drawn, "
                   f"{str(now.get('capture_hash', ''))[:12] or 'none'} now)")
    before, after = list(was.get("sent") or []), list(now.get("sent") or [])
    added = [line for line in after if line not in before]
    dropped = [line for line in before if line not in after]
    if added:
        out.append("now sent and not drawn: " + "; ".join(l.strip() for l in added))
    if dropped:
        out.append("drawn and no longer sent: " + "; ".join(l.strip() for l in dropped))
    if sorted(was.get("remove") or []) != sorted(now.get("remove") or []):
        out.append(f"the lines ticked for removal changed ({len(was.get('remove') or [])} "
                   f"drawn, {len(now.get('remove') or [])} now)")
    if (was.get("declare") or []) != (now.get("declare") or []):
        out.append(f"the declared effects changed ({len(was.get('declare') or [])} drawn, "
                   f"{len(now.get('declare') or [])} now)")
    if not out:
        out.append(f"the program changed where its masked values are (program "
                   f"{str(was.get('program_hash', ''))[:12]} drawn, "
                   f"{str(now.get('program_hash', ''))[:12]} now)")
    return out


@bp.route("/device/<name>/deploy", methods=["GET"])
def deploy(name):
    """The deploy card: the exact program from committed intent, merge-only, what is left on
    the device (tick a line for removal, Mode B, with a reason), what will not happen, the
    operands and checks, and the confirm bound to the program's hash. A READ: the plan reads
    captured configs only, so it is drawn at once; the form plans again on each change."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = _deploy_card(ref, dev, _back(request.args), request.args,
                     focus=request.args.get("focus", ""))
    # The card's own re-plans (its form, aimed at the card) keep the focus and are only redrawn.
    if c.get("focus") != "removal" or request.headers.get("HX-Target") == "device-op":
        return _strict(render_template("v2/_deploy.html", c=c))
    # The Actions menu's "Remove lines (Mode B)…" (C403): removals are made as part of a
    # deploy, so the row opens THIS card at what is left on the device. With nothing
    # removable it opens nothing: the row itself says so, in place, and the menu stays open.
    residue = c.get("residue") or []
    if c.get("state") == "preview" and not any(not r.get("why_not") for r in residue):
        why = (f"{dev.get('hostname', '')} holds no line its committed intent lacks"
               if not residue else
               f"of the {W.counted(len(residue), 'line')} {dev.get('hostname', '')} holds and its intent "
               f"lacks, none can be removed here ({residue[0].get('why_not')})")
        return _strict(render_template("v2/_removal_row.html", why=why,
                                       in_menu=request.args.get("menu") == "1"))
    resp = _strict(render_template("v2/_deploy.html", c=c))
    resp.headers["HX-Retarget"] = "#tab-body"
    resp.headers["HX-Reswap"] = "innerHTML show:#removal:top"
    resp.headers["HX-Trigger"] = "nmas-close-menu"
    return resp


def _record_facts(ref, dev, c, entry) -> dict:
    """The change record's facts for the deploy card *c*, from the unmasked plan *entry* it was
    drawn from (PHASE8_PLAN 16.11 item 3; `change_record.facts`, which masks what it returns):
    the program as drawn and its hash, the stated reasons, the derived effects and verify
    checks as the card words them, the rollback over the device's captured configuration, the
    intent commit and the golden now. A read: captured configuration only, no device."""
    from modules import redact
    from modules.ai import change_record
    from modules.device_actions import _golden_now
    from routes.deploy import _captured_record, _repo_for

    host = dev.get("hostname", "")
    repo = _repo_for(ref.name)
    captured = (_captured_record(repo, host) or {}).get("text") or ""
    ops = {o.get("name"): o.get("value") for o in c.get("operands") or []}
    expected = c.get("expected") or {}
    commit = ops.get("intent commit") or ""
    return change_record.facts(
        host=host, network=ref.name, platform=ops.get("platform") or entry.get("platform", ""),
        program_hash=c.get("command_hash") or "", lines=c.get("sent") or [],
        commands=entry.get("commands") or [], captured=captured,
        effects=entry.get("expected_effects") or {}, derived=expected.get("derived") or [],
        checks=expected.get("checks") or [], authorised=entry.get("authorised") or [],
        removals=len((entry.get("removals") or {}).get("ids") or []),
        intent_commit="" if commit == "none" else commit,
        golden=(_golden_now(repo, host) or {}).get("commit", ""),
        values=redact.known_secret_values())


def _network_names(ref) -> list:
    """Every device name of *ref*'s network (what a change record's words may not name but for
    the device deployed); none when its inventory cannot be read."""
    from modules.device import load_saved_devices

    try:
        return [d.get("hostname", "") for d in load_saved_devices(ref.csv_path)]
    except Exception as exc:                            # noqa: BLE001 (said, never raised)
        log.warning("change record: %s's inventory could not be read (%s)", ref.name, exc)
        return []


@bp.route("/device/<name>/deploy/change-record", methods=["POST"])
def deploy_change_record(name):
    """Draft a change record (PHASE8_PLAN 16.11 item 3; board CR): the deploy card planned again
    with its own form, its program bound to the hash the card drew, one recorded AI call as the
    person who pressed, the draft drawn in the card's Change record part. Advisory: it writes
    nothing but the call's record, sends nothing to the device, and Deploy is unchanged."""
    from modules import identity
    from modules.ai import change_record, triggers

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    kept = {}
    c = _deploy_card(ref, dev, _back(request.form), request.form, keep=kept)
    host = dev.get("hostname", "")
    if c.get("state") != "preview" or not kept.get("entry") or not c.get("sent"):
        got = {"ok": False, "state": "refused", "error": "nothing",
               "detail": "the preview has no program to record (nothing to send, or the plan "
                         "was refused); nothing was sent"}
    else:
        actor = identity.identify(request).actor or ""
        got = change_record.draft(_record_facts(ref, dev, c, kept["entry"]), actor=actor,
                                  trigger=triggers.person(actor),
                                  shown_hash=request.form.get("program_hash", ""),
                                  known=_network_names(ref))
    return _strict(render_template("v2/_change_record.html", host=host, list_name=ref.name,
                                   cr=got, program_hash=c.get("command_hash") or ""))


@bp.route("/device/<name>/deploy/change-record/<call_id>.md", methods=["GET"])
def deploy_change_record_md(name, call_id):
    """A drafted change record as text (Download (.md)), read from its call: the draft as it was
    drawn, for the program it names. A read; no model call."""
    from flask import Response

    from modules.ai import change_record

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    got = change_record.from_call(call_id, ref.name, dev.get("hostname", ""))
    if not got["ok"]:
        return Response(f"Not available: {got['error']}.\n", status=404,
                        mimetype="text/plain")
    resp = Response(change_record.markdown(got["view"]), mimetype="text/markdown")
    resp.headers["Content-Disposition"] = (
        f'attachment; filename="change-record-{dev.get("hostname", "")}-{call_id}.md"')
    return resp


@bp.route("/device/<name>/deploy/confirm", methods=["POST"])
def deploy_confirm(name):
    """Deploy the confirmed program as the verified person, as a job holding the device (the
    same apply as the batch apply, `apply_batch` in `deploy_job`): the program is computed
    again and a different hash refuses with nothing sent. Answers with the card that follows
    the job."""
    import json

    from modules import deploy_job, device_actions, identity

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_deploy.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    if request.form.get("plan") == "card":
        # Pressed on the card, its form with it (C1434, one click; the operator's bar of
        # 2026-10-26): plan again with every reason as typed NOW, a Why typed and pressed at
        # once included, and send only if that is the program the card drew, bound by the new
        # plan's hashes. Anything else draws the plan as it is now, naming what moved, and
        # nothing is sent.
        c = _deploy_card(ref, dev, _back(request.form), request.form,
                         focus=request.form.get("focus", ""))
        moved = _what_moved(request.form.get("shown"), c.get("shown"), host)
        if moved or not c.get("may"):
            c["moved"] = moved
            return _strict(render_template("v2/_deploy.html", c=c))
        bound = c["confirm"]
        capture_hash, command_hash = bound["capture_hash"], bound["command_hash"]
        remove, authorise, declare = bound["remove"], bound["authorise"], bound["declare"]
    else:
        capture_hash = (request.form.get("capture_hash") or "").strip()
        command_hash = (request.form.get("command_hash") or "").strip()
        if not capture_hash or not command_hash:
            return _strict(render_template("v2/_deploy.html", c={
                "state": "refused_hash", "host": host, "list": ref.name,
                "back": _back(request.form)}), 400)
        try:
            remove = json.loads(request.form.get("remove") or "[]")
            authorise = json.loads(request.form.get("authorise") or "[]")
            # The declared effects (C506 phase 3), in the hash: checked again at apply.
            declare = json.loads(request.form.get("declare") or "[]")
        except ValueError:
            return _strict(render_template("v2/_deploy.html", c={
                "state": "refused_hash", "host": host, "list": ref.name,
                "back": _back(request.form)}), 400)
    job = deploy_job.start(
        ref.name, [host], {host: capture_hash}, {host: command_hash},
        authorise={host: authorise} if authorise else {}, remove={host: remove} if remove else {},
        scope="", actor=identity.identify(request).actor or "",
        actor_kind=getattr(identity.identify(request), "kind", ""),
        ident=identity.verified_identity(), declare={host: declare} if declare else None,
        card="deploy")
    return _strict(render_template("v2/_deploy.html", c={
        "state": "deploying", "op": "deploy", "host": host, "list": ref.name, "job": job,
        "back": _back(request.form), "steps": device_actions.job_steps("deploy", ref.name, host)}))


# ---------------------------------------------------------------------------
# Restore from a moment (7.3; the device-actions canvas, boards 9 and 10)
# ---------------------------------------------------------------------------

def _restore_form(fields):
    """What the restore card's form carries: the moment, whether to un-onboard (a moment that
    predates the device's onboarding), and each flagged line's stated reason (by its index)."""
    moment = (fields.get("moment") or "").strip()
    un_onboard = (fields.get("un_onboard") or "") == "1"
    danger = {}
    for k in list(fields.keys()):
        if k.startswith("dz::") and k[4:].isdigit():
            danger[int(k[4:])] = (fields.get(k) or "").strip()
    return moment, un_onboard, danger


def _restore_card(ref, dev, back, fields):
    """The restore card for *dev*: the chooser when no moment is chosen, else THE restore plan
    (`routes.golden.restore_plan`, captured configs only, no device contacted) at that moment,
    planned again with each stated reason (keyed from the UNMASKED plan, as the deploy card's),
    masked on the way out, the confirm built HERE from its hashes."""
    from modules import device_actions, identity
    from modules.nsot.authorisation import key
    from modules.nsot.restore import WithdrawnBaseline
    from modules.outbound import mask_payload
    from modules.preview_confirm import confirm_part
    from routes.golden import restore_plan, restore_points_for

    host = dev.get("hostname", "")
    moment, un_onboard, danger = _restore_form(fields)
    if not moment:
        show_all = (fields.get("all") or "") == "1"
        c = device_actions.restore_choose_card(
            ref, host, restore_points_for(
                ref.name, host, checked=None if show_all else device_actions.RESTORE_SHOWN),
            show_all=show_all, chosen=(fields.get("chosen") or ""))
        c.update(back=back, ip=dev.get("ip", ""))
        return c
    asked = {"un_onboard": [host] if un_onboard else None, "req": request}
    authorise = []
    try:
        plan = restore_plan(ref.name, moment, [host], **asked)
        entry = next((d for d in plan.get("devices") or [] if d.get("device") == host), None)
        if entry is not None:
            flagged = list(entry.get("dangerous") or []) + list(entry.get("secret_readded") or [])
            authorise = [{"line": key(line), "reason": danger[i]}
                         for i, line in enumerate(flagged) if danger.get(i)]
            if authorise:
                plan = restore_plan(ref.name, moment, [host], authorise={host: authorise},
                                    **asked)
    except WithdrawnBaseline as exc:
        c = {"op": "restore", "state": "not_restorable", "host": host, "list": ref.name,
             "moment": moment, "moment_words": moment, "reason": str(exc), "detail": ""}
        c.update(back=back, ip=dev.get("ip", ""))
        return c
    c = device_actions.restore_card(
        ref, host, moment, mask_payload(plan),
        viewer=dict(confirm_part(request, "confirm"), actor=identity.identify(request).actor or ""),
        danger_reasons=danger, un_onboard=un_onboard)
    if c.get("confirm"):
        entry = next(d for d in plan["devices"] if d.get("device") == host)
        c["confirm"] = {"capture_hash": entry.get("capture_hash", ""),
                        "command_hash": entry.get("command_hash", ""), "authorise": authorise}
    c.update(back=back, ip=dev.get("ip", ""))
    return c


@bp.route("/device/<name>/restore", methods=["GET"])
def restore(name):
    """Restore from a moment: the chooser (board 9), each moment with its credential state. A
    READ: the points and their credential states come from the repository."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_restore.html",
                                   c=_restore_card(ref, dev, _back(request.args), request.args)))


@bp.route("/device/<name>/restore/preview", methods=["GET"])
def restore_preview(name):
    """The restore preview at the chosen moment (board 9): the exact program, each line needing
    a stated reason, what is left on the device, the operands and checks, and the confirm bound
    to the program. A READ: the plan reads captured configs only; the form plans again on each
    change."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    # The chooser's Preview carries its ticked moment as `chosen`.
    fields = request.args.to_dict()
    fields["moment"] = fields.get("moment") or fields.get("chosen", "")
    return _strict(render_template("v2/_restore.html",
                                   c=_restore_card(ref, dev, _back(request.args), fields)))


@bp.route("/device/<name>/restore/confirm", methods=["POST"])
def restore_confirm(name):
    """Re-apply the confirmed moment as the verified person, as a job holding the device
    (`deploy_job.start_restore`, the apply today's /golden/restore/apply ran) in the list the
    preview was drawn in, which the confirm CARRIES (C396): the program is computed again and a
    different hash refuses with nothing sent. Answers with the card that follows the job."""
    import json

    from modules import deploy_job, device_actions, identity

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_restore.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    moment = (request.form.get("moment") or "").strip()
    capture_hash = (request.form.get("capture_hash") or "").strip()
    command_hash = (request.form.get("command_hash") or "").strip()
    try:
        authorise = json.loads(request.form.get("authorise") or "[]")
    except ValueError:
        authorise = None
    if not moment or not capture_hash or not command_hash or authorise is None:
        return _strict(render_template("v2/_restore.html", c={
            "op": "restore", "state": "refused_hash", "host": host, "list": ref.name,
            "moment": moment, "moment_words": moment, "back": _back(request.form)}), 400)
    un_onboard = [host] if (request.form.get("un_onboard") or "") == "1" else None
    job = deploy_job.start_restore(
        ref.name, moment, {host: capture_hash}, {host: command_hash},
        authorise={host: authorise} if authorise else {}, un_onboard=un_onboard,
        actor=identity.identify(request).actor or "",
        actor_kind=getattr(identity.identify(request), "kind", ""),
        ident=identity.verified_identity(), card="restore")
    return _strict(render_template("v2/_restore.html", c={
        "op": "restore", "state": "restoring", "host": host, "list": ref.name, "job": job,
        "moment": moment, "moment_words": "saved config now" if moment == "HEAD" else moment,
        "back": _back(request.form), "steps": device_actions.job_steps("restore", ref.name, host)}))


@bp.route("/device/<name>/restore/job/<job>", methods=["GET"])
def restore_job_card(name, job):
    """The restore card for its job: restoring with its stepper, its result from the receipt,
    or why there is none. Re-read when the job announces `deploy_job` and on each step."""
    from modules import deploy_job, device_actions

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = device_actions.restore_job_card(ref, dev.get("hostname", ""), job, deploy_job.state(job),
                                        moment=request.args.get("moment", ""))
    c.update(back=_back(request.args), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_restore.html", c=_opened(c)))


# ---------------------------------------------------------------------------
# Revert and Retry, the two ways out of a rollback (7.3; the device-actions canvas, board 11)
# ---------------------------------------------------------------------------

def _held_now(ref, dev):
    """What holds the device now (`in_flight.held_action`), or None: the Actions menu greys
    each row that would change it, saying "running since <time>, by <who>" with a link to the
    run, from the same hold the server refuses by."""
    from modules import in_flight
    from routes.operations import viewer_key

    return in_flight.held_action(ref.name, dev.get("hostname", ""), viewer_key())


def _menu_held(ref, dev):
    """What the Actions menu alone draws of a hold: the short reason each greyed item says
    (the notice itself is the banner's), or None when nothing holds the device."""
    held = _held_now(ref, dev)
    return {"short": held["short"]} if held else None


def _changes_offered(dev) -> dict:
    """C2606, C2608: ``{"offered", "state", "why", "host"}``: whether the Actions menu offers
    the device-changing rows (deploy, Mode B, restore, rotate, persist, a privileged command),
    read from the device's inventory row (`inventory.management`; no NetBox call). An
    observe-only device names its key and where NetBox set it; a host is also offered no
    capture or seed, having no golden."""
    from modules.inventory import management
    why = management.refusal(dev, what="a change")
    return {"offered": not why, "state": management.state_words(dev),
            "why": why.removeprefix("REFUSED: ").removesuffix(" Nothing was sent."),
            "host": management.is_host(dev)}


def _rekey_held(dev) -> dict:
    """C2239: whether Mercury holds a refused SSH host key for *dev*'s address now (one file
    read): the Actions menu offers Re-key… only then, and otherwise says why."""
    from modules import host_keys
    try:
        rec = host_keys.read()["keys"].get(dev.get("ip", "")) or {}
    except Exception as exc:                            # noqa: BLE001 (said on the row)
        return {"held": False,
                "why": f"the SSH host-key record could not be read ({type(exc).__name__})"}
    if rec.get("refused"):
        return {"held": True, "why": ""}
    return {"held": False, "why": (f"{dev.get('hostname', 'the device')} answers with the SSH "
                                   "host key Mercury holds" if rec.get("fingerprint") else
                                   "Mercury holds no SSH host key for it yet; its next session "
                                   "keeps one")}


def _verify_again_offered(ref, dev) -> dict:
    """C2280: whether *dev*'s newest reload record ended not verified (one read of the reload
    record): the Actions menu offers Verify again… only then, as its Needs attention row does,
    and otherwise says why, so an acknowledged row never leaves the action unreachable."""
    from modules.nsot import reload_op
    host = dev.get("hostname", "")
    try:
        pending = any(r.get("device") == host for r in reload_op.unverified(ref.name))
    except (OSError, ValueError) as exc:
        return {"offered": False, "why": f"the reload record could not be read ({exc})"}
    return {"offered": pending, "why": "" if pending else
            f"{host}'s last reload, if any, was verified: there is nothing to verify again"}


def _block_state(ref, dev) -> dict:
    from modules.nsot import intent_ops
    try:
        return intent_ops.block_state(ref.name, dev.get("hostname", ""))
    except Exception as exc:                            # noqa: BLE001
        log.warning("device_v2: the rollback record could not be read for %s: %s",
                    dev.get("hostname", ""), exc)
        return {"blocked": False, "at": "",
                "why": f"the rollback record could not be read ({type(exc).__name__})"}


def _viewer():
    from modules import identity
    from modules.preview_confirm import confirm_part
    return dict(confirm_part(request, "approve"), actor=identity.identify(request).actor or "")


def _revert_card(ref, dev, back, fields):
    """The revert card: THE revert preview (`intent_ops.revert_entry`, the builder
    `intent_ops.revert_apply` computes again) for the chosen commit, masked on the way out, the confirm built from its hash."""
    from modules import device_actions
    from modules.nsot import intent_ops
    from modules.outbound import mask_payload
    from modules.preview_confirm import revert_preview as parts

    host = dev.get("hostname", "")
    entry = intent_ops.public(intent_ops.revert_entry(ref.name, host,
                                                      (fields.get("sha") or "").strip()))
    out = mask_payload({"entry": entry, "preview": parts(entry, list_name=ref.name,
                                                          request=request)})
    chosen = out["entry"].get("target") or ""
    commits = [dict(c, chosen=bool(chosen) and c.get("sha", "").startswith(chosen[:12]))
               for c in out["entry"].get("commits") or []]
    c = device_actions.intent_op_card("revert", ref, host, out["preview"], _viewer(),
                                      commits=commits)
    c.update(back=back, chosen=chosen, older=out["entry"].get("older") or "")
    return c


def _retry_card(ref, dev, back, fields):
    """The retry card: THE retry preview (`intent_ops.retry_entry`) with the reason typed so
    far; the confirm is offered only once a reason in the shape of one is given."""
    from modules import device_actions
    from modules.nsot import intent_ops
    from modules.outbound import mask_payload
    from modules.preview_confirm import retry_preview as parts

    host = dev.get("hostname", "")
    entry = intent_ops.retry_entry(ref.name, host)
    preview = mask_payload(parts(entry, list_name=ref.name, request=request))
    c = device_actions.intent_op_card("retry", ref, host, preview, _viewer(),
                                      reason=(fields.get("reason") or "").strip())
    c.update(back=back, ip=dev.get("ip", ""))
    return c


@bp.route("/device/<name>/revert", methods=["GET"])
def revert(name):
    """Revert a change to the device's intent (board 11): the commit to revert (the one a
    rollback undid by default), the document after it, what it will not do, the checks and the
    confirm bound to its hash. A READ: git only; nothing is sent to the device."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_revert.html",
                                   c=_revert_card(ref, dev, _back(request.args), request.args)))


@bp.route("/device/<name>/revert/confirm", methods=["POST"])
def revert_confirm(name):
    """Revert the confirmed commit as the verified person, in the list the card CARRIES:
    `intent_ops.revert_apply` (computed again,
    refused if it moved, one intent commit, the block measured after it). Nothing is sent."""
    from modules import device_actions, identity
    from modules.nsot import intent_ops
    from modules.outbound import mask_payload
    from modules.preview_confirm import revert_result

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_revert.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    sha, confirmed = (request.form.get("sha") or "").strip(), (request.form.get("hash") or "").strip()
    if not sha or not confirmed:
        return _strict(render_template("v2/_revert.html", c={
            "op": "revert", "state": "refused_hash", "host": host, "list": ref.name,
            "back": _back(request.form)}), 400)
    out = intent_ops.revert_apply(ref.name, host, sha, confirmed,
                                  identity.identify(request).actor or "")
    c = device_actions.intent_op_result_card("revert", ref, host,
                                             mask_payload(revert_result(out)))
    # C2739: with no rollback behind it, the device may still run what intent stopped asking for.
    c.update(back=_back(request.form),
             may_still_run=(out.get("outcome") == "reverted"
                            and (out.get("block") or {}).get("state") == "none"))
    return _strict(render_template("v2/_revert.html", c=c))


@bp.route("/device/<name>/retry", methods=["GET"])
def retry(name):
    """Retry the change a rollback blocked (board 11): the blocked program, how often this
    device was retried before, the reason asked for, the checks and the confirm bound to the
    block's hash. A READ: the record only; nothing is sent."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_retry.html",
                                   c=_retry_card(ref, dev, _back(request.args), request.args)))


@bp.route("/device/<name>/retry/confirm", methods=["POST"])
def retry_confirm(name):
    """Authorise the retry as the verified person, with the stated reason, in the list the card
    CARRIES: `intent_ops.retry_apply` (the block
    must be the one previewed, the reason in the shape of one). Nothing is sent."""
    from modules import device_actions, identity
    from modules.nsot import intent_ops
    from modules.outbound import mask_payload
    from modules.preview_confirm import retry_result

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_retry.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    confirmed = (request.form.get("hash") or "").strip()
    if not confirmed:
        return _strict(render_template("v2/_retry.html", c={
            "op": "retry", "state": "refused_hash", "host": host, "list": ref.name,
            "back": _back(request.form)}), 400)
    out = intent_ops.retry_apply(ref.name, host, confirmed,
                                 (request.form.get("reason") or "").strip(),
                                 identity.identify(request).actor or "")
    c = device_actions.intent_op_result_card("retry", ref, host,
                                             mask_payload(retry_result(out)))
    c.update(back=_back(request.form), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_retry.html", c=c))


# ---------------------------------------------------------------------------
# Seed intent (7.3; the device-actions canvas, board 8)
# ---------------------------------------------------------------------------

def _seed_card(ref, dev, back):
    """The seed card: THE seed preview (`seed.entry_for`, the builder `seed.apply` computes
    again) for this device, masked on the way out, the confirm bound to its seed hash."""
    from modules import device_actions
    from modules.nsot import seed
    from modules.outbound import mask_payload
    from modules.preview_confirm import seed_preview as parts

    host = dev.get("hostname", "")
    entry = dict(seed.public(seed.entry_for(ref.name, dev)), list=ref.name)
    out = mask_payload({"entry": entry, "preview": parts([entry], request=request)})
    c = device_actions.seed_card(ref, host, out["preview"], _viewer(), out["entry"])
    c.update(back=back, ip=dev.get("ip", ""))
    return c


@bp.route("/device/<name>/seed", methods=["GET"])
def seed(name):
    """Seed the device's intent from its committed golden (board 8): the document that would
    be committed, whether the template reproduces the device, the device's own lines, what it
    will not do, the checks and the confirm bound to the seed hash. A READ: git only; nothing
    is sent to the device."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_seed.html", c=_seed_card(ref, dev, _back(request.args))))


@bp.route("/device/<name>/seed/confirm", methods=["POST"])
def seed_confirm(name):
    """Seed the confirmed device as the verified person, in the list the card CARRIES:
    `seed.apply` (the device held, its golden parsed again, a moved seed refused, one intent
    commit). Nothing is sent."""
    from modules import device_actions, identity
    from modules.nsot import seed as seed_op
    from modules.outbound import mask_payload
    from modules.preview_confirm import seed_result

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_seed.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    confirmed = (request.form.get("hash") or "").strip()
    if not confirmed:
        return _strict(render_template("v2/_seed.html", c={
            "op": "seed", "state": "refused_hash", "host": host, "list": ref.name,
            "back": _back(request.form)}), 400)
    done = seed_op.apply(ref.name, [dev], {host: confirmed},
                         identity.identify(request).actor or "")
    c = device_actions.seed_result_card(ref, host, mask_payload(
        seed_result(done["outcomes"], done["save"])))
    c.update(back=_back(request.form), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_seed.html", c=c))


# ---------------------------------------------------------------------------
# Retire (7.3; the device-actions canvas, board 12)
# ---------------------------------------------------------------------------

def _retire_card(ref, dev, back, fields):
    """The retire card: THE retire plan (`retire.plan`, the one `scripts/nmas-retire` uses)
    with the reason typed so far, masked on the way out, the confirm bound to the plan's hash."""
    from modules import device_actions
    from modules.nsot import retire
    from modules.nsot.device_ops import busy_text
    from modules.outbound import mask_payload
    from modules.preview_confirm import retire_preview

    host = dev.get("hostname", "")
    p = retire.plan(ref.name, host, (fields.get("reason") or "").strip())
    out = mask_payload({"plan": p, "preview": retire_preview(
        p, busy=busy_text(ref.name, host), request=request)})
    c = device_actions.retire_card(ref, host, out["preview"], _viewer(), out["plan"])
    # C2992: an observe-only device or a host is offered Retire, and the card says why
    # (`management.state_words`, the Actions menu's own words for it).
    from modules.inventory import management
    c.update(back=back, ip=dev.get("ip", ""), management=management.state_words(dev))
    return c


@bp.route("/device/<name>/retire", methods=["GET"])
def retire(name):
    """Retire the device from management (board 12): the reason, what retire changes in
    order, what is generated and so dropped, what survives and how each is removed, the
    checks and the confirm bound to the plan. A READ: the repository, the CSV, the
    credential store, the settings and the export log; nothing is sent to the device."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_retire.html",
                                   c=_retire_card(ref, dev, _back(request.args), request.args)))


@bp.route("/device/<name>/retire/confirm", methods=["POST"])
def retire_confirm(name):
    """Retire the device as the verified person, with its reason, in the list the card
    CARRIES: `retire.apply` (the plan computed again and
    refused if it moved, the row deleted last against the export log). Once its commit
    landed, Prometheus's targets are regenerated and read back. Nothing is sent."""
    from modules import device_actions, identity
    from modules.nsot import retire as retire_op
    from modules.outbound import mask_payload
    from modules.preview_confirm import retire_result

    ref, dev, refusal = _named_device(name, request.form.get("list", ""), "v2/_retire.html")
    if refusal is not None:
        return refusal
    host = dev.get("hostname", "")
    confirmed = (request.form.get("hash") or "").strip()
    reason = (request.form.get("reason") or "").strip()
    if not confirmed:
        return _strict(render_template("v2/_retire.html", c={
            "op": "retire", "state": "refused_hash", "host": host, "list": ref.name,
            "back": _back(request.form)}), 400)
    before = retire_op.plan(ref.name, host, reason)
    actor = identity.identify(request).actor or ""
    out = retire_op.apply(ref.name, host, reason=reason, actor=actor,
                          confirmed_hash=confirmed, breakglass_log=True)
    log.info("retire (v2): %s/%s by %s: ok=%s done=%s", ref.name, host, actor,
             out.get("ok"), out.get("done"))
    targets = (retire_op.targets_after(host, before.get("ip", ""), ref.name)
               if "commit" in (out.get("done") or []) else {})
    c = device_actions.retire_result_card(
        ref, host, mask_payload(retire_result(out, out.get("plan") or before)),
        mask_payload(before), targets)
    c.update(back=_back(request.form), ip=dev.get("ip", ""),
             run=mask_payload(retire_op.result_run(host, out, out.get("plan") or before)))
    return _strict(render_template("v2/_retire.html", c=c))


@bp.route("/device/<name>/deploy/job/<job>", methods=["GET"])
def deploy_job_card(name, job):
    """The deploy card for its job: deploying with its stepper, its result from the receipt,
    or why there is none. Re-read when the job announces `deploy_job` and on each step."""
    from modules import deploy_job, device_actions

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    c = device_actions.deploy_job_card(ref, dev.get("hostname", ""), job, deploy_job.state(job))
    c.update(back=_back(request.args), ip=dev.get("ip", ""))
    return _strict(render_template("v2/_deploy.html", c=_opened(c)))
