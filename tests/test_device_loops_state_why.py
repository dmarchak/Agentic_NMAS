"""OPERATIONS ACROSS DEVICES RUN CONCURRENTLY; a serial one states why (the
operator's standing rule, 2026-09-29, after C188 measured Save All at 101 s
read one device after another and 40.9 s at once).

- READS across devices run concurrently by default. A serial read loop is a
  defect unless it states why.
- WRITES across devices run concurrently only where nothing depends on
  order. The deploy batch is sequential ON PURPOSE: its circuit breaker
  stops a bad change after the first device it breaks, and a concurrent push
  would reach the whole fleet before anything could notice. The ordering IS
  the safety.
- Any sequential multi-device operation states why, the way a green toast
  must (`test_results_are_drawn.GREEN_TOASTS`).

What is mechanised, and what cannot be:
- `SCANNED`: every loop that calls the device layer DIRECTLY (an SSH open or
  a command sent) in the program and its scripts, found by parsing, exact
  both ways. Each is `sequential` with its stated reason, `one_device` (a
  loop over one device's commands or retries, not across devices), or
  `unstated` (registered as C199 with the class the rule gives it).
- `SURVEYED`: loops the scan CANNOT see, because the per-device work sits
  behind a call (`run_batch` through `run_one`, the startup check through
  `check`, the freshness reader through HTTP to Oxidized, NetBox REST per
  object). Found by the 2026-09-29 survey, the weaker form: a list only as
  complete as the survey that made it, and it says so.
"""

import ast
import os

from tests import source_index
from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: A call to one of these opens a session to a device or sends it a command.
DEVICE_IO = {"get_persistent_connection", "with_temp_connection", "open_ssh",
             "ConnectHandler", "run_device_command", "verify_device_connection",
             "is_device_online", "_read_running", "send_command", "send_config_set",
             "send_command_timing"}

KINDS = {"sequential", "one_device", "unstated"}

_ONE_RUN = ("one device per run: `routes/deploy.py` `_deploy_one` hands the pipeline ONE "
            "device, and the batch above it is sequential for its circuit breaker")

#: (file, function) -> (kind, why). Exact both ways against the scan.
SCANNED = {
    # (run_chat.execute_tool's loop left 2026-10-08: the `execute_command*` tools read through
    # the reads engine, concurrent across devices by `fanout.read_each`; C548, R5.)
    # (modules/bulk_ops.py's two left 2026-10-15 with today's bulk commands, 7.8.)
    ("modules/nsot/reload_op.py", "read_device.read"): (
        "one_device", "the image files ONE device's `show version` and `show boot` name, each "
                      "a `dir` on that device's one session (Reload's preview, P.14)"),
    ("modules/readers/endpoints.py", "read_device"): (
        "one_device", "the platform pack's reads on ONE device's session; the reader reads the "
                      "devices concurrently by `fanout.read_each` (C1772)"),
    ("modules/pipeline.py", "_stage_pre_snapshot"): ("sequential", _ONE_RUN),
    ("modules/pipeline.py", "_read_vlans"): (
        "one_device", "the VLANs ONE device's program configures, each a `show vlan id` on "
                      "that device's post-change session (C1646)"),
    # The section reads the deploy, a command plan's net-zero check and the rollback's
    # read-back share (e400a31f, 7b300f39, 8a4090f3): one interface after another on ONE
    # device's session.
    ("modules/pipeline.py", "read_sections"): (
        "one_device", "the interfaces of ONE device a program touches, each a `show "
                      "running-config interface` on that device's pooled session (e400a31f)"),
    ("modules/pipeline.py", "_read_like_before.read"): (
        "one_device", "the rollback's read-back of ONE device's touched interfaces, each on "
                      "its one session through run_device_command (8a4090f3)"),
    ("modules/pipeline.py", "_capture_scoped"): (
        "one_device", "a scoped capture of ONE device: each interface the run touched, read on "
                      "its one session (7b300f39, R3)"),
    ("modules/pipeline.py", "_stage_rollback"): ("sequential", _ONE_RUN),
    ("modules/nsot/credential_rotation.py", "push_rotation"): (
        "one_device", "the rotation's commands on the one session it verifies on"),
    ("modules/sdn/openflow_config.py", "agent_reads_back"): (
        "one_device", "ONE switch's `show openflow` read again on its held session, up to "
                      "`VERIFY_READS` times, until its OpenFlow agent lists the program's "
                      "bound interfaces (C2779): a settle wait on one device, never a loop "
                      "over devices"),
    ("modules/connection.py", "open_ssh"): (
        "one_device", "C698: one device's connect tried a second time when its SSH transport "
                      "never came up, holding the same session slot; never a loop over devices"),
    ("scripts/netmiko_timing_probe.py", "main"): (
        "one_device", "a timing probe comparing two modes on one device: overlapping "
                      "them would measure each against the other"),
    ("scripts/nmas-capture-output", "capture.work"): (
        "one_device", "the commands captured on one device's session"),
}

