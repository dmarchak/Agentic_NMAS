"""C4356: a deploy that takes down the path Mercury manages a device on is refused at its
preview, by one guard (`blast_radius.management_path_refusals`), before anything is confirmed.

Measured on the host (2026-11-28): asked "Shut Loopback0 on <router>", the assistant proposed an
intent edit (`interfaces.Loopback0.shutdown` true) and the intent deploy, and Mercury's own
preview of each step passed (program `interface Loopback0`, ` shutdown`, `exit`), though
Loopback0 held the device's management address, the inventory's, the one Mercury reaches it on.
The blast radius said nothing: the device stays joined to Mercury's subnet through its other
interfaces in committed intent, so a shut loopback cuts no LINK; what it cuts is the ADDRESS.
CLAUDE.md: "A change to the path the tool reaches a device on needs a repair route independent
of that path."

The guard reads the interface holding the management address from the captured configuration
the confirm is bound to (`removal.management_path`, THE reading Mode B, the heal and command
plans share) and refuses a program that shuts it, removes or replaces that address, or removes
or resets the interface. A shutdown whose blast radius cuts Mercury's path to ANOTHER device is
not this guard's: every caller keeps what it did before (C2243, 2026-11-01): a person's Deploy
goes ahead with the cut said in Expected effects and the repair route named in the stated
reason, and the plan engine's intent deploy refuses it, as the heal does.

One guard, its callers: THE deploy plan (`routes.deploy.plan_devices`: the device page's
Deploy…, the batch preview, the plan engine's `intent-deploy` step, the heal's plan), THE apply
(`routes.deploy.apply_batch`, which recomputes the program), the restore's preview
(`routes.golden.restore_plan`) and its apply (`routes.deploy.run_targets`).
"""

import os

import pytest
import yaml

from modules.nsot import blast_radius
from tests import deploy_core
from tests.test_committed_before_p1 import DEVICES, FIX, host  # noqa: F401 (the fixture)
from tests.test_expected_effects_plan import MERCURY, R5

V4 = "192.0.2.32"
V6 = "2001:db8:5::32"

#: A router's capture: its management address on Loopback0 (IPv4 and IPv6), a routed port and
#: an access port.
CAPTURE = (
    "hostname edge1\n"
    "interface Loopback0\n"
    f" ip address {V4} 255.255.255.255\n"
    " ipv6 address 2001:DB8:5::32/128\n"
    "interface GigabitEthernet2\n"
    " ip address 192.0.2.65 255.255.255.252\n"
    " ipv6 address 2001:DB8:6::1/64\n"
    "interface GigabitEthernet5\n"
    " switchport mode access\n"
    " switchport access vlan 10\n"
    "end\n"
)
SHUT_LO0 = ["interface Loopback0", " shutdown", "exit"]


def refusals(commands, mgmt_ip=V4, captured=CAPTURE, device="edge1"):
    return blast_radius.management_path_refusals(device, mgmt_ip, captured, commands)


# ── The guard: what it compares, and both operands ─────────────────────────────────────────

