"""Adding the hosts found to NetBox as one operation (C2973; board "Hosts found", its preview,
refusals and result). `modules/nsot/hosts_found.py` compares; this module reads both sides,
plans exactly what a person chose, and writes it.

**The steps** (`STEPS`, named on the manual's page, docs/manual/how-it-works/hosts-found.md):
- ``read``: NetBox's records for the network (`export.collect`, read only) and the endpoint
  layer's stored answer (`endpoints.stored`);
- ``plan``: each chosen host by its MAC, under the name typed for it, with what it becomes; or a
  moved host's cable. The plan is the whole of what is written: nothing is decided later;
- ``confirm``: a verified person's, its one-time token bound to the plan's hash
  (`netbox_ops.authorize`, the one NetBox confirm: the master switch, the token, the plan made
  again from both sides read again, a moved one refused naming what moved);
- ``write``: one host at a time, through NetBox's write gate under this operation's own
  authority (decision 4): the device (role End host, tagged ``mercury-end-host``, no platform
  and no Primary IP, decision 3), its interface, its MAC, its addresses, its cable. A host whose
  write fails part-way has what was made for it removed again, so no half host is left;
- ``record``: the job's own record (`netbox_jobs`' store), which History draws.

**Mercury manages none of them**: nothing signs in to a host, and the inventory leaves the tag
out (`inventory.netbox_source`). Nothing is sent to a switch or a controller.
"""

import logging
import threading
import time

log = logging.getLogger(__name__)

STEPS = ("read", "plan", "confirm", "write", "record")
OPERATION = "hosts"
ROLE, MAKER, MODEL = "End host", "Generic", "Generic host"
#: The interface a found host is given: no read says what its own system calls it.
INTERFACE = "eth0"
#: NetBox keeps a MAC as an object of its own from this version on.
MAC_OBJECTS_FROM = (4, 2)
#: How many hosts one confirm adds: each is about ten requests, one after another.
MOST = 100


def _version(text: str) -> tuple:
    out = []
    for part in str(text or "").split("-")[0].split("."):
        if not part.isdigit():
            break
        out.append(int(part))
    return tuple(out)


def read(network: str, *, get=None, version=None) -> dict:
    """Both sides now: ``{"ok", "error", "network", "found", "body", "records", "mac_objects",
    "endpoints_at"}``. *get* and *version* replace the NetBox client in tests. Writes nothing."""
    from modules import endpoints as E
    from modules.nsot import export as X
    from modules.nsot import hosts_found as H

    out = {"ok": False, "error": "", "network": network}
    seen = E.stored(network)
    if seen["state"] != "read":
        return dict(out, error=f"the endpoint layer holds nothing for {network}: {seen['why']}")
    got = X.collect(network, get=get, version=version)
    if not got["ok"]:
        return dict(out, error=got["error"])
    body = X.body_of(got["records"])
    return dict(out, ok=True, body=body, records=got["records"],
                found=H.compare(body, seen["endpoints"],
                                stale_hours=E.stale_after_hours(network)),
                netbox_version=got["netbox_version"],
                mac_objects=_version(got["netbox_version"]) >= MAC_OBJECTS_FROM,
                endpoints_at=seen["read_at"])


def _ids(records: dict) -> dict:
    """``{(device, interface): interface id}`` and each device's site id."""
    names = {d.get("id"): d.get("name") for k in ("devices", "hosts") for d in records.get(k) or []}
    return {"interfaces": {(names.get((i.get("device") or {}).get("id")), i.get("name")): i["id"]
                           for i in records.get("interfaces") or []},
            "sites": {d.get("name"): (d.get("site") or {}).get("id")
                      for d in records.get("devices") or []}}


def _address_notes(proposals: list, holders) -> list:
    """The MACs of *proposals* an address of theirs keeps out, and each address NetBox already
    holds unassigned (its object taken, never a second one made): *holders(address)* is
    `netbox_ops.address_holders`' answer."""
    out = []
    for p in proposals:
        for a in p["addresses"]:
            for held in holders(a["address"].split("/")[0]):
                if held["held"]:
                    out.append((p, f"NetBox has {held['address']} on {held['device']} "
                                   f"{held['interface']}".rstrip()))
                else:
                    a.update(address=held["address"], id=held["id"], why="")
    return out


