"""Are the scheduled jobs NMAS depends on actually succeeding?

Measured 2026-09-25: a scheduled job failed every 30 minutes for ~36 hours
(72 runs) with a helper's ``command not found``. The script refused
correctly, into a journal nobody read, and a device's boot file fell a day
behind its committed config. The evidence was durable and nothing
surfaced it -- the third such place in one session.

So each job NMAS depends on is DECLARED here with the age its last success
may reach, and this reads systemd and the journal and says, per job:

* ``ok`` -- the last run succeeded and the last success is recent enough;
* ``failing`` -- the last run failed; with how many in a row, since when,
  and the job's own last error line (its reason, not systemd's summary);
* ``stale`` -- nothing has failed, and nothing has succeeded recently either:
  a timer stopped, disabled, or never firing;
* ``never_succeeded`` -- failures in the journal window and no success;
* ``not_installed`` -- **never ok**: measured, systemd reports
  ``Result=success`` for a unit that does not exist, so a check reading
  ``Result`` alone calls a job that was never installed healthy.

A job NMAS depends on and cannot see is the failure this exists to catch, so
a systemctl or journal that cannot be asked is ``unknown``, never ``ok``.
"""

import logging

from modules import words as W
import os
import re
import subprocess
import time

log = logging.getLogger(__name__)


def _iso(epoch: float) -> str:
    """An instant as a row's words keep it (C3290): ISO UTC, which Needs attention draws in the
    viewer's zone (the `times` filter), where the host's local clock time named no zone."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(epoch)))


#: The jobs, what they are for, and how old their last success may get
#: (a few missed runs, never one). A job added to the host without a line
#: here is invisible -- adding it is part of installing it.
JOBS = (
    {"unit": "nmas-netbox-backup", "max_age_minutes": 180,
     "what": "NetBox dump + config, hourly"},
    {"unit": "nmas-netbox-restore-test", "max_age_minutes": 50 * 60,
     # C144: the row says what it covers. A restore test beside encrypted
     # off-box copies reads as covering them, and it restores the PLAIN local
     # copy; the off-box copies are proven only by NETBOX_BACKUP 6g, by hand.
     "what": "NetBox restore of the plain LOCAL hourly copy into a scratch postgres, "
             "daily; it does not read the encrypted off-box copies, which are proven by hand"},
    {"unit": "nmas-heartbeat-check", "max_age_minutes": 180,
     "what": "each device's heartbeat window still fits its measured rate, hourly",
     # Both of its failures (a device with no rule, C151; a rate that moved)
     # are fixed by regenerating the rules (NSOT_PLAN P.1 step 5).
     "remedy": {"label": "Re-measure the heartbeat windows: each device's installed and new "
                         "window previewed, confirmed, then the one host step that installs them",
                "href": "/v2/monitoring/heartbeat"},
     # C1791: a finding re-measuring answers (a band or rate moved, a provisional device now
     # measurable, a rule for a device no longer told) takes the remedy above; jitter, an
     # inseparable device and a quiet one are a spread or a silence re-measuring cannot fix.
     "remedy_finds": ("STALE RATE", "STALE BAND", "PROVISIONAL READY", "EXTRA"),
     "finding_remedy": {"label": "Leave the window as it is: the device's own clock spreads "
                                 "its heartbeats, and its rule still catches it dead in the "
                                 "time the finding names; find what loads the device, or "
                                 "re-measure once its gaps settle",
                        "href": "/v2/monitoring/heartbeat"}},
    {"unit": "nmas-telemetry-check", "max_age_minutes": 180,
     "what": "every streaming device's telemetry alert rule is installed in Grafana, hourly",
     # A missing or extra rule is fixed by regenerating the file and installing
     # it (the C304 host step); the datasource is read from Grafana (C318).
     "remedy": {"label": "Regenerate the telemetry rules and install them: "
                         "scripts/nmas-telemetry-rules on the host, then the host step that "
                         "installs the heartbeat rules, which installs these too",
                "reference": "docs/MANUAL_STEPS.md"}},
    {"unit": "nmas-startup-check", "max_age_minutes": 180,
     "what": "every device's startup config carries the credential Mercury holds, hourly"},
)

JOURNAL_DAYS = 14

import re as _re

#: A line that names a failure. (``BLOCKED:``, the freshness gate's verdict (C306), left with
#: Oxidized: none of the 6,223 journal lines of these units since 2026-10-08 opens with it,
#: measured 2026-12-24, C586.)
_NAMES_A_FAILURE = _re.compile(
    r"(?-i:NOT BUILT -)|(?-i:^UNPROVEN:)|not found|REFUSED|FAILED|ERROR|Error"
    r"|Traceback|denied|No such", _re.I)

#: systemd's own record of how the main process ended:
#: "Main process exited, code=exited, status=2/INVALIDARGUMENT".
_EXIT_STATUS = _re.compile(r"Main process exited, code=\w+, status=(\S+)")

#: How a run that ended ok names what it found for a person (C1791: the job's health is that
#: it ran; a finding is its own warning). Anchored and case-sensitive, a line's own prefix.
FINDING = "FINDING "


def _run(cmd: list) -> tuple:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, str(exc)


def _show(unit: str, run) -> dict:
    rc, out = run(["systemctl", "show", unit, "-p", "LoadState",
                   "-p", "ActiveState", "-p", "Result", "-p", "ExecMainStatus"])
    if rc != 0:
        return {}
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def _journal(unit: str, run) -> tuple:
    """``(ok, [(unix_ts, text)])``."""
    rc, out = run(["journalctl", "-u", unit, "-o", "short-unix", "--no-pager",
                   "--since", f"-{JOURNAL_DAYS}d"])
    if rc != 0:
        return False, []
    rows = []
    for line in out.splitlines():
        head, _, rest = line.partition(" ")
        try:
            rows.append((float(head), rest))
        except ValueError:
            continue
    return True, rows


def job_status(job: dict, now: float = None, run=None) -> dict:
    # Resolved at CALL time: a default of `run=_run` is bound when the
    # function is defined, so a replaced `_run` never reaches it -- which let
    # this module's own route test pass by asking the laptop's real systemd.
    run = run or _run
    now = now or time.time()
    unit = job["unit"] + ".service"
    out = {"unit": job["unit"], "what": job["what"],
           "max_age_minutes": job["max_age_minutes"]}
    show = _show(unit, run)
    if not show:
        return {**out, "state": "unknown",
                "detail": "systemctl could not be asked -- not the same as ok"}
    if show.get("LoadState") == "not-found":
        return {**out, "state": "not_installed",
                "detail": f"{unit} is not installed (systemd reports "
                          f"Result={show.get('Result', '?')} for it anyway)"}
    ok, rows = _journal(unit, run)
    if not ok:
        return {**out, "state": "unknown",
                "detail": "the journal could not be read -- not the same as ok"}

    # THE CAUSE, not the last line. A refusal is several lines and its last is
    # a continuation ("...into another lab."), measured live. So each run's
    # own output is collected, and the error is its first line that names a
    # failure -- here a helper's `command not found` -- falling back
    # to the run's first line.
    #
    # And NEVER a line that names nothing (the operator, 2026-10-01): the
    # startup check's 07:04 run failed with no line matching, and its FIRST
    # line was quoted, "s1 PERSISTED the startup config carries ...", a
    # success presented as the error. With no line naming a failure the row
    # says so, with the exit status systemd recorded and where to read more.
    last_ok, last_fail, streak, last_error = None, None, 0, ""
    streak_start = None
    run_lines: list = []
    ok_lines: list = []
    exit_status = ""
    for ts, text in rows:
        if "systemd[" in text:
            if "Starting " in text or "Started " in text:
                run_lines, exit_status = [], ""
            status = _EXIT_STATUS.search(text)
            if status:
                exit_status = status.group(1)
        elif text.strip():
            run_lines.append(text.split(": ", 1)[-1].strip())
        if "Deactivated successfully" in text:
            last_ok, streak, streak_start = ts, 0, None
            # A run that ended ok and FOUND something (C1791): the job's health is that it
            # ran; what it found is the finding, read from that run's own lines.
            ok_lines = list(run_lines)
        elif "Failed with result" in text:
            if streak == 0:
                streak_start = ts
            last_fail, streak = ts, streak + 1
            named = [l for l in run_lines if _NAMES_A_FAILURE.search(l)]
            last_error = named[0] if named else (
                "no line of its output names the failure"
                + (f" (it exited with status {exit_status})" if exit_status else "")
                + f"; read it with: journalctl -u {unit} -n 50 --no-pager")
            run_lines, exit_status = [], ""

    def ago(ts):
        return f"{int((now - ts) // 60)} min ago" if ts else "never"

    max_age = job["max_age_minutes"] * 60
    failed_last = last_fail is not None and (last_ok is None or last_fail > last_ok)
    if failed_last and last_ok is None:
        state = "never_succeeded"
    elif failed_last:
        state = "failing"
    elif last_ok is None or now - last_ok > max_age:
        state = "stale"
    else:
        state = "ok"
    findings = [l[len(FINDING):].strip() for l in ok_lines if l.startswith(FINDING)] \
        if state == "ok" else []
    if findings:
        state = "found"
    # The row states its own window: "last success 1104 min ago" was read as
    # a missed run on a DAILY timer, and the reader had nothing on the row to
    # judge it against (2026-09-26). A true "ok" must say why it is ok.
    window = job["max_age_minutes"]
    window_text = f"{window // 60} h" if window % 60 == 0 else f"{window} min"
    detail = (f"last success {ago(last_ok)} (stale after {window_text})"
              + (f"; {W.counted(streak, 'consecutive failure')}, last {ago(last_fail)}"
                 if failed_last else "")
              + (f"; last error: {last_error}" if failed_last and last_error else "")
              + (f"; it found: {'; '.join(findings)}" if findings else ""))
    # SINCE WHEN the state has held (7.2: a Needs attention row says since
    # when). Failing: the streak's first failure in the journal window. Stale:
    # the moment the last success aged past the window. Otherwise not known,
    # and None says so rather than a time that answers a different question.
    since = None
    if state in ("failing", "never_succeeded"):
        since = streak_start
    elif state == "stale" and last_ok is not None:
        since = last_ok + max_age
    remedy = job.get("remedy") if state in ("failing", "never_succeeded") else None
    if state == "found":
        # Its action matches its cause (C1684): a finding the job's remedy acts on takes it;
        # one it does not (a spread the device's own clock causes) takes the job's words for
        # leaving it.
        acts = job.get("remedy_finds") or ()
        remedy = (job.get("remedy") if any(f.startswith(acts) for f in findings)
                  else job.get("finding_remedy") or job.get("remedy"))
    return {**out, "state": state, "detail": detail, "since": since,
            **({"findings": findings} if findings else {}),
            **({"action": dict(remedy)} if remedy else {}),
            "last_success": last_ok, "last_failure": last_fail,
            "consecutive_failures": streak if failed_last else 0,
            "last_error": last_error if failed_last else "",
            "active_state": show.get("ActiveState", "")}


# ---------------------------------------------------------------------------
# The nightly VM images on the Proxmox host (register B6, docs/VM_IMAGES.md)
# ---------------------------------------------------------------------------
#
# PULLED from the Proxmox API, not pushed by its notifications: a
# notification reports a job that ran and failed, and cannot report one that
# STOPPED -- disabled, deleted, a broken schedule, the host down at 02:30.
# That silence is C14's shape, so each VM is judged, like every job above, by
# the age of its newest image.

#: A nightly job, so a day plus two hours before an image is stale.
IMAGE_MAX_AGE_MINUTES = 26 * 60
#: Free space must hold the largest image this much over: vzdump writes the
#: new image BEFORE pruning the oldest, so tonight's needs room beside every
#: kept one. A question about the next run, never a percentage -- 85% full
#: with 40 G free is fine for 12 G images and 60% is not for 60 G ones.
FIT_FACTOR = 1.2
#: An LVM-thin pool this full, in data OR metadata, is reported. A full pool
#: fails writes for every volume in it; full metadata is the worse of the two.
POOL_WARN_FRACTION = 0.80

_IMAGES_WHAT = "nightly VM image (vzdump) on the Proxmox host (B6)"

# ── ZFS pools (register B7) ─────────────────────────────────────────────────
#
# `vmdata` holds every VM, and it was made sparse to fit B6's test restore,
# so it can now overcommit. The figure that says how full it is, is ALLOC
# against SIZE (`zpool list`). Proxmox's own storage percentage counts
# REFRESERVATIONS: it read 85 % when 8 % was written, and 52 % after one
# reservation was dropped, while the data on the pool had not moved.
#
# Two thresholds, and they are different kinds of number:
#: DEGRADING, a convention and not a cliff: as a pool fills, the allocator
#: searches harder for free space, and fragmentation compounds it. Gradual,
#: workload-dependent, and milder on NVMe than on spinning disks.
ZFS_DEGRADING_FRACTION = 0.80
#: WILL PAUSE, a hard point: OpenZFS keeps a "slop" reserve of 1/32 of the
#: pool (capped at 128 GiB) and refuses ordinary writes once free space falls
#: to it. A zvol write then fails with ENOSPC, and QEMU's default for that is
#: to PAUSE the VM. So when this pool fills, every VM on it freezes at once.
#: Warned while the headroom above the reserve is under this share of the pool.
ZFS_PAUSE_HEADROOM_FRACTION = 0.05
ZFS_SLOP_SHIFT = 5
ZFS_MAX_SLOP = 128 * 1024 ** 3


def zfs_slop(size: int) -> int:
    """The reserve below which ZFS refuses ordinary writes (OpenZFS
    `spa_slop_shift` = 5, capped by `spa_max_slop`; from its defaults, not
    measured on this host)."""
    return min(int(size) >> ZFS_SLOP_SHIFT, ZFS_MAX_SLOP)


def zfs_rows(pools: dict) -> list:
    """One row per ZFS pool, from ``disks/zfs``. An empty answer is
    ``unknown``: this token was already shown an empty backup LISTING that
    was hidden rather than absent, so empty never means "none"."""
    what = "ZFS pool on the Proxmox host (B7): how full, from ALLOC/SIZE"

    def row(unit, state, detail):
        return {"unit": unit, "what": what, "state": state, "detail": detail,
                "max_age_minutes": None}

    if not pools["ok"]:
        return [row("zfs-pools", "unknown", f"ZFS pools unreadable: {pools['error']} "
                                            f"-- not the same as ok")]
    if not pools["data"]:
        return [row("zfs-pools", "unknown",
                    "the node reports no ZFS pool. Empty is not the same as none: "
                    "this token has been shown an empty listing that was hidden")]
    rows = []
    for pool in pools["data"]:
        name = pool.get("name", "?")
        size, alloc = int(pool.get("size") or 0), int(pool.get("alloc") or 0)
        free = int(pool.get("free") if pool.get("free") is not None else size - alloc)
        health = str(pool.get("health", "?"))
        if size <= 0:
            rows.append(row(f"zfs-pool:{name}", "unknown", f"{name} reports no size"))
            continue
        fill = alloc / size
        slop = zfs_slop(size)
        headroom = free - slop
        detail = (f"{name} {fill:.1%} allocated ({_gib(alloc)} of {_gib(size)}), "
                  f"frag {pool.get('frag', '?')}%, {health}; "
                  f"{_gib(max(headroom, 0))} before ZFS refuses writes "
                  f"(its reserve is {_gib(slop)})")
        if health != "ONLINE":
            state = "pool_unhealthy"
            detail = f"{name} is {health}, not ONLINE: a suspended pool stops writes. " + detail
        elif headroom < ZFS_PAUSE_HEADROOM_FRACTION * size:
            state = "pool_will_pause"
            detail += ("; at the reserve every VM on this pool PAUSES (QEMU stops a VM "
                       "whose disk write gets ENOSPC)")
        elif fill >= ZFS_DEGRADING_FRACTION:
            state = "pool_degrading"
            detail += (f"; past {ZFS_DEGRADING_FRACTION:.0%}, a convention rather than a "
                       f"cliff: allocation slows as free space fragments")
        else:
            state = "ok"
        rows.append(row(f"zfs-pool:{name}", state, detail))
    return rows
#: How many finished vzdump tasks' logs to read, newest first, before a VM
#: that no task mentions is reported `never`.
IMAGE_TASK_LOGS = 20
#: The storage must hold at least this share of the newest images' total, or
#: an image was removed after it was written.
PRESENT_FRACTION = 0.95

_GIB = 1024 ** 3
_UNITS = {"B": 1, "KB": 1024, "KIB": 1024, "MB": 1024 ** 2, "MIB": 1024 ** 2,
          "GB": _GIB, "GIB": _GIB, "TB": 1024 ** 4, "TIB": 1024 ** 4}


def _gib(n) -> str:
    """GiB, the unit `df -h` and `ls -h` print. Decimal G printed 121.6 for
    df's 114, which read as a different measurement rather than a unit."""
    return f"{(n or 0) / _GIB:.1f} GiB"


