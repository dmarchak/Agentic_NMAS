"""SAVE, from the Devices page (C593; 7.4's board C, "one Save does both", approved
2026-10-04): for a selection, each device saves its running config to startup (its own
`write memory`), the startup is read back, and the running config is recorded as its golden,
one commit for the batch (`Source: save`). Its running configuration is not changed, so what
the tool records and what a reboot brings back are the same.

One operation built from the two that exist, never a third copy of either: the device-side save
and read-back are `onboard.persist_on_device` (with its record, `_record_native_persist`), the
device checks and their hash `persist_op.row_checks`, and the golden's read and record are the
capture's (`routes.golden._capture_entry`, `repo.save_golden`). Recording without saving is not
offered here: the record would say one thing and a reboot bring another (the device page's
Capture still records a hand change alone).

A device-changing operation like every other: a plan read from stored records only (the
inventory, the hourly startup check, reachability, the holds), confirmed by its hash as a
verified person; a job holding each device from its save until its record has landed (C2030);
the read-back as its verify;
nothing to roll back (a save copies running to startup as it is); the record is the commit, and
each device's persist row.
"""

import contextlib
import hashlib
import json
import logging
from modules import words as W
import threading

log = logging.getLogger(__name__)

#: The steps, in order, as the manual's How it works page names them.
STEPS = ("plan", "confirm", "hold", "save", "read_back", "read_running", "record", "release")
#: Devices worked at once, each on its own worker holding it: a session for the save and its
#: read-back, then the capture's read of the running config. 6, Show commands' cap (the
#: operator, 2026-10-09, C605; it was 8, half the capture's): not measured on the host, where a
#: timing of a Save every device would set it.
WORKERS = 6
#: What a plan says of each device, the page's groups in the order it leads with.
GROUPS = ("save", "not_answering", "held", "refused")
#: A device answering at the reachability read that came back from not answering within this
#: long before it (C1490: three devices failed Save in one of the lab's stalls and each saved
#: when retried alone): its save may fail, so it is saved after the rest.
RECENT_RETURN_S = 300
#: What a run says of each device; the first two are the good ones.
OUTCOMES = ("saved_recorded", "saved_unchanged", "not_persisted", "unread", "held", "refused",
            "not_answering")
GOOD = ("saved_recorded", "saved_unchanged")
#: The commit's `Source:`: a selection's, and the whole network's, which is Save All's (the
#: baseline decision wants a baseline for it, and Devices and History read it as Save All).
SOURCE = "save"
SOURCE_FLEET = "save_all"
#: Each device's row on the run's stepper (C605, board approved 2026-10-09), as
#: `device_actions.stepper` reads them, ``(key, words, waits, names)``, each name noted as its
#: step BEGINS: "save" by `_save_one`, "read_back" by `onboard.persist_on_device`, the rest
#: here. "commit_wait" is a device through its turn, never counted as running.
DEVICE_STEPS = (
    ("save", "Save to startup", "the device's own write memory", ("save",)),
    ("read_back", "Read back", "the startup config, and the running config's accounts",
     ("read_back",)),
    ("read_running", "Read running", "the running config, to record", ("read_running",)),
    ("commit_wait", "Waiting for the commit", "every other device's turn", ("commit_wait",)),
    ("recorded", "Recorded", "", ("recorded",)),
)
_STEP_NAMES = {n for s in DEVICE_STEPS for n in s[3]}

_LIVE: dict = {}
_LIVE_LOCK = threading.Lock()
#: Runs whose rows are kept, newest last: a run's rows are read until its result is drawn.
_LIVE_KEPT = 20


def _reachability(list_name: str) -> dict:
    """``{hostname: record}`` for *list_name* from the reachability reader's stored value (one
    read; its devices are keyed by address and name their list): each device's record as the
    reader keeps it (`answering`, `last_result`, `consecutive_misses`, `back_at`)."""
    from modules import reader_job

    got = reader_job.read_cached("reachability")
    good = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    return {d["hostname"]: d for d in (good.get("devices") or {}).values()
            if d.get("hostname") and d.get("list") == list_name}


