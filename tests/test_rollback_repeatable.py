"""A rollback undoes an added INSTANCE of a repeatable command by its own `no` form.

Found 2026-10-29 by the change-record agent on r3's real config: after a deploy that ADDED
`ntp server 192.0.2.10` beside r3's own `ntp server 10.255.1.10`, `rollback_commands`
re-sent `ntp server 10.255.1.10` and never sent `no ntp server 192.0.2.10`, so the rollback
left the added server on the device. The cause: a line's setting key is the line without
its last word, so two NTP servers were "one setting at two values", and the rollback
"restored the old value". IOS keeps one line per server: the old one was never replaced.

The class (the survey of the eleven captures under tests/fixtures/configs/): a command IOS
keeps several of, one line per instance (`ntp server`, `logging host`, `ip route`, `ipv6
route`, `ipv6 address`, `ip helper-address`, `passive-interface`, a RIP `network`, flags
sharing a first word such as `ipv6 cef` beside `ipv6 unicast-routing`). Declared in
`deploy.REPEATABLE_COMMANDS`; such a line is undone by its own `no` form only when no line
the device held is the SAME instance (a held instance is restored, never negated), and
never beside a blanket (`passive-interface default`). Anything not declared is restored as
before, and the read-back names a pushed line still there beside what was re-sent.

Real captures, minimal edits; the pipeline's own rollback stage runs over a fake device.
"""

from tests.conftest import active_list
import json
import os
import threading

import pytest

from modules.nsot import deploy
from modules.nsot.deploy import (REPEATABLE_COMMANDS,
                                 assert_rollback_provenance, landed_between,
                                 rollback_commands)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLEET = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")


def _read(name):
    return open(os.path.join(FLEET, name), encoding="utf-8").read()


R3 = _read("r3.cfg")
S1 = _read("s1.cfg")
R1 = _read("r1.cfg")


def _with(config: str, *lines: str) -> str:
    return config.rstrip("\n") + "\n" + "\n".join(lines) + "\n"


def _lines(config: str) -> list:
    return [line.rstrip() for line in config.splitlines()]


def _held(config: str, start: str, end: str = "") -> str:
    """The one line of *config* starting with *start* and ending with *end*: read from the
    capture, so no address of it is typed here."""
    found = [line for line in _lines(config) if line.startswith(start) and line.endswith(end)]
    assert len(found) == 1, (start, end, len(found))
    return found[0]


#: r3's own static route to Null0 and its management VRF's default route, and s1's RIP
#: network, as the captures hold them.
NULL_ROUTE = _held(R3, "ip route ", " Null0")
MGMT_DEFAULT = _held(R3, "ip route vrf clab-mgmt 0.0.0.0 0.0.0.0 ")
SECOND_HOP = NULL_ROUTE.rsplit(" ", 1)[0] + " 192.0.2.1"
RIP_NETWORK = _held(S1, " network ")


def _undo(pushed, pre, post=None):
    """The rollback with nothing read (a completed push) and with the post-push capture."""
    landed = None if post is None else landed_between(pre, post)
    out = rollback_commands(pushed, pre, landed=landed)
    assert_rollback_provenance(out, pushed, pre)
    return out


class TestTheFixtureCanExhibitTheCase:
    def test_r3_holds_one_of_each_instance_the_cases_add_beside(self):
        lines = _lines(R3)
        for held in ("ntp server 10.255.1.10", "logging host 10.255.1.10",
                     NULL_ROUTE, MGMT_DEFAULT,
                     "ipv6 route 2001:DB8:1::23/128 2001:DB8:3::23",
                     " ipv6 address 2001:DB8::2/64", " ip nat inside", " ip nat outside",
                     "logging trap critical"):
            assert held in lines, held
        assert not any("192.0.2." in line or "2001:DB8::10" in line for line in lines)

    def test_s1_holds_the_flags_and_the_rip_passives(self):
        lines = _lines(S1)
        assert {"ipv6 cef", "ipv6 unicast-routing", " passive-interface Vlan10",
                " passive-interface Vlan20", RIP_NETWORK} <= set(lines)
        assert len(RIP_NETWORK.split()) == 2

    def test_r1_holds_a_blanket_passive_interface(self):
        assert " passive-interface default" in _lines(R1)


