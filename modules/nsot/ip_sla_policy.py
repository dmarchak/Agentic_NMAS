"""P.9 (d4), the ADD path: IP SLA probes SUGGESTED from the profile's policy
for devices that have none, reviewed, committed into the devices' own intent,
then sent by a deploy scoped to IP SLA lines (`SCOPE`).

The FREQUENCY path (C1491, the operator, 2026-10-21): an operation intent
already holds at another frequency than its device's resolved one (the
platform's, else the network's) is proposed back to it (:func:`retunes`),
committed the same way, and sent by the same scoped deploy. A running
operation cannot be edited in place, so the deploy's program deletes and
re-creates it (`recreate.py`, C290), refused until the removal shape
``global.ip-sla-operation`` is measured on the device's platform.

The profile holds the POLICY, never addresses (MONITORING_PROFILE.md section
6: a probe targets another device's address, so addresses are the device's
own data):
- `peers`: probe the device's routing peers (the adjacencies its committed
  intent implies, `modules.neighbours`; a BGP peer outside management by its
  address);
- `gateway`: probe its static default route's next hop in the global table
  (a VRF's default, such as an emulator's management VRF, is never a gateway);
- `upstream` (C711): what each device depends on, so every device with a way
  out in its intent has an answer: its static default gateway, else its routing
  peers (OSPF, BGP and RIP), else the next hop of its widest static route in the
  global table (a device with no routing protocol and no default, reached by a
  static route to the management network). One policy per network could not
  fit a network whose devices differ: `gateway` named nothing for a device whose
  default is learned, `peers` nothing for one that runs no protocol;
- `none`.
With `frequency` (seconds; 60 by default, the operator, 2026-10-01: one
probe every 10 s cost s3 about 12% of its CPU) and `frequency_by_platform`.

**Prefer probing from the routers where the measured path is the same** (the
operator, 2026-10-01). A probe between two devices measures the path between
them from either end. So a switch's path to a managed router is placed ON THE
ROUTER (the router probes the switch's loopback), and a path already measured
by an existing probe, in either direction, is not added again: s3's probe to
r1 and r1's probe to s3 measure the same path.

Every suggestion states where it lives, what path it measures, why it was
placed there, and its expected CPU cost: MEASURED on vIOS only (s3: about 12%
for one probe every 10 s, C93), so a cost on IOS-XE says it is not measured.
"""

from modules.nsot.platform import platform_words
from modules import words as W
import ipaddress
import re

#: The deploy scope that sends only IP SLA lines (`ip sla N` and its body,
#: `ip sla schedule N ...`), the device's own intent held back otherwise.
SCOPE = "ip_sla"
DEFAULT_FREQUENCY = 60
#: The one measurement (C93, the operator's `show processes cpu` on s3,
#: 2026-10-01): one icmp-echo probe every 10 s cost about 12% of a vIOS
#: switch's CPU. Scaled by frequency, a cost per probe is 12 * 10 / f percent.
MEASURED = {"cisco_ios": (12.0, 10)}
SCHEDULE = "life forever start-time now"
_ECHO = re.compile(r"^\s*icmp-echo\s+(\S+)")


def is_ip_sla_line(chain, line: str) -> bool:
    """Is a keyed config line part of an IP SLA operation or its schedule?"""
    head = (list(chain) or [line])[0].strip()
    return bool(re.match(r"^ip sla \d+$", head) or re.match(r"^ip sla schedule \d+ ", head)
                or (not chain and re.match(r"^ip sla (\d+|schedule \d+ )", line.strip())))


def is_switch(dev: dict) -> tuple:
    """``(bool, basis)``: the inventory's role decides; with none, the
    platform (vIOS-L2 is this fleet's switch platform), said as such."""
    role = (dev.get("role") or "").strip().lower()
    if role:
        return role == "switch", f"its role, {role}"
    plat = (dev.get("platform") or "").strip()
    return plat == "cisco_ios", f"no role recorded; its platform, {plat or 'unknown'}"


def router_address(hv: dict) -> str:
    """The device's identity address, what the fleet's probes target: its
    Loopback0's IPv4 address, else its OSPF router-id."""
    for iface in (hv or {}).get("interfaces") or []:
        if iface.get("name") == "Loopback0":
            parts = (iface.get("ipv4") or "").split()
            if parts and parts[0] != "dhcp":
                return parts[0]
    from modules.neighbours import router_id
    return router_id(hv or {})


