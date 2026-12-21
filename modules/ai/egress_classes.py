"""What a feature may send off the host, by class (PHASE8_PLAN 15.11): allowed, topology,
configuration, never. The gateway's egress mask (`redact.egress_payload`) covers every byte
sent, whatever its class; this module decides which classes a feature puts in the request at
all, before the gateway is asked.

**The topology class** (the operator's egress ruling, 2026-10-25): the network context model's
slice (modules/network_model.py): devices, roles, sites, platforms, links with their subnets,
expected and observed adjacencies; no configuration line, no secret. **On by default** wherever
hosted AI is on; an admin turns it off per network with the network setting
`ai_topology_class` (scope `network`, a group of one; false is off). A setting that cannot be
read is off: what leaves the host is decided closed, never open.

**The device state class** (the operator, N20; HEAL_TO_INTENT 19.5, H28): the answers to the AI
read set's show commands, operational state and never configuration, masked, a secret-shaped
line dropped whole (`read_loop`). **Off by default on every network**, and each network's own
(`settings_scope.OWN_ONLY`: Default's must not turn it on for every network that inherits).
An admin (a verified person; Mercury holds no roles yet, so every verified person is one)
turns it on for one network with a reason of at least three words (`turn_on_device_state`),
written with who, how verified, when and why (`ai_device_state_on`) and recorded in the
network's settings record; off is one press, no confirm, effective at once
(`turn_off_device_state`), recorded too. **Fails closed** (`device_state_allowed`): on only when
the switch is true AND the record of who turned it on, with a reason, is in force; a hand edit
of the switch alone, an unreadable setting, or a classification marking is off. Written only
here (`settings_scope.CARDLESS`); drawn on the network's Settings › Network tab, "What AI may
send" (board H, artboard N).

**A classification marking forces AI off whatever the class settings say** (13.1). No marking
exists yet (planned, C1720, a public-release blocker): `classification_marking` is the
named seam every class decision asks first, and it answers "" (unmarked) until the marking is
built. Explain asks it before anything else and sends nothing for a marked network.
"""
import logging

log = logging.getLogger(__name__)

TOPOLOGY_SETTING = "ai_topology_class"


def classification_marking(network: str) -> str:
    """The network's classification marking, or "" when it carries none. A NO-OP SEAM: no
    marking is stored anywhere yet, so every network reads as unmarked. When the marking is
    built, it answers here and every feature asking (Explain today) refuses to send anything."""
    del network
    return ""


def topology_allowed(network: str) -> dict:
    """``{"allowed": bool, "why": str}``: whether a call about *network* may carry the
    topology class. Off when the network carries a classification marking, when an admin turned
    the class off for it, or when its setting cannot be read; on otherwise (the default)."""
    from modules import list_settings

    if not network:
        return {"allowed": False, "why": "no one network is named, so no network model is read"}
    marked = classification_marking(network)
    if marked:
        return {"allowed": False, "why": f"{network} carries the classification marking "
                f"{marked!r}, which forces AI off"}
    try:
        value = list_settings.value(network, TOPOLOGY_SETTING, True)
    except Exception as exc:                            # noqa: BLE001 (closed, and said)
        log.warning("egress: %s's %s could not be read (%s); the topology class is off",
                    network, TOPOLOGY_SETTING, exc)
        return {"allowed": False, "why": f"{network}'s {TOPOLOGY_SETTING} could not be read "
                f"({type(exc).__name__}), so the topology class is off"}
    if value is not True:
        return {"allowed": False, "why": f"the topology class is off for {network} "
                f"({TOPOLOGY_SETTING}, an admin's setting)"}
    return {"allowed": True, "why": ""}


# ── The device state class (N20, H28) ───────────────────────────────────────────────────────

DEVICE_STATE_SETTING = "ai_device_state_class"
DEVICE_STATE_ON = "ai_device_state_on"
DEVICE_STATE_GROUP = "ai_device_state"
#: A reason to turn it on: at least this many words (board N: "at least three words", the
#: dangerous lines' and Show commands' rule).
REASON_WORDS = 3
#: The record kinds written in the network's settings record.
ON_KIND, OFF_KIND = "ai_device_state_on", "ai_device_state_off"
LOCK_NAME = ".ai_device_state.lock"
#: What turning it off does, said in its answer.
OFF_EFFECT = ("no read answer leaves the host for this network from now on: the AI analysis's "
              "reads are not asked, and its first pass is the whole analysis")

