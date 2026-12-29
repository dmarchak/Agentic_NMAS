"""C506 phase 2 (board approved 2026-10-06): the effects a program implies on adjacencies,
derived from it and committed intent, drawn in the plan's Expected effects, and honoured by
verify.

Part 5.3's change shut Loopback1 on tw-ztp-a; its BGP session was sourced from Loopback1, so it
dropped, and verify waited out the hold time and rolled the change back. A person reading the
program sees `shutdown`; they do not see which sessions ride on that interface. So the plan now
says it ("BGP to 198.51.100.1 drops: it is sourced from Loopback1, which the program shuts"),
and verify leaves exactly those adjacencies out of its comparison. An adjacency whose identity
intent does not give (no explicit router-id) is not counted as expected: its loss still fails.
"""

import pytest

from modules import pipeline
from modules.nsot import expected_effects as fx
from tests.test_bgp_hold_watch import _summary, landed, world  # noqa: F401 (the fixture)
from tests.test_device_deploy_v2 import _get, deploy  # noqa: F401 (the fixture)
from tests.test_device_deploy_v2 import lab  # noqa: F401

INTENTS = {
    "r3": {"hostname": "r3", "interfaces": [
        {"name": "GigabitEthernet3", "ipv4": "192.0.2.13 255.255.255.0"},
        {"name": "GigabitEthernet4", "ipv4": "192.0.2.74 255.255.255.252"},
        {"name": "Loopback1", "ipv4": "192.0.2.81 255.255.255.255"}],
        "routing": {"ospf": [{"networks": ["network 192.0.2.0 0.0.0.255 area 0"],
                              "settings": ["router-id 10.255.1.13"]}],
                    "bgp": {"neighbors": ["neighbor 198.51.100.1 remote-as 65002",
                                          "neighbor 198.51.100.1 update-source Loopback1",
                                          "neighbor 192.0.2.98 remote-as 65003"]}}},
    "r1": {"hostname": "r1", "interfaces": [
        {"name": "GigabitEthernet1", "ipv4": "192.0.2.11 255.255.255.0"}],
        "routing": {"ospf": [{"networks": ["network 192.0.2.0 0.0.0.255 area 0"],
                              "settings": ["router-id 10.255.1.11"]}]}},
}


