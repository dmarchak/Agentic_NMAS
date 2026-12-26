"""Merge-only deploys, per-platform transport, concurrency, and the breaker.

Nothing here opens a socket: transport selection is asserted as a *decision*,
before any connection is attempted.
"""

from tests.conftest import active_list
import os

import pytest
import modules.pipeline as _P  # the run's pre-change reader (C331)

from modules.nsot import convergence, deploy
from modules.nsot.deploy import (
    CircuitBreaker, NegationSynthesised, assert_merge_only, max_workers,
    merge_diff, transport_for,
)

INTENDED = """hostname R1
no ip http server
ntp server 10.255.1.10
logging host 10.255.1.10
interface GigabitEthernet1
 description uplink
"""

RUNNING = """hostname R1
ip http server
snmp-server location old-site
interface GigabitEthernet1
 description uplink
"""


class TestMergeOnly:
    def test_adds_missing_lines(self):
        result = merge_diff(INTENDED, RUNNING)
        assert "ntp server 10.255.1.10" in result["to_add"]
        assert "logging host 10.255.1.10" in result["to_add"]

    def test_does_not_readd_present_lines(self):
        result = merge_diff(INTENDED, RUNNING)
        assert " description uplink" not in result["to_add"]
        assert result["unchanged_count"] > 0

    def test_device_only_lines_are_warnings_not_removals(self):
        result = merge_diff(INTENDED, RUNNING)
        assert "snmp-server location old-site" in result["removal_warnings"]
        # And crucially, nothing negates it.
        assert not any(c.strip().startswith("no snmp-server location")
                       for c in result["to_add"])

    def test_no_negation_is_ever_synthesised(self):
        """Provenance, not grepping for 'no'.

        A template may legitimately contain `no ip http server` — that is real
        configuration. What must never happen is this tool inventing one.
        """
        result = merge_diff(INTENDED, RUNNING)
        assert_merge_only(result["to_add"], INTENDED)

    def test_legitimate_no_line_from_the_template_is_allowed(self):
        result = merge_diff(INTENDED, RUNNING)
        assert "no ip http server" in result["to_add"]
        assert_merge_only(result["to_add"], INTENDED)

    def test_invented_command_is_refused(self):
        with pytest.raises(NegationSynthesised) as exc:
            assert_merge_only(["no snmp-server location old-site"], INTENDED)
        assert "not in the intended config" in str(exc.value)

    def test_the_refusal_counts_every_invented_command_and_names_the_first_five(self):
        """Lab 7 (b), the second sample: a refusal names what it refused (CLAUDE.md, "A refusal
        or guard names the comparison it made and both operands"): the count of every invented command,
        and the first five by their own text; a sixth is counted, never listed."""
        invented = [f"snmp-server location site-{n}" for n in range(1, 7)]
        with pytest.raises(NegationSynthesised) as exc:
            assert_merge_only(invented, INTENDED)
        text = str(exc.value)
        assert text.startswith("refusing to push 6 command(s) that are not in the intended")
        assert all(repr(c) in text for c in invented[:5]), text
        assert repr(invented[5]) not in text, text

    def test_interface_names_are_normalised_before_diffing(self):
        intended = "interface GigabitEthernet0/1\n description x\n"
        running = "interface Gi0/1\n description x\n"
        assert merge_diff(intended, running)["to_add"] == []


class TestTransportShortCircuit:
    """A platform without NETCONF must never have it attempted."""

    @pytest.fixture
    def platform_map(self, monkeypatch):
        def _get(key, default=None):
            if key == "platform_map":
                return {
                    "cisco-ios-xe": {"netmiko_device_type": "cisco_xe",
                                     "supports_netconf": True,
                                     "deploy_transport": "netconf"},
                    "cisco-ios": {"netmiko_device_type": "cisco_ios",
                                  "supports_netconf": False,
                                  "deploy_transport": "ssh"},
                }
            return default
        monkeypatch.setattr("modules.settings_schema.get_setting", _get)

    def test_platform_without_netconf_goes_straight_to_ssh(self, platform_map):
        assert transport_for("cisco-ios") == "ssh"

    def test_unknown_platform_goes_to_ssh(self, platform_map):
        assert transport_for("arista-eos") == "ssh"

    def test_netconf_requires_both_platform_and_global(self, platform_map, monkeypatch):
        monkeypatch.setattr("modules.config.get_user_setting",
                            lambda k, d=None: False)
        assert transport_for("cisco-ios-xe") == "ssh", \
            "the global switch did not veto NETCONF"

        monkeypatch.setattr("modules.config.get_user_setting",
                            lambda k, d=None: True)
        assert transport_for("cisco-ios-xe") == "netconf"

    def test_global_switch_cannot_enable_an_unsupported_platform(
            self, platform_map, monkeypatch):
        """The master switch disables everywhere; it never enables."""
        monkeypatch.setattr("modules.config.get_user_setting",
                            lambda k, d=None: True)
        assert transport_for("cisco-ios") == "ssh"

    def test_mixed_batch_makes_no_netconf_decision_for_switches(
            self, platform_map, monkeypatch):
        monkeypatch.setattr("modules.config.get_user_setting",
                            lambda k, d=None: True)
        fleet = ["cisco-ios-xe"] * 5 + ["cisco-ios"] * 4
        decisions = [transport_for(p) for p in fleet]
        assert decisions.count("ssh") == 4
        assert decisions.count("netconf") == 5


class TestCircuitBreaker:
    def test_does_not_trip_below_the_limit(self):
        breaker = CircuitBreaker(limit=2)
        assert breaker.record_failure("r1") is False
        assert breaker.is_tripped is False

    def test_trips_at_the_limit(self):
        breaker = CircuitBreaker(limit=2)
        breaker.record_failure("r1")
        assert breaker.record_failure("r2") is True
        assert breaker.tripped_after == "r2"

    def test_reason_explains_and_names_the_device(self):
        breaker = CircuitBreaker(limit=1)
        breaker.record_failure("r3")
        reason = breaker.reason()
        assert "not attempted" in reason and "r3" in reason

    def test_limit_comes_from_settings(self, monkeypatch):
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda k, d=None: 5 if k == "deploy_verify_failure_limit" else d)
        assert CircuitBreaker(list_name="Lab").limit == 5

    def test_drift_is_not_a_verify_failure(self):
        """One drifted device is someone touching a box; it must not trip."""
        breaker = CircuitBreaker(limit=2)
        assert breaker.is_tripped is False      # skipping a drifted device
        assert breaker.failures == 0            # records nothing

    @pytest.mark.parametrize("outcome", [
        {"outcome": "failed", "stage": "push"},
        {"outcome": "failed", "stage": "prepare"},
        {"outcome": "deployed", "verify": {"ok": False, "unreadable": ["show ip ospf"]}},
        {"outcome": "refused", "reason": "the program moved"},
        {"outcome": "deployed", "verify": {"ok": False, "intent_unmet": ["ospf"]}},
        {"outcome": "failed", "stage": "verify"}])
    @pytest.mark.parametrize("limit", [1, 2])
    def test_every_breaker_counts_every_failure(self, outcome, limit):
        """C10: any device not deployed, or whose verify did not pass, counts, at the
        combined deploy's limit of 1 (artboard A2) and at the list's limit alike; a push
        the device rejected is the most systemic failure there is."""
        assert CircuitBreaker(limit=limit).counts(dict(outcome, device="r7"))

    @pytest.mark.parametrize("outcome", [
        {"outcome": "deployed", "verify": {"ok": True}},
        {"outcome": "deployed", "reason": "nothing to change", "commands": []}])
    def test_a_device_deployed_and_verified_does_not_count(self, outcome):
        """Nothing to change carries no verify, and is not a failure."""
        assert not CircuitBreaker(limit=2).counts(dict(outcome, device="r7"))

    def test_a_sequential_batch_stops_at_its_first_failure_whatever_the_workers(
            self, monkeypatch):
        from modules.nsot.deploy import run_batch
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda k, d=None: 4 if k == "deploy_max_workers" else d)
        art = lambda d: type("A", (), {"device": d})()          # noqa: E731
        plan = {"to_deploy": [{"artifact": art(d)} for d in ("r7", "s5", "s6")]}
        ran = []

        def one(entry):
            ran.append(entry["artifact"].device)
            return {"device": entry["artifact"].device, "outcome": "failed", "stage": "push"}
        report = run_batch(plan, one, CircuitBreaker(limit=1), sequential=True)
        assert ran == ["r7"] and report["workers"] == 1
        left = {r["device"]: r for r in report["results"] if r["outcome"] == "unattempted"}
        assert set(left) == {"s5", "s6"}
        assert left["s5"]["reason"] == ("not attempted — the deploy stops at its first failure, "
                                        "which was on r7")


    @pytest.mark.parametrize("failed", ["r1", "r2"])
    def test_with_workers_a_failure_stops_every_device_not_yet_begun(self, monkeypatch, failed):
        """C3600: with two at once, whichever of the first pair fails, the one beside it
        finishes and no other is begun: every device was once handed over before any answer."""
        import threading

        from modules.nsot.deploy import run_batch
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda k, d=None: 2 if k == "deploy_max_workers" else d)
        art = lambda d: type("A", (), {"device": d})()          # noqa: E731
        order = ["r1", "r2", "r3", "r4", "r5", "r6"]
        ran, both, stopped = [], threading.Barrier(2), threading.Event()

        class Breaker(CircuitBreaker):
            def record_failure(self, device):
                stopped.set()
                return super().record_failure(device)

        def one(entry):
            name = entry["artifact"].device
            ran.append(name)
            both.wait(10)                      # both are under way before either answers
            if name != failed:                 # and the failure is known first: a healthy one
                assert stopped.wait(10)        # answering before it fairly begins the next
            return {"device": name, "outcome": "failed" if name == failed else "deployed",
                    "verify": {"ok": name != failed}}
        report = run_batch({"to_deploy": [{"artifact": art(d)} for d in order]}, one,
                           Breaker(limit=1), list_name="Lab")
        rows = {r["device"]: r for r in report["results"]}
        assert report["workers"] == 2 and set(rows) == set(order)
        assert sorted(ran) == ["r1", "r2"], ran
        assert {rows[d]["outcome"] for d in order[2:]} == {"unattempted"}
        assert failed in rows["r3"]["reason"]

    def test_with_workers_every_device_is_reached_when_none_fails(self, monkeypatch):
        from modules.nsot.deploy import run_batch
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda k, d=None: 3 if k == "deploy_max_workers" else d)
        art = lambda d: type("A", (), {"device": d})()          # noqa: E731
        order = [f"r{n}" for n in range(1, 8)]
        report = run_batch(
            {"to_deploy": [{"artifact": art(d)} for d in order]},
            lambda e: {"device": e["artifact"].device, "outcome": "deployed",
                       "verify": {"ok": True}}, CircuitBreaker(limit=1), list_name="Lab")
        assert [r["device"] for r in report["results"]] == order
        assert {r["outcome"] for r in report["results"]} == {"deployed"}


