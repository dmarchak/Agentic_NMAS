"""Heal triggers: after-store steps on the readers, and the drift record (board H, part H2;
docs/HEAL_TO_INTENT.md section 3, and N2). Each trigger asks one question, "check this device
now", and none of them heals: it is sighted into the network's incidents
(`incidents.sight`), and the detect pass reads the device (`modules/heal/detect.py`).

**Where each is seen** (section 3's table), each on the reader that already reads the whole
fleet once per interval, so a trigger adds no per-device work per request:
- **a configuration change not from Mercury**: self-healing's own live read of the devices'
  syslog (`heal-detect`, modules/heal/detect_read.py: every 5 s, only the lines detection
  decides on, never a display reader's store: C3330), masked on the way in, a ``CONFIG_I``, ``CONFIG_P`` or DMI ``CONFIG_I`` line
  (`attribution.is_change`), judged by `attribution.attribute` (Mercury's hold, receipt or
  rotation at the line's receive time, never the account it names). Mercury's own lines are
  not triggers; the person the line names is kept to name them (N12);
- **any firing alert on a managed device** (N2, which also covers "Interface down"): the
  `grafana-alerts` reader's firing instances (the condition holds; a rule whose no data is
  its fault included, C2174), each once per alert episode (`evidence_pack.alert_key`). Its
  device is the instance's (by label, by line, or by its polled address, IPv4 or IPv6); an
  alert naming an interface (``ifDescr`` or ``ifName``) also checks the far end committed
  intent names for that interface's subnet, IPv4 or IPv6;
- **an adjacency down**: the `adjacencies` reader's adjacencies down for its two reads
  (`adjacencies.PERSIST_READS`), once per episode (its ``since``), both ends checked;
- **a logged adjacency drop**: the `adjacency-log` reader's drops, each once, both ends
  checked (the peer named by its router id or address in committed intent, IPv4 or IPv6); a
  drop a planned restart or a deploy explains is not one (`attention._explained`, the row's
  own rule);
- **a duplicate router-id logged** (C2446): the same reader's duplicate router-id reports,
  once per episode on each device that logged it and on the neighbour committed intent names
  by the address it saw; R8's verify reads it again (`act.duplicate_logged`). No planned
  window explains one;
- **the drift record**: each device a drift run found departed (`DriftChecker.record`), its
  run's read kept as the incident's first read.
The `topology-graph` reader's step records when each network's observed link set last changed
(`link_set`), for the topology hold (`hold.topology`, N3).

**Only where healing is on.** A network whose mode is off (`policy.current`, after the kill
switch and the confirmation) sights nothing; what each reader showed is still consumed (each
store's cursor moves), so turning healing on later does not replay old lines.

**Never stops a reader.** Each step runs after the reader stored its value; a step that fails
is logged, and the reader goes on (`reader_job._run_once`'s rule). A step reads its reader's
stored value only when what the page draws moved.

**Never loses what it could not record** (C3333, `modules/heal/held.py`): a trigger its
network's incidents refused, and a line that could not be judged, are held and tried again for
up to 24 h after any reader's store, never by holding the reading back. A step over a whole
value (the alerts, the adjacencies) that fails has its cursors put back, and runs again.
"""

import calendar
import hashlib
import ipaddress
import json
import logging
import os
import re
import time

log = logging.getLogger(__name__)

#: The readers whose stores carry triggers (and the link set), each its step.
READERS = ("heal-detect", "grafana-alerts", "adjacencies", "adjacency-log", "topology-graph")
#: Self-healing's own live read of the devices' syslog (modules/heal/detect_read.py, C3330):
#: the configuration-change step's store, never a display reader's.
SYSLOG_READER = "heal-detect"
#: The store the configuration-change step read before C3330 (the logs-tail reader's): named
#: only to resume from the cursor it left (`cursor_for`); nothing reads that store here.
LEGACY_STORE = "logs-tail"
#: The labels by which an alert names an interface.
INTERFACE_LABELS = ("ifDescr", "ifName")
#: The label by which an IP SLA alert names its operation (the SNMP exporter's rttMon index;
#: the lab's rule "IP SLA probe failing", tests/fixtures/grafana/ruler.json).
SLA_LABEL = "rttMonCtrlAdminIndex"
CURSOR_DIR = "heal"
CURSOR_FILE = "triggers.json"

_installed = {"on": False}


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


#: An ISO time as Grafana and Alertmanager write it: seconds, any fraction (nanoseconds
#: included), then ``Z``, an offset, or nothing (read as UTC).
_ISO = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(Z|([+-])(\d\d):?(\d\d))?$")


def _epoch(iso) -> float:
    """*iso*'s epoch seconds, its zone honoured (C4070: an offset such as ``-07:00`` was dropped
    and read as UTC; measured 2026-11-25, the host's Grafana writes ``Z``, but another may
    not); 0.0 when it is no such time."""
    m = _ISO.match(str(iso or "").strip())
    if not m:
        return 0.0
    try:
        at = float(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")))
    except ValueError:
        return 0.0
    if m.group(3):
        offset = (int(m.group(4)) * 3600 + int(m.group(5)) * 60) * (1 if m.group(3) == "+" else -1)
        at -= offset
    return at


def _key(*parts) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:16]


# ── Installation ────────────────────────────────────────────────────────────────────────────

def install() -> None:
    """Run the steps after every reader store (`reader_job.after_any_store`). Installed where
    the readers start (`reader_job.start`), so a process that runs no readers sights
    nothing."""
    from modules import reader_job

    # Registered by membership (`after_any_store` adds a step once), never by this module's
    # flag alone: a flag left on while the list was replaced would install nothing (C3396).
    reader_job.after_any_store(_after_store)
    _installed["on"] = True


def uninstall() -> None:
    from modules import reader_job

    reader_job.after_any_store(_after_store, remove=True)
    _installed["on"] = False