def unsteady(record: dict, now: float) -> str:
    """Why a device answering at the reachability read may still fail its save (C1490), or
    "": it missed its last probe (answering, under its miss threshold), or it came back from
    not answering within `RECENT_RETURN_S` of *now*. Read from the reader's own record."""
    from modules.readers import reachability as RCH

    if not record or not record.get("answering"):
        return ""
    if record.get("last_result") == "missed":
        n, t = int(record.get("consecutive_misses") or 0), record.get("threshold")
        return (f"missed its last {'probe' if n <= 1 else f'{n} probes'} at the reachability "
                f"read{f' ({n} of the {t} misses that make it not reachable)' if t else ''}")
    back = RCH._epoch(record.get("back_at") or "") if record.get("back_at") else None
    if back and 0 <= now - back <= RECENT_RETURN_S:
        return (f"reachable again since {record['back_at']}, {int(now - back) // 60} min "
                "before this plan, after not answering")
    return ""


def _startup(list_name: str) -> dict:
    """``{hostname: state}`` from the hourly startup check's stored record (one read);
    ``{"_unreadable": why}`` when the record cannot be read, a different fact from none."""
    from modules.nsot import startup_check

    try:
        results = startup_check.read_results() or {}
    except (OSError, ValueError) as exc:
        return {"_unreadable": f"the startup check's record could not be read ({exc})"}
    return {d.get("device"): d.get("state", "unknown") for d in results.get("devices") or []
            if d.get("list") == list_name}


#: The scopes a Save may be asked for instead of a selection (C1232): ``{scope: words}``.
SCOPES = {"no_golden": "the devices with no committed saved config"}


def no_golden_scope(list_name: str) -> dict:
    """The no-golden scope (C1232; today's "Capture devices with no golden", Auto-Create
    before it): every device of *list_name*'s inventory with no COMMITTED golden, decided from
    git by the one enumerator (`repo.list_goldens`: HEAD's tree and the manifest, a fixed
    number of reads whatever the fleet's size), never from files on disk. ``{"chosen":
    [hosts], "left_out": [{"host", "why", "at"}], "looked_at": n}``, in the inventory's order;
    *at* is the golden's commit time as git gives it (ISO, the committer's offset).

    Not the same set as today's preview took in one case: a golden whose last commit carries
    no ``Source:`` trailer (committed by hand, not through the save path) counts here as a
    golden, where today's per-device read counted it as none. Kept so (C1284, decided
    2026-12-29, docs/STANDING_APPROVAL_LOG.md): a golden in git is the record whoever
    committed it, and capturing over a person's commit would replace it silently."""
    from modules.nsot.repo import list_goldens
    from modules.nsot.restore import _devices_of

    hosts = [d["hostname"] for d in _devices_of(list_name) if d.get("hostname")]
    committed = {g["hostname"]: g for g in list_goldens(list_name) if not g.get("legacy")}
    chosen, left_out = [], []
    for host in dict.fromkeys(hosts):
        g = committed.get(host)
        if g is None:
            chosen.append(host)
        else:
            left_out.append({"host": host, "why": "its saved config committed",
                             "at": g.get("saved_at") or ""})
    return {"chosen": chosen, "left_out": left_out, "looked_at": len(chosen) + len(left_out)}


def _not_in_manifest(list_name: str, repo_dir: str, host: str, row: dict,
                     devices: dict = None) -> str:
    """Why *host* (its inventory *row*) cannot be saved for want of a manifest entry, or
    ``""``: a device the manifest does not know cannot be recorded, and `save_golden` refuses
    the WHOLE batch for one. *devices* is the manifest's, read once by the plan (C1285)."""
    from modules.nsot import repo as R

    item = R.GoldenItem(host, "", row.get("ip", ""), netbox_id=row.get("_netbox_id"),
                        device_uid=row.get("device_uid", ""))
    if R.resolve_identity(repo_dir, item, devices):
        return ""
    return (f"{host} is not in {list_name}'s manifest, so its saved config has nothing to "
            "attach to: onboard or adopt it first. Nothing was sent to it")


