"""modules/dhcp_reservations.py — SOURCE OF TRUTH › DHCP › Reservations: add, change and remove a
reservation (C529 step 2; board B, `DhcpReserve.dc.html`, approved 2026-10-06; compared in
docs/fidelity/dhcp-reserve.md).

Each operation is preview → confirm by hash as a verified person → apply → read back → record:

- **The file.** A subnet's reservations live in Mercury's own file for that subnet,
  `<Kea's config folder>/nmas/reservations-<id>.json` (`reservations6-<id>.json` for IPv6), which
  Kea's configuration pulls in with `"reservations": <?include "<file>"?>` (the ZTP writer's
  shape, P.6 D1: a reservation sent only by `config-set` is gone at Kea's next restart, C49).
  Kea's main configuration is root's; the one-time host step
  (`scripts/host-steps/c529-step2-reservation-files.sh`) gives each subnet its file. A subnet
  whose configuration does not take its reservations from Mercury's file is refused, naming
  the file and the step. ZTP's subnet is onboarding's (`modules/nsot/ztp.py`), refused here.
- **Every reservation Kea holds** is read for each check and each read-back: a subnet's own,
  those of subnets inside shared networks, and the global ones; a hosts database (whose
  reservations `config-get` does not list, and Kea 2.4.1 here has no host-commands hook to ask)
  refuses the operation, since a conflict there could not be seen.
- **Stranded:** a reservation whose address its subnet does not contain (or, a global one, no
  subnet contains) is one Kea can never give. The preview names any that exist, and a write
  that would leave one is refused.
- **The apply** holds the subnet file's lock across processes from its read to its read-back
  (`ztp.fragment_lock`, CONCURRENCY_AUDIT R22), plans again and compares the hash, tests the
  candidate with `kea-dhcp4 -t` / `kea-dhcp6 -t` on a copy of the running configuration that
  includes it (the live file untouched until it passes), swaps it in, `config-reload`s, and
  reads back every reservation: exactly the one change, nothing else moved. A difference
  restores the previous file and reloads, and says so.
- **The record:** `dhcp/reservations.yml` in the network's repository, every reservation in
  Mercury's subnet files, committed as the verified person with their reason.
"""

import hashlib
import ipaddress
import json
import logging
from modules import words as W
import os
import re
from modules import filestore

log = logging.getLogger(__name__)

FAMILY = {
    "IPv4": {"svc": "dhcp4", "root": "Dhcp4", "sub": "subnet4", "leases": "lease4-get-all",
             "program": "kea-dhcp4", "file": "reservations-{id}.json",
             "setting": "kea_dhcp4_config", "default": "/etc/kea/kea-dhcp4.conf"},
    "IPv6": {"svc": "dhcp6", "root": "Dhcp6", "sub": "subnet6", "leases": "lease6-get-all",
             "program": "kea-dhcp6", "file": "reservations6-{id}.json",
             "setting": "kea_dhcp6_config", "default": "/etc/kea/kea-dhcp6.conf"},
}
#: How a reservation names its client, in board B's order; one Kea does not match on
#: (`host-reservation-identifiers`) is not offered.
OFFERED = {"IPv4": ("hw-address", "duid", "client-id"), "IPv6": ("duid", "hw-address")}
WORDS = {"hw-address": "MAC", "duid": "DUID", "client-id": "client-id",
         "circuit-id": "circuit-id", "flex-id": "flex-id"}
OPS = ("add", "edit", "remove")
#: The apply's steps, in order, as the manual names them (docs/manual/how-it-works/
#: dhcp-reservation.md; tests/test_manual.py holds the page to them).
STEPS = (
    ("plan", "Plan again", "the subnet file's lock taken; Kea and Mercury's file read again, "
                           "and the hash compared with the preview's"),
    ("test", "Kea's own check", "the candidate file tested with kea-dhcp4 -t or kea-dhcp6 -t "
                                "on a copy of the running configuration that includes it"),
    ("write", "Write", "Mercury's file for the subnet replaced by the tested candidate"),
    ("reload", "Reload", "config-reload through Kea's API; a failure restores the file"),
    ("read-back", "Read back", "every reservation Kea holds read again: exactly the change, "
                               "nothing else moved; a difference restores the file"),
    ("record", "Record", "dhcp/reservations.yml committed as you, with your reason"),
)
RECORD = "dhcp/reservations.yml"
_HEX = re.compile(r"^[0-9a-f]{2}(:[0-9a-f]{2})+$")


class Refused(Exception):
    pass


class NothingToChange(Refused):
    """An Edit whose values the reservation already holds (C1209): nothing to confirm, and
    nothing wrong, so its preview is drawn plain, never red."""


# ---------------------------------------------------------------------------- where things are

def main_config(list_name: str, family: str) -> str:
    from modules.list_settings import value
    f = FAMILY[family]
    return value(list_name, f["setting"], f["default"]) or f["default"]


def fragment(main: str, family: str, subnet_id) -> str:
    """Mercury's file for one subnet's reservations, beside Kea's configuration."""
    return os.path.join(os.path.dirname(main), "nmas", FAMILY[family]["file"].format(id=subnet_id))


