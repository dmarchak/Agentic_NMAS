"""Mode B: remove a line the device has and intent does not (7.3 step 2).

Every deploy is merge-only and a restore is additive, so until this module a
line on the device that intent lacks could leave only by a person on the
console, or by being adopted into intent. "A hand change becomes permanent in
the record until someone undoes it by hand" (the operator, 2026-09-28). Four
places waited on it: r2's `load-interval 30`, which denies every baseline;
C12's heartbeat block, add-only; C139's old community after a rotation; and a
restore's residue, reported as "will NOT be removed".

This module is the COMPUTATION, and nothing here connects to anything:

- :func:`candidates` lists what CAN be selected for removal. It lists residue
  lines (on the device, not mentioned by the target) and whole stanzas whose
  header the target lacks, as one unit with the stanza's children listed.
- :func:`removal_program` turns the units a person SELECTED into the exact
  program, refusing each unit it will not remove, with the reason.

**Selected, never inferred.** Nothing here removes "everything intent lacks".
A person chooses each unit, with a reason. Converging a device to intent
automatically would decide, for the person, which side of a departure is
right. That is the one decision the tool is built to leave with a person
(C184's two resolutions).

**Verbatim.** A removal is ``no`` plus the device's own line, never a rebuilt
one (onboarding's rule for the RW community, generalised): a rebuilt line
drops an ACL, a view or a spacing the device has, and then it does not match.
A line that is itself a ``no`` is removed by its positive form.

**Refused, with the reason, never guessed** (the classes and why):

- A construct IOS will not remove, or removes differently: a physical
  interface (``default interface`` resets one; not built), a ``line`` stanza,
  ``hostname``, ``version``, the boot markers.
- A NUMBERED access-list entry: ``no access-list 10 permit ...`` deletes the
  WHOLE of list 10 on IOS, not the one entry.
- The path the tool reaches the device on. A rollback would travel over the
  thing being changed (the repair-path class): the management interface's
  stanza, the vty lines, SSH, AAA, the RSA key, a default gateway, and a
  static route that may be the manager's path: a default route, a route whose
  destination holds an address of this host (the manager), and a route to the
  next hop of one of those, recursively; a route line that cannot be read as
  one is refused too (C1422: every static route was refused, so a stale /32
  to a retired device could not leave).
- An account: removing one is retirement's or rotation's job, never a residue
  clean-up.
- A named object something else still uses (a prefix-list a neighbour
  references, a VRF its interfaces sit in): removing a VRF strips the
  addresses from every member interface. Conservative on purpose: any other
  line naming the object refuses, and the reason names that line.

**Allowed only where MEASURED** (the operator, 2026-09-28: "ask the platform
rather than reason about it; this is the one part of Mode B where being wrong
destroys config rather than refusing to"). `no <exact line>` can do more than
undo the line: `no access-list 10 <entry>` deletes the whole list, and the
same shape is suspected of a BGP neighbour's `remote-as` (the whole
neighbour), of `logging buffered` (turns logging off rather than restoring
the default), and of entries in any list. So a line is removed only if it
matches a SHAPE (:data:`SHAPES`) that `scripts/nmas-removal-probe` measured on
the device's PLATFORM, on a device, removing exactly that line and nothing
else (``removal_measured.json``). Anything else is refused as unmeasured,
naming the probe. An allowlist, the C61 lesson: a command added later cannot
outgrow it.

A line in a secret position is removable, and flagged ``secret_position``, so
the preview can require a stated reason for it the way C79 does. The flag is
set from `redact.redact_positional`, the same slots every mask uses.
"""

import ipaddress
import json
import logging
import os
import re
from typing import NamedTuple

log = logging.getLogger(__name__)

#: Interface kinds that can be created, and therefore removed, with
#: `no interface <name>`. Anything else is physical: `default interface`.
VIRTUAL_INTERFACES = ("Loopback", "Tunnel", "Vlan", "Port-channel", "BDI",
                      "Virtual-Template", "NVE", "Virtual-PPP", "Dialer")

#: `logging buffered`: retired from the probe (`UNREMOVABLE`), its record still read by a rollback
#: (`RETIRED_SHAPES`, C2763). One pattern for both.
LOGGING_BUFFERED = r"^logging buffered\b"

#: Global lines and headers IOS will not remove with `no`, each with why.
UNREMOVABLE = (
    (re.compile(r"^hostname\b"), "the hostname cannot be removed, only changed in intent"),
    (re.compile(r"^version\b"), "the image version is not configuration"),
    (re.compile(r"^boot-(start|end)-marker\b"), "a boot marker is not configuration"),
    (re.compile(r"^line\s"), "a line stanza cannot be removed; change its settings instead"),
    (re.compile(r"^end$"), "`end` is not configuration"),
    (re.compile(r"^banner\s"), "a banner spans lines the line model cannot represent"),
    (re.compile(r"^crypto pki\b"), "a trustpoint or certificate body spans lines, and is "
                                   "the device's own"),
    # MEASURED, and retired from the probe so no run dirties a device to learn
    # it again (the operator, 2026-09-28).
    (re.compile(LOGGING_BUFFERED),
     "measured on IOS (s4, 2026-09-29): `no logging buffered <n>` turns buffered "
     "logging OFF and leaves `no logging buffered` behind, a state neither the device had "
     "nor intent names. Its absence means the platform default, and restoring a default is "
     "`default <command>`, which is not built"),
)


class Shape(NamedTuple):
    """A kind of line whose removal can be measured: where it sits
    (``context``), whether it is a line or a stanza, the pattern, and (where
    two behaviours share a context) the HEADER it sits under. IOS-XE shows a
    numbered ACL as `ip access-list standard 97` with numbered entries, the
    same context as a named ACL's; without the header both would read one
    measurement, and a destructive one could borrow a safe one's (the
    operator, r3's run, 2026-09-29)."""
    key: str
    context: str
    kind: str
    pattern: str
    header: str = ""
    #: The command whose `no` removes every form of the line, where IOS treats the line's
    #: options as modifiers of one setting: `no max-metric router-lsa external-lsa` removes
    #: only the option and leaves `max-metric router-lsa` (measured on r2 and s1, 2026-10-07),
    #: so the whole setting is removed by its bare form. Empty: `no` plus the line itself.
    negation: str = ""


