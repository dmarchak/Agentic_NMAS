"""Carry a read-only account's new password to every device that holds it (C3427).

A profile's read-only account has one password, the store's, and every device holding the
account keeps the form it was given (its captured hash renders it), so a replaced password
reaches none of them by itself, and the deploy may never change an account line
(`deploy.assert_credentials_unchanged`). The new password is held PENDING in the store
(`credentials.set_read_account_pending`) while this operation carries it, device by device,
through the credential rotation's own order (`rotate_op.run` with an *account*: the deploy
login's session held open, the line sent, a fresh login as the account with the new password,
a revert only if that fails, the device's own form and its saved config recorded, the device's
save), and makes it current (`credentials.promote_read_pending`) once every device holding it
has taken it.

- **Preview** (`plan`): the devices the coverage says hold the account (board R's reader,
  `read_account.held`), each one's masked program and its rotation fingerprint, read live;
  one fingerprint over all of them is what a person confirms. Writes nothing.
- **Apply** (`run`): the plan computed again and refused, naming what moved, if its
  fingerprint differs; then one device at a time, in the preview's order, the first alone,
  stopping at the first that does not end rotated: the devices already done keep the new
  password (each verified by signing in with it), the rest keep the old, and the new one stays
  pending, so pressing it again carries it to the rest.
- **Record**: each device's rotation is its own record and commit (`Source: read-account-
  replace`); the promotion is the store's, recorded on Credentials' history by the caller.

Never returns or logs a password.
"""

import hashlib
import json
import logging
from modules import words as W

log = logging.getLogger(__name__)

SOURCE = "read-account-replace"
VIA = "read-only account replace"
PREVIEW_KIND = "read-only account new password preview"
RUN_KIND = "read-only account new password"
#: The run's job announces these when it ends (`invalidation.ANNOUNCERS`): the card's place
#: (`fleet_change`), each device's rotation record (`rotation`) and the profile's account
#: (`credentials`).
ANNOUNCER = "read-account-replace"
ANNOUNCE_KEYS = ("fleet_change", "rotation", "credentials")


def taken() -> tuple:
    """The rotation states in which a device holds the new password and Mercury recorded it:
    saved on the device, or its save not yet proven (a reload would boot the old one, said on
    the device's own record)."""
    from modules.nsot import credential_rotation as cr

    return (cr.ROTATED_PERSISTED, cr.ROTATED_PENDING_PERSIST, cr.ROTATED_UNVERIFIED)


def _ref_of(network: str, device: str, username: str) -> str:
    """The reference the device's intent renders the account from: its own committed entry's,
    so the hash is recorded where its render reads it."""
    import os

    from modules.config import get_list_data_dir
    from modules.nsot import hostvars

    repo = os.path.join(get_list_data_dir(network), "config_repo")
    for user in (hostvars.read_committed(repo, device) or {}).get("users") or []:
        if (user or {}).get("name") == username and (user or {}).get("secret_ref"):
            return user["secret_ref"]
    return ""


def holders(profile: str) -> dict:
    """``{"ok", "devices": [{"network", "device"}], "at", "error"}``: the devices whose
    read-only account comes from *profile* and holds it, as the coverage last read them. Not
    ok, naming why, while the coverage cannot be read."""
    from modules.nsot import read_account as RA

    got = RA.held()
    if got["value"] is None:
        return {"ok": False, "devices": [], "at": "",
                "error": f"which devices hold it cannot be told ({got['why']})"}
    rows = sorted(({"network": r["network"], "device": r["device"]}
                   for r in got["value"].get("devices") or []
                   if r.get("profile") == profile and r.get("holds")),
                  key=lambda r: (r["network"], r["device"]))
    return {"ok": True, "devices": rows, "at": got.get("at") or "", "error": ""}


