"""NetBox import and removal: the ONE code path v2's NetBox page (routes/netbox_v2.py, through
modules/netbox_jobs.py) calls (cutover blocker 2, 2026-10-10: moved out of today's routes,
behaviour unchanged, so two entry points shared one path; today's NetBox tab and its routes,
routes/netbox_safety.py, left at 7.8, 2026-10-17).

Each is a dry run of the real sync against the real NetBox (`dry_run`), which writes nothing and
returns a one-shot token bound to a hash of that exact plan, then a confirm (`authorize`) that
checks the master switch (a person may turn it on WITH this confirm, `permit_writes`, and it comes
on only after the token and the recomputed plan both pass, C330), consumes the token, recomputes
the plan and refuses if it moved. An import then runs on a thread (`start_import`), reporting
under its progress id; a removal runs in the request (`remove`). Every write carries the
verified person and the authority it stood on. Stop tracking (`forget`, C954) is previewed and
confirmed the same way, bound to a hash of Mercury's created record for the network; it writes
that record, never NetBox, so the master switch is not one of its gates. Free (`free_facts`,
`free`, C1504) frees the IP addresses of a Decommissioning record holding a device's management
address, previewed from that record and confirmed the same way, with Retire's own freeing code.
Plan an address (`address_facts`, C1634) creates a Planned record's management address: its
interface, the address on it and the record's primary, planned by the write itself run dry.
Plan a device (`device_facts`, C2527) creates the Planned record itself the same way, from what
NetBox holds (`device_choices`) or a name it is given.
"""

import logging
from modules import words as W
import os
import threading

log = logging.getLogger(__name__)

#: Pseudo-list name for the all-lists import, so a token issued for it cannot be replayed
#: against a single named list.
ALL_LISTS = "__all_lists__"
OPERATIONS = ("import", "import_all", "remove", "forget", "free", "status", "management",
              "address", "plan_device", "device")

#: A NetBox device's statuses, as NetBox names them (`dcim.choices.DeviceStatusChoices`), each
#: with its label: Set status (C4422) takes exactly one.
STATUSES = {"active": "Active", "offline": "Offline", "planned": "Planned", "staged": "Staged",
            "failed": "Failed", "inventory": "Inventory", "decommissioning": "Decommissioning"}
#: The statuses Set status offers and writes: every one but Decommissioning, which Mercury reads
#: as retired (Free… unassigns a Decommissioning holder's addresses; the import's matching
#: skips its record), so it is Retire's alone (the independent review of 2026-12-02, C4444).
SETTABLE = {k: v for k, v in STATUSES.items() if k != "decommissioning"}


class Refused(Exception):
    """Not done: ``payload`` is the answer to send (``ok`` False, ``error``), ``status`` its
    HTTP status."""

    def __init__(self, payload: dict, status: int):
        super().__init__(payload.get("error", ""))
        self.payload, self.status = payload, status


def configured() -> bool:
    from modules.netbox_client import get_netbox_config

    cfg = get_netbox_config()
    return bool(cfg["url"] and cfg["token"])


def list_devices(list_name: str):
    """``(name, devices)`` for a list name; ``(None, None)`` for a name no list has, or for
    none. A write path carries its list: the active list's fallback for no name served only
    today's Import Current List, which left with today's NetBox tab at 7.8 (2026-10-17)."""
    from modules.config import list_data_path
    from modules.device import get_device_lists, load_saved_devices

    match = next((l for l in get_device_lists() if l["name"] == list_name), None) \
        if list_name else None
    if not match:
        return None, None
    return list_name, load_saved_devices(os.path.join(list_data_path(list_name),
                                                      "devices.csv"))


def scoped(name: str, devices: list, device: str) -> list:
    """*devices*, or only the one named *device* when the import is scoped to it (C1344: a
    device's NetBox record brought up to its committed golden, from its NetBox tab or its Needs
    attention row). Raises `Refused` naming the network when it holds no such device."""
    if not device:
        return devices
    one = [d for d in devices if (d.get("hostname") or "") == device]
    if not one:
        raise Refused({"ok": False, "error": f"{name} holds no device {device!r}: nothing to "
                       "import"}, 404)
    return one


def all_lists_with_devices() -> list:
    """Every device list paired with its devices, for the all-lists import."""
    from modules.config import list_data_path
    from modules.device import get_device_lists, load_saved_devices

    out = []
    for entry in get_device_lists():
        devices = load_saved_devices(os.path.join(list_data_path(entry["name"]), "devices.csv"))
        if devices:
            out.append((entry["name"], devices))
    return out


def authorization_for(operation: str, list_name: str, plan: dict) -> dict:
    """The master switch's state and a one-shot token bound to a hash of *plan*."""
    from modules.netbox_authz import compute_plan_hash, issue_token
    from modules.netbox_guard import writes_allowed

    plan_hash = compute_plan_hash(plan)
    issued = issue_token(operation, list_name, plan_hash)
    return {"writes_allowed": writes_allowed(), "token": issued["token"],
            "expires_in": issued["expires_in"], "plan_hash": plan_hash}


def turn_writes_on(actor: str, operation: str) -> str:
    """Turn the master switch on as part of *operation*'s confirm, whose person ticked the box
    that says so, and record it in the installation's settings record. "" or why it stayed off.
    The one place a confirm turns it on (C2548): a NetBox job's, Verify's and an adoption's,
    each only once what was previewed has been checked again."""
    from modules import identity
    from modules import installation_settings as IS
    from modules.settings_schema import write_settings

    written = write_settings({"netbox_allow_writes": True}, actor=actor)
    if not written.get("ok", True):
        return f"the master switch could not be turned on: {written.get('error') or written}"
    log.info("netbox_ops: %s turned on the NetBox master write switch with a confirmed %s",
             actor, operation)
    IS.netbox_writes_on(actor, identity.actor_verification(actor),
                        f"with the confirm of {operation}")
    return ""


def permitted(permit: bool, actor: str, operation: str) -> str:
    """Whether a device operation that will write to NetBox may go on: "" while writes are on,
    or once *permit* (its confirm's box) has turned them on; else why not. Asked before
    anything is sent to the device, so a run never changes a device and then stops at NetBox."""
    from modules.netbox_guard import writes_allowed

    if writes_allowed():
        return ""
    if not permit:
        return ("NetBox writes are off for every network, and this records the device there: "
                "confirm it with 'turn NetBox writes on with this confirm' ticked")
    return turn_writes_on(actor, operation)


def authorize(data: dict, operation: str, list_name: str, recompute, actor: str,
              switch: bool = True, moved=None) -> None:
    """Check the master switch, consume the token, re-verify the plan, and only then turn the
    switch on if the person permitted it. Raises `Refused`.

    *switch* False: the operation writes nothing to NetBox (Stop tracking, C954), so the master
    switch is neither checked nor turned on; the token and the recomputed plan still are.
    *moved(approved_hash, current_hash, current_plan)* words a moved plan's refusal, naming
    both operands."""
    from modules.netbox_authz import compute_plan_hash, consume_token, verify_plan_unchanged
    from modules.netbox_guard import writes_allowed

    permit = switch and bool(data.get("permit_writes")) and not writes_allowed()
    if switch and not writes_allowed() and not permit:
        raise Refused({
            "ok": False, "blocked": True,
            "error": "NetBox writes are off for every network (Writes allowed, on "
                     "Settings › Installation › Connections, NetBox connection). Confirm this "
                     "write with writes permitted to turn them on: they come on only once its "
                     "token and plan both pass."}, 403)
    token = (data.get("token") or "").strip()
    if not token:
        raise Refused({"ok": False, "stale": True,
                       "error": "Missing confirmation. Run the preview again."}, 400)
    ok, err, approved_hash = consume_token(token, operation, list_name)
    if not ok:
        raise Refused({"ok": False, "stale": True, "error": err}, 409)
    try:
        current_plan = recompute()
    except Refused:
        # A recompute that refuses names its own comparison (C1504: the address moved off the
        # record, the record no longer Decommissioning): said as it is, never re-worded.
        raise
    except Exception as exc:                          # noqa: BLE001
        log.exception("netbox_ops: could not recompute the plan for '%s'", list_name)
        raise Refused({"ok": False, "error": f"Could not re-verify the plan: {exc}"}, 500) from None
    unchanged, err = verify_plan_unchanged(approved_hash, current_plan)
    if not unchanged:
        log.warning("netbox_ops: plan hash mismatch for %s on '%s' — aborted", operation,
                    list_name)
        if moved is not None:
            err = moved(approved_hash, compute_plan_hash(current_plan), current_plan)
        raise Refused({"ok": False, "stale": True, "error": err}, 409)
    if permit:
        failed = turn_writes_on(actor, f"a NetBox {operation.replace('_', ' ')}")
        if failed:
            raise Refused({"ok": False, "error": failed}, 500)


