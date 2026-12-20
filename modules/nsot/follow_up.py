"""What complained after a deploy, and what was watching (C60's second half; docs/NSOT_PLAN.md
8.6 to 8.8): a deploy that passed its verify is not finished until nothing has gone wrong near
it for a while. Each receipt of a run that sent something is closed once, `WATCH_S` after it:
what opened on its device or a device cabled to it from the run's start on, and which of
Mercury's watchers read past the window's end.

**What opened** is `heal.after_fix.read`'s answer, the one read a fix's card asks (C3107): the
network's incidents, and committed intent for which device is cabled to which. No device, no
Grafana and no Loki is asked here.

**Quiet is never "fine"**: a closed row names what was watching (`WATCHERS`), and how far each
had read. On a network whose self-healing is off no incident is opened (`heal/triggers.py`), so
its row says that nothing was watching, never that it was quiet. A watcher that had not read
past the window's end is waited for (`WAIT_S`), then named as behind.

**The closing is a line of the receipts' own record** (`receipts.follow_line`), append-only,
written by the `deploy-follow-up` reader (modules/readers/deploy_follow_up.py). A row is closed
within `LOOK_BACK_S` of its run or not at all: a follow-up read a day late would say what
watches today, not what watched then.
"""

import datetime
import logging
import time

from modules.heal.after_fix import WATCH_S

log = logging.getLogger(__name__)

#: The stores an incident is opened from (`heal/triggers.READERS`), each with its words.
WATCHERS = (("heal-detect", "the devices' logs"), ("grafana-alerts", "Grafana's alerts"),
            ("adjacencies", "neighbour sessions"))
#: How long past the window's end a watcher's next read is waited for: 2.5 times the minute
#: the slowest of them reads at.
WAIT_S = 150
#: How far back a run is still closed.
LOOK_BACK_S = 86400
#: How a closed row ended.
QUIET, NEW, JOINED = "quiet", "new", "joined"
NOT_WATCHED, UNREADABLE = "not_watched", "unreadable"


def _epoch(iso) -> float:
    from modules.history_sources import epoch

    return epoch(iso or "")


def watchers(network: str, end: float) -> list:
    """Each watcher and how far it had read: ``[{"name", "words", "read_at", "past_end"}]``,
    from the readers' stored values. A watcher that has stored nothing has no ``read_at``."""
    from modules import reader_job

    out = []
    for name, words in WATCHERS:
        good = ((reader_job.read_cached_for(name, network).get("doc") or {}).get("last_good")
                or {})
        at = good.get("value_at") or ""
        out.append({"name": name, "words": words, "read_at": at,
                    "past_end": bool(at) and _epoch(at) >= end})
    return out


def joined(network: str, device: str, began: float, end: float, own: str) -> dict:
    """What showed on *device* or a device cabled to it in the time, on an incident already
    open when the run began: ``{"signs": [{"incident", "device", "words"}], "why"}``, one per
    device and incident, the newest sign's words. No incident opens for these
    (`incidents.sight` adds them to the one that stands), so `after_fix.read` does not see
    them; *why* says which device is cabled to which could not be read. *own*: the incident a
    heal ran for, left out."""
    from modules import neighbours
    from modules.heal import after_fix, incidents

    found = {}
    for inc in incidents.read(network)["incidents"]:
        if inc.get("id") == own or after_fix._began(inc) >= began:
            continue
        for at in [inc] + [m for m in inc.get("attached") or [] if isinstance(m, dict)]:
            for t in at.get("triggers") or []:
                if began <= float(t.get("epoch") or 0) <= end:
                    found[(inc["id"], at.get("device") or "")] = str(t.get("words")
                                                                    or "a symptom")[:200]
    near, why = {device}, ""
    if any(dev != device for _iid, dev in found):
        far, why = neighbours.restart_far_ends(network, [device])
        near |= {d for d, _port in far or []}
    return {"signs": [{"incident": iid, "device": dev, "words": said}
                      for (iid, dev), said in found.items() if dev in near], "why": why}


