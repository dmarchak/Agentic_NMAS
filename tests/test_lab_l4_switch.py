"""The lab's Ryu application learns nothing pair-wide (C1920; lab/sdn/ryu/l4_switch_13.py, lab
environment, not product).

Measured by the SDN Lab 8 agent on the real controller and Mininet (2026-10-27): a ping between
two hosts was learned at L2 (in_port, eth_src, eth_dst), so every later packet of the pair, a
SYN scan's included, matched that one flow and the scan was invisible per port. `fields` is the
match a packet is learned by; Ryu is not installed where the suite runs (the lab's container
holds it, Python 3.9), so its imports are stood in for with the constants the module reads, and
the headers are the attributes Ryu's parsed packets carry (`src`, `dst`, `proto`, `nxt`,
`dst_port`, `ethertype`).

- TCP and UDP, over IPv4 and IPv6, are learned per destination port;
- another IP protocol (ICMP, ICMPv6) per pair AND protocol, so a later TCP packet of the pair
  matches no flow and comes to the controller;
- a packet that is not IP (ARP) per MAC pair AND its ethertype, never matching IP;
- an IP packet whose transport did not parse (a fragment, an IPv6 extension before an unknown
  protocol) learns no flow at all;
- and no match the application can return leaves out both the ethertype and the protocol or
  port, the property the incident broke.
"""
import importlib.util
import os
import sys
import types
from types import SimpleNamespace as NS

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "lab", "sdn", "ryu", "l4_switch_13.py")

ETH_IP, ETH_IPV6, ETH_ARP, ETH_LLDP = 0x0800, 0x86DD, 0x0806, 0x88CC
TCP, UDP, ICMP, ICMPV6 = 6, 17, 1, 58


@pytest.fixture
def app(monkeypatch):
    """The application, its Ryu imports stood in for."""
    def mod(name, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, m)
        return m

    mod("ryu")
    mod("ryu.app", simple_switch_13=mod("ryu.app.simple_switch_13",
                                         SimpleSwitch13=type("SimpleSwitch13", (), {})))
    mod("ryu.controller", ofp_event=mod("ryu.controller.ofp_event", EventOFPPacketIn=object))
    mod("ryu.controller.handler", MAIN_DISPATCHER="main", set_ev_cls=lambda *a: (lambda f: f))
    ether_types = mod("ryu.lib.packet.ether_types", ETH_TYPE_IP=ETH_IP, ETH_TYPE_IPV6=ETH_IPV6,
                      ETH_TYPE_LLDP=ETH_LLDP)
    mod("ryu.lib")
    mod("ryu.lib.packet", ether_types=ether_types,
        **{n: mod(f"ryu.lib.packet.{n}") for n in ("ethernet", "icmpv6", "ipv4", "ipv6",
                                                    "packet", "tcp", "udp")})
    mod("ryu.ofproto", inet=mod("ryu.ofproto.inet", IPPROTO_TCP=TCP, IPPROTO_UDP=UDP,
                                IPPROTO_ICMPV6=ICMPV6))
    spec = importlib.util.spec_from_file_location("lab_l4_switch_13", APP)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ETH = NS(ethertype=ETH_IP, src="02:00:00:00:00:01", dst="02:00:00:00:00:02")
ETH6 = NS(ethertype=ETH_IPV6, src=ETH.src, dst=ETH.dst)
V4 = NS(src="192.0.2.1", dst="192.0.2.2", proto=TCP)
V6 = NS(src="2001:db8::1", dst="2001:db8::2", nxt=TCP)


def _with(header, **changed):
    """*header* with *changed* fields."""
    return NS(**dict(vars(header), **changed))


