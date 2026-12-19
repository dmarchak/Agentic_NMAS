"""Return to the release that ran before this one, from the Update page (C2523; the operator,
2026-11-05: "Needs attention ... offers rollback", one click, never automatic).

The app's half of it: which release that is, the preview and its gates, and the request. The
root-owned updater does the rest with an update's own steps and checks (`deploy/update/
nmas-update`): CI's verdict asked again for the release returned to, the venv it runs in, no SDN
loop running, the restart confirmed by identity, the page smoke, and the release left put back
when the other does not come up. The two directions share the gates about this host
(`update_op._host_gates`) and the request's writer (`update_op._write_request`).

**Only the release before, never an older one.** Stored data changes expand first and contract
a release later (CLAUDE.md), which is what keeps a return safe, and it holds for exactly one
release back. After a return there is nothing further back to offer: the release left is
origin/main's, so Update offers it, or the one that fixes it.

`scripts/nmas-rollback` stays the developer's: it makes the return the tip of origin/main, so the
next deploy does not bring the release left back.
"""

import hashlib
import json
import logging
import re

from modules import update_op

log = logging.getLogger(__name__)

_SHA = re.compile(r"^[0-9a-f]{40}$")
#: The most commits the preview lists; more are counted, and the list says it is cut.
COMMITS_SHOWN = 50
#: Whose file says how the stored settings are shaped, and how it says it.
SETTINGS_SHAPE = ("modules/settings_schema.py", re.compile(r"^SCHEMA_VERSION = (\d+)", re.M))

RETURN_GATE = "the installed updater can return to a release"
KNOWN_GATE = "the release that ran before this one is recorded, and is behind it"
SHAPE_GATE = "the stored settings keep their shape between the two"


def previous(running: str, updater_rows: list = None, audit_rows: list = None) -> dict:
    """The release that ran before *running*, from the newest record of *running* being put in
    place by either route (the updater's history, `nmas-deploy`'s audit):
    ``{"sha", "running", "at"}``, *at* when it stopped running. ``{}`` when no record names
    one, and when *running* was itself returned to: what it replaced is origin/main's, which
    Update offers."""
    if not running:
        return {}
    if updater_rows is None:
        updater_rows = update_op.history(limit=50).get("rows") or []
    if audit_rows is None:
        audit_rows = update_op._audit_tail(update_op.DEPLOY_AUDIT)            # noqa: SLF001
    moved = [(update_op.epoch_of(r.get("ended_at")), r, bool(r.get("return")))
             for r in updater_rows if isinstance(r, dict)
             and r.get("outcome") in ("updated", "updated_partly", "not_ready")]
    moved += [(update_op.epoch_of(shape.get("ended_at")), shape, r.get("gate") == "revert")
              for r in audit_rows if r.get("to") and r.get("restart_issued_at")
              for shape in (update_op._terminal_shape(r),)                    # noqa: SLF001
              if shape["outcome"] in ("updated", "not_ready")]
    here = [m for m in moved if m[1].get("to") == running and m[1].get("from") != running]
    if not here:
        return {}
    at, rec, returned = max(here, key=lambda m: m[0])
    sha = str(rec.get("from") or "")
    if returned or not _SHA.fullmatch(sha):
        return {}
    return {"sha": sha, "running": running, "at": rec.get("ended_at") or ""}


def _shape(git, root: str, sha: str) -> str:
    path, says = SETTINGS_SHAPE
    rc, text, _err = git(root, "show", f"{sha}:{path}")
    m = says.search(text) if rc == 0 else None
    return m.group(1) if m else ""


