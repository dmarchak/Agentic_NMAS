"""Mode B's computation (7.3 step 2), on the REAL fleet configs.

The acceptance case is r2 as the operator left it (C70's residue): intent
lacks ` load-interval 30` under GigabitEthernet2, so every capture departs
from intent and no baseline can be earned (C184, recorded in 17239ae).
"""

import os
import re

import pytest

from modules.nsot import removal as RM
from tests.test_intent_match import _broken

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLEET = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")


def _cfg(name):
    return open(os.path.join(FLEET, f"{name}.cfg"), encoding="utf-8").read()


R2 = _cfg("r2")
R2_BROKEN = _broken(R2)
R3 = _cfg("r3")


def _unit(chain, line):
    return {"chain": list(chain), "line": line}


def _measure(monkeypatch, result="exact", keys=None, dialect="cisco_iosxe"):
    rows = {k: {"result": result, "device": "probe", "at": "2026-09-28T00:00:00Z",
                "detail": "" if result == "exact" else "also removed: x"}
            for k in (keys or [s.key for s in RM.SHAPES])}
    monkeypatch.setattr(RM, "measured", lambda: {"state": "ok", "by_dialect": {dialect: rows}})


@pytest.fixture(autouse=True)
def every_shape_measured_exact(request, monkeypatch):
    """Most tests are about the computation, so every shape reads measured
    and exact unless a test is about the measurement gate itself."""
    if not request.node.get_closest_marker("real_measurements"):
        _measure(monkeypatch)


def program(running, units, mgmt_ip="10.255.1.12", dialect="cisco_iosxe"):
    return RM.removal_program(running, units, mgmt_ip=mgmt_ip, dialect=dialect)


class TestTheAcceptanceCase:
    def test_the_one_candidate_is_the_line_the_host_carries(self):
        cands = RM.candidates(R2, R2_BROKEN)
        assert [(c["chain"], c["line"], c["kind"]) for c in cands] == [
            (["interface GigabitEthernet2"], " load-interval 30", "leaf")]

    def test_its_program_is_the_verbatim_negation_in_its_stanza(self):
        out = program(R2_BROKEN, [_unit(["interface GigabitEthernet2"],
                                                   " load-interval 30")],
                                 mgmt_ip="10.255.1.12")
        assert out["commands"] == ["interface GigabitEthernet2", " no load-interval 30", "exit"]
        assert out["refused"] == [] and out["secret_position"] == []

    def test_a_device_at_intent_offers_nothing(self):
        assert RM.candidates(R2, R2) == [], "the control: no residue, no candidate"


class TestShapes:
    def test_a_stanza_the_target_lacks_is_one_unit_removed_by_one_negation(self):
        running = R2 + ("event manager applet NMAS-HEARTBEAT\n"
                        " event timer watchdog time 300\n"
                        " action 1.0 syslog msg \"NMAS-HEARTBEAT\"\n")
        cands = RM.candidates(R2, running)
        (stanza,) = [c for c in cands if c["kind"] == "stanza"]
        assert stanza["line"] == "event manager applet NMAS-HEARTBEAT"
        assert len(stanza["children"]) == 2, "its children are listed, never offered alone"
        assert not [c for c in cands if c["chain"][:1] == [stanza["line"]]]
        out = program(running, [_unit([], stanza["line"])])
        assert out["commands"] == ["no event manager applet NMAS-HEARTBEAT"]

    def test_a_child_selected_with_its_stanza_is_implied(self):
        running = R2 + "event manager applet X\n event timer watchdog time 300\n"
        out = program(running, [
            _unit([], "event manager applet X"),
            _unit(["event manager applet X"], " event timer watchdog time 300")])
        assert out["commands"] == ["no event manager applet X"]

    def test_a_no_line_is_removed_by_its_positive_form(self):
        """The builder's rule. No shape covers `no ip http server` yet, so the
        gated path refuses it until one is measured (the next test)."""
        assert RM.negation_program([_unit([], "no ip http server")]) == ["ip http server"]
        out = program(R2, [_unit([], "no ip http server")])
        assert out["commands"] == [] and "no measured shape" in out["refused"][0]["reason"]

    def test_the_line_is_the_devices_own_never_rebuilt(self):
        running = R2.replace("snmp-server community public RO",
                             "snmp-server community public RO 99", 1)
        out = program(running, [_unit([], "snmp-server community public RO 99")])
        assert out["commands"] == ["no snmp-server community public RO 99"]
        assert out["secret_position"], "a community is a secret position, flagged for a reason"

    def test_a_unit_not_on_the_device_is_refused_and_sends_nothing(self):
        out = program(R2, [_unit(["interface GigabitEthernet2"], " load-interval 30")])
        assert out["commands"] == []
        assert out["refused"][0]["reason"].startswith("not on the device")