def existing_probes(intents: dict) -> list:
    """``[(prober, id, target address)]`` for every icmp-echo operation in
    the fleet's committed intent."""
    out = []
    for host, hv in intents.items():
        for op in (hv or {}).get("ip_sla") or []:
            for line in op.get("settings") or []:
                m = _ECHO.match(line)
                if m:
                    out.append((host, str(op.get("id")), m.group(1)))
    return out


_SLA_OP = re.compile(r"^ip sla (\d+)\s*$")


def running_probes(texts: dict) -> list:
    """``[(prober, id, target address)]`` for every icmp-echo operation in each device's
    configuration *texts* (``{host: text}``, the goldens): the probes that run, where
    `existing_probes` reads the ones intent commits."""
    out = []
    for host, text in sorted((texts or {}).items()):
        op = None
        for line in (text or "").splitlines():
            m = _SLA_OP.match(line)
            if m:
                op = m.group(1)
                continue
            if op and line.startswith(" "):
                e = _ECHO.match(line)
                if e:
                    out.append((host, op, e.group(1)))
                continue
            op = None
    return out


def running_operations(text: str) -> dict:
    """``{id: {"target", "frequency"}}`` for every icmp-echo operation in one device's
    configuration *text* (its golden): what runs, its frequency the printed line, else the
    device's own default, which a device does not print (C713). Read as `running_probes` reads
    the block: `ip sla <id>`, then its indented lines."""
    out, op = {}, None
    for line in (text or "").splitlines():
        m = _SLA_OP.match(line)
        if m:
            op = m.group(1)
            out[op] = {"target": "", "frequency": DEVICE_DEFAULT_FREQUENCY}
            continue
        if op and line.startswith(" "):
            e, f = _ECHO.match(line), _FREQ.match(line)
            if e:
                out[op]["target"] = e.group(1)
            if f:
                out[op]["frequency"] = int(f.group(2))
            continue
        op = None
    return {k: v for k, v in out.items() if v["target"]}


def _same_address(a: str, b: str) -> bool:
    """Two targets as addresses (an IPv6 one printed upper case by the device and typed lower
    case in intent is one address); text that is not an address compares as text."""
    try:
        return ipaddress.ip_address(a) == ipaddress.ip_address(b)
    except ValueError:
        return a == b


def unsent(intents: dict, goldens: dict) -> list:
    """C1499: every icmp-echo operation committed in a device's intent that its golden does not
    run as committed: absent there, toward another target, or at another frequency. A batch that
    commits intent before it sends (this page's) leaves exactly this behind on a device it
    failed to reach. ``[{on, id, target, want, has, elsewhere}]``, ``has`` the running
    operation (``{target, frequency}``) or None, ``elsewhere`` whether it probes another
    address. A device with no golden is not judged: nothing says what it runs."""
    out = []
    for host in sorted(intents):
        if host not in goldens:
            continue
        running = running_operations(goldens[host])
        for op in (intents[host] or {}).get("ip_sla") or []:
            echo = next((_ECHO.match(l) for l in op.get("settings") or [] if _ECHO.match(l)), None)
            if not echo:
                continue
            oid, want = str(op.get("id")), probe_frequency(op)
            has = running.get(oid)
            elsewhere = bool(has) and not _same_address(has["target"], echo.group(1))
            if has and not elsewhere and has["frequency"] == want:
                continue
            out.append({"on": host, "id": oid, "target": echo.group(1), "want": want, "has": has,
                        "elsewhere": elsewhere})
    return out


def measured_paths(probes: list, intents: dict) -> dict:
    """``{frozenset((prober, other)): {"prober", "id", "with"}}``: the path each probe
    measures, keyed by its two ends (the target's owner by committed intent, else its
    address). A probe between two devices measures their path from either end, so a switch
    whose router probes it is measured (the operator, 2026-10-01). The ONE rule the IP SLA
    page (which paths not to add again) and Coverage (which device is measured, C717) share."""
    out = {}
    for prober, op_id, addr in probes:
        other = _owner(addr, intents) or addr
        out.setdefault(frozenset((prober, other)), {"prober": prober, "id": str(op_id),
                                                    "with": other})
    return out


def probe_words(p: dict) -> str:
    return f"{p['prober']}'s ip sla {p['id']}"


def measured_from(host: str, paths: dict):
    """The probe on ANOTHER device that measures *host*'s path (``{"prober", "id", "with"}``),
    or None: what Coverage credits a device with when its own config runs no probe."""
    found = [v for k, v in paths.items() if host in k and v["prober"] != host]
    return sorted(found, key=lambda v: (v["prober"], v["id"]))[0] if found else None


