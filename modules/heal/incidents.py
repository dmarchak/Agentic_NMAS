"""Heal incidents: one per cause, each a device to check, and the per-network heal lock (board
H, part H2; docs/HEAL_TO_INTENT.md sections 3 and 4). Deterministic; no device, no AI.

**What an incident is.** Each trigger asks one question, "check this device now" (section 3);
none of them heals. A trigger is SIGHTED into its network's incidents (`sight`): the device's
open incident takes it, or a new one opens. An incident holds its device, its triggers (each
with its kind, time, source and words), the reads the detect pass made of it
(`modules/heal/detect.py`) and, once the grace period settles, how it settled. Its states:
- ``watching``: open, its reads being made (detect's);
- ``ready``: settled (`grace.SETTLED_STATES`), waiting for the decision. **This is where H2
  ends and H3 begins:** `ready` lists them, and the decision takes one with `claim`;
- ``claimed``: the decision has it (H3, then H4's act and verify); it closes it, or leaves it
  standing;
- ``standing`` (C2813): decided, and its cause still stands: a dry run's would-heal, a can't
  fix, or a hold a person resolves (no until); or (C3870) an act whose outcome was anything
  but healed, or a healed act whose tail then failed (`reopen`), its standing record marked
  ``act``. It stays OPEN, so the rules below still hold
  for it: a symptom arriving later on another device folds into it (its blast radius, its far
  end) within `FOLD_STANDING_S` of its decision, and a later trigger of the same cause joins
  it (`sight`). Its ``standing`` names the
  decision, its outcome and the departure it judged, and ``on``: ``departure`` (the device
  had departed from its golden) or ``symptom`` (it was at its golden, with a symptom: a Tier 3
  can't-fix). What happens next:
  - a drift record of THE SAME departure joins it: no second incident, no second decision;
  - any other cause (a configuration change, a person's revert, a drift record of another
    departure) sends it back to ``watching``, judged again after the grace period as a ready
    incident is (`_rejudge`); read again with the same departure, it stands on its decision
    again (`restand`), never a second decision of the same thing;
  - it closes when the device is read back at its golden or intent: a later decision of
    nothing to heal, a drift run that read the device at its golden after its decision (an
    ``on: departure`` incident, `triggers.after_drift_record`), or, for ``on: symptom``, every
    symptom it named read gone and quiet for the flap window (`detect`'s standing step, and
    the can't-fix notice's diagnosis, C2825); and when self-healing is turned off;
- ``closed``: with why. Closed incidents are kept, the newest `CLOSED_KEPT`, each pruned one
  leaving its tombstone (`PRUNED_KEPT`, C4524); the step log (H6) is the record.

**One incident per device at a time:** a device is the device of at most one open incident, or
a member attached to one, never both and never two.

**One incident per cause: the fold** (PHASE8_PLAN 20.5). A trigger is a CAUSE (the device
itself changed: a configuration-change line from outside Mercury, or the drift record) or a
SYMPTOM (an alert, an adjacency down, a logged adjacency drop). A symptom on a device with no
open incident of its own is ATTACHED to an open incident when:
- the incident's device is the far end of the symptom's link (an adjacency, or an alert naming
  an interface: the trigger's ``related``); or
- the incident's device CHANGED and the symptom's device is inside its blast radius
  (`blast_radius.radius`: the devices Mercury loses reach to without it, from committed
  intent's IPv4 subnets; a radius that cannot be judged, IPv6 alone included, folds nothing
  and says why). A port event (`PORT_EVENT_KINDS`, C3845) is never folded by this rule: it
  is its port's own, so only the network model's link at that port (its ``related``,
  `triggers._Context.port_far_ends`) attaches it to a change on another device.
A cause on a device with no incident opens one and takes in the open symptom-only incidents its
radius or its links hold. A cause on an attached member makes it the incident's device when the
incident's own device only showed a symptom (the member changed, the device it was attached to
did not); when both changed, the member is moved to an incident of its own and each names the
other (``related``): a cause spanning devices is the decision's to refuse (section 5, Tier 4).
An attached device is still read, and is never healed on its own.

**The per-network lock** (`HealLock`): one detect pass or decision per network at a time,
across processes, an exclusive `flock` the kernel releases with its holder, refused by name
(`HealBusy`, the holder's who, what and when), never waited on: `scheduled_rotation.RunLock`'s
pattern. The store itself is written under its own `filestore.PathLock`, so a trigger from a
reader's thread is never refused by a pass in progress.
"""

import json
import logging
import os
import threading
import time
import uuid
from modules import filestore

log = logging.getLogger(__name__)

STORE_DIR = "heal"
FILE = "incidents.json"
LOCK_FILE = "heal.lock"
VERSION = 1
#: The closed incidents kept in the working store (the step log, H6, is the record). Past it,
#: the oldest of the most repeated (`pruned_first`, C4582) goes first: 200 closed from
#: 2026-11-17 to 2026-12-12 at the fleet's mixed rate, but 5.7 days when one alert repeated
#: about 30 times a day held 196 of them; repeats now crowd out only each other.
CLOSED_KEPT = 200
#: Each closed incident pruned past `CLOSED_KEPT` leaves its tombstone in the store's
#: ``pruned`` (`TOMBSTONE_KEYS` of its record), the newest `PRUNED_KEPT`, so its page and
#: Incidents read it as its kept record read (C4524: a router's incident, closed with its fix, was
#: pruned 2026-12-12 16:05 UTC and read "needs a person" from its step log's failed act). 1000
#: is about four months of closes at the rate measured (200 closed from 2026-11-17 to
#: 2026-12-12); past it, `incident_page.with_past_kept`'s rule reads it.
PRUNED_KEPT = 1000
TOMBSTONE_KEYS = ("id", "network", "device", "state", "opened_at", "closed_at", "closed_why",
                  "fixed", "folded_into")
#: The newest triggers and reads kept on one incident; the count seen is kept beside them.
TRIGGERS_KEPT = 100
READS_KEPT = 20
#: The newest closes an incident keeps of its alert still firing after them (``resighted``,
#: `_reopen_firing`, C3702); the count is kept beside them (``resighted_seen``).
RESIGHTS_KEPT = 20
#: The newest tail failures an open incident keeps attached (``tails``, `reopen`, ruling 17;
#: C4115: the list had no bound); the count is kept beside them (``tails_seen``). Each
#: tail's own step log row and Needs attention item stay whatever this keeps.
TAILS_KEPT = 20

CAUSE_KINDS = ("config_change", "drift")
SYMPTOM_KINDS = ("alert", "adjacency", "adjacency_log", "duplicate_router_id",
                 # A port event's own syslog line (`triggers.ERRDISABLE_KIND`, 2026-11-16).
                 "errdisable")
KIND_WORDS = {"config_change": "a configuration change from outside Mercury",
              "drift": "the drift check found it differing from its saved config",
              "alert": "a firing alert", "adjacency": "a routing adjacency down",
              "adjacency_log": "a logged routing adjacency drop",
              "duplicate_router_id": "a duplicate OSPF router-id logged",
              "errdisable": "a port err-disabled, by its own syslog line"}
#: C3845: the symptoms that are a port's own event (an err-disable, BPDU guard's block, a
#: port-security violation, `triggers.PORT_EVENT_LINES`): attached to another device's change
#: only by the network model's link at the port (the trigger's ``related``), never by the
#: changed device's blast radius.
PORT_EVENT_KINDS = ("errdisable",)
OPEN_STATES = ("watching", "ready", "claimed", "standing")
STATES = OPEN_STATES + ("closed",)
#: The decision's outcomes that leave an incident standing (C2813): the cause is still there
#: after them. ``held`` stands only without an until (a person resolves it); with one it is
#: deferred (`defer`). ``heal`` and ``propose`` stay claimed for H4 and H5; every other
#: outcome closes it.
STANDS = ("would_heal", "cant_fix", "held")
#: How long after its decision a standing incident takes in a symptom on ANOTHER device (its
#: blast radius, its far end): 2.5 times the longest measured, H11's W7 (a lost telemetry
#: stream 99 s after its changed neighbour's decision; W2's alert 64 s, W3's IP SLA alert 57
#: and 89 s). Later, the symptom is
#: judged on its own, so a decision that stood for days never swallows an unrelated fault. A
#: trigger on the incident's own device, or a member's, always joins it.
FOLD_STANDING_S = 250.0


