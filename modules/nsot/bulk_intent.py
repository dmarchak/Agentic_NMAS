"""One structured change to N devices' committed intent, as ONE commit.

NSOT_PLAN.md **P.1b**. Batch *deploy* existed; batch *intent* did not, so the
same edit was typed into N host_vars files as N commits, and the only thing
that could catch one being typed differently was a render diff that "looked
wrong on one device".

**A change is a list of compare-and-set steps over schema paths, never text.**
Each step is ``(path, before, after)``: the value the path must hold now, and
the value it becomes. A path the change does not name is not touched, so
``logging.console`` existing on the switches and not on r2 is irrelevant
rather than a reason to refuse. Paths are dict keys, and list items keyed by
the one field that identifies them (`list_item`: an interface's ``name``, a
routing process's ``process``, a VLAN's ``id``; 2026-12-01, the assistant's
drain plan, whose ``routing.ospf.1.settings`` was never found).

**Refused per device, both operands named, never applied around:**

* a before-state that does not match -- the interesting case: a device whose
  intent has drifted from the others', which the same edit applied blindly
  would leave different in a way nobody notices;
* an after-state an authoring gate refuses (the syslog block whole-or-absent,
  unknown interface keys, printable, no secret values) or that will not
  RENDER against the device's template;
* a result that ADDS a VLAN (an entry of ``vlans`` it did not hold) on a
  device whose VLAN database is not declared or measured (C2043): the one
  check every intent write path asks (`vlan_capability.judge`), naming the
  device, its platform and device type, and where the answer came from. A
  VLAN removed, or a list left as it was, is never asked about;
* a file that would be reformatted: the write goes through ``to_yaml``, so a
  hand-edited file's comments or layout would be lost silently;
* no committed intent, or a device that is pending or not in the inventory.

A path the schema does not know refuses the whole OPERATION, before any
device is read: that is a typo in the change, not a fact about a device.

**The preview groups devices by rendered effect.** Devices whose render
changes by exactly the same lines form one group. The headline is
``"7 devices, 1 group"``: a claim checkable at a glance, and a second group
is a divergence made structural rather than spotted.

**Apply is one-shot.** It recomputes the preview and refuses unless its hash
-- every accepted device's current file blob and resulting text, and the set
refused -- equals the one the operator saw. Then one commit names the devices.
"""

import copy
import hashlib
import ipaddress
import json
import logging
from modules import words as W
import os
import re

log = logging.getLogger(__name__)

ABSENT = {"__absent__": True}

#: Second-level keys under a top-level key, where the schema defines them.
#: A top-level key not listed here is checked at the top level only; the
#: per-device before-state comparison still protects everything beneath.
KNOWN_CHILDREN = {
    "logging": {"console", "settings", "hosts", "syslog"},
    "snmp": {"communities", "settings", "hosts"},
    "routing": {"ospf", "ospfv3", "ripng", "rip", "bgp"},
    "dhcp_server": {"excluded", "pools"},
    "archive": {"path"},
}


def _is_absent(value) -> bool:
    return isinstance(value, dict) and value.get("__absent__") is True


def known_top_level() -> set:
    from modules.nsot.parsers.base import BaseParser

    base = {"hostname", "platform", "interfaces", "vlans", "users", "routing",
            "static_routes", "acls", "snmp", "logging", "ntp_servers",
            "lines", "tracks", "services", "flags", "spanning_tree",
            "unmodeled", "secret_refs", "unmodeled_ack", "bootstrap",
            # The DHCP server pack's (Lab 9 A4): emitted only when a config holds a pool or
            # an excluded range, so it is not a schema default every parse fills.
            "dhcp_server",
            # The configuration archive (H22): emitted only when a config holds `archive`
            # with exactly its `path`, so not a schema default either.
            "archive",
            # What a custom privilege level may run (`modules/nsot/privilege_exec.py`): emitted
            # only when a config holds a line the key may hold, so not a schema default either.
            "privilege_exec"}
    return base | set(BaseParser.SCHEMA_DEFAULTS)


#: An interface's fields beside its schema defaults: its name, and the lines intent carries
#: unmodelled on it (C4425, 2026-12-01: an interface's `ip policy route-map` is held in its
#: ``unmodeled`` and rendered and deployed from there, and a plan's path to it was refused as
#: unknown, so policy routing could not be planned).
INTERFACE_ALSO = ("name", "unmodeled")