class TestRefusals:
    def _why(self, running, chain, line, mgmt_ip="10.255.1.12"):
        out = program(running, [_unit(chain, line)], mgmt_ip=mgmt_ip)
        assert out["commands"] == [], out
        return out["refused"][0]["reason"]

    def test_the_management_interface(self):
        assert "management path" in self._why(R2, ["interface Loopback0"],
                                              " ip address 10.255.1.12 255.255.255.255")
        assert "management path" in self._why(R2, [], "interface Loopback0")

    def test_another_interfaces_line_is_not_the_management_path(self):
        """The control: the refusal is keyed on the address, not on 'interface'."""
        out = program(R2_BROKEN, [_unit(["interface GigabitEthernet2"],
                                                   " load-interval 30")])
        assert out["commands"]

    def test_the_vty_lines_and_ssh(self):
        vty = [(line, chain) for line, chain in RM._chains(R2) if chain[:1] == ("line vty 0",)]
        assert vty, "the fixture has vty children"
        assert "vty" in self._why(R2, ["line vty 0"], vty[0][0])
        assert "line stanza" in self._why(R2, [], "line vty 0")

    def test_a_static_route(self):
        assert "path to the manager" in self._why(
            R2, [], "ip route vrf clab-mgmt 0.0.0.0 0.0.0.0 10.0.0.2")

    def test_an_account(self):
        assert "account" in self._why(R2, [], "username admin privilege 15 password 0 admin")

    def test_a_physical_interface_and_the_hostname(self):
        assert "default interface" in self._why(R2, [], "interface GigabitEthernet2")
        assert "hostname" in self._why(R2, [], "hostname r2")

    def test_a_numbered_access_list_entry(self):
        running = R2 + "access-list 10 permit 192.0.2.1\naccess-list 10 permit 192.0.2.2\n"
        assert "WHOLE numbered access-list" in self._why(running, [], "access-list 10 permit 192.0.2.1")

    def test_a_prefix_list_a_neighbour_uses_names_the_neighbour(self):
        why = self._why(R3, [], "ip prefix-list NO-PRIVATE seq 20 permit 0.0.0.0/0 le 32",
                        mgmt_ip="")
        assert "NO-PRIVATE is still used by" in why and "prefix-list NO-PRIVATE out" in why

    def test_a_vrf_its_interfaces_sit_in(self):
        why = self._why(R3, [], "vrf definition clab-mgmt", mgmt_ip="")
        assert "vrf forwarding clab-mgmt" in why

    def test_an_unreferenced_named_object_is_removable(self):
        """The control for the reference check: the same shape with no user."""
        running = R3 + "ip prefix-list UNUSED seq 5 permit 192.0.2.0/24\n"
        out = program(running, [_unit([], "ip prefix-list UNUSED seq 5 permit "
                                                     "192.0.2.0/24")])
        assert out["commands"] == ["no ip prefix-list UNUSED seq 5 permit 192.0.2.0/24"]


#: This host's addresses as the lab's NMAS host has them (read 2026-10-20 with `ip -br addr`:
#: enp6s19 10.255.0.10 and 2001:db8:255::10, dummy0 10.255.1.10), so the static-route tests
#: never depend on the machine running them.
MANAGER = ["10.255.0.10", "10.255.1.10", "2001:db8:255::10"]
S3 = _cfg("s3")
STALE = "ip route 10.255.1.16 255.255.255.255 10.255.0.32"
#: s3 as it stood at Lab 8 step 4b (C1422): its real capture plus the retired r6's /32, which
#: s3 carried beside its route to the manager.
S3_STALE = S3.replace("ip route 10.255.1.10 255.255.255.255 10.255.0.10\n",
                      "ip route 10.255.1.10 255.255.255.255 10.255.0.10\n" + STALE + "\n")


@pytest.fixture
def manager(monkeypatch):
    monkeypatch.setattr(RM, "host_addresses", lambda: list(MANAGER))


@pytest.mark.real_measurements
@pytest.mark.usefixtures("manager")
class TestAStaticRouteIsTheManagementPathOnlyIfItReachesTheManager:
    """C1422 (C531 part 2): every static route was refused as "may be the path to the manager",
    so s3's /32 to the retired r6 could not leave by Mode B. A route is the manager's path when
    what it REACHES holds this host's address, a default route, or the next hop of such a
    route; never judged by its next hop's subnet (s3's two routes share VLAN 99's)."""

    def _out(self, running, line):
        return program(running, [_unit([], line)], mgmt_ip="10.255.1.23", dialect="cisco_ios")

    def test_the_fixture_holds_both_routes(self):
        assert S3_STALE.count("\nip route ") == S3.count("\nip route ") + 1
        assert "ip route 10.255.1.10 255.255.255.255 10.255.0.10" in S3

    def test_the_stale_route_to_a_retired_device_is_removed(self):
        out = self._out(S3_STALE, STALE)
        assert out["refused"] == [], out["refused"]
        assert out["commands"] == ["no " + STALE]

    def test_the_route_to_the_manager_is_refused_naming_the_address(self):
        why = self._out(S3_STALE, "ip route 10.255.1.10 255.255.255.255 10.255.0.10")
        assert why["commands"] == []
        reason = why["refused"][0]["reason"]
        assert reason.startswith("the management path: ")
        assert "10.255.1.10/32 holds 10.255.1.10, an address of this host" in reason

    def test_a_default_route_of_either_family_is_refused(self):
        why = self._out(S3, "ipv6 route ::/0 2001:DB8:3::13")["refused"][0]["reason"]
        assert "a default route (::/0)" in why
        default = next(line for line in R2.splitlines()
                       if line.startswith("ip route vrf clab-mgmt 0.0.0.0 0.0.0.0 "))
        r2 = self._out(R2, default)
        assert "a default route (0.0.0.0/0)" in r2["refused"][0]["reason"]

    def test_a_wider_route_holding_the_manager_is_refused(self):
        wide = "ip route 10.255.0.0 255.255.0.0 Null0"
        out = self._out(S3 + wide + "\n", wide)
        assert "10.255.0.0/16 holds 10.255.0.10" in out["refused"][0]["reason"]

    def test_a_route_to_the_next_hop_of_the_managers_route_is_refused(self):
        """Recursive: removing it would leave the manager's route unresolved."""
        to_mgr = "ip route 10.255.1.10 255.255.255.255 192.0.2.9"
        to_hop = "ip route 192.0.2.0 255.255.255.0 GigabitEthernet0/1"
        text = S3.replace("ip route 10.255.1.10 255.255.255.255 10.255.0.10\n",
                          to_mgr + "\n" + to_hop + "\n")
        reason = self._out(text, to_hop)["refused"][0]["reason"]
        assert "192.0.2.0/24 holds 192.0.2.9, the next hop of `" + to_mgr + "`" in reason

    def test_a_route_in_a_vrf_holding_the_manager_is_refused(self):
        line = "ip route vrf MGMT 10.255.1.10 255.255.255.255 192.0.2.1"
        assert "holds 10.255.1.10" in self._out(S3 + line + "\n", line)["refused"][0]["reason"]

    def test_ipv6_routes_by_the_same_rule(self):
        to_mgr = "ipv6 route 2001:DB8:255::/64 2001:DB8:3::13"
        other = "ipv6 route 2001:DB8:99::/64 2001:DB8:3::14"
        text = S3 + to_mgr + "\n" + other + "\n"
        assert "holds 2001:db8:255::10" in self._out(text, to_mgr)["refused"][0]["reason"]
        assert self._out(text, other)["commands"] == ["no " + other]

    def test_a_route_line_not_read_as_one_is_refused(self):
        line = "ip route static bfd GigabitEthernet0/1 192.0.2.1"
        reason = self._out(S3 + line + "\n", line)["refused"][0]["reason"]
        assert "not read as one" in reason

    def test_unreadable_host_addresses_refuse_every_static_route(self, monkeypatch):
        def broken():
            raise OSError("no interfaces")
        monkeypatch.setattr(RM, "host_addresses", broken)
        reason = self._out(S3_STALE, STALE)["refused"][0]["reason"]
        assert "this host's addresses could not be read" in reason

    def test_the_plan_offers_the_stale_route_with_a_box_and_the_managers_without(self):
        offered = {c["line"]: c["why_not"] for c in RM.removable(
            S3, S3_STALE, mgmt_ip="10.255.1.23", dialect="cisco_ios")}
        assert offered == {STALE: ""}, offered
        target = S3.replace("ip route 10.255.1.10 255.255.255.255 10.255.0.10\n", "")
        offered = {c["line"]: c["why_not"] for c in RM.removable(
            target, S3_STALE, mgmt_ip="10.255.1.23", dialect="cisco_ios")}
        assert offered[STALE] == ""
        assert offered["ip route 10.255.1.10 255.255.255.255 10.255.0.10"].startswith(
            "the management path: ")