def _age(now, ts) -> str:
    minutes = int((now - ts) // 60)
    return f"{minutes // 60} h {minutes % 60} min ago" if minutes >= 60 else f"{minutes} min ago"


def _fraction(used, size):
    """The API reports some pool figures as bytes and some as a 0..1
    fraction, so both are read. Measured: `pve/data data 11%, metadata 1%`
    matched `lvs` on the live host."""
    try:
        used, size = float(used), float(size or 0)
    except (TypeError, ValueError):
        return None
    if 0 <= used <= 1:
        return used
    return used / size if size > 0 else None


_START = re.compile(r"Starting Backup of VM (\d+)")
_FINISHED = re.compile(r"Finished Backup of VM (\d+)")
_FAILED = re.compile(r"ERROR: Backup of VM (\d+) failed\s*-?\s*(.*)")
_ARCHIVE = re.compile(r"creating vzdump archive '([^']+)'")
_SIZE = re.compile(r"archive file size: ([\d.]+)\s*([KMGT]?i?B)", re.I)


def parse_vzdump_log(lines: list) -> dict:
    """Per VM, from one vzdump task's log: ``{vmid: {ok, size, froze,
    archive, error}}``. A job over several VMs is ONE task, so its log is
    split at each `Starting Backup of VM` line. PVE's "GB" is GiB, measured:
    a `25.21GB` archive is 26G in `ls -h`, which decimal would put at 24."""
    out, vmid = {}, None
    for line in lines:
        m = _START.search(line)
        if m:
            vmid = int(m.group(1))
            out[vmid] = {"ok": None, "size": None, "froze": False,
                         "archive": "", "error": ""}
            continue
        m = _FAILED.search(line)
        if m:
            entry = out.setdefault(int(m.group(1)), {"size": None, "froze": False,
                                                     "archive": ""})
            entry.update(ok=False, error=m.group(2).strip() or line.strip())
            continue
        if vmid is None:
            continue
        entry = out[vmid]
        if _FINISHED.search(line) and int(_FINISHED.search(line).group(1)) == vmid:
            entry["ok"] = True if entry["ok"] is None else entry["ok"]
        elif _ARCHIVE.search(line):
            entry["archive"] = _ARCHIVE.search(line).group(1)
        elif _SIZE.search(line):
            num, unit = _SIZE.search(line).groups()
            entry["size"] = int(float(num) * _UNITS.get(unit.upper(), 1))
        elif "fs-freeze" in line and "issuing" in line:
            entry["froze"] = True
    return out


def image_jobs(now: float = None, client=None) -> list:
    """One row per imaged VM, one for the destination, one for the thin pools.

    Per-VM facts come from the vzdump TASK LOGS, because the backup listing
    is empty for an auditor token (measured, docs/VM_IMAGES.md section 6).
    So a VM row claims "the last run wrote this archive", never "the image
    is on disk now"; it says so, and the storage row's used-space check is
    what notices an image removed afterwards. Every read that fails is
    ``unknown`` (not the same as ok), and an unconfigured Proxmox is
    ``not_configured``, never ok.
    """
    now = now or time.time()
    if client is None:
        from modules.integrations.proxmox import ProxmoxIntegration
        client = ProxmoxIntegration()

    def row(unit, state, detail, **extra):
        # The images' remedy is on Proxmox, the operator's machine (C164): the
        # action names where to look, never a command run from here.
        if state in ("failing", "missing", "stale", "never", "will_not_fit"):
            extra.setdefault("action", {
                "label": ("Free space on the backup storage, or keep fewer images"
                          if state == "will_not_fit" else
                          "Read the backup task's log in Proxmox (Datacenter > Tasks, "
                          "vzdump) for this VM")})
        return {"unit": unit, "what": _IMAGES_WHAT, "state": state,
                "detail": detail, "max_age_minutes": IMAGE_MAX_AGE_MINUTES, **extra}

    missing = client.missing_settings()
    if missing:
        return [row("vm-images", "not_configured",
                    "the Proxmox integration is not configured (" + ", ".join(missing)
                    + "), so the nightly images are not watched -- not the same as ok")]
    try:
        vmids = client.vmids()
    except ValueError as exc:
        return [row("vm-images", "not_configured", str(exc))]
    if not vmids:
        return [row("vm-images", "not_configured", "proxmox_backup_vmids names no VM")]
    storage = client.storage

    # ── per VM, newest task first, reading logs until every VM is answered ──
    tasks = client.vzdump_tasks()
    outcome, log_errors = {}, []
    if tasks["ok"]:
        finished = sorted((t for t in (tasks["data"] or []) if t.get("endtime")),
                          key=lambda t: t.get("starttime") or 0, reverse=True)
        for task in finished[:IMAGE_TASK_LOGS]:
            if all(v in outcome for v in vmids):
                break
            if str(task.get("id") or "") not in ("",) + tuple(str(v) for v in vmids):
                continue
            logged = client.task_log(task["upid"])
            if not logged["ok"]:
                log_errors.append(logged["error"])
                continue
            for vmid, fact in parse_vzdump_log(logged["data"]).items():
                if vmid in vmids and vmid not in outcome:
                    outcome[vmid] = {**fact, "endtime": task["endtime"],
                                     "status": str(task.get("status", ""))}

    # A run in progress: a task the node lists with no end time yet.
    running = ([t for t in (tasks["data"] or []) if not t.get("endtime")]
               if tasks["ok"] else [])

    listing = client.backups()
    listed = {str(item.get("volid", "")).rsplit("/", 1)[-1]
              for item in (listing.get("data") or [])} if listing["ok"] else set()

    rows, newest_sizes = [], []
    for vmid in vmids:
        unit = f"vm-image:{vmid}"
        fact = outcome.get(vmid)
        if not tasks["ok"]:
            rows.append(row(unit, "unknown", f"vzdump tasks unreadable: {tasks['error']} "
                                             f"-- not the same as ok"))
            continue
        if fact is None:
            why = (f"; {W.counted(len(log_errors), 'task log')} unreadable ({log_errors[0]})"
                   if log_errors else "")
            state = "unknown" if log_errors else "never"
            rows.append(row(unit, state, f"no vzdump task in the last {IMAGE_TASK_LOGS} "
                                         f"mentions VM {vmid}{why}"))
            continue
        if fact.get("ok") is False:
            rows.append(row(unit, "failing",
                            f"latest vzdump run failed {_age(now, fact['endtime'])}: "
                            f"{fact['error']}"))
            continue
        if fact.get("size"):
            newest_sizes.append(fact["size"])
        archive = os.path.basename(fact.get("archive") or "")
        notes = [f"froze the filesystem: {'yes' if fact.get('froze') else 'NO (crash-consistent image)'}"]
        if fact.get("status", "").startswith("WARNINGS"):
            # Not a failure (the archive was written), and never silent.
            notes.append(f"its vzdump task finished with {fact['status']}")
        if listed and archive and archive not in listed:
            state = "missing"
            detail = (f"the last run wrote {archive} {_age(now, fact['endtime'])}, and the "
                      f"storage no longer lists it")
        elif now - fact["endtime"] > IMAGE_MAX_AGE_MINUTES * 60:
            state = "stale"
            detail = (f"last successful run {_age(now, fact['endtime'])} "
                      f"({_gib(fact.get('size'))}); nothing failed, and nothing has "
                      f"succeeded since")
        else:
            state = "ok"
            detail = f"last run {_age(now, fact['endtime'])} wrote {_gib(fact.get('size'))}"
        if not listed:
            notes.append("from the task log; this token cannot list the images themselves")
        rows.append(row(unit, state, "; ".join([detail] + notes),
                        last_success=fact["endtime"]))

    # ── the destination ─────────────────────────────────────────────────────
    unit = f"vm-images-storage:{storage}"
    st = client.storage_status()
    if not st["ok"]:
        rows.append(row(unit, "unknown", f"storage status unreadable: {st['error']} -- not the same as ok"))
    elif not (st["data"] or {}).get("active"):
        rows.append(row(unit, "inactive",
                        f"{storage} is not active: not mounted, or disabled. Tonight's "
                        f"job will fail (is_mountpoint refusing is this state, made visible)"))
    elif not newest_sizes:
        rows.append(row(unit, "unsized",
                        f"{_gib(st['data'].get('avail'))} free, and no archive size yet "
                        f"to size the next run against"))
    elif running:
        # vzdump writes each image BEFORE pruning the one it replaces, so in
        # the middle of a run free space is low by design: measured
        # 2026-10-01, 26.2 GiB read at 08:41 UTC between VM 100's write and its
        # prune, 48.7 GiB at the run's end. Judged when the run ends (C288).
        first = min(running, key=lambda t: t.get("starttime") or now)
        rows.append(row(unit, "backup_running",
                        f"a backup is running (started {_age(now, first.get('starttime') or now)}): "
                        f"{_gib(st['data'].get('avail'))} free now, below what the next run starts "
                        f"with, because vzdump writes each image before pruning the one it "
                        f"replaces; free space is judged once the run ends"))
    else:
        avail = st["data"].get("avail") or 0
        used = st["data"].get("used")
        largest, total = max(newest_sizes), sum(newest_sizes)
        need = largest * FIT_FACTOR
        if used is not None and used < PRESENT_FRACTION * total:
            rows.append(row(unit, "images_missing",
                            f"the storage holds {_gib(used)}, less than the newest images "
                            f"alone add up to ({_gib(total)}): an image was removed after "
                            f"it was written"))
        elif avail < need:
            rows.append(row(unit, "will_not_fit",
                            f"{_gib(avail)} free < {_gib(need)} ({FIT_FACTOR} x the largest "
                            f"image, {_gib(largest)}). vzdump writes before it prunes, so the "
                            f"next run will not fit beside the kept images"))
        else:
            rows.append(row(unit, "ok", f"{_gib(avail)} free; the largest image "
                                        f"({_gib(largest)}) fits with {_gib(avail - need)} to spare"))

    # ── the thin pools on the node ─────────────────────────────────────────
    pools = client.thin_pools()
    if not pools["ok"]:
        rows.append(row("thin-pools", "unknown", f"LVM-thin pools unreadable: {pools['error']} "
                                                 f"-- not the same as ok"))
    elif not pools["data"]:
        rows.append(row("thin-pools", "unknown",
                        "the node reports no LVM-thin pool, and the destination is "
                        "expected to be on one (docs/VM_IMAGES.md)"))
    else:
        parts, filling = [], []
        for pool in pools["data"]:
            name = f"{pool.get('vg', '?')}/{pool.get('lv', '?')}"
            data = _fraction(pool.get("used"), pool.get("lv_size"))
            meta = _fraction(pool.get("metadata_used"), pool.get("metadata_size"))
            shown = (f"{name} data {'?' if data is None else f'{data:.0%}'}, "
                     f"metadata {'?' if meta is None else f'{meta:.0%}'}")
            parts.append(shown)
            if (data or 0) >= POOL_WARN_FRACTION or (meta or 0) >= POOL_WARN_FRACTION:
                filling.append(shown)
            elif data is None or meta is None:
                filling.append(shown + " (unreadable figure)")
        rows.append(row("thin-pools", "pool_filling" if filling else "ok",
                        ("; ".join(filling) + f" (warn at {POOL_WARN_FRACTION:.0%})")
                        if filling else "; ".join(parts)))

    rows += zfs_rows(client.zfs_pools())
    # The TLS fact belongs to the rows it concerns (the operator, 2026-09-26):
    # printed as a warning above the headline, on every run, it was correct
    # and it was noise, and it pushed the summary line off the top.
    if getattr(client, "verify_tls", True) is False:
        for r in rows:
            r["detail"] += "; TLS not verified (proxmox_verify_tls is off)"
    return rows


# ---------------------------------------------------------------------------
# Settings a guard depends on (register C28)
# ---------------------------------------------------------------------------
#
# After the 2026-09-23 settings erasure nothing re-established which settings
# were LOAD-BEARING. Each empty one was found by the failure it caused:
# the lab host's during r6's persistence, oxidized_url during the freshness work,
# the lab sync's script during a credential exposure (B15). One finding, found four
# times. `discover_empty_default_guards()` had derived the class from the code
# all along, and was called only by tests: it answered "which settings gate a
# guard", and nothing ever asked "are they set HERE". These rows ask.

_SETTINGS_WHAT = ("a setting a guard depends on; empty, the guard refuses with "
                  "'not configured', which reads like a check that ran")

_guard_map_cache = None


def _guard_settings() -> dict:
    """``{key: [where, ...]}``: discovered from the code, plus the recorded list.

    Cached per process: it parses the code, and the code does not change under
    a running app.
    """
    global _guard_map_cache
    if _guard_map_cache is None:
        from modules.settings_schema import (GUARD_GATING_EMPTY_DEFAULTS,
                                             discover_empty_default_guards)
        found = dict(discover_empty_default_guards())
        for key in GUARD_GATING_EMPTY_DEFAULTS:
            found.setdefault(key, ["recorded by hand in "
                                   "settings_schema.GUARD_GATING_EMPTY_DEFAULTS"])
        _guard_map_cache = found
    return _guard_map_cache


def settings_rows(guards: dict = None, load=None) -> list:
    """One row per guard-gating setting: ``ok`` when set, ``unset_guard`` when
    empty. An unreadable settings file is ONE ``unknown`` row, never a set of
    "empty" rows: every key would read as empty, and the loudest possible
    answer would be the wrong one. A scan that finds no such settings is
    ``unknown`` too, since that is a scan that could not run."""
    from modules.config import SettingsUnreadable, load_user_settings
    from modules.settings_schema import DEFAULTS

    def row(unit, state, detail, action=None):
        return {"unit": unit, "what": _SETTINGS_WHAT, "state": state,
                "detail": detail, "max_age_minutes": 0,
                **({"action": action} if action else {})}

    guards = _guard_settings() if guards is None else guards
    if not guards:
        return [row("settings", "unknown",
                    "the scan found no guard-gating settings; that is a scan "
                    "that could not run, not a clean result")]
    try:
        stored = (load or load_user_settings)()
    except SettingsUnreadable as exc:
        return [row("settings", "unknown",
                    f"user_settings.json could not be read ({exc}); whether "
                    "any guard's setting is empty is unknown")]
    # C31: "nothing to set here" is a DECISION, and reported as one, with who
    # and when; "somebody forgot" stays `unset_guard`. The two used to share
    # a state, so a dead consumer and an erased setting looked the same.
    declared = stored.get("settings_not_applicable") or {}
    out = []
    for key in sorted(guards):
        value = stored.get(key, DEFAULTS.get(key, ""))
        where = "; ".join(guards[key])
        decl = declared.get(key)
        said = (f"declared NOT APPLICABLE by {decl.get('by', '?')} at "
                f"{decl.get('at', '?')}: {decl.get('reason', '')}") if decl else ""
        if value in ("", None, [], {}):
            if decl:
                out.append(row(f"setting:{key}", "not_applicable",
                               f"{said}. It gates {where}, which nothing on this "
                               "host uses"))
            else:
                out.append(row(f"setting:{key}", "unset_guard",
                               f"EMPTY. It gates {where}, which will refuse and say "
                               "'not configured' until it is set",
                               {"label": f"Set {key} in Settings, or record on the host that "
                                         "nothing here uses it (a decision with who, when "
                                         "and why)",
                                "command": f"nmas-setting-not-applicable {key} --reason "
                                           "'<why>'"}))
        elif decl:
            out.append(row(f"setting:{key}", "contradiction",
                           f"SET, and also {said}. One of the two is wrong",
                           {"label": f"Clear {key} in Settings, or withdraw the declaration "
                                     "that nothing uses it",
                            "command": f"nmas-setting-not-applicable {key} --withdraw"}))
        else:
            out.append(row(f"setting:{key}", "ok", "set"))
    return out


# ---------------------------------------------------------------------------
# Credential rotations whose boot file is not known SAFE (register B15)
# ---------------------------------------------------------------------------

_ROTATION_WHAT = ("a device's credential rotation; until a persist reads SAFE, "
                  "a reboot or redeploy may bring back the previous password (B15)")
#: An adoption's staged password (C366): the tool's account added, nothing rotated.
_ADOPTION_WHAT = ("a device's adoption, which adds the tool's own account; until the staged "
                  "password is recorded, the tool holds no credential the device may hold")
#: A row whose newest record is the device's own save (C362): no rotation is claimed.
_SAVE_WHAT = ("a device's saved configuration; until its startup config carries the "
              "credential its running config holds, a reload boots without it")


def _what_of(state: str) -> str:
    from modules.nsot import credential_rotation as cr
    return _SAVE_WHAT if state in cr.SAVE_STATES else _ROTATION_WHAT


def known_devices() -> tuple:
    """``(names, reason)``: every device NMAS knows, lower-cased, from each
    list's INVENTORY and each list's MANIFEST (a device mid-onboarding is in
    the manifest and not yet the inventory, and has not left). *reason* is
    non-empty when the set could not be established, and an empty set is such
    a case: "no device anywhere" is far likelier an unread store than a fleet
    that has all left, and must never be read as "every device departed"."""
    import os

    from modules import device as _device
    from modules.config import list_data_path
    from modules.nsot import manifest as _m

    names, problems = set(), []
    try:
        lists = _device.get_device_lists()
    except Exception as exc:                   # noqa: BLE001
        return set(), f"the device lists could not be read ({type(exc).__name__})"
    for lst in lists:
        base = list_data_path(lst.get("name", ""))
        csv = os.path.join(base, "devices.csv")
        try:
            for d in _device.load_saved_devices(csv) if os.path.exists(csv) else []:
                if d.get("hostname"):
                    names.add(d["hostname"].lower())
        except Exception as exc:               # noqa: BLE001
            problems.append(f"{lst.get('name')}: inventory ({type(exc).__name__})")
        repo = os.path.join(base, "config_repo")
        if os.path.isdir(repo):
            try:
                for entry in (_m.load(repo).get("devices") or {}).values():
                    if entry.get("name"):
                        names.add(entry["name"].lower())
            except Exception as exc:           # noqa: BLE001
                problems.append(f"{lst.get('name')}: manifest ({type(exc).__name__})")
    if problems:
        return names, "could not read " + "; ".join(problems)
    if not names:
        return names, "no device is known in any list, so none can be called departed"
    return names, ""


def _persist_action(device: str) -> dict:
    """The ONE action for a device whose running config holds the only working credential
    (C541): its own save, Persist on its Device page (`open`, drawn as the button), or the same
    save from the host."""
    return {"label": f"Persist {device} now: Persist… on its Device page saves the running "
                     "config to startup and reads it back (or on the host, with the device's "
                     "own list)",
            "command": f"nmas-persist-native {device} --list <its list>",
            "open": "persist", "device": device}


def _verify_action(device: str) -> dict:
    """The ONE action for a device still being onboarded whose rotation is recorded and not
    saved (C1214): Verify…, which changes the password again, saves it and reads it back. A
    persist works from an inventory row, which this device gets only when Verify finishes."""
    return {"label": f"Press Verify… on {device}'s page again: it finishes the onboarding, "
                     "saving the password on the device and reading it back"}


def _held_devices() -> set:
    """Every device an operation holds now, in any list, lower-cased (a READ).

    Unreadable holds (C988) are an empty set, deliberately: the set only HIDES rows (a
    rotation's "persistence not attempted" while its own hold is between rotate and
    persist), so an empty one shows more rows, every one true, and hides none."""
    from modules.nsot import device_ops
    try:
        return {(h.get("device") or "").lower() for h in device_ops.held_anywhere()}
    except Exception as exc:                          # noqa: BLE001
        log.warning("job health: the device holds could not be read (%s); no rotation row "
                    "is held back for a hold", exc)
        return set()


def rotation_rows(records: list = None, known: tuple = None, held: set = None,
                  cuts: dict = None) -> list:
    """One row per device with a recorded rotation, from its LATEST record.

    s1's rotation of an exposed credential left its boot file holding that
    credential, and the only report was a terminal message that is gone. So a
    device stays in front of an operator until a later persist is recorded
    reaching SAFE (Persist on the Device page, `nmas-persist-native` or
    `nmas-persist-credential` records one).

    **Derived from the audit AND from where the device is known** (C54, the
    operator's, 2026-09-27). The audit is append-only, so a device that left
    kept its row for ever: `rotation:bp-ztp-a` read `ok` about a device
    destroyed a day earlier, and one whose last record was NOT safe would
    have read `not_safe_to_reboot` for ever, uncleared by anything. A device
    in no list's inventory or manifest is `departed`, its last record named
    as history. When the known set cannot be established, no row is called
    departed (the verdict stands, and the reason is said).

    **A new device of a retired name inherits none of it** (C1476): a record made at or
    before its name's cut is an earlier device's and is left out
    (`credential_rotation.without_earlier_devices`; *cuts* its own).

    **Each network's device is its own** (C910): where two networks' records name one
    device, each gets its row, `rotation:<device> in <network>`, from its own records."""
    from modules.nsot import credential_rotation as cr

    records = cr.rotation_records_as_known() if records is None else records
    names, why_not = known_devices() if known is None else known
    records = cr.without_earlier_devices(records, names, cuts)
    # The newest row per device, except that a save which could not be judged
    # (`SAVE_UNVERIFIED`) says nothing of the device and so keeps the last answer: a failed
    # read keeps the last good value. Alone, it is the row (unknown).
    # C910: one record file serves every network, so where two networks' records name one
    # device, its latest record is chosen within its own network, and a save there clears
    # nothing here. A row naming no network (written before C361) is about every network's
    # device of its name, as it always was; a name only one network's records hold keeps one
    # row and its unit.
    from modules.config import list_slug
    nets = {}
    for rec in records:
        if rec.get("device") and rec.get("list"):
            nets.setdefault(rec["device"], set()).add(list_slug(rec["list"]))
    latest, judged = {}, {}
    for rec in records:
        device = rec.get("device")
        if not device:
            continue
        if len(nets.get(device, ())) < 2:
            keys = [("", device)]
        elif rec.get("list"):
            keys = [(list_slug(rec["list"]), device)]
        else:
            keys = [(net, device) for net in nets[device]]
        for key in keys:
            latest[key] = rec
            if rec.get("state") != cr.SAVE_UNVERIFIED:
                judged[key] = rec
    latest.update(judged)
    # C542: a device an operation holds now is mid-rotation, and "persistence not attempted" is
    # the moment between rotate and persist under ONE hold, not a state left behind; that row
    # waits for the hold's release, whose announcement re-reads job health at once (C539).
    held = _held_devices() if held is None else {d.lower() for d in held}
    rows = []
    for (net, device), rec in sorted(latest.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        unit = f"rotation:{device}" + (f" in {net}" if net else "")
        state, stage, at = rec.get("state", ""), rec.get("failed_stage", ""), rec.get("at", "")
        if state == cr.ROTATED_PENDING_PERSIST and device.lower() in held:
            continue
        if not why_not and device.lower() not in names:
            unsafe = state not in (cr.ROTATED_PERSISTED, cr.SAVE_PERSISTED, cr.REVERTED,
                                   cr.NOT_STARTED)
            rows.append({"unit": unit, "what": _what_of(state),
                         "device": device, "state": "departed", "max_age_minutes": 0,
                         "detail": (f"{device} is in no list's inventory or manifest: it has "
                                    f"left management. Its last rotation record ({state} at "
                                    f"{at}) is history, not a claim about a managed device"
                                    + ("; that record was NOT safe to reboot, so if the device "
                                       "still exists somewhere, nothing here manages it"
                                       if unsafe else ""))})
            continue
        act = None
        if state == cr.ROTATED_PERSISTED:
            st, detail = "ok", f"persisted and read SAFE at {at}"
        elif state == cr.SAVE_PERSISTED:
            st, detail = "ok", (f"saved on the device and read SAFE at {at}: the startup "
                                "config carries the running credential")
        elif state in (cr.SAVE_NOT_PERSISTED, cr.SAVE_UNVERIFIED):
            # The device's own save (C362): its words claim no rotation.
            again = ("press Verify… on its page again" if rec.get("pending") else
                     f"persist it again (Persist… on its page, or nmas-persist-native "
                     f"{device} --list <list>)")
            st, detail = (("not_safe_to_reboot",
                           f"at {at} a save read the startup config back WITHOUT a credential "
                           f"line the running config holds: the running config holds the only "
                           f"copy. Do not reload it; {again}")
                          if state == cr.SAVE_NOT_PERSISTED else
                          ("unknown",
                           f"a save at {at} could not run or be read back, and no earlier "
                           f"record says whether the startup config carries the running "
                           f"credential. {again[0].upper()}{again[1:]}"))
            act = _verify_action(device) if rec.get("pending") else _persist_action(device)
        elif state in (cr.REVERTED, cr.NOT_STARTED):
            st, detail = "ok", f"unchanged: the last rotation ended {state} at {at}"
        elif state == cr.ROTATED_UNVERIFIED:
            # P.6 M4: the DEVICE's own startup config. Since C663 that save is the whole
            # persistence, so an older record naming another stage has the same remedy.
            st, detail = ("not_safe_to_reboot",
                          f"at {at} the device's startup config was not shown to carry the "
                          f"rotated credential (persistence failed at "
                          f"{stage or 'device_startup_config'}): its running config holds the "
                          f"only working one. Do not reload it; run nmas-persist-native "
                          f"{device} --list <list>")
            act = _persist_action(device)
        elif state == cr.ROTATED_NOT_RECORDED:
            st, detail = ("not_recorded",
                          f"rotated at {at} but NOT RECORDED: the device accepts only the "
                          "new password and the tool may hold the old one. Do not rotate "
                          "again or reboot; record it from the kept staging copy")
            act = {"label": "Ask the device which credential it holds and record the kept "
                            "staging copy if it does; do not rotate again or reboot until then",
                   "command": f"nmas-rotation-recover {device} --list <its list>"}
        elif state == cr.STAGED_NEVER_APPLIED:
            st, detail = "ok", (f"at {at} the device refused the staged credential and "
                                "accepted the recorded one: the rotation never landed")
        elif state == cr.NOTHING_STAGED:
            st, detail = "ok", f"at {at} nothing was staged: nothing to recover"
        elif state == cr.NEITHER_ACCEPTED:
            st, detail = ("neither_accepted",
                          f"at {at} the device refused BOTH the staged credential and the "
                          "recorded one: it may be locked out; recover on the console (no "
                          "Mercury operation recovers it yet)")
            act = {"label": "Recover the device on its console, with the emergency access backup"}
        elif state == cr.RECOVERY_INCONCLUSIVE:
            st, detail = "unknown", (f"a recovery at {at} could not settle it; the staged "
                                     "file is kept. Run it again when the device answers")
            act = {"label": "Run the recovery again when the device answers",
                   "command": f"nmas-rotation-recover {device} --list <its list>"}
        elif state == cr.ROTATED_PENDING_PERSIST:
            # C541: the most dangerous state, named with its risk and the device's OWN save.
            st, detail = ("not_safe_to_reboot",
                          f"rotated at {at}; persistence NOT ATTEMPTED: {device} runs the new "
                          f"credential and its startup config still holds the old one, so a "
                          f"reload would boot the old credential. "
                          + ("Verify finishes it" if rec.get("pending") else "Persist it now"))
            act = _verify_action(device) if rec.get("pending") else _persist_action(device)
        elif state == cr.REVERT_FAILED:
            st, detail = "revert_failed", (f"the new credential did not verify and the "
                                           f"revert failed at {at}: the device may be "
                                           "locked out; recover on the console (no Mercury "
                                           "operation recovers it yet)")
            act = {"label": "Recover the device on its console, with the emergency access backup"}
        else:
            st, detail = "unknown", f"last recorded state {state or '(none)'} at {at}"
        rows.append({"unit": unit, "what": _what_of(state),
                     "device": device, "state": st, "max_age_minutes": 0,
                     **({"action": act} if act else {}),
                     "detail": detail + (f" (whether it has left management is unknown: "
                                         f"{why_not})" if why_not and names else "")})
    return rows


def staged_rotation_rows(lists=None, holder=None) -> list:
    """A credential a rotation STAGED and never cleared (the rotate screen's
    fourth failure mode, 2026-09-29). The password is staged before the push,
    so a process that dies between the push and the record leaves the device on
    a password the inventory does not hold, and the staged file its only copy.
    Nothing read that file. A device someone holds right now is mid-rotation,
    and is left to the in-flight panel."""
    import os

    from modules.config import list_data_path
    from modules.device import get_device_lists
    from modules.nsot import credential_rotation as cr
    from modules.nsot import device_ops

    holder = holder or device_ops.holder
    rows = []
    try:
        entries = get_device_lists() if lists is None else lists
    except Exception as exc:                          # noqa: BLE001
        return [{"unit": "rotation-staged", "what": _ROTATION_WHAT, "state": "unknown",
                 "max_age_minutes": 0,
                 "detail": f"the device lists could not be read ({exc})"}]
    from modules.nsot import adopt as _adopt

    for item in entries:
        repo = os.path.join(list_data_path(item["name"]), "config_repo")
        for s in cr.staged_devices(repo):
            try:
                if holder(item["name"], s["device"]):
                    continue
            except OSError as exc:
                # Unreadable (C988): the row is shown, true either way; the hold only hides it.
                log.warning("job health: %s's hold could not be read (%s); its staged "
                            "rotation row is shown", s["device"], exc)
            since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s["since"]))
            # AN ADOPTION'S staged password names ITS recovery: the rotation's
            # works from an inventory row, which a device being adopted lacks,
            # so naming it would send a person to a command that stops.
            if _adopt.is_adoption_staged(repo, s["device"]):
                rows.append({
                    "unit": f"rotation-staged:{item['name']}/{s['device']}",
                    "what": _ADOPTION_WHAT, "device": s["device"], "list": item["name"],
                    "state": "adoption_not_recorded", "max_age_minutes": 0,
                    "detail": (f"an adoption of {s['device']} staged a password for the "
                               f"tool's own account at {since} and never cleared it: the "
                               "device may hold that account while the tool holds no "
                               "credential for it, and the staged file is its only copy"),
                    "action": {"label": "Ask the device whether it holds the tool's account "
                                        "with the staged password, and record it if it does",
                               "command": f"nmas-adopt-recover {s['device']} "
                                          f"--list {item['name']}"}})
                continue
            # A PENDING ONBOARDING'S bootstrap credential (C1159): onboarding stages it
            # in this store at Create, and it is expected until Verify or Abandon clears
            # it. Read as a rotation, it raised a CRITICAL telling the person not to
            # reboot, for the whole of the boot the onboarding needs. Measured, never
            # guessed: the manifest has the device pending and the staged value is the
            # one the store holds for it (`onboard.pending_bootstrap_staged`).
            from modules.nsot import onboard as _onboard

            boot = _onboard.pending_bootstrap_staged(repo, s["device"])
            if boot:
                said = (f"{s['device']}'s onboarding (created {boot['onboarded_at']}) holds "
                        f"its one-time bootstrap credential, staged at {since}, the one "
                        f"the store holds for {boot['key']}: expected until Verify or "
                        "Abandon clears it")
                rows.append({
                    "unit": f"onboarding-staged:{item['name']}/{s['device']}",
                    "what": "a pending onboarding's one-time bootstrap credential",
                    "device": s["device"], "list": item["name"],
                    "state": "onboarding_staged", "max_age_minutes": 0,
                    "headline": said, "detail": said})
                continue
            rows.append({
                "unit": f"rotation-staged:{item['name']}/{s['device']}", "what": _ROTATION_WHAT,
                "device": s["device"], "list": item["name"], "state": "not_recorded",
                "max_age_minutes": 0,
                "detail": (f"a rotation of {s['device']} staged a new password at {since} and "
                           "never cleared it: the device may hold it while the tool holds the "
                           "old one, and the staged file is its only copy. Do not rotate again "
                           "or reboot until it is settled"),
                "action": {"label": "Ask the device which credential it holds, and record the "
                                    "staged one if it does",
                           "command": f"nmas-rotation-recover {s['device']} "
                                      f"--list {item['name']}"}})
    return rows


