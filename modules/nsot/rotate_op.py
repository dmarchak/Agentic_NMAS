"""ROTATE, from the Device page (7.3): a device's login credential rotated,
recorded and persisted, previewed and confirmed, run as a job.

`credential_rotation` is the one implementation (`nmas-rotate-credential` is
the other entry point): `plan()` does the preflight, including a LIVE read of
the account's line; `rotate()` generates, stages before the push, pushes on a
held session, verifies on a fresh login, reverts only on a failed verify, and
records; `persist()` saves on the device and reads its startup back. This
module runs the two as ONE operation, holding the device across both so no
other operation lands between the record and the persist.

**Built assuming a fourth failure mode exists** (the operator, 2026-09-27:
three ways in three days for a rotation to leave a device unmanageable, B15,
C53, C106). So:

* every state between "the device changed" and "the tool holds it" is named,
  and the result draws each with its one action (`STATE_ACTIONS`);
* the apply is a JOB: rotate plus persist can pass the 100 s edge limit, and a
  request that dies mid-rotation must not be the only thing that knew;
* the job carries the confirming person's VERIFIED identity into its thread,
  so the rotation's commit says `Actor-Verified: access`;
* a process that dies mid-rotation (an app restart; a deploy causes one) leaves
  the staged credential, which job health names and `nmas-rotation-recover`
  settles by asking the device (C210, built first for exactly this);
* nothing the operation writes is removed until the record it protects is
  proven: the staged copy is cleared by `rotate()` only after the commit.
"""

import logging
import time

log = logging.getLogger(__name__)

KIND = "credential rotation"
ANNOUNCER = "rotation"
ANNOUNCE_KEYS = ("rotation",)

#: Rotate's steps as a person reads them (the operator, 2026-10-03, C370: read the account,
#: stage the new password, send, fresh login, record, persist), in the order they run:
#: ``(key, words, what it waits on, the step names the code notes for it)``. The stepper
#: draws these from the hold's progress trail (`device_ops.note`): a step is done once its
#: last name is noted. The names are the code's own (`credential_rotation.rotate`'s steps,
#: this module's "persisting", `_persist`'s stages); tests/test_job_stepper.py holds the two
#: to each other, and the manual's rotate page names each key.
STEPS = (
    ("read_account", "Read the account",
     "the device's account line, read live and compared with the plan you confirmed",
     ("preflight", "confirmation")),
    ("stage", "Stage the new password",
     "the new password generated (or, for a read-only account, the one given) and kept, "
     "encrypted, before anything is sent",
     ("generate", "given", "stage", "invalidate_redaction_cache")),
    ("send", "Send",
     "a held session to the device, the account's entry kind read again, the new line sent",
     ("original_session", "recheck_entry_kind", "push")),
    ("fresh_login", "Fresh login",
     "a new SSH login with the new password, and the stored form read back",
     ("verify_new_credential", "captured_type_9")),
    ("record", "Record",
     "the running configuration read, then one commit recording the new credential",
     ("post_capture", "golden_capture", "commit")),
    ("persist", "Persist",
     "the device's own save, and its startup configuration read back",
     ("persisting", "device_startup_config")),
)
#: Steps the code takes off the path (a failed verify puts the old line back), drawn on the
#: step they belong to.
DETOURS = {"revert": "fresh_login", "revert_verified": "fresh_login"}
#: The run's stages, its steps under each (`run_stepper.stages`, C3163): the account read and
#: the new password kept before anything is sent, the send, the fresh login, the record and
#: the device's own save.
STAGES = (("planned", "Planned", ("read_account", "stage")),
          ("rotating", "Rotating", ("send",)),
          ("verifying", "Verifying", ("fresh_login",)),
          ("done", "Done", ("record", "persist")))


def plan(list_name: str, hostname: str) -> dict:
    """`credential_rotation.plan()`: the preflight (which reads the device's
    account line LIVE), the masked program and the fingerprint to confirm."""
    from modules.nsot import credential_rotation as cr

    p = cr.plan(list_name, hostname)
    p.setdefault("device", hostname)
    p["list_name"] = list_name
    return p


def _inventory_login(list_name: str, hostname: str) -> tuple:
    """``(username, password)``: the login the record holds NOW, which after a rotation is the
    new one: persist is handed what the rotation recorded, read back from where it was
    written, never passed from step to step."""
    from modules.device import decrypt_field, load_saved_devices
    from modules.nsot import credential_rotation as cr

    row = next((d for d in load_saved_devices(cr._csv_path_for(list_name))
                if d.get("hostname") == hostname), None)
    return (row.get("username", ""), decrypt_field(row.get("password", ""))) if row else ("", "")


