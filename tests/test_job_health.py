"""A failing timer must be visible (modules/job_health.py). The shapes below
are what systemd and the journal return, measured on the NMAS host."""

import os

import pytest

from modules import job_health as J

NOW = 1790370000.0
JOB = {"unit": "clab-sync", "max_age_minutes": 90, "what": "sync"}


def _runner(show: str, journal: str, show_rc=0, journal_rc=0):
    def run(cmd):
        if cmd[0] == "systemctl":
            return show_rc, show
        return journal_rc, journal
    return run


LOADED = "LoadState=loaded\nActiveState=failed\nResult=exit-code\nExecMainStatus=2\n"


def _line(ts, text):
    return f"{ts:.6f} nmas {text}"


def _fail(ts, why="REFUSED - the NMAS could not be asked where configs belong."):
    return "\n".join([
        _line(ts - 2, "systemd[1]: Starting clab-sync.service - Sync Oxidized configs..."),
        _line(ts - 1, "clab-sync[1]: ./oxidized-to-config.sh: line 137: nmas-clab-targets: command not found"),
        _line(ts - 0.5, f"clab-sync[1]: {why}"),
        _line(ts - 0.4, "clab-sync[1]: config boots from writes one device's credentials into another lab."),
        _line(ts, "systemd[1]: clab-sync.service: Main process exited, code=exited, status=2/INVALIDARGUMENT"),
        _line(ts, "systemd[1]: clab-sync.service: Failed with result 'exit-code'."),
    ])


def _ok(ts):
    return _line(ts, "systemd[1]: clab-sync.service: Deactivated successfully.")


def test_the_measured_shape_is_failing_with_its_own_reason():
    """The live state: one success, then 72 failures every 30 minutes."""
    journal = "\n".join([_ok(NOW - 73 * 1800)] +
                        [_fail(NOW - k * 1800) for k in range(72, 0, -1)])
    s = J.job_status(JOB, NOW, _runner(LOADED, journal))
    assert s["state"] == "failing"
    assert s["consecutive_failures"] == 72
    # The CAUSE, which comes first; not the refusal's continuation line.
    assert s["last_error"].endswith("nmas-clab-targets: command not found"), s["last_error"]


STARTUP = {"unit": "nmas-startup-check", "max_age_minutes": 180, "what": "startup"}


def _startup_run(ts, lines, status="2/INVALIDARGUMENT"):
    """A run in the host's journal shape: the 07:04 run's own lines."""
    return "\n".join(
        [_line(ts - 60, "systemd[1]: Starting nmas-startup-check.service - NMAS: every device's ...")]
        + [_line(ts - 1, f"nmas-startup-check[789418]: {l}") for l in lines]
        + [_line(ts, f"systemd[1]: nmas-startup-check.service: Main process exited, code=exited, "
                     f"status={status}"),
           _line(ts, "systemd[1]: nmas-startup-check.service: Failed with result 'exit-code'.")])


class TestTheLastErrorIsTheFailure:
    """The operator, 2026-10-01: the Critical row read "last error: Default s1
    PERSISTED the startup config carries username admin ...", a SUCCESS line,
    because no line of the 07:04 run matched a failure and the run's FIRST line
    was quoted."""

    RUN_0704 = ["Default    s1         PERSISTED      the startup config carries username "
                "admin privilege 15 secret 9 <value>",
                "Default    r2         UNKNOWN        could not ask: ReadTimeout:",
                "Pattern not detected: 'show\\\\ running\\\\-config\\\\ \\\\|\\\\ include\\\\ "
                "\\\\^username' in output.",
                "persisted: 8, unknown: 1"]

    def test_a_run_whose_output_names_no_failure_never_quotes_a_line_of_it(self):
        s = J.job_status(STARTUP, NOW, _runner(LOADED, _startup_run(NOW - 60, self.RUN_0704)))
        assert s["state"] == "never_succeeded"
        assert "PERSISTED" not in s["last_error"] and "s1" not in s["last_error"]
        assert s["last_error"] == ("no line of its output names the failure (it exited with "
                                   "status 2/INVALIDARGUMENT); read it with: journalctl -u "
                                   "nmas-startup-check.service -n 50 --no-pager")
        assert "last error: no line of its output names the failure" in s["detail"]

    def test_the_scripts_own_failed_line_is_quoted(self):
        lines = self.RUN_0704[:1] + ["persisted: 8, not_persisted: 1",
                                     "FAILED: 1 device(s) would boot a credential NMAS does not "
                                     "hold: r9"]
        s = J.job_status(STARTUP, NOW, _runner(LOADED, _startup_run(NOW - 60, lines, "1/FAILURE")))
        assert s["last_error"] == "FAILED: 1 device(s) would boot a credential NMAS does not hold: r9"

    def test_the_exit_status_is_the_runs_own(self):
        """A status from an earlier run never names a later one's."""
        journal = "\n".join([_startup_run(NOW - 3600, ["x"], "1/FAILURE"),
                             _line(NOW - 120, "systemd[1]: Starting nmas-startup-check.service"),
                             _line(NOW - 60, "systemd[1]: nmas-startup-check.service: Failed with "
                                             "result 'timeout'.")])
        s = J.job_status(STARTUP, NOW, _runner(LOADED, journal))
        assert "status" not in s["last_error"] and "names the failure" in s["last_error"]