def unknown_paths(steps: list) -> list:
    """Paths no schema knows. A typo in the change refuses the change."""
    from modules.nsot.parsers.base import BaseParser

    top = known_top_level()
    bad = []
    for step in steps:
        path = step["path"]
        if not path or path[0] not in top:
            bad.append(path)
        elif path[0] in KNOWN_CHILDREN and len(path) > 1 \
                and path[1] not in KNOWN_CHILDREN[path[0]]:
            bad.append(path)
        elif path[0] == "interfaces" and len(path) > 2 \
                and path[2] not in BaseParser.INTERFACE_DEFAULTS \
                and path[2] not in INTERFACE_ALSO:
            bad.append(path)
    return bad


#: The fields that identify an item of an intent list, in a path's step (the assistant's plan
#: on a drain, 2026-12-01: OSPF and OSPFv3 processes are keyed by ``process``, not ``name``,
#: so ``routing.ospf.1.settings`` could never be found, and every plan editing a routing
#: process was refused as "intent holds nothing"). An interface, a user or a route map by its
#: name; a routing process by its number; a VLAN or a track by its id; an address family by its
#: ``afi`` (BGP's) or ``family`` (OSPFv3's, IPv6's) (C4423, 2026-12-01: a plan adding a router's
#: IPv6 BGP network at ``routing.bgp.address_families.ipv6.networks`` was refused as "intent
#: holds nothing", BGP's address families keyed by ``afi``).
#: A BGP neighbour by its ``address`` (C4424, 2026-12-25: `routing.bgp.neighbors.192.0.2.1`
#: named no item, the address's dots splitting the path; `split_path` keeps it one step).
ITEM_KEYS = ("name", "process", "id", "afi", "family", "address")

_QUAD_END = re.compile(r"\d+(?:/\d+)?")


def split_path(text: str) -> list:
    """A dotted path's steps, an IPv4 address in it (``192.0.2.1``, or with its ``/len``) kept
    as ONE step (C4424: a BGP neighbour is keyed by its address), empty steps dropped. THE
    splitting of a path given as text: the assistant's plans (`plan_engine.changes_of`), bulk
    intent's form and the layer editor's read."""
    parts = [p for p in str(text or "").split(".") if p]
    out, i = [], 0
    while i < len(parts):
        quad = parts[i:i + 4]
        if len(quad) == 4 and all(p.isdigit() for p in quad[:3]) and _QUAD_END.fullmatch(quad[3]):
            try:
                ipaddress.ip_interface(".".join(quad))
            except ValueError:
                pass
            else:
                out.append(".".join(quad))
                i += 4
                continue
        out.append(parts[i])
        i += 1
    return out


def list_item(items: list, key):
    """The one item of *items* a path's step *key* names: a dict whose ``name``, ``process``,
    ``id``, ``afi``, ``family`` or ``address`` (`ITEM_KEYS`), as text, is *key*; None when none does, or when more than one
    does, so an ambiguous step never picks an item for a person (``routing.ospf.1`` beside a
    redistribute of process 1 is two items). Reads nothing."""
    want = str(key)
    hits = [i for i in items if isinstance(i, dict)
            and any(k in i and i[k] is not None and str(i[k]) == want for k in ITEM_KEYS)]
    return hits[0] if len(hits) == 1 else None


def get_path(doc, path):
    node = doc
    for key in path:
        if isinstance(node, dict):
            if key not in node:
                return ABSENT
            node = node[key]
        elif isinstance(node, list):
            node = list_item(node, key)
            if node is None:
                return ABSENT
        else:
            return ABSENT
    return node


#: Intent's lists of named items a change may add an item to (C4428, 2026-12-01: a plan adding
#: a new access list `acls.PBR-WEB-OUT` was refused as "holds no item of that name", so no
#: plan could create an ACL, a prefix list, a VLAN or a user). An absent one is made a list.
#: An interface is never invented: it is hardware, or a logical interface the device makes.
NEW_ITEM_LISTS = ("acls", "prefix_lists", "vlans", "users", "tracks", "vrfs", "ip_sla",
                  "static_routes")
#: The lists whose items a patch never invents.
NEVER_INVENTED = ("interfaces",)