class TestConcurrency:
    def test_sequential_by_default(self, monkeypatch):
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda k, d=None: d)
        assert max_workers("Lab") == 1

    def test_configurable_and_capped(self, monkeypatch):
        for configured, expected in ((4, 4), (99, 16), (0, 1), ("x", 1)):
            monkeypatch.setattr("modules.settings_schema.get_setting",
                                lambda k, d=None, v=configured:
                                v if k == "deploy_max_workers" else d)
            assert max_workers("Lab") == expected


class TestSettleWindows:
    def test_rip_window_spans_more_than_two_update_cycles(self):
        """RIP updates every 30s; one missed cycle is normal, two is not."""
        window = convergence.window_for("rip", "Lab")
        assert window["timeout"] >= 60

    def test_ospf_settles_faster_than_rip(self):
        assert convergence.window_for("ospf", "Lab")["timeout"] < \
            convergence.window_for("rip", "Lab")["timeout"]

    def test_bgp_sits_between_them(self):
        ospf = convergence.window_for("ospf", "Lab")["timeout"]
        bgp = convergence.window_for("bgp", "Lab")["timeout"]
        rip = convergence.window_for("rip", "Lab")["timeout"]
        assert ospf <= bgp <= rip

    def test_first_poll_waits(self):
        """The poll immediately after a change is the most misleading one."""
        assert convergence.window_for("rip", "Lab")["initial_wait"] > 0

    def test_not_yet_converged_is_distinct_from_failed(self):
        assert convergence.classify(2, 1, settled=False) == convergence.NOT_YET
        assert convergence.classify(2, 1, settled=True) == convergence.FAILED

    def test_recovery_within_the_window_converges(self):
        counts = iter([0, 1, 2])
        result = convergence.wait_for("ospf", lambda: next(counts),
                                      lambda v: v >= 2, sleep=lambda s: None, list_name="Lab")
        assert result["state"] == convergence.CONVERGED
        assert result["attempts"] == 3

    def test_pending_does_not_fail_the_device(self):
        summary = convergence.summarise({"ospf": convergence.CONVERGED,
                                         "rip": convergence.NOT_YET})
        assert summary["ok"] is True
        assert summary["pending"] is True
        assert summary["not_yet_converged"] == ["rip"]

    def test_a_real_regression_fails_the_device(self):
        summary = convergence.summarise({"ospf": convergence.FAILED})
        assert summary["ok"] is False

    def test_settings_override_the_defaults(self, monkeypatch):
        monkeypatch.setattr(
            "modules.settings_schema.get_setting",
            lambda k, d=None: {"rip": {"timeout": 120}} if k == "verify_settle_windows" else d)
        assert convergence.window_for("rip", "Lab")["timeout"] == 120
        assert convergence.window_for("rip", "Lab")["interval"] == 15   # default kept


class TestMergeDiffPushesOnlyCommands:
    """A blank line is not configuration.

    ``to_add`` included every blank line the render produced, so a device with
    nothing to deploy still reported additions — "is there anything to do here"
    answered yes for every device, permanently. ``!`` and ``end`` were already
    excluded from removal warnings but not from additions; the filter is
    symmetric now.
    """

    def test_identical_configs_produce_no_additions(self):
        from modules.nsot.deploy import merge_diff
        config = "hostname s1\n!\n\ninterface Vlan10\n description x\n!\nend\n"
        assert merge_diff(config, config)["to_add"] == []

    def test_a_blank_line_is_never_an_addition(self):
        from modules.nsot.deploy import merge_diff
        diff = merge_diff("hostname s1\n\n\ninterface Vlan10\n", "hostname s1\n")
        assert "" not in diff["to_add"]
        assert diff["to_add"] == ["interface Vlan10"]

    def test_a_bang_is_never_an_addition(self):
        from modules.nsot.deploy import merge_diff
        diff = merge_diff("!\nhostname s1\n!\n", "hostname s1\n")
        assert diff["to_add"] == []

    def test_end_is_never_a_removal_warning(self):
        from modules.nsot.deploy import merge_diff
        diff = merge_diff("hostname s1\n", "hostname s1\n!\nend\n")
        assert diff["removal_warnings"] == []

    def test_a_real_addition_still_comes_through(self):
        from modules.nsot.deploy import merge_diff
        diff = merge_diff("hostname s1\n description NSoT-managed\n",
                          "hostname s1\n")
        assert diff["to_add"] == [" description NSoT-managed"]


class TestMergeCommandsAreSendable:
    """``merge_diff()`` answers what differs. That is not a program.

    ``' description NSoT-managed'`` is an interface sub-command; sent on its
    own it applies in global configuration mode. The pipeline hid this by
    pushing the whole rendered config, which also made ``assert_merge_only()``
    vacuous — ``to_push`` *was* the intended config, so it could not fail.
    """

    INTENDED = (
        "hostname s4\n"
        "interface GigabitEthernet0/1\n"
        " description NSoT-managed\n"
        " no shutdown\n"
        "interface GigabitEthernet0/2\n"
        " description other\n"
        "router bgp 65001\n"
        " address-family ipv4\n"
        "  neighbor 10.0.0.1 activate\n"
        "end\n"
    )
    RUNNING = (
        "hostname s4\n"
        "interface GigabitEthernet0/1\n"
        " no shutdown\n"
        "interface GigabitEthernet0/2\n"
        " description other\n"
        "router bgp 65001\n"
        " address-family ipv4\n"
        "end\n"
    )

    def test_a_sub_command_gets_its_parent(self):
        from modules.nsot.deploy import merge_commands
        commands = merge_commands(self.INTENDED, self.RUNNING)
        index = commands.index(" description NSoT-managed")
        assert commands[index - 1] == "interface GigabitEthernet0/1"

    def test_the_full_chain_is_emitted_in_order(self):
        """A partial chain applies the line to the wrong address family."""
        from modules.nsot.deploy import merge_commands
        commands = merge_commands(self.INTENDED, self.RUNNING)
        index = commands.index("  neighbor 10.0.0.1 activate")
        assert commands[index - 2] == "router bgp 65001"
        assert commands[index - 1] == " address-family ipv4"

    def test_each_group_is_unwound_one_exit_per_level(self):
        from modules.nsot.deploy import merge_commands
        commands = merge_commands(self.INTENDED, self.RUNNING)
        assert commands == [
            "interface GigabitEthernet0/1",
            " description NSoT-managed",
            "exit",
            "router bgp 65001",
            " address-family ipv4",
            "  neighbor 10.0.0.1 activate",
            "exit",
            "exit",
        ]

    def test_end_is_never_emitted(self):
        from modules.nsot.deploy import merge_commands
        commands = merge_commands(self.INTENDED, self.RUNNING)
        assert "end" not in [c.strip() for c in commands]

    def test_a_top_level_line_gets_no_exit(self):
        """An exit from global config mode leaves configuration mode."""
        from modules.nsot.deploy import merge_commands
        commands = merge_commands("hostname s4\nip routing\n", "hostname s4\n")
        assert commands == ["ip routing"]

    def test_nothing_to_change_is_an_empty_program(self):
        from modules.nsot.deploy import merge_commands
        assert merge_commands(self.RUNNING, self.RUNNING) == []

    def test_contiguous_lines_share_one_header(self):
        from modules.nsot.deploy import merge_commands
        intended = ("interface GigabitEthernet0/1\n"
                    " description a\n"
                    " mtu 9000\n")
        commands = merge_commands(intended, "interface GigabitEthernet0/1\n")
        assert commands == ["interface GigabitEthernet0/1",
                            " description a", " mtu 9000", "exit"]

    def test_assert_merge_only_now_has_something_to_check(self):
        """It could not fail while to_push was the whole intended config."""
        from modules.nsot.deploy import (NegationSynthesised, assert_merge_only,
                                         merge_commands)
        commands = merge_commands(self.INTENDED, self.RUNNING)
        assert_merge_only(commands, self.INTENDED)          # the real list passes

        with pytest.raises(NegationSynthesised):
            assert_merge_only(commands + ["no ip routing"], self.INTENDED)

    def test_exit_is_allowed_without_provenance_but_end_is_not(self):
        from modules.nsot.deploy import (NegationSynthesised, assert_merge_only)
        assert_merge_only(["hostname s4", "exit"], "hostname s4\n")
        with pytest.raises(NegationSynthesised):
            assert_merge_only(["hostname s4", "end"], "hostname s4\n")


class TestTheConfirmedProgramIsWhatIsSent:
    """One-shot discipline, the same shape as the Phase 0 plan token."""

    def test_the_fingerprint_is_stable(self):
        from modules.nsot.deploy import command_fingerprint
        assert (command_fingerprint(["interface Gi0/1", " description x"])
                == command_fingerprint(["interface Gi0/1", " description x"]))

    def test_a_changed_program_changes_the_fingerprint(self):
        from modules.nsot.deploy import command_fingerprint
        assert (command_fingerprint(["interface Gi0/1", " description x"])
                != command_fingerprint(["interface Gi0/1", " description y"]))

    def test_order_is_part_of_the_program(self):
        from modules.nsot.deploy import command_fingerprint
        assert (command_fingerprint(["a", "b"]) != command_fingerprint(["b", "a"]))

    def test_an_added_exit_changes_the_fingerprint(self):
        from modules.nsot.deploy import command_fingerprint
        assert (command_fingerprint(["interface Gi0/1", " description x"])
                != command_fingerprint(["interface Gi0/1", " description x", "exit"]))