def _after_store(reader, moved: bool = True) -> None:
    """A reader stored: its trigger step, when it is one of `READERS` and what it holds moved.
    Never raises (a reader is never stopped by a heal step)."""
    from modules import reader_job

    base = (getattr(reader, "name", "") or "").split("@", 1)[0]
    retry_held()
    if base not in STEPS or not (moved or reader.name in _failed
                                 or _lines_wait(base, reader.name)):
        return
    before = {}
    try:
        before = _consumed(reader.name)
        got = reader_job.read_cached(reader.name)
        good = (got.get("doc") or {}).get("last_good") or {}
        value = good.get("value")
        if not isinstance(value, dict):
            return
        STEPS[base](reader.name, value)
        _failed.discard(reader.name)
    except Exception as exc:
        log.error("heal: the %s trigger step failed: %s: %s", reader.name,
                  type(exc).__name__, exc)
        _failed.add(reader.name)
        if base != SYSLOG_READER:
            _put_back(reader.name, before)


#: The stores whose last step failed: each runs again with its reader's next store, whether or
#: not what that reader holds moved (C3333).
_failed = set()
#: What the cursors keep of a store whose step reads its whole value each time (an alert firing,
#: an adjacency down, a logged drop): put back when the step fails, so its next run sees the
#: same episodes as new. The configuration-change step holds its lines instead.
CONSUMED = ("seen", "resighted", "cursors", "duplicates")


def _consumed(store: str) -> dict:
    doc = _cursors()
    return {k: (doc.get(k) or {}).get(store) for k in CONSUMED}


def _put_back(store: str, before: dict) -> None:
    """*store*'s cursors as they were before a step that failed. Never raises."""
    def change(doc):
        for k, was in before.items():
            if was is None:
                (doc.get(k) or {}).pop(store, None)
            else:
                doc.setdefault(k, {})[store] = was
    try:
        _move(change)
    except Exception as exc:                          # noqa: BLE001 (never stops a reader)
        log.error("heal: %s's cursors could not be put back: %s: %s", store,
                  type(exc).__name__, exc)


#: The configuration-change step's name on the lines it holds (`held.hold_lines`).
LINES_STEP = "configuration-change"


def _lines_wait(base: str, store: str) -> bool:
    """Whether the configuration-change step holds lines of *store* to judge again, so it runs
    though its read brought nothing new."""
    from modules.heal import held

    return base == SYSLOG_READER and held.holds_lines(LINES_STEP, store)


def retry_held(now: float = None) -> dict:
    """Sight again each trigger whose incident could not be written (`held.due`: at most every
    15 s, never one an incident already holds). Never raises: it runs after a reader's
    store."""
    from modules.heal import held

    now = time.time() if now is None else float(now)
    counts = _counts()
    try:
        ctx = _Context(now)
        for row in held.due(now):
            if row["network"] not in ctx.networks_of(row["device"], None):
                # Retired or moved since (an inventory that cannot be read raises): a device
                # given its name later takes nothing of it.
                log.info("heal: a held trigger on %s ends: it is no longer in %s",
                         row["device"], row["network"])
                held.recorded(row)
                continue
            got = _deliver(ctx, [(row["network"], row["device"], row["trigger"])], _counts())
            if not got["failed"]:
                held.recorded(row)
            for k in ("sighted", "failed", "incidents"):
                counts[k] += got[k]
    except Exception as exc:                          # noqa: BLE001 (never stops a reader)
        log.error("heal: the held triggers were not tried again: %s: %s", type(exc).__name__,
                  exc)
    return counts


# ── The cursors: what each store showed that was already consumed ──────────────────────────

def _cursor_path() -> str:
    from modules import config

    return os.path.join(config.DATA_DIR, CURSOR_DIR, CURSOR_FILE)


def _cursors() -> dict:
    """The cursors as stored, or {} when absent or unreadable (said)."""
    p = _cursor_path()
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        log.error("heal: the triggers' cursors cannot be read (%s)", type(exc).__name__)
        return {}


def _move(fn):
    """Change the cursors under their lock; *fn(doc)* changes it in place."""
    from modules import filestore

    p = _cursor_path()
    with filestore.PathLock(p):
        doc = filestore.read_json_for_write(p, empty={})
        before = json.dumps(doc, sort_keys=True)
        out = fn(doc)
        if json.dumps(doc, sort_keys=True) != before:
            filestore.write_atomic(p, json.dumps(doc, indent=1, sort_keys=True))
    return out


def legacy_store(store: str) -> str:
    """The logs-tail store whose lines a syslog step read before C3330 (`LEGACY_STORE` under
    *store*'s configuration), for a detection store; "" for any other."""
    base, sep, rest = (store or "").partition("@")
    return LEGACY_STORE + sep + rest if base == SYSLOG_READER else ""


def cursor_for(store: str):
    """The receive time of the last line this step processed from *store* (epoch seconds), or
    None. A detection store with no cursor yet takes the one its configuration's logs-tail
    store left (expand, then contract: C3330 moved detection off that store, and its first read
    resumes where the step stopped)."""
    got = _cursors().get("cursors") or {}
    if store in got:
        return float(got[store])
    old = got.get(legacy_store(store)) if legacy_store(store) else None
    return float(old) if old is not None else None


def link_set(network: str) -> dict:
    """When *network*'s observed link set last changed: ``{"fingerprint", "first_seen",
    "changed_at", "changed_epoch"}`` ({} before the topology reader first stored it)."""
    return dict((_cursors().get("link_sets") or {}).get(network) or {})


# ── Where a device is ───────────────────────────────────────────────────────────────────────