def gateway(hv: dict) -> str:
    """The global table's static default route's next hop, or ""."""
    for r in (hv or {}).get("static_routes") or []:
        spec = (r.get("spec") or "").split()
        if r.get("family") == "ipv4" and spec[:2] == ["0.0.0.0", "0.0.0.0"] and len(spec) >= 3:
            try:
                ipaddress.ip_address(spec[2])
                return spec[2]
            except ValueError:
                continue
    return ""


def static_hop(hv: dict) -> tuple:
    """``(next hop, the route's words)`` of the widest IPv4 static route in the global table
    (a VRF's route is never one), or ``("", "")``. Widest: the route most destinations take."""
    best = None
    for r in (hv or {}).get("static_routes") or []:
        spec = (r.get("spec") or "").split()
        if r.get("family", "ipv4") != "ipv4" or len(spec) < 3 or spec[0] == "vrf":
            continue
        try:
            net = ipaddress.ip_network(f"{spec[0]}/{spec[1]}", strict=False)
            hop = ipaddress.ip_address(spec[2])
        except ValueError:
            continue
        if best is None or net.prefixlen < best[0].prefixlen:
            best = (net, str(hop))
    return (best[1], f"its static route to {best[0]}") if best else ("", "")


def rip_peers(intents: dict, host: str) -> list:
    """``[{proto, peer, address, network}]``: the devices whose committed intent runs RIP on
    an interface sharing an IPv4 subnet with one *host* runs RIP on (`readers.rip
    .rip_interfaces`: inside a `network` statement, not passive). RIP keeps no neighbour
    table, so intent is what implies its peers here, as it does for OSPF."""
    from modules.readers.rip import rip_interfaces

    def nets(hv):
        on = set(rip_interfaces(hv))
        out = []
        for i in (hv or {}).get("interfaces") or []:
            v4 = (i.get("ipv4") or "").split()
            if i.get("name") in on and len(v4) == 2:
                try:
                    out.append(ipaddress.ip_interface(f"{v4[0]}/{v4[1]}"))
                except ValueError:
                    continue
        return out

    mine = nets(intents.get(host))
    out = []
    for other, hv in sorted(intents.items()):
        if other == host:
            continue
        for theirs in nets(hv):
            for m in mine:
                if theirs.network == m.network and theirs.network.prefixlen < 32:
                    out.append({"proto": "rip", "peer": other, "address": str(theirs.ip),
                                "network": str(m.network)})
    return out


def probe_target(intents: dict, prober: str, op_id) -> str:
    """The device *prober*'s committed icmp-echo operation *op_id* probes: its target address's
    owner by committed intent (`_owner`, the rule `measured_paths` names), or "" when intent
    commits no such operation or no other device holds its target. C2816: an IP SLA alert names
    its operation by id, and a change on the device it probes explains it."""
    want = str(op_id or "").strip()
    for _host, oid, addr in existing_probes({prober: (intents or {}).get(prober) or {}}):
        if want and oid == want:
            owner = _owner(addr, intents or {})
            return owner if owner != prober else ""
    return ""


def _owner(addr: str, intents: dict) -> str:
    from modules.neighbours import addresses
    try:
        return addresses(intents).get(ipaddress.ip_address(addr), "")
    except ValueError:
        return ""


def targets(intents: dict, host: str, policy: str) -> tuple:
    """``([(target device or "", address, network)], why)`` the policy names
    for *host*. With `peers`, ONE per network the device shares with a peer:
    on a shared segment every peer measures the same path, so one probe
    covers it (the operator's load rule, 2026-10-01)."""
    hv = intents.get(host) or {}
    if policy == "upstream":
        for step in ("gateway", "peers"):
            found, _why = targets(intents, host, step)
            if found:
                return found, ""
        hop, _words = static_hop(hv)
        if hop:
            # The hop's OWN address (C719, the operator's word 2026-10-13): a device whose only
            # path is a static route depends on that next hop, and probing its owner's loopback
            # measured the hop plus the owner's routing, one hop wider than the dependency. The
            # owner is still named, for the link. (`gateway` keeps the owner's identity
            # address: a default gateway may be a VRRP address or a router with other paths.)
            return [(_owner(hop, intents), hop, "static")], ""
        return [], ("its committed intent names nothing it depends on: no static default route, "
                    "no routing peer and no static route in the global table")
    if policy == "gateway":
        gw = gateway(hv)
        if not gw:
            return [], ("no static default route in its committed intent's global table (its default "
                        "is learned, or it has none), so the gateway policy names no target")
        owner = _owner(gw, intents)
        return [(owner, router_address(intents[owner]) if owner else gw, "gateway")], ""
    if policy == "peers":
        from modules.neighbours import expected
        by_net = {}
        for e in expected(intents, host) + rip_peers(intents, host):
            if e.get("proto") == "ospfv3":
                continue                      # the same peers as OSPF, over IPv6
            net = e.get("network") or e.get("address") or ""
            by_net.setdefault(net, []).append(e)
        out = []
        for net, rows in sorted(by_net.items()):
            managed = [r for r in rows if r.get("peer")]
            if managed:
                out.append(("@choose", [r["peer"] for r in managed], net))
            else:
                out.append(("", rows[0].get("address", ""), net))
        if out:
            return out, ""
        return [], "its committed intent implies no routing peer"
    return [], "the profile's IP SLA policy is to probe nothing"


