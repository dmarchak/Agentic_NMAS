"""The AI read set for routers and switches (`AI_READS`; board H, part H24; docs/HEAL_TO_INTENT.md
19.5, the operator's N20 and N21; OWASP LLM06:2025, Excessive Agency).

An allow-list the tool enforces, narrower than a person's Show commands: the model asks for a
read by operation and arguments (`read_loop`'s ``{op, args, why, hypothesis}``), and code
decides whether it runs. `AI_READS` is one `read_loop.ReadFamily` over the ``cli`` transport,
so every operation is held to the transport's read rule when it is declared (the whole command
passing `readonly_commands.refusal` with no extras, its verb show, ping or traceroute), and
every rendered request is held to it again before it runs.

**A request runs only when both checks pass:**
- `readonly_commands.refusal(command)`, with no extras;
- it is exactly one of `AI_READS`' command shapes (`SHAPES`), each argument one token of its
  shape, compared with what Mercury holds now (`scope_for`):
  - **the device** is one the incident (or the pack as sent) names, in the incident's network,
    and it has a read-only account; a device without one is refused by name ("no read-only
    account for edge1"), never read with the deploy account;
  - **an interface** is in the platform's interface-name shape and the device's committed
    golden holds it (`interface <name>`, compared in its long form); CDP's and LLDP's is
    never a loopback (`_cabled_interface`: nothing is cabled to one, and the device refuses
    the form, measured 2026-11-13);
  - **a switch's read** (spanning tree) is refused, as another platform's form, on a device
    declared or measured to have no VLAN database (`_switch_form`, `vlan_capability`), as a
    dialect's own form is on the other dialect (`other_platform` names either);
  - **an address** is one IPv4 or IPv6 address (`ipaddress`, no zone, no prefix) of the
    operation's family, and of the network: an address its committed intent holds, or one
    inside a subnet intent's interfaces carry;
  - **a BGP peer** is an address the device's committed intent names as a neighbour;
  - **a MAC** is in IOS's dotted form;
  - **a telemetry subscription** is 1 to 10 digits, one the device's committed intent
    declares, and one the incident names when the scope carries the incident's own
    (AI troubleshooting's, `modules/ai/fixit_reads.py`).

**The whole command is matched** (`match`, N21): verb, words and arguments, against one shape,
token by token; a word the shape does not name is refused, naming it. Output modifiers are
`readonly_commands.SAFE_MODIFIERS`' five, in full (one list for a person's reads and the
model's, C2423); `| redirect`, `| tee`, `| append` and every other modifier are refused, as
are newlines, control characters, ``?`` and any URL (`readonly_commands.refusal`). The loop's
own requests carry no modifier: an operation renders its fixed command, and the answer is sent
whole (cut only to keep a request inside the model's context window, `read_loop._within_room`).
`match` is the same check for a command that arrives as text (the
diagnosis runbooks' pipe-rule test, and the planted table of 19.5); it judges the command it
parsed through `read_loop.check`, one path.

**The fixed numbers:** a ping is 5 echoes with a 2 second timeout, a traceroute ``numeric
timeout 2 probe 1 ttl 1 16`` (19.5: repeat at most 5, timeout at most 2, probe 1, ttl at most
16). They are part of each shape, never the model's to choose.

**Ping and traceroute as the read-only account** (the operator, 2026-11-13). The options of
ping and traceroute are privileged on IOS and IOS-XE (Cisco, "Using the Extended ping and
Extended traceroute Commands", Document ID 13730; measured: an IOS-XE router refused the
read-only account at ``repeat``, ``source`` and ``numeric``), and a ``privilege exec`` line
that opens them to the account's level takes ping or traceroute away from every account
below it. So:
- ``ping`` and ``ping6`` send the plain form, ``ping <address>``: 5 echoes and a 2 second
  timeout are the device's defaults (the same document), so the plain form is the same
  measurement, and it answers at privilege 1;
- ``ping_from``, ``ping6_from``, ``traceroute`` and ``traceroute6`` carry options that are
  not defaults (``source``; ``numeric timeout 2 probe 1 ttl 1 16``), so they are asked only
  under the installation choice "Let the read-only account ping and traceroute"
  (`PING_CHOICE`, the setting `PING_CHOICE_KEY`, off by default; then the account's level
  holds the two ``privilege exec all`` lines, `privilege_exec.read_account_lines`). With the
  choice off each is refused by name, naming the choice, never silently (`choice_off`).

**`show running-config` is the configuration class's** (N20), never the device state class's:
its forms are declared with ``egress_class="configuration"``, so they are refused, naming the
class, wherever that class is off (`egress_classes.configuration_allowed`, C4431: off by default,
an admin turns it on per network with a reason; the read-only account's level never runs it).

**Left out on purpose** (`LEFT_OUT`), each refused with its reason: a secret's position, other
forms of configuration, files, and the device's log.

**The device state class** (N20, H28's `egress_classes.device_state_allowed`): off by default
on every network, on per network by an admin with a reason; while it is off,
`read_loop.class_state` refuses every device state read, naming the class and why.
**Whom the reads sign in as** (C3661, the operator's change of approach of 2026-11-14): the
installation choice "AI device reads sign in as" (`reads.ai_reads_as`, read by the scope as
``reads_as`` when it is built, and by the engine again at the read; each reads the setting
through that one function, and both fail closed, to the read-only account). Mercury's account
by default: the
reads engine signs the read in exactly as Show commands does, and the device check asks no
read-only account. Under the read-only choice, what follows holds.
**The read-only account** (H28, C2420): the scope asks the reads engine's own resolver
(`reads.read_account_for`, the credential chain's read role, `credentials.resolve_read`) for
each device the incident names, so a device without one is refused by name at the check ("no
read-only account for edge1: ..."), never read with the deploy account. The executor (`run`)
has no session of its own: it hands the allowed requests to the reads engine as kind
``ai_analysis`` (`reads.READ_ACCOUNT_KINDS`), which resolves the account again at the read,
refuses a device without one by name before any session opens, signs in as it through
`connection.with_plain_connection` (never `enable()`) and records whom it signed in as.
"""

import ipaddress
import logging
import re
import threading

from modules import words as W
from modules.ai import read_loop as RL

log = logging.getLogger(__name__)

#: The reads engine's caller kind for the AI's reads (`modules/nsot/reads.py` EXTRAS: none).
KIND = "ai_analysis"
#: An interface name, in the platform's interface-name shape (as `modules/heal/diagnose.py`
#: renders one): letters, then a number and its slot, port and subinterface parts.
IFNAME = r"[A-Za-z][A-Za-z-]{0,30}[0-9][0-9/.:]{0,15}"
DEVICE = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}"


class Family(RL.Shape):
    """One address of one IP family (4 or 6), by `ipaddress`: no zone, no prefix."""

    def __init__(self, version: int):
        self.version = int(version)
        self.words = f"one IPv{self.version} address"
        self._any = RL.Address(self.words)

    def parse(self, value):
        text = self._any.parse(value)
        if ipaddress.ip_address(text).version != self.version:
            raise RL.ShapeError(f"{RL._shown(value)} is not {self.words}")
        return text


IFACE = RL.Text(IFNAME, "an interface name in the platform's interface-name shape", most=48)
V4, V6 = Family(4), Family(6)
MAC = RL.Mac(dotted=True)
#: A telemetry subscription id, as the stream runbook takes one (`diagnose_stream.SUBSCRIPTION`).
SUBSCRIPTION = RL.Text(r"[0-9]{1,10}", "a telemetry subscription id, 1 to 10 digits", most=10)


# ── The comparisons with what Mercury holds (`scope_for`) ─────────────────────────────────────

def _listed(items, most: int = 6) -> str:
    items = [str(i) for i in items]
    if not items:
        return "none"
    shown = items[:most] + ([f"{len(items) - most} more"] if len(items) > most else [])
    return W.series(shown)


def _device_named(value, scope) -> str:
    devices = (scope or {}).get("devices") or {}
    network = (scope or {}).get("network") or "the network"
    if value not in devices:
        if "inventory" in (scope or {}):
            # A scope any device of the network may join (the toolbar assistant's, C4414).
            return (f"{value} is not a device of {network}'s inventory (it holds "
                    f"{_listed(sorted(scope['inventory']))})")
        return (f"{value} is not a device the incident names in {network} (it names "
                f"{_listed(sorted(devices))})")
    # Whom the reads sign in as (C3661): the account is asked of a device only under the
    # read-only choice; a scope built without the answer is read as that choice (the closed
    # side, `reads_as_of`).
    if reads_as_of(scope) == "read_only" and not devices[value].get("read_account"):
        why = devices[value].get("read_account_why") or ""
        return f"no read-only account for {value}" + (f": {why}" if why else "")
    return ""


def _held_interface(args, scope) -> str:
    from modules.nsot.ifnames import canonical

    host, name = args["device"], args["interface"]
    held = (((scope or {}).get("devices") or {}).get(host) or {}).get("interfaces") or ()
    if canonical(name).lower() not in {canonical(h).lower() for h in held}:
        return (f"{name} is not an interface {host}'s golden holds (it holds "
                f"{_listed(held)})")
    return ""


def _of_network(value: str, scope) -> str:
    scope = scope or {}
    network = scope.get("network") or "the network"
    address = ipaddress.ip_address(value)
    if value in set(scope.get("addresses") or ()):
        return ""
    for prefix in scope.get("prefixes") or ():
        net = ipaddress.ip_network(prefix, strict=False)
        if net.version == address.version and address in net:
            return ""
    return (f"{value} is not an address of {network}: neither on an interface in its intent, "
            f"nor inside a subnet its interfaces carry, nor one its devices send to (logs, "
            f"traps, telemetry, time)")


def _looked_up(value: str, scope) -> str:
    """``""`` when a show command may look *value* up (a route, a CEF entry, a BGP path, an
    ARP or neighbour entry), else why: any one unicast address, of the network or not (C4427;
    the operator, 2026-12-01: "the only limit is that it must ask for approval before making
    any changes": the assistant's `show ip route 8.8.8.8` was refused as "not an address of
    the network", so the path to the destination it was asked about could not be read). A
    lookup sends nothing beyond the device it runs on. Only a scope that says so
    (``lookups_beyond``: the toolbar assistant's, `assistant.scope_of`) looks beyond the
    network; every other family's lookups stay an address of the network (`_of_network`). An
    address with a zone, and the unspecified, multicast and broadcast addresses, are refused
    by name. A ping's or traceroute's target takes the same rule (C4433, `_target_of`): it
    sends bounded probes out, a read the operator's "no limit on reads" admits."""
    if not (scope or {}).get("lookups_beyond"):
        return _of_network(value, scope)
    if "%" in value:
        return f"{value} carries a zone, and a lookup takes one address without one"
    address = ipaddress.ip_address(value)
    if address.is_unspecified or address.is_multicast or str(address) == "255.255.255.255":
        return f"{value} is not one unicast address, so it names no route or entry to look up"
    return ""


def _address_of_network(args, scope) -> str:
    return _of_network(args["address"], scope)


def _target_of(args, scope) -> str:
    """A ping's or traceroute's target: `_looked_up`'s rule (C4433: the assistant's path to
    8.8.8.8 is the read that verifies an outbound plan; a bounded read, the operator's "no
    limit on reads"), an address of the network for every other scope."""
    return _looked_up(args["address"], scope)


def _peer_named(args, scope) -> str:
    host, peer = args["device"], args["peer"]
    named = (((scope or {}).get("devices") or {}).get(host) or {}).get("peers") or ()
    if peer not in set(named):
        return (f"{peer} is not a BGP peer {host}'s intent names (it names "
                f"{_listed(named)})")
    return ""


def _subscription_named(args, scope) -> str:
    """A telemetry subscription the device's committed intent declares, and, when the scope
    names the incident's own (``subscriptions``: AI troubleshooting's), one of those."""
    host, sub = args["device"], args["subscription"]
    declared = (((scope or {}).get("devices") or {}).get(host) or {}).get("subscriptions") or ()
    if sub not in set(declared):
        return (f"subscription {sub} is not one {host}'s intent declares (it declares "
                f"{_listed(declared)})")
    named = (scope or {}).get("subscriptions")
    if named is not None and sub not in set(named):
        return (f"subscription {sub} is not one the incident names (it names "
                f"{_listed(named)})")
    return ""


def _dialect(want: str):
    def check(args, scope) -> str:
        host = args["device"]
        got = (((scope or {}).get("devices") or {}).get(host) or {}).get("dialect") or ""
        if got != want:
            return (f"{host}'s platform is {got or 'not known'}, and this form is "
                    f"{want}'s")
        return ""

    def other(args, scope) -> str:
        host = args["device"]
        got = (((scope or {}).get("devices") or {}).get(host) or {}).get("dialect") or ""
        return check(args, scope) if got else ""

    check.other_platform = other
    return check