def _removal_plan(result: dict) -> dict:
    return {"deletes": [{"endpoint": o["endpoint"], "name": o.get("name", ""),
                         "id": o.get("id")} for o in result.get("deleted", [])]}


def forget_plan(list_name: str) -> dict:
    """Stop tracking's plan (C954): ``{"forgets": [{"endpoint", "id", "name"}, ...]}``, every
    object Mercury's created record holds for *list_name*, read from that record alone (NetBox
    is not asked: nothing is sent to it). Raises `Refused` when the record cannot be read,
    which is not "it holds nothing"."""
    from modules.netbox_guard import recorded_objects

    held, reason = recorded_objects(list_name)
    if reason:
        raise Refused({"ok": False, "error": f"{reason}: nothing can be forgotten until it "
                                             "can be read"}, 500)
    return {"forgets": sorted(({"endpoint": ep, "id": oid, "name": name or ""}
                               for ep, oid, name in held),
                              key=lambda o: (o["endpoint"], str(o["id"])))}


def _forget_moved(list_name: str):
    def words(approved: str, now: str, plan: dict) -> str:
        return (f"Mercury's record of what it created for {list_name} changed since the "
                f"preview: the preview's entries hashed {approved[:12]}, the record's "
                f"{len(plan.get('forgets') or [])} entries now hash {now[:12]}: preview again")
    return words


def host_of(value: str) -> str:
    """An address, with or without its prefix length, as one comparable host string (an IPv4
    or IPv6 address in its compressed form); "" when it is not an address."""
    import ipaddress

    try:
        return ipaddress.ip_interface(str(value or "").strip()).ip.compressed
    except ValueError:
        return ""


def free_facts(list_name: str, holder_id: int, address: str) -> dict:
    """Free's plan (C1504): every IP address NetBox holds on the Decommissioning device record
    *holder_id*, which holds *address*, split by Mercury's delete rule as Retire splits them
    (`retire._netbox_address_facts`: deleted when tagged ``nmas-managed`` AND recorded as
    created for *list_name*, else unassigned and kept), and the record's primaries cleared.
    ``{"holder": {"id", "name", "status"}, "address", "addresses", "plan"}``; the plan is
    hashed as an import's is (its updates and deletes). Raises `Refused`, naming both operands,
    when NetBox cannot be read, the record is not Decommissioning, or it no longer holds
    *address*."""
    from modules.netbox_client import _nb_read_by_id, _nb_ready, _status_value
    from modules.nsot import retire

    ok, err, session, base = _nb_ready()
    if not ok:
        raise Refused({"ok": False, "error": f"NetBox could not be reached: {err}"}, 502)
    # Gone and unreadable are different facts (C130): only a 404 is "no such record".
    state, record = _nb_read_by_id(session, base, "dcim/devices", holder_id)
    if state == "unreadable":
        raise Refused({"ok": False, "error": f"NetBox device {holder_id} could not be read "
                       f"({record}): unknown is not free"}, 502)
    if state != "ok" or not record:
        raise Refused({"ok": False, "error": f"NetBox holds no device {holder_id}: the record "
                       f"that held {address} is gone; import again to see who holds it now"},
                      404)
    name = record.get("name") or str(holder_id)
    status = _status_value(record)
    if status != "decommissioning":
        raise Refused({"ok": False, "error": (
            f"NetBox device {holder_id} ({name}) is {status or 'without a status'}, not "
            "Decommissioning: only a retired record's addresses are freed here, and an address "
            "a working record holds is a conflict a person resolves")}, 409)
    try:
        addresses = retire._netbox_address_facts(list_name, holder_id)  # noqa: SLF001 - one home
    except Exception as exc:                          # noqa: BLE001 - said as the refusal
        raise Refused({"ok": False, "error": f"{name}'s IP addresses could not be read ({exc}):"
                       " unknown is not none"}, 502) from None
    held = addresses["delete"] + addresses["unassign"]
    want = host_of(address)
    if not want or not any(host_of(a["address"]) == want for a in held):
        raise Refused({"ok": False, "error": (
            f"{address} is no longer held by {name} (NetBox device {holder_id}): the preview "
            "read it there, and NetBox now holds "
            + (", ".join(a["address"] for a in held) if held else "no address")
            + " on that record. Nothing was written; import again to see who holds it now")},
            409)
    plan = {"updates": [{"endpoint": "dcim/devices", "id": holder_id, "name": name,
                         "payload": {"primary_ip4": None, "primary_ip6": None}}]
            + [{"endpoint": "ipam/ip-addresses", "id": a["id"], "name": a["address"],
                "payload": {"assigned_object_type": None, "assigned_object_id": None},
                "interface": a.get("interface", "")} for a in addresses["unassign"]],
            "deletes": [{"endpoint": "ipam/ip-addresses", "id": a["id"], "name": a["address"],
                         "interface": a.get("interface", "")} for a in addresses["delete"]]}
    return {"holder": {"id": holder_id, "name": name, "status": status}, "address": address,
            "addresses": addresses, "plan": plan}


def _free_moved(holder_id: int, address: str):
    def words(approved: str, now: str, plan: dict) -> str:
        names = [o.get("name") for o in (plan.get("updates") or [])[1:]
                 + (plan.get("deletes") or [])]
        return (f"what NetBox device {holder_id} holds changed since the preview of freeing "
                f"{address}: the preview's plan hashed {approved[:12]}, NetBox's now hashes "
                f"{now[:12]} ({W.counted(len(names), 'address', 'addresses')}: {', '.join(names) or 'none'}): "
                "preview again")
    return words


def free(list_name: str, device: str, holder_id: int, address: str, data: dict, actor: str,
         where: str = "v2's NetBox page") -> dict:
    """Confirm and run Free (C1504): the addresses of the Decommissioning record *holder_id*,
    which holds *address* (the management address of *device*'s import), freed as Retire frees
    a record's (`retire.free_netbox_addresses`, the one home), as the verified person, through
    the write gate with this confirm as its authority. One NetBox writer per network holds from
    the check to the read-back. The confirm (`authorize`) checks the master switch, consumes
    the token and recomputes `free_facts`, refusing a record that moved. Then NetBox is read
    back. ``{"ok", "list", "device", "holder", "address", "deleted", "unassigned", "left",
    "error"}``; raises `Refused` before anything is written."""
    from modules import netbox_guard as nbg
    from modules.netbox_client import _nb_ready
    from modules.nsot import retire

    if not list_name:
        raise Refused({"ok": False, "error": "list_name is required"}, 400)
    read = {}

    def recompute():
        read["facts"] = free_facts(list_name, holder_id, address)
        return read["facts"]["plan"]
    try:
        with nbg.list_writer(list_name, f"freeing {address}", actor):
            authorize(data, "free", list_name, recompute, actor,
                      moved=_free_moved(holder_id, address))
            facts = read["facts"]
            out = {"ok": False, "list": list_name, "device": device, "holder": facts["holder"],
                   "address": address, "deleted": [], "unassigned": [], "left": [],
                   "error": ""}
            ok, err, session, base = _nb_ready()
            if not ok:
                out["error"] = f"NetBox could not be reached: {err}"
                return out
            authority = (f"{where}'s one-time confirmation of freeing {address} from "
                         f"{facts['holder']['name']}, by {actor}")
            try:
                with nbg.for_list(list_name, actor=actor, authority=authority):
                    retire.free_netbox_addresses(session, base, holder_id,
                                                 facts["addresses"], done=out)
            except Exception as exc:                  # noqa: BLE001 - said in the result
                log.exception("netbox_ops: freeing %s from NetBox device %s failed", address,
                              holder_id)
                out["error"] = str(exc)
            try:
                out["left"] = [str(o.get("address") or o.get("id")) for o in
                               retire.netbox_addresses_left(session, base, holder_id)]
            except Exception as exc:                  # noqa: BLE001 - unknown, said
                out["error"] = out["error"] or (f"the read-back of {facts['holder']['name']} "
                                                f"failed ({exc}): whether it holds none is "
                                                "unknown")
                out["left"] = None
            if out["left"]:
                out["error"] = out["error"] or (f"{facts['holder']['name']} still holds "
                                                + ", ".join(out["left"]) + " after its "
                                                "addresses were deleted or unassigned: the "
                                                "write did not land")
            out["ok"] = not out["error"]
            return out
    except nbg.NetBoxBusy as exc:
        raise Refused({"ok": False, "busy": True, "error": (
            f"Not freed: {exc}. Nothing was written; confirm again once it finishes")},
            409) from None


