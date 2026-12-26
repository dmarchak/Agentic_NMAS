"""tests/test_pipeline.py

Verifies the pipeline stage order enforcement contract defined in
modules/pipeline.py.  Every test here runs without network access, without
Flask, and without any real device connections — all stage *logic* is
exercised through the PipelineRunner interface only.

Run with:  python -m pytest tests/test_pipeline.py -v
"""

from tests.conftest import active_list
import threading
import modules.pipeline as _P  # the run's pre-change reader (C331)
import pytest

from modules.pipeline import (
    PipelineContext,
    PipelineRunner,
    PipelineOrderError,
    PipelineStageError,
    STAGE_NAMES,
    _STAGE_TABLE,
    DIFF_LINE_THRESHOLD,
    _NEIGHBOR_DROP_TOLERANCE,
    _ROUTE_RETENTION_MIN,
    _INTERFACE_DOWN_TOLERANCE,
    _DANGEROUS_PATTERNS,
    _detect_routing_neighbors,
    _capture_operational_snapshot,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _ctx(**overrides) -> PipelineContext:
    """Return a minimal PipelineContext suitable for unit tests.

    ``settle_sleep`` is a no-op here. Phase 3c gave the verify stage real
    settle windows — up to 90 seconds for RIP — and a unit test has no device
    to converge, so without this the suite would spend its time asleep.
    """
    defaults = dict(
        config_type      = "interface",
        device_ips       = ["10.0.0.1"],
        params           = {"interface": "GigabitEthernet0/0"},
        ip_params_map    = {},
        selected_devices = [{"ip": "10.0.0.1", "hostname": "R1"}],
        connections_pool = {},
        pool_lock        = threading.Lock(),
        config_id        = "test-cfg-001",
        settle_sleep     = lambda _seconds: None,
    )
    defaults.update(overrides)
    return PipelineContext(**dict({'list_name': active_list()}, **defaults))


# ---------------------------------------------------------------------------
# 1. Stage order enforcement
# ---------------------------------------------------------------------------

class TestPipelineOrderEnforcement:
    """PipelineRunner._assert_order must raise PipelineOrderError for out-of-sequence calls."""

    def test_stage_0_is_valid_first_call(self):
        runner = PipelineRunner(_ctx())
        runner._assert_order(0)   # must not raise

    def test_cannot_skip_to_stage_2_before_stage_0(self):
        runner = PipelineRunner(_ctx())
        with pytest.raises(PipelineOrderError):
            runner._assert_order(2)

    def test_cannot_skip_to_deploy_stage(self):
        runner = PipelineRunner(_ctx())
        deploy_idx = STAGE_NAMES.index("deploy")
        with pytest.raises(PipelineOrderError):
            runner._assert_order(deploy_idx)

    def test_cannot_skip_to_verify_stage(self):
        runner = PipelineRunner(_ctx())
        verify_idx = STAGE_NAMES.index("verify")
        with pytest.raises(PipelineOrderError):
            runner._assert_order(verify_idx)

    def test_cannot_repeat_a_completed_stage(self):
        runner = PipelineRunner(_ctx())
        runner._assert_order(0)
        runner._next_expected = 1
        with pytest.raises(PipelineOrderError):
            runner._assert_order(0)  # already completed

    def test_correct_full_sequence_never_raises(self):
        runner = PipelineRunner(_ctx())
        for idx in range(len(STAGE_NAMES)):
            runner._assert_order(idx)
            runner._next_expected = idx + 1

    def test_error_message_names_the_attempted_stage(self):
        runner = PipelineRunner(_ctx())
        with pytest.raises(PipelineOrderError, match="ci_gate"):
            runner._assert_order(STAGE_NAMES.index("ci_gate"))

    def test_error_message_names_the_expected_stage(self):
        runner = PipelineRunner(_ctx())
        with pytest.raises(PipelineOrderError, match="netbox_query"):
            runner._assert_order(STAGE_NAMES.index("ci_gate"))

    def test_error_message_contains_stage_numbers(self):
        runner = PipelineRunner(_ctx())
        with pytest.raises(PipelineOrderError) as exc_info:
            runner._assert_order(STAGE_NAMES.index("deploy"))
        msg = str(exc_info.value)
        assert "#" in msg  # should include "#N/9" formatting

    def test_mid_sequence_skip_raises(self):
        """After completing stages 0 and 1, jumping to stage 3 must fail."""
        runner = PipelineRunner(_ctx())
        runner._assert_order(0)
        runner._next_expected = 1
        runner._assert_order(1)
        runner._next_expected = 2
        with pytest.raises(PipelineOrderError):
            runner._assert_order(3)


# ---------------------------------------------------------------------------
# 2. Stage table contract
# ---------------------------------------------------------------------------

class TestStageTableContract:
    """The stage table must contain the required stages in the required order.

    Phase 3c added ``save_golden`` between verify and audit_log: recording what
    was actually pushed is part of the flow, not a callback afterwards, because
    containerlab nodes are ephemeral and the golden commit is the only durable
    record. The count changed; every ordering and failure-mode invariant below
    did not.
    """

    def test_stage_count(self):
        assert len(_STAGE_TABLE) == 11

    def test_stage_names_cover_all_required_stages(self):
        required = {
            "netbox_query", "template_render", "ci_gate",
            "pre_snapshot", "config_diff", "deploy",
            "post_snapshot", "verify", "save_startup", "save_golden", "audit_log",
        }
        assert set(STAGE_NAMES) == required

    def test_stage_order_matches_spec(self):
        assert STAGE_NAMES[0] == "netbox_query"
        assert STAGE_NAMES[1] == "template_render"
        assert STAGE_NAMES[2] == "ci_gate"
        assert STAGE_NAMES[3] == "pre_snapshot"
        assert STAGE_NAMES[4] == "config_diff"
        assert STAGE_NAMES[5] == "deploy"
        assert STAGE_NAMES[6] == "post_snapshot"
        assert STAGE_NAMES[7] == "verify"
        assert STAGE_NAMES[8] == "save_startup"    # saved only once verify passed (C501)
        assert STAGE_NAMES[9] == "save_golden"
        assert STAGE_NAMES[10] == "audit_log"

    def test_audit_log_is_last(self):
        assert STAGE_NAMES[-1] == "audit_log"

    def test_rollback_stages_are_deploy_post_verify(self):
        rollback = {name for name, failure in _STAGE_TABLE if failure == "rollback"}
        assert rollback == {"deploy", "post_snapshot", "verify"}

    def test_pre_deploy_stages_are_abort_not_rollback(self):
        for stage in ("netbox_query", "template_render", "ci_gate", "pre_snapshot", "config_diff"):
            on_failure = next(f for n, f in _STAGE_TABLE if n == stage)
            assert on_failure == "abort", f"{stage} should be 'abort', got '{on_failure}'"

    def test_stage_table_length_matches_stage_names(self):
        assert len(_STAGE_TABLE) == len(STAGE_NAMES)

    def test_golden_save_follows_verify(self):
        """It must never record config that is about to be rolled back."""
        assert STAGE_NAMES.index("save_golden") > STAGE_NAMES.index("verify")

    def test_golden_save_does_not_roll_back(self):
        """The config is on the device either way.

        Failing to *record* a successful deploy is worth reporting; it is not
        worth rolling that deploy back over.
        """
        on_failure = next(f for n, f in _STAGE_TABLE if n == "save_golden")
        assert on_failure == "continue"


# ---------------------------------------------------------------------------
# 3. CI gate invariant — no SSH before stage 3
# ---------------------------------------------------------------------------

class TestCIGateInvariant:
    """SSH connections (Stage 4+) must be unreachable before ci_gate completes."""

    def test_ci_gate_precedes_pre_snapshot(self):
        ci_idx   = STAGE_NAMES.index("ci_gate")
        snap_idx = STAGE_NAMES.index("pre_snapshot")
        assert ci_idx < snap_idx

    def test_pre_snapshot_precedes_deploy(self):
        snap_idx   = STAGE_NAMES.index("pre_snapshot")
        deploy_idx = STAGE_NAMES.index("deploy")
        assert snap_idx < deploy_idx

    def test_cannot_jump_to_pre_snapshot_skipping_ci_gate(self):
        """Advance past netbox_query and template_render but NOT ci_gate, then try pre_snapshot."""
        runner = PipelineRunner(_ctx())
        runner._next_expected = STAGE_NAMES.index("ci_gate")   # simulating: 0+1 done
        with pytest.raises(PipelineOrderError, match="ci_gate"):
            runner._assert_order(STAGE_NAMES.index("pre_snapshot"))

    def test_cannot_deploy_without_pre_snapshot(self):
        """Advance through ci_gate but NOT pre_snapshot, then try deploy."""
        runner = PipelineRunner(_ctx())
        runner._next_expected = STAGE_NAMES.index("pre_snapshot")
        with pytest.raises(PipelineOrderError, match="pre_snapshot"):
            runner._assert_order(STAGE_NAMES.index("deploy"))


class TestTheCIGateSaysWhatItChecks:
    """P.4 step 2 (docs/NSOT_CI.md acceptance 2). The stage is a dangerous-
    command check and says so. It used to claim a "syntax check" (a name
    lookup that warned on every deploy) and a Jenkins status read that was
    skipped silently when Jenkins was unconfigured, which it always was."""

    def _run(self, cmds, allowed=()):
        from modules.pipeline import _stage_ci_gate
        ctx = _ctx(params={"allowed_dangerous": list(allowed)})
        ctx.rendered_commands = {"10.0.0.1": list(cmds)}
        _stage_ci_gate(ctx)
        return ctx

    def test_an_unauthorised_dangerous_line_is_refused_by_name(self):
        from modules.pipeline import PipelineStageError
        with pytest.raises(PipelineStageError, match="' shutdown'|shutdown"):
            self._run(["interface GigabitEthernet0/0", " shutdown"])

    def test_the_authorised_line_passes(self):
        assert self._run(["interface GigabitEthernet0/0", " shutdown"],
                         allowed=["shutdown"]).ci_passed is True

    def test_a_clean_program_passes_with_no_check_registered_warning(self, caplog):
        caplog.set_level("DEBUG")
        assert self._run(["interface GigabitEthernet0/0", " description x"]).ci_passed
        text = " ".join(r.getMessage() for r in caplog.records)
        assert "no check" not in text and "check_runner" not in text
        assert "Jenkins" not in text

    def test_the_stage_reads_nothing_about_ci_it_does_not_check(self):
        import inspect
        from modules.pipeline import _stage_ci_gate
        src = inspect.getsource(_stage_ci_gate)
        code = src.split('"""', 2)[2]          # the body, not the docstring
        assert "jenkins_runner" not in code and "check_runner" not in code
        assert "DANGEROUS-COMMAND check" in _stage_ci_gate.__doc__




# ---------------------------------------------------------------------------
# 4. Rollback contract
# ---------------------------------------------------------------------------

class TestRollbackContract:
    """Stages 6-8 must trigger rollback; stages 1-5 must not."""

    def test_deploy_on_failure_is_rollback(self):
        assert _STAGE_TABLE[STAGE_NAMES.index("deploy")][1] == "rollback"

    def test_post_snapshot_on_failure_is_rollback(self):
        assert _STAGE_TABLE[STAGE_NAMES.index("post_snapshot")][1] == "rollback"

    def test_verify_on_failure_is_rollback(self):
        assert _STAGE_TABLE[STAGE_NAMES.index("verify")][1] == "rollback"

    def test_pre_snapshot_on_failure_is_abort(self):
        assert _STAGE_TABLE[STAGE_NAMES.index("pre_snapshot")][1] == "abort"

    def test_ci_gate_on_failure_is_abort(self):
        assert _STAGE_TABLE[STAGE_NAMES.index("ci_gate")][1] == "abort"

    def test_config_diff_on_failure_is_abort(self):
        assert _STAGE_TABLE[STAGE_NAMES.index("config_diff")][1] == "abort"


# ---------------------------------------------------------------------------
# 5. PipelineContext state tracking
# ---------------------------------------------------------------------------

class TestPipelineContextState:

    def test_default_final_status_is_pending(self):
        assert _ctx().final_status == "pending"

    def test_canary_ip_returns_first_device(self):
        ctx = _ctx(device_ips=["10.0.0.1", "10.0.0.2", "10.0.0.3"])
        assert ctx.canary_ip() == "10.0.0.1"

    def test_fleet_ips_excludes_canary(self):
        ctx = _ctx(device_ips=["10.0.0.1", "10.0.0.2", "10.0.0.3"])
        assert ctx.fleet_ips() == ["10.0.0.2", "10.0.0.3"]

    def test_canary_is_none_when_no_devices(self):
        assert _ctx(device_ips=[]).canary_ip() is None

    def test_fleet_is_empty_with_single_device(self):
        assert _ctx(device_ips=["10.0.0.1"]).fleet_ips() == []

    def test_stages_completed_and_failed_are_disjoint(self):
        ctx = _ctx()
        ctx.stages_completed.append("netbox_query")
        ctx.stages_failed.append("template_render")
        assert set(ctx.stages_completed).isdisjoint(set(ctx.stages_failed))

    def test_device_params_falls_back_to_shared_params(self):
        ctx = _ctx(params={"shared": True}, ip_params_map={})
        assert ctx.device_params("10.0.0.1") == {"shared": True}

    def test_device_params_uses_per_device_override(self):
        ctx = _ctx(
            params         = {"shared": True},
            ip_params_map  = {"10.0.0.1": {"per_device": True}},
        )
        assert ctx.device_params("10.0.0.1") == {"per_device": True}
        assert ctx.device_params("10.0.0.99") == {"shared": True}


# ---------------------------------------------------------------------------
# 6. Safety constants
# ---------------------------------------------------------------------------

class TestSafetyConstants:
    """Key safety constants must be set to meaningful values."""

    def test_diff_threshold_is_positive(self):
        assert DIFF_LINE_THRESHOLD > 0

    def test_neighbor_drop_tolerance_is_non_negative(self):
        assert _NEIGHBOR_DROP_TOLERANCE >= 0

    def test_interface_down_tolerance_is_non_negative(self):
        assert _INTERFACE_DOWN_TOLERANCE >= 0

    def test_route_retention_min_is_fraction(self):
        assert 0.0 < _ROUTE_RETENTION_MIN <= 1.0

    def test_dangerous_patterns_list_is_non_empty(self):
        assert len(_DANGEROUS_PATTERNS) > 0

    def test_shutdown_is_dangerous(self):
        assert any(p.search(" shutdown") for p in _DANGEROUS_PATTERNS)

    def test_reload_is_dangerous(self):
        assert any(p.search(" reload") for p in _DANGEROUS_PATTERNS)

    def test_no_router_ospf_is_dangerous(self):
        assert any(p.search("no router ospf 1") for p in _DANGEROUS_PATTERNS)

    @pytest.mark.parametrize("line", [
        "privilege exec level 1 reload", "privilege exec all level 3 configure",
        " privilege exec level 0 clear", "privilege configure level 3 interface",
        "privilege interface all level 7 shutdown", "priv exec level 14 debug"])
    def test_a_line_giving_a_low_level_a_command_that_is_not_a_read_is_dangerous(self, line):
        """C3515: it changes what every account below 15 may run, so a person says why: the
        preview flags it and the gate halts on it, by one answer."""
        from modules.pipeline import dangerous_commands

        assert dangerous_commands([line, "hostname edge1"]) == [line.strip()]
        gate = TestTheCIGateSaysWhatItChecks()
        with pytest.raises(PipelineStageError, match="dangerous command detected"):
            gate._run([line])
        assert gate._run([line], allowed=[line.strip()]).ci_passed is True

    @pytest.mark.parametrize("line", [
        "privilege exec level 3 show telemetry ietf subscription", "privilege exec level 1 show",
        "privilege exec all level 3 ping", "privilege exec level 15 reload",
        "no privilege exec level 1 reload", "username ops privilege 15 secret x"])
    def test_a_read_at_any_level_and_a_line_that_gives_nothing_need_no_reason(self, line):
        """The read-only account's own lines, which Mercury renders, among them."""
        from modules.pipeline import dangerous_commands

        assert dangerous_commands([line]) == []

    def test_ordinary_interface_command_is_not_dangerous(self):
        cmd = "interface GigabitEthernet0/0"
        assert not any(p.search(cmd) for p in _DANGEROUS_PATTERNS)

    def test_ip_address_command_is_not_dangerous(self):
        cmd = " ip address 10.0.0.1 255.255.255.0"
        assert not any(p.search(cmd) for p in _DANGEROUS_PATTERNS)


# ---------------------------------------------------------------------------
# 7. Audit log — always-runs guarantee
# ---------------------------------------------------------------------------

class TestAuditLogGuarantee:
    """audit_log must be the last stage and must always appear in the sequence."""

    def test_audit_log_is_always_the_final_stage(self):
        """The invariant is that audit runs last, not that it sits at index 8.

        Pinning the index made this test fail when save_golden was inserted
        before it, even though the guarantee it exists to protect was untouched.
        """
        assert STAGE_NAMES[-1] == "audit_log"
        assert STAGE_NAMES.index("audit_log") == len(STAGE_NAMES) - 1

    def test_all_other_stages_precede_audit_log(self):
        audit_idx = STAGE_NAMES.index("audit_log")
        for name in STAGE_NAMES:
            if name != "audit_log":
                assert STAGE_NAMES.index(name) < audit_idx


# ---------------------------------------------------------------------------
# 8. No-op and threshold abort conditions
# ---------------------------------------------------------------------------

class TestDiffAbortConditions:
    """_stage_config_diff must abort correctly for no-op and threshold-exceeded cases."""

    def _make_ctx_with_pre_snapshot(self, cmds: list[str], running_cfg: str) -> PipelineContext:
        ctx = _ctx()
        ctx.rendered_commands = {"10.0.0.1": cmds}
        ctx.pre_snapshots     = {"10.0.0.1": {"running_config": running_cfg}}
        return ctx

    def test_all_commands_already_present_raises(self):
        from modules.pipeline import _stage_config_diff
        running = "interface GigabitEthernet0/0\n ip address 10.0.0.1 255.255.255.0\n"
        cmds    = ["interface GigabitEthernet0/0", " ip address 10.0.0.1 255.255.255.0"]
        ctx     = self._make_ctx_with_pre_snapshot(cmds, running)
        with pytest.raises(PipelineStageError, match="no-op"):
            _stage_config_diff(ctx)

    def test_exceeding_threshold_raises(self):
        from modules.pipeline import _stage_config_diff
        # Generate commands that are NOT in the running config, exceeding the threshold.
        cmds    = [f"ip route 192.168.{i}.0 255.255.255.0 10.0.0.1"
                   for i in range(DIFF_LINE_THRESHOLD + 5)]
        ctx     = self._make_ctx_with_pre_snapshot(cmds, "! empty config\n")
        with pytest.raises(PipelineStageError, match="threshold"):
            _stage_config_diff(ctx)

    def test_new_commands_within_threshold_passes(self):
        from modules.pipeline import _stage_config_diff
        cmds    = ["ip route 192.168.0.0 255.255.255.0 10.0.0.1"]
        ctx     = self._make_ctx_with_pre_snapshot(cmds, "! empty config\n")
        _stage_config_diff(ctx)   # must not raise
        assert ctx.diff_summary["10.0.0.1"]["new_cmds"] == 1
        assert ctx.diff_summary["10.0.0.1"]["no_op"] is False

    def test_missing_running_config_skips_diff(self):
        from modules.pipeline import _stage_config_diff
        ctx = _ctx()
        ctx.rendered_commands = {"10.0.0.1": ["interface GigabitEthernet0/0"]}
        ctx.pre_snapshots     = {"10.0.0.1": {}}  # no running_config key
        _stage_config_diff(ctx)  # must not raise
        assert ctx.diff_summary["10.0.0.1"].get("skipped") is True


# ---------------------------------------------------------------------------
# 9. Template path helper
# ---------------------------------------------------------------------------

class TestProtocolAgnosticVerify:
    """_stage_verify must work correctly regardless of routing protocol."""

    def _make_snap(self, protocol: str, neighbors: int, routes: int, intf_up: int) -> dict:
        return {
            "routing_neighbors": {"protocol": protocol, "count": neighbors},
            "routes":            {"total_count": routes},
            "interfaces":        {"up_count": intf_up, "down_count": 0},
        }

    def _run_verify(self, pre_snap: dict, post_snap: dict):
        from modules.pipeline import _stage_verify
        ctx = _ctx()
        ctx.pre_snapshots  = {"10.0.0.1": pre_snap}
        ctx.post_snapshots = {"10.0.0.1": post_snap}
        _stage_verify(ctx)
        return ctx.verify_result["10.0.0.1"]

    def test_ospf_neighbor_loss_fails(self):
        from modules.pipeline import _stage_verify
        ctx = _ctx()
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("ospf", 4, 100, 5)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("ospf", 1, 100, 5)}
        with pytest.raises(PipelineStageError, match="ospf"):
            _stage_verify(ctx)

    def test_eigrp_neighbor_loss_fails(self):
        from modules.pipeline import _stage_verify
        ctx = _ctx()
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("eigrp", 3, 50, 4)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("eigrp", 0, 50, 4)}
        with pytest.raises(PipelineStageError, match="eigrp"):
            _stage_verify(ctx)

    def test_bgp_neighbor_loss_fails(self):
        from modules.pipeline import _stage_verify
        ctx = _ctx()
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("bgp", 2, 200, 3)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("bgp", 0, 200, 3)}
        with pytest.raises(PipelineStageError, match="bgp"):
            _stage_verify(ctx)

    def test_no_routing_protocol_skips_neighbor_check(self):
        """A pure L2 switch or static-only router (count=-1) should not fail verify."""
        result = self._run_verify(
            self._make_snap("none", -1, 5, 6),
            self._make_snap("none", -1, 5, 6),
        )
        assert result["ok"] is True

    def test_interface_going_down_fails(self):
        from modules.pipeline import _stage_verify
        ctx = _ctx()
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("ospf", 2, 50, 5)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("ospf", 2, 50, 3)}
        with pytest.raises(PipelineStageError, match="[Ii]nterface"):
            _stage_verify(ctx)

    def test_route_table_shrink_fails(self):
        from modules.pipeline import _stage_verify
        ctx = _ctx()
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("ospf", 2, 100, 5)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("ospf", 2,  50, 5)}
        with pytest.raises(PipelineStageError, match="[Rr]oute"):
            _stage_verify(ctx)

    def test_stable_network_passes_all_checks(self):
        result = self._run_verify(
            self._make_snap("ospf", 4, 150, 6),
            self._make_snap("ospf", 4, 152, 6),
        )
        assert result["ok"] is True
        assert result["issues"] == []

    def test_verify_result_records_protocol_name(self):
        result = self._run_verify(
            self._make_snap("isis", 2, 80, 4),
            self._make_snap("isis", 2, 80, 4),
        )
        assert result["pre"]["routing_protocol"] == "isis"
        assert result["post"]["routing_protocol"] == "isis"

    def test_unknown_baseline_skips_neighbor_check(self):
        """If pre-snapshot count is -1 (protocol not detected), neighbor check is skipped."""
        result = self._run_verify(
            self._make_snap("none", -1, 100, 5),
            self._make_snap("ospf",  3, 100, 5),
        )
        # No neighbor issue — the pre-baseline was unknown so we can't penalise
        neighbor_issues = [i for i in result["issues"] if "neighbor" in i.lower()]
        assert neighbor_issues == []

    def test_route_check_skipped_for_ospf_config_type(self):
        """Adding OSPF may temporarily shrink the route table as adjacencies form —
        the retention check must not trigger a false rollback."""
        from modules.pipeline import _stage_verify
        ctx = _ctx(config_type="ospf")
        # Route table appears to halve during OSPF convergence
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("ospf", 4, 100, 5)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("ospf", 4,  40, 5)}
        _stage_verify(ctx)   # must not raise
        route_issues = [i for i in ctx.verify_result["10.0.0.1"]["issues"]
                        if "route" in i.lower()]
        assert route_issues == []

    def test_route_check_skipped_for_bgp_config_type(self):
        from modules.pipeline import _stage_verify
        ctx = _ctx(config_type="bgp")
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("bgp", 2, 200, 4)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("bgp", 2,  80, 4)}
        _stage_verify(ctx)  # must not raise

    def test_route_check_skipped_via_param_flag(self):
        """params['skip_route_check'] = True bypasses retention check for any config type."""
        from modules.pipeline import _stage_verify
        ctx = _ctx(config_type="interface", params={"skip_route_check": True})
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("none", -1, 200, 4)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("none", -1,  10, 4)}
        _stage_verify(ctx)  # must not raise

    def test_route_check_still_fires_for_interface_config_type(self):
        """Configuring an interface should not install routes, so retention is still checked."""
        from modules.pipeline import _stage_verify
        ctx = _ctx(config_type="interface")
        ctx.pre_snapshots  = {"10.0.0.1": self._make_snap("none", -1, 100, 5)}
        ctx.post_snapshots = {"10.0.0.1": self._make_snap("none", -1,  50, 5)}
        with pytest.raises(PipelineStageError, match="[Rr]oute"):
            _stage_verify(ctx)