def _switch_form(args, scope) -> str:
    """Spanning tree is a switch's read, asked only of a switch (the operator, 2026-11-14:
    "spanning-tree only on switches. Fix both, so they agree"; C3582). A switch is a device
    with a VLAN database, DECLARED or MEASURED (`modules/nsot/vlan_capability.py`, never a name
    or a role); anywhere else the form is another platform's. That includes a device whose
    answer is unknown: on the host every router's was unknown (2026-11-14: the Default list's
    inventory names no device type, and no router was measured), so asking the unknown asked
    every router, and a router refused `show spanning-tree interface Loopback0`. Its words say how
    Mercury comes to know (the capability's own words)."""
    host = args["device"]
    dev = ((scope or {}).get("devices") or {}).get(host) or {}
    has = dev.get("vlan_database")
    if has is True:
        return ""
    if has is False:
        return (f"{host} has no VLAN database ({dev.get('vlan_database_words') or 'declared'})"
                ", and this form is a switch's")
    return (f"{host} is not known to have a VLAN database "
            f"({dev.get('vlan_database_words') or 'not declared and not measured'}), and this "
            "form is a switch's, asked only of a device known to be one")


_switch_form.other_platform = _switch_form


def _stp_form(args, scope) -> str:
    """Spanning tree's read: a switch's (`_switch_form`), and of a port, never a loopback: a
    lab switch (IOSvL2 15.2) refused ``show spanning-tree interface Loopback0`` for the
    read-only and the deploy account alike (C4523, measured 2026-12-12). Refused here, by
    name, before it is asked, so no read is spent on it; which devices it is offered on is the
    switch's rule."""
    from modules.nsot.ifnames import canonical

    why = _switch_form(args, scope)
    if why:
        return why
    name = args["interface"]
    if canonical(name).lower().startswith("loopback"):
        return (f"{name} is a loopback, and spanning tree runs on a switch's ports: this read "
                "is of a port")
    return ""


_stp_form.other_platform = _switch_form


def _cabled_interface(args, scope) -> str:
    """CDP and LLDP name who is cabled to an interface, and nothing is cabled to a loopback:
    an IOS-XE router refuses ``show cdp neighbors Loopback0 detail`` and its LLDP form with
    ``% Invalid input`` at the interface's name, for the deploy account as for the read-only
    one (measured 2026-11-13). Refused here, by name, before it is asked."""
    from modules.nsot.ifnames import canonical

    name = args["interface"]
    if canonical(name).lower().startswith("loopback"):
        return (f"{name} is a loopback, and nothing is cabled to a loopback: this read is of "
                "an interface a link is on")
    return ""


def other_platform(op: str, host: str, scope: dict) -> str:
    """Why the operation *op* is another platform's form on *host* (a dialect's own form on
    the other dialect; a switch's read on a device with no VLAN database), or ``""``: it is
    this platform's, or the platform is not known (then the check refuses or asks, said in its
    own words). The read-only account probe leaves such a form out by this, the AI's check
    refuses it by the same comparison: one home."""
    for name, _send, _args, against, _cls, _words in SHAPES:
        asks = getattr(against, "other_platform", None)
        if name == op and asks is not None:
            return asks({"device": host}, scope)
    return ""


def _ospfv3_runs(args, scope) -> str:
    """An OSPFv3 read only of a device that runs OSPFv3 (C4523: an IOS switch refused both
    IPv6 OSPF forms for every account, and the AI spent a read on each refusal). The scope's
    ``ospfv3`` (`scope_for`: intent or the saved configuration); a scope that does not say is
    not refused here."""
    host = args["device"]
    runs = (((scope or {}).get("devices") or {}).get(host) or {}).get("ospfv3")
    if runs is False:
        return (f"{host} runs no OSPFv3: neither its intent nor its saved configuration "
                "configures it, so there is nothing for this read to show")
    return ""


#: The device's own comparison: a form of a protocol the device does not run is not asked.
_ospfv3_runs.not_run = _ospfv3_runs


def not_run(op: str, host: str, scope: dict) -> str:
    """Why the operation *op* reads a protocol *host* does not run (OSPFv3, by intent or the
    saved configuration: `_ospfv3_runs`), or ``""``. The read-only account probe leaves such a
    form out by this, and the AI's check refuses it by the same comparison: one home."""
    for name, _send, _args, against, _cls, _words in SHAPES:
        asks = getattr(against, "not_run", None)
        if name == op and asks is not None:
            return asks({"device": host}, scope)
    return ""


def _all(*checks):
    def check(args, scope) -> str:
        for one in checks:
            why = one(args, scope)
            if why:
                return why
        return ""
    # A dialect check's platform comparison (`other_platform`) is the combination's too.
    plat = [one.other_platform for one in checks if hasattr(one, "other_platform")]
    if plat:
        check.other_platform = plat[0]
    # And so is a check's comparison with what the device runs (`not_run`).
    runs = [one.not_run for one in checks if hasattr(one, "not_run")]
    if runs:
        check.not_run = runs[0]
    return check


#: The installation choice, in the operator's words (2026-11-13), and its setting: whether the
#: read-only account's level holds ping's and traceroute's options (off by default: the lines
#: that open them take ping and traceroute from every account below that level).
PING_CHOICE = "Let the read-only account ping and traceroute"
PING_CHOICE_KEY = "ai_read_account_ping_traceroute"
#: The operations asked only under the choice: each carries an option that is not the
#: device's default, which the read-only account's level does not hold without it.
CHOICE_OPS = ("ping_from", "ping6_from", "traceroute", "traceroute6")


def ping_traceroute_on() -> bool:
    """Whether the installation choice `PING_CHOICE` is on (`PING_CHOICE_KEY`; off by default,
    and off when the setting cannot be read: the closed side)."""
    from modules.settings_schema import get_setting

    try:
        return get_setting("ai_read_account_ping_traceroute", False) is True  # PING_CHOICE_KEY
    except Exception as exc:                            # noqa: BLE001 (closed, and said)
        log.warning("router reads: %s could not be read (%s): read as off", PING_CHOICE_KEY,
                    type(exc).__name__)
        return False


def choice_off(op: str, scope: dict) -> str:
    """Why the operation *op* is not asked while the installation choice is off, or ``""`` (it
    is not one of `CHOICE_OPS`, or the scope says the choice is on). The scope carries the
    choice (`scope_for`); one built without it is read as off."""
    if op not in CHOICE_OPS or (scope or {}).get("ping_traceroute") is True:
        return ""
    return (f"it needs the installation choice \"{PING_CHOICE}\" ({PING_CHOICE_KEY} is off): "
            "its options are above the read-only account's level without it, and the lines "
            "that open them take ping and traceroute from every account below that level")


def _choice_for(op: str):
    def check(args, scope) -> str:
        return choice_off(op, scope)
    return check


# ── The shapes ────────────────────────────────────────────────────────────────────────────────

_IF = (("interface", IFACE),)
_ADDR4, _ADDR6 = (("address", V4),), (("address", V6),)
_PING = "repeat 5 timeout 2"
_TRACE = "numeric timeout 2 probe 1 ttl 1 16"

#: (operation, the command it sends, its arguments in order, its comparison, its class or None
#: for the family's, what it reads). 19.5's set: the diagnosis's state reads (19.3's table).
SHAPES = (
    ("interfaces", "show interfaces {interface}", _IF, None, None,
     "interface state, MTU and error counters"),
    ("ip_interface", "show ip interface {interface}", _IF, None, None,
     "IPv4 address, IP MTU and access lists bound"),
    ("ipv6_interface", "show ipv6 interface {interface}", _IF, None, None,
     "IPv6 addresses and access lists bound"),
    ("cdp", "show cdp neighbors {interface} detail", _IF, _cabled_interface, None,
     "who CDP says is cabled there"),
    ("lldp", "show lldp neighbors {interface} detail", _IF, _cabled_interface, None,
     "who LLDP says is cabled there"),
    ("ospf_interface", "show ip ospf interface {interface}", _IF, None, None,
     "OSPF on the interface"),
    ("ospf_neighbor", "show ip ospf neighbor {interface} detail", _IF, None, None,
     "OSPF's neighbours there"),
    ("ospfv3_interface", "show ipv6 ospf interface {interface}", _IF, _ospfv3_runs, None,
     "OSPFv3 on the interface"),
    ("ospfv3_neighbor", "show ospfv3 neighbor", (), _all(_dialect("cisco_iosxe"), _ospfv3_runs),
     None, "OSPFv3's neighbours (IOS-XE)"),
    ("ipv6_ospf_neighbor", "show ipv6 ospf neighbor", (), _all(_dialect("cisco_ios"),
                                                               _ospfv3_runs), None,
     "OSPFv3's neighbours (IOS)"),
    ("bgp_summary", "show ip bgp summary", (), None, None, "the BGP sessions' state"),
    ("bgp_summary6", "show bgp ipv6 unicast summary", (), None, None,
     "the BGP sessions' state (IPv6)"),
    ("bgp_neighbor", "show ip bgp neighbors {peer}", (("peer", V4),), _peer_named, None,
     "a BGP session's last reset, hold time and update source"),
    ("bgp_neighbor6", "show bgp ipv6 unicast neighbors {peer}", (("peer", V6),), _peer_named,
     None, "a BGP session's last reset (IPv6)"),
    ("route", "show ip route {address}", _ADDR4, _address_of_network, None,
     "the route toward an address and its source"),
    ("route6", "show ipv6 route {address}", _ADDR6, _address_of_network, None,
     "the route toward an address and its source (IPv6)"),
    ("cef", "show ip cef {address}", _ADDR4, _address_of_network, None,
     "the forwarding path toward an address"),
    ("cef6", "show ipv6 cef {address}", _ADDR6, _address_of_network, None,
     "the forwarding path toward an address (IPv6)"),
    ("arp", "show ip arp {address}", _ADDR4, _address_of_network, None,
     "a neighbour resolved (ARP)"),
    ("nd", "show ipv6 neighbors {address}", _ADDR6, _address_of_network, None,
     "a neighbour resolved (IPv6 neighbour discovery)"),
    ("mac", "show mac address-table address {mac}", (("mac", MAC),), None, None,
     "where a MAC address is learned"),
    ("stp", "show spanning-tree interface {interface}", _IF, _stp_form, None,
     "spanning tree on the interface"),
    # The plain ping: 5 echoes, a 2 second timeout, the device's defaults (`_PING`'s numbers).
    ("ping", "ping {address}", _ADDR4, _target_of, None,
     "an address reachable"),
    ("ping_from", "ping {address} source {interface} " + _PING, _ADDR4 + _IF,
     _all(_choice_for("ping_from"), _target_of), None,
     "an address reachable from an interface"),
    ("ping6", "ping ipv6 {address}", _ADDR6, _target_of, None,
     "an address reachable (IPv6)"),
    ("ping6_from", "ping ipv6 {address} source {interface} " + _PING, _ADDR6 + _IF,
     _all(_choice_for("ping6_from"), _target_of), None,
     "an address reachable from an interface (IPv6)"),
    ("traceroute", "traceroute {address} " + _TRACE, _ADDR4,
     _all(_choice_for("traceroute"), _target_of), None,
     "the path toward an address"),
    ("traceroute6", "traceroute ipv6 {address} " + _TRACE, _ADDR6,
     _all(_choice_for("traceroute6"), _target_of), None,
     "the path toward an address (IPv6)"),
    # AI troubleshooting's S6 (the fix-it plan): a lost stream's two device reads, each the
    # stream runbook's own command (`diagnose.COMMANDS`), measured on captures read through
    # Mercury's reads engine (tests/fixtures/diagnose/: one brief, two devices' receivers).
    # IOS-XE's form (C4523: an IOS 15.2 switch refused it for every account, 2026-12-12):
    # another platform's on IOS, never offered there.
    ("telemetry_brief", "show telemetry ietf subscription all", (), _dialect("cisco_iosxe"),
     None, "every telemetry subscription the device holds, and its state (IOS-XE)"),
    ("telemetry_receiver", "show telemetry ietf subscription {subscription} receiver",
     (("subscription", SUBSCRIPTION),), _subscription_named, None,
     "one subscription's receiver: its address, port, connection and state"),
    # The device's side of a half-open session (C3640): its telemetry connections, each one's
    # index (a receiver's connection id), peer, source and state ("Disconnecting" while the
    # collector still holds the session). IOS-XE 17's form, the operator's of 2026-11-14;
    # another platform's form on IOS. Whether the read-only account's level may run it is
    # measured by the probe, never assumed: no privilege line names it.
    ("telemetry_connection", "show telemetry internal connection", (),
     _dialect("cisco_iosxe"), None,
     "the device's telemetry connections: each one's peer, source and state (IOS-XE)"),
    ("running_config", "show running-config", (), None, "configuration",
     "the running configuration (the configuration class's)"),
    ("running_config_interface", "show running-config interface {interface}", _IF, None,
     "configuration", "one interface's running configuration (the configuration class's)"),
)

#: The commands left out on purpose, each refused with its reason (19.5), by its whole words.
LEFT_OUT = (
    (("show", "key", "chain"), "it prints a secret's position"),
    (("show", "snmp"), "it prints a secret's position"),
    (("show", "users"), "it prints a secret's position"),
    (("show", "startup-config"), "it prints configuration in another form"),
    (("show", "archive"), "it prints configuration in another form"),
    (("show", "access-lists"), "an access list's entries are configuration"),
    (("show", "ip", "access-lists"), "an access list's entries are configuration"),
    (("show", "ipv6", "access-list"), "an access list's entries are configuration"),
    (("show", "tech-support"), "it prints configuration in another form"),
    (("more",), "a file may be configuration"),
    (("dir",), "a file may be configuration"),
    (("show", "logging"), "the logs reach the model only from Loki, masked, in the pack"),
)