class TestTheManagementInterface:
    @pytest.mark.parametrize("mgmt_ip, held", [(V4, V4), (V6, V6)])
    def test_shutting_the_loopback_holding_the_management_address_is_refused(self, mgmt_ip,
                                                                              held):
        (why,) = refusals(SHUT_LO0, mgmt_ip=mgmt_ip)
        assert why.startswith(f"Loopback0 carries edge1's management address {held}, the "
                              "address Mercury reaches it on"), why
        # Both operands: the address compared, and the captured line that holds it.
        assert f"the captured configuration: interface Loopback0 holds {held}" in why
        assert "the program sends `shutdown` under interface Loopback0" in why
        assert ("so this deploy would cut Mercury's own path to edge1; a change to that path "
                "needs a repair route independent of it") in why

    def test_a_short_name_in_the_program_is_the_same_interface(self):
        assert refusals(["interface Lo0", " shutdown", "exit"])

    @pytest.mark.parametrize("program", [
        ["interface GigabitEthernet5", " shutdown", "exit"],
        ["interface GigabitEthernet2", " shutdown", "exit"],
        ["interface Loopback0", " description mgmt identity", "exit"],
        ["interface Loopback0", " no shutdown", "exit"],
        # The same address stated again, a second IPv4 address and another IPv6 address keep
        # the management address where it is.
        ["interface Loopback0", f" ip address {V4} 255.255.255.255", "exit"],
        ["interface Loopback0", " ip address 192.0.2.33 255.255.255.255 secondary", "exit"],
        ["interface Loopback0", " ipv6 address 2001:DB8:5::99/128", "exit"],
    ])
    def test_a_program_that_keeps_the_management_path_passes(self, program):
        assert refusals(program) == [] and refusals(program, mgmt_ip=V6) == []

    @pytest.mark.parametrize("program, mgmt_ip, words", [
        (["interface Loopback0", " no ip address", "exit"], V4, "`no ip address`"),
        (["interface Loopback0", " ip address 192.0.2.40 255.255.255.255", "exit"], V4,
         "`ip address 192.0.2.40 255.255.255.255`"),
        (["interface Loopback0", " no ipv6 address", "exit"], V6, "`no ipv6 address`"),
        (["interface Loopback0", " no ipv6 address 2001:DB8:5::32/128", "exit"], V6,
         "`no ipv6 address 2001:DB8:5::32/128`"),
        (["no interface Loopback0"], V4, "`no interface Loopback0`"),
        (["default interface Loopback0"], V6, "`default interface Loopback0`"),
    ])
    def test_removing_or_replacing_the_management_address_is_refused(self, program, mgmt_ip,
                                                                     words):
        (why,) = refusals(program, mgmt_ip=mgmt_ip)
        assert words in why and f"management address {mgmt_ip}" in why, why

    def test_the_other_familys_address_is_not_the_management_one(self):
        """Removing the IPv6 addresses of an interface managed over IPv4 (and the reverse)
        leaves the management address where it is."""
        assert refusals(["interface Loopback0", " no ipv6 address", "exit"], mgmt_ip=V4) == []
        assert refusals(["interface Loopback0", " no ip address", "exit"], mgmt_ip=V6) == []

    @pytest.mark.parametrize("mgmt_ip, line", [
        (V4, f" standby 1 ip {V4}"), (V4, f" vrrp 7 ip {V4}"),
        (V6, " standby 2 ipv6 2001:DB8:5::32")])
    def test_c4361_a_virtual_address_holding_it_is_the_path(self, mgmt_ip, line):
        """C4361: an HSRP or VRRP group's virtual address is carried by the interface while it
        is the group's active one, so shutting that interface is refused as cutting the path,
        naming the captured line; Mode B's reading (`removal.management_path`) agrees, and an
        interface whose group names another address is not the path."""
        from modules.nsot import removal
        captured = ("interface GigabitEthernet3\n ip address 192.0.2.97 255.255.255.224\n"
                    f"{line}\nend\n")
        (why,) = refusals(["interface GigabitEthernet3", " shutdown", "exit"], mgmt_ip=mgmt_ip,
                          captured=captured)
        assert f"interface GigabitEthernet3 holds {mgmt_ip}" in why, why
        assert "the program sends `shutdown` under interface GigabitEthernet3" in why, why
        assert set(removal.management_path(removal._chains(captured), mgmt_ip)) == {
            "interface GigabitEthernet3"}
        other = captured.replace(line, " standby 1 ip 192.0.2.98")
        assert refusals(["interface GigabitEthernet3", " shutdown", "exit"], mgmt_ip=mgmt_ip,
                        captured=other) == []

    def test_an_interface_addressed_by_dhcp_may_be_the_path_and_is_refused(self):
        """`ip address dhcp`: the lease's address is not in the configuration, so the interface
        may hold the management address (`removal.management_path`, refusing by resemblance)."""
        captured = "interface GigabitEthernet0/0\n ip address dhcp\nend\n"
        (why,) = refusals(["interface GigabitEthernet0/0", " shutdown", "exit"], mgmt_ip=V4,
                          captured=captured)
        assert ("the captured configuration: interface GigabitEthernet0/0 is addressed by "
                "`ip address dhcp`") in why, why