def frequency_for(section: dict, platform: str) -> int:
    by = (section or {}).get("frequency_by_platform") or {}
    f = by.get(platform, (section or {}).get("frequency", DEFAULT_FREQUENCY))
    return int(f)


_FREQ = re.compile(r"^(\s*)frequency\s+(\d+)\s*$")


def probe_frequency(op: dict) -> int:
    """The frequency an operation in intent runs at: its `frequency` line, else the device's own
    default, which a device does not print (C713)."""
    for line in (op or {}).get("settings") or []:
        m = _FREQ.match(line)
        if m:
            return int(m.group(2))
    return DEVICE_DEFAULT_FREQUENCY


def with_frequency(op: dict, platform: str, frequency: int) -> dict:
    """*op* with its frequency set to *frequency*, every other line kept as it stands: the line
    is dropped at the device's own default, which the device does not print (C713), and written
    where the platform prints it (IOS-XE under `icmp-echo`, vIOS beside it), keeping an
    existing line's own indentation."""
    lines = list((op or {}).get("settings") or [])
    old = next((_FREQ.match(l) for l in lines if _FREQ.match(l)), None)
    rest = [l for l in lines if not _FREQ.match(l)]
    if int(frequency) != DEVICE_DEFAULT_FREQUENCY:
        indent = old.group(1) if old else ("  " if platform == "cisco_iosxe" else " ")
        at = next((i + 1 for i, l in enumerate(rest) if _ECHO.match(l)), len(rest))
        rest.insert(at, f"{indent}frequency {int(frequency)}")
    return dict(op, settings=rest)


def retunes(intents: dict, devices: dict, section: dict) -> list:
    """C1491: every operation in committed intent that runs at another frequency than its
    device's resolved one (the platform's, else the network's), as a change to propose:
    ``{key, on, id, platform, target, frm, to, op, cost_before, cost_after}``. The policy's
    frequency is the operator's decision (2026-10-01); a probe that predates it kept running at
    its own while the page said the policy's."""
    out = []
    for host in sorted(intents):
        platform = (devices.get(host) or {}).get("platform") or ""
        if host not in devices:
            continue
        want = frequency_for(section, platform)
        for op in (intents[host] or {}).get("ip_sla") or []:
            echo = next((_ECHO.match(l) for l in op.get("settings") or [] if _ECHO.match(l)), None)
            if not echo:
                continue
            frm = probe_frequency(op)
            if frm == want:
                continue
            # Slashes, never `<device>:<name>`: that shape is the template-secret key's alone.
            out.append({"key": "/".join(("retune", host, str(op.get("id")))), "on": host,
                        "id": str(op.get("id")),
                        "platform": platform, "target": echo.group(1), "frm": frm, "to": want,
                        "op": with_frequency(op, platform, want),
                        "cost_before": cost_words(platform, frm),
                        "cost_after": cost_words(platform, want)})
    return out


def cost_words(platform: str, frequency: int, probes: int = 1) -> str:
    m = MEASURED.get(platform)
    if not m:
        return (f"not measured on {platform_words(platform, 'this platform')}: the one measurement is a vIOS "
                "switch's (about 12% of its CPU for one probe every 10 s)")
    pct, at = m
    est = pct * at / frequency * probes
    return (f"about {est:.1f}% of its CPU for {W.counted(probes, 'probe')} every {frequency} s (measured on "
            f"s3: about {pct:g}% for one probe every {at} s, scaled by frequency)")