def test_the_startup_script_prints_its_failure_last(monkeypatch, capsys):
    import importlib.machinery
    import importlib.util

    from modules.nsot import startup_check
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "scripts", "nmas-startup-check")
    loader = importlib.machinery.SourceFileLoader("nmas_startup_check_lastline", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    devs = [{"list": "L", "device": "r9", "state": "not_persisted", "detail": "old line"},
            {"list": "L", "device": "s1", "state": "unknown", "detail": "timeout"}]
    monkeypatch.setattr(startup_check, "run_check",
                        lambda: {"devices": devs, "counts": {"not_persisted": 1, "unknown": 1}})
    # What it found is the device's own Critical row (`startup_rows`), never the run failing
    # (C1791): the two were one cause drawn twice.
    assert mod.main() == 0
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert last == ("FOUND: 1 device(s) would boot a credential NMAS does not hold, each a row "
                    "of its own: r9")
    (row,) = J.startup_rows(read=lambda: {"devices": devs[:1], "at": 900.0}, now=1000.0)
    assert (row["state"], row["device"]) == ("not_safe_to_reboot", "r9")
    monkeypatch.setattr(startup_check, "run_check",
                        lambda: {"devices": devs[1:], "counts": {"unknown": 1}})
    assert mod.main() == 2
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert last == "FAILED: no device could be read, so nothing was checked (s1)"


def test_a_unit_that_does_not_exist_is_never_ok():
    """Measured: systemd reports Result=success for a not-found unit."""
    show = "LoadState=not-found\nActiveState=inactive\nResult=success\nExecMainStatus=0\n"
    s = J.job_status(JOB, NOW, _runner(show, ""))
    assert s["state"] == "not_installed" and "Result=success" in s["detail"]


def test_quiet_and_old_is_stale_not_ok():
    s = J.job_status(JOB, NOW, _runner(LOADED, _ok(NOW - 5 * 3600)))
    assert s["state"] == "stale"


def test_recent_success_is_ok():
    s = J.job_status(JOB, NOW, _runner(LOADED, _ok(NOW - 600)))
    assert s["state"] == "ok" and s["consecutive_failures"] == 0


def test_failures_and_no_success_is_never_succeeded():
    s = J.job_status(JOB, NOW, _runner(LOADED, _fail(NOW - 60)))
    assert s["state"] == "never_succeeded"


@pytest.mark.parametrize("show_rc,journal_rc", [(1, 0), (0, 1)])
def test_could_not_ask_is_unknown_not_ok(show_rc, journal_rc):
    s = J.job_status(JOB, NOW, _runner(LOADED, _ok(NOW - 60), show_rc, journal_rc))
    assert s["state"] == "unknown"


HEARTBEAT = next(j for j in J.JOBS if j["unit"] == "nmas-heartbeat-check")


def _found_run(ts, findings):
    """A heartbeat check that ran, found something and ended ok (C1791): its own lines, as
    `scripts/nmas-heartbeat-rules --check` prints them, then systemd's success."""
    unit = "nmas-heartbeat-check"
    return "\n".join(
        [_line(ts - 13, f"systemd[1]: Starting {unit}.service - NMAS: heartbeat windows ...")]
        + [_line(ts - 1, f"nmas-heartbeat-rules[779606]: {l}") for l in
           [f"FOUND: {len(findings)} of 12 device(s) need a person: "
            + "; ".join(f.split(":")[0] for f in findings),
            "current    r1: window 750 s inside (601, 899)"]
           + [f"FINDING {f}" for f in findings]]
        + [_line(ts, f"systemd[1]: {unit}.service: Deactivated successfully.")])


class TestAFindingIsNotAFailure:
    """C1791 (the operator's design): a check that ran and found something is its own warning,
    never the job failing; its action matches its cause (C1684)."""

    BAND = ("STALE BAND s3: window 1571 s, but gaps are now 404.6-481.5 s, needing (963, 1214); "
            "its rule still fires on 1571 s of silence, so s3 dead is caught within about 27 min")
    JITTER = ("JITTER s3: window 1571 s, but gaps are now 403.1-532.0 s; its rule still fires on "
              "1571 s of silence, so s3 dead is caught within about 27 min")

    def test_a_run_that_found_a_stale_band_reads_found_naming_it_with_re_measure(self):
        s = J.job_status(HEARTBEAT, NOW, _runner(LOADED, _found_run(NOW - 60, [self.BAND])))
        assert s["state"] == "found" and s["findings"] == [self.BAND]
        assert "it found: STALE BAND s3" in s["detail"] and "within about 27 min" in s["detail"]
        assert s["action"]["label"].startswith("Re-measure the heartbeat windows")
        assert s["consecutive_failures"] == 0 and s["last_error"] == ""

    def test_jitter_alone_is_left_as_it_is_never_re_measured(self):
        s = J.job_status(HEARTBEAT, NOW, _runner(LOADED, _found_run(NOW - 60, [self.JITTER])))
        assert s["state"] == "found"
        assert s["action"]["label"].startswith("Leave the window as it is")

    def test_a_clean_run_after_a_finding_is_ok(self):
        journal = "\n".join([_found_run(NOW - 3600, [self.BAND]), _found_run(NOW - 60, [])])
        s = J.job_status(HEARTBEAT, NOW, _runner(LOADED, journal))
        assert s["state"] == "ok" and "findings" not in s

    def test_a_finding_is_a_warning_on_needs_attention_never_critical(self):
        from modules import attention
        assert attention._JOB_STATES["found"][1] == "warning"
        assert "found" not in J.OK_STATES


def test_a_recovery_clears_the_streak():
    journal = "\n".join([_fail(NOW - 1200), _fail(NOW - 900), _ok(NOW - 300)])
    s = J.job_status(JOB, NOW, _runner(LOADED, journal))
    assert s["state"] == "ok" and s["last_error"] == ""


def test_the_headline_counts_and_names():
    journal = _ok(NOW - 60)
    # images=[] and settings=[]: this test is about the systemd jobs' count;
    # the Proxmox image rows, the settings rows and the SSH-session rows
    # (C97), the running-version row, the reader rows (test_reader_job.py) and
    # the updater's install row (test_update_button.py) have their own tests. startup=[]
    # too (C3066): the startup-check rows are read from the shared test store's
    # startup_check.json, and a result left there by another test of the same worker made
    # this headline "5 of 6 job(s) ok; not ok: startup-check" (CI run 1607); their own tests
    # are tests/test_c53_device_stage.py's `TestTheRows`.
    h = J.health(NOW, _runner(LOADED, journal), images=[], settings=[],
                 rotations=[], sessions=[], version=[], readers=[], updater=[], startup=[],
                 heal_runner=[])
    assert h["headline"] == f"{len(J.JOBS)} of {len(J.JOBS)} job(s) ok"
    h = J.health(NOW, _runner(LOADED, _fail(NOW - 60)), images=[], settings=[],
                 rotations=[], sessions=[], version=[], readers=[], updater=[], startup=[],
                 heal_runner=[])
    assert h["headline"].startswith("0 of") and J.JOBS[0]["unit"] in h["headline"]


def test_the_live_read_reports_rather_than_withholds(monkeypatch):
    """`health()` as the reader and `nmas-jobs` call it (its JSON route, this test's
    vehicle before, left at 7.8 on 2026-10-15)."""
    monkeypatch.setattr(J, "_run", _runner(LOADED, _fail(NOW - 60)))
    body = J.health()
    assert body["ok"] is True and J.JOBS[0]["unit"] in body["not_ok"]
    # The STATE, not just "not ok": a route asking the real systemd of a
    # machine without the unit would say not_installed and also be "not ok".
    first = next(j for j in body["jobs"] if j["unit"] == J.JOBS[0]["unit"])
    assert first["state"] == "never_succeeded", first



# ---------------------------------------------------------------------------
# The nightly VM images (B6): read from Proxmox, judged like the jobs above
# ---------------------------------------------------------------------------

HOUR = 3600
GIB = 1024 ** 3


def _vm_log(vmid, size="8.12GB", froze=True, ok=True, error="unable to connect"):
    """Lines in the shape the live host's vzdump task logs have
    (2026-09-25), trimmed to the ones the parser reads."""
    lines = [f"INFO: Starting Backup of VM {vmid} (qemu)",
             f"INFO: creating vzdump archive '/mnt/vzdump/dump/vzdump-qemu-{vmid}-2026_09_25-17_46_38.vma.zst'"]
    if froze:
        lines += ["INFO: issuing guest-agent 'fs-freeze' command",
                  "INFO: issuing guest-agent 'fs-thaw' command"]
    if ok:
        lines += [f"INFO: archive file size: {size}", f"INFO: Finished Backup of VM {vmid} (00:07:35)"]
    else:
        lines += [f"ERROR: Backup of VM {vmid} failed - {error}"]
    return lines


class FakeProxmox:
    """Answers the reads with the live host's shapes. The backup LISTING is
    empty by default, because that is what an auditor token gets (measured).
    Each read can fail independently: a failed read must never come out ok."""

    def __init__(self, *, tasks=None, logs=None, listing=(), storage=None, pools=None,
                 zfs=None, missing=(), vmids=(100, 102)):
        self._missing, self._vmids = list(missing), list(vmids)
        self.storage = "vzdump-sda"
        # Default: the manual run measured live -- one task per VM, each with its id.
        self._tasks = tasks if tasks is not None else [
            {"upid": "U100", "id": "100", "starttime": NOW - 7 * HOUR,
             "endtime": NOW - 6 * HOUR, "status": "OK"},
            {"upid": "U102", "id": "102", "starttime": NOW - 8 * HOUR,
             "endtime": NOW - 7 * HOUR, "status": "OK"}]
        self._logs = logs if logs is not None else {
            "U100": _vm_log(100, "25.21GB"), "U102": _vm_log(102, "8.12GB")}
        self._listing = list(listing)
        self._storage = storage if storage is not None else {
            "active": 1, "avail": 114 * GIB, "used": 34 * GIB}
        # vmdata as measured live, 2026-09-25 (`disks/zfs`, auditor token).
        self._zfs = zfs if zfs is not None else [
            {"name": "vmdata", "size": 996432412672, "alloc": 85304246272,
             "free": 911128166400, "frag": 27, "dedup": 1, "health": "ONLINE"}]
        self._pools = pools if pools is not None else [
            {"vg": "pve", "lv": "data", "lv_size": 348 * GIB, "used": 0.11,
             "metadata_size": GIB, "metadata_used": 0.01}]

    def missing_settings(self):
        return self._missing

    def vmids(self):
        return self._vmids

    @staticmethod
    def _wrap(value):
        return {"ok": False, "error": value.args[0]} if isinstance(value, Exception) \
            else {"ok": True, "data": value}

    def vzdump_tasks(self):
        return self._wrap(self._tasks)

    def task_log(self, upid):
        return self._wrap(self._logs.get(upid, RuntimeError(f"no log for {upid}")))

    def backups(self):
        return self._wrap(self._listing)

    def storage_status(self):
        return self._wrap(self._storage)

    def thin_pools(self):
        return self._wrap(self._pools)

    def zfs_pools(self):
        return self._wrap(self._zfs)


def _rows(client):
    return {r["unit"]: r for r in J.image_jobs(NOW, client)}


class TestTheLogIsParsedPerVm:

    def test_a_job_over_two_vms_is_split_at_each_start_line(self):
        facts = J.parse_vzdump_log(_vm_log(100, "25.21GB") + _vm_log(102, ok=False))
        assert facts[100]["ok"] is True and facts[102]["ok"] is False
        assert "unable to connect" in facts[102]["error"]

    def test_pves_gb_is_gib(self):
        """25.21 "GB" is 26G in `ls -h` on the live host; decimal would be 24."""
        assert J.parse_vzdump_log(_vm_log(100, "25.21GB"))[100]["size"] == int(25.21 * GIB)

    def test_a_run_without_the_freeze_says_so(self):
        assert J.parse_vzdump_log(_vm_log(102, froze=False))[102]["froze"] is False


class TestTheImagesAreWatched:

    def test_the_live_night_is_ok_everywhere_with_its_numbers(self):
        """The host's measured state: two per-VM tasks, an EMPTY listing,
        34 GiB used, 114 GiB free, pve/data at 11% and 1%."""
        rows = _rows(FakeProxmox())
        assert {u: r["state"] for u, r in rows.items()} == {
            "vm-image:100": "ok", "vm-image:102": "ok",
            "vm-images-storage:vzdump-sda": "ok", "thin-pools": "ok",
            "zfs-pool:vmdata": "ok"}
        assert "25.2 GiB" in rows["vm-image:100"]["detail"]
        assert "froze the filesystem: yes" in rows["vm-image:100"]["detail"]
        assert "cannot list the images" in rows["vm-image:100"]["detail"]
        assert "114.0 GiB free" in rows["vm-images-storage:vzdump-sda"]["detail"]

    def test_the_empty_listing_no_longer_reads_as_never(self):
        """The live defect: `never` for a VM that HAS an image, because the
        auditor's listing is empty. The listing is now only a presence check."""
        assert _rows(FakeProxmox(listing=[]))["vm-image:102"]["state"] == "ok"

    def test_unconfigured_is_never_ok_and_names_what_is_missing(self):
        rows = J.image_jobs(NOW, FakeProxmox(missing=["proxmox_token_secret"]))
        assert [r["state"] for r in rows] == ["not_configured"]
        assert "proxmox_token_secret" in rows[0]["detail"]

    def test_a_job_that_stopped_is_stale_though_nothing_failed(self):
        old = [{"upid": "U100", "id": "", "starttime": NOW - 51 * HOUR,
                "endtime": NOW - 50 * HOUR, "status": "OK"}]
        logs = {"U100": _vm_log(100) + _vm_log(102)}
        rows = _rows(FakeProxmox(tasks=old, logs=logs))
        assert rows["vm-image:100"]["state"] == "stale"
        assert "nothing has succeeded since" in rows["vm-image:100"]["detail"]

    def test_one_vm_failing_in_a_shared_job_does_not_condemn_the_other(self):
        job = [{"upid": "J", "id": "", "starttime": NOW - HOUR,
                "endtime": NOW - 40 * 60, "status": "job errors"}]
        logs = {"J": _vm_log(100, "25.21GB") + _vm_log(102, ok=False, error="guest agent timeout")}
        rows = _rows(FakeProxmox(tasks=job, logs=logs))
        assert rows["vm-image:100"]["state"] == "ok"
        assert rows["vm-image:102"]["state"] == "failing"
        assert "guest agent timeout" in rows["vm-image:102"]["detail"]

    def test_a_task_that_finished_with_warnings_is_named_and_not_a_failure(self):
        tasks = [{"upid": "U100", "id": "100", "starttime": NOW - 7 * HOUR,
                  "endtime": NOW - 6 * HOUR, "status": "WARNINGS: 1"},
                 {"upid": "U102", "id": "102", "starttime": NOW - 8 * HOUR,
                  "endtime": NOW - 7 * HOUR, "status": "OK"}]
        row = _rows(FakeProxmox(tasks=tasks))["vm-image:100"]
        assert row["state"] == "ok" and "WARNINGS: 1" in row["detail"]

    def test_no_task_mentions_the_vm_is_never(self):
        rows = _rows(FakeProxmox(logs={"U100": _vm_log(100), "U102": _vm_log(100)}))
        assert rows["vm-image:102"]["state"] == "never"

    def test_an_unreadable_log_is_unknown_not_never(self):
        rows = _rows(FakeProxmox(logs={"U100": _vm_log(100)}))
        assert rows["vm-image:102"]["state"] == "unknown"
        assert "unreadable" in rows["vm-image:102"]["detail"]

    def test_listed_but_not_this_archive_is_missing(self):
        """With a token that CAN list, a written archive absent from the
        listing is reported, not assumed present."""
        listing = [{"volid": "vzdump-sda:backup/vzdump-qemu-100-2026_09_25-17_46_38.vma.zst"}]
        rows = _rows(FakeProxmox(listing=listing, logs={
            "U100": _vm_log(100), "U102": [l.replace("-102-2026", "-102-2025") for l in _vm_log(102)]}))
        assert rows["vm-image:100"]["state"] == "ok"
        assert rows["vm-image:102"]["state"] == "missing"

    def test_a_read_that_failed_is_unknown_never_ok(self):
        rows = _rows(FakeProxmox(tasks=RuntimeError("HTTP 403"),
                                 storage=RuntimeError("HTTP 403"),
                                 pools=RuntimeError("HTTP 403"),
                                 zfs=RuntimeError("HTTP 403")))
        assert {r["state"] for r in rows.values()} == {"unknown"}
        assert all("not the same as ok" in r["detail"] for r in rows.values())


class TestFillingIsAboutTheNextRun:

    def test_will_not_fit_below_one_point_two_times_the_largest_image(self):
        # largest is 25.21 GiB -> needs 30.25 GiB
        row = _rows(FakeProxmox(storage={"active": 1, "avail": 30 * GIB, "used": 34 * GIB}))[
            "vm-images-storage:vzdump-sda"]
        assert row["state"] == "will_not_fit" and "writes before it prunes" in row["detail"]

    # C288, measured 2026-10-01: the storage read 26.2 GiB free at 08:41 UTC,
    # between VM 100's new 23.0 GiB image and the prune of the one it
    # replaced, and 48.7 GiB once the run ended. Mid-run, low free space is
    # vzdump's own order of work, not a shortage.
    MID_RUN = {"active": 1, "avail": 26.2 * GIB, "used": 120 * GIB}
    RUNNING = {"upid": "URUN", "id": "", "starttime": NOW - 660}       # no endtime yet

    def _with_run(self, storage):
        default = FakeProxmox()._tasks
        return _rows(FakeProxmox(tasks=default + [self.RUNNING], storage=storage))[
            "vm-images-storage:vzdump-sda"]

    def test_a_reading_taken_while_a_backup_runs_is_not_judged(self):
        row = self._with_run(self.MID_RUN)
        assert row["state"] == "backup_running", row
        assert "a backup is running (started 11 min ago)" in row["detail"]
        assert "26.2 GiB free now" in row["detail"] and "judged once the run ends" in row["detail"]
        assert row["state"] in J.OK_STATES                     # quiet: nothing to do

    def test_the_same_reading_with_no_run_in_progress_still_will_not_fit(self):
        """The control: the check is not switched off, only deferred."""
        row = _rows(FakeProxmox(storage=self.MID_RUN))["vm-images-storage:vzdump-sda"]
        assert row["state"] == "will_not_fit"

    def test_the_run_ended_with_room_to_spare_is_ok(self):
        row = _rows(FakeProxmox(storage={"active": 1, "avail": 48.7 * GIB, "used": 97.9 * GIB}))[
            "vm-images-storage:vzdump-sda"]
        assert row["state"] == "ok"

    def test_a_running_backup_does_not_hide_an_unmounted_destination(self):
        row = self._with_run({"active": 0, "avail": 0})
        assert row["state"] == "inactive"

    def test_just_enough_room_fits(self):
        row = _rows(FakeProxmox(storage={"active": 1, "avail": 31 * GIB, "used": 34 * GIB}))[
            "vm-images-storage:vzdump-sda"]
        assert row["state"] == "ok"

    def test_a_percentage_does_not_decide_it(self):
        row = _rows(FakeProxmox(storage={"active": 1, "avail": 40 * GIB,
                                         "total": 400 * GIB, "used": 360 * GIB}))[
            "vm-images-storage:vzdump-sda"]
        assert row["state"] == "ok"

    def test_less_used_than_the_newest_images_is_images_missing(self):
        """The check that stands in for the listing an auditor cannot read."""
        row = _rows(FakeProxmox(storage={"active": 1, "avail": 140 * GIB, "used": 9 * GIB}))[
            "vm-images-storage:vzdump-sda"]
        assert row["state"] == "images_missing"

    def test_an_unmounted_destination_is_inactive(self):
        row = _rows(FakeProxmox(storage={"active": 0, "avail": 0}))[
            "vm-images-storage:vzdump-sda"]
        assert row["state"] == "inactive" and "not mounted" in row["detail"]

    def test_no_archive_size_yet_is_unsized_not_ok(self):
        row = _rows(FakeProxmox(tasks=[]))["vm-images-storage:vzdump-sda"]
        assert row["state"] == "unsized"

    def test_a_pool_whose_metadata_fills_is_reported(self):
        pools = [{"vg": "pve", "lv": "data", "lv_size": 348 * GIB, "used": 40 * GIB,
                  "metadata_size": GIB, "metadata_used": 0.85 * GIB}]
        row = _rows(FakeProxmox(pools=pools))["thin-pools"]
        assert row["state"] == "pool_filling" and "metadata 85%" in row["detail"]

    def test_the_live_pool_figures_read_as_measured(self):
        row = _rows(FakeProxmox())["thin-pools"]
        assert row["detail"] == "pve/data data 11%, metadata 1%"


class TestTheZfsPoolThatHoldsEveryVm:
    """B7: vmdata is sparse now, so it can overcommit, and when a ZFS pool
    fills every VM on it pauses at once. ALLOC/SIZE is the figure; Proxmox's
    percentage counts reservations (85 % when 8 % was written)."""

    SIZE = 996432412672            # vmdata, measured

    def _pool(self, fraction, health="ONLINE", frag=27):
        alloc = int(self.SIZE * fraction)
        return [{"name": "vmdata", "size": self.SIZE, "alloc": alloc,
                 "free": self.SIZE - alloc, "frag": frag, "health": health}]

    def _row(self, zfs):
        return _rows(FakeProxmox(zfs=zfs))["zfs-pool:vmdata"]

    def test_the_live_pool_reads_ok_with_alloc_over_size(self):
        row = self._row(None)
        assert row["state"] == "ok"
        assert "8.6% allocated" in row["detail"] and "frag 27%" in row["detail"]

    def test_eighty_percent_is_degrading_and_says_it_is_a_convention(self):
        row = self._row(self._pool(0.82))
        assert row["state"] == "pool_degrading" and "convention" in row["detail"]

    def test_near_the_reserve_writes_will_pause(self):
        """The reserve is 1/32 (29 GiB here); warned while the headroom above
        it is under 5 % of the pool, i.e. from about 92 % allocated."""
        row = self._row(self._pool(0.93))
        assert row["state"] == "pool_will_pause" and "PAUSES" in row["detail"]
        assert self._row(self._pool(0.91))["state"] == "pool_degrading"

    def test_the_reserve_is_a_thirty_second_capped_at_128_gib(self):
        assert J.zfs_slop(self.SIZE) == self.SIZE >> 5
        assert J.zfs_slop(10 * 1024 ** 4) == 128 * 1024 ** 3

    def test_an_unhealthy_pool_outranks_how_full_it_is(self):
        assert self._row(self._pool(0.10, health="SUSPENDED"))["state"] == "pool_unhealthy"

    def test_an_empty_answer_is_unknown_never_none(self):
        """This token has already been shown a listing that was hidden, not empty."""
        rows = J.zfs_rows({"ok": True, "data": []})
        assert [r["state"] for r in rows] == ["unknown"]


def test_health_carries_the_image_rows_in_its_headline():
    h = J.health(NOW, _runner(LOADED, _ok(NOW - 60)),
                 images=J.image_jobs(NOW, FakeProxmox(storage={"active": 0})),
                 settings=[], rotations=[])
    assert "vm-images-storage:vzdump-sda" in h["not_ok"]



# ---------------------------------------------------------------------------
# Register C28: a setting a guard depends on, empty on this install
# ---------------------------------------------------------------------------

GUARDS = {"kea_ztp_fragment": ["modules/nsot/ztp.py:497"],
          "syslog_host": ["modules/nsot/onboard.py:767"]}


def test_an_empty_guard_setting_is_a_row_naming_what_it_gates():
    """B15: a guard's setting (then the lab's sync script) was empty for three days and the
    first rotation to reach it was the one retiring an exposed credential."""
    rows = {r["unit"]: r for r in J.settings_rows(
        GUARDS, load=lambda: {"syslog_host": "192.0.2.10"})}
    assert rows["setting:kea_ztp_fragment"]["state"] == "unset_guard"
    assert "ztp.py:497" in rows["setting:kea_ztp_fragment"]["detail"]
    assert "not configured" in rows["setting:kea_ztp_fragment"]["detail"]
    assert rows["setting:syslog_host"]["state"] == "ok"


def test_an_unreadable_settings_file_is_unknown_not_everything_empty():
    from modules.config import SettingsUnreadable

    def _boom():
        raise SettingsUnreadable("JSONDecodeError")
    rows = J.settings_rows(GUARDS, load=_boom)
    assert [r["state"] for r in rows] == ["unknown"]


def test_a_scan_that_found_nothing_is_unknown_not_clean():
    rows = J.settings_rows({}, load=lambda: {})
    assert [r["state"] for r in rows] == ["unknown"]


def test_the_real_scan_covers_the_four_the_erasure_blanked():
    """Floor and anchors on the REAL map: the four found one at a time
    (clab_host, clab_sync_script, oxidized_url; yang_push_script by hand). oxidized_url left
    with Oxidized (Phase 3) and the two lab settings with the lab (C663): they gate nothing
    now. What it finds today is the ZTP fragment, the syslog host, the exporter's config and
    the hand-recorded one."""
    guards = J._guard_settings()
    assert len(guards) >= 4, guards
    for gone in ("oxidized_url", "clab_host", "clab_sync_script"):
        assert gone not in guards, gone
    for key in ("kea_ztp_fragment", "syslog_host", "yang_push_script"):
        assert key in guards, key


def test_health_carries_the_settings_rows():
    h = J.health(NOW, _runner(LOADED, _ok(NOW - 60)), images=[],
                 settings=J.settings_rows(GUARDS, load=lambda: {}),
                 rotations=[])
    assert "setting:kea_ztp_fragment" in h["not_ok"]
    assert "setting:syslog_host" in h["not_ok"]


def test_an_ok_row_states_the_window_it_was_judged_against():
    """"last success 1104 min ago" on a DAILY timer was read as a missed run,
    with nothing on the row to judge it by (2026-09-26). The row says why it
    is ok."""
    daily = {**JOB, "max_age_minutes": 50 * 60}
    s = J.job_status(daily, NOW, _runner(LOADED, _ok(NOW - 1104 * 60)))
    assert s["state"] == "ok"
    assert "(stale after 50 h)" in s["detail"], s["detail"]


def test_the_tls_fact_is_on_the_proxmox_rows_not_above_them():
    client = FakeProxmox()
    client.verify_tls = False
    rows = J.image_jobs(NOW, client)
    assert rows and all("TLS not verified" in r["detail"] for r in rows)
    verified = FakeProxmox()
    verified.verify_tls = True
    assert not any("TLS not verified" in r["detail"] for r in J.image_jobs(NOW, verified))


def test_nmas_jobs_quiets_only_the_proxmox_logger():
    import re
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "scripts", "nmas-jobs"), encoding="utf-8").read()
    assert re.search(r'^\s+logging\.getLogger\("modules\.integrations\.proxmox"\)\.setLevel\(logging\.ERROR\)',
                     src, re.M)
    assert "basicConfig" not in src and "logging.disable" not in src