def candidates(facts: dict, holders) -> dict:
    """Every host that can be added now, and those an address keeps out: ``{"hosts":
    [proposal with its ids], "kept_out": [{"name", "mac", "why"}]}``."""
    from modules.nsot import hosts_found as H

    ids = _ids(facts["records"])
    hosts = []
    for row in facts["found"]["new"]:
        p = H.proposal(row, facts["body"])
        p.update(at=row["at"], link_local=row["link_local"],
                 interface_id=ids["interfaces"].get((p["switch"], p["interface"])),
                 site_id=ids["sites"].get(p["switch"]))
        hosts.append(p)
    out = {p["mac"]: why for p, why in _address_notes(hosts, holders)}
    return {"hosts": [p for p in hosts if p["mac"] not in out],
            "kept_out": [{"name": p["name"], "mac": p["mac"], "why": out[p["mac"]]}
                         for p in hosts if p["mac"] in out]}


def move(facts: dict, mac: str) -> dict:
    """What moving *mac*'s cable to where it is seen changes: ``{"name", "mac", "was", "at",
    "cable", "host_interface_id", "interface_id", "switch", "interface", "error"}``."""
    row = next((r for r in facts["found"]["moved"] if r["mac"] == mac), None)
    if row is None:
        at = next(((g, r) for g in facts["found"] for r in facts["found"][g]
                   if r.get("mac") == mac), (None, None))
        return {"mac": mac, "error": (
            f"{mac} is not on another port than NetBox has" if at[0] == "known" else
            f"{mac} is no host NetBox holds that is seen on another port now")}
    ids = _ids(facts["records"])
    held = next((i for h in facts["body"].get("hosts") or [] if h["name"] == row["name"]
                 for i in h["interfaces"] if i["mac"] == mac), None)
    mine = ids["interfaces"].get((row["name"], (held or {}).get("name")))
    out = {"name": row["name"], "mac": mac, "was": row["netbox_at"], "at": row["at"],
           "switch": row["switch"], "interface": row["interface"], "host_interface_id": mine,
           "interface_id": ids["interfaces"].get((row["switch"], row["interface"])),
           "cable": None, "side": "", "error": ""}
    for c in facts["records"].get("cables") or []:
        for side in ("a", "b"):
            for t in c.get(f"{side}_terminations") or []:
                if t.get("object_type") != "dcim.interface":
                    continue
                if t.get("object_id") == out["interface_id"]:
                    out["error"] = (f"NetBox has {row['at']} cabled already (cable {c['id']}): "
                                    "one port takes one cable")
                if t.get("object_id") == mine:
                    out.update(cable=c["id"], side="b" if side == "a" else "a")
    if not mine or not out["interface_id"]:
        out["error"] = f"NetBox's interface of {row['name'] if not mine else row['at']} was not read"
    return out


def plan(network: str, offered: list, picks: dict, names: list, mac_objects: bool) -> dict:
    """What a person chose of *offered* (`candidates`' hosts), exactly as it will be written:
    ``{"network", "hosts", "mac_objects", "refused": {mac: why}}``. *picks*: ``{mac: {"name",
    "on"}}``; *names*: the names NetBox holds.
    Pure: the hash the confirm binds is this dict's."""
    from modules.nsot import hosts_found as H

    taken, hosts, refused = {n.lower() for n in names}, [], {}
    for p in offered:
        pick = picks.get(p["mac"]) or {}
        if not pick.get("on"):
            continue
        name = str(pick.get("name") or "").strip()
        if not H.NAME.match(name):
            refused[p["mac"]] = (f"{name!r} is not a host's name: letters, digits, dots, hyphens "
                                 "and underscores, 64 at most" if name else "it has no name")
        elif name.lower() in taken:
            refused[p["mac"]] = f"NetBox, or this list, already has {name}"
        taken.add(name.lower())
        hosts.append(dict({k: p[k] for k in ("mac", "switch", "interface", "at", "cabled", "site",
                                             "interface_id", "site_id", "addresses")}, name=name))
    if len(hosts) > MOST:
        refused[""] = (f"{len(hosts)} hosts are chosen, and one confirm adds at most {MOST}: "
                       "untick some, then add the rest")
    return {"network": network, "hosts": hosts, "mac_objects": mac_objects, "refused": refused}


def move_plan(network: str, moving: dict) -> dict:
    return {"network": network, "move": moving}


