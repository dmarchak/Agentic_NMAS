"""The wait registry: every sleep, timed wait and deadline in the product, declared (the
operator's standing rule R3, 2026-11-14: "no fixed waits. Every check takes only as long as it
needs ... Make it mechanical: a wait registry. Every sleep, settle, grace or timeout in the code
declares what it waits for and why. A test fails on an undeclared one.").

**One entry per function that waits**, keyed ``<path>::<function's qualified name>``
(``<module>`` at module level), as tests/test_wait_registry.py finds them: a call to a sleep, a
timed ``wait``/``join(timeout=)``, or a deadline. Each entry is
``{"waits_for", "why", "basis", "early", "constants"}``:

- *waits_for*: what it waits for, in a sentence;
- *why*: why that long;
- *basis* (one of `BASES`): ``measured`` (a measurement, its date in *why*), ``device timer``
  (read from the device's configuration), ``setting`` (a value a person sets, its name in
  *why*), ``reasoned`` (reasoned, not measured: *why* says from what), ``cadence`` (a
  background loop's interval: it waits for nothing but its next pass), ``caller`` (its length
  is its caller's argument: the caller's bound is the caller's own), ``measured each run`` (a
  bound computed from the run's own measurement) or ``unclassified`` (the full wait, safe by
  default: R3's rule for anything not classified);
- *early*: True when the wait ends as soon as what it waits for holds (a poll), False when it
  always runs its full length;
- *constants*: the constants its waits' lengths are named by.

**What is not here**: a bound on one call (``subprocess.run(timeout=)``, an HTTP client's
``timeout``) bounds a call that ends when it answers, and is not in the scan's population; the
lab tooling under ``lab/`` and the shell scripts are not scanned. tests/test_wait_registry.py
states what the scan assumes.

No side effects on import.
"""

BASES = ("measured", "device timer", "setting", "reasoned", "cadence", "caller",
         "measured each run", "unclassified")


def _w(waits_for: str, why: str, basis: str, early: bool, constants=()) -> dict:
    return {"waits_for": waits_for, "why": why, "basis": basis, "early": early,
            "constants": tuple(constants)}


#: The times self-healing gives a symptom after something its own check verified, each
#: ``{"seconds", "why", "basis"}`` (the shape of `PLAN_BOUNDS`' entries); no sleep waits on
#: one: each is a threshold a pass compares against.
HEAL_BOUNDS = {
    # The operator's item 4 (2026-11-15): an incident closes on its fix's own verified device
    # check; its alert still firing this long after is "the alert didn't clear after a
    # verified fix" (`attention._heal_alert_after_fix_rows`), never a reopened incident.
    "alert-after-fix": {
        "seconds": 300,
        "why": ("Grafana's Interface down rule is evaluated every 60 s and fires after 60 s "
                "pending (tests/fixtures/grafana/ruler.json: interval 1m, for 1m), so a "
                "cleared port's alert resolves within about two evaluations, 120 s; on the "
                "lab's err-disabled switch (2026-11-15) Prometheus read the port up at the "
                "21:30:01Z step, 40 s after its fix verified at 21:29:21Z. 2.5 times 120 s, "
                "rounded up to whole minutes: "
                "reasoned from the rule's timing and one reading, not measured over many"),
        "basis": "reasoned"},
    # The operator, 2026-11-16 (round 2, item 2): a heal's tail (its save, the whole
    # configuration read and the golden commit, the read again) still "running" this long after
    # Fixed did not finish: drawn and flagged, and recorded so at the next pass after a restart
    # (`heal.act.reap_tails`).
    "tail-finish": {
        "seconds": 120,
        "why": ("reasoned from the whole tail's parts, about 2.5 times their sum: measured, "
                "a router's save to startup 20 s and its saved config commit with the read again 6 s "
                "(the operator's rehearsal, 2026-11-16) and the whole configuration read "
                "9.3 s (a switch's, the slowest that day); not measured apart, the read again's "
                "own sign-in (that switch's 5.0 s taken for it), the batch's saved config commit and "
                "the receipts (their share of the 6 s is not split), so about 48 s x 2.5 = "
                "120 s. To be measured by the heal's laps (`records.laps`: tail: saved, tail: full running "
                "configuration, tail: saved config capture)"),
        "basis": "reasoned"},
    # The lead's round 2 (2026-11-16): an approved plan whose run has neither a record nor a
    # job this long after its approval did not start (`fixit.section.approve_lost`).
    "approve-start": {
        "seconds": 60,
        "why": ("reasoned, not measured: the approval's start (its job made, the plan previewed "
                "again, the run's record written at its approve step) has no measurement in "
                "the records; the nearest measured part is a plan's preflight, 25 s of a switch's "
                "87 s to a ready plan (2026-11-16), and 2.5 times that is about 60 s. The "
                "measurement owed: each run record's start less its approve line's time"),
        "basis": "reasoned"},
}