def close(network: str, row: dict, now: float) -> dict:
    """*row*'s follow-up as it is recorded, or ``{}`` while it is too early to say: its window
    is open, or a watcher has not read past its end yet and `WAIT_S` has not gone by."""
    from modules.heal import after_fix, policy

    ended = _epoch(row.get("at"))
    end = ended + WATCH_S
    if not ended or now < end:
        return {}
    base = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            "minutes": WATCH_S // 60}
    mode = policy.current(network)
    if mode["mode"] == "off":
        return dict(base, state=NOT_WATCHED, why=(
            str(mode.get("words") or "").removeprefix("off: ")
            or f"self-healing is off for {network}"))
    seen = watchers(network, end)
    if not all(w["past_end"] for w in seen) and now < end + WAIT_S:
        return {}
    began = _epoch(row.get("started_at")) or ended
    device, own = row.get("device") or "", str((row.get("heal") or {}).get("incident") or "")
    got = after_fix.read(network, device, began, ended, now=now, incident=own)
    if got["state"] == "unreadable":
        return dict(base, state=UNREADABLE, why=got["why"], watched=seen)
    if got["state"] == "new":
        return dict(base, state=NEW, watched=seen, more=got["more"], new=[
            {k: n[k] for k in ("incident", "device", "at", "words")} for n in got["new"]])
    more = joined(network, device, began, end, own)
    if more["signs"]:
        return dict(base, state=JOINED, watched=seen, more=max(0, len(more["signs"])
                                                               - after_fix.NAMED),
                    new=more["signs"][:after_fix.NAMED])
    if more["why"]:
        return dict(base, state=UNREADABLE, why=more["why"], watched=seen)
    return dict(base, state=QUIET, watched=seen)


def due(rows: list, now: float) -> list:
    """The rows of *rows* still to be closed: a run that sent something, is not pending, has no
    follow-up recorded, and ended within `LOOK_BACK_S`."""
    from modules.nsot import receipts as R

    return [r for r in rows if R.row_sent(r) and not R.is_pending(r)
            and (r.get("follow_up") or {}).get("state") in (None, "not_run")
            and now - LOOK_BACK_S <= _epoch(r.get("at")) <= now]


def run(network: str, now: float = None) -> dict:
    """Close every due row of *network*: ``{"closed", "waiting", "error"}``. Reads the last
    day's receipts alone; a receipt that cannot be read or written is an error, said."""
    from modules.nsot import receipts as R

    now = time.time() if now is None else now
    since = datetime.datetime.fromtimestamp(now - LOOK_BACK_S, datetime.timezone.utc)
    got = R.recent(network, since)
    if got["state"] == "unreadable":
        return {"closed": 0, "waiting": 0, "error": got["error"]}
    lines, waiting = [], 0
    for row in due(got["rows"], now):
        found = close(network, row, now)
        if found:
            lines.append(R.follow_line(row, found))
        else:
            waiting += 1
    wrote = R.write(network, lines)
    return {"closed": len(lines) if wrote["ok"] else 0, "waiting": waiting,
            "error": "" if wrote["ok"] else wrote["error"]}


def result_words(rows: list) -> str:
    """The line a deploy's or restore's result card ends with, over its receipt *rows*."""
    said = [w for w in (words(r) for r in rows) if w]
    if not said:
        return "Nothing was sent, so nothing is watched after it."
    if len(said) == 1:
        return f"{said[0]}."
    return (f"Each device is watched with its neighbours for {WATCH_S // 60} minutes; its row on "
            "History then says what opened and what was watching.")


def words(row: dict) -> str:
    """A receipt's follow-up in one line, as History and its result card draw it; "" for a run
    that sent nothing."""
    from modules.nsot import receipts as R

    if not R.row_sent(row) or R.skipped(row):
        return ""
    f = row.get("follow_up") or {}
    state, minutes = f.get("state"), f.get("minutes") or WATCH_S // 60
    if state == NOT_WATCHED:
        return f"Not watched after it: {f['why']}"
    if state == UNREADABLE:
        return f"Whether anything went wrong after it could not be read: {f['why']}"
    if state in (QUIET, NEW, JOINED):
        seen = [w["words"] for w in f.get("watched") or [] if w["past_end"]]
        behind = [w["words"] for w in f.get("watched") or [] if not w["past_end"]]
        by = (f"; watched: {', '.join(seen)}" if seen else "; nothing was watching")
        by += f"; not read to the end: {', '.join(behind)}" if behind else ""
        if state == QUIET:
            return f"Quiet on it and its neighbours for {minutes} minutes after{by}"
        n = len(f["new"]) + (f.get("more") or 0)
        s = "s" if n != 1 else ""
        named = "; ".join(f"{i['device']}: {i['words']}" for i in f["new"])
        named += f"; and {f['more']} more" if f.get("more") else ""
        if state == JOINED:
            return (f"No new problem opened on it or a neighbour within {minutes} minutes, and "
                    f"{n} already open there showed more: {named}{by}")
        return (f"{n} problem{s} opened on it or a neighbour within {minutes} minutes: "
                f"{named}{by}")
    if time.time() < _epoch(row.get("at")) + WATCH_S + WAIT_S:
        return f"Watching it and its neighbours for {minutes} minutes"
    return "Not watched after it: no follow-up was recorded for this run"