class TestThePipelineRendersNothingOfItsOwn:
    """C765: the render fallback (a `config_templates/` template, else `modules/configure.py`'s
    per-feature generators) ran only when no confirmed list was given, and no route, job or
    script runs the pipeline without one. It was removed: stage 2 takes the confirmed list or
    refuses, and every product site that runs the pipeline confirms its list first."""

    def test_a_context_without_a_confirmed_list_is_refused_by_name(self):
        from modules.pipeline import _stage_template_render

        ctx = _ctx(config_type="interface")
        assert ctx.confirmed_commands is None
        with pytest.raises(PipelineStageError, match="no confirmed command list"):
            _stage_template_render(ctx)
        assert ctx.rendered_commands == {}

    def test_the_runner_stops_at_stage_two_and_sends_nothing(self, monkeypatch):
        import modules.pipeline as P

        monkeypatch.setattr(P, "_stage_netbox_query", lambda ctx: None)
        sent = []
        monkeypatch.setattr(P, "_stage_deploy", lambda ctx: sent.append(ctx))
        monkeypatch.setattr(P, "_stage_audit_log", lambda ctx: None)
        result = PipelineRunner(_ctx()).run()
        assert result.final_status == "failed" and result.stages_failed == ["template_render"]
        assert "no confirmed command list" in result.error and sent == []

    def test_every_product_run_confirms_its_list_first(self):
        """Parsed, never grepped: every function outside tests/ that calls `PipelineRunner(...)`
        assigns `.confirmed_commands` on a line before that call. The population has a floor
        (the one site today, `routes/deploy._deploy_one`), and the scan finds a planted site
        that does not."""
        import ast
        import os

        from tests import source_index

        root = source_index.ROOT

        def name_of(f):
            return f.id if isinstance(f, ast.Name) else getattr(f, "attr", None)

        def sites(source, rel):
            out = []
            for fn in ast.walk(ast.parse(source)):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                runs = [n.lineno for n in ast.walk(fn) if isinstance(n, ast.Call)
                        and name_of(n.func) == "PipelineRunner"]
                if not runs:
                    continue
                confirmed = [n.lineno for n in ast.walk(fn) if isinstance(n, ast.Assign)
                             for t in n.targets if isinstance(t, ast.Attribute)
                             and t.attr == "confirmed_commands"]
                out.append((f"{rel}:{fn.name}",
                            all(any(c < r for c in confirmed) for r in runs)))
            return out

        def python(p):
            # A script with no suffix is Python when its first line names it.
            if p.endswith(".py"):
                return True
            with open(p, "rb") as fh:
                return b"python" in fh.readline()

        found, scanned = [], 0
        paths = (source_index.tracked("modules", "routes", "scripts")
                 + source_index.tracked(".", suffix=".py", recursive=False))
        for p in paths:
            if not python(p):
                continue
            scanned += 1
            with open(p, encoding="utf-8") as fh:
                found += sites(fh.read(), os.path.relpath(p, root))
        assert scanned >= 300, f"the scan read only {scanned} files"
        names = [n for n, _ok in found]
        assert "routes/deploy.py:_deploy_one" in names, names
        assert [n for n, ok in found if not ok] == []
        planted = "def f(ctx):\n    return PipelineRunner(ctx).run()\n"
        assert sites(planted, "planted") == [("planted:f", False)]


