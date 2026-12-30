"""pipeline.py

The deployment pipeline with strict execution-order enforcement: nine numbered stages and two
saves after verify (8.2 and 8.5), the eleven entries of `_STAGE_TABLE` (C1583).

Required stage order (immutable):
  1. netbox_query       – fetch device inventory and intended config from NetBox
  2. template_render    – take the operator's confirmed command list; render nothing (C765)
  3. ci_gate            – validate rendered config locally; NO SSH before this passes
  4. pre_snapshot       – capture BGP neighbors, interface states, route table size
  5. config_diff        – diff rendered commands vs running config; abort if empty or
                          exceeds DIFF_LINE_THRESHOLD
  6. deploy             – push over Netmiko SSH; NETCONF (ncclient) only where the platform
                          map says the platform supports it and `netconf_enabled` does not
                          turn it off, SSH its fallback (`_push_config`); a command
                          plan's run always SSH (`ssh_only`); canary first
  7. post_snapshot      – capture the same metrics as Stage 4
  8. verify             – diff pre vs post snapshots; auto-rollback on failure
  8.2 save_startup      – save the running config once the change passed verify (C501)
  8.5 save_golden       – record what was actually pushed as the device's golden
  9. audit_log          – write structured JSON log (ALWAYS runs via finally)

Hard invariants enforced at runtime:
  • PipelineOrderError is raised if any stage fires out of sequence.
  • Stages 1-5 abort on PipelineStageError (no rollback needed — device untouched).
  • Stages 6-8 trigger rollback on PipelineStageError.
  • Stage 9 always runs regardless of outcome (try/finally in PipelineRunner.run).
  • SSH/NETCONF connections are opened only from Stage 4 onward (after CI gate).
"""

from __future__ import annotations

import difflib
import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional
from modules import filestore

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------

# Abort deploy if the number of new commands exceeds this.
DIFF_LINE_THRESHOLD = 200

# Routing neighbors: post-deploy neighbor count may not drop by more than this.
# Applies to whichever IGP/EGP is detected (BGP, OSPF, EIGRP, IS-IS).
#: 0 (C114, the operator's decision 2026-09-27). It was 1, checked as
#: `drop <= 1`, so any single loss passed WITHOUT opening the settle window,
#: including 1 -> 0: a device losing its only neighbour passed verify. The
#: settle window is the one mechanism for a transient drop: every loss is
#: re-polled for its protocol's window and fails only if it persists.
_NEIGHBOR_DROP_TOLERANCE = 0

# Routes: post-deploy route count must be >= (pre-deploy count × this fraction).
_ROUTE_RETENTION_MIN = 0.90

# Config types that install new routes — the route table is expected to GROW
# after these changes, so the retention check would produce false rollbacks
# and is skipped for them.  Operators can extend this list via
# params["skip_route_check"] = True on any individual run.
_ROUTE_INSTALLING_CONFIG_TYPES = frozenset({
    "ospf", "eigrp", "bgp", "mpls", "staticroute", "rsvpte",
})

# Interfaces: post-deploy up-interface count may not drop by more than this.
_INTERFACE_DOWN_TOLERANCE = 0

# Directory (under DATA_DIR) where JSON audit entries are written.
_AUDIT_DIR_NAME = "pipeline_audit"

# IOS config-mode patterns that are treated as dangerous and halt the CI gate
# unless explicitly whitelisted in params["allowed_dangerous"].
_DANGEROUS_PATTERNS: list[re.Pattern] = [
    re.compile(r"^\s*no\s+ip\s+address",                       re.IGNORECASE),
    re.compile(r"^\s*shutdown",                                 re.IGNORECASE),
    re.compile(r"^\s*no\s+router\s+(ospf|bgp|eigrp|isis)",     re.IGNORECASE),
    re.compile(r"^\s*crypto\s+key\s+zeroize",                  re.IGNORECASE),
    re.compile(r"^\s*erase\s+nvram",                           re.IGNORECASE),
    re.compile(r"^\s*reload",                                  re.IGNORECASE),
]

#: A line giving a privilege level a command: its mode, its level and the command.
_PRIVILEGE_LINE = re.compile(r"^\s*priv[a-z]*\s+(?P<mode>\S+)\s+(?:all\s+)?level\s+"
                             r"(?P<level>\d+)\s+(?P<command>\S.*)$", re.IGNORECASE)


def _opens_a_command(command: str) -> bool:
    """Is *command* a ``privilege`` line that gives accounts below level 15 a command that is
    not a read (C3515: ``privilege exec level 1 reload`` lets every account restart the
    device)? A read (`privilege_exec.READ_VERBS`) at any level is not, so the read-only
    account's own lines, which Mercury renders, need no reason; a configuration mode's command
    always is."""
    from modules.nsot.privilege_exec import READ_VERBS

    got = _PRIVILEGE_LINE.match(str(command or ""))
    if got is None or int(got["level"]) >= 15:
        return False
    return got["mode"].lower() != "exec" or got["command"].split()[0].lower() not in READ_VERBS


def is_dangerous(command: str) -> bool:
    """Does the CI gate halt on *command* unless a person authorised it with a reason? One
    answer, for the gate and for every preview that says so first."""
    return (any(p.search(command) for p in _DANGEROUS_PATTERNS) or _opens_a_command(command))


def dangerous_commands(commands) -> list:
    """Every command in *commands* that the CI gate treats as dangerous.

    Exposed so a **plan** can flag these before anyone confirms, rather than
    the gate discovering them at stage 3 with no way to authorise them. The
    gate compares ``cmd.strip()`` against the allow-list, so that is what is
    returned — the exact string an authorisation must name.
    """
    flagged = []
    for command in commands or []:
        if is_dangerous(command):
            flagged.append(command.strip())
    return flagged


# Lines stripped from running-config before diff (matches drift_check._SKIP_STARTSWITH).
_SKIP_STARTSWITH = (
    "! Last configuration", "! NVRAM config", "! No configuration",
    "! Golden config", "! Pre-change", "! Saved:", "! Source:",
    "Building configuration", "Current configuration",
    "ntp clock-period", "upgrade fpd", "version ",
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class PipelineError(Exception):
    """Base for all pipeline exceptions."""


class PipelineOrderError(PipelineError):
    """Raised when a stage is invoked out of the required sequence."""


class ConfirmedCommandsOverwritten(PipelineError):
    """Something tried to render a substitute for a confirmed command list."""


class PipelineStageError(PipelineError):
    """Raised by a stage handler to signal failure and halt the pipeline."""


def _why(exc: BaseException) -> str:
    """*exc* as a stage records it: its message, or its type when it carries none (C1497,
    `connection.failure_words`; imported when a stage fails, as this module imports the
    connection module)."""
    from modules.connection import failure_words
    return failure_words(exc)


# ---------------------------------------------------------------------------
# Shared context (mutable state passed through every stage)
# ---------------------------------------------------------------------------

def _list_of(ctx) -> str:
    """The device list this run belongs to: the one its caller carried, never a guess.

    Every production caller sets ``ctx.list_name``. A run naming none is refused, naming it
    (C1140): a deploy that has to guess which network it is writing to is a deploy that can
    write to the wrong one, so the installation's active list is never asked here.
    """
    if getattr(ctx, "list_name", ""):
        return ctx.list_name
    raise PipelineStageError(
        "the run names no network (its context's list_name is empty): the pipeline writes "
        "only to the network its caller carried and never guesses the active one")


@dataclass
class PipelineContext:
    """All state for one pipeline run, shared across all stage handlers."""

    # ---- Inputs (set before run) -----------------------------------------
    config_type:      str
    device_ips:       list[str]
    params:           dict                   # shared params (used when ip_params_map empty)
    ip_params_map:    dict                   # per-device param overrides: {ip: params}
    selected_devices: list[dict]             # raw device dicts from the device list
    connections_pool: dict
    pool_lock:        Any
    config_id:        str
    #: Which device list this run writes to. **Set once, by the originating
    #: request, and never re-derived.**
    #:
    #: The pipeline used to ask ``get_current_list_name()`` for this at three
    #: points, all of them *after* the push — including the golden commit. That
    #: function reads ``current_list`` out of a file on disk on every call, so
    #: it is neither per-request nor per-thread: any request that switches
    #: lists rewrites it. A deploy spans push plus a convergence settle window
    #: of 45s (OSPF), 60s (BGP) or 90s (RIP), and switching lists in the UI
    #: while waiting is one click — after which stage 8.5 committed network A's
    #: captured configs into network B's repository.
    #:
    #: ``allow_new=False`` masked this: a device B's manifest had never heard of
    #: failed identity resolution and the commit errored. That protection
    #: disappears exactly when it matters — two networks that both contain
    #: ``r1``, or both use the same management address, resolve cleanly and A's
    #: config is committed as B's golden.
    list_name:        str = ""

    # ---- Populated by stages ---------------------------------------------
    intended_config:   dict = field(default_factory=dict)  # Stage 1: NetBox data
    #: Set by a caller that has already decided the exact commands to send —
    #: the NSoT deploy path, where the operator confirmed this exact list.
    #: ``None`` means "nobody has decided yet, stage 2 should render".
    #: A non-None value makes :attr:`rendered_commands` *derive* from it, so
    #: stage 2 cannot overwrite the confirmed list even by assigning to it.
    confirmed_commands: dict = None
    #: Stage 2's own output. Reached only when nothing was confirmed.
    _rendered: dict = field(default_factory=dict, init=False, repr=False)
    ci_passed:         bool = False                         # Stage 3
    pre_snapshots:     dict = field(default_factory=dict)  # Stage 4: ip -> snapshot
    diff_summary:      dict = field(default_factory=dict)  # Stage 5: ip -> summary
    push_results:      dict = field(default_factory=dict)  # Stage 6: ip -> result
    post_snapshots:    dict = field(default_factory=dict)  # Stage 7: ip -> snapshot
    verify_result:     dict = field(default_factory=dict)  # Stage 8: ip -> result
    rollback_performed: bool = False
    #: ip -> what the device actually looked like after a failed push, diffed
    #: against the pre-change snapshot. Populated before any rollback runs.
    failure_state: dict = field(default_factory=dict)
    #: ip -> the IP SLA operations that same read-back found (recreate.operations),
    #: so a rollback restores only an operation the push reached. Kept apart
    #: from failure_state, which the result returns.
    failure_sla: dict = field(default_factory=dict)
    #: ip -> the exact rollback program sent, reported verbatim.
    rollback_commands: dict = field(default_factory=dict)
    #: ip -> why a rollback could not complete.
    rollback_failures: dict = field(default_factory=dict)
    #: Set by a batch: stage 8.5 hands its captures back instead of committing.
    defer_golden: bool = False
    #: Set by the paired deploy (C1908, C1909; `modules.nsot.paired_deploy`): stage 8.2 holds
    #: the save to startup, which runs (`save_held`) only once the LINK has verified too, since
    #: a device saved before its far end failed would keep the change across a reload whatever
    #: its rollback then did (C501's shape, one device further out).
    hold_save: bool = False
    #: ip -> the paired deploy's link as this end's verify leaves it (C1964;
    #: `paired_deploy.transient_for`): ``{"interface", "far", "ids": {"ospf": rid, "ospfv3":
    #: rid}, "line", "words"}``. On the FIRST end (``line`` True) that interface's line protocol,
    #: and its adjacency to the far end's router ID ON that interface where the link's verify
    #: judges it, are an expected transient between the two applies, judged only by the link's
    #: verify after both ends (`paired_deploy.verify_link`); on the second end only that
    #: adjacency, whose return would otherwise net against a loss elsewhere. This verify leaves
    #: them out of its comparison, before and after alike, and says so. Every other interface,
    #: and every other adjacency (the far end's router ID on another interface among them), is
    #: judged as ever.
    pair_transient: dict = None
    #: ip -> the links the program takes down, for its planned window (C2751; the operator's
    #: rule of 2026-11-08: a window for any link-affecting operation covers both ends of every
    #: link it touches): ``{"device", "interfaces", "far_ends": [(device, interface)], "by",
    #: "why", "error"}``, carried by the caller from the confirmed program and committed intent
    #: (`expected_effects.touched`, `neighbours.window_far_ends`), never derived here. Stage 5,
    #: as its last step, records the window (`restarts.record_planned`, restarting nothing)
    #: before the first push, and stops the run there, nothing sent, when it cannot; the run
    #: ends it as it ends. None, or no interfaces: no window.
    link_window: dict = None
    #: ip -> what stage 5 recorded for :attr:`link_window`: ``{"declared", "record", "words",
    #: "ended", "end_words"}``, for the result.
    link_window_record: dict = field(default_factory=dict)
    #: Coverage's combined deploy (artboard A2): every sent line is read back, quick or full,
    #: and a line not read back FAILS verify, so the program is rolled back as one (a quick
    #: verify's missing line only keeps it from passing, nothing rolled back for it).
    read_back_all: bool = False
    #: ip -> the device's rendered intent, for a scoped deploy that sends IP SLA lines (C713):
    #: verify compares the device's IP SLA operations afterwards with intent's, both ways
    #: (`ip_sla_policy.compare`), and any difference FAILS verify, so the program rolls back.
    expect_ip_sla: dict = field(default_factory=dict)
    #: Captures handed to the batch when :attr:`defer_golden` is set.
    golden_pending: list = field(default_factory=list)
    #: ip -> pushed lines the device rejected, so there was nothing to undo.
    rollback_not_undone: dict = field(default_factory=dict)
    #: ip -> rollback lines that would have tripped the CI gate, exempt by
    #: provenance. Recorded so the exemption is visible in the report.
    rollback_dangerous: dict = field(default_factory=dict)
    #: ip -> what the rollback ACHIEVED (C112): ``{"state", "detail",
    #: "remaining"}``, state one of ROLLBACK_STATES. A rollback that raised,
    #: or never ran, used to be drawn "rolled back".
    rollback_outcome: dict = field(default_factory=dict)

    # ---- Phase 3c: convergence and golden-save state ---------------------
    convergence:         dict = field(default_factory=dict)  # Stage 8: ip -> checks
    pending_convergence: list = field(default_factory=list)  # not-yet-converged notes
    #: Stage 8.2 (C501): ip -> {"ok", "error"}, the save to startup after verify passed, or
    #: ``{"ok": False, "held": True, "why"}`` when verify did not pass (C2701): not saved,
    #: waiting for a person, with verify's words.
    saved_startup:       dict = field(default_factory=dict)
    golden_result:       dict = field(default_factory=dict)  # Stage 8.5
    golden_skipped:      list = field(default_factory=list)
    #: Stage 8.5 (C2031): each typed secret the device's own form replaced, per device.
    secrets_captured:    dict = field(default_factory=dict)
    warnings:            list = field(default_factory=list)
    rolled_back_ips:     list = field(default_factory=list)
    deploy_failures:     list = field(default_factory=list)
    #: Sleep function used by the verify settle windows. Tests pass a no-op;
    #: a caller could pass one that shortens the wait. Defaults to real sleep.
    settle_sleep:        Any = None
    #: The clock the BGP hold watch measures with (C178). Tests pass one that
    #: advances when `settle_sleep` sleeps; defaults to `time.monotonic`.
    settle_clock:        Any = None
    #: ip -> when its push FINISHED, on `settle_clock` (C178): a BGP reading
    #: counts only once the hold time has passed since this moment.
    pushed_at:           dict = field(default_factory=dict)
    #: ip -> the routing protocols the TARGET intent declares (a deploy's
    #: committed intent, a restore's intent at the ref), or ``None`` when no
    #: intent is known. Carried by the caller, never derived: verify read
    #: its protocol list from the device's BEFORE state alone, so the
    #: protocol an operation exists to bring back was the one it could not
    #: check (C107's sibling, the operator's, C70 re-run 2026-09-27).
    declared_protocols:  dict = None
    #: ip -> `expected_effects.for_device`: the effects the program implies, derived from it
    #: and committed intent, exactly as the plan showed them (C506 phase 2). Verify leaves an
    #: adjacency the program is expected to drop out of the neighbour comparison.
    expected_effects:    dict = None
    #: ip -> ``{"units", "commands"}``: the removals a person selected (Mode B),
    #: the TAIL of the confirmed program. Verify reads back that each is gone;
    #: rollback undoes them by re-adding the device's own lines, never by
    #: `rollback_commands`, which would read a `no X` as never applied.
    removals:            dict = None
    #: ip -> the STORED capture the confirmed program was computed against (C78), or
    #: ``None`` when the caller computed against nothing stored. Stage 4 compares the
    #: running config it reads with it and sends nothing to a device that differs.
    confirmed_capture:   dict = None
    #: ip -> the config dialect that capture's program was computed for, or absent: stage 4
    #: asks it whether a device-only interface block is its measured default (C1383).
    capture_dialect:     dict = None
    #: ip -> why stage 4 found the device is not that capture (`deploy.device_against_capture`).
    drifted:             dict = field(default_factory=dict)
    #: ip -> the device-only lines stage 4 accepted as new hardware, ``[{"interface",
    #: "lines"}]`` (`deploy.device_against_capture`, C1383): for the receipt.
    new_hardware:        dict = field(default_factory=dict)

    # ---- A command plan (C3757, path 2; modules/nsot/command_plan_run.py) ------------------
    #: A transient plan's run (a bounce, a clear: net zero, the operator, 2026-11-15): its
    #: lines leave no configuration line, so verify reads none of them back (the plan's
    #: net-zero check stands for it, in :attr:`plan_verify`), stage 8.2 and 8.5 do not run
    #: (nothing to save, nothing new to record as a golden), and stage 7 reads no configuration
    #: after the push (`_post_config_not_read`: the net-zero check reads it).
    transient:           bool = False
    #: The push goes over SSH whatever the platform map and the host's NETCONF setting say
    #: (the review of 2026-11-16): a command plan's lines are measured as sent over SSH, and a
    #: plan that turns ``netconf-yang`` off would end its own NETCONF session, then be sent
    #: again by the SSH fallback. Every command plan run sets it (`command_plan_run.context`).
    ssh_only:            bool = False
    #: Checks run AFTER stage 5 and before the send (``hook(ctx) -> why or ""``, in order): a
    #: why stops the run there, nothing sent, recorded as the stage ``pre_apply``. A command
    #: plan's preconditions are the first; a later layer (a sandbox dry run) adds its own.
    pre_apply:           list = None
    #: ip -> the plan's verify (``hook(ctx, ip, pre, post) -> {"issues", "unreadable", ...}``),
    #: run inside stage 8 after its own checks: an issue fails verify and rolls back like any
    #: other; an unreadable read neither passes nor fails.
    plan_verify:         dict = None
    #: The caller's timing record (the operator, 2026-11-16: "where each second goes"): a
    #: list of ``(lap, epoch)`` each stage and each read inside one appends to as it ends
    #: (`lap`), kept by a command plan's run in its record; None keeps none.
    laps:                list = None
    #: ip -> the scope of stage 4's and stage 7's operational snapshots (the operator,
    #: 2026-11-16, decision 2 per R3; a command plan's run sets it,
    #: `command_plan_run.snapshot_scope`): ``{"rule", "words", "interfaces"}``. Only the
    #: ``access`` rule on a transient run narrows them (`_access_scope`); any other rule, or
    #: none, reads the full snapshots.
    snapshot_scope:      dict = None
    #: The caller's stage callback (the operator, 2026-11-16: verify drawn as its own step with
    #: its real seconds): ``on_stage(stage, event)``, *stage* a `STAGE_NAMES` name, *event*
    #: ``"start"`` as it starts, ``"end"`` when it completed, ``"failed"`` when it raised (before
    #: any rollback it starts). Notice only: what it returns is ignored and what it raises is
    #: logged, never the run's (`_notify_stage`). None, the default, calls nothing.
    on_stage:            Any = None

    # ---- One read, one session, and the heal's tail (the operator, 2026-11-16; C3864, C3865) -
    #: ip -> the running configuration the caller read moments before, holding the device from
    #: that read to the end of this run (a heal's read at apply, `heal.act.apply_decision`):
    #: stage 4 reads the device again before the push and compares that read with the capture
    #: (C78), so a change made from outside between the two is refused (C3967, the operator's
    #: decision 16, 2026-11-18: "add the re-read before the push"; it reverses item 4's "ONE
    #: read" of 2026-11-16 for that comparison). The read again is the configuration before;
    #: no interface sections are read in its place. None, the default, reads it at stage 4 as
    #: before.
    pre_read:            dict = None
    #: Stage 7 reads on the push's own session (item 4: "no second sign-in at stage 7"; item 5:
    #: "the after-snapshot keeps the push's session"), its prompt probed first; a session whose
    #: prompt cannot be read is replaced, as C272's new session was, and the lap says which.
    keep_session:        bool = False
    #: A heal's tail (decision (b)): its outcome rests on verify and the scoped read-back of the
    #: healed units, so stage 7 reads the program's interface sections alone when every line
    #: sits in one (`tail_sections`; any other program, the full read, said), and stages 8.2
    #: and 8.5 do not run here: `run_tail` saves to startup, reads the full configuration and
    #: hands the golden capture back, after the caller has the verified outcome.
    tail:                bool = False
    #: Set by `run_tail` while it runs stages 8.2 and 8.5 itself.
    tail_running:        bool = False
    #: ip -> the interfaces whose sections ARE the configuration stage 4 reads before a
    #: transient run under the access rule (item 5: "'Reading before' reads only the plan's
    #: interface section ... never the whole configuration"), set by a command plan's run from
    #: `net_zero_scope`. Every read compared with it (the failure capture, the rollback's read
    #: back) reads the same sections (`_read_like_before`). None reads the whole.
    config_scope:        dict = None

    # ---- Bookkeeping -----------------------------------------------------
    stages_completed: list[str] = field(default_factory=list)
    stages_failed:    list[str] = field(default_factory=list)
    final_status:     str = "pending"   # pending | success | failed | rolled_back
    error:            Optional[str] = None
    started_at:       str = field(default_factory=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))
    #: C1481: when the send began (stage 6 started) and when verify passed (stage 8 ended),
    #: UTC, for the receipt: its own ``at`` is when it was written, after the golden capture.
    applied_at:       str = ""
    verified_at:      str = ""

    # ---- Helpers ---------------------------------------------------------

    def canary_ip(self) -> Optional[str]:
        """First device is the canary; deploy halts here if it fails."""
        return self.device_ips[0] if self.device_ips else None

    def fleet_ips(self) -> list[str]:
        """Remaining devices pushed only after canary succeeds."""
        return self.device_ips[1:]

    # ── the command list ───────────────────────────────────────────────────
    #
    # Derived, not assigned. A pass-through flag would still be a convention,
    # and conventions are what failed here twice: stage 2 ended with
    # ``ctx.rendered_commands = rendered``, discarding a list the operator had
    # already confirmed. Making the confirmed list win *by construction* means
    # no later edit to stage 2 can reintroduce that, and an attempt to assign
    # over it raises rather than silently succeeding.

    @property
    def rendered_commands(self) -> dict:
        """The commands to send. A confirmed list wins and cannot be replaced."""
        if self.confirmed_commands is not None:
            return self.confirmed_commands
        return self._rendered

    @rendered_commands.setter
    def rendered_commands(self, value: dict) -> None:
        if self.confirmed_commands is not None:
            raise ConfirmedCommandsOverwritten(
                "refusing to replace a confirmed command list: the operator "
                f"approved {len(self.confirmed_commands)} device list(s) and "
                "something tried to render a substitute")
        self._rendered = value

    def device_params(self, ip: str) -> dict:
        return self.ip_params_map.get(ip, self.params)


# ---------------------------------------------------------------------------
# Stage order table — single source of truth
# (name, on_failure)   on_failure: "abort" | "rollback"
# ---------------------------------------------------------------------------

_STAGE_TABLE: list[tuple[str, str]] = [
    ("netbox_query",    "abort"),     # 1
    ("template_render", "abort"),     # 2
    ("ci_gate",         "abort"),     # 3  ← last stage before any SSH
    ("pre_snapshot",    "abort"),     # 4  ← first SSH connection
    ("config_diff",     "abort"),     # 5
    ("deploy",          "rollback"),  # 6
    ("post_snapshot",   "rollback"),  # 7
    ("verify",          "rollback"),  # 8
    ("save_startup",    "continue"),  # 8.2 a change is saved only once it passes (C501)
    ("save_golden",     "continue"),  # 8.5 records what was actually pushed
    ("audit_log",       "abort"),     # 9  always runs
]

STAGE_NAMES: list[str] = [s[0] for s in _STAGE_TABLE]

#: Each stage as a person reads it on a running deploy's stepper (the signed Stepper board,
#: 2026-10-02: "the steps are the code's own, here the pipeline's ten stages"), with what it
#: waits on. `run()` notes each stage as it STARTS.
STAGE_WORDS = {
    "netbox_query": ("NetBox record", "the device's NetBox record and its parameters"),
    "template_render": ("Program", "the program rendered from committed intent"),
    "ci_gate": ("Dangerous lines", "every dangerous line checked against its stated reason"),
    "pre_snapshot": ("Read before", "the device's running configuration, read before anything "
                                    "is sent"),
    "config_diff": ("Compare", "the program compared with the one you confirmed"),
    "deploy": ("Send", "the program sent to the device, merge-only"),
    "post_snapshot": ("Read after", "the running configuration read again"),
    # The verify the program gets, as the stage notes it (`_verify_note`): the words say what
    # it waits on, never settle windows for a quick read-back (the operator, 2026-10-08).
    "verify": ("Verify", {"verify": "each protocol's settle window, BGP's hold time, OSPF's "
                                    "dead interval where the change can stop its hellos, and "
                                    "each new line read back",
                          "verify_quick": "each new line read back (a quick verify: the "
                                          "change touches management sections only, so no "
                                          "protocol settle window is waited)"}),
    "save_startup": ("Save", "the running configuration written to startup, only once verify "
                             "passed; a verify that did not pass holds it for a person"),
    "save_golden": ("Record saved config", "the saved config recorded from what was sent"),
    "audit_log": ("Audit", "the receipt written"),
    # Not a stage of the table: the checks a run declares between stage 5 and the send
    # (`PipelineContext.pre_apply`, C3757), named by these words when they refuse.
    "pre_apply": ("Pre-apply checks", "the checks the run declares before the send (a command "
                                      "plan's preconditions, read again holding the device)"),
}
#: The note a paired deploy's end leaves on its hold's trail when its save is held for the
#: link's verify (C1961, `_stage_save_startup`), and the words its Save step then says.
SAVE_HELD = "save_startup held"
SAVE_HELD_WORDS = "held until the link verifies: both ends save together"
#: The stepper's declared steps (`device_actions.stepper`): ``(key, words, waits, names)``;
#: verify answers to either name it is noted under, its waits chosen by the one noted.
STEPS = tuple((n, STAGE_WORDS[n][0], STAGE_WORDS[n][1],
               tuple(STAGE_WORDS[n][1]) if isinstance(STAGE_WORDS[n][1], dict) else (n,))
              for n in STAGE_NAMES)
