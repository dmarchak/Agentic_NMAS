"""What a person has declared to a network's SDN responses: about its hosts (C2010, C2019, C2262)
and which rules AUTO may answer (C2013; PHASE8_PLAN 17.7, items 1 and 4, and the addendum's
approved scanner). Deterministic; no AI; nothing here
is sent to a switch.

**Never targeted** (``never``): an address, or a prefix, whose traffic no response drops or
rate-limits by itself. AUTO never acts on one (`modes.decide`, and again at an unattended
confirm); a person may, only with a typed reason, recorded with the response (`override_refusal`).
Some hosts are never targeted with nothing declared (`never_targets`): each device Mercury manages
on the network, by its management address; each controller; this host; and each service the
network's settings name by address (`SERVICES`: NetBox, Grafana, Prometheus, Loki, Kea, the syslog
collector, NTP). A service set by name is not resolved, so it is declared by a person. On a
network whose
devices are NetBox's, `modules/protected.py` also refuses a flow that covers a protected class,
whoever asks; this list is beside it, and is all a local network has.

**Expected** (``expected``): activity a person says to expect from a source (an approved scanner,
a backup's transfer, a load test), for the rules named, with an owner, a reason and an expiry of
at most `MAX_DAYS` days. While it holds, the loop records each detection the source raises under
those rules, naming the declaration, and classifies and proposes nothing (no AI call). The moment
it ends, by its expiry or a person, a detection still firing is answered as new, through the same
hold a response in force uses (`loop._judge_holds`). Because an expected detection never reaches
the classifier, the declaration is never sent to a provider.

**A rule approved for AUTO** (``auto``, `approve`): the detection rule AUTO may answer, the
highest risk it may take on it, an owner, a reason and an expiry of at most `MAX_DAYS` days. One
in force per rule. **An approval is the rule's review (C2015):** it ends, so the rule is looked at
again at least every `MAX_DAYS` days, and it keeps the rule's record as it stood when it was made
(``record``, `modes.rule_records`: what people dismissed and why, the AI answers refused, the
responses that did not verify, what AUTO did), the same sentence the form draws beside the rule; a
record that cannot be read approves nothing. `modes.decide` asks `not_approved` of each response; with none, AUTO cannot be
turned on.

**It can hide an attack, so it is narrow and seen.** A detection naming any source outside the
declaration is not expected; a declaration has an expiry and cannot be open-ended; SDN ›
Responses draws each with how many detections it has held and the last; every hold is a line in
the loop's log; every declaration and its end are in History.

**The store** (``sdn_declared.jsonl`` in the network's folder): append-only, one line per
declaration and per end, owner-only, under a cross-process lock. Unreadable, AUTO acts on nothing
(`never_of` says so), a person's response on a source asks for the reason, and nothing is
expected: each way the careful one.
"""

import ipaddress
import json
import logging
import os
import secrets
import time
from modules import filestore

log = logging.getLogger(__name__)

FILE_NAME = "sdn_declared.jsonl"
KINDS = ("never", "expected", "auto")
#: The kinds `declare` takes; ``auto`` is `approve`'s.
HOST_KINDS = ("never", "expected")
#: The rules an activity is expected under, each with the detection rules it covers: a flood's
#: rate is watched as High packet rate before the flood rule's hold completes.
EXPECTED_RULES = {"scan": ("scan",), "flood": ("flood", "high_rate")}
RULE_WORDS = {"scan": "Scan", "flood": "Flood"}
#: The longest an activity may be expected before it is declared again.
MAX_DAYS = 90
DAY = 86400
#: The settings naming a service the network relies on, each with what it is.
SERVICES = (("netbox_url", "NetBox"), ("grafana_url", "Grafana"), ("prometheus_url", "Prometheus"),
            ("loki_url", "Loki"), ("kea_url", "Kea"), ("syslog_host", "the syslog collector"),
            ("ntp_servers", "an NTP server"))
#: A hold's ``action`` when a declaration, not a response, holds the detection off.
EXPECTED = "expected"
NEVER_WORDS = "is never targeted on this network"


class DeclaredRefused(ValueError):
    """A declaration refused, in words."""


def _path(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), FILE_NAME)


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def history(network: str) -> dict:
    """Every line, oldest first: ``{"state" ("absent", "ok", "unreadable"), "rows", "error"}``."""
    path = _path(network)
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        with open(path, encoding="utf-8") as fh:
            return {"state": "ok", "error": "",
                    "rows": [json.loads(line) for line in fh if line.strip()]}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{FILE_NAME}: {exc}"}