class HealBusy(Exception):
    """Another detect pass or decision holds the network: ``holder`` says who, what and when."""

    def __init__(self, network: str, holder: dict):
        self.network, self.holder = network, holder or {}
        super().__init__(
            f"self-healing on {network} is busy: {self.holder.get('trigger') or '?'} by "
            f"{self.holder.get('actor') or 'an unrecorded caller'} since "
            f"{self.holder.get('started_at') or 'an unrecorded time'} (pid "
            f"{self.holder.get('pid') or '?'}); one at a time per network, so nothing was "
            "started")


class Refused(ValueError):
    """A change to an incident refused, in words."""


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def incident_href(network: str, incident_id: str, *, device: str) -> str:
    """The incident's page, as Mercury's own path (the ONE place an incident's address is
    built: the operator, 2026-11-12, objective 2: "the can't-fix email ... links to the
    incident"; overnight item 5: "so the email and Needs attention link to one place per
    incident"). That is the incident's own page, /v2/incident/<id> on its network
    (routes/incident_v2.py, its first slice in 331722b5), which draws the incident's
    five-stage card from the step log after any restart. ``""`` without a device or an id: no
    link is better than one to the wrong page (*device* stays required, so a caller that
    knows no device links nowhere)."""
    from urllib.parse import quote

    if not device or not incident_id:
        return ""
    return (f"/v2/incident/{quote(incident_id, safe='')}"
            f"?list={quote(network or '', safe='')}")


def _dir(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), STORE_DIR)


def path(network: str) -> str:
    return os.path.join(_dir(network), FILE)


class HealLock:
    """One detect pass or decision per network at a time, across processes; a second raises
    `HealBusy` naming the first, never waits."""

    def __init__(self, network: str, actor: str, trigger: str):
        self.network, self.actor, self.trigger, self.fd = network, actor, trigger, None

    def __enter__(self):
        import fcntl

        from modules.nsot import listref

        if not listref.exists(self.network):
            raise Refused(f"{self.network} is no network, so it is not healed")
        lock = os.path.join(_dir(self.network), LOCK_FILE)
        filestore.make_dirs(os.path.dirname(lock))
        fd = os.open(lock, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            text = os.read(fd, 1 << 16).decode("utf-8", "replace")
            os.close(fd)
            try:
                holder = json.loads(text) if text.strip() else {}
            except ValueError:
                holder = {}
            raise HealBusy(self.network, holder) from None
        os.ftruncate(fd, 0)
        os.write(fd, json.dumps({"pid": os.getpid(), "actor": self.actor,
                                 "trigger": self.trigger,
                                 "started_at": _iso(time.time())}).encode())
        self.fd = fd
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            import fcntl
            try:
                os.ftruncate(self.fd, 0)
                fcntl.flock(self.fd, fcntl.LOCK_UN)
            finally:
                os.close(self.fd)
                self.fd = None
        return False


# ── The store ───────────────────────────────────────────────────────────────────────────────

def _empty() -> dict:
    return {"version": VERSION, "incidents": []}


def tombstone(inc: dict) -> dict:
    """What a closed record pruned from the store keeps (`TOMBSTONE_KEYS`, C4524)."""
    return {k: inc[k] for k in TOMBSTONE_KEYS if k in inc}


def read(network: str, kept: bool = False) -> dict:
    """*network*'s incidents: ``{"state": "ok"|"absent"|"unreadable", "incidents", "pruned",
    "error"}``, oldest first; ``pruned`` the tombstones of closed records pruned past
    `CLOSED_KEPT` (C4524). A read creates nothing; absent and unreadable are different facts.

    *kept* (C4633): the store as last parsed in this process, while the file's identity is
    unchanged (`filestore.file_ident`; every write replaces the file): the heal loop and Needs
    attention read it some 25 times in 45 s at rest, 14.5 ms a parse of Default's 0.68 MB (on
    the host, 2026-12-22). The lists are the caller's own, the incident records in them
    shared, so only a reader that changes no record it is given asks for it."""
    from modules import filestore

    p = path(network)
    if not os.path.exists(p):
        return {"state": "absent", "incidents": [], "pruned": [], "error": ""}
    ident = filestore.file_ident(p) if kept else None
    if ident is not None:
        with _held_lock:
            held = _held.get(p)
        if held is not None and held[0] == ident:
            return {"state": "ok", "incidents": list(held[1]), "pruned": list(held[2]),
                    "error": ""}
    try:
        with open(p, encoding="utf-8") as fh:
            doc = json.load(fh)
        got = {"state": "ok", "incidents": list(doc.get("incidents") or []),
               "pruned": list(doc.get("pruned") or []), "error": ""}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "incidents": [], "pruned": [],
                "error": f"{network}'s heal incidents cannot be read ({type(exc).__name__})"}
    if ident is not None:
        with _held_lock:
            _held[p] = (ident, tuple(got["incidents"]), tuple(got["pruned"]))
        got = dict(got, incidents=list(got["incidents"]), pruned=list(got["pruned"]))
    return got


#: Each store file as a kept read last parsed it: its path, then (identity, incidents,
#: tombstones), C4633.
_held: dict = {}
_held_lock = threading.Lock()


def _mutate(network: str, fn):
    """Read, change and replace *network*'s store under its lock; *fn(doc)* changes it in place
    and returns the answer. A store that cannot be read raises `filestore.StoreUnreadable`
    (and is preserved), never replaced by an empty one. A network that does not exist is
    refused: a write creates no network."""
    from modules import filestore
    from modules.nsot import listref

    if not network or not listref.exists(network):
        raise Refused(f"{network or 'no network'} is no network, so nothing is recorded for it")
    p = path(network)
    with filestore.PathLock(p):
        doc = filestore.read_json_for_write(p, empty=_empty())
        doc.setdefault("incidents", [])
        out = fn(doc)
        closed = [i for i in doc["incidents"] if i.get("state") == "closed"]
        if len(closed) > CLOSED_KEPT:
            gone = pruned_first(closed, len(closed) - CLOSED_KEPT)
            drop = {i["id"] for i in gone}
            doc["incidents"] = [i for i in doc["incidents"] if i["id"] not in drop]
            doc["pruned"] = (list(doc.get("pruned") or [])
                             + [tombstone(i) for i in gone])[-PRUNED_KEPT:]
        filestore.write_atomic(p, json.dumps(doc, indent=1, sort_keys=True))
    return out


def repeat_of(inc: dict) -> tuple:
    """What makes closed incidents repeats of each other for pruning: its device, and its first
    trigger's kind and alert rule (``""`` for a trigger that is no alert's)."""
    first = (inc.get("triggers") or [{}])[0] or {}
    return (inc.get("device") or "", first.get("kind") or "", first.get("rule") or "")


def pruned_first(closed: list, n: int) -> list:
    """The *n* closed incidents to prune from *closed* (oldest first, as the store holds them):
    each the oldest of the repeats (`repeat_of`) that hold the most kept, so one noisy alert
    crowds out only itself (C4582: 196 of Default's 200 were the two switches' "Critical syslog
    received", and the history reached back 5.7 days). Repeats of equal count give up the
    oldest record among them, so a store with no repeats prunes its oldest, as before."""
    groups, order = {}, {}
    for pos, inc in enumerate(closed):
        groups.setdefault(repeat_of(inc), []).append(inc)
        order[id(inc)] = pos
    gone = []
    for _ in range(max(0, n)):
        if not groups:
            break
        key = max(groups, key=lambda k: (len(groups[k]), -order[id(groups[k][0])]))
        gone.append(groups[key].pop(0))
        if not groups[key]:
            del groups[key]
    return sorted(gone, key=lambda i: order[id(i)])