class TestDerived:
    def test_shutting_an_interface_drops_the_adjacencies_on_it(self):
        got = fx.for_device(INTENTS, "r3", ["interface GigabitEthernet3", " shutdown", "exit"])
        assert got["down"] == ["GigabitEthernet3"]
        ospf = [d for d in got["adjacencies_drop"] if d["proto"] == "ospf"]
        assert ospf == [{"proto": "ospf", "peer": "r1", "rid": "10.255.1.11",
                         "address": "192.0.2.11", "via": "GigabitEthernet3",
                         "why": "its adjacency is on GigabitEthernet3, which the program shuts"}]
        bgp = [d for d in got["adjacencies_drop"] if d["proto"] == "bgp"]
        assert [d["address"] for d in bgp] == ["192.0.2.98"], "a peer on the shut subnet"
        assert "GigabitEthernet3's subnet" in bgp[0]["why"]

    def test_shutting_the_loopback_a_session_is_sourced_from_drops_that_session(self):
        """Part 5.3's shape: Loopback1 forms no OSPF adjacency, and BGP rides on it."""
        got = fx.for_device(INTENTS, "r3", ["interface Loopback1", " shutdown", "exit"])
        assert [(d["proto"], d["address"]) for d in got["adjacencies_drop"]] == [
            ("bgp", "198.51.100.1")]
        assert got["adjacencies_drop"][0]["why"] == \
            "it is sourced from Loopback1, which the program shuts"

    def test_bringing_up_an_interface_with_ospf_may_form_an_adjacency(self):
        got = fx.for_device(INTENTS, "r3", ["interface GigabitEthernet4", " ip ospf 1 area 0",
                                             " no shutdown", "exit"])
        assert got["up"] == ["GigabitEthernet4"] and got["adjacencies_drop"] == []
        assert got["may_form"] == [{"proto": "ospf", "via": "GigabitEthernet4"}]

    def test_a_program_that_shuts_nothing_implies_nothing(self):
        got = fx.for_device(INTENTS, "r3", ["interface GigabitEthernet3", " description x"])
        # reach_lost None: nothing shut, so no path is judged (R5's reach, below).
        assert got == {"down": [], "up": [], "adjacencies_drop": [], "may_form": [],
                       "reach_lost": None}

    @pytest.mark.parametrize("program, ends", [
        (["router ospf 1", " passive-interface GigabitEthernet3"], [("ospf", "10.255.1.11")]),
        (["router ospf 1", " passive-interface default"], [("ospf", "10.255.1.11")]),
        (["router ospf 1", " shutdown"], [("ospf", "10.255.1.11")]),
        (["router ospf 1", " no network 192.0.2.0 0.0.0.255 area 0"], [("ospf", "10.255.1.11")]),
        (["router bgp 65001", " neighbor 192.0.2.98 shutdown"], [("bgp", "192.0.2.98")]),
        (["router bgp 65001", " no neighbor 198.51.100.1 remote-as 65002"],
         [("bgp", "198.51.100.1")]),
        (["no router bgp 65001"], [("bgp", "198.51.100.1"), ("bgp", "192.0.2.98")]),
    ], ids=["passive", "passive-default", "process-shutdown", "no-network", "neighbor-shutdown",
            "neighbor-removed", "no-router-bgp"])
    def test_c4513_a_routing_line_that_ends_an_adjacency_drops_it(self, program, ends):
        """C4513: verify expected an adjacency to go only where the program shut its interface,
        so a routing line that ends one failed verify and was rolled back unless declared."""
        got = fx.for_device(INTENTS, "r3", program)
        assert [(d["proto"], d["rid"] or d["address"]) for d in got["adjacencies_drop"]] == ends
        assert all(f'"{program[-1].strip()}"' in d["why"] for d in got["adjacencies_drop"]), \
            got["adjacencies_drop"]

    @pytest.mark.parametrize("program", [
        ["router ospf 1", " no passive-interface GigabitEthernet3"],
        ["router ospf 1", " network 192.0.2.0 0.0.0.255 area 0"],
        ["router ospf 1", " no shutdown"],
        ["router bgp 65001", " no neighbor 192.0.2.98 shutdown"],
        ["router bgp 65001", " no neighbor 192.0.2.98 description edge"],
        ["router bgp 65001", " neighbor 192.0.2.98 description edge"],
    ], ids=["no-passive", "network-added", "no-shutdown", "neighbor-unshut",
            "description-removed", "description"])
    def test_c4513_a_routing_line_that_starts_or_names_one_drops_nothing(self, program):
        assert fx.for_device(INTENTS, "r3", program)["adjacencies_drop"] == []

    def test_c4513_an_adjacency_both_ends_is_dropped_once_for_its_shut_interface(self):
        got = fx.for_device(INTENTS, "r3", ["interface GigabitEthernet3", " shutdown", "exit",
                                             "router ospf 1", " passive-interface Gi3"])
        ospf = [d for d in got["adjacencies_drop"] if d["proto"] == "ospf"]
        assert [d["why"] for d in ospf] == [
            "its adjacency is on GigabitEthernet3, which the program shuts"]

    def test_identities_compare_as_the_device_prints_them(self):
        drops = [{"proto": "bgp", "address": "2001:db8:51::2"},
                 {"proto": "ospf", "rid": "10.255.1.11"}, {"proto": "ospf", "rid": ""}]
        assert fx.expected_ids(drops, "bgp") == {"2001:db8:51::2"}
        assert fx.expected_ids(drops, "ospf") == {"10.255.1.11"}, "no router-id, not expected"
        snap = {"protocols": {"bgp": {"peers": [
            {"neighbor": "2001:DB8:51::2", "established": True},
            {"neighbor": "198.51.100.1", "established": False}]}}}
        assert fx.neighbour_ids(snap, "bgp") == {"2001:db8:51::2"}


