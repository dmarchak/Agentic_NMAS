"""C501 (the operator, 2026-10-05, the throwaway session's Part 5.3, C117's loop: the rollback's
first real run). A deploy to tw-ztp-a sent `interface Loopback1 / shutdown / exit`; the device
took all three lines; verify failed correctly at 181 s (BGP dropped past its hold). Then:

1. the rollback said "nothing of the push landed" and filed ` shutdown` as "rejected by the
   device, never applied", and sent nothing: `landed` was whole-line text new since the
   snapshot, and ` shutdown` was not new text (another interface printed it);
2. the push had already written startup (`write memory` two seconds after it, before verify),
   so the change was saved whatever the rollback did;
3. the card said "received 3 lines; matches the program" and "nothing to undo" together.

The device here has the shape that hid it: GigabitEthernet4 already shut down. Fake
connections stand in for the device; the pipeline's own functions run.
"""

import threading

import pytest
from tests.conftest import active_list

PUSHED = ["interface Loopback1", " shutdown", "exit"]
PRE = ("hostname tw-a\n"
       "interface Loopback1\n ip address 192.0.2.81 255.255.255.255\n"
       "interface GigabitEthernet4\n no ip address\n shutdown\n")
POST = ("hostname tw-a\n"
        "interface Loopback1\n ip address 192.0.2.81 255.255.255.255\n shutdown\n"
        "interface GigabitEthernet4\n no ip address\n shutdown\n")
IP = "192.0.2.81"


def _token():
    """A stored credential as a row holds it (B14: always a token, an empty value too)."""
    from modules.device import fernet
    return fernet.encrypt(b"").decode()


def _ctx():
    from modules.pipeline import PipelineContext

    ctx = PipelineContext(list_name=active_list(), 
        config_type="template", device_ips=[IP], params={}, ip_params_map={},
        selected_devices=[{"ip": IP, "hostname": "tw-a", "username": "u",
                           "device_type": "cisco_xe", "password": _token(), "secret": _token()}],
        connections_pool={},
        pool_lock=threading.Lock(), config_id="tpl-tw-a", settle_sleep=lambda _s: None)
    ctx.rendered_commands = {IP: list(PUSHED)}
    return ctx


class _Device:
    """The device's running config: POST until an undo is sent, then the undo applied."""

    def __init__(self):
        self.running = POST
        self.sent = []

    def fresh(self, _dev, func):
        dev = self

        class _Conn:
            def send_command(self, _cmd, read_timeout=None):
                return dev.running
        return func(_Conn())

    def restore(self, _conn, cmds):
        self.sent.extend(cmds)
        if cmds == ["interface Loopback1", " no shutdown", "exit"]:
            self.running = PRE


@pytest.fixture
def device(monkeypatch):
    import modules.connection as C
    import modules.pipeline as P

    d = _Device()
    monkeypatch.setattr(P, "_pre_change", lambda _ctx, ip: PRE)
    monkeypatch.setattr(C, "with_temp_connection", d.fresh)
    monkeypatch.setattr(C, "get_persistent_connection", lambda dev, pool, lock: object())
    monkeypatch.setattr(P, "_restore_config", d.restore)
    monkeypatch.setattr(P, "_note_rolled_back_intent", lambda ctx: None)
    monkeypatch.setattr("modules.list_settings.value", lambda _l, _k, d=None: d)
    return d


class TestTheRunThatFailed:
    def test_a_completed_push_that_failed_verify_is_undone(self, device):
        from modules.pipeline import _capture_failure_state, _stage_rollback

        ctx = _ctx()
        ctx.push_results = {IP: {"ok": True, "output": ""}}
        _capture_failure_state(ctx)
        _stage_rollback(ctx)
        assert device.sent == ["interface Loopback1", " no shutdown", "exit"]
        assert ctx.rollback_outcome[IP]["state"] == "restored", ctx.rollback_outcome[IP]
        assert not ctx.rollback_not_undone.get(IP), "nothing was rejected: the push completed"
        assert ctx.final_status == "rolled_back"

    def test_the_capture_records_the_line_under_its_interface(self, device):
        from modules.pipeline import _capture_failure_state

        ctx = _ctx()
        ctx.push_results = {IP: {"ok": True, "output": ""}}
        _capture_failure_state(ctx)
        assert ctx.failure_state[IP]["landed"] == [[["interface Loopback1"], "shutdown"]]