def _open(doc: dict) -> list:
    return [i for i in doc["incidents"] if i.get("state") in OPEN_STATES]


def _where(doc: dict, device: str) -> tuple:
    """``(incident, member)`` holding *device*: as its device (member None), as an attached
    member, or ``(None, None)``."""
    for inc in _open(doc):
        if inc.get("device") == device:
            return inc, None
        for m in inc.get("attached") or []:
            if m.get("device") == device:
                return inc, m
    return None, None


def _keys(inc: dict) -> set:
    out = {t.get("key") for t in inc.get("triggers") or []}
    for m in inc.get("attached") or []:
        out |= {t.get("key") for t in m.get("triggers") or []}
    return out


def _push(holder: dict, trigger: dict) -> None:
    holder.setdefault("triggers", []).append(trigger)
    holder["triggers_seen"] = int(holder.get("triggers_seen") or 0) + 1
    if len(holder["triggers"]) > TRIGGERS_KEPT:
        holder["triggers"] = holder["triggers"][-TRIGGERS_KEPT:]


def _drill(network: str, device: str, now: float, tag="look") -> dict:
    """The fault-drill tag, at creation and in the same write (the operator's decision,
    2026-11-11; `fault_drills.tag_for`): ``{"fault_drill": {...}}`` when *device* at *now* is
    inside a declared, unexpired drill, else ``{}``. *tag* given (a member moved to an
    incident of its own, or folded into another) is the record's own tag, carried: never
    looked up again."""
    from modules import fault_drills

    if tag == "look":
        tag = fault_drills.tag_for(network, device, now)
    return {fault_drills.FIELD: tag} if tag else {}


def _new(network: str, device: str, trigger: dict, now: float, tag="look") -> dict:
    return {"id": "hi-" + uuid.uuid4().hex[:12], "network": network, "device": device,
            "state": "watching",
            "cause": "change" if trigger["kind"] in CAUSE_KINDS else "symptom",
            "opened_at": _iso(now), "opened_epoch": now, "updated_at": _iso(now),
            "triggers": [], "triggers_seen": 0, "reads": [], "attached": [], "related": [],
            "fold": {}, "settled": None, **_drill(network, device, now, tag)}


def _member(network: str, device: str, trigger: dict, now: float, why: str) -> dict:
    return {"device": device, "attached_at": _iso(now), "why": why, "triggers": [trigger],
            "triggers_seen": 1, "reads": [], **_drill(network, device, now)}


def _cut(radius_of, device: str) -> tuple:
    """``(devices cut, why)`` for *device*'s blast radius, or ``(None, why)`` when it cannot be
    judged."""
    if radius_of is None:
        return None, "no blast radius was given"
    try:
        got = radius_of(device) or {}
    except Exception as exc:
        return None, f"{device}'s blast radius could not be judged ({type(exc).__name__}: {exc})"
    if got.get("state") != "known":
        return None, got.get("why") or f"{device}'s blast radius is not known"
    return set(got.get("cut") or []), (f"{len(got.get('cut') or [])} device(s) Mercury loses "
                                       f"reach to without {device}, "
                                       f"{got.get('why') or 'from committed intent'}")


def _too_late(inc: dict, now: float) -> str:
    """Why a symptom on ANOTHER device at *now* does not fold into *inc*, a standing incident
    decided more than `FOLD_STANDING_S` ago, or ``""``: a symptom that late is judged on its
    own, never swallowed by a decision made before it (C2813)."""
    s = inc.get("standing") or {}
    if inc.get("state") != "standing" or now - float(s.get("epoch") or now) <= FOLD_STANDING_S:
        return ""
    return (f"{inc['device']}'s {inc['id']} stood on its decision since {s.get('at')}, more than "
            f"{int(FOLD_STANDING_S)} s before this symptom, so it is judged on its own")


def _fold_target(doc: dict, device: str, trigger: dict, radius_of, now: float = None) -> tuple:
    """``(incident, why)``: the open incident a symptom on *device* folds into, or ``(None,
    why)``. A standing incident takes a symptom on another device only within
    `FOLD_STANDING_S` of its decision (`_too_late`), judged by when the symptom began: an
    alert on its data's absence carries ``began_epoch``, its firing less its rule's window
    (C2869), and any other symptom began when it is seen."""
    now = time.time() if now is None else float(now)
    began = trigger.get("began_epoch")
    if isinstance(began, (int, float)) and not isinstance(began, bool):
        now = min(now, float(began))
    related = set(trigger.get("related") or [])
    # C2816: an IP SLA probe's alert folds into the device its operation probes, as a link's
    # alert folds into its far end (`triggers` sets it from committed intent).
    target = trigger.get("probe_target") or ""
    whys = []
    for inc in _open(doc):
        if inc.get("device") in related or (target and inc.get("device") == target):
            late = _too_late(inc, now)
            if late:
                whys.append(late)
                continue
            if inc.get("device") not in related:
                return inc, (f"{target} is the device {device}'s IP SLA probe measures, by "
                             "committed intent")
            return inc, (f"{inc['device']} is the far end of the link this "
                         f"{KIND_WORDS.get(trigger['kind'], trigger['kind'])} names")
    if trigger.get("kind") in PORT_EVENT_KINDS:
        # C3845 (the operator, 2026-11-16): a port event is its port's own (what is plugged into
        # it), so it folds into another device's change only where the network model links
        # that device to the port (the trigger's ``related``, above), never by reach or time.
        return None, "; ".join(whys + [
            f"a port event on {device} folds only into a change on the far end of its port's "
            "link in the network model, and no open incident's device is"])
    for inc in _open(doc):
        if inc.get("cause") != "change":
            continue
        late = _too_late(inc, now)
        if late:
            whys.append(late)
            continue
        cut, why = _cut(radius_of, inc["device"])
        if cut is None:
            whys.append(why)
            continue
        if device in cut:
            return inc, (f"{device} is inside {inc['device']}'s blast radius ({why}), and "
                         f"{inc['device']} changed")
        whys.append(f"{device} is not inside {inc['device']}'s blast radius ({why})")
    return None, ("; ".join(whys) if whys else "no open incident's device changed, and none is "
                  "the far end of its link")


def _absorb(doc: dict, inc: dict, radius_of, now: float) -> list:
    """Take into *inc* (its device just changed) every open symptom-only incident its blast
    radius or its links hold. Returns the devices taken."""
    cut, why = _cut(radius_of, inc["device"])
    inc["fold"] = {"state": "judged" if cut is not None else "not_judged", "why": why}
    taken = []
    for other in list(_open(doc)):
        if other is inc or other.get("cause") != "symptom" or other.get("state") != "watching":
            continue
        linked = any(inc["device"] in (t.get("related") or []) for t in other.get("triggers")
                     or [])
        # C2816: a probe's incident is taken by the device its probe measures.
        probed = any(t.get("probe_target") == inc["device"] for t in other.get("triggers") or [])
        # C3845: an incident of port events alone is taken only by its port's link.
        ports_only = all(t.get("kind") in PORT_EVENT_KINDS for t in other.get("triggers") or [])
        if not (linked or probed) and (ports_only or not (cut and other["device"] in cut)):
            continue
        reason = (f"{inc['device']} is the far end of its link" if linked else
                  f"{inc['device']} is the device {other['device']}'s IP SLA probe measures, by "
                  "committed intent, and it changed" if probed else
                  f"{other['device']} is inside {inc['device']}'s blast radius ({why}), and "
                  f"{inc['device']} changed")
        # A member keeps its own fault-drill tag: the one its incident took at creation.
        from modules import fault_drills
        tag = fault_drills.tag_of(other)
        m = {"device": other["device"], "attached_at": _iso(now), "why": reason,
             "triggers": list(other.get("triggers") or []),
             "triggers_seen": other.get("triggers_seen") or 0,
             "reads": list(other.get("reads") or []), "from_incident": other["id"],
             **({fault_drills.FIELD: tag} if tag else {})}
        inc.setdefault("attached", []).append(m)
        inc["attached"].extend(other.get("attached") or [])
        other.update(state="closed", closed_at=_iso(now), updated_at=_iso(now),
                     closed_why=f"folded into {inc['id']} ({inc['device']}): {reason}",
                     folded_into=inc["id"])
        taken.append(other["device"])
    return taken