def plan(running=None, back=None, git=None, root=update_op.ROOT, install=None, pending_now=None,
         now_outcome=None, holder=None, waiting=None, operations=None, loops=None,
         gates_run=None, kit=None) -> dict:
    """What the return's preview draws, with its gates and its hash, each read now: a person
    asked for it. The arguments stand in for what it reads, as `update_op.plan`'s do."""
    from modules import host_steps as HS
    from modules.readers import app_pushed
    from routes import health

    git = app_pushed._git if git is None else git                            # noqa: SLF001
    running = (health._COMMIT or "") if running is None else running
    back = previous(running) if back is None else back
    target = back.get("sha") or ""
    install = update_op.install_state() if install is None else install
    gates = []

    def gate(name, ok, detail):
        gates.append({"name": name, "state": "pass" if ok else "fail", "detail": detail})

    kit_now = update_op.kit_refusal() if kit is None else kit
    gate(update_op.KIT_GATE, not kit_now, kit_now or "yes (installation_kind host)")
    behind = bool(target) and git(root, "merge-base", "--is-ancestor", target, running)[0] == 0
    gate(KNOWN_GATE, behind,
         f"{target[:10]}, until {back.get('at') or 'an unrecorded time'}" if behind else
         f"{target[:10]} is not behind {running[:10]}" if target else
         f"no deploy record names the release {running[:10] or 'this one'} replaced")
    between, steps, changed = [], [], []
    if behind:
        span = f"{target}..{running}"
        rc, text, _e = git(root, "log", "--format=%H%x1f%s%x1f%an%x1f%cI", span)
        between = [dict(zip(("sha", "subject", "author", "at"), line.split("\x1f")))
                   for line in text.splitlines() if line] if rc == 0 else []
        rc, text, _e = git(root, "log", "--format=%H%x1f%B%x1e", span)
        steps = [{"sha": s["sha"], "step": s["step"]}
                 for s in (HS.steps_in(text) if rc == 0 else [])]
        rc, text, _e = git(root, "diff", "--name-only", target, running, "--",
                           *app_pushed.UPDATER_SOURCES)
        changed = [p for p in text.splitlines() if p] if rc == 0 else []
        was, now = _shape(git, root, target), _shape(git, root, running)
        gate(SHAPE_GATE, bool(was) and was == now,
             f"version {now}" if was and was == now else
             f"version {was or 'unread'} then and {now or 'unread'} now: the settings were "
             "moved to a shape the earlier release does not read")
    rc, text, err = git(root, "status", "--porcelain", "--untracked-files=no")
    dirty = [p for p in text.splitlines() if p][:10]
    gate("the checkout has no local changes", rc == 0 and not dirty,
         "; ".join(dirty) if dirty else "clean" if rc == 0 else
         f"could not be read: {err[:200]}")
    last = update_op.outcome() if now_outcome is None else now_outcome
    wait = update_op.deferred() if waiting is None else waiting
    runs = update_op.updater_gates(install) if gates_run is None else set(gates_run)
    update_op._host_gates(                                                   # noqa: SLF001
        gate, install=install, pend=update_op.pending() if pending_now is None else pending_now,
        last=last, holder=holder, wait=wait, operations=operations, loops=loops,
        gates_run=runs)
    gate(RETURN_GATE, "return" in runs,
         "yes" if "return" in runs else
         "install this release's updater, which can (a host step, docs/UPDATE.md, "
         "\"Re-install\")")
    facts = {"running": running, "target": target, "until": back.get("at") or "",
             "behind": len(between), "commits": between[:COMMITS_SHOWN],
             "commits_cut": len(between) > COMMITS_SHOWN, "host_steps": steps,
             "updater_changes": changed}
    digest = hashlib.sha256(json.dumps(
        {"return": True, "running": running, "target": target,
         "steps": [s["sha"] + s["step"] for s in steps]}, sort_keys=True).encode()
    ).hexdigest()[:16]
    failing = [g for g in gates if g["state"] != "pass"]
    return {"facts": facts, "gates": gates, "selectable": not failing, "hash": digest,
            "why_not": "; ".join(f"{g['name']}: {g['detail']}" for g in failing)}


def request(confirmed_hash: str, acknowledged: list, actor: str, **plan_kw) -> dict:
    """Write the request that returns the app, after recomputing the preview, or
    ``{"ok": False, "reason"}`` with nothing written."""
    p = plan(**plan_kw)
    if not actor:
        return {"ok": False, "reason": "no verified person: a return is a person's step"}
    if not p["selectable"]:
        return {"ok": False, "reason": "Not now: " + p["why_not"], "plan": p}
    if p["hash"] != confirmed_hash:
        return {"ok": False, "plan": p, "reason": (
            f"what the preview showed has changed ({confirmed_hash} -> {p['hash']}): the "
            "release running or the one before it moved. The card shows the new preview")}
    said = set(acknowledged or [])
    owed = [s for s in p["facts"]["host_steps"] if s["sha"] not in said]
    if owed:
        return {"ok": False, "plan": p, "reason": (
            "a host step of the releases being left has not been ticked as fitting "
            f"{p['facts']['target'][:10]}: "
            + "; ".join(f"{s['sha'][:10]}: {s['step']}" for s in owed))}
    ack = sorted({s["sha"] for s in p["facts"]["host_steps"]})
    return update_op._write_request(p, ack, actor, back=True)                # noqa: SLF001