#: R5's shape (2026-10-30): this host on r1's Gi1 subnet; r1's Gi3 the only link to s1, whose
#: management address is on that link; r4 reached another way, through r1's Gi2.
R5 = {
    "r1": {"hostname": "r1", "interfaces": [
        {"name": "GigabitEthernet1", "ipv4": "198.51.100.1 255.255.255.0"},
        {"name": "GigabitEthernet2", "ipv4": "203.0.113.5 255.255.255.252"},
        {"name": "GigabitEthernet3", "ipv4": "203.0.113.1 255.255.255.252"}]},
    "s1": {"hostname": "s1", "interfaces": [
        {"name": "GigabitEthernet0/1", "ipv4": "203.0.113.2 255.255.255.252"}]},
    "r4": {"hostname": "r4", "interfaces": [
        {"name": "GigabitEthernet1", "ipv4": "203.0.113.6 255.255.255.252"}]},
}
def _s1():
    """s1's real committed intent (tests/fixtures/committed/s1.yml: RIP on, Gi0/2 at
    10.255.2.11/31), with one edit: Gi0/2's RIPng in the feature pack's field, `RCN` enabled,
    as its capture shows it hearing a next hop there (the fixture predates the field)."""
    import os

    import yaml
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "committed",
                        "s1.yml")
    with open(path, encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    for i in doc["interfaces"]:
        if i["name"] == "GigabitEthernet0/2":
            i["ripng_interface"] = [{"name": "RCN", "enable": True, "default_information": ""}]
    return doc


def _operational(name):
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "operational",
                        name)
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _s1_heard():
    """s1's real RIP and RIPng reads, as verify's snapshot holds them."""
    sources = pipeline._parse_rip_sources(_operational("s1__show_ip_protocols.txt"))
    hops = pipeline._parse_ripng_next_hops(_operational("s1__show_ipv6_rip_next_hops.txt"))
    return {"protocols": {"rip": {"count": len(sources), "sources": sources},
                          "ripng": {"count": len(hops), "next_hops": hops}}}


SHUT_GI02 = ["interface GigabitEthernet0/2", " shutdown", "exit"]