def same_departure(standing: dict, trigger: dict) -> bool:
    """Whether *trigger* is a drift record of THE departure a standing incident's decision
    judged (C2813): both fingerprints present and equal (`drift_check.departure`, the masked
    differing lines). A departure the decision did not judge, or a read with none, is not the
    same: it is judged again."""
    if trigger.get("kind") != "drift":
        return False
    dep = (trigger.get("read") or {}).get("departure") or trigger.get("departure") or ""
    return bool(dep) and dep == (standing or {}).get("departure")


def _rejudge(inc: dict, trigger: dict, now: float) -> None:
    """A standing incident's device changed again (a configuration change, a revert, or a
    drift record of another departure): back to watching, judged again after the grace period
    as a ready incident is. ``stood`` keeps what it stood on (a read of the same departure
    stands on it again, `restand`); for a departure, the symptoms it held before this change
    were that departure's (``judged_from``: the decision judges only the symptoms after it,
    so a revert that puts the device back is nothing to heal, never a can't-fix on a symptom
    the reverted change caused). A symptom-only incident's symptoms are still its cause."""
    s = inc.get("standing") or {}
    inc.update(state="watching", settled=None, claimed=None, stood=s, standing=None,
               updated_at=_iso(now),
               unsettled={"at": _iso(now), "why": trigger.get("words") or "",
                          "from": f"standing on {s.get('decision') or '?'}"})
    if s.get("on") == "departure":
        inc["judged_from"] = float(trigger.get("epoch") or now)


def sight(network: str, device: str, trigger: dict, *, now: float = None,
          radius_of=None) -> dict:
    """Record *trigger* ("check *device* now") in *network*'s incidents: ``{"action",
    "incident", "words"}``, *action* one of ``opened``, ``added``, ``attached``, ``promoted``,
    ``moved``, ``reopened`` (its ``reopens``, `_reopen_firing`) or ``duplicate`` (a trigger
    already held, by its ``key``). *trigger* is
    ``{"kind", "key", "epoch", "at", "source", "words", "related"?, ...}``; *radius_of(device)*
    gives a device's blast radius (`blast_radius.radius`'s answer). On a STANDING incident
    (C2813) a symptom is ``added``; a drift record of the departure its decision judged is
    ``joined`` (no second decision); any other cause is ``rejudged``: back to watching."""
    now = time.time() if now is None else float(now)
    if trigger.get("kind") not in CAUSE_KINDS + SYMPTOM_KINDS:
        raise Refused(f"a trigger is one of {', '.join(CAUSE_KINDS + SYMPTOM_KINDS)}, not "
                      f"{trigger.get('kind')!r}")
    cause = trigger["kind"] in CAUSE_KINDS

    def change(doc):
        inc, member = _where(doc, device)
        if inc is not None and trigger.get("key") in _keys(inc):
            return {"action": "duplicate", "incident": inc["id"],
                    "words": f"{inc['id']} holds this trigger already"}
        if inc is not None and member is None:
            _push(inc, trigger)
            inc["updated_at"] = _iso(now)
            if cause and inc.get("cause") != "change":
                inc["cause"] = "change"
                _absorb(doc, inc, radius_of, now)
            if cause and inc.get("state") == "ready":
                # Settled on reads before this change: they no longer stand.
                inc.update(state="watching", settled=None,
                           unsettled={"at": _iso(now), "why": trigger.get("words") or ""})
            if inc.get("state") == "standing":
                s = inc.get("standing") or {}
                if not cause:
                    return {"action": "added", "incident": inc["id"],
                            "words": (f"{device}'s incident {inc['id']} takes it: it stands on "
                                      f"its decision {s.get('decision') or '?'}")}
                if same_departure(s, trigger):
                    return {"action": "joined", "incident": inc["id"],
                            "words": (f"{device}'s incident {inc['id']} takes it: the same "
                                      f"departure its decision {s.get('decision') or '?'} judged "
                                      f"({s['departure']}), so no second decision")}
                _rejudge(inc, trigger, now)
                return {"action": "rejudged", "incident": inc["id"],
                        "words": (f"{device} changed again, so its incident {inc['id']} is judged "
                                  f"again after the grace period (it stood on "
                                  f"{s.get('decision') or '?'})")}
            return {"action": "added", "incident": inc["id"],
                    "words": f"{device}'s incident {inc['id']} takes it"}
        if inc is not None:
            if not cause:
                _push(member, trigger)
                inc["updated_at"] = _iso(now)
                return {"action": "attached", "incident": inc["id"],
                        "words": f"{device} is attached to {inc['id']} ({inc['device']})"}
            if inc.get("cause") != "change" and inc.get("state") == "watching":
                # The member changed; the device it was attached to only showed a symptom.
                # Each keeps the fault-drill tag its device took at creation: the incident
                # now the member's device carries the member's, the old device its own.
                from modules import fault_drills
                was, own = fault_drills.tag_of(inc), fault_drills.tag_of(member)
                old = {"device": inc["device"], "attached_at": _iso(now),
                       "why": f"{device} changed, and this device only showed a symptom",
                       "triggers": inc.get("triggers") or [],
                       "triggers_seen": inc.get("triggers_seen") or 0,
                       "reads": inc.get("reads") or [], **_drill(network, "", now, was)}
                inc["attached"] = [m for m in inc["attached"] if m is not member] + [old]
                inc.pop(fault_drills.FIELD, None)
                inc.update(device=device, cause="change", reads=member.get("reads") or [],
                           triggers=member.get("triggers") or [],
                           triggers_seen=member.get("triggers_seen") or 0,
                           updated_at=_iso(now), **_drill(network, "", now, own))
                _push(inc, trigger)
                _absorb(doc, inc, radius_of, now)
                return {"action": "promoted", "incident": inc["id"],
                        "words": f"{device} changed, so it is {inc['id']}'s device now"}
            inc["attached"] = [m for m in inc["attached"] if m is not member]
            # The member's own tag, from when it was attached: never looked up again.
            from modules import fault_drills
            new = _new(network, device, trigger, now, tag=fault_drills.tag_of(member))
            new["reads"] = member.get("reads") or []
            new["triggers"] = member.get("triggers") or []
            new["triggers_seen"] = member.get("triggers_seen") or 0
            _push(new, trigger)
            why = (f"{device} and {inc['device']} both changed: a cause spanning devices")
            new["related"].append({"incident": inc["id"], "device": inc["device"], "why": why})
            inc.setdefault("related", []).append({"incident": new["id"], "device": device,
                                                  "why": why})
            doc["incidents"].append(new)
            return {"action": "moved", "incident": new["id"],
                    "words": f"{device} moved from {inc['id']} to its own {new['id']}: {why}"}
        if not cause:
            target, why = _fold_target(doc, device, trigger, radius_of, now)
            if target is not None:
                target.setdefault("attached", []).append(_member(network, device, trigger, now,
                                                                 why))
                target["updated_at"] = _iso(now)
                return {"action": "attached", "incident": target["id"],
                        "words": f"{device} is attached to {target['id']} ({target['device']}): "
                                 f"{why}"}
        if trigger.get("reopens"):
            back = _reopen_firing(doc, device, trigger, now)
            if back is not None:
                return back
        new = _new(network, device, trigger, now)
        _push(new, trigger)
        if not cause:
            new["fold"] = {"state": "not_folded", "why": why}
        doc["incidents"].append(new)
        if cause:
            _absorb(doc, new, radius_of, now)
        return {"action": "opened", "incident": new["id"],
                "words": f"{device}'s incident {new['id']} opened"}

    return _mutate(network, change)


