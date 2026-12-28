"""reader_wakes.py

An operation that resolves a Needs attention cause re-reads, AT ONCE, the reader that reports
it (C539, the operator, 2026-10-06, bucket A).

A baseline was taken and "no baseline applies" stood until the baseline reader's next 300 s
cycle, and another person seeing it could take a second baseline: the operation's own result
was current, and the row naming the cause it had just resolved waited on a schedule. So every
operation's invalidation keys, the ones a mutating route declares (`invalidation.DECLARED`) and
the ones a job announces (`invalidation.ANNOUNCERS`), now wake each reader whose answer they
change, and that reader's announcement redraws the row for every viewer.

**One table, by reader** (:data:`WOKEN_BY`): each reader of a store Mercury's operations write
names the keys of those operations; each reader of outside state only names why nothing Mercury
does changes its answer (:data:`NOT_WOKEN`). Every registered reader is in exactly one of the
two (`tests/test_reader_wakes.py`), so a new reader declares its wakes the day it is written.

**A run in progress may have read before the write.** A wake that finds one waits for it and
runs once more, so the answer stored last is read after the operation.

**One run per burst** (the operator's overnight item 9, 2026-11-12: "A fix made through Mercury
re-runs the check that raised its row"): an operation announces many times as it goes (a heal's
steps, a deploy's devices), and each announcement woke every reader its keys name, so an hourly
NetBox read could run several times for one fix. A wake now marks the reader, and the reader
runs once `DEBOUNCE_S` after the first mark of its burst, through `reader_job.request_run` (its
own run path, recorded `after_operation` with every operation of the burst named), the same
debounce Needs attention's store gives the sources it recomputes. A mark after the run has
started opens the next burst, so the answer stored last is still read after the last write.

**A reader that signs in to devices waits while an operation holds one** (C1513): such a
reader opened a session beside a deploy's own, and the deploy's sign-in timed out
(2026-10-22). A batch's own device moves wake nothing since C4233, but a commit or another
operation's end still does while a deploy runs. While any device is held, the reader's burst
stays open (`SIGNS_IN`, `_waits_for_a_hold`), and it reads once the last hold is released.
Its own schedule waits the same way, at the same poll and bound (`wait_for_holds`, from
`reader_job._loop`, 2026-12-28): a scheduled run beside an operation was the part left.

**Readers that sign in take turns** (C1513): two of them started together opened two sessions
to every device in the same seconds, all crossing the device the rest are reached through, and
that device's own sign-in timed out in 35% of such runs against 8% of one reader's alone
(measured on the host over 7.4 days, 2026-12-19). Every run of one, scheduled or asked for,
takes the one turn there is (`sign_in_turn`, from `reader_job.run_once`).

A wake runs only where the readers run (`reader_job.running`): the app starts them; a CLI, a
test or another process asks nothing, as `/jobs/finished` does.
"""

import contextlib
import functools
import logging
import threading
import time

log = logging.getLogger(__name__)

#: Every key a History source's writers announce (`invalidation.history_keys()`, written out
#: here so this table imports nothing): the timeline's readers wake on each, so a record of
#: any source reaches History's default page and Activity's bars on its write, never on the
#: 300 s timer (C4653: 25 of these 39 were missing, among them settings, reads, privileged
#: and alerts). Measured on the host, 2026-12-23: a run of history-newest took 3.4 s and of
#: activity-days 2.3 s; the keys added carried about 30 records a week, each a person's write.
HISTORY_RECORDS = (
    "acknowledgements", "ai_calls", "alerts", "app_version", "approvals", "baselines",
    "breakglass", "console_ztp", "controller_deploy", "credentials", "deploy_job",
    "device_state", "diagnosis", "fault_drills", "goldens", "heal_decisions", "host_keys",
    "intent", "inventory", "netbox", "notifications", "nsot_export", "pending", "privileged",
    "read_account_probe", "reads", "reload", "remote", "restarts", "restore_intent", "reveals",
    "rolled_back", "rotation", "saved_plans", "saved_views", "sdn", "settings", "templates",
    "topology")