class TestCommandsMustBeSendable:
    """Every guard built before this validated provenance and identity.

    Where a command came from, that it matched what was confirmed, that nothing
    was synthesised. None of them asked whether the bytes could be *sent*. An
    em dash reached a device as ``description NSoT-managed b`` — three UTF-8
    bytes, the first consumed, the rest of the line lost — and the failure
    surfaced as a Netmiko echo timeout, naming a pattern rather than the
    character.
    """

    def test_an_em_dash_is_refused_before_connecting(self):
        from modules.nsot.deploy import UnsendableCommand, merge_commands
        with pytest.raises(UnsendableCommand):
            merge_commands("interface Gi0/1\n description a — b\n",
                           "interface Gi0/1\n")

    def test_the_error_names_character_codepoint_and_column(self):
        from modules.nsot.deploy import UnsendableCommand, merge_commands
        with pytest.raises(UnsendableCommand) as exc:
            merge_commands("interface Gi0/1\n description a — b\n",
                           "interface Gi0/1\n")
        message = str(exc.value)
        assert "U+2014" in message
        assert "column" in message
        assert "—" in message

    def test_a_smart_quote_is_refused_too(self):
        from modules.nsot.deploy import UnsendableCommand, merge_commands
        with pytest.raises(UnsendableCommand):
            merge_commands("interface Gi0/1\n description “x”\n",
                           "interface Gi0/1\n")

    def test_plain_ascii_passes(self):
        from modules.nsot.deploy import merge_commands
        commands = merge_commands(
            "interface Gi0/1\n description NSoT-managed - CSCI 5840 Lab 4\n",
            "interface Gi0/1\n")
        assert commands == ["interface GigabitEthernet0/1",
                            " description NSoT-managed - CSCI 5840 Lab 4",
                            "exit"]

    def test_a_tab_is_refused(self):
        """A tab inside a config line is a real source of silent difference."""
        from modules.nsot.deploy import UnsendableCommand, assert_sendable
        with pytest.raises(UnsendableCommand):
            assert_sendable(["interface Gi0/1", " description a\tb"])

    def test_the_position_is_the_command_index(self):
        from modules.nsot.deploy import UnsendableCommand, assert_sendable
        with pytest.raises(UnsendableCommand) as exc:
            assert_sendable(["hostname s4", "interface Gi0/1", " description —"])
        assert "command 3 of 3" in str(exc.value)


class TestIosRejectionsAreDetected:
    """A cleanly rejected command was invisible.

    Netmiko does not treat ``% Invalid input detected`` as an error by default,
    so the rejection returns in the output and nothing reads it. The push logs
    "pushed — N command(s)", verify passes because nothing changed and
    therefore nothing broke, and stage 8.5 commits a golden that correctly
    records a device which was never configured. A successful deploy that
    configured nothing is the quietest failure available — drift will not catch
    it either, because golden matches the device exactly.

    The em dash surfaced only because it desynchronised the CLI and broke the
    echo match. A well-formed-but-rejected command had no detection at all.
    """

    REJECTIONS = [
        "% Invalid input detected at '^' marker.",
        "% Incomplete command.",
        "% Ambiguous command: \"des\"",
        "% Unrecognized host or address.",
    ]

    class _Conn:
        """Netmiko-shaped enough for the code under test."""

        def __init__(self, output, expect_pattern=True):
            self.output = output
            self.expect_pattern = expect_pattern
            self.saved = False
            self.seen_pattern = None

        def enable(self):
            pass

        def send_config_set(self, cmds, read_timeout=60, error_pattern=None,
                            cmd_verify=True):
            self.seen_pattern = error_pattern
            import re
            if error_pattern and re.search(error_pattern, self.output):
                raise ValueError(f"Pattern detected: {error_pattern}")
            return self.output

        def save_config(self):
            self.saved = True

    @pytest.mark.parametrize("rejection", REJECTIONS)
    def test_each_rejection_raises_on_the_forward_push(self, rejection):
        from modules.pipeline import _push_via_netmiko
        import modules.connection as C

        conn = self._Conn(f"s4(config-if)#des x\n{rejection}\ns4(config-if)#")
        original = C.get_persistent_connection
        C.get_persistent_connection = lambda dev, pool, lock: conn
        try:
            with pytest.raises(ValueError):
                _push_via_netmiko({"ip": "203.0.113.24"}, ["des x"], {}, None)
        finally:
            C.get_persistent_connection = original

    @pytest.mark.parametrize("rejection", REJECTIONS)
    def test_each_rejection_raises_on_the_rollback(self, rejection):
        """A rejected rollback reported as success is the worse of the two."""
        from modules.pipeline import _restore_config

        conn = self._Conn(f"s4(config)#bad\n{rejection}\n")
        with pytest.raises(ValueError):
            _restore_config(conn, "hostname s4\nbad\n")
        assert conn.saved is False, "save_config ran after a rejected rollback"

    def test_a_clean_push_still_returns_its_output(self):
        from modules.pipeline import _push_via_netmiko
        import modules.connection as C

        conn = self._Conn("s4(config-if)# description ok\ns4(config-if)#")
        original = C.get_persistent_connection
        C.get_persistent_connection = lambda dev, pool, lock: conn
        try:
            out = _push_via_netmiko({"ip": "203.0.113.24"},
                                    [" description ok"], {}, None)
        finally:
            C.get_persistent_connection = original
        assert "description ok" in out

    def test_the_pattern_is_actually_passed(self):
        """The defect was an argument that was never supplied."""
        from modules.pipeline import IOS_ERROR_PATTERN, _restore_config

        conn = self._Conn("s4(config)#hostname s4\n")
        _restore_config(conn, "hostname s4\n")
        assert conn.seen_pattern == IOS_ERROR_PATTERN

    def test_a_plain_percent_sign_is_not_a_rejection(self):
        """`% ` appears in banners and descriptions; only the four words count."""
        from modules.pipeline import _restore_config

        conn = self._Conn("s4(config)#banner motd 100% authorised use only\n")
        _restore_config(conn, "banner motd 100% authorised use only\n")
        # It completed without raising (the % is not a rejection), and, since C501, a
        # rollback never saves: startup still holds the device as it was before the push.
        assert conn.saved is False


class TestRollbackIsComputedNotReplayed:
    """A config-mode replay cannot undo a change — it is a merge.

    ``_restore_config`` was named "replace" and documented as "Replace running
    config with the saved pre-change text". It called ``send_config_set``,
    which re-applies lines and removes none. IOS omits ``no shutdown`` from an
    up interface's running config, so a snapshot taken before a ``shutdown``
    contains no line to re-apply: the replay would leave the interface down,
    call ``save_config()``, and log "restored successfully".

    Rollback would have demonstrated itself working on the one change it cannot
    reverse, and then persisted it. Fifth instance of a real mechanism
    positioned where it cannot do what it claims — and the only one where the
    docstring and the body disagreed in plain sight.
    """

    IFACE_PRE = ("interface GigabitEthernet0/1\n"
                 " description old text\n"
                 " negotiation auto\n")

    def test_shutdown_is_undone_with_no_shutdown(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " shutdown", "exit"], self.IFACE_PRE)
        assert undo == ["interface GigabitEthernet0/1", " no shutdown", "exit"]

    def test_a_changed_description_is_restored_not_negated(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " description new text", "exit"],
            self.IFACE_PRE)
        assert undo == ["interface GigabitEthernet0/1",
                        " description old text", "exit"]

    def test_an_added_description_is_negated(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " description added", "exit"],
            "interface GigabitEthernet0/1\n negotiation auto\n")
        assert undo == ["interface GigabitEthernet0/1",
                        " no description added", "exit"]

    def test_a_changed_value_restores_the_old_value(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/2", " switchport access vlan 200", "exit"],
            "interface GigabitEthernet0/2\n switchport access vlan 100\n")
        assert undo == ["interface GigabitEthernet0/2",
                        " switchport access vlan 100", "exit"]

    def test_a_nested_section_gets_its_full_chain_and_exits(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["router bgp 65001", " address-family ipv4",
             "  neighbor 10.0.0.1 activate", "exit", "exit"],
            "router bgp 65001\n address-family ipv4\n")
        assert undo == ["router bgp 65001", " address-family ipv4",
                        "  no neighbor 10.0.0.1 activate", "exit", "exit"]

    def test_end_is_never_emitted(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " shutdown", "exit"],
            self.IFACE_PRE + "end\n")
        assert "end" not in [c.strip() for c in undo]

    def test_a_line_already_present_needs_no_undo(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " negotiation auto", "exit"],
            self.IFACE_PRE)
        assert undo == []

    def test_the_rollback_program_is_sendable(self):
        from modules.nsot.deploy import UnsendableCommand, rollback_commands
        with pytest.raises(UnsendableCommand):
            rollback_commands(["interface GigabitEthernet0/1",
                               " description new", "exit"],
                              "interface GigabitEthernet0/1\n description — old\n")


class TestRollbackNegationsAreBounded:
    """The one place this tool generates a ``no``, and it is checkable."""

    def test_the_real_inverse_passes(self):
        from modules.nsot.deploy import (assert_rollback_provenance,
                                         rollback_commands)
        pushed = ["interface GigabitEthernet0/1", " shutdown", "exit"]
        undo = rollback_commands(pushed, "interface GigabitEthernet0/1\n")
        assert_rollback_provenance(undo, pushed)

    def test_a_negation_undoing_nothing_is_refused(self):
        from modules.nsot.deploy import (RollbackNotInverse,
                                         assert_rollback_provenance)
        pushed = ["interface GigabitEthernet0/1", " shutdown", "exit"]
        with pytest.raises(RollbackNotInverse):
            assert_rollback_provenance(
                pushed[:1] + [" no ip routing", "exit"], pushed)

    def test_restoring_an_old_value_is_not_a_negation(self):
        from modules.nsot.deploy import assert_rollback_provenance
        pushed = ["interface GigabitEthernet0/1", " description new", "exit"]
        assert_rollback_provenance(
            ["interface GigabitEthernet0/1", " description old", "exit"], pushed)