def _reopen_firing(doc: dict, device: str, trigger: dict, now: float):
    """C3702 (the operator, 2026-11-14: "while an alert episode fires, exactly one incident is
    open for it ... reopens the same incident"): an alert still firing after the incident
    holding it closed (*trigger*'s ``reopens``, `triggers.from_alerts`) reopens THAT incident,
    its id kept, back to ``watching`` with the trigger, so it is judged again as any new
    trigger is; the close it undoes is kept on it (``resighted``, the newest `RESIGHTS_KEPT`,
    ``resighted_seen`` counting them all), so an alert that keeps coming back is one recurring
    record on one incident, never a new incident each time and never a stop. ``None`` (a new
    incident opens, as before) when that incident is gone from the store, is open or closed
    on its fix's verified check (never reopened by its alert: Needs attention's alert-after-fix
    row says it), holds no part for *device*, or any device it held is in another open incident
    now (one incident per device)."""
    inc = next((i for i in doc["incidents"] if i.get("id") == trigger.get("reopens")), None)
    if inc is None or inc.get("state") != "closed" or inc.get("fixed"):
        return None
    members = inc.get("attached") or []
    holder = inc if inc.get("device") == device else next(
        (m for m in members if m.get("device") == device), None)
    busy = [d for d in [inc.get("device")] + [m.get("device") for m in members]
            if _where(doc, d)[0] is not None]
    if holder is None or busy:
        log.info("heal: %s's alert does not reopen %s: %s", device, inc.get("id"),
                 f"{', '.join(busy)} in another open incident" if busy
                 else "it holds no part for the device")
        return None
    gone = {"closed_at": inc.get("closed_at"), "closed_why": str(inc.get("closed_why") or "")[:300],
            "reopened_at": _iso(now), "epoch": now, "words": (trigger.get("words") or "")[:300]}
    inc["resighted"] = ((inc.get("resighted") or []) + [gone])[-RESIGHTS_KEPT:]
    inc["resighted_seen"] = int(inc.get("resighted_seen") or 0) + 1
    for k in ("closed_at", "closed_why") + CONFIRM_FIELDS:
        inc.pop(k, None)
    inc.update(state="watching", claimed=None, settled=None, standing=None, stood=None,
               updated_at=_iso(now))
    _push(holder, trigger)
    return {"action": "reopened", "incident": inc["id"],
            "words": (f"{device}'s incident {inc['id']} reopens: its alert still fires after it "
                      f"closed at {gone['closed_at'] or '?'} (reopened "
                      f"{inc['resighted_seen']} time(s))")}


def reopened_at(inc: dict) -> float:
    """When *inc* last reopened because its alert still fired (`_reopen_firing`), as an epoch;
    0.0 if never. A can't-fix recorded before it no longer stands: the incident is judged
    again, and its next decision says what stands (C3702; Needs attention's can't-fix rows).
    PURE."""
    return max((float(g.get("epoch") or 0) for g in (inc or {}).get("resighted") or []),
               default=0.0)


def _find(doc: dict, incident_id: str) -> dict:
    for inc in doc["incidents"]:
        if inc.get("id") == incident_id:
            return inc
    raise Refused(f"no heal incident {incident_id} is held")


def record_read(network: str, incident_id: str, device: str, got: dict) -> dict:
    """Keep one read the detect pass made of *device* (the incident's device or a member) on
    the incident. *got* is ``{"epoch", "at", "state", "departure", "changed_lines", "error",
    "by"}``: no configuration text, ever."""
    keep = {k: got.get(k) for k in ("epoch", "at", "state", "departure", "changed_lines",
                                     "error", "by")}

    def change(doc):
        inc = _find(doc, incident_id)
        holder = inc if inc.get("device") == device else next(
            (m for m in inc.get("attached") or [] if m.get("device") == device), None)
        if holder is None:
            raise Refused(f"{device} is not in {incident_id}")
        holder.setdefault("reads", []).append(keep)
        holder["reads"] = holder["reads"][-READS_KEPT:]
        inc["updated_at"] = keep.get("at") or inc.get("updated_at")
        return inc

    return _mutate(network, change)


#: The classifications an incident's record may keep, by field (R4: a problem classified from
#: the incident's own evidence; G7's err-disabled port, `heal.errdisable.FIELD`).
PROBLEM_FIELDS = ("errdisable",)


def record_problem(network: str, incident_id: str, field: str, classified: dict) -> dict:
    """Keep the problem *incident_id*'s own evidence was classified as (R4) under *field*, one
    of `PROBLEM_FIELDS`, on its record: the classification and the device read confirming it,
    never a configuration's text. A closed incident is not changed."""
    if field not in PROBLEM_FIELDS:
        raise Refused(f"an incident keeps a classification under {', '.join(PROBLEM_FIELDS)}, "
                      f"and {field!r} was given")
    keep = json.loads(json.dumps(classified or {}))

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") not in OPEN_STATES:
            raise Refused(f"{incident_id} is {inc.get('state')}, so its problem is not "
                          "classified again")
        inc[field] = keep
        return inc

    return _mutate(network, change)


def record_grace(network: str, incident_id: str, grace: dict) -> dict:
    """Keep the configuration grace a named person's change started (the operator, 2026-11-16:
    a decision, not a silent timer) on *incident_id*'s record as ``grace``: ``{"person",
    "change_epoch", "until", "lines", "told"}``. A closed incident is not changed."""
    keep = json.loads(json.dumps(grace or {}))

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") in OPEN_STATES:
            inc["grace"] = keep
        return inc

    return _mutate(network, change)


def settle(network: str, incident_id: str, judged: dict, now: float = None) -> dict:
    """The grace period settled *incident_id* (`grace.judge`'s answer, a settled state): it is
    ``ready`` for the decision."""
    from modules.heal.grace import SETTLED_STATES

    now = time.time() if now is None else float(now)
    if judged.get("state") not in SETTLED_STATES:
        raise Refused(f"{judged.get('state')!r} does not settle an incident (only "
                      f"{', '.join(SETTLED_STATES)} do)")

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") != "watching":
            raise Refused(f"{incident_id} is {inc.get('state')}, not watching")
        inc.update(state="ready", updated_at=_iso(now),
                   settled={"how": judged["state"], "words": judged.get("words") or "",
                            "at": _iso(now), "first": judged.get("first"),
                            "second": judged.get("second"),
                            "operands": judged.get("operands") or {}})
        return inc

    return _mutate(network, change)


def ready(network: str) -> list:
    """**The seam H3 takes:** *network*'s incidents ready for the decision, oldest first, each
    whole (its device, triggers, reads, members, how it settled). A read; it creates nothing.
    An unreadable store raises `filestore.StoreUnreadable`: no incident is never the answer to a
    store that could not be read."""
    from modules.filestore import StoreUnreadable

    got = read(network)
    if got["state"] == "unreadable":
        raise StoreUnreadable(got["error"])
    return [i for i in got["incidents"] if i.get("state") == "ready"]


def claim(network: str, incident_id: str, *, by: str, now: float = None) -> dict:
    """The decision (H3) takes a ready incident: ``claimed`` by *by*, refused when it is not
    ready (another took it, or a change after it settled sent it back to watching)."""
    now = time.time() if now is None else float(now)

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") != "ready":
            raise Refused(f"{incident_id} is {inc.get('state')}, not ready, so it is not taken")
        inc.update(state="claimed", claimed={"by": by, "at": _iso(now)}, updated_at=_iso(now))
        return inc

    return _mutate(network, change)


