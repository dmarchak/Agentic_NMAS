"""One operation per device at a time (register C98).

**The confirm-by-hash guarantee assumed ONE mover.** The hash protects
against a device's state moving between preview and apply, and the design
never considered a second operation moving it. On 2026-09-27 a restore of r2
and a deploy of r2's intent ran at the same time, both confirmed by the same
person, and the deploy's check passed against a stored config the restore was
mid-way through rewriting. Harmless only because both pushed the same line.
The tool offered both screens without a word; the operator did it by
accident, while running a procedure and paying attention, because the first
operation showed nothing while it ran (C99).

So anything that changes a device, or the record of one, holds that device
from its apply to its commit: deploy, restore, capture, credential rotation,
onboarding's second phase, persisting a device's startup config, and
retirement. A second operation is REFUSED, never queued, and the refusal
names the holder: *"r2 is being restored by operator@example.com, started
18:52:49 UTC"* is a refusal a person can act on. A queue would do the second
change later against a state its confirm never saw.

**Across processes.** The CLIs (`nmas-rotate-credential`, `nmas-retire`,
`nmas-persist-native`) change devices from a separate process on the host,
so the lock is an exclusive `flock` on one file per device, holding the
holder's description as JSON. The kernel releases a `flock` when its process
dies, so a crash cannot leave a device locked for ever. Within one process
the lock is re-entrant for the thread that holds it (onboarding's phase two
rotates inside its own hold) and refuses any other thread. `fcntl` does not
exist on Windows; there the lock is in-process only, and says so.

**What is held is read from what is MARKED, never from every lock file (C987).** A lock
file outlives its hold: `release()` empties it and keeps it, so a crash's non-empty
leftover can be told apart (CONCURRENCY_AUDIT R5), and a network's folder holds one file
for every device ever held. Listing them all, and probing each, made every page's In
progress chip cost what was EVER held (about 40 ms at 900 files). So beside the lock files
each network's folder keeps `holds/`, one empty marker per device whose lock file may carry
a record: the holder creates it after taking the `flock` and BEFORE writing its record, and
removes it after emptying the record and BEFORE giving the `flock` up. Its one writer at a
time is the device's own `flock` holder, so the marker needs no lock of its own and has no
content to corrupt. A reader lists `holds/` and probes only those devices: held (the
`flock` is taken), a leftover (free, its record still there: the process ended), or a
marker a crash left inside a window of microseconds (free and empty: nothing). A folder
written before markers existed is read in full until it is indexed (`indexed()`): once at
the app's start (`index_all()`), or by the first acquire in it.
"""

import contextlib
import json
import logging
import os
import re
import threading
import time

log = logging.getLogger(__name__)

#: What a holder is doing, in the words of the refusal.
OPERATION_WORDS = {
    "deploy": "deployed to", "restore": "restored", "capture": "captured",
    # A scoped batch's operation is its scope's noun (`receipts.SCOPES`, C364).
    "monitoring profile apply": "given its monitoring profile",
    "IP SLA send": "sent its IP SLA probes",
    "monitoring templates deploy": "sent the missing monitoring templates",
    "rotate": "rotated", "onboard": "onboarded", "persist": "persisted",
    "retire": "retired",
    "save": "saved (write memory)",
    "command": "sent a command that is not a read",
    "bulk": "changed by a bulk operation",
    "reload": "reloaded",
    "file": "changed by a file action",
    "probe": "probed for removal shapes (scratch config added and removed, never saved)",
    # Self-healing's port bounce (board H, H20: modules/heal/bounce.py).
    "port bounce": "having a port bounced by self-healing (shut and no shut inside its revert "
                   "timer, never saved)",
    # Self-healing's BGP session clear (board H, H21: modules/heal/session_clear.py).
    "session clear": "having one BGP neighbour cleared by self-healing (no configuration "
                     "changed)",
    "read": "read (show commands)",
    # Out-of-band ZTP (modules/nsot/console_ztp.py): over its console, not its address.
    "console survey": "surveyed over its console (read-only)",
    "console kick-start": "kick-started over its console",
    # The one-decision out-of-band onboarding (modules/nsot/oob_onboard.py: `OP`).
    "console onboard": "onboarded over its console",
    # An SDN switch's flows changed through its controller (modules/sdn/flow_ops.py).
    "sdn flows": "having its flows changed through its controller",
    # A controller host's apps staged and applied (modules/apps/channel.held_write, P6).
    "controller app deploy": "given its controller apps (staged, then the controller "
                             "restarted)",
    # The telemetry operations' holds (modules/heal/resubscribe.py: `OPERATION`,
    # `READD_OPERATION`, `COLLECTOR_OPERATION`), which the planned state draws since a61bb071:
    # named in words in a refusal too, never by the hold's key.
    "telemetry re-subscribe": "re-subscribed for its telemetry",
    "telemetry receiver re-add": "given its telemetry receiver back",
    "telemetry collector close and re-subscribe": "re-subscribed for its telemetry (the "
                                                  "collector's stale session closed first)",
}

#: An operation whose RESULT differs from its kind's usual one, in words
#: (the operator, 2026-09-28): a Save All that will record only a denial
#: holds each device as a capture, and "is being captured" contradicted the
#: button that started it. Keyed on (operation, the hold's detail); a detail
#: not listed here is drawn as it always was.
MODE_WORDS = {
    ("capture", "denial_only"): "read for the denial record (nothing will be recorded as "
                                "its saved config)",
    ("capture", "baseline_only"): "read for the fleet snapshot (nothing will be recorded as its "
                                  "golden)",
}