# ── The review's findings (2026-11-28): each shape, red on the first build ──────────────────

#: Dual stack: a static management address beside the other family's dynamic one.
DUAL_V4 = ("interface GigabitEthernet1\n ip address 192.0.2.1 255.255.255.0\n"
           " ipv6 address autoconfig\nend\n")
DUAL_V6 = ("interface GigabitEthernet1\n ipv6 address 2001:DB8:9::1/64\n"
           " ip address dhcp\nend\n")
#: A static management address on Gi1, and Gi2 addressed by DHCP or autoconfiguration.
STATIC_AND_DYNAMIC = ("interface GigabitEthernet1\n ip address 192.0.2.1 255.255.255.0\n"
                      " ipv6 address 2001:DB8:9::1/64\n"
                      "interface GigabitEthernet2\n ip address dhcp\n"
                      "interface GigabitEthernet3\n ipv6 address autoconfig\nend\n")
#: The management address on a sub-interface.
SUBIF = ("interface GigabitEthernet1\n no ip address\n"
         "interface GigabitEthernet1.10\n encapsulation dot1Q 10\n"
         " ip address 192.0.2.1 255.255.255.0\n"
         " ipv6 address 2001:DB8:9::1/64\nend\n")
SHUT_GI2 = ["interface GigabitEthernet2", " shutdown", "exit"]


class TestDualStack:
    """HIGH: the management address's own line is the one judged, never the other family's
    dynamic line beside it."""

    @pytest.mark.parametrize("program", [
        ["interface GigabitEthernet1", " no ip address", "exit"],
        ["interface GigabitEthernet1", " ip address 192.0.2.9 255.255.255.0", "exit"],
    ])
    def test_slaac_beside_an_ipv4_management_address(self, program):
        (why,) = refusals(program, mgmt_ip="192.0.2.1", captured=DUAL_V4)
        assert "interface GigabitEthernet1 holds 192.0.2.1;" in why, why
        assert "autoconfig" not in why

    def test_dhcp_beside_an_ipv6_management_address(self):
        (why,) = refusals(["interface GigabitEthernet1", " no ipv6 address", "exit"],
                          mgmt_ip="2001:db8:9::1", captured=DUAL_V6)
        assert "interface GigabitEthernet1 holds 2001:db8:9::1;" in why, why


class TestDynamicCandidates:
    """MEDIUM 1: a DHCP or autoconfigured interface may hold the address only when no
    interface holds it statically, and only in the address's own family."""

    @pytest.mark.parametrize("mgmt_ip", ["192.0.2.1", "2001:db8:9::1"])
    @pytest.mark.parametrize("iface", ["GigabitEthernet2", "GigabitEthernet3"])
    def test_a_dynamic_port_beside_the_static_holder_passes(self, mgmt_ip, iface):
        assert refusals([f"interface {iface}", " shutdown", "exit"], mgmt_ip=mgmt_ip,
                        captured=STATIC_AND_DYNAMIC) == []

    def test_the_other_familys_dynamic_port_is_not_a_candidate(self):
        v6_dhcp = "interface GigabitEthernet2\n ipv6 address dhcp\nend\n"
        v4_dhcp = "interface GigabitEthernet2\n ip address dhcp\nend\n"
        assert refusals(SHUT_GI2, mgmt_ip="192.0.2.1", captured=v6_dhcp) == []
        assert refusals(SHUT_GI2, mgmt_ip="2001:db8:9::1", captured=v4_dhcp) == []

    def test_with_no_static_holder_the_dynamic_port_of_the_family_is_refused(self):
        v4_dhcp = "interface GigabitEthernet2\n ip address dhcp\nend\n"
        v6_auto = "interface GigabitEthernet2\n ipv6 address autoconfig\nend\n"
        assert refusals(SHUT_GI2, mgmt_ip="192.0.2.1", captured=v4_dhcp)
        assert refusals(SHUT_GI2, mgmt_ip="2001:db8:9::1", captured=v6_auto)