def _operation(name, send, args, against, cls, words) -> RL.Operation:
    spec = {"device": RL.Arg(RL.Text(DEVICE, "a device name"), against=_device_named)}
    for arg, shape in args:
        spec[arg] = RL.Arg(shape)
    checks = ([_held_interface] if "interface" in spec else []) + ([against] if against else [])
    return RL.Operation(name, args=spec, sends=(send,), egress_class=cls,
                        against=_all(*checks) if checks else None, words=words)


def read_accounts(network: str, hosts) -> dict:
    """``{host: (has one, why not)}``: whether each of *hosts* of *network* has a read-only
    account, by the reads engine's own resolver on the device's inventory entry
    (`reads.read_account_for`, H28, C2420), so the check and the read ask one question. A
    device the inventory does not hold, or an inventory or chain that cannot be read, is no
    account, said. Only whether it resolved leaves here, never the account."""
    from modules.device import load_saved_devices
    from modules.nsot import listref, reads

    hosts = list(hosts or ())
    try:
        inventory = {d.get("hostname"): d
                     for d in load_saved_devices(listref.resolve(network).csv_path)}
    except Exception as exc:                            # noqa: BLE001 (closed, and said)
        log.warning("router reads: %s's inventory could not be read: %s", network, exc)
        return {h: (False, f"{network}'s inventory could not be read "
                           f"({type(exc).__name__})") for h in hosts}
    out = {}
    for host in hosts:
        dev = inventory.get(host)
        if dev is None:
            out[host] = (False, f"{host} is not a device of {network}")
            continue
        try:
            got = reads.read_account_for(dev, reveal=False)    # C2684: whether, never what
        except Exception as exc:                        # noqa: BLE001 (closed, and said)
            log.warning("router reads: %s's read-only account could not be resolved: %s",
                        host, exc)
            got = {"ok": False, "error": f"it could not be resolved ({type(exc).__name__})"}
        out[host] = (bool(got.get("ok")), "" if got.get("ok") else got.get("error") or "")
    return out


def _answer_of(record: dict, host: str) -> str:
    got = (record.get("results") or {}).get(host) or {}
    if got.get("state") == "skipped":
        raise RuntimeError(f"skipped: {got.get('why') or host + ' is held'}")
    answers = got.get("answers") or []
    if not answers:
        raise RuntimeError(got.get("why") or f"{host} gave no answer")
    out = []
    for a in answers:
        if a.get("state") != "answered":
            raise RuntimeError(f"`{a.get('command')}`: {a.get('why') or 'not answered'}")
        out.append(a.get("answer") or "")
    return "\n".join(out)


#: A device's answer to a word it does not take, after the caret line.
INVALID_INPUT = "% Invalid input detected"


def plain_trace(command: str) -> str:
    """The plain form of a traceroute that carries options (C4436): its verb, ``vrf <name>``,
    ``ip`` or ``ipv6`` and its destination as asked, and nothing after; ``""`` when *command*
    is not a traceroute or carries no option. Measured 2026-12-02 through the reads engine
    (tests/fixtures/traceroute/README.md): an IOSvL2 15.2 switch answered ``% Invalid input``
    at the first word after the destination for every option (``numeric``, ``timeout``,
    ``source``; with ``ip`` or without, in either order: its options are the extended
    dialogue's only), and answered the plain form; IOS-XE 17.6 takes the options."""
    words = command.split("|", 1)[0].split()
    if not words or words[0].lower() != "traceroute":
        return ""
    head, rest = words[:1], words[1:]
    if rest and rest[0].lower() == "vrf":
        head, rest = head + rest[:2], rest[2:]
    if rest and rest[0].lower() in ("ip", "ipv6"):
        head, rest = head + rest[:1], rest[1:]
    return " ".join(head + rest[:1]) if len(rest) > 1 else ""


#: The IPv6 neighbour table, and the form that asks it for one address.
ND_TABLE = "show ipv6 neighbors"


def nd_address(command: str) -> str:
    """The address `show ipv6 neighbors <address>` asks for, or ``""`` for any other command
    (the whole table, an interface's). Measured 2026-12-12 (C2681): an IOSvL2 15.2 switch
    answers ``% Invalid input`` at the address, link-local or global, in either case, and
    answers the table; IOS-XE 17.6 takes the address."""
    words = (command or "").split()
    if [w.lower() for w in words[:3]] != ND_TABLE.split() or len(words) != 4:
        return ""
    try:
        return str(ipaddress.IPv6Address(words[3]))
    except ValueError:
        return ""


def _nd_entry(table: str, address: str) -> str:
    """The heading and *address*'s own rows of an IPv6 neighbour *table* (the address asked
    for is all that is handed on, never the device's other neighbours); words saying it has no
    entry when none is its; ``""`` when *table* is no such table."""
    from modules.heal import diagnose_parse as P

    got = P.nd(table)
    if got.get("state") != P.PARSED:
        return ""
    rows = [l for l in table.splitlines() if l.split() and _same_v6(l.split()[0], address)]
    head = next(l for l in table.splitlines() if P._ND_HEAD.match(l))
    return "\n".join([head] + rows) if rows else (
        f"{head}\n(no entry for {address} among the {len(got['facts']['entries'])} the table "
        "holds)")


def _same_v6(text: str, address: str) -> bool:
    try:
        return ipaddress.IPv6Address(text) == ipaddress.IPv6Address(address)
    except ValueError:
        return False


def _with_device_forms(record: dict, host: str, scope: dict) -> dict:
    """*record* with each read its device refused, where a form the device takes is known,
    answered by that form instead: a traceroute refused at its options by its plain form
    (`plain_trace`, C4436), and an IPv6 neighbour refused by its address by its row of the
    whole table (`nd_address`, C2681). Asked once in a second run of the reads engine (recorded
    on History › Reads as its own run), its answer led by what Mercury did and why. A device
    that takes the form asked is asked once, as before; one that refuses the other form too
    answers with that refusal."""
    from modules import readonly_commands
    from modules.nsot import reads

    got = (record.get("results") or {}).get(host) or {}
    redo = {}
    for a in got.get("answers") or []:
        if a.get("state") != "answered" or INVALID_INPUT not in (a.get("answer") or ""):
            continue
        if nd_address(a.get("command") or ""):
            redo[a["command"]] = ND_TABLE
            continue
        plain = plain_trace(a.get("command") or "")
        if plain:
            # Only where the scope's own bound admits the plain form's worst case (the
            # independent review of 2026-12-02: heal analysis and AI troubleshooting keep 40 s,
            # so their refused traceroute stays the device's answer, never a 270 s hold).
            worst = readonly_commands.bound_seconds(plain) - readonly_commands.SLACK_SECONDS
            if worst <= target_bound(scope):
                redo[a["command"]] = plain
    if not redo:
        return record
    again = reads.run(scope["network"], [host], list(dict.fromkeys(redo.values())),
                      scope.get("actor") or "the AI analysis", by=KIND,
                      purpose="the AI's read: the form this device takes (it refused the one "
                              "asked)", **_session_of(scope, KIND))
    plain_answers = {a.get("command"): a for a in
                     (((again.get("results") or {}).get(host) or {}).get("answers") or [])}
    answers = []
    for a in got.get("answers") or []:
        plain = redo.get(a.get("command"))
        b = plain_answers.get(plain) if plain else None
        address = nd_address(a.get("command") or "") if b is not None else ""
        if address:
            entry = (_nd_entry(b.get("answer") or "", address)
                     if b.get("state") == "answered" else "")
            if entry:
                a = dict(b, command=a["command"], answer=(
                    f"(Mercury: {host} answered `{a['command']}` with % Invalid input at the "
                    f"address, so Mercury read `{plain}` (History › Reads, run "
                    f"{again.get('id') or '?'}) and looked the address up in it.)\n{entry}"))
        elif b is not None:
            said = (f"(Mercury: {host} answered `{a['command']}` with % Invalid input at its "
                    f"options, so Mercury asked the plain form `{plain}` (History › Reads, run "
                    f"{again.get('id') or '?'}): the device's own defaults, 3 probes of 3 s "
                    "each and ttl 1 to 30, with no source, so the trace starts from the device "
                    "itself.)\n")
            a = dict(b, command=a["command"],
                     answer=said + (b.get("answer") or "") if b.get("state") == "answered"
                     else b.get("answer"))
        answers.append(a)
    results = dict(record.get("results") or {})
    results[host] = dict(got, answers=answers)
    return dict(record, results=results)


def _session_of(scope: dict, by: str) -> dict:
    """``{"pool": key}`` for `reads.run` when *scope* carries the investigation's key
    (``session_pool``), else ``{}`` (each run opens its own, as before). The pool, its
    sessions and its credentials are the reads engine's own (`reads.SessionPool`, C3974, the
    operator's decision 3, 2026-11-18): this module holds only the key, and opens nothing."""
    del by                                  # the engine pools by the kind `run` is asked as
    key = (scope or {}).get("session_pool")
    return {"pool": key} if isinstance(key, str) and key else {}


def run(op: str, args: dict, requests: list, scope: dict) -> RL.Answered:
    """The family's executor: *requests* (exactly what the check allowed) through THE reads
    engine as kind ``ai_analysis``, read beside any operation holding the device (a read takes
    no hold, C3832), masked and recorded on History › Reads. The engine signs in as the
    device's read-only account (H28: `reads.READ_ACCOUNT_KINDS`) and refuses a device without
    one by name before any session opens; that refusal is raised here in its words. No session
    is opened here: one way in, the engine's. Answered with the run's id and whom it signed in
    as (`read_loop.Answered`), so the send log names the read on History › Reads (H26)."""
    from modules.nsot import reads

    host = args["device"]
    record = reads.run(scope["network"], [host], list(requests),
                       scope.get("actor") or "the AI analysis", by=KIND,
                       purpose=scope.get("purpose") or f"the AI's read: {op}",
                       **_session_of(scope, KIND))
    record = _with_device_forms(record, host, scope)
    signed =((record.get("results") or {}).get(host) or {}).get("signed_in_as") or {}
    return RL.Answered(_answer_of(record, host), run=record.get("id") or "",
                       signed_in_as=dict(signed))


def run_many(items: list, scope: dict) -> list:
    """One device's several reads (`read_loop.ReadFamily.run_many`: ``[(op, args, requests)]``,
    one device's) in ONE reads-engine run: one session, one hold, each command once, in order;
    each read answered from its own commands, or the exception that read would have raised.
    Past the engine's `reads.MAX_COMMANDS` the reads run one by one (`run`)."""
    from modules.nsot import reads

    host = items[0][1]["device"]
    commands = list(dict.fromkeys(c.strip() for _op, _a, reqs in items for c in reqs))
    if len(commands) > reads.MAX_COMMANDS or any(a["device"] != host for _o, a, _r in items):
        return [_tried(run, op, args, reqs, scope) for op, args, reqs in items]
    record = reads.run(scope["network"], [host], commands,
                       scope.get("actor") or "the AI analysis", by=KIND,
                       purpose=scope.get("purpose") or "the AI's reads: "
                       + ", ".join(dict.fromkeys(op for op, _a, _r in items)),
                       **_session_of(scope, KIND))
    record = _with_device_forms(record, host, scope)
    got =(record.get("results") or {}).get(host) or {}
    by_command = {a.get("command"): a for a in got.get("answers") or []}
    signed = dict(got.get("signed_in_as") or {})
    out = []
    for _op, _args, reqs in items:
        mine = dict(got, answers=[by_command[c.strip()] for c in reqs
                                  if c.strip() in by_command])
        out.append(_tried(lambda: RL.Answered(_answer_of({"results": {host: mine}}, host),
                                              run=record.get("id") or "",
                                              signed_in_as=signed)))
    return out


def _tried(fn, *args):
    try:
        return fn(*args)
    except Exception as exc:                            # noqa: BLE001 (that read's failure)
        return exc


#: The shapes AI troubleshooting's family alone asks for (`modules/ai/fixit_reads.py`, S6):
#: the heal analysis's read set stays as its released pass-1 schema (heal_analysis v2)
#: declares it, so a feature's reads widen only with its own schema.
TELEMETRY = ("telemetry_brief", "telemetry_receiver", "telemetry_connection")
#: Those shapes' operations, declared over the same rule as every other.
TELEMETRY_OPS = tuple(_operation(*s) for s in SHAPES if s[0] in TELEMETRY)

#: The router read family: answers go out under the device state class (N20), the
#: configuration forms under the configuration class. The heal analysis's and the SDN
#: analyst's set: every shape but `TELEMETRY`.
AI_READS = RL.ReadFamily(name="router_cli", transport="cli", egress_class="device_state",
                         operations=tuple(_operation(*s) for s in SHAPES
                                          if s[0] not in TELEMETRY), run=run,
                         words="the AI read set for routers and switches")