def status_facts(list_name: str, device: str, status: str) -> dict:
    """Set status's plan (C4422; the operator, 2026-12-01: "we need a way for Mercury and the AI
    assistant to at least update netbox statuses"): *device* of *list_name*'s inventory, its
    NetBox record found by its exact name (`device_netbox.record_by_name`, the NetBox tab's
    lookup), and that record's status set to *status* (one of `STATUSES`). ``{"device",
    "record": {"id", "name", "status"}, "status", "plan"}``; the plan holds the record's status
    now, so a status a person changes after the preview moves its hash. Raises `Refused`,
    naming both operands, for a device the inventory lacks, a status NetBox does not name,
    NetBox unreadable, no record or several, and a record already at *status*. Reads only."""
    from modules.device_netbox import _name

    if status not in STATUSES:
        raise Refused({"ok": False, "error": f"{str(status)[:40]!r} is not a NetBox device "
                       f"status: one of {', '.join(STATUSES)}"}, 400)
    if status not in SETTABLE:
        raise Refused({"ok": False, "error": f"{STATUSES[status]} is Retire's: Mercury reads a "
                       "Decommissioning record as retired (Free… unassigns its addresses, and "
                       "an import skips it), so Set status never writes it"}, 409)
    name, devices = list_devices(list_name)
    if name is None:
        raise Refused({"ok": False, "error": f"there is no network {list_name!r}"}, 404)
    from modules.inventory import source_config
    if source_config.is_netbox_sourced(list_name):
        wanted = str((source_config.load(list_name).get("filters") or {}).get("status") or "")
        kept = {s.strip().lower() for s in wanted.split(",") if s.strip()}
        if kept and status not in kept:
            # The inventory's own filter would drop the device, and Set status could then
            # never set it back: the self-sealing loop source_config's default closed (C4444).
            raise Refused({"ok": False, "error": f"{list_name}'s inventory reads only NetBox "
                           f"devices whose status is {wanted} (its filter): "
                           f"{STATUSES[status]} would take {device} out of the inventory, and "
                           "nothing could set it back"}, 409)
    record = _record_to_set(list_name, devices, device, "status")
    now = _status_of(record)
    rid = record.get("id")
    if now == status:
        raise Refused({"ok": False, "error": f"{device}'s NetBox record (device {rid}) is "
                       f"{STATUSES.get(now, now)} already: nothing to write"}, 409)
    return {"device": device,
            "record": {"id": rid, "name": record.get("name") or device, "status": now,
                       "site": _name(record.get("site"))},
            "status": status,
            # The status now is in the update's name, which the plan's hash covers
            # (`netbox_authz.compute_plan_hash`: endpoint, name, id and payload), so a status
            # changed after the preview moves the hash and the confirm is refused.
            "plan": {"updates": [{"endpoint": "dcim/devices", "id": rid,
                                  "name": f"{device} (status {now or 'none'})",
                                  "before": {"status": now},
                                  "payload": {"status": status}}]}}


def _record_to_set(list_name: str, devices, device: str, what: str) -> dict:
    """*device*'s NetBox record, for an operation that sets its *what* (Set status, Set
    management): *devices* (the network's inventory) hold it, and NetBox holds exactly one by
    its name. Raises `Refused`, naming both operands. Reads only."""
    if not any(d.get("hostname") == device for d in devices or ()):
        raise Refused({"ok": False, "error": f"{list_name}'s inventory holds no device named "
                       f"{str(device)[:64]!r}"}, 404)
    return _one_record(device, what)[2]


def _one_record(device: str, what: str) -> tuple:
    """``(session, base, record)``: the one record NetBox holds by *device*'s exact name, for an
    operation on its *what*. Raises `Refused` for none, several, and unreadable. Reads only."""
    from modules.device_netbox import record_by_name
    from modules.netbox_client import _nb_ready

    ok, err, session, base = _nb_ready()
    if not ok:
        raise Refused({"ok": False, "error": f"NetBox could not be reached: {err}"}, 502)
    state, record = record_by_name(session, base, device, context=what == "management")
    if state == "unreadable":
        raise Refused({"ok": False, "error": f"{record}: its {what} is unknown, and an unknown "
                       f"{what} is never overwritten"}, 502)
    if state == "absent":
        raise Refused({"ok": False, "error": f"NetBox holds no device named {device}: Import "
                       "into NetBox… records it first"}, 404)
    if state == "several":
        raise Refused({"ok": False, "error": f"{record}: which one to set is not known"}, 409)
    return session, base, record


#: Set management's two choices (C2617), as the NetBox tab offers them: what Mercury may do
#: with the device (`inventory.management`).
MANAGEMENT = {"manage": "Managed", "observe": "Observe only"}


def management_choice(list_name: str, dev: dict):
    """What the NetBox tab's Management select draws: the choices and the mark *dev*'s inventory
    row holds now; None where Set management is not offered (a network with its own list, whose
    rows carry no mark, and a host, never changed whatever it says)."""
    from modules.inventory import management, source_config

    if not source_config.is_netbox_sourced(list_name) or management.is_host(dev):
        return None
    return {"choices": MANAGEMENT, "now": management.OBSERVE if management.is_observe(dev)
            else management.MANAGE}