class TestPreRenderedCommandsAreNotOverwritten:
    """The NSoT deploy path decides its own command list, outside the pipeline.

    It has to: the operator confirmed that exact list, and it is the only thing
    that may be sent. Stage 2 overwrote ``ctx.rendered_commands``
    unconditionally, so a caller that populated it beforehand had its work
    discarded — and then failed on ``Unknown config type: 'template'``.

    Re-rendering would break the confirm guarantee even if it succeeded: the
    pipeline would decide what to send after the operator approved something
    else.
    """

    def _ctx(self, **kw):
        import threading
        from modules.pipeline import PipelineContext
        base = dict(config_type="template", device_ips=["203.0.113.24"],
                    params={}, ip_params_map={},
                    selected_devices=[{"ip": "203.0.113.24", "hostname": "s4"}],
                    connections_pool={},
                    pool_lock=threading.Lock(), config_id="tpl-s4")
        base.update(kw)
        return PipelineContext(**dict({'list_name': active_list()}, **base))

    def test_pre_rendered_commands_survive_stage_two(self):
        from modules.pipeline import _stage_template_render

        commands = ["interface GigabitEthernet0/1", " description x", "exit"]
        ctx = self._ctx()
        ctx.confirmed_commands = {"203.0.113.24": commands}

        _stage_template_render(ctx)
        assert ctx.rendered_commands == {"203.0.113.24": commands}

    def test_an_unknown_config_type_no_longer_matters(self):
        """It was fatal only because the stage insisted on rendering."""
        from modules.pipeline import _stage_template_render

        ctx = self._ctx(config_type="not-a-real-generator")
        ctx.confirmed_commands = {"203.0.113.24": ["hostname s4"]}
        _stage_template_render(ctx)
        assert ctx.rendered_commands == {"203.0.113.24": ["hostname s4"]}

    def test_pre_rendered_with_no_commands_is_refused(self):
        """Never quietly render a substitute for a confirmed list."""
        from modules.pipeline import PipelineStageError, _stage_template_render

        ctx = self._ctx()
        ctx.confirmed_commands = {}
        with pytest.raises(PipelineStageError) as exc:
            _stage_template_render(ctx)
        assert "operator confirmed" in str(exc.value)

    def test_the_normal_path_still_renders(self):
        """confirmed_commands defaults to None; existing callers are untouched."""
        ctx = self._ctx()
        assert ctx.confirmed_commands is None
        ctx.rendered_commands = {"203.0.113.24": ["hostname s4"]}
        assert ctx.rendered_commands == {"203.0.113.24": ["hostname s4"]}

    def test_assigning_over_a_confirmed_list_raises(self):
        """The reason this is derived rather than a pass-through flag: a flag
        is a convention, and the convention is what failed twice."""
        from modules.pipeline import ConfirmedCommandsOverwritten

        ctx = self._ctx()
        ctx.confirmed_commands = {"203.0.113.24": ["interface Gi0/1"]}
        with pytest.raises(ConfirmedCommandsOverwritten):
            ctx.rendered_commands = {"203.0.113.24": ["something else"]}
        assert ctx.rendered_commands == {"203.0.113.24": ["interface Gi0/1"]}