def lift(network: str, incident_id: str, now: float = None) -> dict:
    """A deferral whose hold no longer holds (`detect._hold_lifted`) ends now: the grace period
    restarts now, never at the old deferral's end (the operator, 2026-11-16)."""
    now = time.time() if now is None else float(now)

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") != "watching" or float(inc.get("defer_until") or 0) <= now:
            return inc
        inc.update(defer_until=now, updated_at=_iso(now),
                   deferred=dict(inc.get("deferred") or {}, lifted=_iso(now)))
        return inc

    return _mutate(network, change)


def defer(network: str, incident_id: str, until: float, why: str, now: float = None,
          quiet: bool = False, guard=None) -> dict:
    """The decision (H3) sends a claimed incident back to watching until *until* (a planned
    window's end and its settle time, the topology hold's end, a person working): no read
    before it, and the grace period restarts at it (`detect.outside_changes`), so the decision
    sees the device as it is after it, never as it was inside it. *quiet* (C2825): deferred
    because its symptom read gone inside the flap window, which is done once an incident
    (``quiet_deferred``), so a link still flapping is told about after one window, never
    deferred for ever."""
    now = time.time() if now is None else float(now)
    if not (why or "").strip():
        raise Refused("an incident is deferred with why, and none was given")

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") not in ("claimed", "ready"):
            raise Refused(f"{incident_id} is {inc.get('state')}, so it is not deferred")
        inc.update(state="watching", settled=None, claimed=None, updated_at=_iso(now),
                   defer_until=float(until), deferred={"at": _iso(now), "until": _iso(until),
                                                        "why": why, "guard": guard})
        if quiet:
            inc["quiet_deferred"] = True
        return inc

    return _mutate(network, change)


def stand(network: str, incident_id: str, decision: dict = None, *, settled: dict = None,
          now: float = None, on: str = None, act: bool = False) -> dict:
    """C2813: a claimed incident whose decision leaves its cause standing (`STANDS`) stays
    open, ``standing`` on *decision* (``{"id", "outcome", "words", "departure"}``). Its
    departure is the decision's, else the one its grace period settled on; ``on`` is
    ``symptom`` when the grace period found the device at its golden, else ``departure``
    (*on* given: that one). *decision* None puts back a standing incident taken by
    `take_standing` (a decision that could not be recorded).

    *act* (C3870, the operator, 2026-11-16: "Only 'healed' closes an incident"): an act's
    outcome other than healed stands too, its standing record marked ``act`` and its
    ``outcome`` the act's (`act.OUTCOMES`, never a decision's: `STANDS` names those), so R1
    sees it open (`fixit.auto.pending`) and the retry policy takes it once per trigger
    (`retry._in_population`)."""
    now = time.time() if now is None else float(now)

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") != "claimed":
            raise Refused(f"{incident_id} is {inc.get('state')}, not claimed, so it does not "
                          "stand")
        if decision is None:
            if not inc.get("standing") and needs_proof(inc.get("stood")):
                # The review's finding 5: an act's standing a re-decision would have closed
                # (halted, nothing) is put back on that act, never closed with no proof.
                inc["standing"], inc["stood"] = inc["stood"], None
            if not inc.get("standing"):
                raise Refused(f"{incident_id} stood on nothing, so it is not put back")
            inc.update(state="standing", claimed=None, updated_at=_iso(now))
            return inc
        how = ((settled if settled is not None else inc.get("settled")) or {})
        dep = (decision.get("departure") or (how.get("operands") or {}).get("departure")
               or "")
        # C3884: a decision's standing that replaces one whose heal could not be confirmed (an
        # act's, or one that replaced it) keeps that fact (``unconfirmed``), so its close still
        # asks for proof (`needs_proof`); ``act`` stays the outcome's kind (`act.OUTCOMES`).
        carried = not act and needs_proof(inc.get("standing") or inc.get("stood"))
        inc.update(state="standing", claimed=None, updated_at=_iso(now), stood=None,
                   standing={"decision": decision.get("id") or "",
                             "outcome": decision.get("outcome") or "",
                             "words": (decision.get("words") or "")[:300],
                             "at": _iso(now), "epoch": now, "departure": dep,
                             "guard": (decision.get("guard") or {}).get("guard"),
                             # The mode it was decided in (C3844: a dry run's would-heal
                             # is decided again once in Auto, `heal.retry.now_auto`).
                             "mode": decision.get("mode") or "",
                             # A port problem settled on its device read stands on its
                             # symptom too (`detect._settle_port`, 2026-11-16).
                             "on": on or ("symptom" if how.get("how") in ("at_golden",
                                                                          "confirmed")
                                          else "departure"),
                             **({"act": True} if act else {}),
                             **({"unconfirmed": True} if carried else {})})
        return inc

    return _mutate(network, change)


def needs_proof(standing) -> bool:
    """Whether *standing* (an incident's ``standing`` or ``stood`` record) is one whose heal
    could not be confirmed, so it ends only with proof, Mercury's confirmation read (the
    review's findings 2 and 5): an act's (``act``) or a decision's that replaced one
    (``unconfirmed``, C3884). The one test of it. PURE."""
    s = standing if isinstance(standing, dict) else {}
    return bool(s.get("act") or s.get("unconfirmed"))


def reopen(network: str, incident_id: str, decision_id: str, words: str, now: float = None,
           *, step: str = "", departure: str = "", on: str = None) -> dict:
    """C3870 (the operator, 2026-11-16: "A failed save/golden tail step reopens the
    incident"): a heal's incident closed at Fixed whose tail then failed goes back to
    ``standing``, its standing record an act's (``act``) with outcome ``tail_failed``, the
    failing *step* and *words* (the tail's flag), so R1 sees it open. Only an incident closed
    by THAT decision's healed close (its ``fixed`` names *decision_id*, or its ``closed_why``
    is that close's); anything else is refused, naming both. The close it undoes is kept as
    ``reopened``. Returns the incident the failure is on now.

    Its device in another open incident (one incident per device): the failure attaches to
    that incident instead (ruling 17, the operator, 2026-11-18: "A tail failure on a device
    already in an open incident attaches to that incident"; G4-D7), kept once on its
    ``tails``, which R1 reads (`fixit.auto.attached_tail_failures`); the
    closed incident stays closed, its ``tail_attached`` naming where it went."""
    now = time.time() if now is None else float(now)
    if not (words or "").strip():
        raise Refused("an incident is reopened with why, and none was given")

    def change(doc):
        inc = _find(doc, incident_id)
        why = str(inc.get("closed_why") or "")
        fixed = inc.get("fixed") or {}
        mine = (fixed.get("act") == decision_id
                or (why.startswith("healed:") and why.endswith(f"(decision {decision_id})")))
        if inc.get("state") != "closed" or not mine:
            raise Refused(
                f"{incident_id} is {inc.get('state')}, closed by "
                f"{fixed.get('act') or why[-40:] or 'nothing recorded'}, and only an incident "
                f"closed by decision {decision_id}'s healed close is reopened by its tail")
        other, _m = _where(doc, inc.get("device") or "")
        if other is not None:
            tails = other.setdefault("tails", [])
            if not any(t.get("decision") == decision_id for t in tails):
                # Its own device kept (C4113): an attached member's device is not the
                # incident's main device.
                tails.append({"incident": incident_id, "decision": decision_id,
                              "device": inc.get("device") or "",
                              "words": (words or "")[:300], "step": step or "",
                              "at": _iso(now), "epoch": now})
                other["tails"] = tails[-TAILS_KEPT:]
                other["tails_seen"] = int(other.get("tails_seen") or len(tails) - 1) + 1
                other["updated_at"] = _iso(now)
            inc["tail_attached"] = {"to": other["id"], "decision": decision_id,
                                    "at": _iso(now)}
            return other
        inc["reopened"] = {"at": _iso(now), "epoch": now, "decision": decision_id,
                           "closed_at": inc.get("closed_at"), "closed_why": why,
                           "fixed": dict(fixed) if fixed else None}
        for k in ("fixed", "closed_at", "closed_why"):
            inc.pop(k, None)
        inc.update(state="standing", claimed=None, updated_at=_iso(now), stood=None,
                   standing={"decision": decision_id, "outcome": "tail_failed",
                             "words": (words or "")[:300], "step": step or "",
                             "at": _iso(now), "epoch": now, "departure": departure or "",
                             "guard": None, "mode": "auto", "act": True,
                             # Its failed step (`act.ON_TAIL`), never a departure a drift
                             # run's read at the golden ends (the review, finding 2).
                             "on": on or "tail"})
        return inc

    return _mutate(network, change)