#: The device's own frequency for an operation that sets none, which it then does not print
#: (C713). Measured on vIOS: s2's `ip sla 1` was sent with ` frequency 60` and its running
#: config shows no frequency line. Owned by `platform_defaults` (C14), the one table every
#: comparison asks.
from modules.nsot.platform_defaults import DEVICE_DEFAULT_FREQUENCY  # noqa: E402


def operation(platform: str, op_id: int, target: str, source: str, frequency: int) -> dict:
    """One operation in the parsers' `ip_sla` shape, in the form the device prints it, so
    the committed intent, the program sent and the configuration captured afterwards are one
    text (C713): IOS-XE nests `frequency` under `icmp-echo` (r1's golden), vIOS does not
    (s3's), and a frequency at the device's own default is not written at all, as the device
    does not print it."""
    echo = f" icmp-echo {target}" + (f" source-interface {source}" if source else "")
    if int(frequency) == DEVICE_DEFAULT_FREQUENCY:
        return {"id": str(op_id), "settings": [echo]}
    freq = ("  " if platform == "cisco_iosxe" else " ") + f"frequency {frequency}"
    return {"id": str(op_id), "settings": [echo, freq]}


def compare(intended: str, running: str) -> dict:
    """``{"missing", "extra"}``: the IP SLA operations and schedules of the rendered intent
    *intended* against the device's *running* configuration, each a line shown with its
    section. ``missing`` is in intent and not on the device, ``extra`` on the device and not
    in intent. Both empty: the device IS its rendered intent here. What a scoped deploy that
    sends IP SLA lines verifies afterwards (C713), both ways, since a line the device prints
    differently fails as surely as one that never landed."""
    from modules.nsot import platform_defaults
    from modules.nsot.profile_apply import _keyed

    def leaves(text):
        # A default the device does not print is left out of both sides (C14).
        return {(tuple(" ".join(c.split()) for c in chain), " ".join(line.split()))
                for chain, line in _keyed(platform_defaults.strip(text))
                if is_ip_sla_line(chain, line)}

    def shown(k):
        return " > ".join(list(k[0]) + [k[1]])

    want, have = leaves(intended), leaves(running)
    return {"missing": sorted(shown(k) for k in want - have),
            "extra": sorted(shown(k) for k in have - want)}


def _has_loopback(hv: dict) -> bool:
    return any(i.get("name") == "Loopback0" for i in (hv or {}).get("interfaces") or [])