#: Every shape the probe measures, including the ones SUSPECTED of removing
#: more than their line: they are measured so the record shows why they are
#: refused, never assumed. A line matching none is refused as unmeasured.
SHAPES = (
    Shape("interface.load-interval", "interface", "leaf", r"^load-interval \d+$"),
    Shape("interface.description", "interface", "leaf", r"^description .+$"),
    Shape("global.snmp-server-community", "global", "leaf",
          r"^snmp-server community \S+( view \S+)? (RO|RW)( \S+)?$"),
    Shape("global.logging-host", "global", "leaf", r"^logging host \S+( .+)?$"),
    # The monitoring profile's superseded lines (P.9): a device can hold
    # several of each, so a profile line is ADDED beside an old one and the
    # old one is offered for removal. Unmeasured until the operator's probe
    # run, so refused, naming that, until then.
    Shape("global.ntp-server", "global", "leaf", r"^ntp server \S+( .+)?$"),
    Shape("global.snmp-server-host", "global", "leaf", r"^snmp-server host \S+( .+)?$"),
    # A global FLAG (the operator, 2026-09-30: r6 holds `cdp run` its intent no
    # longer has). Whether `no cdp run` removes the line or leaves `no cdp run`
    # behind depends on the platform's default, so it is measured per
    # platform like every shape, and refused until it is.
    Shape("global.cdp-run", "global", "leaf", r"^cdp run$"),
    Shape("global.event-manager-applet", "global", "stanza", r"^event manager applet \S+( .+)?$"),
    Shape("global.ip-prefix-list-entry", "global", "leaf",
          r"^ip prefix-list \S+ seq \d+ (permit|deny) .+$"),
    Shape("global.route-map-sequence", "global", "stanza",
          r"^route-map \S+ (permit|deny) \d+$"),
    Shape("global.numbered-acl-entry", "global", "leaf", r"^access-list \d+ .+$"),
    Shape("numbered-acl.list-entry", "ip access-list", "leaf",
          r"^(\d+ )?(permit|deny|remark) .+$",
          header=r"^ip access-list (standard|extended) \d+$"),
    Shape("named-acl.entry", "ip access-list", "leaf", r"^(\d+ )?(permit|deny|remark) .+$",
          header=r"^ip(v6)? access-list (?:(?:standard|extended) )?(?!\d+$)\S+$"),
    Shape("bgp.neighbor-remote-as", "router bgp", "leaf", r"^neighbor \S+ remote-as \d+$"),
    # An IP SLA operation (2026-10-01): IOS refuses to modify a RUNNING one,
    # so changing it is delete, re-create, reschedule (modules/nsot/recreate.py).
    # `no ip sla N` is expected to take the operation's OWN schedule line with
    # it (the probe declares that line a companion), and nothing else: exact
    # means exactly the operation and its schedule.
    Shape("global.ip-sla-operation", "global", "stanza", r"^ip sla \d+$"),
    # The lines a change commonly ADDS, so that undoing it is one action (C531 part 1, the
    # operator 2026-10-06: undoing r2's and s2's drain took four hand edits). The drain lines
    # first: OSPF's stub-router advertisement in every form, a RIP offset, an OSPF cost, a
    # RIPng default origination; then a static route and `shutdown`.
    Shape("ospf.max-metric", "router ospf", "leaf", r"^max-metric router-lsa( .+)?$",
          negation="max-metric router-lsa"),
    Shape("ospfv3.max-metric", "ipv6 router ospf", "leaf", r"^max-metric router-lsa( .+)?$"),
    Shape("rip.offset-list", "router rip", "leaf", r"^offset-list \S+ (in|out) \d+( \S+)?$"),
    # One shape per address family, so each is recorded on its own: vIOS-L2 rejects the IPv6
    # form and takes the IPv4 one (s1, 2026-10-07).
    Shape("interface.ospf-cost", "interface", "leaf", r"^ip ospf cost \d+$"),
    # Lab 10's R3 heal and V1 (C2373, H11; board H section 15): an OSPF authentication change
    # undone is these two interface lines and, for V1's rollback, `router ospf`'s `network`.
    # Each is measured before Mode B may remove it; the key's value is a secret, masked on the
    # way out like every key.
    Shape("interface.ospf-authentication", "interface", "leaf",
          r"^ip ospf authentication( message-digest| null)?$"),
    Shape("interface.ospf-message-digest-key", "interface", "leaf",
          r"^ip ospf message-digest-key \d+ md5( \d)? \S+$"),
    Shape("ospf.network", "router ospf", "leaf", r"^network \S+ \S+ area \S+$"),
    Shape("interface.ipv6-ospf-cost", "interface", "leaf", r"^ipv6 ospf cost \d+$"),
    Shape("interface.ipv6-rip-default-originate", "interface", "leaf",
          r"^ipv6 rip \S+ default-information (originate|only)( metric \d+)?$"),
    Shape("interface.shutdown", "interface", "leaf", r"^shutdown$"),
    # An interface's hold queue (C1521, the operator 2026-10-21): C1485 deploys
    # `hold-queue 256 out` to a switch's port, the management uplink among them, and only a
    # measured removal makes taking it back a Mercury operation rather than a console one.
    Shape("interface.hold-queue", "interface", "leaf", r"^hold-queue \d+ (in|out)$"),
    # IP event dampening (H22, docs/HEAL_TO_INTENT.md 19.4): the dampening proposal's rollback
    # is `restore_program` of this shape, so it is refused by name until the probe measures it
    # on each dialect. The bare line only, as intent models it (N19).
    Shape("interface.dampening", "interface", "leaf", r"^dampening$"),
    # Measured like every shape; a static route that may be the manager's path stays REFUSED
    # by the repair-path class (`_management_routes`, C1422, C531 part 2).
    Shape("global.ip-route", "global", "leaf", r"^ip route .+$"),
    Shape("global.ipv6-route", "global", "leaf", r"^ipv6 route .+$"),
    # An ACL added outside intent and the line applying it (C2822, C2839; H11 W7's inbound
    # ACL on an interface): self-healing's one unit removes both, the application then the
    # ACL, so each is measured before Mode B may remove it, one shape per address family for
    # the application.
    Shape("interface.ip-access-group", "interface", "leaf", r"^ip access-group \S+ (in|out)$"),
    Shape("interface.ipv6-traffic-filter", "interface", "leaf",
          r"^ipv6 traffic-filter \S+ (in|out)$"),
    Shape("global.named-acl", "global", "stanza",
          r"^ip(v6)? access-list (?:(?:standard|extended) )?(?!\d+$)\S+$"),
    # A dial-out telemetry subscription's receiver (C2838): the re-subscribe operation
    # (modules/heal/resubscribe.py) removes it and adds it back, the operator's recovery for a
    # stream stuck after its path came back. Measured by the operator's hand run on a lab
    # C8000v (IOS-XE), 2026-11-08 (C2838's amendment), recorded in removal_measured.json; every
    # run of the operation measures it again (the removal's read-back, exactly that line).
    Shape("telemetry.receiver", "telemetry ietf subscription", "leaf",
          r"^receiver ip address \S+ \d+( protocol \S+)?( .+)?$"),
    # A VLAN (C1691): intent's `remove_vlan` reaches a device only as Mode B's removal of its
    # stanza, so `no vlan N` is measured where a switch holds its VLANs in its configuration
    # (VTP transparent); a VLAN whose `interface VlanN` carries the management address is
    # refused as the management path (`_refusal`). A VLAN with no line under it (no name) is
    # read as a single line, not a stanza, so it is its own shape, measured on its own.
    Shape("global.vlan", "global", "stanza", r"^vlan \d+$"),
    Shape("global.vlan-unnamed", "global", "leaf", r"^vlan \d+$"),
)

#: What a measurement found, in words.
RESULT_WORDS = {
    "exact": "removes exactly that line",
    "broader": "removes MORE than that line",
    "different": "changes other configuration",
    "incomplete": "does not remove the line",
    "overrides_default": ("leaves the device OFF its default: `no` turns the feature off "
                          "instead of restoring the default, and leaves a `no` line"),
    "refused": "is rejected by the device",
    "unsupported": ("is not a command this platform takes: it rejected the line itself, so "
                    "there is nothing to remove"),
    "failed": "could not be measured",
}

MEASURED_FILE = os.path.join(os.path.dirname(__file__), "removal_measured.json")


def measured() -> dict:
    """``{"state": absent|unreadable|ok, "by_dialect": {dialect: {key: row}}}``.
    Absent and unreadable are different answers, and neither allows anything."""
    if not os.path.exists(MEASURED_FILE):
        return {"state": "absent", "by_dialect": {}, "unmeasured": {}}
    try:
        with open(MEASURED_FILE, encoding="utf-8") as fh:
            doc = json.load(fh)
        # `unmeasured`: shapes a run could not measure, with why. Never a
        # platform fact, and never allowing anything: only the refusal's words.
        return {"state": "ok", "by_dialect": doc.get("by_dialect") or {},
                "unmeasured": doc.get("unmeasured") or {}}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "by_dialect": {}, "unmeasured": {}, "error": str(exc)}