class _Context:
    """One step's reads, each made once and only when needed: the networks' inventories, each
    network's mode, intent and blast radius."""

    def __init__(self, now: float):
        self.now = now
        self._nets = self._inv = None
        self._modes, self._intents, self._radius, self._peers = {}, {}, {}, {}
        self._ports = {}

    def networks_of(self, device: str, allowed=None) -> list:
        from modules import attention as A

        if self._nets is None:
            self._nets = A._device_networks()
            if self._nets is None:
                raise RuntimeError("the networks' inventories cannot be read")
        held = self._nets.get(device) or []
        return [n for n in held if allowed is None or n in allowed]

    def by_address(self, address: str) -> list:
        from modules import attention as A
        from modules.heal.attribution import address_of

        if self._inv is None:
            inv, why = A._inventory()
            if inv is None:
                raise RuntimeError(why)
            self._inv = {}
            for ip, names in (inv[1] or {}).items():
                self._inv.setdefault(address_of(ip) or ip, set()).update(names)
        return sorted(self._inv.get(address_of(address) or address) or ())

    def mode(self, network: str) -> str:
        from modules.heal import policy

        if network not in self._modes:
            try:
                self._modes[network] = policy.current(network, self.now)["mode"]
            except Exception as exc:
                log.error("heal: %s's mode cannot be read (%s); it sights nothing",
                          network, exc)
                self._modes[network] = "off"
        return self._modes[network]

    def intents(self, network: str) -> dict:
        from modules.neighbours import committed_intents
        from modules.nsot import listref

        if network not in self._intents:
            got, err = ({}, "no such network")
            if listref.exists(network):
                got, err = committed_intents(listref.resolve(network).repo_dir)
            if err:
                log.warning("heal: %s's committed intent cannot be read (%s)", network, err)
            self._intents[network] = got or {}
        return self._intents[network]

    def port_far_ends(self, network: str, device: str, interface: str) -> list:
        """C3845: the devices the network model (`network_model.model_for`: committed intent's
        subnets and NetBox's cables) links to *device*'s *interface*, by name; [] when the
        model cannot be read or holds no link at that port (said in the log)."""
        from modules import network_model
        from modules.nsot.ifnames import abbreviate

        if not interface:
            return []
        key = (network, device, abbreviate(interface))
        cache = self._ports
        if key in cache:
            return cache[key]
        try:
            model, err = network_model.model_for(network)
        except Exception as exc:                      # noqa: BLE001 (logged; no link)
            model, err = None, f"{type(exc).__name__}: {exc}"
        if model is None:
            log.warning("heal: %s's network model cannot be read (%s); %s %s links nothing",
                        network, err, device, interface)
            cache[key] = []
            return []
        names = {nid: (n or {}).get("name") for nid, n in (model.get("nodes") or {}).items()}
        mine = {nid for nid, n in names.items() if n == device}
        out = set()
        for link in (model.get("links") or {}).values():
            members = link.get("members") or []
            if any(m.get("dev") in mine and abbreviate(m.get("interface") or "") == key[2]
                   for m in members):
                out |= {names.get(m.get("dev")) for m in members if m.get("dev") not in mine}
        cache[key] = sorted(n for n in out if n)
        return cache[key]

    def radius_of(self, network: str):
        from modules.nsot import blast_radius

        if network not in self._radius:
            intents = self.intents(network)
            nets = blast_radius.host_networks()
            self._radius[network] = lambda d: blast_radius.radius(intents, nets, d)
        return self._radius[network]

    def peers(self, network: str) -> dict:
        from modules import attention as A

        return A._peer_names(network, self._peers)


def _store_networks(store: str, base: str):
    """The networks the store *store* of the reader *base* serves (its configuration's lists),
    or None when it cannot be told (then any network holding the device may take it)."""
    from modules import integration_groups as IG
    from modules import reader_job

    reader = {r.name: r for r in reader_job.readers()}.get(base)
    if reader is None or not reader.per_group:
        return None
    for g in IG.groups(tuple(reader.per_group)):
        if IG.store_name(base, g["id"]) == store:
            return set(g["lists"])
    return None


def _one_network(ctx: _Context, device: str, allowed=None) -> tuple:
    """``(network, why)``: the one network holding *device*, or ``(None, why)``."""
    held = ctx.networks_of(device, allowed)
    if len(held) == 1:
        return held[0], ""
    return None, (f"{device} is in no network's inventory" if not held else
                  f"{device} is in {len(held)} networks ({', '.join(held)}), so which one is not "
                  "decided")


def _subnets(iface: dict) -> set:
    out = set()
    raw = (iface.get("ipv4") or "").strip()
    if raw:
        try:
            out.add(ipaddress.ip_interface(raw.replace(" ", "/")).network)
        except ValueError:
            pass
    for addr in iface.get("ipv6") or []:
        try:
            net = ipaddress.ip_interface(str(addr).split()[0]).network
        except ValueError:
            continue
        if not net.is_link_local:
            out.add(net)
    return out


def far_ends(intents: dict, device: str, interface: str) -> list:
    """The devices committed intent puts at the far end of *device*'s *interface*: those with an
    interface in one of its subnets, IPv4 or IPv6 (a link-local one is no subnet). [] when
    intent does not hold the interface."""
    want = (interface or "").strip().lower()
    mine = next((i for i in ((intents.get(device) or {}).get("interfaces") or [])
                 if (i.get("name") or "").strip().lower() == want), None)
    if not want or mine is None:
        return []
    nets = _subnets(mine)
    out = set()
    for host, hv in intents.items():
        if host == device:
            continue
        for iface in (hv or {}).get("interfaces") or []:
            if not iface.get("shutdown") and _subnets(iface) & nets:
                out.add(host)
    return sorted(out)


# ── The steps ───────────────────────────────────────────────────────────────────────────────

#: An err-disable line's port and cause ("bpduguard error detected on Gi1/0, putting Gi1/0 in
#: err-disable state", tests/fixtures/errdisable/s1_loki_lines.txt).
ERRDISABLE_TEXT = re.compile(r"^(?P<cause>[\w-]+) error detected on (?P<iface>[A-Za-z][\w./:-]{0,47}),")
#: Each port event's line by its mnemonic's end, its port (and cause) as the line names them
#: (the err-disable, BPDU guard's block and a port-security violation; captured and documented
#: in tests/fixtures/errdisable/): each a trigger at once (the operator, 2026-11-16).
PORT_EVENT_LINES = {
    "-ERR_DISABLE": ERRDISABLE_TEXT,
    "-BLOCK_BPDUGUARD": re.compile(r"on port (?P<iface>[A-Za-z][\w./:-]{0,47}) with BPDU Guard"
                                   r"(?P<cause>)"),
    "-PSECURE_VIOLATION": re.compile(r"on port (?P<iface>[A-Za-z][\w/:-]{0,47}(?:\.\d+)?)"
                                     r"\.?\s*$(?P<cause>)"),
}
#: The cause a line names when its text does not (the switch's own cause names).
PORT_EVENT_CAUSE = {"-BLOCK_BPDUGUARD": "bpduguard", "-PSECURE_VIOLATION": "psecure-violation"}
#: An err-disable's trigger kind: an event, its incident decided from the device read at once.
ERRDISABLE_KIND = "errdisable"