# ── The AI's reads by command family (the operator, 2026-11-14, C3661; the review's BLOCKER) ──
#
# "replace the fixed read SHAPES with the Show commands engine ... on devices in the incident's
# scope", and, from Tier 1's review (the coordinator's decision, 2026-11-14): "the AI's `show`
# becomes a POSITIVE allowlist of command families, never 'anything Show commands allows minus a
# list'". With Mercury's account (privilege 15 after enable) a show can print a secret's
# position the left-out list never named (`show crypto isakmp key`, `show vtp password`, HSRP's
# authentication text), so a read the AI asks must be one of `SHOW_FAMILIES`, an engineer's
# troubleshooting reads, each naming the argument shapes it takes. The model names a read by its
# verb (an operation: `show`, `show_config`, `ping`, `traceroute`) and its words after the verb;
# code decides whether it runs, in this order:
# 1. Mercury's one allowlist (`readonly_commands.refusal`, the whole command, no Tier 1 extra), as
#    for Show commands, and a `;` refused; the read loop's transport rule asks it again;
# 2. the left-out lists (`COMMAND_LEFT_OUT`, `HEAVY`, `HEAVY_WHOLE`), a second layer under
#    the families;
# 3. a configuration form is `show_config`'s alone, under the configuration class (off by default,
#    on per network by an admin, C4431), and `show_config` takes nothing else (`CONFIG_FAMILIES`);
# 4. `show` takes only a family of `SHOW_FAMILIES`: its words (each abbreviated as IOS takes
#    them, two letters or more), then one of its tails, each slot of its shape compared with what
#    Mercury holds: an interface resolved by a unique canonical type (`resolve_interface`) to one
#    the device's committed golden holds, an address or prefix of the network (IPv4 and IPv6), a
#    netmask only right after an address, a subscription the device's intent declares and the
#    incident names, a VLAN or a number. Anything else is refused, naming the families, and is a
#    missing capability for review (`modules/ai/missing.py`): that is how Mercury learns what to
#    add. Spanning tree only of a known switch; the telemetry connections only on IOS-XE.
#    Where Mercury holds the device's grammar (`show_refusal`), a form inside a family it fills
#    (`GRAMMAR_FAMILIES`) may be any the grammar holds (`grammar_refusal`): never a word
#    `grammar_word_left_out` refuses, a word only the grammar allows written whole and taken
#    only after an object narrowing the answer (`NARROWING`: an interface the golden holds, an
#    address of the network, a prefix inside its subnets no wider than `GRAMMAR_WIDEST`), and
#    beyond the families' forms nothing without one;
# 5. a ping's or traceroute's target is an address of the network, its source an interface the
#    golden holds or an address of the network, its worst case inside 19.5's bounds; under the
#    read-only account its options need the installation choice `PING_CHOICE`.
# It then runs through `run`: the reads engine as kind ``ai_analysis``, Show commands' own
# engine and session path, recorded on History › Reads with whom it signed in as.

#: The words after a read's verb: one line of printable text (the families judge it).
COMMAND_WORDS = RL.Text(r"[!-~](?:[ -~]{0,238}[!-~])?",
                        "the command's words after its verb, on one line", most=240)

#: Refused whatever the families say (each by its whole words, any of them abbreviated): a
#: second layer, what the answer would print being a secret's position, the device's log (read
#: from Loki, masked, by the `logs` read), a heavy dump, or the commands people typed.
COMMAND_LEFT_OUT = (
    (("show", "key", "chain"), "it prints a secret's position"),
    (("show", "snmp"), "it prints a secret's position"),
    (("show", "users"), "it prints a secret's position"),
    (("show", "history"), "it prints the commands people typed, which may hold a secret"),
    (("show", "logging"), "the device's log reaches the model only from Loki, masked: ask the "
                          "logs read"),
    (("show", "tech-support"), "it runs for minutes, loads the device's CPU and prints its "
                               "configuration"),
    (("show", "crypto"), "it prints keys and key material"),
    (("show", "vtp", "password"), "it prints a secret's position"),
)
#: Heavy or unsafe forms a device's own grammar offers (C4382: a platform's `show ?` tree lists
#: them beside the reads), refused as `COMMAND_LEFT_OUT` is, each by its whole words and its
#: reason; the grammar probe does not walk them either (`modules/cli_grammar_probe.py`).
HEAVY = (
    (("show", "memory"), "it prints every block of the memory pools, thousands of lines, and "
                         "loads the device's CPU"),
    (("show", "buffers"), "its dump forms print packets' bytes, which may hold a secret"),
    (("show", "monitor", "capture"), "it prints captured packets' bytes, which may hold a "
                                     "secret"),
    (("show", "file"), "a file may be configuration"),
    # The independent review of 2026-11-29 (LOW-1): heavy forms a captured grammar offered.
    (("show", "ip", "cef", "internal"), "it prints every prefix's internal forwarding "
                                        "structures, thousands of lines"),
    (("show", "ipv6", "cef", "internal"), "it prints every prefix's internal forwarding "
                                          "structures, thousands of lines"),
    (("show", "ip", "ospf", "rib"), "it prints OSPF's whole local RIB, every route of it"),
    (("show", "ipv6", "ospf", "rib"), "it prints OSPF's whole local RIB, every route of it"),
    (("show", "ospfv3", "rib"), "it prints OSPF's whole local RIB, every route of it"),
)
#: Heavy forms refused only as these whole words (each abbreviated or not): a word more names a
#: narrower read (`show ip bgp summary`). The review of 2026-11-29, LOW-1: the whole BGP table,
#: which on a router holding the Internet's routes is a million lines.
HEAVY_WHOLE = (
    (("show", "ip", "bgp"), "it prints the whole BGP table: ask for a prefix, a neighbor or "
                            "the summary"),
    (("show", "ip", "bgp", "all"), "it prints every address family's whole BGP table"),
    (("show", "ip", "bgp", "ipv4", "unicast"), "it prints the whole BGP table: ask for a "
                                               "prefix, a neighbor or the summary"),
    (("show", "ip", "bgp", "ipv6", "unicast"), "it prints the whole IPv6 BGP table: ask for "
                                               "a prefix, a neighbor or the summary"),
    (("show", "bgp", "ipv6", "unicast"), "it prints the whole IPv6 BGP table: ask for a "
                                         "prefix, a neighbor or the summary"),
)
#: Forms a device's grammar never opens (C4382): read only as the hand-kept families list them
#: (`SHOW_FAMILIES`, where ``standby brief`` and ``vrrp brief`` are), never in any other form
#: the device offers. Tier 1's review of 2026-11-14 planted each: with Mercury's account a show
#: of these prints a secret's position or a piece of configuration (tests/test_ai_engineer_reads
#: .py's planted table). The grammar probe walks none of them.
GRAMMAR_LEFT_OUT = (
    (("show", "standby"), "beyond its brief form it prints the group's authentication text"),
    (("show", "vrrp"), "beyond its brief form it prints the group's authentication text"),
    (("show", "glbp"), "it prints the group's authentication text"),
    (("show", "aaa"), "it may print a server's key"),
    (("show", "radius"), "it may print a server's key"),
    (("show", "tacacs"), "it may print a server's key"),
    (("show", "sdwan"), "its forms print the running configuration"),
    (("show", "policy-map"), "it prints a piece of configuration"),
    (("show", "class-map"), "it prints a piece of configuration"),
    # Never HEAVY: a hand-kept family's refusal names it (Tier 1's planted `parser macro`).
    (("show", "parser"), "it prints a piece of configuration (its macros), and its dump forms "
                         "the command parser's own tree, minutes of output"),
    (("show", "alias"), "it prints a piece of configuration"),
    (("show", "event"), "it prints a piece of configuration (its policies)"),
)
#: Words a grammar form never holds, at any depth (the independent review of 2026-11-29,
#: HIGH-1: IOS 15.2's grammar offered `show ip bgp template peer-session`, whose template may
#: hold a neighbor's password, and `show vlan access-map`, `show vlan filter`, `show ip bgp
#: neighbors <a> policy`: configuration under `show`). Each refused as the word the device
#: offers or as the word typed, with everything under it; the grammar probe walks none of them.
GRAMMAR_DEEP_LEFT_OUT = (
    ("template", "a template is configuration, and a BGP peer-session template may hold a "
                 "neighbor's password"),
    ("policy", "it prints configured policy, a piece of configuration"),
    ("access-map", "it prints a VLAN access map, a piece of configuration"),
    ("filter", "it prints a configured filter, a piece of configuration"),
    ("access-log", "it prints configured access logging, a piece of configuration"),
    ("config", "it prints a piece of configuration"),
    ("configuration", "it prints a piece of configuration"),
    ("running-config", "it prints the running configuration: show_config's"),
    ("startup-config", "it prints the startup configuration: show_config's"),
    ("password", "it prints a secret's position"),
    ("key", "it prints a key or a secret's position"),
    ("secret", "it prints a secret's position"),
    ("community", "it prints configured communities, and an SNMP community is a secret"),
    ("crypto", "it prints keys and key material"),
    ("rib", "it prints a routing protocol's whole local RIB, every route of it"),
    # The third review of 2026-11-29: `show interfaces <if> monitor`, even after its interface.
    ("monitor", "it prints continuously, a read that never ends"),
)
#: A grammar keyword whose own help (the device's description of it, in the grammar file) names
#: configuration or a secret's position (HIGH-1): refused with everything under it, unless a
#: hand-kept family takes that word at that place (`show interfaces`, whose help is "Interface
#: status and configuration", is a family's own word). By resemblance, which is safe: a read
#: described as "configured dampening parameters" is refused with the rest. Each a word's
#: beginning (``config`` of "configured", ``key`` of "keyring", ``polic`` of the device's own
#: "polices"). Since the third review of 2026-11-29, also help naming packets, a capture, a log
#: or a buffer (packets' bytes, a device's log outside Loki: "Packets received with a bad
#: checksum", "Log Buffer", "Event log") or a read that goes on ("Show interface
#: continuously"), at any place, an object narrowing the answer before it or not.
GRAMMAR_HELP_LEFT_OUT = re.compile(
    r"\b(?:config|password|secret|key|communit|certificate|crypto|credential|template|polic"
    r"|access-map|access[- ]?list|filter|aaa|user|histor|packet|captur|log|buffer|continu)\w*",
    re.I)
#: The one help word allowed where it names no configuration: an interface's own rate history,
#: directly after the interface (`show interfaces GigabitEthernet1 history`).
_HISTORY_AFTER_INTERFACE = "history"


def grammar_word_left_out(word: str, help_text: str = "", *, after_interface: bool = False,
                          a_family_word: bool = False) -> str:
    """Why a grammar never takes *word* (a keyword the device offers, or a word typed into one
    of its slots), its help *help_text*, or ``""``: a `GRAMMAR_DEEP_LEFT_OUT` word, at any
    depth; else, for a word no hand-kept family takes at that place (*a_family_word* False), a
    help `GRAMMAR_HELP_LEFT_OUT` matches, except ``history`` directly after an interface
    (*after_interface*). The check (`grammar_refusal`) and the probe (`modules/cli_grammar_probe
    .py`) share it."""
    low = (word or "").lower()
    for deep, reason in GRAMMAR_DEEP_LEFT_OUT:
        if low == deep:
            return f"`{deep}` is never read through a grammar: {reason}"
    if a_family_word:
        return ""
    if after_interface and low == _HISTORY_AFTER_INTERFACE:
        return ""
    m = GRAMMAR_HELP_LEFT_OUT.search(help_text or "")
    if m:
        return (f"`{word}` is never read through a grammar: the device describes it as "
                f"\"{' '.join(str(help_text).split())[:80]}\", which names "
                f"{m.group(0).lower()} (configuration, a secret's position, packets' bytes, "
                "a log or a read that goes on)")
    return ""


def family_takes(taken: list, word: str) -> bool:
    """Whether a hand-kept family (`SHOW_FAMILIES`) takes the keyword *word* right after
    *taken* (the words after `show` so far: each a keyword as the grammar holds it, or None for
    a value: an interface, an address, a number, a name), every literal compared whole and a
    family's slot matched only by a value."""
    low = (word or "").lower()
    n = len(taken)
    for pattern in _FAMILY_PATTERNS:
        if len(pattern) <= n or pattern[n] != low:
            continue
        if all((p.startswith("{") and t is None) or (t is not None and p == t.lower())
               for p, t in zip(pattern, taken)):
            return True
    return False


#: The widest prefix a grammar's place takes, by IP version (the third review of 2026-11-29: a
#: `/0` or a wide prefix before `longer-prefixes` is the whole table). A narrower bound than
#: the families' own `{p4}` `{p6}`, which are exact lookups (`_prefix_of_network`).
GRAMMAR_WIDEST = {4: 16, 6: 48}
#: What narrows an answer, said in a refusal (`grammar_refusal`).
NARROWING = ("an interface the golden holds, an IPv4 or IPv6 address of the network (an IPv4 "
             "address with its mask where the device takes one: without it the device reads "
             "the address's classful network), or a prefix inside a subnet of the network no "
             "wider than /16 (IPv4) or /48 (IPv6)")