#: reader -> the invalidation keys of the operations that change its answer, each because it
#: reads a store those operations write (its `endpoints` name the store).
WOKEN_BY = {
    # Activity's bars (the UX fork's step 12b): each network's timeline, which every record
    # Mercury writes joins.
    "activity-days": HISTORY_RECORDS,
    # committed host_vars at HEAD: an intent commit moves the adjacencies intent implies; a
    # settings change can move the Prometheus it reads.
    "adjacencies": ("intent", "settings"),
    # Loki's syslog and the inventory it attributes lines by: a list's devices change with the
    # inventory; Loki by settings.
    "adjacency-log": ("inventory", "settings"),
    # the baseline tags, and the goldens and intent at each, against the credentials held now:
    # a baseline taken, a golden or intent commit, a credential changed or rotated.
    "baseline-usability": ("baselines", "goldens", "intent", "credentials", "rotation"),
    # C1693: each network's committed host_vars at HEAD, judged for the round trip: an intent
    # commit (Normalise's, or any edit, which saves in Mercury's own formatting) clears a row.
    "intent-format": ("intent",),
    # C1822: each network's measurements and committed intent as the Devices list reads them,
    # its last drift run and its self-healing incidents: a capture's, deploy's or save's
    # golden, an intent or template commit, a drift run, or a heal's decision (which announces
    # drift and heal_decisions) moves a departure.
    "intent-departs": ("goldens", "intent", "templates", "drift", "heal_decisions"),
    # Board R: each network's committed intent and goldens, its inventory and the credential
    # store's read-only account names: an Add or any intent commit, a deploy's or a capture's
    # golden, an import, an account set or a profile changed. Never woken by `read_account`,
    # the key it announces itself.
    "read-account-coverage": ("intent", "goldens", "inventory", "credentials",
                              "read_account_probe"),
    # the rotation record and the credential store's metadata; NetBox, Proxmox and TLS by
    # settings.
    "credential-health": ("credentials", "rotation", "settings"),
    # the band acknowledgements it re-reads each series for (C433, C533); Grafana by settings.
    "grafana-alerts": ("acknowledgements", "settings"),
    # each network's committed goldens (its management path) and inventory; Prometheus by
    # settings.
    "drained": ("goldens", "inventory", "settings"),
    # C3166: Coverage's grid, from each network's committed saved configs, intent, templates
    # (what a device's template renders) and monitoring profile (a settings commit), and the
    # inventory's devices.
    "coverage-fleet": ("goldens", "intent", "templates", "inventory", "settings"),
    "grafana-dashboards": ("settings",),
    "coverage-reporting": ("settings",),
    "platform-facts": ("settings",),
    # each integration's health endpoint, by settings.
    "integrations": ("settings",),
    # each network's SDN controller connections (the `sdn_controllers` settings group): a
    # connection saved or removed (`settings`) is read at once, not at the next 30 s. Never
    # woken by `sdn`, the key this reader announces itself, which would wake it in a loop.
    "sdn-controllers": ("settings",),
    # C2766: each recorded controller's host against its deploy's record: a controller app
    # deploy announces `restarts` with its done (`invalidation.ANNOUNCERS`'s controller-deploy),
    # so a deploy's new record is read at once, not at the next 5 minutes; a connection saved or
    # removed by settings. Never woken by `controller_deploy`, the key this reader announces
    # itself, which would wake it in a loop; the SDN reader's `sdn` moves its due rule, read
    # at its own interval.
    "controller-drift": ("restarts", "settings"),
    # Mercury's stores: the rotation record, the save records a persist and a deploy's save
    # write, the break-glass export log, its intact checks and drills, the credentials held.
    "job-health": ("rotation", "credentials", "device_state", "breakglass"),
    # each lab startup file against the committed goldens.
    # NetBox's config contexts and the record of what Mercury modified there.
    "netbox-secrets": ("netbox", "settings"),
    # C1344: each device's committed golden against what NetBox holds of it, and the Topology
    # reader's stored LLDP: an import, an adoption or an onboarding's Verify writes NetBox
    # (`netbox`), a deploy or a save commits a golden (`goldens`), a device joins or leaves
    # (`inventory`), NetBox and the excluded VRFs by settings.
    "netbox-lag": ("netbox", "goldens", "inventory", "settings"),
    # C3166: NetBox's cables for each network on NetBox: an import or an adoption writes
    # NetBox (`netbox`, a cable among what it may add), a network's source moves with the
    # inventory, NetBox's address and token by settings.
    "netbox-cables": ("netbox", "inventory", "settings"),
    # C2973: the hosts each SDN network shows against NetBox's: a hosts write, an import or a
    # removal writes NetBox (`netbox`); a network's source moves with the inventory; NetBox's
    # address and token by settings.
    "hosts-found": ("netbox", "inventory", "settings"),
    # C2562: the devices NetBox holds as Planned and no network has yet: Plan a device and an
    # import write NetBox, Create and Abandon begin and end an onboarding (`pending`), Verify
    # and a retirement move the inventory, NetBox's address and token by settings.
    "netbox-planned": ("netbox", "pending", "inventory", "settings"),
    # C3166: the heartbeat windows' re-measure, from each network's committed intent (its
    # syslog block decides who is told to heartbeat), the inventory (a retirement drops a
    # device's rule), and Loki, Prometheus and the heartbeat interval by settings.
    "heartbeat-plan": ("intent", "inventory", "settings"),
    # C3166: a device page's Overview, from each network's repository: a commit of a saved
    # config, intent or the template library, a drift run (its intent state), the inventory
    # (a device added or retired) and settings (the stale-after rule, a network's profile).
    "device-overview": ("goldens", "intent", "templates", "drift", "inventory", "settings"),
    # C3166: a device page's Performance checks: a saved config (the model a platform rule
    # reads, the subscriptions telemetry panels fold by), intent, the inventory (a device added
    # or retired) and settings (the device dashboard, its variable, Grafana's address).
    "device-folds": ("goldens", "intent", "inventory", "settings"),
    # C3166: History's timeline as it opens, the same timeline Activity's bars count: every
    # operation's record joins it.
    "history-newest": HISTORY_RECORDS,
    # the planned-restart windows a person declares; Prometheus by settings.
    "restarts": ("restarts", "settings"),
    # C906: the planned windows that expect new host keys; TIME closes a window, but a window
    # recorded with a start in the past (a correction) may be closed the moment it is declared.
    "host-key-windows": ("restarts",),
    # each network's receipts file and the records database's table: a deploy or restore
    # writes a receipt (v2 announces deploy_job; today's routes declare device_state); a move
    # or move back switches the store (a settings write). A capture writes none.
    "records-check": ("deploy_job", "device_state", "settings"),
    # P.11's graph: committed host_vars at HEAD for the routing layers' intended adjacencies, the
    # inventory for its nodes; Prometheus by settings; a network's expected islands (Topology's
    # declare and withdraw invalidate `topology`).
    "topology-graph": ("intent", "inventory", "settings", "topology"),
    # C662: RIP and RIPng as the devices answer, for the devices whose committed host_vars
    # configure them (intent), their inventory rows and stored credentials; a deploy changes
    # what a device runs.
    "rip": ("intent", "inventory", "credentials", "deploy_job"),
    # The fleet's syslog per day from each network's Loki; a network's Logs retention and Loki
    # by settings. Nothing Mercury does writes Loki's lines.
    "logs-summary": ("settings",),
    # C4570: a classification recorded or withdrawn changes which messages are counted; Loki
    # by settings.
    "known-noise-rate": ("acknowledgements", "settings"),
    # The network's Kea, by settings. Board A also reads again after every reservation change:
    # the key joins this row with the operation that sends it (C529 step 2).
    "dhcp": ("settings", "dhcp"),
    # A reservation or a subnet change can make a discovered device a picked one.
    "ztp-discovery": ("settings", "dhcp"),
    # Create, Verify and Abandon add or end a pending onboarding; a reservation moves a ZTP
    # device's stage (C1193).
    "onboarding-progress": ("pending", "settings", "dhcp"),
    # C1772: who is where, from each device's MAC table and ARP (inventory, credentials), the
    # trunks that locate nothing (intent), a deploy changing a port, and the leases that name
    # each host (dhcp).
    "endpoints": ("intent", "inventory", "credentials", "deploy_job", "dhcp"),
    # HEAD against the remote: also re-read by its own post-commit hook.
    "remote-publication": ("goldens", "intent", "templates", "remote"),
}