class TestRipAndRipng:
    """C2244: R5 shut r1's Gi3, which carried RIP and RIPng to s1, and the plan named neither;
    verify counts RIP's sources and RIPng's next hops, so their loss failed it."""

    def test_shutting_an_interface_drops_the_rip_sources_and_ripng_hops_on_it(self):
        got = fx.for_device({"s1": _s1()}, "s1", SHUT_GI02, host_networks=["192.0.2.0/24"])
        rip = [d for d in got["adjacencies_drop"] if d["proto"] in ("rip", "ripng")]
        assert [(d["proto"], d["via"], d.get("subnet")) for d in rip] == [
            ("rip", "GigabitEthernet0/2", "10.255.2.10/31"),
            ("ripng", "GigabitEthernet0/2", None)]
        from modules.preview_confirm import expected_part
        words = expected_part(got)["derived"]
        assert ("RIP to every source on GigabitEthernet0/2's subnet 10.255.2.10/31 drops: RIP "
                "hears its sources on GigabitEthernet0/2, which the program shuts.") in words
        assert ("RIPng to every next hop on GigabitEthernet0/2 drops: RIPng (RCN) runs on "
                "GigabitEthernet0/2, which the program shuts.") in words

    def test_a_device_whose_intent_runs_neither_has_no_rip_drop(self):
        got = fx.for_device(INTENTS, "r3", ["interface GigabitEthernet3", " shutdown", "exit"])
        assert [d for d in got["adjacencies_drop"] if d["proto"] in ("rip", "ripng")] == []
        other = fx.for_device({"s1": _s1()}, "s1", ["interface Vlan30", " shutdown", "exit"],
                              host_networks=["192.0.2.0/24"])
        assert [d for d in other["adjacencies_drop"] if d["proto"] in ("rip", "ripng")] == [], \
            "Vlan30 has no IPv4 address and no RIPng"

    def test_what_is_expected_gone_is_read_from_the_real_reads(self):
        drops = fx.for_device({"s1": _s1()}, "s1", SHUT_GI02,
                              host_networks=["192.0.2.0/24"])["adjacencies_drop"]
        heard = _s1_heard()
        assert fx.expected_gone(drops, "rip", heard) == {"10.255.2.10"}
        assert fx.expected_gone(drops, "ripng", heard) == {
            "fe80::a8c1:abff:fe56:b966@GigabitEthernet0/2"}
        vlan = [dict(d, via="Vlan10", subnet="10.10.10.0/24") for d in drops]
        assert fx.expected_gone(vlan, "rip", heard) == set(), "not on that subnet"
        assert fx.expected_gone(vlan, "ripng", heard) == {
            "fe80::e00:66ff:fe09:800a@Vlan10"}

    def _rip_world(self, world, monkeypatch, expected):  # noqa: F811
        ctx, _clock = world(_summary())
        healthy = ctx.pre_snapshots["x"]["routing_neighbors"]
        heard = dict(healthy, protocols=dict(healthy["protocols"],
                                             rip=_s1_heard()["protocols"]["rip"]))
        quiet = dict(healthy, protocols=dict(healthy["protocols"],
                                             rip={"count": 0, "sources": []}))
        ctx.pre_snapshots["x"]["routing_neighbors"] = heard
        ctx.post_snapshots["x"]["routing_neighbors"] = quiet
        monkeypatch.setattr(pipeline, "_detect_routing_neighbors", lambda _c: quiet)
        ctx.rendered_commands = {"x": SHUT_GI02}
        landed(ctx)
        if expected:
            ctx.expected_effects = {"x": {"adjacencies_drop": fx.for_device(
                {"s1": _s1()}, "s1", SHUT_GI02,
                host_networks=["192.0.2.0/24"])["adjacencies_drop"]}}
        return ctx

    def test_verify_passes_when_the_rip_source_the_plan_expected_goes(
            self, world, monkeypatch):  # noqa: F811
        ctx = self._rip_world(world, monkeypatch, expected=True)
        pipeline._stage_verify(ctx)
        assert ctx.verify_result["x"]["ok"] is True, ctx.verify_result["x"]["issues"]

    def test_the_same_loss_not_expected_still_fails(self, world, monkeypatch):  # noqa: F811
        ctx = self._rip_world(world, monkeypatch, expected=False)
        with pytest.raises(pipeline.PipelineStageError):
            pipeline._stage_verify(ctx)


MERCURY = ["198.51.100.0/24"]