class TestEachPacketIsLearnedByWhatItIs:
    def test_tcp_and_udp_over_ipv4_per_destination_port(self, app):
        assert app.fields(3, ETH, V4, tcp_=NS(dst_port=22)) == {
            "in_port": 3, "eth_type": ETH_IP, "ipv4_src": "192.0.2.1", "ipv4_dst": "192.0.2.2",
            "ip_proto": TCP, "tcp_dst": 22}
        assert app.fields(3, ETH, _with(V4,proto=UDP), udp_=NS(dst_port=53))[
            "udp_dst"] == 53

    def test_tcp_and_udp_over_ipv6_per_destination_port(self, app):
        assert app.fields(3, ETH6, ip6=V6, tcp_=NS(dst_port=443)) == {
            "in_port": 3, "eth_type": ETH_IPV6, "ipv6_src": "2001:db8::1",
            "ipv6_dst": "2001:db8::2", "ip_proto": TCP, "tcp_dst": 443}
        # The protocol is the transport that parsed, not the first next header (an extension
        # header first, as MLD's hop-by-hop is, still learns UDP by its port).
        got = app.fields(3, ETH6, ip6=_with(V6,nxt=0), udp_=NS(dst_port=547))
        assert (got["ip_proto"], got["udp_dst"]) == (UDP, 547)

    def test_a_ping_is_learned_per_pair_and_protocol_never_pair_wide(self, app):
        """C1920's case: the ping first, then the scan's SYN, which must not match the ping's
        flow."""
        ping = app.fields(3, ETH, _with(V4,proto=ICMP))
        assert ping == {"in_port": 3, "eth_type": ETH_IP, "ipv4_src": "192.0.2.1",
                        "ipv4_dst": "192.0.2.2", "ip_proto": ICMP}
        syn = app.fields(3, ETH, V4, tcp_=NS(dst_port=8080))
        assert ping["ip_proto"] != syn["ip_proto"], "the SYN matches no flow the ping made"
        ping6 = app.fields(3, ETH6, ip6=_with(V6,nxt=ICMPV6), icmp6=NS())
        assert ping6["ip_proto"] == ICMPV6 and "tcp_dst" not in ping6

    def test_arp_is_learned_by_its_ethertype_so_ip_never_matches_it(self, app):
        arp = NS(ethertype=ETH_ARP, src=ETH.src, dst=ETH.dst)
        assert app.fields(3, arp) == {"in_port": 3, "eth_type": ETH_ARP,
                                      "eth_src": ETH.src, "eth_dst": ETH.dst}

    @pytest.mark.parametrize("kw", [
        {"eth": ETH, "ip4": V4},                                     # TCP, no TCP header
        {"eth": ETH, "ip4": _with(V4,proto=UDP)},             # UDP, no UDP header
        {"eth": ETH6, "ip6": _with(V6,nxt=0)},                # IPv6, nothing parsed
        {"eth": ETH},                                                # IP, its header unread
        {"eth": ETH6},
    ], ids=["tcp-fragment", "udp-fragment", "v6-unknown", "v4-unparsed", "v6-unparsed"])
    def test_ip_whose_transport_did_not_parse_learns_no_flow(self, app, kw):
        assert app.fields(3, **kw) is None

    def test_no_match_it_returns_is_pair_wide(self, app):
        """The property the incident broke, over every shape above: a match names its
        ethertype, and an IP match its protocol, with the port wherever it is TCP or UDP."""
        cases = [app.fields(3, ETH, V4, tcp_=NS(dst_port=1)),
                 app.fields(3, ETH, _with(V4,proto=UDP), udp_=NS(dst_port=1)),
                 app.fields(3, ETH, _with(V4,proto=ICMP)),
                 app.fields(3, ETH6, ip6=V6, tcp_=NS(dst_port=1)),
                 app.fields(3, ETH6, ip6=V6, icmp6=NS()),
                 app.fields(3, NS(ethertype=ETH_ARP, src=ETH.src, dst=ETH.dst))]
        for m in cases:
            assert "eth_type" in m, m
            if m["eth_type"] in (ETH_IP, ETH_IPV6):
                assert "ip_proto" in m, m
                if m["ip_proto"] in (TCP, UDP):
                    assert "tcp_dst" in m or "udp_dst" in m, m