def _errdisable_trigger(ctx, counts: dict, out: list, store: str, allowed, line: dict,
                        m, cause: str = "") -> None:
    """An err-disable line as its incident's trigger (R3's per-kind timing, the operator,
    2026-11-16): the port and cause the line names; classified from the device read."""
    dev = line.get("dev") or ""
    network, why = _one_network(ctx, dev, allowed)
    if network is None:
        counts["unplaced"].append(why)
        return
    if ctx.mode(network) == "off":
        counts["off"] += 1
        return
    at = float(line.get("ts") or 0)
    # C3845: a port event's far end is the network model's link at its port, so it folds into
    # a change on that device only (`incidents._fold_target`), never into another device's
    # change by reach alone.
    try:
        far = ctx.port_far_ends(network, dev, m.group("iface"))
    except Exception as exc:                          # noqa: BLE001 (logged; no link)
        log.warning("heal: %s %s's far end cannot be read: %s", dev, m.group("iface"), exc)
        far = []
    out.append((network, dev, {
        "kind": ERRDISABLE_KIND, "key": "errdis:" + _key(dev, line.get("ts"), line.get("text")),
        "epoch": at, "at": line.get("at") or _iso(at), "source": store,
        "interface": m.group("iface"), "cause": cause, "related": far,
        "words": f"{line.get('mn')} on {dev} at {line.get('at') or _iso(at)}: {line.get('text')}"}))


def from_syslog(store: str, value: dict, now: float = None) -> dict:
    """The configuration-change step, on self-healing's own read of the devices' syslog
    (`SYSLOG_READER`, C3330): each configuration-change line newer than the store's cursor,
    and each it held because it could not judge it (C3333)."""
    from modules.heal import held

    now = time.time() if now is None else float(now)
    lines = sorted((value or {}).get("lines") or [], key=lambda l: float(l.get("ts") or 0))
    seen = cursor_for(store)
    new = [l for l in lines if seen is None or float(l.get("ts") or 0) > float(seen)]
    again = held.take_lines(LINES_STEP, store, now)
    new = again + [l for l in new if l not in again]
    if not new:
        return _counts()
    newest = max([float(l.get("ts") or 0) for l in new] + [float(seen or 0)])
    ctx, counts, out, waits = _Context(now), _counts(), [], []
    try:
        _move(lambda d: d.setdefault("cursors", {}).__setitem__(store, newest))
        allowed = _store_networks(store, SYSLOG_READER)
    except Exception:
        held.hold_lines(LINES_STEP, store, new)
        raise
    for l in new:
        try:
            _line_trigger(ctx, counts, out, store, allowed, l)
        except Exception as exc:                      # noqa: BLE001 (held, and judged again)
            log.error("heal: a line of %s could not be judged: %s: %s", l.get("dev"),
                      type(exc).__name__, exc)
            waits.append(l)
    if waits:
        held.hold_lines(LINES_STEP, store, waits)
    return _deliver(ctx, out, counts)


def _line_trigger(ctx, counts: dict, out: list, store: str, allowed, l: dict) -> None:
    """One line of the configuration-change step: its trigger added to *out*, when it is one."""
    from modules.heal import attribution as AT

    ending = next((e for e in PORT_EVENT_LINES if str(l.get("mn") or "").endswith(e)), "")
    port = PORT_EVENT_LINES[ending].search(str(l.get("text") or "")) if ending else None
    if port:
        _errdisable_trigger(ctx, counts, out, store, allowed, l, port,
                            cause=port.group("cause") or PORT_EVENT_CAUSE.get(ending, ""))
        return
    if not AT.is_change(l.get("mn"), l.get("text")):
        return
    dev = l.get("dev") or ""
    network, why = _one_network(ctx, dev, allowed)
    if network is None:
        counts["unplaced"].append(why)
        return
    if ctx.mode(network) == "off":
        counts["off"] += 1
        return
    at = float(l.get("ts") or 0)
    a = AT.attribute(network, dev, at)
    if a["by"] == AT.MERCURY:
        counts["mercury"] += 1
        return
    person = AT.person_of(l.get("mn"), l.get("text"))
    out.append((network, dev, {
        "kind": "config_change", "key": "cfg:" + _key(dev, l.get("ts"), l.get("text")),
        "epoch": at, "at": l.get("at") or _iso(at), "source": store,
        "attribution": {k: a.get(k) for k in ("by", "words", "evidence")},
        "person": person,
        "words": (f"{l.get('mn')} on {dev} at {l.get('at') or _iso(at)}: {a['words']}; "
                  f"{person.get('words') or 'the line names nobody'}")}))


#: The closes of one alert episode's incident the cursor keeps as sighted again (C3702): each
#: is ``<incident id>#<its resighted_seen>``, which a reopen moves, so one close is sighted
#: again once and the next close of the same incident is a new one.
RESIGHT_MARKS_KEPT = 5


def _resight_mark(inc: dict) -> str:
    return f"{inc.get('id')}#{int(inc.get('resighted_seen') or 0)}"


def _closed_holding(incs: list, key: str) -> dict:
    """The newest CLOSED incident of *incs* holding trigger *key* (as its own or an attached
    member's), when no OPEN one holds it; ``{}`` when an open one holds it, or none ever did
    (an episode first seen where healing was off is not replayed: the module's rule)."""
    from modules.heal import incidents

    holding = [i for i in incs if key in incidents._keys(i)]
    if any(i.get("state") in incidents.OPEN_STATES for i in holding):
        return {}
    closed = [i for i in holding if i.get("state") == "closed"]
    # The newest by its close, the store's order breaking a tie within one second (an incident
    # is appended when it opens).
    return max(enumerate(closed), key=lambda p: (str(p[1].get("closed_at") or ""), p[0]))[1] \
        if closed else {}