def management_facts(list_name: str, device: str, mode: str) -> dict:
    """Set management's plan (C2617): *device*'s mark, `mercury.management`, set to *mode* in
    its own local config context data, where it wins over any context NetBox assigns to it
    (`inventory.management.mark`); every other key that data holds is sent back as it is.
    ``{"device", "record": {"id", "name", "status", "from", "site"}, "status", "others",
    "plan"}``, *status* the mode here, so Set status's job, confirm and record carry it. The
    plan's payload is the whole local data, so anything changed in it after the preview moves
    the plan's hash. Raises `Refused`: a mode that is neither word, a network not read from
    NetBox (its devices carry no mark), a host, a context NetBox did not render, local data
    that cannot take the key, and a device already at *mode*. Reads only."""
    import copy

    from modules.device_netbox import _name
    from modules.inventory import management, source_config

    if mode not in MANAGEMENT:
        raise Refused({"ok": False, "error": f"{str(mode)[:40]!r} is not a management mark: one "
                       f"of {', '.join(MANAGEMENT)}"}, 400)
    name, devices = list_devices(list_name)
    if name is None:
        raise Refused({"ok": False, "error": f"there is no network {list_name!r}"}, 404)
    if not source_config.is_netbox_sourced(list_name):
        raise Refused({"ok": False, "error": f"{list_name} reads its devices from its own list, "
                       "not from NetBox, so NetBox's mark would change nothing Mercury does"},
                      409)
    record = _record_to_set(list_name, devices, device, "management")
    if management.is_host(management.row_of(list_name, device)):
        raise Refused({"ok": False, "error": f"{device} is a host by its NetBox role, which "
                       "keeps it out of every change already: the mark is a network device's"},
                      409)
    rid = record.get("id")
    if not isinstance(record.get("config_context"), dict):
        raise Refused({"ok": False, "error": f"NetBox's answer for {device} (device {rid}) "
                       "carried no rendered config context: its mark now is unknown, and an "
                       "unknown mark is never overwritten"}, 502)
    now = management.mark(record)
    local = record.get("local_context_data")
    local = {} if local is None else copy.deepcopy(local)
    top, key = management.KEY
    if not isinstance(local, dict) or not isinstance(local.get(top, {}), dict):
        raise Refused({"ok": False, "error": f"{device}'s local config context data holds "
                       f"something other than a mapping where {management.KEY_WORDS} goes: "
                       "correct it in NetBox first"}, 409)
    if now["mode"] == mode and not now["problem"]:
        raise Refused({"ok": False, "error": f"{device} is {MANAGEMENT[mode]} already "
                       f"({now['from']}): nothing to write"}, 409)
    held = copy.deepcopy(local)
    others = sorted([k for k in local if k != top]
                    + [f"{top}.{k}" for k in local.get(top, {}) if k != key])
    local.setdefault(top, {})[key] = mode
    return {"device": device,
            "record": {"id": rid, "name": record.get("name") or device, "status": now["mode"],
                       "from": now["problem"] or now["from"], "site": _name(record.get("site"))},
            "status": mode, "others": others,
            "plan": {"updates": [{"endpoint": "dcim/devices", "id": rid,
                                  "name": f"{device} (management {now['mode']})",
                                  "before": {"local_context_data": held},
                                  "payload": {"local_context_data": local}}]}}


def address_holders(session, base: str, host: str) -> list:
    """NetBox's address objects at *host* (no prefix length), each ``{"id", "address",
    "device_id", "device", "interface"}``; ``device_id`` None on one nothing holds, and its
    holder's words in ``device`` when that is not a device's interface. A read."""
    from modules.netbox_client import _nb_get

    out = []
    for row in _nb_get(session, base, "ipam/ip-addresses/", address=host):
        if host_of(row.get("address")) != host:
            continue
        kind, on = row.get("assigned_object_type") or "", row.get("assigned_object") or {}
        dev = on.get("device") or {}
        out.append({"id": row.get("id"), "address": str(row.get("address") or ""),
                    "held": bool(kind or row.get("assigned_object_id")),
                    "device_id": dev.get("id") if kind == "dcim.interface" else None,
                    "device": dev.get("name") or (f"a {kind}" if kind else ""),
                    "interface": on.get("name") or ""})
    return out


def _address_asked(address: str, interface: str) -> tuple:
    """``(ip_interface, interface)`` of Plan an address's two fields, each one value of its
    shape: a host address with its prefix length (IPv4 or IPv6), and an interface name.
    Raises `Refused`, naming what was given."""
    import ipaddress

    from modules.nsot.console_survey import check_param

    text = str(address or "").strip()
    try:
        if "/" not in text:
            raise ValueError("no prefix length")
        asked = ipaddress.ip_interface(text)
    except ValueError:
        raise Refused({"ok": False, "error": f"{text[:64]!r} is not an address with its prefix "
                       "length, as 192.0.2.14/30 or 2001:db8::e/64"}, 400) from None
    net = asked.network
    if net.num_addresses > 2 and (asked.ip == net.network_address or (
            asked.version == 4 and asked.ip == net.broadcast_address)):
        raise Refused({"ok": False, "error": f"{asked.ip} is {net}'s own "
                       + ("network" if asked.ip == net.network_address else "broadcast")
                       + " address, not a device's"}, 400)
    try:
        return asked, check_param("interface", "interface", str(interface or "").strip())
    except ValueError as exc:
        raise Refused({"ok": False, "error": str(exc)}, 400) from None


def _address_held(session, base: str, device: str, rid, asked) -> tuple:
    """``(own, held)``: the address object at *asked* that record *rid* of *device* holds (None
    for a record not made yet), and the one to use rather than make twice (that, or one nothing
    holds), each None when there is none. Raises `Refused` when NetBox cannot be asked, another
    object holds it, or it is held with another prefix length."""
    cidr = asked.with_prefixlen
    try:
        holders = address_holders(session, base, asked.ip.compressed)
    except Exception as exc:                          # noqa: BLE001 - said as the refusal
        raise Refused({"ok": False, "error": f"NetBox could not be asked who holds {asked.ip} "
                       f"({exc}): unknown is not free"}, 502) from None
    own = next((h for h in holders if rid and h["device_id"] == rid), None)
    other = next((h for h in holders if h["held"] and h is not own), None)
    if other and not own:
        raise Refused({"ok": False, "error": f"{other['address']} is held by "
                       f"{other['device'] or 'another object'}"
                       + (f" {other['interface']}" if other["interface"] else "")
                       + f" in NetBox (address {other['id']}), so {device} cannot take it"}, 409)
    held = own or next((h for h in holders if not h["held"]), None)
    if held and held["address"] != cidr:
        raise Refused({"ok": False, "error": f"NetBox holds {held['address']} (address "
                       f"{held['id']}), not {cidr}: plan it with that prefix length"}, 409)
    return own, held


def address_facts(list_name: str, device: str, address: str, interface: str) -> dict:
    """Plan an address (C1634, C3706): *address* (with its prefix length) as the management
    address of *device*'s Planned record, on its *interface*: the interface where the record
    has none by that name, the address, and the record's primary of that family. The plan is
    the write itself (`_write_address`) run dry, so what is drawn is what is sent. ``{"device",
    "record": {"id", "name", "status", "site"}, "status", "interface", "family", "held",
    "plan"}``, *status* the address, so Set status's job, confirm and record carry it, and
    ``held`` the address object NetBox holds already (unassigned, or on this record), used
    rather than made twice.

    A Planned record only: a working device's address is the device's own, which Import reads.
    Raises `Refused`, naming both operands: an address or interface of another shape, no
    record or several, another status, a primary already set, an address another object holds,
    and one NetBox holds with another prefix length. Reads only."""
    from modules import netbox_guard as nbg
    from modules.device_netbox import _name

    asked, interface = _address_asked(address, interface)
    cidr, primary = asked.with_prefixlen, f"primary_ip{asked.version}"
    session, base, record = _one_record(device, "address")
    rid, now = record.get("id"), _status_of(record)
    if now != "planned":
        raise Refused({"ok": False, "error": f"{device}'s NetBox record (device {rid}) is "
                       f"{STATUSES.get(now, now) or 'without a status'}, not Planned: a "
                       "working device's address is its own, and Import into NetBox… reads it"},
                      409)
    if record.get(primary):
        raise Refused({"ok": False, "error": f"{device}'s NetBox record (device {rid}) has "
                       f"{(_primary_of(record, primary) or 'one')} as its primary "
                       f"IPv{asked.version} address already: nothing to plan"}, 409)
    own, held = _address_held(session, base, device, rid, asked)
    facts = {"device": device, "status": cidr, "family": asked.version, "held": held,
             "interface": (own or {}).get("interface") or interface,
             "record": {"id": rid, "name": record.get("name") or device, "status": "",
                        "site": _name(record.get("site"))}}
    try:
        with nbg.dry_run() as dry:
            _write_address(session, base, facts)
    except Exception as exc:                          # noqa: BLE001 - said as the refusal
        raise Refused({"ok": False, "error": f"{device}'s interfaces could not be read from "
                       f"NetBox ({exc}): what would be written is unknown"}, 502) from None
    return dict(facts, plan={k: dry.summary()[k] for k in ("creates", "updates", "deletes")})