def plan(list_name: str, hostnames: list) -> dict:
    """What Save would do for *hostnames*, from stored records only (no device is asked):
    ``{"devices": [{"host", "group", "why", "startup", "hash"}], "counts", "save", "hash",
    "fleet", "startup_unreadable"}``. A device not in the inventory, without a driver or a
    credential, held by another operation or not reachable at the last reachability read is
    left out, named with why; so is one the manifest does not know, which the run would leave
    out (C1285: the manifest read once, so the confirm's count is what is saved)."""
    from modules.nsot import device_ops, persist_op
    from modules.nsot import manifest as M
    from modules.nsot.restore import _devices_of
    from routes.golden import _repo_for

    inventory = [d for d in _devices_of(list_name) if d.get("hostname")]
    by_host = {d["hostname"]: d for d in inventory}
    repo_dir = _repo_for(list_name)
    known = M.load(repo_dir)["devices"]
    reach = _reachability(list_name)
    startup = _startup(list_name)
    import time
    now = time.time()
    out = []
    for host in dict.fromkeys(h for h in hostnames or [] if h):
        row = by_host.get(host)
        if row is None:
            out.append({"host": host, "group": "refused", "startup": "", "hash": "",
                        "why": f"{host} is not in {list_name}'s inventory"})
            continue
        refused, digest = persist_op.row_checks(list_name, host, row)
        entry = {"host": host, "startup": startup.get(host, "never"), "hash": digest}
        busy = device_ops.busy_text(list_name, host)
        if refused:
            entry.update(group="refused", why="; ".join(refused.values()))
        elif busy:
            entry.update(group="held", why=busy)
        elif host in reach and not reach[host].get("answering"):
            entry.update(group="not_answering",
                         why="not reachable at the last reachability read")
        elif unknown := _not_in_manifest(list_name, repo_dir, host, row, known):
            # Asked last, of a device that would be saved, as the run asks it (C1285).
            entry.update(group="refused", why=unknown)
        else:
            entry.update(group="save", why="", unsteady=unsteady(reach.get(host), now))
        out.append(entry)
    to_save = [d for d in out if d["group"] == "save"]
    counts = {g: sum(1 for d in out if d["group"] == g) for g in GROUPS}
    digest = hashlib.sha256(json.dumps(sorted((d["host"], d["hash"]) for d in to_save))
                            .encode()).hexdigest()[:16]
    return {"list": list_name, "devices": out, "counts": counts,
            "save": [d["host"] for d in to_save], "hash": digest,
            # C1490: saved after the rest, one at a time (`run`); the order sends nothing
            # different, so it is not in the hash.
            "last": [d["host"] for d in to_save if d.get("unsteady")],
            "startup_unreadable": startup.get("_unreadable", ""),
            # The whole managed fleet saved together may earn a baseline, as Save All did;
            # `save_golden` measures whether it does.
            "fleet": bool(to_save) and {d["host"] for d in to_save} == set(by_host)}


def live(job_id: str) -> dict:
    """``{host: {"state", "trail", "detail"}}`` of a running Save, in the order the devices
    joined it, for the card that redraws as each device steps. A device holding its hold is
    read from the hold itself (`device_ops.holder`), its trail live; the trail kept here is
    what it reached when it let go."""
    with _LIVE_LOCK:
        return {h: dict(v, trail=list(v.get("trail") or ()))
                for h, v in (_LIVE.get(job_id) or {}).items()}