#: A declared not-applicable setting is a recorded decision, not a fault. It
#: is still counted in the headline, so it cannot vanish from view.
#: `settling`: a change not yet taken up where it is being taken up (the
#: generated Prometheus targets, C232), dated with when to ask again. Nothing
#: for a person to do; the next read says whether it settled or differs.
#: `backup_running`: the backup storage is not judged mid-run (C288).
OK_STATES = ("ok", "not_applicable", "departed", "settling", "backup_running")


def ztp_responder_rows(run=None, get=None) -> list:
    """The ZTP responder (P.6): listening, and not failing. None while ZTP is
    not configured.

    A responder that cannot serve does not delay an onboarding, it FAILS one:
    M4 measured IOS-XE 17.6 AutoInstall giving up after about 2.5 minutes and
    nine requests, and the device then needs a reload. So its failures are a
    row of their own. The socket is systemd's (it starts the service on the
    first request), and the service's journal carries `handler FAILED` for
    every request a handler could not finish."""
    from modules.settings_schema import get_setting

    run = run or _run
    get = get or get_setting
    if not (get("kea_ztp_fragment", "") or "").strip():
        return []
    row = {"unit": "nmas-ztp-responder", "max_age_minutes": 0,
           "what": "the ZTP responder is listening and not failing (a device's "
                   "AutoInstall gives up after about 2.5 minutes)"}
    rc, out = run(["systemctl", "show", "nmas-ztp-responder.socket", "-p", "LoadState",
                   "-p", "ActiveState", "-p", "Listen"])
    props = dict(l.split("=", 1) for l in out.splitlines() if "=" in l) if rc == 0 else {}
    if not props:
        return [{**row, "state": "unknown",
                 "detail": "systemctl could not be asked -- not the same as ok"}]
    if props.get("LoadState") == "not-found":
        return [{**row, "state": "not_installed",
                 "detail": "nmas-ztp-responder.socket is not installed (docs/DEPLOY_LINUX.md)",
                 "action": {"label": "Install and enable the socket on the host",
                            "reference": "docs/DEPLOY_LINUX.md"}}]
    if props.get("ActiveState") != "active":
        return [{**row, "state": "socket_down",
                 "detail": f"the socket is {props.get('ActiveState') or '?'}: nothing answers udp/69",
                 "action": {"label": "Start the socket on the host",
                            "command": "sudo systemctl start nmas-ztp-responder.socket"}}]
    ok, lines = _journal("nmas-ztp-responder.service", run)
    if not ok:
        return [{**row, "state": "unknown",
                 "detail": "the responder's journal could not be read -- not the same as ok"}]
    starts = [i for i, (_t, text) in enumerate(lines) if "serving ZTP bootstrap configs" in text]
    since = lines[starts[-1] + 1:] if starts else []
    failed = [t for t, text in since
              if "handler FAILED" in text or "Exception in thread" in text]
    listen = props.get("Listen", "")
    if failed:
        return [{**row, "state": "failing",
                 "detail": (f"{W.counted(len(failed), 'request')} the handler could not finish since the "
                            f"responder last started, the latest at "
                            f"{_iso(failed[-1])}. "
                            "A device that asked then has probably given up and needs a reload"),
                 "action": {"label": "Read the responder's own output on the host",
                            "command": "journalctl -u nmas-ztp-responder.service -n 50 "
                                       "--no-pager"}}]
    return [{**row, "state": "ok",
             "detail": (f"listening on {listen}; " + (
                 "no handler failures since it last started" if starts else
                 "not started yet (systemd starts it on the first request)"))}]