WAITS = {
    # ── The CLI grammar probe (C4382) ────────────────────────────────────────────────────
    "modules/cli_grammar_probe.py::_read_until": _w(
        "a device's help for one typed `show … ?` line to be redrawn (or the line confirmed "
        "empty after Ctrl-U), read every POLL_S until it is or the help's bound passes; then "
        "the walk stops with nothing more typed (`Unclear`, C4390)",
        "within `read_account_probe.RAW_WAIT` (30 s), the raw step's bound reused; the longest "
        "help measured on the first captures (a router and a switch, 2026-11-29) took 5.9 s",
        "measured", True, ("POLL_S",)),
    "modules/cli_grammar_probe.py::recover": _w(
        "after a help that did not come back and its Ctrl-U, or a Ctrl-U not applied within "
        "its wait, the line confirmed empty at a prompt and the device quiet for QUIET_S with "
        "it so, read every POLL_S; then the place is skipped (or, after a slow clear, walked), "
        "or past the bound the walk stops with nothing more typed (C4434)",
        "the help's own wait (`read_account_probe.RAW_WAIT`, 30 s), then QUIET_S (2 s), "
        "reasoned from a late help arriving in pieces with the prompt alone on the screen "
        "between them; the stalls themselves are unmeasured, each skip kept in the record",
        "reasoned", True, ("POLL_S", "QUIET_S")),
    # ── The emergency access backup (C2032) ──────────────────────────────────────────────
    "modules/job_health.py::breakglass_rows": _w(
        "a person to export the network's emergency access backup again after a rotation it "
        "misses: its row is a warning naming the deadline until BREAKGLASS_BEHIND_HOURS after "
        "the first such rotation, and danger past it; the next export clears it at once",
        "a day (24 h): one working day for a person to export it again, every rotation of "
        "that day in the same row; reasoned from the operator's sort of C2032 (2026-10-28: "
        "\"a Warning, Critical only past the deadline\"), which named no deadline, and taken "
        "under the Phase 7 mode (docs/STANDING_APPROVAL_LOG.md, 2026-12-18); no rate of "
        "exports exists to measure",
        "reasoned", True, ("BREAKGLASS_BEHIND_HOURS",)),
    # ── The heal and its operations ──────────────────────────────────────────────────────
    "modules/heal/act.py::read_symptom": _w(
        "a heal's symptom gone from its reader's store, looked at every POLL_SECONDS (2 s, a "
        "local read, so the wait ends within 2 s of the read that shows it gone) until gone "
        "or its kind's bound (SYMPTOM_SECONDS, or the heartbeat's own bound) passes",
        "each bound about 2.5 times what the symptom needs to clear, reasoned from the readers' "
        "intervals (SYMPTOM_SECONDS' comment); a cosmetic heal (R3, `readback_only`) reads it "
        "once and never waits",
        "reasoned", True, ("POLL_SECONDS",)),
    "modules/heal/act.py::hold_device": _w(
        "the device a heal acts on, or an Automatic fix's run (`command_plan_run.run`, C3915), "
        "to be free of another operation's hold, tried every HOLD_POLL_S with Stop everywhere "
        "and Off asked at each try, then held (the operator, 2026-11-16: \"Waiting on a lock is "
        "a declared wait, never an outcome\")",
        "the act's wait has no bound (the operator's round 2, 2026-11-17): it is drawn with "
        "HOLD_WAIT_S, 2.5 times the longest operation measured holding a device in a heal pass "
        "(a router's restore, 134 s from the switch-on, 2026-11-16, C3865), rounded up, and ends "
        "on Stop everywhere or Off; the runner's ends at RUN_HOLD_BOUND_S (840 s), under the "
        "fire's own 900 s wait for its job, nothing sent, naming the holder",
        "reasoned", True, ("HOLD_POLL_S", "HOLD_WAIT_S", "RUN_HOLD_BOUND_S")),
    "modules/heal/bounce.py::_held": _w(
        "the device's own revert timer to end, plus WATCH_PAST_S, when the bounce was not "
        "confirmed: the device reverts by itself and the watch reads it",
        "the revert timer the bounce configured on the device (TIMER_MINUTES, the operator's "
        "trial, C2425) and the trial's 3 minutes past it",
        "device timer", False, ("POLL_S",)),
    "modules/heal/bounce.py::_stable": _w(
        "the port to stay up through the network's flap window after the bounce",
        "the per-network setting heal_flap_minutes (10 minutes by default, 600 s): a port that "
        "flaps again inside it is not stable; the full window is waited, then the "
        "transitions read once",
        "setting", False),
    "modules/heal/bounce.py::_verify": _w(
        "the OSPF adjacency on the bounced port to reach FULL, read every POLL_S",
        "within OSPF_FULL_S, 2.5 times OSPF's 40 s default dead interval (reasoned, not "
        "measured)",
        "reasoned", True, ("POLL_S",)),
    "modules/heal/bounce.py::_watch": _w(
        "a new session to the device to open after the bounce, tried every POLL_S",
        "within SETTLE_BOUND_S, 2.5 times the larger measured settle (39 s, IOS's confirm "
        "path; the operator's trial, 2026-11-07, C2424)",
        "measured", True, ("POLL_S",)),
    "modules/heal/detect.py::_loop": _w(
        "the detect runner's next pass, or a wake",
        "PASS_SECONDS, a quarter of the lab's 120 s grace period, so a second read is made "
        "within 30 s of its due time",
        "cadence", True, ("PASS_SECONDS",)),
    "modules/heal/detect.py::stop": _w(
        "the detect runner's thread to end on stop",
        "5 s, reasoned: the thread is woken first and a pass ends quickly; the process stops "
        "either way",
        "reasoned", True),
    "modules/heal/diagnose.py::_read_all": _w(
        "the interval between two reads of an interface's error counters, so a rate is a "
        "difference",
        "DELTA_SECONDS, 10 s, section 19.3's figure; to be measured (H18)",
        "reasoned", False, ("DELTA_SECONDS",)),
    "modules/heal/diagnose_reach.py::_check_hop": _w(
        "the interval between a hop's two counter reads",
        "diagnose's DELTA_SECONDS, the same rate as `_read_all`",
        "reasoned", False, ("DELTA_SECONDS",)),
    "modules/heal/resubscribe.py::_close_and_wait": _w(
        "the device's telemetry connection that read Disconnecting to be gone after the "
        "collector's session was closed, read every GONE_POLL_S",
        "within GONE_BOUND_S, reasoned (the device's TCP stack sees the reset at once; six "
        "polls); the first run's took_s sets it (C3643)",
        "reasoned", True, ("GONE_POLL_S", "GONE_BOUND_S")),
    "modules/heal/resubscribe.py::_held": _w(
        "the device between removing every chosen receiver and adding them back",
        "WAIT_S, the operator's sequence: 13 s on the hand run that brought subscription 102 "
        "back, \"about 10 s\" (2026-11-08, C2838's amendment)",
        "measured", False, ("WAIT_S",)),
    # C3831: every chosen subscription's verify at once. `verify_each` sleeps until the next
    # one's round falls due; each `_verifying` keeps its own cadence and the one bound.
    "modules/heal/resubscribe.py::verify_each": _w(
        "every re-subscribed stream to be back, all verified at once: the sleep until the "
        "next subscription's round falls due (its DIRECT_POLL_S with the collector's bytes, "
        "else POLL_S)",
        "the earliest round due among the subscriptions still verifying; each ends as soon as "
        "its own checks pass, and all within the one VERIFY_BOUND_S from their shared start "
        "(2.5 times the 116 s measured from the re-add to the stream's data, 2026-11-08)",
        "measured", True, ("POLL_S", "DIRECT_POLL_S")),
    "modules/heal/resubscribe.py::_verifying": _w(
        "a re-subscribed stream to be back: the device's new connection and the collector's "
        "bytes growing on a new session (every DIRECT_POLL_S), or without the bytes today's "
        "three checks (every POLL_S)",
        "within VERIFY_BOUND_S, 2.5 times the 116 s measured from the re-add to the stream's "
        "data (MEASURED_BACK_S, 2026-11-08); ends as soon as the checks pass",
        "measured", True, ("POLL_S", "DIRECT_POLL_S", "VERIFY_BOUND_S")),
    # C3757 (path 2): a command plan's verify, each read polled or waited by a bound its
    # template names from PLAN_BOUNDS below (G7's recovery the first; never the bounce's 600 s).
    "modules/nsot/command_plan_run.py::_verify_item": _w(
        "one verify read of a command plan to hold: read every `poll` seconds until it holds "
        "within its `within` bound, or read once `after` its wait",
        "each bound is a PLAN_BOUNDS entry the plan's template names, its own why and basis "
        "there; a poll ends as soon as the read holds",
        "reasoned", True, ("PLAN_BOUNDS",)),
    "modules/ai/read_loop.py::_investigate": _w(
        "an iterative investigation's deadline: past it no further round of reads is asked, and "
        "the last pass answers with what was read (it never sleeps; the bound is checked after "
        "each round's reads)",
        "the feature's declared wall_s (AI troubleshooting's WALL_S, 240 s: a switch's press of "
        "2026-11-15 measured about 20 s a pass and under 2 s a read, four passes and nine reads "
        "about 100 s, 2.5x that), at most the loop's MAX_WALL_S",
        "reasoned", True, ("MAX_WALL_S",)),
    "modules/troubleshoot_job.py::_watch": _w(
        "an AI troubleshooting job's bound: its watchdog waits it out once, then ends the job if "
        "it still runs, recording the step it was in (the operator, 2026-11-15: \"Every AI job "
        "enforces its declared bound (240 s plus margin)\")",
        "the investigation's WALL_S (240 s) plus one call's longest time in the adapter "
        "(gateway.send_bound_s, 235 s), its last pass's, the margin",
        "reasoned", False, ("WALL_S",)),
    "modules/heal_notice.py::_cleared": _w(
        "an incident's symptom to stay quiet through the network's flap window before it is "
        "called cleared by itself",
        "the per-network setting heal_flap_minutes (10 minutes by default)",
        "setting", False),
    "modules/heal_notice.py::notice": _w(
        "the incident's diagnosis and analysis threads to finish, each up to its caller's "
        "wait, then one shared follow-up deadline",
        "the caller's diag_wait, wait_s and follow_s; each ends when its thread does",
        "caller", True),
    # ── Deploys and device operations ────────────────────────────────────────────────────
    "modules/pipeline.py::_neighbours_after": _w(
        "BGP's hold time, or OSPF's dead interval, to pass after the push, then one read of the "
        "neighbours: a session a change broke without resetting TCP reads Established until the "
        "one expires (C178), and an adjacency whose hellos no longer match reads FULL until the "
        "other does (C1958)",
        "the hold time configured on the device for each peer (`convergence.bgp_hold_times`, "
        "neighbor then group then process), IOS's 180 s when none is set; skipped for a "
        "program that cannot reach BGP (`verify_scope.bgp_reach`, R3); the longest dead interval "
        "configured (`convergence.ospf_dead_time`), IOS's 40 s at least, and only for a program "
        "that can stop hellos matching (`verify_scope.ospf_reach`)",
        "device timer", False),
    "modules/nsot/paired_deploy.py::verify_link": _w(
        "the longer of both ends' OSPF dead intervals to pass after the last push, then one "
        "read of the link's adjacency on both ends (C1958)",
        "the dead interval configured (`convergence.ospf_dead_time`), less what has passed "
        "since the push; only when an end's program can stop hellos matching",
        "device timer", False),
    "modules/nsot/convergence.py::wait_for": _w(
        "a protocol, an interface set or the route table to settle after a push, read every "
        "interval after an initial wait until it holds or the window ends",
        "the check's settle window (`window_for`: the installation's verify_settle_windows, "
        "inherited by every network; OSPF 45 s, BGP 60 s, RIP 90 s by default)",
        "setting", True),
    "modules/nsot/privileged.py::apply.work": _w(
        "a cleared ARP table to fill back to its count before, polled every second",
        "ARP_SETTLE, about 2.5 times the probe's one-second resolution (it measured 0 s at "
        "that resolution; no date kept)",
        "reasoned", True),
    "modules/nsot/privileged.py::send_clear": _w(
        "a cleared BGP session to verify, read every CLEAR_POLL_S",
        "within the plan's bound_s (the operation's measured bound, in its plan)",
        "caller", True, ("CLEAR_POLL_S",)),
    "modules/nsot/privileged.py::send_reset": _w(
        "a reset neighbour table to verify, read every RESET_POLL_S",
        "within the plan's bound_s (the operation's measured bound, in its plan)",
        "caller", True, ("RESET_POLL_S",)),
    "modules/nsot/restore_intent.py::ReplaceSession.settle": _w(
        "a timed replace's timer end and the bounce's settle bound, then no rollback pending, "
        "asked every POLL_S for up to WATCH_PAST_S, before the replace probe's repair or end, "
        "or Restore intent's hold, reads the device or ends",
        "the bounce's measured settle bound (SETTLE_BOUND_S, the revert-timer trial of "
        "2026-11-04 to 07) past the device's own timer, so a rollback still running is never "
        "read as the end; the poll ends as soon as nothing is pending (C4463, C4469's L2)",
        "measured", True, ("SETTLE_BOUND_S", "WATCH_PAST_S", "POLL_S")),
    "modules/nsot/restore_intent.py::ReplaceSession._read_to_prompt": _w(
        "a copy's answer after its filename is answered: the device's prompt back, or a "
        "prompt never answered, the channel read every COPY_POLL_S for up to COPY_READ_S",
        "the copy's read bound before C4473 (60 s), kept: a switch writes its flash in "
        "silence past a 2 s quiet read (Restore's first live run, 2026-12-06), its own time "
        "unmeasured until a run records each copy's seconds; the read ends at the prompt",
        "reasoned", True, ("COPY_READ_S", "COPY_POLL_S")),
    "modules/nsot/reload_op.py::_verify_read": _w(
        "a reloaded device's verify read to succeed, with pauses of VERIFY_PAUSES_S",
        "within VERIFY_BOUND_S, the operator's about 3 minutes (2026-11-01)",
        "measured", True),
    "modules/nsot/reload_op.py::_wait_for_ssh": _w(
        "a reloaded device to answer on SSH's port, tried every POLL_S",
        "within its caller's bound",
        "caller", True, ("POLL_S",)),
    "modules/device_reload.py::reload_device": _w(
        "the transport to close after a reload is sent, polled every poll",
        "the caller's poll and count",
        "caller", True),
    "modules/nsot/credential_rotation.py::verify_with_retry": _w(
        "one more proving login after a timeout, and a short backoff between other retries",
        "VERIFY_TIMEOUT_RETRY_S, about 2.5 times the 12 s the in-app verify of a lab switch "
        "took (2026-10-13 00:59 UTC, its constant's comment); the backoff 2 s, then 4 s, "
        "reasoned",
        "measured", False, ("VERIFY_TIMEOUT_RETRY_S",)),
    "modules/nsot/device_ops.py::acquire": _w(
        "a lock holder's record to be written, between probes of it",
        "PROBE_WAIT_S, 20 ms, reasoned: a holder writes its record right after it takes the "
        "lock (C987, CONCURRENCY_AUDIT R26)",
        "reasoned", True, ("PROBE_WAIT_S",)),
    "modules/nsot/fleet_change.py::run_waves": _w(
        "the settle between two waves of a fleet change",
        "the person's settle_s option for that change",
        "setting", False),
    "modules/nsot/logging_path.py::watch": _w(
        "each device's logging-path token to arrive in Loki, read every poll",
        "within the caller's wait after the last send",
        "caller", True),
    "modules/nsot/oob_onboard.py::_answering": _w(
        "the new key's settle, then the device to answer on SSH through the relay, tried "
        "every answer_every_s",
        "the onboarding's Timings: settle_until, then answer_bound_s",
        "caller", True),
    "modules/nsot/console_ztp.py::_Console.__init__": _w(
        "a console run's whole bound, as its deadline",
        "the caller's bound_s",
        "caller", True),
    "modules/nsot/console_transport.py::CommandBridge._closed": _w(
        "a closed bridge's exit status",
        "EXIT_WAIT_S, unmeasured: sshd sends the status with the close, so it is normally "
        "there already",
        "reasoned", True, ("EXIT_WAIT_S",)),
    "modules/nsot/ztp.py::dns_answerers": _w(
        "every answer to one broadcast DNS query on the segment",
        "the caller's timeout: every answerer is collected until it ends",
        "caller", False),
    "modules/nsot/ztp_relayed.py::unicast_answers": _w(
        "every answer to one unicast DNS query",
        "the caller's timeout: every answerer is collected until it ends",
        "caller", False),
    "modules/nsot/hooks.py::run_post_commit._runner": _w(
        "a post-commit hook's thread to finish",
        "the hook's own declared timeout",
        "caller", True),
    "modules/nsot/hooks.py::wait_for_hooks": _w(
        "every pending post-commit hook to finish",
        "the caller's timeout",
        "caller", True),
    "modules/connection.py::open_ssh": _w(
        "the pause before the one retry of an SSH connect that failed before anything was "
        "sent (C698)",
        "CONNECT_RETRY_PAUSE_S, 2 s, reasoned: long enough for a transient refusal to pass",
        "reasoned", False, ("CONNECT_RETRY_PAUSE_S",)),
    "modules/connection.py::session_reaper.worker": _w(
        "the idle-session reaper's next pass",
        "the reaper's interval",
        "cadence", False),
    # ── Background loops ─────────────────────────────────────────────────────────────────
    "modules/arrival_watch.py::_loop": _w(
        "the arrival watch's next look", "its interval (`_every`)", "cadence", False),
    "modules/attention_store.py::run": _w(
        "the next source due, or a wake, at least 0.2 s apart so a clock step cannot spin",
        "the soonest source's own cadence", "cadence", True),
    "modules/history_index.py::run": _w(
        "History's next source due, a debounce's end or a viewed network's refs check, or a "
        "wake, at least 0.5 s apart so a failing network cannot spin",
        "the soonest of SLOW_S, DEBOUNCE_S and HEAD_S, each the index's own cadence",
        "cadence", True),
    "modules/drift_check.py::DriftChecker._loop": _w(
        "the soonest network's drift check, or a trigger, at least once a minute",
        "each network's own schedule; a minute so a network added is noticed",
        "cadence", True),
    "modules/drift_check.py::DriftChecker.stop": _w(
        "the drift scheduler's thread to end on stop",
        "5 s, reasoned: the thread is triggered first", "reasoned", True),
    "modules/invalidation.py::heartbeat_loop": _w(
        "the next heartbeat to open pages",
        "HEARTBEAT_SECONDS, half the fastest reader's 60 s interval, so \"live updates "
        "stopped\" is drawn within 75 s",
        "cadence", False, ("HEARTBEAT_SECONDS",)),
    "modules/nsot/scheduled_rotation.py::_loop": _w(
        "the rotation timer's next tick",
        "TICK_SECONDS, a twelfth of the shortest (whole-hour) preferred window",
        "cadence", False, ("TICK_SECONDS",)),
    "modules/prometheus_targets.py::_keeper_loop": _w(
        "an inventory change to regenerate the targets, or the backstop; then a debounce",
        "KEEPER_BACKSTOP_SECONDS, the job-health reader's own 300 s interval; "
        "KEEPER_DEBOUNCE_SECONDS so a burst of writes is one regeneration",
        "cadence", True, ("KEEPER_BACKSTOP_SECONDS", "KEEPER_DEBOUNCE_SECONDS")),
    "modules/reader_job.py::_loop": _w(
        "a reader's next run: its interval, or its backoff while its dependency is not "
        "answering (rule 14)",
        "each reader's declared interval and start grace", "cadence", True),
    "modules/reader_job.py::_supervise_loop": _w(
        "the supervisor's next look at the reader threads",
        "SUPERVISE_EVERY_SECONDS, the shortest reader interval (5 s)",
        "cadence", True, ("SUPERVISE_EVERY_SECONDS",)),
    "modules/reader_wakes.py::_after.go": _w(
        "a reader's run in progress to end before a wake runs it, polled every 0.5 s",
        "AFTER_BOUND_S, 2.5 times the slowest reader's measured run (8 to 9 s, 2026-09-28) "
        "rounded up to a minute",
        "measured", True, ("AFTER_BOUND_S",)),
    "modules/reader_wakes.py::wait_for_holds": _w(
        "an operation's held devices to be released before a scheduled run of a reader that "
        "signs in to devices, asked every HOLD_POLL_S (C1513)",
        "HOLD_BOUND_S, 2.5 times the longest of ten heal batches measured on the host (197 s, "
        "2026-12-19), the bound a woken one keeps; past it the reader reads beside them",
        "measured", True, ("HOLD_POLL_S", "HOLD_BOUND_S")),
    # ── The AI ───────────────────────────────────────────────────────────────────────────
    "modules/ai/anthropic_adapter.py::send": _w(
        "the provider's asked wait before a retry",
        "the provider's retry-after, refused past MAX_WAIT_S", "reasoned", False),
    "modules/ai/gateway.py::_await_batch": _w(
        "a batch to end, its state read every BATCH_POLL_S",
        "within the batch's bound, which its words name", "reasoned", True,
        ("BATCH_POLL_S",)),
    "modules/ai/presses.py::_Slot.claim": _w(
        "a press's lock to come free, asked every POLL_S",
        "within the caller's wait_s", "caller", True, ("POLL_S",)),
    # ── The SDN controller and its apps ──────────────────────────────────────────────────
    "modules/apps/post_check.py::wait": _w(
        "the switches, the links and every enabled app's /health after a restart",
        "the caller's poll and bound, which the bound's words name", "caller", True),
    "modules/apps/sdk/mercury_app/__init__.py::egress": _w(
        "a destination's whole answer, read against the call's deadline (C2922)",
        "the app's timeout, at most MAX_TIMEOUT_S (the dns_blacklist contract's 10 s)",
        "caller", True),
    "modules/sdn/closed_loop.py::collect_threat_data": _w(
        "the interval between two port reads, so a rate is a difference",
        "the caller's interval", "caller", False),
    "modules/sdn/drivers/base.py::ControllerDriver._http": _w(
        "a controller's answer, retried while the deadline allows",
        "the connection's timeout, or a shorter one given", "caller", True),
    "modules/sdn/drivers/base.py::ControllerDriver._pause": _w(
        "the pause before a retried read", "RETRY_PAUSE, reasoned", "reasoned", False,
        ("RETRY_PAUSE",)),
    "modules/sdn/false_positives.py::read_live": _w(
        "the interval between two passes", "the caller's interval", "caller", False),
    "modules/sdn/flow_ops.py::counters": _w(
        "the interval between two counter samples", "the caller's interval", "caller", False),
    # The Lab 9 kit's meter keeper (C4150, merged 2026-11-23): one pass a cadence.
    "modules/sdn/flow_ops.py::start_meter_keeper.run": _w(
        "the meter keeper's next pass over recorded meters past their expiry",
        "METER_KEEPER_S, the SDN reader's own cadence", "cadence", False, ("METER_KEEPER_S",)),
    "modules/sdn/flow_ops.py::verify_installed": _w(
        "installed flows and meters to read back, a pause between reads",
        "the caller's reads and pause", "caller", True),
    # The Lab 9 kit's reroute read again (merged 2026-11-23): a press waits for the SDN
    # reader's run it asked for, checking READ_AGAIN_POLL_S apart, ended early when it lands.
    "modules/sdn/link_failure.py::read_flows_again": _w(
        "the SDN reader's read again that a press asked for, checked READ_AGAIN_POLL_S apart",
        "the reader's own bound (`reader_job.answer_bound`, 2.5 times its measured runs), or "
        "READ_AGAIN_FALLBACK_S, the reader's interval, when it has none",
        "measured each run", True, ("READ_AGAIN_POLL_S", "READ_AGAIN_FALLBACK_S")),
    "modules/sdn/loop.py::schedule": _w(
        "the SDN loop's next pass, or its stop", "the loop's interval", "cadence", True),
    "modules/sdn/openflow_config.py::agent_reads_back": _w(
        "the switch's agent to read the configuration back, VERIFY_READS reads apart",
        "VERIFY_PAUSE, reasoned", "reasoned", True, ("VERIFY_PAUSE",)),
    "modules/sdn/openflow_config.py::seen_by_controller": _w(
        "the controller's switch list to hold the datapath, VERIFY_READS reads apart",
        "VERIFY_PAUSE, reasoned", "reasoned", True, ("VERIFY_PAUSE",)),
    "modules/jobs/mutate.py::run_mutants": _w(
        "a mutation step's whole bound, as its deadline",
        "the per-mutant bound from the run's own fleet snapshot times the mutants chosen",
        "measured each run", True),
    "modules/jobs/runner.py::_Watch.__enter__": _w(
        "a job's code bound, as its deadline", "the caller's bound", "caller", True),
    # ── Host helpers and scripts ─────────────────────────────────────────────────────────
    "deploy/collector/mercury-collector-close::close": _w(
        "a closed session to be gone from `ss`, read every GONE_POLL_S",
        "within the helper's GONE_BOUND_S, reasoned (C3115: the kernel aborts the socket "
        "before `ss -K` returns)",
        "reasoned", True, ("GONE_POLL_S",)),
    "deploy/collector/mercury-collector-close::sleep": _w(
        "the helper's one sleep, for `close`'s read-back", "its caller's (`close`)",
        "caller", False),
    "deploy/controller/mercury-ryu-apply::restart": _w(
        "Ryu to answer after its unit restarts, polled every POLL_S",
        "within UP_BOUND_S, 2.5 times the 30 s within which Ryu answered after its process "
        "started, measured at the controller's reboot test of 2026-11-11",
        "measured", True, ("POLL_S",)),
    "scripts/nmas-ci-dispatch::dispatch": _w(
        "a dispatched run to appear in the runs list, asked every START_POLL_S",
        "for up to START_BOUND_S: run #4's dispatch showed within about 10 s (2026-10-14)",
        "measured", True, ("START_POLL_S",)),
    "scripts/nmas-deploy::_wait_for_ci": _w(
        "the exact sha's CI verdict, asked every WAIT_POLL_S",
        "within WAIT_BOUND_S, which its words name; 110 s keeps a run's calls few",
        "reasoned", True, ("WAIT_POLL_S",)),
    "scripts/nmas-deploy::_wait_for_a_run": _w(
        "GitHub to register a run for a commit just pushed, asked every REGISTER_POLL_S",
        "within REGISTER_BOUND_S, 2.5 times the 12 s within which runs #2684 to #2692 were "
        "created after their commit (measured 2026-12-16, C1721)",
        "measured", True, ("REGISTER_POLL_S",)),
    "scripts/nmas-deploy::fetch_retrying": _w(
        "another fetch into the same checkout (the ci_agreement reader's of the gate's notes, "
        "C4612; another of origin's branches, C4676) to release a ref's lock, "
        "NOTES_LOCK_WAIT_S between NOTES_LOCK_TRIES tries",
        "2.5 times a round trip to origin from Mercury's host (git ls-remote, 0.92 to 1.05 s "
        "over five reads, 2026-12-22, C4612)",
        "measured", False, ("NOTES_LOCK_WAIT_S",)),
    "scripts/nmas-deploy::restart_checkout_units": _w(
        "each restarted unit to run a new main process", "the caller's timeout and interval",
        "caller", True),
    "scripts/nmas-deploy::wait_for_ready": _w(
        "the app's /health to say ready after its restart", "the caller's timeout and interval",
        "caller", True),
    "scripts/nmas-deploy::wait_for_running": _w(
        "the app to answer from a process that restarted", "the caller's timeout and interval",
        "caller", True),
    "scripts/nmas-gate::run_bounded_to_file": _w(
        "the gate's suite process, then a TERM's 10 s grace",
        "the caller's bound (the suite's measured bound)", "caller", True),
    "scripts/nmas-harness::wait_ready": _w(
        "every bridge connected to the controller, read every POLL_S",
        "within READY_BOUND_S, 2.5 times the 4.9 s measured on the laptop (2026-11-07), "
        "rounded up to 20 s", "measured", True, ("POLL_S",)),
    "scripts/nmas-netbox-backup::_Session.close": _w(
        "psql to exit after its COMMIT", "30 s, reasoned: it exits on its input closing",
        "reasoned", True),
    "scripts/nmas-netbox-restore-test::restore_and_count": _w(
        "the scratch postgres to answer pg_isready, then its entrypoint's one restart",
        "1 s polls; then a fixed 2 s for the restart after init, unclassified: the full wait, "
        "safe by default",
        "unclassified", False),
    "scripts/nmas-post-deploy-check::detection_lines": _w(
        "detection's first good read since the start, asked every DETECTION_POLL_SECONDS",
        "detection reads every 5 s", "cadence", True, ("DETECTION_POLL_SECONDS",)),
    "scripts/nmas-pregate::_bounded": _w(
        "a pre-gate step's process, then a 15 s grace after TERM", "the caller's bound_s",
        "caller", True),
    "scripts/nmas-pregate::run_hook": _w(
        "a hook's process", "the caller's bound_s", "caller", True),
    "scripts/nmas-pregate::wait_for_no_gate": _w(
        "a running gate to end before the tests start", "the caller's every_s and bound_s",
        "caller", True),
    "scripts/nmas-tier2-probe::measure": _w(
        "an ARP table, OSPF and BGP to come back after a probe's step, polled every 1 or 2 s",
        "the probe's own bounds: it measures how long each took",
        "reasoned", True),
    "scripts/nmas-workers::hold_full": _w(
        "free memory for the workers, asked every WAIT_EVERY_S", "within the caller's bound_s",
        "caller", True, ("WAIT_EVERY_S",)),
}