def _in_context(context: str, chain: tuple) -> bool:
    if context == "global":
        return not chain
    if len(chain) != 1:
        return False
    return chain[0].startswith({"interface": "interface ", "ip access-list": "ip access-list ",
                                "router bgp": "router bgp ", "router ospf": "router ospf ",
                                "ipv6 router ospf": "ipv6 router ospf ",
                                "router rip": "router rip",
                                "telemetry ietf subscription": "telemetry ietf subscription "
                                }.get(context, "\0"))


def shape_for(chain, line: str, kind: str, shapes=None):
    """The measured shape this line is an instance of, or None: among *shapes*, by default
    the ones the probe measures (`SHAPES`)."""
    text = line.strip()
    for shape in SHAPES if shapes is None else shapes:
        if shape.kind == kind and _in_context(shape.context, tuple(chain)) \
                and re.search(shape.pattern, text) \
                and (not shape.header or bool(chain) and re.search(shape.header, chain[0])):
            return shape
    return None


#: Where a shape's line sits, as a person says it (`shape_words`).
CONTEXT_WORDS = {"global": "a global", "interface": "an interface's",
                 "ip access-list": "an access list's", "router ospf": "OSPF's",
                 "ipv6 router ospf": "OSPFv3's", "router bgp": "BGP's", "router rip": "RIP's",
                 "telemetry ietf subscription": "a telemetry subscription's"}


