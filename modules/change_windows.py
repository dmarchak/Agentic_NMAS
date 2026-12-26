"""NO-CHANGE WINDOWS: the daily spans, in UTC, in which this installation starts no scheduled
change (C1317; the operator, 2026-10-18).

One setting, ``no_change_windows``, the installation's, a list of
``{"start": "HH:MM", "end": "HH:MM", "reason": "..."}``, in UTC unless the window names its
IANA ``zone`` (C2614; read here and by nmas-deploy, one release before the card's line wrote
it: ``02:30-03:30 in America/Denver a backup``). None by default: an installation
with nothing set holds nothing. Set on Settings › Installation › Connections, the No-change
windows card (C2611), as one line (`text`, `parse`). A window is ``[start, end)``; a start
after its end wraps past midnight; a start equal to its end holds nothing, and says so in its
words (the card refuses one: `parse`).

What an installation puts here is its own (a nightly backup, a maintenance freeze): nothing
in the product names one. Today the scheduled credential rotation reads it
(`modules/nsot/scheduled_rotation.py`): no run starts inside a window, and a run reaching one
stops there. The bulk actions' design (docs/BULK_ACTIONS.md, question 5) reads the same.
"""

import logging
import re
import time

log = logging.getLogger(__name__)

SETTING = "no_change_windows"
#: ``HH:MM``, 00:00 to 23:59, as the schema holds it.
HHMM = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
_HHMM = re.compile(HHMM)


