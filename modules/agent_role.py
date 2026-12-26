"""The agent's role (C3597, the operator, 2026-11-14): "the agent identity may read every page
of every network but change only the Sandbox network; any write on another network is
refused and recorded, whatever it presses."

**Who the agent is** is declared, never guessed: `agent_identities` lists the identities
(a person's verified identity, or a service token's id) that act as the agent, and
`agent_network` names the one network the agent changes. Both are installation settings,
drawn read-only on Settings › Installation › Access and identity and set in the
installation's settings file, as every other gate setting is: a session must never widen the
check it came through. Empty (the default), nobody is the agent and nothing here runs.

**What it may change** is a declared set (`AGENT_MAY`), each endpoint read for what it writes:
a device's operations, committing its intent, onboarding a device, the template library's
edits, the topology's positions and expectations, a planned restart and acknowledging a row.
Outside it the agent is refused on every network, whatever its kind:
revealing a configuration or a secret (the agent reads configurations masked only), a
credential's rotation or re-key, an AI feature or self-healing's mode and policy (spend and
standing decisions are an admin's), an integration's settings (they take secrets), a code
repository, the installation's own settings, deleting a network, approving a template.

**Where it may change it**: every network the request names (its address's ``list``,
``list_name`` or ``network``, its path's, its form's and its JSON body's) must be the agent's
network, and it must name at least one. A v2 page names its network on every request
(`routes/page_network`), so a write from the agent's own pages passes, and a request naming
none, or two, is refused: fail closed, never a network guessed.

A refusal names both networks (or the endpoint outside the set), changes nothing, and is
recorded in the installation's settings record (`installation_settings._record`, kind
``agent_refused``), which History draws.

**Where it runs**: in `route_gates.enforce`, after a write's identity gate has passed. A
request the gate table declares as writing nothing that needs an identity (``NOT_DEVICE``:
previews, checks and reads sent as a POST, held to that by `TestNoPreviewWritesTheStore`) is
anyone's, and so the agent's too; every identity-gated write meets this check.
"""

import logging

log = logging.getLogger(__name__)

#: The endpoints the agent may press on its own network, each with what it changes there.
#: Anything not here is refused to the agent on every network (see the module's docstring).
AGENT_MAY = {
    "device_v2.capture_confirm": "records a device's running configuration as its golden",
    "device_v2.deploy_change_record": "records a deploy's change number",
    "device_v2.deploy_confirm": "deploys a device's intent",
    "device_v2.fault_drill_declare": "declares a fault drill",
    "device_v2.fault_drill_end": "ends a fault drill",
    "device_v2.keep_confirm": "keeps a device's change as its intent",
    "device_v2.persist_confirm": "saves a device's running configuration to its startup",
    "device_v2.reload_confirm": "reloads a device",
    "device_v2.reload_verify": "verifies a reloaded device",
    "device_v2.restore_confirm": "restores a device's golden",
    "device_v2.restore_intent_confirm": "restores a device to its intent",
    "device_v2.retire_confirm": "retires a device",
    "device_v2.retry_confirm": "authorises a blocked change's retry",
    "device_v2.revert_confirm": "reverts a device's change",
    "device_v2.seed_confirm": "seeds a device's intent",
    "intent_v2.commit": "commits a device's intent",
    "onboard_v2.create": "creates a device to onboard",
    "onboard_v2.verify": "verifies an onboarded device",
    "onboard_v2.abandon": "abandons an onboarding",
    "templates_v2.bindings_apply": "binds the network's templates",
    "templates_v2.edit_commit": "commits a template's edit",
    "templates_v2.seed": "seeds the network's template library",
    "topology_v2.positions_save": "saves the topology's positions",
    "topology_v2.positions_reset": "resets the topology's positions",
    "topology_v2.expected_declare": "declares an expected link",
    "topology_v2.expected_withdraw": "withdraws an expected link",
    "restarts.planned": "declares a planned-restart window",
    "attention.acknowledge": "acknowledges a Needs attention row",
}