#: A deploy's (and a restore's) stages on its running card, its steps under each
#: (`run_stepper.stages`, C3163): the program planned and checked, then the device read and
#: compared before the send, the send, the read after and verify, the save and the record.
STAGES = (("planned", "Planned", ("netbox_query", "template_render", "ci_gate")),
          ("checked", "Checked", ("pre_snapshot", "config_diff")),
          ("sending", "Sending", ("deploy",)),
          ("verifying", "Verifying", ("post_snapshot", "verify")),
          ("done", "Done", ("save_startup", "save_golden", "audit_log")))


def stage_doing(step: str) -> str:
    """What a stage noted as *step* is doing, in words (the batch's running row)."""
    for n in STAGE_NAMES:
        words, waits = STAGE_WORDS[n]
        if step == n or (isinstance(waits, dict) and step in waits):
            what = waits.get(step, "") if isinstance(waits, dict) else waits
            return f"{words.lower()}: {what}"
    return ""


def _verify_note(ctx) -> str:
    """The name the verify stage is noted under: ``verify_quick`` when every program this run
    sends is QUICK (management sections only), else ``verify``. One classifier for the
    preview, the stage and these words (`verify_scope.classify`)."""
    from modules.nsot import verify_scope
    programs = [c for c in (ctx.rendered_commands or {}).values() if c]
    if programs and all(verify_scope.classify(c)["scope"] == verify_scope.QUICK
                        for c in programs):
        return "verify_quick"
    return "verify"


# ---------------------------------------------------------------------------
# Pipeline runner
# ---------------------------------------------------------------------------

class PipelineRunner:
    """
    Executes the stages of `_STAGE_TABLE` in strict order.

    Usage::

        ctx    = PipelineContext(...)
        result = PipelineRunner(ctx).run()

    ``_assert_order(idx)`` is public for testing: it raises ``PipelineOrderError``
    when the stage at *idx* is not the next expected stage.
    """

    def __init__(self, ctx: PipelineContext) -> None:
        self.ctx = ctx
        self._next_expected: int = 0  # index into _STAGE_TABLE

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def run(self) -> PipelineContext:
        """Execute all stages in order.  Stage 9 (audit_log) always runs."""
        _handlers = [
            _stage_netbox_query,
            _stage_template_render,
            _stage_ci_gate,
            _stage_pre_snapshot,
            _stage_config_diff,
            _stage_deploy,
            _stage_post_snapshot,
            _stage_verify,
            _stage_save_startup,
            _stage_save_golden,
        ]
        # Each stage is PROGRESS on the device this run holds (C98): a second
        # operation refused meanwhile reads "last progress: verify, 20 s ago",
        # and a stall past ten minutes reads as possibly stuck.
        from modules.nsot import device_ops
        try:
            for idx, handler in enumerate(_handlers):
                name, on_failure = _STAGE_TABLE[idx]
                self._assert_order(idx)
                if name == "deploy" and self.ctx.pre_apply:
                    # The pre-apply checks (C3757): the last word before the send; a refusal
                    # stops the run with nothing sent (`receipts.stages_before_send`).
                    device_ops.note(PRE_APPLY)
                    refused = _pre_apply(self.ctx)
                    lap(self.ctx.laps, PRE_APPLY)
                    if refused:
                        self.ctx.stages_failed.append(PRE_APPLY)
                        self.ctx.error = refused
                        self.ctx.final_status = "failed"
                        log.error("pipeline: pre-apply refused, nothing sent: %s", refused)
                        break
                device_ops.note(_verify_note(self.ctx) if name == "verify" else name)
                _notify_stage(self.ctx, name, "start")
                if name == "deploy":
                    self.ctx.applied_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                try:
                    try:
                        handler(self.ctx)
                    except PipelineStageError:
                        raise
                    except BaseException:
                        # Not a stage's failure: it propagates as before (stage 9 still runs),
                        # and the caller hears that the stage it was told started has ended.
                        _notify_stage(self.ctx, name, "failed")
                        raise
                    lap(self.ctx.laps, name)
                    self.ctx.stages_completed.append(name)
                    if name == "verify":
                        self.ctx.verified_at = time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                             time.gmtime())
                    self._next_expected = idx + 1
                    _notify_stage(self.ctx, name, "end")
                except PipelineStageError as exc:
                    lap(self.ctx.laps, f"{name} (failed)")
                    self.ctx.stages_failed.append(name)
                    _notify_stage(self.ctx, name, "failed")
                    log.error("pipeline: stage '%s' FAILED: %s", name, exc)
                    if on_failure == "continue":
                        # The config is already on the device. Failing to
                        # *record* it is worth reporting, not worth rolling a
                        # successful deploy back over.
                        self.ctx.warnings.append(f"{name}: {exc}")
                        self._next_expected = idx + 1
                        continue
                    self.ctx.error        = str(exc)
                    self.ctx.final_status = "failed"
                    # Record what actually landed BEFORE rolling back, or the
                    # evidence is destroyed by the repair. "The push failed"
                    # and "the device is unchanged" are different claims.
                    if on_failure == "rollback":
                        _capture_failure_state(self.ctx)
                        lap(self.ctx.laps, "failure state read")
                    # A push was ATTEMPTED if any device has a push result —
                    # including a failed one. The old condition required
                    # "deploy" in stages_completed, which is false precisely
                    # when the deploy stage is the thing that failed: a
                    # mid-push failure, the case rollback exists for, rolled
                    # back nothing.
                    attempted = (bool(self.ctx.push_results)
                                 or "deploy" in self.ctx.stages_completed)
                    if on_failure == "rollback" and attempted:
                        log.warning("pipeline: initiating rollback after stage '%s' failure", name)
                        _stage_rollback(self.ctx)
                        lap(self.ctx.laps, "rollback")
                    break
            else:
                self.ctx.final_status = "success"
        finally:
            # The links' planned window ends with the run (C2751): verify and any rollback are
            # done, and the far ends' settle margin runs from here (`restarts.explained_by`).
            _end_link_windows(self.ctx)
            # Stage 9 always runs — even if an unhandled exception occurs above.
            _stage_audit_log(self.ctx)
        return self.ctx

    def _assert_order(self, expected_idx: int) -> None:
        """
        Raise ``PipelineOrderError`` if *expected_idx* is not the next stage.

        Called automatically by ``run()`` but also directly by tests to verify
        the enforcement contract without executing stage logic.
        """
        if self._next_expected != expected_idx:
            got_name      = STAGE_NAMES[expected_idx]
            expected_name = STAGE_NAMES[self._next_expected]
            raise PipelineOrderError(
                f"Stage '{got_name}' (#{expected_idx + 1}/{len(STAGE_NAMES)}) invoked out of order; "
                f"'{expected_name}' (#{self._next_expected + 1}/{len(STAGE_NAMES)}) must run first."
            )


#: The pre-apply checks' place in the record (C3757): after stage 5, before the send.
PRE_APPLY = "pre_apply"


def lap(laps, name: str) -> None:
    """*name* ended now, appended to *laps* (`PipelineContext.laps`, a command plan's run's
    timing record) as ``(name, epoch)``; nothing when *laps* is None. Timing only: nothing
    reads it to decide."""
    if laps is not None:
        laps.append((str(name), time.time()))


def _notify_stage(ctx: PipelineContext, stage: str, event: str) -> None:
    """*stage*'s *event* told to :attr:`PipelineContext.on_stage`, when the caller gave one. A
    notice only: a callback that raises is logged and the run goes on as if none were given
    (a record of a step never decides what a device is sent, or whether it is rolled back)."""
    cb = getattr(ctx, "on_stage", None)
    if cb is None:
        return
    try:
        cb(stage, event)
    except Exception:                                 # noqa: BLE001 (a notice, never the run's)
        log.exception("pipeline: the on_stage callback raised for %s %s", stage, event)


def _pre_apply(ctx: PipelineContext) -> str:
    """Each of :attr:`PipelineContext.pre_apply` in order: the first why, or ``""``. A check
    that raises refuses too, naming it (a check that cannot answer never passes)."""
    for hook in ctx.pre_apply or ():
        try:
            why = hook(ctx)
        except Exception as exc:                      # noqa: BLE001 (refused, said)
            log.exception("pipeline: a pre-apply check raised")
            why = f"a pre-apply check could not answer ({_why(exc)}): nothing was sent"
        if why:
            return str(why)
    return ""


# ---------------------------------------------------------------------------
# Stage 1 — NetBox query
# ---------------------------------------------------------------------------

#: How long stage 1's NetBox context for one device is reused (item 5, the operator,
#: 2026-11-16: "the NetBox query (6 s) cached for the run's device (bounded, invalidated on the
#: device's change)"). Reasoned, not measured: nothing in a run decides on that context (the
#: audit's ``netbox_available`` is its one reader, `_stage_audit_log`), so a stale one can
#: misstate only that flag, never what is sent or verified; 600 s covers a proposal's
#: preflight, which warms it (`warm_netbox_context`), to the person's approval of the plan
#: (a switch's press to a ready plan took 87 s on 2026-11-16) and a heal pass's devices in turn.
#: The device's change invalidates it by its key: the inventory row's name, address and
#: NetBox id, so a renamed, re-addressed or re-created device misses. The run's parameters are
#: no part of what NetBox answers (`build_render_context` copies them in), so each answer
#: carries the asking run's own.
NETBOX_CONTEXT_S = 600
_netbox_cache: dict = {}
_netbox_cache_lock = threading.Lock()


def _netbox_key(list_name: str, dev: dict) -> tuple:
    return (list_name or "", dev.get("hostname") or dev.get("ip") or "", dev.get("ip") or "",
            str(dev.get("_netbox_id") or ""))


def netbox_context(list_name: str, dev: dict, params: dict = None, *, clock=time.time) -> dict:
    """`nsot.build_render_context` for *dev*, reused while younger than `NETBOX_CONTEXT_S` under
    the same key (`_netbox_key`); only an answer that built is kept (a failure is asked again
    next time). The answer carries ``cached_s``, its age, when it came from the cache."""
    from modules.nsot import build_render_context

    key = _netbox_key(list_name, dev)
    now = clock()
    with _netbox_cache_lock:
        held = _netbox_cache.get(key)
        if held and now - held[0] < NETBOX_CONTEXT_S:
            built = held[1]
            return dict(built, context=dict(built.get("context") or {},
                                            params=dict(params or {})),
                        cached_s=round(now - held[0], 1))
    built = build_render_context(dev.get("hostname") or dev.get("ip", ""), params=params)
    if built.get("ok"):
        with _netbox_cache_lock:
            for k in [k for k, v in _netbox_cache.items() if now - v[0] >= NETBOX_CONTEXT_S]:
                _netbox_cache.pop(k, None)
            _netbox_cache[key] = (now, built)
    return built


def netbox_cached(list_name: str, dev: dict, *, clock=time.time):
    """`netbox_context`'s cached answer for *dev* while it is younger than its bound, else
    None. Asks nothing of NetBox."""
    now = clock()
    with _netbox_cache_lock:
        held = _netbox_cache.get(_netbox_key(list_name, dev))
    return held[1] if held and now - held[0] < NETBOX_CONTEXT_S else None


def warm_netbox_context(list_name: str, dev: dict, params: dict = None) -> None:
    """Fill `netbox_context`'s cache for *dev* in a thread of its own, so a run that follows
    (a plan's approved run after its preflight) does not wait on NetBox. Never raises."""
    def work():
        try:
            netbox_context(list_name, dev, params)
        except Exception as exc:                      # noqa: BLE001 (a warm-up only)
            log.info("pipeline: the NetBox context for %s was not warmed: %s",
                     dev.get("hostname"), _why(exc))

    threading.Thread(target=work, name="netbox-warm", daemon=True).start()


def _stage_netbox_query(ctx: PipelineContext) -> None:
    """Fetch device inventory and intended config from NetBox before any other work."""
    try:
        from modules.netbox_client import (
            get_netbox_config, netbox_get_device, netbox_get_interfaces,
        )
    except ImportError:
        log.warning("pipeline[1/netbox_query]: netbox_client not available — skipping")
        ctx.intended_config = {"available": False, "reason": "netbox_client not importable"}
        return

    cfg = get_netbox_config()
    if not cfg.get("url") or not cfg.get("token"):
        log.info("pipeline[1/netbox_query]: NetBox not configured — proceeding without intended config")
        ctx.intended_config = {"available": False, "reason": "NetBox not configured"}
        return

    intended: dict[str, Any] = {}
    errors:   list[str]      = []

    if ctx.tail or ctx.transient:
        # A heal's or a command plan's run never waits on NetBox (round 2, item 4: nothing in
        # the run decides on this context; the audit's ``netbox_available`` is its one reader):
        # a cached answer is taken, a missing one fetched beside the run for the next, and the
        # audit says which.
        for dev in ctx.selected_devices:
            if netbox_cached(_list_of(ctx), dev) is None:
                warm_netbox_context(_list_of(ctx), dev, ctx.device_params(dev["ip"]))
                ctx.intended_config = {"available": False, "reason": (
                    "being read beside the run, which decides nothing on it")}
                return

    for dev in ctx.selected_devices:
        ip       = dev["ip"]
        hostname = dev.get("hostname", ip)
        try:
            # One context builder feeds the pipeline, render previews, the
            # onboarding wizard and the AI tools — see modules/nsot/context.py. Cached for
            # the run's device (`netbox_context`, item 5: the query took 6.1 s on a switch's run).
            built = netbox_context(_list_of(ctx), dev, ctx.device_params(ip))
            context = built["context"]
            intended[ip] = {
                "device":     context["device"] or None,
                "interfaces": context["interfaces"],
                "site":       context["site"],
                "context":    context,
                "error":      None if built["ok"] else built["error"],
            }
            if not built["ok"]:
                errors.append(f"{hostname}: {built['error']}")
        except Exception as exc:
            intended[ip] = {"device": None, "interfaces": [], "site": {},
                            "context": {}, "error": _why(exc)}
            errors.append(f"{hostname}: {_why(exc)}")

    ctx.intended_config = {"available": True, "devices": intended}

    # Stage 1 is optional context enrichment — it never aborts the pipeline.
    # Devices may not be in NetBox yet (first deploy before a sync), or NetBox
    # may be temporarily unreachable.  Either way the config push must proceed.
    if errors:
        log.warning(
            "pipeline[1/netbox_query]: %d/%d device(s) not found or errored in NetBox "
            "— proceeding without NetBox context: %s",
            len(errors), len(ctx.selected_devices), errors,
        )

    log.info("pipeline[1/netbox_query]: completed — %d device(s), %d error(s)",
             len(ctx.selected_devices), len(errors))


# ---------------------------------------------------------------------------
# Stage 2 — Template render
# ---------------------------------------------------------------------------

def _stage_template_render(ctx: PipelineContext) -> None:
    """
    Take the confirmed command list; render nothing.

    **The pipeline sends only a list the operator confirmed.** Its one caller,
    ``routes/deploy._deploy_one`` (every deploy and restore), sets
    ``ctx.confirmed_commands`` before it runs. The fallback that rendered a list
    here when none was confirmed (``config_templates/{config_type}.j2``, else the
    per-feature generators in ``modules/configure.py``) was reached by no route,
    job or script once today's Configure tab's forms left at 7.8, and was
    removed (C765, 2026-10-16): a context without a confirmed list is refused.

    **A confirmed command list is never re-rendered.** The NSoT deploy path
    (Phase 3c) computes its command list outside the pipeline entirely — it has
    to, because the operator confirmed that exact list and it is the only thing
    that may be sent. This stage used to end with ``ctx.rendered_commands =
    rendered`` unconditionally, so a caller that populated it beforehand had
    its work discarded and then failed on an unknown ``config_type``.
    Re-rendering would have broken the confirm guarantee even if it *succeeded*:
    the pipeline would decide what to send after the operator approved
    something else.

    The confirmed list wins by construction too: ``rendered_commands`` derives
    from it, and an assignment over it is refused by the setter.
    """
    if ctx.confirmed_commands is None:
        raise PipelineStageError(
            "no confirmed command list: the pipeline sends only a list the operator "
            "confirmed, and renders none of its own")
    if not ctx.confirmed_commands:
        raise PipelineStageError(
            "a confirmed command list was declared but is empty — refusing "
            "to render a substitute for a list the operator confirmed")
    log.info("pipeline[2/template_render]: %d confirmed command list(s) — "
             "not rendering", len(ctx.confirmed_commands))


# ---------------------------------------------------------------------------
# Stage 3 — CI gate
# ---------------------------------------------------------------------------

def _stage_ci_gate(ctx: PipelineContext) -> None:
    """A DANGEROUS-COMMAND check, before any SSH connection is opened.

    The stage keeps its historical name, `ci_gate`, and is local: it checks
    that every target device has commands, and that no command is dangerous
    (`is_dangerous`) unless that exact line is authorised in
    ``params["allowed_dangerous"]``.

    It used to claim two more checks (P.4, docs/NSOT_CI.md):
    - a "syntax check", which only looked up a name in `check_runner.CHECKS`
      and logged "no check registered" on every deploy;
    - the last result of Jenkins jobs registered to the ACTIVE list, skipped
      silently when Jenkins was unconfigured (it always was), fail-open on any
      error, and keyed on the wrong list.

    Both were removed with Jenkins. A gate that describes a check it does not
    make is the wrong-and-looks-right state.

    It also refuses a device Mercury changes nothing on (C2606, C2608): one NetBox's config
    context marks observe-only, or a host (`inventory.management.refusal`), naming the key
    and where NetBox set it.
    """
    from modules.nsot.authorisation import key as _auth_key

    # KEYS, named by the one authorisation mechanism (C140): a line's key is
    # itself unless it holds a secret position, so the gate and the confirm
    # name a line the same way.
    allowed: set[str] = set(ctx.params.get("allowed_dangerous", []))

    from modules.inventory.management import refusal_for

    for ip, cmds in ctx.rendered_commands.items():
        dev = next((d for d in ctx.selected_devices if d["ip"] == ip), {})
        hostname = dev.get("hostname", ip)
        # C2606, C2608: an observe-only device or a host is changed by nothing; every deploy,
        # restore, batch apply, fleet change and heal runs this gate before any session.
        # The device's own row when it carries the mark, else its network's loaded row (every
        # production caller sets list_name; `_list_of`'s fallback is not asked here).
        refused = refusal_for(getattr(ctx, "list_name", "") or "", hostname, what="a deploy",
                              dev=dev)
        if refused:
            raise PipelineStageError(f"CI gate: {refused}")
        if not cmds:
            raise PipelineStageError(f"CI gate: no rendered commands for {hostname}")
        for cmd in cmds:
            if is_dangerous(cmd) and _auth_key(cmd) not in allowed:
                raise PipelineStageError(
                    f"CI gate: dangerous command detected for {hostname}: {cmd!r}. "
                    f"Add the exact command string to params['allowed_dangerous'] to override."
                )

    ctx.ci_passed = True
    log.info(
        "pipeline[3/ci_gate]: passed — %d device(s), no unauthorised dangerous "
        "commands", len(ctx.rendered_commands),
    )


# ---------------------------------------------------------------------------
# Stage 4 — Pre-change snapshot
# ---------------------------------------------------------------------------

def _stage_pre_snapshot(ctx: PipelineContext) -> None:
    """
    Capture BGP neighbors, interface states, and route table size BEFORE deploy.
    Also saves the full running-config for diff (Stage 5) and rollback (Stage 8).

    First stage to open SSH connections — allowed because CI gate has passed.
    Aborts the pipeline if any device is unreachable.
    """
    from modules.connection import get_persistent_connection

    errors: list[str] = []

    for dev in ctx.selected_devices:
        ip       = dev["ip"]
        hostname = dev.get("hostname", ip)
        try:
            get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)  # reachable, or raise
            lap(ctx.laps, "pre_snapshot: signed in")
            snap = _capture_scoped(ctx, dev, ip, hostname)
            lap(ctx.laps, "pre_snapshot: operational reads")
            bad = _unreadable(snap)
            if bad:
                # Refuse, never guess (C272): a baseline read that cannot be
                # trusted would make verify compare against nothing, so the
                # protocol it names would never be checked. Nothing is sent.
                errors.append(f"{hostname} ({ip}): could not be read reliably before the "
                              "change, so nothing was sent: " + "; ".join(bad))
                continue

            # The running config Stage 5 diffs and Stage 8 rolls back to, read on THIS
            # run's session for THIS run's device (C331, 2026-10-02: it was read by
            # looking the address up in the ACTIVE list, stored under the active
            # list's folder and read back by address, so a list switch during a
            # deploy, or two lists sharing an address, gave the rollback another
            # device's config or none).
            running_cfg = ""
            shared = ((ctx.pre_read or {}).get(ip) or "")
            names = _config_scope(ctx, ip)
            sections = read_sections(ctx, dev, names) if names and not shared else None
            if shared:
                # The caller's read (a heal's at apply, made holding the device) is the capture
                # the program was computed from; the device is READ AGAIN here, before the
                # push, and compared with it below (C78), so a change made from outside
                # Mercury between that read and the push is refused, nothing sent (C3967, the
                # operator's decision 16, 2026-11-18: "add the re-read before the push"). The
                # read again is the configuration before, as the rollback's base.
                try:
                    from modules.commands import run_device_command
                    running_cfg = run_device_command(
                        get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock),
                        "show running-config") or ""
                except Exception as cfg_exc:          # noqa: BLE001 (unread: refused below)
                    log.warning("pipeline[4/pre_snapshot]: %s running-config read again "
                                "failed: %s", hostname, cfg_exc)
                    running_cfg = ""
                if not running_cfg:
                    errors.append(f"{hostname} ({ip}): its running config could not be read "
                                  "again before the push, so it could not be compared with the "
                                  "read the program was computed from; nothing was sent")
                    continue
                snap["running_config_reread"] = True
                lap(ctx.laps, "pre_snapshot: running configuration (read again before the "
                              "push)")
            elif sections is not None:
                # The plan's interface sections alone (item 5): the configuration before.
                running_cfg = "\n".join(sections[n] for n in names)
                snap["running_config_sections"] = list(names)
                snap["sections"] = dict(sections)
                lap(ctx.laps, "pre_snapshot: running configuration (its interfaces' sections)")
            else:
                if names:
                    log.info("pipeline[4/pre_snapshot]: %s: a section of %s could not be read, "
                             "so the whole configuration is read", hostname, ", ".join(names))
                try:
                    from modules.commands import run_device_command
                    running_cfg = run_device_command(
                        get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock),
                        "show running-config") or ""
                except Exception as cfg_exc:          # noqa: BLE001
                    log.warning("pipeline[4/pre_snapshot]: %s running-config read failed: %s",
                                hostname, cfg_exc)
                lap(ctx.laps, "pre_snapshot: running configuration")
            if running_cfg:
                snap["running_config"] = running_cfg
                _record_pre_change(ctx, dev, running_cfg,
                                   sections=snap.get("running_config_sections"))
            else:
                log.warning("pipeline[4/pre_snapshot]: could not fetch running-config for %s", hostname)

            # THE DEVICE AGAINST THE CAPTURE THE PROGRAM WAS COMPUTED FROM (C78). The
            # confirm hash covers the stored capture only; a device changed by hand since
            # would get a program computed against a stale one. Unreadable is not a match.
            # The one exception is new hardware the confirmed program configures, its lines
            # the platform's measured default (C1383): accepted, and kept for the receipt.
            capture = (ctx.confirmed_capture or {}).get(ip)
            if capture is not None:
                if not running_cfg:
                    errors.append(f"{hostname} ({ip}): its running config could not be read, "
                                  "so it could not be compared with the capture the program "
                                  "was computed against; nothing was sent")
                    continue
                from modules.nsot.deploy import device_against_capture
                compared = device_against_capture(
                    capture, running_cfg, program=ctx.rendered_commands.get(ip) or [],
                    dialect=(ctx.capture_dialect or {}).get(ip, ""))
                moved = compared["reason"]
                if moved:
                    ctx.drifted[ip] = moved
                    errors.append(f"{hostname} ({ip}): {moved}")
                    continue
                if compared["new_hardware"]:
                    ctx.new_hardware[ip] = compared["new_hardware"]
                    log.info("pipeline[4/pre_snapshot]: %s: device-only lines accepted as new "
                             "hardware: %s", hostname,
                             ", ".join(n["interface"] for n in compared["new_hardware"]))

            ctx.pre_snapshots[ip] = snap
            nbr = snap.get("routing_neighbors", {})
            log.info(
                "pipeline[4/pre_snapshot]: %s OK  protocol=%s  neighbors=%s  "
                "routes=%s  intf_up=%s",
                hostname,
                nbr.get("protocol", "?"),
                nbr.get("count", "?"),
                snap.get("routes", {}).get("total_count", "?"),
                snap.get("interfaces", {}).get("up_count", "?"),
            )
        except Exception as exc:
            errors.append(f"{hostname} ({ip}): {_why(exc)}")
            log.error("pipeline[4/pre_snapshot]: FAILED for %s: %s", hostname, _why(exc))

    if errors:
        raise PipelineStageError(
            f"Pre-snapshot failed for {len(errors)} device(s) — aborting before deploy:\n"
            + "\n".join(errors)
        )


def _pre_change(ctx, ip: str) -> str:
    """THE pre-change running config of *ip*: what Stage 4 read in THIS run (C331).
    Never a file looked up by address in whichever list is active."""
    return (((ctx.pre_snapshots or {}).get(ip)) or {}).get("running_config", "") or ""


def pre_change_path(list_dir: str, host: str) -> str:
    """Where a network's pre-change evidence for *host* is kept: the one place, written by
    `_record_pre_change` and removed by retirement (C1423)."""
    from modules.goldens import _safe_device_name
    return os.path.join(list_dir, "pre_change", f"{_safe_device_name(host)}.cfg")