#: The capture modes the apply accepts from the confirm; anything else is
#: the ordinary capture, never drawn raw.
CAPTURE_MODES = ("record", "denial_only", "baseline_only")


def _words(holder: dict) -> tuple:
    """(what it is doing, the detail still worth drawing)."""
    op, detail = holder.get("operation", ""), holder.get("detail") or ""
    if (op, detail) in MODE_WORDS:
        return MODE_WORDS[(op, detail)], ""
    if op == "capture" and detail == "record":
        return OPERATION_WORDS["capture"], ""
    return OPERATION_WORDS.get(op, op or "?"), detail


#: No progress for this long and the refusal says the holder may be stuck.
#: A pipeline's longest wait is a settle window (90 s) plus a read (120 s),
#: so ten minutes without a step is past anything a working operation does.
STALL_AFTER_SECONDS = 600

#: An acquire meeting an EMPTY holder record retries this often, this far apart (R26): a
#: probe's shared lock lasts microseconds, so ~100 ms is far past it, and short enough that a
#: real refusal still answers at once.
PROBE_RETRIES = 5
PROBE_WAIT_S = 0.02


def _for(seconds: float) -> str:
    seconds = max(0, int(seconds))
    if seconds < 90:
        return f"{seconds} s"
    if seconds < 5400:
        return f"{seconds // 60} min"
    return f"{seconds // 3600} h {seconds % 3600 // 60} min"


class DeviceBusy(RuntimeError):
    """Another operation holds this device."""

    def __init__(self, holder: dict):
        self.holder = holder
        super().__init__(describe(holder))


class NotManaged(DeviceBusy):
    """The device is observe-only, or a host (C2606, C2608: `inventory.management`): the
    operation that asked to hold it would change it, and nothing does. A DeviceBusy, so every
    caller that refuses a held device by name refuses this one too, with these words; its
    holder names NetBox as what holds it, never a person."""

    def __init__(self, hostname: str, words: str):
        self.holder = {"device": hostname, "operation": "observe-only (NetBox)",
                       "actor": "NetBox", "started": 0}
        RuntimeError.__init__(self, words)


class LockUnopenable(DeviceBusy):
    """The device's lock file could not be opened or created (a permission, a lost mount):
    nothing can hold the device, so nothing is sent to it (C992: a raw ``PermissionError``
    reached the cards, which catch only DeviceBusy). A DeviceBusy, so every caller refuses it
    by these words, naming the path and the error; its holder names the lock file."""

    def __init__(self, hostname: str, path: str, exc: OSError):
        self.holder = {"device": hostname, "operation": "unreadable lock file",
                       "actor": path, "started": 0}
        RuntimeError.__init__(self, f"{hostname} cannot be held: its lock file {path} could "
                                    f"not be opened ({exc}), so nothing is sent to it")


class HoldsUnreadable(OSError):
    """A folder or lock file that says what is held could not be read (C988).

    Only an ABSENT one means nothing is held: no device was ever held there. Any other error
    (a permission, a lost mount, an I/O error) is raised as this, naming the path, and its
    caller says it: the update refused, the delete refused, the chip red naming the network,
    the device's operation refused. Read as "nothing held", a folder the app cannot list let
    an update restart the app under a device another process held. An OSError, so a caller
    that already catches one catches this; its words are ``<path>: <error>``."""

    def __init__(self, path: str, exc: OSError):
        super().__init__(exc.errno, exc.strerror or str(exc), path)

    def __str__(self) -> str:
        return f"{self.filename}: {self.strerror}"


def describe(holder: dict, now: float = None) -> str:
    """The refusal, in the words a person acts on: who, what, since when, how
    long, and whether it is still MOVING. A lock with no age is a lock people
    force (the operator), so the refusal separates "wait" from "something is
    stuck". There is no force: a hold ends when its operation finishes or its
    process stops, and then the kernel releases it."""
    now = time.time() if now is None else now
    word, detail = _words(holder)
    started_at = holder.get("started", 0) or 0
    progress = holder.get("progress") or {}
    moved = progress.get("at", started_at) or started_at
    # C3290: how long, never a clock time: these words reach some 35 operations' refusals,
    # their records and the scripts that draw them as text, and an age needs no zone. It said
    # "started 14:02:07 UTC (…), held for 3 min", the same moment twice.
    text = (f"{holder.get('device', '?')} is being {word} by {holder.get('actor') or 'unknown'}"
            + (f" ({detail})" if detail else "") + f", held for {_for(now - started_at)}")
    if progress.get("step"):
        text += f"; last progress: {progress['step']}, {_for(now - moved)} ago"
    if holder.get("pid"):
        text += f" (process {holder['pid']})"
    text += "."
    if now - moved > STALL_AFTER_SECONDS:
        text += (f" No progress for {_for(now - moved)}: it may be stuck. There is no "
                 "force: the hold ends when that operation finishes or its process stops, "
                 "and the kernel then releases it.")
    return text + (" One operation per device at a time: this one was refused, not "
                   "queued, and nothing was sent to it.")