def suggest(intents: dict, devices: dict, section: dict, chosen: list) -> dict:
    """``{"suggestions": [...], "skipped": [{device, why}]}`` for the *chosen*
    devices. *devices* is ``{hostname: inventory row}``. Each suggestion:
    ``{on, platform, op, schedule, target, target_device, measures, why,
    cost}``. Deterministic, computed from committed intent only."""
    policy = (section or {}).get("policy") or "none"
    probes = existing_probes(intents)
    from modules.neighbours import expected
    measured = measured_paths(probes, intents)
    paths = {k: probe_words(v) for k, v in measured.items()}
    nets_of, load = {}, {}
    for prober, _op_id, _addr in probes:
        load[prober] = load.get(prober, 0) + 1
    for key, v in measured.items():
        # The network an existing probe measures: the one its two ends share
        # (so a probe already on a segment covers that segment).
        shared = [e.get("network") for e in expected(intents, v["prober"])
                  if e.get("peer") == v["with"] and e.get("proto") == "ospf"]
        if shared:
            nets_of[key] = shared[0]
    next_id = {}

    def take_id(host):
        if host not in next_id:
            ids = [int(o.get("id")) for o in (intents.get(host) or {}).get("ip_sla") or []
                   if str(o.get("id", "")).isdigit()]
            next_id[host] = (max(ids) + 1) if ids else 1
        n = next_id[host]
        next_id[host] += 1
        return n

    out, skipped = [], []
    for host in chosen:
        if host not in intents:
            skipped.append({"device": host, "why": f"{host} has no committed intent"})
            continue
        # C718: a person declined IP SLA on this device; nothing is suggested for it (and so
        # nothing can be committed: the apply recomputes these suggestions).
        from modules.nsot.decline import declines
        d = declines(intents.get(host) or {}).get("ip_sla")
        if d:
            skipped.append({"device": host, "declined": d, "why": (
                f"declined{' by ' + d['by'] if d['by'] else ''}"
                # C3290: the instant, drawn by IP SLA's page in the viewer's zone (`times`).
                f"{', ' + d['at'] if d['at'] else ''}: \"{d['reason']}\"")})
            continue
        found, why = targets(intents, host, policy)
        if not found:
            skipped.append({"device": host, "why": why})
            continue
        switch, basis = is_switch(devices.get(host) or {})
        for target_dev, addr, net in found:
            if target_dev == "@choose":
                # One probe for the shared network, from a router where one is
                # there (the same path, sparing the switch), the one with the
                # fewest probes, then by name.
                peers = sorted(addr, key=lambda p: (is_switch(devices.get(p) or {})[0],
                                                    load.get(p, 0), p))
                target_dev, addr = peers[0], router_address(intents.get(peers[0]) or {})
            key = frozenset((host, target_dev or addr))
            if key in paths:
                skipped.append({"device": host, "why": (
                    f"its path to {target_dev or addr} is already measured by {paths[key]}, "
                    "from one end or the other")})
                continue
            same_net = next((k for k in paths if host in k and nets_of.get(k) == net), None)
            if same_net:
                # Named from the end that probes it (C717: "measured from s4 by r2's ip sla 2"
                # read backwards).
                v = measured[same_net]
                skipped.append({"device": host, "why": (
                    f"{net} is already measured from {v['prober']} ({probe_words(v)}, to "
                    f"{v['with']}): on a shared segment one probe covers it")})
                continue
            target_switch = is_switch(devices.get(target_dev) or {})[0] if target_dev else True
            if switch and target_dev and not target_switch and target_dev in intents:
                on, aim = target_dev, router_address(intents[host])
                why_here = (f"{host} is a switch ({basis}) and {target_dev} a router: the same path is "
                            f"measured from {target_dev}, sparing the switch's CPU")
                measured_to = host
            else:
                on, aim, measured_to = host, addr, target_dev or addr
                why_here = f"{host} probes it itself ({basis})"
            if not aim:
                skipped.append({"device": host, "why": f"no address to probe for {target_dev}"})
                continue
            platform = (devices.get(on) or {}).get("platform") or ""
            f = frequency_for(section, platform)
            op = operation(platform, take_id(on), aim,
                           "Loopback0" if _has_loopback(intents.get(on)) else "", f)
            paths[key] = f"the suggested ip sla {op['id']} on {on}"
            nets_of[key] = net
            load[on] = load.get(on, 0) + 1
            out.append({"on": on, "platform": platform, "op": op,
                        "schedule": f"{op['id']} {SCHEDULE}", "target": aim,
                        "target_device": measured_to, "measures": f"{on} ↔ {measured_to}",
                        "why": why_here, "frequency": f, "cost": cost_words(platform, f)})
    per = {}
    for s in out:
        per.setdefault(s["on"], []).append(s)
    totals = {on: cost_words(rows[0]["platform"], rows[0]["frequency"], len(rows))
              for on, rows in per.items()}
    return {"policy": policy, "suggestions": out, "skipped": skipped, "cost_by_device": totals}


def scoped(intended: str, captured: str, policy_words: str = "") -> dict:
    """The deploy scoped to IP SLA (`SCOPE`): the intended config less every
    line the device lacks that is NOT an IP SLA operation or schedule, so the
    program sends only the probes intent adds (merge-only; a changed running
    operation is the re-create, C290). The groups in the profile scope's shape,
    for the same preview: ``by_section`` (`ip_sla`), ``to_send``, ``in_place``
    (IP SLA lines already on the device), ``held_back`` (everything else intent
    would add, NOT sent), ``sources``, ``superseded`` (none)."""
    from modules.nsot.profile_apply import _keyed

    eff = _keyed(intended)
    have = set(_keyed(captured))
    sla = [k for k in eff if is_ip_sla_line(*k)]
    held = [k for k in eff if k not in have and not is_ip_sla_line(*k)]
    held_keys = set(held)
    text = "\n".join(line for (chain, line) in eff if (chain, line) not in held_keys)

    def rows(keys):
        return [{"chain": list(c), "line": l} for c, l in keys]

    send = [k for k in sla if k not in have]
    return {"config": text + "\n", "to_send": rows(send), "in_place": rows(k for k in sla if k in have),
            "held_back": rows(held), "by_section": {"ip_sla": rows(send)},
            "sources": {"ip_sla": policy_words}, "superseded": []}


# ---------------------------------------------------------------------------
# The operations: set the policy, plan the probes, commit them into intent.
# ---------------------------------------------------------------------------

POLICY_WORDS = {"upstream": ("probe what each device depends on: its static default gateway, "
                             "else its routing peers, else its static routes' next hop"),
                "peers": "probe each device's routing peers, one probe per shared network",
                "gateway": "probe each device's static default gateway",
                "none": "probe nothing"}