def bound(p: dict) -> dict:
    """The part of a plan its confirm binds, in the shape the one NetBox confirm hashes
    (`netbox_authz.compute_plan_hash`): each device made or cable moved with everything its
    write uses, never why a name was refused."""
    m = p.get("move")
    if m:
        return {"updates" if m.get("cable") else "creates": [
            {"endpoint": "dcim/cables", "name": m.get("name", ""), "id": m.get("cable"),
             "payload": dict(m, network=p["network"])}]}
    return {"creates": [{"endpoint": "dcim/devices", "name": h["name"], "payload": dict(
        h, network=p["network"], mac_objects=p["mac_objects"])} for h in p["hosts"]]}


def moved_words(then: dict, now: dict) -> str:
    """What moved between the plan a person saw (*then*) and the same choice planned again
    (*now*), naming both sides."""
    if then.get("move") or now.get("move"):
        a, b = then.get("move") or {}, now.get("move") or {}
        return (f"{a.get('name')}'s cable was to go from {a.get('was')} to {a.get('at')}, and "
                + (b.get("error") or f"it would now go from {b.get('was')} to {b.get('at')}"))
    was = {h["mac"]: h for h in then.get("hosts") or []}
    now_by = {h["mac"]: h for h in now.get("hosts") or []}
    said = []
    for mac, h in was.items():
        n = now_by.get(mac)
        if n is None:
            said.append(f"{h['name']} ({mac}) is no longer a host to add")
        elif n["at"] != h["at"]:
            said.append(f"{h['name']} is now seen on {n['at']}, not {h['at']}")
        elif [a["address"] for a in n["addresses"]] != [a["address"] for a in h["addresses"]]:
            said.append(f"{h['name']}'s addresses are now "
                        f"{', '.join(a['address'] for a in n['addresses']) or 'none'}, not "
                        f"{', '.join(a['address'] for a in h['addresses']) or 'none'}")
        elif n != h:
            said.append(f"NetBox's record of {h['at']} changed")
    return "; ".join(said[:5]) or "what NetBox or the endpoint layer holds changed"


# --------------------------------------------------------------------------- the write

def _why_not() -> str:
    """Why the write that answered None on this thread did not land, as NetBox said it."""
    from modules.netbox_client import _drain_write_failures

    return next((f["error"] for f in reversed(_drain_write_failures())), "NetBox gave no reason")


def _shared(session, base: str) -> dict:
    """The role, type and tag every found host takes, made once where NetBox holds none."""
    from modules.netbox_client import (_ensure_device_role, _ensure_device_type,
                                       _ensure_manufacturer, _ensure_tag)
    from modules.nsot.export import HOST_TAG

    maker = _ensure_manufacturer(session, base, MAKER)
    return {"role": _ensure_device_role(session, base, ROLE)["id"],
            "type": _ensure_device_type(session, base, MODEL, maker["id"])["id"],
            "tag": _ensure_tag(session, base, HOST_TAG, HOST_TAG)["id"]}


def _write_host(session, base: str, h: dict, shared: dict, mac_objects: bool, made: list) -> None:
    """One host, in order: its device, interface, MAC, addresses and cable. *made* gets the
    device's id, then its MAC's, as soon as there is one, so a failure can be undone. Raises on
    any of them."""
    from modules.netbox_client import (_ensure_cable, _ensure_interface, _ensure_ip_address,
                                       _nb_patch, _nb_post)

    device = _nb_post(session, base, "dcim/devices/", {
        "name": h["name"], "site": h["site_id"], "role": shared["role"],
        "device_role": shared["role"], "device_type": shared["type"], "status": "active",
        "tags": [shared["tag"]]})
    made.append(device["id"])
    iface = _ensure_interface(session, base, device["id"], INTERFACE,
                              mac=None if mac_objects else h["mac"])
    if mac_objects:
        mac = _nb_post(session, base, "dcim/mac-addresses/", {
            "mac_address": h["mac"].upper(), "assigned_object_type": "dcim.interface",
            "assigned_object_id": iface["id"]})
        made.append(mac["id"])
        _nb_patch(session, base, f"dcim/interfaces/{iface['id']}/",
                  {"primary_mac_address": mac["id"]})
    for a in h["addresses"]:
        if a.get("id"):
            _nb_patch(session, base, f"ipam/ip-addresses/{a['id']}/",
                      {"assigned_object_type": "dcim.interface",
                       "assigned_object_id": iface["id"]})
        else:
            _ensure_ip_address(session, base, a["address"], iface["id"])
    if h["cabled"]:
        cable = _ensure_cable(session, base, "interface", h["interface_id"], "interface",
                              iface["id"], label=f"{h['at']} to {h['name']} {INTERFACE}")
        if cable is None:
            raise RuntimeError(f"its cable to {h['at']} was not made: {_why_not()}")
        # A port cabled to something else meanwhile is refused by the lookup itself
        # (`netbox_client.CabledElsewhere`, naming both ends and the cable, C1529): a cable
        # handed back joins this host's port and the switch's.