def _record_pre_change(ctx, dev: dict, text: str, sections=None) -> None:
    """Keep the pre-change config as evidence in the CARRIED list's folder, 0600 (it
    holds the device's credentials). Nothing in the run reads it back: `_pre_change`
    is the run's own copy. A failed write is logged and changes nothing. *sections*: the
    interfaces whose sections alone were read (`PipelineContext.config_scope`), said in its
    header so the file is never read as the whole configuration."""
    from modules.config import get_list_data_dir, open_secure
    host = dev.get("hostname") or dev.get("ip", "")
    only = (f"! Sections only: {', '.join(sections)} (not the whole configuration)\n"
            if sections else "")
    try:
        path = pre_change_path(get_list_data_dir(_list_of(ctx)), host)
        with open_secure(path, "w", encoding="utf-8") as fh:
            fh.write(f"! Pre-change snapshot — {host} ({dev.get('ip', '')})\n"
                     f"! Captured: {time.strftime('%Y-%m-%d %H:%M:%S')}\n" + only + "!\n"
                     + text.strip() + "\n")
    except Exception as exc:                  # noqa: BLE001
        log.warning("pipeline: the pre-change evidence for %s was not written: %s", host, exc)


# ---------------------------------------------------------------------------
# Stage 5 — Config diff
# ---------------------------------------------------------------------------

def _stage_config_diff(ctx: PipelineContext) -> None:
    """
    Diff rendered commands against the running config captured in Stage 4.

    Abort conditions:
      • All rendered commands are already present in the running config (no-op).
      • The number of genuinely new commands exceeds DIFF_LINE_THRESHOLD.

    ``ctx.diff_summary`` is populated for every device regardless of outcome,
    so the audit log always captures what was (and was not) new.
    """
    errors: list[str] = []

    for ip, cmds in ctx.rendered_commands.items():
        hostname = next(
            (d.get("hostname", ip) for d in ctx.selected_devices if d["ip"] == ip), ip
        )
        running_cfg = ctx.pre_snapshots.get(ip, {}).get("running_config", "")

        if not running_cfg:
            # No cached running-config — skip diff check with a warning; do not abort.
            log.warning(
                "pipeline[5/config_diff]: no cached running-config for %s — diff skipped", hostname
            )
            ctx.diff_summary[ip] = {"skipped": True, "reason": "running config not cached"}
            continue

        running_lines = {
            line.strip()
            for line in running_cfg.splitlines()
            if line.strip() and not any(line.startswith(s) for s in _SKIP_STARTSWITH)
        }
        new_cmds = [c for c in cmds if c.strip() and c.strip() not in running_lines]

        ctx.diff_summary[ip] = {
            "total_cmds":        len(cmds),
            "new_cmds":          len(new_cmds),
            "no_op":             len(new_cmds) == 0,
            "exceeds_threshold": len(new_cmds) > DIFF_LINE_THRESHOLD,
            "commands_to_add":   new_cmds,
        }

        if len(new_cmds) == 0:
            errors.append(
                f"{hostname}: all {len(cmds)} rendered command(s) already present "
                f"in running config — no-op deploy aborted"
            )
        elif len(new_cmds) > DIFF_LINE_THRESHOLD:
            errors.append(
                f"{hostname}: {len(new_cmds)} new command(s) exceeds safety threshold "
                f"({DIFF_LINE_THRESHOLD}) — aborting to prevent mass change"
            )
        else:
            log.info("pipeline[5/config_diff]: %s — %d new command(s) to apply", hostname, len(new_cmds))

    if errors:
        raise PipelineStageError(
            f"Config diff check failed for {len(errors)} device(s):\n"
            + "\n".join(errors)
        )
    refused = _protected_refusals(ctx)
    if refused:
        raise PipelineStageError(
            f"Protected objects: {len(refused)} device(s) refused:\n" + "\n".join(refused))
    # The last thing before the send (CLAUDE.md, "declares its planned-restart window BEFORE
    # it acts"; C2751): the far end of every link the programs touch is in a planned window,
    # or the run stops here, at a stage before the send, so it reads as nothing sent
    # (`receipts.was_sent`).
    _declare_link_windows(ctx, ([ctx.canary_ip()] if ctx.canary_ip() else [])
                          + ctx.fleet_ips())


def _protected_refusals(ctx: PipelineContext) -> list:
    """B, the protected set (`modules/protected.py`), asked of every device's program at stage
    5, before anything is sent (C2782): ``["<host>: why"]``, one per device whose program
    changes a protected interface or VLAN (`protected.program_refusal`, against this run's own
    pre-change read). The set is read once for the run's network: a network whose devices are
    not NetBox's has none (nothing refused, as Restore intent says it), and a set that cannot
    be read refuses every device with a program, since an unreadable set refuses every write
    it guards, and so does a device the set does not hold (`protected.held_on`, Restore
    intent's rule). A batch reads the set once for all its devices (`protected.read_once`,
    held by `routes/deploy`'s batches). Rollback sends only the undo of what this push sent,
    so it is not asked again."""
    from modules import protected

    programs = {ip: cmds for ip, cmds in ctx.rendered_commands.items() if cmds}
    if not programs:
        return []
    pset = protected.for_network(_list_of(ctx))
    out = []
    for ip, cmds in programs.items():
        dev = next((d for d in ctx.selected_devices if d["ip"] == ip), {})
        hostname = dev.get("hostname", ip)
        on = protected.held_on(pset, hostname)
        if on["state"] == "none":
            continue
        why = (protected.program_refusal(
            hostname, cmds, ctx.pre_snapshots.get(ip, {}).get("running_config", ""),
            on["objects"]) if on["state"] == "ok" else f"{on['words']}. Nothing is sent")
        if why:
            out.append(f"{hostname}: {why}" + (f" ({pset.get('source')})"
                                               if on["state"] == "ok" else ""))
    return out


# ---------------------------------------------------------------------------
# Stage 6 — Deploy
# ---------------------------------------------------------------------------

def _stage_deploy(ctx: PipelineContext) -> None:
    """
    Push rendered commands to devices: canary device first, then fleet.

    Tries NETCONF (ncclient) first; falls back to Netmiko SSH if ncclient is
    not installed or the device returns a NETCONF error.  A basic sanity check
    runs on the canary after its push; fleet push is skipped if canary fails.
    """
    ordered = ([ctx.canary_ip()] if ctx.canary_ip() else []) + ctx.fleet_ips()

    for ip in ordered:
        dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
        if not dev:
            continue
        hostname  = dev.get("hostname", ip)
        cmds      = ctx.rendered_commands.get(ip, [])
        is_canary = (ip == ctx.canary_ip())

        if not cmds:
            ctx.push_results[ip] = {"ok": True, "skipped": True, "reason": "no commands"}
            continue

        try:
            output = (_push_via_netmiko(dev, cmds, ctx.connections_pool, ctx.pool_lock)
                      if ctx.ssh_only else
                      _push_config(dev, cmds, ctx.connections_pool, ctx.pool_lock))
            lap(ctx.laps, "deploy: sent")
            ctx.pushed_at[ip] = (ctx.settle_clock or time.monotonic)()
            ctx.push_results[ip] = {"ok": True, "output": output[:500]}
            log.info("pipeline[6/deploy]: %s%s pushed — %d command(s)",
                     "(canary) " if is_canary else "", hostname, len(cmds))

            # Canary gate: quick sanity check before touching the rest of the fleet.
            if is_canary and ctx.fleet_ips():
                _canary_sanity_check(dev, ctx)

        except PipelineStageError:
            ctx.push_results[ip] = {"ok": False, "error": "canary sanity check failed"}
            raise
        except Exception as exc:
            ctx.push_results[ip] = {"ok": False, "error": _why(exc)}
            raise PipelineStageError(
                f"Deploy failed on {'canary ' if is_canary else ''}{hostname}: {_why(exc)}"
            ) from exc


def link_window(list_name: str, hostname: str, commands, intents: tuple) -> dict:
    """What a run's planned window for *hostname*'s program names, for its caller to carry
    (:attr:`PipelineContext.link_window`, C2751): the interfaces the program changes
    (`expected_effects.touched`) and those its routing-process lines move an adjacency on
    (`expected_effects.routing_touched`, C2797), the far end of each in committed intent
    (`neighbours.window_far_ends`, the one way far ends are found), and who holds the device
    and for what (the run's own hold, `device_ops.holder`: one operation per device, so its
    holder is the verified person accountable). *intents* is the network's ``(intents,
    error)``; an *error* is carried, and :func:`_declare_link_windows` refuses on it before
    the send, since the far ends cannot be told. ``{}``: the program touches no interface, so
    no link goes down."""
    from modules.neighbours import window_far_ends
    from modules.nsot import device_ops
    from modules.nsot.expected_effects import routing_touched, touched

    data, error = intents
    # A routing process's own lines move adjacencies too (C2797): the interfaces they name,
    # or, when committed intent cannot be read, the processes, so the window is refused by name.
    moved, sections = routing_touched(commands, {} if error else (data or {}), hostname)
    ports = sorted(set(touched(commands)) | set(sections if error else moved))
    if not ports:
        return {}
    try:
        hold = device_ops.holder(list_name, hostname) or {}
    except Exception:                                 # noqa: BLE001 (no person: it refuses)
        hold = {}
    operation = hold.get("operation") or "deploy"
    return {"device": hostname, "interfaces": ports,
            "far_ends": [] if error else window_far_ends(data or {}, [hostname], ports),
            "by": hold.get("actor") or "", "error": error or "",
            "why": f"the {operation} of {hostname}: its program changes {', '.join(ports)}"}


def cut_off(reach_lost, host: str) -> list:
    """The devices other than *host* that a program's ``reach_lost``
    (`expected_effects.for_device`, `blast_radius.radius_of_shutdowns`) says Mercury loses its
    path to, sorted; ``[]`` when it cut none, or when the cut is unknown (nothing predicted,
    so nothing is explained: an unknown cut leaves every signal raised)."""
    if not isinstance(reach_lost, dict) or reach_lost.get("state") != "known":
        return []
    return sorted({d for d in reach_lost.get("cut") or [] if d and d != host})


def _declare_link_windows(ctx: PipelineContext, ordered: list) -> None:
    """Record, before anything is pushed, the planned window of each device whose program
    touches an interface (:attr:`PipelineContext.link_window`; C2751): restarting nothing,
    naming the interfaces and the far end of each, for the run's longest expected length
    (`attention.DEPLOY_WINDOW_S`, the adjacency log's own deploy window: one owner), and ended
    early as the run ends (`_end_link_windows`). A far end committed intent does not name is
    said, and needs no window. Raises :class:`PipelineStageError`, nothing sent, when the far
    ends could not be told or a window could not be recorded; a window already recorded for
    another device of the run is ended then."""
    from modules import restarts
    from modules.attention import DEPLOY_WINDOW_S

    for ip in ordered:
        lw = (ctx.link_window or {}).get(ip) or {}
        if not lw.get("interfaces") or not ctx.rendered_commands.get(ip):
            continue
        host, ports = lw.get("device") or ip, ", ".join(lw["interfaces"])
        refusal = ""
        # The devices the program cuts Mercury's path to (C2274): the window holds them as
        # expected unreachable while the run lasts; once it ends, one still cut off is raised.
        cut = cut_off(((ctx.expected_effects or {}).get(ip) or {}).get("reach_lost"), host)
        if lw.get("error"):
            refusal = (f"committed intent could not be read ({lw['error']}), so the far ends "
                       f"of {host} {ports} cannot be told")
        elif not lw.get("far_ends") and not cut:
            ctx.link_window_record[ip] = {
                "declared": False, "record": {},
                "words": f"no window: committed intent names no far end for {host} {ports}"}
            continue
        else:
            now = time.time()
            try:
                got = restarts.record_planned(
                    [host], now, now + DEPLOY_WINDOW_S, lw.get("by") or "",
                    lw.get("why") or "", "deploy", list_name=ctx.list_name,
                    interfaces=lw["interfaces"], far_ends=lw.get("far_ends") or [],
                    unreachable=cut, restarts=False)
            except Exception as exc:                  # noqa: BLE001 (refused, nothing sent)
                got = {"ok": False, "error": _why(exc)}
            if got.get("ok"):
                far = ", ".join(f"{d} {i}".strip() for d, i in lw.get("far_ends") or [])
                words = (f"planned window recorded until {got['record']['until']}, naming "
                         f"{host} {ports}; its far ends: {far or 'none in committed intent'}")
                if cut:
                    words += f"; expected unreachable while it runs: {', '.join(cut)}"
                ctx.link_window_record[ip] = {
                    "declared": True, "record": got.get("record") or {}, "words": words}
                continue
            refusal = f"the window could not be recorded ({got.get('error')})"
        _end_link_windows(ctx, why="the run stopped before anything was sent")
        raise PipelineStageError(
            f"{host}: the planned window for the links its program touches ({ports}) was not "
            f"declared: {refusal}. Nothing was sent.")


def _end_link_windows(ctx: PipelineContext, why: str = "") -> None:
    """End each window :func:`_declare_link_windows` recorded and has not ended, now: the
    run's push, verify and any rollback are done (or never began). Never raises: an end that
    could not be recorded leaves the window to its declared end, and is said on the record."""
    from modules import restarts

    for ip, rec in (ctx.link_window_record or {}).items():
        if not rec.get("declared") or rec.get("ended"):
            continue
        try:
            got = restarts.end_window(rec["record"], time.time(),
                                      why or f"the deploy's run ended ({ctx.final_status})",
                                      by=rec["record"].get("by", ""), via="deploy")
            rec["ended"] = got.get("ended_at") if got.get("ok") else ""
            rec["end_words"] = got.get("words") or got.get("error", "")
        except Exception as exc:                      # noqa: BLE001 (its declared end holds)
            log.warning("pipeline: the links' window of %s was not ended: %s", ip, exc)
            rec["end_words"] = f"not ended, so it holds to its declared end ({_why(exc)})"


def _push_config(dev: dict, cmds: list[str], pool: dict, lock: Any) -> str:
    """
    Push ``cmds`` to the device.

    Transport comes from the platform map, per device: a platform whose
    ``supports_netconf`` is false goes straight to SSH with **no NETCONF
    attempt at all**, rather than falling back after a socket timeout.

    ``netconf_enabled`` survives as a master off-switch only — it can disable
    NETCONF everywhere, never enable it on a platform that lacks it.
    """
    # Transport is decided PER PLATFORM, before anything connects. The previous
    # behaviour gated NETCONF on one global setting and fell back to SSH only
    # after a failed attempt — on a batch containing vIOS-L2, which has no
    # NETCONF at all, that is one socket timeout per device before anything
    # happens, and a deploy that looks hung.
    try:
        from modules.nsot.deploy import transport_for
        transport = transport_for(dev.get("_platform", "") or dev.get("platform", ""))
    except Exception:                          # noqa: BLE001
        transport = "ssh"

    if transport != "netconf":
        return _push_via_netmiko(dev, cmds, pool, lock)

    from modules.host_keys import HostKeyRefused

    try:
        import ncclient  # noqa: F401 — availability probe
        return _push_via_netconf(dev, cmds)
    except ImportError:
        log.debug("pipeline: ncclient not installed — using Netmiko SSH")
    except HostKeyRefused:
        # C906: something answered NETCONF with a key Mercury does not hold. Nothing was sent;
        # the deploy stops here naming both keys, rather than carrying on over SSH as if a
        # transport had merely failed.
        raise
    except Exception as nc_exc:
        log.warning("pipeline: NETCONF push failed (%s) — falling back to SSH", nc_exc)
    return _push_via_netmiko(dev, cmds, pool, lock)


def _push_via_netconf(dev: dict, cmds: list[str]) -> str:
    """
    Push config via NETCONF using ncclient (optional dependency).

    Wraps IOS CLI lines in the Cisco IOS-XE native YANG container
    (``Cisco-IOS-XE-native``), supported on IOS XE 16.3+.
    Requires ``netconf-yang`` to be enabled on the device.

    ncclient is listed as an optional dependency because not all devices
    in the lab support NETCONF; Netmiko SSH is always available as a fallback.
    Install with: pip install ncclient
    """
    from ncclient import manager as nc_mgr  # type: ignore[import]

    from modules import host_keys

    # C906: the device's host key is checked against the record its SSH sessions keep,
    # before authentication; NETCONF never keeps a key of its own (`host_keys.netconf_args`,
    # which also carries the IOS-XE device handler, kept from waving any key through).
    verify, seen = host_keys.netconf_args(dev["ip"], "iosxe")
    # C939: the row holds the password sealed; it is opened here (`device.open_stored`, the one
    # opener of a row's credential), as the SSH sessions open it. Sent sealed, NETCONF never
    # signed in and every push fell back to SSH.
    from modules.device import open_stored

    password, unopened = open_stored(dev, "password")
    if unopened:
        raise RuntimeError(unopened)
    config_xml = (
        "<config>"
        "<native xmlns=\"http://cisco.com/ns/yang/Cisco-IOS-XE-native\">"
        "<cli-config-data-block>"
        + "\n".join(cmds)
        + "</cli-config-data-block></native></config>"
    )
    try:
        session = nc_mgr.connect(
            host            = dev["ip"],
            username        = dev.get("username", ""),
            password        = password,
            port            = host_keys.NETCONF_PORT,
            timeout         = 60,
            **verify,
        )
    except Exception as exc:
        if "md5" in seen:
            raise host_keys.netconf_refusal(dev["ip"], seen["md5"]) from exc
        raise
    with session as m:
        reply = m.edit_config(target="running", config=config_xml)
        return f"NETCONF edit-config OK: {reply}"


#: IOS rejects a malformed command by printing this and moving on. Netmiko does
#: not treat it as an error by default, so a cleanly rejected line returns
#: normally with the rejection sitting unread in the output: the push logs
#: "pushed — N command(s)", verify passes because nothing changed, and stage 8.5
#: commits a golden that correctly records a device which was never configured.
#: A successful deploy that configured nothing is the quietest failure available.
#:
#: That comment was right about the mechanism and wrong about the vocabulary.
#: It listed the ``% Invalid input`` family only, and IOS has a second one:
#: a semantic refusal of a *well-formed* command, printed as a bare ``ERROR:``
#: with no ``%`` at all. Measured on r2 (IOS-XE 17.06.01a)::
#:
#:     ERROR: Can not have both a user password and a user secret.
#:     Please choose one or the other.
#:
#: The credential rotation sent one command, the device refused it in plain
#: English, and the tool recorded a successful push — exactly the failure this
#: constant exists to prevent, through the half of the vocabulary it did not
#: cover.
#:
#: Anchored per line, and netmiko applies it with ``re.M``. That is what keeps
#: an echoed ``description ERROR: link flaps`` from firing it: netmiko echoes
#: each command after the prompt on the same line, so only device output
#: begins a line. The ``(?m)`` is inline so the pattern carries its own
#: semantics to any caller that does not pass the flag.
IOS_ERROR_PATTERN = (r"(?m)^\s*(?:%\s*(?:Invalid|Incomplete|Ambiguous|Unrecognized)"
                     r"|%?\s*ERROR:|%\s*Error:)")


def _push_via_netmiko(dev: dict, cmds: list[str], pool: dict, lock: Any) -> str:
    """Push config via Netmiko SSH (existing connection pool)."""
    from modules.connection import get_persistent_connection
    conn = get_persistent_connection(dev, pool, lock)
    conn.enable()
    output = conn.send_config_set(cmds, read_timeout=60,
                                  error_pattern=IOS_ERROR_PATTERN)
    # NOT saved here (C501): the push wrote startup two seconds after it landed, before
    # verify, so a change that then failed verify was in startup whatever the rollback did.
    # A change is saved only once it passes: `_stage_save_startup`, after verify.
    return output


def _canary_sanity_check(canary_dev: dict, ctx: PipelineContext) -> None:
    """
    Verify the canary device still has at least one up interface after push.
    Halts fleet deployment if the check fails.
    """
    from modules.connection import close_persistent_connection, get_persistent_connection
    from modules.commands   import run_device_command

    ip       = canary_dev["ip"]
    hostname = canary_dev.get("hostname", ip)
    # A new session, not the push's (C272: after a save its prompt read as `^@`).
    close_persistent_connection(ip, ctx.connections_pool, ctx.pool_lock)
    conn     = get_persistent_connection(canary_dev, ctx.connections_pool, ctx.pool_lock)
    out      = run_device_command(conn, "show ip interface brief")
    # A LOOPBACK does not count: it is up whatever the push did, so "any
    # interface up" passed on every device in this fleet (C67). The question
    # is whether an interface that carries traffic is still up and up.
    carrying = [line.split()[0] for line in out.splitlines()
                if line.split()[-2:] == ["up", "up"]
                and not line.lower().startswith(("loopback", "interface"))]
    if not carrying:
        raise PipelineStageError(
            f"Canary {hostname}: no non-loopback interface is up/up after deploy "
            "— fleet push halted"
        )
    log.info("pipeline[6/deploy]: canary %s sanity check passed", hostname)


# ---------------------------------------------------------------------------
# Stage 7 — Post-change snapshot
# ---------------------------------------------------------------------------

def _read_vlans(ctx: PipelineContext, dev: dict, snap: dict) -> None:
    """``snap["vlans"]``: ``{id: the answer to `show vlan id <id>`}`` for each VLAN the
    device's program configures (`verify_scope.vlan_reads`), and ``snap["vlan_errors"]``:
    ``{id: why}`` for a read that raised. A program with no VLAN reads nothing."""
    from modules.commands import run_device_command
    from modules.connection import get_persistent_connection
    from modules.nsot import verify_scope, vlan_read

    snap["vlans"], snap["vlan_errors"] = {}, {}
    for vlan in verify_scope.vlan_reads((ctx.rendered_commands or {}).get(dev["ip"]) or []):
        try:
            # Asked of the pool each time: a read that failed spent its session (C272).
            conn = get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)
            snap["vlans"][vlan] = run_device_command(conn, vlan_read.command(vlan))
        except Exception as exc:                    # noqa: BLE001
            log.warning("pipeline[7/post_snapshot]: %s VLAN %s read failed: %s",
                        dev.get("hostname", dev["ip"]), vlan, exc)
            snap["vlan_errors"][vlan] = f"{type(exc).__name__}: {exc}"


def _read_post_config(ctx: PipelineContext, dev: dict, snap: dict) -> None:
    """Stage 7's read of the configuration after the push into *snap* (``running_config``,
    and ``running_config_error`` when it failed), as it always was: the same lines moved into
    a function so the access rule can leave it out (`_stage_post_snapshot`)."""
    from modules.connection import get_persistent_connection

    hostname = dev.get("hostname", dev["ip"])
    try:
        from modules.commands import run_device_command
        # Asked of the pool again: a read above that failed spent its
        # session, and the pool replaces a spent one (C272).
        conn = get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)
        text = run_device_command(conn, "show running-config")
        # A device's refusal of the read (`% Invalid input`, a session left in a sub-mode) is
        # never a configuration (the review, finding 5): it would feed a golden. Judged on the
        # answer's first lines, where IOS prints it; a banner's text further down is not one.
        lines = [ln for ln in str(text or "").splitlines() if ln.strip()]
        head = "\n".join(lines[:3])
        if re.search(IOS_ERROR_PATTERN, head):
            raise ValueError(f"the device refused `show running-config`: {head.strip()[:80]}")
        # And it must end like one (the review of 2026-11-16): IOS closes a running
        # configuration with `end`, so an authorization failure, a truncated read or any other
        # answer is never taken for one.
        if not lines or lines[-1].strip() != "end":
            raise ValueError("`show running-config` did not end with `end` (refused or cut "
                             f"short; its last line: {(lines[-1].strip() if lines else '')[:60]!r})")
        snap["running_config"] = text
    except Exception as cfg_exc:
        log.warning("pipeline[7/post_snapshot]: %s config capture failed: %s",
                    hostname, cfg_exc)
        snap["running_config"] = ""
        # Verify says it could not read it (C272), never "not removed".
        snap["running_config_error"] = f"{type(cfg_exc).__name__}: {cfg_exc}"


def _stage_post_snapshot(ctx: PipelineContext) -> None:
    """Capture the same operational metrics as Stage 4, now AFTER deploy,
    on a NEW session (C272): the push's session is where the prompt read as
    `^@` after a save, and a read on it could not see its own end. That save is no longer in
    the push (C501: stage 8.2, after verify), so a run that keeps its session
    (:attr:`PipelineContext.keep_session`: a heal's apply and a command plan's run, the
    operator's items 4 and 5, 2026-11-16) reads on the push's own session once its prompt
    reads, and on a new one when it does not (`_kept_session`); every other run, a new one.

    Scoped by :attr:`PipelineContext.snapshot_scope` as stage 4 is (`_capture_scoped`), and a
    heal with a tail reads only its program's interface sections (`tail_sections`)."""
    errors: list[str] = []

    for dev in ctx.selected_devices:
        ip       = dev["ip"]
        hostname = dev.get("hostname", ip)
        try:
            # The push's own session where the run keeps it (items 4 and 5), else a new one.
            lap(ctx.laps, f"post_snapshot: session ({_kept_session(ctx, dev, ip)})")
            snap = _capture_scoped(ctx, dev, ip, hostname)
            lap(ctx.laps, "post_snapshot: operational reads")

            # The operational snapshot is metrics only — neighbours, interface
            # counts. Stage 8.5 needs the post-deploy CONFIG to commit as
            # golden; without this it would commit stage 4's pre-deploy copy
            # and record the wrong thing entirely.
            skip_cfg = _post_config_not_read(ctx, ip)
            if skip_cfg:
                # Read only when the change alters the golden (the operator, 2026-11-16, R3
                # answer (a)): a transient run (a command plan, net zero) saves nothing and
                # records no golden (stage 8.2, 8.5), reads no line back, removes nothing and
                # compares no IP SLA, so nothing reads the configuration after it but the
                # plan's own net-zero check, which reads it itself (its interfaces' sections,
                # or the whole), and BGP's hold-time watch, which takes the hold times from
                # the configuration before (`_hold_config`). Not read; said so, never as empty.
                snap["running_config"] = ""
                snap["running_config_scoped"] = skip_cfg
            else:
                scoped = tail_sections(ctx, ip)
                got = read_sections(ctx, dev, scoped["names"]) if scoped["names"] else None
                if got is not None:
                    # Decision (b): the healed units' sections, read on the run's session, are
                    # the read-back before Fixed; the full read and the golden are the tail's
                    # (`run_tail`). Never committed as a golden: stage 8.5 waits for the tail.
                    snap["running_config"] = "\n".join(got[n] for n in scoped["names"])
                    snap["running_config_sections"] = list(scoped["names"])
                else:
                    _read_post_config(ctx, dev, snap)
                    if getattr(ctx, "tail", False):
                        snap["full_before_fixed"] = scoped["why"] or (
                            "a section could not be read, so the whole configuration was")
            lap(ctx.laps, "post_snapshot: running configuration")

            # C1646: each VLAN the program configures, read where the device keeps it (a
            # switch in VTP server or client mode prints none in its running configuration).
            # A read that fails is named; verify then neither passes nor fails that line.
            _read_vlans(ctx, dev, snap)

            ctx.post_snapshots[ip] = snap
            log.info("pipeline[7/post_snapshot]: %s OK", hostname)
        except Exception as exc:
            errors.append(f"{hostname}: {_why(exc)}")
            log.error("pipeline[7/post_snapshot]: FAILED for %s: %s", hostname, _why(exc))

    if errors:
        raise PipelineStageError(
            f"Post-snapshot failed for {len(errors)} device(s) — cannot verify:\n"
            + "\n".join(errors)
        )