#: reader -> why no operation of Mercury's changes its answer.
NOT_WOKEN = {
    "app-pushed": "the application repository's origin: changed by a push to GitHub, read again "
                  "when an update's host job finishes (routes/update.py)",
    "ci-verdict": "GitHub Actions: changed by CI, never by an operation here",
    "scheduled-jobs": "GitHub Actions' scheduled runs: changed by GitHub's schedule, never by an "
                      "operation here",
    "ci-agreement": "GitHub Actions' push runs and the local CI runner's store: changed by the "
                    "two runners, never by an operation here",
    "reachability": "whether each device answers ICMP and SSH: read every 5 s, and no operation's "
                    "write changes it",
    "logs-tail": "the network's log store's last 15 minutes and each device's buffer: devices "
                 "write it, never an operation here; read every 5 s",
    "heal-detect": "the devices' configuration-change and link lines in the log store: devices "
                   "write them, never an operation here; read every 5 s for self-healing's "
                   "detection (C3330)",
    "deploy-follow-up": "whether a run's follow-up window is over: time ends it, never an "
                        "operation here; read every minute (C60)",
    "loki-labels": "the log store's labels and bounds: the log shipper and Loki's configuration "
                   "change them, never an operation here",
    "fleet-charts": "the metrics store's CPU, interface errors and traffic over the Overview's "
                    "ranges: the devices change them, never an operation here; read every 5 "
                    "minutes (the UX fork's step 10a)",
}


