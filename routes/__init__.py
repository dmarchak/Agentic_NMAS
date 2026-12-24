"""routes — Flask blueprints.

``app.py`` is monolithic by design for the features that predate this package,
but it is already 5,000+ lines, so new routes go here instead. ``app.py`` gains
one ``register_blueprints(app)`` call rather than more route bodies.

Conventions match the existing routes: JSON responses shaped
``{"ok": bool, "error": str, ...}`` and a module-level
``log = logging.getLogger(__name__)``.
"""

import logging

log = logging.getLogger(__name__)


def register_blueprints(app) -> list:
    """Register every blueprint on *app*. Returns the names registered.

    A blueprint that fails to import is logged and skipped rather than taking
    the whole app down — the existing routes in app.py must keep working.
    """
    registered = []

    # A run id's shape, before any blueprint's rules are built (C785): `<run_id:run_id>`.
    from modules.nsot import reads
    app.url_map.converters["run_id"] = reads.url_converter()

    # Every request's line for the record (C1836): its start stamped ahead of the gate, so a
    # refused request is timed too. It stamps a time and decides nothing.
    from modules import request_log
    request_log.install(app)
    # Server-Timing per section (the redesign brief §6 step 1): sections a page recorded, and
    # the request's total from request_log's stamp. Timing only.
    from modules import server_timing
    server_timing.install(app)

    # The Host and same-origin checks (the operator, 2026-11-05; modules/request_origin.py),
    # off unless an install turns them on, ahead of the gate: a foreign Host or a cross-site
    # write is refused before any route decides anything. Outside the try, as the gate is.
    from modules import request_origin
    request_origin.install(app)

    # The gate table's hook goes on next, and is NOT inside the try below:
    # an app that started without it would serve every route ungated, which
    # is the failure P.3 exists to end. A crash here is the right outcome.
    from modules import route_gates
    route_gates.install(app)

    # A read naming a list that does not exist is refused before any view
    # resolves a path (register C51). Outside the try for the same reason:
    # without it, 24 GETs create the list they are asked about.
    from routes import list_param
    list_param.install(app)

    # Every request a v2 page makes after its first render names the network the page was
    # drawn for (W2's A1): written into its HTML as it leaves, in one place. Outside the try:
    # without it a page's redraws and buttons follow the person's stored choice instead.
    from routes import page_network
    page_network.install(app)

    # AI amounts only to those who see them (C1953 part 3): each amount in a v2 response a
    # viewer may not see is replaced in place by "(amount hidden)". Outside the try: without
    # it a network that chose admins would draw its spend to everyone.
    from modules.ai import amounts
    amounts.install(app)

    # Every mutating route's response names the data it changed, so the
    # panels showing that data re-fetch (Stage 7.0, NSOT_STAGE7_GUI 6b).
    from modules import invalidation
    invalidation.install(app)

    # Every gated control draws its state from `may` (Stage 7 acceptance criterion 13):
    # `{{ gate('<kind>') }}` in the control's tag, its route's own gate kind.
    from modules import preview_confirm
    app.jinja_env.globals["gate"] = preview_confirm.control_gate
    # A control that cannot draw the reason on itself (a select) draws these words beside it.
    app.jinja_env.globals["gate_words"] = preview_confirm.gate_words

    # Every AI control draws its mark and whether hosted AI could answer now (PHASE8_PLAN
    # 15.13): `{% set c = ai_control('<name>') %}`, a name in modules/ai/controls.CONTROLS.
    # Imported when a page draws one, never at the app's import.
    def ai_control(name):
        from modules.ai import controls
        return controls.control(name)
    app.jinja_env.globals["ai_control"] = ai_control

    # The incident's live step, the current one only (the operator, 2026-11-16: the compact
    # stepper on the Incidents row): `fixit.progress`, a read of this process's memory.
    def live_step(network, incident_id, device=""):
        from modules.fixit import progress
        steps = progress.investigation(network, incident_id) or progress.run(
            network, incident_id, device)
        return next((s for s in steps if s["state"] == "running"), None)
    app.jinja_env.globals["live_step"] = live_step

    # Was this right? under every AI answer (PHASE8_PLAN 16.11 item 1): `ai_feedback(call_id)`
    # is what the control draws for the viewer (modules/ai/feedback.control).
    def ai_feedback(call_id):
        from modules.ai import feedback
        return feedback.control(call_id)
    app.jinja_env.globals["ai_feedback"] = ai_feedback

    # Explain's "Advisory (beta)" label (PHASE8_PLAN 15.12, Explain's ship ruling of
    # 2026-10-29): its measured figure read from the one dated record, `explain.MEASURED`,
    # by templates/v2/_explain_beta.html, never typed into a template.
    def explain_beta():
        from modules.ai import explain
        return explain.beta()
    app.jinja_env.globals["explain_beta"] = explain_beta

    # The zone picker's choices (`_macros.zone_picker`; the operator, 2026-11-13: "The day
    # begins at" as a time-zone picker): the viewer's own kept zone first, then UTC, then
    # every zone this host's database holds (modules/time_zones.zone_names).
    def zone_names():
        from modules import time_zones
        from routes.v2 import viewer_zone
        mine = viewer_zone()
        return time_zones.zone_names(first=getattr(mine, "key", "") or "")
    app.jinja_env.globals["zone_names"] = zone_names

    # Every setting's one-line description (the week plan of 2026-11-23, Stage 5), drawn under
    # it by `_macros.setting_desc` from the one source, settings_schema.DESCRIPTIONS.
    def setting_description(key):
        from modules import settings_schema
        return settings_schema.describe(key)
    app.jinja_env.globals["setting_description"] = setting_description

    # A console run's end in words and its level (C3082), one home, console_ztp.run_end: its
    # card draws it, and In progress's "Finished, not opened yet" row reads the same.
    def console_run_end(rec, kind=""):
        from modules.nsot import console_ztp
        return console_ztp.run_end(dict(rec or {}), kind)
    app.jinja_env.globals["console_run_end"] = console_run_end

    # A timeline row that records something going wrong (history_sources.failed): its badge
    # red on the row, its hour red on Activity's bars (the UX fork's step 12b), one rule.
    def row_failed(kind, outcome, marks):
        from modules import history_sources
        return history_sources.failed({"kind": kind, "outcome": outcome, "marks": marks})
    app.jinja_env.globals["row_failed"] = row_failed

    # The sidebar's destinations and their sub-items (C4452, docs/UX_FORK.md): one table,
    # modules/nav.py, which base.html draws.
    from modules import nav as _nav
    app.jinja_env.globals["sidebar_nav"] = _nav

    # Settings' side menu (the UX fork's step 11a, board settings-menu): base.html draws it
    # beside every Settings page, from the page's own network and item.
    def settings_menu_here():
        from modules import settings_menu
        return settings_menu.for_request()
    app.jinja_env.globals["settings_menu_here"] = settings_menu_here

    # The toolbar's Assistant on or off (the operator, 2026-11-16: "hide it via a setting",
    # off by default; `installation_settings.assistant_on`): base.html draws its button and
    # panel only while it is on, and while it is off every assistant route refuses before it
    # answers, naming the setting. One check at the blueprint's entry, here, because the
    # assistant's own module is being rewritten (its conversation panel).
    def assistant_on():
        from modules import installation_settings
        return installation_settings.assistant_on()
    app.jinja_env.globals["assistant_on"] = assistant_on

    # The top bar's Assistant button as every page draws it (stage 2, docs/design/assistant.md:
    # always drawn, disabled while the switch is off, greyed while hosted AI is off), from
    # settings alone (`assistant.button_state`).
    def assistant_button():
        from modules.ai import assistant
        return assistant.button_state()
    app.jinja_env.globals["assistant_button"] = assistant_button

    @app.before_request
    def _assistant_off():
        from flask import request
        if request.blueprint != "assistant_v2" or assistant_on():
            return None
        from flask import make_response
        from markupsafe import escape

        from modules import csp, installation_settings
        r = make_response(f'<p class="help-panel-body small">'
                          f'{escape(installation_settings.ASSISTANT_OFF_WORDS)}</p>', 409)
        r.headers["Content-Security-Policy"] = csp.STRICT_POLICY
        return r

    # A Content-Security-Policy on every HTML page (C88 (c)): the belt to
    # escaping's braces, bounding where injected script can send data and
    # what it can load; it cannot stop inline script running.
    from modules import csp
    csp.install(app)

    from routes.settings_integrations import bp as integrations_bp
    # Today's inventory-source banner's two routes (/inventory/source/<list>, /inventory/refresh/
    # <list>), the golden timeline's and capture's (/golden/*) and the monitoring profile's
    # (/templatize/profile*) left at 7.8 (2026-10-17, P7-27; restore point tag
    # `pre-remove/v1-pages`) with today's index, their one caller. `routes/golden.py` and
    # `routes/templatize.py` remain as helper modules with no blueprint, called by v2.
    from routes.identity import bp as identity_bp
    from routes.remote import bp as remote_bp
    from routes.jobs import bp as jobs_bp
    from routes.health import bp as health_bp
    from routes.operations import bp as operations_bp
    from routes.attention import bp as attention_bp
    # Today's retire, persist and rotate JSON routes (/retire/*, /persist/*, /rotate/*) left at
    # 7.8 (2026-10-17, P7-24; restore point tag `pre-remove/v1-actions`): each device page's
    # Actions (`routes/device_v2.py`) runs the same operations.
    from routes.breakglass import bp as breakglass_bp
    from routes.device_v2 import bp as device_v2_bp
    from routes.v2 import bp as v2_bp
    from routes.update import bp as update_bp
    from routes.restarts import bp as restarts_bp
    from routes.settings_v2 import bp as settings_v2_bp
    from routes.intent_v2 import bp as intent_v2_bp
    from routes.templates_v2 import bp as templates_v2_bp
    from routes.reads_v2 import bp as reads_v2_bp
    from routes.privileged_v2 import bp as privileged_v2_bp
    from routes.remote_v2 import bp as remote_v2_bp
    from routes.network_v2 import bp as network_v2_bp
    from routes.netbox_v2 import bp as netbox_v2_bp
    from routes.onboard_v2 import bp as onboard_v2_bp
    from routes.adopt_v2 import bp as adopt_v2_bp
    from routes.credential_profiles_v2 import bp as credential_profiles_v2_bp
    from routes.topology_v2 import bp as topology_v2_bp
    from routes.logs_v2 import bp as logs_v2_bp
    from routes.dhcp_v2 import bp as dhcp_v2_bp
    from routes.console_ztp_v2 import bp as console_ztp_v2_bp
    from routes.console_servers_v2 import bp as console_servers_v2_bp
    from routes.oob_onboard_v2 import bp as oob_onboard_v2_bp
    from routes.sdn_v2 import bp as sdn_v2_bp
    from routes.sdn_switches_v2 import bp as sdn_switches_v2_bp
    from routes.sdn_dhcp_v2 import bp as sdn_dhcp_v2_bp
    from routes.sdn_policies_v2 import bp as sdn_policies_v2_bp
    from routes.sdn_hosts_v2 import bp as sdn_hosts_v2_bp
    from routes.ai_feedback_v2 import bp as ai_feedback_v2_bp
    from routes.intent_layers_v2 import bp as intent_layers_v2_bp
    from routes.assistant_v2 import bp as assistant_v2_bp
    from routes.heal_v2 import bp as heal_v2_bp
    from routes.notify_v2 import bp as notify_v2_bp
    from routes.heal_proposal_v2 import bp as heal_proposal_v2_bp
    from routes.ai_classes_v2 import bp as ai_classes_v2_bp
    from routes.sdn_analyse_v2 import bp as sdn_analyse_v2_bp
    # C2838: re-subscribe a lost telemetry stream, from its Needs attention row.
    from routes.resubscribe_v2 import bp as resubscribe_v2_bp
    # One incident's own page (the incident page's board, part B): read-only, for `hi-` ids.
    from routes.incident_v2 import bp as incident_v2_bp
    # The incident page's AI troubleshooting section's controls (board recurring-fixes v2, S4).
    from routes.fixit_v2 import bp as fixit_v2_bp
    # Troubleshooting › Incidents, the incident's own home (board T; provisional, operator
    # review pending): the list and the sidebar's two chips, reads only.
    from routes.incidents_v2 import bp as incidents_v2_bp
    # The plan engine (modules/plan_engine.py): a plan previewed together, approved once.
    from routes.plans_v2 import bp as plans_v2_bp
    # The control strip (C3748), on Incidents, and G6's one-button batch, on Needs attention.
    from routes.control_v2 import bp as control_v2_bp
    # Saved plans (Gate 1b, C3696, C3763): save a verified run as a self-heal script or a
    # reusable action, promote a script, approve a provisional shape.
    from routes.saved_plans_v2 import bp as saved_plans_v2_bp
    # Troubleshooting › Fixes and a fix's own page (C3849 pieces 2 to 4), with Delete… and
    # Restore… on a saved fix.
    from routes.fixes_v2 import bp as fixes_v2_bp
    # Incidents › Self-healing, one control panel (the UX fork's step 9c, board self-healing).
    from routes.self_healing_v2 import bp as self_healing_v2_bp

    for bp in (integrations_bp, identity_bp,
               remote_bp,
               jobs_bp, health_bp,
               operations_bp, attention_bp, breakglass_bp, device_v2_bp, v2_bp, update_bp,
               restarts_bp,
               settings_v2_bp, intent_v2_bp, templates_v2_bp, reads_v2_bp, privileged_v2_bp,
               remote_v2_bp, network_v2_bp, netbox_v2_bp, onboard_v2_bp, adopt_v2_bp,
               credential_profiles_v2_bp, topology_v2_bp, logs_v2_bp,
               dhcp_v2_bp, console_ztp_v2_bp, console_servers_v2_bp, oob_onboard_v2_bp,
               sdn_v2_bp, sdn_switches_v2_bp, ai_feedback_v2_bp, intent_layers_v2_bp, assistant_v2_bp,
               heal_v2_bp, notify_v2_bp, heal_proposal_v2_bp, ai_classes_v2_bp,
               sdn_analyse_v2_bp, sdn_dhcp_v2_bp, sdn_hosts_v2_bp, sdn_policies_v2_bp, resubscribe_v2_bp,
               incident_v2_bp, fixit_v2_bp, incidents_v2_bp, plans_v2_bp, control_v2_bp,
               saved_plans_v2_bp, fixes_v2_bp, self_healing_v2_bp):
        try:
            app.register_blueprint(bp)
            registered.append(bp.name)
        except Exception as exc:              # noqa: BLE001
            log.error("routes: could not register blueprint '%s': %s", bp.name, exc)

    log.info("routes: registered %d blueprint(s): %s",
             len(registered), ", ".join(registered) or "none")
    return registered