#: Plan a device's fields (C2527): each a name NetBox holds, or is given by this.
DEVICE_FIELDS = ("site", "role", "manufacturer", "model", "platform", "address", "interface")
#: Those that may be left empty; an address needs its interface.
DEVICE_OPTIONAL = ("platform", "address", "interface")
#: The roles the import makes where NetBox holds none (`netbox_client`, the kinds it names).
MADE_ROLES = ("Router", "Switch", "Firewall")


def device_choices(list_name: str) -> dict:
    """What Plan a device offers (C2527), read from NetBox: ``{"sites", "roles": [{"name",
    "kind"}], "manufacturers", "models", "platforms", "new": {"site", "roles"}}``, *new* what
    NetBox lacks and the import would make: the network's own site, and the roles Mercury
    names. A role's kind is what Mercury treats its devices as, "" where NetBox does not say.
    Raises `Refused` when NetBox cannot be read. Reads only."""
    from modules.inventory.role_kind import FIELD
    from modules.netbox_client import _nb_get, _nb_ready

    ok, err, session, base = _nb_ready()
    if not ok:
        raise Refused({"ok": False, "error": f"NetBox could not be reached: {err}"}, 502)

    def names(endpoint, field="name"):
        return sorted({str(o.get(field)) for o in _nb_get(session, base, endpoint)
                       if o.get(field)}, key=str.lower)
    try:
        roles = [{"name": r["name"], "kind": str((r.get("custom_fields") or {}).get(FIELD) or "")}
                 for r in _nb_get(session, base, "dcim/device-roles/") if r.get("name")]
        out = {"sites": names("dcim/sites/"), "manufacturers": names("dcim/manufacturers/"),
               "models": names("dcim/device-types/", "model"),
               "platforms": names("dcim/platforms/")}
    except Exception as exc:                          # noqa: BLE001 - said as the refusal
        raise Refused({"ok": False, "error": f"NetBox's sites, roles and types could not be "
                       f"read: {exc}"}, 502) from None
    held = {r["name"].lower() for r in roles}
    return dict(out, roles=sorted(roles, key=lambda r: r["name"].lower()), new={
        "site": "" if list_name.lower() in {s.lower() for s in out["sites"]} else list_name,
        "roles": [r for r in MADE_ROLES if r.lower() not in held]})


def device_facts(list_name: str, device: str, fields: dict) -> dict:
    """Plan a device (C2527, C3706): a Planned NetBox record named *device*, from *fields*
    (`DEVICE_FIELDS`): its site, role and platform as NetBox holds them (or the site and role
    the import itself makes), its manufacturer and model, made where NetBox holds neither, and
    its management address on an interface when one is given, as Plan an address writes it. The
    plan is the write itself (`_write_device`) run dry. ``{"device", "record", "status":
    "planned", "fields", "address", "plan"}``, *address* what `_write_address` takes, or None.
    No driver is needed and no device is reached, so a platform Mercury cannot sign in to is
    planned like any other. Raises `Refused`, naming both operands: a name of another shape or
    one NetBox holds already, whatever its status, an empty field, a site, role or platform
    NetBox does not hold, and an address another object holds. Reads only."""
    from modules import netbox_guard as nbg
    from modules.device_netbox import record_by_name
    from modules.netbox_client import _nb_ready
    from modules.nsot.console_survey import check_param

    device = str(device or "").strip()
    fields = {k: " ".join(str((fields or {}).get(k) or "").split())[:64] for k in DEVICE_FIELDS}
    try:
        check_param("name", "hostname", device)
    except ValueError as exc:
        raise Refused({"ok": False, "error": str(exc)}, 400) from None
    empty = [k for k in DEVICE_FIELDS if k not in DEVICE_OPTIONAL and not fields[k]]
    if empty:
        raise Refused({"ok": False, "error": f"{device}'s {', '.join(empty)} is not given: "
                       "NetBox takes no device without it"}, 400)
    asked = None
    if fields["address"]:
        asked, fields["interface"] = _address_asked(fields["address"], fields["interface"])
    ok, err, session, base = _nb_ready()
    if not ok:
        raise Refused({"ok": False, "error": f"NetBox could not be reached: {err}"}, 502)
    state, record = record_by_name(session, base, device)
    if state == "unreadable":
        raise Refused({"ok": False, "error": f"{record}: unknown is not absent"}, 502)
    if state != "absent":
        raise Refused({"ok": False, "error": record if state == "several" else
                       f"NetBox holds a device named {device} already (device "
                       f"{record.get('id')}, {STATUSES.get(_status_of(record), 'no status')})"},
                      409)
    choices = device_choices(list_name)
    offered = {"site": choices["sites"] + [choices["new"]["site"]],
               "role": [r["name"] for r in choices["roles"]] + choices["new"]["roles"],
               "platform": choices["platforms"] + [""]}
    for key, held in offered.items():
        if fields[key] not in held:
            raise Refused({"ok": False, "error": f"NetBox holds no {key} named "
                           f"{fields[key]!r}"}, 409)
    address = None
    if asked:
        _own, held = _address_held(session, base, device, None, asked)
        address = {"status": asked.with_prefixlen, "family": asked.version, "held": held,
                   "interface": fields["interface"]}
    facts = {"device": device, "status": "planned", "fields": fields, "address": address,
             "record": {"id": None, "name": device, "status": "", "site": fields["site"]}}
    try:
        with nbg.dry_run() as dry:
            _write_device(session, base, facts)
    except Exception as exc:                          # noqa: BLE001 - said as the refusal
        raise Refused({"ok": False, "error": f"what {device}'s record needs could not be read "
                       f"from NetBox ({exc})"}, 502) from None
    return dict(facts, plan={k: dry.summary()[k] for k in ("creates", "updates", "deletes")})


def _write_device(session, base: str, facts: dict) -> None:
    """Plan a device's writes: each thing it needs found by the name the form offered (NetBox's
    slug may not follow it), else made by the importer's own get-or-create: the site where it is the
    network's own and NetBox has none, the manufacturer and model, the role, then the record,
    Planned, then its address (`_write_address`) when one is planned with it. Run dry it is the
    preview's plan."""
    from modules.netbox_client import (_ensure_device_role, _ensure_device_type,
                                       _ensure_manufacturer, _ensure_region, _ensure_site,
                                       _nb_first, _nb_post)

    f = facts["fields"]

    def held(endpoint, **by):
        return _nb_first(session, base, endpoint, **by)
    site = held("dcim/sites/", name=f["site"]) or _ensure_site(
        session, base, f["site"], _ensure_region(session, base, f["site"])["id"])
    made_by = held("dcim/manufacturers/", name=f["manufacturer"]) or _ensure_manufacturer(
        session, base, f["manufacturer"])
    model = held("dcim/device-types/", model=f["model"], manufacturer_id=made_by["id"]
                 ) or _ensure_device_type(session, base, f["model"], made_by["id"])
    role = held("dcim/device-roles/", name=f["role"]) or _ensure_device_role(
        session, base, f["role"])
    payload = {"name": facts["device"], "site": site["id"], "role": role["id"],
               "device_role": role["id"], "device_type": model["id"], "status": "planned"}
    if f["platform"]:
        payload["platform"] = held("dcim/platforms/", name=f["platform"])["id"]
    made = _nb_post(session, base, "dcim/devices/", payload)
    if facts["address"]:
        _write_address(session, base, dict(facts["address"], record={
            "id": made["id"], "name": facts["device"]}))