def directive(path: str) -> str:
    return f'<?include "{path}"?>'


# ---------------------------------------------------------------------------- the host step

def subnet_files(main_text: str, main: str, family: str, ids: list) -> dict:
    """The one-time host step's plan for one family: ``{"add": [ids], "have": [ids],
    "refused": str, "candidate": text}``. Each subnet in *ids* (Kea's own, from `config-get`)
    whose block has no ``"reservations"`` key gets ``"reservations": <?include "<its file>"?>,``
    on the line after its ``"id": N,``; one that already takes them from Mercury's file is kept;
    one whose block lists reservations of its own is refused (moving those is the subnet move,
    C529 step 5), as is an id line that is not found exactly once. Text in, text out: Kea's file
    keeps its comments and layout."""
    lines = main_text.splitlines(keepends=True)
    at = {}
    for n, line in enumerate(lines):
        m = re.match(r'^(\s*)"id"\s*:\s*(\d+)\s*,\s*$', line)
        if m:
            at.setdefault(int(m.group(2)), []).append((n, m.group(1)))
    out = {"add": [], "have": [], "refused": "", "candidate": main_text}
    starts = sorted(n for v in at.values() for n, _i in v)
    inserts = {}
    for sid in sorted(ids):
        path = fragment(main, family, sid)
        hits = at.get(sid) or []
        if len(hits) != 1:
            out["refused"] = (f"subnet {sid}'s `\"id\": {sid},` line is found {len(hits)} times "
                              f"in {main}; expected once, on a line of its own")
            return out
        n, indent = hits[0]
        end = next((s for s in starts if s > n), len(lines))
        block = "".join(lines[n:end])
        if directive(path) in block:
            out["have"].append(sid)
            continue
        if '"reservations"' in block:
            out["refused"] = (f"subnet {sid} lists reservations in {main} itself; moving them "
                              "into Mercury's file is the subnet move, not this "
                              "step")
            return out
        inserts[n] = f'{indent}"reservations": {directive(path)},\n'
        out["add"].append(sid)
    out["candidate"] = "".join(line + inserts.get(n, "") for n, line in enumerate(lines))
    return out


# ---------------------------------------------------------------------------- what Kea holds

def _arguments(result) -> dict:
    entry = result[0] if isinstance(result, list) and result else result
    return (entry or {}).get("arguments") or {}


def kea_config(kea, family: str) -> dict:
    f = FAMILY[family]
    got = kea.command("config-get", [f["svc"]])
    if not got.get("ok"):
        raise Refused(f"Kea's {f['svc']} could not be asked for its configuration: "
                      f"{got.get('error')}")
    config = _arguments(got.get("result")).get(f["root"])
    if not isinstance(config, dict):
        raise Refused(f"Kea's {f['svc']} answered config-get with no {f['root']} configuration")
    return config


def kea_leases(kea, family: str) -> list:
    """Every lease, or a refusal: an unreadable lease list is "cannot check", never "free"."""
    f = FAMILY[family]
    got = kea.command(f["leases"], [f["svc"]])
    if not got.get("ok"):
        raise Refused(f"Kea's leases could not be read ({f['leases']}: {got.get('error')}), so "
                      "whether the address is free cannot be checked")
    return list(_arguments(got.get("result")).get("leases") or [])


def _subnets(config: dict, family: str) -> list:
    """``[(subnet, shared network name or "")]``: every subnet, those in shared networks too."""
    sub = FAMILY[family]["sub"]
    out = [(s, "") for s in config.get(sub) or []]
    for net in config.get("shared-networks") or []:
        out += [(s, net.get("name", "")) for s in net.get(sub) or []]
    return out


def identity(entry: dict, family: str) -> tuple:
    """``(key, value)``: how *entry* (a reservation or a lease) names its client, the way Kea
    keys it, its value in one spelling."""
    keys = OFFERED[family] + tuple(k for k in WORDS if k not in OFFERED[family])
    for key in keys:
        if entry.get(key):
            return key, norm(entry[key])
    return "", ""


def norm(value: str) -> str:
    return (value or "").strip().lower().replace("-", ":")


def addresses(entry: dict) -> list:
    return ([entry["ip-address"]] if entry.get("ip-address") else []) + \
        list(entry.get("ip-addresses") or [])


def every_reservation(config: dict, family: str) -> list:
    """Every reservation Kea's configuration holds: ``[{where, subnet_id, prefix, key, identity,
    addresses, prefixes, hostname}]``, a subnet's own, a shared network's subnets', and the
    global ones (``prefixes``: the delegated prefixes a DHCPv6 reservation names, C2090)."""
    out = []
    for s, net in _subnets(config, family):
        where = (f"shared network {net}, " if net else "") + f"subnet {s.get('id')}"
        for r in s.get("reservations") or []:
            key, ident = identity(r, family)
            out.append({"where": where, "subnet_id": s.get("id"), "prefix": s.get("subnet", ""),
                        "key": key, "identity": ident, "addresses": addresses(r),
                        "prefixes": list(r.get("prefixes") or []),
                        "hostname": r.get("hostname", "")})
    for r in config.get("reservations") or []:
        key, ident = identity(r, family)
        out.append({"where": "global", "subnet_id": None, "prefix": "", "key": key,
                    "identity": ident, "addresses": addresses(r),
                    "prefixes": list(r.get("prefixes") or []),
                    "hostname": r.get("hostname", "")})
    return out