class TestTheRunningVersion:
    """A mixed version (checkout moved, service not restarted) is a row, so it
    cannot persist unnoticed (the operator, 2026-09-27)."""

    def test_equal_is_ok(self):
        from modules import job_health
        row = job_health.version_rows(loaded="a" * 40, checkout="a" * 40)[0]
        assert row["state"] == "ok"

    def test_different_is_a_mixed_version_with_the_command(self):
        from modules import job_health
        row = job_health.version_rows(loaded="9" * 40, checkout="4" * 40)[0]
        assert row["state"] == "mixed_version"
        assert row["detail"].startswith("MIXED VERSION: checkout at 4444444444, "
                                        "service running 9999999999")
        assert "sudo systemctl restart flask-app.service" in row["detail"]

    def test_on_a_laptop_kit_the_remedy_is_the_kits_own_restart(self, monkeypatch):
        """C2521: a laptop kit has no flask-app.service; its mixed version names the kit's own
        restart and no host command."""
        from modules import installation_kind, job_health
        monkeypatch.setattr(installation_kind, "is_laptop_kit", lambda: True)
        row = job_health.version_rows(loaded="9" * 40, checkout="4" * 40)[0]
        assert row["state"] == "mixed_version"
        assert row["detail"].startswith("MIXED VERSION: checkout at 4444444444, "
                                        "Mercury running 9999999999")
        assert "flask-app.service" not in row["action"]["label"]
        assert "command" not in row["action"] and "systemctl" not in row["detail"]
        assert "this laptop kit's Mercury" in row["detail"]
        monkeypatch.setattr(installation_kind, "is_laptop_kit", lambda: False)
        host = job_health.version_rows(loaded="9" * 40, checkout="4" * 40)[0]
        assert host["action"]["command"] == "sudo systemctl restart flask-app.service"

    def test_unknown_is_not_ok(self):
        from modules import job_health
        row = job_health.version_rows(loaded="", checkout="4" * 40)[0]
        assert row["state"] == "unknown" and "not the same as ok" in row["detail"]
        assert "mixed_version" not in job_health.OK_STATES

    def test_the_real_process_reads_its_own_commit(self):
        from modules import job_health
        row = job_health.version_rows()[0]
        assert row["state"] in ("ok", "mixed_version", "unknown")
        assert row["unit"] == "running-version"