#: A plan's new list item is identified as the parser writes one (C4450, the independent review
#: of 2026-12-02: every new item was made `{name: key}`, so a new IP SLA rendered `ip sla` with
#: no id and the editor's check refused it, and a new VLAN's id was a number where the
#: parser's is text). A top-level list keyed by its fields (`intent_layers.KEY_FIELDS`, the one
#: table of them) by those fields: keyed by `id`, it is numbered, its new item only a number;
#: keyed by fields that include `name`, by its name (an access list's `type` comes from the
#: change); keyed by others (a static route: its family and spec; an SNMP host: its address),
#: no path step names an item of it, new or held, and the whole list is set instead. A routing
#: process by its number; an address family by `afi` under BGP and `family` under a VRF; an
#: item of any other list by its name. A number in the type the parser stores: text, but a
#: track's (`_h_track`).
NUMBER_TYPE = {"tracks": int}
ROUTING_PROCESSES = ("ospf", "ospfv3")
#: The fields each item carries that its block's handler writes, empty, beyond the parser's
#: own defaults (`BaseParser.ITEM_DEFAULTS`), as the template reads them: an IP SLA's body, a
#: VRF's settings and families, a BGP address family's three lists, a VRF's address family's
#: body and its closing line (IOS-XE refuses the block without it). Keyed by the list, or by
#: (its owner, the list) for an address family. tests/test_bulk_intent.py
#: (`TestANewItemIsShapedAsTheParserWritesOne`) reads each against a captured config's items.
NEW_ITEM_FIELDS = {
    "ip_sla": {"settings": []},
    "vrfs": {"address_families": [], "settings": []},
    ("bgp", "address_families"): {"networks": [], "neighbors": [], "settings": []},
    ("vrfs", "address_families"): {"settings": [], "terminator": "exit-address-family"},
}


def _key_of(steps: list):
    """How an item of the list at *steps* (the path's steps up to and including the list's
    own key) is named by a step: ``(field, type)``; ``("", None)`` for a list no step names an
    item of; None for an address family list with no known owner."""
    from modules.nsot.intent_layers import KEY_FIELDS
    steps = [str(s) for s in steps]
    dotted = ".".join(steps)
    if dotted in KEY_FIELDS:
        fields = KEY_FIELDS[dotted]
        if fields == ("id",):
            return "id", NUMBER_TYPE.get(dotted, str)
        return ("name", str) if "name" in fields else ("", None)
    if steps[-1:] == ["address_families"]:
        return _owner(steps) and ({"bgp": "afi", "vrfs": "family"}[_owner(steps)], str)
    if steps[:1] == ["routing"] and len(steps) == 2 and steps[1] in ROUTING_PROCESSES:
        return "process", str
    return "name", str


def _owner(steps: list):
    """"bgp" for BGP's address families (``routing.bgp.address_families``), "vrfs" for a
    VRF's (``vrfs.<name>.address_families``); None for any other."""
    steps = [str(s) for s in steps]
    if steps == ["routing", "bgp", "address_families"]:
        return "bgp"
    if len(steps) == 3 and steps[0] == "vrfs" and steps[2] == "address_families":
        return "vrfs"
    return None


def _number(key):
    """*key* as a number's text, leading zeros dropped; None when it is not ASCII digits."""
    return str(int(key)) if re.fullmatch(r"[0-9]+", str(key)) else None


def _new_item(steps: list, key):
    """A new item named *key* of the list at *steps*, shaped as the parser writes one
    (`_key_of`), with its empty fields (`_fields`). None when no item of that list can be named
    so: an interface (`NEVER_INVENTED`), a list no step names an item of, a numbered list's item
    by anything but a number, or an address family of anything but BGP or a VRF."""
    shape = _key_of(steps)
    if str(steps[-1]) in NEVER_INVENTED or not shape or not shape[0]:
        return None
    field, kind = shape
    if field in ("id", "process"):
        key = _number(key)
        if key is None:
            return None
    return dict(_fields(steps), **{field: kind(key)})


def _fields(steps: list) -> dict:
    """The empty fields an item of the list at *steps* carries (`BaseParser.ITEM_DEFAULTS`
    and `NEW_ITEM_FIELDS`), a fresh copy."""
    from modules.nsot.parsers.base import BaseParser
    steps = [str(s) for s in steps]
    owner = _owner(steps)
    shape = (owner, steps[-1]) if owner else ".".join(steps)
    defaults = BaseParser.ITEM_DEFAULTS.get(".".join(steps), {})
    return copy.deepcopy(dict(defaults, **NEW_ITEM_FIELDS.get(shape, {})))


