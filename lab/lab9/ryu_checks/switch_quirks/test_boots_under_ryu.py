"""The app started as ryu-manager starts it, on the controller's own Ryu (4.34): AppManager loads
it with every app and context it needs (`load_apps`, `create_contexts`), then
`instantiate_apps`, which calls each app's `start()`; its start-time config handed in as
`mercury_app.start_config` would hand it. And no attribute the started app holds replaces a
RyuApp method.

Why: 1.0.0 kept its start-time config's state as `self.start`, a dict over RyuApp.start(), so
ryu-manager stopped at instantiate_apps with "TypeError: 'dict' object is not callable" and the
controller crash-looped, while every logic test passed (2026-11-17, the Lab 9 hardware session).
"""

from ryu import cfg
from ryu.cmd import manager as _ryu_manager  # noqa: F401 (registers what ryu-manager registers before it parses)
from ryu.base import app_manager

import switch_quirks as M

CLASS = M.SwitchQuirks
CONFIG = {"switches": {"56298109234905574": {"forward_table": 100, "punt_table": 200,
                                             "meter_table": 100}}}


class _StartConfig:
    """`mercury_app`'s start_config, answering with CONFIG as the controller's staging would."""

    @staticmethod
    def start_config(name, version):
        return {"ok": True, "path": "/opt/ryu-apps/%s/%s.config.json" % (name, version),
                "config": CONFIG}


def _ryu_methods():
    return {n for n in dir(app_manager.RyuApp)
            if not n.startswith("__") and callable(getattr(app_manager.RyuApp, n))}


def test_it_boots_under_ryu_manager_with_its_config_and_replaces_no_ryuapp_method():
    cfg.CONF(args=[], project="ryu")
    sdk = (M.HAVE_SDK, getattr(M, "mercury_app", None))
    M.HAVE_SDK, M.mercury_app = True, _StartConfig
    app_manager.AppManager._instance = None
    manager = app_manager.AppManager.get_instance()
    try:
        manager.load_apps([M.__name__])
        contexts = manager.create_contexts()
        manager.instantiate_apps(**contexts)          # calls every app's start(), as Ryu does
        app = next(a for a in manager.applications.values() if isinstance(a, CLASS))
        assert app.config is not None, app.start_error
        replaced = sorted(n for n in vars(app) if n in _ryu_methods())
        assert replaced == [], "attributes replacing RyuApp methods: %s" % replaced
        assert callable(app.start)
    finally:
        manager.close()
        app_manager.AppManager._instance = None
        app_manager.SERVICE_BRICKS.clear()
        M.HAVE_SDK, M.mercury_app = sdk