def write_device(list_name: str, facts: dict, actor: str, authority: str) -> dict:
    """Plan a device's write (C2527): `_write_device` through the write gate, each object it
    makes tagged and recorded as Mercury's, then the record read back by its name, with the
    address planned for it. ``wrote`` is what the created record holds that it did not before,
    so a run that stopped part-way says what it made. A network whose inventory is NetBox reads
    it again at once: ``in_inventory`` is whether it then holds the device, None for a network
    with a list of its own."""
    from modules import inventory
    from modules import netbox_guard as nbg
    from modules.device_netbox import record_by_name
    from modules.inventory import management, source_config

    address = facts["address"]

    def read_back(session, base, _rid):
        state, back = record_by_name(session, base, facts["device"])
        if state == "ok":
            facts["record"]["id"] = back.get("id")
            lacks = address and _primary_of(back, f"primary_ip{address['family']}"
                                            ) != address["status"]
            return state, _status_of(back) + (f" without {address['status']}" if lacks else "")
        return ("ok", "") if state == "absent" else (state, back)

    before = set(nbg.recorded_objects(list_name)[0])
    out = _write_record(list_name, facts, actor, authority,
                        lambda session, base, _rid: _write_device(session, base, facts),
                        read_back, "status")
    made = [m for m in nbg.recorded_objects(list_name)[0] if m not in before]
    held = None
    if out["ok"] and source_config.is_netbox_sourced(list_name):
        inventory.refresh_list(list_name)
        held = bool(management.row_of(list_name, facts["device"]))
    return dict(out, fields=facts["fields"], in_inventory=held,
                wrote=[f"created {endpoint} #{oid}: {name or facts['fields']['model']}"
                       for endpoint, oid, name in made])


def _primary_of(record: dict, primary: str) -> str:
    held = record.get(primary)
    return str((held.get("address") if isinstance(held, dict) else held) or "")


def _write_address(session, base: str, facts: dict, done: list = None) -> None:
    """Plan an address's writes, in order, by the importer's own get-or-create: the interface
    where the record has none by its name (one it has is left as it is), the address on it, the
    record's primary. Each step finds what an earlier try made, so a run that stopped half way
    is finished by the next. *done*, when given, gets each write in words as it lands. Run dry
    it is the preview's plan."""
    from modules.netbox_client import (_ensure_interface, _ensure_ip_address, _nb_first,
                                       _nb_patch)

    rid, held = facts["record"]["id"], facts["held"]
    name, on = facts["record"]["name"], f"{facts['record']['name']} {facts['interface']}"
    done = [] if done is None else done
    iface = _nb_first(session, base, "dcim/interfaces/", device_id=rid, name=facts["interface"])
    if not iface:
        iface = _ensure_interface(session, base, rid, facts["interface"])
        done.append(f"created dcim/interfaces #{iface['id']}: {on}")
    if held and not held["held"]:
        ip = _nb_patch(session, base, f"ipam/ip-addresses/{held['id']}/",
                       {"assigned_object_type": "dcim.interface",
                        "assigned_object_id": iface["id"]})
        done.append(f"assigned ipam/ip-addresses #{ip['id']}: {facts['status']} on {on}")
    elif held:
        ip = held
    else:
        ip = _ensure_ip_address(session, base, facts["status"], iface["id"])
        done.append(f"created ipam/ip-addresses #{ip['id']}: {facts['status']} on {on}")
    _nb_patch(session, base, f"dcim/devices/{rid}/",
              {f"primary_ip{facts['family']}": ip["id"]})
    done.append(f"updated dcim/devices #{rid} {name}: primary IPv{facts['family']} address "
                f"{facts['status']}")


def write_address(list_name: str, facts: dict, actor: str, authority: str) -> dict:
    """Plan an address's write (C1634): `_write_address` through the write gate, each object it
    makes tagged and recorded as Mercury's, then the record's primary read back."""
    def read_back(session, base, rid):
        from modules.netbox_client import _nb_read_by_id

        state, back = _nb_read_by_id(session, base, "dcim/devices", rid)
        return (state, _primary_of(back, f"primary_ip{facts['family']}")
                if state == "ok" else back)

    wrote = []
    out = _write_record(list_name, facts, actor, authority,
                        lambda session, base, _rid: _write_address(session, base, facts, wrote),
                        read_back, "address")
    return dict(out, interface=facts["interface"], wrote=wrote)


def _status_of(record: dict) -> str:
    from modules.netbox_client import _status_value

    return _status_value(record) or ""


def write_status(list_name: str, facts: dict, actor: str, authority: str) -> dict:
    """Set status's write (C4422), the one home both entry points share (the NetBox tab's
    confirm, `set_status`, and a plan's step, `plan_engine`): *facts*' record PATCHed through
    the write gate (`_nb_patch`: the master switch, its before in the modification record) as
    *actor* on *authority*, then read back. Run inside the caller's `list_writer`.
    ``{"ok", "list", "device", "record", "from", "to", "now", "error"}``."""
    return _write_record(list_name, facts, actor, authority,
                         _patching({"status": facts["status"]}),
                         lambda session, base, rid: _read_status(session, base, rid), "status")


def _read_status(session, base: str, rid) -> tuple:
    from modules.netbox_client import _nb_read_by_id

    state, back = _nb_read_by_id(session, base, "dcim/devices", rid)
    return (state, _status_of(back)) if state == "ok" else (state, back)


def write_management(list_name: str, facts: dict, actor: str, authority: str) -> dict:
    """Set management's write (C2617): the mark PATCHed as `write_status` writes a status, read
    back as NetBox renders it, then the network's inventory read again at once, so the mark is
    in force in Mercury when this answers: until the inventory holds it, an observe-only device
    is still one Mercury changes. An inventory that could not be read is the result's error,
    never a success."""
    from modules import inventory
    from modules.device_netbox import record_by_name
    from modules.inventory import management

    def read_back(session, base, _rid):
        state, back = record_by_name(session, base, facts["record"]["name"], context=True)
        return (state, management.mark(back)["mode"]) if state == "ok" else (state, back)

    out = _write_record(list_name, facts, actor, authority,
                        _patching(facts["plan"]["updates"][0]["payload"]), read_back,
                        "management")
    if out["now"] is None:
        return out
    got = inventory.refresh_list(list_name)
    row = management.row_of(list_name, facts["device"])
    out["in_force"] = ((management.OBSERVE if management.is_observe(row) else management.MANAGE)
                       if got.get("ok") and row else "")
    if out["ok"] and out["in_force"] != facts["status"]:
        out["ok"] = False
        out["error"] = (f"Mercury's inventory of {list_name} "
                        + (f"could not be read again ({got.get('error') or 'no reason'})"
                           if not got.get("ok") else
                           f"holds {out['in_force'] or 'no row for it'}")
                        + ": the mark is not in force here until the inventory is next read")
    return out


def _patching(payload: dict):
    """The write of one PATCH of the device record with *payload* (`_write_record`)."""
    def write(session, base, rid):
        from modules.netbox_client import _nb_patch

        _nb_patch(session, base, f"dcim/devices/{rid}/", payload)
    return write


def _write_record(list_name: str, facts: dict, actor: str, authority: str, write,
                  read_back, what: str) -> dict:
    """Run *write(session, base, id)* on *facts*' device record through the write gate, then
    read its *what* back by *read_back(session, base, id)* (``("ok", value)`` or why not): the
    one write Set status, Set management and Plan an address share."""
    from modules import netbox_guard as nbg
    from modules.netbox_client import _nb_ready

    rec = facts["record"]
    out = {"ok": False, "list": list_name, "device": facts["device"], "record": rec,
           "from": rec.get("status") or "", "to": facts["status"], "now": None, "error": ""}
    ok, err, session, base = _nb_ready()
    if not ok:
        out["error"] = f"NetBox could not be reached: {err}"
        return out
    try:
        with nbg.for_list(list_name, actor=actor, authority=authority):
            write(session, base, rec["id"])
    except Exception as exc:                          # noqa: BLE001 (said in the result)
        log.exception("netbox_ops: setting %s's NetBox %s failed", facts["device"], what)
        out["error"] = str(exc)
    state, back = read_back(session, base, rec["id"])
    if state == "ok":
        out["now"] = back
        if not out["error"] and out["now"] != facts["status"]:
            out["error"] = (f"NetBox read back {out['now'] or f'no {what}'} on device "
                            f"{rec['id']}, not {facts['status']}: the write did not land")
    else:
        out["error"] = out["error"] or (f"the read-back of NetBox device {rec['id']} failed "
                                        f"({back}): whether its {what} changed is unknown")
    out["ok"] = not out["error"]
    return out


