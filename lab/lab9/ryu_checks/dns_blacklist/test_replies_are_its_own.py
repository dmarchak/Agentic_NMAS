"""0.1.3's reply rule in the started app, on the controller's own Ryu (4.34) (C3938): Ryu hands
every app every reply, Mercury's REST reads of a switch included. A port-description or
flow-stats reply answering another sender's read is counted and left: the switch is not
reconciled from it and nothing is sent. The app's own read's reply is taken.
"""

from types import SimpleNamespace

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager
from ryu.ofproto import ofproto_v1_3 as ofp
from ryu.ofproto import ofproto_v1_3_parser as parser

import dns_blacklist as M

A = 122194252375
CONFIG = {"switches": {str(A): {"forward_table": 0}}}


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

    def asked(self, kind):
        return [m.xid for m in self.sent if isinstance(m, kind)][-1]


def _reply(dp, xid, body):
    return SimpleNamespace(msg=SimpleNamespace(datapath=dp, xid=xid, body=body, flags=0))


def test_a_reply_to_another_senders_read_is_counted_and_left():
    sdk = (M.HAVE_SDK, getattr(M, "mercury_app", None))
    cfg.CONF(args=[], project="ryu")
    M.HAVE_SDK, M.mercury_app = True, _StartConfig
    app_manager.AppManager._instance = None
    manager = app_manager.AppManager.get_instance()
    try:
        manager.load_apps([M.__name__])
        manager.instantiate_apps(**manager.create_contexts())
        app = next(a for a in manager.applications.values() if isinstance(a, M.DnsBlacklist))
        dp = _Switch(A)
        app.datapaths[A] = dp
        app._read(dp)
        app._port_desc(_reply(dp, 900, [SimpleNamespace(port_no=7, state=0, config=0)]))
        app._flow_stats(_reply(dp, 901, []))     # Mercury's reads: not this app's
        assert A not in app.ports_read and A not in app.flows_read
        assert app.counters["replies_of_others"] == 2
        sent = len(dp.sent)

        app._port_desc(_reply(dp, dp.asked(parser.OFPPortDescStatsRequest),
                              [SimpleNamespace(port_no=1, state=0, config=0)]))
        app._flow_stats(_reply(dp, dp.asked(parser.OFPFlowStatsRequest), []))
        assert A in app.ports_read and A in app.flows_read
        assert app.up_ports[A] == {1}            # its own read's, not the other sender's 7
        assert len(dp.sent) > sent               # reconciled from its own read
        assert app.read_xids[A] == set()

        sent = len(dp.sent)
        app._flow_stats(_reply(dp, 902, []))     # another read after: left
        assert len(dp.sent) == sent and app.counters["replies_of_others"] == 3
    finally:
        manager.close()
        app_manager.AppManager._instance = None
        app_manager.SERVICE_BRICKS.clear()
        M.HAVE_SDK, M.mercury_app = sdk