#: The families whose forms the device's grammar may fill (the independent review of
#: 2026-11-29, HIGH-1; STANDING_APPROVAL_LOG "The AI's grammar check fills a known family's
#: forms only"): a show the grammar allows must begin with one of these words, so a grammar
#: never opens a top-level keyword the families do not name (`show route-map`, `show
#: object-group`: configuration; `show platform software trace …`: process logs). The rest of
#: `SHOW_FAMILIES` (`platform`, `processes`, `environment`, `version`, `inventory`, telemetry,
#: `errdisable recovery`, `standby`, `vrrp`) takes its listed forms alone. A positive list: a
#: family joins it by name.
GRAMMAR_FAMILIES = (
    "interfaces", "port-security", "ip interface", "ipv6 interface", "ip route", "ipv6 route",
    "ip cef", "ipv6 cef", "ip bgp", "bgp ipv6 unicast", "ip ospf", "ipv6 ospf", "ospfv3",
    "ip protocols", "bfd neighbors", "cdp neighbors", "lldp neighbors", "ip arp",
    "ipv6 neighbors", "mac address-table", "spanning-tree", "vlan", "etherchannel",
    "ntp associations", "ntp status", "ip sla statistics", "ip sla summary", "track", "clock",
)


def _grammar_family(words: list) -> str:
    """The `GRAMMAR_FAMILIES` family *words* (after `show`) begin with, each word as IOS takes
    it (`_word_is`), the longest first; ``""`` for none."""
    for family in sorted(GRAMMAR_FAMILIES, key=lambda f: -len(f.split())):
        fixed = family.split()
        if len(words) >= len(fixed) and all(_word_is(t, w) for t, w in zip(words, fixed)):
            return family
    return ""

#: `show`'s families: ``(words, (tail, ...))``, each tail a space-separated pattern of literal
#: words and slots: ``{if}`` an interface the golden holds, ``{a4}`` ``{a6}`` any one unicast
#: address, of the network or beyond it (`_looked_up`, C4427), ``{p4}`` ``{p6}`` a prefix of the
#: network, ``{mask}`` an IPv4 netmask (only after an address),
#: ``{vlan}`` 1 to 4094, ``{n}`` a number of up to 10 digits, ``{sub}`` a telemetry
#: subscription, ``{mac}`` a MAC in IOS's dotted form, ``{name}`` a VRF's name. ``""`` is the
#: family's words alone. The floor is the AI read set's shapes and the heal runbooks' commands
#: (tests/test_ai_engineer_reads.py holds both to these).
SHOW_FAMILIES = (
    ("interfaces", ("", "{if}", "description", "status", "status err-disabled", "counters",
                    "trunk", "summary", "{if} counters", "{if} status", "{if} switchport",
                    "{if} trunk")),
    # An err-disabled port's reads (the operator, 2026-11-15, C3797), measured first through
    # the reads engine on three of the lab's switches (tests/fixtures/errdisable/README.md),
    # as a person runs them in Show commands.
    ("errdisable recovery", ("",)),
    ("port-security", ("interface {if}",)),
    ("ip interface", ("", "brief", "{if}")),
    ("ipv6 interface", ("", "brief", "{if}")),
    ("ip route", ("", "summary", "{a4}", "{a4} {mask}", "{p4}", "vrf {name}", "vrf {name} {a4}",
                  "connected", "static", "ospf", "bgp")),
    ("ipv6 route", ("", "summary", "{a6}", "{p6}", "connected", "static", "ospf", "bgp")),
    ("ip cef", ("", "{a4}", "{a4} detail", "{p4}", "summary")),
    ("ipv6 cef", ("", "{a6}", "{p6}", "summary")),
    ("ip bgp", ("summary", "neighbors", "neighbors {a4}", "neighbors {a4} routes",
                "neighbors {a4} advertised-routes", "neighbors {a4} received-routes", "{a4}",
                "{p4}")),
    # A neighbour's advertised and received routes, IPv6 beside IPv4 (C4440: the assistant's
    # `... neighbors <a6> advertised-routes` was refused, the grammar's walk having stalled
    # there, C4434, and this family not listing it).
    ("bgp ipv6 unicast", ("summary", "neighbors", "neighbors {a6}", "neighbors {a6} routes",
                          "neighbors {a6} advertised-routes",
                          "neighbors {a6} received-routes", "{a6}", "{p6}")),
    ("ip ospf", ("", "neighbor", "neighbor detail", "neighbor {if}", "neighbor {if} detail",
                 "interface", "interface brief", "interface {if}", "database")),
    ("ipv6 ospf", ("neighbor", "neighbor detail", "interface", "interface brief",
                   "interface {if}")),
    ("ospfv3", ("neighbor", "neighbor detail", "interface brief")),
    ("ip protocols", ("", "summary")),
    ("bfd neighbors", ("", "details")),
    ("cdp neighbors", ("", "detail", "{if}", "{if} detail")),
    ("lldp neighbors", ("", "detail", "{if}", "{if} detail")),
    ("ip arp", ("", "{a4}", "{if}")),
    ("arp", ("",)),
    ("ipv6 neighbors", ("", "{a6}", "{if}")),
    ("mac address-table", ("address {mac}", "interface {if}", "vlan {vlan}", "dynamic", "count")),
    ("spanning-tree", ("", "summary", "root", "blockedports", "interface {if}",
                       "interface {if} detail", "vlan {vlan}")),
    ("vlan", ("brief", "id {vlan}")),
    ("etherchannel", ("summary",)),
    ("telemetry ietf subscription", ("all", "all brief", "all detail", "{sub}", "{sub} detail",
                                     "{sub} receiver")),
    ("telemetry internal connection", ("",)),
    ("version", ("",)),
    ("inventory", ("",)),
    ("platform", ("",)),
    ("processes cpu", ("", "sorted", "history", "platform sorted")),
    ("processes memory", ("", "sorted")),
    ("environment", ("", "all")),
    ("clock", ("", "detail")),
    ("ntp associations", ("", "detail")),
    ("ntp status", ("",)),
    ("ip sla statistics", ("", "{n}")),
    ("ip sla summary", ("",)),
    ("track", ("", "brief", "{n}")),
    # Their brief forms only: the detail forms print the authentication text.
    ("standby", ("brief",)),
    ("vrrp", ("brief",)),
)
#: Every `SHOW_FAMILIES` form as its words, literal or ``{slot}`` (`family_takes`).
_FAMILY_PATTERNS = tuple(tuple(f"{family} {tail}".split()) for family, tails in SHOW_FAMILIES
                         for tail in tails)
#: `show_config`'s families: the configuration forms, under the configuration class.
CONFIG_FAMILIES = (
    ("running-config", ("", "interface {if}")),
    ("startup-config", ("",)),
    ("derived-config", ("", "interface {if}")),
    ("configuration", ("",)),
    ("archive", ("",)),
    ("access-lists", ("",)),
    ("ip access-lists", ("", "{name}")),
    ("ipv6 access-list", ("", "{name}")),
    # A policy's configuration and its counters (C4435: a policy-routing plan's verify asked
    # `show route-map <name>` and `show ip policy`, refused as no family's; the route-map's
    # "Policy routing matches" and a policy-map's per-class counters are the reads that say
    # whether traffic takes the policy). Configuration, so the configuration class's.
    ("route-map", ("", "{name}")),
    ("ip policy", ("",)),
    ("ipv6 policy", ("",)),
    ("policy-map", ("", "{name}", "interface", "interface {if}", "interface {if} input",
                    "interface {if} output")),
    ("class-map", ("", "{name}")),
)
#: The configuration forms as whole words, so `show` refuses them by name.
CONFIG_FORMS = tuple(("show",) + tuple(w.split()) for w, _t in CONFIG_FAMILIES)

#: The most an AI ping or traceroute may hold its device, in seconds, by its own arguments and
#: IOS's defaults (`readonly_commands.bound_seconds` less its slack): 19.5's fixed bounds, a
#: traceroute of ttl 1 to 16, one probe, 2 s each (32 s), with 8 s beside it. A person's Show
#: commands allows 300 s; a model's reads stay inside the bounds 19.5 set for them.
AI_TARGET_SECONDS = 40


def target_bound(scope: dict) -> int:
    """How long an AI ping or traceroute may hold its device, in seconds: `AI_TARGET_SECONDS`,
    or, for a scope that says ``engine_bounds`` (the toolbar assistant's, `assistant.scope_of`;
    it has no wall time), the reads engine's own bound for a person's Show commands
    (`readonly_commands.BOUND_SECONDS` less its slack: a plain traceroute's 270 s fits).
    C4439, the operator's "the only limit should be no changes without human approval": the
    assistant asked a switch's plain traceroute, the one form the switch answers (C4436), and
    40 s refused it."""
    from modules import readonly_commands

    if (scope or {}).get("engine_bounds") is True:
        return readonly_commands.BOUND_SECONDS - readonly_commands.SLACK_SECONDS
    return AI_TARGET_SECONDS
#: An interface-shaped token: a type word, then its number and its slot, port and subinterface.
_IF_TOKEN = re.compile(r"([A-Za-z][A-Za-z-]*)([0-9][0-9/.:]*)\Z")
_NUMBERS = re.compile(r"[0-9][0-9/.:]*\Z")
_VRF = re.compile(r"[A-Za-z0-9_.-]{1,32}\Z")
_MAC = re.compile(r"[0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\Z")


def _abbreviates(words: list, full: tuple) -> bool:
    """*words* begin with an abbreviation of *full*, word by word: each a prefix of its word,
    one letter or more, without case. Wider than IOS's own matching on purpose: refusing by
    resemblance is safe (``show r`` is read as the running configuration, and refused as it)."""
    if len(words) < len(full):
        return False
    return all(w and f.startswith(w.lower()) for w, f in zip(words, full))


def _word_is(typed: str, word: str) -> bool:
    """*typed* names *word* as IOS takes it: the word, or its prefix of two letters or more."""
    low = typed.lower()
    return low == word or (len(low) >= 2 and word.startswith(low))


def _interface_type(word: str) -> str:
    """The canonical interface type *word* names: a type or an abbreviation `ifnames` lists, or
    a unique prefix of one canonical type (``Gig`` and ``G`` → ``GigabitEthernet``, ``Loop`` →
    ``Loopback``); ``""`` for no type or more than one (``T``: TenGigabitEthernet, Tunnel and
    TwentyFiveGigE)."""
    from modules.nsot.ifnames import INTERFACE_PREFIXES

    low = word.lower()
    for canon, abbrevs in INTERFACE_PREFIXES:
        if any(low == a.lower() for a in abbrevs):
            return canon
    hits = {canon for canon, _a in INTERFACE_PREFIXES if canon.lower().startswith(low)}
    return next(iter(hits)) if len(hits) == 1 else ""


def resolve_interface(token: str, host: str, scope: dict) -> tuple:
    """``(the golden's interface name, "")`` when *token* names, by a unique canonical type and
    its number, an interface *host*'s committed golden holds; ``("", why)`` otherwise, naming the
    token and what the golden holds."""
    from modules.nsot.ifnames import canonical

    held = ((((scope or {}).get("devices") or {}).get(host) or {}).get("interfaces") or ())
    m = _IF_TOKEN.fullmatch(token or "")
    kind = _interface_type(m.group(1)) if m else ""
    if not kind:
        return "", (f"{token!r} is not an interface Mercury can name: its type is none of the "
                    f"interface types Mercury knows, or more than one (it holds "
                    f"{_listed(held)})")
    wanted = (kind + m.group(2)).lower()
    for h in held:
        if canonical(h).lower() == wanted:
            return h, ""
    return "", f"{token} is not an interface {host}'s golden holds (it holds {_listed(held)})"


def _address_token(token: str):
    """``(kind, value)`` for a token that is an address (``"address"``) or a prefix
    (``"prefix"``), else ``(None, None)``. A netmask is an address here: it is a mask only in a
    slot that takes one, right after an address (`_slot`)."""
    if "/" in token:
        try:
            return "prefix", ipaddress.ip_network(token, strict=False)
        except ValueError:
            return None, None
    try:
        return "address", ipaddress.ip_address(token)
    except ValueError:
        return None, None


def _is_netmask(token: str) -> bool:
    try:
        bits = int(ipaddress.IPv4Address(token))
    except ValueError:
        return False
    low = ~bits & 0xFFFFFFFF
    return (low + 1) & low == 0


def _prefix_of_network(net, scope) -> str:
    """The families' ``{p4}`` ``{p6}`` (`_slot`): a prefix holding or inside a subnet of the
    network. Kept as it is (the third review of 2026-11-29): the forms using it, `ip route`,
    `ipv6 route`, `ip cef`, `ipv6 cef`, `ip bgp` and `bgp ipv6 unicast` with a prefix, are
    exact lookups (a supernet, ``/0`` among them, prints its own one entry); a grammar's place
    takes `_grammar_prefix` instead."""
    network = (scope or {}).get("network") or "the network"
    for prefix in (scope or {}).get("prefixes") or ():
        held = ipaddress.ip_network(prefix, strict=False)
        if held.version == net.version and (net.subnet_of(held) or held.subnet_of(net)):
            return ""
    return (f"{net} is not a prefix of {network}: it neither holds nor lies inside a subnet "
            "its interfaces carry")