def _identity(item: dict, key) -> dict:
    """The fields of *item* that answer to the step *key* (`ITEM_KEYS`'), kept when the item
    is set whole."""
    return {k: item[k] for k in ITEM_KEYS
            if k in item and item[k] is not None and str(item[k]) == str(key)}


def _clashes(items: list, key, new: dict) -> bool:
    """Whether an item of *items* already answers to the step *key* or to *new*'s identifying
    value (a number written ``010`` is VLAN 10): adding *new* would make a second, or pick one
    of two."""
    wants = {str(key)} | {str(v) for k, v in new.items() if k in ITEM_KEYS and v not in ("", None)}
    return any(isinstance(x, dict) and str(x.get(k)) in wants
               for x in items for k in ITEM_KEYS if k in x)


def _renames(ident: dict, value: dict) -> bool:
    """Whether *value* gives an identifying field of *ident* another value: a step naming one
    item whose change names another is refused, never a second item of that name."""
    return any(k in value and str(value[k]) != str(v) for k, v in ident.items())


def set_path(doc, path, value) -> bool:
    """Set (or, for ABSENT, delete) *path*. Creates missing DICT levels, an absent list of
    `NEW_ITEM_LISTS` as a list, and a named item of any list but `NEVER_INVENTED`'s (C4428):
    an interface nobody wrote is never invented. A path ending at a list item sets that item
    whole (its identifying key kept), adds it when new, or removes it for ABSENT. A refusal
    leaves *doc* as it was: what the walk made is taken back."""
    made = []

    def refuse():
        for container, part in reversed(made):
            if isinstance(container, dict):
                container.pop(part, None)
            else:
                del container[next(i for i, x in enumerate(container) if x is part)]
        return False

    node = doc
    for depth, key in enumerate(path[:-1]):
        if isinstance(node, dict):
            if key not in node:
                node[key] = [] if key in NEW_ITEM_LISTS else {}
                made.append((node, key))
            node = node[key]
        elif isinstance(node, list):
            if not _names_items(node, path[:depth]):
                return refuse()                  # no step names an item of this list
            found = list_item(node, key)
            if found is None:
                if _is_absent(value):            # removing a field of no item: nothing to do
                    refuse()
                    return True
                found = _new_item(path[:depth], key)
                if found is None or _clashes(node, key, found):
                    return refuse()              # no such item can be made, or ambiguous
                node.append(found)
                made.append((node, found))
            node = found
        else:
            return refuse()
    leaf = path[-1]
    if isinstance(node, list):
        return _set_item(node, path[:-1], leaf, value) or refuse()
    if not isinstance(node, dict):
        return refuse()
    if _is_absent(value):
        node.pop(leaf, None)
    else:
        node[leaf] = value
    return True


def _set_item(items: list, steps: list, key, value) -> bool:
    """*items* (the list at *steps*)' item named *key* set to *value* whole (C4428): replaced
    when one item answers to *key*, its identifying field kept; appended when none does and
    `_new_item` can make one (C4450); removed for ABSENT. *value* is a mapping, its empty fields
    filled and its identifying field the step's, in the parser's type; one giving that field
    another value is refused (`_renames`), and so is any step into a list no step names an item
    of (`_names_items`)."""
    if not _names_items(items, steps):
        return False
    found = list_item(items, key)
    if _is_absent(value):
        if found is not None:
            items.remove(found)
        return True
    if not isinstance(value, dict):
        return False
    if found is not None:
        ident = _identity(found, key)
        if _renames(ident, value):
            return False
        items[items.index(found)] = {**_fields(steps), **value, **ident}
        return True
    new = _new_item(steps, key)
    if new is None or _clashes(items, key, new):
        return False
    field = _key_of(steps)[0]
    if _renames({field: new[field]}, value):
        return False
    items.append({**new, **value, field: new[field]})
    return True


def _names_items(items: list, steps: list) -> bool:
    """Whether a path step may name an item of *items* (the list at *steps*): a list of
    mappings, and one known to hold items (a list intent keys, an address family list, a
    routing process list) when it holds none yet; never a list of lines, whose step would make
    a mapping the template prints as a line (C4450's review), nor a list keyed by fields no step
    gives (`_key_of`)."""
    if _key_of(steps) == ("", None) or any(not isinstance(x, dict) for x in items):
        return False
    if items:
        return True
    from modules.nsot.intent_layers import KEY_FIELDS
    names = [str(s) for s in steps]
    return (names[-1] in NEW_ITEM_LISTS or names[-1] in NEVER_INVENTED
            or ".".join(names) in KEY_FIELDS or _owner(names) is not None
            or (names[:1] == ["routing"] and len(names) == 2))


