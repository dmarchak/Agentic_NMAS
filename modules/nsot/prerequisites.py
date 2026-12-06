"""A command's prerequisite configurations (C4470; the operator, 2026-12-06: "If a command is
blocked by configurations such as archive, the process should prompt the user letting them know
and give them the option to configure it or cancel the command. If approved, the configuration
should be done automatically.").

**The industry need.** A network engineer's change tool refuses an operation because the device
lacks something the operation depends on (a configuration archive for a timed rollback, a
logging host for a check that reads syslog). Commercial controllers either configure such
prerequisites silently at discovery (outside the change record) or stop with a message, leaving
the engineer to edit the device or the template by hand and try again. Mercury offers the fix
where it refuses: the missing configuration added to the device's committed intent and deployed
through the one deploy pipeline, previewed and approved once, then the refused command is asked
again. Intent holds it, so it never drifts back out.

**The table** (`PREREQUISITES`): one entry per prerequisite configuration, each with its words,
why a command needs it, the intent path that holds it, the one reader of whether intent holds it
and how its value is derived from what the device reports (a measured default, never a
setting). A refusal names its entry by key; the offer is built here for every one of them, so no
command builds its own.

**The offer** (`offer`): THE plan a change to a device's intent is (`interface_actions.
change_plan`: one compare-and-set intent change, then its deploy), drawn by the plan's own card
(`routes/plans_v2.card`) with its preview, its hash, a reason and Approve; Cancel sends nothing.
When committed intent already holds the configuration and the device does not, the plan is the
deploy alone. Reads committed intent and, when the value needs one, one allowlisted read of the
device (`show file systems`); writes nothing and sends nothing.

Members today (the survey, 2026-12-06): Restore intent's archive check
(`restore_intent._archive_gate`) and self-healing's guard 13f (`heal.bounce.archive_refusal`).
"""

import logging
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger(__name__)

#: The archive's file name on the device's default file system, as devices that keep one hold
#: it (measured in their goldens: an IOS-XE router's `bootflash:mercury-arch`, an IOS switch's
#: `flash0:mercury-arch`; tests/test_dampening_and_archive_intent.py).
ARCHIVE_NAME = "mercury-arch"
#: The plan the offer builds (`plan_engine.CHANGE`).
PLAN = "change"


@dataclass(frozen=True)
class Prerequisite:
    key: str
    #: The configuration, as a plan names it ("a configuration archive").
    words: str
    #: What a refusal says the device lacks ("no configuration archive").
    lacks: str
    #: What a command needs it for.
    why: str
    #: Where intent holds it (bulk intent's path).
    path: tuple
    #: The one reader of whether committed intent holds it: the value, or "".
    held: Callable
    #: The allowlisted read its value is derived from, or "" when it needs none.
    read: str
    #: The value from that read's answer: ``(value, why not)``.
    value: Callable


def _archive_held(doc: dict) -> str:
    from modules.heal.bounce import archive_path
    return archive_path(doc)


def _archive_value(answer: str) -> tuple:
    from modules.nsot.restore_intent import file_system
    fs = file_system(answer)
    if not fs:
        return "", ("`show file systems` names no default file system (no line marked `*`), "
                    "so there is nowhere to name for the archive")
    return f"{fs}{ARCHIVE_NAME}", ""


PREREQUISITES = {
    "archive": Prerequisite(
        key="archive", words="a configuration archive", lacks="no configuration archive",
        why=("the device rolls a change back on its own timer if Mercury's session is lost, "
             "which a timed replace and a port bounce rely on"),
        path=("archive", "path"), held=_archive_held, read="show file systems",
        value=_archive_value),
}


def slug(key: str, host: str) -> str:
    """The offer's part of an element id (the plan card's, the fragment's slot): its key and
    the device, each character outside an id's shape a hyphen, at most 60."""
    from modules.interface_actions import key_of
    return key_of(f"{key}-{host}")[:60]


def drawn(network: str, host: str, key: str) -> dict:
    """The offer as a refusal draws it under itself (`_prerequisite_offer.html`'s ``offer``
    state): its words and why, Configure it… and Cancel. Reads nothing; ``{}`` for a key no
    prerequisite has, so a refusal naming one draws no offer."""
    pre = PREREQUISITES.get(key)
    if pre is None:
        return {}
    return {"state": "offer", "key": key, "device": host, "network": network,
            "words": pre.words, "lacks": pre.lacks, "why": pre.why, "slot": slug(key, host)}


def _refused(why: str) -> dict:
    return {"ok": False, "refused": why}


def _show_file_systems(conn) -> str:
    return conn.send_command("show file systems", read_timeout=60, strip_prompt=True,
                             strip_command=True) or ""


#: Each read a prerequisite's value is derived from, sent as its literal text, so every command
#: this module sends is one the one-home scan resolves (tests/test_one_home_per_action.py).
_SENDS = {"show file systems": _show_file_systems}


def _read(device: dict, command: str) -> str:
    from modules.connection import with_temp_connection
    from modules.readonly_commands import refusal

    refused = refusal(command)
    if refused:
        raise ValueError(refused)
    send = _SENDS.get(command)
    if send is None:
        raise ValueError(f"{command!r} is not a read a prerequisite takes")
    return with_temp_connection(device, send)


def offer(network: str, host: str, key: str, *, answer: str = None, reader=None) -> dict:
    """What configuring *key* on *host* is: ``{"ok": True, "key", "words", "why", "value",
    "deploy_only", "params", "plan"}``, *params* THE plan's (`interface_actions.change_plan`),
    or ``{"ok": False, "refused"}`` naming what was compared. *answer* is the prerequisite's
    read already taken (a caller holding it, as Restore's preview does); otherwise it is read
    now through *reader* (``reader(device, command)``, by default one allowlisted read)."""
    from modules import interface_actions as IA
    from modules.nsot import listref
    from modules.nsot.restore_intent import _device

    pre = PREREQUISITES.get(key)
    if pre is None:
        return _refused(f"{key!r} is not a prerequisite Mercury can configure "
                        f"({', '.join(sorted(PREREQUISITES))})")
    if not listref.exists(network):
        return _refused(f"{network!r} is not a network Mercury holds")
    try:
        ref = listref.resolve(network)
    except listref.UnknownList as exc:
        return _refused(str(exc))
    doc, why = IA._committed(ref, host)                  # noqa: SLF001 (the one reader)
    if doc is None:
        return _refused(why)
    out = {"ok": True, "key": key, "words": pre.words, "why": pre.why, "plan": PLAN}
    held = pre.held(doc)
    if held:
        # Intent holds it and the device does not: the deploy alone brings it.
        return dict(out, value=held, deploy_only=True,
                    params={"steps": [{"operation": "intent-deploy",
                                       "params": {"device": host}}]})
    if answer is None and pre.read:
        device = _device(ref.name, host)
        if device is None:
            return _refused(f"{host} is not in {ref.name}'s inventory")
        try:
            answer = (reader or _read)(device, pre.read)
        except Exception as exc:                          # noqa: BLE001 (said, nothing sent)
            return _refused(f"`{pre.read}` on {host} could not be read "
                            f"({type(exc).__name__}: {exc})")
    value, why = pre.value(answer or "")
    if not value:
        return _refused(f"{host}: {why}")
    change = IA._change(list(pre.path[:-1]), doc, pre.path[-1], value)   # noqa: SLF001
    return dict(out, value=value, deploy_only=False, params=IA.change_plan(host, [change]))