#: Where a request names a network: each source's keys.
QUERY_KEYS = ("list", "list_name", "network")
PATH_KEYS = ("list", "list_name", "network")
FORM_KEYS = ("list", "list_name", "network")
#: The installation record's kind for a refusal (History words it).
RECORD_KIND = "agent_refused"


def identities() -> list:
    """The identities declared as the agent's (`agent_identities`), each stripped, lower case."""
    from modules.settings_schema import get_setting
    got = get_setting("agent_identities", []) or []
    return [str(i).strip().lower() for i in got if str(i).strip()]


def network() -> str:
    """The network the agent changes (`agent_network`), or ``""``: then it changes nothing."""
    from modules.settings_schema import get_setting
    return str(get_setting("agent_network", "") or "").strip()


def is_agent(ident) -> bool:
    """Whether *ident* (an `Identity`) acts as the agent: its actor, or its service token's id,
    is declared in `agent_identities`."""
    declared = identities()
    if not declared or ident is None:
        return False
    names = {str(getattr(ident, "actor", "") or "").strip().lower(),
             str(getattr(ident, "service_id", "") or "").strip().lower()}
    return bool((names - {""}) & set(declared))


def networks_named(req) -> list:
    """Every network name *req* carries, each once, in the order its sources are read: the
    address's, the path's, the form's and the JSON body's."""
    out = []
    values = [req.args.get(k) for k in QUERY_KEYS]
    values += [(req.view_args or {}).get(k) for k in PATH_KEYS]
    values += [req.form.get(k) for k in FORM_KEYS]
    body = req.get_json(silent=True) if req.is_json else None
    if isinstance(body, dict):
        values += [body.get(k) for k in FORM_KEYS]
    for value in values:
        value = str(value or "").strip() if not isinstance(value, (dict, list)) else ""
        if value and value not in out:
            out.append(value)
    return out


def _canonical(name: str) -> str:
    """*name*'s network as `listref` resolves it (a display name or its slug), or ``""`` for a
    name no network has."""
    from modules.nsot import listref

    try:
        return listref.resolve(name).name if listref.exists(name) else ""
    except listref.UnknownList:
        return ""


def refusal(endpoint: str, req) -> str:
    """``""`` when the agent may make this write, else why not, naming what it compared: the
    endpoint against `AGENT_MAY`, then each network the request names against the agent's."""
    own = network()
    if endpoint not in AGENT_MAY:
        return (f"the agent may not press {endpoint} on any network: its role changes only "
                f"{own or 'no network'}, through a device's operations, its intent, "
                "onboarding, the template library and the topology (modules/agent_role.py "
                "AGENT_MAY)")
    if not own:
        return ("no network is declared as the agent's (agent_network is empty), so the agent "
                "changes nothing")
    mine = _canonical(own)
    named = networks_named(req)
    if not named:
        return (f"this request names no network, and the agent changes only {own}: a write "
                "whose network cannot be read is refused")
    other = [n for n in named if not mine or _canonical(n) != mine]
    if other:
        return (f"this request names {', '.join(repr(n) for n in other)}, and the agent "
                f"changes only {own!r}")
    return ""


def check(endpoint: str, req, ident) -> dict:
    """``None``, or the refusal for *ident* acting as the agent on *endpoint*: recorded in the
    installation's settings record before it is answered."""
    if not is_agent(ident):
        return None
    why = refusal(endpoint, req)
    if not why:
        return None
    from modules import identity
    from modules import installation_settings as IS

    entry = IS._record({"kind": RECORD_KIND, "card": "access",
                        "actor": getattr(ident, "actor", ""),
                        "actor_verified": identity.verification_of(ident),
                        "fields": [endpoint], "networks": networks_named(req), "reason": why})
    log.info("agent_role: refused %s for %s: %s", endpoint, getattr(ident, "actor", ""), why)
    words = (f"Refused: {getattr(ident, 'actor', '')} acts as the agent, and {why}. "
             "Nothing was changed")
    words += "; the refusal is recorded." if entry.get("recorded") else (
        f"; the refusal could not be recorded ({entry.get('record_error', '')}).")
    return {"ok": False, "outcome": "agent_refused", "error": words}