def _b(seconds: float, why: str, basis: str) -> dict:
    return {"seconds": seconds, "why": why, "basis": basis}


#: The bounds a command plan's verify names (`modules/nsot/command_plan.py`: ``poll``,
#: ``within``, ``after``), each declared here with its why, never a number in a template.
PLAN_BOUNDS = {
    # G7's recovery (C3712), carried from its own verify unchanged.
    "errdisable-poll": _b(3, "how often the recovered port's status is read", "reasoned"),
    "errdisable-connect": _b(
        55, "measured 2026-12-08 on Mercury's host, its run records (C3741): 26 recoveries "
            "verified, each verify step 13.2 to 32.0 s with its 10 s quiet wait inside, so a "
            "port connected in at most about 22 s after no shutdown; 2.5 times that is 55 s",
        "measured"),
    # The lost stream's ladder, rung 3 (the operator, 2026-11-16; telemetry-stack-restart).
    "telemetry-poll": _b(5, "how often the receivers and the collector's session are read: "
                            "the re-subscribe's direct poll (resubscribe.DIRECT_POLL_S)",
                         "reasoned"),
    # ONE wait for the stream's return (the review of 2026-11-16: the plan's one verify item,
    # `telemetry.stream_back`, so the drawn bound is the real one).
    "telemetry-back": _b(
        290, "UNMEASURED for rungs 2 and 3: a subscription recreated or the NETCONF-YANG "
             "processes restarted have not been timed. Borrowed from the re-add: 2.5 times "
             "the 116 s a re-added receiver took to stream again (measured 2026-11-08, "
             "resubscribe.MEASURED_BACK_S; resubscribe.VERIFY_BOUND_S). "
             "scripts/nmas-telemetry-reset-probe measures each rung on a test router, and this bound "
             "becomes 2.5 times the longer measured return", "reasoned"),
    "errdisable-quiet": _b(
        10, "five 2 s BPDU hellos: a guard that trips again does so inside it; reasoned, not "
            "measured", "reasoned"),
}