def host_databases(config: dict) -> list:
    from modules.readers.dhcp import held_elsewhere
    return held_elsewhere(config)


def _in(address: str, prefix: str) -> bool:
    try:
        return ipaddress.ip_address(address) in ipaddress.ip_network(prefix, strict=False)
    except ValueError:
        return False


def stranded(config: dict, family: str) -> list:
    """The reservations Kea can never give: an address its subnet does not contain, or a global
    one no subnet contains; each in words naming the reservation and its address."""
    prefixes = [s.get("subnet", "") for s, _n in _subnets(config, family)]
    out = []
    for r in every_reservation(config, family):
        for a in r["addresses"]:
            home = [r["prefix"]] if r["subnet_id"] is not None else prefixes
            if not any(_in(a, p) for p in home):
                out.append(f"{r['where']}: {WORDS.get(r['key'], r['key'])} {r['identity']} -> "
                           f"{a}, which " + (f"its subnet {r['prefix']} does not contain"
                                             if r["prefix"] else "no subnet contains"))
    return out


def _pool_holds(subnet: dict, address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    for p in subnet.get("pools") or []:
        text = str(p.get("pool", "")).replace(" ", "")
        try:
            if "-" in text:
                lo, hi = (ipaddress.ip_address(x) for x in text.split("-", 1))
                if lo <= ip <= hi:
                    return True
            elif ip in ipaddress.ip_network(text, strict=False):
                return True
        except ValueError:
            continue
    return False


def _lease_ends(lease: dict) -> str:
    import time
    cltt, valid = lease.get("cltt"), lease.get("valid-lft")
    if isinstance(cltt, int) and isinstance(valid, int):
        # The instant (C3290): the preview and a refusal draw it through `times`.
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(cltt + valid))
    return "an unknown time"


# ---------------------------------------------------------------------------- the ask

ASKS = ("op", "family", "subnet", "key", "identity", "address", "hostname", "was")


def owner_refusal(network: str) -> str:
    """``""`` when *network* owns the Kea a reservation here would write; otherwise the refusal,
    naming both networks (C1181, the operator's design 2026-10-17: a Kea has one owning
    network, where it is set; a network inheriting it changes nothing in it). The one home of
    the comparison: the DHCP page's preview and confirm (`routes.dhcp_v2._not_owner`) and the
    plan engine's reservation ask it, before Kea or any file is read."""
    from modules import list_settings as L

    try:
        owner, why = L.kea_owner(network)
    except L.ListSettingsUnreadable as exc:
        return (f"whose Kea {network}'s DHCP page shows could not be read ({exc}), so the "
                "change could not be recorded in its owner's repository. Nothing was written")
    if L.same_network(owner, network):
        return ""
    return (f"{network} uses {owner}'s Kea ({why}): a change to it is made on {owner}'s DHCP "
            f"page and recorded in {owner}'s repository, never from {network}'s. Nothing was "
            "written")


def ask(values) -> dict:
    """The operation as the form sends it: op, family, subnet, how the client is named and its
    value, the address and hostname; ``was`` names the reservation an edit or a removal acts
    on (``<key>=<identity>``)."""
    s = {k: (values.get(k) or "").strip() for k in ASKS}
    # The form's subnet picker sends both at once (`IPv4:20`): ids repeat across the families.
    where = (values.get("where") or "").strip()
    if where and ":" in where:
        s["family"], s["subnet"] = (x.strip() for x in where.split(":", 1))
    s["identity"] = norm(s["identity"])
    s["address"] = s["address"].lower() if ":" in s["address"] else s["address"]
    return s


def _entry(family: str, key: str, ident: str, address: str, hostname: str, keep: dict = None):
    """The reservation as Mercury's file holds it; an edited one keeps its other keys (options,
    classes), which the form does not show."""
    entry = {k: v for k, v in (keep or {}).items()
             if k not in WORDS and k not in ("ip-address", "ip-addresses", "hostname")}
    entry[key] = ident
    if family == "IPv4":
        entry["ip-address"] = address
    else:
        entry["ip-addresses"] = [address]
    if hostname:
        entry["hostname"] = hostname
    return entry


#: Kea's option names for a client's resolvers, IPv4's and IPv6's.
DNS_OPTIONS = ("domain-name-servers", "dns-servers")


def kept_words(entry: dict) -> list:
    """What a reservation holds beyond the form's fields, in words, one item each: its DNS
    servers, each other option by name and data, its classes, and any other key by name
    (C1209). An edit keeps them all (`_entry`)."""
    out = []
    for k, v in (entry or {}).items():
        if k in WORDS or k in ("ip-address", "ip-addresses", "hostname"):
            continue
        if k == "option-data" and isinstance(v, list):
            for o in v:
                if not isinstance(o, dict):
                    continue
                name, data = str(o.get("name") or o.get("code") or "?"), str(o.get("data", ""))
                out.append(f"DNS servers {data}" if name in DNS_OPTIONS
                           else f"option {name} {data}".rstrip())
        elif k == "client-classes" and isinstance(v, list):
            out.append("classes " + ", ".join(str(c) for c in v))
        else:
            out.append(str(k))
    return out