#: An unreadable device becomes a WARNING once it has been unreadable this
#: long: three hourly runs in a row (the first, and two retries). At 06:03 on
#: 2026-10-01 seven devices were unreadable for one run and read at the next;
#: a run or two is weather, three is a device to look at.
UNREAD_PERSISTS_S = 2 * 3600


def startup_rows(read=None, now: float = None) -> list:
    """C53, from the hourly job's file (never a device session per request).

    One row per device whose startup config does NOT carry the credential
    NMAS holds, or could not be asked; one summary row when every device
    carries it, naming the count so a zero cannot pose as coverage. Nothing
    when the job has never run: its own unit row says that."""
    from modules.config import script_command
    from modules.nsot import startup_check

    now = time.time() if now is None else now
    what = "the device's startup config carries the credential Mercury holds"
    try:
        res = (read or startup_check.read_results)()
    except Exception as exc:                          # noqa: BLE001
        return [{"unit": "startup-check", "what": what, "state": "unknown",
                 "max_age_minutes": 0,
                 "detail": f"data/startup_check.json is unreadable: {exc} -- not the same as ok"}]
    if not res:
        return []
    at = res.get("at") or 0
    when = _iso(at)
    devices = res.get("devices") or []
    if now - at > 3 * 3600:
        return [{"unit": "startup-check", "what": what, "state": "stale",
                 "max_age_minutes": 0,
                 "detail": f"last checked {when}; stale after 3 h"}]
    if not devices:
        # "0 of 0 boot the right credential" is a vacuous pass: a job that
        # found no device has checked nothing.
        return [{"unit": "startup-check", "what": what, "state": "unknown",
                 "max_age_minutes": 0,
                 "detail": f"the last run (at {when}) found NO devices to check"}]
    rows = []
    # C1476's member (10): a device the run checked at or before its name's cut (retired, an
    # abandoned onboarding, or before the current device's Create) was an earlier device:
    # no row of it, until the next run reads the device holding the name now.
    from modules.nsot import retire
    cuts = {}
    devices = [d for d in devices if not retire.of_an_earlier_device(
        d.get("device") or "", at, d.get("list") or "", cuts)]
    if not devices:
        return [{"unit": "startup-check", "what": what, "state": "unknown",
                 "max_age_minutes": 0,
                 "detail": (f"the last run (at {when}) checked only devices that have since "
                            "left management or passed their name on; the next run reads "
                            "the devices holding the names now")}]
    # A device the run could not READ is not a device that would boot the
    # wrong credential (the operator, 2026-10-01: at 06:03 seven slow reads
    # drew as Critical). They are ONE row naming them, with since when and what
    # to do; quiet for a run or two, a warning once it persists.
    unread = [d for d in devices if d.get("state") not in ("persisted", "not_persisted")]
    if unread:
        # A device the reachability reader saw go silent was booting, not
        # broken (the operator, 2026-10-01): said beside the check's reason.
        from modules.readers.reachability import outage_words
        booting = {d.get("device"): outage_words(d.get("device"), at) for d in unread}
        first = min((d.get("since") or at) for d in unread)
        persisting = at - first >= UNREAD_PERSISTS_S
        names = ", ".join(d.get("device", "?") for d in unread)
        nxt = _iso(at + 3600)
        rows.append({
            "unit": "startup-check:unread", "what": what,
            "state": "unread_persisting" if persisting else "unread",
            "headline": (f"The startup check has not read {names} since "
                         f"{_iso(first)}" if persisting else
                         f"The startup check could not read {len(unread)} of "
                         f"{W.counted(len(devices), 'device')} this hour: {names}"),
            "devices": [d.get("device") for d in unread], "since": first,
            "max_age_minutes": 0,
            "action": ({"label": "Check that each answers SSH from the host (its Device page "
                                 "shows whether it is answering), then run the check by hand",
                        "command": script_command("nmas-startup-check")} if persisting else
                       {"label": f"Wait for the next run (about {nxt}), which reads them "
                                 "again. If a device stays unreadable, check that it answers "
                                 "(its Device page)"}),
            "detail": "; ".join(
                f"{d.get('device')}: "
                + (f"{booting[d.get('device')]}; the check said: "
                   if booting[d.get("device")] else "")
                + f"{startup_check.brief(d.get('detail'))} (since "
                f"{_iso(d.get('since') or at)})"
                for d in unread) + f" (checked {when}). Not the same as a startup config "
                                   "that does not carry the credential: that is its own row."})
    for d in devices:
        if d.get("state") != "not_persisted":
            continue
        state = "not_safe_to_reboot"
        rows.append({"unit": f"startup:{d.get('list')}/{d.get('device')}", "what": what,
                     "device": d.get("device"), "list": d.get("list"), "state": state,
                     "since": d.get("since"),
                     **({"action": {"label": "Persist the running credential on the device "
                                             "before anything reloads it: Persist… on its "
                                             "Device page, or on the host",
                                    "command": f"nmas-persist-native {d.get('device')} "
                                               f"--list {d.get('list')}"}}
                        if state == "not_safe_to_reboot" else {}), "max_age_minutes": 0,
                     "detail": f"{d.get('detail', '')} (checked {when})"
                               + ("; a reload would boot a credential Mercury does not hold: "
                                  f"run nmas-persist-native {d.get('device')} --list {d.get('list')}"
                                  if state == "not_safe_to_reboot" else "")})
    if not rows:
        rows.append({"unit": "startup-check", "what": what, "state": "ok",
                     "max_age_minutes": 0,
                     "detail": f"{len(devices)} of {W.counted(len(devices), 'device')} boot the "
                               f"credential Mercury holds (checked {when})"})
    return rows