#: Loops the scan cannot see (the work is behind a call). (file, function)
#: -> (kind, why), from the 2026-09-29 survey.
SURVEYED = {
    ("modules/heal/detect.py", "run"): (
        "sequential", "each read is `drift_check.check_device`, which holds the network's one "
                      "drift-run lock across processes (`_OneRun`), so two reads of one network "
                      "at once refuse each other (`DriftRunning`); a pass reads at most "
                      "`READS_PER_PASS` and names the rest (board H, H2)"),
    ("modules/heal/decide.py", "run"): (
        "sequential", "each decision's rate guards (per device, per network, the same deviation "
                      "twice: board H section 6, guards 9 to 11) count the decisions recorded "
                      "before it, so two decided at once could both pass a limit one of them "
                      "reaches; one read per incident, under the network's heal lock (H3)"),
    ("modules/nsot/deploy.py", "run_batch"): (
        "sequential", "the circuit breaker: `CircuitBreaker` stops the batch after the "
                      "first device a bad change breaks, and `max_workers()` says vIOS-L2 "
                      "has few vty lines; a concurrent branch exists behind "
                      "`deploy_max_workers` (default 1)"),
    ("modules/netbox_client.py", "remove_list_from_netbox._run"): (
        "sequential", "`_REMOVAL_ORDER`: terminations before tunnels, contained objects "
                      "before containers, so referential integrity holds"),
    ("modules/netbox_client.py", "_sync_list_to_netbox_impl"): (
        "sequential", "WRITES whose order matters (the operator's decision on C199, "
                      "2026-09-29): shared objects (sites, VLANs, prefixes, VRFs) are "
                      "created on first encounter, so concurrent devices would race to "
                      "create one and duplicate it (C133), and the cable pass needs every "
                      "device's interfaces first"),
    ("modules/netbox_client.py", "sync_all_lists_to_netbox"): (
        "sequential", "lists share NetBox objects as devices do, created on first "
                      "encounter, so concurrent lists would race to create them (C199's "
                      "decision)"),
    ("lab/clab-sync/clab-startup-sync.sh", "reconcile and diff loops"): (
        "sequential", "reads over ssh to ONE host, the lab VM, not to the devices: a burst "
                      "of them meets sshd's MaxStartups (10 unauthenticated by default), "
                      "before a single commit; a person reads the diff in the order it prints"),
    ("scripts/nmas-netbox-repair-addresses", "walk / plan / apply"): (
        "sequential", "not a loop over network devices: one NetBox's records, a one-off "
                      "repair run by hand whose writes read back one by one"),
    ("scripts/nmas-netbox-status-reset", "_plan / apply"): (
        "sequential", "not a loop over network devices: one NetBox's records, a one-off "
                      "correction run by hand"),
    ("scripts/nmas-netbox-mask-context", "main"): (
        "sequential", "not a loop over network devices: one NetBox's records, each write "
                      "read back before the next"),
    ("scripts/nmas-netbox-untagged", "main"): (
        "sequential", "not a loop over network devices: one NetBox's recorded objects, a "
                      "one-off audit run by hand"),
}


def _files():
    yield from tracked("modules", "routes", suffix=".py")
    yield os.path.join(ROOT, "app.py")
    scripts = os.path.join(ROOT, "scripts")
    for f in sorted(os.listdir(scripts)):
        if os.path.isfile(os.path.join(scripts, f)):
            yield os.path.join(scripts, f)


def _calls(node) -> set:
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")
            if name in DEVICE_IO:
                out.add(name)
    return out


def scan_source(text: str, rel: str) -> set:
    """``{(rel, qualified function)}`` for every loop in *text* that calls
    the device layer directly."""
    return scan_tree(ast.parse(text), rel)


def scan_tree(tree, rel: str) -> set:
    """`scan_source` over a parsed module (C3594: a file read from disk takes the process's
    one parse of it, `source_index.tree`; a planted source is parsed by itself)."""
    found = set()

    def visit(node, qual):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                visit(ch, qual + [ch.name])
                continue
            if isinstance(ch, (ast.For, ast.AsyncFor, ast.While, ast.ListComp, ast.SetComp,
                               ast.DictComp, ast.GeneratorExp)) and _calls(ch):
                found.add((rel, ".".join(qual) or "<module>"))
            visit(ch, qual)

    visit(tree, [])
    return found


def scan() -> tuple:
    found, parsed = set(), 0
    for path in _files():
        try:
            found |= scan_tree(source_index.tree(path), os.path.relpath(path, ROOT))
            parsed += 1
        except (SyntaxError, UnicodeDecodeError, ValueError):
            continue                      # a shell script is not Python
    return found, parsed