class TestMoreShapes:
    """MEDIUM 2: lines that cut the address without `shutdown` or an address line."""

    @pytest.mark.parametrize("mgmt_ip", [V4, V6])
    @pytest.mark.parametrize("line", [" vrf forwarding OOB", " ip vrf forwarding OOB",
                                      " no vrf forwarding", " switchport"])
    def test_a_vrf_move_or_a_switchport_is_refused(self, mgmt_ip, line):
        (why,) = refusals(["interface Loopback0", line, "exit"], mgmt_ip=mgmt_ip)
        assert f"`{line.strip()}`" in why, why

    @pytest.mark.parametrize("mgmt_ip, line", [(V4, " ip unnumbered GigabitEthernet2"),
                                               (V6, " ipv6 unnumbered GigabitEthernet2")])
    def test_unnumbered_is_refused(self, mgmt_ip, line):
        assert refusals(["interface Loopback0", line, "exit"], mgmt_ip=mgmt_ip)

    @pytest.mark.parametrize("mgmt_ip", ["192.0.2.1", "2001:db8:9::1"])
    def test_the_parent_of_the_sub_interface_holding_it_shut_is_refused(self, mgmt_ip):
        (why,) = refusals(["interface GigabitEthernet1", " shutdown", "exit"],
                          mgmt_ip=mgmt_ip, captured=SUBIF)
        assert why.startswith(f"GigabitEthernet1.10 carries edge1's management address "
                              f"{mgmt_ip}"), why
        assert "its parent GigabitEthernet1" in why

    def test_a_changed_encapsulation_on_the_sub_interface_is_refused(self):
        (why,) = refusals(["interface GigabitEthernet1.10", " encapsulation dot1Q 20", "exit"],
                          mgmt_ip="192.0.2.1", captured=SUBIF)
        assert "`encapsulation dot1Q 20`" in why, why

    def test_another_sub_interfaces_parent_is_not_judged(self):
        assert refusals(["interface GigabitEthernet2", " shutdown", "exit"],
                        mgmt_ip="192.0.2.1", captured=SUBIF) == []


class TestAnUnreadableAddress:
    """MEDIUM 3: an address with its length is the address; one that does not read refuses
    a change to any interface's state or address, saying so."""

    def test_an_address_with_its_length_is_read(self):
        assert refusals(SHUT_LO0, mgmt_ip=f"{V4}/32")
        assert refusals(SHUT_LO0, mgmt_ip=f"{V6}/128")

    @pytest.mark.parametrize("mgmt_ip", ["", "edge1.example.invalid"])
    @pytest.mark.parametrize("program", [
        ["interface GigabitEthernet5", " shutdown", "exit"],
        ["interface GigabitEthernet2", " ip address 192.0.2.66 255.255.255.252", "exit"],
        ["interface GigabitEthernet2", " no ipv6 address", "exit"],
    ])
    def test_an_unreadable_address_refuses_an_interface_change(self, mgmt_ip, program):
        (why,) = refusals(program, mgmt_ip=mgmt_ip)
        assert f"edge1's management address could not be read ({mgmt_ip!r}" in why, why
        assert f"`{program[1].strip()}`" in why

    def test_an_unreadable_address_passes_what_changes_no_interface(self):
        assert refusals(["interface GigabitEthernet5", " description access", "exit"],
                        mgmt_ip="") == []
        assert refusals(["logging host 192.0.2.50"], mgmt_ip="") == []


class TestTheSmallShapes:
    """LOW: the `shut` abbreviation and `interface range` headers."""

    def test_shut_is_shutdown(self):
        assert refusals(["interface Loopback0", " shut", "exit"])

    @pytest.mark.parametrize("header", ["interface range Loopback0 - 1",
                                        "interface range GigabitEthernet5, Loopback0"])
    def test_a_range_including_the_management_interface_is_refused(self, header):
        (why,) = refusals([header, " shutdown", "exit"])
        assert why.startswith(f"Loopback0 carries edge1's management address {V4}"), why

    def test_a_range_without_it_passes(self):
        assert refusals(["interface range GigabitEthernet4 - 5", " shutdown", "exit"]) == []

    def test_a_range_that_cannot_be_expanded_is_refused(self):
        (why,) = refusals(["interface range macro uplinks", " shutdown", "exit"])
        assert "cannot be expanded" in why, why


