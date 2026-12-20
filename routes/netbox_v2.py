"""routes/netbox_v2.py — Source of truth › NetBox on v2 (cutover blocker 2, 2026-10-10; the board
drawn under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md).

One page: NetBox's connection and the master switch, then every network with its devices, its last
import's result, and Import into NetBox… / Remove from NetBox…, with Import every network…. Each is
a preview job (`modules/netbox_jobs.py`, the real dry run on a thread), drawn in a card that redraws
when the job announces ``netbox``; the confirm is bound to that preview's one-shot token, gated
``approve`` as today's, and may turn NetBox writes on with it (C619: v2 could turn them off and not
on). The work is `modules/netbox_ops.py`'s, the one code path today's NetBox tab called too,
until it left at 7.8 (2026-10-17).
A Remove card also offers Stop tracking instead… (C954): its own preview job and the same
confirm, deleting nothing in NetBox and having Mercury forget what it created for the network.
An import may be scoped to one device (C1344): the device page's NetBox tab posts its device to
the same preview, and its card draws there.
An import's preview that finds a device's management address held by a Decommissioning record
offers Free <address> from <record>… (C1504): its own preview job (`free`) and the same confirm,
freeing that record's addresses as Retire frees a record's.
The device page's NetBox tab offers Set status… (C4422): its own preview job (`status`) and the
same confirm, writing that device's NetBox record's status alone.
"""

import logging

from flask import Blueprint, render_template, request

from routes.device_v2 import _strict, _who

log = logging.getLogger(__name__)

bp = Blueprint("netbox_v2", __name__, url_prefix="/v2/netbox")


def _devices(entry: dict) -> tuple:
    """``(count, from_netbox)``: the network's devices as the import reads them
    (`netbox_ops.list_devices`'s path, through `load_saved_devices`, the one dispatcher between a
    local list and a NetBox-sourced one, which serves NetBox's from its cache and never waits on
    NetBox). C933: this counted devices.csv alone, so a NetBox-sourced network read "no devices
    to import". A network whose directory does not exist holds nothing and is not created by
    asking (a read creates no list)."""
    import os

    from modules.config import LISTS_DIR
    from modules.device import load_saved_devices
    from modules.inventory.source_config import is_netbox_sourced

    folder = os.path.join(LISTS_DIR, entry["filename"])
    if not os.path.isdir(folder):
        return 0, False
    return (len(load_saved_devices(os.path.join(folder, "devices.csv"))),
            is_netbox_sourced(entry["name"]))


def _networks() -> list:
    """Every registered network: its devices, its last import's result, its removals."""
    from modules import netbox_guard
    from modules.device import get_device_lists
    from modules.netbox_client import sync_status_with_results
    from modules.nsot import listref

    lists = (sync_status_with_results().get("lists") or {})
    out = []
    for entry in get_device_lists():
        name = entry["name"]
        removals = netbox_guard.read_removals(name)
        try:    # keyed by the network's id since C1944, by its display name before
            last = listref.keyed(lists, name) or {}
        except listref.UnknownList:
            last = {}
        count, from_netbox = _devices(entry)
        out.append({"name": name, "devices": count, "from_netbox": from_netbox,
                    "last": last.get("result"), "last_at": str(last.get("timestamp") or ""),
                    "removals": len(removals.get("rows") or []),
                    "removals_unreadable": removals.get("state") == "unreadable"})
    return out


def _hosts() -> dict:
    """The Hosts found card of the network the person is on, or None: its own devices, or a
    controller, whose card SDN › Apps draws (C2973, board "Hosts found", Phase 2)."""
    from modules.nsot import hosts_op, listref
    from modules.readers import hosts_found
    from routes.list_param import named_list

    network = named_list(request) or listref.active().name
    return hosts_op.card(network) if hosts_found.home(network) == "netbox" else None


def _view() -> dict:
    from modules import installation_settings as I
    from modules import netbox_ops
    from modules.netbox_guard import writes_allowed

    health = I._health("netbox")
    # C's one sentence (Stage 5 step 6): the connection's stored health in the same words
    # Settings › Installation › Connections says it (`installation_settings.sentence`).
    said = I.sentence([{"spec": {"title": "NetBox"}, "health": health}])
    return {"configured": netbox_ops.configured(), "health": health, "said": said,
            "writes": writes_allowed(), "networks": _networks(), "hosts": _hosts()}


def _card(job: dict, code: int = 200, **ctx):
    from modules import netbox_jobs, op_progress

    progress = op_progress.get(job.get("id", "")) if job.get("id") else None
    return _strict(render_template("v2/_netbox_job.html", job=job,
                                   run=netbox_jobs.run_card(job, progress),
                                   forget_control=netbox_jobs.FORGET_CONTROL, **ctx), code)


@bp.route("", methods=["GET"])
def page():
    """The NetBox page; ``plan`` is the device Add device found no record of (C2527), which
    Plan a device's form then starts with."""
    return _strict(render_template("v2/netbox.html", who=_who(), active_nav="netbox",
                                   v=_view(),
                                   plan=(request.args.get("plan") or "").strip()[:64]))


