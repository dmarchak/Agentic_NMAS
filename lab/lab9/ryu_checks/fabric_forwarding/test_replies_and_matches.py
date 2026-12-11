"""0.3.4's two rules in the started app, on the controller's own Ryu (4.34): the app booted as
ryu-manager boots it, replies and errors handed to its handlers as real OpenFlow 1.3 messages,
and every message it sends recorded.

- C3938: Ryu hands every app every reply. A flow-stats, description or port-description reply
  answering another sender's read (Mercury's `GET /stats/flow/<dpid>` through Ryu's REST) is
  counted and left: no rebuild, no recompute, nothing sent. Its own read's reply is taken.
- C3936: both Aristas refuse a flow matching `ipv6_dst` with type 4 code 0 (OFPET_BAD_MATCH),
  measured 2026-11-17. The refused flow is never sent again, its own read or a recompute
  after; /health stays ok and names the switch under cannot_match; an IPv4 host's flow goes as
  before.
"""

from types import SimpleNamespace

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager
from ryu.ofproto import ofproto_v1_3 as ofp
from ryu.ofproto import ofproto_v1_3_parser as parser

import fabric_forwarding as M

ARISTA = 122194252375
CONFIG = {"switches": {str(ARISTA): {"forward_table": 0, "punt_table": 0}}}
ARISTA_DESC = (b"Arista Networks", b"DCS-7050Q-16 (16 QSFP+ +8 SFP 40Gb 1RU)",
               b"4.17.0F (Indigo-2 OpenFlow)")
V6_HOST, V4_HOST = "fe80::76e7:459d:472a:2ba2", "192.0.2.105"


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

    def adds(self, field):
        return [m for m in self.sent if isinstance(m, parser.OFPFlowMod)
                and m.command == ofp.OFPFC_ADD and field in dict(m.match.items())]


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


def _reply(dp, xid, body):
    return SimpleNamespace(msg=SimpleNamespace(datapath=dp, xid=xid, body=body, flags=0))


def _read(app, dp):
    """The switch connected and read: its description, ports (5 up) and flows (none)."""
    app.datapaths[dp.id] = dp
    app._read(dp)
    app._desc(_reply(dp, dp.asked(parser.OFPDescStatsRequest), SimpleNamespace(
        mfr_desc=ARISTA_DESC[0], hw_desc=ARISTA_DESC[1], sw_desc=ARISTA_DESC[2],
        serial_num=b"", dp_desc=b"")))
    app._port_desc(_reply(dp, dp.asked(parser.OFPPortDescStatsRequest), [
        parser.OFPPort(port_no=5, hw_addr="00:00:00:00:00:05", name=b"et5", config=0, state=0,
                       curr=0, advertised=0, supported=0, peer=0, curr_speed=0, max_speed=0)]))
    app._flow_stats(_reply(dp, dp.asked(parser.OFPFlowStatsRequest), []))


def test_a_reply_to_another_senders_read_is_counted_and_left():
    with _App() as app:
        dp = _Switch(ARISTA)
        _read(app, dp)
        assert ARISTA in app.read_done and app.read_xids[ARISTA] == set()
        recomputes, sent = app.counters["recomputes"], len(dp.sent)
        for xid in (900, 901):                   # Mercury's flow and description reads
            app._flow_stats(_reply(dp, xid, []))
            app._desc(_reply(dp, xid, SimpleNamespace(
                mfr_desc=b"x", hw_desc=b"y", sw_desc=b"z", serial_num=b"", dp_desc=b"")))
            app._port_desc(_reply(dp, xid, []))
        assert app.counters["recomputes"] == recomputes
        assert len(dp.sent) == sent
        assert app.counters["replies_of_others"] == 6
        assert app.desc[ARISTA][0] == "Arista Networks"     # its own read's, kept
        assert app.up_ports[ARISTA] == {5}


def test_its_own_read_in_parts_is_taken_and_done_with_its_last_part():
    with _App() as app:
        dp = _Switch(ARISTA)
        app.datapaths[ARISTA] = dp
        app._read(dp)
        xid = dp.asked(parser.OFPFlowStatsRequest)
        part = SimpleNamespace(msg=SimpleNamespace(datapath=dp, xid=xid, body=[],
                                                   flags=ofp.OFPMPF_REPLY_MORE))
        app._flow_stats(part)
        assert xid in app.read_xids[ARISTA] and ARISTA not in app.read_done
        app._flow_stats(_reply(dp, xid, []))
        assert xid not in app.read_xids[ARISTA] and ARISTA in app.read_done
        app._flow_stats(_reply(dp, xid, []))     # the same xid again: no longer awaited
        assert app.counters["replies_of_others"] == 1


def test_an_arista_refusing_ipv6_dst_is_never_sent_that_flow_again_and_stays_ok():
    with _App() as app:
        dp = _Switch(ARISTA)
        _read(app, dp)
        app.hosts[V6_HOST] = (ARISTA, 5)
        app.hosts[V4_HOST] = (ARISTA, 5)
        app._recompute("two hosts learned")
        (v6,) = dp.adds("ipv6_dst")
        assert len(dp.adds("ipv4_dst")) == 1
        app._error(SimpleNamespace(msg=SimpleNamespace(
            datapath=SimpleNamespace(id=ARISTA), xid=v6.xid, type=4, code=0)))
        health = app.health()
        assert health["ok"] is True, health["problems"]
        assert health["cannot_match"] == {str(ARISTA): [
            "it refused a match on ipv6_dst (type 4 code 0): no flow matching ipv6_dst is "
            "installed there, so its traffic to those hosts goes by the controller (a "
            "packet-in, sent out of the host's own port)"]}
        app._recompute("again")
        app._read(dp)                            # its own read again: the switch holds none
        app._flow_stats(_reply(dp, dp.asked(parser.OFPFlowStatsRequest), []))
        assert len(dp.adds("ipv6_dst")) == 1     # the one refused, never again
        assert len(dp.adds("ipv4_dst")) >= 1


def test_a_refusal_of_any_other_kind_stays_a_problem():
    with _App() as app:
        dp = _Switch(ARISTA)
        _read(app, dp)
        app.hosts[V4_HOST] = (ARISTA, 5)
        app._recompute("a host learned")
        (v4,) = dp.adds("ipv4_dst")
        app._error(SimpleNamespace(msg=SimpleNamespace(
            datapath=SimpleNamespace(id=ARISTA), xid=v4.xid, type=5, code=0)))
        health = app.health()
        assert health["ok"] is False and "cannot_match" not in health
        assert "switch %d refused: type 5 code 0" % ARISTA in health["problems"]
