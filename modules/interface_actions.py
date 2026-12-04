"""Common changes to a device's interfaces, with no AI (the operator's cost diet, 2026-11-29,
C4388; docs/design/ai-cost-diet.md section 2, items 1 and 2: "Nobody will pay $0.38, or wait
24 s, to change a description").

**The rows** (`rows`): each interface of the device's committed intent as the one reader of an
interface's state from intent lists it (`intent_names.interfaces_of`), with its description,
its admin state as intent declares it, its mode, its access VLAN and its IPv4 and IPv6
addresses, and the actions offered on it: **Edit description…**, **Shut** and **No shut**
(whichever changes it, both when intent declares neither), and **Access VLAN…** on an access
port only.

**The plan** (`plan_params`): each action builds THE plan a model's change builds
(`plan_engine.CHANGE`): one ``intent-edit`` step whose patch is intent's own patch op applied
to committed intent (`intent_patch.apply`: SetDescription, Shutdown, NoShutdown, whose
both-keys rule is its own) and diffed, each change's ``before`` the value intent holds now, so
a moved intent is refused by the step's own preview, naming what moved; then ``intent-deploy``
of the same device. It is drawn by the plan's own card (`routes/plans_v2.card`), with its
preview, its hash, a reason and Approve: nothing new on the approval path, and no model call.
Access VLAN… is the one change written here: intent's patch has no op for a port's access VLAN
(its VLAN ops add and remove the VLAN database's entries, not a port's membership).

**The assistant** (`direct_of`): a request that is one of these three ("change the description
of edge1 GigabitEthernet3 to …", "shut Gi3 on edge1", "put Gi1/0 in VLAN 20"), naming a device
Mercury holds and one of its interfaces (resolved by the assistant's one resolver,
`assistant.named_interface`), is answered with this form pre-filled, no model asked.

Reads committed intent only; writes nothing, sends nothing.
"""
import logging
import re

log = logging.getLogger(__name__)

#: Each action, its control's words, and whether it takes a value in a form first.
ACTIONS = {"description": ("Edit description…", True), "shut": ("Shut", False),
           "no_shut": ("No shut", False), "access_vlan": ("Access VLAN…", True)}
#: What Shut and No shut set in intent (said on each control: offered both when intent
#: declares neither, each says which it is).
SETS = {"shut": "Sets shutdown in intent and clears no shutdown",
        "no_shut": "Sets no shutdown in intent and clears shutdown"}
#: The VLANs an access port may be put in: 802.1Q's usable range.
VLAN_LOW, VLAN_HIGH = 1, 4094
#: The longest interface name intent's patch takes (`intent_patch._OnInterface`), and the
#: longest action name here.
MOST_INTERFACE, MOST_ACTION = 64, 16
#: The plan the actions build (`plan_engine.CHANGE`).
PLAN = "change"


def _committed(ref, host: str) -> tuple:
    """``(doc, why)``: *host*'s committed intent document, or why not."""
    from modules.nsot import hostvars

    try:
        doc = hostvars.read_committed(ref.repo_dir, host)
    except Exception as exc:                          # noqa: BLE001 (said)
        return None, f"its committed intent could not be read ({type(exc).__name__})"
    if not isinstance(doc, dict):
        return None, f"{host} has no committed intent"
    return doc, ""


def _interfaces(doc: dict) -> list:
    """The device's interfaces as the one reader of them from intent lists them."""
    from modules.ai import intent_names

    return intent_names.interfaces_of(doc)


def _row_of(held: list, interface: str):
    from modules.nsot.ifnames import same_interface

    return next((i for i in held if same_interface(str(i["name"]), interface or "")), None)


def admin_of(item: dict) -> str:
    """The admin state intent declares (an `intent_names.interfaces_of` row): ``shut``
    (``shutdown``), ``up`` (``no_shutdown``) or ``default`` (neither: the platform's own)."""
    if item.get("shutdown"):
        return "shut"
    if item.get("no_shutdown"):
        return "up"
    return "default"


def mode_of(item: dict) -> str:
    """``access``, ``trunk`` (its switchport mode), ``routed`` (an address or ``no
    switchport``) or ``""``, of an `intent_names.interfaces_of` row."""
    mode = str(item.get("mode") or "").strip().lower()
    if mode in ("access", "trunk"):
        return mode
    if item.get("ipv4") or item.get("ipv6") or item.get("no_switchport"):
        return "routed"
    return ""