def shape_words(shape: "Shape") -> str:
    """A shape as a person reads it (C3506): where its line sits and the command it starts with,
    "an interface's `ip access-group` line", never its key; a line that starts with no fixed
    command ("permit ..." or "deny ...") is said by its key's last part, "an access list's
    entry"."""
    command = []
    for token in shape.pattern.lstrip("^").split(" "):
        # A word the pattern ends on ("shutdown$"), or one an optional group of further words
        # follows ("authentication( message-digest| null)?"), is whole; a word a group changes
        # ("ip(v6)?") is not, and ends the command before it.
        word, group = re.match(r"([^($]*)(.*)", token).groups()
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", word) or group not in ("", "$", "("):
            break
        command.append(word)
        if group:
            break
    where = CONTEXT_WORDS.get(shape.context, f"a {shape.context}")
    if command:
        return f"{where} `{' '.join(command)}` line"
    return f"{where} {shape.key.split('.', 1)[-1].replace('-', ' ')}"


def _unmeasured(chain, line: str, kind: str, dialect: str) -> str:
    """Why this unit may not be removed on *dialect* yet, or "". In a person's words (C3506):
    the shape by `shape_words` and the platform by its name, never a shape's key or the host
    command that measures it, since no Mercury screen runs that measurement yet (C1366)."""
    from modules.nsot.platform import FACT_WORDS

    shape = shape_for(chain, line, kind)
    if shape is None:
        return ("no measured shape covers this line: what `no` does to it on the platform "
                "is not known, so nothing is sent")
    if not dialect:
        return "the device's platform is not known, and removal is measured per platform"
    named = FACT_WORDS.get(dialect, dialect)
    record = measured()
    if record["state"] == "unreadable":
        return f"the removal measurements could not be read ({record.get('error')})"
    row = (record["by_dialect"].get(dialect) or {}).get(shape.key)
    if not row:
        why = ((record.get("unmeasured") or {}).get(dialect) or {}).get(shape.key) or {}
        return (f"removing {shape_words(shape)} has not been measured on {named}"
                + (f" ({why.get('device')}, {why.get('at')}: {why.get('reason')})"
                   if why.get("reason") else ""))
    if row.get("result") != "exact":
        return (f"measured on {named} ({row.get('device')}, {row.get('at')}): `no <line>` "
                f"{RESULT_WORDS.get(row.get('result'), row.get('result'))}"
                + (f": {row['detail']}" if row.get("detail") else ""))
    return ""

def shape_refusal(chain, line: str, kind: str, dialect: str) -> str:
    """Why *line* under *chain* may not be removed on *dialect* yet, by Mode B's one gate
    (its measured shape), or "": what a caller asks before it offers a change whose undo is
    that removal (self-healing's dampening proposal, H22: `interface.dampening`)."""
    return _unmeasured(tuple(chain), line, kind, dialect)


#: Shapes measured once and retired from the probe (`UNREMOVABLE` says why), whose record a
#: rollback still reads: `no logging buffered <n>` leaves buffered logging OFF (C2763).
RETIRED_SHAPES = (
    Shape("global.logging-buffered", "global", "leaf", LOGGING_BUFFERED),
)

#: The measured results whose `no` form leaves the device somewhere the push did not find it.
#: `broader` only where the configuration held more of what it removes (`_takes_more`); not
#: `refused`, `unsupported` or `failed` (rejected, never landed, or not measured): negated as
#: before, a rejected undo raising where it is sent.
ROLLBACK_HARMFUL = ("broader", "different", "incomplete", "overrides_default")


def _takes_more(text: str, pre_config: str) -> bool:
    """Would a `broader` removal of *text* take a line the device held? A numbered list's
    entry (`access-list 10 permit …`, the one `broader` shape) removes the whole list: only
    when the configuration held another entry of it. A list the push created is undone
    whole, which is exactly what it added."""
    lead = " ".join(text.split()[:2]) + " "
    return any(held.startswith(lead) and held.strip() != text
               for held in (pre_config or "").splitlines())


def rollback_refusal(chain, line: str, dialect: str, pre_config: str = "") -> str:
    """Why a rollback must not undo *line*, a line a deploy added that the device held nothing
    for, by its `no` form on *dialect*, or "" (C2763). Only a MEASURED harmful result refuses
    (`ROLLBACK_HARMFUL`): the rollback negates every other added line as before, since leaving
    each line no probe has measured would leave every failed push in place. The line is left on
    the device and said, never negated into a state neither the device nor intent had."""
    if not dialect:
        return ""
    chain = tuple(chain)
    text = line.strip()
    shape = shape_for(chain, text, "leaf") or shape_for(chain, text, "leaf", RETIRED_SHAPES)
    if shape is None:
        return ""
    record = measured()
    if record["state"] == "unreadable":
        log.warning("removal: a rollback reads no measurement for %s (%s): negated as before",
                    shape.key, record.get("error"))
    row = (record["by_dialect"].get(dialect) or {}).get(shape.key) or {}
    result = row.get("result")
    if result not in ROLLBACK_HARMFUL or (result == "broader"
                                          and not _takes_more(text, pre_config)):
        return ""
    from modules.nsot.platform import FACT_WORDS

    return (f"its undo, `no {text}`, was measured on {FACT_WORDS.get(dialect, dialect)} "
            f"({row.get('device')}, {row.get('at')}): it "
            f"{RESULT_WORDS.get(row.get('result'), row.get('result'))}")


#: The management path, at the global level. Each may be how the tool
#: reaches the device, and a removal that breaks it cannot be undone by the
#: tool (the rollback would travel over it).
MANAGEMENT_GLOBAL = (
    (re.compile(r"^ip ssh\b"), "SSH is how the tool reaches the device"),
    (re.compile(r"^aaa\b"), "AAA decides whether the tool can log in"),
    (re.compile(r"^crypto key\b"), "the RSA key is what SSH runs on"),
    (re.compile(r"^ip domain[ -]name\b"), "the RSA key depends on the domain name"),
    (re.compile(r"^ip default-gateway\b"), "the default gateway may be the path to the manager"),
)

#: A global static route: its family, then what follows `route` (past any `vrf <name>`).
STATIC_ROUTE = re.compile(r"^(?P<family>ip|ipv6) route (?:vrf \S+ )?(?P<rest>.+)$")


def host_addresses() -> list:
    """This host's own addresses, both families (loopback and link-local left out), read every
    time: the addresses the manager is reached at, its source address among them, measured
    rather than declared (C1422)."""
    import socket

    import psutil

    out = []
    for _name, entries in psutil.net_if_addrs().items():
        for a in entries:
            if a.family not in (socket.AF_INET, socket.AF_INET6):
                continue
            try:
                ip = ipaddress.ip_address(a.address.split("%")[0])
            except ValueError:
                continue
            if not (ip.is_loopback or ip.is_link_local):
                out.append(str(ip))
    return out


def _route(text: str):
    """``(destination network, [next-hop addresses])`` of a static route line, or None when the
    line cannot be read as one (`ip route static bfd …`, a profile)."""
    m = STATIC_ROUTE.match(text)
    if not m:
        return None
    words = m.group("rest").split()
    try:
        if m.group("family") == "ip":
            if len(words) < 2:
                return None
            dest = ipaddress.ip_network(f"{words[0]}/{words[1]}", strict=False)
            rest = words[2:]
        else:
            dest = ipaddress.ip_network(words[0], strict=False)
            rest = words[1:]
    except ValueError:
        return None
    hops = []
    for w in rest:
        try:
            hops.append(ipaddress.ip_address(w))
        except ValueError:
            continue
    return dest, hops


def _management_routes(running: list, addresses) -> dict:
    """``{route line: why}`` for every global static route that may be the path to the manager
    (C1422, C531 part 2), judged by what the route REACHES, never by its next hop's subnet:

    - a default route (`0.0.0.0 0.0.0.0`, `::/0`), which reaches everything;
    - a route whose destination holds one of *addresses* (this host's own, `host_addresses`);
    - a route whose destination holds the next hop of a route above, recursively (removing it
      would leave the protected route unresolved);
    - a route line that cannot be read as one.

    *addresses* None means this host's addresses could not be read: every static route is then
    refused, saying so. A route the device learns by a routing protocol is not configuration
    and is never offered for removal."""
    routes = []
    for line, chain in running:
        text = line.strip()
        if chain or not STATIC_ROUTE.match(text):
            continue
        routes.append((text, _route(text)))
    out = {}
    if addresses is None:
        return {text: ("a static route may be the path to the manager: this host's addresses "
                       "could not be read, so which routes reach it is not known")
                for text, _r in routes}
    targets = []
    for a in addresses:
        try:
            targets.append((ipaddress.ip_address(a), f"{a}, an address of this host (the "
                                                     "manager)"))
        except ValueError:
            continue
    for text, parsed in routes:
        if parsed is None:
            out[text] = "a static route may be the path to the manager: this line is not read as one"
        elif parsed[0].prefixlen == 0:
            out[text] = f"a default route ({parsed[0]}) may be the path to the manager"
    changed = True
    while changed:
        changed = False
        for text, parsed in routes:
            if parsed is None:
                continue
            dest, hops = parsed
            if text not in out:
                hit = next(((a, said) for a, said in targets
                            if a.version == dest.version and a in dest), None)
                if hit is None:
                    continue
                out[text] = f"its destination {dest} holds {hit[1]}"
                changed = True
            for h in hops:
                if all(h != a for a, _said in targets):
                    targets.append((h, f"{h}, the next hop of `{text}`"))
                    changed = True
    return out

ACCOUNT = re.compile(r"^(username\s|enable (secret|password)\b)")
NUMBERED_ACL = re.compile(r"^access-list\s+\d+\s")

#: Headers or lines that DEFINE a named object, and the group holding the name.
DEFINES = (
    re.compile(r"^ip(v6)? access-list (?:(?:standard|extended)\s+)?(?P<name>\S+)"),
    re.compile(r"^ip(v6)? prefix-list (?P<name>\S+)\s"),
    re.compile(r"^route-map (?P<name>\S+)"),
    re.compile(r"^vrf definition (?P<name>\S+)"),
    re.compile(r"^ip vrf (?P<name>\S+)"),
    re.compile(r"^class-map (?:match-\S+\s+)?(?P<name>\S+)"),
    re.compile(r"^policy-map (?P<name>\S+)"),
    re.compile(r"^key chain (?P<name>\S+)"),
    re.compile(r"^object-group \S+ (?P<name>\S+)"),
)


def _chains(config: str) -> list:
    """``[(line, chain)]``, the same section model the merge and the rollback
    use, so a removal is placed where they place an addition."""
    from modules.nsot.deploy import _section_chains
    return [(line, tuple(chain)) for line, chain in _section_chains(config)]


def _headers(entries: list) -> set:
    return {chain[:depth + 1] for _line, chain in entries for depth in range(len(chain))}


def candidates(target_config: str, running_config: str) -> list:
    """What can be selected for removal: ``[{"chain", "line", "kind",
    "children"}]``. A stanza whose header the target lacks is ONE unit
    (``kind: "stanza"``), with its children listed and never offered
    separately, because removing the header removes them. Every other residue
    line is a ``leaf``. The residue is `classify_diff`'s, so what the preview
    calls "will NOT be removed" and what can be selected are the same set."""
    from modules.nsot.deploy import classify_diff
    from modules.nsot import ifnames

    running = _chains(running_config)
    target = _chains(target_config)
    target_present = {chain + (line,) for line, chain in target} | _headers(target)
    headers = _headers(running)
    residue = {ifnames.canonicalise_line(r.rstrip())
               for r in classify_diff(target_config, running_config)["residue"]}

    out, gone = [], []
    for line, chain in running:
        path = chain + (line,)
        if any(path[:len(g)] == g for g in gone):
            continue                     # inside a stanza already offered whole
        if path in headers and path not in target_present:
            children = [l for l, c in running if c[:len(path)] == path]
            out.append({"chain": list(chain), "line": line, "kind": "stanza",
                        "children": children, "id": unit_id(chain, line)})
            # A PHYSICAL interface's stanza cannot be removed (`default
            # interface`, not built), so offering it as one unit would leave
            # its lines unremovable too: its header is offered (and refused,
            # saying why) and each line under it is offered on its own.
            if not (not chain and line.startswith("interface ") and _is_physical(line)):
                gone.append(path)
        elif path not in headers and line in residue and path not in target_present:
            out.append({"chain": list(chain), "line": line, "kind": "leaf", "children": [],
                        "id": unit_id(chain, line)})
    return out


def unit_id(chain, line: str) -> str:
    """A removable line's ID: its stanza and its text, hashed. The screen
    selects by ID because the plan comes back MASKED, so a browser can never
    echo a secret-position line's real text (C139's old community would have
    been unselectable); what was selected and what was sent are tied by
    something the browser never had to reproduce (the operator, 2026-09-29).
    Computed from the canonical form, so the capture and the plan agree."""
    import hashlib

    from modules.nsot import ifnames
    parts = [ifnames.canonicalise_line(c) for c in chain] + [ifnames.canonicalise_line(line)]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:12]


def resolve(selected: list, captured: str) -> tuple:
    """(units, unresolved): each selected ID (or ``{chain, line}``) as the
    capture holds it. An ID no line on the capture carries is unresolved,
    never guessed: the capture moved, or it was never there."""
    by_id = {unit_id(chain, line): {"chain": list(chain), "line": line}
             for line, chain in _chains(captured)}
    units, missing = [], []
    for s in selected or []:
        if isinstance(s, dict):
            units.append({"chain": list(s.get("chain") or []), "line": s.get("line", "")})
        elif s in by_id:
            units.append(by_id[s])
        else:
            missing.append(s)
    return units, missing