def from_alerts(store: str, value: dict, now: float = None) -> dict:
    """The `grafana-alerts` step (N2): each firing alert on a managed device, once an episode;
    and AGAIN, once for each incident that held it and closed while it still fires (C3699: an
    incident closed by a rule since changed, a can't fix closing before C2813, left a firing
    alert with no open incident for good, on Needs attention and on no incident). Sighted
    again, it reopens THAT incident (C3702: `incidents._reopen_firing`, its closes kept on it),
    so an episode that fires on is one incident however often it closes, never a new one each
    time and never a stop. An episode an open incident holds is never sighted again (`sight`
    would call it a duplicate)."""
    from modules.evidence_pack import alert_key, firing
    from modules.heal import incidents
    from modules.heal.attribution import address_of

    now = time.time() if now is None else float(now)
    insts = firing(value or {})
    keys = {alert_key(i): i for i in insts}
    cur = _cursors()
    seen = set((cur.get("seen") or {}).get(store) or [])
    resighted = dict((cur.get("resighted") or {}).get(store) or {})
    _move(lambda d: d.setdefault("seen", {}).__setitem__(store, sorted(keys)))
    new = [(k, i, False) for k, i in keys.items() if k not in seen]
    again = [(k, i, True) for k, i in keys.items() if k in seen]
    if not new and not again:
        return _counts()
    ctx, counts, out = _Context(now), _counts(), []
    rule_by_uid = {r.get("uid"): r for r in (value or {}).get("rules") or []
                   if isinstance(r, dict) and r.get("uid")}
    allowed = _store_networks(store, "grafana-alerts")
    held, redone, withheld, noise = {}, {}, set(), {}
    for key, inst, is_again in new + again:
        device = inst.get("device") or ""
        placed_at = ""
        if not device and inst.get("address"):
            found = ctx.by_address(inst["address"])
            device = found[0] if len(found) == 1 else ""
            # The address it was placed by, kept on the trigger: an instance naming no device
            # is judged this device's again only at this address (`act.alert_firing`).
            placed_at = (address_of(inst["address"]) or str(inst["address"])) if device else ""
            if not device:
                counts["unplaced"].append(
                    f"the polled address {inst['address']} is "
                    + ("no device's" if not found else f"{len(found)} devices'"))
                continue
        if not device:
            counts["unplaced"].append(f"the alert {inst.get('rule')} names no device")
            continue
        network, why = _one_network(ctx, device, allowed)
        if network is None:
            counts["unplaced"].append(why)
            continue
        if ctx.mode(network) == "off":
            if not is_again:
                counts["off"] += 1
            continue
        labels = inst.get("labels") or {}
        iface = next((labels[k] for k in INTERFACE_LABELS if labels.get(k)), "")
        if not is_again:
            # An alert Mercury's own run caused (a recovery's shutdown fires Interface down)
            # opens no incident of its own (the operator's record of a switch, 2026-11-16):
            # only a verified run that configured the interface it names explains it, and a
            # hold is a wait (`attribution.alert_attribute`; the correctness review's G6-H1).
            # Its key is kept out of ``seen``, so each read judges it again: once the run's
            # window closes, or the hold ends on a run that touched another port or failed, it
            # is sighted.
            from modules.heal import attribution as AT
            fired = (_epoch(inst.get("active_at")) or _epoch(inst.get("starts_at")) or now)
            try:
                if AT.alert_attribute(network, device, iface, fired, now)["by"] in (
                        AT.MERCURY, AT.HELD):
                    counts["mercury"] += 1
                    withheld.add(key)
                    continue
            except Exception as exc:                  # noqa: BLE001 (sighted as before)
                log.warning("heal: whose the alert on %s was could not be read: %s", device,
                            exc)
        # Known noise (C534): an alert whose lines are every one a message a person classified
        # on this device's platform opens no incident and reopens none, so nothing is mailed.
        # Judged from the lines the reader kept (`grafana_alerts.line_messages`), and kept out
        # of ``seen`` like Mercury's own, so a line it does not cover opens one.
        if inst.get("line_messages"):
            from modules import known_noise as KN
            if network not in noise:
                noise[network] = KN.in_force(network)["records"]
            judged = KN.judge(inst["line_messages"], noise[network])
            if judged["all"]:
                counts["known_noise"] = counts.get("known_noise", 0) + 1
                if not is_again:
                    withheld.add(key)
                log.info("heal: an alert on %s in %s opens no incident: %s", device, network,
                         judged["words"])
                continue
        again_words, reopens = "", ""
        if is_again:
            if network not in held:
                got = incidents.read(network)
                held[network] = (None if got.get("state") == "unreadable"
                                 else got.get("incidents") or [])
            if held[network] is None:
                continue                      # unreadable: nothing is judged, nothing opened
            closed = _closed_holding(held[network], f"alert:{key}")
            done = list(resighted.get(key) or [])
            if not closed or _resight_mark(closed) in done:
                continue
            if closed.get("fixed"):
                # The operator's item 4 (2026-11-15): an incident closed on its fix's own
                # verified device check is never reopened by its alert still firing. Within
                # `waits.HEAL_BOUNDS["alert-after-fix"]` that is the alert catching up; past it,
                # Needs attention's "the alert didn't clear after a verified fix" is the finding
                # (`attention._heal_alert_after_fix_rows`), never a new incident.
                continue
            redone[key] = (done + [_resight_mark(closed)])[-RESIGHT_MARKS_KEPT:]
            reopens = closed["id"]
            again_words = (f"; it still fires and no open incident holds it: its incident "
                           f"{closed['id']} closed at {closed.get('closed_at') or '?'} "
                           f"({str(closed.get('closed_why') or '').split(':', 1)[0] or '?'})")
        far = far_ends(ctx.intents(network), device, iface) if iface else []
        at = (_epoch(inst.get("active_at")) or _epoch(inst.get("starts_at")) or now)
        on = f" on {iface}" if iface else ""
        silenced = " (silenced in Grafana)" if inst.get("silenced_by") else ""
        # `alerted`: the device the alert fired on, whose interface `interface` is: a far
        # end's trigger is judged on it (`act.judge`, C3130), never on the far end itself.
        base = {"kind": "alert", "epoch": at, "at": _iso(at), "source": store,
                "rule": inst.get("rule") or "", "interface": iface, "alerted": device}
        if placed_at:
            base["address"] = placed_at
        if labels.get(SLA_LABEL):
            # An IP SLA probe's alert: the device its operation probes, by committed intent, so
            # a change there takes it (C2816: a change on one router failed another's probe of
            # it, and the prober, at intent, opened an incident of its own;
            # `incidents._fold_target`).
            from modules.nsot.ip_sla_policy import probe_target

            target = probe_target(ctx.intents(network), device, labels[SLA_LABEL])
            if target:
                base["probe_target"] = target
        if inst.get("absence"):
            # An alert on its data's absence fires once its rule's whole window has held no
            # data, so its condition began about that window before it fired (C2869: a
            # heartbeat rule looks back 750 s): the fold judges it by that start
            # (`incidents._fold_target`), never by when it was seen.
            window = int((rule_by_uid.get(inst.get("rule_uid")) or {}).get(
                "query_window_seconds") or inst.get("window_seconds") or 0)
            if window > 0:
                base["began_epoch"], base["began_window_s"] = at - window, window
        if inst.get("device_from") == "line":
            # A rule that reads the device's log lines (its device taken from the message,
            # `grafana_alerts.device_source`): the window it read when it started firing, so
            # a port's fix can tell its own line's alert from another cause's (C4080,
            # `errdisable.beyond_port`).
            rule = rule_by_uid.get(inst.get("rule_uid")) or {}
            base["reads_lines"] = {
                "window_s": int(rule.get("query_window_seconds") or 0),
                "interval_s": int(rule.get("interval_seconds") or 0)}
            if inst.get("line_messages"):
                # The messages of the lines that fired it, as the reader read them (C534): the
                # incident's Known noise… offers them after the alert stops firing.
                base["line_messages"] = inst["line_messages"]
        if labels.get("nmas") == "telemetry" and labels.get("subscription"):
            # A lost telemetry stream (scripts/nmas-telemetry-rules' labels): its subscription,
            # and how long its alert takes to see a stopped stream, for the stream runbook
            # (C2828, `diagnose_stream.stream_of`).
            base["subscription"] = str(labels["subscription"])
            if labels.get("detect_seconds"):
                base["detect_seconds"] = str(labels["detect_seconds"])
        # Seen again: the incident it reopens (C3702, `incidents._reopen_firing`), never a new
        # one while that one can take it.
        again = {"reopens": reopens} if reopens else {}
        out.append((network, device, dict(
            base, key=f"alert:{key}", related=far, **again,
            words=(f"the alert {inst.get('rule') or '?'} fired on {device}{on}{silenced}"
                   + (f": {inst['absence']}" if inst.get("absence") else "") + again_words))))
        for end in far if not is_again else ():
            out.append((network, end, dict(
                base, key=f"alert:{key}:{end}", related=[device],
                words=(f"the alert {inst.get('rule') or '?'} fired on {device}{on}{silenced}; "
                       f"{end} is the far end committed intent names for it"))))
    if redone or resighted:
        kept = {k: v for k, v in dict(resighted, **redone).items() if k in keys}
        _move(lambda d: d.setdefault("resighted", {}).__setitem__(store, kept))
    if withheld:
        _move(lambda d: d.setdefault("seen", {}).__setitem__(
            store, sorted(set((d.get("seen") or {}).get(store) or []) - withheld)))
    return _deliver(ctx, out, counts)