class TestTheReportedCase:
    """The change-record agent's case 3, on r3."""

    PUSHED = ["ntp server 192.0.2.10"]

    def test_the_added_server_is_undone_by_its_own_no_form(self):
        post = _with(R3, *self.PUSHED)
        for out in (_undo(self.PUSHED, R3), _undo(self.PUSHED, R3, post)):
            assert out == ["no ntp server 192.0.2.10"], out

    def test_the_held_server_is_never_re_sent(self):
        assert "ntp server 10.255.1.10" not in _undo(self.PUSHED, R3)

    def test_an_ipv6_server_beside_the_ipv4_one(self):
        assert _undo(["ntp server 2001:DB8::10"], R3) == ["no ntp server 2001:DB8::10"]


#: (pushed program, its undo) on r3, each an instance added beside one the device held.
ADDED_BESIDE_A_HELD_INSTANCE = [
    (["logging host 192.0.2.10"], ["no logging host 192.0.2.10"]),
    ([SECOND_HOP], ["no " + SECOND_HOP]),
    (["ipv6 route 2001:DB8:1::23/128 2001:DB8:3::99"],
     ["no ipv6 route 2001:DB8:1::23/128 2001:DB8:3::99"]),
    # The management VRF's default route: a second next hop is removed, the held one kept.
    (["ip route vrf clab-mgmt 0.0.0.0 0.0.0.0 192.0.2.1"],
     ["no ip route vrf clab-mgmt 0.0.0.0 0.0.0.0 192.0.2.1"]),
    (["interface GigabitEthernet1", " ipv6 address 2001:DB8:9::2/64", "exit"],
     ["interface GigabitEthernet1", " no ipv6 address 2001:DB8:9::2/64", "exit"]),
    (["interface GigabitEthernet3", " ip helper-address 192.0.2.67", "exit"],
     None),  # r3 holds no helper: no collision, negated as any new line (the control)
]


class TestEveryDeclaredShapeOnARealConfig:
    @pytest.mark.parametrize("pushed,undo", ADDED_BESIDE_A_HELD_INSTANCE,
                             ids=[" ".join(p[-1 if len(p) == 1 else 1].split()[:2])
                                  for p, _u in ADDED_BESIDE_A_HELD_INSTANCE])
    def test_an_added_instance_is_negated(self, pushed, undo):
        expected = undo or [pushed[0], " no " + pushed[1].strip(), "exit"]
        post_lines = [line for line in pushed if line != "exit"]
        assert _undo(pushed, R3) == expected
        if len(post_lines) == 1:
            assert _undo(pushed, R3, _with(R3, *post_lines)) == expected

    def test_a_flag_beside_its_first_word_sibling(self):
        """s1 holds `ipv6 cef` and `ipv6 unicast-routing` (C201's pair): pushed onto s1
        without `ipv6 cef`, it is undone as itself, never by re-sending the sibling."""
        pre = "\n".join(l for l in S1.splitlines() if l.strip() != "ipv6 cef") + "\n"
        assert _undo(["ipv6 cef"], pre) == ["no ipv6 cef"]

    def test_a_rip_passive_interface_beside_held_ones(self):
        pushed = ["router rip", " passive-interface Vlan30", "exit"]
        assert _undo(pushed, S1) == ["router rip", " no passive-interface Vlan30", "exit"]

    def test_an_ipv6_logging_host_beside_a_held_one(self):
        """`logging host ipv6 ADDR`: the `ipv6` qualifier says where, not which, so two
        IPv6 hosts are two instances, never one by their shared `ipv6` word."""
        pre = _with(R3, "logging host ipv6 2001:DB8::20")
        assert _undo(["logging host ipv6 2001:DB8::10"], pre) == [
            "no logging host ipv6 2001:DB8::10"]

    def test_a_rip_network_beside_a_held_one(self):
        pushed = ["router rip", " network 192.0.2.0", "exit"]
        assert _undo(pushed, S1) == ["router rip", " no network 192.0.2.0", "exit"]