def write(network: str, p: dict, *, actor: str, authority: str) -> dict:
    """The confirmed plan, written: ``{"ok", "rows": [{"name", "mac", "ok", "id", "error",
    "left"}], "error"}``. One host after another: each stands or falls alone, and a failure's
    part-made host is removed again (`left` says what could not be)."""
    from modules import netbox_guard as nbg
    from modules.netbox_client import _nb_patch, _nb_ready

    ok, err, session, base = _nb_ready()
    if not ok:
        return {"ok": False, "rows": [], "error": f"NetBox could not be reached: {err}"}
    rows = []
    with nbg.for_list(network, actor=actor, authority=authority):
        m = p.get("move")
        if m:
            row = {"name": m["name"], "mac": m["mac"], "ok": True, "id": m["cable"], "error": "",
                   "left": ""}
            try:
                end = [{"object_type": "dcim.interface", "object_id": m["interface_id"]}]
                if m["cable"]:
                    _nb_patch(session, base, f"dcim/cables/{m['cable']}/",
                              {f"{m['side']}_terminations": end, "label":
                               f"{m['at']} to {m['name']}"[:100]})
                else:
                    from modules.netbox_client import _ensure_cable
                    if _ensure_cable(session, base, "interface", m["interface_id"], "interface",
                                     m["host_interface_id"],
                                     label=f"{m['at']} to {m['name']}") is None:
                        raise RuntimeError(_why_not())
            except Exception as exc:                  # noqa: BLE001 (said in the row)
                log.exception("hosts: %s's cable was not moved", m["name"])
                row.update(ok=False, error=str(exc)[:300])
            return {"ok": row["ok"], "rows": [row], "error": ""}
        try:
            shared = _shared(session, base)
        except Exception as exc:                      # noqa: BLE001 (said, nothing made)
            log.exception("hosts: the role, type or tag could not be made")
            return {"ok": False, "rows": [], "error": (
                f"the {ROLE} role, the {MODEL} type or the tag could not be made: {exc}")[:300]}
        for h in p["hosts"]:
            made, row = [], {"name": h["name"], "mac": h["mac"], "ok": True, "id": None,
                             "error": "", "left": ""}
            try:
                _write_host(session, base, h, shared, p["mac_objects"], made)
            except Exception as exc:                  # noqa: BLE001 (said in the row)
                log.warning("hosts: %s was not added to NetBox: %s", h["name"], exc)
                row.update(ok=False, error=str(exc)[:300])
                if made:
                    row["left"] = _undo(network, h["name"], made, actor, authority)
            else:
                row["id"] = made[0]
            rows.append(row)
    return {"ok": bool(rows) and all(r["ok"] for r in rows), "rows": rows, "error": ""}


def _undo(network: str, name: str, made: list, actor: str, authority: str) -> str:
    """Remove what a failed host's write made (*made*, `_write_host`'s), by the one per-device
    removal (only what Mercury created and tagged); "" when nothing is left, else what is. Its
    MAC goes with its interface in NetBox, so Mercury's record of it is dropped here."""
    from modules.netbox_client import remove_device_from_netbox
    from modules.netbox_guard import forget_created

    device_id = made[0]
    got = remove_device_from_netbox(network, name, actor=actor, netbox_id=device_id, authority=(
        f"{authority}: {name}'s write failed, so what it made is removed"))
    if got.get("ok") and got.get("complete"):
        for mac_id in made[1:]:
            forget_created(network, "dcim/mac-addresses", mac_id)
        return ""
    back = got.get("read_back") or {}
    left = [f"{o['endpoint']} #{o['id']} {o.get('name') or ''}".strip()
            + (" (not read back)" if o in (back.get("unreadable") or []) else "")
            for o in (back.get("still_there") or []) + (back.get("unreadable") or [])]
    return (f"part of {name} is still in NetBox (device {device_id}): "
            f"{got.get('error') or '; '.join([f['name'] for f in got.get('failed') or []] + left)}"
            )[:300]


