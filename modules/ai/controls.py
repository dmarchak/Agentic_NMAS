"""The AI controls: one registry, and whether each could answer now (PHASE8_PLAN 15.13;
NSOT_GUI_BRIEF section 6, "AI controls"; the operator, 2026-10-25).

**The rule.** Every control that needs AI carries one shared **AI** mark (the macro `mark` in
templates/v2/_ai.html), whose hover names the task, its pinned model and its typical cost per
call (no call has a cap of its own since 7b0bb884: the spending limits govern). When
hosted AI cannot answer (it is off, no key is set, or today's cap is reached), the control is
drawn disabled, its input not fillable, with the reason in place and, for a viewer who may
configure, a link to Settings › Installation › AI, the AI (hosted) card. The provider's workspace
usage limit, once the provider has refused for it (C2084, `provider_limit`), is one more such
state, in the words every AI screen shares; the card's Test stays pressable then, since it is
how an admin tells Mercury the limit was raised. It is never hidden, and
never an error after the fact. The path beside it that needs no AI stays usable (the builder,
the evidence pack, the intent editor, the card's Save, Replace… and Allow).

**This module only reads.** `readiness` asks the same questions as the gateway, in the
gateway's order, before anything would be sent: is hosted AI allowed (`gateway.hosted_allowed`),
is the feature itself on (`pressed.refusal`),
is a key set (presence only: `secrets_store.is_set`, which never decrypts; the key's value is
never read, returned or logged here), and do today's spend plus the task's typical cost fit
the day cap (`calls.spent_usd`, `gateway.caps`). The gateway still decides every call itself
and refuses one that cannot be made; this draws the control so a person is not offered it.

**One registry.** `CONTROLS` names each AI control: its task (a `profiles.TASKS` pin), the
endpoints that reach the gateway when it is pressed, the template that draws it, and the path
beside it that needs no AI. `ALSO_REACHES` names an endpoint that reaches the gateway without
being an AI control of its own, with why. tests/test_ai_controls.py fails on a route that
reaches the gateway and is in neither, and on a template that posts to a registered endpoint
without the mark.
"""
import logging

from modules.money import exact_usd as _usd
from modules.ai import calls, gateway, pressed, profiles, provider_limit

log = logging.getLogger(__name__)