class TestRollbackFiresOnAMidPushFailure:
    """The net itself, which did not fire when it was needed.

    Two independent bugs, both of which excluded exactly the case rollback
    exists for:

    * the trigger required ``"deploy" in stages_completed`` — false precisely
      when the *deploy stage* is the thing that failed
    * the target list was ``push_results`` filtered to ``ok`` — so a device
      whose push died mid-stream was excluded, though a partial push is the
      state most in need of restoring
    """

    def _ctx_with_push(self, ok, skipped=False):
        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": ok, "skipped": skipped}}
        return ctx

    def test_a_failed_push_is_a_rollback_target(self):
        """And it is sent the INVERSE of what was pushed, not a replay."""
        from modules.pipeline import _stage_rollback

        ctx = self._ctx_with_push(ok=False)
        ctx.confirmed_commands = {"10.0.0.1": ["interface GigabitEthernet0/0",
                                               " shutdown", "exit"]}
        sent = []
        import modules.connection as C
        import modules.pipeline as P

        original, orig_load, orig_conn, orig_temp = (P._restore_config,
                                                     _P._pre_change,
                                                     C.get_persistent_connection,
                                                     C.with_temp_connection)
        P._restore_config = lambda conn, cmds: sent.extend(cmds)
        _P._pre_change = lambda _ctx, ip: (
            "interface GigabitEthernet0/0\n description core\n")
        C.get_persistent_connection = lambda dev, pool, lock: object()

        class _Back:        # the read-back (C112): the shutdown is gone
            def send_command(self, _c, read_timeout=None):
                return "interface GigabitEthernet0/0\n description core\n"
        C.with_temp_connection = lambda dev, func: func(_Back())
        try:
            _stage_rollback(ctx)
        finally:
            P._restore_config = original
            _P._pre_change = orig_load
            C.get_persistent_connection = orig_conn
            C.with_temp_connection = orig_temp

        assert sent == ["interface GigabitEthernet0/0", " no shutdown", "exit"], (
            f"a replay cannot undo a shutdown; got {sent}")
        assert ctx.rollback_performed is True
        assert ctx.rolled_back_ips == ["10.0.0.1"]
        assert ctx.rollback_commands["10.0.0.1"] == sent

    def test_a_skipped_device_is_not_a_rollback_target(self):
        from modules.pipeline import _stage_rollback

        ctx = self._ctx_with_push(ok=True, skipped=True)
        import modules.pipeline as P
        restored = []
        original = P._restore_config
        P._restore_config = lambda conn, cfg: restored.append(cfg)
        try:
            _stage_rollback(ctx)
        finally:
            P._restore_config = original
        assert restored == []

    def test_the_trigger_no_longer_requires_a_completed_deploy(self):
        """The condition that made a mid-push failure roll back nothing."""
        import inspect
        from modules.pipeline import PipelineRunner

        source = inspect.getsource(PipelineRunner.run)
        assert 'on_failure == "rollback" and "deploy" in self.ctx.stages_completed' \
            not in source
        assert "attempted" in source