class TestEveryStateHasWords:
    """C288: `will_not_fit` reached Needs attention as "reads will_not_fit" in
    danger, because job health could write a state the page had no words for
    (eight such states, found by this scan). Every state literal job_health
    writes (a row's second argument, a dict's "state", a value assigned to
    `state`, and both branches of a conditional in those places) is either
    quiet (`OK_STATES`) or has its words and level in `attention._JOB_STATES`.
    States read from a record at run time (a rotation's own state) are outside
    a literal scan, and the page still draws those loud by name."""

    @staticmethod
    def _states():
        import ast

        tree = ast.parse(open(J.__file__, encoding="utf-8").read())

        def consts(v):
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                yield v.value
            elif isinstance(v, ast.IfExp):
                yield from consts(v.body)
                yield from consts(v.orelse)

        found = set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and len(node.args) >= 2
                    and getattr(node.func, "id", "") == "row"):
                found.update(consts(node.args[1]))
            elif isinstance(node, ast.Dict):
                for k, v in zip(node.keys, node.values):
                    if isinstance(k, ast.Constant) and k.value == "state":
                        found.update(consts(v))
            elif isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "state" for t in node.targets):
                found.update(consts(node.value))
        return found

    def test_the_scan_finds_the_states(self):
        states = self._states()
        assert len(states) >= 30, sorted(states)                # measured 32
        assert {"will_not_fit", "backup_running", "pool_filling", "not_configured"} <= states

    def test_every_state_is_quiet_or_has_words(self):
        from modules import attention
        unworded = sorted(s for s in self._states()
                          if s not in J.OK_STATES and s not in attention._JOB_STATES)
        assert unworded == [], unworded

    def test_will_not_fit_reads_as_words_not_its_name(self):
        from modules import attention
        words, level = attention._JOB_STATES["will_not_fit"]
        assert "will_not_fit" not in words and level == "warning"