@bp.route("/preview", methods=["POST"])
def preview():
    """Start a preview job (import, import every network, remove, or forget: the Remove card's
    Stop tracking instead…, C954) and draw its card."""
    from modules import identity, netbox_jobs
    from modules.preview_confirm import confirm_part

    operation = (request.form.get("operation") or "").strip()
    list_name = (request.form.get("list") or "").strip()
    # A one-device import (C1344): the device page's NetBox tab sends its device. Free (C1504)
    # names the device whose import found its address held.
    device = ((request.form.get("device") or "").strip()
              if operation in ("import", "free", "status", "management", "address",
                               "plan_device", "device") else "")
    if operation not in ("import", "import_all", "remove", "forget", "free", "status",
                         "management", "address", "plan_device", "device"):
        return _card({"state": "refused", "error": f"no operation {operation!r}: import, "
                      "import_all, remove, forget, free, status, management, address, "
                      "plan_device or device"}, 404)
    if operation != "import_all":
        from modules.nsot import listref
        if not listref.exists(list_name):
            return _card({"state": "refused", "error": f"there is no network {list_name!r}"},
                         404)
    holder, address = 0, ""
    if operation == "free":
        # Free <address> from <record>… on an import's preview (C1504): the record by its
        # NetBox id, the address as the import read it. Each is one token of its shape.
        from modules.netbox_ops import host_of
        raw_holder = (request.form.get("holder") or "").strip()
        address = (request.form.get("address") or "").strip()
        if not raw_holder.isdigit() or int(raw_holder) <= 0 or not host_of(address):
            return _card({"state": "refused", "operation": "free", "list": list_name,
                          "error": f"Free needs a NetBox device id and an address: got "
                                   f"{raw_holder[:20]!r} and {address[:60]!r}"}, 400)
        holder = int(raw_holder)
    status = ""
    if operation == "status":
        # Set status (C4422): the device tab's device and one of NetBox's statuses, each one
        # token of its shape (`netbox_ops.status_facts` holds both again).
        from modules.netbox_ops import STATUSES
        status = (request.form.get("status") or "").strip()
        if status not in STATUSES or not device:
            return _card({"state": "refused", "operation": "status", "list": list_name,
                          "error": f"Set status needs a device and one of NetBox's statuses "
                                   f"({', '.join(STATUSES)}): got {device[:64]!r} and "
                                   f"{status[:40]!r}"}, 400)
    if operation == "management":
        # Set management (C2617): what Mercury may do with the device, one of two words.
        from modules.netbox_ops import MANAGEMENT
        status = (request.form.get("mode") or "").strip()
        if status not in MANAGEMENT or not device:
            return _card({"state": "refused", "operation": "management", "list": list_name,
                          "error": "Set management needs a device and one of "
                                   f"{', '.join(MANAGEMENT)}: got {device[:64]!r} and "
                                   f"{status[:40]!r}"}, 400)
    fields = None
    if operation == "device":
        # Plan a device (C2527): `netbox_ops.device_facts` holds each field to what NetBox has.
        from modules.netbox_ops import DEVICE_FIELDS
        fields = {k: (request.form.get(k) or "").strip()[:64] for k in DEVICE_FIELDS}
        status = "planned"
    if operation == "address":
        # Plan an address (C1634): a Planned record's management address and its interface, as
        # the out-of-band review offers them; `netbox_ops.address_facts` holds each to its shape.
        status = (request.form.get("address") or "").strip()[:64]
        interface = (request.form.get("interface") or "").strip()[:64]
        if not device or not status or not interface:
            return _card({"state": "refused", "operation": "address", "list": list_name,
                          "error": "Plan an address needs a device, an address with its prefix "
                                   f"length and an interface: got {device[:64]!r}, {status!r} "
                                   f"and {interface!r}"}, 400)
        fields = {"interface": interface}
    job_id = netbox_jobs.start_preview(operation, list_name, identity.request_actor(),
                                       confirm_part(request, "approve"), device=device,
                                       holder=holder, address=address, status=status,
                                       fields=fields)
    return _card(netbox_jobs.read(job_id))


@bp.route("/job/<job_id>", methods=["GET"])
def job(job_id):
    """A job's card, redrawn from its record when it announces."""
    from modules import netbox_jobs

    return _card(netbox_jobs.read(job_id))


@bp.route("/job/<job_id>/confirm", methods=["POST"])
def confirm(job_id):
    """Confirm the previewed job: the import starts, the removal runs, or Mercury stops
    tracking what it created (C954, which writes nothing to NetBox); writes may come on with an
    import or removal when the person permits them."""
    from modules import identity, netbox_jobs, netbox_ops

    data = {"permit_writes": request.form.get("permit_writes") == "on"}
    current = netbox_jobs.read(job_id)
    try:
        if current.get("operation") == "remove":
            done = netbox_jobs.remove(job_id, data, identity.request_actor())
        elif current.get("operation") == "forget":
            done = netbox_jobs.forget(job_id, data, identity.request_actor())
        elif current.get("operation") == "free":
            done = netbox_jobs.free(job_id, data, identity.request_actor())
        elif current.get("operation") in netbox_jobs.SET_OPERATIONS:
            done = netbox_jobs.set_status(job_id, data, identity.request_actor())
        else:
            done = netbox_jobs.start_import(job_id, data, identity.request_actor())
    except netbox_ops.Refused as exc:
        return _card(current, exc.status, refused=exc.payload.get("error", ""))
    return _card(done)


@bp.route("/removals", methods=["GET"])
def removals():
    """Every recorded removal of a network, newest first, drawn as at its apply."""
    from modules import netbox_guard
    from modules.preview_confirm import netbox_removal_result

    name = (request.args.get("list") or "").strip()
    got = netbox_guard.read_removals(name)
    rows = [{**netbox_guard.removal_heading(r), "result": netbox_removal_result(r)}
            for r in got.get("rows") or []][:20]
    return _strict(render_template("v2/_netbox_removals.html", name=name, state=got["state"],
                                   error=got.get("error", ""), rows=rows))