def _mark(job_id: str, host: str, state: str, *, trail=None, step: str = "",
          detail: str = "") -> None:
    """*host*'s state in the run; *trail* replaces its kept trail, *step* appends one."""
    if not job_id:
        return
    import time

    with _LIVE_LOCK:
        if job_id not in _LIVE:
            _LIVE[job_id] = {}
            for old in list(_LIVE)[:-_LIVE_KEPT]:
                _LIVE.pop(old, None)
        row = _LIVE[job_id].setdefault(host, {"state": state, "trail": [], "detail": ""})
        row["state"] = state
        if trail is not None:
            row["trail"] = [list(t) for t in trail]
        if step:
            row["trail"].append([step, time.time()])
        if detail:
            row["detail"] = detail


def _trail_of(list_name: str, host: str) -> list:
    """The steps *host*'s hold has noted, Save's own names only (``[[name, at], ...]``)."""
    from modules.nsot import device_ops

    progress = (device_ops.holder(list_name, host) or {}).get("progress") or {}
    return [[n, a] for n, a in progress.get("trail") or [] if n in _STEP_NAMES]


def _save_one(row: dict, actor: str, list_name: str, persist=None, record=None) -> dict:
    """One held device's save and read-back: ``{"ok", "state", "detail"}``, recorded."""
    from modules.device import decrypt_field
    from modules.nsot import credential_rotation as cr
    from modules.nsot import device_ops, onboard

    device_ops.note("save")
    out = (persist or onboard.persist_on_device)(
        row.get("ip", ""), row.get("username", "admin"), decrypt_field(row.get("password", "")),
        cr.enable_secret(row), row.get("device_type", ""))
    (record or onboard._record_native_persist)(row["hostname"], out, actor, via="save",
                                               list_name=list_name)
    return out


def _outcome(host: str, outcome: str, detail: str = "") -> dict:
    return {"host": host, "outcome": outcome, "detail": detail}


def _golden_sha(repo_dir: str, host: str) -> str:
    """The commit that last changed *host*'s golden, or ``""`` when it has none."""
    from modules.nsot import repo as R

    rc, out, _ = R.git(repo_dir, "log", "-1", "--format=%H", "--",
                       f"golden/{R._safe_name(host)}.cfg")
    return out.strip() if rc == 0 else ""


def _not_moved(repo_dir: str, items: list, read: dict, outcomes: dict, job_id: str) -> list:
    """*items* whose golden is still the one each was read against (C2030). Each other is not
    recorded, its outcome naming both commits and the one that moved it. The caller holds the
    repository's lock, so nothing commits between this and the record."""
    from modules.nsot import repo as R

    kept = []
    for it in items:
        was, now = read[it.hostname][2], _golden_sha(repo_dir, it.hostname)
        if now == was:
            kept.append(it)
            continue
        _rc, subject, _ = R.git(repo_dir, "log", "-1", "--format=%s", now) if now else \
            (0, "", "")
        detail = (f"saved to startup; not recorded: its saved config moved after its running config "
                  f"was read (read against {was[:12] or 'no saved config'}, now {now[:12]}"
                  + (f", \"{subject.strip()[:120]}\"" if subject.strip() else "")
                  + "), so this older capture is not put over the newer record; press Save "
                  "again to record what it runs now")
        outcomes[it.hostname] = _outcome(it.hostname, "unread", detail)
        _mark(job_id, it.hostname, "unread", detail=detail)
    return kept