#: C2032 (the operator, 2026-10-28: one break-glass row, "a Warning, Critical only past the
#: deadline"): how long after the first rotation it misses the emergency access backup is
#: behind (a warning) before it is out of date (danger). A day: one working day for a person
#: to export it again, every rotation of that day in the same row. A decision taken under the
#: Phase 7 mode (docs/STANDING_APPROVAL_LOG.md), not a measurement: no rate of exports exists.
BREAKGLASS_BEHIND_HOURS = 24


def breakglass_export_href(list_name: str) -> str:
    """Where an emergency access backup row's action opens: Credentials with *list_name*'s
    export opened in place (`routes.v2.credentials`, ``open=export``), so the row's button
    opens the export, never the first device it names (the browser walk of 2027-01-01: "Open"
    and a router's name)."""
    from urllib.parse import urlencode

    return "/v2/credentials?" + urlencode({"list": list_name, "open": "export"})


def _iso_epoch(text: str):
    """The epoch of an ISO UTC instant (`_iso`'s shape, or with an offset), None when it is
    not one."""
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _not_answering() -> dict:
    """``{list: {hostname, ...}}``: the devices the reachability reader's stored value holds
    as not answering (`reader_job.read_cached`, stored data only, never a probe). ``{}`` when
    the value cannot be read (logged): an unread reachability escalates nothing."""
    from modules import reader_job

    try:
        got = reader_job.read_cached("reachability")
        good = ((got.get("doc") or {}).get("last_good") or {}) if got.get("state") == "ok" else {}
        out = {}
        for d in ((good.get("value") or {}).get("devices") or {}).values():
            if not d.get("answering") and d.get("hostname"):
                out.setdefault(d.get("list") or "", set()).add(d["hostname"])
        return out
    except Exception as exc:                          # noqa: BLE001 (escalates nothing, said)
        log.warning("breakglass rows: the reachability value could not be read: %s", exc)
        return {}