def key_of(name: str) -> str:
    """An interface name as an element id's part (``Gi1/0`` → ``Gi1-0``)."""
    return re.sub(r"[^A-Za-z0-9_-]", "-", name or "")


def offered(item: dict) -> list:
    """The actions a row offers: Edit description…; No shut on a port intent shuts, Shut on one
    it brings up, and both on one it declares neither (each saying what it sets, `SETS`); and
    Access VLAN… on an access port."""
    admin = {"shut": ["no_shut"], "up": ["shut"]}.get(admin_of(item), ["shut", "no_shut"])
    out = ["description"] + admin
    if mode_of(item) == "access":
        out.append("access_vlan")
    return out


def rows(ref, host: str) -> dict:
    """``{"state", "why", "rows", "counts", "sets"}``: the device's interfaces as its committed
    intent holds them (`intent_names.interfaces_of`), each ``{"name", "key", "description",
    "admin", "mode", "vlan", "ipv4", "ipv6", "actions"}`` (masked, as every intent text drawn
    is), the counts the card leads with, and what Shut and No shut set (`SETS`). *state* ``ok``,
    ``none`` (no interface in intent) or ``unreadable``."""
    from modules.redact import redact_text

    doc, why = _committed(ref, host)
    if doc is None:
        return {"state": "unreadable", "why": why, "rows": [], "counts": {}, "sets": SETS}
    out = [{"name": str(i["name"]), "key": key_of(str(i["name"])),
            "description": redact_text(i["description"]), "admin": admin_of(i),
            "mode": mode_of(i), "vlan": i["access_vlan"], "ipv4": i["ipv4"],
            "ipv6": i["ipv6"], "actions": offered(i)} for i in _interfaces(doc)]
    counts = {"all": len(out), "shut": sum(1 for r in out if r["admin"] == "shut"),
              "access": sum(1 for r in out if r["mode"] == "access")}
    return {"state": "ok" if out else "none", "why": "", "rows": out, "counts": counts,
            "sets": SETS}


def too_long(interface: str, action: str, value: str) -> str:
    """Why a request's interface, action or value is longer than any action takes (each said
    with its length and the limit, never cut), or ``""``. The value's limit is the longest an
    action takes: a description's (`intent_patch.MAX_DESCRIPTION`)."""
    from modules.nsot.intent_patch import MAX_DESCRIPTION

    if len(interface or "") > MOST_INTERFACE:
        return (f"the interface is {len(interface)} characters; an interface name is at most "
                f"{MOST_INTERFACE}")
    if len(action or "") > MOST_ACTION:
        return (f"the action is {len(action)} characters; an action's name is at most "
                f"{MOST_ACTION}")
    if len(value or "") > MAX_DESCRIPTION:
        return (f"the value is {len(value)} characters; an interface action takes at most "
                f"{MAX_DESCRIPTION}")
    return ""


def _vlan(value) -> tuple:
    text = str(value if value is not None else "").strip()
    if not re.fullmatch(r"[0-9]{1,4}", text) or not VLAN_LOW <= int(text) <= VLAN_HIGH:
        return None, (f"the VLAN {text or '(none given)'!r} is not a whole number from "
                      f"{VLAN_LOW} to {VLAN_HIGH}")
    return int(text), ""


def _change(item_path: list, doc: dict, key: str, after) -> dict:
    """One compare-and-set change (bulk intent's ``{path, before, after}``): *before* the value
    committed intent holds at the path now (absent said as bulk intent's absent)."""
    from modules.nsot import bulk_intent as B

    path = item_path + [key]
    return {"path": said_path(path), "before": B.get_path(doc, path), "after": after}


def said_path(path: list):
    """A change's path written as a model writes it (`plan_engine.CHANGES`: dotted names), so
    the same change is the same plan and hash whoever named it; a list of names where a name
    holds a dot (a subinterface, Gi0/1.100), which dotted names cannot carry."""
    path = [str(k) for k in path]
    return ".".join(path) if not any("." in k for k in path) else path