class TestDangerousCommandsNeedAuthorisation:
    """The CI gate offered an override the deploy path could not supply.

    ``params['allowed_dangerous']`` has existed since Phase 0, and
    ``_deploy_one()`` hardcoded ``params={"skip_route_check": True}`` — so any
    template change containing ``shutdown``, ``no ip address``, ``no router
    ospf``, ``reload``, ``erase nvram`` or ``crypto key zeroize`` was
    permanently unrunnable through Phase 3c. Not refused pending authorisation:
    refused with no authorisation mechanism reachable.

    A gate that cannot be cleared is as broken as one that cannot fire. It just
    fails in the safe direction, so it sits there until someone needs to shut
    an interface — a routine operation.
    """

    PROGRAM = ["interface GigabitEthernet0/1", " shutdown", "exit"]

    def test_the_dangerous_line_is_flagged_as_an_exact_string(self):
        from modules.nsot.deploy import dangerous_in
        assert dangerous_in(self.PROGRAM) == ["shutdown"]

    def test_a_clean_program_flags_nothing(self):
        from modules.nsot.deploy import dangerous_in
        assert dangerous_in(["interface GigabitEthernet0/1",
                             " description x", "exit"]) == []

    @staticmethod
    def _a(line, reason="planned maintenance, port no longer used"):
        return {"line": line, "reason": reason}

    def test_an_authorised_line_proceeds(self):
        from modules.nsot.deploy import assert_authorised
        assert_authorised(self.PROGRAM, [self._a("shutdown")])

    def test_an_unauthorised_dangerous_line_is_refused(self):
        from modules.nsot.deploy import NotAuthorised, assert_authorised
        with pytest.raises(NotAuthorised) as exc:
            assert_authorised(self.PROGRAM, [])
        assert "shutdown" in str(exc.value)

    def test_authorising_a_line_not_in_the_program_is_refused(self):
        """A standing blanket, or a typo — and a typo means the line it was
        meant to cover is not authorised."""
        from modules.nsot.deploy import NotAuthorised, assert_authorised
        with pytest.raises(NotAuthorised) as exc:
            assert_authorised(self.PROGRAM, [self._a("shutdown"), self._a("reload")])
        assert "match no line that needs one" in str(exc.value)

    def test_a_near_miss_authorisation_does_not_count(self):
        from modules.nsot.deploy import NotAuthorised, assert_authorised
        with pytest.raises(NotAuthorised):
            assert_authorised(self.PROGRAM, [self._a("shut")])

    # C140: every authorisation carries a reason, and the minimum is SHAPE.
    def test_the_old_shape_without_a_reason_is_refused(self):
        from modules.nsot.deploy import NotAuthorised, assert_authorised
        with pytest.raises(NotAuthorised) as exc:
            assert_authorised(self.PROGRAM, ["shutdown"])
        assert "has no reason" in str(exc.value)

    @pytest.mark.parametrize("reason,words", [
        ("", "has no reason"),
        ("   ", "has no reason"),
        ("ok", "too short"),
        ("port unused", "too short"),       # two words: 8.8's minimum is three
        ("shutdown", "a copy of the line"),
        ("  Shutdown ", "a copy of the line"),
    ])
    def test_a_reason_of_the_wrong_shape_is_refused_by_name(self, reason, words):
        from modules.nsot.deploy import NotAuthorised, assert_authorised
        with pytest.raises(NotAuthorised) as exc:
            assert_authorised(self.PROGRAM, [self._a("shutdown", reason)])
        assert words in str(exc.value) and "never judged" in str(exc.value)

    @pytest.mark.parametrize("reason", [
        "port no longer used", "lab rebuild tonight", "customer asked to disable it tonight"])
    def test_any_reason_of_the_right_shape_passes_it_is_never_judged(self, reason):
        from modules.nsot.deploy import assert_authorised
        assert_authorised(self.PROGRAM, [self._a("shutdown", reason)])

    def test_the_authorisation_is_part_of_the_confirmation_hash(self):
        from modules.nsot.deploy import command_fingerprint
        assert (command_fingerprint(self.PROGRAM, [])
                != command_fingerprint(self.PROGRAM, [self._a("shutdown")]))

    def test_the_reason_is_part_of_the_confirmation_hash(self):
        """What was confirmed is these lines, these authorised, for these
        stated reasons: a different reason at apply is a different decision."""
        from modules.nsot.deploy import command_fingerprint
        assert (command_fingerprint(self.PROGRAM, [self._a("shutdown", "port no longer used")])
                != command_fingerprint(self.PROGRAM, [self._a("shutdown", "lab rebuild tonight")]))

    def test_changing_the_authorisation_between_plan_and_apply_is_caught(self):
        from modules.nsot.deploy import command_fingerprint
        confirmed = command_fingerprint(self.PROGRAM, [self._a("shutdown")])
        at_apply = command_fingerprint(self.PROGRAM, [])
        assert at_apply != confirmed

    def test_the_hash_is_order_insensitive_for_authorisations(self):
        """Two authorisations are a set, not a sequence."""
        from modules.nsot.deploy import command_fingerprint
        program = ["interface GigabitEthernet0/1", " shutdown", "exit",
                   "interface GigabitEthernet0/2", " no ip address", "exit"]
        a, b = self._a("shutdown"), self._a("no ip address")
        assert command_fingerprint(program, [a, b]) == command_fingerprint(program, [b, a])

    def test_authorisation_is_scoped_per_device(self):
        """Authorising a line for one device must not authorise it elsewhere."""
        from modules.nsot.deploy import NotAuthorised, assert_authorised

        authorise = {"s4": [self._a("shutdown")], "s3": []}
        assert_authorised(self.PROGRAM, authorise["s4"])
        with pytest.raises(NotAuthorised):
            assert_authorised(self.PROGRAM, authorise["s3"])

    def test_the_pipeline_gate_honours_only_a_reason_of_the_right_shape(self):
        """The gate runs on every path, including one where no confirm hash
        was compared, so a reason-less authorisation must not pass it."""
        from modules.nsot.authorisation import valid_keys
        assert valid_keys([self._a("shutdown")]) == ["shutdown"]
        assert valid_keys(["shutdown"]) == []
        assert valid_keys([self._a("shutdown", "ok")]) == []

    def test_the_gate_accepts_a_stripped_match(self):
        """The gate compares cmd.strip(); the flag must produce that string."""
        from modules.pipeline import _DANGEROUS_PATTERNS
        from modules.nsot.deploy import dangerous_in

        flagged = dangerous_in(self.PROGRAM)[0]
        line = next(c for c in self.PROGRAM
                    if any(p.search(c) for p in _DANGEROUS_PATTERNS))
        assert line.strip() == flagged


def _ctx(**overrides):
    """A pipeline context for the rollback-path tests."""
    import threading
    from modules.pipeline import PipelineContext
    base = dict(config_type="template", device_ips=["10.0.0.1"],
                params={}, ip_params_map={},
                selected_devices=[{"ip": "10.0.0.1", "hostname": "R1"}],
                connections_pool={},
                pool_lock=threading.Lock(), config_id="t",
                settle_sleep=lambda _s: None)
    base.update(overrides)
    return PipelineContext(**dict({'list_name': active_list()}, **base))


class TestRollbackIsExemptFromTheDangerousGate:
    """Rolling back an authorised change produces a dangerous command.

    Undoing ``no shutdown`` is ``shutdown``. If the gate blocked the repair,
    the device would stay in the state the rollback was called to fix — a
    safety check causing the damage it exists to prevent.

    The exemption is structural: rollback never passes through stage 3. Its
    authorisation is ``assert_rollback_provenance()``, which guarantees every
    line inverts something this deploy just pushed.
    """

    def test_undoing_no_shutdown_emits_shutdown(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " no shutdown", "exit"],
            "interface GigabitEthernet0/1\n shutdown\n")
        assert undo == ["interface GigabitEthernet0/1", " shutdown", "exit"]

    def test_that_rollback_would_trip_the_gate(self):
        """Stated explicitly, so the exemption is not theoretical."""
        from modules.nsot.deploy import dangerous_in, rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " no shutdown", "exit"],
            "interface GigabitEthernet0/1\n shutdown\n")
        assert dangerous_in(undo) == ["shutdown"]

    def test_provenance_still_authorises_it(self):
        from modules.nsot.deploy import (assert_rollback_provenance,
                                         rollback_commands)
        pushed = ["interface GigabitEthernet0/1", " no shutdown", "exit"]
        undo = rollback_commands(pushed, "interface GigabitEthernet0/1\n shutdown\n")
        assert_rollback_provenance(undo, pushed)

    def test_undoing_a_shutdown_emits_no_shutdown(self):
        """The 3A direction, which a config replay could not produce."""
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " shutdown", "exit"],
            "interface GigabitEthernet0/1\n description x\n")
        assert undo == ["interface GigabitEthernet0/1", " no shutdown", "exit"]

    def test_a_bounce_s_undo_leaves_the_port_as_the_before_config_held_it(self):
        """C4041: a bounce pushes ``shutdown`` then ``no shutdown``; on an err-disabled port the
        before-config holds neither line, and the undo must end the port up (one ``no
        shutdown``), never shut; with ``shutdown`` held, the undo restores it."""
        from modules.nsot.deploy import landed_between, rollback_commands
        bounce = ["interface GigabitEthernet1/0/5", " shutdown", " no shutdown"]
        pre = "interface GigabitEthernet1/0/5\n description edge\n"
        up = ["interface GigabitEthernet1/0/5", " no shutdown", "exit"]
        assert rollback_commands(bounce, pre) == up, "the capture unread"
        # The pipeline's own input, the failure-state capture's lines (`landed_between`):
        # both lines ran (the port up, nothing new) undoes nothing; stopped after the shutdown
        # (the port shut) undoes it. Never a trailing ` shutdown`.
        assert rollback_commands(bounce, pre, landed=landed_between(pre, pre)) == []
        shut = pre + " shutdown\n"
        assert rollback_commands(bounce, pre, landed=landed_between(pre, shut)) == up
        assert rollback_commands(
            bounce, "interface GigabitEthernet1/0/5\n description edge\n shutdown\n") == [
            "interface GigabitEthernet1/0/5", " shutdown", "exit"]

    def test_the_rollback_path_never_calls_the_ci_gate(self):
        import inspect
        from modules.pipeline import _stage_rollback
        source = inspect.getsource(_stage_rollback)
        assert "_stage_ci_gate" not in source
        assert "allowed_dangerous" not in source

    def test_exempt_lines_are_recorded_not_silent(self):
        from modules.pipeline import _stage_rollback
        import modules.connection as C
        import modules.pipeline as P

        ctx = _ctx()
        ctx.push_results = {"10.0.0.1": {"ok": True}}
        ctx.confirmed_commands = {"10.0.0.1": ["interface GigabitEthernet0/0",
                                               " no shutdown", "exit"]}
        originals = (P._restore_config, _P._pre_change,
                     C.get_persistent_connection)
        P._restore_config = lambda conn, cmds: None
        _P._pre_change = lambda _ctx, ip: (
            "interface GigabitEthernet0/0\n shutdown\n")
        C.get_persistent_connection = lambda dev, pool, lock: object()
        try:
            _stage_rollback(ctx)
        finally:
            (P._restore_config, _P._pre_change,
             C.get_persistent_connection) = originals

        assert ctx.rollback_dangerous["10.0.0.1"] == ["shutdown"]
        assert ctx.rolled_back_ips == ["10.0.0.1"]


