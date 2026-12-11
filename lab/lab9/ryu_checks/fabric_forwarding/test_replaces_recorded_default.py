"""0.3.3's exception in the started app, end to end on the controller's own Ryu (4.34): the app
booted as ryu-manager boots it, a switch's description, flow replies and errors handed to its
handlers as real OpenFlow 1.3 messages, and every message it sends recorded. On a K.16.02
3500yl (the HP's tables as read 2026-11-17 21:11 UTC) the recorded table 200 drop is replaced
by the app's miss and /health names it under replaced_default, once; on another train, or with
its description refused or not yet answered, the flow is left and a conflict; an Arista's
reconcile is as before.
"""

from types import SimpleNamespace

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager
from ryu.ofproto import ofproto_v1_3 as ofp
from ryu.ofproto import ofproto_v1_3_parser as parser

import fabric_logic as L
import fabric_forwarding as M

HPSW, ARISTA = 56295116374350528, 122194252375
CONFIG = {"switches": {str(HPSW): {"forward_table": 100, "punt_table": 200},
                       str(ARISTA): {"forward_table": 0, "punt_table": 0}}}
HP_DESC = (b"HP", b"Switch 3500yl-24G", b"K.16.02.0020")
ARISTA_DESC = (b"Arista Networks", b"DCS-7050Q-16 (16 QSFP+ +8 SFP 40Gb 1RU)",
               b"4.17.0F (Indigo-2 OpenFlow)")
MISS_HP = (200, 0, ())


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

    def desc_xid(self):
        return [m.xid for m in self.sent if isinstance(m, parser.OFPDescStatsRequest)][-1]


def _stat(table, priority, instructions, cookie=0, **match):
    return parser.OFPFlowStats(
        table_id=table, duration_sec=0, duration_nsec=0, priority=priority, idle_timeout=0,
        hard_timeout=0, flags=0, cookie=cookie, packet_count=0, byte_count=0,
        match=parser.OFPMatch(**match), instructions=instructions)


#: The HP's own flows as read 2026-11-17 21:11 UTC, but switch_quirks' and fabric's.
HP_FLOWS = [
    _stat(0, 0, [parser.OFPInstructionGotoTable(100)]),
    _stat(100, 0, [parser.OFPInstructionGotoTable(200)]),
    _stat(200, 60000, [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, [
        parser.OFPActionOutput(ofp.OFPP_CONTROLLER)])], eth_type=0x88cc),
    _stat(200, 0, []),                                       # the recorded drop
]


class _App:
    def __enter__(self):
        self.sdk = (M.HAVE_SDK, getattr(M, "mercury_app", None))
        cfg.CONF(args=[], project="ryu")
        M.HAVE_SDK, M.mercury_app = True, _StartConfig
        app_manager.AppManager._instance = None
        self.manager = app_manager.AppManager.get_instance()
        self.manager.load_apps([M.__name__])
        self.manager.instantiate_apps(**self.manager.create_contexts())
        return next(a for a in self.manager.applications.values()
                    if isinstance(a, M.FabricForwarding))

    def __exit__(self, *_exc):
        self.manager.close()
        app_manager.AppManager._instance = None
        app_manager.SERVICE_BRICKS.clear()
        M.HAVE_SDK, M.mercury_app = self.sdk


def _connect(app, dpid):
    dp = _Switch(dpid)
    app.datapaths[dpid] = dp
    app._read(dp)
    return dp


def _describe(app, dp, desc):
    # 0.3.4: each reply carries its request's xid, as a switch's does; the app takes only its own.
    app._desc(SimpleNamespace(msg=SimpleNamespace(
        datapath=dp, xid=dp.desc_xid(), flags=0, body=SimpleNamespace(
            mfr_desc=desc[0], hw_desc=desc[1], sw_desc=desc[2], serial_num=b"", dp_desc=b""))))


def _flows(app, dp, stats):
    xid = [m.xid for m in dp.sent if isinstance(m, parser.OFPFlowStatsRequest)][-1]
    app._flow_stats(SimpleNamespace(msg=SimpleNamespace(datapath=dp, xid=xid, body=stats,
                                                        flags=0)))


def _conflict(dpid):
    return ("switch %d: table 200 priority 0 match {} is held by cookie 0x0, another owner's: "
            "not overwritten" % dpid)