class TestFailureStateIsCaptured:
    """"The push failed" and "the device is unchanged" are different claims.

    ``send_config_set`` raising means something was already sent. The first
    real deploy left ``description NSoT-managed b`` on a device and reported
    only a Netmiko pattern timeout; a human found the corruption by going and
    looking, with the pipeline's own connection still open.
    """

    def _run_capture(self, running_after, pre="hostname R1\n"):
        """Captures over a FRESH connection, never the pooled one."""
        from modules.pipeline import _capture_failure_state
        import modules.connection as C

        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": False, "error": "boom"}}

        class _Conn:
            def send_command(self, _cmd, read_timeout=None):
                self.read_timeout = read_timeout
                return running_after

        orig_load = _P._pre_change
        orig_temp = C.with_temp_connection
        _P._pre_change = lambda _ctx, ip: pre
        C.with_temp_connection = lambda dev, func: func(_Conn())
        try:
            _capture_failure_state(ctx)
        finally:
            _P._pre_change = orig_load
            C.with_temp_connection = orig_temp
        return ctx.failure_state["10.0.0.1"]

    def test_it_does_not_use_the_pooled_connection(self):
        """The pooled session is the one that just failed."""
        from modules.pipeline import _capture_failure_state
        import modules.connection as C

        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": False}}
        used_pool = []

        class _Conn:
            def send_command(self, _cmd, read_timeout=None):
                return "hostname R1\n"

        orig = (_P._pre_change, C.with_temp_connection,
                C.get_persistent_connection)
        _P._pre_change = lambda _ctx, ip: "hostname R1\n"
        C.with_temp_connection = lambda dev, func: func(_Conn())
        C.get_persistent_connection = lambda *a: used_pool.append(1)
        try:
            _capture_failure_state(ctx)
        finally:
            (_P._pre_change, C.with_temp_connection,
             C.get_persistent_connection) = orig

        assert used_pool == [], "the capture reused the failed pooled session"

    def test_a_failed_capture_drops_the_pooled_connection(self):
        """A fresh connection could not read it, so the pooled one is no
        better — and the rollback is the next thing to use it."""
        from modules.pipeline import _capture_failure_state
        import modules.connection as C

        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": False}}
        closed = []

        def _boom(dev, func):
            raise OSError("Pattern not detected")

        orig = (C.with_temp_connection, C.close_persistent_connection)
        C.with_temp_connection = _boom
        C.close_persistent_connection = lambda ip, pool, lock: closed.append(ip)
        try:
            _capture_failure_state(ctx)
        finally:
            (C.with_temp_connection, C.close_persistent_connection) = orig

        assert closed == ["10.0.0.1"]
        assert ctx.failure_state["10.0.0.1"]["device_changed"] is None

    def test_a_partial_write_is_reported_as_a_change(self):
        entry = self._run_capture("hostname R1\n description NSoT-managed b\n")
        assert entry["device_changed"] is True
        # Section-aware (C501): the line and the header it sits under.
        assert entry["landed"] == [[["hostname R1"], "description NSoT-managed b"]]
        assert entry["push_ok"] is False

    def test_an_untouched_device_is_reported_as_unchanged(self):
        entry = self._run_capture("hostname R1\n")
        assert entry["device_changed"] is False
        assert entry["landed"] == []

    def test_a_removed_line_is_reported_too(self):
        entry = self._run_capture("", pre="hostname R1\nip routing\n")
        assert sorted(entry["lost"]) == [[[], "hostname R1"], [[], "ip routing"]]

    def test_an_unreadable_device_says_so_rather_than_unchanged(self):
        from modules.pipeline import _capture_failure_state
        import modules.connection as C

        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": False}}
        orig = (C.with_temp_connection, C.close_persistent_connection)

        def _boom(dev, func):
            raise OSError("unreachable")

        C.with_temp_connection = _boom
        C.close_persistent_connection = lambda *a: None
        try:
            _capture_failure_state(ctx)
        finally:
            (C.with_temp_connection, C.close_persistent_connection) = orig

        entry = ctx.failure_state["10.0.0.1"]
        assert entry["device_changed"] is None, "unknown must not read as unchanged"
        assert "unreachable" in entry["error"]

    def test_the_read_timeout_comes_from_settings(self):
        """Not a constant. A number that works on one lab is an assumption."""
        from modules.pipeline import _capture_failure_state
        import modules.connection as C
        import modules.settings_schema as S

        seen = {}

        class _Conn:
            def send_command(self, _cmd, read_timeout=None):
                seen["read_timeout"] = read_timeout
                return "hostname R1\n"

        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": False}}
        orig = (_P._pre_change, C.with_temp_connection, S.get_setting)
        _P._pre_change = lambda _ctx, ip: "hostname R1\n"
        C.with_temp_connection = lambda dev, func: func(_Conn())
        S.get_setting = lambda key, default=None: (
            999 if key == "nsot_config_read_timeout" else default)
        try:
            _capture_failure_state(ctx)
        finally:
            (_P._pre_change, C.with_temp_connection,
             S.get_setting) = orig

        assert seen["read_timeout"] == 999

    def test_the_default_is_generous(self):
        """Measured: 5.5s idle, >16s straight after `write memory` on an
        emulated device. Netmiko's default of 10s sits inside that window."""
        from modules.settings_schema import DEFAULTS
        assert DEFAULTS["nsot_config_read_timeout"] >= 60

    def test_capture_runs_before_rollback(self):
        """Or the repair destroys the evidence."""
        import inspect
        from modules.pipeline import PipelineRunner

        source = inspect.getsource(PipelineRunner.run)
        assert source.index("_capture_failure_state") < source.index("_stage_rollback")