def from_adjacencies(store: str, value: dict, now: float = None) -> dict:
    """The `adjacencies` step: each adjacency down for its two reads, once an episode."""
    from modules.readers.adjacencies import PERSIST_READS

    now = time.time() if now is None else float(now)
    down = {f"{k}|{e.get('since')}": e for k, e in ((value or {}).get("adjacencies") or {}).items()
            if int(e.get("reads") or 0) >= PERSIST_READS}
    seen = set((_cursors().get("seen") or {}).get(store) or [])
    _move(lambda d: d.setdefault("seen", {}).__setitem__(store, sorted(down)))
    new = [(k, e) for k, e in down.items() if k not in seen]
    if not new:
        return _counts()
    ctx, counts, out = _Context(now), _counts(), []
    for ident, e in new:
        network = e.get("list") or ""
        if ctx.mode(network) == "off":
            counts["off"] += 1
            continue
        devices = sorted(e.get("devices") or [])
        at = _epoch(e.get("since")) or now
        for d in devices:
            out.append((network, d, {
                "kind": "adjacency", "key": "adj:" + _key(ident, d), "epoch": at,
                "at": _iso(at), "source": store, "protocol": e.get("protocol") or "",
                "related": [x for x in devices if x != d],
                "words": (f"the {e.get('protocol') or 'routing'} adjacency "
                          f"{' – '.join(devices)} is down since {e.get('since')} "
                          f"({e.get('reads')} reads)")}))
    return _deliver(ctx, out, counts)


def from_adjacency_log(store: str, value: dict, now: float = None, *, planned=None,
                       receipts=None) -> dict:
    """The `adjacency-log` step: each logged drop newer than the store's cursor that no planned
    restart or deploy explains, both ends; and each new duplicate router-id episode (C2446)."""
    from modules import attention as A

    now = time.time() if now is None else float(now)
    adj = (value or {}).get("adjacencies") or {}
    seen = (_cursors().get("cursors") or {}).get(store)
    new = [(k, a, d) for k, a in adj.items() for d in a.get("drops") or []
           if seen is None or float(d.get("epoch") or 0) > float(seen)]
    episodes = _duplicate_episodes(store, value)
    if not new and not episodes:
        return _counts()
    if new:
        _move(lambda doc: doc.setdefault("cursors", {}).__setitem__(
            store, max(float(d.get("epoch") or 0) for _k, _a, d in new)))
    ctx, counts, out = _Context(now), _counts(), []
    _duplicate_triggers(store, episodes, ctx, counts, out)
    if planned is None and new:
        from modules import restarts
        planned = restarts.planned_rows()
    if receipts is None:
        from modules.heal import attribution
        receipts = attribution._receipts
    for k, a, d in sorted(new, key=lambda x: float(x[2].get("epoch") or 0)):
        network, device = a.get("list") or "", a.get("device") or ""
        if ctx.mode(network) == "off":
            counts["off"] += 1
            continue
        peers = ctx.peers(network)
        if A._explained(d, a, planned, receipts, peers):
            counts["explained"] += 1
            continue
        peer = peers.get(str(a.get("neighbor") or ""), "")
        at = float(d.get("epoch") or 0)
        # C2823: the drop's own facts, kept for the decision to name its cause (the interface
        # it was logged on, the neighbour, who logged it and why). ``port``, never
        # ``interface``: a logged drop is not a link's symptom (`decide._symptom`).
        base = {"kind": "adjacency_log", "epoch": at, "at": d.get("at") or _iso(at),
                "source": store, "protocol": a.get("protocol") or "",
                "port": a.get("interface") or "", "neighbor": str(a.get("neighbor") or ""),
                "peer": peer, "logged_by": device, "reason": d.get("reason") or "",
                "words": (f"{device} logged its {a.get('protocol')} adjacency to "
                          f"{a.get('neighbor')}" + (f" ({peer})" if peer else "")
                          + f" down at {d.get('at') or _iso(at)}: {d.get('reason') or ''}")}
        out.append((network, device, dict(base, key="adjlog:" + _key(k, at),
                                          related=[peer] if peer else [])))
        if peer and peer != device:
            out.append((network, peer, dict(base, key="adjlog:" + _key(k, at, peer),
                                            related=[device])))
    return _deliver(ctx, out, counts)