def _grammar_prefix(net, scope, typed: str = "") -> str:
    """``""`` when *net* may fill a grammar's place: no wider than `GRAMMAR_WIDEST` and inside
    a subnet the network's interfaces carry (never a supernet of one, as the families' exact
    lookups take, `_prefix_of_network`), else why, naming *typed* (what was written: a prefix,
    or an address and its mask)."""
    network = (scope or {}).get("network") or "the network"
    shown = f"`{typed}` ({net})" if typed and typed != str(net) else f"`{net}`"
    widest = GRAMMAR_WIDEST[net.version]
    if net.prefixlen < widest:
        return (f"{shown} is wider than /{widest}, the widest IPv{net.version} prefix a "
                f"grammar's place takes" + (" (a /0 is every address)" if not net.prefixlen
                                             else "") + ": ask for a narrower prefix")
    for prefix in (scope or {}).get("prefixes") or ():
        held = ipaddress.ip_network(prefix, strict=False)
        if held.version == net.version and net.subnet_of(held):
            return ""
    return (f"{shown} does not lie inside a subnet {network}'s interfaces carry, as a prefix in "
            "a grammar's place must (the families' own forms take the subnet's exact entry)")


def _slot(slot: str, token: str, host: str, scope: dict) -> str:
    """``""`` when *token* fills *slot* (`SHOW_FAMILIES`' shapes), else why."""
    if slot == "if":
        return resolve_interface(token, host, scope)[1]
    if slot in ("a4", "a6"):
        kind, value = _address_token(token)
        if kind != "address" or value.version != int(slot[1]):
            return f"{token!r} is not one IPv{slot[1]} address"
        return _looked_up(str(value), scope)
    if slot in ("p4", "p6"):
        kind, value = _address_token(token)
        if kind != "prefix" or value.version != int(slot[1]):
            return f"{token!r} is not one IPv{slot[1]} prefix"
        return _prefix_of_network(value, scope)
    if slot == "mask":
        return "" if _is_netmask(token) else f"{token!r} is not an IPv4 netmask"
    if slot == "vlan":
        return "" if token.isdigit() and 1 <= int(token) <= 4094 else (
            f"{token!r} is not a VLAN, 1 to 4094")
    if slot == "n":
        return "" if token.isdigit() and len(token) <= 10 else f"{token!r} is not a number"
    if slot == "sub":
        if not (token.isdigit() and len(token) <= 10):
            return f"{token!r} is not a telemetry subscription id"
        return _subscription_named({"device": host, "subscription": token}, scope)
    if slot == "mac":
        return "" if _MAC.fullmatch(token) else f"{token!r} is not a MAC in IOS's dotted form"
    if slot == "name":
        return "" if _VRF.fullmatch(token) else f"{token!r} is not a name"
    return f"no slot {slot}"


def _tail_refusal(tail: str, rest: list, host: str, scope: dict) -> tuple:
    """``(matched, why)``: whether *rest* has *tail*'s shape word for word, and, when it does,
    why a slot's value is refused (``""``: it may be read)."""
    pattern = tail.split()
    if len(pattern) != len(rest):
        return False, ""
    for want, token in zip(pattern, rest):
        if not (want.startswith("{") and want.endswith("}")) and not _word_is(token, want):
            return False, ""
    for want, token in zip(pattern, rest):
        if want.startswith("{") and want.endswith("}"):
            why = _slot(want[1:-1], token, host, scope)
            if why:
                return True, why
    return True, ""


def family_refusal(words: list, host: str, scope: dict, families=SHOW_FAMILIES) -> str:
    """``""`` when *words* (after `show`) are one of *families* in one of its tails, every slot
    compared, else why. A split interface name (``GigabitEthernet 4``) is refused, asking for one
    word, so it is compared with the golden; anything outside the families is refused naming
    them, the words a missing capability records."""
    why = _family_refusal(words, host, scope, families)
    if why and ("read families" in why or "is not an interface Mercury can name" in why):
        # A refused form holding a type word and a number apart (``GigabitEthernet 4``) is said
        # as that, so the model writes one word; a family's own `vlan 10` is no interface.
        for i, token in enumerate(words[:-1]):
            if _interface_type(token) and not _IF_TOKEN.fullmatch(token) \
                    and _NUMBERS.fullmatch(words[i + 1]):
                return (f"write the interface as one word, `{token}{words[i + 1]}`, so "
                        f"Mercury can compare it with {host}'s golden")
    return why


def grammar_of(host: str, scope: dict):
    """The committed grammar of *host*'s platform and image train (`cli_grammar.shipped`: the
    scope's ``dialect`` and ``image``, the golden's ``version`` line), or None: none kept, or the
    scope does not say (then `SHOW_FAMILIES` decide, the closed side)."""
    from modules.ai import cli_grammar

    dev = ((scope or {}).get("devices") or {}).get(host) or {}
    platform, train = dev.get("dialect") or "", dev.get("image") or ""
    return cli_grammar.shipped(platform, train) if platform and train else None


def _offered(node: dict, most: int = 40) -> str:
    """What a grammar *node* offers, in the device's order: its keywords, an interface (its
    types, as one word), its typed slots, ``|`` and ``<cr>``."""
    items = list((node.get("keywords") or {}))
    types = list(node.get("types") or {})
    if types:
        items.append("an interface as one word (" + ", ".join(types[:12])
                     + (", ..." if len(types) > 12 else "") + ")")
    items += [s.get("text") or s.get("kind") for s in node.get("slots") or ()]
    items += (["| (an output modifier)"] if node.get("pipe") else []) + (
        ["<cr> (the command ends here)"] if node.get("cr") else [])
    return _listed(items, most=most)


def _a_mask_slot(slot: dict) -> bool:
    """A grammar slot taking an IPv4 netmask: an IPv4 slot whose own help names a mask."""
    return slot.get("kind") == "ipv4" and "mask" in str(slot.get("help") or "").lower()


#: A grammar slot's own help naming an OSPF area ID or a router ID (C4392): "OSPF area ID in
#: IP address format", "OSPFv3 area ID in IP address format", "neighbor router ID", as the
#: captured grammars word them.
_ID_HELP = re.compile(r"\b(?:area|router) id\b", re.I)


def _an_id_slot(slot: dict) -> bool:
    """A grammar slot taking an OSPF area ID or router ID written as an IPv4 address: an
    identifier in an address's shape, never an address of the network (C4392)."""
    return slot.get("kind") == "ipv4" and bool(_ID_HELP.search(str(slot.get("help") or "")))


def _fills(slot: dict, token: str, scope: dict = None, before: str = "") -> tuple:
    """``(fits, why, narrows)``: whether *token* has *slot*'s shape; when it has, why its value
    is still refused (``""``: it fills the slot); and whether it narrows the answer
    (`grammar_refusal`). An address is compared with the network as the families' ``{a4}``
    ``{a6}`` are (`_of_network`; the review of 2026-11-29, LOW-2), and narrows, but an IPv4
    address where the device takes a mask after it narrows only with that mask (without it the
    device reads the address's classful network). A prefix, and an IPv4 address *before* with
    its netmask, fills only as `_grammar_prefix` takes it (the third review: never a ``/0``, a
    prefix wider than `GRAMMAR_WIDEST` or a supernet of the network's subnets), and narrows. A
    slot whose help names a mask takes only a netmask; one whose help names an area or router
    ID takes any IPv4 address's shape, and narrows (`_an_id_slot`, C4392). A name is never one of
    `GRAMMAR_DEEP_LEFT_OUT`'s words; a number, a name or a MAC never narrows."""
    kind = slot.get("kind")
    if kind == "range":
        if not (token.isdigit() and len(token) <= 20):
            return False, "", False
        low, high = int(slot.get("low", 0)), int(slot.get("high", -1))
        return True, ("" if low <= int(token) <= high else
                      f"{token} is outside {slot.get('text') or f'<{low}-{high}>'}"), False
    if kind in ("ipv4", "ipv6", "prefix4", "prefix6"):
        if "%" in token:
            return False, "", False
        got, value = _address_token(token)
        want = "prefix" if kind.startswith("prefix") else "address"
        if not (got == want and value.version == int(kind[-1])):
            return False, "", False
        if want == "prefix":
            why = _grammar_prefix(value, scope)
            return True, why, not why
        if _a_mask_slot(slot):
            if not _is_netmask(token):
                return False, "", False
            got, address = _address_token(before or "")
            if got != "address" or address.version != 4:
                net = ipaddress.ip_network(f"0.0.0.0/{token}")
                return True, ("" if net.prefixlen >= GRAMMAR_WIDEST[4] else _grammar_prefix(
                    net, scope, token)), False
            why = _grammar_prefix(ipaddress.ip_network(f"{address}/{token}", strict=False),
                                  scope, f"{before} {token}")
            return True, why, not why
        if _an_id_slot(slot):
            # An area or router ID is an identifier in an address's shape (area 0.0.0.0, a
            # router ID no subnet holds): it fills by its shape and narrows the answer to that
            # area or neighbour, never looked up as an address of the network (C4392).
            return True, "", True
        why = _looked_up(str(value), scope)
        masked = kind == "ipv4" and any(_a_mask_slot(s) for s in
                                        (slot.get("node") or {}).get("slots") or ())
        return True, why, not why and not masked
    if kind == "mac":
        return bool(_MAC.fullmatch(token)), "", False
    if kind == "word":
        if not _VRF.fullmatch(token):
            return False, "", False
        return True, grammar_word_left_out(token), False
    if kind == "line":
        return True, (f"`{token}` would fill {slot.get('text') or 'LINE'}, free text to the "
                      "line's end, which Mercury never sends to a device"), False
    return False, "", False


def _type_of(name: str) -> str:
    from modules.nsot.ifnames import canonical

    m = _IF_TOKEN.fullmatch(canonical(name or ""))
    return m.group(1).lower() if m else ""


def grammar_refusal(doc: dict, words: list, host: str, scope: dict, *, pipe: bool = False) -> str:
    """``""`` when *words* (after `show`) are a command *doc*'s grammar holds: each word, at its
    place, a keyword the device offers there (IOS's abbreviation: the word itself, or a prefix
    of exactly one of that place's keywords), an interface as one word that `resolve_interface`
    finds in *host*'s golden and whose type the place offers, or a value of one of the place's
    typed slots (a number in its range, an IPv4 or IPv6 address or prefix, a MAC, a name of
    `_VRF`'s shape; never LINE's free text); then ``<cr>`` offered where the words end, or
    ``|`` when an output modifier follows (*pipe*: the modifier itself is
    `readonly_commands.refusal`'s). A keyword no hand-kept family takes at its place
    (`family_takes`) is taken only after an object narrowing the answer, and a command holding
    none is refused where it ends (`NARROWING`, `_fills`; the third review of 2026-11-29, a
    positive constraint in place of word lists): with nothing narrowing it, a command is read
    only as a family's own form, which `show_refusal` asks the families for. Else why, from the
    furthest place reached: the word, its place and what the device offers there."""
    label = f"{doc.get('platform') or 'the platform'} {doc.get('train') or ''}".strip()
    best = [-1, ""]

    def fail(i, why):
        if i > best[0]:
            best[:] = [i, why]

    def at(i):
        return f"`show {' '.join(words[:i])}`" if i else "`show`"

    def accepts(node, i, taken=(), after_if=False, narrowed=False) -> bool:
        # *taken*: the words so far as `family_takes` reads them; *after_if*: this place is
        # directly after an interface; *narrowed*: an object narrowing the answer came before
        # this place (`NARROWING`).
        if not node.get("walked"):
            fail(i, f"Mercury's grammar for {label} does not hold what follows {at(i)} "
                    f"({node.get('why') or 'not measured'})")
            return False
        if node.get("error"):
            fail(i, f"{label}'s device refused {at(i)} when its grammar was measured "
                    f"({node['error']})")
            return False
        if i == len(words):
            if pipe and not node.get("pipe"):
                fail(i, f"{at(i)} takes no output modifier on {label}: it offers "
                        f"{_offered(node)}")
                return False
            if not pipe and not node.get("cr"):
                fail(i, f"{at(i)} is not a whole command on {label}: after it the device "
                        f"offers {_offered(node)}")
                return False
            if not narrowed:
                # The third review of 2026-11-29: a command with nothing narrowing it is read
                # only as a family's own form (`show_refusal` asks the families when the
                # grammar refuses): an end only the grammar has (`show mac address-table`, a
                # family's words alone; `show vlan id 1-4094`, a name where the family takes a
                # VLAN) is a whole table too.
                fail(i, f"{at(i)} holds nothing narrowing the answer and is not one of the "
                        f"families' forms, and on {label} such a command is read only after an "
                        f"object narrowing the answer: {NARROWING}")
                return False
            return True
        token, low = words[i], words[i].lower()
        deep = grammar_word_left_out(token)
        if deep:
            fail(i, deep)
            return False
        keywords = node.get("keywords") or {}
        hits = [k for k in keywords if k.lower() == low] or [
            k for k in keywords if k.lower().startswith(low)]
        if len(hits) == 1:
            hit = hits[0]
            if hit.endswith(":"):
                fail(i, f"`{hit}` is a file system, and a file may be configuration")
                return False
            takes = family_takes(taken, hit)
            why = grammar_word_left_out(hit, (keywords[hit] or {}).get("help") or "",
                                        after_interface=after_if, a_family_word=takes)
            if why:
                fail(i, why)
                return False
            if hit.lower() != low and not takes:
                # The review of 2026-11-29, MEDIUM-1: a grammar is applied by platform and
                # train, so a prefix unique on the image measured may name another command on
                # another image of the train. Allowing by resemblance is not safe.
                fail(i, f"`{token}` after {at(i)} abbreviates `{hit}`, a word only {label}'s "
                        "grammar allows there, and such a word is written whole (the grammar "
                        "was measured on one image of its train, and on another a prefix may "
                        f"name another command): write `{hit}`")
                return False
            if not takes and not narrowed:
                # The third review of 2026-11-29 (NOT SAFE: word lists kept leaving whole
                # tables open), by shape: a word only the grammar allows comes after an
                # object narrowing the answer, or not at all.
                fail(i, f"`{hit}` after {at(i)} is a word only {label}'s grammar allows there, "
                        "and such a word is read only after an object narrowing the answer "
                        f"comes before it: {NARROWING}")
                return False
            return accepts(keywords[hit].get("node") or {}, i + 1, tuple(taken) + (hit,),
                           False, narrowed)
        if len(hits) > 1:
            fail(i, f"`{token}` after {at(i)} is ambiguous on {label}: it begins "
                    f"{_listed(hits)}; write more of the word")
            return False
        types = node.get("types") or {}
        if types and _IF_TOKEN.fullmatch(token):
            name, why = resolve_interface(token, host, scope)
            offered = {(_interface_type(t) or t).lower() for t in types}
            if why:
                fail(i, why)
            elif _type_of(name) not in offered:
                fail(i, f"{token} is an interface of a type {label} does not offer after "
                        f"{at(i)} (it offers {_listed(list(types))})")
            elif accepts(node.get("after_interface") or {}, i + 1, tuple(taken) + (None,),
                         True, True):
                return True
        elif types and i + 1 < len(words) and _interface_type(token) \
                and _NUMBERS.fullmatch(words[i + 1]):
            fail(i, f"write the interface as one word, `{token}{words[i + 1]}`, so Mercury can "
                    f"compare it with {host}'s golden")
            return False
        for slot in node.get("slots") or ():
            fits, why, narrows = _fills(slot, token, scope, words[i - 1] if i else "")
            if not fits:
                continue
            if why:
                fail(i, why)
            elif accepts(slot.get("node") or {}, i + 1, tuple(taken) + (None,), False,
                         narrowed or narrows):
                return True
        fail(i, f"`{token}` (word {i + 1} after `show`, after {at(i)}) is not one {label} "
                f"offers there: it offers {_offered(node)}")
        return False

    return "" if accepts(doc.get("tree") or {}, 0) else best[1]