# ── The configuration class (C4431) ──────────────────────────────────────────────────────────
#
# The operator, 2026-12-01: "Ultimately couldn't nearly everything be done just by editing and
# deploying intent and using show commands". The model cannot change what it cannot see: the
# golden (Mercury's committed capture) and `show_config`'s forms go out under this class,
# every line the egress mask changes dropped whole (`read_loop`). Turned on and off exactly as
# device state is (one path, `turn_on`/`turn_off`): off by default, each network's own, on by
# an admin with a reason, recorded; off is one press. The classification marking (C1720) is
# the same no-op seam every class asks first.
CONFIGURATION_SETTING = "ai_configuration_class"
CONFIGURATION_ON = "ai_configuration_on"
CONFIGURATION_GROUP = "ai_configuration"

#: The classes a person turns on with a reason: each one's switch, its record, its group, its
#: record kinds, its lock, its words, and what turning it off does.
PERSON_CLASSES = {
    "device_state": {
        "setting": DEVICE_STATE_SETTING, "on": DEVICE_STATE_ON, "group": DEVICE_STATE_GROUP,
        "kinds": (ON_KIND, OFF_KIND), "lock": LOCK_NAME, "words": "device state",
        "off_effect": OFF_EFFECT},
    "configuration": {
        "setting": CONFIGURATION_SETTING, "on": CONFIGURATION_ON, "group": CONFIGURATION_GROUP,
        "kinds": ("ai_configuration_on", "ai_configuration_off"),
        "lock": ".ai_configuration.lock", "words": "configuration",
        "off_effect": ("no configuration line leaves the host for this network from now on: "
                       "the golden and show_config's reads are refused, naming the class")},
}


class DeviceStateRefused(ValueError):
    """A person class was not changed; the words say why, naming both operands."""


#: The same refusal, named for every person class.
ClassRefused = DeviceStateRefused


def _spec(cls: str) -> dict:
    if cls not in PERSON_CLASSES:
        raise ClassRefused(f"{cls!r} is not a class a person turns on "
                           f"({', '.join(sorted(PERSON_CLASSES))})")
    return PERSON_CLASSES[cls]


def _lock(network: str, cls: str = "device_state"):
    import os

    from modules.config import list_data_path
    from modules.filestore import PathLock

    name = _spec(cls)["lock"]
    return PathLock(lambda: os.path.join(list_data_path(network), name))


def _iso(epoch: float) -> str:
    import time

    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def class_state(network: str, cls: str = "device_state") -> dict:
    """A person class's stored state for *network*: ``{"state": "on"|"off"|"unreadable",
    "switch", "on_record", "why"}``. ``on`` only when the switch is true and the record of who
    turned it on, with a reason, is in force; anything else is off (fails closed)."""
    from modules import list_settings

    spec = _spec(cls)
    setting, on_key = spec["setting"], spec["on"]
    if not network:
        return {"state": "unreadable", "switch": False, "on_record": {},
                "why": "no one network is named"}
    try:
        switch = list_settings.value(network, setting, False)
        record = list_settings.value(network, on_key, {}) or {}
    except Exception as exc:                            # noqa: BLE001 (closed, and said)
        log.warning("egress: %s's %s could not be read (%s); the %s class is off",
                    network, setting, exc, spec["words"])
        return {"state": "unreadable", "switch": False, "on_record": {}, "why": (
            f"{network}'s {setting} could not be read ({type(exc).__name__}), "
            "so it is off")}
    record = record if isinstance(record, dict) else {}
    if switch is not True:
        return {"state": "off", "switch": False, "on_record": {}, "why": (
            f"off by default, and no admin has turned it on ({setting} is "
            f"{_shown(switch)})")}
    if not (record.get("by") and len(str(record.get("reason") or "").split()) >= REASON_WORDS):
        return {"state": "off", "switch": True, "on_record": record, "why": (
            f"{setting} is true, but {on_key} names "
            f"{'a reason of fewer than three words' if record.get('by') else 'no one'}, so the "
            "switch is not in force: an admin turns it on from Settings with a reason")}
    return {"state": "on", "switch": True, "on_record": record, "why": ""}


def device_state(network: str) -> dict:
    """The device state class's stored state (`class_state`)."""
    return class_state(network, "device_state")


def _shown(value) -> str:
    return "false" if value is False else ("unset" if value is None else repr(value))