class TestNothingToUndoIsReadBack:
    def test_an_empty_undo_over_a_device_that_holds_the_push_is_not_nothing_to_undo(
            self, device, monkeypatch):
        """However the undo came out empty, "nothing to undo" is read back before it is
        said; the device still holding the push makes it incomplete, naming what remains."""
        import modules.nsot.deploy as D
        from modules.pipeline import _capture_failure_state, _stage_rollback

        real, calls = D.rollback_commands, []

        def first_empty(*a, **k):
            calls.append(1)
            return [] if len(calls) == 1 else real(*a, **k)
        monkeypatch.setattr(D, "rollback_commands", first_empty)
        ctx = _ctx()
        ctx.push_results = {IP: {"ok": True, "output": ""}}
        _capture_failure_state(ctx)
        _stage_rollback(ctx)
        out = ctx.rollback_outcome[IP]
        assert out["state"] == "incomplete" and " no shutdown" in out["remaining"], out
        assert ctx.final_status == "rollback_failed"

    def test_a_push_the_device_already_held_is_nothing_to_undo_read_back(self, device):
        from modules.pipeline import _capture_failure_state, _stage_rollback

        device.running = PRE
        ctx = _ctx()
        ctx.rendered_commands = {IP: ["interface GigabitEthernet4", " shutdown", "exit"]}
        ctx.push_results = {IP: {"ok": True, "output": ""}}
        _capture_failure_state(ctx)
        _stage_rollback(ctx)
        assert device.sent == [] and ctx.rollback_outcome[IP]["state"] == "nothing_to_undo"


#: A net-zero plan that removes a section and re-adds it (17215a95: the lost stream's
#: `telemetry-subscription-recreate`), and the device holding it before.
SUB = ["telemetry ietf subscription 101", " encoding encode-kvgpb",
       " filter xpath /process-cpu-ios-xe-oper:cpu-usage/cpu-utilization",
       " stream yang-push", " update-policy periodic 1000",
       " receiver ip address 192.0.2.50 57500 protocol grpc-tcp"]
SUB_PRE = "hostname tw-a\n" + "\n".join(SUB) + "\n!\ninterface Loopback1\n shutdown\n"
SUB_GONE = "hostname tw-a\n!\ninterface Loopback1\n shutdown\n"
RECREATE = ["no " + SUB[0]] + SUB


class TestATransientPlansRemovalIsPutBack:
    """17215a95 (the review of 2026-11-16): a transient plan whose own top-level `no X` line
    removes a section, and whose re-add did not land (a push stopped part-way), is rolled
    back by putting the section back from the snapshot (`removal.transient_removal_units`,
    `restore_program`), never by the line inversion alone, which re-adds nothing."""

    @pytest.fixture
    def gone(self, monkeypatch, device):
        import modules.pipeline as P

        device.running = SUB_GONE
        monkeypatch.setattr(P, "_pre_change", lambda _ctx, ip: SUB_PRE)

        def restore(_conn, cmds):
            device.sent.extend(cmds)
            if cmds and SUB[0] in cmds:
                device.running = SUB_PRE
        monkeypatch.setattr(P, "_restore_config", restore)
        return device

    def _rolled_back(self, transient):
        from modules.pipeline import _capture_failure_state, _stage_rollback

        ctx = _ctx()
        ctx.transient = transient
        ctx.rendered_commands = {IP: list(RECREATE)}
        # The removal landed; the re-add did not (the push stopped after its first line).
        ctx.push_results = {IP: {"ok": False, "output": "% the session dropped"}}
        _capture_failure_state(ctx)
        _stage_rollback(ctx)
        return ctx

    def test_the_removed_section_is_put_back_from_the_snapshot(self, gone):
        ctx = self._rolled_back(transient=True)
        sent = [ln.strip() for ln in gone.sent]
        for line in SUB:
            assert line.strip() in sent, (line, gone.sent)
        assert gone.running == SUB_PRE
        assert ctx.rollback_outcome[IP]["state"] == "restored", ctx.rollback_outcome[IP]

    def test_only_a_transient_run_reads_its_own_no_lines_as_removals(self):
        from modules.nsot.removal import transient_removal_units
        assert transient_removal_units(RECREATE) == [{"chain": [], "line": SUB[0]}]
        assert transient_removal_units(["interface Loopback1", " no shutdown"]) == []
        assert transient_removal_units(["no netconf-yang", "netconf-yang"]) == [
            {"chain": [], "line": "netconf-yang"}]