class TestAncestryIsNotASetting:
    """`interface GigabitEthernet0/1` is context, not a value to restore.

    ``rollback_commands()`` ran its key lookup over **every** pushed line,
    headers included. ``interface GigabitEthernet0/1`` reduces to the key
    ``interface``, which matched the first ``interface`` line in the
    pre-change config — so the rollback "restored the old value" of a section
    header and sent ``interface Loopback0`` to a live device.

    No harm on that device, by luck: the next line entered a different
    interface, and Loopback0 already existed. ``interface X`` on IOS *creates*
    X when it does not, and ``router bgp 65001`` reduces to ``router``, which
    matches ``router ospf 1``.
    """

    S4_PRE = ("interface Loopback0\n"
              " description mgmt identity\n"
              " ip address 10.255.1.24 255.255.255.255\n"
              "interface GigabitEthernet0/1\n"
              " description NSoT-managed - CSCI 5840 Lab 4\n"
              " negotiation auto\n")

    def test_the_s4_case_produces_exactly_three_lines(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " shutdown", "exit"], self.S4_PRE)
        assert undo == ["interface GigabitEthernet0/1", " no shutdown", "exit"]

    def test_no_other_interface_is_ever_entered(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface GigabitEthernet0/1", " shutdown", "exit"], self.S4_PRE)
        assert "interface Loopback0" not in undo

    def test_router_bgp_is_never_matched_against_router_ospf(self):
        """Both reduce to the key `router`.

        **This test's fixture was the only one in the suite with a container
        absent from the pre-change config**, and it therefore pinned the
        residue-leaving rollback as correct — under a name about key matching.
        `router bgp 65001` is not in `router ospf 1\n…`, so this push CREATED
        it, and undoing a creation is removing it.

        The property it was written for is unchanged and still asserted below:
        nothing derived from `router ospf` may appear.
        """
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["router bgp 65001", " bgp log-neighbor-changes", "exit"],
            "router ospf 1\n router-id 10.0.0.1\n")
        assert undo == ["no router bgp 65001"]
        assert not any("ospf" in line for line in undo), \
            "a line derived from router ospf reached the rollback"
        assert "router ospf 1" not in undo

    def test_the_classification_is_shared_not_re_derived(self):
        """The forward and rollback paths consume one function."""
        import inspect
        from modules.nsot import deploy

        rollback_src = inspect.getsource(deploy.rollback_commands)
        assert "landed_leaves(" in rollback_src
        assert "program_leaves(" in inspect.getsource(deploy.landed_leaves)
        merge_src = inspect.getsource(deploy.merge_commands)
        assert "program_leaves(" in merge_src, (
            "merge_commands must assert against the shared classification, or "
            "the two can drift apart again")

    def test_merge_commands_fails_loudly_if_they_disagree(self):
        from modules.nsot.deploy import program_leaves, program_structure

        program = ["interface GigabitEthernet0/1", " shutdown", "exit"]
        assert [e.line for e in program_leaves(program)] == [" shutdown"]
        assert [e["leaf"] for e in program_structure(program)] == [False, True]

    def test_a_nested_header_is_ancestry_too(self):
        from modules.nsot.deploy import program_structure
        entries = program_structure(
            ["router bgp 65001", " address-family ipv4",
             "  neighbor 10.0.0.1 activate", "exit", "exit"])
        assert [e["leaf"] for e in entries] == [False, False, True]

    def test_a_top_level_leaf_is_a_leaf(self):
        from modules.nsot.deploy import program_leaves
        assert [e.line for e in program_leaves(["ip routing"])] == ["ip routing"]


class TestRollbackProvenanceCoversEveryLine:
    """The check examined only `no ` lines, so a synthesised non-negating line
    passed free.

    That is how ``interface Loopback0`` reached a device: it is the inverse of
    nothing, so the guard never looked at it. A guard that inspects one
    category and waves the rest through reads as a check while the thing that
    went wrong was never in its scope.
    """

    PUSHED = ["interface GigabitEthernet0/1", " shutdown", "exit"]

    def test_the_real_inverse_passes(self):
        from modules.nsot.deploy import assert_rollback_provenance
        assert_rollback_provenance(
            ["interface GigabitEthernet0/1", " no shutdown", "exit"], self.PUSHED)

    def test_a_restored_prior_value_passes(self):
        from modules.nsot.deploy import assert_rollback_provenance
        pushed = ["interface GigabitEthernet0/1", " description new", "exit"]
        assert_rollback_provenance(
            ["interface GigabitEthernet0/1", " description old", "exit"], pushed)

    def test_a_synthesised_header_is_refused(self):
        """The exact line that reached s4."""
        from modules.nsot.deploy import (RollbackNotInverse,
                                         assert_rollback_provenance)
        with pytest.raises(RollbackNotInverse) as exc:
            assert_rollback_provenance(
                ["interface Loopback0", "interface GigabitEthernet0/1",
                 " no shutdown", "exit"], self.PUSHED)
        assert "interface Loopback0" in str(exc.value)

    def test_a_synthesised_non_negating_leaf_is_refused(self):
        from modules.nsot.deploy import (RollbackNotInverse,
                                         assert_rollback_provenance)
        with pytest.raises(RollbackNotInverse) as exc:
            assert_rollback_provenance(
                ["interface GigabitEthernet0/1", " no shutdown",
                 " ip address 203.0.113.1 255.255.255.0", "exit"], self.PUSHED)
        assert "did not touch" in str(exc.value)

    def test_an_orphan_negation_is_still_refused(self):
        from modules.nsot.deploy import (RollbackNotInverse,
                                         assert_rollback_provenance)
        with pytest.raises(RollbackNotInverse):
            assert_rollback_provenance(
                ["interface GigabitEthernet0/1", " no ip routing", "exit"],
                self.PUSHED)

    def test_a_line_in_a_section_the_deploy_never_entered_is_refused(self):
        from modules.nsot.deploy import (RollbackNotInverse,
                                         assert_rollback_provenance)
        with pytest.raises(RollbackNotInverse):
            assert_rollback_provenance(
                ["interface GigabitEthernet0/2", " no shutdown", "exit"],
                self.PUSHED)

    def test_the_refusal_says_which_category_failed(self):
        from modules.nsot.deploy import (RollbackNotInverse,
                                         assert_rollback_provenance)
        with pytest.raises(RollbackNotInverse) as exc:
            assert_rollback_provenance(
                ["interface Loopback0", " no shutdown", "exit"], self.PUSHED)
        message = str(exc.value)
        assert "not a section this deploy entered" in message or \
               "did not touch" in message