def restand(network: str, incident_id: str, judged: dict, now: float = None) -> dict:
    """C2813: a standing incident sent back to watching (`_rejudge`) whose grace period settled
    on THE departure its decision judged stands on that decision again: the device changed
    nothing that decision did not already judge, so there is no second decision of it."""
    now = time.time() if now is None else float(now)

    def change(doc):
        inc = _find(doc, incident_id)
        s = inc.get("stood") or {}
        dep = ((judged or {}).get("operands") or {}).get("departure") or ""
        if inc.get("state") != "watching" or not s.get("departure") or dep != s["departure"]:
            raise Refused(f"{incident_id} is {inc.get('state')}, and settled on "
                          f"{dep or 'no departure'} against {s.get('departure') or 'none'}, so "
                          "it does not stand again")
        inc.update(state="standing", stood=None, updated_at=_iso(now),
                   standing=dict(s, reread={"at": _iso(now),
                                            "words": (judged or {}).get("words") or ""}))
        return inc

    return _mutate(network, change)


def take_standing(network: str, incident_id: str, *, by: str, now: float = None,
                  states=("standing",), decision: str = "") -> dict:
    """A standing incident taken to be closed by what read its device back (`decide.
    end_standing`): ``claimed`` by *by*, refused when it is not in *states* (another took it,
    or a change sent it back to watching). *states* adds ``watching`` for a port read finding
    no problem before any decision (`detect._settle_port`). *decision*: the standing decision
    the read was judged against (C4293, as `stand_on_symptoms` compares it, C4291): a record
    decided again since, while the read was judged, is refused, so the new decision stands."""
    now = time.time() if now is None else float(now)

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") not in states:
            raise Refused(f"{incident_id} is {inc.get('state')}, not "
                          f"{' or '.join(states)}, so it is not taken")
        held = (inc.get("standing") or {}).get("decision") or ""
        if decision and held != decision:
            raise Refused(f"{incident_id} was decided again ({held or 'no decision'}, not "
                          f"{decision}) since the read, so it is not taken")
        inc.update(state="claimed", claimed={"by": by, "at": _iso(now),
                                             "from": inc.get("state")},
                   updated_at=_iso(now))
        return inc

    return _mutate(network, change)


def drill_of(network: str, incident_id: str, device: str = ""):
    """The fault-drill tag incident *incident_id* took at its creation (`fault_drills.tag_of`),
    or None: for the guards' callers that hold an incident's id, not its record (a bounce, a
    session clear). *device* an attached member of it: the member's own tag. An incident not
    found, or a store that cannot be read, is real: every guard applies to it."""
    from modules import fault_drills

    got = read(network)
    inc = next((i for i in got["incidents"] if i.get("id") == incident_id), None)
    if not inc:
        return None
    member = next((m for m in inc.get("attached") or [] if device and m.get("device") == device
                   and inc.get("device") != device), None)
    return fault_drills.tag_of(member if member is not None else inc)


def standing_of(network: str, device: str) -> dict:
    """*device*'s standing incident in *network*, as its device (a read), or ``{}``."""
    got = read(network)
    return next((i for i in got["incidents"] if i.get("state") == "standing"
                 and i.get("device") == device), {})


def ends_at_golden(standing: dict) -> bool:
    """Whether a read of the device AT ITS GOLDEN ends what *standing* stands on (C2813): a
    decision that judged a departure from the golden (a would-heal, a can't-fix, a hold of many
    devices or of the rate), never one at its golden with a symptom (the symptom is its cause,
    `detect`'s standing step reads it) and never guard 4's (its cause is a golden that departs
    from intent, which a device at that golden does not end). An unreadable device's can't-fix
    (`unreadable_stand`) is not ended by such a read: it stands on its symptoms then
    (`stand_on_symptoms`, C4289)."""
    s = standing or {}
    return s.get("on") == "departure" and bool(s.get("departure")) and s.get("guard") != 4


def unreadable_stand(standing: dict) -> bool:
    """Whether *standing* is a can't-fix the grace (guard 8) decided while the device could not
    be read (C4289): it settled ``unreadable`` or ``not_checkable``, which names no departure,
    so the record says ``on: departure`` with none, and neither a clean read
    (`ends_at_golden`) nor the symptom step (`detect._standing`) ever ended it."""
    s = standing or {}
    return s.get("on") == "departure" and not s.get("departure") and s.get("guard") == 8


def stand_on_symptoms(network: str, incident_id: str, why: str, now: float = None,
                      decision: str = "") -> dict:
    """C4289: an unreadable device's can't-fix (`unreadable_stand`) whose device has since
    been read at its golden stands on its symptoms from now on (``on: symptom``): what it stood
    on, that the device could not be read, no longer holds, and what is left are the symptoms
    it took in. `detect._standing` then ends it once every one reads gone (its golden at its
    intent), and a symptom still there keeps it standing, never closed. *decision*: the
    standing decision the read was judged against (C4291): a record decided again since is
    left as it is. Returns the incident, or ``{}`` when it no longer stands so."""
    now = time.time() if now is None else float(now)

    def change(doc):
        inc = next((i for i in doc["incidents"] if i.get("id") == incident_id), None)
        if inc is None or inc.get("state") != "standing" \
                or not unreadable_stand(inc.get("standing")):
            return {}
        if decision and (inc.get("standing") or {}).get("decision") != decision:
            return {}
        inc["standing"] = dict(inc["standing"], on="symptom", read_at=_iso(now),
                               read_why=why[:300])
        inc["updated_at"] = _iso(now)
        return inc

    return _mutate(network, change)


#: How many symptoms a drift's words name; the rest are counted.
DRIFT_SYMPTOMS_NAMED = 3


def drift_cases(network: str) -> dict:
    """C2824 (the operator, 2026-11-09): what self-healing holds about each device that CHANGED,
    for the drift row and the drift card to choose their actions by. A read: ``{"state",
    "error", "devices": {device: {"case", "who", "symptoms"}}}``, *state* the store's (``ok``,
    ``absent``, ``unreadable``). A device is here when it is the cause (a configuration change
    from outside Mercury, or the drift record) of an OPEN incident, standing ones included
    (C2813: a would-heal, a can't-fix or a hold leaves it open while its cause stands):
    - ``broke``: the incident also holds a symptom (an alert, an adjacency down, a logged drop,
      a duplicate router-id), on the device or on a device attached to it: a change from outside
      Mercury and something broke at the same time;
    - ``quiet``: it holds none.
    *who* says whose change it was in words: the configuration-change line's attribution (never
    Mercury's: `triggers.from_syslog` sights no change of Mercury's), the line's time and who
    the line names; or, with no such line, that Mercury holds no record of making it, so it is
    treated as from outside (the attribution rule: an unknown change is an outside one).
    *symptoms* names each symptom's device and kind."""
    got = read(network)
    out = {"state": got["state"], "error": got["error"], "devices": {}}
    for inc in got["incidents"]:
        if inc.get("state") not in OPEN_STATES:
            continue
        holders = [inc] + list(inc.get("attached") or [])
        seen, symptoms = set(), []
        for h in holders:
            for t in h.get("triggers") or []:
                if t.get("kind") in SYMPTOM_KINDS:
                    words = f"{h.get('device') or '?'}: {KIND_WORDS[t['kind']]}"
                    if words not in seen:
                        seen.add(words)
                        symptoms.append(words)
        for h in holders:
            changes = [t for t in h.get("triggers") or [] if t.get("kind") in CAUSE_KINDS]
            if not h.get("device") or not changes:
                continue
            lines = [t for t in changes if t["kind"] == "config_change"]
            out["devices"][h["device"]] = {"case": "broke" if symptoms else "quiet",
                                           "who": _change_words(lines[-1] if lines else None),
                                           "symptoms": symptoms}
    return out