def rows(network: str, now: float = None) -> dict:
    """The declarations in force at *now*, oldest first: `history`'s shape."""
    now = time.time() if now is None else now
    got = history(network)
    live = {}
    for r in got["rows"]:
        if r.get("kind") in KINDS:
            live[r.get("id")] = r
        elif r.get("kind") == "ended":
            live.pop(r.get("id"), None)
    return dict(got, rows=[r for r in live.values()
                           if not r.get("until_epoch") or now < float(r["until_epoch"])])


def _append(network: str, build, now: float) -> dict:
    """Append what *build* makes of the declarations in force at *now*, under the store's lock."""
    from modules.config import open_secure
    from modules.filestore import PathLock

    path = _path(network)
    filestore.make_dirs(os.path.dirname(path))
    with PathLock(path):
        got = rows(network, now)
        if got["state"] == "unreadable":
            raise DeclaredRefused(f"the declarations cannot be read ({got['error']}), so nothing "
                                  "was changed")
        row = build(got["rows"])
        with open_secure(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    return row


def _block(text):
    """*text*, an address or a prefix (IPv4 or IPv6), as a network; refused in words."""
    text = str(text or "").strip()
    try:
        return ipaddress.ip_network(text, strict=False)
    except ValueError:
        raise DeclaredRefused(f"a host is named by its address or a prefix (192.0.2.10, "
                              f"192.0.2.0/28, 2001:db8::10), not {text!r}") from None


def _shown(block) -> str:
    """A block as a person writes it: a single host without its prefix length."""
    return (str(block.network_address) if block.prefixlen == block.max_prefixlen
            else str(block))


def _verified(actor: str, actor_verified: str, what: str) -> None:
    if not actor or actor_verified in ("", "none"):
        raise DeclaredRefused(f"{what} is declared by a verified person")


def _owned(owner: str, days, now: float, what: str) -> dict:
    """The ``owner``, ``until`` and ``until_epoch`` of *what*, refused without an owner or with
    an end not within `MAX_DAYS` days."""
    owner = " ".join((owner or "").split())
    if not owner:
        raise DeclaredRefused(f"{what} names its owner, whoever to ask about it, and none was "
                              "given")
    try:
        days = float(days)
    except (TypeError, ValueError):
        days = 0.0
    if not 0 < days <= MAX_DAYS:          # a NaN fails both
        raise DeclaredRefused(f"{what} holds for more than 0 and at most {MAX_DAYS} days, then "
                              "is declared again")
    until = now + days * DAY
    return {"owner": owner[:100], "until": _iso(until), "until_epoch": until}


def declare(network: str, kind: str, address, *, actor: str, actor_verified: str, reason: str,
            rules=(), owner: str = "", days=None, now: float = None) -> dict:
    """One declaration on *network*, as *actor* with *reason*. An ``expected`` one also names
    its *rules* (`EXPECTED_RULES`), its *owner* and its length in *days*."""
    now = time.time() if now is None else now
    if not network:
        raise DeclaredRefused("a declaration is for one network, and none was named")
    if kind not in HOST_KINDS:
        raise DeclaredRefused(f"a declaration is {' or '.join(HOST_KINDS)}, not {kind!r}")
    _verified(actor, actor_verified, "a host never targeted" if kind == "never"
              else "expected activity")
    reason = " ".join((reason or "").split())
    if not reason:
        raise DeclaredRefused("a declaration carries a reason, and none was given")
    block = _block(address)
    if block.prefixlen == 0:
        raise DeclaredRefused(f"{block} is every host: name the hosts meant")
    row = {"kind": kind, "id": f"dec-{secrets.token_hex(4)}", "network": network,
           "address": _shown(block), "reason": reason[:300], "by": actor,
           "actor_verified": actor_verified, "at": _iso(now)}
    if kind == "expected":
        rules = list(dict.fromkeys(rules or ()))
        unknown = [r for r in rules if r not in EXPECTED_RULES]
        if unknown or not rules:
            raise DeclaredRefused("expected activity names the rules it is expected under ("
                                  + ", ".join(EXPECTED_RULES) + ")"
                                  + (f", not {unknown[0]!r}" if unknown else ", and none was"))
        row.update(_owned(owner, days, now, "expected activity"), rules=rules)

    def build(live):
        same = next((r for r in live if r["kind"] == kind and r["address"] == row["address"]
                     and set(r.get("rules") or ()) == set(row.get("rules") or ())), None)
        if same:
            raise DeclaredRefused(f"{row['address']} is already declared so by {same['by']} "
                                  f"({same['reason']}): end that one first")
        return row

    return _append(network, build, now)


def approve(network: str, rule: str, *, risk: str, owner: str, days, reason: str, actor: str,
            actor_verified: str, now: float = None) -> dict:
    """Approve *rule* for AUTO on *network* up to *risk* (C2013), as *actor* with *reason*."""
    from modules.sdn import closed_loop, modes

    now = time.time() if now is None else now
    if not network:
        raise DeclaredRefused("an approval is for one network, and none was named")
    _verified(actor, actor_verified, "a rule AUTO may answer")
    if rule not in closed_loop.RULES:
        raise DeclaredRefused(f"the rules AUTO may be approved for are "
                              f"{', '.join(closed_loop.RULES)}, not {rule!r}")
    if risk not in modes.RISKS:
        raise DeclaredRefused(f"the highest risk is {' or '.join(modes.RISKS)}, not {risk!r}")
    reason = " ".join((reason or "").split())
    if not reason:
        raise DeclaredRefused("an approval carries a reason, and none was given")
    seen = modes.rule_records(network, now)
    if seen["state"] == "unreadable":
        raise DeclaredRefused("what the rule did so far cannot be read "
                              f"({seen['error']}), so there is nothing to approve it on")
    earned = modes.agreement_refusal(network, rule)
    if earned:
        raise DeclaredRefused(f"{rule} cannot be approved for AUTO yet: {earned}")
    row = {"kind": "auto", "id": f"dec-{secrets.token_hex(4)}", "network": network, "address": "",
           "record": modes.record_words(seen["rules"].get(rule)),
           "rules": [rule], "risk": risk, "reason": reason[:300], "by": actor,
           "actor_verified": actor_verified, "at": _iso(now),
           **_owned(owner, days, now, "an approval")}

    def build(live):
        same = next((r for r in live if r["kind"] == "auto" and r["rules"] == [rule]), None)
        if same:
            raise DeclaredRefused(f"{rule} is already approved by {same['by']} until "
                                  f"{same['until']}: end that approval first")
        return row

    return _append(network, build, now)


def approvals(network: str, now: float = None) -> dict:
    """The rules approved for AUTO at *now*: `rows`' shape, one row per rule."""
    got = rows(network, now)
    return dict(got, rows=[r for r in got["rows"] if r["kind"] == "auto"])


def not_approved(network: str, rule: str, risk: str, now: float = None) -> str:
    """Why AUTO may not answer *rule* at *risk* on *network*, or "" when a person approved it."""
    from modules.sdn import modes

    got = approvals(network, now)
    if got["state"] == "unreadable":
        return f"which rules AUTO may answer cannot be read ({got['error']})"
    row = next((r for r in got["rows"] if r["rules"] == [rule]), None)
    if row is None:
        return "no one has approved its rule for AUTO"
    if modes.RISKS.index(risk) > modes.RISKS.index(row["risk"]):
        return (f"its risk is {risk}, and {row['by']} approved its rule for AUTO up to "
                f"{row['risk']}")
    return ""


def end(network: str, declaration: str, *, actor: str, actor_verified: str, why: str = "",
        now: float = None) -> dict:
    """End *declaration* now. What it held off and still fires is answered as new at the loop's
    next pass."""
    now = time.time() if now is None else now
    _verified(actor, actor_verified, "the end of a declaration")

    def build(live):
        row = next((r for r in live if r["id"] == declaration), None)
        if row is None:
            raise DeclaredRefused(f"no declaration {declaration!r} is in force on {network}")
        return {"kind": "ended", "id": declaration, "of": row["kind"], "network": network,
                "address": row["address"], "rules": row.get("rules") or [], "by": actor, "actor_verified": actor_verified,
                "at": _iso(now), "why": " ".join((why or "").split())[:300]}

    return _append(network, build, now)


# ───────────────────────────────────────────────────────────────────── never targeted (C2010)

def _literal(text) -> str:
    """The address in a host text or a URL, or "" for a name or nothing."""
    from urllib.parse import urlsplit

    text = str(text or "").strip()
    try:
        if "://" in text:
            text = urlsplit(text).hostname or ""
        return str(ipaddress.ip_address(text.strip("[]")))
    except ValueError:
        return ""


def derived(network: str) -> list:
    """The hosts never targeted with nothing declared: ``[{"address", "why"}]``, each managed
    device's management address, each controller's, this host's and each of `SERVICES`'. Raises
    what reading them raises."""
    from modules import list_settings
    from modules.device import load_saved_devices
    from modules.nsot import listref, removal
    from modules.sdn import connections as C

    out = {}
    for d in load_saved_devices(listref.resolve(network).csv_path):
        address = _literal(d.get("ip"))
        if address:
            out.setdefault(address, f"{d.get('hostname') or 'a device'}'s management address")
    got = C.connections(network)
    if not got["ok"]:
        raise DeclaredRefused(got["error"] or "the controller connections could not be read")
    for c in got["connections"]:
        address = _literal(c.get("url"))
        if address:
            out.setdefault(address, f"the controller {c['name']}'s address")
    for address in removal.host_addresses():
        out.setdefault(address, "Mercury's own address")
    for key, what in SERVICES:
        named = list_settings.value(network, key, "")
        for text in named if isinstance(named, (list, tuple)) else [named]:
            address = _literal(text)
            if address and not ipaddress.ip_address(address).is_loopback:
                out.setdefault(address, f"{what}'s address")
    return [{"address": a, "why": w} for a, w in out.items()]


def never_targets(network: str, now: float = None) -> dict:
    """``{"state" ("ok" or "unreadable"), "error", "declared", "derived"}``."""
    got = rows(network, now)
    out = {"state": "ok", "error": "", "derived": [],
           "declared": [r for r in got["rows"] if r["kind"] == "never"]}
    if got["state"] == "unreadable":
        out.update(state="unreadable", error=got["error"])
    try:
        out["derived"] = derived(network)
    except Exception as exc:                          # noqa: BLE001 (said, and fails closed)
        out.update(state="unreadable",
                   error=out["error"] or f"{type(exc).__name__}: {exc}")
    return out


def never_of(network: str, source, now: float = None) -> dict:
    """Whether *source* (an address) is never targeted on *network*: ``{"never", "words"}``.
    A list that cannot be read answers that it is, saying so: it is never read as empty."""
    address = _literal(source)
    if not address:
        return {"never": False, "words": ""}
    got = never_targets(network, now)
    at = ipaddress.ip_address(address)
    for r in got["declared"]:
        if at in ipaddress.ip_network(r["address"]):
            return {"never": True, "words": f"{address} {NEVER_WORDS}: {r['reason']} "
                                            f"(declared by {r['by']}, {r['at']})"}
    for r in got["derived"]:
        if r["address"] == address:
            return {"never": True, "words": f"{address} {NEVER_WORDS}: it is {r['why']}"}
    if got["state"] != "ok":
        return {"never": True, "words": f"whether {address} is never targeted on this network "
                                        f"could not be read ({got['error']})"}
    return {"never": False, "words": ""}


def sources_of(ask: dict) -> list:
    """The addresses an *ask*'s flows take traffic FROM (each added flow's source match)."""
    out = []
    for c in (ask or {}).get("changes") or []:
        match = (c.get("flow") or {}).get("match") or {}
        for field in ("ipv4_src", "ipv6_src", "arp_spa"):
            address = _literal(str(match.get(field) or "").split("/")[0])
            if address:
                out.append(address)
    return list(dict.fromkeys(out))


def never_in(network: str, ask: dict, now: float = None) -> str:
    """Why *ask*'s response is against a host never targeted, or ""."""
    said = [n["words"] for n in (never_of(network, s, now) for s in sources_of(ask))
            if n["never"]]
    return "; ".join(said)


# ──────────────────────────────────────────────────────────────── expected (C2019, C2262)

def _covers(row: dict, detection: dict) -> bool:
    """Whether *row* expects *detection*: its rule among the row's, and EVERY source it names an
    address inside the row's. A detection naming none is never expected."""
    from modules.sdn import closed_loop

    rules = {x for r in row.get("rules") or () for x in EXPECTED_RULES.get(r, ())}
    if detection.get("rule") not in rules:
        return False
    block = ipaddress.ip_network(row["address"])
    named = [_literal(s) for s in closed_loop._sources(detection)]
    return bool(named) and all(a and ipaddress.ip_address(a) in block for a in named)


def expecting(network: str, now: float = None) -> dict:
    """``{"state", "error", "rows"}``: the expected activity in force at *now*."""
    got = rows(network, now)
    return dict(got, rows=[r for r in got["rows"] if r["kind"] == "expected"])


def hold_of(expected: list, detection: dict):
    """The hold (`loop.holds`' shape) that the first of *expected* covering *detection* is, or
    None."""
    r = next((r for r in expected if _covers(r, detection)), None)
    if r is None:
        return None
    return {"key": r["id"], "id": r["id"], "action": EXPECTED, "state": "active",
            "until": float(r["until_epoch"]), "cookies": [],
            "words": f"declared expected by {r['by']}: {r['reason']} (owner {r['owner']})"}


def held_counts(network: str) -> dict:
    """``{declaration: {"count", "last"}}``: the detections each has held off, from the loop's
    own record."""
    from modules.sdn import loop

    out = {}
    for r in loop._read(network, loop.PENDING_FILE)["rows"]:
        if r.get("kind") == "mitigated" and r.get("action") == EXPECTED:
            n = out.setdefault(r.get("by"), {"count": 0, "last": ""})
            n["count"] += 1
            n["last"] = r.get("at") or ""
    return out