#: Each AI control: its task's pin, the endpoints its press reaches the gateway through, the
#: template that draws it (None while no screen draws it), the screen, and the path beside it
#: that needs no AI and stays usable when hosted AI cannot answer (offline parity).
CONTROLS = {
    "ask_in_words": {
        "task": "nl_query",
        "words": "Ask in words",
        "endpoints": ("v2.history_ask_metrics_words", "v2.history_ask_logs_words"),
        "template": "v2/_history_ask_words.html",
        "screen": "History › Query › Ask your own (metrics and logs)",
        "beside": "the builder: its choices and Ask",
    },
    "explain": {
        "task": "explain",
        "words": "Explain",
        "endpoints": ("v2.monitoring_alert_explain",),
        # Drawn in each pack's card (_evidence_pack.html includes _explain_block.html, which
        # includes it) and as Explain's own answer, with the answer kept with the pack (C1853):
        # above the pack with no answer, and as the answer card's Explain again (board
        # AlertsExplain revised 2026-10-29).
        "template": "v2/_explain_ask.html",
        # A past alert with no pack yet draws it too, disabled beside Build evidence, its mark
        # and reason as ever (Monitoring › Alerts › History, C1808); and the answer card's
        # header carries its mark (_explain.html).
        "also": ("v2/_alert_history.html", "v2/_explain.html"),
        "screen": "Monitoring › Alerts, an alert's card",
        "beside": "the evidence pack",
    },
    # The operator's replan of 2026-11-09, item 4 ("the SDN network's AI uses Haiku"): Explain
    # of a pack carrying an SDN detection is its own task (`explain.feature_for`), so the mark,
    # readiness and cap drawn on that pack's card are this task's, Haiku's.
    "sdn_explain": {
        "task": "sdn_explain",
        "words": "Explain an SDN detection",
        "endpoints": ("v2.monitoring_alert_explain",),
        "template": "v2/_explain_ask.html",
        "also": ("v2/_explain.html",),
        "screen": "Monitoring › Alerts, an SDN detection's alert card",
        "beside": "the evidence pack",
    },
    "ai_card_test": {
        "task": "connection_check",
        "words": "Test (the AI card)",
        "endpoints": ("settings_v2.install_test",),
        "template": "v2/_install_card.html",
        "screen": "Settings › Installation › AI, AI (hosted)",
        "beside": "the card's Save, Replace… and Allow",
    },
    # The same Test's second part (the operator, 2026-11-15): each AI troubleshooting schema
    # sent once on the feature's own model (`connection.compile_check`). No control of its own:
    # it runs inside the Test, whose mark (`ai_card_test`) is the one drawn.
    "ai_card_compile_check": {
        "task": "compile_check",
        "words": "Test (the AI card): each troubleshooting request compiles",
        "endpoints": ("settings_v2.install_test",),
        "template": None,
        "screen": "Settings › Installation › AI, AI (hosted)",
        "beside": "the card's Save, Replace… and Allow",
    },
    "intent_in_words": {
        "task": "intent_patch",
        "words": "An intent change in words",
        "endpoints": ("intent_v2.words",),
        "template": "v2/_intent_words.html",
        "screen": "a device's Configuration tab, Change it in words (board F7)",
        "beside": "the intent editor: Edit",
    },
    "assistant": {
        "task": "assistant",
        "words": "Ask (the toolbar assistant)",
        "endpoints": ("assistant_v2.ask",),
        # Drawn in the assistant's panel, opened from the top bar's Assistant (board P7).
        "template": "v2/_assistant_panel.html",
        # And on a plan's card in the conversation, Ask another model… (board assistant-chat I,
        # 2026-11-29): the same ask, the earlier question asked again on another model.
        "also": ("v2/_plan_card.html",),
        "screen": "the toolbar assistant's panel, on every page (board P7)",
        "beside": "the page, unchanged beside the panel",
    },
    "change_record": {
        "task": "change_record",
        "words": "Draft a change record",
        "endpoints": ("device_v2.deploy_change_record",),
        # Drawn in the deploy preview's Change record part (board CR), and again as the
        # draft's own Draft again (and the stale notice's).
        "template": "v2/_change_record.html",
        "screen": "a device's Deploy preview, Change record (board CR)",
        "beside": "the deploy preview and its Deploy, unchanged by it",
    },
    "sdn_classify": {
        "task": "sdn_classify",
        "words": "Classify (an SDN detection)",
        "endpoints": ("sdn_v2.response_classify",),
        "template": "v2/_sdn_responses.html",
        "screen": "SDN › Responses, a response awaiting a person",
        "beside": "the response's Preview, its hard timeout and Dismiss with this reason",
    },
    # Lab 9 B1 (board I of docs/boards/lab9-sdn.html): Analyse this network, one recorded,
    # capped call over the network's latest collected snapshot (modules/sdn/analyst.py).
    "sdn_analyse": {
        "task": "sdn_analyse",
        "words": "Analyse this network (SDN)",
        "endpoints": ("sdn_analyse_v2.ask",),
        "template": "v2/_sdn_analyse.html",
        # And on each kept snapshot's row (C4400).
        "also": ("v2/_sdn_snapshots.html",),
        "screen": "SDN › Flows, Analyse this network (board I)",
        "beside": "the collection's Collect now, the planted-issue sheet and its download, and "
                  "the flow tables below",
    },
    # Lab 9 Objective B2 (board lab9-sdn E): the intent controller's words box. Its answer is
    # checked in code before any flow is shown; Mercury's own question back (which host a word
    # means) continues the same draft with the same mark.
    "sdn_policy": {
        "task": "sdn_policy",
        "words": "Draft an SDN policy from words",
        "endpoints": ("sdn_policies_v2.draft",),
        "template": "v2/_sdn_policies.html",
        "also": ("v2/_sdn_policy_answer.html",),
        "screen": "SDN › Policies, Describe a policy",
        "beside": "SDN › Flows' Add on a switch, a flow typed by hand through the same core",
    },
    # Lab 9 B4 (board I's alternative): Analyse with the trace tool, the same snapshot through
    # the read loop, at most two recorded, capped calls (modules/ai/sdn_analyst_tools.py).
    "sdn_analyse_tools": {
        "task": "sdn_analyse_tools",
        "words": "Analyse with the trace tool (SDN)",
        "endpoints": ("sdn_analyse_v2.ask_tools",),
        "template": "v2/_sdn_analyse_tools.html",
        "also": ("v2/_sdn_snapshots.html",),
        "screen": "SDN › Flows, Analyse this network (board I), its trace-tool alternative",
        "beside": "Analyse this network, the collection's Collect now, the planted-issue sheet "
                  "and its download, and the flow tables below",
    },
    # Board H, H8: a background feature, never a press: a person asks by Start AI
    # troubleshooting on the incident's page (C2487). Needs attention's can't-fix row and the
    # notice draw what it kept.
    "heal_analysis": {
        "task": "heal_analysis",
        "words": "Analyse what self-healing could not fix",
        "endpoints": (),
        "template": None,
        "screen": "Needs attention, a can't-fix row's AI analysis block; the can't-fix notice",
        "beside": "Mercury's facts on the row and in the notice (detected, steps tried, "
                  "results), drawn with or without it",
    },
    # AI troubleshooting on an incident's page (the fix-it plan's S5; the operator's R1,
    # 2026-11-14): Start AI troubleshooting, Ask the AI again after a denial, and Modify, one
    # person's press each, one investigation (at most two calls), under the per-incident cap.
    "fixit_troubleshoot": {
        "task": "fixit_troubleshoot",
        "words": "Start AI troubleshooting",
        "endpoints": ("fixit_v2.start", "fixit_v2.ask_again", "fixit_v2.modify"),
        "template": "v2/_fixit_section.html",
        "screen": "An incident's page, its bottom line and Fixing it",
        "beside": "the incident's bottom line, Approve and Deny on a proposal, and Hand over",
    },
}