class TestAGateVerdictIsTheCauseNeverItsAdvice:
    """C306 (2026-10-01): clab-sync was blocked by the freshness gate for r3,
    and its row quoted the gate's ADVICE ("A curl from the NMAS host is
    refused (no Access assertion) ..."), which read as the job being locked
    out of the app. The 22:06 run's own lines, from the host's journal."""

    RUN_2206 = [
        "Map: 9 device(s) from http://192.0.2.10:5000",
        "All files converted and validated.",
        "BLOCKED: r3",
        "Either save a saved config for what is on the device, or authorise this exact divergence:",
        "  POST /freshness/authorise {device, fingerprint, reason} as a verified person, "
        "through the tunnel.",
        "  A curl from the NMAS host is refused (no Access assertion), and there is no screen "
        "for it yet (register D9).",
        "9 of 9 checked: 8 approved, 1 unapproved, 0 poll race, 0 authorised, 0 inconclusive",
        "  STOP r3     unapproved",
        "REFUSED - one or more devices carry a change nobody approved.",
    ]

    def _journal(self):
        return "\n".join(
            [_line(NOW - 3, "systemd[1]: Starting clab-sync.service - Sync Oxidized configs...")]
            + [_line(NOW - 2, f"clab-sync[3208867]: {l}") for l in self.RUN_2206]
            + [_line(NOW, "systemd[1]: clab-sync.service: Main process exited, code=exited, "
                          "status=1/FAILURE"),
               _line(NOW, "systemd[1]: clab-sync.service: Failed with result 'exit-code'.")])

    def test_the_blocked_verdict_is_quoted(self):
        s = J.job_status(JOB, NOW, _runner(LOADED, self._journal()))
        assert s["last_error"] == "BLOCKED: r3"

    def test_blocked_in_prose_is_not_a_verdict(self):
        assert not J._NAMES_A_FAILURE.search("the port was blocked by nothing")
        assert J._NAMES_A_FAILURE.search("BLOCKED: r3")

    def test_a_device_the_baseline_does_not_hold_is_quoted(self):
        """Plan item 4: the sync builds from the earned baseline and exits 3
        naming a device it built nothing for; every other device is written."""
        lines = ["Map: 9 device(s) from http://192.0.2.10:5000",
                 "Building from baseline/20261001T235242Z (abcdef0123); credentials from each "
                 "device's current",
                 "r7   NOT BUILT - baseline/20261001T235242Z holds no golden for r7 (onboarded "
                 "since, or renamed): earn a new baseline (Save All) to build its file",
                 "All files converted and validated.",
                 "Startup-configs updated for 1 of 1 lab(s)."]
        journal = "\n".join(
            [_line(NOW - 3, "systemd[1]: Starting clab-sync.service - Sync Oxidized configs...")]
            + [_line(NOW - 2, f"clab-sync[1]: {l}") for l in lines]
            + [_line(NOW, "systemd[1]: clab-sync.service: Main process exited, code=exited, "
                          "status=3/NOTIMPLEMENTED"),
               _line(NOW, "systemd[1]: clab-sync.service: Failed with result 'exit-code'.")])
        s = J.job_status(JOB, NOW, _runner(LOADED, journal))
        assert s["last_error"].startswith("r7   NOT BUILT - baseline/20261001T235242Z holds no")
        assert not J._NAMES_A_FAILURE.search("it was not built yet")
        assert J._NAMES_A_FAILURE.search("UNPROVEN: Default has no earned baseline")


