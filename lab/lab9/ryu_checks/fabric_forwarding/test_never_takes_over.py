"""0.3.2's owner rule in the started app, end to end on the controller's own Ryu (4.34): the app
booted as ryu-manager boots it, two switches' flow replies handed to its handler as real
OpenFlow 1.3 messages, and every message it sends recorded. Switch A holds another owner's flow
(cookie 0) on the ARP punt key, to the controller as the app would: nothing is sent on that
key, and /health names it in place. Switch B holds a cookie-0 flow on that key doing something
else: no ADD replaces it, and /health names the conflict as a problem.
"""

from types import SimpleNamespace

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager
from ryu.ofproto import ofproto_v1_3 as ofp
from ryu.ofproto import ofproto_v1_3_parser as parser

import fabric_logic as L
import fabric_forwarding as M

A, B = 122194252375, 122194252376
CONFIG = {"switches": {str(A): {"forward_table": 0, "punt_table": 0},
                       str(B): {"forward_table": 0, "punt_table": 0}}}
ARP_KEY = (0, L.PRIORITY[L.ARP], (("eth_type", L.ETH_ARP),))


class _StartConfig:
    @staticmethod
    def start_config(name, version):
        return {"ok": True, "path": "/opt/ryu-apps/%s/%s.config.json" % (name, version),
                "config": CONFIG}


class _Switch:
    def __init__(self, dpid):
        self.id, self.ofproto, self.ofproto_parser, self.sent, self._xid = \
            dpid, ofp, parser, [], 0

    def send_msg(self, msg):                     # as Ryu's Datapath.send_msg: the xid set
        if msg.xid is None:
            self._xid += 1
            msg.set_xid(self._xid)
        self.sent.append(msg)

    def adds(self):
        return [(m.table_id, m.priority, tuple(sorted(m.match.items()))) for m in self.sent
                if isinstance(m, parser.OFPFlowMod) and m.command == ofp.OFPFC_ADD]


def _held(output_port):
    return parser.OFPFlowStats(
        table_id=ARP_KEY[0], duration_sec=0, duration_nsec=0, priority=ARP_KEY[1],
        idle_timeout=0, hard_timeout=0, flags=0, cookie=0, packet_count=0, byte_count=0,
        match=parser.OFPMatch(eth_type=L.ETH_ARP),
        instructions=[parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS,
                                                   [parser.OFPActionOutput(output_port)])])


def test_another_owners_flow_is_left_alone_whether_in_place_or_a_conflict():
    sdk = (M.HAVE_SDK, getattr(M, "mercury_app", None))
    cfg.CONF(args=[], project="ryu")
    M.HAVE_SDK, M.mercury_app = True, _StartConfig
    app_manager.AppManager._instance = None
    manager = app_manager.AppManager.get_instance()
    try:
        manager.load_apps([M.__name__])
        manager.instantiate_apps(**manager.create_contexts())
        app = next(a for a in manager.applications.values()
                   if isinstance(a, M.FabricForwarding))
        switches = {A: _Switch(A), B: _Switch(B)}
        held = {A: _held(ofp.OFPP_CONTROLLER), B: _held(9)}
        for dpid, dp in sorted(switches.items()):
            app.datapaths[dpid] = dp
            app._read(dp)                        # 0.3.4: a reply answers the app's own read
            xid = [m.xid for m in dp.sent if isinstance(m, parser.OFPFlowStatsRequest)][-1]
            app._flow_stats(SimpleNamespace(msg=SimpleNamespace(
                datapath=dp, xid=xid, body=[held[dpid]], flags=0)))

        for dpid, dp in sorted(switches.items()):
            assert dp.adds(), dpid                               # the app's other punts went
            assert ARP_KEY not in dp.adds(), dpid                # never taken over
        health = app.health()
        where = "table 0 priority 10 match {'eth_type': %d}" % L.ETH_ARP
        assert health["in_place"] == {str(A): ["%s is in place, held by cookie 0x0, another "
                                               "owner's, with the same actions" % where]}
        assert "switch %d: %s is held by cookie 0x0, another owner's: not overwritten" \
            % (B, where) in health["problems"]
        assert not any(str(A) in p and "held by" in p for p in health["problems"])
    finally:
        manager.close()
        app_manager.AppManager._instance = None
        app_manager.SERVICE_BRICKS.clear()
        M.HAVE_SDK, M.mercury_app = sdk