def _read_file(path: str) -> tuple:
    """``(entries, text)`` of Mercury's file for a subnet. Refuses an absent or unreadable one."""
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        value = json.loads(text)
    except FileNotFoundError:
        raise Refused(f"Mercury's file for this subnet, {path}, does not exist: the one-time "
                      "host step (scripts/host-steps/c529-step2-reservation-files.sh) creates "
                      "it") from None
    except (OSError, ValueError) as exc:
        raise Refused(f"{path} could not be read ({exc}); nothing is written over a file that "
                      "cannot be read") from None
    if not isinstance(value, list):
        raise Refused(f"{path} is not a list of reservations")
    return value, text


def _version(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:7]


# ---------------------------------------------------------------------------- the plan

def plan(list_name: str, values, kea=None, main_text=None) -> dict:
    """What board B's preview draws: ``{ok, refused, op, family, subnet_id, prefix, title,
    change: [(sign, text)], checks: [(state, text)], not_done: [str], before, after, path,
    version, hash}``. A read: Kea is asked, Mercury's file is read; nothing is written."""
    s = ask(values)
    p = {"ok": False, "refused": "", "ask": s, "op": s["op"], "family": s["family"],
         "subnet_id": None, "prefix": "", "title": "", "change": [], "checks": [],
         "not_done": [], "before": None, "after": None, "path": "", "version": "", "hash": "",
         "stranded": [], "subject": ""}
    try:
        _plan(list_name, s, p, kea, main_text)
    except Refused as exc:
        p["refused"] = str(exc)
        p["unchanged"] = isinstance(exc, NothingToChange)
        return p
    p["hash"] = hashlib.sha256(json.dumps(
        {k: p[k] for k in ("op", "family", "subnet_id", "before", "after", "version")},
        sort_keys=True).encode("utf-8")).hexdigest()
    p["ok"] = True
    return p


