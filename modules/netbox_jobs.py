"""NetBox import and removal as jobs for v2's NetBox page (cutover blocker 2, 2026-10-10). A
preview runs the real dry run (`netbox_ops.dry_run`, about a minute on the lab, measured
2026-09-28) on a thread, so no request waits on it; an import runs on the import's own thread.
Each job's answer is stored under its id in ``DATA_DIR/netbox_jobs/<id>.json`` (several worker
processes are assumed, so never in memory), and announced on the ``netbox`` key when it lands, so
the page's card redraws from the store: no polling.

A preview's answer is the preview component's own dict (`preview_confirm.netbox_import_preview`,
`netbox_removal_preview`), MASKED (`outbound.mask_payload`) after the token is bound to the
truthful plan, with the token beside it: a capability this server issued for the confirm to hand
back, never a stored secret. A removal runs in its request (it deletes only what Mercury created
and recorded), and its result is the recorded removal's own. So does Stop tracking (`forget`,
C954), the Remove card's second choice: previewed from Mercury's created record alone, confirmed
by its hash, deleting nothing in NetBox, recorded as a forget-only removal. And so does Free
(`free`, C1504), offered on an import's preview for each device address a Decommissioning record
holds: previewed from that record's addresses, confirmed by its hash, written as Retire frees a
record's, read back, and recorded in its own job record.

An import's job record is also its record for History (B8, `history`): who confirmed it
(``actor``, with ``previewed_by`` beside it), when it started and ended, and its result; a removal's and a Stop
tracking's is the removal record (`netbox_guard.record_removal`).
"""

import json
import logging
from modules import words as W
import os
import threading
import time
import uuid

log = logging.getLogger(__name__)

STATES = ("previewing", "choosing", "previewed", "refused", "importing", "imported", "failed")

#: The Remove card's second choice (C954): its words, as the card draws them and the removal
#: preview names them.
FORGET_CONTROL = "Stop tracking instead…"

#: The phases `netbox_client` reports through `op_progress` while it reads and plans or writes,
#: in order: (its phase words, the step's key, the step's words). THE stepper's steps (the one
#: stepper, 2026-10-12).
PHASES = (("setting up the region, site and template", "setup", "Region, site and template"),
          ("reading and planning each device", "devices", "Each device"),
          ("cables between devices", "cables", "Cables between devices"))


def run_card(job: dict, progress) -> dict:
    """A previewing or importing job on THE stepper (`run_stepper.at_step`): its declared steps,
    the one it is on from *progress* (`op_progress.get`; None after a restart, which starts it
    at the first), with that step's counts as its note. None in any other state.

    An import's confirm re-checks the plan in its request, so the card it draws starts there,
    done; the write then runs the same phases again, from when it says so (`writing`)."""
    from modules import run_stepper as RS

    state, op, p = job.get("state"), job.get("operation") or "", progress or {}
    if state not in ("previewing", "importing"):
        return None
    name = "every network" if op == "import_all" else (job.get("list") or "NetBox")
    at = next((i for i, (ph, _k, _w) in enumerate(PHASES) if ph == p.get("phase")), 0)
    if op == "remove":
        # The removal's dry run reads what Mercury created and recorded; it names no phase.
        steps, current = (("read", "What it created, read"), ("preview", "The preview")), 0
    elif op == "forget":
        # Stop tracking reads Mercury's created record alone (C954); it names no phase.
        steps, current = (("read", "Mercury's record, read"), ("preview", "The preview")), 0
    elif op == "free":
        # Free reads the retired record and its addresses (C1504); it names no phase.
        steps, current = (("read", "The retired record, read"), ("preview", "The preview")), 0
    elif op == "plan_device":
        # Plan a device reads what NetBox can give it (C2527); no phase.
        steps, current = (("read", "Sites, roles and types, read"), ("form", "The form")), 0
    elif op in SET_OPERATIONS:
        # Set status, Set management and Plan an address read the device's record (C4422,
        # C2617, C1634); no phase.
        steps, current = (("read", "The device's record, read"), ("preview", "The preview")), 0
    elif state == "previewing":
        steps = tuple((k, w + (" read and planned" if k == "devices" else ""))
                      for _ph, k, w in PHASES) + (("preview", "The preview"),)
        current = at
    else:
        steps = (("recheck", "The plan re-checked"),) + tuple(
            (k, w + (" written" if k == "devices" else "")) for _ph, k, w in PHASES)
        current = 1 + at if p.get("writing") else 1
    note = p.get("step_words", "") if p else "this server process holds no progress for it"
    return RS.at_step(name, "NetBox progress", steps, current, elapsed_s=(
        round(p["elapsed_s"]) if p.get("elapsed_s") is not None else None), note=note,
        device=False)