def test_host_addresses_leave_out_loopback_and_link_local(monkeypatch):
    import socket
    from types import SimpleNamespace as NS

    import psutil
    monkeypatch.setattr(psutil, "net_if_addrs", lambda: {
        "lo": [NS(family=socket.AF_INET, address="127.0.0.1"),
               NS(family=socket.AF_INET6, address="::1")],
        "eth0": [NS(family=socket.AF_INET, address="192.0.2.10"),
                 NS(family=socket.AF_INET6, address="2001:db8::10"),
                 NS(family=socket.AF_INET6, address="fe80::1%eth0"),
                 NS(family=getattr(socket, "AF_PACKET", 17), address="aa:bb:cc:dd:ee:ff")]})
    assert RM.host_addresses() == ["192.0.2.10", "2001:db8::10"]


class TestTheFleet:
    def test_every_device_offers_nothing_against_itself(self):
        """Floors: the whole real fleet, and a candidate list that CAN be
        non-empty (the acceptance case) is empty on a device at itself."""
        names = [f[:-4] for f in sorted(os.listdir(FLEET)) if f.endswith(".cfg")]
        assert len(names) >= 9
        for name in names:
            text = _cfg(name)
            assert RM.candidates(text, text) == [], name


class TestOnlyWhatWasMeasured:
    """The operator (2026-09-28): ask the platform rather than reason about
    it, because this is where being wrong destroys configuration."""

    LOAD = [_unit(["interface GigabitEthernet2"], " load-interval 30")]

    @pytest.mark.real_measurements
    def test_the_committed_record_allows_nothing_unmeasured(self):
        rec = RM.measured()
        assert rec["state"] in ("absent", "ok")
        rows = rec["by_dialect"].get("cisco_iosxe") or {}
        if (rows.get("interface.load-interval") or {}).get("result") != "exact":
            out = program(R2_BROKEN, self.LOAD)
            assert out["commands"] == []
            assert ("removing an interface's `load-interval` line has not been measured on "
                    "IOS-XE") in out["refused"][0]["reason"]

    def test_not_measured_on_this_platform_is_refused_naming_the_probe(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        out = program(R2_BROKEN, self.LOAD, dialect="cisco_iosxe")
        assert out["commands"] == []
        assert "has not been measured on IOS-XE" in out["refused"][0]["reason"]

    def test_a_shape_measured_broader_is_refused_with_what_was_measured(self, monkeypatch):
        _measure(monkeypatch, result="broader")
        out = program(R2_BROKEN, self.LOAD)
        why = out["refused"][0]["reason"]
        assert "removes MORE than that line" in why and "also removed: x" in why

    def test_a_line_no_shape_covers_is_refused(self):
        running = R2 + "service tcp-keepalives-in\n"
        out = program(running, [_unit([], "service tcp-keepalives-in")])
        assert out["commands"] == []
        assert out["refused"][0]["reason"].startswith("no measured shape covers this line")

    def test_no_platform_is_refused(self):
        out = program(R2_BROKEN, self.LOAD, dialect="")
        assert "platform is not known" in out["refused"][0]["reason"]

    @pytest.mark.real_measurements
    def test_an_unreadable_record_allows_nothing(self, tmp_path, monkeypatch):
        bad = tmp_path / "m.json"
        bad.write_text("{not json")
        monkeypatch.setattr(RM, "MEASURED_FILE", str(bad))
        assert RM.measured()["state"] == "unreadable"
        out = program(R2_BROKEN, self.LOAD)
        assert "could not be read" in out["refused"][0]["reason"]

    def test_the_suspected_shapes_are_in_the_table(self):
        """Measured so the record shows WHY they are refused, never assumed."""
        keys = {s.key for s in RM.SHAPES}
        assert {"global.numbered-acl-entry", "bgp.neighbor-remote-as",
                "global.route-map-sequence", "named-acl.entry",
                "global.snmp-server-community"} <= keys



#: s2 as captured (VTP transparent, VLANs 10, 20 and 30, each with ports or an SVI, its trunk
#: allowed 10,20,30) plus a VLAN 40 nothing uses (C1691).
S2 = _cfg("s2")
TRUNK = " switchport trunk allowed vlan 10,20,30\n"
S2_SPARE = S2.replace("vlan 30\n name IPV6\n", "vlan 30\n name IPV6\nvlan 40\n name SPARE\n")


class TestAVlan:
    """C1691: intent's `remove_vlan` reaches a switch as Mode B's removal of the VLAN's stanza.
    A VLAN is removed only where it is the switch's alone (VTP transparent or off) and nothing
    uses it, a trunk carrying it to the next switch included; the one whose SVI carries the
    management address is never removed."""

    def _out(self, running, vid, mgmt_ip="10.255.1.22"):
        return program(running, [_unit([], f"vlan {vid}")], mgmt_ip=mgmt_ip, dialect="cisco_ios")

    def test_the_fixture_holds_the_spare_vlan_and_its_trunk(self):
        assert S2_SPARE.count("\nvlan ") == S2.count("\nvlan ") + 1
        assert S2.count(TRUNK) == 1 and "vtp mode transparent\n" in S2

    def test_a_vlan_nothing_uses_is_removed(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        out = self._out(S2_SPARE, 40)
        assert out["refused"] == [], out["refused"]
        assert out["commands"] == ["no vlan 40"]

    @pytest.mark.parametrize("allowed", [
        "10,20,30,40", "10-40", "all", "except 30", "remove 30"])
    def test_a_trunk_allowed_to_carry_it_is_a_use(self, monkeypatch, allowed):
        """A trunk carries the VLAN to the next switch, whose ports or management may be in it."""
        _measure(monkeypatch, dialect="cisco_ios")
        line = f"switchport trunk allowed vlan {allowed}"
        why = self._out(S2_SPARE.replace(TRUNK, f" {line}\n"), 40)["refused"][0]["reason"]
        assert why == (f"VLAN 40 is still used by: interface GigabitEthernet0/3: {line}. "
                       "Remove or change those first")

    def test_a_vlan_added_to_a_trunk_later_is_a_use(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        running = S2_SPARE.replace(TRUNK, TRUNK + " switchport trunk allowed vlan add 40\n")
        why = self._out(running, 40)["refused"][0]["reason"]
        assert "interface GigabitEthernet0/3: switchport trunk allowed vlan add 40" in why

    def test_a_trunk_with_no_allowed_list_carries_every_vlan(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        why = self._out(S2_SPARE.replace(TRUNK, ""), 40)["refused"][0]["reason"]
        assert why == ("VLAN 40 is still used by: interface GigabitEthernet0/3: switchport "
                       "mode trunk, carrying every VLAN. Remove or change those first")

    @pytest.mark.parametrize("line", [
        " switchport trunk native vlan 40",
        " switchport private-vlan host-association 40 41",
        " switchport private-vlan mapping 30 40,41",
        " switchport vlan mapping 40 50"])
    def test_every_port_line_naming_it_is_a_use(self, monkeypatch, line):
        _measure(monkeypatch, dialect="cisco_ios")
        running = S2_SPARE.replace(" switchport access vlan 10\n",
                                   f" switchport access vlan 10\n{line}\n")
        why = self._out(running, 40)["refused"][0]["reason"]
        assert why == (f"VLAN 40 is still used by: interface GigabitEthernet1/0:{line}. "
                       "Remove or change those first")

    @pytest.mark.parametrize("extra,use", [
        ("monitor session 1 destination remote vlan 40\n",
         "monitor session 1 destination remote vlan 40"),
        ("vlan 50\n private-vlan association 40,41\n",
         "vlan 50: private-vlan association 40,41")])
    def test_an_rspan_session_or_a_primary_vlan_is_a_use(self, monkeypatch, extra, use):
        _measure(monkeypatch, dialect="cisco_ios")
        running = S2_SPARE.replace("lldp run\n", extra + "lldp run\n")
        why = self._out(running, 40)["refused"][0]["reason"]
        assert why == f"VLAN 40 is still used by: {use}. Remove or change those first"

    def test_a_port_naming_another_vlan_is_not_a_use(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        running = S2_SPARE.replace(" switchport access vlan 10\n",
                                   " switchport access vlan 10\n switchport voice vlan 400\n")
        assert self._out(running, 40)["commands"] == ["no vlan 40"]

    def test_a_use_removed_first_is_not_a_use(self):
        running = S2_SPARE.replace("lldp run\n", "interface Vlan40\n no ip address\nlldp run\n")
        chains = RM._chains(running)
        assert RM._vlan_uses(40, chains) == ["interface Vlan40"]
        assert RM._vlan_uses(40, chains, frozenset({("interface Vlan40",)})) == []

    def test_under_vtp_server_mode_it_is_refused(self, monkeypatch):
        """A `no vlan N` under VTP server mode reaches every switch in the domain."""
        _measure(monkeypatch, dialect="cisco_ios")
        # The capture's header says the mode first (C4492: the removal reads it as the rollback
        # does), so a switch in server mode is its header and its line both.
        server = re.sub(r"(VTP Operating Mode\s*:\s*)\S+", r"\g<1>Server",
                        S2_SPARE).replace("vtp mode transparent\n", "vtp mode server\n")
        assert server != S2_SPARE.replace("vtp mode transparent\n", "vtp mode server\n"), \
            "the capture's header said its mode too"
        why = self._out(server, 40)["refused"][0]["reason"]
        assert why == ("VLAN 40 is not this switch's alone: its configuration has no `vtp mode "
                       "transparent` or `vtp mode off`, and under VTP a removal reaches every "
                       "switch in the domain")
        off = S2_SPARE.replace("vtp mode transparent\n", "vtp mode off\n")
        assert self._out(off, 40)["commands"] == ["no vlan 40"]

    @pytest.mark.parametrize("mode, removed", [("Transparent", True), ("Server", False)])
    def test_c4492_the_removal_reads_the_capture_header_as_the_rollback_does(
            self, monkeypatch, mode, removed):
        """C4492: the removal asks where VLANs are kept of the running configuration whole, its
        capture header (`! VTP: VTP Operating Mode : …`) included, the text the rollback asks
        (`deploy.held_vlans`), so a header saying Transparent with no `vtp mode` line, or
        Server over a `vtp mode transparent` line, answers both alike."""
        from modules.nsot import deploy
        _measure(monkeypatch, dialect="cisco_ios")
        body = (S2_SPARE.replace("vtp mode transparent\n", "") if removed else S2_SPARE)
        running = f"! VTP: VTP Operating Mode : {mode}\n" + body
        out = self._out(running, 40)
        assert (deploy.held_vlans(running) is not None) is removed
        if removed:
            assert out["commands"] == ["no vlan 40"] and out["refused"] == [], out
        else:
            assert out["commands"] == [] and "is not this switch's alone" in \
                out["refused"][0]["reason"], out

    def test_an_unnamed_vlan_is_a_line_with_its_own_shape(self, monkeypatch):
        """s2's `vlan 10 ` has no name under it (and the device's trailing space): it is a
        leaf, covered by `global.vlan-unnamed`, and judged by its uses like any VLAN. It is
        offered beside the bare `vlan 10` intent holds, its own instance (C4486)."""
        running = S2_SPARE.replace("vlan 40\n name SPARE\n", "vlan 40 \n")
        unit = next(c for c in RM.candidates(S2, running) if c["line"].strip() == "vlan 40")
        assert unit["kind"] == "leaf"
        assert RM.shape_for([], unit["line"], "leaf").key == "global.vlan-unnamed"
        _measure(monkeypatch, dialect="cisco_ios", keys=["global.vlan-unnamed"])
        assert self._out(running, 40)["commands"] == ["no vlan 40"]
        why = self._out(S2, 10)["refused"][0]["reason"]
        assert why.startswith("VLAN 10 is still used by: interface GigabitEthernet0/3: "
                              "switchport trunk allowed vlan 10,20,30; interface "
                              "GigabitEthernet1/0: switchport access vlan 10; interface Vlan10"), why

    def test_a_vlan_in_use_is_refused_naming_its_access_port_and_its_svi(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        out = self._out(S2, 30)
        assert out["commands"] == []
        why = out["refused"][0]["reason"]
        assert why.startswith("VLAN 30 is still used by: ")
        assert "interface GigabitEthernet1/1: switchport access vlan 30" in why
        assert "interface Vlan30" in why and why.endswith("Remove or change those first")

    def test_a_voice_port_is_a_use(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        running = S2_SPARE.replace(" switchport access vlan 10\n",
                                   " switchport access vlan 10\n switchport voice vlan 40\n")
        why = self._out(running, 40)["refused"][0]["reason"]
        assert why == ("VLAN 40 is still used by: interface GigabitEthernet1/0: switchport "
                       "voice vlan 40. Remove or change those first")

    def test_more_than_three_uses_are_counted(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        running = S2_SPARE.replace(" switchport access vlan 10\n", " switchport access vlan 40\n") \
            .replace(" switchport access vlan 30\n", " switchport access vlan 40\n") \
            .replace(TRUNK, " switchport trunk allowed vlan 40\n") \
            .replace("lldp run\n", "interface Vlan40\n no ip address\nlldp run\n")
        why = self._out(running, 40)["refused"][0]["reason"]
        assert why.endswith(" (and 1 more). Remove or change those first"), why

    @pytest.mark.parametrize("mgmt_ip", ["10.10.10.3", "2001:db8:10::3"])
    def test_the_vlan_whose_svi_carries_the_management_address_is_refused(self, monkeypatch,
                                                                          mgmt_ip):
        _measure(monkeypatch, dialect="cisco_ios")
        out = self._out(S2, 10, mgmt_ip=mgmt_ip)
        assert out["commands"] == []
        assert out["refused"][0]["reason"] == (
            "the management path: interface Vlan10 carries the address the tool reaches this "
            "device on, and removing VLAN 10 takes it down")

    def test_unmeasured_on_the_platform_it_is_refused(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios", keys=["global.ip-route"])
        out = self._out(S2_SPARE, 40)
        assert out["commands"] == []
        assert "has not been measured" in out["refused"][0]["reason"]


S4 = _cfg("s4")


class TestTheCommittedRecord:
    """The first real measurement (s4, cisco_ios, 2026-09-29) is load-bearing:
    what it measured exact is removable on that platform, and on no other."""

    GI01 = "interface GigabitEthernet0/1"

    def _s4_with(self, line):
        return S4.replace(self.GI01 + "\n", f"{self.GI01}\n{line}\n", 1)

    @pytest.mark.real_measurements
    def test_a_measured_shape_is_removable_on_its_platform_and_not_elsewhere(self):
        """A numbered ACL entry in LIST form: exact on cisco_iosxe (r3), the form it
        displays; never measured on cisco_ios, which displays numbered ACLs at the top
        and measured THAT form destructive. (load-interval, then the named-ACL entry,
        were this test's example until each was measured on both platforms.)"""
        acl = "ip access-list standard 97"
        running = S4 + f"{acl}\n 10 permit 192.0.2.1\n 20 permit 192.0.2.2\n"
        unit = [_unit([acl], " 10 permit 192.0.2.1")]
        xe = program(running, unit, mgmt_ip="10.255.1.24", dialect="cisco_iosxe")
        assert xe["commands"] == [acl, " no 10 permit 192.0.2.1", "exit"], xe
        ios = program(running, unit, mgmt_ip="10.255.1.24", dialect="cisco_ios")
        assert ios["commands"] == [] and "not been measured on IOS" in \
            ios["refused"][0]["reason"]

    @pytest.mark.real_measurements
    def test_the_community_removal_c139_needs_is_measured_on_ios(self):
        out = program(S4, [_unit([], next(l for l in S4.splitlines()
                                          if l.startswith("snmp-server community")))],
                      mgmt_ip="10.255.1.24", dialect="cisco_ios")
        assert out["commands"] and out["commands"][0].startswith("no snmp-server community")
        assert out["secret_position"], "still needs a stated reason"

    @pytest.mark.real_measurements
    def test_logging_buffered_is_refused_by_name_citing_s4(self):
        running = S4 + "logging buffered 16001\n"
        out = program(running, [_unit([], "logging buffered 16001")], mgmt_ip="10.255.1.24",
                      dialect="cisco_ios")
        assert out["commands"] == []
        assert "measured on IOS (s4, 2026-09-29)" in out["refused"][0]["reason"]
        assert "logging-buffered" not in {s.key for s in RM.SHAPES}, "retired from the probe"

    @pytest.mark.real_measurements
    def test_of_three_list_entry_shapes_only_the_numbered_acl_is_refused_on_ios(self):
        """Resemblance would have refused all three; measurement refused one."""
        running = S4 + ("access-list 97 permit 192.0.2.1\naccess-list 97 permit 192.0.2.2\n"
                        "ip prefix-list SCRATCH seq 5 permit 192.0.2.0/24\n"
                        "ip access-list extended SCRATCH\n permit ip host 192.0.2.1 any\n"
                        "route-map SCRATCH permit 10\n set metric 10\n")
        acl = program(running, [_unit([], "access-list 97 permit 192.0.2.1")],
                      mgmt_ip="10.255.1.24", dialect="cisco_ios")
        assert acl["commands"] == [] and "measured on IOS, s4" in acl["refused"][0]["reason"]
        ok = program(running, [
            _unit([], "ip prefix-list SCRATCH seq 5 permit 192.0.2.0/24"),
            _unit(["ip access-list extended SCRATCH"], " permit ip host 192.0.2.1 any"),
            _unit([], "route-map SCRATCH permit 10")],
            mgmt_ip="10.255.1.24", dialect="cisco_ios")
        assert ok["refused"] == [], ok["refused"]
        assert ok["commands"] == ["no ip prefix-list SCRATCH seq 5 permit 192.0.2.0/24",
                                  "ip access-list extended SCRATCH",
                                  " no permit ip host 192.0.2.1 any", "exit",
                                  "no route-map SCRATCH permit 10"]

    @pytest.mark.real_measurements
    def test_the_record_holds_only_what_no_did(self):
        import json
        rec = json.load(open(RM.MEASURED_FILE, encoding="utf-8"))
        rows = rec["by_dialect"]["cisco_ios"]
        assert {k for k, v in rows.items() if v["result"] == "exact"} == {
            "interface.load-interval", "interface.description",
            "global.snmp-server-community", "global.logging-host",
            "global.route-map-sequence", "global.event-manager-applet",
            "global.ip-prefix-list-entry", "named-acl.entry",
            # C531 part 1, s1, 2026-10-07 (the operator's run):
            "global.ip-route", "global.ipv6-route", "interface.ipv6-rip-default-originate",
            "interface.shutdown", "interface.ospf-cost",
            # re-measured with the bare negation, s1, 2026-10-07:
            "ospf.max-metric",
            # the IP SLA re-create's delete, s1 (and r2), 2026-10-21 (C1485's tuning sprint):
            "global.ip-sla-operation",
            # C2373 (H11, Lab 10's R3 and V1), s1 (and r2), 2026-11-07, the agent's run under
            # the Phase 7 mode: the OSPF authentication lines and `router ospf`'s `network`.
            "interface.ospf-authentication", "interface.ospf-message-digest-key",
            "ospf.network",
            # C2416 (H22, Lab 10's I5 revised), the IOS switch (and the IOS-XE router), 2026-11-08,
            # the agent's run under the Phase 7 mode: interface dampening.
            "interface.dampening",
            # C1691, the IOS switch under VTP transparent, 2026-12-07, the agent's run under
            # the Phase 7 mode: a VLAN, named and unnamed.
            "global.vlan", "global.vlan-unnamed",
            # C2870, the IOS switch (and the IOS-XE router), 2026-12-12, the agent's run under
            # the Phase 7 mode: an ACL's application on an interface, IPv4 and IPv6, and a
            # named ACL whole.
            "interface.ip-access-group", "interface.ipv6-traffic-filter", "global.named-acl",
            # C1521, the IOS switch, 2027-01-01, the agent's run under the Phase 7 mode:
            # an interface's hold-queue (IOS only; IOS-XE stays unmeasured).
            "interface.hold-queue"}
        for dialect in ("cisco_ios", "cisco_iosxe"):
            for key in ("interface.ospf-authentication", "interface.ospf-message-digest-key",
                        "ospf.network", "interface.dampening", "interface.ip-access-group",
                        "interface.ipv6-traffic-filter", "global.named-acl"):
                assert rec["by_dialect"][dialect][key]["result"] == "exact", (dialect, key)
        # vIOS-L2 rejects the IPv6 forms themselves: a fact about the platform, recorded.
        assert rows["interface.ipv6-ospf-cost"]["result"] == "unsupported"
        assert rows["ospfv3.max-metric"]["result"] == "unsupported"
        # `no <line>` measured DIFFERENT for every form with options; re-measured with the bare
        # `no max-metric router-lsa`: exact on both platforms (r2, s1, 2026-10-07).
        for dialect in ("cisco_ios", "cisco_iosxe"):
            assert rec["by_dialect"][dialect]["ospf.max-metric"]["result"] == "exact"
            assert "ospf.max-metric" not in rec["unmeasured"].get(dialect, {})
        assert rows["global.numbered-acl-entry"]["result"] == "broader"
        assert "access-list 97 permit 192.0.2.2" in rows["global.numbered-acl-entry"]["detail"]
        assert rows["global.logging-buffered"]["result"] == "overrides_default"
        assert all(v["result"] not in ("unmeasured", "failed") for v in rows.values())



class TestADrainsMaxMetricIsRemovedInOneLine:
    """The drain of 2026-10-06 added `max-metric router-lsa external-lsa` to r2's OSPF, and
    taking it back took hand edits. With the bare form measured exact (r2, s1, 2026-10-07),
    Mode B's gated path removes any form with one line."""

    @pytest.mark.real_measurements
    def test_the_gated_program_is_the_bare_negation(self):
        drained = R2.replace("router ospf 1\n", "router ospf 1\n max-metric router-lsa "
                                                "external-lsa on-startup 5\n", 1)
        assert drained != R2, "the fixture holds router ospf 1"
        out = program(drained, [_unit(["router ospf 1"],
                                      " max-metric router-lsa external-lsa on-startup 5")],
                      mgmt_ip="10.255.1.12", dialect="cisco_iosxe")
        assert out["refused"] == [], out["refused"]
        assert out["commands"] == ["router ospf 1", " no max-metric router-lsa", "exit"]


class TestWhyAShapeIsUnmeasured:
    @pytest.mark.real_measurements
    def test_the_refusal_says_why_the_run_could_not_measure_it(self):
        running = R3 + "access-list 97 permit 192.0.2.1\n"
        out = program(running, [_unit([], "access-list 97 permit 192.0.2.1")],
                      mgmt_ip="", dialect="cisco_iosxe")
        why = out["refused"][0]["reason"]
        # The named refusal (IOS measured it destructive) speaks first; the
        # record's reason for IOS-XE is checked at the gate itself.
        assert "WHOLE numbered access-list" in why
        gate = RM._unmeasured([], "access-list 97 permit 192.0.2.1", "leaf", "cisco_iosxe")
        assert "(r3," in gate and "never DISPLAYS this form" in gate

    @pytest.mark.real_measurements
    def test_r2s_residue_shape_is_measured_exact_on_iosxe(self):
        """Mode B's acceptance, unlocked in the record: r2's program is allowed."""
        out = program(R2_BROKEN, [_unit(["interface GigabitEthernet2"], " load-interval 30")],
                      mgmt_ip="10.255.1.12", dialect="cisco_iosxe")
        assert out["commands"] == ["interface GigabitEthernet2", " no load-interval 30", "exit"]
        assert out["refused"] == []


class TestUndoAndReadBack:
    """2b's pure half: a removal is undone by re-adding the device's OWN lines
    from the pre-change snapshot, and a read-back names what did not go."""

    LOAD = [_unit(["interface GigabitEthernet2"], " load-interval 30")]

    def test_the_undo_is_the_removed_line_verbatim_in_its_stanza(self):
        assert RM.restore_program(self.LOAD, R2_BROKEN, R2) == [
            "interface GigabitEthernet2", " load-interval 30", "exit"]

    def test_a_stanza_comes_back_with_every_line_it_held(self):
        before = R2 + 'event manager applet X\n event timer watchdog time 300\n action 1.0 syslog msg "x"\n'
        assert RM.restore_program([_unit([], "event manager applet X")], before, R2) == [
            "event manager applet X", " event timer watchdog time 300",
            ' action 1.0 syslog msg "x"', "exit"]

    def test_only_what_is_missing_now_is_sent(self):
        assert RM.restore_program(self.LOAD, R2_BROKEN, R2_BROKEN) == [], \
            "the removal never took: nothing to put back"

    def test_the_undo_never_sends_a_line_the_snapshot_did_not_hold(self, monkeypatch):
        from modules.nsot import deploy
        monkeypatch.setattr(deploy, "merge_commands",
                            lambda fragment, now: ["interface GigabitEthernet2",
                                                   " load-interval 31", "exit"])
        with pytest.raises(RuntimeError, match="never held"):
            RM.restore_program(self.LOAD, R2_BROKEN, R2)

    def test_the_read_back_names_what_did_not_go(self):
        assert RM.still_present(self.LOAD, R2_BROKEN) == self.LOAD
        assert RM.still_present(self.LOAD, R2) == []


class TestTheCdpRunFlag:
    """r6 carries `cdp run` its effective intent no longer has (the operator,
    2026-09-30): the profile pushed it, then dropped CDP on IOS-XE because the
    line runs nothing there (C254). Its removal is a shape of its own, and,
    like every shape, refused until measured on the platform."""

    # r2's real config carries `cdp run` (r1 to r4 do); intent without it is r6's.
    R6_LIKE = R2
    INTENT = "".join(l for l in R2.splitlines(True) if l.strip() != "cdp run")

    @pytest.mark.real_measurements
    def test_refused_until_measured_naming_the_probe(self, monkeypatch):
        rows = {"interface.load-interval": {"result": "exact", "device": "r2", "at": "x", "detail": ""}}
        monkeypatch.setattr(RM, "measured", lambda: {"state": "ok", "by_dialect": {"cisco_iosxe": rows}})
        cands = RM.candidates(self.INTENT, self.R6_LIKE)
        assert [(c["chain"], c["line"]) for c in cands] == [([], "cdp run")]
        out = program(self.R6_LIKE, [_unit([], "cdp run")])
        assert out["commands"] == []
        assert "a global `cdp run` line has not been measured on IOS-XE" in out["refused"][0]["reason"]

    def test_removable_once_measured_exact(self):
        out = program(self.R6_LIKE, [_unit([], "cdp run")])
        assert out["commands"] == ["no cdp run"], out

    @pytest.mark.real_measurements
    def test_the_committed_record_removes_it_on_ios_xe_and_nowhere_else(self):
        """Staged run 8 (2026-10-01): `global.cdp-run` measured EXACT on r2, so
        the COMMITTED record lets r6 drop the line (C262); IOS was never asked,
        so it is still refused there, naming the probe."""
        rows = RM.measured()["by_dialect"]
        assert rows["cisco_iosxe"]["global.cdp-run"]["result"] == "exact"
        assert rows["cisco_iosxe"]["global.cdp-run"]["device"] == "r2"
        xe = program(self.R6_LIKE, [_unit([], "cdp run")])
        assert xe["commands"] == ["no cdp run"] and not xe["refused"], xe
        ios = program(self.R6_LIKE, [_unit([], "cdp run")], dialect="cisco_ios")
        assert ios["commands"] == []
        assert "a global `cdp run` line has not been measured on IOS" in ios["refused"][0]["reason"]


class TestTheHoldQueue:
    """C1521 (the operator, 2026-10-21): C1485 deploys `hold-queue 256 out` to a switch's port,
    s3's management uplink among them, and Mercury could not take it back: no removal shape
    matched it, so Mode B refused it and the rollback was the console. The shape
    `interface.hold-queue` is refused, naming the probe, until the probe measures it on the
    platform; once measured exact, the removal is `no` plus the line. On s1's REAL capture
    (tests/fixtures/configs/fleet/s1.cfg) with the acceptance test's line under Gi1/1."""

    PORT = "interface GigabitEthernet1/1"
    LINE = " hold-queue 256 out"

    @classmethod
    def _configs(cls):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "configs",
                            "fleet", "s1.cfg")
        with open(path, encoding="utf-8") as fh:
            intent = fh.read()
        at = intent.index(cls.PORT + "\n") + len(cls.PORT) + 1
        return intent, intent[:at] + cls.LINE + "\n" + intent[at:]

    def test_the_line_is_the_one_candidate_and_an_instance_of_the_shape(self):
        intent, running = self._configs()
        cands = RM.candidates(intent, running)
        assert [(c["chain"], c["line"]) for c in cands] == [([self.PORT], self.LINE)]
        assert RM.shape_for([self.PORT], self.LINE, "leaf").key == "interface.hold-queue"
        assert RM.shape_for([self.PORT], " hold-queue 75 in", "leaf").key == \
            "interface.hold-queue"

    @pytest.mark.real_measurements
    def test_refused_until_the_probe_measures_it_naming_the_probe(self):
        # Premise corrected (2027-01-01): the probe measured the shape exact on IOS (the
        # Default network's sandbox switch, 06:54:04 UTC); IOS-XE, never probed for it,
        # still refuses.
        _intent, running = self._configs()
        out = program(running, [_unit([self.PORT], self.LINE)], dialect="cisco_iosxe")
        assert out["commands"] == []
        assert "removing an interface's `hold-queue` line has not been measured on IOS-XE" in \
            out["refused"][0]["reason"]

    @pytest.mark.real_measurements
    def test_the_real_ios_record_removes_it_as_no_plus_the_line(self):
        """C1521: the probe's record (modules/nsot/removal_measured.json, 2027-01-01) says
        `no hold-queue <n> out` removes exactly that line on IOS, so Mode B now sends it."""
        _intent, running = self._configs()
        out = program(running, [_unit([self.PORT], self.LINE)], dialect="cisco_ios")
        assert not out["refused"], out
        assert out["commands"][:2] == [self.PORT, " no hold-queue 256 out"], out

    def test_once_measured_exact_it_is_no_plus_the_line(self, monkeypatch):
        _measure(monkeypatch, dialect="cisco_ios")
        _intent, running = self._configs()
        out = program(running, [_unit([self.PORT], self.LINE)], dialect="cisco_ios")
        assert not out["refused"], out
        assert out["commands"][:2] == [self.PORT, " no hold-queue 256 out"], out


def test_every_shape_is_said_in_words_never_by_its_key():
    """C3506: a refusal names the shape it compared in a person's words (where its line sits
    and the command it starts with), never the shape's key or the probe that measures it."""
    for shape in RM.SHAPES:
        words = RM.shape_words(shape)
        assert shape.key not in words and "_" not in words, (shape.key, words)
        assert words.startswith(tuple(RM.CONTEXT_WORDS.values())), (shape.key, words)
    by = {s.key: RM.shape_words(s) for s in RM.SHAPES}
    assert by["interface.ip-access-group"] == "an interface's `ip access-group` line"
    assert by["interface.ospf-authentication"] == "an interface's `ip ospf authentication` line"
    assert by["global.cdp-run"] == "a global `cdp run` line"