def _negate(line: str) -> str:
    indent = line[:len(line) - len(line.lstrip())]
    text = line.strip()
    if text.startswith("no "):
        return indent + text[3:]
    return indent + "no " + text


def _same_address(text: str, mgmt_ip: str) -> bool:
    """Whether *text* (an address, perhaps with its ``/len``) is *mgmt_ip*, IPv4 or IPv6,
    compared as addresses (``2001:DB8::2/64`` is ``2001:db8::2``)."""
    try:
        return bool(mgmt_ip) and (ipaddress.ip_address(text.split("/")[0])
                                  == ipaddress.ip_address(mgmt_ip))
    except ValueError:
        return False


def virtual_holds(words: list, mgmt_ip: str) -> bool:
    """Whether an interface line's *words* give it *mgmt_ip* as a first-hop redundancy
    group's virtual address (C4361): ``standby <group> ip|ipv6 <address>`` (HSRP) or ``vrrp
    <group> ip <address>`` (VRRP), compared as addresses. The interface carries that address
    while it is the group's active one, so it may be how the tool reaches the device."""
    return (len(words) >= 4 and words[0] in ("standby", "vrrp") and words[2] in ("ip", "ipv6")
            and _same_address(words[3], mgmt_ip))


def management_path(running: list, mgmt_ip: str) -> dict:
    """THE reading of the interfaces the tool may reach the device through (Mode B's, the heal's
    and a command plan's, one function): ``{header: how}``, each interface header holding the
    address the tool connects to (``ip address`` or ``ipv6 address``, compared as addresses,
    or an HSRP or VRRP group's virtual address, `virtual_holds`, C4361), or
    addressed by DHCP (``ip address dhcp``, ``ipv6 address dhcp``) or by IPv6
    autoconfiguration, whose address is the lease's, so the config cannot show it is not the
    path. *running* is ``[(line, chain)]`` (`_chains`)."""
    out = {}
    for line, chain in running:
        if len(chain) != 1 or not chain[0].startswith("interface "):
            continue
        words = line.split()
        if len(words) < 3:
            continue
        if words[:2] == ["ip", "address"] and (words[2] == "dhcp"
                                                or _same_address(words[2], mgmt_ip)):
            out[chain[0]] = words[2] if words[2] == "dhcp" else mgmt_ip
        elif words[:2] == ["ipv6", "address"] and (words[2] in ("dhcp", "autoconfig")
                                                    or _same_address(words[2], mgmt_ip)):
            out[chain[0]] = words[2] if words[2] in ("dhcp", "autoconfig") else mgmt_ip
        elif virtual_holds(words, mgmt_ip):
            out[chain[0]] = mgmt_ip                     # C4361: HSRP's or VRRP's address
    return out


def _management_interfaces(running: list, mgmt_ip: str) -> set:
    """Interface headers the tool may reach the device through (`management_path`)."""
    return set(management_path(running, mgmt_ip))


def management_refusal(running: list, mgmt_ip: str, interface: str, *, mode: str = "",
                       access_vlan: str = "") -> str:
    """Why *interface* is on the path the tool manages the device through, or ``""``: one of
    `management_path`'s, or an access port (*mode* ``access``) in the VLAN whose ``interface
    VlanN`` is one of them (no ``switchport access vlan`` is VLAN 1, IOS's default). Refusing by
    resemblance is safe."""
    from modules.nsot import ifnames

    vlan = str(access_vlan or "") or ("1" if mode == "access" else "")
    for header, how in management_path(running, mgmt_ip).items():
        name = header.split(None, 1)[1]
        if ifnames.same_interface(name, interface):
            return (f"{interface} is the interface the device is managed through (its "
                    f"configuration gives it {how}), and it is never acted on")
        m = re.fullmatch(r"[Vv]lan(\d+)", name)
        if m and vlan and m.group(1) == vlan:
            return (f"{interface} is an access port in VLAN {vlan}, whose {name} holds the "
                    f"management address ({how}): it may be the management path, so it is "
                    "never acted on")
    return ""


def _is_physical(header: str) -> bool:
    name = header.split(None, 1)[1] if " " in header else ""
    return bool(name) and "." not in name and not name.startswith(VIRTUAL_INTERFACES)


def _refusal(unit: dict, running: list, mgmt_ifaces: set, mgmt_routes: dict = None,
             removed_first=frozenset(), whole: str = None) -> str:
    chain, line = tuple(unit["chain"]), unit["line"]
    text = line.strip()
    top = chain[0] if chain else text
    if not chain:
        if STATIC_ROUTE.match(text):
            why = (mgmt_routes or {}).get(text) if mgmt_routes is not None else (
                "a static route may be the path to the manager")
            if why:
                return "the management path: " + why
        for pattern, why in UNREMOVABLE:
            if pattern.search(text):
                return why
        if text.startswith("interface ") and _is_physical(text):
            return ("a physical interface cannot be removed; `default interface` resets "
                    "one, and that is not built")
        if ACCOUNT.search(text):
            return ("an account is removed by retiring or rotating, never as residue: "
                    "removing the tool's own account locks it out")
        if NUMBERED_ACL.search(text):
            return ("IOS deletes the WHOLE numbered access-list for `no access-list <n> "
                    "...`, not this entry (measured on IOS, s4, 2026-09-29: removing "
                    "`access-list 97 permit 192.0.2.1` also removed `access-list 97 permit "
                    "192.0.2.2`)")
        for pattern, why in MANAGEMENT_GLOBAL:
            if pattern.search(text):
                return "the management path: " + why
        vlan = VLAN_STANZA.fullmatch(text)
        if vlan:
            why = _vlan_refusal(int(vlan.group(1)), running, mgmt_ifaces, removed_first,
                                whole)
            if why:
                return why
    if top in mgmt_ifaces or text in mgmt_ifaces:
        return (f"the management path: {top if chain else text} is the interface the tool "
                "reaches this device on, and a rollback would travel over it")
    if top.startswith("line vty"):
        return "the management path: " + VTY_PATH
    name = _defined_name(text) if not chain else ""
    if name:
        uses = _references(name, unit, running, removed_first)
        if uses:
            return _still_used(name, uses)
    return ""


def _still_used(what: str, uses: list) -> str:
    """The refusal naming up to three of *what*'s remaining uses."""
    return (f"{what} is still used by: " + "; ".join(uses[:3])
            + (f" (and {len(uses) - 3} more)" if len(uses) > 3 else "")
            + ". Remove or change those first")


#: A VLAN's stanza header (`global.vlan`, C1691).
VLAN_STANZA = re.compile(r"vlan (\d+)")


def _vlan_numbers(words: list) -> set:
    """The VLAN numbers in *words* (``10,20,30-32`` and single numbers; `deploy.vlan_list`)."""
    from modules.nsot.deploy import vlan_list

    out = set()
    for word in words:
        out |= vlan_list(word) or set()
    return out