def _moved(device: str, what: str, read: dict):
    """The refusal of a record that moved since the preview, naming both hashes and its *what*
    now (*read*'s facts, as the confirm just read them)."""
    def words(approved: str, now: str, plan: dict) -> str:
        held = ((read.get("facts") or {}).get("record") or {}).get("status")
        if what in ("address", "device"):
            held = (f"not planned, with {W.counted(len(plan['creates']), 'object')} to create and "
                    f"{len(plan['updates'])} to update")
        return (f"{device}'s NetBox record changed since the preview: the preview's plan hashed "
                f"{approved[:12]}, NetBox's now hashes {now[:12]} (its {what} now "
                f"{held or 'unknown'}): preview again")
    return words


def set_status(list_name: str, device: str, status: str, data: dict, actor: str,
               where: str = "the device's NetBox tab", what: str = "status",
               fields: dict = None) -> dict:
    """Confirm and run Set status (C4422), Set management (C2617, *what* ``management``,
    *status* the mark), Plan an address (C1634, ``address``, *status* the address and
    *fields* its ``interface``) or Plan a device (C2527, ``device``, its *fields*): one network writer held from the check to the read-back, the confirm
    (`authorize`: the master switch, the token, the facts again, refusing a record that moved),
    then its write. Raises `Refused` before anything is written."""
    from modules import netbox_guard as nbg

    if not list_name:
        raise Refused({"ok": False, "error": "list_name is required"}, 400)
    read = {}

    def recompute():
        read["facts"] = facts_to_set(what, list_name, device, status, fields)
        return read["facts"]["plan"]
    try:
        with nbg.list_writer(list_name, f"setting {device}'s NetBox {what}", actor):
            authorize(data, what, list_name, recompute, actor, moved=_moved(device, what, read))
            facts = read["facts"]
            authority = (f"{where}'s one-time confirmation of setting {device}'s NetBox {what} "
                         f"from {facts['record']['status'] or 'none'} to {status}, by {actor}")
            if what == "management":
                return write_management(list_name, facts, actor, authority)
            if what == "address":
                return write_address(list_name, facts, actor, authority)
            if what == "device":
                return write_device(list_name, facts, actor, authority)
            return write_status(list_name, facts, actor, authority)
    except nbg.NetBoxBusy as exc:
        raise Refused({"ok": False, "busy": True, "error": (
            f"Not set: {exc}. Nothing was written; confirm again once it finishes")},
            409) from None


def facts_to_set(what: str, list_name: str, device: str, status: str,
                 fields: dict = None) -> dict:
    """The plan of setting *device*'s *what* (status, management or address) to *status*, or
    of making its record (device) from *fields*."""
    if what == "address":
        return address_facts(list_name, device, status, (fields or {}).get("interface", ""))
    if what == "device":
        return device_facts(list_name, device, fields)
    return (management_facts if what == "management" else status_facts)(
        list_name, device, status)


def _refuse_while_written(names, done: str) -> None:
    """Refuse, naming the writer, while any of *names*' NetBox objects are being written
    (`netbox_guard.list_writer_now`, the one writer per network): a preview read from a NetBox
    mid-write plans against a state that is moving (C1038: Default's import and a second
    preview of it ran at once). Raises `Refused` (409); reads nothing else."""
    from modules import netbox_guard as nbg

    for name in names:
        busy = nbg.list_writer_now(name)
        if busy is not None:
            raise Refused({"ok": False, "busy": True, "error": (
                f"Not {done}: {nbg.NetBoxBusy(name, busy)}. Nothing was read from NetBox; "
                f"preview again once it finishes.")}, 409)


def dry_run(operation: str, list_name: str, actor: str, progress_id: str = "",
            device: str = "", holder: int = 0, address: str = "", status: str = "",
            fields: dict = None) -> dict:
    """The preview's facts: ``{"ok", "list", "device"?, "device_count"?, "plan", "cables"?,
    "held"?, ...authorization}``, the raw dry run kept here (the caller masks what it draws).
    *device* scopes an import to one device of the list (C1344). A one-list import carries
    ``held``: each device address a Decommissioning record holds (C1504). Free (``free``)
    previews freeing *address* from the record *holder* (`free_facts`). Raises `Refused`."""
    from modules import op_progress
    from modules.netbox_client import (remove_list_from_netbox, sync_all_lists_to_netbox,
                                       sync_list_to_netbox)

    if operation not in OPERATIONS:
        raise Refused({"ok": False, "error": f"no operation {operation!r}"}, 404)
    if operation == "plan_device":
        return {"ok": True, "list": list_name, "device": device,
                "choices": device_choices(list_name)}
    if operation in ("status", "management", "address", "device"):
        if not configured():
            raise Refused({"ok": False, "error": "NetBox is not configured — set URL and API "
                           "token first."}, 400)
        from modules.netbox_guard import writes_allowed
        facts = facts_to_set(operation, list_name, device, status, fields)
        return {"ok": True, "list": list_name, **facts, "writes_allowed": writes_allowed(),
                **authorization_for(operation, list_name, facts["plan"])}
    if operation == "free":
        if not configured():
            raise Refused({"ok": False, "error": "NetBox is not configured — set URL and API "
                           "token first."}, 400)
        from modules.netbox_guard import writes_allowed
        facts = free_facts(list_name, holder, address)
        return {"ok": True, "list": list_name, "device": device, **facts,
                "writes_allowed": writes_allowed(),
                **authorization_for("free", list_name, facts["plan"])}
    if operation == "forget":
        # Reads Mercury's own record only: NetBox is not asked, so it need not be configured.
        if not list_name:
            raise Refused({"ok": False, "error": "list_name is required"}, 400)
        plan = forget_plan(list_name)
        return {"ok": True, "list": list_name, "forgets": plan["forgets"],
                **authorization_for("forget", list_name, plan)}
    if not configured():
        raise Refused({"ok": False, "error": "NetBox is not configured — set URL and API token "
                       "first."}, 400)
    if operation == "remove":
        if not list_name:
            raise Refused({"ok": False, "error": "list_name is required"}, 400)
        try:
            result = remove_list_from_netbox(list_name, dry_run=True, actor=actor)
        except Exception as exc:                      # noqa: BLE001
            log.exception("netbox_ops: removal preview failed for '%s'", list_name)
            raise Refused({"ok": False, "error": str(exc)}, 500) from None
        result.update(authorization_for("remove", list_name, _removal_plan(result)))
        return result
    if operation == "import_all":
        payload = all_lists_with_devices()
        if not payload:
            raise Refused({"ok": False, "error": "No device lists have any devices"}, 400)
        _refuse_while_written([n for n, _d in payload], "previewed")
        try:
            result = sync_all_lists_to_netbox(payload, dry_run=True, progress_id=progress_id,
                                              actor=actor, cables_from_lldp=True)
        except Exception as exc:                      # noqa: BLE001
            log.exception("netbox_ops: import-all preview failed")
            op_progress.finish(progress_id, "failed")
            raise Refused({"ok": False, "error": str(exc)}, 500) from None
        op_progress.finish(progress_id)
        plan = result.get("plan", {})
        return {"ok": True, "list": ALL_LISTS, "device_count": sum(len(d) for _, d in payload),
                "plan": plan, "cables_by_list": result.get("cables") or {},
                # C1510: what the import does not model reaches its preview.
                "skipped": list(result.get("skipped") or []),
                **authorization_for("import_all", ALL_LISTS, plan)}
    name, devices = list_devices(list_name)
    if name is None:
        raise Refused({"ok": False, "error": "Device list not found"}, 404)
    if not devices:
        raise Refused({"ok": False, "error": f"List '{name}' has no devices"}, 400)
    devices = scoped(name, devices, device)
    _refuse_while_written([name], "previewed")
    try:
        result = sync_list_to_netbox(name, devices, dry_run=True, progress_id=progress_id,
                                     actor=actor, cables_from_lldp=True)
    except Exception as exc:                          # noqa: BLE001
        log.exception("netbox_ops: import preview failed for '%s'", name)
        op_progress.finish(progress_id, "failed")
        raise Refused({"ok": False, "error": str(exc)}, 500) from None
    op_progress.finish(progress_id)
    plan = result.get("plan", {})
    return {"ok": True, "list": name, "device": device, "device_count": len(devices),
            "plan": plan, "cables": result.get("cables"),
            "held": list(result.get("held_by_retired") or []),
            "skipped": list(result.get("skipped") or []),        # C1510
            **authorization_for("import", name, plan)}