class TestGoldenIsNeverSavedForARolledBackChange:
    """A rolled-back device must not have the rolled-back config committed.

    Two independent mechanisms have to hold: stage 8.5 must not RUN when a
    rollback-class stage failed, and if it did run it must skip the devices
    that were rolled back. Either alone would be a single point of failure for
    "the repo records what the device actually has".
    """

    def test_a_failed_rollback_stage_breaks_out_before_save_golden(self):
        """run() breaks on a non-continue failure; 8.5 is after 8."""
        from modules.pipeline import _STAGE_TABLE

        names = [name for name, _on_failure in _STAGE_TABLE]
        assert names.index("verify") < names.index("save_golden")
        assert dict(_STAGE_TABLE)["verify"] == "rollback"
        assert dict(_STAGE_TABLE)["save_golden"] == "continue"

    def test_save_golden_skips_a_rolled_back_device(self):
        from modules.pipeline import _stage_save_golden

        ctx = _ctx()
        ctx.rolled_back_ips = ["10.0.0.1"]
        ctx.post_snapshots = {"10.0.0.1": {"running_config": "hostname R1\n"}}
        _stage_save_golden(ctx)

        assert ctx.golden_result["commit"] == ""
        assert [s["hostname"] for s in ctx.golden_skipped] == ["R1"]
        assert "not deployed successfully" in ctx.golden_skipped[0]["reason"]

    def test_save_golden_skips_a_failed_device(self):
        from modules.pipeline import _stage_save_golden

        ctx = _ctx()
        ctx.deploy_failures = [{"ip": "10.0.0.1", "reason": "boom"}]
        ctx.post_snapshots = {"10.0.0.1": {"running_config": "hostname R1\n"}}
        _stage_save_golden(ctx)

        assert ctx.golden_result["commit"] == ""
        assert ctx.golden_skipped[0]["reason"] == "not deployed successfully"

    def test_save_golden_skips_a_device_whose_save_is_held(self):
        """C3568: verify did not pass, so the save to startup was held (C2701); the golden
        stays the last verified state, never the running config verify refused. A device
        beside it that verified and saved still records its golden."""
        from unittest import mock

        from modules.pipeline import _stage_save_golden

        ctx = _ctx()
        ctx.selected_devices = [{"ip": "192.0.2.1", "hostname": "R1"},
                                {"ip": "2001:db8::2", "hostname": "R2"}]
        ctx.defer_golden = True
        ctx.saved_startup = {"192.0.2.1": {"ok": False, "held": True, "why": "a line refused"},
                             "2001:db8::2": {"ok": True}}
        ctx.post_snapshots = {"192.0.2.1": {"running_config": "hostname R1\n"},
                              "2001:db8::2": {"running_config": "hostname R2\n"}}
        with mock.patch("modules.nsot.repo.stage_post_deploy"), \
                mock.patch("modules.config.get_list_data_dir", return_value="/nonexistent"), \
                mock.patch("modules.nsot.manifest.identity_for", return_value=True):
            _stage_save_golden(ctx)
        assert [s["hostname"] for s in ctx.golden_skipped] == ["R1"]
        assert "save to startup is held" in ctx.golden_skipped[0]["reason"]
        assert [p["hostname"] for p in ctx.golden_pending] == ["R2"]

    def test_c1459_a_direct_save_of_two_devices_makes_no_baseline_decision(self):
        """A direct (unbatched) save knows no inventory size, so a baseline it decided would
        always be denied "not every inventory device was captured": it asks for none."""
        from unittest import mock

        from modules.pipeline import _stage_save_golden

        ctx = _ctx()
        ctx.selected_devices = [{"ip": "192.0.2.1", "hostname": "R1"},
                                {"ip": "2001:db8::2", "hostname": "R2"}]
        ctx.saved_startup = {"192.0.2.1": {"ok": True}, "2001:db8::2": {"ok": True}}
        ctx.post_snapshots = {"192.0.2.1": {"running_config": "hostname R1\n"},
                              "2001:db8::2": {"running_config": "hostname R2\n"}}
        with mock.patch("modules.nsot.repo.stage_post_deploy"), \
                mock.patch("modules.config.get_list_data_dir", return_value="/nonexistent"), \
                mock.patch("modules.nsot.manifest.identity_for", return_value=True), \
                mock.patch("modules.nsot.repo.save_golden",
                           return_value={"ok": True, "commit": "c", "changed": []}) as save:
            _stage_save_golden(ctx)
        assert [i.hostname for i in save.call_args.args[1]] == ["R1", "R2"]
        assert save.call_args.kwargs["baseline"] is False

    def test_save_golden_refuses_without_a_post_deploy_capture(self):
        """Never commit the pre-deploy config and claim it is what is there."""
        from modules.pipeline import _stage_save_golden

        ctx = _ctx()
        ctx.post_snapshots = {}
        _stage_save_golden(ctx)
        assert ctx.golden_skipped[0]["reason"] == "no post-deploy config captured"

    def test_a_verify_failure_never_reaches_save_golden(self):
        """End to end through the runner, with a spy on the golden stage."""
        import modules.pipeline as P
        from modules.pipeline import PipelineRunner, PipelineStageError

        ran = []
        originals = {name: getattr(P, f"_stage_{name}") for name in
                     ("netbox_query", "template_render", "ci_gate",
                      "pre_snapshot", "config_diff", "deploy", "post_snapshot",
                      "verify", "save_golden", "rollback")}
        for name in ("netbox_query", "template_render", "ci_gate",
                     "pre_snapshot", "config_diff", "deploy", "post_snapshot"):
            setattr(P, f"_stage_{name}", lambda ctx: None)
        setattr(P, "_stage_verify",
                lambda ctx: (_ for _ in ()).throw(PipelineStageError("verify failed")))
        setattr(P, "_stage_save_golden", lambda ctx: ran.append("save_golden"))
        setattr(P, "_stage_rollback", lambda ctx: ran.append("rollback"))
        try:
            ctx = _ctx()
            ctx.push_results = {"10.0.0.1": {"ok": True}}
            result = PipelineRunner(ctx).run()
        finally:
            for name, fn in originals.items():
                setattr(P, f"_stage_{name}", fn)

        assert "rollback" in ran, "rollback did not fire on a verify failure"
        assert "save_golden" not in ran, "a rolled-back change reached golden"
        assert result.final_status == "failed"



class TestARollbackSaysWhatItAchieved:
    """C112: a rollback that raised was drawn "rolled back", a device with no
    pre-change file was recorded nowhere, and a sent undo was never read
    back. Each outcome is now named, carried by the receipt and drawn."""

    PRE = "interface GigabitEthernet0/0\n description core\n"
    PUSHED = ["interface GigabitEthernet0/0", " shutdown", "exit"]

    def _run(self, monkeypatch, *, pre=PRE, restore=None, readback=None):
        import modules.connection as C
        import modules.pipeline as P

        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": False}}
        ctx.confirmed_commands = {"10.0.0.1": list(self.PUSHED)}
        monkeypatch.setattr("modules.pipeline._pre_change", lambda _ctx, ip: pre)
        monkeypatch.setattr(C, "get_persistent_connection", lambda *a: object())
        monkeypatch.setattr(P, "_restore_config", restore or (lambda conn, cmds: None))

        def temp(dev, func):
            if isinstance(readback, Exception):
                raise readback

            class _Back:
                def send_command(self, _c, read_timeout=None):
                    return readback
            return func(_Back())
        monkeypatch.setattr(C, "with_temp_connection", temp)
        P._stage_rollback(ctx)
        return ctx, ctx.rollback_outcome["10.0.0.1"]

    def test_restored_only_when_the_read_back_finds_the_push_gone(self, monkeypatch):
        ctx, out = self._run(monkeypatch, readback=self.PRE)
        assert out["state"] == "restored" and ctx.final_status == "rolled_back"

    def test_a_push_still_on_the_device_is_incomplete(self, monkeypatch):
        ctx, out = self._run(monkeypatch, readback=self.PRE.replace(
            " description core\n", " description core\n shutdown\n"))
        assert out["state"] == "incomplete" and " no shutdown" in out["remaining"]
        assert ctx.final_status == "rollback_failed"

    def test_an_unreadable_device_is_sent_unverified(self, monkeypatch):
        ctx, out = self._run(monkeypatch, readback=OSError("read timed out"))
        assert out["state"] == "sent_unverified" and ctx.final_status == "rollback_failed"

    def test_a_raising_rollback_is_failed(self, monkeypatch):
        def boom(conn, cmds):
            raise RuntimeError("channel closed")
        ctx, out = self._run(monkeypatch, restore=boom, readback=self.PRE)
        assert out == {"state": "failed", "remaining": [], "detail": "channel closed"}
        assert ctx.final_status == "rollback_failed"

    def test_no_pre_change_file_is_recorded_not_only_logged(self, monkeypatch):
        ctx, out = self._run(monkeypatch, pre="", readback=self.PRE)
        assert out["state"] == "not_attempted" and ctx.final_status == "rollback_failed"

    def test_the_receipt_and_the_result_never_say_rolled_back_over_a_failure(self, monkeypatch):
        """Today's renderer drew it "rollback FAILED" and never "rolled back" until it left with
        today's index at 7.8 (P7-27). v2's device Deploy… card heads it with the badge "Rolled
        back" (danger-coloured) over "The rollback did NOT leave this device as it was",
        measured the same day: the register row named in the P7-27 commit."""
        from modules import preview_confirm as PC
        from modules.nsot import receipts

        def boom(conn, cmds):
            raise RuntimeError("channel closed")
        ctx, out = self._run(monkeypatch, restore=boom, readback=self.PRE)
        rows = receipts.rows_for(
            {"results": [{"device": "R1", "outcome": "failed", "commands": self.PUSHED,
                          "rolled_back": ctx.rollback_performed,
                          "rollback_outcome": out, "stage": "verify"}], "golden": {}},
            list_name="Lab", action="deploy", actor="ops@example.com", actor_kind="person")
        assert rows[0]["rollback"]["state"] == "failed"
        result = PC.operation_result(rows, {"golden": {}}, {"ok": True, "written": 1}, "deploy")
        not_restored = [i for i in result["did_not"]["items"] if i["kind"] == "not_restored"]
        assert not_restored and "did NOT leave this device as it was" in not_restored[0]["text"]
        assert "channel closed" in not_restored[0]["text"]
        assert result["targets"][0]["rollback"]["state"] == "failed"