#: The same, short, where a sentence goes on after it (Coverage's cell, the profile's page).
SHORT_WORDS = {"upstream": "probe what each device depends on",
               "gateway": "probe the default gateway",
               "peers": "probe the routing peers", "none": "probe nothing"}


class Refused(Exception):
    """Nothing written; the message names why."""


def _hash(obj) -> str:
    import hashlib
    import json
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def policy_view(ref) -> dict:
    """``{"committed", "section", "words", "hash", "error"}``: the profile's IP
    SLA section as committed (absent: no policy), and the hash of the whole
    profile a policy change is bound to."""
    from modules.nsot import profile as _p
    try:
        doc = _p.read_committed(ref.repo_dir)
    except Exception as exc:                         # noqa: BLE001
        return {"committed": False, "section": {}, "words": "", "hash": "",
                "error": f"the profile cannot be read ({exc})"}
    sec = ((doc or {}).get("sections") or {}).get("ip_sla") or {}
    words = ""
    if sec.get("policy"):
        words = (f"{POLICY_WORDS.get(sec['policy'], sec['policy'])}, every "
                 f"{frequency_for(sec, '')} s")
    return {"committed": bool(doc), "section": sec, "words": words, "hash": _hash(doc or {}),
            "error": ""}


def set_policy(ref, policy: str, frequency: int, actor: str, profile_hash: str) -> dict:
    """Commit the profile with its IP SLA section set to *policy* every
    *frequency* seconds (one commit, `Source: profile`). Refuses a profile
    that moved since it was read, and a network with no profile. Recompute to commit under
    the repository's lock (CONCURRENCY_AUDIT R15)."""
    from modules.nsot.repo import repo_lock
    with repo_lock(ref.repo_dir):
        return _set_policy_locked(ref, policy, frequency, actor, profile_hash)


def _set_policy_locked(ref, policy: str, frequency: int, actor: str, profile_hash: str) -> dict:
    from modules.nsot import profile as _p
    view = policy_view(ref)
    if view["error"]:
        raise Refused(view["error"])
    if not view["committed"]:
        raise Refused(f"{ref.name} has no monitoring profile yet: propose it first")
    if view["hash"] != profile_hash:
        raise Refused("the profile changed since it was shown: nothing was committed")
    if policy not in _p.IP_SLA_POLICIES:
        raise Refused(f"the policy is one of {', '.join(_p.IP_SLA_POLICIES)}")
    doc = _p.read_committed(ref.repo_dir)
    sec = dict(((doc.get("sections") or {}).get("ip_sla")) or {})
    if sec.get("policy") == policy and frequency_for(sec, "") == frequency:
        return {"outcome": "nothing", "words": view["words"]}
    sec.update(policy=policy, frequency=int(frequency))
    doc.setdefault("sections", {})["ip_sla"] = sec
    try:
        out = _p.commit_profile(ref.name, doc, actor,
                                f"IP SLA policy: {policy}, every {int(frequency)} s")
    except _p.ProfileRefused as exc:
        raise Refused(f"the profile refused it: {exc}") from exc
    if not out.get("ok"):
        raise Refused(f"the commit failed ({out.get('error') or 'no reason given'}): nothing "
                      "changed")
    return {"outcome": "committed", "commit": out.get("commit", ""), "words": policy_view(ref)["words"]}


def _inventory(ref) -> dict:
    """``{hostname: row}`` with each row's dialect: the list's inventory read
    by the reader the deploy plan reads it with (`restore._devices_of`)."""
    from modules.nsot.platform import platform_for_device
    from modules.nsot.restore import _devices_of
    out = {}
    for d in _devices_of(ref.name):
        h = (d.get("hostname") or "").strip()
        if h:
            out[h] = dict(d, platform=platform_for_device(d))
    return out


def without_probes(ref) -> tuple:
    """``(hosts, error)``: the inventory's devices whose COMMITTED intent
    declares no IP SLA operation, in inventory order. The IP SLA page's
    population when it is opened from its tab with no device named; read in
    the two git calls `committed_intents` makes, never per device."""
    from modules.neighbours import committed_intents
    intents, err = committed_intents(ref.repo_dir)
    if err:
        return [], err
    return [h for h in _inventory(ref)
            if h in intents and not (intents[h] or {}).get("ip_sla")], ""


