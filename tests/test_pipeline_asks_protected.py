"""B, the protected set, asked by the Cisco deploy pipeline (C2782): every deploy, restore, batch
apply and heal runs `pipeline`'s stage 5, which asks `protected.program_refusal` of each device's
program against the run's own pre-change read (`pipeline._protected_refusals`) before stage 6
sends anything.

- **What changes a protected object:** a line the program sends under a protected interface's
  or VLAN's section that running's section does not hold (an IPv6 address beside an IPv4 one),
  the section's header by another name for the same interface, entering a protected section
  running lacks, and a top-level ``no``/``default`` naming one. What does not: another
  interface's section, a line running's section already holds, a default the image prints, and
  a program's ``exit`` lines. A device the set does not hold refuses.
- **Stage 5:** a refused program stops the run at ``config_diff``, a stage before the send, with
  nothing sent and no planned window declared; a network whose devices are not NetBox's asks
  and refuses nothing; a set that cannot be read refuses every device with a program, naming
  why.

The running configurations are the fleet's captures (tests/fixtures/configs/fleet/: r2, a
C8000v; s3, a switch holding ``interface Vlan100``).
"""
import os

import pytest

from modules import pipeline as P
from modules import protected
from modules.nsot import receipts
from modules.pipeline import PipelineStageError

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHY = "it holds r2's primary IPv4 address"
R2 = {"interfaces": {"GigabitEthernet1": WHY}, "vlans": {}}
S3 = {"interfaces": {}, "vlans": {"100": "VLAN 100 is tagged mercury-protected"}}
IP = "192.0.2.12"


def _capture(name: str) -> str:
    with open(os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", f"{name}.cfg"),
              encoding="utf-8") as fh:
        return fh.read()


def refusal(program, objects=R2, device="r2", running=None):
    return protected.program_refusal(device, program,
                                     _capture(device) if running is None else running, objects)


def _gi1(old: str, new: str) -> str:
    """r2's capture with one line of its GigabitEthernet1 section changed."""
    text = _capture("r2")
    head = text.index("interface GigabitEthernet1\n")
    at = text.index(old, head)
    return text[:at] + new + text[at + len(old):]


def _gi1_line(prefix: str) -> str:
    """The line of r2's captured GigabitEthernet1 section starting *prefix*, as captured."""
    text = _capture("r2")
    section = text[text.index("interface GigabitEthernet1\n"):].split("\n!", 1)[0]
    line = next(x for x in section.splitlines() if x.startswith(prefix))
    return line