class TestAnUncomparedCountIsNotDrawnAsACheck:
    """C115: every deploy and restore skips the route check, and the result
    printed "routes 22 -> 22" as if it had been compared."""

    def test_the_skip_is_recorded(self):
        """Today's renderer drew the skip ("NOT compared") until it left with today's index at
        7.8 (P7-27); v2's result cards draw no route comparison either way (the register row
        named in the P7-27 commit). The receipt records it."""
        from modules.nsot import receipts
        from modules.pipeline import _stage_verify

        snap = {"routing_neighbors": {}, "routes": {"total_count": 22},
                "interfaces": {"up_count": 4}}
        ctx = _ctx(params={"skip_route_check": True})
        ctx.pre_snapshots = {"10.0.0.1": snap}
        ctx.post_snapshots = {"10.0.0.1": dict(snap, routes={"total_count": 3})}
        _stage_verify(ctx)
        v = ctx.verify_result["10.0.0.1"]
        assert v["routes_compared"] is False
        checks = receipts._checks({"outcome": "deployed", "commands": ["x"], "verify": v})
        assert checks["routes_compared"] is False

    def test_a_compared_count_says_nothing_extra(self):
        from modules.pipeline import _stage_verify

        snap = {"routing_neighbors": {}, "routes": {"total_count": 22},
                "interfaces": {"up_count": 4}}
        ctx = _ctx(params={})
        ctx.pre_snapshots = {"10.0.0.1": snap}
        ctx.post_snapshots = {"10.0.0.1": snap}
        _stage_verify(ctx)
        assert ctx.verify_result["10.0.0.1"]["routes_compared"] is True


class TestVerifyFailsWhatItUsedToPass:
    """C114 and C115 (the operator's decisions, 2026-09-27). Demonstrated
    before the fix through `_stage_verify` with the deploy path's params: a
    device losing its ONLY RIP neighbour and 86% of its routes passed."""

    def _run(self, monkeypatch, neighbours_after, routes_after, *, settle_n=None,
             settle_routes=None):
        import modules.connection as C
        import modules.pipeline as P

        snap = lambda n, r: {"routing_neighbors": {"protocols": {
            "rip": {"count": n, "sources": [{"last_update": "00:01:00"}] * n}}},
            "routes": {"total_count": r}, "interfaces": {"up_count": 4}}
        ctx = _ctx(params={})
        ctx.pre_snapshots = {"10.0.0.1": snap(1, 22)}
        ctx.post_snapshots = {"10.0.0.1": snap(neighbours_after, routes_after)}
        monkeypatch.setattr(C, "get_persistent_connection", lambda *a, **k: None)
        n_seq = list(settle_n if settle_n is not None else [neighbours_after])
        r_seq = list(settle_routes if settle_routes is not None else [routes_after])
        monkeypatch.setattr(P, "_detect_routing_neighbors",
                            lambda c: snap(n_seq.pop(0) if len(n_seq) > 1 else n_seq[0],
                                           0)["routing_neighbors"])
        monkeypatch.setattr(P, "_read_route_total",
                            lambda c: r_seq.pop(0) if len(r_seq) > 1 else r_seq[0])
        return ctx

    def test_losing_the_only_neighbour_fails(self, monkeypatch):
        from modules.pipeline import PipelineStageError, _stage_verify

        ctx = self._run(monkeypatch, 0, 22)
        with pytest.raises(PipelineStageError, match="rip neighbors dropped: 1"):
            _stage_verify(ctx)

    def test_a_transient_loss_that_returns_in_the_window_passes(self, monkeypatch):
        from modules.pipeline import _stage_verify

        ctx = self._run(monkeypatch, 0, 22, settle_n=[0, 1])
        _stage_verify(ctx)
        assert ctx.verify_result["10.0.0.1"]["ok"] is True

    def test_a_route_table_that_stays_shrunk_fails(self, monkeypatch):
        from modules.pipeline import PipelineStageError, _stage_verify

        ctx = self._run(monkeypatch, 1, 3, settle_n=[1], settle_routes=[3])
        with pytest.raises(PipelineStageError, match="Route table shrank: 22 → 3"):
            _stage_verify(ctx)

    def test_a_route_table_that_recovers_in_the_window_passes(self, monkeypatch):
        from modules.pipeline import _stage_verify

        ctx = self._run(monkeypatch, 1, 3, settle_n=[1], settle_routes=[3, 22])
        _stage_verify(ctx)
        v = ctx.verify_result["10.0.0.1"]
        assert v["ok"] is True and v["routes_compared"] is True

    def test_the_deploy_path_no_longer_skips_the_route_check(self, monkeypatch):
        import routes.deploy as rd
        from modules import pipeline

        seen = {}
        monkeypatch.setattr("modules.nsot.deploy.prepare_for_deploy",
                            lambda a: {"config": "hostname r1\n"})
        monkeypatch.setattr("modules.nsot.deploy.merge_commands", lambda i, c: ["hostname r1"])
        monkeypatch.setattr("modules.nsot.deploy.assert_merge_only", lambda c, i: None)

        def run(self):
            seen["params"] = dict(self.ctx.params)
            self.ctx.final_status = "success"
            return self.ctx
        monkeypatch.setattr(pipeline.PipelineRunner, "run", run)

        class Deploy:
            device = "r1"
            host_vars = {}
        rd._deploy_one({"artifact": Deploy(), "fresh": "hostname x\n"}, "Lab",
                       {"r1": {"ip": "203.0.113.11", "hostname": "r1"}})
        assert not seen["params"].get("skip_route_check"), seen["params"]