def _plan(list_name, s, p, kea, main_text) -> None:
    if s["op"] not in OPS:
        raise Refused(f"{s['op']!r} is not one of {', '.join(OPS)}")
    if s["family"] not in FAMILY:
        raise Refused(f"{s['family']!r} is not IPv4 or IPv6")
    family, f = s["family"], FAMILY[s["family"]]
    try:
        sid = int(s["subnet"])
    except ValueError:
        raise Refused(f"{s['subnet']!r} is not a subnet id") from None
    if kea is None:
        from modules.integrations.kea import KeaIntegration
        kea = KeaIntegration(list_name=list_name)
    if not kea.is_configured():
        from modules.installation_settings import settings_place
        raise Refused(f"Kea is not configured for this network ({settings_place('kea', 'Kea')})")
    config = kea_config(kea, family)
    found = [(sub, net) for sub, net in _subnets(config, family) if sub.get("id") == sid]
    if len(found) != 1:
        raise Refused(f"Kea's {f['svc']} has {len(found)} subnets with id {sid}; expected one")
    subnet, net = found[0]
    p.update(subnet_id=sid, prefix=subnet.get("subnet", ""))
    where = (f"shared network {net}, " if net else "") + f"subnet {sid} ({p['prefix']})"
    dbs = host_databases(config)
    if dbs:
        raise Refused(f"Kea keeps reservations in {', '.join(dbs)}, which its configuration "
                      "does not list and this Kea cannot be asked for, so a conflict there "
                      "could not be checked; nothing is written")
    main = main_config(list_name, family)
    path = fragment(main, family, sid)
    p["path"] = path
    if family == "IPv4" and _ztp_fragment(list_name) and \
            os.path.abspath(path) == os.path.abspath(_ztp_fragment(list_name)):
        raise Refused(f"subnet {sid} is ZTP's: its reservations are onboarding's (Devices › Add "
                      "device), written by onboarding's own writer")
    from modules.nsot import ztp_relayed
    if family == "IPv4" and ztp_relayed.declared(subnet):
        # C1346: a relayed ZTP subnet's file has one owner, ZTP's writer.
        raise Refused(f"subnet {sid} ({p['prefix']}) is a relayed ZTP subnet: its reservations "
                      "file is onboarding's (Devices › Add device, ZTP), written by "
                      "onboarding's own writer")
    if main_text is None:
        try:
            with open(main, encoding="utf-8") as fh:
                main_text = fh.read()
        except OSError as exc:
            raise Refused(f"Kea's configuration {main} could not be read on this host ({exc}); "
                          "Mercury writes reservations only where Kea's files are") from None
    # Asked of the shape Kea's files have now (C701): before C529 step 5's move, the subnet's
    # block in Kea's own file; after it, the subnet in Mercury's subnet file. Looking for the
    # include in Kea's own file alone refused every reservation once the subnets had moved.
    from modules import dhcp_subnets
    took = dhcp_subnets.reservation_files(main_text, main, family, [sid])
    if took["refused"] or sid not in took["have"]:
        where = dhcp_subnets.subnets_file(main, family) if took.get("moved") else main
        raise Refused(f"Kea's configuration ({where}) does not take subnet {sid}'s reservations "
                      f"from Mercury's file {path}: " + (
                          took["refused"] or "the one-time host step "
                          "(scripts/host-steps/c529-step2-reservation-files.sh) has not run "
                          "for it"))
    mine, text = _read_file(path)
    p["version"] = _version(text)
    held = every_reservation(config, family)
    leases = kea_leases(kea, family)
    p["stranded"] = stranded(config, family)

    before = None
    if s["op"] in ("edit", "remove"):
        wkey, _, wid = s["was"].partition("=")
        wid = norm(wid)
        hits = [e for e in mine if identity(e, family) == (wkey, wid)]
        if len(hits) != 1:
            elsewhere = [r for r in held if (r["key"], r["identity"]) == (wkey, wid)]
            raise Refused(
                f"{WORDS.get(wkey, wkey)} {wid} has {len(hits)} reservations in Mercury's file "
                f"for subnet {sid}" + (f"; Kea holds it in {elsewhere[0]['where']}, which "
                                       "Mercury did not write and does not change"
                                       if elsewhere and not hits else ""))
        before = hits[0]
    p["before"] = before
    name = (before or {}).get("hostname") or s["hostname"] or s["identity"] or "?"

    if s["op"] == "remove":
        after = None
        a0 = addresses(before)[0] if addresses(before) else "?"
        p["title"] = f"Remove the reservation for {name} on {p['prefix']}"
        p["change"] = [("-", f"reservation {name}: {before and identity(before, family)[0]} "
                             f"{identity(before, family)[1]}, address {a0}")]
        holder = next((l for l in leases if l.get("ip-address") == a0), None)
        if holder:
            p["not_done"].append(
                f"{name} keeps {a0} until its lease ends ({_lease_ends(holder)}). Kea will not "
                "give the address to another client before then. After it, it may be given "
                f"any address in the pool, and another client may be given {a0}.")
        else:
            p["not_done"].append(f"{a0} is leased to no one now: after this, Kea may give it to "
                                 "any client when it is in a pool.")
        p["not_done"].append(f"The reservation stays in the repository's history ({RECORD}); "
                             "adding it back is one Add.")
        p["subject"] = f"dhcp: {name}'s reservation on {p['prefix']} removed (was {a0})"
    else:
        key, ident, address = s["key"], s["identity"], s["address"]
        offered = [k for k in OFFERED[family] if k in (config.get("host-reservation-identifiers")
                                                        or OFFERED[family])]
        if key not in offered:
            raise Refused(f"Kea's {f['svc']} reserves by {', '.join(WORDS[k] for k in offered)}; "
                          f"{key!r} is not one of them")
        if not _HEX.match(ident) or (key == "hw-address" and len(ident) != 17):
            raise Refused(f"{ident!r} is not a {WORDS[key]} (hex bytes separated by colons"
                          + (", six of them" if key == "hw-address" else "") + ")")
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            raise Refused(f"{address!r} is not an address") from None
        if ip.version != (4 if family == "IPv4" else 6):
            raise Refused(f"{address} is not an {family} address")
        if s["hostname"] and not re.match(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,62})$", s["hostname"]):
            raise Refused(f"{s['hostname']!r} is not a hostname (letters, digits, dots and "
                          "hyphens)")
        after = _entry(family, key, ident, address, s["hostname"] or
                       (before or {}).get("hostname", ""), keep=before)
        if not _in(address, p["prefix"]):
            raise Refused(f"{address} is not inside {where}: it would be stranded, a "
                          "reservation Kea can never give")
        if _pool_holds(subnet, address):
            p["checks"].append(("pass", f"{address} is inside {p['prefix']} and inside its pool, "
                                        "so no other client may be given it while reserved"))
        else:
            p["checks"].append(("pass", f"{address} is inside {p['prefix']} and outside its "
                                        "pools: only this client is ever given it"))
        others = [r for r in held if r["subnet_id"] == sid and
                  (r["key"], r["identity"]) != identity(before or {}, family) and
                  ((r["key"], r["identity"]) == (key, ident) or address in r["addresses"])]
        if others:
            o = others[0]
            raise Refused(f"Not reserved: {where} already holds a reservation for "
                          f"{WORDS.get(o['key'], o['key'])} {o['identity']} -> "
                          f"{', '.join(o['addresses'])}" + (f" ({o['hostname']})"
                                                            if o["hostname"] else "")
                          + f"; asked: {WORDS[key]} {ident} -> {address}")
        p["checks"].append(("pass", f"No other reservation in subnet {sid} names {ident} or "
                                    f"{address}"))
        elsewhere = [r for r in held if r["subnet_id"] != sid and (r["key"], r["identity"]) ==
                     (key, ident)]
        for r in elsewhere:
            p["checks"].append(("note", f"{WORDS[key]} {ident} is also reserved in {r['where']} "
                                        f"({', '.join(r['addresses'])}); Kea gives it each "
                                        "subnet's own"))
        holder = next((l for l in leases if l.get("ip-address") == address and
                       l.get("subnet-id") == sid), None)
        old = identity(before or {}, family)
        if holder and before is not None and norm(holder.get(old[0], "")) == old[1] and \
                norm(holder.get(key, "")) != ident:
            p["checks"].append(("note", f"{address} is leased to this reservation's old "
                                        f"{WORDS.get(old[0], old[0])} {old[1]} until "
                                        f"{_lease_ends(holder)}; that lease ends then, and the "
                                        "new identity is given the address at its next request"))
            holder = None
            p["_old_lease"] = True
        if holder and norm(holder.get(key, "")) != ident:
            hk, hv = identity(holder, family)
            raise Refused(f"Not reserved: {address} is leased to another client. Asked: reserve "
                          f"{address} for {WORDS[key]} {ident}" + (f" ({s['hostname']})" if
                                                                  s["hostname"] else "")
                          + f". Kea's leases say {address} is leased to {WORDS.get(hk, hk)} "
                          f"{hv}" + (f" (hostname {holder.get('hostname')})"
                                     if holder.get("hostname") else "")
                          + f" until {_lease_ends(holder)}. Read just now. Pick a free "
                          "address, or end that lease first.")
        if not p.pop("_old_lease", False):
            p["checks"].append(("pass", f"{address} is leased only to this client now" if holder
                                else f"{address} is leased to no one now"))
        # C2095: an address reservation moves the client's address, never a prefix delegated
        # to it, so a delegated prefix it holds is not said to be given up.
        from modules.dhcp_leases import delegated_len

        mine_leases = [l for l in leases if norm(l.get(key, "")) == ident and
                       l.get("subnet-id") == sid and l.get("ip-address") != address
                       and delegated_len(l) is None]
        for l in mine_leases:
            p["not_done"].append(
                f"{name} keeps {l.get('ip-address')} until it asks again (its lease ends "
                f"{_lease_ends(l)}); it takes {address} at its next request. A reservation does "
                "not end other leases; to move it now, release and renew on the client.")
        if s["op"] == "edit":
            bk, bv = identity(before, family)
            p["title"] = f"Edit the reservation for {name} on {p['prefix']}"
            if (bk, bv) != (key, ident):
                p["change"].append(("-", f"{bk} {bv}"))
                p["change"].append(("+", f"{key} {ident}"))
            if addresses(before) != [address]:
                p["change"].append(("-", f"address {', '.join(addresses(before))}"))
                p["change"].append(("+", f"address {address}"))
            if (before.get("hostname") or "") != (after.get("hostname") or ""):
                p["change"].append(("-", f"hostname {before.get('hostname') or '(none)'}"))
                p["change"].append(("+", f"hostname {after.get('hostname') or '(none)'}"))
            if not p["change"]:
                raise NothingToChange("Nothing to change: the reservation already holds "
                                      "these values")
            # C1209: what the reservation holds beyond the form's fields (its DNS servers,
            # other options, classes) is kept as it is, and said, never drawn blank.
            kept = kept_words(before)
            if kept:
                p["not_done"].append("Kept as the reservation holds them (this form does not "
                                     "change them): " + "; ".join(kept))
            p["subject"] = (f"dhcp: {name} reserved by {WORDS[key]} {ident} -> {address}"
                            + (f" (was {bv})" if bv != ident else ""))
        else:
            p["title"] = f"Reserve an address on {p['prefix']}"
            p["change"].append(("+", f"reservation {name}: {key} {ident}, address "
                                     f"{address}"))
            p["subject"] = f"dhcp: {name} reserved {address} by {WORDS[key]} {ident}"
        p["after"] = after
    p["checks"].append(("apply", f"The candidate file passes Kea's own check ({f['program']} -t "
                                 "on a copy of the running configuration that includes it), run "
                                 "when you confirm; the live file is untouched until then"))
    p["checks"].append(("pass", f"Mercury's file for subnet {sid} is the version this preview "
                                f"read ({p['version']}); if it moved, nothing is written"))
    p["checks"].append(("note" if p["stranded"] else "pass",
                        "Stranded now: " + "; ".join(p["stranded"]) if p["stranded"] else
                        "No reservation Kea holds is stranded (subnets, shared networks and "
                        "global; no hosts database)"))