#: What a holder is waiting on, by the progress step it noted: "what it waits
#: on" is the half of an in-flight state a person needs most (C99). The
#: pipeline's stage names come first; an unknown step is shown as it is.
STEP_WORDS = {
    "netbox_query": "reading NetBox",
    "template_render": "rendering the program",
    "ci_gate": "checking the program for dangerous lines",
    "pre_snapshot": "reading the device before the change",
    "config_diff": "computing the difference",
    "deploy": "sending the program to the device",
    "post_snapshot": "reading the device after the change",
    "verify": ("verifying: routing protocols are given up to 90 s to settle, "
               "and it waits for them"),
    "save_golden": "recording the new saved config",
    "audit_log": "writing the audit record",
    # Save (`save_op`): through its turn, still held until its record lands (C2030).
    "commit_wait": "waiting for the batch's one commit, still held until its record lands",
}


def busy_text(list_name: str, hostname: str) -> str:
    """What holds *hostname* now, in words, or "" when nothing does: the
    preview's gate says it BEFORE the confirm (C99), where it used to surface
    only as the apply's refusal. It is checked again at apply, by the lock.

    A hold that cannot be read is BUSY, in words (C988): every preview gating on this refuses
    rather than offer an operation on a device another process may hold."""
    try:
        found = holder(list_name, hostname)
    except OSError as exc:
        log.error("device_ops: %s's hold could not be read (%s); it is treated as held",
                  hostname, exc)
        return (f"{hostname}'s hold could not be read ({exc}): it is treated as held, and "
                "nothing is sent to it until it can be read")
    if not found:
        return ""
    return describe(found).split(" One operation per device")[0]


#: Beside a network's lock files: one empty marker per device whose lock file may carry a
#: record (held now, or left by a process that ended), and the file that says every such
#: device is marked (C987, the module's docstring).
HOLDS_DIR = "holds"
INDEXED = "holds.indexed"


def _folder(list_name: str) -> str:
    from modules import config

    return os.path.join(config.DATA_DIR, "device_ops", _list_key(list_name))


def _candidates(folder: str) -> list:
    """The lock files' names (without `.lock`) that may carry a record, in *folder*: its
    markers once it is indexed; before that, and whenever its markers cannot be listed, every
    lock file it has (the whole folder, read as it always was: never "nothing is held"
    because an index could not be read). A READ.

    An ABSENT folder is nothing held (no device was ever held in it); a folder that cannot be
    listed raises :class:`HoldsUnreadable`, naming it (C988), never "nothing held"."""
    if os.path.exists(os.path.join(folder, INDEXED)):
        try:
            return sorted(os.listdir(os.path.join(folder, HOLDS_DIR)))
        except OSError as exc:
            log.warning("device_ops: the markers in %s could not be listed (%s); every lock "
                        "file is read instead", folder, exc)
    try:
        names = os.listdir(folder)
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise HoldsUnreadable(folder, exc) from exc
    return sorted(n[:-5] for n in names if n.endswith(".lock"))


def indexed(list_name: str) -> bool:
    """Whether *list_name*'s holds are read from its markers (True), or from every lock file
    it has (False: written before markers existed, and not indexed yet)."""
    return os.path.exists(os.path.join(_folder(list_name), INDEXED))


def _mark(folder: str, name: str) -> None:
    """Create the marker for lock file *name*; raises when it cannot be created."""
    from modules.config import secure_dir

    marks = os.path.join(folder, HOLDS_DIR)
    secure_dir(marks)
    os.close(os.open(os.path.join(marks, name), os.O_WRONLY | os.O_CREAT, 0o600))


def _unmark(folder: str, name: str) -> None:
    """Remove lock file *name*'s marker. A failure is logged and harmless: a marker on an
    empty lock file nobody holds reads as nothing, and the device's next release removes it."""
    try:
        os.unlink(os.path.join(folder, HOLDS_DIR, name))
    except FileNotFoundError:
        pass
    except OSError as exc:
        log.warning("device_ops: the marker of %s in %s was not removed (%s); it reads as "
                    "nothing held", name, folder, exc)


def _index(folder: str) -> None:
    """Mark every lock file in *folder* that carries a record, then say the folder is indexed.
    Only ever ADDS markers, so two at once, or one beside an acquire (which marks its own
    device before writing its record), cannot lose one: a record written after this read its
    file was marked by its own holder first.

    A lock file gone since the listing has no record to mark; one that cannot be read raises
    (C988), so the folder is not said indexed with a record left unmarked, which every reader
    would then miss: it stays read in full."""
    from modules.config import secure_dir

    secure_dir(os.path.join(folder, HOLDS_DIR))
    for n in os.listdir(folder):
        if not n.endswith(".lock"):
            continue
        try:
            size = os.stat(os.path.join(folder, n)).st_size
        except FileNotFoundError:
            continue
        if size:
            _mark(folder, n[:-5])
    os.close(os.open(os.path.join(folder, INDEXED), os.O_WRONLY | os.O_CREAT, 0o600))
    log.info("device_ops: %s indexed: its holds are read from its markers", folder)


