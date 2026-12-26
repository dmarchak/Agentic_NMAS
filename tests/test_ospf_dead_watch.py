"""C1958: verify reads OSPF once more past the dead interval, when the program can stop hellos
matching.

A router ignores a hello whose area, authentication, mask or timers differ from its own (RFC 2328
section 10.5) and resets nothing, so after such a change the adjacency reads FULL until the dead
interval has passed (40 s by default): the first read passed, and the adjacency went down after
the deploy had said it verified. BGP's hold time has the same shape and its own watch (C178,
`test_bgp_hold_watch`, whose real r3 and clock are used here).

From r3's REAL captures: its fleet config and its `show ip ospf neighbor` and `show ospfv3
neighbor`; the break is the real answer with one neighbour's row taken out.

What is held: the dead interval read from a configuration; which lines can stop hellos, and which
cannot; verify's read past it, failing, passing, unreadable and not waited; and the same for a
link changed on both ends (`paired_deploy`).
"""

import pytest

from modules import pipeline
from modules.nsot import convergence, paired_deploy, verify_scope
from tests.test_bgp_hold_watch import R3, Clock, landed
from tests.test_pipeline_reads_real_output import capture, device
from tests.conftest import active_list

#: One end's key changed under an OSPF interface: FULL now, down within the dead interval.
KEY = ["interface GigabitEthernet4", " ip ospf message-digest-key 1 md5 x", "exit"]


def _without(text, start):
    """*text* (a neighbour table) without its one row starting with *start*."""
    rows = [l for l in text.splitlines() if l.split()[:1] == [start]]
    assert rows, (start, text)
    return "\n".join(l for l in text.splitlines() if l != rows[0]) + "\n"


def _snap(monkeypatch, gone=None):
    """r3's neighbours as read by the pipeline's own reader; *gone*: ``{command: router id}``
    whose row is out of the answer."""
    real = device("r3")

    def reply(conn, command, **kw):
        text = real(conn, command, **kw)
        return _without(text, gone[command]) if command in (gone or {}) else text

    monkeypatch.setattr("modules.commands.run_device_command", reply)
    return pipeline._detect_routing_neighbors(None)


V4, V6 = "show ip ospf neighbor", "show ospfv3 neighbor"
#: r3 with no BGP, so nothing but OSPF is ever waited for here.
NO_BGP = R3[:R3.index("router bgp ")] + R3[R3.index("ipv6 router ospf "):]


@pytest.fixture
def world(monkeypatch):
    def build(program, *, gone=None, now=1005.0, config=NO_BGP, pre=None, broken=None):
        healthy = _snap(monkeypatch)
        counts = pipeline._protocol_counts(healthy)
        assert counts["ospf"] == 6 and counts["ospfv3"] >= 1   # the fixture can reach them
        healthy["protocols"].pop("bgp", None)
        later = _snap(monkeypatch, gone)
        clock = Clock(now)
        ctx = pipeline.PipelineContext(list_name=active_list(), 
            config_type="template", device_ips=["x"], params={}, ip_params_map={},
            selected_devices=[{"ip": "x", "hostname": "r3"}], connections_pool={},
            pool_lock=None, config_id="t", settle_sleep=clock.sleep, settle_clock=clock)
        ctx.pre_snapshots = {"x": {"routing_neighbors": healthy,
                                   "running_config": pre or config}}
        ctx.post_snapshots = {"x": {"routing_neighbors": healthy, "running_config": config}}
        ctx.pushed_at = {"x": 1000.0}
        ctx.rendered_commands = {"x": list(program)}
        landed(ctx)
        monkeypatch.setattr("modules.connection.get_persistent_connection",
                            lambda *a, **k: None)

        def read(_c):
            if broken:
                raise broken
            return later
        monkeypatch.setattr(pipeline, "_detect_routing_neighbors", read)
        return ctx, clock
    return build


class TestTheDeadInterval:
    def test_r3s_real_config_waits_the_default(self):
        assert convergence.ospf_dead_time(R3) == {"dead": 40, "basis": "IOS default"}

    def test_no_ospf_is_nothing_to_wait_for(self):
        assert convergence.ospf_dead_time("hostname s9\ninterface Gi1\n ip address dhcp\n",
                                          "") == {}

    @pytest.mark.parametrize("line,dead,basis", [
        (" ip ospf dead-interval 60", 60, "GigabitEthernet4's dead interval"),
        (" ip ospf hello-interval 30", 120, "GigabitEthernet4's hello interval, 4 times"),
        (" ip ospf network point-to-multipoint", 120, "GigabitEthernet4's network type's default"),
        (" ipv6 ospf dead-interval 80", 80, "GigabitEthernet4's dead interval"),
        (" ospfv3 1 ipv6 dead-interval 90", 90, "GigabitEthernet4's dead interval"),
        (" ip ospf dead-interval 10", 40, "IOS default")])
    def test_an_interfaces_own_timer(self, line, dead, basis):
        config = R3.replace("interface GigabitEthernet4\n", f"interface GigabitEthernet4\n{line}\n")
        assert convergence.ospf_dead_time(config) == {"dead": dead, "basis": basis}

    def test_the_longer_of_before_and_after(self):
        """This end is given 20 s; the far end still waits the 100 s both had."""
        head = "interface GigabitEthernet4\n"
        before = R3.replace(head, head + " ip ospf dead-interval 100\n")
        after = R3.replace(head, head + " ip ospf dead-interval 20\n")
        assert convergence.ospf_dead_time(before, after)["dead"] == 100

    def test_an_explicit_dead_interval_wins_over_the_hello(self):
        config = R3.replace("interface GigabitEthernet4\n", "interface GigabitEthernet4\n"
                            " ip ospf hello-interval 30\n ip ospf dead-interval 50\n")
        assert convergence.ospf_dead_time(config)["dead"] == 50