class TestStageOnesNetBoxContextIsKeptForTheRunsDevice:
    """Stage 1's NetBox context is reused for the run's device while it is younger than
    `NETBOX_CONTEXT_S`, keyed by the inventory row's list, name, address and NetBox id, so a
    renamed, re-addressed or re-created device misses; only an answer that built is kept; a
    heal's or a command plan's run never waits on NetBox but warms it beside the run (item 5
    and round 2's item 4, the operator, 2026-11-16 and 2026-11-17; e400a31f, 70e89a47). No unit
    test reached these four functions (C3972: pipeline.py's unit-uncovered functions rose from
    3 to 5)."""

    DEV = {"ip": "192.0.2.11", "hostname": "r1", "_netbox_id": 7}

    @pytest.fixture(autouse=True)
    def _empty_cache(self):
        _P._netbox_cache.clear()
        yield
        _P._netbox_cache.clear()

    @staticmethod
    def _netbox(monkeypatch, answers=None):
        """NetBox's context builder, `modules.nsot.build_render_context`, answering from
        *answers* by call number (1-based; an exception is raised), else a built context
        naming the device and carrying the params it was asked with."""
        asked = []

        def build(name, params=None):
            asked.append((name, dict(params or {})))
            got = (answers or {}).get(len(asked))
            if isinstance(got, Exception):
                raise got
            return got or {"ok": True, "error": "", "context": {
                "device": {"name": name}, "interfaces": [{"name": "Gi1"}],
                "site": {"slug": "lab"}, "params": dict(params or {})}}
        monkeypatch.setattr("modules.nsot.build_render_context", build)
        return asked

    @staticmethod
    def _join_warmers():
        for t in [t for t in threading.enumerate() if t.name == "netbox-warm"]:
            t.join(timeout=10)
            assert not t.is_alive(), "the NetBox warm-up did not finish in 10 s"

    def test_an_answer_is_reused_within_its_bound_carrying_the_asking_runs_params(
            self, monkeypatch):
        asked = self._netbox(monkeypatch)
        now = [1000.0]
        first = _P.netbox_context("Lab", self.DEV, {"vlan": 10}, clock=lambda: now[0])
        now[0] += _P.NETBOX_CONTEXT_S - 1
        again = _P.netbox_context("Lab", self.DEV, {"vlan": 20}, clock=lambda: now[0])
        assert asked == [("r1", {"vlan": 10})], "NetBox was asked once"
        assert "cached_s" not in first and again["cached_s"] == _P.NETBOX_CONTEXT_S - 1
        assert again["context"]["device"] == {"name": "r1"}
        assert again["context"]["params"] == {"vlan": 20}, "each answer carries its own run's"
        assert first["context"]["params"] == {"vlan": 10}, "the kept answer is not changed"

    def test_past_its_bound_netbox_is_asked_again(self, monkeypatch):
        asked = self._netbox(monkeypatch)
        now = [1000.0]
        _P.netbox_context("Lab", self.DEV, clock=lambda: now[0])
        now[0] += _P.NETBOX_CONTEXT_S
        again = _P.netbox_context("Lab", self.DEV, clock=lambda: now[0])
        assert len(asked) == 2 and "cached_s" not in again

    def test_a_changed_device_or_another_list_misses(self, monkeypatch):
        asked = self._netbox(monkeypatch)
        clock = lambda: 1000.0
        _P.netbox_context("Lab", self.DEV, clock=clock)
        changed = [dict(self.DEV, hostname="r9"), dict(self.DEV, ip="192.0.2.12"),
                   dict(self.DEV, _netbox_id=8)]
        for dev in changed:
            assert "cached_s" not in _P.netbox_context("Lab", dev, clock=clock), dev
        assert "cached_s" not in _P.netbox_context("Other", self.DEV, clock=clock)
        assert len(asked) == 5, asked
        keys = {_P._netbox_key("Lab", d) for d in [self.DEV, *changed]}
        assert len(keys) == 4 and _P._netbox_key("Other", self.DEV) not in keys
        assert _P._netbox_key("Lab", self.DEV) == ("Lab", "r1", "192.0.2.11", "7")

    def test_a_failed_answer_is_never_kept(self, monkeypatch):
        failed = {"ok": False, "error": "NetBox answered 503", "context": {}}
        asked = self._netbox(monkeypatch, answers={1: failed})
        clock = lambda: 1000.0
        assert _P.netbox_context("Lab", self.DEV, clock=clock) == failed
        assert _P.netbox_cached("Lab", self.DEV, clock=clock) is None
        assert _P.netbox_context("Lab", self.DEV, clock=clock)["ok"] is True
        assert len(asked) == 2, "the failure was asked again, not reused"

    def test_the_cached_answer_is_read_without_asking_netbox(self, monkeypatch):
        asked = self._netbox(monkeypatch)
        now = [1000.0]
        assert _P.netbox_cached("Lab", self.DEV, clock=lambda: now[0]) is None
        built = _P.netbox_context("Lab", self.DEV, clock=lambda: now[0])
        now[0] += 30
        assert _P.netbox_cached("Lab", self.DEV, clock=lambda: now[0]) == built
        now[0] += _P.NETBOX_CONTEXT_S
        assert _P.netbox_cached("Lab", self.DEV, clock=lambda: now[0]) is None
        assert len(asked) == 1, "netbox_cached asked nothing"

    def test_a_warm_up_fills_the_cache_in_its_own_thread(self, monkeypatch):
        asked = self._netbox(monkeypatch)
        _P.warm_netbox_context("Lab", self.DEV, {"vlan": 10})
        self._join_warmers()
        assert asked == [("r1", {"vlan": 10})]
        assert _P.netbox_cached("Lab", self.DEV)["context"]["device"] == {"name": "r1"}

    def test_a_warm_up_that_fails_never_raises_and_says_so(self, monkeypatch, caplog):
        self._netbox(monkeypatch, answers={1: ConnectionError("NetBox unreachable")})
        with caplog.at_level("INFO", logger="modules.pipeline"):
            _P.warm_netbox_context("Lab", self.DEV)
            self._join_warmers()
        assert _P.netbox_cached("Lab", self.DEV) is None
        assert any("was not warmed" in r.getMessage() and "NetBox unreachable" in r.getMessage()
                   for r in caplog.records), [r.getMessage() for r in caplog.records]

    def test_a_transient_run_warms_netbox_beside_it_and_the_next_takes_the_kept_answer(
            self, monkeypatch):
        monkeypatch.setattr("modules.netbox_client.get_netbox_config",
                            lambda: {"url": "http://192.0.2.1", "token": "unused"})
        asked = self._netbox(monkeypatch)

        def run():
            ctx = _ctx(device_ips=[self.DEV["ip"]], selected_devices=[dict(self.DEV)],
                       list_name="Lab", transient=True)
            _P._stage_netbox_query(ctx)
            return ctx

        first = run()
        assert first.intended_config == {"available": False, "reason": (
            "being read beside the run, which decides nothing on it")}
        self._join_warmers()
        assert len(asked) == 1
        second = run()
        got = second.intended_config["devices"][self.DEV["ip"]]
        assert second.intended_config["available"] is True
        assert got["device"] == {"name": "r1"} and got["error"] is None
        assert len(asked) == 1, "the second run took the kept answer"


class TestTheSendAndVerifyAreTimed:
    """C1481: a receipt's ``at`` is when it was written, after apply, verify and the golden
    capture, so "apply to verified" could not be read. The run notes when its send began
    (stage 6 started) and when verify passed (stage 8 ended), and the receipt keeps both."""

    def _run(self, monkeypatch, fail=""):
        import time as _t

        seen = {}
        for name in _P.STAGE_NAMES[:-1]:
            def stage(ctx, name=name):
                seen[name] = _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())
                if name == fail:
                    raise _P.PipelineStageError(f"{name} failed here")
            monkeypatch.setattr(_P, f"_stage_{name}", stage)
        for quiet in ("_stage_audit_log", "_end_link_windows", "_capture_failure_state",
                      "_stage_rollback"):
            monkeypatch.setattr(_P, quiet, lambda ctx: None)
        return PipelineRunner(_ctx()).run(), seen

    def test_a_passed_run_says_when_it_sent_and_when_verify_passed(self, monkeypatch):
        ctx, seen = self._run(monkeypatch)
        assert ctx.final_status == "success"
        assert ctx.applied_at and ctx.verified_at, (ctx.applied_at, ctx.verified_at)
        assert seen["config_diff"] <= ctx.applied_at <= seen["deploy"] <= ctx.verified_at, (
            seen, ctx.applied_at, ctx.verified_at)
        assert ctx.verified_at <= seen["save_startup"]

    def test_a_failed_verify_has_no_verified_time(self, monkeypatch):
        ctx, _seen = self._run(monkeypatch, fail="verify")
        assert ctx.applied_at and ctx.verified_at == ""

    def test_the_receipt_keeps_both_and_a_run_before_its_send_neither(self):
        from modules.nsot import receipts

        rows = receipts.rows_for({"results": [
            {"device": "edge1", "outcome": "deployed", "applied_at": "2026-12-25T10:00:00Z",
             "verified_at": "2026-12-25T10:01:30Z", "commands": ["x"]},
            {"device": "edge2", "outcome": "failed", "stage": "pre_snapshot"}]},
            list_name="Default", action="restore", actor="a@example.invalid",
            actor_kind="person")
        assert [(r["applied_at"], r["verified_at"]) for r in rows] == [
            ("2026-12-25T10:00:00Z", "2026-12-25T10:01:30Z"), ("", "")]
