"""Known noise: a message a person has said is not a fault on a platform (C534; the operator's
decision of 2026-10-06, its board "C534, Needs attention: known noise" approved that day, and
the operator's word of 2026-12-18 to stop the incidents and mails it caused).

A virtual switch logs ``%LINK-2-INTVULN: In critical region with interrupt level=0`` at
critical severity under whatever process is running, and nothing is wrong. Grafana's line rule
("Critical syslog received", ``for 0s``) fires on each such line and stops firing once the line
leaves its five-minute window; self-healing opened an incident for each firing, found the
configuration at intent, said it could not fix it and mailed the team, then mailed "cleared".
Measured 2026-12-18 from Loki: every critical line from the switches since 2026-12-17 20:00 UTC
was this one (32 lines from two switches, all on one interface).

**A classification is a person's record, never a filter.** It is the platform, as the device
names its image in its own sysDescr (`platform_facts.measured`: ``vios_l2``), and the message's
mnemonic (``LINK-2-INTVULN``), with the person's reason, who and when; never a process (the
same line comes under five) and never a Grafana-side exclusion. The interfaces it was seen on
are kept with it. It is an acknowledgement of its own kind (`KIND`) in the acknowledgements
store, keyed per network (`row_id`), so it is append-only, owner-only, on the records database
when that store moves, drawn in History, and withdrawn as any acknowledgement is
(`acknowledgements.withdraw`): one store, one withdrawal, never a second.

**What it changes** (`judge`, asked by the heal's alert step, `triggers.from_alerts`): an alert
from a rule that reads log lines, whose lines in the rule's window are ALL classified on the
device's platform AND on an interface the classification names, opens no incident (so nothing
is mailed); it is judged again on each read, so a line it does not cover opens one as before.
A classified message on an interface it does not name, a line with no mnemonic, a platform the
device does not report, or lines Loki cannot give, all leave the alert to open its incident:
known noise only ever withholds what a person classified. The board's answer 1 (a new
interface raises a warning row offering "Extend the classification to <interface>…") is drawn
here as the incident it opens, whose Known noise… offers the extension: a deviation logged.
"""

import logging
import re

log = logging.getLogger(__name__)

#: An acknowledgement of this kind is a classification (`modules.acknowledgements`).
KIND = "known_noise"
#: Its row id's prefix: ``known-noise:<network>:<platform>:<mnemonic>``.
ROW_PREFIX = "known-noise"
#: A mnemonic as a classification keeps it: without its ``%``, the facility, severity and name.
MNEMONIC = re.compile(r"^[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*-[0-7]-[A-Z0-9_]+$")
#: A platform as the device names its image (`platform_facts.image_of`).
PLATFORM = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}$")
#: An interface a line names (IOS's long names, as the device writes them).
_INTERFACE = re.compile(r"\b((?:[A-Z][A-Za-z-]*Ethernet|Port-channel|Vlan|Loopback|Tunnel|"
                        r"Serial)\d+(?:/\d+)*(?:\.\d+)?)\b")
#: The most lines one judgement reads: a rule's window holding more is cut, and a cut read
#: never withholds (it could hide a line it did not read).
LINES_LIMIT = 200


class Refused(ValueError):
    """A classification refused, nothing recorded; the words name what was compared."""


def row_id(network: str, platform: str, mnemonic: str) -> str:
    return f"{ROW_PREFIX}:{network}:{platform}:{mnemonic}"


def message_of(line: str, host: str) -> dict:
    """``{"mnemonic", "interface", "text"}`` of one masked line (`device_logs.parse`): the
    mnemonic without its ``%`` ("" when the line has none) and the first interface it names."""
    from modules import device_logs

    p = device_logs.parse(line, host)
    mn = (p.get("mnemonic") or "").lstrip("%")
    m = _INTERFACE.search(p.get("text") or "")
    return {"mnemonic": mn, "interface": m.group(1) if m else "", "text": p.get("text") or ""}