def _vlan_uses(vid: int, running: list, removed_first=frozenset()) -> list:
    """What on this switch still uses VLAN *vid*, as ``header: line`` (C1691). Every interface
    line starting ``switchport`` that names *vid* after its first word holding ``vlan``
    (access, voice, native, private VLAN and mapping lines); a trunk allowed to carry it, by
    an explicit list naming it, by ``all``, ``except`` or ``remove`` (not read), or by no
    list at all (a trunk carries every VLAN); its ``interface VlanN``; a primary VLAN's
    ``private-vlan association``; an RSPAN session's ``remote vlan``. A use this program
    removes first is not a use. Refusing by resemblance is safe."""
    svi = re.compile(rf"interface [Vv]lan{vid}")
    trunks, allowed, uses = {}, {}, []
    for line, chain in running:
        text = line.strip()
        path = chain + (line,)
        if any(path[:len(r)] == r for r in removed_first):
            continue
        words = text.split()
        if not chain:
            if svi.fullmatch(text):
                uses.append(text)
            elif text.startswith("monitor session ") and vid in _vlan_numbers(
                    words[words.index("vlan") + 1:] if "vlan" in words else []):
                uses.append(text)
            continue
        head = chain[0]
        if head.startswith("vlan ") and text.startswith("private-vlan association ") \
                and vid in _vlan_numbers(words[2:]):
            uses.append(f"{head}: {text}")
        if not head.startswith("interface ") or not text.startswith("switchport"):
            continue
        if re.match(r"switchport mode (trunk|dynamic)", text):
            trunks.setdefault(head, text)
        if text.startswith("switchport trunk allowed vlan "):
            rest = words[4:]
            if rest and rest[0] in ("all", "except", "remove") or vid in _vlan_numbers(rest):
                uses.append(f"{head}: {text}")
            allowed[head] = True
            continue
        at = next((i for i, w in enumerate(words) if "vlan" in w), None)
        if at is not None and vid in _vlan_numbers(words[at + 1:]):
            uses.append(f"{head}: {text}")
    for head, mode in trunks.items():
        if head not in allowed:
            uses.append(f"{head}: {mode}, carrying every VLAN")
    return uses


def _vlan_refusal(vid: int, running: list, mgmt_ifaces: set, removed_first=frozenset(),
                  whole: str = None) -> str:
    """Why VLAN *vid* is not removed, or ``""`` (C1691): the switch shares its VLANs by VTP
    (no ``vtp mode transparent`` or ``off``), so the removal would reach every switch in the
    domain; its ``interface VlanN`` is the path the tool reaches the device on; or anything
    still uses it (`_vlan_uses`), since a port in a removed VLAN, and a trunk carrying it to
    the next switch, stop forwarding it, and they are changed first.

    *whole*: the running configuration's text as read, its capture header included, the text
    the rollback asks the same question of (`deploy.held_vlans`, C4492); without it, the
    top-level lines, which `_section_chains` keeps without that header."""
    from modules.nsot.deploy import vlans_in_configuration   # the one reader of where VLANs are kept

    if not vlans_in_configuration(whole if whole is not None else
                                  [line for line, chain in running if not chain]):
        return (f"VLAN {vid} is not this switch's alone: its configuration has no `vtp mode "
                "transparent` or `vtp mode off`, and under VTP a removal reaches every switch "
                "in the domain")
    svi = re.compile(rf"interface [Vv]lan{vid}")
    for header in mgmt_ifaces:
        if svi.fullmatch(header):
            return (f"the management path: {header} carries the address the tool reaches "
                    f"this device on, and removing VLAN {vid} takes it down")
    uses = _vlan_uses(vid, running, removed_first)
    return _still_used(f"VLAN {vid}", uses) if uses else ""


def _defined_name(text: str) -> str:
    for pattern in DEFINES:
        m = pattern.search(text)
        if m:
            return m.group("name")
    return ""


def _references(name: str, unit: dict, running: list, removed_first=frozenset()) -> list:
    """Every other line naming *name* as a whole word, outside the object's
    own definition: its own stanza, and (for a list defined line by line,
    such as a prefix-list) its other entries. A line the same program removes
    BEFORE this unit (*removed_first*: its path, or a stanza above it) no longer
    uses it when this unit is sent (C2822: an ACL and the `ip access-group`
    applying it, removed use first), so it is not counted."""
    own = tuple(unit["chain"]) + (unit["line"],)
    word = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])")
    out = []
    for line, chain in running:
        path = chain + (line,)
        if path[:len(own)] == own:
            continue
        if any(path[:len(p)] == p for p in removed_first):
            continue
        if _defined_name(line.strip()) == name and not chain:
            continue
        if word.search(line):
            out.append(" > ".join(list(chain) + [line.strip()]))
    return out


def negation_program(units: list) -> list:
    """The program for *units* (``{"chain", "line"}``), and nothing else:
    each negated verbatim in its stanza, one `exit` per open level. No gate
    runs here; :func:`removal_program` is the gated path, and the probe calls
    this to measure what the gates would allow."""
    from modules.nsot.deploy import assert_sendable

    commands, open_chain = [], []

    def _close():
        for _level in open_chain:
            commands.append("exit")
        open_chain.clear()

    for u in units:
        chain = list(u["chain"])
        if chain != open_chain:
            _close()
            commands.extend(chain)
            open_chain.extend(chain)
        shape = shape_for(chain, u["line"], "leaf")
        if shape is not None and shape.negation:
            indent = u["line"][:len(u["line"]) - len(u["line"].lstrip())]
            commands.append(f"{indent}no {shape.negation}")
        else:
            commands.append(_negate(u["line"]))
    _close()
    assert_sendable(commands)
    return commands


#: Why the vty lines are the management path.
VTY_PATH = "the vty lines are how the tool logs in"
#: The lines under a management interface or the vty lines that carry the path itself; any other
#: (a description, a timeout) may change without touching it (C1430).
PATH_UNDER = re.compile(r"^(ip address|ipv6 address|(ip )?vrf forwarding|encapsulation|switchport"
                        r"|channel-group|transport input|login)\b")


def path_lines_dropped(before: str, after: str, mgmt_ip: str) -> list:
    """The lines of *before* that *after* no longer holds and that may be how Mercury reaches
    the device, each with why: ``[{"line", "section", "why"}]`` (C1430: a hand edit deleted a
    switch's route to the manager in place of the look-alike beside it). Judged by what Mode B
    refuses to remove as the management path (`_refusal`), so an edit of intent and a removal
    protect the same lines; a line under a management interface counts only when it carries the
    path (`PATH_UNDER`). Addresses of this host that cannot be read make every static route
    count, saying so."""
    running = _chains(before)
    try:
        addresses = host_addresses()
    except Exception as exc:                          # noqa: BLE001 (every route counts, said)
        log.warning("removal: this host's addresses could not be read: %s", exc)
        addresses = None
    ifaces, routes = _management_interfaces(running, mgmt_ip), _management_routes(running,
                                                                                  addresses)
    prefix, out = "the management path: ", []
    for unit in candidates(after, before):
        why = _refusal(unit, running, ifaces, routes, whole=before or "")
        if unit["line"].startswith("line vty") and not unit["chain"]:
            # Taken out whole, which `_refusal` answers by its kind (a line stanza); one the
            # edit regroups into a wider stanza (`0` and `1 4` into `0 4`) is still there.
            why = "" if _merges_into(unit, after) else prefix + VTY_PATH
        if not why.startswith(prefix):
            continue
        line, section = unit["line"].strip(), " > ".join(unit["chain"])
        if section and not PATH_UNDER.match(line):
            continue
        out.append({"line": line, "section": section, "why": why[len(prefix):]})
    return out


def _connected(chains: list) -> tuple:
    """``(networks, leased)``: the networks *chains*' interfaces hold in the global table, IPv4
    and IPv6, and whether one takes its address by a lease, whose network is not written."""
    vrf = {chain[0] for line, chain in chains
           if len(chain) == 1 and re.match(r"(ip )?vrf forwarding ", line.strip())}
    down = {chain[0] for line, chain in chains if len(chain) == 1 and line.strip() == "shutdown"}
    nets, leased = [], False
    for line, chain in chains:
        words = line.split()
        if (len(chain) != 1 or not chain[0].startswith("interface ") or chain[0] in vrf | down
                or len(words) < 3 or words[:2] not in (["ip", "address"], ["ipv6", "address"])):
            continue
        if words[2] in ("dhcp", "autoconfig"):
            leased = True
            continue
        try:
            nets.append(ipaddress.ip_interface(
                f"{words[2]}/{words[3]}" if words[0] == "ip" else words[2]).network)
        except (ValueError, IndexError):
            continue
    return nets, leased