def run(list_name: str, hostnames: list, actor: str, confirmed_hash: str, *, job_id: str = "",
        persist=None, record=None, read_one=None, save_golden=None) -> dict:
    """Save the confirmed selection, as *actor*: the plan made again and refused if its hash
    moved; each device held by its own worker (at most `WORKERS` at once), saved, read back and,
    when the read-back matched, read for its running config; the ones read are recorded in one
    commit, each held until that commit has landed (C2030), the rest released at the end of
    their turn. Each device's
    outcome is one of `OUTCOMES`: a device whose read-back did not match is ``not_persisted``
    and is NOT recorded (the record would claim what a reboot would not bring back)."""
    from concurrent.futures import ThreadPoolExecutor

    from modules.nsot import device_ops
    from modules.nsot import manifest as M
    from modules.nsot import repo as R
    from modules.nsot.restore import _devices_of
    from routes.golden import _capture_entry, _repo_for

    p = plan(list_name, hostnames)
    if confirmed_hash != p["hash"]:
        return {"ok": False, "state": "refused", "plan": p, "outcomes": [], "commit": "",
                "save": {}, "words": "not run: the selection's plan changed; nothing was sent",
                "detail": (f"the selection's plan changed since you confirmed it "
                           f"({confirmed_hash} -> {p['hash']}): a device's address, driver, "
                           "account, hold or reachability moved. Nothing was sent; open Save "
                           "again.")}
    outcomes = {d["host"]: _outcome(d["host"], d["group"], d["why"])
                for d in p["devices"] if d["group"] != "save"}
    inventory = {d["hostname"]: d for d in _devices_of(list_name) if d.get("hostname")}
    # The plan left out a device the manifest does not know (C1285); asked again here, by the
    # same check, for one whose entry went between the plan and this run.
    repo_dir = _repo_for(list_name)
    known = M.load(repo_dir)["devices"]
    to_save = []
    for host in p["save"]:
        unknown = _not_in_manifest(list_name, repo_dir, host, inventory[host], known)
        if not unknown:
            to_save.append(host)
            _mark(job_id, host, "waiting")
        else:
            outcomes[host] = _outcome(host, "refused", unknown)
    # The job's thread, which each device read to record is handed to at the end of its turn,
    # and releases only after the batch's commit (C2030): its whole save, read and record held.
    owner, kept, kept_lock = threading.get_ident(), [], threading.Lock()

    def one(host):
        """One device on its own worker, which HOLDS it: a session write needs the device held
        by the thread that writes (`device_ops.may_write`), so the job thread cannot hold it
        for the worker. A device read to record is handed to the job's thread, still held
        (`device_ops.hand_over`); any other is released at the end of its turn.
        ``(host, outcome or None, (entry, text) or None)``."""
        d = inventory[host]
        try:
            device_ops.acquire(list_name, host, "save", actor,
                               detail="write memory, then the saved config", ip=d.get("ip", ""))
        except device_ops.DeviceBusy as exc:
            _mark(job_id, host, "held", detail=f"{exc}")
            return host, _outcome(host, "held", f"{exc}. Nothing was sent to it"), None
        handed = False
        try:
            # Running from here; its steps are read from the hold while it runs, and the
            # trail it reached is kept at the end of its turn (C605).
            _mark(job_id, host, "running")
            try:
                got = _save_one(d, actor, list_name, persist, record)
            except Exception as exc:              # noqa: BLE001 (that device's outcome)
                got = {"ok": False, "state": "unknown",
                       "detail": f"{type(exc).__name__}: {exc}"}
            if not got.get("ok"):
                detail = got.get("detail") or got.get("state", "")
                _mark(job_id, host, "not_persisted", trail=_trail_of(list_name, host),
                      detail=detail)
                return host, _outcome(host, "not_persisted", detail), None
            # The running config read while still held: what is recorded is what the
            # device ran when it saved.
            device_ops.note("read_running")
            try:
                entry, text = (read_one or _capture_entry)(list_name, repo_dir, d)
            except Exception as exc:              # noqa: BLE001 (that device's outcome)
                entry, text = {"device": host, "read": False,
                               "error": f"{type(exc).__name__}: {exc}"}, None
            entry.pop("read_phases", None)
            if not entry.get("read") or text is None:
                detail = ("saved to startup; its running config could not be read to record: "
                          + (entry.get("error") or "no reason was recorded"))
                _mark(job_id, host, "unread", trail=_trail_of(list_name, host), detail=detail)
                return host, _outcome(host, "unread", detail), None
            # The golden this capture was read against, while still held (C2030): the
            # batch records it only over that golden.
            against = _golden_sha(repo_dir, host)
            # Through its turn: still held, waiting for the batch's one commit.
            device_ops.note("commit_wait")
            trail = _trail_of(list_name, host)
            device_ops.hand_over(list_name, host, owner)
            handed = True
            with kept_lock:
                kept.append(host)
            _mark(job_id, host, "through", trail=trail)
            return host, None, (entry, text, against)
        finally:
            if not handed:
                device_ops.release(list_name, host)

    read = {}
    # C1490: a device that missed its last probe, or came back just before the plan, is saved
    # after the rest, one at a time, so a stall it is part of does not take the others' turns.
    last = [h for h in to_save if h in p["last"]]
    steady = [h for h in to_save if h not in last]
    try:
        if steady:
            with ThreadPoolExecutor(max_workers=min(WORKERS, len(steady)),
                                    thread_name_prefix="save") as pool:
                for host, outcome, got in pool.map(one, steady):
                    if outcome:
                        outcomes[host] = outcome
                    else:
                        read[host] = got
        if last:
            # One worker: each on a worker thread, as the rest, one after another.
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix="save-last") as pool:
                for host, outcome, got in pool.map(one, last):
                    if outcome:
                        outcomes[host] = outcome
                    else:
                        read[host] = got
        items = []
        for host in to_save:
            if host in read:
                entry, text, _against = read[host]
                d = inventory[host]
                items.append(R.GoldenItem(host, text, d.get("ip", ""),
                                          netbox_id=d.get("_netbox_id"),
                                          device_uid=d.get("device_uid", ""),
                                          platform=entry.get("platform", "")))
        # A capture commits only over the golden it was read against (C2030): under the
        # repository's lock, which every golden commit takes, a device whose golden moved since
        # its read (a commit by a writer that does not take the device's hold: every operation
        # that does is refused while this batch holds it) is not recorded, naming both
        # commits, so an older capture never lands over a newer record.
        lock = R.repo_lock(repo_dir) if items else contextlib.nullcontext()
        with lock:
            items = _not_moved(repo_dir, items, read, outcomes, job_id)
            commit, save = "", {}
            if items:
                # The whole network saved together is Save All, and `save_all` is the source
                # the baseline decision WANTS a baseline for (`repo._baseline_wanted`); `save`
                # would want one only when two goldens changed, so an in-sync network never got
                # its restore point (the operator, 2026-10-09: "v2 save all devices needs to add
                # a new baseline"). Earned or denied by measurement there: coverage of the
                # inventory and every device at intent. A save that takes in a change no rule
                # explains, made outside Mercury (C1819): how the device's own log says it
                # changed, kept in the commit (one Loki ask per such device).
                from modules.nsot import out_of_band
                departing = [inventory[it.hostname] for it in items
                             if read[it.hostname][0].get("changed")
                             and out_of_band.unexplained(read[it.hostname][0].get("intent"))]
                save = (save_golden or R.save_golden)(
                    list_name, items, source=SOURCE_FLEET if p["fleet"] else SOURCE,
                    actor=actor, extra_trailers=out_of_band.trailers(repo_dir, departing),
                    allow_new=False, inventory_size=len(inventory) if p["fleet"] else 0,
                    baseline=None if p["fleet"] else False)
                commit = (save.get("commit") or "")[:12]
                refused_save = {r["device"]: r for r in (save.get("refused") or [])}
                for it in items:
                    host = it.hostname
                    if host in refused_save:
                        outcomes[host] = _outcome(host, "unread",
                                                  "saved to startup; not recorded: "
                                                  + refused_save[host]["reason"])
                    elif not save.get("ok"):
                        outcomes[host] = _outcome(host, "unread",
                                                  "saved to startup; not recorded: "
                                                  + (save.get("error") or "the record failed"))
                    else:
                        outcomes[host] = _outcome(host, "saved_recorded"
                                                  if host in (save.get("changed") or [])
                                                  else "saved_unchanged")
                    _mark(job_id, host, outcomes[host]["outcome"],
                          step="recorded" if outcomes[host]["outcome"] in GOOD else "",
                          detail=outcomes[host]["detail"])
    finally:
        # After the record, never before (C2030): every device handed over is released here,
        # however the run ended.
        for host in kept:
            device_ops.release(list_name, host)
    rows = [outcomes[d["host"]] for d in p["devices"]]
    good = sum(1 for r in rows if r["outcome"] in GOOD)
    ok = bool(rows) and good == len(rows)
    # In progress's row in the card's terms (`in_flight.page_finished_row` reads ``words``).
    words = (f"{good} saved" if ok else f"{good} of {len(rows)} saved" if good else
             f"none of {len(rows)} saved")
    log.info("save: %s saved and recorded %d of %d in %s (commit %s)", actor, good, len(rows),
             list_name, commit or "none")
    if save.get("baseline"):
        _reread_baselines(list_name, save.get("baseline"))
    return {"ok": ok, "state": "done" if ok else ("partial" if good else "failed"),
            "words": words, "plan": p,
            "outcomes": rows, "commit": commit, "fleet": p["fleet"],
            # C1295: the result names the person who confirmed it.
            "actor": actor,
            "save": {k: save[k] for k in ("ok", "error", "baseline", "baseline_denied", "tags",
                                          "decision_only") if k in save}}