def _norm(value):
    """Canonical JSON for comparison, so key order never decides equality."""
    return json.dumps(value, sort_keys=True)


def _blob(text: str) -> str:
    data = text.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _render_delta(before: str, after: str) -> dict:
    """Lines added and removed, each judged IN ITS STANZA, each drawn under
    its stanza's header (the operator, 2026-10-01). Compared as bare text, the
    vty standardisation showed only headings: ` length 0` under the new
    `line vty 0 4` already existed under `line vty 1`, so no setting line
    was "added" and the preview read as four header lines."""
    from modules.nsot.deploy import _section_chains

    def entries(text):
        return [(tuple(c), l.rstrip()) for l, c in _section_chains(text)
                if l.strip() and l.strip() != "!"]

    b, a = entries(before), entries(after)

    def shown(seq, other):
        out, drawn, others = [], set(), set(other)
        for chain, line in seq:
            if (chain, line) in others:
                continue
            for depth in range(len(chain)):
                head = chain[:depth + 1]
                if head not in drawn:
                    drawn.add(head)
                    out.append(head[-1])
            drawn.add(chain + (line,))
            out.append(line)
        return out

    return {"added": shown(a, b), "removed": shown(b, a)}


def plan(repo: str, devices: list, steps: list, *, render, eligible=None,
         summary: str = "", list_name: str = "") -> dict:
    """The preview. Reads, computes and writes NOTHING.

    *render(hostname, host_vars) -> (rendered_masked, deployable, reasons)*
    is supplied by the caller (the route uses the same artifact the editor
    and the deploy path use). *eligible(hostname) -> reason or ""* refuses
    pending or stale devices. *list_name* names the network whose devices'
    VLAN databases are read (`vlan_capability.judge`, C2043), once per device
    whose result adds a VLAN; with none named, such a device is refused,
    saying its answer was not read.
    """
    from modules.nsot import hostvars, vlan_capability

    report = {"ok": True, "summary": summary, "steps": steps,
              "accepted": [], "refused": [], "groups": [], "headline": ""}
    bad = unknown_paths(steps)
    if bad:
        report.update(ok=False, error=(
            "the change names path(s) the schema does not know: "
            + ", ".join(".".join(map(str, p)) for p in bad)
            + " -- refused before any device was read"))
        return report
    if not steps:
        report.update(ok=False, error="the change has no steps")
        return report

    groups = {}
    for host in sorted(set(devices)):
        def refuse(reason, **extra):
            report["refused"].append({"device": host, "reason": reason, **extra})

        why = eligible(host) if eligible else ""
        if why:
            refuse(why)
            continue
        # The BEFORE-state is what is COMMITTED (C104): compare-and-set against
        # a working file would let an uncommitted hand edit decide the check.
        text, _state = hostvars.committed_at_head(repo, host)
        if text is None:
            refuse("no committed intent -- commit an extraction first")
            continue
        doc = hostvars.from_yaml(text)
        if not isinstance(doc, dict):
            refuse("committed intent is not a YAML mapping")
            continue
        # EVERY reason at once, not the first: a device refused for its
        # formatting also has its before-state reported, or fixing one
        # reveals the next only on the following run. (Measured: r6 was
        # refused as hand-formatted and its empty logging went unreported.)
        reasons = []
        if hostvars.to_yaml(doc) != text:
            reasons.append("the file is hand-formatted (it does not round-trip "
                           "through to_yaml): writing it would silently drop "
                           "its comments or layout -- normalise it first: Normalise "
                           "the formatting… on its Configuration tab")

        mismatched = []
        for step in steps:
            have = get_path(doc, step["path"])
            if _norm(have) != _norm(step["before"]):
                mismatched.append({
                    "path": ".".join(map(str, step["path"])),
                    "expected": step["before"], "has": have})
        if mismatched:
            reasons.append("its current intent is not what the change expects")
        if reasons:
            refuse("; ".join(reasons), mismatched=mismatched)
            continue

        after = copy.deepcopy(doc)
        unset = [".".join(map(str, s["path"])) for s in steps
                 if not set_path(after, s["path"], s["after"])]
        if unset:
            refuse("the change could not be applied at " + ", ".join(unset))
            continue
        new_text = hostvars.to_yaml(after)

        gate = hostvars.syslog_block_problems(after)
        gate += [f"unknown interface key {k!r} (interfaces[{i}])"
                 for i, k in hostvars.unknown_interface_keys(after)]
        gate += hostvars.description_problems(after)                  # C428
        gate += [m for _n, m in hostvars.contradiction_problems(after)]  # C1429
        gate += hostvars.archive_problems(after)                      # H22
        gate += hostvars.privilege_exec_problems(after)               # reads alone, 2 to 14
        gate += untyped_new_acls(doc, after)                          # C4482
        try:
            hostvars.assert_printable(new_text, host)
            hostvars.assert_no_secret_values(new_text, host)
        except ValueError as exc:
            gate.append(str(exc))
        # The sign-in account's reference is that account's alone (C2289), the editor's rule.
        from modules.nsot import intent_edit, secret_refs
        gate += [f"account {a} names {r}: {secret_refs.managed_words(r)}"
                 for a, r in secret_refs.shared_managed(
                     after, intent_edit._signs_in_as(list_name, host))]  # noqa: SLF001
        # A VLAN added where no VLAN database is declared or measured (C2043): the one check
        # every intent write path asks, its words the intent patch's and the editor's.
        vlans = vlan_capability.judge(list_name, host, doc, after, subject="the change")
        if not vlans["ok"]:
            gate.append(vlans["error"])
        if gate:
            refuse("the result would be refused: " + "; ".join(gate))
            continue

        try:
            before_render, _d, _r = render(host, doc)
            after_render, deployable, reasons = render(host, after)
        except Exception as exc:               # noqa: BLE001
            refuse(f"the result does not render: {type(exc).__name__}: {exc}")
            continue

        delta = _render_delta(before_render, after_render)
        key = _norm(delta)
        groups.setdefault(key, {"delta": delta, "devices": []})["devices"].append(host)
        report["accepted"].append({
            # `was` and `text`: the intent before and after, for a screen that draws its diff.
            "device": host, "blob": _blob(text), "was": text, "text": new_text,
            "deployable": deployable, "blocking_reasons": list(reasons),
            "render_delta": delta})

    report["groups"] = sorted(
        ({"devices": g["devices"], **g["delta"]} for g in groups.values()),
        key=lambda g: (-len(g["devices"]), g["devices"]))
    n, k = len(report["accepted"]), len(report["groups"])
    report["headline"] = (
        f"{_counted(n, 'device')}, {_counted(k, 'group')}"
        + (f", {len(report['refused'])} refused" if report["refused"] else ""))
    report["hash"] = _plan_hash(report)
    return report


