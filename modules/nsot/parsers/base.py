"""nsot/parsers/base.py

Shared machinery for turning a running config into structured ``host_vars``.

An IOS config is a list of top-level lines, each optionally followed by an
indented body. The parser splits on that structure, dispatches each block to a
handler, and puts anything with no handler into ``unmodeled`` **verbatim, with
its section context**. Nothing is dropped — that is what makes the coverage
number honest rather than flattering.

Secrets are stored as **hash strings**, never plaintext. ``enable secret 9 $9$…``
carries a per-hash salt and cannot be regenerated, so a template must emit the
original string verbatim or the round trip fails permanently on that line.
"""

import logging
import re

from modules.nsot import ifnames

log = logging.getLogger(__name__)


class ConfigBlock:
    """A top-level config line plus its indented body."""

    __slots__ = ("line", "children", "lineno")

    def __init__(self, line: str, lineno: int = 0):
        self.line = line
        self.children: list = []
        self.lineno = lineno

    @property
    def stripped(self) -> str:
        return self.line.strip()

    def all_lines(self) -> list:
        return [self.line] + self.children

    def __repr__(self):
        return f"<ConfigBlock {self.stripped!r} +{len(self.children)}>"


def split_blocks(config: str) -> list:
    """Split a config into top-level blocks, preserving indented bodies."""
    blocks = []
    current = None
    for lineno, raw in enumerate((config or "").splitlines(), start=1):
        if not raw.strip():
            continue
        if raw.startswith((" ", "\t")):
            if current is not None:
                current.children.append(raw)
            continue
        if current is not None:
            blocks.append(current)
        current = ConfigBlock(raw, lineno)
    if current is not None:
        blocks.append(current)
    return blocks