def in_force(network: str, rows: list = None) -> dict:
    """``{"state", "error", "records": {(platform, mnemonic): entry}}``: *network*'s
    classifications in force, the newest of each (an extension to another interface is a newer
    record of the same row). Unreadable is its own state: it withholds nothing."""
    from modules import acknowledgements as A

    if rows is None:
        got = A.read()
        if got["state"] == "unreadable":
            return {"state": "unreadable", "error": got.get("error") or "unreadable",
                    "records": {}}
        rows = got["rows"]
    prefix = f"{ROW_PREFIX}:{network}:"
    out = {}
    for r in rows or []:
        row = str(r.get("row") or "")
        if r.get("kind") != KIND or not row.startswith(prefix):
            continue
        platform, _sep, mnemonic = row[len(prefix):].partition(":")
        out[(platform, mnemonic)] = r
    return {"state": "ok", "error": "", "records": out}


def interfaces_of(entry: dict) -> list:
    """The interfaces a classification names (its event: comma-separated; "" is a line that
    names none)."""
    return str((entry or {}).get("event") or "").split(",")


def judge(held: dict, records: dict) -> dict:
    """Whether known noise explains an alert's lines, as the Grafana alerts reader holds them
    (`read_messages`: ``{"host", "platform", "messages", "error", "cut"}``):
    ``{"all", "words", "unclassified"}``. ``all`` only when the lines were read whole, there is
    at least one, and every one's mnemonic is classified on the device's platform for the
    interface it names. *records* is `in_force`'s ``records`` for the alert's network. Reads
    nothing."""
    held = held or {}
    host, platform = held.get("host") or "", held.get("platform") or ""
    msgs = held.get("messages") or []
    if not records or held.get("error") or held.get("cut") or not platform or not msgs:
        return {"all": False, "words": "", "unclassified": []}
    classified, unclassified = [], []
    for msg in msgs:
        entry = records.get((platform, msg.get("mnemonic") or ""))
        if entry is not None and (msg.get("interface") or "") in interfaces_of(entry):
            classified.append(msg)
        elif entry is None:
            unclassified.append(dict(msg, why="no classification"))
        else:
            on = ", ".join(i or "no interface" for i in interfaces_of(entry))
            unclassified.append(dict(msg, why=(f"classified on {on}, not on "
                                              f"{msg.get('interface') or 'no interface'}")))
    if unclassified:
        return {"all": False, "words": "", "unclassified": unclassified}
    names = sorted({c["mnemonic"] for c in classified})
    return {"all": True, "unclassified": [],
            "words": (f"{len(classified)} line{'s' if len(classified) != 1 else ''} on {host} "
                      f"classified as known noise on {platform}: {', '.join(names)}")}


def offers(network: str, incident: dict, records: dict = None) -> list:
    """What an incident's Known noise… offers (C534): each message the lines that fired its
    alerts named (its triggers' ``line_messages``, kept when sighted), one per platform and
    mnemonic: ``{"id", "platform", "mnemonic", "interfaces", "lines", "devices", "held",
    "new"}``. *held* is the classification in force, or None; *new* the interfaces it does
    not name yet (all of them where none is held). A trigger whose lines could not be read, or
    whose device names no platform, offers nothing. *records* is `in_force`'s ``records``."""
    import hashlib

    if records is None:
        records = in_force(network)["records"]
    seen = {}
    for t in (incident or {}).get("triggers") or []:
        held = t.get("line_messages") if isinstance(t, dict) else None
        if not isinstance(held, dict) or held.get("error") or not held.get("platform"):
            continue
        for m in held.get("messages") or []:
            if not m.get("mnemonic"):
                continue
            o = seen.setdefault((held["platform"], m["mnemonic"]), {
                "platform": held["platform"], "mnemonic": m["mnemonic"], "interfaces": set(),
                "lines": 0, "devices": set()})
            o["interfaces"].add(m.get("interface") or "")
            o["lines"] += 1
            o["devices"].add(held.get("host") or "")
    out = []
    for (platform, mnemonic), o in sorted(seen.items()):
        entry = records.get((platform, mnemonic))
        have = set(interfaces_of(entry)) if entry else set()
        out.append(dict(o, interfaces=sorted(o["interfaces"]),
                        devices=sorted(d for d in o["devices"] if d), held=entry,
                        new=sorted(o["interfaces"] - have),
                        id="kn-" + hashlib.sha256(f"{platform}\x1f{mnemonic}".encode())
                        .hexdigest()[:12]))
    return out