def show_refusal(words: list, host: str, scope: dict, *, pipe: bool = False) -> str:
    """``""`` when `show` *words* may be read on *host*, else why. Where Mercury holds the
    device's grammar (`grammar_of`), any form the grammar holds (`grammar_refusal`), and the
    hand-kept forms beside it (`SHOW_FAMILIES`: a place the grammar's walk did not reach keeps
    what was read before), the grammar's refusal said when both refuse (it names what the
    device offers at the word). Without one, the hand-kept forms alone."""
    doc = grammar_of(host, scope)
    if doc is None:
        return family_refusal(words, host, scope)
    for full, reason in GRAMMAR_LEFT_OUT:
        if _abbreviates(["show"] + list(words), full):
            why = family_refusal(words, host, scope)
            return (f"`{' '.join(full)}` is read only in the AI's listed forms, never in another "
                    f"its grammar offers ({reason}): {why}") if why else ""
    if not _grammar_family(words):
        # Outside the families a grammar fills: the listed forms alone (HIGH-1).
        return family_refusal(words, host, scope)
    why = grammar_refusal(doc, words, host, scope, pipe=pipe)
    if why and not family_refusal(words, host, scope):
        return ""
    return why


def _family_refusal(words: list, host: str, scope: dict, families) -> str:
    best = ""
    for family, tails in sorted(families, key=lambda f: -len(f[0].split())):
        fixed = family.split()
        if len(words) < len(fixed) or not all(_word_is(t, w) for t, w in zip(words, fixed)):
            continue
        rest = words[len(fixed):]
        shapes = []
        for tail in tails:
            matched, why = _tail_refusal(tail, rest, host, scope)
            if matched and not why:
                return ""
            if matched:
                # A comparison with what Mercury holds says more than a shape that did not fit
                # (a shape's refusal names the token quoted first): it is the one said.
                if why.startswith("'"):
                    shapes.append(why)
                elif not best:
                    best = why
        best = best or (shapes[0] if shapes else "")
        if best:
            return best
        shown = "; ".join(f"`show {family}{' ' + t if t else ''}`" for t in tails)
        return (f"`show {' '.join(words)}` is not one of the AI's read families' forms (show "
                f"{family} takes: {shown})")
    return (f"`show {' '.join(words)}` is not one of the AI's read families: "
            + ", ".join(f for f, _t in families))


def _target_refusal(verb: str, rest: list, command: str, host: str, scope: dict) -> str:
    """A ping's or traceroute's own checks: its target and source, its bounds, the choice."""
    from modules import readonly_commands

    args = list(rest)
    if args and args[0].lower() == "vrf":
        args = args[2:]
    if args and args[0].lower() in ("ip", "ipv6"):
        args = args[1:]
    kind, value = _address_token(args[0]) if args else (None, None)
    if kind != "address":
        return (f"a {verb}'s target is one address of the network, and "
                f"{(args or ['nothing'])[0]!r} is not an address")
    why = _looked_up(str(value), scope)
    if why:
        return why
    lowered = [a.lower() for a in args]
    if "source" in lowered:
        i = lowered.index("source")
        source = args[i + 1] if i + 1 < len(args) else ""
        skind, sval = _address_token(source)
        why = (_of_network(str(sval), scope) if skind == "address"
               else resolve_interface(source, host, scope)[1])
        if why:
            return f"its source: {why}"
    worst = readonly_commands.bound_seconds(command) - readonly_commands.SLACK_SECONDS
    bound = target_bound(scope)
    if worst > bound:
        return (f"its worst case is {worst} s, over the {bound} s an AI {verb} "
                "may hold the device (19.5's bounds: give repeat, timeout, probe and ttl, "
                f"for example `{verb} <address> "
                + ("repeat 5 timeout 2" if verb == "ping"
                   else "numeric timeout 2 probe 1 ttl 1 16") + "`)")
    if (len(args) > 1 and reads_as_of(scope) == "read_only"
            and (scope or {}).get("ping_traceroute") is not True):
        return (f"its options need the installation choice \"{PING_CHOICE}\" "
                f"({PING_CHOICE_KEY} is off): under the read-only account they are above "
                "its level without it")
    return ""


def reads_as_of(scope: dict) -> str:
    """Whom a scope's reads sign in as: its ``reads_as`` (`scope_for` reads the setting), and a
    scope that names none is the read-only account's, the closed side."""
    return "mercury" if (scope or {}).get("reads_as") == "mercury" else "read_only"


def command_refusal(command: str, host: str, scope: dict, *, config: bool = False) -> str:
    """``""`` when *command* may be read on *host* as the model asked it, else why, naming the
    word or argument and what it was compared with (the block's comment above, in its order).
    *config*: the `show_config` operation's, which takes only a configuration form. The device
    itself (in scope, its account) is the device argument's check (`_device_named`)."""
    from modules import readonly_commands

    why = readonly_commands.refusal(command)
    if why:
        return f"Mercury's read-only allowlist refuses `{command}`: {why}"
    if ";" in command:
        # IOS reads it as a word, not a separator; another platform's shell may not, and no read
        # needs one (19.5's planted `; reload`). Refused by resemblance, which is safe.
        return f"a ';' is never part of a read, and `{command}` holds one"
    head = command.split("|", 1)[0]
    words = head.split()
    verb = words[0].lower() if words else ""
    for full, reason in COMMAND_LEFT_OUT + HEAVY:
        if _abbreviates(words, full):
            return f"`{' '.join(full)}` is left out of the AI's reads on purpose: {reason}"
    for full, reason in HEAVY_WHOLE:
        # The toolbar assistant reads a whole table (C4440, the operator's "Don't limit number
        # of reads, tokens"): the reads engine bounds its time, and the read loop cuts an
        # answer to the model's room (`read_loop._within_room`), saying so.
        if len(words) == len(full) and _abbreviates(words, full):
            # Only its whole words, never an abbreviation (allowing by resemblance is not
            # safe), and never as a configuration form (show_config's class is not this
            # table's): the independent review of 2026-12-02.
            if ((scope or {}).get("engine_bounds") is True and not config
                    and [w.lower() for w in words] == list(full)):
                return ""
            return f"`{' '.join(full)}` is left out of the AI's reads on purpose: {reason}"
    rest = words[1:]
    if verb in ("ping", "traceroute"):
        return _target_refusal(verb, rest, command, host, scope)
    is_config = any(_abbreviates(words, full) for full in CONFIG_FORMS)
    if config and not is_config:
        return (f"`{head.strip()}` is not a configuration form: show_config reads only "
                + ", ".join(f"`show {f}`" for f, _t in CONFIG_FAMILIES) + "; ask show for it")
    if is_config and not config:
        return (f"`{head.strip()}` prints the device's configuration: it is show_config's, "
                "under the configuration class")
    why = (family_refusal(rest, host, scope, CONFIG_FAMILIES) if config
           else show_refusal(rest, host, scope, pipe="|" in command))
    if why:
        return why
    if _abbreviates(rest, ("telemetry", "internal", "connection")):
        # IOS-XE 17's form (C3640's `telemetry_connection` shape, the operator's of 2026-11-14):
        # on IOS, or a device whose platform is not known, another platform's form, never asked.
        why = _dialect("cisco_iosxe")({"device": host}, scope)
        if why:
            return why
    if rest and len(rest[0]) >= 2 and "spanning-tree".startswith(rest[0].lower()):
        why = _switch_form({"device": host}, scope)
        if why:
            return why
    return ""


def _command_check(verb: str, config: bool = False):
    def check(args, scope) -> str:
        return command_refusal(f"{verb} {args['words']}", args["device"], scope, config=config)
    return check


def _command_op(name: str, verb: str, words: str, cls=None, config: bool = False):
    spec = {"device": RL.Arg(RL.Text(DEVICE, "a device name"), against=_device_named),
            "words": RL.Arg(COMMAND_WORDS)}
    return RL.Operation(name, args=spec, sends=(verb + " {words}",), egress_class=cls,
                        against=_command_check(verb, config), words=words)


#: The device's reads by Mercury's allowlist (C3661): each names its verb, and the model gives
#: the words after it.
COMMAND_OPS = (
    _command_op("show", "show", "a show the device's own CLI offers, each word checked against "
                "its command grammar where Mercury holds one, or one of the AI's command "
                "families in one of its forms (listed below; its output filtered only by "
                "include, exclude, begin, section or count); a configuration form is "
                "show_config's"),
    _command_op("show_config", "show", "a configuration form (running-config, startup-config, "
                "derived-config, archive, access lists with their match counts, route-map "
                "[<name>] with its policy-routing matches, ip policy, ipv6 policy, policy-map "
                "[<name> | interface [<if>]] with its per-class counters, class-map [<name>]), "
                "under the configuration class", cls="configuration", config=True),
    _command_op("ping", "ping", "a bounded ping of an address (ip or ipv6, and "
                "repeat, size, timeout, source, df-bit; its worst case at most 40 s)"),
    _command_op("traceroute", "traceroute", "a bounded traceroute toward an address (numeric, "
                "timeout, probe, ttl, source; its worst case at most 40 s, so give them: "
                "numeric timeout 2 probe 1 ttl 1 16). Always give the options, even to a "
                "device that refused them before: one whose traceroute takes none (IOS switch "
                "images answer `% Invalid input` at the first option) is asked the plain form "
                "by Mercury at once, its defaults: 3 probes of 3 s, ttl 1 to 30, no source, so "
                "the trace starts from the device itself"),
)


# ── The scope: what the comparisons read ──────────────────────────────────────────────────────

_IFACE_LINE = re.compile(r"^interface (\S+)\s*$", re.M)


def golden_interfaces(text: str) -> list:
    """The interfaces a golden holds: each ``interface <name>`` line, as written."""
    return list(dict.fromkeys(_IFACE_LINE.findall(text or "")))


def vlan_databases(network: str, hosts) -> dict:
    """``{host: (has, words)}``: whether each of *hosts* has a VLAN database, as Mercury's
    platform table declares it or the device's own recorded answer measured it
    (`vlan_capability.of`: stored data only, never a device read); ``(None, why)`` when neither
    says, or it could not be read. A network with no data folder has recorded no answer, and
    is asked its declaration alone: a read makes no folder."""
    import os

    from modules import config
    from modules.nsot import vlan_capability

    out = {}
    recorded = os.path.isdir(config.list_data_path(network))
    for host in hosts or ():
        try:
            got = vlan_capability.of(network, host, measure=recorded)
        except Exception as exc:                        # noqa: BLE001 (unknown, and said)
            log.warning("router reads: %s's VLAN database could not be read: %s", host, exc)
            got = {"has": None, "words": f"it could not be read ({type(exc).__name__})"}
        out[host] = (got.get("has"), got.get("words") or "")
    return out