# ---------------------------------------------------------------------------
# Stage 8 — Verify
# ---------------------------------------------------------------------------

from modules.nsot.convergence import (
    CONVERGED as _CONVERGED, FAILED as _FAILED, NOT_YET as _NOT_YET,
    SKIPPED as _SKIPPED, wait_for as _wait_for, window_for as _window_for,
)

#: A settle-window read that could not be trusted (C272): neither converged
#: nor failed, and said so.
_UNREADABLE = "unreadable"


def _await_neighbour_convergence(ctx, ip: str, hostname: str, protocol: str,
                                 pre_count: int, need: int = None, exclude=None) -> dict:
    """Re-poll a device's neighbour count within the protocol's settle window.

    Returns ``{"state", "count", "elapsed", "window"}``. Three outcomes:

    * ``converged``          — the count recovered
    * ``not_yet_converged``  — still short, but the protocol is alive and
                               updating, so this very likely is not a failure
    * ``failed``             — still short with no sign of life

    For RIP, "sign of life" is a recent entry in the Routing Information
    Sources table: updates arriving means convergence is in progress.

    ``need``, when given, is an absolute floor instead of "no worse than
    before": a protocol intent declares and the device was not running
    needs at least one neighbour, and the drop tolerance would otherwise
    let zero pass. It can only tighten the condition.

    ``exclude``, when given, is ``exclude(snapshot) -> int``: the rows of each re-read left out
    of its count, as *pre_count* already leaves them out (the paired deploy, C1964: the link's
    own adjacency, `_transient_rows`), so the comparison is like for like.
    """
    from modules.connection import get_persistent_connection

    dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
    window = _window_for(protocol, _list_of(ctx))
    if dev is None:
        return {"state": _FAILED, "count": -1, "elapsed": 0.0, "window": window}

    latest = {"count": -1, "snapshot": {}}
    seen: list = []

    def _count(snap):
        got = _protocol_counts(snap).get(protocol, -1)
        return got - exclude(snap) if exclude is not None and got >= 0 else got

    def _probe():
        get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)  # reachable, or raise
        snapshot = _detect_routing_neighbors(_session_for(ctx, dev))
        # A read of THIS protocol that failed is not a count of zero (C272).
        latest["unreadable"] = _unread_protocol(snapshot, protocol)
        # THIS protocol's count and details, not the primary's (C62).
        latest["count"] = _count(snapshot)
        latest["snapshot"] = (snapshot.get("protocols") or {}).get(protocol) or snapshot
        seen.append(latest["count"])
        return snapshot

    # ctx.settle_sleep lets a caller run verification without real delays —
    # tests pass a no-op, and it is the seam for a future "verify now, do not
    # wait" mode. Defaults to real sleeping.
    if need is not None:
        def _met(snap):
            return _protocol_counts(snap).get(protocol, -1) >= need
    else:
        def _met(snap):
            return (_count(snap) - pre_count) >= -_NEIGHBOR_DROP_TOLERANCE
    result = _wait_for(protocol, _probe, _met, sleep=ctx.settle_sleep or time.sleep,
                       list_name=_list_of(ctx))

    count = latest["count"]
    rose = len(seen) > 1 and max(seen[1:]) > seen[0]
    if result["state"] == _CONVERGED:
        state = _CONVERGED
    elif latest.get("unreadable"):
        # The last read could not be trusted: neither converged nor failed.
        return {"state": _UNREADABLE, "count": count, "elapsed": result["elapsed"],
                "window": window, "attempts": result["attempts"],
                "unreadable": latest["unreadable"], "snapshot": latest["snapshot"]}
    elif _protocol_shows_progress(latest["snapshot"], count, rose=rose):
        state = _NOT_YET
    else:
        state = _FAILED

    return {"state": state, "count": count, "elapsed": result["elapsed"],
            "window": window, "attempts": result["attempts"],
            "snapshot": latest["snapshot"]}


def _await_move(ctx, ip: str, move: dict, first: dict, before: dict) -> dict:
    """A declared move (C506 phase 3): re-read the protocol's neighbours within its settle
    window until the declared peer has formed on the declared interface. *first* is the
    post-change read, judged before any wait; *before*, the pre-change read (a neighbour already
    on the declared interface replaces nothing). ``{"judged", "elapsed", "window"}``; the
    judgement is the last read's (``expected_effects.judge_move``)."""
    from modules.connection import get_persistent_connection
    from modules.nsot.expected_effects import judge_move, neighbour_rows

    proto = move["proto"]
    window = _window_for(proto, _list_of(ctx))
    before_rows = neighbour_rows(before, proto)
    latest = {"judged": judge_move(move, neighbour_rows(first, proto), before_rows)}
    if latest["judged"]["state"] == "formed":
        return {"judged": latest["judged"], "elapsed": 0.0, "window": window}
    dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
    if dev is None:
        return {"judged": latest["judged"], "elapsed": 0.0, "window": window}

    def _probe():
        get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)  # reachable, or raise
        snapshot = _detect_routing_neighbors(_session_for(ctx, dev))
        latest["judged"] = judge_move(move, neighbour_rows(snapshot, proto), before_rows)
        return latest["judged"]

    result = _wait_for(proto, _probe, lambda j: j["state"] == "formed",
                       sleep=ctx.settle_sleep or time.sleep, list_name=_list_of(ctx))
    return {"judged": latest["judged"], "elapsed": result["elapsed"], "window": window}


def _await_interfaces(ctx, ip: str, settled, check: str = "unexpected") -> dict:
    """Re-read the interfaces by name within *check*'s settle window until *settled(states)*.
    ``{"state", "states", "elapsed", "window"}``; ``states`` is the last read ({} when none
    could be made). The "unexpected" window is the short settle before an unexpected hard
    failure rolls back (C506): the operator's one installation-wide default, inherited by every
    network (`verify_settle_windows`), 10 s until measured per platform."""
    from modules.commands import run_device_command
    from modules.connection import get_persistent_connection
    from modules.nsot.expected_effects import interface_states

    dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
    window = _window_for(check, _list_of(ctx))
    if dev is None:
        return {"state": _FAILED, "states": {}, "elapsed": 0.0, "window": window}
    latest = {"states": {}}

    def _probe():
        get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)  # reachable, or raise
        latest["states"] = interface_states(
            run_device_command(_conn_of(_session_for(ctx, dev)), _INTERFACES_READ))
        return latest["states"]

    result = _wait_for(check, _probe, lambda states: bool(states) and settled(states),
                       sleep=ctx.settle_sleep or time.sleep, list_name=_list_of(ctx))
    return {"state": result["state"], "states": latest["states"],
            "elapsed": result["elapsed"], "window": window}


def _neighbours_after(ctx, ip: str, seconds: float) -> dict:
    """The routing neighbours of *ip* read once, no earlier than *seconds* after its push: the
    one read both of verify's timer watches make (`_watch_bgp_hold`, `_watch_ospf_dead`).
    ``{"snapshot", "watched_s", "since", "error"}``; *error* names why nothing was read."""
    from modules.connection import get_persistent_connection

    clock = ctx.settle_clock or time.monotonic
    pushed, since = ctx.pushed_at.get(ip), "the push"
    if pushed is None:
        # Nothing records when this device's push ended: count the whole time from now, which
        # can only wait longer, never shorter.
        pushed, since = clock(), "this check (no push time was recorded)"
    remaining = pushed + seconds - clock()
    if remaining > 0:
        (ctx.settle_sleep or time.sleep)(remaining)
    dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
    snap, error = {}, ""
    try:
        if dev is None:
            raise RuntimeError("the device is not in this run")
        get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)  # reachable, or raise
        snap = _detect_routing_neighbors(_session_for(ctx, dev))
    except Exception as exc:                  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    return {"snapshot": snap, "watched_s": round(clock() - pushed), "since": since,
            "error": error}


def _watch_ospf_dead(ctx, ip: str, baselines: dict, held_out: dict, dead: dict) -> dict:
    """Read OSPF and OSPFv3 once more, no earlier than the dead interval after the push
    (C1958): an adjacency whose hellos no longer match reads FULL until then. *baselines*:
    each protocol's count that must hold; *held_out*: what of a link changed on both ends is
    the link's own verify's to judge (C1964), left out here as in the first comparison; *dead*:
    `convergence.ospf_dead_time`'s. ``{"state", "dead_s", "basis", "watched_s", "before",
    "after", "issues"?, "unreadable"?}``, its states those of `_watch_bgp_hold`."""
    late = _neighbours_after(ctx, ip, dead["dead"])
    snap = late["snapshot"]
    counts, issues, unread = _protocol_counts(snap), [], []
    after = {}
    for proto, before in sorted(baselines.items()):
        got = counts.get(proto, -1)
        if got >= 0 and held_out.get(proto):
            got -= held_out[proto](snap)
        after[proto] = got
        why = _unread_protocol(snap, proto)
        if why:
            unread.append(f"{proto} at its {dead['dead']} s dead interval could not be read "
                          f"reliably ({why})")
        elif got < 0:
            issues.append(f"{proto} not re-read after its {dead['dead']} s dead interval "
                          f"({late['error'] or 'it was not in the read'}): whether the "
                          "adjacencies survived it is unknown")
        elif got < before:
            issues.append(f"{proto} adjacencies {before} -> {got} when read "
                          f"{late['watched_s']} s after {late['since']}, past the "
                          f"{dead['dead']} s dead interval ({dead['basis']}): an adjacency "
                          "did not survive to it")
    out = {"state": _FAILED if issues else _UNREADABLE if unread else _CONVERGED,
           "dead_s": dead["dead"], "basis": dead["basis"], "since": late["since"],
           "watched_s": late["watched_s"], "before": dict(baselines), "after": after}
    if issues:
        out["issues"] = issues
    if unread:
        out["unreadable"] = unread
    log.info("pipeline[8/verify]: %s ospf watched %s s after %s (dead %s s, %s): %s -> %s",
             ip, late["watched_s"], late["since"], dead["dead"], dead["basis"], baselines, after)
    return out


def _watch_bgp_hold(ctx, ip: str, baseline: int, config: str, pre_config: str = "") -> dict:
    """Read BGP once more, no earlier than the hold time after the push
    (C178). ``{"state", "hold_s", "basis", "watched_s", "before", "after",
    "issue"?, "added"?, "added_down"?}``: ``converged`` when the established count held,
    ``failed`` (with the issue verify records) when it fell or could not be read,
    ``skipped`` when the configuration names no BGP neighbor. Each neighbour in *config* and
    not in *pre_config* (the program's) is judged by name in the same read (C1200)."""
    from modules.nsot.convergence import bgp_hold_times

    holds = bgp_hold_times(config)
    if not holds["peers"]:
        return {"state": _SKIPPED, "why": holds["basis"]}
    hold = holds["max"]
    late = _neighbours_after(ctx, ip, hold)
    snap, since = late["snapshot"], late["since"]
    after = _protocol_counts(snap).get("bgp", -1)
    unread = _unread_protocol(snap, "bgp")
    why = late["error"] or ("BGP was not in the read" if after < 0 else "")
    out = {"hold_s": hold, "basis": holds["basis"], "since": since,
           "peers": {n: p["hold"] for n, p in holds["peers"].items()},
           "before": baseline, "watched_s": late["watched_s"], "after": after}
    if unread:
        # Read, and the reply could not be trusted (C272): unknown, said so,
        # never a session lost.
        out["state"] = _UNREADABLE
        out["unreadable"] = (f"bgp at its {hold} s hold time could not be read "
                             f"reliably ({unread})")
    elif after < 0:
        out["state"] = _FAILED
        out["issue"] = (f"bgp not re-read after its {hold} s hold time ({why}): whether "
                        "the sessions survived to hold expiry is unknown")
    elif after < baseline:
        out["state"] = _FAILED
        out["issue"] = (f"bgp established {baseline} -> {after} when read {out['watched_s']} s "
                        f"after {since}, past the {hold} s hold time ({holds['basis']}): a "
                        "session did not survive to its hold expiry")
    else:
        out["state"] = _CONVERGED
    if not unread and after >= 0:
        out.update(_added_neighbours_up(holds["peers"], pre_config, snap,
                                        out["watched_s"], since))
    log.info("pipeline[8/verify]: %s bgp watched %s s after %s (hold %s s, %s): %s -> %s",
             ip, out["watched_s"], since, hold, holds["basis"], baseline, after)
    return out


def _bgp_address(text: str) -> str:
    """A neighbour address as one spelling (C1200): the config and the summary may write an
    IPv6 address in different cases or zero forms; anything not an address, as written."""
    import ipaddress

    try:
        return ipaddress.ip_address(str(text).strip()).compressed
    except ValueError:
        return str(text).strip().lower()


def _added_neighbours_up(peers: dict, pre_config: str, snap: dict, watched_s,
                         since: str) -> dict:
    """Each BGP neighbour the program adds, judged by name in the read at the hold time
    (C1200): the established count alone cannot prove an added one came up (0 before and 1
    after passes with a pre-existing session that came back and the added one Idle).
    ``{"added": {neighbour: state}, "added_down": [words]}``; nothing judged, and the record
    says why, when the configuration before the push was not read."""
    if not (pre_config or "").strip():
        return {"added": None,
                "added_why": "the configuration before the push was not read, so which "
                             "neighbours the program adds is unknown"}
    from modules.nsot.convergence import bgp_hold_times

    before = {_bgp_address(n) for n in bgp_hold_times(pre_config)["peers"]}
    rows = {_bgp_address(p.get("neighbor", "")): p for p in
            (((snap.get("protocols") or {}).get("bgp") or {}).get("peers") or [])}
    added, down = {}, []
    for nbr in sorted(peers):
        key = _bgp_address(nbr)
        if key in before:
            continue
        row = rows.get(key)
        state = ("Established" if row and row.get("established")
                 else (row.get("state") or "not established") if row
                 else "not in the session table")
        added[nbr] = state
        if state != "Established":
            down.append(f"bgp neighbour {nbr}, which this program adds, is {state} when read "
                        f"{watched_s} s after {since}: the program's new session is not up, "
                        "so verify did not pass; nothing was rolled back for it")
    return {"added": added, "added_down": down}


def _read_route_total(conn) -> int:
    """The route count verify compares (C66: networks plus subnets)."""
    from modules.commands import run_device_command
    return _parse_route_total(run_device_command(conn, "show ip route summary"))


def _await_route_retention(ctx, ip: str, pre_count: int) -> dict:
    """Re-read the route count within the route window until it is back to
    the retention floor. ``converged``, ``not_yet_converged`` (it ROSE in the
    window and is still short) or ``failed``."""
    from modules.connection import get_persistent_connection

    dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
    window = _window_for("routes", _list_of(ctx))
    if dev is None:
        return {"state": _FAILED, "count": -1, "elapsed": 0.0, "window": window}
    seen: list = []

    def _probe():
        conn = get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)
        seen.append(_read_route_total(conn))
        return seen[-1]

    result = _wait_for("routes", _probe,
                       lambda n: n >= 0 and n >= pre_count * _ROUTE_RETENTION_MIN,
                       sleep=ctx.settle_sleep or time.sleep, list_name=_list_of(ctx))
    count = seen[-1] if seen else -1
    if result["state"] == _CONVERGED:
        state = _CONVERGED
    elif len(seen) > 1 and max(seen[1:]) > seen[0]:
        state = _NOT_YET
    else:
        state = _FAILED
    return {"state": state, "count": count, "elapsed": result["elapsed"], "window": window}


def _protocol_shows_progress(snapshot: dict, count: int, rose: bool = False) -> bool:
    """Is the protocol still recovering, or has it settled short?

    Progress is MOVEMENT: the count ROSE during the settle window, or, for
    RIP, updates are still arriving from a remaining source. A count that
    is merely above zero is not progress (C68, found 2026-09-27 by the C62
    fix's own test on r3's real output). "Any count > 0" called a permanent
    loss of three of six OSPF adjacencies "not yet converged" for ever, and
    that state is reported without counting against the deploy, so a
    partial loss could never fail verify.
    """
    if rose:
        return True
    for source in snapshot.get("sources", []) or []:
        stamp = source.get("last_update", "")
        # "00:00:12" — anything under a minute means updates are flowing.
        if re.match(r"^00:00:\d{2}$", stamp):
            return True
    return False


def _transient_rows(snapshot: dict, proto: str, transient: dict) -> int:
    """How many of *proto*'s rows in a neighbour read are the paired deploy's transient (C1964):
    the far end's router ID ON the link's interface, both named. A row the read gives no
    interface for, the far end's router ID on another interface, and a protocol whose far-end
    router ID committed intent does not give are never it: the safe reading."""
    from modules.nsot.expected_effects import canonical, neighbour_rows

    rid = ((transient or {}).get("ids") or {}).get(proto) or ""
    port = canonical((transient or {}).get("interface") or "")
    if not rid or not port:
        return 0
    return sum(1 for r in neighbour_rows(snapshot, proto)
               if r["id"] == rid and r["interface"] == port)


def _judge_names(expected: dict, before: dict, after: dict, transient: dict) -> dict:
    """`expected_effects.judge`, with the paired deploy's FIRST end's link (C1964, ``line``
    True) taken out of ``lost_unexpected`` and ``not_up`` into ``transient``: its line protocol
    between the two applies is the link verify's to judge. Every other interface, and the
    second end's link, is judged as ever, and an interface the program shuts keeps its own
    judgement (``not_down``)."""
    from modules.nsot import expected_effects as _fx

    got = _fx.judge(expected, before, after)
    # The second end's line protocol is judged as ever (``line`` False).
    port = (_fx.canonical((transient or {}).get("interface") or "")
            if (transient or {}).get("line", True) else "")
    if not port:
        return got
    held = sorted({n for n in got["lost_unexpected"] + got["not_up"] if n == port})
    return dict(got, transient=held,
                lost_unexpected=[n for n in got["lost_unexpected"] if n != port],
                not_up=[n for n in got["not_up"] if n != port])