def rule_lines(host: str, line_query: str, since: float, until: float) -> dict:
    """*host*'s lines that a line-reading rule's own log query (`grafana_alerts.line_query`)
    matches from *since* to *until*, masked, oldest first (`device_logs.ask_lines`). The
    rule's regexp stage names the device, so the lines are its by a label filter on it."""
    from modules import device_logs
    from modules.integrations.loki import LokiIntegration

    out = {"error": "", "lines": [], "cut": False}
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,62}", host or ""):
        return dict(out, error=f"the name {host!r} cannot be matched safely in a log query")
    if not line_query:
        return dict(out, error="the rule's log query is not known")
    loki = LokiIntegration()
    if not loki.is_configured():
        return dict(out, error="Loki is not configured")
    return device_logs.ask_lines(loki, f'{line_query} | device="{host}"', since, until,
                                 LINES_LIMIT, direction="forward")


def read_messages(host: str, rule: dict, fired: float, now: float, known=None) -> dict:
    """The messages of a line-reading alert on *host* that fired at *fired*: its rule's lines
    from one window and one evaluation before it fired to *now* (C534's step 1, read by the
    Grafana alerts reader in its job, so neither a page nor the heal step reads Loki):
    ``{"host", "platform", "messages": [{"mnemonic", "interface", "at"}], "error", "cut"}``.
    *known* is a `platform_facts.facts()` answer, read once for many alerts. Never raises:
    what it cannot read is its error, which withholds nothing (`judge`)."""
    from modules.readers import platform_facts

    out = {"host": host, "platform": "", "messages": [], "error": "", "cut": False}
    span = int(rule.get("query_window_seconds") or 0) + int(rule.get("interval_seconds") or 0)
    if span <= 0:
        return dict(out, error="the rule's window is not known")
    platform, why = platform_facts.measured(host, known)
    if not platform:
        return dict(out, error=why)
    try:
        got = rule_lines(host, rule.get("line_query") or "", fired - span, now)
    except Exception as exc:                          # noqa: BLE001 (said, withholds nothing)
        return dict(out, platform=platform, error=f"{type(exc).__name__}: {exc}")
    msgs = [dict({k: v for k, v in message_of(ln.get("line") or "", host).items()
                  if k != "text"}, at=ln.get("at") or "") for ln in got["lines"]]
    return dict(out, platform=platform, messages=msgs, error=got["error"], cut=got["cut"])


def record(network: str, device: str, platform: str, mnemonic: str, interfaces, *, why: str,
           by: str, verified: str) -> dict:
    """Record a classification (or extend one to more interfaces: a newer record of its row,
    holding the interfaces it held and the new). Refused, naming what was compared: no person,
    no reason of the acknowledgement's shape, a platform or mnemonic not of their shape, or a
    record that cannot be read."""
    from modules import acknowledgements as A
    from modules.nsot.authorisation import MIN_CHARS, MIN_WORDS, reason_problem

    why = (why or "").strip()
    if not by or not verified:
        raise Refused("a classification is a verified person's record, and none was given")
    if reason_problem({"line": "", "reason": why}):
        raise Refused(f"a classification needs a reason: at least {MIN_WORDS} words and "
                      f"{MIN_CHARS} characters saying why the message is not a fault")
    mnemonic = (mnemonic or "").lstrip("%")
    if not PLATFORM.match(platform or ""):
        raise Refused(f"the platform {platform!r} is not one a device names in its sysDescr")
    if not MNEMONIC.match(mnemonic):
        raise Refused(f"{mnemonic!r} is not a message's mnemonic (FACILITY-severity-NAME)")
    ifaces = sorted({str(i or "") for i in (interfaces or [])})
    if any(i and not _INTERFACE.fullmatch(i) for i in ifaces):
        raise Refused(f"{', '.join(ifaces)}: not interfaces a line names")
    now = in_force(network)
    if now["state"] == "unreadable":
        raise Refused(f"the acknowledgement record could not be read ({now['error']}), so "
                      "nothing was added to it")
    held = now["records"].get((platform, mnemonic))
    if held is not None:
        ifaces = sorted(set(ifaces) | set(interfaces_of(held)))
    where = ", ".join(i or "no interface" for i in ifaces)
    return A.record(row_id(network, platform, mnemonic), ",".join(ifaces), why=why, by=by,
                    verified=verified, kind=KIND,
                    what=(f"%{mnemonic} on {platform} classified as known noise on {network} "
                          f"(seen on {device}, {where})"),
                    devices=[device])