#: The readers that open a session to the devices themselves (`connection.open_ssh`).
SIGNS_IN = ("endpoints", "rip")
#: How often a burst waiting for a hold asks again: a read of the lock files, no device.
HOLD_POLL_S = 5.0
#: How long it waits before running anyway: 2.5x the longest of ten heal batches measured on
#: the host (197 s, 2026-12-19), beyond which the reader's own schedule reads beside it too.
HOLD_BOUND_S = 500.0
#: How long a run waits for another's turn before reading beside it: 2.5x the longest of the
#: 40 runs the two readers kept on the host (31.6 s, 2026-12-19), so a read that hangs delays
#: the other reader and never stops it.
TURN_BOUND_S = 80.0
_TURN = threading.Lock()


@contextlib.contextmanager
def sign_in_turn(name: str):
    """Holds the one turn the readers that sign in to devices share while *name*'s run reads;
    nothing to wait for when *name* is not one of them."""
    if name not in SIGNS_IN:
        yield
        return
    held = _TURN.acquire(timeout=TURN_BOUND_S)
    if not held:
        log.warning("reader %s: another reader that signs in to devices has read for over "
                    "%.0f s: reading beside it", name, TURN_BOUND_S)
    try:
        yield
    finally:
        if held:
            _TURN.release()


def wait_for_holds(name: str, stop, clock=None) -> float:
    """C1513: before a SCHEDULED run, a reader that signs in to devices waits while an
    operation holds one, as a woken one does (`_waits_for_a_hold`): it asks again every
    `HOLD_POLL_S` on *stop* (the scheduler's event, so stopping ends the wait) and reads anyway
    after `HOLD_BOUND_S`, saying so; holds that cannot be read put nothing off. The seconds
    waited, by *clock* (`_clock` when none is given)."""
    clock = clock or _clock
    since = clock()
    if name not in SIGNS_IN:
        return 0.0
    while not stop.is_set():
        try:
            from modules.nsot import device_ops
            held = device_ops.held_anywhere()
        except Exception as exc:                          # noqa: BLE001
            log.warning("reader %s: does not wait for the devices held (%s)", name, exc)
            break
        if not held:
            break
        if clock() - since >= HOLD_BOUND_S:
            log.warning("reader %s: waited %.0f s and %d device(s) are still held; it reads "
                        "beside them", name, HOLD_BOUND_S, len(held))
            break
        stop.wait(HOLD_POLL_S)
    return clock() - since


def _reader(name: str):
    from modules import reader_job
    return next((r for r in reader_job.readers() if r.name == name), None)


def readers_for(keys) -> list:
    """The readers *keys* wake, sorted."""
    keys = set(keys or ())
    return sorted(name for name, woken in WOKEN_BY.items() if keys & set(woken))


#: How long a wake waits for a run in progress before running anyway: 2.5x the slowest reader's
#: measured run (baseline-usability, 8 to 9 s for twelve tags, 2026-09-28) rounded up to a
#: minute, beyond which the run it waits on is the reader's own problem, and its row says so.
AFTER_BOUND_S = 60


def _after(reader, by: str, sleep=None, clock=None, spawn=None) -> None:
    """Wait for the run in progress (`request_in_flight`), then run once more: it may have read
    before the write. A scheduled run needs no wait: `run_once` takes the reader's lock, so a
    request queued behind it reads after it."""
    import time

    from modules import reader_job
    sleep = sleep or time.sleep
    clock = clock or time.monotonic

    def go():
        deadline = clock() + AFTER_BOUND_S
        while reader_job.request_in_flight(reader.name) is not None and clock() < deadline:
            sleep(0.5)
        reader_job.request_run(reader, by, kind="after_operation",
                               announce=reader_job.announce_via_page)
    if spawn is not None:
        spawn(go)
        return
    threading.Thread(target=go, name=f"wake-after:{reader.name}", daemon=True).start()