# --------------------------------------------------------------------------- the job

def _session():
    """``(session, base)`` of the configured NetBox; raises with why there is none."""
    from modules.netbox_client import _nb_ready

    ok, err, session, base = _nb_ready()
    if not ok:
        raise RuntimeError(f"NetBox could not be reached: {err}")
    return session, base


def _holders():
    """`netbox_ops.address_holders` over one NetBox session."""
    from modules.netbox_ops import address_holders

    session, base = _session()
    return lambda host: address_holders(session, base, host)


def macs_refused() -> str:
    """Why Mercury's token may not use NetBox's MAC address records, or "": asked before a
    preview is offered, since a host with no MAC in NetBox is one no read can be matched to."""
    session, base = _session()
    r = session.get(f"{base}/api/dcim/mac-addresses/", params={"limit": 1}, timeout=15)
    if r.status_code in (401, 403):
        return (f"NetBox answers {r.status_code} to Mercury's token for MAC addresses "
                "(dcim/mac-addresses), and a found host is recorded by its MAC. In NetBox, give "
                "the token's user view and add on MAC address")
    r.raise_for_status()
    return ""


def gather(network: str, mac: str = "") -> dict:
    """``read`` and what a plan is made from, as the job keeps it: ``{"ok", "error", "offered",
    "kept_out", "names", "mac_objects", "netbox_version", "move"}``; *mac*: the moved host
    whose cable is asked about."""
    facts = read(network)
    if not facts["ok"]:
        return {"ok": False, "error": facts["error"]}
    out = {"ok": True, "error": "", "mac_objects": facts["mac_objects"], "offered": [],
           "kept_out": [], "names": [], "netbox_version": facts["netbox_version"],
           "move": move(facts, mac) if mac else None}
    if mac:
        return out
    refused = macs_refused() if facts["mac_objects"] else ""
    if refused:
        return {"ok": False, "error": refused}
    got = candidates(facts, _holders())
    names = sorted({d["name"] for k in ("devices", "hosts") for d in facts["body"].get(k) or []})
    return dict(out, offered=got["hosts"], kept_out=got["kept_out"], names=names)


def planned(network: str, kept: dict, picks: dict) -> dict:
    """The plan of what `gather` kept and a person chose of it."""
    if kept.get("move"):
        return move_plan(network, kept["move"])
    return plan(network, kept["offered"], picks, kept["names"], kept["mac_objects"])


def _offer(job: dict, picks: dict) -> dict:
    """*job* with the plan of *picks* and its one-time token, as its card draws and its confirm
    carries them: a plan that names a host wrongly, or none at all, gets no token. *picks* None
    (a preview just read) ticks every host under its proposed name, `MOST` at most, and is kept
    as those choices, so a host found later joins no plan a person has already seen."""
    from modules.netbox_ops import authorization_for

    if picks is None:
        picks = {o["mac"]: {"name": o["name"], "on": i < MOST}
                 for i, o in enumerate(job["kept"]["offered"])}
    p = planned(job["list"], job["kept"], picks)
    ready = bool(p.get("move") or p.get("hosts")) and not p.get("refused")
    auth = authorization_for(OPERATION, job["list"], bound(p)) if ready else {}
    return dict(job, state="previewed", picks=picks, plan=p, token=auth.get("token", ""),
                hash=auth.get("plan_hash", ""))


def start_preview(network: str, actor: str, mac: str = "") -> str:
    """``read`` and ``plan`` as a job; its id at once (NetBox's reads take minutes on a large
    network, past a request's time). *mac*: move that host's cable, rather than add hosts."""
    from modules import netbox_jobs as J
    from modules import op_progress

    job_id = J.new_id()
    base = {"operation": OPERATION, "list": network, "actor": actor, "mac": mac}
    op_progress.start(job_id, "read for hosts to add", f"NetBox ({network})", actor=actor)
    J._write(job_id, dict(base, state="previewing"))

    def run():
        try:
            kept = gather(network, mac)
            error = kept["error"] or ((kept.get("move") or {}).get("error") or "")
            J._write(job_id, dict(base, state="refused", error=error) if error else
                     _offer(dict(base, kept=kept), None))
        except Exception as exc:                      # noqa: BLE001 (said on the card)
            log.exception("hosts: the preview %s failed", job_id)
            J._write(job_id, dict(base, state="refused",
                                  error=f"the preview failed: {type(exc).__name__}: {exc}"[:300]))
        finally:
            op_progress.finish(job_id)
            J._announce()
    threading.Thread(target=run, daemon=True, name=f"hosts-preview-{job_id[:8]}").start()
    return job_id