def breakglass_rows(exports=None, current=None, intact=None, drills=None,
                    all_exports=None, now=None, unreachable=None, current_enable=None) -> list:
    """C182: does the emergency access backup hold the credential NMAS holds NOW?

    The record lives off the host, so this compares the newest EXPORT this
    host logged (digests only) with the credentials held now, per list. A
    rotation since the export makes that device's entry stale, and this row
    says so until the record is exported again. It claims what was exported
    FROM THIS HOST; a record replaced elsewhere is not visible here, and a
    person checks one by hand with `nmas-breakglass verify <record> --against`.
    Nothing when no list holds a device (nothing to recover)."""
    import modules.breakglass as bg
    from modules.config import DATA_DIR, script_command

    what = "the emergency access backup holds each device's current credential"
    # Written to RAM (/dev/shm, tmpfs on the host), never beside data/key.key:
    # the person copies it off the host and removes it, so one record exists.
    export_cmd = script_command("nmas-breakglass", "export", "--list", "<list>",
                                "--out", "/dev/shm/nmas-breakglass.bg")
    try:
        if current is None:
            # C336: the enable secrets' digests with the logins', from one read of each list.
            current, current_enable = _current_credential_digests()
        exports = bg.last_exports(DATA_DIR) if exports is None else exports
        intact = bg.intact_verdicts(DATA_DIR) if intact is None else intact
        drills = bg.drills(DATA_DIR) if drills is None else drills
        all_exports = bg.all_exports(DATA_DIR) if all_exports is None else all_exports
    except Exception as exc:                          # noqa: BLE001
        return [{"unit": "breakglass", "what": what, "state": "unknown", "max_age_minutes": 0,
                 "detail": f"could not be checked: {type(exc).__name__}: {exc}"}]
    current = {ln: d for ln, d in current.items() if d}
    if not current:
        return []
    if exports.get("state") == "unreadable":
        return [{"unit": "breakglass", "what": what, "state": "unknown", "max_age_minutes": 0,
                 "detail": f"{bg.EXPORT_LOG} is unreadable ({exports.get('error')}); not the "
                           "same as current"}]
    rows = []
    now = time.time() if now is None else now
    rotated_at = None                                 # read once, when a device is stale
    for list_name, now_digests in sorted(current.items()):
        # THE OFFLINE DRILL (board 7, D): a row only once overdue (every DRILL_DAYS days); the
        # Credentials page carries the quiet reminder before.
        due = bg.drill_due(list_name, all_exports.get("rows") or [], drills.get("rows") or [], now)
        if due["state"] == "overdue":
            since = (time.strftime("%Y-%m-%d", time.gmtime(due["last"]["at"])) if due["last"]
                     else "never, since the first export")
            rows.append({"unit": f"breakglass-drill:{list_name}", "what": what, "list": list_name,
                         "state": "breakglass_drill_overdue", "max_age_minutes": 0,
                         "action": {"label": "Run the drill where the file is kept and record its "
                                             "receipt on Credentials",
                                    "open": "breakglass_drill", "list": list_name},
                         "detail": (f"{list_name}'s emergency access backup has not been opened offline "
                                    f"for {bg.DRILL_DAYS} days (last: {since}): run the drill "
                                    "where the file is kept")})
        last = (exports.get("by_list") or {}).get(list_name)
        if not last:
            # ABSENT, in its own words, never "unknown" (the operator, 2026-11-10, on the Lab 9
            # kit's "breakglass:lab9 could not be checked"): the export log WAS read and holds
            # no export of this network, which is `breakglass.currency`'s "never", the state
            # the Credentials page draws as "none exported". An export log that cannot be
            # read is the "unknown" above, and stays it. The row names what is missing and the
            # screen that makes it: Credentials, Export the record….
            n = len(now_digests)
            rows.append({"unit": f"breakglass:{list_name}", "what": what, "list": list_name,
                         "state": "breakglass_never", "max_age_minutes": 0,
                         "headline": (f"No emergency access backup has been exported for "
                                      f"{list_name}"),
                         "action": {"label": "Export the emergency access backup to establish the "
                                             "fleet snapshot its currency is tracked against: on "
                                             "Credentials, Export the record…",
                                    "open": "breakglass_export", "list": list_name,
                                    "href": breakglass_export_href(list_name),
                                    "command": export_cmd.replace("<list>", list_name)},
                         "detail": (f"no break-glass export of {list_name} is logged on this "
                                    f"host ({bg.EXPORT_LOG} began 2026-09-28), so no record "
                                    f"kept off it holds the credential{'' if n == 1 else 's'} "
                                    f"Mercury holds for its {n} device{'' if n == 1 else 's'}: "
                                    "if Mercury's credential store or its key is lost, nothing "
                                    "recovers them. A record exported before that log began is "
                                    "not in it: compare one by hand with `nmas-breakglass "
                                    "verify <record> --against <digests>`, or export again")})
            continue
        when = _iso(last.get("at", 0))
        # What the host can know, by how the export left (the operator,
        # 2026-09-29): a browser download is known to have been SENT to a
        # person; a host export to have been WRITTEN. Neither says where it went.
        # The person as a screen draws them (C3151: Needs attention's cause read the verified
        # identity whole, its domain with it); the export log keeps the identity itself.
        from modules.identity import display_name
        made = (f"downloaded by {display_name(last['actor']) if last.get('actor') else '?'} "
                f"at {when}"
                if last.get("via") == "browser" else f"exported from this host at {when}")
        # ONE judgement (breakglass.currency), the Credentials page's too.
        judged = bg.currency(last, now_digests,
                             (intact.get("by_sha") or {}).get(last.get("sha256") or ""),
                             None if current_enable is None else
                             (current_enable.get(list_name) or {}))
        if judged["state"] == "not_intact":
            v = (intact.get("by_sha") or {}).get(last.get("sha256")) or {}
            rows.append({"unit": f"breakglass:{list_name}", "what": what,
                         "list": list_name, "state": "breakglass_not_intact",
                         "max_age_minutes": 0,
                         "action": {"label": "Delete the file you saved and export the record "
                                             "again: the download did not arrive intact",
                                    "open": "breakglass_export", "list": list_name,
                                    "href": breakglass_export_href(list_name)},
                         "detail": (f"the record {made}: the browser's sha256 of what it "
                                    f"received is {str(v.get('browser_sha256', '?'))[:12]}, the "
                                    f"server sent {str(last.get('sha256', '?'))[:12]}")})
            continue
        stale = judged["stale"]
        if stale and rotated_at is None:
            # When each device was last rotated (the rotation record, C724's credential age):
            # the row says since when the record has been out of date for it.
            try:
                from modules.nsot.scheduled_rotation import last_rotations
                rotated_at = {d: iso for d, (_t, iso) in last_rotations().items()}
            except Exception as exc:                  # noqa: BLE001
                log.warning("breakglass rows: the rotation record could not be read: %s", exc)
                rotated_at = {}
        if stale:
            # ONE row for the record (the operator, 2026-10-13): one file, one cause, one action;
            # its devices listed inside it, since = the earliest rotation after the export.
            devices = sorted(r["device"] for r in stale)
            sinces = sorted(s for s in ((rotated_at or {}).get(r["device"]) for r in stale
                                        if r["state"] == "differs") if s)
            missing = sorted(r["device"] for r in stale if r["state"] != "differs")
            older = [r["device"] for r in stale if r["state"] == "differs"]
            # C2032: behind (a warning) until BREAKGLASS_BEHIND_HOURS after the first rotation
            # it misses, out of date (danger) past it. A device with no entry has no rotation
            # to start the clock, so a record missing one is out of date at once, as before.
            first = _iso_epoch(sinces[0]) if sinces else None
            deadline = (first + BREAKGLASS_BEHIND_HOURS * 3600
                        if first is not None and not missing else None)
            behind = deadline is not None and now < deadline
            # C2032's last clause: a device the record cannot recover that is not answering
            # now (the reachability reader's stored value) is the case the record exists for,
            # so the record is out of date at once, whatever its deadline.
            if unreachable is None:
                unreachable = _not_answering()
            down = sorted(set(devices) & set(unreachable.get(list_name) or ()))
            if down:
                behind = False
            n = f"{len(devices)} device{'s' if len(devices) != 1 else ''}"
            headline = (
                f"The emergency access backup is behind: {n} rotated since the last export "
                f"({', '.join(devices)}), since {sinces[0]}; export it again by {_iso(deadline)}"
                if behind else
                f"The emergency access backup is out of date: {n} rotated since the last export "
                f"({', '.join(devices)})" + (f", since {sinces[0]}" if sinces else "")
                + (f"; {', '.join(down)} {'is' if len(down) == 1 else 'are'} not answering, "
                   f"and the record cannot recover {'it' if len(down) == 1 else 'them'}"
                   if down else
                   f", past its {_iso(deadline)} deadline" if deadline is not None else ""))
            rows.append({"unit": f"breakglass:{list_name}", "what": what,
                         "devices": devices, "list": list_name, "not_answering": down,
                         "state": "breakglass_behind" if behind else "breakglass_stale",
                         "max_age_minutes": 0, "deadline": _iso(deadline) if deadline else "",
                         "headline": headline,
                         "action": {"label": "Export it on Credentials…: as it stands it cannot "
                                             "recover the devices named. Verify the copy on the "
                                             "machine that keeps it: this host logs the "
                                             "export, never where the file went",
                                    "open": "breakglass_export", "list": list_name,
                                    "href": breakglass_export_href(list_name),
                                    "command": export_cmd.replace("<list>", list_name)},
                         # Each part only when it names a device (C1205: "an older
                         # credential for none and no entry for <a device>").
                         "detail": (f"the record {made} holds " + " and ".join(
                             ([f"an older credential for {', '.join(older)}"] if older else [])
                             + ([f"no entry for {', '.join(missing)}"] if missing else []))
                                    # C901 (W1): a browser download has no path; its
                                    # "downloaded by …" is already `made`'s words.
                                    + ("" if last.get("via") == "browser"
                                       else f" (written to {last.get('path', '?')})"))})
        if not stale:
            rows.append({"unit": f"breakglass:{list_name}", "what": what, "state": "ok",
                         "max_age_minutes": 0,
                         # What the host KNOWS (C221, the operator, 2026-09-29): an export
                         # was WRITTEN here at that time. A copy lost on the way off the
                         # host (the operator's first export today, deleted before it
                         # reached the laptop) reads exactly the same, so the row never
                         # claims the record exists anywhere.
                         # C1364: v2 checks the copy (Credentials, Check a break-glass
                         # file…), so the row names it, never a host command.
                         "action": {"label": "Verify the copy you keep: on Credentials, Check a "
                                             "break-glass file…; this host cannot see where the "
                                             "export went",
                                    "list": list_name},
                         "detail": (f"{len(now_digests)} of {W.counted(len(now_digests), 'device')} current "
                                    f"in the record {made}. The host logs the export, never "
                                    "where it went or whether it survived: verify the copy "
                                    "you keep")})
    return rows