def plan(profile: str) -> dict:
    """The preview: ``{"ok", "profile", "username", "devices": [{"network", "device",
    "program", "fingerprint", "ref"}], "already": [{"network", "device"}], "fingerprint",
    "error"}``. Refused, naming why, without a new password held, with no device holding the
    account, or with a device whose line cannot be read or whose intent names no reference for
    it. A device that already took the new password (a run stopped after it) is passed over,
    listed in *already*; with every device there, nothing is sent and the run makes it current.
    Reads each device; writes nothing."""
    from modules import credentials
    from modules.nsot import credential_rotation as cr
    from modules.sdn import authority

    profile = (profile or "").strip()
    out = {"ok": False, "profile": profile, "username": "", "devices": [], "already": [],
           "fingerprint": "", "error": ""}
    info = credentials.read_accounts().get(profile) or {}
    out["username"] = username = info.get("username", "")
    if not info.get("pending"):
        out["error"] = f"{profile}'s read-only account has no new password waiting"
        return out
    held = holders(profile)
    if not held["ok"]:
        out["error"] = held["error"]
        return out
    if not held["devices"]:
        out["error"] = (f"no device holds {profile}'s read-only account {username}, so there "
                        "is nothing to carry it to")
        return out
    refused, taken_ = [], [list(t) for t in info["pending"].get("taken") or []]
    for d in held["devices"]:
        if [d["network"], d["device"]] in taken_:
            out["already"].append({"network": d["network"], "device": d["device"]})
            continue
        managed = authority.device_refusal(d["network"], d["device"])
        if managed:
            refused.append(f"{d['device']} ({d['network']}): {managed}")
            continue
        p = cr.plan(d["network"], d["device"], account=username)
        ref = _ref_of(d["network"], d["device"], username)
        if not p.get("ok"):
            refused.append(f"{d['device']} ({d['network']}): {p.get('error') or 'refused'}")
            continue
        if not ref:
            refused.append(f"{d['device']} ({d['network']}): its intent names no reference "
                           f"for {username}")
            continue
        out["devices"].append({"network": d["network"], "device": d["device"],
                               "program": p["new_program"], "fingerprint": p["fingerprint"],
                               "ref": ref})
    if refused:
        out["error"] = "; ".join(refused)
        return out
    out["fingerprint"] = hashlib.sha256(json.dumps(
        [profile, username, info["pending"]["at"],
         [(d["network"], d["device"], d["fingerprint"]) for d in out["devices"]],
         [(d["network"], d["device"]) for d in out["already"]]],
        sort_keys=True).encode()).hexdigest()[:16]
    out["ok"] = True
    return out


def run(profile: str, confirmed: str, *, actor: str, verified: str) -> dict:
    """Carry the pending password to each device of the plan, in its order, the first alone
    before the rest, recording each that takes it (`credentials.note_read_pending_taken`); make
    it current once every one holds it. ``{"ok", "error", "profile", "results": [{"network",
    "device", "state", "reason", "took", "saved"}], "already", "promoted", "left"}``."""
    from modules import credential_changes, credentials
    from modules.nsot import credential_rotation as cr
    from modules.nsot import rotate_op

    if not actor or verified in ("", "none"):
        return {"ok": False, "error": "a password is carried to devices by a verified person",
                "profile": profile, "results": [], "promoted": False, "left": []}
    p = plan(profile)
    out = {"ok": False, "error": "", "profile": profile, "results": [], "promoted": False,
           "already": p.get("already") or [], "left": [d["device"] for d in p["devices"]]}
    if not p["ok"]:
        out["error"] = "Refused before anything was sent: " + p["error"]
        return out
    if p["fingerprint"] != confirmed:
        out["error"] = (f"The plan changed since the preview you confirmed ({confirmed} -> "
                        f"{p['fingerprint']}): a device's line, the devices holding the "
                        "account or the new password moved. Nothing was sent; preview again.")
        return out
    login = credentials.read_pending_login(profile)
    if not login["ok"]:
        out["error"] = "Refused before anything was sent: " + login["error"]
        return out
    for d in p["devices"]:
        account = {"username": login["username"], "password": login["password"],
                   "ref": d["ref"]}
        got = rotate_op.run(d["network"], d["device"], actor=actor, fingerprint=d["fingerprint"],
                            via=VIA, source=SOURCE, account=account)
        out["results"].append({"network": d["network"], "device": d["device"],
                               "state": got.get("state", ""), "reason": got.get("reason", ""),
                               "took": got.get("state") in taken(),
                               "saved": got.get("state") == cr.ROTATED_PERSISTED})
        out["left"].remove(d["device"])
        if got.get("state") in taken():
            try:
                credentials.note_read_pending_taken(profile, d["network"], d["device"])
                continue
            except Exception as exc:                  # noqa: BLE001 (said, and the run stops)
                log.exception("read-account replace: %s/%s took it, not recorded", d["network"],
                              d["device"])
                out["error"] = (f"{d['device']} took the new password, and the store did not "
                                f"record it ({type(exc).__name__}): stopped there; its reads "
                                "sign in with the old one until the new one is made current")
                return out
        else:
            out["error"] = (f"{d['device']} did not take it ({got.get('reason') or got.get('state')}): "
                            f"stopped there; {W.counted(len(out['left']), 'device')} not reached keep the "
                            "old password, and the new one stays waiting")
            log.warning("read-account replace: %s stopped at %s/%s", profile, d["network"],
                        d["device"])
            return out
    credentials.promote_read_pending(profile, actor=actor, verified=verified)
    rec = credential_changes.record(action="read_account_promoted", profile=profile,
                                    fields=["read-only account password"], actor=actor,
                                    verified=verified)
    out.update(ok=True, promoted=True, recorded=rec["ok"], record_error=rec["error"])
    log.info("read-account replace: %s's new password carried to %d device(s) by %s and made "
             "current", profile, len(out["results"]), actor)
    return out