def start_import(operation: str, list_name: str, data: dict, actor: str,
                 progress_id: str = "", where: str = "v2's NetBox page", on_end=None,
                 device: str = "") -> dict:
    """Confirm and start an import (one list, or every list) on a thread: ``{"ok", "status":
    "started", "list", "device_count"}``. Raises `Refused`. *on_end(outcome)* runs when it ends.
    *device* scopes a one-list import to one device, as its preview was (C1344): the plan is
    recomputed over that one device, so it is the plan the person confirmed."""
    from modules import netbox_guard as nbg
    from modules import op_progress
    from modules.netbox_client import (set_sync_running, sync_all_lists_to_netbox,
                                       sync_list_to_netbox)

    if not configured():
        raise Refused({"ok": False, "error": "NetBox is not configured"}, 400)
    if operation == "import_all":
        payload = all_lists_with_devices()
        if not payload:
            raise Refused({"ok": False, "error": "No device lists have any devices"}, 400)
        try:
            authorize(data, "import_all", ALL_LISTS, actor=actor,
                      recompute=lambda: sync_all_lists_to_netbox(
                          payload, dry_run=True, progress_id=progress_id,
                          actor=actor, cables_from_lldp=True).get("plan", {}))
        except Refused:
            op_progress.finish(progress_id, "refused")
            raise
        names = [n for n, _ in payload]

        def _run_all():
            outcome = "done"
            try:
                for n in names:
                    set_sync_running(n, True)
                op_progress.update(progress_id, phase="importing", devices_done=0,
                                   writing=True)
                sync_all_lists_to_netbox(payload, progress_id=progress_id, actor=actor,
                                         authority=f"{where}'s one-time confirmation of this "
                                                   f"import-all, by {actor}",
                                         cables_from_lldp=True)
            except Exception as exc:                  # noqa: BLE001
                outcome = "failed"
                log.error("netbox_ops: import-all thread failed: %s", exc, exc_info=True)
            finally:
                for n in names:
                    set_sync_running(n, False)
                op_progress.finish(progress_id, outcome)
                if on_end:
                    on_end(outcome)
        threading.Thread(target=_run_all, daemon=True, name="netbox-import-all").start()
        return {"ok": True, "status": "started", "list": f"{W.counted(len(payload), 'list')}",
                "device_count": sum(len(d) for _, d in payload)}

    name, devices = list_devices(list_name)
    if name is None:
        raise Refused({"ok": False, "error": "Device list not found"}, 404)
    if not devices:
        raise Refused({"ok": False, "error": f"List '{name}' has no devices"}, 400)
    devices = scoped(name, devices, device)
    try:
        authorize(data, "import", name, actor=actor,
                  recompute=lambda: sync_list_to_netbox(name, devices, dry_run=True,
                                                        progress_id=progress_id,
                                                        actor=actor,
                                                        cables_from_lldp=True).get("plan", {}))
    except Refused:
        op_progress.finish(progress_id, "refused")
        raise
    busy = nbg.list_writer_now(name)
    if busy is not None:
        op_progress.finish(progress_id, "refused")
        raise Refused({"ok": False, "busy": True, "error": (
            f"Not imported: {nbg.NetBoxBusy(name, busy)}. Nothing was written; import again "
            "once it finishes.")}, 409)

    def _run():
        outcome = "done"
        try:
            set_sync_running(name, True)
            op_progress.update(progress_id, phase="importing", devices_done=0, writing=True)
            sync_list_to_netbox(name, devices, progress_id=progress_id, actor=actor,
                                authority=f"{where}'s one-time confirmation of this import, "
                                          f"by {actor}", cables_from_lldp=True)
        except Exception as exc:                      # noqa: BLE001
            outcome = "failed"
            log.error("netbox_ops: import thread failed: %s", exc, exc_info=True)
        finally:
            set_sync_running(name, False)
            op_progress.finish(progress_id, outcome)
            if on_end:
                on_end(outcome)
    threading.Thread(target=_run, daemon=True, name=f"netbox-import-{name}").start()
    set_sync_running(name, True)
    return {"ok": True, "status": "started", "list": name, "device_count": len(devices)}


def remove(list_name: str, data: dict, actor: str, where: str = "v2's NetBox page",
           only=None) -> dict:
    """Confirm and run a removal of what Mercury created and recorded for *list_name*, in the
    request. Returns the sync's result; raises `Refused`. `data["forget_only"]` drops Mercury's
    record of exactly the entries *only* instead, which deletes nothing and needs neither the
    switch nor a token of its own: its one caller, v2's Stop tracking (`forget`), has confirmed
    by hash first. (Today's Just stop tracking called it unbound; it left with today's NetBox
    tab at 7.8, 2026-10-17.)"""
    from modules.netbox_client import remove_list_from_netbox

    if not list_name:
        raise Refused({"ok": False, "error": "list_name is required"}, 400)
    if data.get("forget_only"):
        return remove_list_from_netbox(list_name, forget_only=True, actor=actor, only=only)
    previewed = {}

    def recompute():
        previewed["dry"] = remove_list_from_netbox(list_name, dry_run=True, actor=actor)
        return _removal_plan(previewed["dry"])
    authorize(data, "remove", list_name, actor=actor, recompute=recompute)
    try:
        # The confirmed preview's cascade, so the removal reads back what it said would go
        # with the deletes as well as the deletes themselves (C150).
        return remove_list_from_netbox(
            list_name, actor=actor,
            authority=f"{where}'s one-time confirmation of this Remove, by {actor}",
            taken=((previewed.get("dry") or {}).get("cascade") or {}).get("taken") or [])
    except Exception as exc:                          # noqa: BLE001
        log.exception("netbox_ops: removal failed for '%s'", list_name)
        return {"ok": False, "error": str(exc)}


def forget(list_name: str, data: dict, actor: str) -> dict:
    """Confirm and run v2's Stop tracking (C954): Mercury forgets the objects it created for
    *list_name*, deleting nothing in NetBox. The confirm is bound to a hash of the record's
    entries the preview read (`forget_plan`): the token is consumed, the record read again and
    hashed, and a record that moved is refused, naming both hashes. The master switch is not a
    gate: nothing is sent to NetBox. One NetBox writer per list holds from the check to the
    forget, so an import cannot record between them. The forgetting itself is `remove`'s
    `forget_only`, given exactly the confirmed entries. Returns its
    result; raises `Refused`."""
    from modules import netbox_guard as nbg

    if not list_name:
        raise Refused({"ok": False, "error": "list_name is required"}, 400)
    read = {}

    def recompute():
        read["plan"] = forget_plan(list_name)
        return read["plan"]
    try:
        with nbg.list_writer(list_name, "stop tracking", actor):
            authorize(data, "forget", list_name, recompute, actor, switch=False,
                      moved=_forget_moved(list_name))
            only = [(o["endpoint"], o["id"]) for o in read["plan"]["forgets"]]
            return remove(list_name, {"forget_only": True}, actor, only=only)
    except nbg.NetBoxBusy as exc:
        raise Refused({"ok": False, "busy": True, "error": (
            f"Not forgotten: {exc}. Mercury's record was not changed; confirm again once it "
            "finishes")}, 409) from None