class TestANegationNeverReachesAHeldInstance:
    """Mode B's rule, here: a `no` form is sent only where it removes exactly the line
    the push added."""

    def test_the_same_instance_with_other_options_is_restored(self):
        """A route the device held, pushed again with another name: the held line is
        re-sent (IOS keeps one line per prefix and next hop), never `no ip route`."""
        held = "ip route 192.0.2.0 255.255.255.0 Null0 name before"
        pushed = ["ip route 192.0.2.0 255.255.255.0 Null0 name after"]
        assert _undo(pushed, _with(R3, held)) == [held]

    def test_a_blanket_passive_interface_is_never_negated_beside(self):
        """Under r1's `passive-interface default`, a pushed `passive-interface X` changes
        nothing IOS prints; `no passive-interface X` would make X active."""
        pushed = ["router rip", " passive-interface GigabitEthernet9", "exit"]
        out = _undo(pushed, R1)
        assert not any(line.strip().startswith("no passive-interface") for line in out), out

    def test_a_line_the_device_already_held_is_never_negated(self):
        """Everything pushed is treated as applied when nothing was read; a pushed line
        identical to a held one is not a change, and negating it would remove it."""
        pre = _with(R3, "ntp server 192.0.2.11")
        out = _undo(["ntp server 192.0.2.11"], pre)
        assert not any(line.startswith("no ") for line in out), out


#: (held, pushed): the same instance with another option, whose key is not the held line's.
REOPTIONED = [
    ("ntp server 192.0.2.11", "ntp server 192.0.2.11 prefer"),
    ("ntp server 192.0.2.11 prefer", "ntp server 192.0.2.11"),
    ("ntp server 2001:DB8::11", "ntp server 2001:DB8::11 prefer"),
    ("ntp server vrf clab-mgmt 192.0.2.11", "ntp server vrf clab-mgmt 192.0.2.11 prefer"),
    ("ip route 192.0.2.128 255.255.255.192 Null0",
     "ip route 192.0.2.128 255.255.255.192 Null0 250"),
    ("ip route 192.0.2.128 255.255.255.192 Null0 250",
     "ip route 192.0.2.128 255.255.255.192 Null0"),
    ("ip route 192.0.2.128 255.255.255.192 Null0 200",
     "ip route 192.0.2.128 255.255.255.192 Null0 250"),
    ("ipv6 route 2001:DB8:FFFF::/48 Null0", "ipv6 route 2001:DB8:FFFF::/48 Null0 250"),
]


class TestTheSameInstanceWithAnotherOption:
    """C2215, measured with `nmas-removal-probe --observe` on IOS-XE and IOS: `ntp server X
    prefer` takes the place of `ntp server X`, and a route with a distance that of the same
    route without one; `no <the pushed line>` then leaves neither, and sending the held line
    again puts it back. So the undo is the held line, never a `no`."""

    @pytest.mark.parametrize("held,pushed", REOPTIONED, ids=[p for _h, p in REOPTIONED])
    def test_the_held_line_is_sent_again(self, held, pushed):
        pre = _with(R3, held)
        post = _with(R3, pushed)
        for out in (_undo([pushed], pre), _undo([pushed], pre, post)):
            assert out == [held], out

    def test_the_plain_line_over_the_preferred_one_beside_another_server(self):
        """The key of `ntp server X` is every server's, so it matched the other one held, and
        `no ntp server X` took the held `ntp server X prefer` with it."""
        pre = _with(R3, "ntp server 192.0.2.11 prefer")
        assert _held(R3, "ntp server ")                       # the other server is there
        assert _undo(["ntp server 192.0.2.11"], pre) == ["ntp server 192.0.2.11 prefer"]

    def test_a_syslog_host_at_another_port_is_a_second_host(self):
        """Measured the same way: IOS keeps both, and the pushed one's own `no` takes it
        alone; the held line sent again would leave it there."""
        for held in ("logging host 192.0.2.10",
                     "logging host 192.0.2.10 transport udp port 5141"):
            pushed = "logging host 192.0.2.10 transport udp port 5140"
            assert _undo([pushed], _with(R3, held)) == ["no " + pushed], held

    @pytest.mark.parametrize("held,pushed", [
        ("ip route 192.0.2.128 255.255.255.192 GigabitEthernet1 192.0.2.1",
         "ip route 192.0.2.128 255.255.255.192 GigabitEthernet1 192.0.2.5 250"),
        ("ipv6 route 2001:DB8:FFFF::/48 GigabitEthernet1 FE80::1",
         "ipv6 route 2001:DB8:FFFF::/48 GigabitEthernet1 FE80::5"),
        ("ntp server ip time1.example.com", "ntp server ip time2.example.com")])
    def test_another_next_hop_or_name_is_another_instance(self, held, pushed):
        assert _undo([pushed], _with(R3, held)) == ["no " + pushed]

    def test_a_held_line_of_another_instance_is_not_a_restoration(self):
        """The provenance check takes the held line of the pushed instance, and no other."""
        from modules.nsot.deploy import RollbackNotInverse
        pushed = ["ntp server 192.0.2.11 prefer"]
        assert_rollback_provenance(["ntp server 192.0.2.11"], pushed)
        with pytest.raises(RollbackNotInverse):
            assert_rollback_provenance(["ntp server 192.0.2.12"], pushed)