def _stage_verify(ctx: PipelineContext) -> None:
    """
    Diff pre vs post snapshots using protocol-agnostic convergence checks.

    Three checks run for each device.  All are skipped when the pre-snapshot
    did not capture a meaningful baseline (count == -1), so this stage is safe
    on networks that run any combination of routing protocols — or none at all.

    Checks:
      • Routing neighbours: for EVERY protocol read before the push (BGP
        established sessions, OSPF adjacencies, EIGRP, IS-IS, RIP sources),
        the count must not drop by more than _NEIGHBOR_DROP_TOLERANCE.
      • Route table size: total routes must remain >=
        _ROUTE_RETENTION_MIN × pre-deploy count.
      • Interface up-count: interfaces that were UP before deploy must still
        be UP (tolerance: _INTERFACE_DOWN_TOLERANCE).
    """
    failures: list[str] = []

    for ip in ctx.device_ips:
        pre      = ctx.pre_snapshots.get(ip,  {})
        post     = ctx.post_snapshots.get(ip, {})
        hostname = next(
            (d.get("hostname", ip) for d in ctx.selected_devices if d["ip"] == ip), ip
        )
        issues: list[str] = []

        # ── Interfaces by NAME, against what the program intends, FIRST (C506) ──
        # An interface the program shuts going down is its intended effect, never a loss; one
        # it did not touch going down is an UNEXPECTED hard failure. That is read first, given
        # only the short "unexpected" settle to come back, and if it does not, verify fails AT
        # ONCE: the neighbour windows, BGP's hold-time watch and the route window are not
        # waited out over a failure already visible (tw-ztp-a stayed broken 4 min 40 s).
        from modules.nsot import expected_effects as _fx
        expected = _fx.derive(ctx.rendered_commands.get(ip) or [])
        pre_states = (pre.get("interfaces") or {}).get("states") or {}
        post_states = (post.get("interfaces") or {}).get("states") or {}
        # The paired deploy (C1964): what of the link is the link verify's to judge, after both
        # ends (the first end: its line protocol and adjacency; the second: its adjacency);
        # none of this when the run is not one end of a pair.
        transient = (ctx.pair_transient or {}).get(ip) or {}
        named, unexpected_settle, hard = None, None, False
        if pre_states and post_states:
            named = _judge_names(expected, pre_states, post_states, transient)
            if named["lost_unexpected"]:
                waited = _await_interfaces(
                    ctx, ip, lambda s: not _judge_names(expected, pre_states, s,
                                                        transient)["lost_unexpected"])
                unexpected_settle = {"seconds": waited["window"]["timeout"],
                                     "elapsed": waited["elapsed"],
                                     "basis": "the installation's default, inherited by this "
                                              "network; not yet measured for its platforms"}
                if waited["states"]:
                    named = _judge_names(expected, pre_states, waited["states"], transient)
                if named["lost_unexpected"]:
                    hard = True
                    issues.append(
                        "Interface(s) the change did not touch went down: "
                        + ", ".join(named["lost_unexpected"])
                        + f" (up before, still not up after the {unexpected_settle['seconds']} s"
                          " settle); verify failed at once, without waiting out the routing "
                          "protocols' windows")

        # ── Routing neighbours, EVERY protocol the device runs (C62) ───────
        # Each protocol read before the push is compared on its own. The
        # first version compared one protocol per device, and on r3 and r4 the
        # one it chose (BGP) counted 0 on both sides (C64), so their verify
        # could not fail.
        pre_nbr  = pre.get("routing_neighbors",  {})
        post_nbr = post.get("routing_neighbors", {})
        pre_counts  = _protocol_counts(pre_nbr)
        post_counts = _protocol_counts(post_nbr)
        primary = pre_nbr.get("protocol", "unknown")
        record = ctx.convergence.setdefault(ip, {})
        # What the TARGET intent declares, carried in (None: unknown). A
        # protocol it declares is checked whether or not the device ran it
        # before: the operation may exist precisely to bring it back.
        from modules.nsot.golden_state import MEASURED, protocol_up
        declared = (ctx.declared_protocols or {}).get(ip)
        # Scoped snapshots (decision 2, R3) read no protocol, and their program cannot bring
        # one back (an access port's state, or cosmetic lines alone): nothing is required of
        # intent's protocols here, and the record says which scope applied.
        snap_scope = pre.get("scope") or post.get("scope") or {}
        from_intent = [] if snap_scope else sorted(
            p for p in (declared or []) if p in MEASURED and pre_counts.get(p, 0) < 1)
        checked = sorted(set(pre_counts) | set(from_intent))
        record["checked_protocols"] = checked
        # Which verify this program gets (the operator, 2026-10-01): one
        # classifier for the preview and here, so the preview says what runs.
        from modules.nsot import verify_scope
        from modules.nsot.convergence import ospf_dead_time
        scope = verify_scope.classify(ctx.rendered_commands.get(ip) or [])
        unmet: list[str] = []
        # Reads after the change that could not be trusted (C272): verify
        # neither passes nor fails on them. It says so, and nothing is rolled
        # back for them, because the tool cannot see what the change did.
        cant_read: list[str] = []

        # The adjacencies the program is expected to drop (C506 phase 2), as the plan showed
        # them: left out of each protocol's comparison, by identity where the read names them.
        # And what the person DECLARED with a reason (C506 phase 3): an ended session and a
        # moved adjacency's old place are expected to go; the move's new place is required below.
        fx_here = (ctx.expected_effects or {}).get(ip) or {}
        declared_fx = list(fx_here.get("declared") or [])
        adj_drops = list(fx_here.get("adjacencies_drop") or [])
        known = {(d.get("proto"), d.get("rid") or d.get("address")) for d in adj_drops}
        adj_drops += [d for d in _fx.as_drops(declared_fx)
                      if (d["proto"], d.get("rid") or d.get("address")) not in known]
        expected_gone: dict = {}
        for pre_proto in pre_counts:
            # RIP's sources and RIPng's next hops by the shut interface (C2244).
            expected_gone[pre_proto] = len(_fx.expected_gone(adj_drops, pre_proto, pre_nbr))
        record["adjacencies_expected_down"] = adj_drops
        # The paired deploy (C1964): the link's own adjacency (the far end's router ID on the
        # link's interface), where the link's verify judges it, left out of BOTH sides of each protocol's comparison, so
        # its loss is not counted and its presence hides no other loss. One the program drops on
        # purpose (it shuts the link) is already left out above, and is not left out twice.
        held_out: dict = {}
        for pre_proto in pre_counts:
            rid = (transient.get("ids") or {}).get(pre_proto) if transient else ""
            if rid and rid not in _fx.expected_ids(adj_drops, pre_proto):
                held_out[pre_proto] = (lambda snap, _p=pre_proto:
                                       _transient_rows(snap, _p, transient))
        transient_seen: list = []
        for pre_proto, out_of in sorted(held_out.items()):
            if out_of(pre_nbr) and not out_of(post_nbr) and post_counts.get(pre_proto, -1) >= 0:
                transient_seen.append(
                    f"{'OSPFv3' if pre_proto == 'ospfv3' else 'OSPF'} adjacency to "
                    f"{transient.get('far', '')} on {transient.get('interface', '')} down")

        # A hard failure already visible: nothing is waited out over it (C506).
        for pre_proto, pre_count in ([] if hard else sorted(pre_counts.items())):
            # Compared without the adjacencies the program drops on purpose (C506 phase 2).
            out_of = held_out.get(pre_proto)
            pre_count = (pre_count - expected_gone.get(pre_proto, 0)
                         - (out_of(pre_nbr) if out_of else 0))
            post_count = post_counts.get(pre_proto, -1)
            if out_of and post_count >= 0:
                post_count -= out_of(post_nbr)
            # A read that could not be trusted goes to the settle window below,
            # which reads again on a new session; only when that read cannot be
            # trusted either is it `unreadable` (C272), never "unreadable after
            # deploy" counted as a loss.
            if post_count < 0 and not _unread_protocol(post_nbr, pre_proto):
                # Present before, not read after: treat as full loss.
                issues.append(
                    f"{pre_proto} neighbor table unreadable after deploy "
                    f"(pre={pre_count}, post=unavailable)"
                )
                continue
            drop = pre_count - post_count
            if drop <= _NEIGHBOR_DROP_TOLERANCE:
                continue
            # Do not call it a failure on the first look. A protocol that
            # has just had its config changed needs time: RIP sends updates
            # every 30 seconds, so a neighbour check run two seconds after a
            # RIP change reports a drop that is not real.
            settled = _await_neighbour_convergence(
                ctx, ip, hostname, pre_proto, pre_count, exclude=out_of)
            record.setdefault("neighbors_by_protocol", {})[pre_proto] = settled
            if pre_proto == primary or "neighbors" not in record:
                record["neighbors"] = settled

            if settled["state"] == _UNREADABLE:
                cant_read.append(f"{pre_proto}: {settled['unreadable']}")
            elif settled["state"] == _CONVERGED:
                log.info("pipeline[8/verify]: %s %s neighbours recovered "
                         "(%d) after %.0fs", hostname, pre_proto,
                         settled["count"], settled["elapsed"])
            elif settled["state"] == _NOT_YET:
                # Reported, not counted against the deploy. Calling a slow
                # protocol a failure is what makes an operator distrust the
                # verifier and start skipping it.
                log.warning("pipeline[8/verify]: %s %s not yet converged "
                            "(%d → %d after %.0fs)", hostname, pre_proto,
                            pre_count, settled["count"], settled["elapsed"])
                ctx.pending_convergence.append(
                    f"{hostname}: {pre_proto} {pre_count} → {settled['count']} "
                    f"(still converging after {settled['elapsed']:.0f}s)")
            else:
                issues.append(
                    f"{pre_proto} neighbors dropped: {pre_count} → "
                    f"{settled['count']} and did not recover within "
                    f"{settled['window']['timeout']}s "
                    f"(tolerance={_NEIGHBOR_DROP_TOLERANCE})")

        # ── What intent declares and the device was not running before ──
        # Required to be UP after the change, judged by the golden state's
        # one definition of "up". Not a rollback: the device did not run it
        # before either, so undoing the change cannot bring it back, and on
        # an unrelated deploy a rollback would undo a good change. It makes
        # verify NOT pass, recorded and drawn, so "verify passed" never
        # stands over a protocol intent requires and the device lacks.
        for proto in ([] if hard else from_intent):
            settled = _await_neighbour_convergence(
                ctx, ip, hostname, proto, pre_counts.get(proto, 0), need=1)
            record.setdefault("neighbors_by_protocol", {})[proto] = settled
            up, why = protocol_up(proto, settled.get("snapshot") or {})
            if settled["state"] == _UNREADABLE:
                cant_read.append(f"{proto}: {settled['unreadable']}")
            elif settled["state"] == _CONVERGED and up:
                log.info("pipeline[8/verify]: %s %s declared by intent and now up: %s",
                         hostname, proto, why)
            elif settled["state"] == _NOT_YET:
                ctx.pending_convergence.append(
                    f"{hostname}: {proto} is declared by intent, was not running "
                    f"before, and is still coming up after {settled['elapsed']:.0f}s")
            else:
                unmet.append(f"{proto} is declared by intent and is not up after the "
                             f"change ({why}); it was not up before it either")

        # ── Declared moves: each must re-form on its declared interface (C506 phase 3) ──
        # Within the protocol's settle window, judged by the peer's router-id and the interface
        # it is on: re-forming elsewhere, or someone else forming there instead, fails, naming
        # both; the failure rolls back like any other.
        moves_checked: list = []
        for mv in ([] if hard else [d for d in declared_fx if d.get("kind") == "moves"]):
            waited = _await_move(ctx, ip, mv, post_nbr, pre_nbr)
            judged = waited["judged"]
            moves_checked.append({"move": _fx.words(mv), "state": judged["state"],
                                  "elapsed": waited["elapsed"],
                                  "window": waited["window"]["timeout"]})
            if judged["state"] != "formed":
                issues.append(_fx.move_words(mv, judged, waited["window"]["timeout"]))
        # A neighbour nobody declared, forming beside the expected ones, is a NOTE (the board's
        # decision); one forming where a declared move expected its peer failed above.
        notes: list = []
        moved_ids = {d.get("rid") for d in declared_fx if d.get("kind") == "moves"}
        for proto in ("ospf", "ospfv3"):
            new_ids = (_fx.neighbour_ids(post_nbr, proto) - _fx.neighbour_ids(pre_nbr, proto)
                       - moved_ids)
            if new_ids and pre_counts.get(proto) is not None:
                notes.append(f"{'OSPFv3' if proto == 'ospfv3' else 'OSPF'}: an adjacency nobody declared "
                             f"formed with {', '.join(sorted(new_ids))} (additional, so a note)")

        # ── OSPF, watched to its dead interval (C1958) ───────────────────
        # Only for a program that can stop hellos matching without resetting the adjacency
        # (`verify_scope.HELLOS`): every other loss shows in the reads above.
        ospf = [p for p in ("ospf", "ospfv3") if p in checked
                and not any(i.startswith(f"{p} ") for i in issues)
                and not any(u.startswith(f"{p} ") for u in unmet)]
        if ospf and not hard and not snap_scope and scope["scope"] != verify_scope.QUICK:
            configs = ((pre or {}).get("running_config") or "", _hold_config(pre, post))
            reach = verify_scope.ospf_reach(ctx.rendered_commands.get(ip) or [], configs[1])
            dead = ospf_dead_time(*configs)
            # Each count as the first comparison made it: less what the program drops on
            # purpose and what the link's own verify judges. None left, nothing to watch.
            hold = {p: (pre_counts[p] - expected_gone.get(p, 0)
                        - (held_out[p](pre_nbr) if p in held_out else 0)
                        if pre_counts.get(p) else 1) for p in ospf}
            hold = {p: n for p, n in hold.items() if n > 0}
            if reach["reaches"] and dead and hold:
                watch = _watch_ospf_dead(ctx, ip, hold, held_out, dead)
                record["ospf_watch"] = dict(watch, why=reach["why"])
                issues += watch.get("issues") or []
                cant_read += watch.get("unreadable") or []

        # ── BGP, watched to its hold time (C178) ─────────────────────────
        # A session a change broke without resetting TCP reads Established
        # until its hold timer expires, so a reading before then could not
        # have shown the break. The counts above can pass at the FIRST read,
        # or at once, so BGP gets one more read no earlier than the hold time
        # after the push, and a session gone by then fails verify.
        bgp_failed = any(i.startswith("bgp ") for i in issues) or any(
            u.startswith("bgp ") for u in unmet)
        # R3 (the operator, 2026-11-14): a FULL program whose every line is management or
        # cosmetic (`verify_scope.bgp_reach`: descriptions, aliases, the logging buffer, ...)
        # cannot break a session, so its hold time proves nothing about it: skipped, and the
        # record says why. Anything else, or a line nobody classified, waits it out as before.
        reach = scope.get("bgp") or {"reaches": True}
        if ("bgp" in checked and not bgp_failed and not hard
                and scope["scope"] != verify_scope.QUICK and not reach["reaches"]):
            record["bgp_watch"] = {"state": _SKIPPED, "why": reach["why"],
                                   "lines": list(reach.get("lines") or [])}
            log.info("pipeline[8/verify]: %s bgp hold not watched: %s", ip, reach["why"])
        elif ("bgp" in checked and not bgp_failed and not hard
                and scope["scope"] != verify_scope.QUICK):
            # Less the sessions the program drops on purpose (C506 phase 2).
            baseline = (max(0, pre_counts["bgp"] - expected_gone.get("bgp", 0))
                        if pre_counts.get("bgp") else (1 if "bgp" in from_intent else 0))
            watch = _watch_bgp_hold(ctx, ip, baseline, _hold_config(pre, post),
                                    (pre or {}).get("running_config") or "")
            record["bgp_watch"] = watch
            if watch.get("issue"):
                issues.append(watch["issue"])
            # C1200: an added neighbour not up is intent the program did not meet, like a
            # declared protocol not up: verify does not pass, and nothing is rolled back for
            # it (its peer's own side may be the next device in the run).
            unmet += watch.get("added_down") or []
            if watch.get("unreadable"):
                cant_read.append(watch["unreadable"])

        if snap_scope:
            # Which snapshots verify compared (decision 2): a subset says so.
            record["snapshot_scope"] = dict(snap_scope)
        if not checked:
            # No routing protocol detected at all. Record it explicitly so a
            # device that checked nothing cannot look the same as one that
            # checked something and passed.
            record["neighbors"] = {
                "state": _SKIPPED, "protocol": "none",
                "reason": (f"not read: the snapshots are scoped ({snap_scope['words']})"
                           if snap_scope else "no routing protocol detected on this device")}

        # ── Route table size ──────────────────────────────────────────────
        # Skip for routing-protocol config types: the table is expected to grow
        # as adjacencies form, and checking retention during convergence would
        # produce false rollbacks on an otherwise successful initial setup.
        # Also skipped when the caller sets params["skip_route_check"] = True.
        _skip_route = (
            ctx.config_type in _ROUTE_INSTALLING_CONFIG_TYPES
            or ctx.params.get("skip_route_check", False)
            or hard              # C506: not waited out over a visible hard failure
            or bool(snap_scope)  # scoped: the route table was not read, so not compared
        )
        pre_routes  = pre.get("routes",  {}).get("total_count", -1)
        post_routes = post.get("routes", {}).get("total_count", -1)
        if not _skip_route and pre_routes > 0 and (post.get("routes") or {}).get("error"):
            cant_read.append(f"routes: `show ip route summary`: {post['routes']['error']}")
        # Declared to change (C506 phase 3): read and recorded, never a failure, never waited on.
        routes_declared = next((d.get("reason", "") for d in declared_fx
                                if d.get("kind") == "routes"), "")
        if not _skip_route and pre_routes > 0 and post_routes >= 0:
            retention = post_routes / pre_routes
            if retention < _ROUTE_RETENTION_MIN and routes_declared:
                notes.append(f"Route table {pre_routes} → {post_routes}: declared to change "
                             f"(\"{routes_declared}\"), so not a failure")
            elif retention < _ROUTE_RETENTION_MIN:
                # Re-read within the route window before calling it (C115):
                # the table settles after its protocols, and a count read the
                # instant after a push can be mid-reconvergence.
                settled = _await_route_retention(ctx, ip, pre_routes)
                post_routes = settled["count"] if settled["count"] >= 0 else post_routes
                retention = post_routes / pre_routes
                if settled["state"] == _CONVERGED:
                    log.info("pipeline[8/verify]: %s routes recovered to %d after %.0fs",
                             hostname, post_routes, settled["elapsed"])
                elif settled["state"] == _NOT_YET:
                    ctx.pending_convergence.append(
                        f"{hostname}: routes {pre_routes} → {post_routes} (still rising "
                        f"after {settled['elapsed']:.0f}s)")
                else:
                    issues.append(
                        f"Route table shrank: {pre_routes} → {post_routes} "
                        f"({retention:.0%} < required {_ROUTE_RETENTION_MIN:.0%}) and did "
                        f"not recover within {settled['window']['timeout']}s")

        # ── Interface up-count ────────────────────────────────────────────
        pre_up  = pre.get("interfaces",  {}).get("up_count",  -1)
        post_up = post.get("interfaces", {}).get("up_count", -1)
        if pre_up >= 0 and (post.get("interfaces") or {}).get("error"):
            cant_read.append(f"interfaces: `{_INTERFACES_READ}`: "
                             f"{post['interfaces']['error']}")
        if named is not None:
            # By name (C506): an unexpected loss was judged first, above. What remains is the
            # intended end state: an interface the program brings up must be up, given the
            # interfaces' settle window.
            if named.get("not_down") and not hard:
                # The program shuts it and it is still up: the change did not take, and an
                # adjacency the plan expected to drop on it would be judged on a wrong premise.
                issues.append("The change shuts " + ", ".join(named["not_down"])
                              + ", and it is still up")
            if named["not_up"] and not hard:
                waited = _await_interfaces(
                    ctx, ip, lambda s: not _judge_names(expected, pre_states, s,
                                                        transient)["not_up"],
                    check="interfaces")
                if waited["states"]:
                    named = dict(named, not_up=_judge_names(expected, pre_states,
                                                            waited["states"],
                                                            transient)["not_up"])
                if named["not_up"]:
                    issues.append(
                        "The change brings up " + ", ".join(named["not_up"])
                        + f" (no shutdown), and it is not up after {waited['window']['timeout']} s")
        elif pre_up >= 0 and post_up >= 0:
            # Counted, only when a read named no interface (an older snapshot, an output the
            # parser does not know); the result says which comparison ran.
            down_delta = pre_up - post_up
            if down_delta > _INTERFACE_DOWN_TOLERANCE:
                issues.append(
                    f"Interfaces went down: {pre_up} up before → {post_up} up after "
                    f"({down_delta} interface(s) lost, tolerance={_INTERFACE_DOWN_TOLERANCE})"
                )

        # ── Removals (Mode B): each selected line must be GONE ────────────
        removed = ((ctx.removals or {}).get(ip) or {}).get("units") or []
        removals_left = []
        if removed:
            from modules.nsot.removal import still_present
            post_cfg = post.get("running_config") or ""
            if not post_cfg and post.get("running_config_error"):
                cant_read.append("removals: `show running-config`: "
                                 + post["running_config_error"])
            elif not post_cfg:
                issues.append("Removal not verified: the post-change config could not be read")
            else:
                removals_left = still_present(removed, post_cfg)
                if removals_left:
                    issues.append("Removal did not take, still on the device: " + "; ".join(
                        " > ".join(list(u["chain"]) + [u["line"].strip()])
                        for u in removals_left))

        # ── Re-created IP SLA operations: each must read back as intent
        # defines it (the device refuses to edit a running one, so it was
        # deleted and defined again; recreate.py).
        recreated = ((ctx.removals or {}).get(ip) or {}).get("recreates") or []
        recreates_off = []
        if recreated:
            from modules.nsot.recreate import unmatched
            post_cfg = post.get("running_config") or ""
            if not post_cfg and post.get("running_config_error"):
                cant_read.append("re-created IP SLA operations: `show running-config`: "
                                 + post["running_config_error"])
            elif not post_cfg:
                issues.append("Re-created IP SLA operation not verified: the post-change "
                              "config could not be read")
            else:
                recreates_off = unmatched(recreated, post_cfg, "new")
                for u in recreates_off:
                    issues.append(f"ip sla {u['number']} did not read back as intent defines it: "
                                  f"expected {u['expected']}, found {u['found'] or 'nothing'}")

        # ── A QUICK verify reads each new line back (the operator, 2026-10-01)
        # A line the device does not show did not land as sent: verify does
        # not pass, and nothing is rolled back for it (the push itself raised
        # nothing, so what to undo is not known from here).
        # Quick or full (C732, the operator's B9, 2026-10-13): the configuration after the push
        # is read either way (stage 8.5 records it), so the read-back costs no device read, and
        # a full program's line that did not land is as unseen without it as a quick one's.
        # Measured before: every host device's golden matched its rendered intent, so no line
        # intent renders reads back in another form.
        read_back = None
        sent = (ctx.rendered_commands or {}).get(ip) or []
        post_cfg = post.get("running_config") or ""
        if not sent:
            pass                                    # nothing sent: nothing to read back
        elif ctx.transient:
            # A transient plan's lines leave no line (C3757): its net-zero check, in the
            # plan's verify below, is what reads the configuration after it.
            pass
        elif not post_cfg:
            cant_read.append("new lines: `show running-config`: "
                             + (post.get("running_config_error") or "nothing was read"))
        else:
            read_back = verify_scope.read_back(sent, post_cfg, post.get("vlans") or {})
            # A VLAN read not made or not understood (C1646): neither a pass nor a miss.
            errors = post.get("vlan_errors") or {}
            for u in read_back.get("unread") or []:
                cant_read.append(f"new lines: {u['line']}: {u['why']}"
                                 + (f" ({errors[u['vlan']]})" if u["vlan"] in errors else ""))
            if ctx.read_back_all and read_back.get("missing"):
                # One program, rolled back as one (A2): a template that did not land is a
                # verify failure, never a device left with part of its templates.
                issues.append(f"{len(read_back['missing'])} sent line(s) did not read back: "
                              + "; ".join(read_back["missing"][:5])
                              + (" …" if len(read_back["missing"]) > 5 else ""))

        # ── A scoped deploy that sends IP SLA lines leaves the device's IP SLA operations
        # equal to its rendered intent's, both ways (C713: s2's ` frequency 60` was sent,
        # the device printed no such line, and the deploy read "deployed" while its own
        # golden commit said the device departed from intent).
        ip_sla_differs = None
        if ip in ctx.expect_ip_sla:
            post_cfg = post.get("running_config") or ""
            if not post_cfg:
                cant_read.append("IP SLA against intent: `show running-config`: "
                                 + (post.get("running_config_error") or "nothing was read"))
            else:
                from modules.nsot import ip_sla_policy
                ip_sla_differs = ip_sla_policy.compare(ctx.expect_ip_sla[ip], post_cfg)
                for line in ip_sla_differs["missing"]:
                    issues.append(f"IP SLA: intent's `{line}` is not on the device after the push")
                for line in ip_sla_differs["extra"]:
                    issues.append(f"IP SLA: the device shows `{line}`, which its intent does "
                                  "not have")

        # ── A command plan's own verify (C3757): its reads and its net-zero check, after
        # the pipeline's own; not waited out over a hard failure already visible (C506).
        plan_checked = None
        hook = (ctx.plan_verify or {}).get(ip)
        lap(ctx.laps, "verify: the pipeline's checks")
        if hook is not None and not hard:
            try:
                plan_checked = hook(ctx, ip, pre, post) or {}
            except Exception as exc:                  # noqa: BLE001 (neither pass nor fail)
                log.exception("pipeline[8/verify]: %s: the plan's verify raised", hostname)
                plan_checked = {"unreadable": [f"the plan's verify could not answer "
                                               f"({_why(exc)})"]}
            issues += list(plan_checked.get("issues") or [])
            cant_read += list(plan_checked.get("unreadable") or [])
            # A plan's own stop (a recovered port tripped again by its own cause, the operator,
            # 2026-11-16): the plan's outcome, never a rollback, as the port is already safely
            # down. The issue that a port the program brings up is not up is that stop's
            # explanation when the stop names every such port; any other issue still rolls back.
            stop = plan_checked.get("stop") or {}
            if stop and named is not None and named.get("not_up"):
                from modules.nsot import ifnames as _ifn
                if all(any(_ifn.same_interface(n, s) for s in stop.get("interfaces") or [])
                       for n in named["not_up"]):
                    said = "The change brings up " + ", ".join(named["not_up"])
                    stop["explains"] = [i for i in issues if i.startswith(said)]
                    issues = [i for i in issues if not i.startswith(said)]

        # ── The access rule's spanning-tree state (decision 2; the review's findings 1, 2
        # and 5) ── read again now, after the interfaces' settle wait and the plan's own
        # verify (a guard's inconsistency shows only once the link is up and BPDUs arrive), and
        # judged on that read against stage 4's (`_stp_verdict`).
        if (pre.get("scope") or {}).get("interfaces") and "stp" in pre:
            stp_seen = {}
            for name in pre["scope"]["interfaces"]:
                now = _read_stp(ctx, ip, name)
                v = _stp_verdict((pre.get("stp") or {}).get(name),
                                 None if now.get("error") else now.get("text"))
                stp_seen[name] = {"before": v["before"], "after": v["after"],
                                  "at_stage_7": _stp_rows((post.get("stp") or {}).get(name))
                                  ["words"]}
                if now.get("error") or v["unreadable"]:
                    cant_read.append(f"spanning tree: `{_STP_READ.format(name=name)}`: "
                                     + (now.get("error") or v["unreadable"]))
                issues += [f"{name}: {w}" for w in v["issues"]]
            record["spanning_tree"] = stp_seen

        ctx.verify_result[ip] = {
            "ok":     (not issues and not unmet and not cant_read
                       and not (plan_checked or {}).get("stop")
                       and not (read_back or {}).get("missing")),
            # Quick or full, and why, from the program (verify_scope).
            "verify_scope": {"scope": scope["scope"], "why": scope["why"]},
            # Each new line read back, quick or full (C732); None when the configuration after
            # the push could not be read (named under `unreadable`).
            "read_back": read_back,
            # C713: the IP SLA operations against rendered intent, both ways; None when this
            # deploy sends no IP SLA line in a scope that checks it.
            "ip_sla_against_intent": ip_sla_differs,
            # C3757: a command plan's verify reads and its net-zero check; None for any other.
            "plan_checks": plan_checked,
            # Read after the change and not trustworthy (C272): verify did not
            # pass, did not fail on them, and rolled nothing back for them.
            "unreadable": cant_read,
            # The removals read back, by name (Mode B).
            "removals_checked": len(removed),
            # How long BGP was watched after the push, against which hold
            # time and on what basis (C178); absent when BGP was not checked.
            "bgp_watch": record.get("bgp_watch"),
            # And OSPF to its dead interval (C1958); absent when the program could not stop its
            # hellos matching.
            "ospf_watch": record.get("ospf_watch"),
            "removals_left": [u["line"].strip() for u in removals_left],
            # The re-created IP SLA operations read back, by number.
            "recreates_checked": [u["number"] for u in recreated],
            "recreates_off": [u["number"] for u in recreates_off],
            "issues": issues,
            # Declared by intent and not up: verify did not pass, and nothing
            # was rolled back (see above).
            "intent_unmet": unmet,
            "declared_protocols": declared,
            # Whether the route counts were COMPARED (C115): every deploy and
            # restore skips the retention check, and the counts were drawn as
            # if they had been compared.
            "routes_compared": not _skip_route,
            # The snapshots' scope (decision 2, R3): None when they were full.
            "snapshot_scope": dict(snap_scope) if snap_scope else None,
            "from_intent": from_intent,
            "pre":  {
                "routing_protocol": pre_nbr.get("protocol", "unknown"),
                "routing_neighbors": pre_nbr.get("count", -1),
                "routing_protocols": pre_counts,
                "routes":           pre_routes,
                "interfaces_up":    pre_up,
            },
            "post": {
                "routing_protocol": post_nbr.get("protocol", "unknown"),
                "routing_neighbors": post_nbr.get("count", -1),
                "routing_protocols": post_counts,
                "routes":           post_routes,
                "interfaces_up":    post_up,
            },
            # What was actually compared, by name, so a record can say which
            # checks ran on this device (the deploy receipt, C60).
            "checked_protocols": checked,
            # C506: the program's expected interface effects, the interfaces judged by name
            # against them ("count" when a read named none), and, when an unexpected loss was
            # seen, the settle given and whether verify failed at once over it.
            "expected_effects": expected,
            "interfaces": {"compared_by": "name" if named is not None else "count",
                           **(named or {})},
            "unexpected_settle": unexpected_settle,
            "failed_at_once": hard,
            # C506 phase 3: what the person declared, each move's outcome, and the notes (an
            # undeclared additional adjacency; a declared route change read).
            "declared": declared_fx,
            "declared_moves": moves_checked,
            "routes_declared": routes_declared or None,
            "notes": notes,
            # The paired deploy's first end (C1964): the link this verify left to the link's
            # own verify after both ends, in words, and what of it was seen down here.
            "pair_transient": ({
                "interface": transient.get("interface", ""), "far": transient.get("far", ""),
                "words": transient.get("words", ""),
                "seen": [f"{n} line protocol not up" for n in (named or {}).get("transient")
                         or []] + transient_seen} if transient else None),
        }
        if unmet:
            log.error("pipeline[8/verify]: %s intent not met (no rollback): %s",
                      hostname, unmet)
        if cant_read:
            log.error("pipeline[8/verify]: %s could not be read reliably after the change "
                      "(verify did not pass; no rollback for it): %s", hostname, cant_read)
        if issues:
            failures.append(f"{hostname}: " + "; ".join(issues))
            log.error("pipeline[8/verify]: %s FAILED: %s", hostname, issues)
        else:
            log.info("pipeline[8/verify]: %s OK  neighbours=%s→%s  "
                     "routes=%s→%s  intf_up=%s→%s",
                     hostname, pre_counts, post_counts,
                     pre_routes, post_routes, pre_up, post_up)

    if failures:
        raise PipelineStageError(
            f"Verify failed for {len(failures)} device(s) — rollback triggered:\n"
            + "\n".join(failures)
        )


# ---------------------------------------------------------------------------
# Rollback (called by PipelineRunner on stage 6-8 failure)
# ---------------------------------------------------------------------------