#: R5's shape (tests/test_expected_effects_plan.py): r1's Gi3 the only path to s1, r1 managed
#: on Gi1 (this host's subnet): shutting Gi3 cuts ANOTHER device's path, not r1's own.
R1_CAPTURE = ("hostname r1\ninterface GigabitEthernet1\n ip address 198.51.100.1 "
              "255.255.255.0\ninterface GigabitEthernet3\n ip address 203.0.113.1 "
              "255.255.255.252\nend\n")
SHUT_GI3 = ["interface GigabitEthernet3", " shutdown", "exit"]


class TestAnotherDevicesPath:
    def test_a_known_cut_of_another_device_is_not_this_guards(self):
        """C2243: a cut of another device's path is the plan's Expected effects' and each
        caller's own; the guard judges the interface holding this device's address alone."""
        assert refusals(SHUT_GI3, mgmt_ip="198.51.100.1", captured=R1_CAPTURE,
                        device="r1") == []


# ── The person's Deploy: THE plan, and THE apply ───────────────────────────────────────────

@pytest.fixture
def edge(monkeypatch):
    """THE plan and apply for edge1 (tests/test_deploy_plan_apply_seam.py's stand-in for
    `_artifact_for`): its capture `CAPTURE`, its intent the capture with *intended*'s lines,
    its management address *ip*. The pipeline is stood in: a device it reaches is recorded."""
    import modules.pipeline as P
    import routes.deploy as rd
    from modules.nsot.render_artifact import build_artifact

    state = {"intended": CAPTURE, "ip": V4, "sent": []}

    def _fake(list_name, hostname, cache=None):
        artifact = build_artifact(hostname, state["intended"], "cisco_iosxe",
                                  template_approved=True)
        return (artifact, CAPTURE, {"hostname": hostname, "ip": state["ip"]}), ""

    class _Runner:
        def __init__(self, ctx):
            self.ctx = ctx

        def run(self):
            state["sent"].append(self.ctx)
            self.ctx.final_status = "success"
            return self.ctx

    monkeypatch.setattr(rd, "_artifact_for", _fake)
    monkeypatch.setattr(P, "PipelineRunner", _Runner)
    return state


def _with(capture: str, interface: str, line: str) -> str:
    """*capture* with *line* added under *interface*."""
    head = f"interface {interface}\n"
    return capture.replace(head, head + line + "\n", 1)


