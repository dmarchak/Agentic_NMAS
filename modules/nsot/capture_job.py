"""A capture preview as a background job (register C188, step 2).

The preview read every device and answered only when the last one had: 107 s
for nine devices on the host (2026-09-29), past Cloudflare's 100 s edge limit,
which ends a request with no response (a 524 the app never sees). Step 1 made
the reads concurrent (about the slowest device's time); this makes the
request not wait on a device at all. POST starts the job and answers at once;
the reads run here; the in-flight panel shows them (`op_progress`); when they
finish the job ANNOUNCES `capture_preview` (C58) and the page reads the
result by its id.

In memory, like `op_progress` and the one-shot tokens: a restart loses a job,
and its GET says so ("unknown"), never an empty preview. A finished job is
kept for `KEEP_S`, long enough for a person to read a preview and confirm it.
Keeping it longer buys nothing: the confirm is bound to each device's capture
hash, and the apply reads every device again, so an old preview is refused
device by device, never applied. A job that ended paused for a person's Continue is kept until
continued (`_paused`, C3528), its record on disk too (`PAUSED_DIR`), so a restart puts it back.
"""

import json
import logging
import os
import threading
import time
import uuid

log = logging.getLogger(__name__)

KEEP_S = 1800
_MAX = 16
ANNOUNCE_KEYS = ("capture_preview",)
ANNOUNCER = "capture-preview"

_jobs: dict = {}
_lock = threading.Lock()

#: A paused job's record kept on disk (C3528), one file a job in the data folder's
#: `paused_runs/`, so a restart (every deploy is one) does not lose a rollout's place.
PAUSED_DIR = "paused_runs"
#: What a paused job's record keeps: the job as `get` draws it, never its thread.
_KEPT = ("job", "list", "state", "kind", "announcer", "started_at", "finished_at", "payload",
         "error", "device", "card", "actor", "actor_kind", "page")
#: The data folder whose paused records are in the registry (read once a folder).
_restored_from = None


def _paused_path(job: str) -> str:
    from modules import config
    return os.path.join(config.DATA_DIR, PAUSED_DIR, f"{job}.json")


def _keep(job: dict) -> None:
    """Under `_lock`: *job*'s record written while it is paused, removed once it is not, owner
    only and replaced whole (`filestore.write_atomic`). Never raised: a record that cannot be
    kept leaves the pause in this process's memory alone, as before, and says so."""
    from modules.filestore import write_atomic

    path = _paused_path(job["job"])
    try:
        if _paused(job):
            write_atomic(path, json.dumps(dict({k: job.get(k) for k in _KEPT},
                                               keys=list(job.get("keys") or ()))))
        elif os.path.exists(path):
            os.remove(path)
    except (OSError, TypeError, ValueError) as exc:
        log.error("%s %s: its paused place is not kept across a restart: %s: %s",
                  job.get("kind"), job.get("job"), type(exc).__name__, exc)


def _restore() -> None:
    """Under `_lock`: the paused records of this data folder put back in the registry, once a
    folder (a restart's first read). A record that cannot be read is said and passed by."""
    global _restored_from
    from modules import config

    folder = os.path.join(config.DATA_DIR, PAUSED_DIR)
    if _restored_from == folder:
        return
    _restored_from = folder
    try:
        names = sorted(os.listdir(folder))
    except FileNotFoundError:
        return
    except OSError as exc:
        log.error("the paused runs in %s cannot be listed: %s", folder, exc)
        return
    for name in names:
        jid = job_id(name[:-5]) if name.endswith(".json") else ""
        if not jid or jid in _jobs:
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                kept = json.load(fh)
        except (OSError, ValueError) as exc:
            log.error("the paused run %s cannot be read: %s", jid, exc)
            continue
        if not isinstance(kept, dict) or kept.get("job") != jid or not _paused(kept):
            log.error("the paused run %s is not a paused job's record; passed by", jid)
            continue
        _jobs[jid] = dict({k: kept.get(k) for k in _KEPT}, keys=tuple(kept.get("keys") or ()),
                          announced=None, thread=None, opened=set())