class TestAChangeIsSavedOnlyOnceItPasses:
    def test_the_push_does_not_save(self, monkeypatch):
        import modules.connection as C
        import modules.pipeline as P

        calls = []

        class _Conn:
            def enable(self):
                calls.append("enable")

            def send_config_set(self, cmds, **_k):
                calls.append("send")
                return ""

            def save_config(self):
                calls.append("save")
        monkeypatch.setattr(C, "get_persistent_connection", lambda d, p, l: _Conn())
        P._push_via_netmiko({"ip": IP}, PUSHED, {}, threading.Lock())
        assert calls == ["enable", "send"], calls

    @pytest.mark.parametrize("verify_passes", [True, False])
    def test_save_startup_runs_after_verify_and_only_when_it_passed(self, monkeypatch,
                                                                     verify_passes):
        import modules.pipeline as P
        from modules.pipeline import STAGE_NAMES, PipelineRunner, PipelineStageError

        order = []
        for name in STAGE_NAMES:
            if name == "audit_log":
                monkeypatch.setattr(P, "_stage_audit_log", lambda ctx: order.append("audit_log"))
                continue

            def stage(ctx, _n=name):
                order.append(_n)
                if _n == "deploy":
                    ctx.push_results = {IP: {"ok": True, "output": ""}}
                if _n == "verify" and not verify_passes:
                    raise PipelineStageError("bgp established 1 -> 0")
                if _n == "verify":
                    # What the real stage records for a device whose verify passed (C2701: the
                    # save reads it, and a verify that recorded nothing holds the save).
                    ctx.verify_result = {IP: {"ok": True, "issues": []}}
            if name != "save_startup":
                monkeypatch.setattr(P, f"_stage_{name}", stage)
        saved = []
        monkeypatch.setattr("modules.nsot.onboard.persist_on_device",
                            lambda ip, *a, **k: (saved.append(ip), order.append("save"),
                                                 {"ok": True})[2])
        monkeypatch.setattr(P, "_capture_failure_state", lambda ctx: None)
        monkeypatch.setattr(P, "_stage_rollback", lambda ctx: order.append("rollback"))
        PipelineRunner(_ctx()).run()
        if verify_passes:
            assert order.index("save") == order.index("verify") + 1, order
            assert saved == [IP]
        else:
            assert "save" not in order and saved == [], (order, saved)
            assert order[-2:] == ["rollback", "audit_log"]

    def test_a_failed_save_is_reported_never_rolled_back(self, monkeypatch):
        import modules.pipeline as P
        from modules.pipeline import PipelineStageError

        def boom(ip, *a, **k):
            raise OSError("timed out")
        monkeypatch.setattr("modules.nsot.onboard.persist_on_device", boom)
        ctx = _ctx()
        ctx.push_results = {IP: {"ok": True}}
        # Verify passed, as the real stage records it (C2701: only a passed verify is saved).
        ctx.verify_result = {IP: {"ok": True, "issues": []}}
        with pytest.raises(PipelineStageError, match="NOT saved to startup"):
            P._stage_save_startup(ctx)
        assert ctx.saved_startup[IP]["ok"] is False
        assert dict(P._STAGE_TABLE)["save_startup"] == "continue"


class TestTheCardNeverSaysRejectedForACompletedPush:
    def _rows(self, stage):
        return [{"device": "tw-a", "outcome": "failed", "stage": stage, "sent": True,
                 "program": PUSHED, "rollback": {"performed": True, "state": "nothing_to_undo",
                                                 "not_undone": [" shutdown"]}}]

    def test_after_a_completed_push_it_says_the_device_may_hold_them(self):
        from modules.preview_confirm import operation_result
        out = operation_result(self._rows("verify"), {}, {"ok": True}, "deploy")
        kinds = {d["kind"]: d["text"] for d in out["did_not"]["items"]}
        assert "not_undone" not in kinds and "may still hold them" in kinds["not_restored"]

    def test_a_push_that_stopped_part_way_still_names_its_rejected_lines(self):
        from modules.preview_confirm import operation_result
        out = operation_result(self._rows("deploy"), {}, {"ok": True}, "deploy")
        assert any(d["kind"] == "not_undone" and "never applied" in d["text"]
                   for d in out["did_not"]["items"])