class TestThePersonsDeploy:
    @pytest.mark.parametrize("ip", [V4, V6])
    def test_the_plan_of_a_loopback0_shutdown_is_refused_naming_both(self, edge, ip):
        edge.update(intended=_with(CAPTURE, "Loopback0", " shutdown"), ip=ip)
        (d,) = deploy_core.plan({"devices": ["edge1"]})["devices"]
        assert d["commands"] == SHUT_LO0, d.get("commands")
        assert d["deployable"] is False
        assert any(r.startswith(f"Loopback0 carries edge1's management address {ip}")
                   for r in d["blocking_reasons"]), d["blocking_reasons"]

    def test_an_access_port_shutdown_is_planned_as_before(self, edge):
        edge.update(intended=_with(CAPTURE, "GigabitEthernet5", " shutdown"))
        (d,) = deploy_core.plan({"devices": ["edge1"]})["devices"]
        assert d["commands"] == ["interface GigabitEthernet5", " shutdown", "exit"]
        assert not [r for r in d.get("blocking_reasons") or [] if "management" in r]
        assert d["deployable"] is True, d.get("blocking_reasons")

    def test_the_apply_refuses_it_too_and_sends_nothing(self, edge):
        """A confirm that never saw the refused preview (a crafted request carrying the plan's
        own hashes) is refused where THE apply recomputes the program."""
        edge.update(intended=_with(CAPTURE, "Loopback0", " shutdown"))
        # `shutdown` is a line needing a stated reason: given, so the apply reaches the
        # recompute (without it the authorisation refuses first, naming the line).
        why = {"edge1": [{"line": "shutdown", "reason": "the loopback is being retired"}]}
        (d,) = deploy_core.plan({"devices": ["edge1"], "authorise": why})["devices"]
        body = deploy_core.apply({"confirmations": {"edge1": d["capture_hash"]},
                                  "command_hashes": {"edge1": d["command_hash"]},
                                  "authorise": why})
        (r,) = [r for r in body["results"] if r.get("device") == "edge1"]
        assert r["outcome"] == "refused", r
        assert f"Loopback0 carries edge1's management address {V4}" in r["reason"], r
        assert r["reason"].endswith("Nothing was sent."), r["reason"]
        assert edge["sent"] == [], "nothing reached the pipeline"

    def test_a_known_cut_of_another_device_goes_ahead_as_c2243_designed(self, edge,
                                                                         monkeypatch):
        """R5's deliberate shape (C2243, 2026-11-01): r1's Gi3 shut, Mercury's only path to
        s1. THE plan stays deployable with the cut said in Expected effects, and THE apply
        sends it (the shutdown's stated reason names the repair route)."""
        import routes.deploy as rd
        from modules.nsot.render_artifact import build_artifact
        from modules.preview_confirm import expected_part

        monkeypatch.setattr(rd, "_committed_intents_of", lambda list_name: (R5, ""))
        monkeypatch.setattr(blast_radius, "host_networks", lambda: list(MERCURY))
        intended = _with(R1_CAPTURE, "GigabitEthernet3", " shutdown")

        def _fake(list_name, hostname, cache=None):
            artifact = build_artifact(hostname, intended, "cisco_iosxe", template_approved=True)
            return (artifact, R1_CAPTURE, {"hostname": hostname, "ip": "198.51.100.1"}), ""
        monkeypatch.setattr(rd, "_artifact_for", _fake)
        why = {"r1": [{"line": "shutdown", "reason": "repair route: s1's console server"}]}
        (d,) = deploy_core.plan({"devices": ["r1"], "authorise": why})["devices"]
        assert d["commands"] == SHUT_GI3
        assert d["expected_effects"]["reach_lost"]["cut"] == ["s1"]
        assert d["deployable"] is True, d.get("blocking_reasons")
        assert any(w.startswith("Mercury loses its path to s1:")
                   for w in expected_part(d["expected_effects"])["derived"])
        body = deploy_core.apply({"confirmations": {"r1": d["capture_hash"]},
                                  "command_hashes": {"r1": d["command_hash"]},
                                  "authorise": why})
        (r,) = [r for r in body["results"] if r.get("device") == "r1"]
        assert r["outcome"] != "refused", r
        assert len(edge["sent"]) == 1, "the apply reached the pipeline"


# ── The restore: its preview and its apply ask the same guard ───────────────────────────────

class TestTheRestore:
    @pytest.fixture
    def target(self, host, monkeypatch):  # noqa: F811
        """A restore point whose stored configuration shuts edge1's Loopback0, the interface
        its captured configuration gives the management address (`build_targets` stood in)."""
        from modules.nsot.deploy import RestoreTarget

        t = RestoreTarget(device="edge1", platform="cisco_iosxe",
                          target_config=_with(CAPTURE, "Loopback0", " shutdown"),
                          captured=CAPTURE, ref="golden/edge1/x", device_row={"ip": V4})
        monkeypatch.setattr("modules.nsot.restore.build_targets",
                            lambda *a, **k: ([t], []))
        return t

    def test_the_restore_preview_refuses_it_naming_both(self, target):
        from routes.golden import restore_plan
        (d,) = restore_plan("Lab", target.ref, ["edge1"])["devices"]
        assert d["commands"] == SHUT_LO0, d.get("commands")
        assert d["deployable"] is False
        assert any(r.startswith(f"Loopback0 carries edge1's management address {V4}")
                   for r in d["blocking_reasons"]), d["blocking_reasons"]

    def test_the_restore_apply_refuses_it_too(self, target, monkeypatch):
        import routes.deploy as rd
        from modules.nsot.deploy import command_fingerprint
        reached = []
        monkeypatch.setattr(rd, "_deploy_one", lambda *a, **k: reached.append(a) or {})
        why = {"edge1": [{"line": "shutdown", "reason": "the loopback is being retired"}]}
        report = rd.run_targets("Lab", [target], {
            "confirmations": {"edge1": rd._capture_hash(CAPTURE)},
            "command_hashes": {"edge1": command_fingerprint(SHUT_LO0, why["edge1"])},
            "authorise": why}, actor="person@example.invalid", actor_kind="person")
        (r,) = [r for r in report["results"] if r.get("device") == "edge1"]
        assert r["outcome"] == "refused", r
        assert f"Loopback0 carries edge1's management address {V4}" in r["reason"], r
        assert r["reason"].endswith("Nothing was sent."), r["reason"]
        assert reached == [], "nothing reached the pipeline"