def class_allowed(network: str, cls: str) -> dict:
    """``{"allowed": bool, "why": str}``: whether a call about *network* may carry person
    class *cls*. Off when the network carries a classification marking, by default, when an
    admin turned it off, when the switch is on with no record of who turned it on and why, or
    when its setting cannot be read."""
    if not network:
        return {"allowed": False, "why": "no one network is named, so no device is read"}
    marked = classification_marking(network)
    if marked:
        return {"allowed": False, "why": f"{network} carries the classification marking "
                f"{marked!r}, which forces AI off"}
    got = class_state(network, cls)
    return {"allowed": got["state"] == "on", "why": got["why"]}


def device_state_allowed(network: str) -> dict:
    """The device state class (the AI read set's answers): `class_allowed`."""
    return class_allowed(network, "device_state")


def configuration_allowed(network: str) -> dict:
    """The configuration class (the golden, `show_config`'s forms; C4431): `class_allowed`."""
    return class_allowed(network, "configuration")


def sdn_state_allowed(network: str) -> dict:
    """``{"allowed": bool, "why": str}``: whether a call about *network* may carry an SDN
    switch's state, its flows and port rates, with the switches, hosts and bindings they are
    read around (C2493). Flows and port rates are device state (the operator's D2 (a),
    2026-11-04: SDN state is device state), and they went out under the topology class alone,
    whose definition holds no flows, so a network with device state off still sent them. The
    switches and hosts they are drawn around are the topology class. Both must be on: the
    topology class first (its own why), then device state (its why, the class named)."""
    topo = topology_allowed(network)
    if not topo["allowed"]:
        return {"allowed": False, "why": topo["why"]}
    state = device_state_allowed(network)
    if not state["allowed"]:
        return {"allowed": False, "why": f"the device state class is off: {state['why']}"}
    return {"allowed": True, "why": ""}


def _person(actor: str, actor_verified: str, person: bool, what: str) -> None:
    if not actor or actor_verified in ("", "none") or not person:
        raise DeviceStateRefused(
            f"{what} is an admin's decision, made by a verified person, and this request is "
            f"not one (actor {actor or 'none'}, verified {actor_verified or 'none'})")


def turn_on(network: str, reason: str, *, actor: str, actor_verified: str, person: bool,
            cls: str = "device_state", now: float = None) -> dict:
    """Turn person class *cls* on for *network*, as a verified person with a reason, recorded
    with who, how verified, when and why. ``{"ok", "network", "at", "recorded",
    "record_error", "nothing", "words"}``; raises `ClassRefused` with nothing written."""
    import time

    from modules import list_settings as L

    spec = _spec(cls)
    words = spec["words"]
    _person(actor, actor_verified, person, f"turning the {words} class on")
    reason = " ".join((reason or "").split())
    if len(reason.split()) < REASON_WORDS:
        raise ClassRefused(
            f"a reason of at least {REASON_WORDS} words turns {words} on, and the reason "
            f"given has {len(reason.split())}; nothing was changed")
    if not network:
        raise ClassRefused(f"{words} is turned on for one network, and none was named")
    marked = classification_marking(network)
    if marked:
        raise ClassRefused(f"{network} carries the classification marking {marked!r}, "
                           "which forces every AI class off; nothing was changed")
    now = time.time() if now is None else now
    with _lock(network, cls):
        before = class_state(network, cls)
        if before["state"] == "unreadable":
            raise ClassRefused(f"not turned on: {before['why']}")
        if before["state"] == "on":
            r = before["on_record"]
            return {"ok": True, "network": network, "nothing": True, "at": r.get("at", ""),
                    "recorded": False, "record_error": "",
                    "words": f"{words.capitalize()} is already on for {network}, turned on by "
                             f"{r.get('by')} at {r.get('at')}"}
        on = {"by": actor, "actor_verified": actor_verified, "at": _iso(now), "reason": reason}
        got = L.write(network, {spec["setting"]: True, spec["on"]: on}, actor=actor)
        if not got.get("ok"):
            raise ClassRefused(f"not turned on: {got.get('error')}")
    entry = L._record(network, {"kind": spec["kinds"][0], "group": spec["group"],
                                "written": [spec["setting"], spec["on"]],
                                "reason": reason, "actor": actor,
                                "actor_verified": actor_verified})
    log.info("egress: %s turned the %s class on for %s", actor, words, network)
    return {"ok": True, "network": network, "nothing": False, "at": on["at"],
            "recorded": entry.get("recorded", False),
            "record_error": entry.get("record_error", ""),
            "words": f"{words.capitalize()} turned on for {network} by {actor}"}