class TestWhatChangesAProtectedObject:
    def test_another_interface_s_section_is_not_refused(self):
        assert refusal(["interface GigabitEthernet2", " description moved", "exit"]) == ""

    def test_a_new_line_in_the_protected_interface_is_refused_naming_it_and_why(self):
        got = refusal(["interface GigabitEthernet1", " description changed", "exit"])
        assert got.startswith("r2's program changes a protected object"), got
        assert f"interface GigabitEthernet1 ({WHY}): the program sends 'description changed'" \
            in got and got.endswith("Nothing is sent")

    @pytest.mark.parametrize("prefix", [" ip address ", " ipv6 address "], ids=["ipv4", "ipv6"])
    def test_a_line_running_already_holds_there_changes_nothing(self, prefix):
        line = _gi1_line(prefix)
        assert refusal(["interface GigabitEthernet1", line, "exit"]) == ""

    @pytest.mark.parametrize("line", [" ip address 192.0.2.16 255.255.255.0",
                                      " ipv6 address 2001:DB8::99/64"], ids=["ipv4", "ipv6"])
    def test_a_new_address_there_is_refused(self, line):
        assert line.strip() in refusal(["interface GigabitEthernet1", line, "exit"])

    def test_a_default_running_prints_is_matched_as_printed(self):
        """The C8000v prints ` no mop enabled`, so the line is running's own: nothing moves."""
        assert refusal(["interface GigabitEthernet1", " no mop enabled", "exit"]) == ""

    @pytest.mark.parametrize("held, sent", [(" no mop enabled\n", " mop enabled\n"),
                                            (" negotiation auto\n", " shutdown\n")],
                             ids=["printed", "hidden"])
    def test_a_default_sent_over_running_s_setting_is_refused(self, held, sent):
        """The independent review's case (C2782): a merge sends a default only where running
        lacks it, so ` no mop enabled` over ` mop enabled` and ` no shutdown` over ` shutdown`
        each change the protected interface, defaults or not."""
        running = _gi1(held, sent if held.startswith(" no mop") else held + sent)
        line = "no mop enabled" if held.startswith(" no mop") else "no shutdown"
        got = refusal(["interface GigabitEthernet1", f" {line}", "exit"], running=running)
        assert f"the program sends {line!r}" in got, got

    def test_a_line_under_other_parents_is_not_running_s(self):
        """Running's GigabitEthernet1 holds ` ipv6 address 2001:DB8::2/64` directly; the same
        text under a service instance it lacks is a new line there."""
        program = ["interface GigabitEthernet1", " service instance 10 ethernet",
                   "  ipv6 address 2001:DB8::2/64", "exit", "exit"]
        assert "the program sends 'ipv6 address 2001:DB8::2/64'" in refusal(program)

    def test_running_unread_refuses_what_touches_a_protected_section(self):
        got = refusal(["interface GigabitEthernet1", " negotiation auto", "exit"], running="")
        assert "running was not read" in got
        assert refusal(["interface GigabitEthernet2", " description x", "exit"],
                       running="") == ""

    @pytest.mark.parametrize("line", ["interface range GigabitEthernet1 - 2",
                                      "default interface range GigabitEthernet1 - 2"])
    def test_an_interface_range_is_refused_on_a_device_with_protected_interfaces(self, line):
        assert "is an interface range" in refusal([line, " shutdown", "exit"]
                                                  if line.startswith("interface") else [line])
        assert refusal([line], objects=S3) == "", "no protected interface on it"

    def test_the_same_interface_by_its_short_name_is_refused(self):
        assert "interface GigabitEthernet1" in refusal(["interface Gi1", " shutdown", "exit"])

    @pytest.mark.parametrize("line", ["no interface GigabitEthernet1",
                                      "default interface GigabitEthernet1"])
    def test_a_top_level_negation_naming_it_is_refused(self, line):
        assert f"the program sends {line!r}" in refusal([line])

    def test_a_device_the_set_does_not_hold_is_refused_by_held_on(self):
        on = protected.held_on({"state": "ok", "source": "the export", "objects": {"r1": R2}},
                               "r2")
        assert on["state"] == "refused"
        assert on["words"].startswith("r2 is not among the protected set's devices (the "
                                      "export)")

    def test_a_device_with_nothing_protected_is_not_refused(self):
        assert refusal(["interface GigabitEthernet1", " shutdown", "exit"],
                       objects={"interfaces": {}, "vlans": {}}) == ""


class TestAProtectedVlan:
    def test_its_vlan_interface_changing_is_refused(self):
        got = refusal(["interface Vlan100", " ip ospf priority 1", "exit"], S3, "s3")
        assert "interface Vlan100 (VLAN 100 is tagged mercury-protected)" in got

    def test_its_stanza_running_lacks_is_refused_as_entered(self):
        got = refusal(["vlan 100", " name CORE", "exit"], S3, "s3")
        assert ("vlan 100 (VLAN 100 is tagged mercury-protected) is not in what was read of "
                "running") in got

    def test_a_range_removing_it_is_refused(self):
        assert "'no vlan 99-100'" in refusal(["no vlan 99-100"], S3, "s3")

    def test_its_vlan_configuration_is_refused(self):
        got = refusal(["vlan configuration 99-100", " device-tracking", "exit"], S3, "s3")
        assert "vlan 100 (VLAN 100 is tagged mercury-protected)" in got

    def test_another_vlan_is_not_refused(self):
        assert refusal(["vlan 30", " name USERS", "exit"], S3, "s3") == ""
        assert refusal(["interface Vlan99", " description x", "exit"], S3, "s3") == ""


class TestOneReadingPerBatch:
    """The independent review's scale finding (C2782): a batch runs one pipeline per device,
    and each asked for the set, a whole NetBox read when no export is committed. Inside
    `read_once` every thread's ask is the block's one reading; outside it, each ask reads."""

    def test_a_block_reads_once_for_every_thread_and_outside_it_each_ask_reads(
            self, monkeypatch):
        import threading
        reads = []
        monkeypatch.setattr(protected, "_for_network",
                            lambda network: reads.append(network) or {"state": "none"})
        with protected.read_once("Lab"):
            protected.for_network("Lab")
            worker = threading.Thread(target=protected.for_network, args=("Lab",))
            worker.start()
            worker.join(5)
            protected.for_network("Branch")
        assert reads == ["Lab", "Branch"]
        protected.for_network("Lab")
        assert reads == ["Lab", "Branch", "Lab"]

    def test_the_answer_held_is_a_copy_the_asker_cannot_change(self, monkeypatch):
        monkeypatch.setattr(protected, "_for_network",
                            lambda network: {"state": "ok", "objects": {"r2": {}}})
        with protected.read_once("Lab"):
            protected.for_network("Lab")["objects"]["r2"]["interfaces"] = {"Gi1": "planted"}
            assert protected.for_network("Lab")["objects"] == {"r2": {}}