class TestWhichLinesCanStopHellos:
    @pytest.mark.parametrize("program", [
        ["interface Gi1", " ip ospf hello-interval 5", "exit"],
        ["interface Gi1", " no ip ospf authentication message-digest", "exit"],
        ["interface Gi1", " ipv6 ospf 1 area 1", "exit"],
        ["interface Gi1", " ospfv3 authentication ipsec spi 500 sha1 x", "exit"],
        ["interface Gi1", " ip access-group EDGE in", "exit"],
        ["interface Gi1", " ipv6 traffic-filter EDGE6 in", "exit"],
        ["interface Gi1", " switchport trunk allowed vlan 10", "exit"],
        ["interface Gi1.5", " encapsulation dot1Q 6", "exit"],
        ["router ospf 1", " area 0 authentication message-digest", "exit"],
        ["ipv6 router ospf 1", " area 5 stub", "exit"],
        ["key chain K", " key 1", "  key-string x", "exit", "exit"]])
    def test_they_are_watched(self, program):
        got = verify_scope.ospf_reach(program)
        assert got["reaches"], got
        assert got["why"].startswith("`") and "changes" in got["why"]

    @pytest.mark.parametrize("program", [
        ["interface Gi1", " ip ospf cost 10", "exit"],
        ["interface Gi1", " ip ospf priority 1", "exit"],
        ["interface Gi1", " shutdown", "exit"],
        ["interface Gi1", " description x", "exit"],
        ["router ospf 1", " passive-interface Gi1", "exit"],
        ["router rip", " network 192.0.2.0", "exit"],
        ["ntp server 192.0.2.10"], []])
    def test_the_rest_are_not(self, program):
        assert verify_scope.ospf_reach(program)["reaches"] is False

    @pytest.mark.parametrize("header,applied,other", [
        ("ip access-list extended EDGE", " ip access-group EDGE in", " access-class EDGE in"),
        ("ipv6 access-list EDGE", " ipv6 traffic-filter EDGE in", " ipv6 access-class EDGE in")])
    def test_an_access_list_counts_only_where_traffic_meets_it(self, header, applied, other):
        program = [header, " deny ospf any any", "exit"]
        assert verify_scope.ospf_reach(program, f"interface Gi1\n{applied}\n")["reaches"]
        assert not verify_scope.ospf_reach(program, f"line vty 0 4\n{other}\n")["reaches"]


class TestVerifyReadsPastTheDeadInterval:
    @pytest.mark.parametrize("command,proto", [(V4, "ospf"), (V6, "ospfv3")])
    def test_an_adjacency_gone_by_then_fails_verify(self, world, command, proto):
        ctx, clock = world(KEY, gone={command: "10.255.1.14"})
        with pytest.raises(pipeline.PipelineStageError) as exc:
            pipeline._stage_verify(ctx)
        assert f"{proto} adjacencies" in str(exc.value)
        assert "did not survive to it" in str(exc.value)
        assert clock.slept == [35.0], "40 s after the push, not from now"
        w = ctx.verify_result["x"]["ospf_watch"]
        assert (w["state"], w["dead_s"], w["watched_s"]) == ("failed", 40, 40)
        assert w["before"][proto] - w["after"][proto] == 1
        assert "message-digest-key" in w["why"]

    def test_adjacencies_that_hold_pass_and_say_how_long_they_were_watched(self, world):
        ctx, clock = world(KEY)
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["ok"] is True and v["issues"] == []
        assert clock.slept == [35.0] and v["ospf_watch"]["state"] == "converged"
        assert v["ospf_watch"]["after"] == v["ospf_watch"]["before"]

    def test_a_change_no_hello_carries_waits_for_nothing(self, world):
        ctx, clock = world(["interface GigabitEthernet4", " ip ospf cost 10", "exit"],
                           gone={V4: "10.255.1.14"})
        pipeline._stage_verify(ctx)
        assert clock.slept == [] and ctx.verify_result["x"]["ospf_watch"] is None

    def test_a_table_not_read_then_fails_never_passes(self, world):
        ctx, _clock = world(KEY, broken=OSError("Socket is closed"))
        with pytest.raises(pipeline.PipelineStageError) as exc:
            pipeline._stage_verify(ctx)
        assert "whether the adjacencies survived it is unknown" in str(exc.value)

    def test_the_interval_before_the_change_is_waited_too(self, world):
        head = "interface GigabitEthernet4\n"
        ctx, clock = world(KEY, pre=NO_BGP.replace(head, head + " ip ospf dead-interval 100\n"))
        pipeline._stage_verify(ctx)
        assert clock.slept == [95.0]
        assert ctx.verify_result["x"]["ospf_watch"]["dead_s"] == 100