def index_all() -> list:
    """Index every network's folder that is not yet (once, at the app's start): a folder
    written before markers existed is otherwise read in full on every page until its first
    acquire. Returns the folders it indexed; a failure is logged, and that folder is read in
    full, which is correct and slower."""
    from modules import config

    done = []
    for name in _list_folders():
        folder = os.path.join(config.DATA_DIR, "device_ops", name)
        if os.path.exists(os.path.join(folder, INDEXED)):
            continue
        try:
            _index(folder)
            done.append(name)
        except OSError as exc:
            log.error("device_ops: %s could not be indexed (%s); its holds are read from "
                      "every lock file", folder, exc)
    return done


def held(list_name: str) -> list:
    """Every device held in *list_name* now: its holder, newest first. A READ: it asks the
    devices this process holds, and the devices MARKED in the list's folder (`_candidates`),
    never every lock file the list ever had (C987); it creates nothing. Raises
    :class:`HoldsUnreadable` when what is held cannot be read (C988)."""
    out, seen = [], set()
    with _mu:
        for (lst, host), mine in _held.items():
            if lst == _list_key(list_name):
                out.append(dict(mine["holder"]))
                seen.add(host)
    folder = _folder(list_name)
    for name in _candidates(folder):
        path = os.path.join(folder, name + ".lock")
        if name in seen:
            continue
        host = _read_holder_file(path, name).get("device") or name
        if host in seen:
            continue
        found = holder(list_name, host)
        if found:
            out.append(found)
    return sorted(out, key=lambda h: h.get("started", 0), reverse=True)


def held_elsewhere(list_name: str, hostnames) -> list:
    """The holders of *hostnames* in *list_name* other than THIS thread, newest first: an
    operation another thread or process is running on them now. One read of what is held
    (`held`), never a probe per device asked. Raises :class:`HoldsUnreadable` as `held` does.

    A judgement that reads several devices' records as of one moment asks it (C2030): a device
    this thread holds cannot move under it, and one held elsewhere may be mid-way through
    changing them (a rotation stores the device's new secret before it commits)."""
    wanted = set(hostnames or ())
    return [h for h in held(list_name)
            if h.get("device") in wanted and not held_here(list_name, h.get("device"))]


def in_flight(list_name: str, now: float = None) -> list:
    """What is running on *list_name*'s devices, in words (C99): who, what,
    since when, and what it is waiting on. A fifty-second restore showed
    nothing while it ran, and the silence caused a second change."""
    now = time.time() if now is None else now
    rows = []
    for h in held(list_name):
        progress = h.get("progress") or {}
        started = h.get("started", 0) or 0
        moved = progress.get("at", started) or started
        step = progress.get("step", "")
        rows.append({
            "device": h.get("device", ""), "operation": h.get("operation", ""),
            "words": _words(h)[0],
            "actor": h.get("actor", ""), "pid": h.get("pid"),
            "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
            "held_for_s": round(now - started),
            "step": step, "step_words": STEP_WORDS.get(step, step),
            "step_ago_s": round(now - moved),
            "stalled": now - moved > STALL_AFTER_SECONDS,
            "text": describe(h, now).split(" One operation per device")[0],
            "in_job": h.get("in_job", ""),
        })
    return rows


#: Where an operation that did not finish is kept once the next operation takes its device
#: (CONCURRENCY_AUDIT R5), one per list's folder.
INTERRUPTED_LOG = "interrupted.jsonl"
#: The kept log's store on the records database (K31: a line store per list folder).
INTERRUPTED_STORE = "interrupted_holds"


def _interrupted_on_database() -> bool:
    from modules import records_db

    return records_db.backend(INTERRUPTED_STORE) == records_db.POSTGRES


def interrupted_files() -> dict:
    """``{folder name: path}`` for every list folder's kept log that exists (the migration)."""
    from modules import config

    root = os.path.join(config.DATA_DIR, "device_ops")
    out = {}
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name, INTERRUPTED_LOG)
            if os.path.isfile(path):
                out[name] = path
    return out


def _list_folders() -> list:
    """Every list folder that has ever held a device: the folder's own (safe) name. No root
    folder is no device ever held; one that cannot be listed raises :class:`HoldsUnreadable`
    (C988). Each entry is judged by what the listing says it is (`DirEntry.is_dir`), never by
    a `stat` that answers False when the root cannot be searched."""
    from modules import config

    root = os.path.join(config.DATA_DIR, "device_ops")
    try:
        with os.scandir(root) as entries:
            return sorted(e.name for e in entries if e.is_dir())
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise HoldsUnreadable(root, exc) from exc


def held_anywhere() -> list:
    """Every device held now, in EVERY list, by any process (CONCURRENCY_AUDIT R5): what a
    restart, an update or a deploy of the application would cut off half-way. A READ. Raises
    :class:`HoldsUnreadable` when any network's holds cannot be read (C988): the update gate
    refuses on it, never passes."""
    out, seen = [], set()
    for folder in _list_folders():
        for h in held(folder):
            key = (str(h.get("list") or folder).lower(), h.get("device"), h.get("started"))
            if key not in seen:
                seen.add(key)
                out.append(dict(h, list=h.get("list") or folder))
    return sorted(out, key=lambda h: h.get("started", 0) or 0, reverse=True)