def scope_for(network: str, hosts, *, incident: str = "", turned_on_by: str = "",
              intents: dict = None, goldens: dict = None, dialects: dict = None,
              capabilities: dict = None, ping_traceroute: bool = None,
              reads_as: str = None) -> dict:
    """What `AI_READS`' comparisons read for an incident's *hosts* in *network*: each device's
    golden interfaces, intent's BGP peers, its dialect, whether it has a VLAN database (a
    switch's reads) and whether it has a read-only account (`read_accounts`, the reads engine's
    resolver, always: never given); the network's addresses and subnets from committed intent,
    the hosts its devices send to among them (`sent_to`).
    *intents* (``{host: host vars}``), *goldens* (``{host: text}``), *dialects* and
    *capabilities* (`vlan_databases`' shape) are read from the committed stores when not given,
    and *ping_traceroute* (the installation choice, `ping_traceroute_on`) from its setting.
    The reads are recorded as "the AI analysis of incident <id>, turned on by <admin>"."""
    from modules import fanout
    from modules.neighbours import _v4, addresses, bgp_peers
    from modules.nsot import reads

    hosts = [h for h in dict.fromkeys(hosts or ()) if h]
    # Its sources read AT ONCE (the operator, 2026-11-16: the scope took 12.8 s, serial, before
    # anything else): the committed stores, the read-only accounts, the VLAN databases and the
    # two settings, none of which waits on another; each bounded by its own reader as before.
    todo = {"accounts": lambda: read_accounts(network, hosts)}
    if intents is None or goldens is None:
        todo["committed"] = lambda: _committed(network, hosts)
    if capabilities is None:
        todo["capabilities"] = lambda: vlan_databases(network, hosts)
    if reads_as is None:
        todo["reads_as"] = reads.ai_reads_as
    if ping_traceroute is None:
        todo["ping_traceroute"] = ping_traceroute_on
    names = list(todo)
    got = dict(zip(names, fanout.read_each(lambda n: todo[n](), names,
                                           name="router_reads.scope_for",
                                           max_workers=len(names))))
    for name, value in got.items():
        if isinstance(value, fanout.Failed) and name in ("committed", "capabilities"):
            raise value.error                         # as when they were read one by one
    if "committed" in got:
        got_i, got_g = got["committed"]
        intents = got_i if intents is None else intents
        goldens = got_g if goldens is None else goldens
    if dialects is None:
        dialects = {h: _dialect_of((intents.get(h) or {}).get("platform"), h) for h in hosts}
    accounts = got["accounts"]
    if isinstance(accounts, fanout.Failed):
        accounts = {h: (False, f"it could not be resolved ({accounts})") for h in hosts}
    if capabilities is None:
        capabilities = got["capabilities"]
    prefixes = set()
    for hv in intents.values():
        for iface in (hv or {}).get("interfaces") or []:
            v4 = _v4(iface.get("ipv4") or "")
            if v4 is not None:
                prefixes.add(str(v4.network))
            for text in iface.get("ipv6") or []:
                try:
                    prefixes.add(str(ipaddress.ip_interface(text).network))
                except ValueError:
                    continue
    devices = {}
    for host in hosts:
        devices[host] = {
            "interfaces": golden_interfaces((goldens or {}).get(host) or ""),
            "peers": [str(a) for a, _ in bgp_peers((intents or {}).get(host) or {})],
            "dialect": (dialects or {}).get(host) or "",
            # The image train its golden's `version` line names: with the dialect, which
            # committed grammar its `show` is judged by (`grammar_of`, C4382).
            "image": _golden_train((goldens or {}).get(host) or ""),
            "subscriptions": _declared_subscriptions((intents or {}).get(host) or {}),
            "ospfv3": _runs_ospfv3((intents or {}).get(host) or {},
                                   (goldens or {}).get(host) or ""),
            "vlan_database": (capabilities.get(host) or (None, ""))[0],
            "vlan_database_words": (capabilities.get(host) or (None, ""))[1],
            "read_account": accounts[host][0], "read_account_why": accounts[host][1]}
    actor = (f"the AI analysis of incident {incident}, turned on by "
             f"{turned_on_by or 'nobody named'}") if incident else "the AI analysis"
    if reads_as is None:
        # Read with the rest (`got`); one that raised is the closed side, as the engine's is.
        reads_as = got["reads_as"] if not isinstance(got["reads_as"], fanout.Failed) \
            else "read_only"
    if ping_traceroute is None:
        ping_traceroute = got["ping_traceroute"] is True

    return {"network": network, "devices": devices,
            # Whom the reads sign in as (C3661), as the setting stands now; the reads engine reads
            # the setting again at the read, by the same function, and either fails closed.
            "reads_as": "mercury" if reads_as == "mercury" else "read_only",
            "ping_traceroute": ping_traceroute is True,
            "addresses": sorted({str(a) for a in addresses(intents or {})}
                                | sent_to(intents)),
            "prefixes": sorted(prefixes), "actor": actor}


def sent_to(intents: dict) -> set:
    """The addresses committed intent has the devices send to: the log and trap hosts, the
    telemetry receivers and the time servers, IPv4 and IPv6, as `str(ip_address)` (C3900: the
    AI, asked why a router's telemetry stopped, asked to ping the collector that router's intent
    names, and was refused it as no address of the network)."""
    from modules.heal.diagnose_stream import RECEIVER

    said = []
    for hv in (intents or {}).values():
        hv = hv or {}
        logging_ = hv.get("logging") or {}
        said += list(logging_.get("hosts") or []) + list(hv.get("ntp_servers") or [])
        said += list((logging_.get("syslog") or {}).get("hosts") or [])
        said += [h.get("address") for h in (hv.get("snmp") or {}).get("hosts") or []]
        for sub in hv.get("telemetry") or []:
            said += [m["address"] for m in map(RECEIVER.match, sub.get("settings") or []) if m]
    out = set()
    for text in said:
        for word in str(text or "").split():      # "192.0.2.10 prefer", "vrf mgmt 192.0.2.10"
            try:
                out.add(str(ipaddress.ip_address(word)))
            except ValueError:
                continue
    return out


def _golden_train(text: str) -> str:
    from modules.ai.cli_grammar import golden_train

    return golden_train(text)


def _declared_subscriptions(hv: dict) -> list:
    """The telemetry subscription ids the device's committed intent declares, as text."""
    out = []
    for s in (hv or {}).get("telemetry") or []:
        sub = str((s or {}).get("subscription") or "") if isinstance(s, dict) else ""
        if sub and sub not in out:
            out.append(sub)
    return out


#: OSPFv3 configured in a saved configuration: its process (IOS's `ipv6 router ospf`, IOS-XE's
#: `router ospfv3`) or an interface in it (`ipv6 ospf <process> area`, `ospfv3 <process> ...
#: area`), each at its own column.
_OSPFV3_RUNNING = re.compile(r"^(?:ipv6 router ospf|router ospfv3)\s|"
                             r"^ (?:ipv6 ospf \d+ area|ospfv3 \d+ (?:ipv[46] )?area)\s", re.M)


def _runs_ospfv3(hv: dict, golden: str) -> bool:
    """Whether the device runs OSPFv3 by its committed intent (an OSPFv3 process, or an
    interface in one) or its saved configuration (`_OSPFV3_RUNNING`): the saved one counts
    too, so a device configured past its intent is still read (C4523)."""
    hv = hv or {}
    if ((hv.get("routing") or {}).get("ospfv3")
            or any(i.get("ospfv3") or i.get("ospfv3_interface")
                   for i in hv.get("interfaces") or [] if isinstance(i, dict))):
        return True
    return bool(_OSPFV3_RUNNING.search(golden or ""))


def _dialect_of(platform, host: str) -> str:
    """The device's dialect from intent's platform (`diagnose.dialect_of`), "" when unknown:
    a dialect-specific shape is then refused, naming "not known", never read as IOS (C452)."""
    from modules.heal.diagnose import Refused, dialect_of

    try:
        return dialect_of(platform, host)
    except Refused:
        return ""


#: The committed stores `_committed` read, per repository: ``{repo: {"head", "intents",
#: "goldens": {host: text}}}``, the newest commit's only (the operator, 2026-11-16: "read it
#: once, from held values where they exist": an investigation's scope read every device's intent
#: twice, and its own intent and golden reads read them again). Keyed by the commit, so a commit
#: (a capture, an intent change, a deploy's record) is a new read; a copy is returned each time.
_COMMITTED = {}
_COMMITTED_LOCK = threading.Lock()


def _head(repo: str) -> str:
    """The repository's HEAD commit, or ``""`` (none yet, or git could not say: then nothing is
    held and every read is a read)."""
    from modules.nsot.repo import git

    try:
        rc, out, _err = git(repo, "rev-parse", "--verify", "HEAD")
    except Exception:                                   # noqa: BLE001 (read, never held)
        return ""
    return out.strip() if rc == 0 else ""


def _committed(network: str, hosts: list) -> tuple:
    """``(intents, goldens)`` for *hosts*, from the network's committed stores (C104), read once
    per commit (`_COMMITTED`): a later call at the same HEAD is answered from what the first
    read, copied, and a golden not read yet is read then."""
    import copy

    from modules.neighbours import committed_intents
    from modules.nsot import listref, manifest
    from modules.nsot.repo import committed_golden_for

    repo = listref.resolve(network).repo_dir
    head = _head(repo)
    with _COMMITTED_LOCK:
        held = _COMMITTED.get(repo) if head else None
        if held is None or held["head"] != head:
            intents, why = committed_intents(repo)
            if why:
                log.warning("router reads: %s's committed intent: %s", network, why)
            held = {"head": head, "intents": intents or {}, "goldens": {}}
            # A partial read (a document that did not parse) is never held: read again next time.
            if head and not why:
                _COMMITTED[repo] = held
        for host in hosts:
            if host not in held["goldens"]:
                _ident, entry = manifest.find_by_name(repo, host)
                held["goldens"][host] = ((committed_golden_for(repo, entry).get("text") or "")
                                         if entry else "")
        return (copy.deepcopy(held["intents"]),
                {h: held["goldens"][h] for h in hosts})


# ── The whole command, matched ────────────────────────────────────────────────────────────────

def _template_words(send: str) -> list:
    return send.split()


def _placeholder(word: str) -> str:
    return word[1:-1] if word.startswith("{") and word.endswith("}") else ""


def match(command: str, device: str, scope: dict, *, network: str = "") -> dict:
    """*command* for *device*, matched whole against `AI_READS`: ``{"verdict": "allowed" |
    "refused", "op", "args", "command", "reason"}``. ``command`` is what would be sent: the
    operation's rendered command, and its one output modifier when it carried one. The
    refusal names the word, the argument or the class it compared."""
    from modules import readonly_commands

    network = network or (scope or {}).get("network") or ""

    def refused(reason, op=""):
        return {"verdict": "refused", "op": op, "args": {}, "command": "", "reason": reason}

    if not isinstance(command, str):
        return refused("a command is text")
    why = readonly_commands.refusal(command)
    if why:
        return refused(why)
    head, bar, tail = command.strip().partition("|")
    modifier = ""
    if bar:
        parts = tail.split()
        if not parts or parts[0] not in readonly_commands.SAFE_MODIFIERS:
            return refused(f"{(parts or [''])[0]!r} is not one of the output modifiers, in "
                           f"full: {', '.join(readonly_commands.SAFE_MODIFIERS)}")
        if len(parts) < 2:
            return refused(f"| {parts[0]} needs what it filters by")
        modifier = " ".join(parts)
    words = head.split()
    for left, reason in LEFT_OUT:
        if [w.lower() for w in words[:len(left)]] == list(left):
            return refused(f"`{' '.join(left)}` is left out of the AI read set on purpose: "
                           f"{reason}")
    best = (-1, f"`{head.strip()}` is not one of the AI read set's commands")
    for op in AI_READS.operations:
        template = _template_words(op.sends[0])
        # A shape is recognised by its words up to its first argument; past that, a word out
        # of place or a command cut short is that shape's refusal, said.
        args, n, why, named = {"device": device}, 0, "", False
        for i, want in enumerate(template):
            name = _placeholder(want)
            if i >= len(words):
                if name or named:
                    why = (f"`{' '.join(words)}` stops before `{' '.join(template[i:])}`, "
                           f"the rest of the shape `{op.sends[0]}`")
                break
            if name:
                named = True
                try:
                    args[name] = op.args[name].shape.parse(words[i])
                except RL.ShapeError as exc:
                    why = f"{op.name}'s argument {name}: {exc}"
                    break
            elif words[i] != want:
                if named:
                    why = (f"{words[i]!r} is a word the shape `{op.sends[0]}` does not name "
                           f"there (it names {want!r})")
                break
            n = i + 1
        else:
            if len(words) > len(template):
                why = (f"{words[len(template)]!r} is a word the shape `{op.sends[0]}` does not "
                       "name")
            else:
                verdict = RL.check(AI_READS, [{"op": op.name, "args": args, "why": "matched",
                                               "hypothesis": "matched"}],
                                   network=network, scope=scope)[0]
                if verdict["verdict"] != "allowed":
                    return refused(verdict["reason"], op.name)
                sent = verdict["requests"][0] + (f" | {modifier}" if modifier else "")
                return {"verdict": "allowed", "op": op.name, "args": verdict["args"],
                        "command": sent, "reason": ""}
        if why and n > best[0]:
            best = (n, why)
    return refused(best[1])