def test_a_stopped_heal_detect_pass_is_a_row_while_healing_is_on():
    """C2393: a dead runner stopped self-healing with nothing on screen. Its row is ok while it
    runs, or while healing is off on every network; not running while healing is on, it is
    stale, naming those networks and how it clears; networks that cannot be read say so."""
    from modules.heal import detect_read
    import pytest as _pt
    mp = _pt.MonkeyPatch()
    try:
        mp.setattr(detect_read, "_healing_on", lambda names: [n for n in names if n != "Off"])
        (row,) = J.heal_runner_rows(running=True, networks=["Lab"])
        assert (row["unit"], row["state"]) == ("self-healing:detect-pass", "ok")
        (row,) = J.heal_runner_rows(running=False, networks=["Off"])
        assert row["state"] == "ok" and "healing is off on every network" in row["detail"]
        (row,) = J.heal_runner_rows(running=False, networks=["Lab", "Off"])
        assert row["state"] == "stale" and row["list"] == "Lab"
        assert "decides nothing on Lab" in row["detail"] and row["action"]["label"]
        mp.setattr(detect_read, "_healing_on", lambda names: 1 / 0)
        (row,) = J.heal_runner_rows(running=False, networks=["Lab"])
        assert row["state"] == "unknown" and "ZeroDivisionError" in row["detail"]
    finally:
        mp.undo()