def _masked(p: dict) -> dict:
    from modules.outbound import mask_payload
    return mask_payload(p)


def preview_start(profile: str, actor: str) -> str:
    """`plan` of *profile* as a job (it reads every device holding the account), its payload
    masked: ``{"profile", "plan"}``. Writes nothing; announces `fleet_change` when it ends and
    reopens on Credentials' Profiles from In progress."""
    from modules.nsot import capture_job, fleet_change
    from modules.nsot.read_account import page_of

    def work(_job):
        return preview_ended(profile, _masked(plan(profile)))
    return capture_job.start("", f"Preview carrying {profile}'s new read-only password", actor,
                             work, kind=PREVIEW_KIND, announce_keys=fleet_change.ANNOUNCE_KEYS,
                             announcer=fleet_change.ANNOUNCER, page=page_of(""))


def preview_ended(profile: str, planned: dict) -> dict:
    """The preview job's payload, naming its own end for In progress
    (`in_flight.page_finished_row`; C4696: the plan's ``ok`` sat inside ``plan``, so every
    preview read as failed)."""
    if planned.get("ok"):
        n = len(planned.get("devices") or [])
        return {"profile": profile, "plan": planned, "level": "ok",
                "words": f"previewed: {W.counted(n, 'device')}, waits for your confirm"}
    return {"profile": profile, "plan": planned, "level": "danger",
            "words": "refused: " + (planned.get("error") or "no reason was recorded")[:120]}


def run_ended(got: dict) -> dict:
    """The run's end in In progress's terms (C4696: its ``ok`` sat inside ``result``, so a carry
    that worked read as failed): done, stopped part way, or nothing sent."""
    if got.get("ok"):
        return {"level": "ok", "words": "carried, the new password made current"
                if got.get("promoted") else "carried"}
    why = (got.get("error") or "no reason was recorded")[:120]
    if got.get("results"):
        return {"level": "warn", "words": "stopped part way: " + why}
    return {"level": "danger", "words": "not sent: " + why}


def run_start(profile: str, confirmed: str, actor: str, verified: str) -> str:
    """`run` as a job, its payload masked: ``{"profile", "confirmed", "result"}``; when it is
    refused before sending (the plan moved), the plan made again in the job as ``plan``."""
    from modules.nsot import capture_job
    from modules.nsot.read_account import page_of

    def work(_job):
        got = run(profile, confirmed, actor=actor, verified=verified)
        out = {"profile": profile, "confirmed": confirmed, "result": _masked(got)}
        out.update(run_ended(got))
        if not got["results"] and not got["ok"]:
            out["plan"] = _masked(plan(profile))
        return out
    return capture_job.start("", f"Carry {profile}'s new read-only password", actor, work,
                             kind=RUN_KIND, announce_keys=ANNOUNCE_KEYS, announcer=ANNOUNCER,
                             page=page_of(""))