def _leftover(path: str, hostname: str):
    """The record a process left in a lock file nobody holds, or None.

    `release()` empties the file before unlocking it, so a non-empty file that no process
    holds is an operation whose process ENDED while it held the device: a restart, an
    update, a crash. The kernel released the `flock`; the record of what was running is
    the only trace left. A lock file gone is no record; one that cannot be opened raises
    :class:`HoldsUnreadable` (C988), never "nothing interrupted"."""
    try:
        import fcntl
    except ImportError:
        return None
    try:
        fd = os.open(path, os.O_RDONLY)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HoldsUnreadable(path, exc) from exc
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return None                     # held: the operation is running
        try:
            text = os.read(fd, 1 << 20).decode("utf-8", "replace")
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)
    if not text.strip():
        return None
    try:
        found = json.loads(text)
    except ValueError:
        found = {}
    if not isinstance(found, dict):
        found = {}
    found.setdefault("device", hostname)
    return found


def _record_interrupted(list_name: str, hostname: str, left: dict, operation: str,
                        actor: str) -> None:
    """Keep what an interrupted operation left before the next one overwrites its lock
    file: appended to the list's `interrupted.jsonl` (0600), with who took the device next.
    A failure is logged loudly: the record is the only trace of the interruption."""
    from modules.config import open_secure

    path = os.path.join(os.path.dirname(_path(list_name, hostname)), INTERRUPTED_LOG)
    entry = {"record": dict(left, device=left.get("device") or hostname),
             "found_at": time.time(), "found_by": {"operation": operation, "actor": actor}}
    try:
        line = json.dumps(entry, sort_keys=True)
        if _interrupted_on_database():
            # The records database once moved (K31), the folder's name the network. No
            # `records_migrate.store_append` here: its lock file would sit among the device lock
            # files an unindexed folder reads as devices.
            from modules import records_migrate
            records_migrate.append_lines("", [line], store=INTERRUPTED_STORE,
                                         network=os.path.basename(os.path.dirname(path)))
        else:
            with open_secure(path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    except Exception as exc:                          # noqa: BLE001 (logged loudly, as before)
        log.error("device_ops: an interrupted %s on %s could not be kept (%s); it is lost",
                  left.get("operation", "operation"), hostname, exc)
        return
    log.warning("device_ops: %s's last %s (started by %s, pid %s) did not finish: the "
                "process ended while it held the device; kept in %s",
                hostname, left.get("operation", "operation"), left.get("actor", "?"),
                left.get("pid", "?"), path)


def interrupted(list_name: str, folder: str = None) -> list:
    """Every operation on *list_name* whose process ended while it held a device: the ones
    still in their lock file, and the ones kept when the next operation took the device.
    Each is the holder's record (device, operation, actor, started, progress, pid) with
    `found_at` (None while still in the lock file). A READ: it creates nothing, and probes
    only the MARKED lock files (`_candidates`, C987). Raises :class:`HoldsUnreadable` when a
    folder, a lock file or the kept log cannot be read (C988). *folder* reads that folder by its own
    name (C995: `interrupted_anywhere` reads a folder made before R26's one key, whose name is
    not its slug, where re-slugging it would read another folder)."""
    folder = folder or _folder(list_name)
    out, seen = [], set()

    def add(rec, found_at):
        key = (rec.get("device"), rec.get("started"))
        if key in seen:
            return
        seen.add(key)
        out.append(dict(rec, list=rec.get("list") or list_name, found_at=found_at))

    kept = os.path.join(folder, INTERRUPTED_LOG)
    if _interrupted_on_database():
        from modules import records_migrate
        try:
            lines = [json.dumps(r, sort_keys=True) for r in records_migrate.table_lines(
                "", store=INTERRUPTED_STORE, network=os.path.basename(folder))]
        except Exception as exc:                      # noqa: BLE001 (unreadable, said)
            raise HoldsUnreadable(kept, OSError(f"the records database: {exc}")) from exc
    else:
        try:
            with open(kept, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except FileNotFoundError:
            lines = []
        except OSError as exc:
            raise HoldsUnreadable(kept, exc) from exc
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            log.error("device_ops: an unreadable line in %s is skipped", INTERRUPTED_LOG)
            continue
        if isinstance(entry, dict) and isinstance(entry.get("record"), dict):
            add(entry["record"], entry.get("found_at"))
    for name in _candidates(folder):          # a leftover's marker outlives its process
        left = _leftover(os.path.join(folder, name + ".lock"), name)
        if left:
            add(left, None)
    return sorted(out, key=lambda r: r.get("started", 0) or 0)


def interrupted_anywhere() -> list:
    """`interrupted()` for every list folder, each read by its own name (C995): a folder made
    before R26's one key (a name with a hyphen, where the key has an underscore) is read where it is,
    never re-slugged into another folder and missed. Its holds need no such read: every hold
    this release takes is under the key's folder, so a folder not its key's holds only what
    an earlier process left, which is read here."""
    from modules import config

    root = os.path.join(config.DATA_DIR, "device_ops")
    return [r for name in _list_folders()
            for r in interrupted(name, folder=os.path.join(root, name))]


_held: dict = {}            # key -> {"fd", "count", "thread", "holder"}
_mu = threading.Lock()


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name or "") or "_"


def _list_key(list_name: str) -> str:
    """ONE key for a list, its folder slug (CONCURRENCY_AUDIT R26): the key kept `-` and `.`
    where `config.list_slug` collapses them to `_`, so a command-line tool given the slug and
    the app given the display name took two locks for one device."""
    from modules.config import list_slug

    return list_slug(list_name or "")


def _path(list_name: str, hostname: str) -> str:
    from modules import config

    return os.path.join(config.DATA_DIR, "device_ops", _list_key(list_name),
                        f"{_safe(hostname)}.lock")


def _read_holder_file(path: str, hostname: str) -> dict:
    """The holder another process wrote into its lock file. Reads only, and
    takes no in-process lock, so it is safe to call while holding one."""
    unknown = {"device": hostname, "operation": "?", "actor": "", "started": 0}
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        return json.loads(text) if text.strip() else unknown
    except (OSError, ValueError):
        return unknown


def holder(list_name: str, hostname: str):
    """Who holds this device now, or None. A READ: it creates nothing.

    No lock file is nobody (the device was never held); one that cannot be opened raises
    :class:`HoldsUnreadable` (C988): a lock file another user's process made, or a folder
    that cannot be searched, is never "nobody holds it". The open itself is the test, never
    `os.path.exists`, which answers False to both."""
    key = (_list_key(list_name), hostname)
    with _mu:
        mine = _held.get(key)
        if mine:
            return dict(mine["holder"])
    path = _path(list_name, hostname)
    try:
        import fcntl
    except ImportError:
        return None
    try:
        fd = os.open(path, os.O_RDONLY)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HoldsUnreadable(path, exc) from exc
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return _read_holder_file(path, hostname)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return None
    finally:
        os.close(fd)


def acquire(list_name: str, hostname: str, operation: str, actor: str,
            detail: str = "", ip: str = "") -> None:
    """Hold *hostname* for *operation*, or raise :class:`DeviceBusy`.

    An operation not on `inventory.management.MAY_HOLD` is refused on an observe-only device
    or a host (:class:`NotManaged`, C2606 and C2608), naming the key and where NetBox set it,
    before anything is held: every device-changing operation holds its device first."""
    from modules.inventory.management import hold_refusal
    refused = hold_refusal(list_name, hostname, operation)
    if refused:
        raise NotManaged(hostname, refused)
    key = (_list_key(list_name), hostname)
    me = threading.get_ident()
    now = time.time()
    from modules import op_progress
    # The job this hold is taken in ("" outside one), so In progress draws the job and its
    # hold as ONE row (C4531: a console run was two, its hold's and its job's).
    info = {"device": hostname, "list": list_name, "operation": operation,
            "actor": actor, "detail": detail, "started": now, "ip": ip,
            "pid": os.getpid(), "progress": {"step": "started", "at": now},
            "in_job": op_progress.current()}
    with _mu:
        mine = _held.get(key)
        if mine:
            if mine["thread"] == me:
                mine["count"] += 1
                return
            raise DeviceBusy(dict(mine["holder"]))
        fd = None
        try:
            import fcntl
        except ImportError:
            fcntl = None
        if fcntl is not None:
            from modules.config import secure_dir

            path = _path(list_name, hostname)
            try:
                secure_dir(os.path.dirname(path))
                fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
            except OSError as exc:
                log.error("device_ops: %s's lock file %s could not be opened (%s)",
                          hostname, path, exc)
                raise LockUnopenable(hostname, path, exc) from exc
            for attempt in range(PROBE_RETRIES + 1):
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    # Not holder(): that takes _mu, which this thread holds, and
                    # the first version deadlocked here (found by the cross-process
                    # test, which hung rather than failed).
                    found = _read_holder_file(path, hostname)
                    # An EMPTY record is a probe's instant shared lock (`holder()`,
                    # `_leftover()`), not a holder: a real holder writes its record as it
                    # takes the lock. Waited out briefly, never reported as "?" by
                    # "unknown" (CONCURRENCY_AUDIT R26).
                    if found.get("operation") != "?" or attempt == PROBE_RETRIES:
                        os.close(fd)
                        raise DeviceBusy(found) from None
                    time.sleep(PROBE_WAIT_S)
            # Marked BEFORE the record is written, so no record is ever unmarked (C987): a
            # crash before the record leaves a marker on an empty file, which reads as
            # nothing. A folder from before markers is indexed first, once; if that fails
            # it is read in full, which is correct and slower. A hold that cannot be marked
            # is refused: the pages would not see it, nor its record if its process ended.
            folder, name = os.path.dirname(path), os.path.basename(path)[:-5]
            if not os.path.exists(os.path.join(folder, INDEXED)):
                try:
                    _index(folder)
                except OSError as exc:
                    log.error("device_ops: %s could not be indexed (%s); its holds are read "
                              "from every lock file", folder, exc)
            try:
                _mark(folder, name)
            except OSError:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
                raise
            # A record left in the file means the last holder's process ENDED while it
            # held the device (release empties it first). Kept before it is overwritten:
            # it is the only trace of an operation that did not finish (R5).
            size = os.fstat(fd).st_size
            if size:
                text = os.pread(fd, size, 0).decode("utf-8", "replace")
                if text.strip():
                    try:
                        left = json.loads(text)
                    except ValueError:
                        left = {}
                    _record_interrupted(list_name, hostname,
                                        left if isinstance(left, dict) else {},
                                        operation, actor)
            os.ftruncate(fd, 0)
            os.write(fd, json.dumps(info).encode("utf-8"))
            os.fsync(fd)
        _held[key] = {"fd": fd, "count": 1, "thread": me, "holder": info}
    log.info("device_ops: %s held for %s by %s%s", hostname, operation, actor,
             f" ({detail})" if detail else "")
    # C3094: a hold taken with no job (a capture's apply, an SDN configure) is told at its
    # start too, so an open Actions menu or Needs attention row greys at once.
    _announce_holds("held")


def release(list_name: str, hostname: str) -> None:
    key = (_list_key(list_name), hostname)
    with _mu:
        mine = _held.get(key)
        if not mine or mine["thread"] != threading.get_ident():
            return
        mine["count"] -= 1
        if mine["count"] > 0:
            return
        _held.pop(key, None)
        fd = mine["fd"]
    if fd is not None:
        import fcntl

        path = _path(list_name, hostname)
        try:
            os.ftruncate(fd, 0)
            # Unmarked after the record is emptied and BEFORE the flock is given up (C987):
            # once it is free, the next holder marks it, and a later unmark would hide that
            # hold. A crash between the two leaves a marker on an empty file: nothing.
            _unmark(os.path.dirname(path), os.path.basename(path)[:-5])
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
    log.info("device_ops: %s released after %s", hostname, mine["holder"]["operation"])
    _announce_holds("released")


def hand_over(list_name: str, hostname: str, to_thread: int) -> None:
    """Give THIS thread's hold on *hostname* to *to_thread*, a thread of this process, with
    no moment unheld: the `flock` belongs to the process, so only who may release it moves
    (C2030). A batch whose devices run on worker threads needs it: a session write needs the
    device held by the thread that writes (`may_write`), so each worker holds its own device,
    and its record lands later, in the batch's one commit on the batch's thread. Released at
    the end of its turn, a device was taken by another operation, which committed its golden,
    and the batch's older capture was then committed over it (2026-10-28). Handed over, the
    device stays held until the batch's thread releases it after the commit.

    Only a hold this thread took once (not re-entered) is handed over; anything else raises
    RuntimeError naming the device and who holds it, and the hold is left as it was."""
    key = (_list_key(list_name), hostname)
    me = threading.get_ident()
    with _mu:
        mine = _held.get(key)
        if not mine or mine["thread"] != me or mine["count"] != 1:
            raise RuntimeError(
                f"{hostname} cannot be handed over: this thread "
                + ("does not hold it" if not mine or mine["thread"] != me
                   else f"holds it {mine['count']} times (re-entered)")
                + "; the hold is left as it was")
        mine["thread"] = to_thread


@contextlib.contextmanager
def lent(list_name: str, hostname: str, owner: int):
    """``with lent(...)``: *hostname*'s hold, *owner*'s (a thread of this process), is THIS
    thread's for the block, then *owner*'s again, with no moment unheld (the `flock` is the
    process's; only who may write moves, as `hand_over` moves it). A batch on worker threads
    (`deploy.run_batch` with `deploy_max_workers` above 1, C2101): its thread holds every
    device, and a session write needs the device held by the thread that writes (`may_write`),
    so each worker borrows its own device for its turn. A device *owner* does not hold is left
    as it is, and the worker's writes to it are refused as before, loudly."""
    key = (_list_key(list_name), hostname)
    me = threading.get_ident()
    with _mu:
        mine = _held.get(key)
        borrowed = bool(mine) and mine["thread"] == owner and owner != me
        if borrowed:
            mine["thread"] = me
    try:
        yield
    finally:
        if borrowed:
            with _mu:
                if _held.get(key) is mine and mine["thread"] == me:
                    mine["thread"] = owner


def _announce_holds(moved: str = "released") -> None:
    """Tell open pages a device's hold began or ended (`device_holds`, *moved* naming which):
    a card refused because another operation held its device reads again when it ends (the
    device-actions mockup, signed off 2026-10-02: "this preview reads again when it
    finishes"), and an action greys when it begins (C3094). Only the app's own process can
    announce: a hold taken or released by a host script is not heard, and the card says so
    and offers Preview it again."""
    try:
        from modules import invalidation
        invalidation.announce(["device_holds"], "device-ops", True)
    except RuntimeError:
        pass                              # no emitter: a script's process; nobody to tell
    except Exception:                     # noqa: BLE001 - a hold never fails on telling
        log.warning("device_ops: the hold's %s could not be announced", moved, exc_info=True)


#: The most steps a hold's trail keeps (a rotation notes about twenty).
TRAIL_MAX = 64


_working = threading.local()

#: A batch device's state before its turn and after it (C446).
WAITING = "waiting its turn"


@contextlib.contextmanager
def working_on(device: str, owner: int = None):
    """Within a batch, the ONE device this thread's progress is about (C446, the operator,
    2026-10-04: s3 and s4 both read "now: reading the device after the change" while the
    batch ran them one at a time, because a batch holds every device from the start and
    `note` wrote each step to all of them). *owner* is the thread that holds the devices,
    for a batch whose devices run on worker threads (which hold nothing themselves)."""
    before = getattr(_working, "now", None)
    _working.now = (device, owner or threading.get_ident())
    try:
        yield
    finally:
        _working.now = before


def note(step: str, device: str = None) -> None:
    """Record progress on the devices THIS thread holds: the step it has reached,
    and when, and the TRAIL of every step noted so far (``[[step, at], ...]``, the hold's
    start first), so a stepper can say how long each step took (C370). It is what lets a
    refusal say "last progress: verify, 20 s ago" rather than only when the hold began.
    Announces `device_progress` when this thread held a device, so a card drawing the
    stepper redraws on each step, never by polling.

    Inside `working_on(device)`, or given *device*, only that device's progress moves; a
    single-device operation, which holds one, needs neither."""
    me, now = threading.get_ident(), time.time()
    current = getattr(_working, "now", None)
    owner = me
    if device is None and current:
        device, owner = current
    elif device is not None and current and current[0] == device:
        owner = current[1]
    with _mu:
        mine = [info for info in _held.values() if info["thread"] == owner
                and (device is None or info["holder"].get("device") == device)]
        for info in mine:
            before = info["holder"].get("progress") or {}
            trail = list(before.get("trail") or [[before.get("step", "started"),
                                                   before.get("at", info["holder"].get(
                                                       "started", now))]])
            trail = (trail + [[step, now]])[-TRAIL_MAX:]
            info["holder"]["progress"] = {"step": step, "at": now, "trail": trail}
            if info["fd"] is not None:
                try:
                    os.ftruncate(info["fd"], 0)
                    os.pwrite(info["fd"], json.dumps(info["holder"]).encode("utf-8"), 0)
                except OSError:
                    log.debug("device_ops: progress not written", exc_info=True)
    if mine:
        _announce_progress()


def about(list_name: str, hostname: str, **facts) -> None:
    """Say what THIS thread's hold of *hostname* is for beyond its operation (*facts*, each
    JSON: a fix's run names its job, the job's page and who started it), in the holder every
    process reads (`holder`, `held`), so a page drawn in another process can tell what runs
    from the hold (C4307). A device this thread does not hold is left alone; a lock file that
    cannot be written is logged and the hold kept, as a step's progress is (`note`)."""
    key = (_list_key(list_name), hostname)
    with _mu:
        mine = _held.get(key)
        if not mine or mine["thread"] != threading.get_ident():
            return
        mine["holder"]["about"] = dict(mine["holder"].get("about") or {}, **facts)
        if mine["fd"] is not None:
            try:
                os.ftruncate(mine["fd"], 0)
                os.pwrite(mine["fd"], json.dumps(mine["holder"]).encode("utf-8"), 0)
            except OSError:
                log.warning("device_ops: what %s's hold is for was not written", hostname,
                            exc_info=True)


def _announce_progress() -> None:
    """`device_progress`: a held device's operation reached its next step (C370). Only the
    app's own process can announce; a host script's steps are read when a page asks."""
    try:
        from modules import invalidation
        invalidation.announce(["device_progress"], "device-ops", True)
    except RuntimeError:
        pass                              # no emitter: a script's process; nobody to tell
    except Exception:                     # noqa: BLE001 - progress never fails on telling
        log.warning("device_ops: progress could not be announced", exc_info=True)


def may_write(ip: str) -> bool:
    """Whether THIS thread holds the device at *ip* (a hold that has not said
    its address covers this thread's sessions: onboarding learns a DHCP
    device's address inside its own hold)."""
    me = threading.get_ident()
    with _mu:
        return any(info["thread"] == me and (not info["holder"].get("ip")
                                             or info["holder"]["ip"] == ip)
                   for info in _held.values())


def held_here(list_name: str, hostname: str) -> bool:
    """Whether THIS thread holds *hostname* in *list_name*: the console driver loop asks it
    before every byte it writes (C1559), since a console write reaches a device no session
    write guard sees, and a device on its way in has no address to key `may_write` on."""
    key = (_list_key(list_name), hostname)
    with _mu:
        mine = _held.get(key)
        return mine is not None and mine["thread"] == threading.get_ident()


def held_by_this_thread(ip: str):
    """The hold THIS thread has on the device at *ip* (a copy of its record), or None: the
    same test as `may_write`. Read by the host-key record (C906) to say which operation, and
    for whom, first met a device's key."""
    me = threading.get_ident()
    with _mu:
        for info in _held.values():
            if info["thread"] == me and (not info["holder"].get("ip")
                                         or info["holder"]["ip"] == ip):
                return dict(info["holder"])
    return None


@contextlib.contextmanager
def hold(list_name: str, hostname: str, operation: str, actor: str, detail: str = "",
         ip: str = ""):
    """``with hold(...)``: the device for the block, released however it ends."""
    acquire(list_name, hostname, operation, actor, detail, ip)
    try:
        yield
    finally:
        release(list_name, hostname)


def acquire_many(list_name: str, hostnames: list, operation: str, actor: str,
                 detail: str = "", ips: dict = None) -> tuple:
    """Hold each device a batch targets. ``(held, refused)``: *refused* are
    batch rows naming the holder, so a busy device is refused ALONE and the
    rest proceed, the way a device whose program moved already is."""
    held, refused = [], []
    for host in hostnames:
        try:
            acquire(list_name, host, operation, actor, detail, (ips or {}).get(host, ""))
            held.append(host)
        except DeviceBusy as exc:
            refused.append({"device": host, "outcome": "refused", "reason": str(exc),
                            "held_by": exc.holder})
    return held, refused


def release_many(list_name: str, hostnames: list) -> None:
    for host in hostnames:
        release(list_name, host)