def _counted(n: int, noun: str) -> str:
    """C901: "1 device, 2 groups", never "device(s)/group(s)" (`words.counted`)."""
    from modules import words

    return words.counted(n, noun)


def untyped_new_acls(before: dict, after: dict) -> list:
    """The access lists *after* adds that carry no ``type`` (C4482): an access list made by a
    field step (``acls.<name>.entries``) has none, and an access list is keyed and rendered by
    its type (`intent_layers.KEY_FIELDS`, the template's access-list block). Never guessed: the
    words name the whole form that adds one."""
    had = {a.get("name") for a in (before or {}).get("acls") or [] if isinstance(a, dict)}
    return [f"access list {a.get('name')} names no type: set acls.{a.get('name')} whole, with "
            "its type and entries ({type, entries}), to add it"
            for a in (after or {}).get("acls") or []
            if isinstance(a, dict) and a.get("name") not in had and not a.get("type")]


def _plan_hash(report: dict) -> str:
    material = {"accepted": [(a["device"], a["blob"], a["text"])
                             for a in report["accepted"]],
                "refused": sorted(r["device"] for r in report["refused"]),
                "steps": report["steps"]}
    return hashlib.sha256(_norm(material).encode()).hexdigest()[:16]


def apply(list_name: str, repo: str, devices: list, steps: list,
          confirmed_hash: str, *, render, eligible=None, summary: str,
          actor: str) -> dict:
    """Recompute, compare with what the operator saw, write, ONE commit: all under the
    repository's lock (CONCURRENCY_AUDIT R15), so an editor commit cannot land between the
    hash check and this commit and be overwritten."""
    from modules.nsot.repo import repo_lock

    if not (summary or "").strip():
        return {"ok": False, "error": "a one-line summary is required -- it "
                                      "becomes the commit subject"}
    with repo_lock(repo):
        return _apply_locked(list_name, repo, devices, steps, confirmed_hash, render=render,
                             eligible=eligible, summary=summary, actor=actor)