def _duplicate_episodes(store: str, value: dict) -> list:
    """C2446: each device's duplicate router-id report with a line newer than the store's
    cursor, ``[(group key, group, device, report, episode start)]``, the cursors moved. One
    EPISODE per device and id: a report whose first line in the window comes more than the
    reader's quiet time after the last line consumed starts a new one; any other continues the
    episode under way (a gap inside the window is not seen, and continues it)."""
    from modules.readers import adjacency_log as AL

    dups = (value or {}).get("duplicates") or {}
    if not dups:
        return []

    def change(doc):
        held = doc.setdefault("duplicates", {}).setdefault(store, {})
        out = []
        for k, g in sorted(dups.items()):
            for device, r in sorted((g.get("reports") or {}).items()):
                last, first = float(r.get("last_epoch") or 0), float(r.get("first_epoch") or 0)
                was = held.get(f"{k}|{device}") or {}
                if was and last <= float(was.get("last") or 0):
                    continue
                start = (first if not was or first - float(was.get("last") or 0)
                         > AL.QUIET_SECONDS else float(was.get("episode") or first))
                held[f"{k}|{device}"] = {"last": last, "episode": start}
                if not was or start != float(was.get("episode") or 0):
                    out.append((k, g, device, r, start))
        return out

    return _move(change)


def _duplicate_triggers(store: str, episodes: list, ctx, counts: dict, out: list) -> None:
    """Each new episode a trigger on the device that logged it, and on each device committed
    intent gives a neighbour address it named (both ends, as a logged drop's)."""
    for k, g, device, r, start in episodes:
        network = g.get("list") or ""
        if ctx.mode(network) == "off":
            counts["off"] += 1
            continue
        peers = ctx.peers(network)
        named = sorted({peers.get(a, "") for a in r.get("neighbors") or []} - {"", device})
        claimers = sorted(set(g.get("reports") or {}) - {device})
        rid, proto = g.get("router_id") or "", g.get("protocol") or "OSPF"
        base = {"kind": "duplicate_router_id", "epoch": start, "at": _iso(start),
                "source": store, "protocol": proto, "router_id": rid,
                "words": (f"{device} logged a duplicate {proto} router-id {rid}"
                          + "".join(f" from {a}" + (f" ({peers[a]})" if peers.get(a) else "")
                                    for a in r.get("neighbors") or [])
                          + "".join(f" on {i}" for i in r.get("interfaces") or [])
                          + f" since {_iso(start)}")}
        related = sorted(set(named) | set(claimers))
        out.append((network, device, dict(base, key="dup:" + _key(k, device, start),
                                          related=related)))
        for peer in named:
            if peer not in claimers:
                out.append((network, peer, dict(base, key="dup:" + _key(k, device, start, peer),
                                                related=[device])))


def _link_fingerprint(graph: dict) -> str:
    from modules.readers.topology_graph import _link_key

    keys = sorted(f"{layer}:{_link_key(layer, l)}"
                  for layer, links in ((graph or {}).get("layers") or {}).items()
                  for l in links or [])
    return _key(*keys) if keys else ""


def from_topology(store: str, value: dict, now: float = None) -> dict:
    """The `topology-graph` step: when each network's observed link set (each layer's links,
    their states aside) last changed, for the topology hold. The first sighting is no change:
    the set was not watched before it."""
    from modules.integration_groups import network_names
    from modules.readers.topology_graph import network_of

    now = time.time() if now is None else float(now)
    if not (value or {}).get("configured"):
        return _counts()
    found = {}
    for name in network_names():
        try:
            graph = network_of(value, name)
        except Exception:
            graph = None
        if graph is not None:
            found[name] = _link_fingerprint(graph)

    def change(doc):
        sets = doc.setdefault("link_sets", {})
        moved = []
        for name, fp in found.items():
            was = sets.get(name)
            if was is None:
                sets[name] = {"fingerprint": fp, "first_seen": _iso(now), "changed_at": "",
                              "changed_epoch": 0}
            elif was.get("fingerprint") != fp:
                sets[name] = dict(was, fingerprint=fp, changed_at=_iso(now), changed_epoch=now)
                moved.append(name)
        return moved

    moved = _move(change)
    return dict(_counts(), link_sets_changed=moved)


def after_drift_record(network: str, result: dict, now: float = None) -> dict:
    """The drift record's trigger (`DriftChecker.record`): each device the run found departed,
    its read kept as the incident's first; and each device the run READ at its golden
    (``clean_devices``, C2813) ends the incident standing on a departure it judged before that
    read (`clean_ended`). A run that names no device read clean (one recorded before the field,
    or a run that read none) ends nothing: absence is not evidence of a clean read."""
    now = time.time() if now is None else float(now)
    ctx, counts, out = _Context(now), _counts(), []
    drifted = (result or {}).get("drifted_devices") or []
    clean = (result or {}).get("clean_devices") or []
    if not drifted and not clean:
        return counts
    if ctx.mode(network) == "off":
        counts["off"] += len(drifted)
        return counts
    counts["ended"] = clean_ended(network, result, now)
    if not drifted:
        return counts
    for e in drifted:
        host = e.get("hostname") or ""
        at = float(e.get("read_at") or now)
        read = {"epoch": at, "at": _iso(at), "state": "drifted",
                "departure": e.get("departure") or "", "changed_lines": e.get("changed_lines"),
                "error": "", "by": f"the drift check ({(result or {}).get('triggered_by')})"}
        out.append((network, host, {
            "kind": "drift", "key": f"drift:{host}@{at}", "epoch": at, "at": _iso(at),
            "source": "drift-check", "read": read,
            "words": (f"the drift check ({(result or {}).get('triggered_by') or '?'}) found "
                      f"{host} differs from its saved config ({e.get('changed_lines')} line(s))")}))
    return _deliver(ctx, out, counts)