def _capture_failure_state(ctx: PipelineContext) -> None:
    """Read each attempted device back and diff it against the pre-snapshot.

    ``send_config_set`` raising means something was *already sent*. Reporting
    only "the push failed" conflates that with "the device is unchanged", and
    the difference is the whole question an operator has after a failure. The
    corrupted description on the first real run was found by a human going and
    looking; the pipeline had the connection and did not look.

    Runs before rollback, so the record survives the repair.

    **On a fresh connection, deliberately.** This function runs only after
    something has gone wrong on the pooled session, which makes it the path
    most likely to be handed a broken one — and its failure mode is losing the
    evidence it exists to collect. On the first real rollback the pooled
    connection returned NUL bytes where a prompt should be
    (``Pattern not detected`` on a NUL prompt) and the capture reported nothing;
    ``is_alive()`` had returned true, because it checks that the transport is
    up, not that the channel is synchronised. One occurrence, plausible
    mechanism, not reproduced — the fix does not depend on knowing the trigger.

    A fresh SSH handshake costs nothing on a path that only runs on failure.
    """
    from modules.connection import close_persistent_connection
    from modules.list_settings import value as list_value

    # Read once, outside the per-device try: a missing list is a defect to raise, never a
    # lost capture.
    timeout = list_value(_list_of(ctx), "nsot_config_read_timeout", 120)

    for ip, result in ctx.push_results.items():
        if result.get("skipped"):
            continue
        dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
        if not dev:
            continue
        hostname = dev.get("hostname", ip)
        entry = {"device": hostname, "ip": ip, "push_ok": bool(result.get("ok"))}
        try:
            # Netmiko's default read_timeout is 10s. This read happens moments
            # after `write memory`, and on an emulated device that leaves the
            # box slow for tens of seconds — measured at 5.5s idle and >16s
            # straight after a save. A timeout here loses the evidence, which
            # is the one thing this function exists to preserve (the bound is read above).
            # In the scope stage 4 read it (`_read_like_before`): a plan's sections alone when
            # those were the configuration before, else the whole.
            post = _read_like_before(ctx, ip, dev, timeout)
            from modules.nsot.recreate import operations as _sla_ops
            ctx.failure_sla[ip] = _sla_ops(post)
            pre = _pre_change(ctx, ip)
            # Section-aware (C501): a line is new only if the device did not hold it UNDER
            # THE SAME HEADERS. Whole-line text missed ` shutdown` pushed under one
            # interface because another interface already printed it.
            from modules.nsot.deploy import landed_between
            entry.update({
                "landed": [[list(c), l] for c, l in landed_between(pre, post)],
                "lost": [[list(c), l] for c, l in landed_between(post, pre)],
                "have_pre_snapshot": bool(pre),
            })
            entry["device_changed"] = bool(entry["landed"] or entry["lost"])
            if entry["device_changed"]:
                # C1963: a paired rollback reads back a push that succeeded (the run failed
                # after it, at the link's verify), so the words follow the push's result.
                log.warning("pipeline[failure-state]: %s CHANGED %s — %d line(s) landed, "
                            "%d lost", hostname,
                            "by a push that succeeded, the run failing after it"
                            if entry["push_ok"] else "despite a failed push",
                            len(entry["landed"]), len(entry["lost"]))
            else:
                log.info("pipeline[failure-state]: %s unchanged", hostname)
        except Exception as exc:               # noqa: BLE001
            entry.update({"error": _why(exc), "device_changed": None})
            log.error("pipeline[failure-state]: could not read %s back: %s",
                      hostname, exc)
            # A fresh connection could not read it either, so the pooled one is
            # certainly no better. Drop it rather than leave a suspect session
            # for the rollback — which is the next thing to use it.
            close_persistent_connection(ip, ctx.connections_pool, ctx.pool_lock)
            log.warning("pipeline[failure-state]: dropped the pooled "
                        "connection to %s", hostname)
        ctx.failure_state[ip] = entry


#: What a rollback achieved on one device (C112). Only the first two leave
#: the device where it was before the push.
ROLLBACK_STATES = {
    "restored": "the undo program was sent and a read-back finds nothing left to undo",
    "nothing_to_undo": ("the device held everything the push sent before it, so nothing "
                        "changed; read back to confirm"),
    "incomplete": "the undo was sent and a read-back still finds pushed lines on the device",
    "sent_unverified": "the undo was sent and the device could not be read back",
    "failed": "sending the undo program failed",
    "not_attempted": "no rollback could be built (no pre-change snapshot, or no device)",
}
ROLLBACK_OK = ("restored", "nothing_to_undo")


def _rollback_readback(ctx, dev, pushed, pre_cfg, units=(), recreated=()) -> dict:
    """Read the device back after its undo (fresh connection, as the failure
    capture does) and compute the undo AGAIN against what landed now: an
    empty program means the push is gone."""
    from modules.nsot.deploy import rollback_commands
    from modules.list_settings import value as list_value

    # Outside the try: a missing list is a defect to raise, never an "unverified" undo.
    timeout = list_value(_list_of(ctx), "nsot_config_read_timeout", 120)
    try:
        post = _read_like_before(ctx, dev["ip"], dev, timeout)
    except Exception as exc:                    # noqa: BLE001
        return {"state": "sent_unverified",
                "detail": f"the device could not be read back: {_why(exc)}", "remaining": []}
    from modules.nsot.deploy import landed_between
    # A pushed line still there beside a held line of its setting key, whose command is not
    # declared repeatable (`deploy.REPEATABLE_COMMANDS`): its undo re-sends the held line,
    # which is no undo at all if IOS keeps both, so the line itself is named.
    unsure, kept = [], []
    remaining = rollback_commands(pushed, pre_cfg, landed=landed_between(pre_cfg, post or ""),
                                  unsure=unsure, dialect=_rollback_dialect(ctx, dev),
                                  kept=kept)
    if units:
        # A removed line that is still missing is an undo still needed.
        from modules.nsot.removal import restore_program
        remaining = remaining + restore_program(list(units), pre_cfg, post or "")
    if recreated:
        # A re-created IP SLA operation not back at its OLD definition: its
        # restore is still needed.
        from modules.nsot.recreate import undo_program, unmatched
        off = {u["number"] for u in unmatched(list(recreated), post or "", "old")}
        if off:
            remaining = remaining + undo_program(
                [u for u in recreated if u["number"] in off], pre_cfg)
    # A held line the push displaced and the undo did not put back (C2216): the lines added
    # say nothing of it, so the device is not back until it is there again.
    from modules.nsot.deploy import lost_between
    said = {r.strip() for r in remaining}
    lost = [(c, ln) for c, ln in lost_between(pre_cfg, post or "", pushed)
            if ln.strip() not in said]
    for chain, line in lost:
        remaining = remaining + list(chain) + [line] + ["exit"] * len(chain)
    vlans_left, unsure = _vlans_left(unsure, pushed, pre_cfg, post or "")
    if remaining:
        detail = f"{len(remaining)} line(s) of undo still needed after the rollback"
        if unsure:
            detail += "; " + "; ".join(
                f"`{u['line']}` is still on the device beside `{u['held']}`, which the "
                "rollback re-sent: its command is not declared repeatable "
                "(deploy.REPEATABLE_COMMANDS), so it was not removed by its `no` form"
                for u in unsure)
        if vlans_left["words"]:
            detail += "; " + vlans_left["words"]
        if kept:
            detail += "; " + _kept_words(kept)
        if lost:
            detail += "; " + "; ".join(
                f"`{line.strip()}`{' under `' + chain[-1].strip() + '`' if chain else ''} was "
                "held before the change and is not on the device after the rollback"
                for chain, line in lost)
        return {"state": "incomplete", "remaining": remaining, "detail": detail}
    if kept:
        # Left on purpose (C2763): its only undo is measured to leave the device somewhere
        # neither it nor intent was, so the device is not back, and says which line and why.
        detail = _kept_words(kept)
        if vlans_left["words"]:
            detail += "; " + vlans_left["words"]
        return {"state": "incomplete", "remaining": [], "detail": detail}
    if vlans_left["words"]:
        # VLANs a rollback left (C4489): ones the push added, read on the device now, leave it
        # not back; where the configuration cannot say (VTP), whether the push added any is
        # not read back. Never "nothing remains".
        return {"state": "incomplete" if vlans_left["added"] else "sent_unverified",
                "remaining": [],
                "detail": "read back: nothing else of the push remains; " + vlans_left["words"]}
    return {"state": "restored", "remaining": [],
            "detail": "read back: nothing of the push remains"}


def _vlans_left(unsure: list, pushed, pre_cfg: str, post: str) -> tuple:
    """``({"added", "words"}, the rest of unsure)`` (C4489). *added*: the VLANs a pushed
    global VLAN line names that the device holds now and did not before the push (both read
    from the configuration, `deploy.held_vlans`): a VLAN list naming a held VLAN is never
    removed by a rollback, so those it added are still there. A VTP switch's VLAN lines
    (*unsure*'s `VLANS_OUTSIDE_CONFIGURATION` entries) are named as not read back. *words*
    says both, or ``""``. The VLAN entries are taken out of *unsure*: their ``held`` is a
    reason, never a held line."""
    from modules.nsot.deploy import (VLANS_HELD_BEFORE, VLANS_OUTSIDE_CONFIGURATION,
                                     held_vlans, vlan_ids)
    before, now = held_vlans(pre_cfg), held_vlans(post)
    named = {}
    for line in pushed:
        if not line[:1].isspace():
            for vid in vlan_ids(line) or ():
                named.setdefault(vid, line.strip())
    added = (sorted(v for v in named if v in now and v not in before)
             if before is not None and now is not None else [])
    vtp = [u for u in unsure if u["held"] == VLANS_OUTSIDE_CONFIGURATION]
    words = []
    if added:
        lines = list(dict.fromkeys(named[v] for v in added))
        words.append(f"VLAN(s) {', '.join(str(v) for v in added)}, added by the push, "
                     "are still on the device: " + ", ".join(f"`{x}`" for x in lines)
                     + " also names VLANs the device held before the push, which a rollback "
                       "never removes, so it was left whole")
    words += [f"`{u['line']}`{' under `' + u['chain'][-1].strip() + '`' if u['chain'] else ''}"
              " was left on the device: this switch keeps its VLANs outside its configuration "
              "(VTP), so a rollback removes none, and whether the push added any is not read "
              "back" for u in vtp]
    reasons = (VLANS_HELD_BEFORE, VLANS_OUTSIDE_CONFIGURATION)
    rest = [u for u in unsure if u["held"] not in reasons]
    return {"added": added, "words": "; ".join(words)}, rest


def _rollback_dialect(ctx, dev) -> str:
    """The config dialect a rollback reads the removal measurements for: the one the confirmed
    program was computed for, else the device's own (`platform_for_device`), "" if unknown."""
    from modules.nsot.platform import platform_for_device

    return (ctx.capture_dialect or {}).get(dev.get("ip", "")) or platform_for_device(dev)


def _kept_words(kept: list) -> str:
    """Each line a rollback left on purpose (`deploy.rollback_commands`' *kept*), and why."""
    return "; ".join(f"`{k['line']}` was left on the device: {k['why']}, so the rollback did "
                     "not send it" for k in kept)


def _unrestorable_is_incomplete(ctx, ip: str, unrestorable: list) -> None:
    """A re-created operation whose old definition could not be put back
    leaves the device NOT back, whatever else the undo did: never drawn as
    restored or as nothing to undo."""
    if unrestorable and ctx.rollback_outcome.get(ip, {}).get("state") in (
            "restored", "nothing_to_undo"):
        ctx.rollback_outcome[ip] = {
            "state": "incomplete", "remaining": [f"ip sla {n}" for n in unrestorable],
            "detail": ctx.rollback_failures.get(ip) or "a re-created operation could not be restored"}


def _kept_is_incomplete(ctx, ip: str, kept: list) -> None:
    """A line the rollback left on purpose (C2763, `deploy.rollback_commands`' *kept*) leaves
    the device NOT back, whatever the read-back matched: a line the device prints in another
    form than it was pushed is filed as never applied there, and would read "restored"."""
    if kept and ctx.rollback_outcome.get(ip, {}).get("state") in ROLLBACK_OK:
        ctx.rollback_outcome[ip] = {"state": "incomplete", "remaining": [],
                                    "detail": _kept_words(kept)}


def _stage_rollback(ctx: PipelineContext) -> None:
    """
    Restore the pre-change running-config on every device that was successfully pushed.
    Uses this run's own copy, read by Stage 4 (`_pre_change`, C331).
    """
    from modules.connection    import get_persistent_connection

    # Every device a push was ATTEMPTED on, not only the ones that succeeded.
    # A failed send_config_set means commands were already going down the wire
    # when it gave up — that device is *more* likely to need restoring than one
    # that completed cleanly, and it was the only one the old filter excluded.
    targets = [ip for ip, r in ctx.push_results.items() if not r.get("skipped")]
    log.warning("pipeline[rollback]: restoring %d device(s): %s", len(targets), targets)

    from modules.nsot.deploy import (assert_rollback_provenance, landed_by_loss,
                                     landed_leaves, rollback_commands)

    for ip in targets:
        dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
        if not dev:
            ctx.rollback_outcome[ip] = {"state": "not_attempted", "remaining": [],
                                        "detail": "the device is not in this run's inventory"}
            continue
        hostname = dev.get("hostname", ip)
        try:
            pre_cfg = _pre_change(ctx, ip)
            if not pre_cfg:
                log.error(
                    "pipeline[rollback]: no pre-change file for %s — cannot restore", hostname
                )
                # Recorded, not only logged: it used to be in no list at all.
                ctx.rollback_outcome[ip] = {
                    "state": "not_attempted", "remaining": [],
                    "detail": "no pre-change snapshot, so no undo program could be built"}
                continue

            # Merge-computed, not replayed. Replaying the pre-change snapshot
            # is a MERGE: it re-applies lines and removes none. IOS omits
            # "no shutdown" from an up interface, so a snapshot taken before a
            # shutdown has no line to re-apply — the replay would leave the
            # interface down, save the config, and report success.
            pushed = ctx.rendered_commands.get(ip, [])
            # Mode B: the tail is the removals, undone by re-adding the device's
            # own lines. Treated as additions, `no X` would read as never
            # applied (it is not in `landed`), be left undone, and the read-back
            # would still say "restored".
            removal = (ctx.removals or {}).get(ip) or {}
            from modules.nsot.removal import restore_program, split_pushed
            pushed = split_pushed(pushed, removal.get("commands") or [])
            re_add = (restore_program(removal.get("units") or [], pre_cfg, "")
                      if removal.get("units") else [])
            # A net-zero (transient) plan whose own lines remove a section (the review of
            # 2026-11-16: `no telemetry ietf subscription N`, `no netconf-yang`): its undo puts
            # back from the snapshot what that removal took, by the Mode B restore's own path
            # (`removal.restore_program`), since its re-add may not have landed and the line
            # inversion below never re-adds a removed section.
            transient_units = []
            if ctx.transient:
                from modules.nsot.removal import transient_removal_units
                transient_units = transient_removal_units(pushed)
                if transient_units:
                    re_add = re_add + restore_program(transient_units, pre_cfg, "")
            # Before the removals, the re-created IP SLA operations: undone by
            # restoring each OLD definition from the snapshot (delete what is
            # there, put the device's own lines back), never by inverting the
            # program, whose `no ip sla N` has no line-by-line inverse.
            from modules.nsot.recreate import moved, operations, undo_program
            pushed = split_pushed(pushed, removal.get("recreate_commands") or [])
            recreated = removal.get("recreates") or []
            sla_not_undone = []
            if recreated and ip in ctx.failure_sla:
                # Undo what LANDED: an operation the device still holds as it
                # was was never deleted (the push stopped before its
                # `no ip sla N`), and restoring it would delete and re-create a
                # running operation nothing touched. With no read-back, every
                # one is restored, the conservative answer as for additions.
                reached = moved(recreated, ctx.failure_sla[ip])
                sla_not_undone = [f"ip sla {u['number']} (never deleted: the push stopped "
                                  "before it)" for u in recreated if u not in reached]
                recreated = reached
            # An operation the live snapshot lacks (deleted by hand after the
            # capture) cannot be put back from it: named, and never allowed to
            # stop the rest of the undo.
            have = operations(pre_cfg)
            unrestorable = [u["number"] for u in recreated
                            if not (have.get(u["number"]) or {}).get("body")]
            recreated = [u for u in recreated if u["number"] not in unrestorable]
            if unrestorable:
                ctx.rollback_failures[ip] = (
                    "not in the pre-change snapshot, so the old definition cannot be put "
                    "back: " + ", ".join(f"ip sla {n}" for n in unrestorable))
            restore_ops = undo_program(recreated, pre_cfg) if recreated else []
            # What actually reached the device, from the capture that ran
            # moments ago. On a partial push this is not the same as what was
            # pushed, and undoing a line the device rejected would send a
            # command answering something that never happened.
            state = ctx.failure_state.get(ip) or {}
            landed = landed_by_loss(pushed, state.get("landed"), state.get("lost"))
            # A push that COMPLETED refused no line: the error pattern raises on the first
            # one the device rejects. So every pushed line was accepted, and nothing may be
            # filed "rejected, never applied" (C501: a landed ` shutdown` was, from a
            # whole-line comparison). The capture's `landed` decides only for a push that
            # stopped part-way, where some lines never reached the device.
            if (ctx.push_results.get(ip) or {}).get("ok"):
                landed = None
            # The device's dialect (C2763): a line whose `no` form is measured to do something
            # else is left, and the read-back below says so.
            kept = []
            undo = rollback_commands(pushed, pre_cfg, landed=landed,
                                     dialect=_rollback_dialect(ctx, dev), kept=kept)
            _applied, rejected = landed_leaves(pushed, landed)
            if rejected or sla_not_undone:
                ctx.rollback_not_undone[ip] = [e.line for e in rejected] + sla_not_undone
                log.info("pipeline[rollback]: %s — %d line(s) not undone, never "
                         "applied: %s", hostname, len(rejected),
                         [e.line for e in rejected])
            # `pre_cfg` too: without it the guard cannot tell a section this
            # push CREATED from one it merely entered, and refuses the single
            # negation that undoes a creation. Omitting it only ever makes the
            # guard stricter, which is why it is optional there and required
            # here -- this is the caller that knows.
            assert_rollback_provenance(undo, pushed, pre_cfg)
            undo = undo + restore_ops + re_add
            ctx.rollback_commands[ip] = undo

            if not undo:
                # "Nothing to undo" is a claim about the device, so it is READ BACK on a
                # fresh connection before it is said (C501: it was said of a device that
                # still held the push). A read-back that finds the push still there is
                # `incomplete`, naming what remains.
                back = _rollback_readback(ctx, dev, pushed, pre_cfg,
                                          (removal.get("units") or []) + transient_units,
                                          recreated)
                if back["state"] == "restored":
                    log.info("pipeline[rollback]: %s — nothing to undo (read back)", hostname)
                    ctx.rollback_outcome[ip] = {"state": "nothing_to_undo", "remaining": [],
                                                "detail": ROLLBACK_STATES["nothing_to_undo"]}
                else:
                    log.error("pipeline[rollback]: %s — no undo was built, and the read-back "
                              "finds the push still there: %s", hostname, back["detail"])
                    ctx.rollback_outcome[ip] = back
                _unrestorable_is_incomplete(ctx, ip, unrestorable)
                _kept_is_incomplete(ctx, ip, kept)
                continue

            # Rollback is EXEMPT from the dangerous-command gate, structurally:
            # it never passes through stage 3. Rolling back an authorised
            # `no shutdown` produces `shutdown`, and a gate that blocked the
            # repair would leave the device in the failed state it was called
            # to fix. assert_rollback_provenance() above is the authorisation —
            # every line inverts something this deploy just pushed. Recorded so
            # the exemption is visible rather than implicit.
            would_trip = dangerous_commands(undo)
            if would_trip:
                ctx.rollback_dangerous[ip] = would_trip
                log.warning("pipeline[rollback]: %s — %d rollback line(s) would "
                            "trip the CI gate and are exempt by provenance: %s",
                            hostname, len(would_trip), would_trip)

            conn = get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)
            _restore_config(conn, undo)
            ctx.rolled_back_ips.append(ip)
            log.info("pipeline[rollback]: %s undo sent, %d command(s): %s",
                     hostname, len(undo), undo)
            # Sent is not restored: read it back.
            ctx.rollback_outcome[ip] = _rollback_readback(
                ctx, dev, pushed, pre_cfg, (removal.get("units") or []) + transient_units,
                recreated)
            _unrestorable_is_incomplete(ctx, ip, unrestorable)
            _kept_is_incomplete(ctx, ip, kept)
            if ctx.rollback_outcome[ip]["state"] != "restored":
                log.error("pipeline[rollback]: %s NOT confirmed restored: %s", hostname,
                          ctx.rollback_outcome[ip]["detail"])
        except Exception as exc:
            ctx.rollback_failures[ip] = _why(exc)
            ctx.rollback_outcome[ip] = {"state": "failed", "remaining": [],
                                        "detail": _why(exc)}
            log.error("pipeline[rollback]: FAILED to restore %s: %s", hostname, exc)

    # Rollback restored the DEVICE. The intent still says the change should be
    # there, so without this the next plan proposes exactly what just failed.
    _note_rolled_back_intent(ctx)
    ctx.rollback_performed = True
    # "rolled_back" only when every device the push was attempted on is back.
    not_back = [ip for ip, o in ctx.rollback_outcome.items()
                if o.get("state") not in ROLLBACK_OK]
    ctx.final_status = "rollback_failed" if not_back else "rolled_back"


def _note_rolled_back_intent(ctx: PipelineContext) -> None:
    """Mark each rolled-back device's current intent, so a replan refuses."""
    import os as _os

    try:
        from modules.config import get_list_data_dir
        from modules.nsot import hostvars as _hv
    except ImportError:
        return

    repo = _os.path.join(get_list_data_dir(_list_of(ctx)), "config_repo")
    if not _os.path.isdir(repo):
        return
    for ip in ctx.rolled_back_ips:
        dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
        if not dev:
            continue
        hostname = dev.get("hostname", ip)
        try:
            commits = _hv.intent_commits(repo, hostname, limit=1)
            # The ADDITIONS only. The block stands while its lines are still
            # among what a plan would send, and a plan's additions never hold
            # a removal line, so recording the removal tail would make a
            # combined program's block lift at once (Mode B, 7.3 step 2).
            from modules.nsot.removal import split_pushed
            removal = ((ctx.removals or {}).get(ip) or {}).get("commands") or []
            _hv.record_rolled_back(
                repo, hostname,
                commits[0]["sha"] if commits else "",
                reason=ctx.error or "deploy rolled back",
                pipeline_id=ctx.config_id,
                commands=split_pushed(ctx.rendered_commands.get(ip, []), removal))
        except Exception as exc:              # noqa: BLE001
            log.error("pipeline[rollback]: could not note rolled-back intent "
                      "for %s: %s", hostname, exc)


def _restore_config(conn, commands) -> None:
    """Send an already-computed rollback program through config mode.

    Takes a **command list**, not a config to replay. The name and the previous
    docstring both said "replace"; ``send_config_set`` merges, and nobody
    compared the two. See :func:`modules.nsot.deploy.rollback_commands`.
    """
    if isinstance(commands, str):
        lines = [line for line in commands.splitlines()
                 if line.strip()
                 and not any(line.startswith(s) for s in _SKIP_STARTSWITH)]
    else:
        lines = list(commands)
    if lines:
        conn.enable()
        # The same guard on the rollback path. A rejected rollback line
        # reported as a successful rollback is worse than a rejected forward
        # push: the forward failure at least leaves someone looking at it.
        conn.send_config_set(lines, read_timeout=120,
                             error_pattern=IOS_ERROR_PATTERN)
        # NOT saved (C501). The push no longer saves, so startup still holds the device as
        # it was before it; saving here, before the read-back, would write an undo that
        # turns out incomplete over that good copy.


# ---------------------------------------------------------------------------
# Stage 8.5 — Save golden
# ---------------------------------------------------------------------------

def verify_hold(verify: dict) -> str:
    """Why the save to startup is HELD for *verify*, one device's `verify_result` (C2701), in
    verify's own words, masked (`preview_confirm.verify_verdict`, the verdict every result
    draws); ``""`` when verify passed. Only ``ok is True`` passes: a verify that did not pass
    without failing (a protocol intent declares not up, a read not trusted, a sent line not
    read back) and one that recorded nothing for the device both hold it."""
    if (verify or {}).get("ok") is True:
        return ""
    if not verify:
        return "verify recorded no result for this device, and a verify not read never passes"
    from modules.preview_confirm import verify_verdict
    return "; ".join(verify_verdict(dict(verify, ran=True))["causes"])


def _stage_save_startup(ctx: PipelineContext) -> None:
    """Write running to startup on every device whose change was pushed and VERIFIED, and on
    no other (C501). The push used to save two seconds after it landed, before verify, so a
    change that failed verify was in startup whatever the rollback then did; on tw-ztp-a a
    shutdown that broke BGP survived the rollback and would have survived a reload.

    Runs after verify did not FAIL (a failed verify rolls back and never reaches this stage),
    and saves only a device whose verify PASSED (C2701): one whose verify did not pass without
    failing, or recorded nothing, is HELD (`saved_startup[ip]["held"]`, with verify's words),
    never saved, until a person decides (Persist… on its page saves it); startup still holds
    the device as it was before the change. The hold is a decision waiting, never a failed
    save, and starts no rollback. On a fresh connection (C272: the push's session can be
    unreadable after a save). A save that fails leaves the change running and NOT in startup:
    recorded per device and reported ("continue"), never rolled back over, because the change
    itself passed."""
    # The ONE save there is (`onboard.persist_on_device`: write memory, then the startup read
    # back), so the deploy and onboarding cannot disagree about what "saved" means.
    from modules.nsot.onboard import persist_on_device

    if ctx.tail and not ctx.tail_running:
        # Decision (a): a heal's save is a tail step, after its verified outcome (`run_tail`).
        log.info("pipeline[save_startup]: in the heal's tail, after its outcome")
        return
    if ctx.hold_save:
        # The paired deploy saves both ends together once the link verifies (`save_held`).
        # Noted on the hold's trail (C1961), so the end's step list says its Save is held,
        # never done, while the pair waits for the link.
        from modules.nsot import device_ops
        device_ops.note(SAVE_HELD)
        log.info("pipeline[save_startup]: held for the link's verify (the paired deploy)")
        return
    if ctx.transient:
        # A transient plan (C3757) is net zero, verified line for line: nothing to save.
        log.info("pipeline[save_startup]: a transient plan is never saved")
        return
    # Sequential: one device per run (`routes/deploy.py` `_deploy_one`), and the batch above
    # it is sequential for its circuit breaker.
    for dev in ctx.selected_devices:
        ip = dev["ip"]
        result = ctx.push_results.get(ip) or {}
        if not result.get("ok") or result.get("skipped"):
            continue
        hostname = dev.get("hostname", ip)
        held = verify_hold(ctx.verify_result.get(ip))
        if held:
            # C2701: verify did not pass, so the save waits for a person; nothing is sent.
            ctx.saved_startup[ip] = {"ok": False, "held": True, "why": held}
            log.warning("pipeline[save_startup]: %s NOT saved to startup, held: verify did "
                        "not pass (%s)", hostname, held)
            continue
        try:
            # The row holds encrypted tokens; decrypted here as `stored_connection_params`
            # does for every other session to the device.
            from modules.device import decrypt_field
            got = persist_on_device(ip, dev.get("username", ""),
                                    decrypt_field(dev.get("password", "")),
                                    decrypt_field(dev.get("secret", "")),
                                    dev.get("device_type", ""))
        except Exception as exc:              # noqa: BLE001
            got = {"ok": False, "detail": _why(exc)}
        if got.get("ok"):
            ctx.saved_startup[ip] = {"ok": True}
            log.info("pipeline[save_startup]: %s saved to startup after verify", hostname)
        else:
            ctx.saved_startup[ip] = {"ok": False, "error": got.get("detail") or "not saved"}
            log.error("pipeline[save_startup]: %s NOT saved to startup: %s", hostname,
                      got.get("detail"))
    # A held save is a decision waiting (C2701), recorded as its own state, never a failed one.
    unsaved = [d.get("hostname", d["ip"]) for d in ctx.selected_devices
               if not (ctx.saved_startup.get(d["ip"]) or {"ok": True}).get("ok")
               and not (ctx.saved_startup.get(d["ip"]) or {}).get("held")]
    if unsaved:
        raise PipelineStageError(
            "verified and running, NOT saved to startup (a reload loses the change): "
            + ", ".join(unsaved))