def _minute(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def windows() -> list:
    """The windows as set, each well-formed one; [] when none (the default). A malformed
    entry is left out and logged (the schema refuses one on write; this is a file edited by
    hand)."""
    from modules.settings_schema import get_setting
    return well_formed(get_setting("no_change_windows", []) or [])   # SETTING, the installation's


def _zone(name):
    """The IANA zone *name* names, or None when it names none this host's zone database holds."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    try:
        return ZoneInfo(str(name))
    except (ZoneInfoNotFoundError, ValueError):
        return None


def well_formed(got) -> list:
    """*got* (the setting's value, as stored or as `scripts/nmas-no-change-windows show` prints
    it) as its well-formed windows, a malformed entry left out and logged: the one filter the
    setting's reader (`windows`) and nmas-deploy's read of it share (C1681). A window may name
    the IANA ``zone`` its times are in (C2614: a window kept in local time holds the same local
    span in both seasons); one naming a zone this host cannot load is malformed too."""
    out = []
    for w in got if isinstance(got, list) else []:
        if (isinstance(w, dict) and _HHMM.match(str(w.get("start", "")))
                and _HHMM.match(str(w.get("end", "")))
                and (not w.get("zone") or _zone(w["zone"]) is not None)):
            kept = {"start": w["start"], "end": w["end"], "reason": str(w.get("reason") or "")}
            if w.get("zone"):
                kept["zone"] = str(w["zone"])
            out.append(kept)
        else:
            log.warning("no_change_windows: %r is not {start, end} as HH:MM (with a zone this "
                        "host knows, if it names one); it holds nothing", w)
    return out


#: The windows as one line of text, Settings › Installation's card (C2611): each window
#: ``HH:MM-HH:MM`` and its reason, windows separated by ``;``. `text` writes it, `parse` reads it.
TEXT_WORDS = ("daily spans, each HH:MM-HH:MM, then in its IANA zone if it is not UTC, then its "
              "reason, separated by ; (such as 01:00-02:00 a backup, or 02:30-03:30 in "
              "America/Denver a backup), or empty for none")
#: A span, then ``in <zone>`` (C2614: an IANA name, which holds a ``/``, or UTC), then its
#: reason; a reason such as "in the morning" names no zone, so it stays the reason.
_SPAN = re.compile(r"(\d{1,2}):(\d{2})\s*(?:-|–|to)\s*(\d{1,2}):(\d{2})"
                   r"(?:\s+in\s+(UTC|[A-Za-z][A-Za-z0-9_+-]*(?:/[A-Za-z0-9_+-]+)+))?"
                   r"(?:\s+(.*))?", re.IGNORECASE)
REASON_MAX = 200
#: Where the card's line separates two windows: the ``;`` before the next window's span, so a
#: reason may itself hold ``;`` (C4527: a host's one reason did, and splitting on every ``;``
#: refused the line the card had drawn from it). A reason holding ``;`` then a span reads as two
#: windows.
_BETWEEN = re.compile(r"(?:;\s*)+(?=\d{1,2}:\d{2}\s*(?:-|–|to)\s*\d{1,2}:\d{2}(?:\s|$))",
                      re.IGNORECASE)


def text(windows) -> str:
    """*windows* (the setting's list) as the card's one line: ``01:00-02:00 a backup;
    02:30-03:30 in America/Denver a backup``; empty for none."""
    return "; ".join(f"{w.get('start')}-{w.get('end')}"
                     + (f" in {w['zone']}" if w.get("zone") else "")
                     + (f" {w['reason']}" if w.get("reason") else "")
                     for w in windows or [] if isinstance(w, dict))


def parse(line: str) -> list:
    """The card's one line as the setting's list, or ValueError naming the part refused and
    why. An hour may be one digit (``1:00`` is ``01:00``); a window whose start is its end
    holds nothing, so it is refused, never stored as nothing. Windows are separated by the
    ``;`` before each next span (`_BETWEEN`), so a reason may hold ``;``; `text` of what was
    parsed parses back to the same."""
    out = []
    for part in _BETWEEN.split((line or "").strip().rstrip(";")):
        part = part.strip()
        if not part:
            continue
        m = _SPAN.fullmatch(part)
        if not m:
            raise ValueError(f"{part!r} is not HH:MM-HH:MM then its reason")
        sh, sm, eh, em, zone, reason = m.groups()
        start, end = f"{int(sh):02d}:{sm}", f"{int(eh):02d}:{em}"
        for t in (start, end):
            if not _HHMM.match(t):
                raise ValueError(f"{part!r}: {t} is not a time of day, 00:00 to 23:59")
        if start == end:
            raise ValueError(f"{part!r}: its start is its end, so it would hold nothing")
        reason = (reason or "").strip()
        if len(reason) > REASON_MAX:
            raise ValueError(f"{part!r}: its reason is {len(reason)} characters, at most "
                             f"{REASON_MAX}")
        window = {"start": start, "end": end, "reason": reason}
        if zone and zone.upper() != "UTC":
            if _zone(zone) is None:
                raise ValueError(f"{part!r}: {zone} is no zone this host knows (an IANA name, "
                                 "such as America/Denver)")
            window["zone"] = str(_zone(zone).key)
        out.append(window)
    return out


def covers(window: dict, now=None) -> bool:
    """Is *now* (epoch seconds; the clock when None) inside *window*, in its ``zone`` (UTC when
    it names none)?"""
    now = time.time() if now is None else float(now)
    if window.get("zone"):
        from datetime import datetime

        t = datetime.fromtimestamp(now, _zone(window["zone"]))
        minute = t.hour * 60 + t.minute
    else:
        t = time.gmtime(now)
        minute = t.tm_hour * 60 + t.tm_min
    start, end = _minute(window["start"]), _minute(window["end"])
    if start < end:
        return start <= minute < end
    if start > end:                          # wraps past midnight
        return minute >= start or minute < end
    return False


def holding(now=None, given=None):
    """The first window covering *now*, or None. *given* is the windows to judge (the
    setting's when None)."""
    for w in windows() if given is None else given:
        if covers(w, now):
            return w
    return None


def _iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def occurrence(window: dict, now=None) -> tuple:
    """``(start, end)``, epoch seconds: the day's span of *window* holding *now*, else the next
    one to begin (a window set in UTC is the same instants for every viewer; C3290). A window in
    a ``zone`` (C2614) spans its local times on each local day, so it is an hour longer or
    shorter on a day the zone's clocks change inside it."""
    now = time.time() if now is None else float(now)
    if window.get("zone"):
        return _local_occurrence(window, now)
    day = now - now % 86400
    start, end = _minute(window["start"]) * 60, _minute(window["end"]) * 60
    length = (end - start) % 86400
    for d in (day - 86400, day, day + 86400):
        if d + start + length > now:
            return d + start, d + start + length
    return day + 86400 + start, day + 86400 + start + length


def _local_occurrence(window: dict, now: float) -> tuple:
    """`occurrence` for a window in a zone: its local start on the local day before, of and
    after *now*'s, its end at the end's local time (the next local day when it wraps)."""
    from datetime import datetime, timedelta
    from datetime import time as clock

    zone = _zone(window["zone"])
    today = datetime.fromtimestamp(now, zone).date()
    sh, sm = (int(x) for x in window["start"].split(":"))
    eh, em = (int(x) for x in window["end"].split(":"))
    wraps = _minute(window["end"]) <= _minute(window["start"])
    spans = []
    for d in (today - timedelta(days=1), today, today + timedelta(days=1),
              today + timedelta(days=2)):
        start = datetime.combine(d, clock(sh, sm), tzinfo=zone).timestamp()
        end = datetime.combine(d + timedelta(days=1 if wraps else 0), clock(eh, em),
                               tzinfo=zone).timestamp()
        spans.append((start, end))
    return next(s for s in spans if s[1] > now)


def words(window: dict, now=None) -> str:
    """A window as the screens and records say it, by the instants of its span holding *now*
    or next to begin, which a screen draws in its viewer's zone (routes/v2.py `times`, C3290):
    "the daily no-change window 2026-11-12T22:00:00Z to 2026-11-12T23:00:00Z (a maintenance
    freeze)"; the times as set (in UTC) when it holds nothing."""
    reason = f" ({window['reason']})" if window.get("reason") else ""
    if window["start"] == window["end"]:
        return (f"the no-change window {window['start']} to {window['end']} "
                f"{window.get('zone') or 'UTC'}, which holds nothing{reason}")
    start, end = occurrence(window, now)
    return f"the daily no-change window {_iso(start)} to {_iso(end)}{reason}"