def _ztp_fragment(list_name: str) -> str:
    from modules.list_settings import value
    return value(list_name, "kea_ztp_fragment", "") or ""


# ---------------------------------------------------------------------------- the apply

def apply(list_name: str, values, confirmed_hash: str, *, actor: str, reason: str, kea=None,
          run_test=None, main_text=None, record=None, trailers=()) -> dict:
    """``{ok, error, outcome, read_back, rolled_back, commit, plan}``. Holds the subnet file's
    lock from its read to its read-back; plans again and refuses unless the hash matches."""
    from modules.nsot import ztp

    out = {"ok": False, "error": "", "outcome": "", "read_back": "", "rolled_back": "",
           "commit": "", "plan": None}
    if not (reason or "").strip():
        out["error"] = "a reason is recorded with every reservation change; none was given"
        return out
    s = ask(values)
    if s["family"] not in FAMILY:
        out["error"] = f"{s['family']!r} is not IPv4 or IPv6"
        return out
    if kea is None:
        from modules.integrations.kea import KeaIntegration
        kea = KeaIntegration(list_name=list_name)
    family, f = s["family"], FAMILY[s["family"]]
    main = main_config(list_name, family)
    try:
        path = fragment(main, family, int(s["subnet"]))
    except ValueError:
        out["error"] = f"{s['subnet']!r} is not a subnet id"
        return out
    with ztp.fragment_lock(path):
        p = plan(list_name, values, kea=kea, main_text=main_text)
        out["plan"] = p
        if not p["ok"]:
            out["error"] = p["refused"]
            return out
        if p["hash"] != confirmed_hash:
            out["error"] = (f"what the preview showed has changed ({confirmed_hash[:12]} -> "
                            f"{p['hash'][:12]}): Kea or Mercury's file moved since; nothing was "
                            "written. Preview again")
            return out
        before_all = every_reservation(kea_config(kea, family), family)
        mine, previous_text = _read_file(path)
        ident_of = (lambda e: identity(e, family))  # noqa: E731
        candidate = [e for e in mine if p["before"] is None or ident_of(e) != ident_of(p["before"])]
        if p["after"] is not None:
            candidate.append(p["after"])
        candidate_text = json.dumps(candidate, indent=2) + "\n"
        if main_text is None:
            with open(main, encoding="utf-8") as fh:
                main_text = fh.read()
        out["at"] = "test"                       # the step reached: dhcp_page.WRITE_STEPS
        run = run_test or (lambda cfg: ztp._run_kea_test(cfg, f["program"]))   # noqa: SLF001
        ok, detail = ztp._config_test(main_text, path, candidate_text, run)  # noqa: SLF001
        if not ok:
            out["error"] = (f"{f['program']} -t refused the candidate: {detail}. Mercury's file "
                            "was not touched")
            return out
        out["at"] = "write"
        ztp._replace(path, candidate_text)                                   # noqa: SLF001
        out["at"] = "reload"
        reload = kea.command("config-reload", [f["svc"]])
        if not reload.get("ok"):
            ztp._replace(path, previous_text)                                # noqa: SLF001
            again = kea.command("config-reload", [f["svc"]])
            out["rolled_back"] = ("the previous file was restored" + (
                "" if again.get("ok") else f", and ITS reload failed too ({again.get('error')})"))
            out["error"] = f"config-reload failed ({reload.get('error')}): nothing changed in Kea"
            return out
        # READ BACK every reservation Kea holds: exactly the one change, nothing else moved.
        def key_of(r):
            return (r["where"], r["key"], r["identity"], tuple(r["addresses"]))
        out["at"] = "read_back"
        try:
            after_config = kea_config(kea, family)
            after_all = every_reservation(after_config, family)
        except Refused as exc:
            out["error"] = f"written and reloaded, and the read-back failed: {exc}"
            return out
        expected = set(map(key_of, before_all))
        where = next((r["where"] for r in before_all + after_all if r["subnet_id"] ==
                      p["subnet_id"]), f"subnet {p['subnet_id']}")
        if p["before"] is not None:
            bk, bv = identity(p["before"], family)
            expected.discard((where, bk, bv, tuple(addresses(p["before"]))))
        if p["after"] is not None:
            ak, av = identity(p["after"], family)
            expected.add((where, ak, av, tuple(addresses(p["after"]))))
        got = set(map(key_of, after_all))
        if got != expected or stranded(after_config, family) != p["stranded"]:
            missing, extra = sorted(expected - got), sorted(got - expected)
            ztp._replace(path, previous_text)                                # noqa: SLF001
            again = kea.command("config-reload", [f["svc"]])
            out["rolled_back"] = ("Mercury's previous file restored and Kea reloaded" if
                                  again.get("ok") else "Mercury's previous file restored, and "
                                  f"Kea's reload of it FAILED ({again.get('error')})")
            out["unrestored"] = not again.get("ok")
            out["error"] = (f"Kea's running configuration does not hold what was written: "
                            f"expected {missing or 'nothing more'}, but it holds "
                            f"{extra or 'nothing more'}")
            return out
        out["read_back"] = (f"Kea's running configuration now holds {len(got)} "
                            f"{W.counted(family, 'reservation')}, and in {where} exactly the change shown; "
                            "nothing else changed")
        out["outcome"] = {"add": "added", "edit": "changed", "remove": "removed"}[p["op"]]
        out["at"] = "record"
        # A plan's step (C3698): its commit names the run and who asked (`plan_trailers`).
        rec = recorded(record or record_commit, list_name,
                       dict(p, trailers=list(trailers)) if trailers else p, actor=actor,
                       reason=reason)
        out["commit"] = rec.get("commit", "")
        if not rec.get("ok"):
            out["error"] = (f"written to Kea and read back; the record failed: {rec.get('error')}")
            return out
        out["ok"] = True
        return out