class TestTheLinkIsReadAgainToo:
    """A link changed on both ends: each end leaves the link's own adjacency to the link's
    verify, so that is where it is read again."""

    LINK = {"a": "r3", "a_port": "GigabitEthernet4", "b": "r4", "b_port": "GigabitEthernet4"}

    def _ctx(self, pushed, now, config=R3):
        clock = Clock(now)
        ctx = pipeline.PipelineContext(list_name=active_list(), 
            config_type="template", device_ips=["x"], params={}, ip_params_map={},
            selected_devices=[{"ip": "x", "hostname": "r3"}], connections_pool={},
            pool_lock=None, config_id="t", settle_clock=clock)
        ctx.pre_snapshots = {"x": {"running_config": config}}
        ctx.post_snapshots = {"x": {"running_config": config}}
        ctx.pushed_at = {"x": pushed}
        return ctx

    def test_what_is_left_of_the_interval_since_the_last_push(self):
        ends = {"r3": self._ctx(1000.0, 1030.0), "r4": self._ctx(1025.0, 1030.0)}
        both = paired_deploy.hellos_due(ends, {"r3": KEY, "r4": KEY})
        assert (both["seconds"], both["dead"]) == (35.0, 40)
        one = paired_deploy.hellos_due(ends, {"r3": KEY, "r4": ["interface Gi1", " shutdown"]})
        assert one["seconds"] == 10.0
        assert paired_deploy.hellos_due(ends, {"r3": [], "r4": []}) == {}

    @pytest.mark.parametrize("slow_end", ["r3", "r4"])
    def test_the_longer_interval_of_either_end_is_waited(self, slow_end):
        head = "interface GigabitEthernet4\n"
        slow = R3.replace(head, head + " ip ospf dead-interval 100\n")
        ends = {end: self._ctx(1000.0, 1030.0, slow if end == slow_end else R3)
                for end in ("r3", "r4")}
        assert paired_deploy.hellos_due(ends, {"r3": KEY, "r4": []})["seconds"] == 70.0

    @pytest.mark.parametrize("later,state", [("FULL/BDR", "passed"), ("INIT/DROTHER", "failed")])
    def test_the_adjacency_is_judged_by_its_later_read(self, monkeypatch, later, state):
        slept, reads = [], []

        def read(_family, _device, _port):
            reads.append(1)
            return {"rows": [{"neighbor_id": "192.0.2.4",
                              "state": "FULL/BDR" if not slept else later}]}
        monkeypatch.setattr(paired_deploy, "_end_read", read)
        monkeypatch.setattr(paired_deploy, "SLEEP", slept.append)
        monkeypatch.setattr(paired_deploy, "ends", lambda _l: [("r3", "Gi4"), ("r4", "Gi4")])
        check = {"family": "ospf", "expect": "full", "rid": {}}
        got = paired_deploy.verify_link(self.LINK, {}, [check], list_name="Lab",
                                        hellos={"seconds": 35.0, "dead": 40, "basis": "IOS default"})
        assert got["state"] == getattr(paired_deploy, state.upper()), got
        assert slept == [35.0] and len(reads) == 4
        assert "read again past the 40 s dead interval" in got["words"]
        assert got["checks"][0]["elapsed"] == 35.0

    def test_a_pair_that_cannot_stop_hellos_is_read_once(self, monkeypatch):
        slept = []
        monkeypatch.setattr(paired_deploy, "_end_read", lambda *_a: {
            "rows": [{"neighbor_id": "192.0.2.4", "state": "FULL/BDR"}]})
        monkeypatch.setattr(paired_deploy, "SLEEP", slept.append)
        monkeypatch.setattr(paired_deploy, "ends", lambda _l: [("r3", "Gi4"), ("r4", "Gi4")])
        got = paired_deploy.verify_link(self.LINK, {}, [
            {"family": "ospf", "expect": "full", "rid": {}}], list_name="Lab", hellos={})
        assert got["state"] == paired_deploy.PASSED and slept == []


def test_the_receipt_keeps_the_watch():
    from modules.nsot import receipts

    watch = {"state": "converged", "dead_s": 40, "watched_s": 40}
    (row,) = receipts.rows_for({"results": [{
        "device": "r3", "outcome": "deployed", "commands": ["x"], "authorised": [],
        "verify": {"ok": True, "issues": [], "checked_protocols": ["ospf"], "pre": {},
                   "post": {}, "ospf_watch": watch}}]},
        list_name="Lab", action="deploy", actor="op", actor_kind="person")
    assert row["checks"]["ospf_watch"] == watch


def test_the_default_is_the_protocols():
    assert (convergence.IOS_OSPF_DEFAULT_DEAD, convergence.IOS_OSPF_SLOW_DEAD) == (40, 120)
    assert capture("r3", "show_ip_ospf_neighbor").count("FULL/") == 6
