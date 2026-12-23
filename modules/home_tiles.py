"""Home's four health tiles (the UX fork's step 5b, C4452; board home-tiles,
docs/boards/home-tiles.html): Devices up, Config in sync, Open incidents and Changes in the
last 24 hours, each a value the background already holds, with its age, and the page that
explains it.

Nothing here reads a device, a service or a store the page would wait on (CLAUDE.md's rule
that no page load waits on a source): the reachability reader's held value (`device_page._cached`), the
drift checker's recorded last run (`drift_check`), the Incidents list as held
(`incidents_list.held`), and the network's receipts, read once by the page for both its
Recent changes and this tile. A source not read says so on its tile ("not probed yet", "no
drift check yet", "not read"), never a zero.

Each tile: ``{"key", "label", "value", "total", "sub", "level", "at", "why", "unread"}``.
*level* is "danger", "warning" or "" (neutral): colour only where a person acts.
"""

import logging
import time

log = logging.getLogger(__name__)

#: The Changes tile's window: the last 24 hours, never "today" (no zone question).
CHANGES_WINDOW_S = 24 * 3600


def _iso(at) -> str:
    """*at* (epoch seconds or ISO text, as each source keeps it) as the ISO text `stamp`
    draws, or "" when it names no time."""
    from modules.attention import _ts

    t = _ts(at)
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)) if t else ""


def _tile(key, label, value="", total=None, sub="", level="", at=None, why="", unread=False):
    return {"key": key, "label": label, "value": value, "total": total, "sub": sub,
            "level": level, "at": _iso(at), "why": why, "unread": unread}


def devices_up(network: str, now: float) -> dict:
    """The network's probed devices and how many answer, as Devices draws each
    (`device_list.status_of`): one under a planned operation is "planned", never down."""
    from modules import planned_state as PS
    from modules.device_list import status_of
    from modules.device_page import _cached

    reach, at, why = _cached("reachability")
    if reach is None:
        return _tile("devices", "Devices up", "not probed yet", sub=why, unread=True)
    rows = [r for r in (reach.get("devices") or {}).values() if r.get("list") == network]
    if not rows:
        return _tile("devices", "Devices up", "not probed yet", at=at, unread=True,
                     sub=f"the reachability reader holds no device of {network}")
    ctx = PS.read(network, now)
    states = [(r.get("hostname") or r.get("address") or "?",
               status_of(reach, r.get("address") or "", r.get("hostname") or "", ctx,
                         network, now)["state"]) for r in rows]
    up = sum(1 for _h, s in states if s == "ok")
    down = sorted(h for h, s in states if s == "danger")
    planned = sum(1 for _h, s in states if s == "warn")
    parts = []
    if down:
        parts.append(f"{len(down)} not answering: " + ", ".join(down[:3])
                     + (f" and {len(down) - 3} more" if len(down) > 3 else ""))
    if planned:
        parts.append(f"{planned} planned")
    return _tile("devices", "Devices up", up, total=len(states), sub=" · ".join(parts),
                 level="danger" if down else "", at=at,
                 why=ctx.get("error") and f"which devices are under a planned operation is "
                                          f"unknown: {ctx['error']}" or "")


def config_in_sync(network: str) -> dict:
    """The last drift run's devices: in sync, drifted, not checked (`drift_check`'s record)."""
    from modules import drift_check

    try:
        st = drift_check.get_checker().status(network)
    except Exception as exc:                          # noqa: BLE001
        log.warning("home tiles: the drift record of %s could not be read: %s", network, exc)
        return _tile("config", "Config in sync", "not read", unread=True,
                     sub=f"the drift record could not be read: {type(exc).__name__}")
    last = st.get("last_run")
    if st.get("unreadable"):
        return _tile("config", "Config in sync", "not read", unread=True,
                     sub=f"the drift record could not be read: {st['unreadable']}")
    if not last:
        return _tile("config", "Config in sync", "no drift check yet", unread=True,
                     sub="whether a device has drifted is unknown")
    if last.get("ok") is False:
        return _tile("config", "Config in sync", "last check failed", unread=True,
                     at=st.get("last_ts") or None,
                     sub=str(last.get("summary") or last.get("error") or "no reason recorded"))
    total = int(last.get("inventory") or 0)
    checked = int(last.get("checked") or 0)
    drifted = len(last.get("drifted_devices") or [])
    parts = []
    if drifted:
        parts.append(f"{drifted} drifted")
    if total - checked > 0:
        parts.append(f"{total - checked} not checked")
    return _tile("config", "Config in sync", max(checked - drifted, 0), total=total,
                 sub=" · ".join(parts), level="warning" if drifted else "",
                 at=st.get("last_ts") or None)


def open_incidents(network: str) -> dict:
    """The network's incidents not resolved, and how many need a person (`incidents_list`)."""
    from modules import incidents_list

    try:
        got = incidents_list.held_shared(network)
    except Exception as exc:                          # noqa: BLE001
        log.warning("home tiles: the incidents of %s could not be read: %s", network, exc)
        return _tile("incidents", "Open incidents", "not read", unread=True,
                     sub=f"the incidents could not be read: {type(exc).__name__}")
    rows = [r for r in got.get("rows") or [] if not r.get("resolved")]
    person = sum(1 for r in rows if r.get("state") == "needs_person")
    sub = (f"{person} need{'s' if person == 1 else ''} a person" if person
           else ("none open" if not rows else "Mercury or a fix is on each"))
    if got.get("unreadable"):
        sub = (sub + " · " if rows else "") + "a store could not be read"
    return _tile("incidents", "Open incidents", len(rows), sub=sub,
                 level="danger" if person else "", at=got.get("held_at"))


def changes(receipts: dict, now: float) -> dict:
    """Deploys, restores and plans recorded in the last 24 hours, and how many rolled back,
    from the network's receipts as the page read them (*receipts*: `receipts.read`'s answer).
    """
    from modules.attention import _ts

    if receipts.get("state") == "unreadable":
        return _tile("changes", "Changes, last 24 h", "not read", unread=True,
                     sub="the receipts could not be read")
    rows = [r for r in receipts.get("rows") or []
            if (_ts(r.get("at")) or 0) >= now - CHANGES_WINDOW_S]
    back = sum(1 for r in rows if (r.get("rollback") or {}).get("performed")
               or (r.get("command_plan") or {}).get("outcome") in ("rolled_back", "not_net_zero"))
    sub = (f"{back} rolled back" if back else ("none recorded" if not rows else ""))
    return _tile("changes", "Changes, last 24 h", len(rows), sub=sub)


def tiles(network: str, receipts: dict, now: float = None) -> dict:
    """The four tiles of *network* (``{"network", "tiles", "at"}``), *at* the reachability
    value's time, which the line above the tiles names ("devices probed 20 s ago")."""
    now = now or time.time()
    out = [devices_up(network, now), config_in_sync(network), open_incidents(network),
           changes(receipts, now)]
    # And the 24 h availability strip under them (step 5d), from the same held value, redrawn
    # with them.
    # And the first-run checklist above them while the network is not set up (step 6).
    from modules import home_strip, setup_checklist
    return {"network": network, "tiles": out, "at": out[0]["at"],
            "strip": home_strip.strip(network, now),
            "setup": setup_checklist.checklist(network)}