def _previewed(job_id: str) -> dict:
    from modules import netbox_jobs as J
    from modules.netbox_ops import Refused

    job = J.read(job_id)
    if job.get("state") != "previewed" or job.get("operation") != OPERATION:
        raise Refused({"ok": False, "error": "that preview is not one ready to confirm: preview "
                       "again"}, 409)
    return {k: v for k, v in job.items() if k not in ("id", "at")}


def choose(job_id: str, picks: dict) -> dict:
    """The preview drawn again for what a person ticked and named (*picks*, `plan`'s), with the
    hash and token of exactly that. NetBox is not read. Raises `netbox_ops.Refused`."""
    from modules import netbox_jobs as J

    J._write(job_id, _offer(_previewed(job_id), picks))
    return J.read(job_id)


def start_confirm(job_id: str, confirmed: str, permit: bool, actor: str) -> dict:
    """``confirm`` to ``record`` as a job under the preview's own id; its stored state.
    *confirmed*: the hash the person's page drew. Raises `netbox_ops.Refused` before anything
    is written when the preview is not the one they saw."""
    from modules import netbox_jobs as J
    from modules import op_progress
    from modules.netbox_ops import Refused

    was = _previewed(job_id)
    then = was["plan"]
    if not was["token"]:
        raise Refused({"ok": False, "error": next(iter((then.get("refused") or {}).values()),
                       "no host is ticked, so there is nothing to add")}, 400)
    if confirmed != was["hash"]:
        raise Refused({"ok": False, "error": (
            f"Not added: the page confirmed {confirmed[:8] or 'no hash'}, and the preview is now "
            f"{was['hash'][:8]} (its ticks or names changed on another page). Look at it again")},
            409)
    job = {k: v for k, v in J._confirmed(was, actor).items() if k not in ("kept", "token")}
    job.update(started_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    op_progress.start(job_id, "checked again, then written", f"NetBox ({job['list']})",
                      actor=actor)
    J._write(job_id, dict(job, state="importing"))

    def run():
        done = {}
        try:
            done = apply(job["list"], then, {"token": was["token"], "permit_writes": permit},
                         actor, was["mac"], was["picks"])
        except Refused as exc:
            done = {"ok": False, "rows": [], "refused": True, "error": exc.payload.get("error", "")}
        except Exception as exc:                      # noqa: BLE001 (said on the card)
            log.exception("hosts: the write %s failed", job_id)
            done = {"ok": False, "rows": [], "error": f"{type(exc).__name__}: {exc}"[:300]}
        finally:
            J._write(job_id, dict(job, state="imported" if done.get("ok") else "failed",
                                  outcome="done", result=done))
            op_progress.finish(job_id)
            J._announce()
    threading.Thread(target=run, daemon=True, name=f"hosts-write-{job_id[:8]}").start()
    return J.read(job_id)


def apply(network: str, then: dict, data: dict, actor: str, mac: str, picks: dict) -> dict:
    """The confirm's check and its write, one NetBox writer held for both. Raises `Refused`."""
    from modules import netbox_guard as nbg
    from modules import netbox_ops

    again = {}

    def recompute():
        kept = gather(network, mac)
        if not kept["ok"]:
            raise netbox_ops.Refused({"ok": False, "error": f"{kept['error']}: nothing was "
                                      "written"}, 409)
        again.update(planned(network, kept, picks))
        return bound(again)
    try:
        with nbg.list_writer(network, "adding hosts to NetBox", actor):
            netbox_ops.authorize(data, OPERATION, network, recompute, actor, moved=(
                lambda *_hashes: f"Not added: {moved_words(then, again)}. Preview again"))
            return write(network, then, actor=actor, authority=f"hosts found, confirmed by {actor}")
    except nbg.NetBoxBusy as exc:
        raise netbox_ops.Refused({"ok": False, "busy": True, "error": (
            f"Not added: {exc}. Nothing was written; confirm again once it finishes")},
            409) from None


# --------------------------------------------------------------------------- the card

def counts(p: dict) -> list:
    """What a plan makes in NetBox, as words with their counts: ``["2 devices", …]``."""
    hosts = p.get("hosts") or []
    many = lambda n, one, more: f"{n} {one if n == 1 else more}"                    # noqa: E731
    held = sum(1 for h in hosts for a in h["addresses"] if a.get("id"))
    new = sum(len(h["addresses"]) for h in hosts) - held
    out = [many(len(hosts), "device", "devices"), many(len(hosts), "interface", "interfaces"),
           many(len(hosts), "MAC address", "MAC addresses")]
    out += [many(new, "address", "addresses")] if new else []
    out += [f"{many(held, 'address', 'addresses')} NetBox holds, given to its host"] if held else []
    cables = sum(1 for h in hosts if h["cabled"])
    return out + ([many(cables, "cable", "cables")] if cables else [])


#: What the card draws of a compared host, of a host the preview offers, and of a moved host's
#: cable. The stored plan keeps the rest (NetBox's ids): the write reads it there.
ROW_DRAWN = ("mac", "name", "addresses", "link_local", "at", "netbox_at", "since", "last_seen",
             "why", "vendor")
OFFER_DRAWN = ("mac", "site", "addresses", "cabled", "at")
MOVE_DRAWN = ("name", "was", "at", "cable")


def _drawn(row, fields) -> dict:
    return {k: row[k] for k in fields if k in row} if row else {}


def card(network: str, job_id: str = "", q: str = "") -> dict:
    """The Hosts found card, on SDN › Apps or the NetBox page (``home``): at rest the stored comparison (`readers.hosts_found`), its
    groups narrowed by *q* (a name, a MAC, an address or a port); or the job *job_id* (a
    preview, a write, its result). Reads Mercury's stores only, never NetBox."""
    from modules import netbox_jobs as J
    from modules.netbox_guard import writes_allowed
    from modules.nsot import hosts_found as H
    from modules.readers import hosts_found as R

    job = J.read(job_id) if job_id else {}
    if job.get("operation") == OPERATION and job.get("list") == network:
        out = {"state_card": job["state"], "network": network, "job": job_id,
               "home": R.home(network),
               "mac": job.get("mac") or "", "error": job.get("error") or ""}
        if job["state"] == "previewed":
            p = job["plan"]
            picks, refused = job["picks"], p.get("refused") or {}
            hosts = [dict(_drawn(o, OFFER_DRAWN), name=(picks.get(o["mac"]) or {}).get("name") or "",
                          on=bool((picks.get(o["mac"]) or {}).get("on")),
                          refused=refused.get(o["mac"], "")) for o in job["kept"]["offered"]]
            out.update(hosts=hosts, kept_out=job["kept"]["kept_out"], hash=job["hash"],
                       chosen=len(p.get("hosts") or []), counts=counts(p),
                       move=_drawn(p.get("move"), MOVE_DRAWN),
                       writes_allowed=writes_allowed(), too_many=refused.get("", ""),
                       mac_objects=job["kept"]["mac_objects"])
        elif job["state"] in ("imported", "failed"):
            result = job.get("result") or {}
            rows = result.get("rows") or []
            out.update(rows=rows, error=result.get("error") or "", actor=job.get("actor", ""),
                       refused=bool(result.get("refused")),
                       move=_drawn((job.get("plan") or {}).get("move"), MOVE_DRAWN),
                       done=sum(1 for r in rows if r["ok"]), at=job.get("at", ""))
        return out
    got = R.stored(network)
    want = q.strip().lower()

    def wanted(r):
        return not want or any(want in str(r.get(k, "")).lower()
                               for k in ("name", "mac", "at", "addresses", "why", "vendor"))
    groups = {g: [_drawn(r, ROW_DRAWN)
                  for r in got["groups"].get(g) or [] if wanted(r)]
              for g in H.GROUPS}
    return {"state_card": "rest", "network": network, "q": q.strip(), "state": got["state"],
            "home": R.home(network),
            "why": got["why"], "read_at": got["read_at"], "counts": got["counts"],
            "endpoints_at": got["endpoints_at"],
            "groups": groups}