def plan(ref, chosen: list) -> dict:
    """The suggestions for the *chosen* devices from committed intent, with a
    fingerprint the confirm is bound to."""
    from modules.neighbours import committed_intents
    view = policy_view(ref)
    if view["error"]:
        raise Refused(view["error"])
    sec = view["section"]
    if not sec.get("policy"):
        raise Refused("the profile has no IP SLA policy yet: choose one first")
    intents, err = committed_intents(ref.repo_dir)
    if err:
        raise Refused(err)
    devices = _inventory(ref)
    out = suggest(intents, devices, sec, list(chosen))
    for s in out["suggestions"]:
        s["key"] = f"{s['on']}:{s['op']['id']}"
    out["retunes"] = retunes(intents, devices, sec)
    out.update(words=view["words"],
               fingerprint=_hash([out["suggestions"], out["retunes"], view["hash"]]))
    return out


def apply(ref, chosen: list, picked: list, fingerprint: str, actor: str) -> dict:
    """Commit the picked suggestions (by key) into the devices' own intent in
    ONE commit, recomputing the plan first and refusing one that moved. Returns
    the devices to deploy (scope `ip_sla`). Refuses while host_vars/ holds an
    uncommitted change (the commit would carry it), and a failed commit puts
    every file back as committed (bulk intent's `_put_back`, C106). Recompute to commit under
    the repository's lock (CONCURRENCY_AUDIT R15)."""
    from modules.nsot.repo import repo_lock
    with repo_lock(ref.repo_dir):
        return _apply_locked(ref, chosen, picked, fingerprint, actor)


def _apply_locked(ref, chosen: list, picked: list, fingerprint: str, actor: str) -> dict:
    from modules.nsot import hostvars
    from modules.nsot.bulk_intent import _put_back
    from modules.nsot.repo import git, save_host_vars
    if not actor:
        raise Refused("a commit records who made it, and no actor was given")
    fresh = plan(ref, chosen)
    if fresh["fingerprint"] != fingerprint:
        raise Refused("the suggestions changed since they were shown (intent or the policy "
                      "moved): nothing was committed; preview again")
    take = [s for s in fresh["suggestions"] if s["key"] in set(picked)]
    tune = [r for r in fresh["retunes"] if r["key"] in set(picked)]
    if not take and not tune:
        raise Refused("no suggested probe was ticked, nor a frequency change: nothing to commit")
    rc, dirty, _err = git(ref.repo_dir, "status", "--porcelain", "--", "host_vars")
    if rc != 0 or dirty.strip():
        raise Refused("host_vars/ has uncommitted changes, which this commit would carry under "
                      "its own name: " + (dirty.strip() or "status failed"))
    by_dev, tune_by = {}, {}
    for s in take:
        by_dev.setdefault(s["on"], []).append(s)
    for r in tune:
        tune_by.setdefault(r["on"], {})[r["id"]] = r["op"]
    hosts = sorted(set(by_dev) | set(tune_by))
    said = ([f"add {s['on']} -> {s['target_device']} ({s['target']}, every {s['frequency']} s)"
             for s in take]
            + [f"{r['on']} ip sla {r['id']} -> {r['target']} every {r['frm']} s to every "
               f"{r['to']} s (the policy's)" for r in tune])
    written = []
    try:
        for host in hosts:
            hv = hostvars.read_committed(ref.repo_dir, host)
            if host in tune_by:
                hv["ip_sla"] = [tune_by[host].get(str(op.get("id")), op)
                                for op in hv.get("ip_sla") or []]
            rows = by_dev.get(host) or []
            if rows:
                hv.setdefault("ip_sla", []).extend(s["op"] for s in rows)
                hv.setdefault("ip_sla_schedules", []).extend(s["schedule"] for s in rows)
            hostvars.write_committed(ref.repo_dir, hv)
            written.append(host)
        out = save_host_vars(
            ref.name, hosts, actor=actor, source="ip-sla",
            message="host_vars: IP SLA from the profile's policy: " + "; ".join(said))
    except Exception:
        _put_back(ref.repo_dir, written)
        raise
    if not out.get("ok"):
        left = _put_back(ref.repo_dir, written)
        raise Refused(f"the commit failed ({out.get('error') or 'no reason given'}): "
                      + (f"LEFT UNCOMMITTED: {', '.join(left)}" if left
                         else "every file was put back as committed, nothing changed"))
    return {"outcome": "committed", "commit": out.get("commit", ""), "devices": hosts,
            "added": [{"on": s["on"], "id": s["op"]["id"], "target": s["target"],
                       "measures": s["measures"]} for s in take],
            "retuned": [{"on": r["on"], "id": r["id"], "frm": r["frm"], "to": r["to"]}
                        for r in tune]}