def _reread_baselines(list_name: str, tag) -> None:
    """A Save All that earned a baseline asks the baseline-usability reader to run now, through
    its own run path, so "No stored baseline can be re-applied" clears with the save (C3835: the
    announcement's wake did not run after a Save All at 05:22 UTC on 2026-11-16, and the row
    stood until the reader's next scheduled run, 5 minutes on). Never raises: the reader's own
    schedule still holds, and a refusal is logged with the reader's words."""
    from modules import reader_job

    try:
        reader = next((r for r in reader_job.readers() if r.name == "baseline-usability"), None)
        if reader is None or not reader_job.running(reader.name):
            log.warning("save: %s earned %s, and the baseline-usability reader does not run in "
                        "this process; its schedule reads it", list_name, tag)
            return
        got = reader_job.request_run(reader, "save", kind="after_operation",
                                     announce=reader_job.announce_via_page)
        log.info("save: %s earned %s; the baseline-usability reader %s", list_name, tag,
                 "runs now" if got.get("started") else "was already running")
    except Exception as exc:                          # noqa: BLE001 (its schedule holds)
        log.warning("save: %s earned %s, and the baseline-usability reader was not asked "
                    "(%s: %s); its schedule reads it", list_name, tag, type(exc).__name__, exc)


def start(list_name: str, hostnames: list, actor: str, confirmed_hash: str) -> dict:
    """Refuse now (a moved plan, nothing to save), or start Save as a job: ``{"refused"}`` or
    ``{"job"}``. A job because each device is an SSH session and a fleet is many."""
    from modules.nsot import capture_job

    p = plan(list_name, hostnames)
    if confirmed_hash != p["hash"]:
        return {"refused": (f"the selection's plan changed since you saw it ({confirmed_hash} "
                            f"-> {p['hash']}). Nothing was sent; open Save again.")}
    if not p["save"]:
        return {"refused": "nothing in the selection can be saved now; each device is named "
                           "with why. Nothing was sent."}

    from modules import invalidation

    def work(job_id):
        return run(list_name, hostnames, actor, confirmed_hash, job_id=job_id)

    # What it announces is declared once, as its announcer's keys (`invalidation.ANNOUNCERS`).
    # In progress lists it with Save opened on the job as its link (C3601), so a Save started
    # and left keeps its result reachable once its devices are released.
    from urllib.parse import quote

    return {"job": capture_job.start(list_name, f"save {W.counted(len(p['save']), 'device')}", actor, work,
                                     kind="save", announce_keys=invalidation.ANNOUNCERS["save"],
                                     announcer="save",
                                     page=f"/v2/devices/save?list={quote(list_name)}&job={{job}}")}