def _apply_locked(list_name: str, repo: str, devices: list, steps: list, confirmed_hash: str,
                  *, render, eligible, summary: str, actor: str) -> dict:
    from modules.nsot import hostvars
    from modules.nsot.repo import save_host_vars

    report = plan(repo, devices, steps, render=render, eligible=eligible,
                  summary=summary, list_name=list_name)
    if not report["ok"]:
        return report
    if report["hash"] != confirmed_hash:
        # The comparison this made, never a guess at why its operands differ
        # (the operator, 2026-10-01: a mistyped hash read "the intent changed").
        return {"ok": False, "error": (
            f"that hash doesn't match the preview: you gave {confirmed_hash}, and the "
            f"preview computed now gives {report['hash']}. Nothing was written. A hash "
            "from another preview, a typing slip, or intent that moved since all read "
            "this way: re-run the preview and apply with the hash it prints."),
            "confirmed_hash": confirmed_hash, "current_hash": report["hash"]}
    if not report["accepted"]:
        return {"ok": False, "error": "no device accepted the change",
                "refused": report["refused"]}

    # The commit stages exactly the files it writes (`save_host_vars`, C175), but a failed
    # commit puts each file back from HEAD (C106), which would discard a hand edit nobody
    # committed, and an edit beside this change would be read by no one (readers take what is
    # committed): it starts only from a clean host_vars/ (C337: the reason said again).
    from modules.nsot.repo import git
    rc, dirty, _err = git(repo, "status", "--porcelain", "--", "host_vars")
    if rc != 0 or dirty.strip():
        return {"ok": False, "error": (
            "host_vars/ has uncommitted changes, which a failed commit's put-back from the last "
            "commit could discard and which nothing reads: " + (dirty.strip() or "status failed")
            + ". Commit or discard them first.")}

    written = []
    for entry in report["accepted"]:
        hostvars.write_committed_text(repo, entry["device"], entry["text"])
        written.append(entry["device"])
    refused = sorted(r["device"] for r in report["refused"])
    message = (f"host_vars: {summary.strip()} ({_counted(len(written), 'device')}, "
               f"{_counted(len(report['groups']), 'group')})")
    trailers = [f"Operation: {_norm(steps)[:500]}"]
    if refused:
        trailers.append(f"Refused: {','.join(refused)}")
    result = save_host_vars(list_name, written, actor=actor, message=message,
                            source="bulk-intent", extra_trailers=trailers)
    if not result.get("ok"):
        # A failed commit leaves NOTHING written (register C106): the files
        # stayed on disk, uncommitted, while the CLI printed "REFUSED", which
        # reads as nothing having happened. host_vars/ was clean when this
        # began (checked above), so HEAD holds exactly what each file was.
        left = _put_back(repo, written)
        error = result.get("error") or "the commit did not complete"
        return {"ok": False, "devices": [], "refused": refused,
                "headline": report["headline"], "left_uncommitted": left,
                "error": ((f"LEFT UNCOMMITTED: {', '.join(left)} could not be put back; "
                           "discard with `git checkout HEAD -- <path>` in the repository. "
                           if left else "")
                          + f"The commit failed ({error}). "
                          + ("" if left else f"The {W.counted(len(written), 'file')} written were "
                             "put back as committed: nothing changed."))}
    return {"ok": True, "commit": result.get("commit", ""),
            "error": "", "devices": written,
            "refused": refused, "headline": report["headline"]}


def _put_back(repo: str, devices: list) -> list:
    """Restore each device's intent file to its committed text (or remove it
    if it was new). Returns the repo-relative paths it could NOT restore."""
    import os

    from modules.nsot import hostvars

    left = []
    for device in devices:
        path = hostvars.committed_path(repo, device)
        try:
            text, _state = hostvars.committed_at_head(repo, device)
            if text is None:
                if os.path.exists(path):
                    os.remove(path)
            else:
                with open(path, "w", encoding="utf-8", newline="") as fh:
                    fh.write(text)
        except OSError:
            left.append(os.path.relpath(path, repo))
    return left