# ── The plan engine's intent deploy: the same guard, through THE plan ──────────────────────

def _loopback0_v4() -> str:
    """r2's Loopback0 IPv4 address as its committed intent holds it (the fixture's file)."""
    with open(os.path.join(FIX, "r2.yml"), encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    (lo,) = [i for i in doc["interfaces"] if i["name"] == "Loopback0"]
    return lo["ipv4"].split()[0]


def _shut(interface, device="r2"):
    return {"steps": [
        {"operation": "intent-edit", "params": {"device": device, "changes": [
            {"path": f"interfaces.{interface}.shutdown", "before": False, "after": True}]}},
        {"operation": "intent-deploy", "params": {"device": device}}]}


@pytest.fixture
def known(host, monkeypatch):  # noqa: F811
    """The host's r2 and s1, this host on r2's GigabitEthernet1 subnet, so the blast radius is
    known (in the suite's namespace this host has no address on any device's subnet)."""
    monkeypatch.setattr(blast_radius, "host_networks", lambda: ["192.0.2.0/24"])
    return host


class TestThePlanEngine:
    def test_the_premise_with_no_management_address_on_loopback0_it_previews(self, known):
        """C4356's measured state: the blast radius says nothing for a shut loopback, so with
        the management address elsewhere the plan previews."""
        from modules import plan_engine as E
        got = E.preview("Lab", E.CHANGE, _shut("Loopback0"))
        assert got["ok"], got["refused"]

    @pytest.mark.parametrize("ip", ["v4", "2001:db8:1::12"])
    def test_the_intent_deploy_of_a_loopback0_shutdown_is_refused(self, known, monkeypatch,
                                                                   ip):
        from modules import plan_engine as E
        ip = _loopback0_v4() if ip == "v4" else ip
        monkeypatch.setitem(DEVICES["r2"], "ip", ip)
        got = E.preview("Lab", E.CHANGE, _shut("Loopback0"))
        assert not got["ok"] and got["hash"] == "", got
        deploy = [s for s in got["steps"] if s["kind"] == "intent-deploy"]
        (step,) = deploy
        assert step["refused"].startswith("the deploy's plan refuses it: Loopback0 carries r2's "
                                          f"management address {ip}, the address Mercury "
                                          "reaches it on"), step["refused"]
        assert f"interface Loopback0 holds {ip}" in step["refused"]

    def test_an_access_port_shutdown_still_previews(self, known):
        from modules import plan_engine as E
        got = E.preview("Lab", E.CHANGE, _shut("GigabitEthernet1/0", device="s1"))
        assert got["ok"], got["refused"]

    def test_a_known_cut_stays_refused_by_the_plan_engine(self, known):
        """r2's GigabitEthernet1 (this host's subnet; not the interface holding r2's
        management address, so the guard passes it) shut: the blast radius cuts r2, and the
        plan engine refuses a known cut as it did before C4356."""
        from modules import plan_engine as E
        got = E.preview("Lab", E.CHANGE, _shut("GigabitEthernet1"))
        assert not got["ok"], got
        (step,) = [s for s in got["steps"] if s["kind"] == "intent-deploy"]
        assert step["refused"] == ("the deploy would cut Mercury's path (r2), and a change to "
                                   "that path needs a repair route independent of it"), step