class TestReachLost:
    """R5: r1's Gi3 shut through Deploy cut Mercury's only path to s1, and the plan said
    nothing, though Reload says it for a whole device (`blast_radius.radius`). The plan now
    says which devices a program's shut interfaces cut, from the same graph."""

    def test_r5_shutting_r1_gi3_cuts_s1_and_the_plan_names_the_repair_route(self):
        from modules.preview_confirm import expected_part
        got = fx.for_device(R5, "r1", ["interface GigabitEthernet3", " shutdown", "exit"],
                            host_networks=MERCURY)
        assert got["reach_lost"]["state"] == "known" and got["reach_lost"]["cut"] == ["s1"]
        words = expected_part(got)["derived"]
        lost = [w for w in words if w.startswith("Mercury loses its path to s1:")]
        assert len(lost) == 1 and "name the repair route" in lost[0]
        assert "IPv4" in lost[0], "the graph's IPv4-only limit is said where it is used"

    def test_shutting_a_link_with_another_path_cuts_nothing_and_says_nothing(self):
        from modules.preview_confirm import expected_part
        both = {**R5, "s1": {"hostname": "s1", "interfaces": [
            {"name": "GigabitEthernet0/1", "ipv4": "203.0.113.2 255.255.255.252"},
            {"name": "GigabitEthernet0/2", "ipv4": "198.51.100.21 255.255.255.0"}]}}
        got = fx.for_device(both, "r1", ["interface GigabitEthernet3", " shutdown", "exit"],
                            host_networks=MERCURY)
        assert got["reach_lost"] == {"state": "known", "cut": [], "why": got["reach_lost"]["why"]}
        assert not [w for w in expected_part(got)["derived"] if "loses its path" in w]

    def test_the_device_s_own_path_is_judged_too(self):
        own = {"r1": R5["r1"], "s1": {"hostname": "s1", "interfaces": [
            {"name": "GigabitEthernet0/1", "ipv4": "203.0.113.2 255.255.255.252"},
            {"name": "GigabitEthernet0/2", "ipv4": "192.0.2.1 255.255.255.0"}]},
            "s9": {"hostname": "s9", "interfaces": [
                {"name": "GigabitEthernet0/1", "ipv4": "192.0.2.9 255.255.255.0"}]}}
        got = fx.for_device(own, "s1", ["interface GigabitEthernet0/1", " shutdown", "exit"],
                            host_networks=MERCURY)
        assert got["reach_lost"]["cut"] == ["s1", "s9"]

    def test_a_host_on_no_device_s_subnet_is_not_known_never_none(self):
        from modules.preview_confirm import expected_part
        got = fx.for_device(R5, "r1", ["interface GigabitEthernet3", " shutdown", "exit"],
                            host_networks=["192.0.2.0/24"])
        assert got["reach_lost"]["state"] == "unknown"
        assert any(w.startswith("Whether Mercury loses its path to any device once "
                                "GigabitEthernet3 is down is not known")
                   for w in expected_part(got)["derived"])


class TestThePlanSaysIt:
    def test_the_words(self):
        from modules.preview_confirm import expected_part
        # This host on r3's and r1's subnet, so shutting Loopback1 cuts no path (this host's own
        # addresses are not the test's: given, never read).
        part = expected_part(fx.for_device(INTENTS, "r3",
                                           ["interface Loopback1", " shutdown", "exit"],
                                           host_networks=["192.0.2.0/24"]))
        assert part["derived"] == [
            "Loopback1 goes down: the program shuts it.",
            "BGP to 198.51.100.1 drops: it is sourced from Loopback1, which the program shuts."]
        assert "fails at once, without waiting for BGP's hold time" in part["unexpected"]

    def test_the_device_deploy_card_draws_expected_effects(self, deploy, monkeypatch):  # noqa: F811
        import routes.deploy as rd
        monkeypatch.setattr(rd, "_expected_effects", lambda *a, **k: fx.for_device(
            INTENTS, "r3", ["interface Loopback1", " shutdown", "exit"]))
        from tests.test_committed_before_p1 import _left
        kept = _left(deploy)
        _r, card = _get(deploy, "/v2/device/r2/deploy")
        assert _left(deploy) == kept, "drawing the deploy card committed, wrote or started"
        part = card.split('id="expected"')[1].split("</div></div>")[0]
        assert "Expected effects" in part
        assert "BGP to 198.51.100.1 drops: it is sourced from Loopback1" in part
        assert "Anything else is unexpected" in part

    def test_c2800_the_window_s_far_ends_are_said_as_the_apply_derives_them(self):
        """The planned window the apply declares before its push (`pipeline.link_window`),
        said at the preview with its far ends; unreadable intent said as the refusal it is."""
        from modules.pipeline import link_window
        from modules.preview_confirm import expected_part
        from tests.test_link_windows import ROUTED

        w = link_window("Lab", "core1", ["router ospf 1", " passive-interface Gi2",
                                         "router bgp 65000", " neighbor 192.0.2.6 shutdown"],
                        (ROUTED, ""))
        part = expected_part({"window": w})
        assert part["window"] == (
            "A planned window is declared before the push for GigabitEthernet2, "
            "GigabitEthernet3, covering the far end of each in committed intent: edge1 "
            "GigabitEthernet1, edge2 Gi1."), part
        bad = expected_part({"window": link_window(
            "Lab", "core1", ["router ospf 1", " passive-interface Gi2"],
            ({}, "host_vars/core1.yml did not parse"))})
        assert "cannot be told" in bad["window"] and "did not parse" in bad["window"]
        assert expected_part({"window": {}})["window"] == ""

    def test_c2274_the_window_says_the_devices_the_program_cuts_off(self):
        """The preview says what the apply's window holds: the devices the program cuts
        Mercury's path to, expected unreachable until the run ends; and with neither a far end
        nor a cut, that no window is declared (the apply declares none)."""
        from modules.preview_confirm import expected_part

        w = {"interfaces": ["GigabitEthernet2"], "far_ends": [], "error": "",
             "unreachable": ["sw9"]}
        assert expected_part({"window": w})["window"] == (
            "A planned window is declared before the push for GigabitEthernet2; committed "
            "intent names no far end of them; sw9 is expected unreachable until the run ends, "
            "and raised if still cut off after it.")
        assert expected_part({"window": dict(w, unreachable=[])})["window"] == (
            "No planned window is declared for GigabitEthernet2: committed intent names no "
            "far end of them.")

    def test_c2800_the_device_deploy_card_names_the_window_s_far_ends(self, deploy,  # noqa: F811
                                                                       monkeypatch):
        import modules.pipeline as P
        asked = []

        def window(list_name, host, commands, intents):
            asked.append((host, list(commands)))
            return {"device": host, "interfaces": ["GigabitEthernet2"],
                    "far_ends": [("edge1", "GigabitEthernet1")], "by": "", "error": "",
                    "why": "w"}
        monkeypatch.setattr(P, "link_window", window)
        _r, card = _get(deploy, "/v2/device/r2/deploy")
        part = card.split('id="expected"')[1].split("</div></div>")[0]
        assert asked and asked[0][0] == "r2", asked
        assert ("A planned window is declared before the push for GigabitEthernet2, covering "
                "the far end of each in committed intent: edge1 GigabitEthernet1.") in part, part