def recorded(record, *args, **kwargs) -> dict:
    """The record of a change Kea has already taken: *record*'s answer, or its exception said as
    one that failed, so a full disk never loses what Kea now holds (C4581)."""
    try:
        return record(*args, **kwargs)
    except Exception as exc:                   # noqa: BLE001 - said as the record's failure
        log.exception("dhcp: the record of a change Kea took raised")
        return {"ok": False, "commit": "", "error": f"{type(exc).__name__}: {exc}"}


def kea_unsure(got: dict) -> bool:
    """Whether a writer's not-ok answer leaves what Kea runs unknown: written and the read-back
    unread, or put back and Kea's reload of that failed too (C4581)."""
    return got.get("at") == "read_back" and bool(not got.get("rolled_back")
                                                 or got.get("unrestored"))


#: The trailer a DHCP record carries when the change was made from another network than the
#: Kea's owner (C1181): the page network it was confirmed from.
FROM_TRAILER = "From-Network"


def record_home(list_name: str) -> tuple:
    """``(owner, trailers)``: the network whose repository records a change to *list_name*'s
    Kea (`list_settings.kea_owner`: where Kea is SET, never a network inheriting it), and the
    trailers saying the network the change was made from when that is another (C1181: W4
    walk's eight DHCP commits for the installation's one Kea were recorded in W4 walk's
    repository, and left with it). Raises `list_settings.ListSettingsUnreadable`."""
    from modules.list_settings import kea_owner, same_network

    owner, _why = kea_owner(list_name)
    return owner, ([] if same_network(owner, list_name) else
                   [f"{FROM_TRAILER}: {list_name}"])