class TestAHeldLineTheUndoDidNotPutBackIsNamed:
    """C2216: the read-back computed the undo again from the lines ADDED since the snapshot,
    so a held line the push displaced and the undo did not put back read `restored`. IOS keeps
    one access group per direction: `ip access-group B in` replaces a held `A in` (measured,
    C4516). The undo negated B then and left the interface with neither; since C4516 it sends
    A back, and a device that does not take it back is still named, line by line."""

    PRE = ("hostname tw-a\n"
           "interface GigabitEthernet2\n ip address 192.0.2.1 255.255.255.0\n"
           " ip access-group A in\n ip ospf cost 10\n")

    def _run(self, monkeypatch, pushed, after_push, after_undo):
        import modules.connection as C
        import modules.pipeline as P
        from modules.pipeline import _capture_failure_state, _stage_rollback

        state = {"running": after_push, "sent": []}

        def fresh(_dev, func):
            class _Conn:
                def send_command(self, _cmd, read_timeout=None):
                    return state["running"]
            return func(_Conn())

        def restore(_conn, cmds):
            state["sent"].extend(cmds)
            state["running"] = after_undo

        monkeypatch.setattr(P, "_pre_change", lambda _ctx, ip: self.PRE)
        monkeypatch.setattr(C, "with_temp_connection", fresh)
        monkeypatch.setattr(C, "get_persistent_connection", lambda dev, pool, lock: object())
        monkeypatch.setattr(P, "_restore_config", restore)
        monkeypatch.setattr(P, "_note_rolled_back_intent", lambda ctx: None)
        monkeypatch.setattr("modules.list_settings.value", lambda _l, _k, d=None: d)
        ctx = _ctx()
        ctx.rendered_commands = {IP: list(pushed)}
        ctx.push_results = {IP: {"ok": True, "output": ""}}
        _capture_failure_state(ctx)
        _stage_rollback(ctx)
        return ctx.rollback_outcome[IP], state["sent"]

    def test_a_displaced_access_group_the_device_did_not_take_back_is_named(self, monkeypatch):
        pushed = ["interface GigabitEthernet2", " ip access-group B in", "exit"]
        after_push = self.PRE.replace(" ip access-group A in", " ip access-group B in")
        after_undo = self.PRE.replace(" ip access-group A in\n", "")
        out, sent = self._run(monkeypatch, pushed, after_push, after_undo)
        assert " ip access-group A in" in sent and " no ip access-group B in" not in sent, sent
        assert out["state"] == "incomplete", out
        assert " ip access-group A in" in out["remaining"], out
        assert "`ip access-group A in` under `interface GigabitEthernet2` was held before the " \
               "change and is not on the device after the rollback" in out["detail"], out

    def test_a_displaced_access_group_the_undo_put_back_reads_restored(self, monkeypatch):
        """C4516: the undo sends the held group back, which replaces the pushed one."""
        pushed = ["interface GigabitEthernet2", " ip access-group B in", "exit"]
        after_push = self.PRE.replace(" ip access-group A in", " ip access-group B in")
        out, sent = self._run(monkeypatch, pushed, after_push, self.PRE)
        assert sent == ["interface GigabitEthernet2", " ip access-group A in", "exit"], sent
        assert out["state"] == "restored", out

    def test_a_displaced_value_the_undo_put_back_reads_restored(self, monkeypatch):
        pushed = ["interface GigabitEthernet2", " ip ospf cost 20", "exit"]
        after_push = self.PRE.replace(" ip ospf cost 10", " ip ospf cost 20")
        out, sent = self._run(monkeypatch, pushed, after_push, self.PRE)
        assert " ip ospf cost 10" in sent
        assert out["state"] == "restored", out


class TestTheLostLinesAreTheTouchedFamiliesOnly:
    """C2216's read-back counts a held line lost only under a pushed line's headers and in its
    family (`deploy._family`), so a value the device rewrites itself is never called lost."""

    def test_a_line_of_another_family_that_moved_is_not_lost(self):
        from modules.nsot.deploy import lost_between

        pre = "ntp clock-period 17179861\nntp server 192.0.2.5\n"
        post = "ntp clock-period 17179870\nntp server 192.0.2.5\n"
        assert lost_between(pre, post, ["ntp server 192.0.2.6"]) == []

    def test_a_held_line_of_the_pushed_family_gone_is_lost(self):
        from modules.nsot.deploy import lost_between

        pre = "line vty 0 4\n exec-timeout 5 0\n transport input ssh\n"
        post = "line vty 0 4\n transport input ssh\n"
        assert lost_between(pre, post, ["line vty 0 4", " exec-timeout 10 0", "exit"]) == [
            (("line vty 0 4",), " exec-timeout 5 0")]

    def test_an_ipv6_traffic_filter_displaced_is_lost(self):
        from modules.nsot.deploy import lost_between

        pre = "interface GigabitEthernet2\n ipv6 address 2001:db8::1/64\n ipv6 traffic-filter V6A in\n"
        post = "interface GigabitEthernet2\n ipv6 address 2001:db8::1/64\n"
        pushed = ["interface GigabitEthernet2", " ipv6 traffic-filter V6B in", "exit"]
        assert [ln.strip() for _c, ln in lost_between(pre, post, pushed)] == [
            "ipv6 traffic-filter V6A in"]