def _current_credential_digests() -> tuple:
    """``({list: {hostname: digest}}, {list: {hostname: enable digest}})``: the login
    credentials and the enable secrets (C336) each list holds now, digests only."""
    import modules.breakglass as bg
    from modules.config import get_list_data_dir
    from modules.device import decrypt_field, get_device_lists, load_saved_devices

    out, enable = {}, {}
    for entry in get_device_lists():
        name = entry.get("name", "")
        rows = load_saved_devices(os.path.join(get_list_data_dir(name), "devices.csv"))
        held = [{"hostname": d.get("hostname", ""), "username": d.get("username", ""),
                 "password": decrypt_field(d.get("password", "")) if d.get("password") else "",
                 "secret": decrypt_field(d.get("secret", "")) if d.get("secret") else ""}
                for d in rows]
        out[name] = bg.digests_of(held)
        enable[name] = bg.enable_digests_of(held)
        held = None
    return out, enable


#: An operation's own session (not a long-lived pool's) held this long is
#: named: a pipeline's longest settle window is 90 s, and the device ends an
#: idle session at ten minutes, so an operation still holding one after that
#: has leaked it (C97).
LEAK_AFTER_SECONDS = 600


def ssh_session_rows(held: dict = None) -> list:
    """The SSH sessions THIS process holds, per device (register C97).

    The tool locked itself out of r2 with its own idle sessions, and nothing
    counted them. A device at its budget (its vty lines minus one kept for a
    person) is not ok, naming every holder; an operation's session held past
    ten minutes is named as a leak; otherwise one row says how many are held,
    so a zero is a statement and not an absence."""
    from modules import connection

    what = "SSH sessions this app holds, within each device's vty budget"
    try:
        held = connection.held_sessions() if held is None else held
    except Exception as exc:                          # noqa: BLE001
        return [{"unit": "ssh-sessions", "what": what, "state": "unknown",
                 "max_age_minutes": 0,
                 "detail": f"the session count raised {type(exc).__name__}: {exc} "
                           "-- not the same as ok"}]
    rows = []
    for ip, h in sorted(held.items()):
        owners = ", ".join(f"{s['owner']} ({s['age_s']}s, idle {s['idle_s']}s)"
                           for s in h["sessions"])
        if h["held"] >= h["budget"]:
            rows.append({"unit": f"ssh:{ip}", "what": what, "address": ip,
                         "state": "at_budget", "action": {"label": "Read the in-flight panel: it names the operation holding the device, its step and its age (a session held long may be stuck)"},
                         "max_age_minutes": 0,
                         "detail": f"holds {h['held']} of {h['budget']} allowed "
                                   f"({h['lines']} vty lines, one kept for a person): "
                                   f"{owners}. The next operation on it is refused."})
        leaked = [s for s in h["sessions"]
                  if not s["pooled"] and s["age_s"] > LEAK_AFTER_SECONDS]
        if leaked:
            rows.append({"unit": f"ssh-leak:{ip}", "what": what, "address": ip,
                         "state": "leaked", "action": {"label": "Read the in-flight panel: it names the operation holding the device, its step and its age (a session held long may be stuck)"},
                         "max_age_minutes": 0,
                         "detail": "an operation's session held past ten minutes: "
                                   + ", ".join(f"{s['owner']} ({s['age_s']}s)"
                                               for s in leaked)})
    if not rows:
        total = sum(h["held"] for h in held.values())
        rows.append({"unit": "ssh-sessions", "what": what, "state": "ok",
                     "max_age_minutes": 0,
                     "detail": (f"holds {W.counted(total, 'session')} across {W.counted(len(held), 'device')}, "
                                "none at its budget" if total else
                                "holds no SSH session now")})
    return rows