def debounce_s() -> float:
    """How long after the first wake of a burst its reader runs: Needs attention's own
    debounce (`attention_store.DEBOUNCE_S`, about 2 s: a heal's steps announce within a second
    of each other), so a fix's row is read again and recomputed on the same burst."""
    from modules import attention_store
    return float(attention_store.DEBOUNCE_S)


#: reader name -> the operations whose wakes this burst holds, in order (`wake`, `_fire`).
_BURSTS: dict = {}
_BURSTS_MU = threading.Lock()


def _timer(seconds: float, fn) -> None:
    t = threading.Timer(seconds, fn)
    t.daemon = True
    t.name = "reader-wake"
    t.start()


#: How a burst's end is scheduled: ``(seconds, fn)``. A daemon timer; a test replaces it.
_schedule = _timer
#: What a wait for a hold is measured by; a test replaces it.
_clock = time.monotonic


def _by_words(ops: list) -> str:
    """The operations of one burst, for the run's recorded cause (`trigger_words`)."""
    if len(ops) <= 3:
        return " and ".join(ops) if len(ops) <= 2 else f"{ops[0]}, {ops[1]} and {ops[2]}"
    return f"{ops[0]}, {ops[1]} and {len(ops) - 2} more"


def _waits_for_a_hold(name: str, since: float) -> bool:
    """True when *name* signs in to devices, an operation holds one or another such reader is
    reading, and the burst's end was put off (`_fire` again in `HOLD_POLL_S`), at most
    `HOLD_BOUND_S` after *since*: waiting for a turn after this look would miss a hold taken
    meanwhile. Holds that cannot be read, or a timer that cannot start, put nothing off."""
    if name not in SIGNS_IN:
        return False
    try:
        from modules.nsot import device_ops
        from modules import reader_job
        held = device_ops.held_anywhere()
        reading = _TURN.locked() or any(reader_job.request_in_flight(n) for n in SIGNS_IN
                                        if n != name)
        if not held and not reading:
            return False
        if _clock() - since >= HOLD_BOUND_S:
            log.warning("reader wake: %s waited %.0f s and %d device(s) are still held; it runs "
                        "beside them", name, HOLD_BOUND_S, len(held))
            return False
        _schedule(HOLD_POLL_S, functools.partial(_fire, name, since))
    except Exception as exc:                              # noqa: BLE001
        log.warning("reader wake: %s does not wait for the devices held (%s)", name, exc)
        return False
    return True


def _fire(name: str, since: float = None) -> bool:
    """The end of *name*'s burst: run it once, through its own run path; True when asked. A
    reader that signs in to devices first waits for those held, its burst still open."""
    from modules import reader_job

    if _waits_for_a_hold(name, _clock() if since is None else since):
        return False
    with _BURSTS_MU:
        ops = _BURSTS.pop(name, None)
    if not ops:
        return False
    by = _by_words(ops)
    try:
        reader = _reader(name)
        if reader is None:
            return False
        got = reader_job.request_run(reader, by, kind="after_operation",
                                     announce=reader_job.announce_via_page)
        if not got.get("started"):
            _after(reader, by)
    except Exception as exc:                              # noqa: BLE001
        log.warning("reader wake: %s after %s did not start (%s); its schedule holds",
                    name, by, exc)
        return False
    log.info("reader wake: %s re-read after %s", name, by)
    return True


def pending() -> dict:
    """The bursts not yet run: ``{reader: [operations]}`` (a copy)."""
    with _BURSTS_MU:
        return {k: list(v) for k, v in _BURSTS.items()}


def wake(keys, by: str) -> list:
    """Mark each reader *keys* wake that runs in this process, ``[names]`` marked: each runs
    once, `debounce_s` after the first mark of its burst. Never raises: a wake that cannot be
    marked is logged, and the reader's own schedule still holds."""
    from modules import reader_job

    woke, first = [], []
    for name in readers_for(keys):
        try:
            reader = _reader(name)
            if reader is None or not reader_job.running(name):
                continue
        except Exception as exc:                          # noqa: BLE001
            log.warning("reader wake: %s after %s was not marked (%s); its schedule holds",
                        name, by, exc)
            continue
        with _BURSTS_MU:
            ops = _BURSTS.get(name)
            if ops is None:
                _BURSTS[name] = [by]
                first.append(name)
            elif by not in ops:
                ops.append(by)
        woke.append(name)
    for name in first:
        try:
            _schedule(debounce_s(), functools.partial(_fire, name))
        except Exception as exc:                          # noqa: BLE001
            log.warning("reader wake: %s's run after %s could not be scheduled (%s); it runs "
                        "now", name, by, exc)
            _fire(name)
    return woke
