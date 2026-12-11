"""1.0.2's error rule in the started app, on the controller's own Ryu (4.34): the app booted as
ryu-manager boots it (AppManager), then the OpenFlow errors the lab's switches sent on
2026-11-17 handed to its own handler as Ryu would hand them:
- an error answering another sender's request (Mercury's meter read through Ryu's REST, which
  an Arista refuses with type 1 code 2, BAD_MULTIPART) is not the app's: /health stays ok and
  counts it apart;
- an error answering the app's own flow read falls back to its compiled tables: an Arista,
  every role on table 0, is reconciled and healthy;
- an error answering a flow the app sent is its own refusal, and /health names it.
"""

from types import SimpleNamespace

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager
from ryu.ofproto import ofproto_v1_3

import switch_quirks as M

ARISTA = 122194252375
CONFIG = {"switches": {str(ARISTA): {"forward_table": 0, "punt_table": 0, "meter_table": 0}}}


class _StartConfig:
    @staticmethod
    def start_config(name, version):
        return {"ok": True, "path": "/opt/ryu-apps/%s/%s.config.json" % (name, version),
                "config": CONFIG}


def _error(dpid, xid, type_, code):
    msg = SimpleNamespace(datapath=SimpleNamespace(id=dpid), xid=xid, type=type_, code=code)
    return SimpleNamespace(msg=msg)


def _started():
    cfg.CONF(args=[], project="ryu")
    M.HAVE_SDK, M.mercury_app = True, _StartConfig
    app_manager.AppManager._instance = None
    manager = app_manager.AppManager.get_instance()
    manager.load_apps([M.__name__])
    manager.instantiate_apps(**manager.create_contexts())
    return manager, next(a for a in manager.applications.values()
                         if isinstance(a, M.SwitchQuirks))


def test_errors_are_the_apps_only_when_they_answer_its_own_requests():
    sdk = (M.HAVE_SDK, getattr(M, "mercury_app", None))
    manager, app = _started()
    try:
        dp = SimpleNamespace(id=ARISTA, ofproto=ofproto_v1_3)
        app.datapaths[ARISTA] = dp
        # its own flow read in progress, as _state_change leaves it
        app.reading[ARISTA], app.read_xid[ARISTA] = [], 7
        app.own.sent(ARISTA, 7)

        for xid in range(100, 110):              # Mercury's ten meter reads, refused
            app._error(_error(ARISTA, xid, 1, 2))
        app._error(_error(ARISTA, 7, 1, 2))      # its own read refused: compiled tables
        health = app.health()
        assert health["ok"] is True, health["problems"]
        assert health["foreign_errors"] == {str(ARISTA): 10}
        assert ARISTA in app.reconciled and app.errors.get(ARISTA, []) == []

        app.own.sent(ARISTA, 8)                  # a flow the app sent, refused
        app._error(_error(ARISTA, 8, 5, 0))
        health = app.health()
        assert health["ok"] is False
        assert health["problems"] == ["switch %d refused: type 5 code 0" % ARISTA]
    finally:
        manager.close()
        app_manager.AppManager._instance = None
        app_manager.SERVICE_BRICKS.clear()
        M.HAVE_SDK, M.mercury_app = sdk