def clean_ended(network: str, result: dict, now: float) -> list:
    """C2813: each device the drift run read at its golden (``clean_devices``, each with its
    ``read_at``) whose incident stands on a departure from that golden (`incidents.
    ends_at_golden`) and was decided BEFORE the read is ended: nothing to heal, the run named
    (`decide.end_standing`). Returns the decisions recorded. Never raises: a failure is
    logged, and the incident stands until the next run reads it."""
    from modules.heal import decide, incidents

    by = (result or {}).get("triggered_by") or "?"
    ended = []
    for e in (result or {}).get("clean_devices") or []:
        host = (e or {}).get("hostname") or ""
        at = float((e or {}).get("read_at") or 0)
        try:
            inc = incidents.standing_of(network, host) if host else {}
            s = inc.get("standing") or {}
            if not inc or not at or at <= float(s.get("epoch") or 0):
                continue
            if incidents.unreadable_stand(s):
                from modules.heal import act, errdisable
                # C4289: decided while the device could not be read; read now at its golden,
                # it stands on its symptoms, which `detect._standing` judges (never closed
                # here: a symptom still there keeps it). C4290: with no symptom to read (no
                # symptom trigger, no port trigger), the read itself ends it, below. A port
                # trigger (an err-disable line or a port's alert), classified or not yet, keeps
                # it: a clean configuration read says nothing about a port's state (the third
                # review's finding).
                judged = decide.judged_triggers(inc)
                if act.symptom_triggers(judged) or \
                        any(t.get("kind") in errdisable.PORT_TRIGGERS for t in judged) or \
                        (errdisable.of_record(inc) or {}).get("state") == "classified":
                    incidents.stand_on_symptoms(network, inc["id"], (
                        f"the drift check ({by}) read {host} at its saved config at {_iso(at)}"),
                        now=now, decision=s.get("decision") or "")
                    continue
            elif not incidents.ends_at_golden(s):
                continue
            from modules.heal.incidents import needs_proof
            if needs_proof(s):
                # The review's finding 2: an incident a heal could not confirm ends only with
                # proof: the drift run's read asks for Mercury's confirmation read instead.
                from modules.heal import act
                act.request_confirm(network, inc["id"], (
                    f"the drift check ({by}) read {host} at its saved config at {_iso(at)}"))
                continue
            # The correctness review's G4-D3 (C3966): a read at a golden that departs from
            # intent leaves the device off its intent, so it ends nothing; judged as the
            # confirmation read judges it (`act.golden_not_proof`), on the golden read now.
            nothing = decide.golden_ends_nothing(network, host)
            if nothing:
                log.info("heal: %s's clean read in %s ends nothing: %s", host, network,
                         nothing)
                continue
            d = decide.end_standing(
                network, inc["id"],
                (f"nothing to heal: the drift check ({by}) read {host} at its saved config at "
                 f"{_iso(at)}, after its decision {s.get('decision') or '?'}, so "
                 + ("what it stood on, that the device could not be read, no longer stands"
                    if incidents.unreadable_stand(s) else
                    "the departure it judged no longer stands")),
                now=now, by=f"the drift check ({by})",
                read_words=(f"{host} read by the drift check ({by}) at {_iso(at)}: at its "
                            "golden"), decision=s.get("decision") or "")
        except Exception as exc:
            log.error("heal: %s's clean read in %s did not end its incident: %s: %s", host,
                      network, type(exc).__name__, exc)
            continue
        if d:
            ended.append(d["id"])
    return ended


def _counts() -> dict:
    return {"sighted": 0, "mercury": 0, "off": 0, "explained": 0, "unplaced": [],
            "failed": [], "incidents": []}


def _deliver(ctx: _Context, out: list, counts: dict) -> dict:
    """Sight each ``(network, device, trigger)`` and wake the detect pass."""
    from modules.heal import detect, held, incidents

    for network, device, trigger in out:
        if trigger.get("kind") == "drift":
            # Round 2, item 3 (the operator, 2026-11-16): a heal's incident closes at Fixed,
            # before its golden is committed, so a departure read while its tail runs, or read
            # before it was fixed, is the one it healed: not sighted, said in the log.
            from modules.heal import act
            try:
                held = act.tail_holds(network, device, float(trigger.get("epoch") or 0),
                                      now=ctx.now)
            except Exception as exc:                  # noqa: BLE001 (sighted, as before)
                log.warning("heal: whether %s's tail runs could not be read: %s", device, exc)
                held = ""
            if held:
                counts["tailing"] = counts.get("tailing", 0) + 1
                log.info("heal: a departure of %s in %s is not sighted: %s", device, network,
                         held)
                continue
        try:
            got = incidents.sight(network, device, trigger, now=ctx.now,
                                  radius_of=ctx.radius_of(network))
        except Exception as exc:
            counts["failed"].append(f"{device} in {network}: {type(exc).__name__}: {exc}")
            log.error("heal: a trigger on %s in %s was not recorded: %s: %s", device, network,
                      type(exc).__name__, exc)
            # A refusal is the trigger's own fault and would be refused again (C3333).
            if not isinstance(exc, incidents.Refused):
                held.hold_trigger(network, device, trigger, f"{type(exc).__name__}: {exc}",
                                  ctx.now)
            continue
        counts["sighted"] += 1
        counts["incidents"].append(got)
        if trigger.get("read") and got["action"] != "duplicate":
            try:
                incidents.record_read(network, got["incident"], device, trigger["read"])
            except Exception as exc:
                log.error("heal: %s's read in %s was not kept: %s", device, network, exc)
    if counts["sighted"]:
        detect.wake()
    if counts["sighted"] or counts["failed"] or counts["unplaced"]:
        log.info("heal: triggers: %d sighted, %d Mercury's own, %d where healing is off, %d "
                 "unplaced, %d failed", counts["sighted"], counts["mercury"], counts["off"],
                 len(counts["unplaced"]), len(counts["failed"]))
    return counts


STEPS = {"heal-detect": from_syslog, "grafana-alerts": from_alerts,
         "adjacencies": from_adjacencies, "adjacency-log": from_adjacency_log,
         "topology-graph": from_topology}
