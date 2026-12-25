"""A module's own clock, faked without touching the process's (C822).

``monkeypatch.setattr("modules.x.time.time", fake)`` sets ``time`` on the ONE shared ``time``
module, so every bound in the process (a wait's deadline, a lock's timeout, pytest-timeout's
own reads) then reads the fake clock, and a hang inside the test is stopped only by a real-time
timer outside it. `patch_clock` instead gives each named module its own ``time``: a proxy whose
``time()`` is the fake and whose every other name (``monotonic``, ``sleep``, ``strftime``) is
the real module's, so nothing but the code under test sees the fake.
"""
from __future__ import annotations

import importlib
import time as _real_time


class ModuleClock:
    """Stands in for ``time`` in one module: ``time()`` reads *now*, the rest is real."""

    def __init__(self, now):
        self._now = now if callable(now) else (lambda: now)

    def time(self) -> float:
        return float(self._now())

    def __getattr__(self, name):
        return getattr(_real_time, name)


def patch_clock(monkeypatch, *modules, now):
    """Sets the name ``time`` in each of *modules* (a module or its dotted name) to a
    `ModuleClock` reading *now*, a number or a function of no arguments; undone with the
    test's *monkeypatch*. Returns the clock."""
    clock = ModuleClock(now)
    for module in modules:
        if isinstance(module, str):
            module = importlib.import_module(module)
        assert getattr(module, "time", None) is _real_time or isinstance(
            getattr(module, "time", None), ModuleClock), \
            f"{module.__name__}.time is not the time module, so it has no clock to fake"
        monkeypatch.setattr(module, "time", clock)
    return clock


#: The product's packages and top-level modules, whose clock a page test fakes whole.
PRODUCT = ("app", "config", "modules", "routes")


def patch_product_clock(monkeypatch, *, now):
    """`patch_clock` on every product module already imported (`PRODUCT`) that reads the
    ``time`` module by that name: for a test drawing a whole page, whose readers of the time
    are many; the harness, pytest and the standard library keep the real clock. A product
    module first imported after this reads the real one, and so does a function's own
    `import time` (routes/device_v2.py's moved to its module for this, C822). Returns the
    clock."""
    import sys

    clock = ModuleClock(now)
    for name, module in list(sys.modules.items()):
        if module is not None and name.split(".", 1)[0] in PRODUCT \
                and getattr(module, "time", None) is _real_time:
            monkeypatch.setattr(module, "time", clock)
    return clock