class TestTheReoptionedCommandsAreTheMeasuredOnes:
    """`REOPTION_REPLACES` against what each platform did (the probe's record, C2215): for
    every command observed, the held line is gone once the same instance is sent with another
    option exactly when the command is declared, and sending it again brings it back."""

    @pytest.mark.parametrize("dev", ["r2", "s1"])
    def test_each_observed_command(self, dev):
        path = os.path.join(ROOT, "tests", "fixtures", "operational", "platform_defaults",
                            "observe_2026-12-20T0500Z", f"{dev}__removal_probe_observe.json")
        with open(path, encoding="utf-8") as fh:
            observed = {k: v for k, v in json.load(fh)["observed"].items()
                        if k.startswith("reoption.") and v.get("steps")}
        assert len(observed) >= 3, sorted(observed)
        for name, got in observed.items():
            first, pushed, again, _pushed, undone = got["steps"]
            (held,), (line,) = first["sent"], pushed["sent"]
            replaced = pushed["gone"] == [held]
            assert replaced == (tuple(held.split()[:2]) in deploy.REOPTION_REPLACES), (
                name, pushed)
            assert pushed["appeared"] == [line], name
            assert again["gone"] == ([line] if replaced else []), name
            assert undone["gone"] == [line], name       # its own `no` takes the pushed line
            assert rollback_commands([line], held + "\n") == undone["sent"] or replaced, name
            if replaced:
                assert rollback_commands([line], held + "\n") == again["sent"], name


class TestWhatIsNotDeclaredIsUnchanged:
    def test_a_single_valued_setting_is_restored_the_control(self):
        assert _undo(["logging trap debugging"], R3) == ["logging trap critical"]

    def test_an_undeclared_shape_is_restored_and_named(self):
        """`ip nat outside` beside r3's `ip nat inside` on one interface: whether IOS keeps
        both is not declared, so the held line is re-sent, never a `no` form whose reach is
        not known, and the pair is handed to the read-back to name."""
        pushed = ["interface GigabitEthernet3", " ip nat outside", "exit"]
        unsure = []
        out = rollback_commands(pushed, R3, unsure=unsure)
        assert out == ["interface GigabitEthernet3", " ip nat inside", "exit"], out
        assert unsure == [{"chain": ["interface GigabitEthernet3"], "line": "ip nat outside",
                           "held": "ip nat inside"}], unsure


class TestTheDeclarationAgainstTheCaptures:
    """Measured, not only declared: every setting key two lines of one section share in a
    real capture (the device holds both, so the command is repeatable) is declared, but the
    section markers the survey also counts."""

    MARKERS = {"address-family", "exit-address-family"}

    def test_every_coexisting_key_in_the_captures_is_declared(self):
        from modules.nsot.deploy import Leaf, _command_keys, _repeatable_identity, config_leaves
        from tests.source_index import tracked

        paths = tracked(os.path.join(ROOT, "tests", "fixtures", "configs"), suffix=".cfg")
        assert len(paths) >= 11
        found, undeclared = 0, []
        for path in paths:
            groups = {}
            for leaf in config_leaves(open(path, encoding="utf-8").read()):
                words = leaf.line.split()
                if not words or words[0] == "no" or words[0] in self.MARKERS:
                    continue
                key = (leaf.chain, _command_keys(leaf)[0])
                groups.setdefault(key, []).append(leaf)
            for (chain, _key), leaves in groups.items():
                if len(leaves) < 2:
                    continue
                found += 1
                for leaf in leaves:
                    if _repeatable_identity(chain, leaf.line) is None:
                        undeclared.append((os.path.basename(path), leaf.line.strip()))
        assert found >= 5, found
        assert not undeclared, undeclared

    def test_the_table_names_no_shape_twice(self):
        keys = [(sections, lead, exact) for sections, lead, _n, exact, _b in REPEATABLE_COMMANDS]
        assert len(keys) == len(set(keys))