def way_back(config: str, manager: str) -> dict:
    """How *config* alone carries a packet to *manager*, Mercury's own address toward the
    device: ``{"how": "connected" | "static" | "unresolved" | "", "lines": [route lines]}``.
    The longest match among its connected networks and its global static routes, a next hop
    followed to a connected network through further static routes; one whose next hop ends
    nowhere is not installed, so the next longest is asked (``unresolved`` when none is left);
    a switch that does not route, by its `ip default-gateway`. ``""`` is neither: a routing
    protocol may still carry it, which a configuration does not show."""
    chains = _chains(config)
    nets, leased = _connected(chains)
    top = [line.strip() for line, chain in chains if not chain]
    routes = [(text, got) for text in top
              if STATIC_ROUTE.match(text) and not re.match(r"ipv?6? route vrf ", text)
              for got in [_route(text)] if got]
    if "no ip routing" in top:
        routes = [r for r in routes if r[1][0].version == 6]
    if not any(r[1][0].version == 4 and r[1][0].prefixlen == 0 for r in routes):
        for text in top:
            m = re.match(r"ip default-gateway (\S+)$", text)
            if m and _is_address(m.group(1)):
                routes.append((text, (ipaddress.ip_network("0.0.0.0/0"),
                                      [ipaddress.ip_address(m.group(1))])))

    def follow(address, seen):
        """The route lines that carry *address*, or None when nothing written does."""
        on = max((n.prefixlen for n in nets if n.version == address.version and address in n),
                 default=-1)
        hits = sorted(((dest.prefixlen, text, hops) for text, (dest, hops) in routes
                       if dest.version == address.version and address in dest),
                      key=lambda hit: -hit[0])
        for length, text, hops in hits:
            if length <= on:
                break
            if text in seen:
                continue
            if not hops or leased:                    # out of an interface; a lease's network
                return [text]
            for hop in hops:
                more = [] if hop.is_link_local else follow(hop, seen | {text})
                if more is not None:
                    return [text] + more
            unresolved.append(text)                   # never installed: the next one carries it
        return [] if on >= 0 else None

    unresolved: list = []
    got = follow(ipaddress.ip_address(manager), frozenset())
    if got is None:
        return {"how": "unresolved" if unresolved else "", "lines": unresolved}
    return {"how": "static" if got else "connected", "lines": got}


def _is_address(word: str) -> bool:
    try:
        ipaddress.ip_address(word)
    except ValueError:
        return False
    return True


def learns_routes(config: str) -> bool:
    """Whether *config* runs a routing protocol, so a route it does not write may be learned."""
    return bool(re.search(r"^(router |ipv6 router |\s+ip(v6)? (ospf|router isis|rip|eigrp) "
                          r"|\s+ospfv3 )", config or "", re.M))


def removal_program(running_config: str, selected: list, *, mgmt_ip: str = "",
                    dialect: str = "") -> dict:
    """The exact program removing *selected* units from *running_config*.

    ``{"commands", "removed", "refused", "secret_position"}``. Each unit is
    ``{"chain", "line"}`` as :func:`candidates` gives it. A unit not on the
    device is refused (the device moved, or the unit was never there); a unit
    inside a stanza also selected is implied and sends nothing of its own."""
    from modules.nsot import ifnames
    from modules.redact import redact_positional

    running = _chains(running_config)
    headers = _headers(running)
    present = {chain + (line,) for line, chain in running}
    mgmt_ifaces = _management_interfaces(running, mgmt_ip)
    try:
        addresses = host_addresses()
    except Exception as exc:                          # noqa: BLE001 (refuses, never raises)
        log.warning("removal: this host's addresses could not be read: %s", exc)
        addresses = None
    mgmt_routes = _management_routes(running, addresses)
    units = []
    for u in selected or []:
        chain = tuple(ifnames.canonicalise_line(c) for c in u.get("chain") or [])
        units.append({"chain": list(chain), "line": ifnames.canonicalise_line(u.get("line", ""))})
    whole = {tuple(u["chain"]) + (u["line"],) for u in units}

    removed, refused, secret = [], [], []
    for u in units:
        path = tuple(u["chain"]) + (u["line"],)
        # What this program removes before this unit, its order (C2822): a use removed first
        # no longer holds the definition removed after it.
        first = frozenset(tuple(r["chain"]) + (r["line"],) for r in removed)
        if path not in present:
            refused.append({**u, "reason": "not on the device: it moved since the preview, "
                                           "or was never there"})
            continue
        if any(path[:len(w)] == w and path != w for w in whole):
            continue                     # implied by a stanza also selected
        kind = "stanza" if path in headers else "leaf"
        why = (_refusal(u, running, mgmt_ifaces, mgmt_routes, first,
                        whole=running_config or "")
               or _unmeasured(u["chain"], u["line"], kind, dialect))
        if why:
            refused.append({**u, "reason": why})
            continue
        removed.append(u)
        if redact_positional(u["line"]) != u["line"]:
            secret.append(u)
    return {"commands": negation_program(removed), "removed": removed, "refused": refused,
            "secret_position": secret}


def _subtree_fragment(units: list, config: str) -> str:
    """The part of *config* the units cover (each unit's line, and for a
    stanza every line under it), with the headers above them, as config text
    in the device's own order and indentation."""
    from modules.nsot import ifnames

    paths = [tuple(ifnames.canonicalise_line(c) for c in u["chain"])
             + (ifnames.canonicalise_line(u["line"]),) for u in units]
    out, seen = [], set()
    for line, chain in _chains(config):
        path = chain + (line,)
        if not any(path[:len(p)] == p for p in paths):
            continue
        for depth in range(len(chain)):
            head = chain[:depth + 1]
            if head not in seen:
                seen.add(head)
                out.append(head[-1])
        if path not in seen:
            seen.add(path)
            out.append(line)
    return "\n".join(out) + ("\n" if out else "")


def restore_program(units: list, pre_config: str, now_config: str) -> list:
    """Undo a removal: the removed lines put back VERBATIM from the pre-change
    snapshot (a stanza with every line it held), and only what is missing now.

    The inverse of a removal is not a negation: it is the device's own
    lines, re-added. So it is built by the one builder deploys use,
    `merge_commands()`, over the fragment of the snapshot the units covered,
    and every line it sends is asserted to be a line the snapshot held: the
    rollback's provenance, as `assert_rollback_provenance` is for a deploy."""
    from modules.nsot.deploy import merge_commands, program_lines

    fragment = _subtree_fragment(units, pre_config)
    if not fragment:
        return []
    program = merge_commands(fragment, now_config)
    held = {chain + (line,) for line, chain in _chains(pre_config)}
    stray = [f"{' > '.join(c)} > {l}".lstrip(" >") for c, l in program_lines(program)
             if tuple(c) + (l,) not in held]
    if stray:
        raise RuntimeError("a removal's undo would send a line the snapshot never held: "
                           + "; ".join(stray))
    return program