# --------------------------------------------------------------------------- stage 5

def _pset(monkeypatch, **got):
    pset = {"state": "ok", "source": "the committed NSOT export 0123456789ab",
            "objects": {"r2": R2}, "error": ""}
    pset.update(got)
    seen = []
    monkeypatch.setattr("modules.protected.for_network",
                        lambda network: seen.append(network) or pset)
    return seen


def _ctx(program):
    from tests.test_pipeline import _ctx as base
    ctx = base(list_name="Lab", device_ips=[IP],
               selected_devices=[{"ip": IP, "hostname": "r2", "platform": "cisco_xe"}])
    ctx.rendered_commands = {IP: program}
    ctx.pre_snapshots = {IP: {"running_config": _capture("r2")}}
    return ctx


TOUCHES = ["interface GigabitEthernet1", " description changed", "exit"]
ELSEWHERE = ["interface GigabitEthernet2", " description moved", "exit"]


class TestStageFive:
    def test_a_program_changing_a_protected_object_stops_the_stage_before_any_window(
            self, monkeypatch):
        seen, windows = _pset(monkeypatch), []
        monkeypatch.setattr(P, "_declare_link_windows", lambda ctx, ordered: windows.append(1))
        with pytest.raises(PipelineStageError) as err:
            P._stage_config_diff(_ctx(TOUCHES))
        assert seen == ["Lab"] and windows == []
        assert str(err.value).startswith("Protected objects: 1 device(s) refused:\nr2: r2's "
                                         "program changes a protected object")
        assert str(err.value).endswith("(the committed NSOT export 0123456789ab)")

    def test_a_program_elsewhere_passes_on_to_the_windows(self, monkeypatch):
        seen, windows = _pset(monkeypatch), []
        monkeypatch.setattr(P, "_declare_link_windows", lambda ctx, ordered: windows.append(1))
        P._stage_config_diff(_ctx(ELSEWHERE))
        assert seen == ["Lab"] and windows == [1]

    def test_a_network_without_netbox_devices_refuses_nothing(self, monkeypatch):
        seen = _pset(monkeypatch, state="none", objects={},
                     source="Lab's devices come from 'local', not NetBox")
        monkeypatch.setattr(P, "_declare_link_windows", lambda ctx, ordered: None)
        P._stage_config_diff(_ctx(TOUCHES))
        assert seen == ["Lab"]

    def test_a_set_that_cannot_be_read_refuses_naming_why(self, monkeypatch):
        _pset(monkeypatch, state="unreadable", objects={}, error="NetBox answered 503")
        monkeypatch.setattr(P, "_declare_link_windows", lambda ctx, ordered: None)
        with pytest.raises(PipelineStageError) as err:
            P._stage_config_diff(_ctx(ELSEWHERE))
        assert "r2: the protected set could not be read (NetBox answered 503)" in str(err.value)

    def test_the_whole_run_sends_nothing_and_reads_as_not_sent(self, monkeypatch):
        """The runner with the real stage 5: the transport is never reached, the run stops at
        config_diff, and a result stopped there is not sent (`receipts.was_sent`)."""
        _pset(monkeypatch)
        sent = []
        monkeypatch.setattr(P, "_push_config", lambda dev, cmds, pool, lock: sent.append(cmds))
        monkeypatch.setattr(P, "_push_via_netmiko",
                            lambda dev, cmds, pool, lock: sent.append(cmds))
        ctx = _ctx(TOUCHES)

        def keep(_ctx):
            return None
        for name in ("_stage_netbox_query", "_stage_template_render", "_stage_ci_gate",
                     "_stage_pre_snapshot", "_stage_post_snapshot", "_stage_verify",
                     "_stage_save_startup", "_stage_save_golden", "_stage_audit_log"):
            monkeypatch.setattr(P, name, keep)
        result = P.PipelineRunner(ctx).run()
        assert sent == [] and result.final_status == "failed"
        assert result.stages_failed == ["config_diff"]
        assert not receipts.was_sent({"commands": TOUCHES, "stage": "config_diff"})