# ── the pipeline's rollback stage, over a device that keeps one line per instance ──

IP = "192.0.2.13"


def _token():
    from modules.device import fernet
    return fernet.encrypt(b"").decode()


class _Device:
    """r3's running config after the push. `no X` removes exactly X; a positive line is
    added when absent: IOS's behaviour for a repeatable command."""

    def __init__(self, post):
        self.running = post
        self.sent = []

    def fresh(self, _dev, func):
        dev = self

        class _Conn:
            def send_command(self, _cmd, read_timeout=None):
                return dev.running
        return func(_Conn())

    def restore(self, _conn, cmds):
        self.sent.extend(cmds)
        lines = self.running.splitlines()
        for cmd in cmds:
            if cmd.strip() == "exit" or cmd.startswith(" "):
                continue                  # global lines only in these cases
            if cmd.startswith("no "):
                lines = [line for line in lines if line != cmd[3:]]
            elif cmd not in lines:
                if cmd.startswith("ntp server "):   # measured (C2215): one line per server
                    server = cmd.split()[:3]
                    lines = [line for line in lines if line.split()[:3] != server]
                lines.append(cmd)
        self.running = "\n".join(lines) + "\n"


@pytest.fixture
def run(monkeypatch):
    import modules.connection as C
    import modules.pipeline as P

    def _run(pushed, pre=R3, hostname="r3", device_type="cisco_xe", capture_dialect=None,
             replaced="", post=None):
        """*post*: the device after a push it refused part-way; else every line landed."""
        kept = "\n".join(line for line in pre.splitlines() if not replaced or line != replaced)
        device = _Device(post or _with(kept, *pushed))
        monkeypatch.setattr(P, "_pre_change", lambda _ctx, ip: pre)
        monkeypatch.setattr(C, "with_temp_connection", device.fresh)
        monkeypatch.setattr(C, "get_persistent_connection", lambda dev, pool, lock: object())
        monkeypatch.setattr(P, "_restore_config", device.restore)
        monkeypatch.setattr(P, "_note_rolled_back_intent", lambda ctx: None)
        monkeypatch.setattr("modules.list_settings.value", lambda _l, _k, d=None: d)
        ctx = P.PipelineContext(list_name=active_list(), 
            config_type="template", device_ips=[IP], params={}, ip_params_map={},
            selected_devices=[{"ip": IP, "hostname": hostname, "username": "u",
                               "device_type": device_type, "password": _token(),
                               "secret": _token()}],
            connections_pool={}, pool_lock=threading.Lock(), config_id="tpl-r3",
            settle_sleep=lambda _s: None)
        ctx.rendered_commands = {IP: list(pushed)}
        ctx.capture_dialect = capture_dialect
        ctx.push_results = {IP: {"ok": post is None, "output": ""}}
        P._capture_failure_state(ctx)
        P._stage_rollback(ctx)
        return ctx, device
    return _run