def _dir() -> str:
    from modules.config import DATA_DIR

    return os.path.join(DATA_DIR, "netbox_jobs")


def _path(job_id: str) -> str:
    return os.path.join(_dir(), f"{job_id}.json")


def valid(job_id: str) -> bool:
    from modules import op_progress

    return op_progress.valid_id(job_id)


def _write(job_id: str, doc: dict) -> None:
    from modules.filestore import write_atomic

    doc = dict(doc, at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    write_atomic(_path(job_id), json.dumps(doc, sort_keys=True))


def read(job_id: str) -> dict:
    """The job's stored answer, or ``{"state": "unknown"}`` (never started here, or gone)."""
    if not valid(job_id) or not os.path.exists(_path(job_id)):
        return {"state": "unknown", "id": job_id}
    try:
        with open(_path(job_id), encoding="utf-8") as fh:
            return dict(json.load(fh), id=job_id)
    except (OSError, ValueError) as exc:
        return {"state": "unknown", "id": job_id, "error": f"its record cannot be read: {exc}"}


def _announce() -> None:
    from modules import invalidation

    try:
        invalidation.announce(["netbox"], "netbox-job")
    except Exception:                                 # noqa: BLE001 (counted by announce)
        log.debug("netbox_jobs: the announcement could not be sent", exc_info=True)


def new_id() -> str:
    return uuid.uuid4().hex


#: The import jobs History draws (B8): confirmed, so started, running or ended. A preview, a
#: refusal and a removal or Stop tracking are not imports (the removal record holds those two).
IMPORT_OPERATIONS = ("import", "import_all", "hosts")
#: The jobs that set one thing on one device's record (C4422, C2617); the job's ``status`` is
#: what it sets: a NetBox status, or the management mark.
SET_OPERATIONS = ("status", "management", "address", "device")
IMPORT_STATES = ("importing", "imported", "failed")


def history(list_name: str) -> dict:
    """Every confirmed import that wrote, or tried to write, *list_name* into NetBox, and every
    Add hosts to NetBox… (``hosts``, modules/nsot/hosts_op.py), read from the jobs' own records
    (B8): ``{"rows": [...newest first], "error"}``. An import of every
    network is *list_name*'s when its results name it. One read of the store per call, whatever
    the number of devices; a record that cannot be read is counted in *error*, never skipped
    as if absent. No store yet is no import yet, which is not an error."""
    folder = _dir()
    if not os.path.isdir(folder):
        return {"rows": [], "error": ""}
    rows, bad = [], []
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json"))
    except OSError as exc:
        return {"rows": [], "error": f"the NetBox job records could not be listed: {exc}"}
    for name in names:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as exc:
            bad.append(f"{name}: {exc}")
            continue
        if doc.get("operation") not in IMPORT_OPERATIONS or doc.get("state") not in IMPORT_STATES:
            continue
        mine = (list_name in (doc.get("results") or {}) if doc["operation"] == "import_all"
                else doc.get("list") == list_name)
        if mine:
            rows.append(dict(doc, id=name[:-len(".json")]))
    rows.sort(key=lambda r: str(r.get("at") or ""), reverse=True)
    return {"rows": rows, "error": (f"{W.counted(len(bad), 'NetBox job record')} could not be read "
                                    f"({bad[0]})" if bad else "")}


def start_preview(operation: str, list_name: str, actor: str, confirm: dict,
                  device: str = "", holder: int = 0, address: str = "",
                  status: str = "", fields: dict = None) -> str:
    """Start a preview job; its id. *confirm* is who would confirm, read in the request.
    *device* scopes an import to one device of the list (C1344); the job keeps it, so its
    confirm recomputes the same plan. Free (``free``, C1504) previews freeing *address* (the
    management address of *device*'s import) from the Decommissioning record *holder*, and
    the job keeps all three, so its confirm recomputes the same plan."""
    from modules import netbox_ops, op_progress
    from modules.outbound import mask_payload
    from modules.preview_confirm import (netbox_address_preview, netbox_forget_preview,
                                         netbox_device_preview, netbox_free_preview,
                                         netbox_import_preview, netbox_management_preview,
                                         netbox_removal_preview,
                                         netbox_status_preview)

    job_id = new_id()
    device = device if operation in ("import", "free", "plan_device") + SET_OPERATIONS else ""
    label = "every network" if operation == "import_all" else (
        f"{device} in {list_name}" if device else list_name)
    op_progress.start(job_id, "previewed for " + {"remove": "removal",
                                                  "forget": "stopping tracking",
                                                  "free": "freeing an address",
                                                  "status": "setting a status",
                                                  "management": "setting management",
                                                  "address": "planning an address",
                                                  "plan_device": "planning a device",
                                                  "device": "planning a device"}.get(
                                                      operation, "import"),
                      f"NetBox ({label})", actor=actor)
    op_progress.on_phase(job_id, _announce)           # THE stepper redraws as the phase moves
    scope = {"device": device} if device else {}
    if operation == "free":
        scope.update(holder=holder, address=address)
    if operation in SET_OPERATIONS:
        scope.update(status=status, **({"fields": dict(fields)} if fields else {}))
    _write(job_id, {"state": "previewing", "operation": operation, "list": list_name,
                    "actor": actor, **scope})

    def _run():
        try:
            d = netbox_ops.dry_run(operation, list_name, actor, progress_id=job_id,
                                   device=device, holder=holder, address=address,
                                   status=status, fields=fields)
            if operation == "plan_device":
                # Plan a device's form (C2527), drawn from what NetBox holds: nothing to
                # confirm yet, so no token and no preview.
                _write(job_id, {"state": "choosing", "operation": operation,
                                "list": list_name, **scope, "actor": actor,
                                "choices": d["choices"]})
                return
            extra = {}
            if operation == "remove":
                # v2's Remove card offers Stop tracking beside it (C954).
                pv = netbox_removal_preview(d, confirm, forget_offered=FORGET_CONTROL)
            elif operation == "forget":
                pv = netbox_forget_preview(d, confirm)
            elif operation in SET_OPERATIONS:
                pv = {"status": netbox_status_preview, "management": netbox_management_preview,
                      "address": netbox_address_preview,
                      "device": netbox_device_preview}[operation](d, confirm)
                extra = {"record": d.get("record") or {}}
            elif operation == "free":
                pv = netbox_free_preview(d, confirm)
                extra = {"holder_name": (d.get("holder") or {}).get("name", "")}
            else:
                pv = mask_payload(netbox_import_preview(d, confirm,
                                                        all_lists=operation == "import_all"))
                # Each device address a Decommissioning record holds (C1504): the card offers
                # Free <address> from <record>… for each.
                extra = {"held": list(d.get("held") or [])}
            _write(job_id, {"state": "previewed", "operation": operation, "list": list_name,
                            **scope, **extra, "actor": actor, "preview": pv,
                            "token": d.get("token", ""),
                            "writes_allowed": bool(d.get("writes_allowed")),
                            "device_count": d.get("device_count")})
        except netbox_ops.Refused as exc:
            _write(job_id, {"state": "refused", "operation": operation, "list": list_name,
                            **scope, "actor": actor, "error": exc.payload.get("error", "")})
        except Exception as exc:                      # noqa: BLE001 (said on the card)
            log.exception("netbox_jobs: preview %s failed", job_id)
            _write(job_id, {"state": "refused", "operation": operation, "list": list_name,
                            **scope, "actor": actor, "error": f"the preview failed: {exc}"})
        finally:
            op_progress.finish(job_id)
            _announce()
    threading.Thread(target=_run, daemon=True, name=f"netbox-preview-{job_id[:8]}").start()
    return job_id


def _confirmed(job: dict, actor: str) -> dict:
    """The job's record from its confirm on: ``actor`` is who CONFIRMED (the gate verified
    them), the preview's kept as ``previewed_by``. B2 (W2, 2026-10-16): the confirm carried
    the preview's record forward whole, so all 8 job records of the sitting, the import
    d0d4031f77 among them, named the preview's actor ("unauthenticated") though every write
    the import made named the person."""
    return dict(job, actor=actor, previewed_by=job.get("actor", ""))


def start_import(job_id: str, data: dict, actor: str) -> dict:
    """Confirm the previewed import *job_id* and start it; its stored state. Raises
    `netbox_ops.Refused`."""
    from modules import netbox_ops, op_progress

    previewed = read(job_id)
    if previewed.get("state") != "previewed" or previewed.get("operation") not in (
            "import", "import_all"):
        raise netbox_ops.Refused({"ok": False, "error": "that preview is not one ready to "
                                  "confirm: preview again"}, 409)
    # Who confirmed it (B2's `_confirmed`: `actor` the confirmer, `previewed_by` the preview's
    # caller) and when it started (B8): the record History draws (`history`).
    job = dict(_confirmed(previewed, actor),
               started_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    operation, list_name = job["operation"], job["list"]
    op_progress.start(job_id, "re-checked, then imported",
                      f"NetBox ({'every network' if operation == 'import_all' else list_name})",
                      actor=actor)
    op_progress.on_phase(job_id, _announce)

    def on_end(outcome):
        from modules.netbox_client import sync_status_with_results
        from modules.nsot import listref

        status = sync_status_with_results()
        # Keyed by the network's id since C1944 (by its display name before); the job's
        # record names each network by its display name.
        lists = status.get("lists") or {}
        if operation == "import_all":
            shown = listref.by_display_name(lists)
        else:
            try:
                shown = [(list_name, listref.keyed(lists, list_name))]
            except listref.UnknownList:
                shown = []
        # Only a summary this import wrote (C1099): the store keeps each network's LAST
        # summary, so an import that failed before writing one would otherwise draw an earlier
        # import's result under its own failure. Both stamps are `%Y-%m-%dT%H:%M:%SZ`, UTC.
        results = {n: s.get("result") for n, s in shown
                   if s and str(s.get("timestamp") or "") >= job["started_at"]}
        _write(job_id, dict(job, state="imported" if outcome == "done" else "failed",
                            outcome=outcome, results=results, token=""))
        # Its `netbox` announcement wakes the NetBox-behind-the-golden reader (reader_wakes,
        # C1344), so a device's "NetBox holds less" row clears when its import lands.
        _announce()

    payload = dict(data, token=job.get("token", ""))
    # "importing" is written BEFORE the thread starts: one that ended first would otherwise be
    # overwritten, and the card would say "importing" for ever. A refusal puts the preview back.
    _write(job_id, dict(job, state="importing", token=""))
    try:
        netbox_ops.start_import(operation, list_name if operation == "import" else
                                netbox_ops.ALL_LISTS, payload, actor, progress_id=job_id,
                                where="v2's NetBox page", on_end=on_end,
                                device=job.get("device") or "")
    except netbox_ops.Refused:
        _write(job_id, previewed)                    # the preview back, as it was
        raise
    return read(job_id)


def remove(job_id: str, data: dict, actor: str) -> dict:
    """Confirm the previewed removal *job_id* and run it; ``{"result", "row"}`` as recorded.
    Raises `netbox_ops.Refused`."""
    from modules import netbox_guard, netbox_ops
    from modules.preview_confirm import netbox_removal_result

    job = read(job_id)
    if job.get("state") != "previewed" or job.get("operation") != "remove":
        raise netbox_ops.Refused({"ok": False, "error": "that preview is not one ready to "
                                  "confirm: preview again"}, 409)
    # A preview whose target cannot be selected (B9, C932: an object not read, what the deletes
    # take with them not established, nothing to delete) is refused here too, not only by the
    # card not drawing Remove: a confirm posted without the card must not run it.
    blocked = [t for t in (((job.get("preview") or {}).get("what") or {}).get("targets") or [])
               if not t.get("selectable")]
    if blocked:
        raise netbox_ops.Refused({"ok": False, "error": (
            "that preview cannot be confirmed: " + (blocked[0].get("why_not") or "it says why")
            + ". Nothing was deleted; read again")}, 409)
    result = netbox_ops.remove(job["list"], dict(data, token=job.get("token", "")), actor,
                               where="v2's NetBox page")
    status = netbox_guard.record_removal(job["list"], actor, result)
    drawn = netbox_removal_result(status["row"], status)
    _write(job_id, dict(_confirmed(job, actor), state="imported" if result.get("ok") else
                        "failed", token="",
                        removal=drawn))
    _announce()
    return read(job_id)


def forget(job_id: str, data: dict, actor: str) -> dict:
    """Confirm the previewed Stop tracking *job_id* (C954) and run it in the request
    (`netbox_ops.forget`: bound to the preview's hash, deleting nothing in NetBox); its result
    recorded in the removal record as forget-only, with each entry forgotten, and drawn from
    that row. Raises `netbox_ops.Refused`."""
    from modules import netbox_guard, netbox_ops
    from modules.preview_confirm import netbox_removal_result

    job = read(job_id)
    if job.get("state") != "previewed" or job.get("operation") != "forget":
        raise netbox_ops.Refused({"ok": False, "error": "that preview is not one ready to "
                                  "confirm: preview again"}, 409)
    result = netbox_ops.forget(job["list"], dict(data, token=job.get("token", "")), actor)
    status = netbox_guard.record_removal(job["list"], actor, result, forget_only=True)
    drawn = netbox_removal_result(status["row"], status)
    _write(job_id, dict(_confirmed(job, actor), state="imported" if result.get("ok") else
                        "failed", token="",
                        removal=drawn))
    _announce()
    return read(job_id)


def free(job_id: str, data: dict, actor: str) -> dict:
    """Confirm the previewed Free *job_id* (C1504) and run it in the request (`netbox_ops.free`:
    bound to the preview's hash, through the write gate, read back). Its record is this job's:
    who confirmed it, when, each address deleted or unassigned with the interface it was on,
    and what NetBox held after (each PATCH's before is in the modification record too); drawn
    from it now and when the card is read again. Raises `netbox_ops.Refused`."""
    from modules import netbox_ops
    from modules.preview_confirm import netbox_free_result

    job = read(job_id)
    if job.get("state") != "previewed" or job.get("operation") != "free":
        raise netbox_ops.Refused({"ok": False, "error": "that preview is not one ready to "
                                  "confirm: preview again"}, 409)
    result = netbox_ops.free(job["list"], job.get("device") or "", job.get("holder"),
                             job.get("address") or "", dict(data, token=job.get("token", "")),
                             actor)
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    row = dict(result, actor=actor, at=at)
    record = dict(_confirmed(job, actor), state="imported" if result.get("ok") else "failed",
                  token="", freed_at=at, free_record=result)
    try:
        _write(job_id, dict(record, freed=netbox_free_result(row)))
    except OSError as exc:
        # Its record not written is drawn as such (C1221): this answer is all that holds it.
        log.error("netbox_jobs: the record of freeing %s could not be written: %s",
                  job.get("address"), exc)
        return dict(record, id=job_id, freed=netbox_free_result(
            row, {"ok": False, "error": f"the job record could not be written: {exc}"}))
    _announce()
    return read(job_id)


def set_status(job_id: str, data: dict, actor: str) -> dict:
    """Confirm the previewed Set status (C4422), Set management (C2617), Plan an address
    (C1634) or Plan a device (C2527) *job_id* and run it in the request
    (`netbox_ops.set_status`: bound to the preview's hash, through the write gate, read back).
    Its record is this job's: who confirmed it, when, the status before and after, and what
    NetBox read back (the PATCH's before is in the modification record too). Raises
    `netbox_ops.Refused`."""
    from modules import netbox_ops
    from modules.preview_confirm import (netbox_address_result, netbox_device_result,
                                         netbox_management_result, netbox_status_result)

    job = read(job_id)
    what = job.get("operation") or ""
    if job.get("state") != "previewed" or what not in SET_OPERATIONS:
        raise netbox_ops.Refused({"ok": False, "error": "that preview is not one ready to "
                                  "confirm: preview again"}, 409)
    result = netbox_ops.set_status(job["list"], job.get("device") or "", job.get("status") or "",
                                   dict(data, token=job.get("token", "")), actor, what=what,
                                   fields=job.get("fields"))
    drawn = {"status": netbox_status_result, "management": netbox_management_result,
             "address": netbox_address_result, "device": netbox_device_result}[what]
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    row = dict(result, actor=actor, at=at)
    record = dict(_confirmed(job, actor), state="imported" if result.get("ok") else "failed",
                  token="", set_at=at, status_record=result)
    try:
        _write(job_id, dict(record, set_result=drawn(row)))
    except OSError as exc:
        # Its record not written is drawn as such (C1221): this answer is all that holds it.
        log.error("netbox_jobs: the record of setting %s's %s could not be written: %s",
                  job.get("device"), what, exc)
        return dict(record, id=job_id, set_result=drawn(
            row, {"ok": False, "error": f"the job record could not be written: {exc}"}))
    _announce()
    return read(job_id)