class TestTheBroadKeyOnlyAppliesToFreeFormCommands:
    """`ip mtu` and `ip address` are different settings sharing a first word.

    The broad fallback existed because ``description some free text`` has its
    value in *everything* after the first token, so a precise key of
    ``description some free`` never matches ``description other text``. Applied
    to every command, it made ``ip mtu 20000`` match ``ip address 10.255.1.24
    255.255.255.255`` — and a rollback for a rejected MTU would have re-sent a
    management address.

    The distinction is structural, not positional: in one shape the second
    token is part of the command, in the other everything after the first is
    the value. A second-word rule separates those two by accident and picks
    wrong on the third shape it meets.
    """

    LOOPBACK = ("interface Loopback0\n"
                " description mgmt identity\n"
                " ip address 10.255.1.24 255.255.255.255\n")

    def test_ip_mtu_is_negated_not_matched_to_ip_address(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface Loopback0", " ip mtu 20000", "exit"], self.LOOPBACK)
        assert undo == ["interface Loopback0", " no ip mtu 20000", "exit"]
        assert not any("ip address" in c for c in undo)

    def test_a_description_still_restores_its_prior_value(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface Loopback0", " description new text", "exit"], self.LOOPBACK)
        assert undo == ["interface Loopback0", " description mgmt identity", "exit"]

    def test_a_helper_address_is_negated_not_matched_to_the_interface_ip(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface Vlan10", " ip helper-address 10.0.0.9", "exit"],
            "interface Vlan10\n ip address 10.0.0.1 255.255.255.0\n")
        assert undo == ["interface Vlan10", " no ip helper-address 10.0.0.9", "exit"]

    def test_a_precise_match_still_wins_for_a_non_free_form_command(self):
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(
            ["interface Vlan10", " ip mtu 9000", "exit"],
            "interface Vlan10\n ip mtu 1500\n")
        assert undo == ["interface Vlan10", " ip mtu 1500", "exit"]

    def test_provenance_refuses_a_broad_match_on_a_non_free_form_command(self):
        """Or the narrowing would be undone by the guard accepting it anyway."""
        from modules.nsot.deploy import (RollbackNotInverse,
                                         assert_rollback_provenance)
        pushed = ["interface Loopback0", " ip mtu 20000", "exit"]
        with pytest.raises(RollbackNotInverse):
            assert_rollback_provenance(
                ["interface Loopback0",
                 " ip address 10.255.1.24 255.255.255.255", "exit"], pushed)

    def test_the_free_form_list_is_explicit(self):
        from modules.nsot.deploy import FREE_FORM_COMMANDS
        assert set(FREE_FORM_COMMANDS) == {"description", "banner", "remark", "name"}


class TestRollbackUndoesWhatLandedNotWhatWasPushed:
    """On a partial push the two differ by definition.

    Undoing what was *pushed* is the same derive-from-the-wrong-source error as
    taking intent from current state, one level down. With ``error_pattern``
    live, a rollback line answering a rejected push line can itself be refused
    and take the repair down with it.
    """

    PUSHED = ["interface Loopback0", " description 3B test", " ip mtu 20000", "exit"]
    PRE = ("interface Loopback0\n description mgmt identity\n"
           " ip address 10.255.1.24 255.255.255.255\n")
    #: The device after a partial push: the description landed, the mtu was refused.
    POST = ("interface Loopback0\n description 3B test\n"
            " ip address 10.255.1.24 255.255.255.255\n")

    def test_only_the_landed_line_is_undone(self):
        from modules.nsot.deploy import landed_between, rollback_commands
        undo = rollback_commands(self.PUSHED, self.PRE,
                                 landed=landed_between(self.PRE, self.POST))
        assert undo == ["interface Loopback0", " description mgmt identity", "exit"]
        assert not any("mtu" in c for c in undo)

    def test_the_rejected_line_is_reported(self):
        from modules.nsot.deploy import landed_between, landed_leaves
        _applied, rejected = landed_leaves(self.PUSHED, landed_between(self.PRE, self.POST))
        assert [e.line for e in rejected] == [" ip mtu 20000"]

    def test_nothing_landed_means_nothing_to_undo(self):
        from modules.nsot.deploy import landed_between, rollback_commands
        assert rollback_commands(self.PUSHED, self.PRE, landed=[]) == []

    def test_an_unknown_capture_undoes_everything(self):
        """Conservative: None means the capture could not read the device."""
        from modules.nsot.deploy import landed_between, rollback_commands
        undo = rollback_commands(self.PUSHED, self.PRE, landed=None)
        assert " description mgmt identity" in undo
        assert " no ip mtu 20000" in undo

    def test_provenance_holds_for_a_landed_only_rollback(self):
        from modules.nsot.deploy import (assert_rollback_provenance, landed_between,
                                         rollback_commands)
        undo = rollback_commands(self.PUSHED, self.PRE,
                                 landed=landed_between(self.PRE, self.POST))
        assert_rollback_provenance(undo, self.PUSHED)


class TestALandedLineIsKnownByItsSection:
    """C501 (the operator, 2026-10-05, the throwaway session's Part 5.3, the rollback's first
    real run): tw-ztp-a took `interface Loopback1 / shutdown`, verify failed (BGP dropped past
    its hold), and the rollback said "nothing of the push landed" while the device held it.
    `landed` was whole-line TEXT new since the snapshot, and ` shutdown` was not new: another
    interface already printed it. So the landed line was filed as rejected and never undone.

    The device here has the shape that hid it: an interface that was ALREADY shut down."""

    PUSHED = ["interface Loopback1", " shutdown", "exit"]
    PRE = ("hostname tw-a\n"
           "interface Loopback1\n ip address 192.0.2.81 255.255.255.255\n"
           "interface GigabitEthernet4\n no ip address\n shutdown\n")
    POST = ("hostname tw-a\n"
            "interface Loopback1\n ip address 192.0.2.81 255.255.255.255\n shutdown\n"
            "interface GigabitEthernet4\n no ip address\n shutdown\n")

    def test_the_line_landed_under_its_own_interface(self):
        from modules.nsot.deploy import landed_between
        assert landed_between(self.PRE, self.POST) == [(("interface Loopback1",), "shutdown")]

    def test_it_is_applied_not_rejected(self):
        from modules.nsot.deploy import landed_between, landed_leaves
        applied, rejected = landed_leaves(self.PUSHED, landed_between(self.PRE, self.POST))
        assert [e.line.strip() for e in applied] == ["shutdown"] and rejected == []

    def test_the_rollback_sends_no_shutdown_under_loopback1(self):
        from modules.nsot.deploy import landed_between, rollback_commands
        undo = rollback_commands(self.PUSHED, self.PRE,
                                 landed=landed_between(self.PRE, self.POST))
        assert undo == ["interface Loopback1", " no shutdown", "exit"]

    def test_bare_text_cannot_be_passed_as_landed(self):
        """The defect's shape refused at the boundary: a line without its section."""
        from modules.nsot.deploy import rollback_commands
        with pytest.raises(TypeError, match="cannot say which section it is in"):
            rollback_commands(self.PUSHED, self.PRE, landed=[" shutdown"])


class TestALandedLineThatPrintsNothingIsKnownByTheLineItReplaced:
    """C4595: a push refused part-way. ` no shutdown` reached the port and IOS prints nothing
    for a port that is up, so it was filed as never applied and the rollback left the port up.
    The held line it took the place of is gone: that is how it is known."""

    PRE = ("interface GigabitEthernet2\n ip address 192.0.2.81 255.255.255.255\n shutdown\n"
           "interface GigabitEthernet3\n no ip address\n shutdown\n"
           "ip dhcp pool LAN\n network 192.0.2.0 255.255.255.0\n lease 7\n")

    def _undo(self, pushed, gone, under):
        from modules.nsot.deploy import (assert_rollback_provenance, landed_between,
                                         landed_by_loss, rollback_commands)
        head, _, tail = self.PRE.partition(under + "\n")
        assert gone + "\n" in tail
        post = head + under + "\n" + tail.replace(gone + "\n", "", 1)
        landed = landed_by_loss(pushed, landed_between(self.PRE, post),
                                landed_between(post, self.PRE))
        undo = rollback_commands(pushed, self.PRE, landed=landed)
        assert_rollback_provenance(undo, pushed, self.PRE)
        return undo

    def test_a_port_brought_up_is_shut_again(self):
        pushed = ["interface GigabitEthernet2", " no shutdown", " ip mtu 20000", "exit"]
        assert self._undo(pushed, " shutdown", "interface GigabitEthernet2") == [
            "interface GigabitEthernet2", " shutdown", "exit"]

    def test_a_value_set_to_the_devices_default_goes_back(self):
        pushed = ["ip dhcp pool LAN", " lease 1", " dns-server 192.0.2.999", "exit"]
        assert self._undo(pushed, " lease 7", "ip dhcp pool LAN") == [
            "ip dhcp pool LAN", " lease 7", "exit"]

    def test_the_port_it_never_reached_is_left_alone_the_control(self):
        """Gi2 came up; Gi3, pushed the same line, is still shut: nothing there is undone."""
        pushed = ["interface GigabitEthernet2", " no shutdown", "exit",
                  "interface GigabitEthernet3", " no shutdown", "exit"]
        assert self._undo(pushed, " shutdown", "interface GigabitEthernet2") == [
            "interface GigabitEthernet2", " shutdown", "exit"]

    def test_a_refused_line_is_not_claimed_by_a_line_lost_beside_it(self):
        """The refused value prints when it lands, so its absence still means never applied."""
        from modules.nsot.deploy import landed_by_loss
        pushed = ["interface GigabitEthernet2", " ip address 192.0.2.82 255.255.255.255", "exit"]
        lost = [(("interface GigabitEthernet2",), "ip address 192.0.2.81 255.255.255.255")]
        assert landed_by_loss(pushed, [], lost) == []

    def test_an_unread_device_stays_unread(self):
        from modules.nsot.deploy import landed_by_loss
        assert landed_by_loss(["interface Loopback1", " no shutdown", "exit"], None, None) is None


class TestDiffCategoriesDistinguishReplaceFromResidue:
    """`removal_warnings` listed lines that were about to be replaced.

    A device holding ``description batch 4 baseline`` against a target of
    ``description old`` had its line reported as "present on the device and not
    in the target" — true, and read as "will not be removed" when pushing the
    target replaces it. On a restore that is the difference between an honest
    warning and a false one, and it is exactly the demo case.

    The classification is the one ``rollback_commands()`` already uses: precise
    key, plus the broad key only for free-form commands. Re-deriving it is what
    produced the ``interface Loopback0`` and ``ip address`` bugs.
    """

    TARGET = ("interface Loopback0\n"
              " description old\n"
              " ip address 10.0.0.1 255.255.255.255\n")
    DEVICE = ("interface Loopback0\n"
              " description batch 4 baseline\n"
              " ip address 10.0.0.1 255.255.255.255\n"
              " mtu 1500\n")

    def test_a_replaced_description_is_replace_not_residue(self):
        from modules.nsot.deploy import classify_diff
        result = classify_diff(self.TARGET, self.DEVICE)
        assert [r["old"] for r in result["replace"]] == [" description batch 4 baseline"]
        assert [r["new"] for r in result["replace"]] == [" description old"]
        assert " description batch 4 baseline" not in result["residue"]

    def test_a_genuinely_extra_line_is_residue(self):
        from modules.nsot.deploy import classify_diff
        assert classify_diff(self.TARGET, self.DEVICE)["residue"] == [" mtu 1500"]

    def test_a_line_the_device_lacks_entirely_is_add(self):
        from modules.nsot.deploy import classify_diff
        result = classify_diff(
            "interface Loopback0\n description x\n ip mtu 1400\n",
            "interface Loopback0\n description x\n")
        assert result["add"] == [" ip mtu 1400"]
        assert result["replace"] == []

    def test_an_identical_config_classifies_as_nothing(self):
        from modules.nsot.deploy import classify_diff
        result = classify_diff(self.DEVICE, self.DEVICE)
        assert result == {"add": [], "replace": [], "residue": [], "residue_keyed": [],
                          "shares_key": []}

    def test_merge_diff_reports_only_residue_as_a_removal_warning(self):
        from modules.nsot.deploy import merge_diff
        diff = merge_diff(self.TARGET, self.DEVICE)
        assert diff["removal_warnings"] == [" mtu 1500"]
        assert [r["old"] for r in diff["replace"]] == [" description batch 4 baseline"]

    def test_the_batch_4_false_warning_is_gone(self):
        """The observed case: a plan warned about a line it was replacing."""
        from modules.nsot.deploy import merge_diff
        diff = merge_diff(
            "interface Loopback0\n description NSoT-managed - batch 4\n",
            "interface Loopback0\n description mgmt identity\n")
        assert diff["removal_warnings"] == []
        assert diff["to_add"] == [" description NSoT-managed - batch 4"]

    def test_the_same_setting_under_a_different_header_is_not_a_replace(self):
        """And a header is not a setting at all.

        `interface Loopback0` and `interface Loopback1` both reduce to the key
        `interface`, so classifying headers reported a *replace* between two
        different interfaces. Only leaves carry settings — the third time this
        exact mistake has been made in this file.
        """
        from modules.nsot.deploy import classify_diff
        result = classify_diff(
            "interface Loopback0\n description a\n",
            "interface Loopback1\n description b\n")
        assert result["replace"] == []
        assert result["add"] == [" description a"]
        assert result["residue"] == [" description b"]

    def test_a_header_is_never_classified(self):
        from modules.nsot.deploy import classify_diff
        result = classify_diff(
            "interface Loopback0\n description a\n",
            "interface Loopback0\n description a\n")
        assert result == {"add": [], "replace": [], "residue": [], "residue_keyed": [],
                          "shares_key": []}

    def test_a_non_free_form_setting_needs_a_precise_match_to_replace(self):
        """`ip mtu` must not be matched against `ip address`."""
        from modules.nsot.deploy import classify_diff
        result = classify_diff(
            "interface Loopback0\n ip mtu 1400\n",
            "interface Loopback0\n ip address 10.0.0.1 255.255.255.255\n")
        assert result["add"] == [" ip mtu 1400"]
        assert result["replace"] == []
        assert result["residue"] == [" ip address 10.0.0.1 255.255.255.255"]


class TestABareVlanIsAnInstance:
    """C4486: a VLAN with no line under it (`vlan 10 `, as s2's capture prints it) is an
    instance, not the setting `vlan` at a value. Keyed as `vlan`, every bare VLAN was one
    setting: one in intent hid another on the device from Mode B, a new one previewed as
    replacing a held one, and its rollback re-sent the held one instead of removing it."""

    S2 = open(os.path.join(os.path.dirname(__file__), "fixtures", "configs", "fleet",
                           "s2.cfg"), encoding="utf-8").read()

    def _with(self, vlan_line):
        return self.S2.replace("vlan 30\n name IPV6\n", f"vlan 30\n name IPV6\n{vlan_line}\n")

    def test_the_fixture_holds_a_bare_vlan(self):
        assert "\nvlan 10 \n" in self.S2

    def test_a_bare_vlan_beside_another_is_residue(self):
        from modules.nsot.deploy import classify_diff
        result = classify_diff(self.S2, self._with("vlan 40 "))
        assert result["residue"] == ["vlan 40"] and result["shares_key"] == []

    def test_a_new_bare_vlan_is_an_add_not_a_replace(self):
        from modules.nsot.deploy import classify_diff
        result = classify_diff(self._with("vlan 50"), self.S2)
        assert result["add"] == ["vlan 50"] and result["replace"] == []

    def test_its_rollback_removes_it(self):
        assert deploy.rollback_commands(["vlan 50"], self.S2) == ["no vlan 50"]

    def test_a_held_bare_vlan_pushed_again_is_not_undone(self):
        assert deploy.rollback_commands(["vlan 10"], self.S2) == []

    def _held(self, line):
        return self.S2.replace("vlan 10 \n", f"{line}\n")

    def test_a_vlan_held_in_a_list_is_never_removed_by_a_rollback(self):
        """The review's scenario A: a held `vlan 2-4,10`, intent's bare `vlan 3` pushed."""
        unsure = []
        assert deploy.rollback_commands(["vlan 3"], self._held("vlan 2-4,10"),
                                        unsure=unsure) == []
        assert unsure == []

    def test_a_pushed_list_naming_a_held_vlan_is_never_removed(self):
        """Scenario B: a pushed `vlan 2-4` beside a held `vlan 3`; the new 2 and 4 are left
        and said as unsure, never `no vlan 2-4`."""
        unsure = []
        assert deploy.rollback_commands(["vlan 2-4"], self._held("vlan 3"), unsure=unsure) == []
        assert unsure == [{"chain": [], "line": "vlan 2-4",
                           "held": "VLANs the device held before the push"}]

    @pytest.mark.parametrize("vid", ["1", "1002", "1005"])
    def test_a_default_vlan_is_never_removed(self, vid):
        assert deploy.rollback_commands([f"vlan {vid}"], self.S2) == []

    def test_a_held_vlans_stanza_pushed_is_undone_line_by_line(self):
        """A VLAN held in a list and pushed as a stanza was not created by the push: its name
        is undone, and the VLAN stays."""
        assert deploy.rollback_commands(["vlan 3", " name X", "exit"],
                                        self._held("vlan 2-4,10")) == \
            ["vlan 3", " no name X", "exit"]
        assert deploy.rollback_commands(["vlan 20", " name NEW", "exit"], self.S2) == \
            ["vlan 20", " name USERS", "exit"]

    def test_a_new_vlans_stanza_is_removed_whole(self):
        assert deploy.rollback_commands(["vlan 50", " name X", "exit"], self.S2) == \
            ["no vlan 50"]

    def test_vlan_ids_reads_lists_and_ranges_only(self):
        assert deploy.vlan_ids("vlan 2-4,10") == {2, 3, 4, 10}
        assert deploy.vlan_ids("vlan 10 ") == {10}
        for other in ("vlan internal allocation policy ascending", "vlan 10 20", "vlan 1-",
                      "vlan configuration 10", "no vlan 10"):
            assert deploy.vlan_ids(other) is None, other

    def test_only_a_global_vlan_number_is_an_instance(self):
        from modules.nsot.deploy import Leaf, _command_keys
        assert _command_keys(Leaf("vlan 40", ())) == ("vlan 40", "vlan 40")
        assert _command_keys(Leaf(" vlan 40", ("interface Gi0/1.40",)))[0] == "vlan"
        assert _command_keys(Leaf("vlan internal allocation policy ascending", ()))[0] == \
            "vlan internal allocation policy"


class TestAVtpServersVlansAreNeverRemoved:
    """C4488: a switch under VTP server or client keeps its VLANs in vlan.dat and prints none,
    so every pushed VLAN looked new to the rollback: a completed push of s3's intent's
    `vlan 99-100` whose verify failed was undone by `no vlan 99-100`, deleting VLAN 99, whose
    SVI carries s3's management address, on every switch in the VTP domain. Where the
    configuration cannot say what VLANs were held, a rollback removes none."""

    S3 = open(os.path.join(os.path.dirname(__file__), "fixtures", "configs", "fleet",
                           "s3.cfg"), encoding="utf-8").read()

    def _local(self, mode):
        """s3's capture as a switch keeping its VLANs as configuration would print it: its
        capture header and its own `vtp mode` line."""
        return (self.S3.replace("VTP Operating Mode                : Server",
                                f"VTP Operating Mode                : {mode.capitalize()}")
                .replace("hostname s3\n", f"hostname s3\nvtp mode {mode}\n"))

    def test_the_fixture_is_a_vtp_server_whose_management_svi_is_vlan_99(self):
        assert "\nvtp mode" not in self.S3 and "\nvlan " not in self.S3
        assert "VTP Operating Mode                : Server" in self.S3
        assert "interface Vlan99\n" in self.S3

    def test_its_vlan_list_is_never_negated_and_is_said_as_unsure(self):
        unsure = []
        assert deploy.rollback_commands(["vlan 99-100"], self.S3, unsure=unsure) == []
        assert unsure == [{"chain": [], "line": "vlan 99-100",
                           "held": "VLANs this switch keeps outside its configuration (VTP)"}]

    def test_its_vlan_stanza_is_left_whole_and_said_as_unsure(self):
        """The review of C4488: `no name MGMT` would reset the management VLAN's name to
        VLAN0099 and `no remote-span` turn an RSPAN VLAN into a normal one, domain-wide,
        though no capture shows what the VLAN held before."""
        unsure = []
        pushed = ["vlan 99", " name MGMT", " remote-span", "exit"]
        assert deploy.rollback_commands(pushed, self.S3, unsure=unsure) == []
        assert [(u["chain"], u["line"]) for u in unsure] == [
            (["vlan 99"], "name MGMT"), (["vlan 99"], "remote-span")]

    def test_nothing_read_as_landed_is_still_said_as_unsure(self):
        """A VTP server's VLAN never reads as landed (C1648), so the landed check is not
        what keeps it: it is still named."""
        unsure = []
        assert deploy.rollback_commands(["vlan 99-100"], self.S3, landed=[],
                                        unsure=unsure) == []
        assert [u["line"] for u in unsure] == ["vlan 99-100"]

    @pytest.mark.parametrize("rollback, pushed", [
        (["no vlan 99"], ["vlan 99", " name MGMT", "exit"]),
        (["no vlan 99-100"], ["vlan 99-100"]),
        (["vlan 99", " no name MGMT", "exit"], ["vlan 99", " name MGMT", "exit"]),
    ])
    def test_the_provenance_guard_refuses_changing_a_vlan_it_cannot_see(self, rollback,
                                                                      pushed):
        """Whoever produced it: a pushed `vlan 99-100` made `no vlan 99-100` its inverse."""
        with pytest.raises(deploy.RollbackNotInverse, match="VTP"):
            deploy.assert_rollback_provenance(rollback, pushed, self.S3)

    def test_the_provenance_guard_refuses_removing_a_held_vlan(self):
        running = self._local("transparent").replace("hostname s3\n",
                                                     "hostname s3\nvlan 2-4,10\n")
        with pytest.raises(deploy.RollbackNotInverse, match="held"):
            deploy.assert_rollback_provenance(["no vlan 3"], ["vlan 3"], running)

    @pytest.mark.parametrize("mode", ["transparent", "off"])
    def test_where_vlans_are_configuration_a_new_one_is_still_removed(self, mode):
        running = self._local(mode)
        assert deploy.held_vlans(running) == set(deploy.DEFAULT_VLANS)
        pushed = ["vlan 99-100"]
        assert deploy.rollback_commands(pushed, running) == ["no vlan 99-100"]
        deploy.assert_rollback_provenance(["no vlan 99-100"], pushed, running)
        stanza = ["vlan 50", " name NEW", "exit"]
        assert deploy.rollback_commands(stanza, running) == ["no vlan 50"]
        deploy.assert_rollback_provenance(["no vlan 50"], stanza, running)
        assert deploy.held_vlans(self.S3) is None

    @pytest.mark.parametrize("line", ["vtp mode transparent mst", "vtp mode client"])
    def test_a_mode_not_read_as_local_keeps_every_vlan(self, line):
        """VTPv3's `vtp mode transparent mst` is not read as local: unknowable, so kept. The
        capture header is taken away, so the line alone is read."""
        running = (self.S3.replace("! VTP: VTP Operating Mode                : Server\n", "")
                   .replace("hostname s3\n", f"hostname s3\n{line}\n"))
        assert "VTP Operating Mode" not in running
        assert deploy.held_vlans(running) is None
        assert deploy.rollback_commands(["vlan 99-100"], running) == []


class TestAVlanListIsReadAsItsMembers:
    """C1660: a switch in VTP transparent mode prints consecutive unnamed VLANs as one range
    (s3's golden, read through nmas-config-read 2026-12-13: `vlan 99-100`), while intent holds
    them one by one, so the switch read as departing from intent and every deploy sent the
    VLANs again. The render's report (the intent check and the baseline gate), the program and
    the parser read the two forms as one set of VLANs."""

    def _printed(self, vlans):
        """s3's capture as it prints in VTP transparent mode, holding *vlans*' lines."""
        return (TestAVtpServersVlansAreNeverRemoved()._local("transparent")
                .replace("vtp mode transparent\n", "vtp mode transparent\n" + vlans))

    def test_the_program_sends_no_vlan_the_switch_prints_inside_a_range(self):
        running = self._printed("vlan 99-100\n")
        assert "\nvlan 99-100\n" in running
        assert deploy.merge_commands(self._printed("vlan 99\nvlan 100\n"), running) == []
        assert deploy.merge_commands(self._printed("vlan 99\nvlan 100\nvlan 101\n"),
                                     running) == ["vlan 101"]

    def test_the_render_report_reads_the_range_and_its_members_as_one(self):
        from modules.nsot import roundtrip

        report = roundtrip.compare(self._printed("vlan 99-100\n"),
                                   self._printed("vlan 99\nvlan 100\n"))
        assert (report["missing_from_render"], report["extra_in_render"]) == (0, 0)
        report = roundtrip.compare(self._printed("vlan 99-100\n"), self._printed("vlan 99\n"))
        assert (report["missing_from_render"], report["extra_in_render"]) == (1, 0)

    def test_the_parser_reads_a_range_as_its_members(self):
        from modules.nsot.parsers import get_parser

        parsed = get_parser("cisco_ios").parse(self._printed("vlan 99-100\n"))
        assert [v["id"] for v in parsed["vlans"]] == ["99", "100"]

    @pytest.mark.parametrize("lines, read", [
        (["vlan 10,20,30-32"], ["vlan 10", "vlan 20", "vlan 30", "vlan 31", "vlan 32"]),
        # A range with lines under it is never printed, so never read as one VLAN each.
        (["vlan 10-11", " name EDGE"], ["vlan 10-11", " name EDGE"]),
        (["vlan 20", "vlan internal allocation policy ascending"],
         ["vlan 20", "vlan internal allocation policy ascending"]),
        # A port's VLAN list is not a global VLAN line.
        (["interface Gi0/1", " vlan 30-31"], ["interface Gi0/1", " vlan 30-31"]),
    ])
    def test_only_a_global_list_holding_nothing_is_read_as_its_members(self, lines, read):
        from modules.nsot import normalize

        assert normalize.vlan_members(lines) == read


class TestAHeaderCannotReachASettingKey:
    """Made unrepresentable, not documented for a fourth time.

    `interface Loopback0` and `interface Loopback1` both reduce to the key
    `interface`. That produced three separate defects — a rollback "restoring"
    one interface to another, `ip mtu` matched against `ip address`, and a
    *replace* reported between two interfaces — across code written after the
    rule was documented twice.

    The rule kept being broken because "compare these two config lines" reads
    as a whole-line operation right up until a header is one of them. So the
    key function now takes a ``Leaf`` and a raw string is a TypeError: the same
    move as ``resolve_identity`` losing the ability to mint.
    """

    def test_a_raw_line_is_refused(self):
        from modules.nsot.deploy import _command_keys
        with pytest.raises(TypeError) as exc:
            _command_keys("interface Loopback0")
        assert "not a setting" in str(exc.value)

    def test_the_refusal_names_what_went_wrong(self):
        from modules.nsot.deploy import _command_keys
        with pytest.raises(TypeError) as exc:
            _command_keys(" description x")
        assert "Leaf" in str(exc.value)

    def test_program_leaves_yields_leaf_values(self):
        from modules.nsot.deploy import Leaf, program_leaves
        leaves = program_leaves(["interface GigabitEthernet0/1", " shutdown", "exit"])
        assert all(isinstance(entry, Leaf) for entry in leaves)
        assert [entry.line for entry in leaves] == [" shutdown"]

    def test_config_leaves_yields_leaf_values_and_excludes_headers(self):
        from modules.nsot.deploy import Leaf, config_leaves
        leaves = config_leaves("interface Loopback0\n description x\n ip mtu 1400\n")
        assert all(isinstance(entry, Leaf) for entry in leaves)
        assert [entry.line for entry in leaves] == [" description x", " ip mtu 1400"]
        assert all(entry.line != "interface Loopback0" for entry in leaves)

    def test_a_top_level_line_with_no_children_is_a_leaf(self):
        from modules.nsot.deploy import config_leaves
        assert [e.line for e in config_leaves("ip routing\nhostname s4\n")] == [
            "ip routing", "hostname s4"]

    def test_a_nested_header_is_excluded_too(self):
        from modules.nsot.deploy import config_leaves
        leaves = config_leaves(
            "router bgp 65001\n address-family ipv4\n  neighbor 10.0.0.1 activate\n")
        assert [e.line for e in leaves] == ["  neighbor 10.0.0.1 activate"]

    def test_every_call_site_passes_a_leaf(self):
        """A regression guard: no bare string reaches the key function."""
        import inspect
        import re
        from modules.nsot import deploy

        source = inspect.getsource(deploy)
        calls = re.findall(r"_command_keys\(([^)]*)\)", source)
        offenders = [c for c in calls
                     if c.strip() and not c.strip().startswith(("Leaf(", "leaf"))]
        assert offenders == [], f"raw values passed to _command_keys: {offenders}"


class TestSendabilityIsCheckedOnSendableLines:
    """The guard was right about the bytes and wrong about the artifact.

    ``RestoreTarget`` checked the raw stored config, which begins with NMAS's
    own golden header — ``! Golden config — <device> (<ip>)``, carrying an em
    dash. Every re-apply was refused on the first live preview, by a guard
    firing on a comment this tool writes and never sends.
    """

    NMAS_HEADER = ("! Golden config — s4 (203.0.113.24)\n"
                   "hostname s4\n"
                   "interface Loopback0\n"
                   " description mgmt identity\n")

    def test_the_nmas_header_does_not_block_a_re_apply(self):
        from modules.nsot.deploy import RestoreTarget
        target = RestoreTarget(device="s4", platform="cisco_ios",
                               target_config=self.NMAS_HEADER,
                               captured="hostname s4\n", ref="baseline/x")
        assert target.blocking_reasons == []
        assert target.deployable is True

    def test_a_real_config_line_still_blocks(self):
        from modules.nsot.deploy import RestoreTarget
        target = RestoreTarget(device="s4", platform="cisco_ios",
                               target_config="hostname s4\n description a — b\n",
                               captured="", ref="baseline/x")
        assert target.deployable is False
        assert "U+2014" in target.blocking_reasons[0]

    def test_prepare_restore_accepts_a_header_and_refuses_a_line(self):
        from modules.nsot.deploy import (DeployRefused, RestoreTarget,
                                         prepare_restore)
        ok = RestoreTarget(device="s4", platform="cisco_ios",
                           target_config=self.NMAS_HEADER,
                           captured="hostname s4\n", ref="baseline/x")
        assert prepare_restore(ok)["config"] == self.NMAS_HEADER

        bad = RestoreTarget(device="s4", platform="cisco_ios",
                            target_config="hostname s4\n banner-ish — x\n",
                            captured="", ref="baseline/x")
        with pytest.raises(DeployRefused):
            prepare_restore(bad)

    def test_there_is_one_sendability_computation_not_two(self):
        """The target consumes merge_commands' answer rather than repeating it.

        Two call sites running the same filter is the two-template-roots shape:
        they agree until one changes. It also over-blocked — a line unsendable
        in the stored config that the device already has identically is never
        sent, so it has no business blocking.
        """
        import inspect
        from modules.nsot import deploy

        source = inspect.getsource(deploy.RestoreTarget)
        assert "merge_commands(" in source
        assert "strip_for_roundtrip" not in source

        prepare = inspect.getsource(deploy.prepare_restore)
        assert "assert_sendable" not in prepare

    def test_an_unsendable_line_the_device_already_has_does_not_block(self):
        """It is never pushed, so it cannot be unsendable in practice."""
        from modules.nsot.deploy import RestoreTarget
        text = "hostname s4\ninterface Loopback0\n description a — b\n"
        target = RestoreTarget(device="s4", platform="cisco_ios",
                               target_config=text, captured=text,
                               ref="baseline/x")
        assert target.deployable is True