def version_rows(loaded=None, checkout=None) -> list:
    """Is the RUNNING process the checkout's commit? (the operator, 2026-09-27)

    `nmas-deploy` over SSH fast-forwarded the checkout and could not restart
    (sudo needs a password), so the service ran 912e3f1 against a 413f90b
    checkout. A mixed version: this code imports modules inside functions, so
    anything not yet loaded would come from the new commit beside old callers.
    It surfaced only because the tool running the deploy said so; the exit
    code told nobody. *loaded*: what this process imported
    (`routes.health`); *checkout*: the checkout's HEAD now."""
    import subprocess as _sp

    what = "the running process is the checkout's commit (a mixed version is named)"
    try:
        if loaded is None:
            from routes import health as _h
            loaded = _h._COMMIT
        if checkout is None:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            out = _sp.run(["git", "-C", root, "rev-parse", "HEAD"],
                          capture_output=True, text=True, timeout=5)
            checkout = out.stdout.strip() if out.returncode == 0 else None
    except Exception as exc:                          # noqa: BLE001
        return [{"unit": "running-version", "what": what, "state": "unknown",
                 "max_age_minutes": 0,
                 "detail": f"could not compare: {type(exc).__name__}: {exc} "
                           "-- not the same as ok"}]
    if not loaded or not checkout:
        return [{"unit": "running-version", "what": what, "state": "unknown",
                 "max_age_minutes": 0,
                 "detail": ("the loaded commit is unknown" if not loaded else
                            "the checkout's HEAD could not be read")
                           + " -- not the same as ok"}]
    if loaded != checkout:
        from modules import installation_kind
        if installation_kind.is_laptop_kit():
            # C2521: a laptop kit runs Mercury as its own user unit, with no flask-app.service
            # to restart, so its remedy names the kit's own restart (stop, then start).
            return [{"unit": "running-version", "what": what, "state": "mixed_version",
                     "max_age_minutes": 0,
                     "action": {"label": "Restart this laptop kit's Mercury (its stop, then "
                                         "its start) so it runs the checkout's commit (a "
                                         "person's step)"},
                     "detail": (f"MIXED VERSION: checkout at {checkout[:10]}, Mercury running "
                                f"{loaded[:10]}. Restart this laptop kit's Mercury: its stop, "
                                "then its start; a laptop kit has no flask-app.service.")}]
        return [{"unit": "running-version", "what": what, "state": "mixed_version",
                 "max_age_minutes": 0,
                 "action": {"label": "Restart the service so it runs the checkout's commit "
                                     "(a person's step: CI gates what deploys, the operator "
                                     "when)",
                            "command": "sudo systemctl restart flask-app.service"},
                 "detail": (f"MIXED VERSION: checkout at {checkout[:10]}, service running "
                            f"{loaded[:10]}. Run `sudo systemctl restart flask-app.service` "
                            "(or nmas-deploy in a terminal on the host).")}]
    return [{"unit": "running-version", "what": what, "state": "ok", "max_age_minutes": 0,
             "detail": f"running {loaded[:10]}, the checkout's commit"}]


def ztp_rows() -> list:
    """D4, checked where it could otherwise silently stop holding (P.6)."""
    from modules.nsot import ztp

    try:
        return ztp.posture_rows()
    except Exception as exc:                       # noqa: BLE001
        return [{"unit": "ztp-posture", "state": "unknown", "max_age_minutes": 0,
                 "what": "A ZTP reservation gets no route or resolver",
                 "detail": f"the check raised {type(exc).__name__}: {exc}"}]


def ztp_lease_rows() -> list:
    """C1403: whether each ZTP subnet matches its leases by MAC, never client-id."""
    from modules.nsot import ztp

    try:
        return ztp.lease_identity_rows()
    except Exception as exc:                       # noqa: BLE001
        return [{"unit": "ztp-lease-identity", "state": "unknown", "max_age_minutes": 0,
                 "what": "A ZTP subnet matches a lease by the device's MAC",
                 "detail": f"the check raised {type(exc).__name__}: {exc}"}]


def reader_rows() -> list:
    """Each reader job's liveness (modules/reader_job.py, rule 7). A reader
    whose store cannot be judged is one `unknown` row, never no row."""
    try:
        from modules import reader_job
        return reader_job.health_rows()
    except Exception as exc:                            # noqa: BLE001
        return [{"unit": "reader:*", "what": "the reader jobs' liveness",
                 "state": "unknown", "max_age_minutes": 0,
                 "detail": f"the readers could not be judged: {type(exc).__name__}: {exc}"}]


def monitoring_rows() -> list:
    """Each device not configured for an integration the network uses
    (`modules.monitoring_coverage`); none while nothing is expected."""
    try:
        from modules import monitoring_coverage
        return monitoring_coverage.rows()
    except Exception as exc:                            # noqa: BLE001
        return [{"unit": "monitoring:*", "state": "unknown", "max_age_minutes": 0,
                 "what": "every device is configured for the integrations the network uses",
                 "detail": f"the check raised {type(exc).__name__}: {exc} -- not the same as covered"}]


def serial_rows(shared=None) -> list:
    """Devices reporting one serial (the operator, 2026-10-04: every C8000v of a virtual image
    states the same one), as INFORMATION: state ``shared``, an expected state, so Needs
    attention says it under What was checked and never as a row. Expected for virtual images,
    a fault on real hardware; serial matching refuses these devices either way
    (`modules.device_serials`). No shared serial is no row."""
    from modules import device_serials

    try:
        groups = device_serials.shared() if shared is None else shared
    except Exception as exc:                            # noqa: BLE001
        return [{"unit": "serials", "state": "unknown", "max_age_minutes": 0,
                 "what": "each device's serial is its own",
                 "detail": f"the saved configs could not be read for serials: {type(exc).__name__}: {exc}"}]
    rows = []
    for sn, devs in sorted(groups.items()):
        names = ", ".join(d for _l, d in devs)
        rows.append({
            "unit": f"serial:{sn}", "state": "shared", "max_age_minutes": 0,
            "what": "each device's serial is its own",
            "devices": [d for _l, d in devs],
            "headline": (f"{len(devs)} devices report one serial ({sn}): {names}. Expected for a "
                         "virtual image that carries one; a fault on real hardware. Serial "
                         "matching refuses these devices"),
            "detail": (f"from each device's committed saved config (`license udi ... sn {sn}`); "
                       "nothing in the tool keys a device on its serial alone")})
    return rows


def updater_rows() -> list:
    """The Update button's root-owned updater: installed, root-owned, not
    writable by the service user, the path unit watching (`modules.update_op`)."""
    try:
        from modules import update_op
        return update_op.install_rows()
    except Exception as exc:                            # noqa: BLE001
        return [{"unit": "updater", "state": "unknown", "max_age_minutes": 0,
                 "what": "the Update button's root-owned updater is installed",
                 "detail": f"the check raised {type(exc).__name__}: {exc}"}]


def heal_runner_rows(running=None, networks=None) -> list:
    """Self-healing's detect pass, its runner thread (`heal.detect.start`, `running`; C2393: a
    dead runner stopped healing with nothing on screen): one row, ``ok`` while it runs or while
    healing is off on every network, else ``stale``, naming the networks whose healing is on
    and how it clears. *running* and *networks* are for tests."""
    from modules.heal import detect, detect_read
    from modules import integration_groups

    base = {"unit": "self-healing:detect-pass", "max_age_minutes": 0,
            "what": "Self-healing's detect pass: each watching incident read and decided"}
    alive = detect.running() if running is None else running
    try:
        names = integration_groups.network_names() if networks is None else list(networks)
        on = detect_read._healing_on(names)
    except Exception as exc:                            # noqa: BLE001 (said, never lost)
        return [dict(base, state="unknown",
                     detail=f"the networks could not be read: {type(exc).__name__}: {exc}")]
    if alive:
        return [dict(base, state="ok", detail="running")]
    if not on:
        return [dict(base, state="ok", detail="not running, and healing is off on every "
                                              "network")]
    return [dict(base, state="stale", list=", ".join(on),
                 detail=(f"the detect pass is not running, so self-healing decides nothing on "
                         f"{', '.join(on)}: an incident is opened and watched, never decided "
                         "or healed. Clears when the pass runs again"),
                 action={"label": ("Read the app log for the heal detect pass; a restart of "
                                   "Mercury starts it again")})]


def helper_rows() -> list:
    """Every root-installed helper the updater's rows do not cover, compared with this
    release by its own check (`modules.host_helpers`): a drifted or missing helper is a row
    naming its install command before the operation that runs it refuses."""
    from modules import host_helpers
    return host_helpers.helper_rows()


def prometheus_target_rows() -> list:
    """Does the running Prometheus scrape the inventory, labelled (C232)?
    `modules.prometheus_targets` owns the comparison; no row while Prometheus
    is not configured."""
    try:
        from modules import prometheus_targets
        return prometheus_targets.every_health_row()
    except Exception as exc:                            # noqa: BLE001
        return [{"unit": "prometheus-targets", "state": "unknown", "max_age_minutes": 0,
                 "what": "Prometheus scrapes the inventory, labelled device and role",
                 "detail": f"the check raised {type(exc).__name__}: {exc}"}]


def health(now: float = None, run=None, images=None, settings=None,
           rotations=None, ztp=None, responder=None,
           startup=None, sessions=None, version=None, readers=None,
           breakglass=None, prometheus=None, monitoring=None, updater=None,
           helpers=None, serials=None, lease_identity=None, heal_runner=None) -> dict:
    """*images*: the image rows, for a caller that has them; by default they
    are read from Proxmox. *settings*, *rotations*: likewise."""
    jobs = [job_status(j, now, run) for j in JOBS]
    jobs += image_jobs(now) if images is None else list(images)
    jobs += settings_rows() if settings is None else list(settings)
    jobs += rotation_rows() if rotations is None else list(rotations)
    if rotations is None:
        jobs += staged_rotation_rows()
    jobs += ztp_rows() if ztp is None else list(ztp)
    jobs += ztp_lease_rows() if lease_identity is None else list(lease_identity)
    jobs += ztp_responder_rows(run) if responder is None else list(responder)
    jobs += startup_rows() if startup is None else list(startup)
    jobs += ssh_session_rows() if sessions is None else list(sessions)
    jobs += version_rows() if version is None else list(version)
    jobs += reader_rows() if readers is None else list(readers)
    jobs += breakglass_rows() if breakglass is None else list(breakglass)
    jobs += prometheus_target_rows() if prometheus is None else list(prometheus)
    jobs += monitoring_rows() if monitoring is None else list(monitoring)
    jobs += updater_rows() if updater is None else list(updater)
    jobs += helper_rows() if helpers is None else list(helpers)
    jobs += serial_rows() if serials is None else list(serials)
    jobs += heal_runner_rows() if heal_runner is None else list(heal_runner)
    bad = [j["unit"] for j in jobs if j["state"] not in OK_STATES]
    na = sum(1 for j in jobs if j["state"] == "not_applicable")
    gone = sum(1 for j in jobs if j["state"] == "departed")
    return {"ok": True, "jobs": jobs, "not_ok": bad,
            "headline": (f"{len(jobs) - len(bad)} of {W.counted(len(jobs), 'job')} ok"
                         + (f" ({na} of them declared not applicable)" if na else "")
                         + (f" ({gone} about a device that has left management)" if gone else "")
                         + (f"; not ok: {', '.join(bad)}" if bad else ""))}