#: Endpoints that reach the gateway without being an AI control of their own, each with why.
ALSO_REACHES = {
    "sdn_v2.loop_set": (
        "Start runs the SDN loop's job (PHASE8_PLAN 17.1 S10), whose classify step is a "
        "BACKGROUND call on each detection that fires (modules/sdn/loop.py), never a press: the "
        "gateway refuses it, records the refusal and sends nothing unless an admin turned the "
        "feature sdn_classify on for the network in Settings › AI, after its estimate, and it "
        "is within its caps (PHASE8_PLAN 18.3). Start and Stop themselves need no AI and stay "
        "usable; the person's own Classify is the sdn_classify control"),
    "settings_v2.install_replace": (
        "Replace… stores the AI card's key, then runs the card's Test "
        "(installation_settings.replace_secret, the irreversible tier); Replace… itself needs "
        "no AI and stays usable, since it is how a key is set. Its Test's refusal after the "
        "fact while hosted AI is off is C1678"),
    "settings_v2.ai_ts_level": (
        "AI troubleshooting's one control (Gate 2, C3769), on Settings › AI and the control "
        "strip, set to Automatic starts each open incident listed beside it (C3732), each as "
        "its own job under the person's trigger, within the per-incident cap, the feature's "
        "day and month caps and the overall day cap (C3745); setting the level itself needs "
        "no AI and stays usable, since it is how AI troubleshooting is turned on or off, and "
        "with hosted AI off the listed ones start nothing and their cards say why"),
}

#: Where a viewer who may configure fixes it: the AI (hosted) card.
CARD_ANCHOR = "card-ai"
#: That card's template, where its own Test is drawn (`ai_card_test`).
AI_CARD_TEMPLATE = "v2/_install_card.html"


def _hosted() -> dict:
    return gateway.hosted_allowed()


def _key_set() -> bool:
    """Whether the gateway's key is stored: presence only, never decrypted or read."""
    from modules.secrets_store import is_set
    return is_set("anthropic_api_key")


def _spent(day: str) -> dict:
    return calls.spent_usd(day)


def _limit():
    """The provider's workspace usage limit while it is held (`provider_limit.holding`)."""
    return provider_limit.holding()


def _today() -> str:
    # The gateway's day: its one home (calls.today, the stated boundary's midnight).
    return calls.today()


def mark_title(task: str) -> str:
    """The mark's hover: the task, its pinned model and its measured typical cost per call (no
    call has a cap of its own: the operator, 2026-11-16)."""
    pin = profiles.task(task)
    model = profiles.profile(pin["model"])
    return (f"AI: {pin['words']}. Pinned model: {model['words']} ({pin['model']}). "
            f"About {_usd(profiles.cap_per_call(task))} a call "
            f"({profiles.PER_CALL_LABEL}); the spending limits stop it.")