def save_held(ctx: PipelineContext) -> dict:
    """The save a paired deploy held (`hold_save`), run now that the link verified: stage 8.2
    itself, the one save there is, so it is recorded per device the same way (C501, C511).
    Returns ``ctx.saved_startup``; a failed save is a warning, never a rollback, as there."""
    ctx.hold_save = False
    try:
        _stage_save_startup(ctx)
    except PipelineStageError as exc:
        ctx.warnings.append(f"save_startup: {exc}")
    return dict(ctx.saved_startup)


#: The tail's steps as `run_tail` tells them (``on_step(step, state, words)``): the save, then
#: the full read and the golden capture from it (the commit is the batch's, after it).
TAIL_STEPS = ("saved", "commit")


def run_tail(ctx: PipelineContext, on_step=None, check=None) -> dict:
    """A heal's tail (:attr:`PipelineContext.tail`; the operator's decisions (a) and (b),
    2026-11-16), run once its verified outcome is recorded, the device still held: stage 8.2,
    the one save there is (on its own session, as ever: C272's push-then-save session is never
    the save's), then the full running configuration read on the run's kept session (where
    stage 7 read the healed sections alone), then stage 8.5, which hands the capture back for
    the batch's golden commit (`defer_golden`). *on_step* hears each step begin (``running``)
    and end (``ok`` or ``failed``, with its words); what it raises is logged, never the tail's.
    ``{"saved": ctx.saved_startup, "golden_pending": [...], "full_read": {"state", "words"},
    "healed_gone"?}``; a failed save or read is said and never raised: the change itself
    verified. *check* (``check(text) -> [unit words still not at intent]``, the heal's own
    `units_left`) runs on the read the golden would be committed from; any unit it names is
    ``healed_gone`` and that read is not committed (the review, finding 2)."""
    def tell(step, state, words):
        if on_step is None:
            return
        try:
            on_step(step, state, words)
        except Exception:                             # noqa: BLE001 (a notice, never the tail's)
            log.exception("pipeline: the tail's step callback raised for %s", step)

    if check is None:
        # A tail without the healed units' check would commit a golden from an unchecked read
        # (the review of 2026-11-16): refused, said, nothing committed.
        tell("golden", "failed", "the tail was asked with no check of the healed units")
        return {"saved": ctx.saved_startup, "golden_pending": [],
                "full_read": {"state": "refused",
                              "words": "no check of the healed units was given"}}
    ctx.tail_running = True
    ctx.hold_save = False
    out = {"saved": {}, "golden_pending": [], "full_read": {"state": "", "words": ""}}
    try:
        tell("saved", "running", "Saving to startup…")
        try:
            _stage_save_startup(ctx)
        except PipelineStageError as exc:
            ctx.warnings.append(f"save_startup: {exc}")
        lap(ctx.laps, "tail: saved")
        out["saved"] = dict(ctx.saved_startup)
        bad = [s for s in ctx.saved_startup.values() if not s.get("ok")]
        held = [s for s in bad if s.get("held")]
        tell("saved", "partial" if held else "failed" if bad or not ctx.saved_startup else "ok",
             (f"NOT saved to startup, held: verify did not pass ({held[0].get('why')})"
              if held else "NOT saved to startup: " + "; ".join(
                  s.get("error") or "not saved" for s in bad)) if bad else
             "Saved" if ctx.saved_startup else "NOT saved to startup: nothing was saved")
        tell("commit", "running", "Committing the saved config…")
        for dev in ctx.selected_devices:
            ip = dev["ip"]
            post = ctx.post_snapshots.get(ip)
            if post is None:
                continue
            if post.get("running_config_sections"):
                # The full read the golden is committed from (decision A: a real golden, never
                # a synthesized one), on the session the push and stage 7 used.
                post["sections_read"] = post.pop("running_config_sections")
                post["running_config"] = ""
                _read_post_config(ctx, dev, post)
                lap(ctx.laps, "tail: full running configuration")
                if post.get("running_config"):
                    out["full_read"] = {"state": "ok", "words": "the whole configuration read"}
                else:
                    out["full_read"] = {"state": "failed", "words": (
                        "the whole configuration could not be read after the change ("
                        f"{post.get('running_config_error') or 'it read empty'}), so no saved config "
                        "is committed")}
            else:
                out["full_read"] = {"state": "ok", "words": "read in full before Fixed: "
                                    + (post.get("full_before_fixed") or "")}
            # The healed units checked on the read the golden would be committed from (the
            # review, finding 2): a healed line gone from it is said, and that read is never
            # committed as the device's golden.
            text = post.get("running_config") or ""
            if check is not None and text:
                try:
                    left = list(check(text) or [])
                except Exception as exc:              # noqa: BLE001 (never committed unchecked)
                    left = [f"the check could not be made ({_why(exc)})"]
                if left:
                    out["healed_gone"] = str(left[0])
                    post["running_config"] = ""
                    post["running_config_error"] = (f"its healed line is no longer on the "
                                                    f"device: {left[0]}")
        try:
            _stage_save_golden(ctx)
        except PipelineStageError as exc:
            ctx.warnings.append(f"save_golden: {exc}")
        lap(ctx.laps, "tail: saved config capture")
        out["golden_pending"] = list(ctx.golden_pending or [])
        if not out["golden_pending"]:
            # Said by the caller, which draws the commit's end once the batch has committed.
            out["golden_why"] = (
                f"its healed line is no longer on the device: {out['healed_gone']}"
                if out.get("healed_gone") else
                out["full_read"]["words"] if out["full_read"]["state"] == "failed" else
                "; ".join(s.get("reason") or "" for s in ctx.golden_skipped or [])
                or "nothing was captured")
    finally:
        ctx.tail_running = False
    return out


def roll_back_after(ctx: PipelineContext, reason: str, stage: str = "pair") -> PipelineContext:
    """Roll back a device whose OWN run passed, because the change it is half of did not (the
    paired deploy, C1908 and C1909: the far end's apply or verify, or the link's verify,
    failed), or because a heal's check after verify did not pass (board H, H4: the symptom of
    a removed feature still there, N13, or a unit not at intent; *stage* ``after_verify``).
    The same two steps a failed stage takes (`run`): what landed read back first
    (`_capture_failure_state`), then the rollback stage (`_stage_rollback`), which builds the
    undo from this run's own pre-change read (a removal's lines re-added from it), reads the
    device back after it, and marks the device's intent rolled back
    (`_note_rolled_back_intent`), the single-device path's own record of a change that did not
    land. *reason* is recorded as the run's error and the note's reason."""
    ctx.error = reason
    ctx.final_status = "failed"
    ctx.stages_failed.append(stage)
    log.warning("pipeline: rolling back a verified change (%s): %s", stage, reason)
    _capture_failure_state(ctx)
    _stage_rollback(ctx)
    return ctx


def _capture_typed_secrets(ctx: PipelineContext, repo: str, hostname: str,
                           running: str) -> None:
    """C2031: a typed account secret this deploy sent is replaced in the store by the form the
    device made of it (`credential_rotation.capture_typed_secrets`), from the configuration
    captured after verify passed; only for a device that deployed and verified. A failure is
    logged and said in ``ctx.secrets_captured``, never raised: the change itself passed."""
    from modules.nsot import credential_rotation, hostvars

    try:
        raw, _state = hostvars.committed_at_head(repo, hostname)
        intent = hostvars.from_yaml(raw) if raw is not None else {}
        ctx.secrets_captured[hostname] = credential_rotation.capture_typed_secrets(
            _list_of(ctx), hostname, intent, running)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        log.error("pipeline[8.5/save_golden]: %s's typed secrets not captured: %s",
                  hostname, type(exc).__name__)
        ctx.secrets_captured[hostname] = [{"captured": False,
                                           "why": f"not captured ({type(exc).__name__})"}]


def _stage_save_golden(ctx: PipelineContext) -> None:
    """Commit the post-deploy config as the new golden baseline.

    Part of the flow, not a callback afterwards. Emulated nodes are
    ephemeral: pushed config does not survive a redeploy, so the golden commit
    is the durable record of what was actually put on the device.

    Runs **after verify**, so it never records config that is about to be rolled
    back, and on **partial success**: devices that deployed and verified get
    their golden saved even when siblings failed. Losing a good record because
    another device failed would be the worst outcome here. A device whose save to
    startup was HELD (verify did not pass, C2701) records none either (C3568): its
    golden stays the last verified state.
    """
    import os as _os

    from modules.config import get_list_data_dir
    from modules.nsot import manifest as _manifest
    from modules.nsot.repo import GoldenItem, save_golden, stage_post_deploy

    if ctx.transient:
        # A transient plan (C3757) leaves the configuration as it was: no new golden.
        ctx.golden_result = {"ok": True, "commit": "", "changed": [], "transient": True}
        return
    if ctx.tail and not ctx.tail_running:
        # Decision (b): the full read and the golden from it are the heal's tail (`run_tail`);
        # stage 7 may have read the healed sections alone, which are never a golden.
        ctx.golden_result = {"ok": True, "commit": "", "changed": [], "tail": True}
        return
    repo = _os.path.join(get_list_data_dir(_list_of(ctx)), "config_repo")
    rolled_back = set(ctx.rolled_back_ips or [])
    failed_ips = {f.get("ip") for f in (ctx.deploy_failures or [])
                  if isinstance(f, dict)}

    items, skipped = [], []
    for dev in ctx.selected_devices:
        ip = dev["ip"]
        hostname = dev.get("hostname", ip)

        if ip in rolled_back or ip in failed_ips:
            skipped.append({"hostname": hostname, "reason": "not deployed successfully"})
            continue
        if (ctx.saved_startup.get(ip) or {}).get("held"):
            # C3568: a change verify did not pass is running but held from startup for a
            # person's decision (C2701), so its golden stays the last verified state; a
            # golden recorded here held a line verify refused (an account at another level).
            skipped.append({"hostname": hostname,
                            "reason": "verify did not pass, so its save to startup is held "
                                      "and its saved config stays the last verified one"})
            continue

        config = (ctx.post_snapshots.get(ip) or {}).get("running_config", "")
        if not config:
            # No post-deploy capture: record nothing rather than commit the
            # pre-deploy config and claim it is what the device now has.
            skipped.append({"hostname": hostname,
                            "reason": "no post-deploy config captured"})
            continue

        # Resolve the identity the manifest already holds. The inventory row
        # carries one only if the CSV has a device_uid or NetBox supplied an
        # id; when it does not, save_golden used to mint a fresh uid and the
        # device silently acquired a SECOND manifest entry. A deploy is never
        # an onboarding.
        netbox_id = dev.get("_netbox_id")
        device_uid = dev.get("device_uid", "")
        if not _manifest.identity_for(netbox_id, device_uid):
            existing, _entry = _manifest.find_by_ip(repo, ip)
            if not existing:
                existing, _entry = _manifest.find_by_name(repo, hostname)
            if existing and existing.startswith("uid:"):
                device_uid = existing.split(":", 1)[1]
            elif existing and existing.startswith("nb:"):
                netbox_id = existing.split(":", 1)[1]

        items.append(GoldenItem(hostname, config, ip,
                                netbox_id=netbox_id,
                                device_uid=device_uid))
        _capture_typed_secrets(ctx, repo, hostname, config)

    ctx.golden_skipped = skipped
    if not items:
        log.info("pipeline[8.5/save_golden]: nothing to record (%d skipped)",
                 len(skipped))
        ctx.golden_result = {"ok": True, "commit": "", "changed": []}
        return

    # Park each capture where a crashed batch can recover it. Between here and
    # the batch's commit the config exists on the device and in this process
    # and nowhere else, and the device cannot be re-read later to reconstruct
    # it — by then it may have changed again.
    for item in items:
        stage_post_deploy(repo, item.hostname, item.config_text)

    if ctx.defer_golden:
        # A batch is an EVENT. One caller, one commit, one baseline — so the
        # batch collects captures and commits once at the end rather than each
        # device committing for itself. "One call is one commit" is preserved
        # rather than special-cased: this simply is not the caller.
        ctx.golden_pending = [
            {"hostname": i.hostname, "config_text": i.config_text,
             "mgmt_ip": i.mgmt_ip, "netbox_id": i.netbox_id,
             "device_uid": i.device_uid}
            for i in items]
        ctx.golden_result = {"ok": True, "commit": "", "deferred": True,
                             "changed": [i.hostname for i in items]}
        log.info("pipeline[8.5/save_golden]: %d capture(s) handed to the batch",
                 len(items))
        return

    # allow_new=False: a pipeline deploy targets a device the inventory
    # already knows. Reaching here with no identity is a bug, not a new device.
    # baseline=False (C1459): a direct save measured only its own devices and knows no
    # inventory size, so it makes no network decision, as a one-device capture makes none; a
    # batch decides one, at its end, with its coverage.
    result = save_golden(_list_of(ctx), items, source="pipeline",
                         actor="pipeline", pipeline_id=ctx.config_id,
                         allow_new=False, baseline=False)
    ctx.golden_result = result

    if not result.get("ok"):
        raise PipelineStageError(
            f"saved config save failed: {result.get('error')} — the config IS on the "
            "device, but was not recorded")

    log.info("pipeline[8.5/save_golden]: recorded %d device(s) in %s (%d skipped)",
             len(result.get("changed", [])), result.get("commit", "")[:8], len(skipped))


# ---------------------------------------------------------------------------
# Stage 9 — Audit log (always runs)
# ---------------------------------------------------------------------------

def _stage_audit_log(ctx: PipelineContext) -> None:
    """
    Write a structured JSON audit entry.  Called from PipelineRunner.run()'s
    finally block — runs regardless of success, failure, or unhandled exception.
    """
    try:
        delta: dict[str, Any] = {}
        for ip in ctx.device_ips:
            pre  = ctx.pre_snapshots.get(ip,  {})
            post = ctx.post_snapshots.get(ip, {})
            pre_nbr  = pre.get("routing_neighbors",  {})
            post_nbr = post.get("routing_neighbors", {})
            delta[ip] = {
                "routing_protocol":       pre_nbr.get("protocol"),
                "routing_neighbors_pre":  pre_nbr.get("count"),
                "routing_neighbors_post": post_nbr.get("count"),
                # Every protocol read, by name (C62): what the verify checked.
                "routing_protocols_pre":  _protocol_counts(pre_nbr),
                "routing_protocols_post": _protocol_counts(post_nbr),
                "routes_pre":             pre.get("routes", {}).get("total_count"),
                "routes_post":            post.get("routes",{}).get("total_count"),
                "interfaces_up_pre":      pre.get("interfaces",  {}).get("up_count"),
                "interfaces_up_post":     post.get("interfaces", {}).get("up_count"),
                "verify":                 ctx.verify_result.get(ip, {}),
            }
            scoped = pre.get("scope") or post.get("scope")
            if scoped:
                # A subset says so (the review's finding 4): the -1 counts above are "not
                # read under the scope", never "none".
                delta[ip]["snapshot_scope"] = {
                    "rule": scoped.get("rule"), "interfaces": scoped.get("interfaces"),
                    "words": scoped.get("words"),
                    "not_read": (
                        "routing neighbours and the route table (-1 above), the other "
                        "interfaces' states and the configuration after"
                        if scoped.get("rule") == "access" else
                        "routing neighbours, the route table and the interfaces' states "
                        "(-1 above); the configuration after was read")}
            if post.get("running_config_scoped"):
                # Stage 7 did not read the configuration after (`_post_config_not_read`).
                delta[ip]["config_after_not_read"] = str(post["running_config_scoped"])

        entry: dict[str, Any] = {
            "schema_version":   1,
            "config_id":        ctx.config_id,
            "timestamp":        time.strftime("%Y-%m-%d %H:%M:%S"),
            "started_at":       ctx.started_at,
            "config_type":      ctx.config_type,
            "devices":          [
                {"ip": d["ip"], "hostname": d.get("hostname", d["ip"])}
                for d in ctx.selected_devices
            ],
            "stages_completed": ctx.stages_completed,
            "stages_failed":    ctx.stages_failed,
            "final_status":     ctx.final_status,
            "error":            ctx.error,
            "rollback":         ctx.rollback_performed,
            "ci_passed":        ctx.ci_passed,
            "netbox_available": ctx.intended_config.get("available", False),
            "snapshot_delta":   delta,
            "push_results":     {
                ip: {"ok": r.get("ok"), "error": r.get("error")}
                for ip, r in ctx.push_results.items()
            },
            "diff_summary":     {
                ip: {
                    k: v for k, v in s.items()
                    if k != "commands_to_add"  # omit verbose list from audit file
                }
                for ip, s in ctx.diff_summary.items()
            },
        }

        path = os.path.join(_audit_dir(), f"{ctx.config_id}.json")
        # Owner-only from creation and replaced whole (C1326): a run's audit names its
        # devices and carries each push's error words, so it is never left readable by the
        # group or the world, nor half-written by a run that stops mid-write.
        from modules.filestore import write_atomic
        write_atomic(path, json.dumps(entry, indent=2))

        log.info("pipeline[9/audit_log]: written → %s  (status=%s)", path, ctx.final_status)

    except Exception as exc:
        # Audit log failure must never mask the original pipeline error.
        log.error("pipeline[9/audit_log]: FAILED to write audit log: %s", exc)


def _audit_dir() -> str:
    from modules.config import DATA_DIR
    path = os.path.join(DATA_DIR, _AUDIT_DIR_NAME)
    filestore.make_dirs(path)
    return path


# ---------------------------------------------------------------------------
# Shared helper — operational snapshot
# ---------------------------------------------------------------------------

def _conn_of(conn):
    """The session to send the next read on. *conn* is a session, or a
    callable returning one from the pool (C272): a read that fails spends its
    session (`config_read.SPENT_ATTR`), and asking the pool for each read gets
    a new one, so one untrustworthy read does not make every later read in a
    snapshot refuse."""
    if callable(conn) and not hasattr(conn, "send_command"):
        return conn()
    return conn


def _session_for(ctx, dev):
    """The pool's session for *dev*, asked again at every read (`_conn_of`)."""
    from modules.connection import get_persistent_connection
    return lambda: get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)


#: The access rule's reads (decision 2, `_capture_scoped`): one interface's state lines, as
#: `_INTERFACES_READ` reads every interface's, and its spanning-tree state.
_INTERFACE_READ = "show interfaces {name} | include (line protocol|Internet address)"
_STP_READ = "show spanning-tree interface {name}"
#: An interface name as one token (``GigabitEthernet1/0/5``): what a scope may splice into a
#: read, never more.
_IFNAME_TOKEN = re.compile(r"[A-Za-z][A-Za-z\-]*\d[\d/.:]*")
#: A spanning-tree row a port must not be in after a change: broken (``BKN``), or held by an
#: inconsistency guard (``*ROOT_Inc``, ``*LOOP_Inc``, ``*PVID_Inc``, ``*TYPE_Inc``, ``*BA_Inc``).
_STP_BLOCKED = re.compile(r"\bBKN\b|\*\w+_Inc\b")


def _access_scope(ctx, ip: str) -> dict:
    """*ip*'s snapshot scope when the access rule narrows it (`PipelineContext.
    snapshot_scope`): a transient run, the rule ``access``, and every interface one token of
    an interface's shape; else ``{}``, the full snapshots."""
    if not getattr(ctx, "transient", False):
        return {}
    s = (getattr(ctx, "snapshot_scope", None) or {}).get(ip) or {}
    names = [n for n in s.get("interfaces") or [] if isinstance(n, str)]
    if s.get("rule") != "access" or not names or not all(
            _IFNAME_TOKEN.fullmatch(n) for n in names):
        return {}
    return {"rule": "access", "words": str(s.get("words") or ""), "interfaces": names}


def _post_config_not_read(ctx, ip: str) -> str:
    """Why stage 7 does not read *ip*'s configuration after the push, or ``""`` (it reads it):
    the operator's R3 answer (a), 2026-11-16, "the full read after only when the change alters
    the golden". A transient run (a command plan: ``net_zero: true``, never saved, no golden)
    with no removal, no re-created IP SLA operation and no IP SLA compare (each reads it) is
    not read: its own net-zero check reads the configuration after it. Every other run (a
    deploy, a cosmetic deploy, a restore) reads it: stage 8.5's golden, the restore's
    measurement against its ref, the heal's intent check after verify and the read-back of the
    sent lines are taken from it."""
    if not getattr(ctx, "transient", False):
        return ""
    rem = (ctx.removals or {}).get(ip) or {}
    if rem.get("units") or rem.get("recreates") or ip in (ctx.expect_ip_sla or {}):
        return ""
    access = _access_scope(ctx, ip)
    if access:
        return access["words"]
    return ("a transient run (net zero): it saves nothing and records no saved config, and its own "
            "net-zero check reads the configuration after it, so stage 7 does not")


#: One interface's own configuration (item 5; a command plan's net-zero check reads the same,
#: `command_plan_run._sections`).
SECTION_READ = "show running-config interface {name}"


def read_sections(ctx, dev: dict, names: list, conn=None):
    """``{name: its configuration}`` for each interface of *names*, read on the run's pooled
    session (asked of the pool at each read, C272), or on *conn* (a callable giving a session)
    when given; None when any name is not one token of an interface's shape, any read raises,
    reads empty or the device refuses it (an IOS ``%`` line): the caller then reads the whole
    configuration. One home for the section read (a command plan's net-zero check uses it)."""
    from modules.commands import run_device_command
    from modules.connection import get_persistent_connection

    out = {}
    for name in names or []:
        if not isinstance(name, str) or not _IFNAME_TOKEN.fullmatch(name):
            return None
        try:
            c = conn() if conn is not None else get_persistent_connection(
                dev, ctx.connections_pool, ctx.pool_lock)
            text = run_device_command(c, SECTION_READ.format(name=name)) or ""
        except Exception as exc:                      # noqa: BLE001 (the whole read, said)
            log.info("pipeline: %s's configuration was not read: %s", name, _why(exc))
            return None
        if not text.strip() or re.search(IOS_ERROR_PATTERN, text):
            return None
        out[name] = text
    return out


def _config_scope(ctx, ip: str) -> list:
    """The interfaces whose sections are *ip*'s configuration before (item 5,
    `PipelineContext.config_scope`), or ``[]`` (the whole): only a transient run under the
    access rule (`_access_scope`: no routing read, no route table, so nothing reads the rest of
    the configuration), every name one of the rule's interfaces. A trunk's or a routed port's
    plan (the ``routed`` or ``full`` rule) reads the whole: BGP's hold times are read from the
    configuration before (`_hold_config`)."""
    names = [n for n in ((getattr(ctx, "config_scope", None) or {}).get(ip) or [])
             if isinstance(n, str)]
    access = _access_scope(ctx, ip)
    if not names or not access or not set(names) <= set(access["interfaces"]):
        return []
    return names


def _read_like_before(ctx, ip: str, dev: dict, timeout) -> str:
    """The device's configuration now, read on a fresh connection as the failure capture and
    the rollback's read-back read it, in the SAME scope stage 4 read it before: the sections of
    `PipelineContext.config_scope` when stage 4 read those alone (so a comparison with the
    configuration before never counts every other line as landed), else the whole. Raises when
    a section cannot be read."""
    from modules.connection import with_temp_connection

    names = (((ctx.pre_snapshots or {}).get(ip)) or {}).get("running_config_sections") or []
    if not names:
        return with_temp_connection(
            dev, lambda c: c.send_command("show running-config", read_timeout=timeout))

    from modules.commands import run_device_command

    def read(c):
        got = []
        for name in names:
            # Stage 4's own read (`read_sections`): one home for the section read, its name
            # held to the same token.
            if not isinstance(name, str) or not _IFNAME_TOKEN.fullmatch(name):
                raise ValueError(f"{name!r} is not an interface name a section is read by")
            text = run_device_command(c, SECTION_READ.format(name=name),
                                      read_timeout=timeout) or ""
            if not text.strip() or re.search(IOS_ERROR_PATTERN, text):
                raise ValueError(f"{SECTION_READ.format(name=name)} could not be read")
            got.append(text)
        return "\n".join(got)
    return with_temp_connection(dev, read)


def tail_sections(ctx, ip: str) -> dict:
    """What stage 7 reads after a heal's push when it has a tail (`PipelineContext.tail`,
    decision (b)): ``{"names": [interface], "why": ""}`` when every line the program sends sits
    in an interface's section (its section read on the run's session is the read-back, and the
    full read moves to the tail); else ``{"names": [], "why"}``, the full read before Fixed,
    and why. A removal, a re-created IP SLA operation, an IP SLA compare and a paired link each
    keep the full read (each reads the whole configuration after)."""
    if not getattr(ctx, "tail", False) or getattr(ctx, "transient", False):
        return {"names": [], "why": "no tail"}
    rem = (ctx.removals or {}).get(ip) or {}
    if rem.get("recreates") or ip in (ctx.expect_ip_sla or {}) \
            or (ctx.pair_transient or {}).get(ip):
        return {"names": [], "why": ("a re-created IP SLA operation or an IP SLA compare reads "
                                     "the whole configuration after the push")}
    # A removal inside an interface's section is read back as gone from that section
    # (`removal.still_present` judges by its chain), so it is confined like any line below.
    from modules.nsot.deploy import program_leaves

    names = []
    for leaf in program_leaves(list((ctx.rendered_commands or {}).get(ip) or [])):
        chain = tuple(leaf.chain or ())
        words = chain[0].split() if chain else []
        if len(words) != 2 or words[0] != "interface" or not _IFNAME_TOKEN.fullmatch(words[1]):
            return {"names": [], "why": (f"`{leaf.line.strip()}` is not confined to one "
                                         "interface's section, so the whole configuration is "
                                         "read after the push, before Fixed")}
        names.append(words[1])
    names = list(dict.fromkeys(names))
    if not names:
        return {"names": [], "why": "the program holds no line"}
    return {"names": names, "why": ""}