def _inventory_password(list_name: str, hostname: str) -> str:
    return _inventory_login(list_name, hostname)[1]


def run(list_name: str, hostname: str, *, actor: str, fingerprint: str,
        started_iso: str = "", via: str = "device page", actor_kind: str = "person",
        source: str = "rotation", account: dict = None) -> dict:
    """Rotate, then persist, holding the device across both. The result of the
    last step that ran, with `persist_skipped` saying why when it did not.

    *via*, *actor_kind* and *source* name the caller on the record and the commit: the
    scheduled rotation (`scheduled_rotation`, C724) runs THIS path with its own words, so its
    stages, records and History rows are a manual rotation's. *account* (C3427): another
    account rotated to its given password (`credential_rotation._rotate`); the device's own
    login, unchanged, signs in for the save."""
    from modules.nsot import credential_rotation as cr
    from modules.nsot import device_ops

    started_iso = started_iso or cr.utc_now()
    try:
        with device_ops.hold(list_name, hostname, "rotate", actor):
            result = cr.rotate(list_name, hostname, confirmed_fingerprint=fingerprint,
                               actor=actor, actor_kind=actor_kind, via=via, source=source,
                               **({"account": account} if account else {}))
            if result.get("state") != cr.ROTATED_PENDING_PERSIST:
                return result
            password = _inventory_password(list_name, hostname)
            login = _inventory_login(list_name, hostname)[0] if account else ""
            if not result.get("new_hash") or not password:
                # C541: the device's own save, never the lab boot-file chain (C50).
                result["persist_skipped"] = (
                    "the rotation did not carry the hash, or the inventory holds no credential "
                    "after it: the device IS rotated and recorded, and a reload would boot the "
                    "old credential; persist it now (Persist on this page, or "
                    f"nmas-persist-native {hostname} --list {list_name})")
                return result
            device_ops.note("persisting")
            return cr.persist(result, mgmt_ip=result.get("mgmt_ip", ""),
                              username=login if account else result.get("username", ""),
                              password=password,
                              hostname=hostname, new_hash=result["new_hash"],
                              after_iso=started_iso,
                              platform=cr.platform_of(list_name, hostname),
                              list_name=list_name, via=via, actor=actor)
    except device_ops.DeviceBusy as exc:
        return {"device": hostname, "state": cr.NOT_STARTED, "steps": [],
                "reason": f"{exc}. Nothing was sent."}


def confirm_and_start(list_name: str, hostname: str, confirmed: str, *, actor: str,
                      ident=None) -> dict:
    """THE confirm, for the v2 device page's card (today's /rotate/apply left at 7.8): the plan
    computed again (its preflight reads the device), refused with nothing sent if it fails or
    its fingerprint moved, else the rotation started as a job whose payload is
    ``{"ok", "list", "result"}`` (`rotate_result`, masked). ``{"job", "plan"}``, or
    ``{"error", "status", "plan"}``."""
    from modules.outbound import mask_payload
    from modules.preview_confirm import rotate_result

    p = plan(list_name, hostname)
    if not p.get("ok"):
        return {"status": 409, "plan": p, "error": "Refused before anything was sent: "
                + (p.get("error") or "the preflight failed")}
    if p.get("fingerprint") != confirmed:
        return {"status": 409, "plan": p, "error": (
            f"The plan changed since the preview you confirmed ({confirmed} -> "
            f"{p.get('fingerprint')}): the account's line or entry kind moved. Nothing was "
            "sent; preview again.")}

    def work(list_name_, hostname_, *, actor, fingerprint):
        out = run(list_name_, hostname_, actor=actor, fingerprint=fingerprint)
        return mask_payload({"ok": True, "list": list_name_, "result": rotate_result(out, p)})

    job = start(list_name, hostname, actor=actor, fingerprint=confirmed, ident=ident, work=work)
    log.info("rotate: %s/%s started by %s as job %s", list_name, hostname, actor, job)
    return {"job": job, "plan": p}


def start(list_name: str, hostname: str, *, actor: str, fingerprint: str, ident=None,
          work=None) -> str:
    """Run the rotation as a job and return its id at once. *ident* is the
    request's verified identity, carried into the job's thread."""
    from modules import identity
    from modules.nsot import capture_job

    def _work(_job_id):
        with identity.carried(ident):
            return (work or run)(list_name, hostname, actor=actor, fingerprint=fingerprint)

    return capture_job.start(list_name, f"rotating {hostname}", actor, _work,
                             kind=KIND, announce_keys=ANNOUNCE_KEYS, announcer=ANNOUNCER,
                             device=hostname, card="rotate")