def test_the_k_16_02_hps_recorded_drop_is_replaced_once_and_named():
    with _App() as app:
        dp = _connect(app, HPSW)
        assert isinstance(dp.sent[0], parser.OFPDescStatsRequest)    # asked first
        _describe(app, dp, HP_DESC)
        _flows(app, dp, HP_FLOWS)
        assert dp.adds().count(MISS_HP) == 1
        miss = [m for m in dp.sent if isinstance(m, parser.OFPFlowMod)
                and (m.table_id, m.priority) == (200, 0)][0]
        assert miss.cookie == L.cookie(L.MISS)
        health = app.health()
        assert _conflict(HPSW) not in health["problems"]
        got = health["replaced_default"][str(HPSW)]
        assert [(r["table"], r["priority"], r["match"]) for r in got] == [(200, 0, {})]
        assert "recorded factory default (cookie 0x0, no actions (a drop))" in got[0]["words"]
        app._recompute("again")                                      # nothing sent twice
        assert dp.adds().count(MISS_HP) == 1
        assert app.health()["replaced_default"] == health["replaced_default"]


def test_a_flow_the_app_already_holds_on_the_recorded_key_is_still_named():
    with _App() as app:
        dp = _connect(app, HPSW)
        _describe(app, dp, HP_DESC)
        own_miss = _stat(200, 0, [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, [
            parser.OFPActionOutput(ofp.OFPP_CONTROLLER)])], cookie=L.cookie(L.MISS))
        _flows(app, dp, HP_FLOWS[:3] + [own_miss])
        assert MISS_HP not in dp.adds()
        got = app.health()["replaced_default"][str(HPSW)]
        assert [(r["table"], r["priority"]) for r in got] == [(200, 0)]
        assert "held by this app's flow, replaced before this read" in got[0]["words"]


def test_another_train_leaves_the_drop_and_names_the_conflict():
    with _App() as app:
        dp = _connect(app, HPSW)
        _describe(app, dp, (b"HP", b"Switch 3500yl-24G", b"KB.16.02.0020"))
        _flows(app, dp, HP_FLOWS)
        assert MISS_HP not in dp.adds()
        health = app.health()
        assert _conflict(HPSW) in health["problems"] and "replaced_default" not in health


def test_a_refused_description_read_applies_no_record_and_says_so():
    with _App() as app:
        dp = _connect(app, HPSW)
        msg = SimpleNamespace(datapath=SimpleNamespace(id=HPSW), xid=dp.desc_xid(), type=1,
                              code=2)
        app._error(SimpleNamespace(msg=msg))
        _flows(app, dp, HP_FLOWS)
        assert MISS_HP not in dp.adds()
        health = app.health()
        assert _conflict(HPSW) in health["problems"]
        assert not any("refused:" in p for p in health["problems"])
        assert health["identity_unread"] == {str(HPSW): (
            "its description read was refused (type 1 code 2): no recorded factory default "
            "applies")}


def test_a_description_answered_after_the_flows_replaces_then():
    with _App() as app:
        dp = _connect(app, HPSW)
        _flows(app, dp, HP_FLOWS)                                    # not described yet
        assert MISS_HP not in dp.adds()
        assert _conflict(HPSW) in app.health()["problems"]
        _describe(app, dp, HP_DESC)
        assert dp.adds().count(MISS_HP) == 1
        assert _conflict(HPSW) not in app.health()["problems"]


def test_an_aristas_reconcile_is_as_before():
    with _App() as app:
        dp = _connect(app, ARISTA)
        _describe(app, dp, ARISTA_DESC)
        lldp = _stat(0, 65535, [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, [
            parser.OFPActionOutput(ofp.OFPP_CONTROLLER)])], eth_type=0x88cc,
            eth_dst="01:80:c2:00:00:0e")
        own_miss = _stat(0, 0, [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, [
            parser.OFPActionOutput(ofp.OFPP_CONTROLLER)])], cookie=L.cookie(L.MISS))
        _flows(app, dp, [lldp, own_miss])
        assert (0, 0, ()) not in dp.adds()                           # its own miss, kept
        assert (0, 10, (("eth_type", L.ETH_ARP),)) in dp.adds()
        health = app.health()
        assert "replaced_default" not in health and "identity_unread" not in health
        assert health["problems"] == []