def _paused(job: dict) -> bool:
    """*job* ended paused for a person's Continue (a fleet change's or the read-only account's
    rollout after its canary, C3528): its place is its record, so it is kept until continued,
    however long the pause, and never dropped for room. Keeping it is safe: the Continue checks
    each device's program against the confirmed one again before it is sent."""
    payload = job.get("payload")
    return isinstance(payload, dict) and payload.get("state") == "paused"


def _purge(now: float) -> None:
    _restore()
    for k in [k for k, v in _jobs.items()
              if v.get("finished_at") and now - v["finished_at"] > KEEP_S and not _paused(v)]:
        del _jobs[k]
    while len(_jobs) > _MAX:
        oldest = next((k for k, v in _jobs.items()
                       if v.get("finished_at") and not _paused(v)), None)
        if oldest is None:
            break                      # never drop a job still running, or one paused
        del _jobs[oldest]


def start(list_name: str, label: str, actor: str, work, *, kind: str = "capture preview",
          announce_keys: tuple = ANNOUNCE_KEYS, announcer: str = ANNOUNCER,
          device: str = "", card: str = "", actor_kind: str = "", page: str = "") -> str:
    """Run ``work(job_id) -> payload`` on its own thread and return the id at
    once. *payload* is the response as the page reads it (masked by the
    caller). A raising *work* is the job's `failed` state with its reason.

    *kind*, *announce_keys* and *announcer* let another operation run as a job
    (the rotate screen's apply, 7.3): one registry, each job announcing its
    own keys, each announcer declared in `invalidation.ANNOUNCERS`.

    *device* and *card* (C537): a job one device's page started, and the card that draws it
    there (`rotate`, `deploy`, `restore`, `reload`), so the device's page reopens that card
    while it runs and its result until each person has opened it (`for_device`), and the top
    bar's In progress chip lists it (`card_jobs`).

    *actor_kind*: what *actor* is to a job no person started (C3161): ``policy``, a
    self-heal run under the policy *actor* confirmed; ``approval``, one a person approved.
    Such a job is drawn as Mercury's own, never "by <person>" (`heal.run_card.job_by`).

    *page* (board R's 0(a); the operator, 2026-11-14: "a background operation like every other:
    shown under In progress, surviving navigation, its result reopenable (Finished, not opened
    yet), and never lost"): a job a page that is no device's started (a rollout's preview or
    run, a probe), the address that reopens it, ``{job}`` standing for its id. Such a job is
    listed by In progress as `card_jobs` lists a device's, with that page as its link."""
    from modules import identity, op_progress

    # The identity THIS request's gate verified, carried into the job's thread, so a commit
    # the work makes as that person reads `Actor-Verified: access` as it would inside the
    # request (C686: Save All's commits read "none" because only some jobs carried it). Every
    # job, never each caller: None outside a gated request, which carries nothing.
    ident = identity.verified_identity()
    job_id = uuid.uuid4().hex
    now = time.time()
    with _lock:
        _purge(now)
        _jobs[job_id] = {"job": job_id, "list": list_name, "state": "running",
                         "kind": kind, "keys": tuple(announce_keys), "announcer": announcer,
                         "started_at": now, "finished_at": None, "payload": None,
                         "error": "", "announced": None, "thread": None,
                         "device": device, "card": card, "actor": actor,
                         "actor_kind": actor_kind, "opened": set(),
                         "page": page.replace("{job}", job_id) if page else ""}
    op_progress.start(job_id, kind, label, actor=actor, counts="")
    _announce_moved()

    def run():
        state, payload, error = "done", None, ""
        try:
            # The work runs AS this job (`op_progress.running_as`), so an operation that
            # records its own steps attaches them without being handed its job's id.
            with identity.carried(ident), op_progress.running_as(job_id):
                payload = work(job_id)
        except Exception as exc:                  # noqa: BLE001
            log.exception("%s %s failed", kind, job_id)
            state, error = "failed", f"{type(exc).__name__}: {exc}"
        with _lock:
            job = _jobs.get(job_id)
            if job is not None and job.get("stopped"):
                # Ended by its watchdog past its bound (`stop`): its late end changes nothing.
                log.warning("%s %s returned after it was stopped; its end is not kept", kind,
                            job_id)
                return
            if job is not None:
                job.update(state=state, payload=payload, error=error,
                           finished_at=time.time())
                if _paused(job):
                    _keep(job)
        op_progress.finish(job_id, state)
        _announce(job_id, state == "done")
        _announce_moved()

    # Started inside an AI entry point, the job acts as the AI too (`identity.ai_carried`).
    t = threading.Thread(target=identity.ai_carried(run), name=f"{announcer}-{job_id[:8]}",
                         daemon=True)
    with _lock:
        _jobs[job_id]["thread"] = t
    t.start()
    return job_id