def record_repo(list_name: str) -> str:
    """The repository that records *list_name*'s Kea: its owner's (:func:`record_home`)."""
    from modules.config import get_list_data_dir

    return os.path.join(get_list_data_dir(record_home(list_name)[0]), "config_repo")


def commit_in_owner(list_name: str, rel: str, text_for, message: str, *, actor: str,
                    trailers=()) -> dict:
    """THE commit of a record of a change to *list_name*'s Kea, from the DHCP page or from
    ZTP's writer (C1181, C1243): *rel* written with ``text_for(owner)`` in the Kea owner's
    repository (:func:`record_home`) and committed there as *actor* with `Source: dhcp`, a
    `From-Network:` trailer when *list_name* is another network, and published with the owner's
    remote. ``{"ok", "commit", "owner", "error"}``; nothing is committed when the record did not
    change (``commit`` empty, ``ok`` true)."""
    from modules.config import get_list_data_dir
    from modules.filestore import write_atomic
    from modules.list_settings import ListSettingsUnreadable
    from modules.nsot import repo as R

    try:
        owner, extra = record_home(list_name)
    except ListSettingsUnreadable as exc:
        return {"ok": False, "commit": "", "owner": "",
                "error": f"whose Kea this is could not be read: {exc}"}
    repo = os.path.join(get_list_data_dir(owner), "config_repo")
    with R.repo_lock(repo):
        path = os.path.join(repo, rel)
        filestore.make_dirs(os.path.dirname(path))
        write_atomic(path, text_for(owner))
        got = R._commit_paths(owner, [rel], message,                       # noqa: SLF001
                              [f"Actor: {actor}", *extra, *trailers], "dhcp")
    return dict(got, owner=owner)


def record_commit(list_name: str, p: dict, *, actor: str, reason: str) -> dict:
    """Write `dhcp/reservations.yml` (every reservation in Mercury's subnet files, both families)
    and commit it as *actor*, the reason in its body, in the Kea owner's repository
    (:func:`commit_in_owner`)."""
    import yaml

    subject = p.get("subject") or "dhcp: reservation changed"
    return commit_in_owner(
        list_name, RECORD,
        lambda owner: ("# Kea reservations Mercury holds in its subnet files (C529); written on "
                       "each change.\n" + yaml.safe_dump({"reservations": held_by_mercury(owner)},
                                                          sort_keys=False)),
        f"{subject}\n\n{reason.strip()}", actor=actor, trailers=p.get("trailers") or ())


def held_by_mercury(list_name: str) -> list:
    """Every reservation in Mercury's subnet files (ZTP's excluded: onboarding's, the directly
    attached ZTP subnet's fragment and each relayed ZTP subnet's file, C1346), as recorded."""
    from modules.nsot import ztp_relayed

    out = []
    ztp_file = os.path.abspath(_ztp_fragment(list_name)) if _ztp_fragment(list_name) else ""
    relayed, _error = ztp_relayed.declared_in_file(main_config(list_name, "IPv4"))
    ztp_files = {ztp_file} | {os.path.abspath(path) for _sid, _prefix, path in relayed}
    ztp_files.discard("")
    for family, f in FAMILY.items():
        folder = os.path.join(os.path.dirname(main_config(list_name, family)), "nmas")
        pattern = re.compile("^" + re.escape(f["file"]).replace(r"\{id\}", r"(\d+)") + "$")
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in names:
            m = pattern.match(name)
            path = os.path.join(folder, name)
            if not m or (family == "IPv4" and os.path.abspath(path) in ztp_files):
                continue
            try:
                entries, _t = _read_file(path)
            except Refused:
                continue
            for e in entries:
                key, ident = identity(e, family)
                out.append({"family": family, "subnet": int(m.group(1)), "by": WORDS.get(key, key),
                            "identity": ident, "addresses": addresses(e),
                            "hostname": e.get("hostname", "")})
    return out