class TestVerifyHonoursThem:
    """r3's real BGP table: its IPv4 session to 198.51.100.1 Idle after the change."""

    def test_a_session_the_plan_expected_to_drop_is_not_a_failure(self, world):  # noqa: F811
        ctx, clock = world(_summary("Idle"))
        ctx.rendered_commands = {"x": ["interface Loopback1", " shutdown", "exit"]}
        landed(ctx)                             # the program landed (C732 reads it back)
        ctx.expected_effects = {"x": {"adjacencies_drop": [
            {"proto": "bgp", "address": "198.51.100.1", "why": "sourced from Loopback1"}]}}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["ok"] is True, v["issues"]
        assert v["bgp_watch"]["before"] == 1, "the hold watch counts the session that stays"

    def test_c4513_a_session_a_routing_line_ends_is_not_a_failure(self, world):  # noqa: F811
        """C4513 through verify: `neighbor X shutdown` shuts no interface, and the session it
        ends is derived as expected, so its loss passes as the plan said."""
        program = ["router bgp 65001", " neighbor 198.51.100.1 shutdown"]
        ctx, clock = world(_summary("Idle"))
        ctx.rendered_commands = {"x": program}
        landed(ctx)
        ctx.expected_effects = {"x": fx.for_device(INTENTS, "r3", program)}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["ok"] is True, v["issues"]

    def test_the_same_drop_not_expected_still_fails(self, world):  # noqa: F811
        ctx, clock = world(_summary("Idle"))
        # A line that can reach a BGP session: a description cannot (R3, the operator,
        # 2026-11-14; `verify_scope.bgp_reach`), so its hold time is no longer watched.
        ctx.rendered_commands = {"x": ["interface Loopback9", " bandwidth 1000", "exit"]}
        with pytest.raises(pipeline.PipelineStageError):
            pipeline._stage_verify(ctx)
