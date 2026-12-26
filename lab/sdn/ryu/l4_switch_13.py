"""A learning switch whose flows match L4 (lab environment, not product: PHASE8_PLAN 17.6).

Ryu's simple_switch_13 installs flows on in_port, eth_src and eth_dst, so a port scan is one
flow and invisible in flow data. This one installs, for TCP and UDP over IPv4 and IPv6, a flow
per (in_port, source, destination, ip_proto, L4 destination port), idle-timed so a scan leaves
one flow per probed port for a while.

**No flow it installs covers another destination port** (C1920: a ping first learned the pair at
L2, and every later packet of the pair, a SYN scan's included, matched that pair-wide flow and
was invisible per port). Another IP protocol (ICMP, ICMPv6, GRE, ...) is learned per pair AND
protocol; a packet that is not IP (ARP, ...) per MAC pair AND its ethertype, so IP never matches
it; an IP packet whose protocol or port cannot be read (a fragment, an IPv6 extension header
before an unknown protocol) is forwarded by packet-out and learned as no flow (`fields`).
Run by the lab's container (lab/sdn/ryu/Dockerfile) beside ryu.app.ofctl_rest."""
from ryu.app import simple_switch_13
from ryu.controller import ofp_event
from ryu.controller.handler import MAIN_DISPATCHER, set_ev_cls
from ryu.lib.packet import ethernet, ether_types, icmpv6, ipv4, ipv6, packet, tcp, udp
from ryu.ofproto import inet

#: Seconds a flow it learns stays without traffic: long enough for two flow-table reads.
L4_IDLE = 30


def fields(in_port, eth, ip4=None, ip6=None, tcp_=None, udp_=None, icmp6=None):
    """The match a packet is learned by, as OFPMatch's keyword arguments, or None to forward it
    and learn no flow: never a flow that would also match another destination port (C1920).
    *eth* the packet's ethernet header; the rest each header the packet carries, or None."""
    if ip4 is None and ip6 is None:
        if eth.ethertype in (ether_types.ETH_TYPE_IP, ether_types.ETH_TYPE_IPV6):
            return None                       # IP whose header did not parse: no flow
        return {"in_port": in_port, "eth_type": eth.ethertype, "eth_src": eth.src,
                "eth_dst": eth.dst}
    if ip4 is not None:
        out = {"in_port": in_port, "eth_type": ether_types.ETH_TYPE_IP, "ipv4_src": ip4.src,
               "ipv4_dst": ip4.dst}
        proto = ip4.proto
    else:
        out = {"in_port": in_port, "eth_type": ether_types.ETH_TYPE_IPV6, "ipv6_src": ip6.src,
               "ipv6_dst": ip6.dst}
        # The upper protocol as the switch reads it (after any extension header), from the
        # header that parsed; one that did not parse is no flow.
        proto = (inet.IPPROTO_TCP if tcp_ is not None else inet.IPPROTO_UDP
                 if udp_ is not None else inet.IPPROTO_ICMPV6 if icmp6 is not None else None)
        if proto is None:
            return None
    if proto == inet.IPPROTO_TCP:
        return dict(out, ip_proto=proto, tcp_dst=tcp_.dst_port) if tcp_ is not None else None
    if proto == inet.IPPROTO_UDP:
        return dict(out, ip_proto=proto, udp_dst=udp_.dst_port) if udp_ is not None else None
    return dict(out, ip_proto=proto)


class L4Switch13(simple_switch_13.SimpleSwitch13):
    """simple_switch_13, with TCP and UDP learned per destination port and nothing pair-wide."""

    def add_flow(self, datapath, priority, match, actions, buffer_id=None, idle=0):
        ofproto, parser = datapath.ofproto, datapath.ofproto_parser
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        kw = {"datapath": datapath, "priority": priority, "match": match,
              "instructions": inst, "idle_timeout": idle}
        if buffer_id is not None:
            kw["buffer_id"] = buffer_id
        datapath.send_msg(parser.OFPFlowMod(**kw))

    # Ryu registers a handler by this decorator on the method itself: an override without it
    # is never called.
    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        msg = ev.msg
        datapath, parser = msg.datapath, msg.datapath.ofproto_parser
        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return                            # simple_switch_13 ignores LLDP too
        in_port = msg.match["in_port"]
        match = fields(in_port, eth, pkt.get_protocol(ipv4.ipv4), pkt.get_protocol(ipv6.ipv6),
                       pkt.get_protocol(tcp.tcp), pkt.get_protocol(udp.udp),
                       pkt.get_protocol(icmpv6.icmpv6))
        dpid = datapath.id
        self.mac_to_port.setdefault(dpid, {})[eth.src] = in_port
        out_port = self.mac_to_port[dpid].get(eth.dst, datapath.ofproto.OFPP_FLOOD)
        actions = [parser.OFPActionOutput(out_port)]
        if match is not None and out_port != datapath.ofproto.OFPP_FLOOD:
            self.add_flow(datapath, 2, parser.OFPMatch(**match), actions, idle=L4_IDLE)
        data = msg.data if msg.buffer_id == datapath.ofproto.OFP_NO_BUFFER else None
        datapath.send_msg(parser.OFPPacketOut(datapath=datapath, buffer_id=msg.buffer_id,
                                              in_port=in_port, actions=actions, data=data))
