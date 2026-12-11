"""1.0.3's reply rule in the started app, on the controller's own Ryu (4.34) (C3938): Ryu hands
every app every reply. A flow-stats reply answering another sender's read (Mercury's
`GET /stats/flow/<dpid>` through Ryu's REST) while the app's own read is in flight is counted
and left, never mixed into the app's read; the app's own reply completes its read.
"""

from types import SimpleNamespace

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager
from ryu.ofproto import ofproto_v1_3 as ofp
from ryu.ofproto import ofproto_v1_3_parser as parser

import switch_quirks as M

ARISTA = 122194252375
CONFIG = {"switches": {str(ARISTA): {"forward_table": 0, "punt_table": 0, "meter_table": 0}}}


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


def _foreign_flow():
    """A flow another owner holds, as Mercury's read through Ryu's REST would return it."""
    return parser.OFPFlowStats(
        table_id=0, duration_sec=0, duration_nsec=0, priority=4242, idle_timeout=0,
        hard_timeout=0, flags=0, cookie=0x9999, packet_count=0, byte_count=0,
        match=parser.OFPMatch(eth_type=0x0800), instructions=[])


def test_another_senders_reply_while_its_read_is_in_flight_is_left():
    sdk = (M.HAVE_SDK, getattr(M, "mercury_app", None))
    cfg.CONF(args=[], project="ryu")
    M.HAVE_SDK, M.mercury_app = True, _StartConfig
    app_manager.AppManager._instance = None
    manager = app_manager.AppManager.get_instance()
    try:
        manager.load_apps([M.__name__])
        manager.instantiate_apps(**manager.create_contexts())
        app = next(a for a in manager.applications.values() if isinstance(a, M.SwitchQuirks))
        dp = _Switch(ARISTA)
        app._state_change(SimpleNamespace(datapath=dp, state=M.MAIN_DISPATCHER))
        own = app.read_xid[ARISTA]
        assert ARISTA in app.reading

        app._flow_stats(SimpleNamespace(msg=SimpleNamespace(
            datapath=dp, xid=own + 100, body=[_foreign_flow()], flags=0)))
        assert app.reading[ARISTA] == [] and ARISTA not in app.reconciled
        assert app.counters["replies_of_others"] == 1

        app._flow_stats(SimpleNamespace(msg=SimpleNamespace(
            datapath=dp, xid=own, body=[], flags=0)))
        assert ARISTA in app.reconciled and ARISTA not in app.reading
    finally:
        manager.close()
        app_manager.AppManager._instance = None
        app_manager.SERVICE_BRICKS.clear()
        M.HAVE_SDK, M.mercury_app = sdk