def transient_removal_units(pushed: list) -> list:
    """The units a net-zero (transient) program's own top-level ``no X`` lines remove (the
    review of 2026-11-16: a command plan such as ``no telemetry ietf subscription N`` then its
    re-add, or ``no netconf-yang`` then ``netconf-yang``), as `restore_program` takes them:
    ``[{"chain": [], "line": X}]``. Its rollback puts back, from the pre-change snapshot, what
    those lines took: the program's re-add may not have landed, and inverting the pushed lines
    alone would leave the section gone. An indented ``no`` line is left to the line inversion
    (it removes a line under a section the program also names)."""
    out = []
    for raw in pushed or ():
        text = str(raw or "")
        if text[:1].isspace():
            continue
        words = text.split()
        if len(words) > 1 and words[0] == "no":
            unit = {"chain": [], "line": " ".join(words[1:])}
            if unit not in out:
                out.append(unit)
    return out


def removal_keys(units: list) -> list:
    """Each removal's line as the authorisation mechanism keys it: every
    removed line needs a STATED REASON (the operator, 2026-09-28: a removal
    is always deliberate, and the reason makes it read afterwards as a
    decision, as C140 did for dangerous lines)."""
    from modules.nsot import authorisation
    return [authorisation.key(_negate(u["line"])) for u in units]


NO_REMOVALS = {"commands": [], "removed": [], "refused": [], "secret_position": []}


def with_removals(merge: list, captured: str, selected: list, *, mgmt_ip: str,
                  dialect: str) -> dict:
    """THE ONE place a deploy's program gets its removals: the merge program,
    then the removal program for the SELECTED units, computed from *captured*.

    Plan, apply and the pipeline's own run each call this, so the three
    computations cannot disagree (the deploy path computed its program three
    times, and a removal appended at one of them would never reach the wire).
    Removals come AFTER the additions, so the pipeline can tell them apart by
    position: its rollback undoes the two halves differently."""
    units, missing = resolve(selected, captured)
    rm = (removal_program(captured, units, mgmt_ip=mgmt_ip, dialect=dialect)
          if units else {**NO_REMOVALS, "refused": []})
    rm = {**rm, "refused": list(rm["refused"]) + [
        {"chain": [], "line": f"(id {m})", "id": m,
         "reason": "no line with this id on the device's capture: it changed since the "
                   "preview, or was never there"} for m in missing]}
    return {**rm, "merge": list(merge), "commands": list(merge) + rm["commands"],
            "removal_commands": list(rm["commands"]), "keys": removal_keys(rm["removed"]),
            "ids": [unit_id(u["chain"], u["line"]) for u in rm["removed"]]}


def removable(target: str, captured: str, *, mgmt_ip: str, dialect: str) -> list:
    """Every candidate for removal with its ID and, where it cannot be removed,
    WHY, beside it (a box that cannot be ticked says why, C109). Each is judged
    alone, by the same gate the program uses."""
    found = candidates(target, captured)
    judged_each, into = [], {}
    for c in found:
        judged = removal_program(captured, [c], mgmt_ip=mgmt_ip, dialect=dialect)
        why = judged["refused"][0]["reason"] if judged["refused"] else ""
        merged = _merges_into(c, target) if why else ""
        judged_each.append((c, why, merged))
        if merged:
            into.setdefault(merged, []).append(c)
    # C4305: the split stanzas merge only when none holds a line the target's stanza does not
    # set (the deploy sets its settings and removes nothing): a router's `line vty 1` held
    # `length 0`, so IOS kept printing three stanzas while the preview said they merge.
    apart = {merged: _kept_apart(units, target, merged) for merged, units in into.items()}
    out = []
    for c, why, merged in judged_each:
        keeps = apart.get(merged) if merged else None
        if merged and keeps:
            unit, line = keeps
            words = (f"these do not merge into `{merged}`: `{unit}` holds `{line}`, which "
                     f"`{merged}` does not set and nothing removes, so IOS keeps printing them "
                     f"as stanzas of their own; {why}")
        elif merged:
            words = (f"these merge into `{merged}` once its settings are applied: IOS keeps "
                     "every terminal line and prints one stanza per run of lines with the same "
                     "settings, so nothing is removed")
        else:
            words = why
        out.append({**c, "why_not": words})
    return out


#: A terminal line's commands that hold ONE value, so the target's line replaces the one a
#: split stanza holds (`length 24` by `length 0`). Anything else is matched only as the same
#: line: allowing a merge by resemblance is not safe (CLAUDE.md), so an unknown command keeps
#: the stanzas apart in the words, the safe reading (`login local` is not `login
#: authentication`).
LINE_ONE_SETTING = ("exec-timeout", "session-timeout", "absolute-timeout", "length", "width",
                    "history size", "privilege level", "escape-character", "logging synchronous",
                    "transport input", "transport output", "transport preferred")


def _line_setting(line: str) -> tuple:
    """What a terminal line's child sets, compared to see whether the target replaces it: a
    command of `LINE_ONE_SETTING` by its name (``("setting", "length")``), an access class by
    its family and direction (``("setting", "access-class", "in")``), anything else by the
    whole line (``("line", "login local")``)."""
    text = " ".join(line.split())
    for name in sorted(LINE_ONE_SETTING, key=len, reverse=True):
        if text == name or text.startswith(name + " "):
            return ("setting", name)
    words = text.split()
    family = words[:1] if words[:1] == ["ipv6"] else []
    rest = words[len(family):]
    if len(rest) == 3 and rest[0] == "access-class" and rest[2] in ("in", "out"):
        return ("setting", *family, "access-class", rest[2])
    return ("line", text)


def _kept_apart(units: list, target: str, merged: str):
    """``(unit's header, its line)``: the first line one of *units* (the split stanzas
    `_merges_into` *merged*) holds whose setting the target's *merged* stanza does not set
    (`_line_setting`: a value the target sets replaces the old one, so it merges; one it does
    not set stays, nothing removing it), or None when the target sets every one."""
    sets = {_line_setting(line.strip()) for line, chain in _chains(target)
            if len(chain) == 1 and chain[0].strip() == merged}
    for u in units:
        for child in u.get("children") or []:
            if _line_setting(child.strip()) not in sets:
                return u["line"].strip(), child.strip()
    return None


def _merges_into(unit: dict, target: str) -> str:
    """The target's `line` stanza covering every terminal line *unit*'s header
    names, or ``""`` (the operator, 2026-10-01: r1's `line vty 0`, `1` and
    `2 4` were offered as "cannot be removed; change its settings instead"
    while intent's `line vty 0 4` was about to regroup them)."""
    from modules.nsot.deploy import _line_range

    if unit.get("chain") or unit.get("kind") != "stanza":
        return ""
    rng = _line_range(unit["line"])
    if rng is None:
        return ""
    kind, lo, hi = rng
    for line, chain in _chains(target):
        if chain:
            continue
        got = _line_range(line)
        if got and got[0] == kind and got[1] <= lo and got[2] >= hi:
            return line.strip()
    return ""


def split_pushed(pushed: list, removal_commands: list) -> list:
    """The ADDITIONS half of a pushed program, the removal half checked to be
    exactly its tail. Refuses rather than guessing which lines are which."""
    if not removal_commands:
        return list(pushed)
    tail = list(pushed[-len(removal_commands):])
    if tail != list(removal_commands):
        raise RuntimeError("the pushed program does not end with its removals, so the "
                           "two halves cannot be told apart and no undo is built")
    return list(pushed[:-len(removal_commands)])


def still_present(units: list, config: str) -> list:
    """The units a read-back still shows: a removal that did not take. A
    stanza counts by its header."""
    from modules.nsot import ifnames

    present = {chain + (line,) for line, chain in _chains(config)}
    return [u for u in units
            if tuple(ifnames.canonicalise_line(c) for c in u["chain"])
            + (ifnames.canonicalise_line(u["line"]),) in present]