def change_plan(host: str, changes: list) -> dict:
    """THE plan a change to *host*'s intent is (`plan_engine.CHANGE`): one intent change holding
    *changes* (compare-and-set), then its deploy. An interface action and the Configuration
    tab's changes tray (`intent_sections.tray_plan`) both build it here."""
    return {"steps": [{"operation": "intent-edit", "params": {"device": host,
                                                              "changes": changes}},
                      {"operation": "intent-deploy", "params": {"device": host}}]}


def _same(before, after) -> bool:
    from modules.nsot import bulk_intent as B

    if B._is_absent(before):                          # noqa: SLF001 (bulk intent's own test)
        return after in (False, "", None)
    return B._norm(before) == B._norm(after)


def _patched(doc: dict, host: str, op: dict, at: list) -> tuple:
    """``(changes, why)``: intent's own patch op *op* applied to *doc* (`intent_patch.apply`,
    pure) and diffed at the interface *at*, each key it set a change, in the order the patched
    entry holds them; or ``(None, why)``, intent's patch's own refusal."""
    from modules.nsot import bulk_intent as B
    from modules.nsot import intent_patch

    got = intent_patch.apply(doc, {"hostname": host, "operations": [op]})
    if not got.get("ok"):
        return None, got.get("error") or "intent's patch refused it"
    now = B.get_path(got["doc"], at)
    return [_change(at, doc, k, v) for k, v in (now if isinstance(now, dict) else {}).items()
            if k != "name"], ""


def plan_params(ref, host: str, action: str, interface: str, value: str = "") -> tuple:
    """``(params, why)``: THE plan a model's change builds for *action* on *host*'s *interface*
    (`plan_engine.CHANGE`'s ``{"steps": [intent-edit, intent-deploy]}``), the patch intent's own
    op applied to committed intent and diffed (`_patched`); or ``(None, why)``, naming what was
    compared. Reads committed intent only; previews nothing (the plan's card does)."""
    from modules import plan_engine as E

    if action not in ACTIONS:
        return None, f"{action!r} is not one of the interface actions ({', '.join(ACTIONS)})"
    long = too_long(interface, action, value)
    if long:
        return None, long
    doc, why = _committed(ref, host)
    if doc is None:
        return None, why
    held = _interfaces(doc)
    row = _row_of(held, interface)
    if row is None:
        names = ", ".join(str(i["name"]) for i in held) or "none"
        return None, (f"{interface or '(none given)'} is not an interface {host}'s committed "
                      f"intent holds (it holds {names})")
    name = str(row["name"])
    at = ["interfaces", name]
    if action == "access_vlan":
        # Intent's patch has no op for a port's access VLAN (its VLAN ops are the VLAN
        # database's entries), so this one change is written here, compare-and-set.
        if mode_of(row) != "access":
            return None, (f"{name} is not an access port in {host}'s committed intent (its mode "
                          f"is {mode_of(row) or 'not set'}): Access VLAN… is for an access port")
        vlan, why = _vlan(value)
        if why:
            return None, why
        change = _change(at, doc, "switchport_access_vlan", str(vlan))
        if isinstance(change["before"], int) and not isinstance(change["before"], bool):
            change["after"] = vlan                    # kept as intent holds it
        changes = [change]
    else:
        if action == "description":
            text = " ".join(str(value or "").split())
            bad = E._description(text)                # noqa: SLF001 (the step's own shape)
            if bad:
                return None, f"the description is {bad}: {E.DESCRIPTION.takes}"
            op = {"op": "set_description", "interface": name, "description": text}
        else:
            op = {"op": "shutdown" if action == "shut" else "no_shutdown", "interface": name}
        changes, why = _patched(doc, host, op, at)
        if changes is None:
            return None, why
    changes = [c for c in changes if not _same(c["before"], c["after"])]
    if not changes:
        return None, f"{host}'s committed intent already holds this for {name}"
    return change_plan(host, changes), ""


# ── the assistant: a request that is one of the actions (item 2) ───────────────────────────

_QUOTED = re.compile(r"^[\"'“‘](.*)[\"'”’]$")
#: The words a target may hold beside its device and its interface ("Gi3 on edge1", "edge1's
#: interface GigabitEthernet3").
FILLER = frozenset(("on", "of", "for", "at", "the", "interface", "port", "device", "router",
                    "switch"))