class TestThePipelineSaysWhatItAchieved:
    def test_the_added_server_is_removed_and_read_back_restored(self, run):
        ctx, device = run(["ntp server 192.0.2.10"])
        assert device.sent == ["no ntp server 192.0.2.10"]
        assert "ntp server 192.0.2.10" not in device.running.splitlines()
        assert "ntp server 10.255.1.10" in device.running.splitlines()
        assert ctx.rollback_outcome[IP]["state"] == "restored", ctx.rollback_outcome[IP]
        assert ctx.final_status == "rolled_back"

    def test_a_held_server_made_preferred_is_back_as_it_was(self, run):
        """C2215: the push replaced the held line, so the device's configuration after it holds
        the pushed line alone; the rollback ends with the held one back."""
        held, pushed = "ntp server 192.0.2.11", "ntp server 192.0.2.11 prefer"
        ctx, device = run([pushed], pre=_with(R3, held), replaced=held)
        assert device.sent == [held]
        assert held in device.running.splitlines()
        assert pushed not in device.running.splitlines()
        assert ctx.rollback_outcome[IP]["state"] == "restored", ctx.rollback_outcome[IP]

    def test_a_port_a_refused_push_brought_up_is_shut_again(self, run):
        """C4595, through the pipeline: the push was refused after ` no shutdown` took effect;
        the undo shuts the port, and the line after it, never applied, is not undone."""
        pre = _with(R3, "interface Loopback77", " shutdown")
        ctx, device = run(["interface Loopback77", " no shutdown", " ip mtu 20000", "exit"],
                          pre=pre, post=_with(R3, "interface Loopback77"))
        assert device.sent == ["interface Loopback77", " shutdown", "exit"]
        assert ctx.rollback_not_undone[IP] == [" ip mtu 20000"]

    def test_an_undeclared_pair_still_there_is_named_by_the_read_back(self, run):
        """`boot system` is not declared: the held line is re-sent, the fake device keeps
        both, and the read-back says which pushed line is still there and why, never only
        the re-sent line as an undo still needed."""
        import modules.pipeline as P

        held = "boot system bootflash:packages.conf"
        pushed = ["boot system bootflash:other.bin"]
        ctx, device = run(pushed, pre=_with(R3, held))
        out = ctx.rollback_outcome[IP]
        assert device.sent == [held]
        assert out["state"] == "incomplete", out
        assert "`boot system bootflash:other.bin` is still on the device" in out["detail"], out
        assert "REPEATABLE_COMMANDS" in out["detail"], out
        assert ctx.final_status == "rollback_failed"
        assert P.ROLLBACK_OK == ("restored", "nothing_to_undo")


class TestAVlanListLeftIsNamed:
    """C4489: a pushed VLAN list naming a held VLAN is left whole by a rollback (removing it
    would delete the held VLAN with its ports), and the read-back said "restored: nothing of
    the push remains" while VLANs the push added were still there. s1's capture is VTP
    transparent and holds VLAN 20; `vlan 20-25` adds 21 to 25."""

    def test_vlans_the_push_added_leave_the_device_not_back(self, run):
        ctx, device = run(["vlan 20-25"], pre=S1, hostname="s1", device_type="cisco_ios")
        out = ctx.rollback_outcome[IP]
        assert device.sent == [], "a VLAN line naming a held VLAN was removed"
        assert out["state"] == "incomplete", out
        assert "nothing of the push remains" not in out["detail"], out
        assert "VLAN(s) 21, 22, 23, 24, 25, added by the push, are still on the device: " \
               "`vlan 20-25` also names VLANs the device held before the push" \
            in out["detail"], out
        assert ctx.final_status == "rollback_failed"

    def test_a_vtp_server_s_vlan_is_said_as_not_read_back(self, run):
        """A VTP server prints no VLAN: whether the push added any cannot be read, so the
        rollback is neither restored nor said to have left VLANs it may not have."""
        # A server prints no `vtp mode` line; its capture header says Server.
        pre = S1.replace("VTP Operating Mode                : Transparent",
                         "VTP Operating Mode                : Server").replace(
            "vtp mode transparent\n", "")
        assert "Transparent" not in pre and "vtp mode" not in pre
        ctx, device = run(["vlan 99", " name MGMT", "exit"], pre=pre, hostname="s1",
                          device_type="cisco_ios")
        out = ctx.rollback_outcome[IP]
        assert device.sent == []
        assert out["state"] == "sent_unverified", out
        assert "`vlan 99` was left on the device: this switch keeps its VLANs outside" \
            in out["detail"], out
        assert "` name MGMT` under `vlan 99`" in out["detail"] or \
            "`name MGMT` under `vlan 99`" in out["detail"], out

    def test_a_vlan_the_device_held_alone_is_still_restored(self, run):
        """The control: a pushed VLAN the device already held adds nothing, and is said as
        before."""
        ctx, device = run(["vlan 20"], pre=S1, hostname="s1", device_type="cisco_ios")
        assert ctx.rollback_outcome[IP]["state"] in ("restored", "nothing_to_undo"), \
            ctx.rollback_outcome[IP]
