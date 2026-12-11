"""A device's health tiles (the UX fork's step 7a, C4452; board device-header,
docs/boards/device-header.html): the three questions a device's Overview answers at a glance,
each from a value the background already holds, so nothing is read for the page that the
Overview did not already read.

- **Reachable**: the reachability reader's word (`device_page.answering`, the same answer the
  header's badge and the sentence draw) and its last 24 hours, a cell an hour, from the ring
  the reader carries (`home_strip.device_cells`, the one home of a device's cells).
- **Config**: how it stands against its intent, the Intent check's answer now before the
  Devices list's measured one (as the sentence and C3714's row decide it), with the lines that
  differ counted when the check kept them.
- **Neighbours**: the adjacencies reader's counts (`neighbours.held_view`): up, and those
  intent implies that are down or not seen.

A value not read names what is missing, never a zero or a green (the large-fleet and "absent
and unreadable are different states" rules). Uptime, CPU and interfaces are not drawn:
nothing holds them per device, and an uptime is a device clock's word (CLAUDE.md, device
clocks and event times).

A tile's ``level``: "" (nothing to act on, no colour), "warning", "danger" or "unread".
"""

import logging

log = logging.getLogger(__name__)

#: The Intent check's state now, as an intent state (C3714's mapping in the Overview).
_NOW_STATE = {"ok": "at_intent", "warn": "departs"}

#: An intent state's words on the Config tile, and its level.
_CONFIG = {"at_intent": ("runs its intent", ""),
           "departs": ("departs from its intent", "warning"),
           "no_golden": ("no saved config to compare", "warning"),
           "no_intent": ("no intent committed", ""),
           "intent_moved": ("intent changed since measured", ""),
           "changed_since_measured": ("changed on the device since measured", "warning"),
           "at_intent_old": ("at intent when last read, not read since", "")}


def _reachable(dev: dict, answer: dict, now: float) -> dict:
    from modules.device_page import _cached
    from modules.home_strip import device_cells

    state = (answer or {}).get("state") or "unknown"
    tile = {"key": "reachable", "label": "Reachable", "state": state,
            "level": {"ok": "", "danger": "danger", "planned": "warning"}.get(state, "unread"),
            "text": (answer or {}).get("text") or "not probed yet",
            "since": (answer or {}).get("since"),
            "checked_at": (answer or {}).get("checked_at"),
            "last_result": (answer or {}).get("last_result") or "",
            "why": (answer or {}).get("why") or "", "cells": [], "worst": ""}
    reach, _at, _why = _cached("reachability")
    row = ((reach or {}).get("devices") or {}).get(dev.get("ip")) if reach else None
    if row:
        # C4503: the probes no device of its network answered are the shared path's.
        tile["cells"], tile["worst"] = device_cells(
            row.get("hours"), now, ((reach or {}).get("paths") or {}).get(row.get("list")))
    return tile


def _config(records: dict, checks: list) -> dict:
    live = next((c for c in checks or [] if c.get("name") == "Intent"), None)
    now_state = _NOW_STATE.get((live or {}).get("state"))
    ist = (records or {}).get("intent_state") or {}
    state = now_state or ist.get("state") or "unknown"
    words, level = _CONFIG.get(state, (ist.get("words") or "not known", "unread"))
    # Without a check now, the tile is the last measurement: its own words, the Devices list's.
    words = words if now_state else (ist.get("words") or words)
    lines = (len((live or {}).get("on_device") or []) + len((live or {}).get("in_intent") or [])
             if now_state == "departs" else 0)
    # C3714 (one answer per question): when the check now answers otherwise than the last
    # measurement, the tile says the check's answer, and that Devices shows the measurement's.
    measured = (ist.get("words") or "") if now_state and ist.get("state") != now_state else ""
    return {"key": "config", "label": "Config", "state": state, "level": level,
            "text": words, "now": bool(now_state), "lines": lines, "measured": measured,
            "since": "" if now_state else (ist.get("since") or ""),
            # What the last measurement read, beside a state that moved since (its hover).
            "recorded": ("" if now_state or not ist.get("since") else
                         ((ist.get("recorded") or {}).get("words") or "")),
            "why": (live or {}).get("text") or "" if now_state else (ist.get("why") or "")}


def _neighbours(nb: dict) -> dict:
    held = (nb or {}).get("held") or {}
    counts = (nb or {}).get("counts") or {}
    tile = {"key": "neighbours", "label": "Neighbours", "up": int(counts.get("up") or 0),
            "bad": int(counts.get("down") or 0) + int(counts.get("not_seen") or 0),
            "protocols": [p.get("words", "") for p in (nb or {}).get("protocols") or []],
            "at": held.get("at") or "", "why": "", "level": "", "state": "held"}
    if held.get("state") != "held":
        tile.update(state="reading", level="unread", why=held.get("why") or "not read yet")
    elif not (nb or {}).get("configured", True):
        tile.update(state="unconfigured", level="unread",
                    why="Prometheus is not configured, so its neighbours cannot be read")
    elif not tile["protocols"]:
        tile.update(state="none")
    elif tile["bad"]:
        tile["level"] = "warning"
    return tile


def tiles(dev: dict, answer: dict, records: dict, checks: list, nb: dict, now: float) -> list:
    """The three tiles, in the board's order. Never raises: a tile that cannot be built is
    drawn as not read, naming the failure's kind."""
    out = []
    for build, key, label in ((lambda: _reachable(dev, answer, now), "reachable", "Reachable"),
                              (lambda: _config(records, checks), "config", "Config"),
                              (lambda: _neighbours(nb), "neighbours", "Neighbours")):
        try:
            out.append(build())
        except Exception as exc:                      # noqa: BLE001 - said in its tile
            log.warning("device_health: the %s tile could not be built: %s", key, exc)
            out.append({"key": key, "label": label, "state": "unreadable", "level": "unread",
                        "why": f"could not be built ({type(exc).__name__})"})
    return out