def _change_words(trigger) -> str:
    """Whose change a configuration-change trigger records, in words (C2824); with none, that
    Mercury holds no record of making it."""
    if not trigger:
        return ("changed with no record of Mercury making it (no configuration-change line from "
                "it was received), so it is treated as from outside Mercury")
    by = (trigger.get("attribution") or {}).get("by")
    whose = ("from outside Mercury" if by != "unknown" else
             "by a change not known to be Mercury's (a record it is judged by could not be "
             "read), so treated as from outside Mercury")
    person = (trigger.get("person") or {}).get("words") or "the line names nobody"
    return f"changed {whose} at {trigger.get('at') or 'an unrecorded time'} ({person})"


def symptoms_words(symptoms: list) -> str:
    """The symptoms a drift's words name: the first `DRIFT_SYMPTOMS_NAMED`, the rest counted."""
    named = list(symptoms[:DRIFT_SYMPTOMS_NAMED])
    if len(symptoms) > DRIFT_SYMPTOMS_NAMED:
        named.append(f"{len(symptoms) - DRIFT_SYMPTOMS_NAMED} more")
    return "; ".join(named)


def close(network: str, incident_id: str, why: str, now: float = None, *,
          fixed: dict = None) -> dict:
    """Close the incident, saying *why*. *fixed* is the fix whose own device check verified it
    (`decide.end_standing`'s, from `detect.verified_fix`), kept on it as ``fixed``: an alert
    of its still firing then reopens nothing (`triggers.from_alerts`)."""
    now = time.time() if now is None else float(now)
    if not (why or "").strip():
        raise Refused("an incident is closed with why, and none was given")

    def change(doc):
        inc = _find(doc, incident_id)
        if inc.get("state") == "closed":
            return inc
        inc.update(state="closed", closed_at=_iso(now), closed_why=why, updated_at=_iso(now))
        if fixed:
            inc["fixed"] = dict(fixed)
        return inc

    return _mutate(network, change)


#: The confirmation records an incident keeps (`act.confirm_closed`): a closed incident's
#: (C3876) and a standing act's asked for (`want_confirm`).
CONFIRM_FIELDS = ("confirmed_closed", "confirm_wanted")


def claim_confirm(network: str, incident_id: str, now: float = None, *,
                  field: str = "confirmed_closed", due=None) -> dict:
    """C3876: take an incident for its confirmation (`act.confirm_closed`), under the store's
    lock: its *field* set to ``reading``, the record returned; ``{}`` when *due(incident, now)*
    (`act.confirm_due`'s judgement, asked again inside the lock) says it is not due, so two
    passes never both take it."""
    now = time.time() if now is None else float(now)
    if field not in CONFIRM_FIELDS:
        raise Refused(f"a confirmation is kept as {' or '.join(CONFIRM_FIELDS)}, not {field!r}")

    def change(doc):
        inc = _find(doc, incident_id)
        if due is None or not due(inc, now):
            return {}
        inc[field] = dict(inc.get(field) or {}, state="reading", at=_iso(now), epoch=now)
        return dict(inc)

    return _mutate(network, change)


def record_confirm(network: str, incident_id: str, result: dict, *, fixed: dict = None,
                   now: float = None, field: str = "confirmed_closed") -> dict:
    """C3876: what the confirmation found (its *field*: ``{"state", "words", "by",
    "decision", "at"}``) and, for a closed incident at intent, its proof (``fixed``, kept only
    where none is). The incident's state, ``closed_at`` and ``closed_why`` are never changed
    here: no reopen.

    C3888: a confirmation taken by `claim_confirm` (its record ``reading``) keeps when it was
    taken (``started_at``, ``started_epoch``) and its seconds (``took_s``) beside its end, so
    `act.CONFIRM_BOUND_S` can be set from a real confirmation's time; one recorded with no
    claim keeps neither."""
    now = time.time() if now is None else float(now)
    if field not in CONFIRM_FIELDS:
        raise Refused(f"a confirmation is kept as {' or '.join(CONFIRM_FIELDS)}, not {field!r}")

    def change(doc):
        inc = _find(doc, incident_id)
        taken = inc.get(field) or {}
        began = {}
        if taken.get("state") == "reading" and taken.get("epoch") is not None:
            start = float(taken["epoch"])
            began = {"started_at": _iso(start), "started_epoch": start,
                     "took_s": round(max(0.0, now - start), 1)}
        inc[field] = dict(result or {}, at=_iso(now), epoch=now, **began)
        if fixed and inc.get("state") == "closed" and not inc.get("fixed"):
            inc["fixed"] = dict(fixed)
        return inc

    return _mutate(network, change)


def want_confirm(network: str, incident_id: str, why: str, now: float = None, *,
                 again_s: float = 3600.0) -> bool:
    """The review's finding 2: a STANDING act incident a close would have ended is asked for
    its confirmation instead (``confirm_wanted`` ``wanted``, *why*), under the store's lock;
    False when it is not a standing act, one is already asked for or being read, or its last
    confirmation of the same act ended less than *again_s* ago (so a pass that sees the same
    clear read again never reads the device again each pass)."""
    now = time.time() if now is None else float(now)

    def declines(inc):
        rec = inc.get("confirm_wanted") or {}
        if inc.get("state") != "standing" or not needs_proof(inc.get("standing")):
            return True
        same = rec.get("decision") in (None, "", (inc.get("standing") or {}).get("decision"))
        return bool(same and (rec.get("state") in ("wanted", "reading")
                              or now - float(rec.get("epoch") or 0) < float(again_s)))

    def change(doc):
        inc = _find(doc, incident_id)
        if declines(inc):
            return False
        inc["confirm_wanted"] = {"state": "wanted", "why": (why or "")[:300], "at": _iso(now),
                                 "epoch": now,
                                 "decision": (inc.get("standing") or {}).get("decision") or ""}
        return True

    # C3885: read first, with no lock and no write: a pass that would decline (already asked
    # for, being read, within its hour, no standing act) returns at once and leaves the store
    # unwritten. Only one that would ask takes the lock, and asks the same question again
    # inside it (`change`), so a writer between the two reads is never overwritten. A store
    # that is not readable here, or an incident not found, goes the locked way as before (its
    # own refusal or `StoreUnreadable`).
    got = read(network)
    if got["state"] == "ok":
        inc = next((i for i in got["incidents"] if i.get("id") == incident_id), None)
        if inc is not None and declines(inc):
            return False
    return _mutate(network, change)


def close_watching(network: str, why: str, now: float = None) -> list:
    """Close every incident still watching, and every one standing on its decision (C2813).
    Returns their ids. No pass calls it since the correctness review's G4-D1 (C3880): Off
    closes nothing (`detect.run`), because a mode switch is no fix; the tests that build a
    closed incident still use it."""
    now = time.time() if now is None else float(now)
    shut = ("watching", "standing")
    got = read(network)
    if got["state"] != "ok" or not any(i.get("state") in shut for i in got["incidents"]):
        return []

    def change(doc):
        out = []
        for inc in doc["incidents"]:
            if inc.get("state") in shut:
                inc.update(state="closed", closed_at=_iso(now), closed_why=why,
                           updated_at=_iso(now))
                out.append(inc["id"])
        return out

    return _mutate(network, change)
