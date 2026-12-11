"""0.1.2's owner rule in the started app, end to end on the controller's own Ryu (4.34): the app
booted as ryu-manager boots it, two switches' port and flow replies handed to its handlers as
real OpenFlow 1.3 messages, and every message it sends recorded. Switch A holds another owner's
flow (cookie 0) on a key the app wants, steering to the controller as the app would: nothing is
sent on that key, and /health names it in place. Switch B holds a cookie-0 flow on that key
doing something else: no ADD replaces it, and /health names the conflict as a problem. 0.1.1
read only its own cookie, so it would have sent the ADD on both.
"""

from types import SimpleNamespace

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager
from ryu.ofproto import ofproto_v1_3 as ofp
from ryu.ofproto import ofproto_v1_3_parser as parser

import blacklist_logic as L
import dns_blacklist as M

A, B = 122194252375, 122194252376
CONFIG = {"switches": {str(A): {"forward_table": 0}, str(B): {"forward_table": 0}}}
WANT = L.desired_flows(0, [1])
KEY = sorted(WANT)[0]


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
    table, priority, match = KEY
    return parser.OFPFlowStats(
        table_id=table, duration_sec=0, duration_nsec=0, priority=priority, idle_timeout=0,
        hard_timeout=0, flags=0, cookie=0, packet_count=0, byte_count=0,
        match=parser.OFPMatch(**dict(match)),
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
        app = next(a for a in manager.applications.values() if isinstance(a, M.DnsBlacklist))
        switches = {A: _Switch(A), B: _Switch(B)}
        held = {A: _held(ofp.OFPP_CONTROLLER), B: _held(9)}
        for dpid, dp in sorted(switches.items()):
            app.datapaths[dpid] = dp
            app._read(dp)                                        # as on its connect
            reads = [m for m in dp.sent if isinstance(m, parser.OFPFlowStatsRequest)]
            assert [(m.cookie, m.cookie_mask) for m in reads] == [(0, 0)]   # every owner's
            # 0.1.3: each reply carries its request's xid, as a switch's does.
            ports = [m for m in dp.sent if isinstance(m, parser.OFPPortDescStatsRequest)]
            app._port_desc(SimpleNamespace(msg=SimpleNamespace(
                datapath=dp, xid=ports[-1].xid, flags=0,
                body=[SimpleNamespace(port_no=1, state=0, config=0)])))
            app._flow_stats(SimpleNamespace(msg=SimpleNamespace(
                datapath=dp, xid=reads[-1].xid, body=[held[dpid]], flags=0)))

        for dpid, dp in sorted(switches.items()):
            assert KEY not in dp.adds(), dpid                    # never taken over
            assert sorted(dp.adds()) == sorted(k for k in WANT if k != KEY), dpid
        health = app.health()
        where = "table %d priority %d %s" % (KEY[0], KEY[1], dict(KEY[2]))
        assert health["in_place"] == {str(A): ["%s is in place, held by another owner (cookie "
                                               "0x0) with the same actions" % where]}
        assert health["problems"] == ["switch %d: %s is held by another owner (cookie 0x0): "
                                      "left as it is" % (B, where)]
    finally:
        manager.close()
        app_manager.AppManager._instance = None
        app_manager.SERVICE_BRICKS.clear()
        M.HAVE_SDK, M.mercury_app = sdk