def _kept_session(ctx, dev: dict, ip: str) -> str:
    """Stage 7's session (`PipelineContext.keep_session`): the push's own, its prompt read
    first (`find_prompt`: a prompt not ending ``#`` or ``>``, or a read that raises, is C272's
    unreadable session), else closed and a new one opened. Returns ``kept`` or ``new: <why>``
    for the lap. Without keep_session a new one, as before."""
    from modules.connection import close_persistent_connection, get_persistent_connection

    if getattr(ctx, "keep_session", False) and ip in (ctx.connections_pool or {}):
        try:
            conn = get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)
            # The pool's liveness check (netmiko's `is_alive`) writes one NUL byte, which IOS
            # echoes as the two characters ``^@``; `find_prompt` sent its return 0.25 s later
            # and could read only that echo (the speed pass, round 2: every heal's post-snapshot
            # signed in again, "its prompt read '^@'"). The echo is removed and, where it was
            # all that was read, the prompt is read once more (its buffer now drained); the
            # test below of what a usable prompt is stays as it was.
            prompt = (conn.find_prompt() or "").replace("^@", "").strip()
            if not prompt:
                prompt = (conn.find_prompt() or "").replace("^@", "").strip()
            # A prompt left in a configuration sub-mode (``edge1(config-if)#``) is no session to
            # read on (the review, finding 5): a new one.
            # Any sub-mode, not only ``(config…)``: ``(dhcp-config)#``, ``(cfg-crypto-trans)#``,
            # ``(ca-trustpoint)#`` (the review of 2026-11-16).
            if re.search(r"[#>]$", prompt) and not re.search(r"\([^)]*\)[#>]$", prompt):
                return "kept"
            why = f"its prompt read {prompt[-20:]!r}"
        except Exception as exc:                      # noqa: BLE001 (a new session, said)
            why = _why(exc)
        close_persistent_connection(ip, ctx.connections_pool, ctx.pool_lock)
        get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)
        return f"new: the push's session could not be used ({why})"
    close_persistent_connection(ip, ctx.connections_pool, ctx.pool_lock)
    get_persistent_connection(dev, ctx.connections_pool, ctx.pool_lock)  # reachable, or raise
    return "new"


def _hold_config(pre: dict, post: dict) -> str:
    """The configuration BGP's hold times are read from (`_watch_bgp_hold`): the one after the
    push, or, where stage 7 did not read it (`_post_config_not_read`: a transient run, net
    zero, its configuration after checked equal to this one by its own net-zero check), the one
    stage 4 read before, so a session's hold time is never read as "no BGP neighbor". A heal
    whose stage 7 read only its interfaces' sections (`tail_sections`: every line of its
    program inside them, so no BGP line moved) is read from the one before too."""
    after = (post or {}).get("running_config") or ""
    if (post or {}).get("running_config_sections"):
        return (pre or {}).get("running_config") or ""
    if after or not (post or {}).get("running_config_scoped"):
        return after
    return (pre or {}).get("running_config") or ""


def _cosmetic_scope(ctx, ip: str) -> dict:
    """*ip*'s snapshot scope when the cosmetic rule narrows it (R3, the operator, 2026-11-14
    and 2026-11-16: "a description is cosmetic: read back the line, no full-config read"): a
    run that is not transient (a deploy or a restore), whose every line the device is sent is
    one of `verify_scope.COSMETIC`'s (`verify_scope.cosmetic`, by its leaf and the section it
    sits in: descriptions, banners, SNMP's location and contact, aliases, the logging buffer;
    each changes what the device says about itself and nothing it forwards, routes or keeps a
    session on), with no removal, no re-created IP SLA operation, no IP SLA compare, no
    paired link and no declared effect (each its own verify, kept); else ``{}``, the full
    snapshots. Its verify is the read-back of its own lines from the configuration after
    (`verify_scope.read_back`), which stage 7 still reads: the golden, the save and the heal's
    intent check are taken from it."""
    if getattr(ctx, "transient", False):
        return {}
    # A removal is cosmetic too when every line it sends is (round 2, item 4: a description
    # someone added, healed by `no description`, read the full snapshots before and after):
    # each line, removals included, is classified below, and verify still reads each removal
    # back as gone (`removal.still_present`) from the configuration after.
    if ((ctx.removals or {}).get(ip) or {}).get("recreates") or \
            ip in (ctx.expect_ip_sla or {}) or (ctx.pair_transient or {}).get(ip) or \
            ((ctx.expected_effects or {}).get(ip) or {}).get("declared"):
        return {}
    from modules.nsot import verify_scope
    from modules.nsot.deploy import program_leaves

    leaves = program_leaves(list((ctx.rendered_commands or {}).get(ip) or []))
    whats = verify_scope.cosmetic_only([(tuple(leaf.chain or ()), leaf.line)
                                        for leaf in leaves])
    if not whats:
        return {}
    return {"rule": "cosmetic", "interfaces": [], "words": (
        f"every line is cosmetic ({', '.join(whats)}): no line changes what the device "
        "forwards, routes or keeps a session on, so the snapshots before and after read no "
        "routing neighbour, route table or interface state, and verify reads its own lines "
        "back from the configuration after")}


def _scope_of(ctx, ip: str) -> dict:
    """The rule that narrows *ip*'s snapshots (`_access_scope`, `_cosmetic_scope`), or
    ``{}``, the full ones."""
    return _access_scope(ctx, ip) or _cosmetic_scope(ctx, ip)


def _capture_scoped(ctx, dev: dict, ip: str, hostname: str) -> dict:
    """Stage 4's and stage 7's operational snapshot: the full one
    (`_capture_operational_snapshot`); under the cosmetic rule (`_cosmetic_scope`) none, no
    device read at all (``interfaces`` with no state and counts -1: nothing compared); under
    the access rule (`_access_scope`; the operator's decision 2, 2026-11-16) each named
    interface's state (``interfaces``, as the full read gives it, for those interfaces) and
    its spanning-tree state (``stp``, ``stp_errors``). Either way with no routing read
    (``routing_neighbors`` count -1: none checked) and no route table (``total_count`` -1:
    not checked), the snapshot's ``scope`` saying so."""
    session = _session_for(ctx, dev)
    scope = _scope_of(ctx, ip)
    if not scope:
        return _capture_operational_snapshot(session, ip, hostname)
    from modules.commands import run_device_command
    from modules.nsot.expected_effects import interface_states

    snap: dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "ip": ip, "hostname": hostname,
        "scope": scope,
        "routing_neighbors": {"protocol": "none", "count": -1, "output": "", "protocols": {},
                              "unreadable": {}},
        "routes": {"output": "", "total_count": -1},
    }
    if scope["rule"] == "cosmetic":
        snap["interfaces"] = {"output": "", "up_count": -1, "down_count": -1, "states": {}}
        return snap
    texts, errors = [], []
    for name in scope["interfaces"]:
        try:
            texts.append(run_device_command(_conn_of(session),
                                            _INTERFACE_READ.format(name=name)) or "")
        except Exception as exc:                      # noqa: BLE001 (said: an unreadable read)
            errors.append(f"{name}: {_why(exc)}")
    if errors:
        snap["interfaces"] = {"error": "; ".join(errors), "up_count": -1, "down_count": -1}
    else:
        text = "\n".join(texts)
        snap["interfaces"] = {"output": text[:3000],
                              "up_count": text.lower().count("line protocol is up"),
                              "down_count": text.lower().count("line protocol is down"),
                              "states": interface_states(text)}
    snap["stp"], snap["stp_errors"] = {}, {}
    for name in scope["interfaces"]:
        try:
            snap["stp"][name] = run_device_command(_conn_of(session),
                                                   _STP_READ.format(name=name)) or ""
        except Exception as exc:                      # noqa: BLE001 (said: an unreadable read)
            snap["stp_errors"][name] = _why(exc)
    return snap


#: A spanning-tree row's columns as IOS prints them (``VLAN0010  Desg FWD 4  128.6  P2p
#: Edge``): its instance, role and state, then the rest (the type and any guard's flag).
_STP_ROW = re.compile(r"^\s*((?:VLAN|MST)\d+)\s+(\S+)\s+(\S+)\s*(.*)$")
#: The roles a port takes only when another bridge's BPDUs reach it: on an access port, a
#: switch behind it (``Root``, ``Altn``) or its own BPDUs looped back (``Back``).
_STP_SWITCH_BEHIND = ("Root", "Altn", "Back")


def _stp_rows(text) -> dict:
    """One ``show spanning-tree interface`` answer read: ``{"state", "rows", "words"}``,
    state ``rows`` (each ``{"vlan", "role", "sts", "rest"}``, the state its letters alone),
    ``no_state`` (the port is not up, so it takes part in no instance), ``unread`` (None) or
    ``unreadable`` (the device refused it, a ``%`` line, or no row could be read)."""
    if text is None:
        return {"state": "unread", "rows": [], "words": "not read"}
    m = re.search(IOS_ERROR_PATTERN, text)
    if m:
        line = next((ln.strip() for ln in text[m.start():].splitlines() if ln.strip()), "")
        return {"state": "unreadable", "rows": [], "words": f"the device answered `{line}`"}
    if "no spanning tree info" in text.lower():
        return {"state": "no_state", "rows": [],
                "words": "no spanning-tree state (the port takes part in no instance)"}
    rows = []
    for ln in text.splitlines():
        got = _STP_ROW.match(ln)
        if got:
            # IOS runs a broken state into its cost (``BKN*4``): the state is its letters.
            sts = re.match(r"[A-Za-z]*", got.group(3)).group(0) or got.group(3)
            rows.append({"vlan": got.group(1), "role": got.group(2), "sts": sts,
                         "rest": got.group(4).strip()})
    if not rows:
        return {"state": "unreadable", "rows": [], "words": "no spanning-tree row in the answer"}
    return {"state": "rows", "rows": rows, "words": "; ".join(
        f"{r['vlan']} {r['role']} {r['sts']}" + (f" ({r['rest']})" if r["rest"] else "")
        for r in rows)}


def _stp_verdict(before, after) -> dict:
    """An access port's spanning-tree state after a change judged, from the answers *before*
    (stage 4's) and *after* (read once verify has waited): ``{"before", "after", "issues",
    "unreadable"}``, each state in the role and state read. An issue: a row broken (``BKN``)
    or held by a guard (``*ROOT_Inc``, ``*LOOP_Inc`` and the rest); a role only another
    bridge's BPDUs give (`_STP_SWITCH_BEHIND`: a switch behind the access port); an instance
    forwarding before and not after. A port with no state after (not up) judges nothing here
    (the plan's own checks judge its link); an answer that cannot be read neither passes nor
    fails (``unreadable``)."""
    b, a = _stp_rows(before), _stp_rows(after)
    out = {"before": b["words"], "after": a["words"], "issues": [], "unreadable": ""}
    if a["state"] in ("unread", "unreadable"):
        out["unreadable"] = a["words"]
        return out
    was = {r["vlan"]: r["sts"] for r in b["rows"]}
    for r in a["rows"]:
        said = f"{r['vlan']} {r['role']} {r['sts']}" + (f" ({r['rest']})" if r["rest"] else "")
        if r["sts"] == "BKN" or _STP_BLOCKED.search(r["rest"]):
            out["issues"].append(f"its spanning-tree state after the change is broken or held "
                                 f"by a guard: {said}")
        elif r["role"] in _STP_SWITCH_BEHIND:
            out["issues"].append(f"it reads {said} after the change, a role only another "
                                 "bridge's BPDUs give: a switch is behind this access port")
        elif was.get(r["vlan"]) == "FWD" and r["sts"] != "FWD":
            out["issues"].append(f"it forwarded in {r['vlan']} before the change and reads "
                                 f"{r['sts']} after it: {said}")
    return out


def _read_stp(ctx, ip: str, name: str) -> dict:
    """*name*'s spanning-tree state read now on the run's pooled session: ``{"text"}`` or
    ``{"error"}``."""
    from modules.commands import run_device_command
    from modules.connection import get_persistent_connection

    dev = next((d for d in ctx.selected_devices if d["ip"] == ip), None)
    if dev is None or not _IFNAME_TOKEN.fullmatch(name or ""):
        return {"error": "not this run's device or interface"}
    try:
        return {"text": run_device_command(get_persistent_connection(
            dev, ctx.connections_pool, ctx.pool_lock), _STP_READ.format(name=name)) or ""}
    except Exception as exc:                          # noqa: BLE001 (said: unreadable)
        return {"error": _why(exc)}


def _capture_operational_snapshot(conn, ip: str, hostname: str) -> dict:
    """
    Capture three protocol-agnostic operational metrics via SSH:

      • ``routing_neighbors`` – neighbor/adjacency count for whichever routing
        protocol is active on the device.  Probed in order: BGP → OSPF →
        EIGRP → IS-IS.  The first protocol that returns a non-empty neighbor
        table is used; the detected protocol name is stored alongside the count
        so the verify stage can report it clearly.  If no routing protocol is
        running (e.g. a pure L2 switch) the count is left at -1 and the verify
        stage skips the neighbor check entirely.
      • ``interfaces`` – count of interfaces whose line protocol is UP/DOWN.
      • ``routes``     – total IP route count from ``show ip route summary``.

    All three queries are independent; an error in one does not abort the others.
    """
    from modules.commands import run_device_command

    snap: dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "ip":        ip,
        "hostname":  hostname,
    }

    # ── Routing neighbor count (protocol-agnostic) ────────────────────────
    snap["routing_neighbors"] = _detect_routing_neighbors(conn)

    # ── Interface states ──────────────────────────────────────────────────
    try:
        intf_out   = run_device_command(
            _conn_of(conn), "show interfaces | include (line protocol|Internet address)"
        )                                             # _INTERFACES_READ
        up_count   = intf_out.lower().count("line protocol is up")
        down_count = intf_out.lower().count("line protocol is down")
        from modules.nsot.expected_effects import interface_states
        snap["interfaces"] = {
            "output":     intf_out[:3000],
            "up_count":   up_count,
            "down_count": down_count,
            # Each interface by NAME (C506): verify compares names, so a change that downs
            # one interface and brings up another cannot net to zero and hide a third.
            # Parsed from the whole read, never the truncated copy kept for display.
            "states":     interface_states(intf_out),
        }
    except Exception as exc:
        snap["interfaces"] = {"error": _why(exc), "up_count": -1, "down_count": -1}

    # ── Route table size ──────────────────────────────────────────────────
    try:
        route_out = run_device_command(_conn_of(conn), "show ip route summary")
        total     = _parse_route_total(route_out)
        snap["routes"] = {"output": route_out[:1000], "total_count": total}
    except Exception as exc:
        snap["routes"] = {"error": _why(exc), "total_count": -1}

    return snap


def _parse_rip_sources(show_ip_protocols: str):
    """Gateways RIP is hearing routes from, with the age of the last update.

    Parses the ``Routing Information Sources`` table that appears under the RIP
    section of ``show ip protocols``::

        Routing Information Sources:
          Gateway         Distance      Last Update
          192.0.2.10           120      00:00:12

    Returns a list of ``{"gateway", "distance", "last_update"}``, or None when
    the section is absent. An empty list is a real answer — RIP is configured
    but hearing from nobody — and is distinct from None, which means RIP was
    not found at all.
    """
    text = show_ip_protocols or ""
    # RIP's OWN section: from `Routing Protocol is "rip"` to the next
    # protocol. Both platforms print an "application" pseudo-protocol first
    # with an empty sources table, and reading the first table found is what
    # made every RIP device read 0 (C65, measured on s1, 2026-09-27).
    m = re.search(r'^Routing Protocol is "rip"\s*$', text, re.MULTILINE)
    if not m:
        return None
    end = re.search(r"^Routing Protocol is ", text[m.end():], re.MULTILINE)
    text = text[m.start():m.end() + end.start()] if end else text[m.start():]
    lines = text.splitlines()
    sources = []
    in_section = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("Routing Information Sources"):
            in_section = True
            continue
        if not in_section:
            continue
        if stripped.startswith("Gateway"):
            continue
        # The section ends at the next unindented line or a new heading.
        if stripped.startswith("Distance:") or (stripped and not line.startswith(" ")):
            break
        match = re.match(r"^(\d[\d.]+)\s+(\d+)\s+(\S+)", stripped)
        if match:
            sources.append({"gateway": match.group(1),
                            "distance": int(match.group(2)),
                            "last_update": match.group(3)})
    return sources if in_section else None


def _parse_bgp_summary(out: str) -> Optional[dict]:
    """Established and configured BGP peers, from THE one reader.

    ``modules.bgp_summary.parse_bgp_summary`` reads the rows. This copy of the
    job used to have its own pattern, which expected eight fields where the
    device prints ten and so counted nothing (C64), while topology's read the
    same output correctly: two readers of one output disagreeing. Returns
    None when BGP is not running, else ``{"established", "configured",
    "peers"}``.
    """
    if "BGP router identifier" not in (out or ""):
        return None
    from modules.bgp_summary import parse_bgp_summary

    peers = parse_bgp_summary(out)["peers"]
    return {"established": sum(1 for p in peers if p["established"]),
            "configured": len(peers), "peers": peers}


def _parse_route_total(route_summary: str) -> int:
    """Routes in ``show ip route summary``: networks PLUS subnets.

    The Total row's first column is Networks (classful major networks) and
    the second Subnets (C66, measured 2026-09-27: r3's ``Total 4 26 ...`` is
    30 routes, where the first version read 4, so a device could lose every
    OSPF subnet and keep its count). -1 when the row cannot be read.
    """
    m = re.search(r"^Total\s+(\d+)\s+(\d+)", route_summary or "", re.MULTILINE)
    return int(m.group(1)) + int(m.group(2)) if m else -1


def _parse_ospf_neighbor_rows(out: str) -> list:
    """``[{"neighbor_id", "state"}]`` from `show ip ospf neighbor` or
    `show ospfv3 neighbor`: both print Neighbor ID, Pri, State, ... and a
    row starts with the neighbour's router ID (measured on r1 and r3,
    tests/fixtures/operational/)."""
    rows = []
    for line in (out or "").splitlines():
        fields = line.split()
        if len(fields) >= 3 and re.match(r"^\d+\.\d+\.\d+\.\d+$", fields[0]):
            # The Interface column is last in both (C506 phase 3: a declared move is judged by
            # the interface the adjacency re-forms on).
            rows.append({"neighbor_id": fields[0], "state": fields[2],
                         "interface": fields[-1] if len(fields) >= 6 else ""})
    return rows


def _parse_ripng_next_hops(out: str) -> list:
    """RIPng's neighbours: `show ipv6 rip next-hops`, one row per next hop
    (``FE80::…/GigabitEthernet3 [5 paths]``). RIPng has no adjacency table,
    and "learned a route" is the wrong evidence: r1 hears s1 and installs
    none, because OSPFv3 carries the same prefixes at a better distance
    (measured 2026-09-27). The next hops are what it is hearing."""
    hops = []
    for line in (out or "").splitlines():
        m = re.match(r"^\s*([0-9A-Fa-f:.]+)/(\S+)\s+\[(\d+) paths?\]", line)
        if m:
            hops.append({"address": m.group(1), "interface": m.group(2),
                         "paths": int(m.group(3))})
    return hops


# Probe order decides only which protocol is PRIMARY, for callers that read
# one name. Every protocol present is read and verified (C62).
_PROTOCOL_ORDER = ("bgp", "ospf", "eigrp", "isis", "rip", "ospfv3", "ripng")

#: The command each protocol's neighbour state is read with, so a read that
#: failed names the protocol it leaves unknown (C272).
_ROUTING_READS = {"bgp": "show bgp all summary", "ospf": "show ip ospf neighbor",
                  "eigrp": "show ip eigrp neighbors", "isis": "show isis neighbors",
                  "ospfv3": "show ospfv3 neighbor", "ripng": "show ipv6 rip next-hops",
                  "rip": "show ip protocols"}
_INTERFACES_READ = "show interfaces | include (line protocol|Internet address)"


def _read_routing_protocols(conn, unreadable: dict = None) -> dict:
    """Every routing protocol the device answers for, with its neighbour
    count: ``{name: {"count", "output", ...}}``.

    Each protocol is read on its own, so a device running OSPF and BGP (r3,
    r4) or OSPF and RIP (r1, r2) is verified for both. The first version
    returned the first protocol it found, so OSPF was never read on r3 and
    r4 and RIP never on r1 and r2 (C62).
    """
    from modules.commands import run_device_command

    # A read that failed is RECORDED with its reason (C272): it used to be
    # `pass`, so a protocol whose read could not be trusted vanished, read
    # before the push as "not running" (never checked) and after it as gone.
    unreadable = {} if unreadable is None else unreadable
    found: dict = {}

    try:
        # BOTH address families: r3's intent declares an IPv6 peer too, and
        # `show ip bgp summary` lists IPv4 sessions only.
        out = run_device_command(_conn_of(conn), "show bgp all summary")
        bgp = _parse_bgp_summary(out)
        if bgp is not None:
            found["bgp"] = {"count": bgp["established"], "configured": bgp["configured"],
                            "peers": bgp["peers"], "output": out[:2000]}
    except Exception as exc:                          # noqa: BLE001
        unreadable["show bgp all summary"] = f"{type(exc).__name__}: {exc}"

    try:
        out = run_device_command(_conn_of(conn), "show ip ospf neighbor")
        if out.strip() and "Neighbor ID" in out:
            # Counts adjacencies in any state: 2WAY between DROTHERs is a
            # steady state on a broadcast segment (r1 and s3 show three), so
            # counting only FULL would be wrong. The state is kept per row.
            rows = _parse_ospf_neighbor_rows(out)
            found["ospf"] = {"count": len(rows),
                             "states": [r["state"] for r in rows],
                             "neighbors": [r["neighbor_id"] for r in rows],
                             "rows": rows,
                             "output": out[:2000]}
    except Exception as exc:                          # noqa: BLE001
        unreadable["show ip ospf neighbor"] = f"{type(exc).__name__}: {exc}"

    try:
        out = run_device_command(_conn_of(conn), "show ip eigrp neighbors")
        if out.strip() and "H " in out:
            rows = [ln for ln in out.splitlines()
                    if re.match(r"\s*\d+\s+\d+\.\d+\.\d+\.\d+", ln)]
            found["eigrp"] = {"count": len(rows), "output": out[:2000]}
    except Exception as exc:                          # noqa: BLE001
        unreadable["show ip eigrp neighbors"] = f"{type(exc).__name__}: {exc}"

    try:
        out = run_device_command(_conn_of(conn), "show isis neighbors")
        if out.strip() and "System Id" in out:
            rows = [ln for ln in out.splitlines()
                    if ln.strip() and not ln.strip().startswith("System")
                    and not ln.strip().startswith("IS-IS")]
            found["isis"] = {"count": len(rows), "output": out[:2000]}
    except Exception as exc:                          # noqa: BLE001
        unreadable["show isis neighbors"] = f"{type(exc).__name__}: {exc}"

    try:
        out = run_device_command(_conn_of(conn), "show ospfv3 neighbor")
        if "Neighbor ID" in (out or ""):
            rows = _parse_ospf_neighbor_rows(out)
            found["ospfv3"] = {"count": len(rows), "states": [r["state"] for r in rows],
                               "neighbors": [r["neighbor_id"] for r in rows],
                               "rows": rows,
                               "output": out[:2000]}
    except Exception as exc:                          # noqa: BLE001
        unreadable["show ospfv3 neighbor"] = f"{type(exc).__name__}: {exc}"

    try:
        out = run_device_command(_conn_of(conn), "show ipv6 rip next-hops")
        if "RIP process" in (out or ""):
            hops = _parse_ripng_next_hops(out)
            found["ripng"] = {"count": len(hops), "next_hops": hops, "output": out[:2000]}
    except Exception as exc:                          # noqa: BLE001
        unreadable["show ipv6 rip next-hops"] = f"{type(exc).__name__}: {exc}"

    # RIP is distance-vector: no adjacencies. Its equivalent is the Routing
    # Information Sources table under RIP's own section of `show ip protocols`
    # (C65: not the first such table, which is the "application"
    # pseudo-protocol's).
    try:
        out = run_device_command(_conn_of(conn), "show ip protocols")
        sources = _parse_rip_sources(out)
        if sources is not None:
            found["rip"] = {"count": len(sources), "sources": sources,
                            "output": out[:2000]}
    except Exception as exc:                          # noqa: BLE001
        unreadable["show ip protocols"] = f"{type(exc).__name__}: {exc}"

    return found


def _detect_routing_neighbors(conn) -> dict:
    """Every routing protocol's neighbour state, plus a PRIMARY one.

    Returns ``{"protocol", "count", "output", "protocols": {name: {...}}}``.
    ``protocols`` holds every protocol present, and verify compares each
    (C62). ``protocol`` and ``count`` name the first present in
    ``_PROTOCOL_ORDER``, kept for callers that log one name; ``count`` is -1
    and ``protocol`` "none" when no routing protocol answers, which tells
    verify to record a skip rather than a pass.
    """
    unreadable: dict = {}
    protocols = _read_routing_protocols(conn, unreadable)
    primary = next((p for p in _PROTOCOL_ORDER if p in protocols), None)
    if primary is None:
        return {"protocol": "none", "count": -1, "output": "", "protocols": {},
                "unreadable": unreadable}
    result = {"protocol": primary, "protocols": protocols, "unreadable": unreadable}
    result.update(protocols[primary])
    return result


def _unreadable(snap: dict) -> list:
    """What an operational snapshot could not read, each `command: reason`
    (C272). Before a push it refuses the deploy with nothing sent; after it,
    verify says so rather than reading the gap as a protocol down or a check
    passed."""
    out = [f"`{cmd}`: {why}" for cmd, why in sorted(
        ((snap.get("routing_neighbors") or {}).get("unreadable") or {}).items())]
    for key, cmd in (("interfaces", _INTERFACES_READ), ("routes", "show ip route summary")):
        err = (snap.get(key) or {}).get("error")
        if err:
            out.append(f"`{cmd}`: {err}")
    if snap.get("running_config_error"):
        out.append(f"`show running-config`: {snap['running_config_error']}")
    return out


def _unread_protocol(nbr: dict, protocol: str) -> str:
    """'`<command>`: <reason>' when *protocol*'s read failed in this neighbour
    snapshot, else ''."""
    cmd = _ROUTING_READS.get(protocol, "")
    why = (nbr.get("unreadable") or {}).get(cmd)
    return f"`{cmd}`: {why}" if why else ""


def _protocol_counts(snapshot: dict) -> dict:
    """``{protocol: count}`` from a neighbour snapshot, old shape or new."""
    per = snapshot.get("protocols")
    if per:
        return {name: info.get("count", -1) for name, info in per.items()}
    name, count = snapshot.get("protocol"), snapshot.get("count", -1)
    return {name: count} if name and name != "none" and count >= 0 else {}