def turn_off(network: str, *, actor: str, actor_verified: str, person: bool,
             cls: str = "device_state", now: float = None) -> dict:
    """Person class *cls* off for *network* at once: one press, no confirm, recorded with who
    and when. Off already writes nothing and says so."""
    import time

    from modules import list_settings as L

    spec = _spec(cls)
    words = spec["words"]
    _person(actor, actor_verified, person, f"turning the {words} class off")
    if not network:
        raise ClassRefused(f"{words} is turned off for one network, and none was named")
    now = time.time() if now is None else now
    with _lock(network, cls):
        before = class_state(network, cls)
        if not before["switch"] and before["state"] != "unreadable":
            return {"ok": True, "network": network, "nothing": True, "at": _iso(now),
                    "recorded": False, "record_error": "",
                    "words": f"{words.capitalize()} is already off for {network}"}
        got = L.write(network, {spec["setting"]: False, spec["on"]: {}}, actor=actor)
        if not got.get("ok"):
            raise ClassRefused(f"not turned off: {got.get('error')}")
    entry = L._record(network, {"kind": spec["kinds"][1], "group": spec["group"],
                                "written": [spec["setting"], spec["on"]],
                                "before": before["on_record"], "actor": actor,
                                "actor_verified": actor_verified})
    log.info("egress: %s turned the %s class off for %s", actor, words, network)
    return {"ok": True, "network": network, "nothing": False, "at": _iso(now),
            "recorded": entry.get("recorded", False),
            "record_error": entry.get("record_error", ""),
            "words": f"{words.capitalize()} turned off for {network} by {actor}: "
                     f"{spec['off_effect']}"}


def turn_on_device_state(network: str, reason: str, *, actor: str, actor_verified: str,
                         person: bool, now: float = None) -> dict:
    """The device state class on (`turn_on`)."""
    return turn_on(network, reason, actor=actor, actor_verified=actor_verified, person=person,
                   cls="device_state", now=now)


def turn_off_device_state(network: str, *, actor: str, actor_verified: str, person: bool,
                          now: float = None) -> dict:
    """The device state class off (`turn_off`)."""
    return turn_off(network, actor=actor, actor_verified=actor_verified, person=person,
                    cls="device_state", now=now)


def _person_row(network: str, cls: str, marked: str, name: str, what: str) -> dict:
    """A person class's row of the card: its state, who turned it on and why, its settings."""
    spec = _spec(cls)
    st = class_state(network, cls)
    words = {"on": "on", "off": "off", "unreadable": "off: cannot be read"}[st["state"]]
    on = st["on_record"] if st["state"] == "on" else {}
    return {"key": cls, "name": name, "what": what,
            "state": "ok" if st["state"] == "on" and not marked else "muted",
            "words": "off: the classification marking" if marked else words,
            "detail": (f"turned on by {on.get('by')} at {on.get('at')}: “{on.get('reason')}”"
                       if on else st["why"]),
            "settings": (spec["setting"], spec["on"]), "person": True,
            "on": st["state"] == "on", "words_of": spec["words"]}


def classes_view(network: str) -> dict:
    """Board N's "What AI may send" card for *network*: ``{"network", "marked", "rows"}``,
    each row ``{"key", "name", "what", "state", "words", "detail", "settings"}`` in the board's
    order, ``settings`` the keys the row draws (each drawn with its description); a person
    class's row also says whether it is ``on`` (its Turn on… or Turn off)."""
    marked = classification_marking(network)
    topo = topology_allowed(network)
    ds = _person_row(network, "device_state", marked, "Device state",
                     "answers to the AI read set's show commands (state, not configuration), "
                     "masked, a secret-shaped line dropped whole")
    cf = _person_row(network, "configuration", marked, "Configuration",
                     "the device's golden and show running-config's forms, masked, a "
                     "secret-shaped line dropped whole")
    return {"marked": marked,
            "rows": [
                {"key": "allowed", "name": "Allowed",
                 "what": "alert labels, metric series, masked log lines, intent diffs",
                 "state": "ok", "words": "on where AI is on", "detail": "", "settings": ()},
                {"key": "topology", "name": "Topology",
                 "what": "the network model's slice: devices, links, adjacencies",
                 "state": "ok" if topo["allowed"] else "muted",
                 "words": "on" if topo["allowed"] else "off", "detail": topo["why"],
                 "settings": (TOPOLOGY_SETTING,)},
                ds, cf]}