class TestEverySerialDeviceLoopStatesWhy:
    def test_the_scan_is_exactly_the_declared_set(self):
        found, parsed = scan()
        assert parsed >= 170, parsed          # 191 measured, 2026-09-29
        new = sorted(found - set(SCANNED))
        assert new == [], (
            f"a loop over devices calls the device layer and is declared nowhere: {new}. "
            "A READ across devices runs concurrently; anything else states why here.")
        ghosts = sorted(set(SCANNED) - found)
        assert ghosts == [], f"declared and no longer found: {ghosts}"

    def test_the_scan_finds_something(self):
        found, _ = scan()
        assert ("modules/nsot/reload_op.py", "read_device.read") in found
        assert ("modules/pipeline.py", "_stage_rollback") in found
        assert len(found) >= 8  # 8 since 2026-10-15: today's bulk commands left (7.8); 10 since 2026-10-14: the AI device warm-up left (D15)

    def test_a_planted_serial_read_is_found(self):
        planted = ("def read_them(devices):\n"
                   "    for d in devices:\n"
                   "        with_temp_connection(d, lambda c: c.send_command('show clock'))\n")
        assert scan_source(planted, "x.py") == {("x.py", "read_them")}
        concurrent = ("def read_them(devices, pool):\n"
                      "    return [pool.submit(one, d) for d in devices]\n")
        assert scan_source(concurrent, "x.py") == set()

    def test_every_declaration_has_a_kind_and_a_reason(self):
        for table in (SCANNED, SURVEYED):
            for key, (kind, why) in table.items():
                assert kind in KINDS, key
                assert len(why.split()) >= 5, key
                if kind == "unstated":
                    assert why.startswith("C199"), key
                if kind == "sequential" and "C202" in why:
                    assert "lock" in why, key

    def test_the_surveyed_files_exist(self):
        """A survey entry naming a file that is gone is a ghost."""
        for path, _fn in SURVEYED:
            assert os.path.exists(os.path.join(ROOT, path)), path

    def test_the_deploy_batch_stays_sequential_for_its_breaker(self):
        """The one ordering that IS the safety: the default must not drift to
        concurrent without this test being read."""
        from modules.settings_schema import DEFAULTS

        assert DEFAULTS.get("deploy_max_workers", 1) == 1


class TestTheConvertedReadsRunAtOnce:
    """The READ loops the rule converted (2026-09-29): each through the one
    helper, `modules.fanout.read_each`, and gone from the declared serial set."""

    # modules/nsot/freshness.py's Oxidized read was converted too, and removed in Phase 3; so
    # was app.py's Refresh Hostnames read, removed at 7.8 (2026-10-12).
    CONVERTED = [("modules/nsot/startup_check.py", "read_each(lambda lr: _unless_held("),
                 ("scripts/nmas-golden-state", "read_each(one, devices"),
                 # routes/onboard.py's pending banner read (read_each(_ztp.progress, …)) left
                 # with today's pending banner at 7.8 (2026-10-17, P7-25); v2's pending page
                 # reads one device.
                 # C1476 (2026-10-21): each device measured from its name's cut, through
                 # measure_device, which reads gaps_from; still one read_each over them all.
                 ("scripts/nmas-heartbeat-rules", "read_each(lambda h: measure_device(")]

    def test_each_uses_the_helper(self):
        for path, call in self.CONVERTED:
            src = open(os.path.join(ROOT, path), encoding="utf-8").read()
            assert call in src, (path, call)

    def test_none_is_still_declared_serial(self):
        declared = {p for p, _f in set(SCANNED) | set(SURVEYED)}
        assert not declared & {"modules/nsot/startup_check.py",
                               "scripts/nmas-golden-state", "routes/onboard.py",
                               "scripts/nmas-heartbeat-rules"}

    def test_the_helper_runs_at_once_keeps_order_and_isolates_a_failure(self):
        import threading
        import time

        from modules.fanout import Failed, read_each

        state, mu = {"now": 0, "peak": 0}, threading.Lock()

        def slow(i):
            with mu:
                state["now"] += 1
                state["peak"] = max(state["peak"], state["now"])
            try:
                time.sleep(0.05 * (5 - i))            # the first finishes last
                if i == 2:
                    raise TimeoutError("unreachable")
                return i * 10
            finally:
                with mu:
                    state["now"] -= 1

        got = read_each(slow, range(5))
        assert state["peak"] == 5, "every read in flight at once"
        assert [g if not isinstance(g, Failed) else "F" for g in got] == [0, 10, "F", 30, 40]
        assert "TimeoutError: unreachable" == str(got[2])
        assert read_each(slow, []) == []