def landed(job_id: str, so_far) -> None:
    """A running job's work has part of its answer (one switch of several configured):
    *so_far*, kept as the job's ``so_far`` beside the payload it will end with, and its keys
    announced, so its card draws each part as it lands (C2908). Masked by the caller, as the
    payload is. Nothing once the job ended or was stopped."""
    with _lock:
        job = _jobs.get(job_id)
        if job is None or job.get("state") != "running":
            return
        job["so_far"] = so_far
    _announce(job_id, True)


def stop(job_id: str, why: str) -> bool:
    """End a running job from outside its thread (its watchdog, past its bound,
    `troubleshoot_job._watch`): its record failed with *why*, finished now, its end announced
    as a failure. Its thread, if it ever returns, changes nothing more (`run` keeps a stopped
    job's state). Whether it was running."""
    from modules import op_progress

    with _lock:
        job = _jobs.get(job_id)
        if job is None or job.get("state") != "running":
            return False
        job.update(state="failed", error=str(why), finished_at=time.time(), stopped=True)
    op_progress.finish(job_id, "failed")
    _announce(job_id, False)
    _announce_moved()
    return True


def _announce(job_id: str, ok: bool) -> None:
    """Tell open pages the job finished. A failed announcement is recorded on
    the job and logged, never raised: the reads happened, and the page can
    still ask by id (it offers "Check now" while it waits)."""
    from modules import invalidation

    with _lock:
        job = _jobs.get(job_id) or {}
        keys, by = job.get("keys", ANNOUNCE_KEYS), job.get("announcer", ANNOUNCER)
    try:
        invalidation.announce(keys, by=by, ok=ok)
        heard = True
    except Exception as exc:                      # noqa: BLE001
        log.warning("job %s (%s) finished and was not announced: %s; an open page "
                    "shows it when asked (Check now)", job_id, by, exc)
        heard = False
    with _lock:
        job = _jobs.get(job_id)
        if job is not None:
            job["announced"] = heard


#: Announced when a job starts or finishes (C537): the top bar's In progress chip reads again.
MOVED_KEYS = ("in_progress",)
MOVED_ANNOUNCER = "in-progress"


def _announce_moved() -> None:
    """Tell open pages a job started or finished (`in_progress`), so the In progress chip
    reads again. Never raised: with no emitter (a script, a test) there is nobody to tell."""
    try:
        from modules import invalidation
        invalidation.announce(MOVED_KEYS, by=MOVED_ANNOUNCER, ok=True)
    except RuntimeError:
        pass
    except Exception as exc:                      # noqa: BLE001
        log.warning("a job's start or end was not announced to the In progress chip: %s", exc)