#: "change/set/update the description of <target> to <value>", "and deploy it" after it.
_DESCRIBE = re.compile(
    r"^(?:please\s+)?(?:change|set|update|make)\s+(?:the\s+)?description\s+(?:of|on|for)\s+"
    r"(?P<target>.+?)\s+to\s+(?P<value>.+?)(?:,?\s+and\s+(?:then\s+)?deploy(?:\s+it)?)?[.!]?$",
    re.I)
#: "shut <target>", "shutdown <target>", "no shut <target>", "unshut <target>".
_SHUT = re.compile(r"^(?:please\s+)?(?P<verb>no\s+shut(?:down)?|unshut|shut(?:\s*down)?)\s+"
                   r"(?P<target>.+?)(?:,?\s+and\s+(?:then\s+)?deploy(?:\s+it)?)?[.!]?$", re.I)
#: "put/move/set/assign <target> in(to)/on/to (access) VLAN <n>".
_VLAN = re.compile(r"^(?:please\s+)?(?:put|move|set|assign|place)\s+(?P<target>.+?)\s+"
                   r"(?:in|into|on|to)\s+(?:access\s+)?vlan\s+(?P<value>[0-9]{1,4})"
                   r"(?:,?\s+and\s+(?:then\s+)?deploy(?:\s+it)?)?[.!]?$", re.I)


def _word(word: str) -> str:
    """A target's word as compared: without case, its possessive and its punctuation off."""
    return re.sub(r"['’]s$", "", word.casefold().rstrip(".,;:!?")).rstrip("._-")


def words_of(question: str) -> tuple:
    """``(action, target, value)``: the action *question* asks in one of the three forms
    (`_DESCRIBE`, `_SHUT`, `_VLAN`), its target's words (the device and the interface) and
    its value; ``("", "", "")`` for none."""
    text = " ".join((question or "").split())
    m = _DESCRIBE.match(text)
    if m:
        value = m.group("value").strip()
        quoted = _QUOTED.match(value)
        return "description", m.group("target"), quoted.group(1) if quoted else value
    m = _SHUT.match(text)
    if m:
        verb = m.group("verb").lower().replace(" ", "")
        return ("no_shut" if verb.startswith("no") or verb == "unshut" else "shut",
                m.group("target"), "")
    m = _VLAN.match(text)
    if m:
        return "access_vlan", m.group("target"), m.group("value")
    return "", "", ""


def direct_of(question: str, place: dict, named: list = ()) -> dict:
    """The form an assistant request opens instead of a model call (item 2), or ``{}``: the
    question one of the three actions (`words_of`), naming a device Mercury holds (one of
    *named*, the devices of the network it names, else the device in view) and one of that
    device's interfaces in its committed intent (the assistant's one resolver,
    `assistant.named_interface`, asked of the target's words only), the action one its row
    offers (Access VLAN… on an access port). ``{"action", "device", "interface", "value",
    "network", "words"}``, the value masked as it would leave (`redact.redact_typed`). Reads
    committed intent only."""
    from modules import redact
    from modules.ai import assistant
    from modules.nsot import listref
    from modules.nsot.ifnames import same_interface

    place = place or {}
    action, target, value = words_of(question)
    network = place.get("network") or ""
    if not action or not network:
        return {}
    in_target = [_word(w) for w in target.split()]
    devices = [d for d in named if d.casefold() in in_target]
    device = devices[0] if len(devices) == 1 else ("" if devices else place.get("device") or "")
    if not device:
        return {}
    device, name = assistant.named_interface(target, [device], network)
    if not device:
        return {}
    words = [w for w in in_target if w not in {device.casefold()} | FILLER]
    if any(not same_interface(name, w) for w in words):
        # A word of the target that is neither the device nor the interface (a device the
        # network does not hold, another port): not this form's to answer.
        return {}
    try:
        ref = listref.resolve(network)
    except Exception as exc:                          # noqa: BLE001 (none: the model's)
        log.info("interface actions: %s is not a network here: %s", network, exc)
        return {}
    doc, _why = _committed(ref, device)
    row = _row_of(_interfaces(doc), name) if doc is not None else None
    if row is None or action not in offered(row):
        # Shut on a port intent shuts already, or Access VLAN… off an access port: the model's
        # to answer, as any other request is.
        return {}
    said = redact.redact_typed(value)
    return {"action": action, "device": device, "interface": str(row["name"]),
            "value": said if said == value else "", "network": network,
            "words": ACTIONS[action][0]}