def readiness(task: str, today: str = None, spent=None) -> dict:
    """``{"ready", "kind", "reason", "task", "task_words", "model", "model_words",
    "per_call", "per_day", "title"}``: whether a call of *task* could be made now, and if
    not, why in words. *kind* is "" when ready, else "ai_off", "feature_off" (an admin turned
    this feature off, `pressed.refusal`), "no_key", "workspace_limit"
    (the provider's workspace usage limit held, C2084: *unavailable* is
    `provider_limit.said`'s, which the reason's macro draws, the moment in the viewer's time
    and in UTC; never for the AI card's Test, `provider_limit.RECHECKS`), "unreadable" or
    "day_cap" (the gateway's order). *spent* reads a UTC day's spend (the record's, unless a
    caller shares one read). A task no pin names raises KeyError."""
    pin = profiles.task(task)
    model = profiles.profile(pin["model"])
    cap = gateway.caps(task)
    out = {"task": task, "task_words": pin["words"], "model": pin["model"],
           "model_words": model["words"], "per_call": cap["per_call"],
           "per_day": cap["per_day"], "title": mark_title(task), "ready": False,
           "kind": "", "reason": ""}
    if not _hosted().get("allowed"):
        return dict(out, kind="ai_off", reason="hosted AI is off: a person who may configure "
                    "allows it, with a recorded reason, on the AI (hosted) card")
    off = pressed.refusal(task)
    if off:
        return dict(out, kind="feature_off", reason=off)
    if not _key_set():
        return dict(out, kind="no_key", reason="no Anthropic API key is set: a person types "
                    "it on the AI (hosted) card")
    # The provider's workspace usage limit (C2084), in the gateway's order and words; the AI
    # card's Test stays pressable, since it is how an admin tells Mercury the limit was raised.
    hold = _limit() if task not in provider_limit.RECHECKS else None
    if hold:
        said = provider_limit.said(hold)
        return dict(out, kind=provider_limit.KIND, reason=said["words"], unavailable=said)
    spent =(spent or _spent)(today or _today())
    if spent.get("state") == "unreadable":
        return dict(out, kind="unreadable", reason="the record of AI calls cannot be read "
                    f"({spent.get('error') or 'no reason given'}), so today's spend is unknown")
    usd = float(spent.get("usd") or 0.0)
    if cap["per_day"] is not None and usd + cap["per_call"] > cap["per_day"]:
        # When the day starts again is drawn by the reason's macro from `resets` (calls'
        # one answer), in the viewer's time and in UTC.
        return dict(out, kind="day_cap", spent=usd, resets=calls.reset_info(),
                    reason=f"today's AI spend {_usd(usd)} plus this task's typical cost per "
                           f"call {_usd(cap['per_call'])} is over the day cap "
                           f"{_usd(cap['per_day'])}")
    return dict(out, ready=True, spent=usd)


def cap_state() -> dict:
    """``{"day_cap": <US dollars> | None, "no_cap": bool}``: the installation's day cap as the
    gateway reads it (`gateway.day_cap`, its one home). ``no_cap`` is True while an admin has
    chosen no cap (the key stored as null): the one answer the toolbar's spend chip reads to
    say "no cap" for as long as it is set (the operator, 2026-10-27; the chip is not built
    yet, and its label lands with it)."""
    per_day = gateway.day_cap()
    return {"day_cap": per_day, "no_cap": per_day is None}


def _may_configure() -> bool:
    """Whether the viewer may configure: the gate `configure` asks, for the viewer drawn."""
    from modules import identity
    try:
        return bool(identity.may(identity.viewer(), "configure")[0])
    except Exception as exc:                                    # noqa: BLE001
        log.warning("ai controls: could not ask whether the viewer may configure (%s)",
                    type(exc).__name__)
        return False


def control(name: str) -> dict:
    """One registered control as a template draws it (the Jinja global `ai_control`): its
    registry entry, its task's readiness, whether the viewer may configure, and the AI card's
    address. Asked once per request and control (the spend is read once per request)."""
    from flask import g, has_request_context, url_for

    entry = CONTROLS[name]
    in_request = has_request_context()
    once = None
    if in_request:
        cache = g.setdefault("nmas_ai_controls", {})
        if name in cache:
            return cache[name]
        days = g.setdefault("nmas_ai_spent", {})

        def once(day):
            if day not in days:
                days[day] = _spent(day)
            return days[day]
    out = dict(entry, name=name, **readiness(entry["task"], spent=once))
    out["may_configure"] = _may_configure() if in_request else False
    out["settings_url"] = (url_for("settings_v2.installation", tab="ai")
                           + "#" + (pressed.CARD_ANCHOR if out["kind"] == "feature_off"
                                    else CARD_ANCHOR)) if in_request else ""
    # A control drawn in the AI card itself (its Test) is in the card that link opens, so its
    # reason draws no link to itself (C2154).
    out["in_its_card"] = (entry.get("template") == AI_CARD_TEMPLATE
                          and out["kind"] != "feature_off")
    if in_request:
        cache[name] = out
    return out