def card_jobs(now: float = None) -> list:
    """Every job a device's page started, or a page that is no device's (its ``page``), that
    is still kept (running, or finished inside `KEEP_S`), newest first: ``{"job", "list",
    "device", "card", "kind", "state", "actor", "actor_kind", "started_at", "finished_at",
    "opened", "page"}``. A READ of this process's registry."""
    now = time.time() if now is None else now
    with _lock:
        _purge(now)
        rows = [{"job": k, "list": v["list"], "device": v.get("device", ""),
                 "card": v.get("card", ""), "kind": v["kind"], "state": v["state"],
                 "actor": v.get("actor", ""), "actor_kind": v.get("actor_kind", ""),
                 "started_at": v["started_at"],
                 "finished_at": v["finished_at"], "opened": set(v.get("opened") or ()),
                 "page": v.get("page", "")}
                for k, v in _jobs.items()
                if (v.get("card") and v.get("device")) or v.get("page")]
    return sorted(rows, key=lambda r: r["started_at"], reverse=True)


def for_device(list_name: str, device: str, card: str = "", now: float = None):
    """The newest kept job *device*'s page started in *list_name* (of *card* when named), or
    None. A job started at or before the name's cut (`retire.of_an_earlier_device`: the
    name's retirement, an abandoned onboarding, the current device's Create) was an earlier
    device's, and so is every older one: None, so a new device of the name reopens no card
    of the retired one's (C1476's member 11). The cut is read only when a job is kept."""
    got = next((r for r in card_jobs(now) if r["list"] == list_name and r["device"] == device
                and (not card or r["card"] == card)), None)
    if got is not None:
        from modules.nsot import retire
        if retire.of_an_earlier_device(device, got["started_at"], list_name):
            return None
    return got


def mark_opened(job_id: str, viewer: str) -> bool:
    """*viewer* has seen *job_id*'s result, so the chip stops listing it for them. Kept in
    memory beside the job it marks, so it lasts exactly as long as the result it is about.
    When it is news, every open page's chip reads again (`in_progress`): this person's other
    tabs drop the row too. True when it was news."""
    with _lock:
        job = _jobs.get(job_id)
        if job is None or job.get("finished_at") is None or viewer in job["opened"]:
            return False
        job["opened"].add(viewer)
    _announce_moved()
    return True


def take_over(job_id: str, state: str, payload: dict) -> bool:
    """Compare and set (C4235): *job_id*'s finished payload replaced by *payload* only while it
    still says *state*, under the jobs' one lock, so two presses that continue one job (a paused
    fleet change's Go on, from two people, tabs or In progress's link) act once. The job lives in
    this process's memory, as every press that can name it does, a paused one's record kept on
    disk too (`_keep`: written while it is paused again, removed once it is not). False when it
    does not say *state* (or this server has no record of it)."""
    with _lock:
        _restore()
        job = _jobs.get(job_id)
        if job is None or job.get("finished_at") is None \
                or (job.get("payload") or {}).get("state") != state:
            return False
        job["payload"] = payload
        _keep(job)
    _announce_moved()
    return True


def job_id(value) -> str:
    """*value* when it has a job id's shape (`start`'s ``uuid4().hex``), else "": the one check
    for a job id a page takes from its query (In progress's links, C3601) before it reaches a
    card's URL, where a path such as ``../../devices/x`` would load another page's HTML."""
    text = str(value or "").strip()
    return text if len(text) == 32 and all(c in "0123456789abcdef" for c in text) else ""


def get(job_id: str):
    """The job as the page reads it, or None when this server has no record
    of it (never started here, expired, or the server restarted)."""
    now = time.time()
    with _lock:
        _purge(now)
        job = _jobs.get(job_id)
        job = ({k: v for k, v in job.items()
                if k not in ("thread", "keys", "announcer", "opened")}
               if job else None)
    if job is None:
        return None
    job["elapsed_s"] = round((job["finished_at"] or now) - job["started_at"], 1)
    return job


def wait(job_id: str, timeout: float) -> bool:
    """Block until the job finishes; True when it has. For a caller with
    nothing else to do (the tests, a script); the page never waits."""
    with _lock:
        job = _jobs.get(job_id)
        t = job.get("thread") if job else None
    if t is None:
        return False
    t.join(timeout)
    return not t.is_alive()
