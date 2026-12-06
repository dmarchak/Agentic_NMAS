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

**Across devices** (`offer_many`, C4471; the operator, 2026-12-06: "The coverage profile should
include recommended configurations like archive, syslog, etc, and give users a 1 button click
option to add them to intent and deploy."). The industry need: engineers keep a baseline of
configuration every device should hold and audit for it; compliance tools (a controller's
compliance reports, a configuration manager's policies) find the devices that lack it, then
the remediation is a separate script or template push, outside the source of truth, so it
drifts back out. Mercury counts a recommended entry from Coverage's same reading of the
goldens (`standing`), and one press builds ONE plan from each lacking device's own offer: its
intent gains it, then it is deployed, approved once by the plan's hash.

Members today (the survey, 2026-12-06): Restore intent's archive check
(`restore_intent._archive_gate`) and self-healing's guard 13f (`heal.bounce.archive_refusal`).
"""

import logging
import re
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
    #: What in a device's committed golden shows the device holds it (Coverage's reading).
    found: "re.Pattern"
    #: Offered on Monitoring › Profile's Recommended configurations for every device lacking it
    #: (C4471), as well as where a command is refused for it.
    recommended: bool = False
    #: Its block's first word at column 0 in a deploy's program (C4472: any other block the
    #: deploy sends is named beside the plan).
    block: str = ""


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
        value=_archive_value,
        # The block and its path line, as IOS and IOS-XE save it (`archive` at column 0, then
        # indented lines, one of them `path <url>`).
        found=re.compile(r"^archive[ \t]*\n(?:[ \t]+.*\n)*?[ \t]+path[ \t]+\S+", re.M),
        recommended=True, block="archive"),
}


def standing(golden: str, intent: dict) -> dict:
    """Each recommended prerequisite on one device: ``{key: {"golden", "intent"}}``, *golden*
    True or False from its committed golden's text (None when it could not be read), *intent*
    whether committed intent holds it. Coverage's one reading calls this per device
    (`monitoring_coverage.fleet`), so Profile's counts are Coverage's. Reads nothing."""
    out = {}
    for key, pre in PREREQUISITES.items():
        if not pre.recommended:
            continue
        out[key] = {"golden": None if golden is None else bool(pre.found.search(golden)),
                    "intent": bool(intent) and bool(pre.held(intent))}
    return out


def others(program, key: str) -> list:
    """What a deploy's *program* (its text, or its lines as a plan's preview draws them) sends
    besides *key*'s own block (C4472): each line at column 0 but the prerequisite's block and
    the program's own ``exit`` and ``end``, in order, once each. A merge-only deploy of intent
    sends everything intent holds that the device lacks, so a plan configuring one prerequisite
    may send more; this names it. Reads nothing."""
    pre = PREREQUISITES.get(key)
    own = pre.block if pre else ""
    lines = program.splitlines() if isinstance(program, str) else [str(x) for x in program or []]
    out = []
    for line in lines:
        if not line.strip() or line[0].isspace():
            continue
        head = line.strip()
        if head in ("exit", "end", "!") or head.split()[0] == own or head in out:
            continue
        out.append(head)
    return out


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


def per_plan() -> int:
    """How many devices one plan configures: a plan holds at most `plan_engine.MOST_STEPS`
    steps, and a device takes two (its intent change, then its deploy)."""
    from modules.plan_engine import MOST_STEPS
    return MOST_STEPS // 2


def offer_many(network: str, hosts: list, key: str, *, reader=None) -> dict:
    """THE plan configuring *key* on several devices at once (C4471: Monitoring › Profile's
    Recommended configurations): each device's own `offer`, the one code path the offer where a
    command is refused takes, run concurrently (`fanout.read_each`), their steps one CHANGE
    plan approved once by its hash. It covers the first `per_plan()` of *hosts*; the rest are
    *left*, offered again once it has run. ``{"ok": True, "key", "words", "why", "plan",
    "devices", "deploy_only", "refused", "left", "params"}``, *refused* each device that could
    not be offered with why; ``{"ok": False, "refused", "devices_refused"}`` when none could."""
    from modules import fanout

    pre = PREREQUISITES.get(key)
    if pre is None:
        return _refused(f"{key!r} is not a prerequisite Mercury can configure "
                        f"({', '.join(sorted(PREREQUISITES))})")
    hosts = list(dict.fromkeys(h for h in hosts or [] if h))
    if not hosts:
        return _refused(f"no device of {network} lacks {pre.words}")
    take, left = hosts[:per_plan()], hosts[per_plan():]
    got = fanout.read_each(lambda h: offer(network, h, key, reader=reader), take,
                           name="prereq-offer")
    steps, devices, deploy_only, refused = [], [], [], []
    for host, g in zip(take, got):
        if isinstance(g, fanout.Failed):
            refused.append({"device": host, "why": f"{host}: {g}"})
        elif not g["ok"]:
            refused.append({"device": host, "why": g["refused"]})
        else:
            steps += g["params"]["steps"]
            devices.append(host)
            if g["deploy_only"]:
                deploy_only.append(host)
    if not steps:
        return {"ok": False, "devices_refused": refused,
                "refused": "no device could be offered: "
                           + "; ".join(r["why"] for r in refused)}
    return {"ok": True, "key": key, "words": pre.words, "why": pre.why, "plan": PLAN,
            "devices": devices, "deploy_only": deploy_only, "refused": refused, "left": left,
            "params": {"steps": steps}}