class BaseParser:
    """Base config parser. Platform subclasses add or override handlers.

    A handler is ``_handle_<name>(block, out) -> bool``. Returning True claims
    the block; returning False (or not matching) leaves it for ``unmodeled``.
    """

    #: Settings platform slug this parser serves.
    platform = "cisco_ios"

    #: Lines that are IOS defaults or noise, claimed but not modelled. They are
    #: excluded from the coverage denominator because a template is not expected
    #: to reproduce them and their absence is not a modelling gap.
    IGNORED_PREFIXES = (
        "!",
        "end",
        "Building configuration",
        "Current configuration",
        "version ",
        "Last configuration change",
    )

    def __init__(self):
        self.handlers = self._build_handlers()

    # ── handler registry ────────────────────────────────────────────────────

    def _build_handlers(self) -> list:
        """``(matcher, method)`` pairs, tried in order."""
        return [
            (re.compile(r"^hostname\s+(\S+)"),               self._h_hostname),
            (re.compile(r"^ip domain[- ]name\s+(\S+)"),      self._h_domain),
            (re.compile(r"^interface\s+(\S+)"),              self._h_interface),
            (re.compile(r"^vlan\s+(\d[\d,\-]*)\s*$"),        self._h_vlan),
            (re.compile(r"^router ospf\s+(\d+)(?:\s+vrf\s+(\S+))?"), self._h_ospf),
            (re.compile(r"^router rip\s*$"),                 self._h_rip),
            (re.compile(r"^router bgp\s+(\d+)"),             self._h_bgp),
            (re.compile(r"^ipv6 router ospf\s+(\d+)"),       self._h_ospfv3),
            (re.compile(r"^ipv6 router rip\s+(\S+)"),        self._h_ripng),
            # What a custom privilege level may run (`modules/nsot/privilege_exec.py`): modelled
            # only when the line is one intent may hold; any other stays unmodelled, verbatim.
            (re.compile(r"^privilege exec\s+(.*)$"),         self._h_privilege_exec),
            (re.compile(r"^username\s+(\S+)\s+(.*)$"),       self._h_username),
            (re.compile(r"^enable secret\s+(.*)$"),          self._h_enable_secret),
            (re.compile(r"^enable password\s+(.*)$"),        self._h_enable_secret),
            (re.compile(r"^snmp-server\s+(.*)$"),            self._h_snmp),
            (re.compile(r"^logging\s+(.*)$"),                self._h_logging),
            (re.compile(r"^event manager applet\s+(\S+)\s*$"), self._h_eem_applet),
            (re.compile(r"^ntp server\s+(.*)$"),             self._h_ntp),
            (re.compile(r"^ip route\s+(.*)$"),               self._h_static_route),
            (re.compile(r"^ip default-gateway\s+(\S+)\s*$"), self._h_default_gateway),
            (re.compile(r"^ipv6 route\s+(.*)$"),             self._h_static_route_v6),
            (re.compile(r"^ip access-list\s+(\S+)\s+(\S+)"), self._h_acl),
            (re.compile(r"^line\s+(.*)$"),                   self._h_line),
            (re.compile(r"^track\s+(\d+)\s+(.*)$"),          self._h_track),
            (re.compile(r"^spanning-tree\s+(.*)$"),          self._h_spanning_tree),
            (re.compile(r"^ipv6 unicast-routing\s*$"),       self._h_flag),
            (re.compile(r"^ip cef\s*$"),                     self._h_flag),
            (re.compile(r"^ipv6 cef\s*$"),                   self._h_flag),
            (re.compile(r"^lldp run\s*$"),                   self._h_flag),
            (re.compile(r"^cdp run\s*$"),                    self._h_flag),
            (re.compile(r"^no aaa new-model\s*$"),           self._h_flag),
            (re.compile(r"^aaa new-model\s*$"),              self._h_flag),
            (re.compile(r"^service\s+(.*)$"),                self._h_service),
            (re.compile(r"^no service\s+(.*)$"),             self._h_service),
            (re.compile(r"^vtp mode\s+(\S+)"),               self._h_vtp),
            (re.compile(r"^fhrp version vrrp\s+(\S+)"),      self._h_fhrp),
            # Present on both reference platforms, so modelled per the
            # 2-or-more-devices rule rather than left to `unmodeled`.
            (re.compile(r"^ip ssh\s+(.*)$"),                 self._h_ssh),
            # The management profile's lines (Phase 2, P1): where TFTP and the SSH client
            # leave from, a scalar each under `source_interfaces`, so a profile value merges.
            (re.compile(r"^ip tftp source-interface\s+(\S+)\s*$"), self._h_tftp_source),
            (re.compile(r"^(no )?ip http\s+(.*)$"),          self._h_http),
            (re.compile(r"^ip forward-protocol\s+(.*)$"),    self._h_forward_protocol),
            (re.compile(r"^control-plane\s*$"),              self._h_control_plane),
            (re.compile(r"^mgcp\s+(.*)$"),                   self._h_mgcp),
            (re.compile(r"^(no )?logging console\s*$"),      self._h_logging_console),
            # Promoted to the base after the fleet run: `snmp ifmib` appears on
            # all five routers, and `ip sla` on an IOS switch as well as IOS-XE.
            (re.compile(r"^snmp ifmib\s+(.*)$"),             self._h_snmp_ifmib),
            (re.compile(r"^ip sla\s+(\d+)\s*$"),             self._h_ip_sla),
            (re.compile(r"^ip sla schedule\s+(.*)$"),        self._h_ip_sla_schedule),
            # Present on 2+ devices, so modelled per the decision rule.
            (re.compile(r"^ip nat\s+(.*)$"),                 self._h_ip_nat),
            (re.compile(r"^ip prefix-list\s+(\S+)\s+(.*)$"), self._h_prefix_list),
            (re.compile(r"^login\s+(.*)$"),                  self._h_login),
            (re.compile(r"^subscriber\s+(.*)$"),             self._h_subscriber),
            (re.compile(r"^multilink\s+(.*)$"),              self._h_multilink),
            (re.compile(r"^diagnostic\s+(.*)$"),             self._h_diagnostic),
            (re.compile(r"^memory\s+(.*)$"),                 self._h_memory),
            (re.compile(r"^redundancy\s*$"),                 self._h_redundancy),
            (re.compile(r"^call-home\s*$"),                  self._h_call_home),
            # The DHCP server pack (Lab 9 A4, `features/dhcp.py`): the router's own DHCPv4
            # pools. A shape the pack does not reproduce stays in `unmodeled`, whole.
            (re.compile(r"^ip dhcp excluded-address\s+(.*)$"), self._h_dhcp_excluded),
            (re.compile(r"^ip dhcp pool\s+(\S+)\s*$"),       self._h_dhcp_pool),
            # The configuration archive (H22; docs/HEAL_TO_INTENT.md, 13f): its `path`, which a
            # revert timer needs. Any other archive shape stays in `unmodeled`, whole.
            (re.compile(r"^archive\s*$"),                    self._h_archive),
        ]

    # ── entry point ─────────────────────────────────────────────────────────

    def parse(self, config: str, pre_stripped: bool = False) -> dict:
        """Parse *config* into host_vars. Never raises.

        The config is first passed through
        :func:`modules.nsot.normalize.strip_for_roundtrip` unless the caller has
        already done so. Unrenderable content — certificate bodies, banners,
        boot markers, the show-version preamble — must never reach ``unmodeled``,
        because it would count against modelled coverage for a reason that has
        nothing to do with modelling.
        """
        if not pre_stripped:
            from modules.nsot.normalize import strip_for_roundtrip
            config = "\n".join(strip_for_roundtrip(config))
        out = {
            "hostname": "", "platform": self.platform,
            "interfaces": [], "vlans": [], "users": [],
            "routing": {}, "static_routes": [], "acls": [],
            "snmp": {}, "logging": {}, "ntp_servers": [], "lines": [],
            "tracks": [], "services": [], "flags": {}, "spanning_tree": {},
            "secrets": {},          # ref name -> hash string (moved to the store)
            "unmodeled": [],
        }

        for block in split_blocks(config):
            stripped = block.stripped
            if any(stripped.startswith(p) for p in self.IGNORED_PREFIXES):
                continue

            claimed = False
            for matcher, handler in self.handlers:
                match = matcher.match(stripped)
                if match:
                    try:
                        claimed = handler(block, out, match) is not False
                    except Exception as exc:       # noqa: BLE001
                        log.debug("parser: %s failed on %r: %s",
                                  handler.__name__, stripped[:60], exc)
                        claimed = False
                    break

            if not claimed:
                out["unmodeled"].append({
                    "line": block.line,
                    "children": list(block.children),
                    "lineno": block.lineno,
                })

        self._settle_privilege_exec(out)
        out = self._apply_schema_defaults(out)
        from modules.nsot.features import settle
        out = settle(out, self.platform)
        return self._ref_modelled_secrets(
            self._ref_unmodeled_secrets(self._redact_secret_echoes(out)))

    #: Optional top-level keys and their empty values. Emitted even when absent
    #: so host_vars has a stable schema: templates render with StrictUndefined,
    #: which catches a typo'd variable name but also means every key a template
    #: may reference has to exist.
    SCHEMA_DEFAULTS = {
        "domain_name": "", "vtp_mode": "", "fhrp_version_vrrp": "",
        "enable_secret_ref": "", "enable_secret_keyword": "",
        "vtp": [], "platform_settings": [], "license_settings": [],
        "vrfs": [], "pki_trustpoints": [], "ip_sla": [], "ip_sla_schedules": [],
        "netconf_settings": [], "telemetry": [], "ssh": [], "http": {},
        "source_interfaces": {},
        "forward_protocol": [], "mgcp": [], "control_plane": None,
        "ip_nat": [], "prefix_lists": [], "login": [], "subscriber": [],
        "multilink": [], "diagnostic": [], "memory": [],
        "redundancy": None, "call_home": None,
    }
    #: The fields every item of a top-level list carries when its block gives none; a plan's
    #: new item of the list carries them too (`bulk_intent._new_item`, C4450).
    ITEM_DEFAULTS = {
        "vlans": {"name": "", "extra": []},
        "users": {"secret_ref": "", "secret_kind": ""},
    }

    #: The same, per interface.
    INTERFACE_DEFAULTS = {
        "description": "", "ipv4": "", "vrf": "", "mtu": "", "negotiation": "",
        "encapsulation": "", "channel_group": "",
        "switchport_mode": "", "switchport_access_vlan": "",
        "switchport_trunk_encapsulation": "",
        "no_switchport": False, "shutdown": False, "no_shutdown": False,
        "ipv6_enable": False, "no_ip_address": False, "vrrp_groups": [],
        "ip_nat": [],
        "ipv6": [], "switchport": [], "switchport_trunk_vlans": [],
        "helper_addresses": [], "dhcpv6_relay": [], "ipv6_nd": [],
        "ospf": [], "ospfv3": [], "ripng": [], "vrrp": [], "mop": [], "hold_queue": [],
        # IP event dampening (H22): true is the bare `dampening`, the platform's defaults (N19).
        "dampening": False,
        # The routing packs' interface fields (K7, `modules/nsot/features`).
        "ospf_interface": {}, "ospfv3_interface": {}, "ripng_interface": [],
    }

    #: Marker for a secret substituted into an otherwise opaque string. The
    #: template resolves it through ``secret()``.
    SECRET_MARKER = "__secret__:"

    def _redact_secret_echoes(self, out: dict) -> dict:
        """Replace secret values echoed in other lines with a reference.

        A community string appears twice in an IOS config: once in
        ``snmp-server community`` and again inside ``snmp-server host … public``.
        Capturing only the first leaves the value sitting in plaintext YAML.
        """
        secrets = out.get("secrets") or {}
        if not secrets:
            return out
        # Longest first, so a short value cannot partially mask a longer one.
        ordered = sorted(secrets.items(), key=lambda kv: len(kv[1]), reverse=True)

        def _redact(text: str) -> str:
            for ref, value in ordered:
                if value and value in text:
                    text = text.replace(value, f"{self.SECRET_MARKER}{ref}")
            return text

        for host in out.get("snmp", {}).get("hosts", []):
            host["options"] = _redact(host.get("options", ""))
        out["snmp"]["settings"] = [_redact(x) for x in out["snmp"].get("settings", [])]
        return out

    def _ref_unmodeled_secrets(self, out: dict) -> dict:
        """Every value in a secret position inside an UNMODELLED line becomes a reference
        (C477, 2026-10-07): a line no handler claims is kept verbatim, so an `archive path`
        URL's password, an EEM environment URL's or `ip http client password` reached intent,
        and so the repository, in plain text. The positions are `redact`'s own, the ones every
        mask uses. The reference's name is the position's label and a hash of the line's
        context and the value's prefix, each with every secret value in it masked first, so a
        re-extraction of the same line keeps its name and a new value (a key rotated) keeps it
        too; the value goes to `secrets`, which the extraction moves into the credential store.

        C2109 (2026-10-29): a header line is its own context, and it and the prefix were hashed
        raw, value included, so intent held a 40-bit digest of the line carrying the key and a
        rotation renamed the reference. The context is masked by `redact_positional` (a whole
        line, so a value is read where it stands), and the prefix by the values this line holds
        (a prefix alone ends at a value's slot, where `redact_positional` would read a type
        digit as the value): a prefix holds one only where a later rule's value stands before
        this one (`radius-server host … key-wrap encryption-key <k> … key <k>`). For a line with
        no value in its context or prefix (a block's child, an interface's line) both read as
        before, so its name is unchanged; a reference named before this, which the credential
        store holds by its name, resolves as it did, and an acknowledgement naming it still
        matches (`render_artifact.ack_form`).

        C2075: a server block's key typed as digits alone (` key 12345678` under `radius
        server <name>`) is by its line alone a key chain's ID, so `redact` reads it as a value
        only with its block's header above it (`server_block_key`); a child that is such a line
        is read with its header."""
        secrets = out.setdefault("secrets", {})

        def _refs(text: str, context: str) -> str:
            return self._reference_values(secrets, text, context, "unmodeled")

        def _child(child: str, head: str) -> str:
            got = _refs(child, head)
            if got != child or not re.match(r"[ \t]+key[ \t]+\d+[ \t]*$", child):
                return got
            return _refs(f"{head}\n{child}", head).split("\n", 1)[1]   # a parsed child, indented

        for entry in out.get("unmodeled") or []:
            head = entry.get("line", "")
            entry["line"] = _refs(head, head)
            entry["children"] = [_child(c, head) for c in entry.get("children") or []]
        for iface in out.get("interfaces") or []:
            iface["unmodeled"] = [_refs(line, f"interface {iface.get('name', '')}")
                                  for line in iface.get("unmodeled") or []]
        return out

    def _reference_values(self, secrets: dict, text: str, context: str, kind: str) -> str:
        """*text* with every value in a secret position (`redact`'s, the ones every mask uses)
        replaced by a ``__secret__:<kind>_<label>_<digest>`` reference, each value put in
        *secrets*. The digest hashes *context* and the text before the value, each with every
        secret value in it masked first (C2109), so a re-extraction of the same line keeps its
        name and a rotated value keeps it too. A reference already in the text (a community's
        echo, `_redact_secret_echoes`) is no value to `redact`, so it is left as it is."""
        import hashlib

        from modules.redact import redact_positional, replace_positional_values

        # Every value this line holds, so its prefix can be masked by them: each a whole
        # token or tokens (`(?<!\S)`, `(?!\S)`), so no value is read inside another word.
        held = []
        replace_positional_values(text, lambda label, value, prefix:
                                  held.append(value) or value)
        masked_context = redact_positional(context)

        def _one(label, value, prefix):
            masked_prefix = prefix
            for held_value in held:
                masked_prefix = re.sub(r"(?<!\S)" + re.escape(held_value) + r"(?!\S)",
                                       "<value>", masked_prefix)
            digest = hashlib.sha256(
                f"{masked_context}\n{masked_prefix}".encode()).hexdigest()[:10]
            ref = f"{kind}_{label}_{digest}"
            secrets[ref] = value
            return f"{self.SECRET_MARKER}{ref}"
        return replace_positional_values(text, _one)

    def _ref_modelled_secrets(self, out: dict) -> dict:
        """C2075: every value in a secret position inside a MODELLED line kept whole becomes a
        reference, as an unmodelled line's does (`_ref_unmodeled_secrets`): an interface's OSPF
        or OSPFv3 key, a VRRP text string, an OSPF virtual link's or an OSPFv3 area's key, a
        BGP neighbor's password, a terminal line's password, an SNMPv3 user's passwords, a
        community with an access list and an SNMP host's own community reached intent in clear, because a handler that keeps a line whole as a
        string moved no value out of it. Each field is read as the line its template prints
        (its prefix put back), so `redact` reads it where it stands; the template prints it
        through ``resolve_secrets``. Named ``modelled_<label>_<digest>``, the context the
        line's block header."""
        secrets = out.setdefault("secrets", {})

        def _ref(item: str, prefix: str, context: str) -> str:
            line = self._reference_values(secrets, prefix + item, context or prefix + item,
                                          "modelled")
            return line[len(prefix):] if line.startswith(prefix) else item

        def _field(holder: dict, key: str, prefix: str, context: str) -> None:
            if holder.get(key):                     # a field absent stays absent
                holder[key] = [_ref(x, prefix, context) if isinstance(x, str) else x
                               for x in holder[key]]

        # The fields a secret shape lands in (each planted in tests/test_unmodeled_secrets.py);
        # a value in any other modelled string is still refused by the configuration check.
        for iface in out.get("interfaces") or []:
            where = f"interface {iface.get('name', '')}"
            for key, prefix in (("ospf", "ip ospf "), ("ospfv3", "ipv6 ospf "),
                                ("vrrp", "vrrp ")):
                _field(iface, key, prefix, where)
        routing = out.get("routing") or {}
        for proc in routing.get("ospf") or []:        # a virtual link's key
            _field(proc, "settings", "", f"router ospf {proc.get('process', '')}")
        for proc in routing.get("ospfv3") or []:      # an area's IPsec key
            _field(proc, "raw", "", f"ipv6 router ospf {proc.get('process', '')}")
        if routing.get("bgp"):
            _field(routing["bgp"], "neighbors", "", f"router bgp {routing['bgp'].get('asn', '')}")
        for line in out.get("lines") or []:
            _field(line, "settings", "", f"line {line.get('spec', '')}")
        snmp = out.get("snmp") or {}
        if snmp.get("settings"):
            snmp["settings"] = [_ref(s, "" if s.startswith("snmp ") else "snmp-server ", "")
                                for s in snmp["settings"]]
        for host in snmp.get("hosts") or []:
            if host.get("options"):
                host["options"] = _ref(host["options"],
                                       f"snmp-server host {host.get('address', '')} ", "")
        return out

    def _apply_schema_defaults(self, out: dict) -> dict:
        for key, default in self.SCHEMA_DEFAULTS.items():
            out.setdefault(key, default.copy() if hasattr(default, "copy") else default)
        for key, fields in self.ITEM_DEFAULTS.items():
            for item in out[key]:
                for field, default in fields.items():
                    item.setdefault(field, default.copy() if hasattr(default, "copy") else default)
        for entry in out["unmodeled"]:
            entry.setdefault("children", [])
        for iface in out["interfaces"]:
            for key, default in self.INTERFACE_DEFAULTS.items():
                iface.setdefault(key, default.copy() if hasattr(default, "copy") else default)
        out["routing"].setdefault("ospf", [])
        out["routing"].setdefault("ospfv3", [])
        out["routing"].setdefault("ripng", [])
        out["routing"].setdefault("rip", None)
        out["routing"].setdefault("bgp", None)
        out["logging"].setdefault("settings", [])
        out["logging"].setdefault("hosts", [])
        out["logging"].setdefault("syslog", None)
        out["snmp"].setdefault("communities", [])
        out["snmp"].setdefault("settings", [])
        out["snmp"].setdefault("hosts", [])
        return out

    # ── handlers ────────────────────────────────────────────────────────────

    def _h_hostname(self, block, out, m):
        out["hostname"] = m.group(1)

    def _h_domain(self, block, out, m):
        out["domain_name"] = m.group(1)

    def _h_flag(self, block, out, m):
        """A boolean global, stored under its positive form.

        The key is the command without a leading ``no``, and the value says
        whether it is enabled — so ``no aaa new-model`` becomes
        ``{"aaa new-model": False}`` and renders back correctly. Keying on the
        literal line instead would render "no no aaa new-model".
        """
        line = block.stripped
        enabled = not line.startswith("no ")
        command = line[3:].strip() if not enabled else line
        out["flags"][command] = enabled

    def _h_service(self, block, out, m):
        out["services"].append(block.stripped)

    def _h_vtp(self, block, out, m):
        out["vtp_mode"] = m.group(1)

    def _h_fhrp(self, block, out, m):
        out["fhrp_version_vrrp"] = m.group(1)

    def _h_spanning_tree(self, block, out, m):
        out["spanning_tree"].setdefault("lines", []).append(block.stripped)

    def _h_track(self, block, out, m):
        out["tracks"].append({"id": int(m.group(1)),
                              "spec": ifnames.canonicalise_line(m.group(2))})

    def _h_vlan(self, block, out, m):
        entry = {"id": m.group(1).strip()}
        for child in block.children:
            name = re.match(r"\s+name\s+(.+)$", child)
            if name:
                entry["name"] = name.group(1).strip()
            else:
                entry.setdefault("extra", []).append(child.strip())
        out["vlans"].append(entry)

    def _h_privilege_exec(self, block, out, m):
        """``privilege exec [all] level <n> <command>``: an entry of ``privilege_exec`` when it
        is one the key may hold (level 2 to 14, a read of the AI read set) and renders back
        exactly; else unmodelled, whole. Emitted only when a config holds one, so it is not a
        schema default every parse fills."""
        from modules.nsot import privilege_exec

        entry = None if block.children else privilege_exec.parse_line(block.stripped)
        if entry is None:
            return False
        out.setdefault("privilege_exec", []).append(entry)
        # Where each stood, so a level-1 line that restores nothing the config holds goes
        # back to `unmodeled` whole once every line is read (`_settle_privilege_exec`).
        out.setdefault("_privilege_exec_at", []).append((block.line, block.lineno))

    @staticmethod
    def _settle_privilege_exec(out: dict) -> None:
        """The ``privilege_exec`` entries once every line is read: a level-1 line is kept only
        as the restore of a leading word of a higher line the same config holds
        (`privilege_exec.settled`); any other returns to ``unmodeled``, verbatim, at its own
        line. The kept entries are in render order, so parse, render, parse is a fixed point
        whatever order the device printed them in."""
        at = out.pop("_privilege_exec_at", None)
        held = out.get("privilege_exec")
        if not held or not at:
            return
        from modules.nsot import privilege_exec

        try:
            kept, dropped = privilege_exec.settled(held)
        except Exception as exc:                     # noqa: BLE001 (parse never raises)
            # Not judged: every line returns to `unmodeled`, whole, and nothing is modelled.
            log.debug("parser: the privilege lines could not be settled: %s", exc)
            kept, dropped = [], list(range(len(held)))
        for n in dropped:
            line, lineno = at[n]
            out["unmodeled"].append({"line": line, "children": [], "lineno": lineno})
        if dropped:
            out["unmodeled"].sort(key=lambda e: e.get("lineno") or 0)
        if kept:
            out["privilege_exec"] = kept
        else:
            del out["privilege_exec"]

    def _h_username(self, block, out, m):
        name, rest = m.group(1), m.group(2).strip()
        entry = {"name": name}
        priv = re.search(r"privilege\s+(\d+)", rest)
        if priv:
            entry["privilege"] = int(priv.group(1))

        # The secret is a HASH (or a type-0 plaintext). Either way it is stored
        # verbatim and emitted verbatim: a type-5/8/9 hash carries a per-hash
        # salt and cannot be regenerated from plaintext.
        secret = re.search(r"\b(secret|password)\s+(\d+\s+\S+|\S+)\s*$", rest)
        if secret:
            ref = f"user_{name}_{secret.group(1)}"
            entry["secret_kind"] = secret.group(1)
            entry["secret_ref"] = ref
            out["secrets"][ref] = secret.group(2).strip()
        out["users"].append(entry)

    def _h_enable_secret(self, block, out, m):
        out["secrets"]["enable_secret"] = m.group(1).strip()
        out["enable_secret_ref"] = "enable_secret"
        out["enable_secret_keyword"] = block.stripped.split()[1]   # secret | password

    def _h_ssh(self, block, out, m):
        """``ip ssh …`` settings. Semi-structured: the key is modelled, the
        value is carried opaquely so a template can emit and an operator edit.
        Except ``source-interface``: a scalar under `source_interfaces`, the management
        profile's (P1). In the opaque list a device's own `ssh` (every device has one)
        replaced the profile's whole list, so the profile's line was lost."""
        value = m.group(1).strip()
        sm = re.match(r"source-interface\s+(\S+)$", value)
        if sm:
            out.setdefault("source_interfaces", {})["ssh"] = sm.group(1)
            return
        out.setdefault("ssh", []).append(value)

    def _h_tftp_source(self, block, out, m):
        """``ip tftp source-interface <if>``: where TFTP leaves from (the management profile,
        P1; M1 measured TFTP leaving from a data interface without it)."""
        out.setdefault("source_interfaces", {})["tftp"] = m.group(1)

    def _h_http(self, block, out, m):
        setting = m.group(2).strip()
        if re.match(r"(?i)client\s+password\b", setting):
            # A secret would become part of the setting's KEY (C477): left unmodelled, where
            # `_ref_unmodeled_secrets` turns the value into a reference.
            return False
        out.setdefault("http", {})[setting.replace("-", "_")] = not bool(m.group(1))

    def _h_forward_protocol(self, block, out, m):
        out.setdefault("forward_protocol", []).append(m.group(1).strip())

    def _h_control_plane(self, block, out, m):
        out["control_plane"] = {"settings": [c.strip() for c in block.children]}

    def _h_mgcp(self, block, out, m):
        out.setdefault("mgcp", []).append(block.stripped)

    def _h_logging_console(self, block, out, m):
        out["logging"]["console"] = not bool(m.group(1))

    def _h_snmp_ifmib(self, block, out, m):
        out["snmp"].setdefault("settings", []).append(block.stripped)

    def _h_ip_sla(self, block, out, m):
        # Probe sub-commands nest (`frequency` sits under `icmp-echo`), so the
        # body is kept in order, indentation included.
        out.setdefault("ip_sla", []).append({
            "id": m.group(1),
            "settings": [c.rstrip() for c in block.children],
        })

    def _h_ip_sla_schedule(self, block, out, m):
        out.setdefault("ip_sla_schedules", []).append(m.group(1).strip())

    def _h_ip_nat(self, block, out, m):
        out.setdefault("ip_nat", []).append(
            ifnames.canonicalise_line(m.group(1).strip()))

    def _h_prefix_list(self, block, out, m):
        """``ip prefix-list NAME seq N ...`` — flat lines, not a block.

        Grouped by name and kept in document order. The sequence number is in
        the line itself, but order is preserved anyway: a prefix-list is
        evaluated in sequence order and a reorder changes what matches first.
        """
        entry = next((p for p in out.setdefault("prefix_lists", [])
                      if p["name"] == m.group(1)), None)
        if entry is None:
            entry = {"name": m.group(1), "entries": []}
            out["prefix_lists"].append(entry)
        entry["entries"].append(m.group(2).strip())

    def _h_login(self, block, out, m):
        out.setdefault("login", []).append(m.group(1).strip())

    def _h_subscriber(self, block, out, m):
        out.setdefault("subscriber", []).append(m.group(1).strip())

    def _h_multilink(self, block, out, m):
        out.setdefault("multilink", []).append(m.group(1).strip())

    def _h_diagnostic(self, block, out, m):
        out.setdefault("diagnostic", []).append(m.group(1).strip())

    def _h_memory(self, block, out, m):
        out.setdefault("memory", []).append(m.group(1).strip())

    def _h_redundancy(self, block, out, m):
        out["redundancy"] = {"settings": [c.strip() for c in block.children]}

    def _h_call_home(self, block, out, m):
        """Keep the body verbatim, indentation included.

        A call-home block nests two levels (``profile`` has its own children)
        and a truncated one has silently eaten config in this stack before, so
        the raw body is preserved rather than restructured.
        """
        out["call_home"] = {"body": [c.rstrip() for c in block.children]}

    def _h_archive(self, block, out, m):
        """The configuration archive's one modelled shape (H22): ``archive`` with exactly one
        child, ``path <url>``, into ``archive: {path: <url>}``. Emitted only when a
        configuration holds that shape, so it is no schema default every parse fills (as
        ``dhcp_server``). Anything else is left to ``unmodeled``, whole: a second child
        (``maximum``, ``write-memory``, ``log config``), and a path whose URL carries a
        credential (``ftp://user:pass@host/…``), which C477's unmodelled reference takes out
        of intent; a modelled path is kept verbatim, so it holds no secret position."""
        children = [c.strip() for c in block.children if c.strip()]
        if len(children) != 1:
            return False
        path = re.match(r"^path (\S+)$", children[0])
        if not path or "@" in path.group(1):
            return False
        from modules.redact import redact_positional
        if redact_positional(children[0]) != children[0]:
            return False
        out["archive"] = {"path": path.group(1)}
        return True

    def _h_snmp(self, block, out, m):
        rest = m.group(1).strip()
        community = re.match(r"community\s+(\S+)\s*(\S*)$", rest)
        if community:
            ref = f"snmp_community_{community.group(2).lower() or 'ro'}"
            out["secrets"][ref] = community.group(1)
            out["snmp"].setdefault("communities", []).append(
                {"ref": ref, "access": community.group(2) or "RO"})
            return
        host = re.match(r"host\s+(\S+)\s+(.*)$", rest)
        if host:
            out["snmp"].setdefault("hosts", []).append(
                {"address": host.group(1), "options": host.group(2).strip()})
            return
        out["snmp"].setdefault("settings", []).append(
            ifnames.canonicalise_line(rest))

    #: The syslog block (NSOT_PLAN P.1): trap level, origin-id, source
    #: interface, hosts and the heartbeat applet are ONE unit of intent, so a
    #: device cannot carry some of it and not the rest. The parser records
    #: whatever the device holds -- a partial block is a fact about the
    #: device -- and `hostvars.syslog_block_problems()` refuses committing
    #: one. Captured from both platforms on 2026-09-25 (nmas-eem-probe run 2):
    #: vIOS-L2 and C8000v render every line identically.
    #:
    #: FIVE parts, and `origin-id hostname` is the one that looks optional.
    #: A device sourcing from Loopback0 puts its loopback ADDRESS in the
    #: line, so without origin-id the heartbeat alert would key on an IP, and
    #: matching that back to a NetBox name is a lookup that can go stale (a
    #: renumbered loopback, a second address). The hostname in the line is
    #: the device asserting its own identity, which is the right owner of
    #: that fact.
    SYSLOG_KEYS = {"trap": "trap", "origin-id": "origin_id",
                   "source-interface": "source_interface"}
    HEARTBEAT_APPLET = "NMAS-HEARTBEAT"
    HEARTBEAT_ACTION = ('action 1.0 syslog priority notifications msg '
                        '"NMAS-HEARTBEAT"')

    @staticmethod
    def _syslog(out) -> dict:
        s = out["logging"].get("syslog")
        if s is None:
            s = out["logging"]["syslog"] = {
                "trap": "", "origin_id": "", "source_interface": "",
                "hosts": [], "heartbeat": 0}
        return s

    def _h_logging(self, block, out, m):
        rest = ifnames.canonicalise_line(m.group(1).strip())
        word, _, value = rest.partition(" ")
        if word in self.SYSLOG_KEYS and value.strip():
            self._syslog(out)[self.SYSLOG_KEYS[word]] = value.strip()
            return
        host = re.match(r"host\s+(\S+(?:\s+vrf\s+\S+)?)$", rest)
        if host:
            self._syslog(out)["hosts"].append(host.group(1))
            return
        out["logging"].setdefault("settings", []).append(rest)

    def _h_eem_applet(self, block, out, m):
        """Only the heartbeat applet, and only in exactly its own shape.

        Any other applet, or this one with any other body, is left to
        `unmodeled` -- EEM in general is not modelled, and claiming a
        near-miss would render something the device does not hold."""
        if m.group(1) != self.HEARTBEAT_APPLET:
            return False
        body = [c.strip() for c in block.children]
        if len(body) != 2 or body[1] != self.HEARTBEAT_ACTION:
            return False
        timer = re.fullmatch(r"event timer watchdog time (\d+)", body[0])
        if not timer:
            return False
        self._syslog(out)["heartbeat"] = int(timer.group(1))

    def _h_ntp(self, block, out, m):
        out["ntp_servers"].append(m.group(1).strip())

    def _h_static_route(self, block, out, m):
        out["static_routes"].append({"family": "ipv4", "spec": m.group(1).strip()})

    def _h_default_gateway(self, block, out, m):
        """``ip default-gateway <address>``: the gateway a switch with routing off uses (the
        out-of-band static path types it, C1592), as ``default_gateway``; the template renders
        it back as exactly that line. IPv4 only, as IOS's command is (an IPv6 default is an
        ``ipv6 route ::/0``, a static route). Present only when the config holds one, so no
        intent written before it gains a key; a second one (IOS keeps one) stays unmodeled."""
        if "default_gateway" in out or block.children:
            return False
        out["default_gateway"] = m.group(1)

    def _h_static_route_v6(self, block, out, m):
        rest = m.group(1).strip()
        if rest.startswith("vrf ") or re.match(r"^[0-9A-Fa-f:]+", rest):
            out["static_routes"].append({"family": "ipv6", "spec": rest})
            return
        return False          # `ipv6 route` is also a prefix for other commands

    def _h_acl(self, block, out, m):
        out["acls"].append({
            "type": m.group(1), "name": m.group(2),
            # ACL entries are ORDER-SIGNIFICANT — kept as an ordered list.
            "entries": [c.strip() for c in block.children],
        })

    def _h_line(self, block, out, m):
        out["lines"].append({"spec": m.group(1).strip(),
                             "settings": [c.strip() for c in block.children]})

    # ── interfaces ──────────────────────────────────────────────────────────

    def _h_interface(self, block, out, m):
        entry = {"name": ifnames.canonical(m.group(1)), "unmodeled": []}

        # An interface body can itself nest: a `vrrp N address-family X` line is
        # followed by more deeply indented settings. Group by indentation first
        # so those settings reach the VRRP handler instead of being scattered
        # into `unmodeled` as orphaned lines.
        base_indent = min((len(c) - len(c.lstrip()) for c in block.children
                           if c.strip()), default=1)
        # A nested line goes to its handler stripped, and to `unmodeled` with its depth below
        # its group's line kept (C2718): the renderer draws each unmodelled line one space in,
        # so a line kept flat would render at the interface's first depth, out of its group.
        groups = []
        for child in block.children:
            if not child.strip():
                continue
            indent = len(child) - len(child.lstrip())
            text = ifnames.canonicalise_line(child.strip())
            if indent > base_indent and groups:
                groups[-1][1].append(text)
                groups[-1][2].append(" " * (indent - base_indent) + text)
            else:
                groups.append((text, [], []))

        for text, nested, kept in groups:
            if self._interface_child(entry, text, nested) is False:
                entry["unmodeled"].append(text)
                entry["unmodeled"].extend(kept)
        out["interfaces"].append(entry)

    def _interface_child(self, entry, text: str, nested: list = None):
        """Claim a line inside an interface block. Return False to leave it unmodeled.

        *nested* carries any more deeply indented settings under this line —
        VRRP address-family groups being the case that needs it.
        """
        nested = nested or []

        vrrp = re.match(r"^vrrp\s+(\d+)\s+address-family\s+(\S+)\s*$", text)
        if vrrp:
            # Settings are ordered within a group but the terminator is kept so
            # the block renders back exactly as IOS reports it.
            settings = [n for n in nested if n != "exit-vrrp"]
            entry.setdefault("vrrp_groups", []).append({
                "group": vrrp.group(1), "family": vrrp.group(2),
                "settings": settings,
                "terminator": "exit-vrrp" if "exit-vrrp" in nested else "",
            })
            return True

        if re.match(r"^no ip address\s*$", text):
            entry["no_ip_address"] = True
            return True

        # An interface's OSPF and RIPng lines go to their packs first; a line a pack does not
        # model stays in the `ospf`/`ospfv3`/`ripng` list below, verbatim.
        from modules.nsot.features import ospf as ospf_pack, rip as rip_pack
        for prefix, kind in (("ip ospf ", "ospf"), ("ipv6 ospf ", "ospfv3")):
            if text.startswith(prefix) and ospf_pack.claim_interface_line(
                    entry, kind, text[len(prefix):], self.platform):
                return True
        if text.startswith("ipv6 rip ") and rip_pack.claim_interface_line(
                entry, text[len("ipv6 rip "):], self.platform):
            return True

        patterns = (
            (r"^description\s+(.+)$",                    "description"),
            (r"^ip address\s+(.+)$",                     "ipv4"),
            (r"^ipv6 address\s+(.+)$",                   "ipv6"),
            (r"^ip helper-address\s+(\S+)",              "helper_addresses"),
            (r"^ipv6 dhcp relay destination\s+(\S+)",    "dhcpv6_relay"),
            (r"^vrf forwarding\s+(\S+)",                 "vrf"),
            (r"^ip vrf forwarding\s+(\S+)",              "vrf"),
            (r"^switchport\s+(.+)$",                     "switchport"),
            (r"^no switchport\s*$",                      "no_switchport"),
            (r"^shutdown\s*$",                           "shutdown"),
            (r"^no shutdown\s*$",                        "no_shutdown"),
            (r"^ip ospf\s+(.+)$",                        "ospf"),
            (r"^ipv6 ospf\s+(.+)$",                      "ospfv3"),
            (r"^ipv6 rip\s+(.+)$",                       "ripng"),
            (r"^ipv6 nd\s+(.+)$",                        "ipv6_nd"),
            (r"^ipv6 enable\s*$",                        "ipv6_enable"),
            (r"^vrrp\s+(.+)$",                           "vrrp"),
            (r"^negotiation\s+(\S+)",                    "negotiation"),
            (r"^mtu\s+(\d+)",                            "mtu"),
            (r"^channel-group\s+(.+)$",                  "channel_group"),
            (r"^encapsulation\s+(.+)$",                  "encapsulation"),
            # An interface's hold queues (`hold-queue 256 out`), one entry per direction
            # (C1485: a management switch's uplink printed "Output queue: 0/0" and dropped
            # 5.6% of its output).
            (r"^hold-queue\s+(\d+\s+(?:in|out))\s*$",    "hold_queue"),
            # IP event dampening (H22, docs/HEAL_TO_INTENT.md 19.4): the bare line only, the
            # platform's defaults (N19); `dampening <half-life> …` stays in `unmodeled`.
            (r"^dampening\s*$",                          "dampening"),
            # Interface-level NAT, distinct from the top-level
            # `ip nat inside source list ...` rule that _h_ip_nat handles.
            (r"^ip nat\s+(inside|outside)\s*$",           "ip_nat"),
        )
        for pattern, key in patterns:
            match = re.match(pattern, text)
            if match:
                value = match.group(1) if match.groups() else True
                if key in ("helper_addresses", "ipv6", "switchport", "ipv6_nd",
                           "vrrp", "dhcpv6_relay", "ospf", "ospfv3", "ripng",
                           "ip_nat", "hold_queue"):
                    entry.setdefault(key, []).append(value)
                else:
                    entry[key] = value
                return True
        return False

    # ── routing ─────────────────────────────────────────────────────────────

    def _routing_block(self, block, key: str, extra: dict = None) -> dict:
        proto = {"raw": [], **(extra or {})}
        for child in block.children:
            proto["raw"].append(ifnames.canonicalise_line(child.strip()))
        return proto

    # OSPF, OSPFv3, RIP and RIPng go through their feature packs (K7, docs/FEATURE_PACKS.md):
    # a line becomes a structured field only when this dialect's partial renders the field
    # back as exactly that line; every other line stays where it always was, verbatim and in
    # order (`settings` and `networks`, or `raw`).

    def _h_ospf(self, block, out, m):
        from modules.nsot.features import ospf as pack
        lines = self._routing_block(block, "ospf")["raw"]
        # C1356: `router ospf <n> vrf <name>` keeps its VRF; read as process <n> alone, the
        # render wrote the process into the global table.
        vrf = {"vrf": m.group(2)} if m.group(2) else {}
        entry = {"process": m.group(1), **vrf,
                 **pack.claim_process(lines, "ipv4", self.platform)}
        out["routing"].setdefault("ospf", []).append(entry)

    def _h_ospfv3(self, block, out, m):
        from modules.nsot.features import ospf as pack
        lines = self._routing_block(block, "ospfv3")["raw"]
        entry = {"process": m.group(1), **pack.claim_process(lines, "ipv6", self.platform)}
        out["routing"].setdefault("ospfv3", []).append(entry)

    def _h_rip(self, block, out, m):
        from modules.nsot.features import rip as pack
        lines = self._routing_block(block, "rip")["raw"]
        out["routing"]["rip"] = pack.claim_rip(lines, self.platform)

    def _h_ripng(self, block, out, m):
        from modules.nsot.features import rip as pack
        lines = self._routing_block(block, "ripng")["raw"]
        entry = {"name": m.group(1), **pack.claim_ripng(lines, self.platform)}
        out["routing"].setdefault("ripng", []).append(entry)

    # ── the DHCP server (Lab 9 A4, `features/dhcp.py`) ──────────────────────
    # `dhcp_server` appears only when the config holds a line the pack models, so no parse of
    # a config without one gains a key. A shape it does not reproduce (a VRF's excluded range,
    # a pool with a submode, a second block for one pool name) stays in `unmodeled`, whole.

    def _h_dhcp_excluded(self, block, out, m):
        from modules.nsot.features import dhcp as pack
        entry = None if block.children else pack.claim_excluded(m.group(1), self.platform)
        if entry is None:
            return False
        out.setdefault("dhcp_server", {"excluded": [], "pools": []})["excluded"].append(entry)

    def _h_dhcp_pool(self, block, out, m):
        from modules.nsot.features import dhcp as pack
        held = (out.get("dhcp_server") or {}).get("pools") or []
        if any(p["name"] == m.group(1) for p in held):
            return False
        entry = pack.claim_pool(m.group(1), block.children, self.platform)
        if entry is None:
            return False
        out.setdefault("dhcp_server", {"excluded": [], "pools": []})["pools"].append(entry)

    #: Structure, not configuration: the template re-emits it around a family.
    #: Keeping it as a setting is what let the families become decoration.
    AF_TERMINATOR = "exit-address-family"

    def _h_bgp(self, block, out, m):
        """BGP, with **address-family membership preserved**.

        The previous version ran every child through ``child.strip()`` and one
        flat ``_split_routing``, which put ``network 8.8.8.8 mask …`` (an
        ``address-family ipv4`` statement) and ``network 2001:DB8::/32`` (an
        ``address-family ipv6`` one) in the same list, and left the
        ``address-family`` headers in ``settings`` as ordinary text. The
        template then emitted every network and activation at the top level of
        ``router bgp``.

        Nothing caught it because the round-trip comparison flattened both
        sides symmetrically — it scored 100% — while ``merge_commands()``, which
        *is* depth-aware, would have sent an IPv6 prefix outside
        ``address-family ipv6``.
        """
        from modules.nsot import sections as _sec

        entry = {"asn": m.group(1)}
        families, order = {}, []

        def _norm(line):
            return ifnames.canonicalise_line(line.strip())

        globals_, per_family = [], {}
        for line, chain in _sec.chains(block.children, norm=_norm):
            if line == self.AF_TERMINATOR:
                continue
            parent = chain[-1] if chain else ""
            if parent.startswith("address-family "):
                per_family.setdefault(parent, []).append(line)
            elif line.startswith("address-family "):
                if line not in families:
                    families[line] = True
                    order.append(line)
            else:
                globals_.append(line)

        entry.update(self._split_routing(globals_, network_key="network",
                                         neighbor_key="neighbor"))
        entry["address_families"] = [
            {"afi": header.split(" ", 1)[1],
             **self._split_routing(per_family.get(header, []),
                                   network_key="network",
                                   neighbor_key="neighbor")}
            for header in order]
        out["routing"]["bgp"] = entry

    @staticmethod
    def _split_routing(raw: list, network_key: str = "", neighbor_key: str = "") -> dict:
        """Separate order-insensitive statements from the rest.

        BGP neighbors and OSPF/RIP networks are order-insensitive; everything
        else in a routing block stays in document order.

        The caller pops ``raw`` rather than keeping it alongside the split
        lists. Keeping both would store document order that the template does
        not reproduce (it emits settings then networks), so a second extraction
        would yield different YAML and the fixed-point property would fail.
        """
        result = {"networks": [], "neighbors": [], "settings": []}
        for line in raw:
            if network_key and line.startswith(f"{network_key} "):
                result["networks"].append(line)
            elif neighbor_key and line.startswith(f"{neighbor_key} "):
                result["neighbors"].append(line)
            else:
                result["settings"].append(line)
        return result
