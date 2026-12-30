"""NEEDS ATTENTION'S RECORD: each row's life, from its first sighting to how it cleared (C1192;
the operator, 2026-10-18: "the record only: rows built when each reader finishes, a store safe
across workers, tests including the appear-and-clear case").

A row that appeared and cleared between two reads of the page was never seen by anyone, and
nothing kept it (five such items across the walks W2 to W4). This module SIGHTS the rows each
time Needs attention's background store assembles the installation's page
(`attention_store._sight`, C3182): after the sources a reader's finish feeds are computed
(within its debounce), and at each source's cadence. A page read never writes here: a read
writes nothing.

Each sighting is the page the store assembled, the rows the page draws, so the record holds
exactly what the page showed at that moment. Until C3182 each reader the page draws computed
every source again when it finished (`needs_attention()`: 100 full computations in 10 idle
minutes, counted by tests/test_attention_store_idle_work.py), beside the store that already
held them. Per row id, a LIFE:

- **first seen**, **last seen** and how many sightings;
- each change of its **level** while it stayed open, at the sighting that saw it (C2703, the
  operator, 2026-11-07: "what was red at 14" could not be answered afterwards); `at` answers
  which rows were open at a moment and at what level, saying where a level is not known (a
  life opened before its changes were kept);
- **cleared at** and **how**: ``acknowledged`` (a person's acknowledgement hid it: who and
  why), ``time`` (it was due to clear by time, and that time passed), or ``resolved`` (its
  source was read and the row is gone);
- a row whose source could not be read this time is NOT cleared: its life stays open (an
  unreadable source is not a resolved one);
- a row that comes back after it cleared starts a new life.

A row folded into another (attached) is still present: it is sighted by its own id. A row
first seen in the sighting after the one that would have caught it is first seen THEN: the
record is as fine as the store's passes (a reader's marks within IDLE_DEBOUNCE_S while nothing
is viewed, DEBOUNCE_S otherwise), never finer, and says so in `observed`.

**Across processes:** one JSON store under the data folder, read-modify-written under a
`filestore.PathLock` (an exclusive `flock`) and replaced atomically. In one process, the
store's one worker sights, one pass at a time.

**Written when something happens** (C4647): a sighting that opens, clears or changes a life
is written at once; one that only moves last-seen times and counts is held in the sighting
process and written when the last write is `FLUSH_S` old. So a stored last-seen time may be
up to that old, and a process that stops loses at most that much of them; first sightings,
clearings and what a row says are never held.

**Kept:** open lives, and cleared lives for `KEPT_DAYS` days, at most `KEPT_MAX` (the oldest
dropped first, counted in `dropped`). What a row says is masked at rest (`redact.redact_text`).

The screen that reads this record is C1319 (Stage 7's tail); `read()` is its reader.
"""

import atexit
import json
import logging
import os
import time

from modules import filestore

log = logging.getLogger(__name__)

FILE = "attention_record.json"
KEPT_DAYS = 30
KEPT_MAX = 5000
HOWS = ("resolved", "acknowledged", "time")


def path() -> str:
    from modules.config import DATA_DIR
    return os.path.join(DATA_DIR, FILE)


def _iso(ts) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)) if ts else ""


#: Each text's epoch as `_epoch` parsed it, kept (C4641: every sighting timed each of the
#: record's kept cleared rows again, 1,636 on the NMAS host, 20.6 ms of a sighting's 80 ms,
#: 2026-12-23); cleared whole past `_EPOCHS_KEPT`.
_EPOCHS = {}
_EPOCHS_KEPT = 1 << 15


def _epoch(iso: str):
    if type(iso) is str:
        got = _EPOCHS.get(iso, _EPOCHS)
        if got is not _EPOCHS:
            return got
    try:
        import calendar
        got = calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        got = None
    if type(iso) is str:
        if len(_EPOCHS) >= _EPOCHS_KEPT:
            _EPOCHS.clear()
        _EPOCHS[iso] = got
    return got


def _masked(text) -> str:
    from modules.redact import redact_text
    return redact_text(str(text or ""))


def _empty() -> dict:
    return {"version": 1, "open": {}, "cleared": [], "observed": {"count": 0, "last": "",
                                                                   "first": ""},
            "dropped": 0}


def read() -> dict:
    """``{"state": "absent" | "read" | "unreadable", "doc": ..., "error": ...}``: the record
    as stored, for a page. Absent is no sighting yet, never an error."""
    p = path()
    if not os.path.exists(p):
        return {"state": "absent", "doc": _empty(), "error": ""}
    try:
        with open(p, encoding="utf-8") as fh:
            return {"state": "read", "doc": json.load(fh), "error": ""}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "doc": None, "error": f"{type(exc).__name__}: {exc}"}


def _present(result: dict) -> dict:
    """``{row id: row}`` of every row the page holds: its rows, Mercury's own (drawn on
    Settings › System health, the UX fork's step 5a, C4452), and each row folded into one.
    A folded row carries its own id (`attention._attach`)."""
    out = {}
    for r in (result.get("rows") or []) + (result.get("mercury") or []):
        out[r["id"]] = r
        for a in r.get("attached") or []:
            if a.get("id"):
                out.setdefault(a["id"], dict(a, level=r.get("level"), kind=a.get("kind", ""),
                                             devices=a.get("devices") or [],
                                             clears_at=None))
        # A row folded under this one whole (C2970's collector row) is present, as itself.
        for f in r.get("folded") or []:
            out.setdefault(f["id"], f)
    return out


def _unread_sources(result: dict) -> set:
    return {s["source"] for s in result.get("sources") or [] if s.get("state") != "read"}


def _life(rid: str, r: dict, now: float) -> dict:
    return {"id": rid, "source": r.get("source", rid.split(":", 1)[0]),
            "kind": r.get("kind", ""), "level": r.get("level", ""),
            "what": _masked(r.get("what")), "devices": list(r.get("devices") or []),
            "first_seen": _iso(now), "last_seen": _iso(now), "seen": 0,
            "clears_at": r.get("clears_at") or "", "cleared_at": "", "how": "",
            "levels": [], "levels_since": _iso(now)}


#: How many level changes one life keeps (C2703), the oldest dropped first and counted in its
#: ``levels_dropped``: a row that turns red and back many times stays one bounded life.
LEVELS_KEPT = 50


def _level_moved(life: dict, level: str, now: float) -> None:
    """Keep *life*'s change to *level* at *now* (C2703: "what was red at 14" is answered from
    the record). A life opened before changes were kept has none before its ``levels_since``,
    the first sighting that kept them."""
    if "levels_since" not in life:
        life["levels"], life["levels_since"] = [], _iso(now)
    was = life.get("level", "")
    if level and was and level != was:
        life["levels"].append({"at": _iso(now), "from": was, "to": level})
        if len(life["levels"]) > LEVELS_KEPT:
            life["levels_dropped"] = int(life.get("levels_dropped", 0)) + 1
            life["levels"] = life["levels"][-LEVELS_KEPT:]


def at(doc: dict, when: float) -> list:
    """Every row the record holds as open at *when* (an epoch): seen by then and not cleared
    by then, each with its level at that moment, oldest first (C2703). ``level_kept`` says
    whether that level is known: False when *when* falls before the life kept its changes
    (``levels_since``) or before the oldest change it still holds, where its level then is the
    earliest one kept. A row is as fine as the record's sightings, never finer. A READ."""
    out = []
    lives = list((doc or {}).get("open", {}).values()) + list((doc or {}).get("cleared") or [])
    for life in lives:
        first, ended = _epoch(life.get("first_seen") or ""), _epoch(life.get("cleared_at") or "")
        if first is None or first > when or (ended is not None and ended <= when):
            continue
        changes = list(life.get("levels") or [])
        since = _epoch(life.get("levels_since") or "")
        level = changes[0]["from"] if changes else life.get("level", "")
        for c in changes:
            if (_epoch(c.get("at") or "") or 0) <= when:
                level = c.get("to", level)
        oldest = _epoch(changes[0]["at"]) if changes and life.get("levels_dropped") else None
        kept = since is not None and when >= since and (oldest is None or when >= oldest)
        out.append({"id": life.get("id", ""), "source": life.get("source", ""),
                    "what": life.get("what", ""),
                    "devices": list(life.get("devices") or []), "level": level,
                    "level_kept": kept, "first_seen": life.get("first_seen", ""),
                    "cleared_at": life.get("cleared_at", "")})
    return sorted(out, key=lambda r: (r["first_seen"], r["id"]))


#: Recently cleared's ranges (C1319): the key in the address, its seconds and its words. The
#: longest is the whole record (`KEPT_DAYS`).
RANGES = {"24h": (86400, "Last 24 hours"), "7d": (7 * 86400, "Last 7 days"),
          "30d": (KEPT_DAYS * 86400, f"Last {KEPT_DAYS} days (all kept)")}
#: How each way of clearing is said, in the order the screen draws them.
HOW_WORDS = {"resolved": "its source was read and the row was gone",
             "time": "each was due to clear then, and that time passed",
             "acknowledged": "a person hid it, with their reason"}
#: Needs attention's levels (`attention.row`'s), most severe first, as the filter offers them.
LEVELS = ("danger", "warning", "unknown")
#: Rows a group draws before "Show them", and the most it draws opened (large fleets: the
#: summary leads, the groups collapse, and no group is one long list).
GROUP_PAGE = 20
GROUP_MAX = 500


def _cleared_row(life: dict) -> dict:
    first, ended = _epoch(life.get("first_seen") or ""), _epoch(life.get("cleared_at") or "")
    return {"id": life.get("id", ""), "source": life.get("source", ""),
            "level": life.get("level", ""),
            "what": life.get("what", ""), "devices": list(life.get("devices") or []),
            "first_seen": life.get("first_seen", ""), "cleared_at": life.get("cleared_at", ""),
            "lasted_s": int(ended - first) if first is not None and ended is not None else None,
            "how": life.get("how", ""), "by": life.get("by", ""), "why": life.get("why", ""),
            "levels": list(life.get("levels") or [])}


def _matches(row: dict, level: str, q: str) -> bool:
    if level and row.get("level") != level:
        return False
    if not q:
        return True
    hay = " ".join([row.get("what", ""), row.get("source", ""),
                    *row.get("devices", [])]).casefold()
    return q.casefold() in hay


def view(rec: dict, now: float, *, range_key: str = "24h", level: str = "", q: str = "",
         show: str = "", at_epoch: float = None) -> dict:
    """Recently cleared's model (C1319) from *rec* (`read()`'s answer): the lives that cleared
    within the range, counted by how and grouped so, each group's newest first and
    `GROUP_PAGE` of them (the group *show* names, up to `GROUP_MAX`); filtered by the level
    each had when it cleared and by words. With *at_epoch*, ``at``: the rows open at that
    moment (`at`). Absent and unreadable are their own states, never an empty list. A READ."""
    range_key = range_key if range_key in RANGES else "24h"
    level = level if level in LEVELS else ""
    q = str(q or "").strip()[:120]
    out = {"state": rec.get("state", "absent"), "error": rec.get("error", ""),
           "range": range_key, "range_words": RANGES[range_key][1], "ranges": RANGES,
           "level": level, "q": q, "show": show if show in HOWS else "",
           "sighted_at": "", "first_sighted": "", "total": 0,
           "counts": {h: 0 for h in HOWS}, "groups": [], "dropped": 0, "whole": False,
           "at": None}
    doc = rec.get("doc") if out["state"] == "read" else None
    if not isinstance(doc, dict):
        return out
    observed = doc.get("observed") or {}
    out.update(sighted_at=observed.get("last", ""), first_sighted=observed.get("first", ""),
               dropped=int(doc.get("dropped") or 0), whole=range_key == "30d")
    since = now - RANGES[range_key][0]
    rows = [_cleared_row(c) for c in doc.get("cleared") or [] if isinstance(c, dict)
            and (_epoch(c.get("cleared_at") or "") or 0) >= since]
    rows = [r for r in rows if _matches(r, level, q)]
    rows.sort(key=lambda r: (r["cleared_at"], r["id"]), reverse=True)
    for how in ("resolved", "time", "acknowledged"):
        mine = [r for r in rows if r["how"] == how]
        out["counts"][how] = len(mine)
        if mine:
            cap = GROUP_MAX if out["show"] == how else GROUP_PAGE
            out["groups"].append({"how": how, "words": HOW_WORDS[how], "count": len(mine),
                                  "rows": mine[:cap], "more": max(0, len(mine) - cap),
                                  "opened": out["show"] == how})
    out["total"] = len(rows)
    if at_epoch is not None:
        then = at(doc, at_epoch)
        out["at"] = {"when": _iso(at_epoch), "rows": then[:GROUP_MAX],
                     "more": max(0, len(then) - GROUP_MAX),
                     "counts": {lv: sum(1 for r in then if r["level"] == lv and r["level_kept"])
                                for lv in LEVELS},
                     "not_known": sum(1 for r in then if not r["level_kept"]),
                     "before_record": bool(observed.get("first")) and at_epoch < (
                         _epoch(observed.get("first")) or 0)}
    return out


#: What an open life says, beside when it was seen: a change to any is written at once.
SAID = ("level", "what", "devices", "clears_at")

#: How stale the stored last-seen times may grow (C4647): a sighting that opens, clears or
#: changes no life is written only when the last write is this old, its last-seen times and
#: counts held in the sighting process until then. The record was replaced whole at every
#: sighting (about every 7.5 s at rest), over half of the 13 GB a day the host wrote at rest.
FLUSH_S = 300

#: The sighting process's own copy, per store path: ``{"doc", "stamp", "written_at"}``. Used
#: only while the file is the one this process last wrote (its stamp: inode, size, mtime);
#: a file another process or a person replaced is read again.
_HELD: dict = {}


def _stamp(p: str):
    try:
        st = os.stat(p)
    except OSError:
        return None
    return (st.st_ino, st.st_size, st.st_mtime_ns)


def apply(doc: dict, result: dict, now: float) -> dict:
    """*doc* with one sighting of *result* (`attention.needs_attention()`'s answer) taken at
    *now*: lives opened, carried and cleared. Pure: the caller stores it. Returns
    ``{"doc", "opened", "cleared", "moved", "pruned"}``: *moved* the open lives whose words,
    level, devices or due time changed, *pruned* whether a cleared life was dropped."""
    present = _present(result)
    unread = _unread_sources(result)
    acknowledged = {a["id"]: a for a in result.get("acknowledged") or [] if a.get("id")}
    open_ = dict(doc.get("open") or {})
    cleared = list(doc.get("cleared") or [])
    opened, closed, moved = [], [], []
    for rid, r in present.items():
        life = open_.get(rid) or _life(rid, r, now)
        if rid not in open_:
            opened.append(rid)
        said = {k: life.get(k) for k in SAID}
        _level_moved(life, r.get("level") or "", now)
        life.update(last_seen=_iso(now), seen=int(life.get("seen", 0)) + 1,
                     level=r.get("level") or life.get("level", ""),
                     what=_masked(r.get("what")) or life.get("what", ""),
                     devices=list(r.get("devices") or life.get("devices") or []),
                     clears_at=r.get("clears_at") or life.get("clears_at", ""))
        if rid not in opened and said != {k: life.get(k) for k in SAID}:
            moved.append(rid)
        open_[rid] = life
    for rid in [k for k in open_ if k not in present]:
        life = dict(open_[rid])
        if rid in acknowledged:
            a = acknowledged[rid]
            life.update(how="acknowledged", by=a.get("by") or "", why=_masked(a.get("why")))
        elif life["source"] in unread:
            continue                     # its source was not read: not cleared, not known
        else:
            due = _epoch(life.get("clears_at") or "")
            life["how"] = "time" if due is not None and now >= due else "resolved"
        life["cleared_at"] = _iso(now)
        cleared.append(life)
        closed.append(rid)
        del open_[rid]
    cutoff = now - KEPT_DAYS * 86400
    kept = [c for c in cleared if (_epoch(c.get("cleared_at")) or now) >= cutoff]
    dropped = int(doc.get("dropped", 0)) + len(cleared) - len(kept)
    if len(kept) > KEPT_MAX:
        dropped += len(kept) - KEPT_MAX
        kept = kept[-KEPT_MAX:]
    observed = dict(doc.get("observed") or {})
    observed.update(count=int(observed.get("count", 0)) + 1, last=_iso(now),
                    first=observed.get("first") or _iso(now))
    return {"doc": {"version": 1, "open": open_, "cleared": kept, "observed": observed,
                    "dropped": dropped},
            "opened": opened, "cleared": closed, "moved": moved,
            "pruned": dropped != int(doc.get("dropped", 0))}


def encode(doc: dict) -> str:
    """The record as it is written: compact, keys sorted (C4646). With no indent, CPython's C
    encoder writes it; `indent=1` used the pure-Python one. Measured on the NMAS host,
    2026-12-23, on its 1,641-row record: 29 ms and 669,532 bytes indented, 8.2 ms and 548,187
    bytes compact, at every sighting (about every 7.5 s at rest). Read back the same: `json`
    parses either layout to one document."""
    return json.dumps(doc, sort_keys=True, separators=(",", ":"))


def observe(result: dict, now: float = None) -> dict:
    """One sighting, stored: *result* is the page as assembled (`attention_store`'s, or
    `attention.assemble`'s shape; never computed here, C3182), *now* the sighting's time.
    Locked across processes; the store replaced atomically. An unreadable store is preserved
    aside and refused, never overwritten."""
    now = time.time() if now is None else float(now)
    p = path()
    with filestore.PathLock(p):
        held = _HELD.get(p)
        mine = held is not None and held["stamp"] is not None and held["stamp"] == _stamp(p)
        if mine:
            doc = held["doc"]
        else:
            try:
                doc = _with_held(filestore.read_json_for_write(p, empty=_empty()), held)
            except filestore.StoreUnreadable as exc:
                log.error("attention record: %s", exc)
                return {"ok": False, "error": str(exc), "opened": [], "cleared": [],
                        "written": False}
        got = apply(doc, result, now)
        due = not mine or now - held["written_at"] >= FLUSH_S or now < held["written_at"]
        write = due or bool(got["opened"] or got["cleared"] or got["moved"] or got["pruned"])
        if write:
            filestore.write_atomic(p, encode(got["doc"]))
            _HELD[p] = {"doc": got["doc"], "stamp": _stamp(p), "written_at": now,
                        "pending": {"count": 0, "seen": {}}}
        else:
            pending = held["pending"]
            pending["count"] += 1
            for rid in _present(result):
                pending["seen"][rid] = pending["seen"].get(rid, 0) + 1
            held["doc"] = got["doc"]
    return {"ok": True, "error": "", "opened": got["opened"], "cleared": got["cleared"],
            "written": write}


def _with_held(doc: dict, held) -> dict:
    """*doc* as read from the file, with the sightings this process held and another process's
    write did not carry (C4647): each still-open life's count and last-seen time, and the
    record's own count, so no sighting is lost across processes."""
    pending = (held or {}).get("pending") or {}
    if not pending.get("count"):
        return doc
    mine = held["doc"]
    observed = doc.setdefault("observed", {})
    observed["count"] = int(observed.get("count", 0)) + pending["count"]
    observed["last"] = max(str(observed.get("last") or ""),
                           str((mine.get("observed") or {}).get("last") or ""))
    for rid, n in pending["seen"].items():
        life = (doc.get("open") or {}).get(rid)
        if isinstance(life, dict):
            life["seen"] = int(life.get("seen", 0)) + n
            life["last_seen"] = max(str(life.get("last_seen") or ""),
                                    str(((mine.get("open") or {}).get(rid) or {})
                                        .get("last_seen") or ""))
    return doc


def flush() -> None:
    """Write what this process holds (C4647), merged into the file as it stands: at exit, so a
    process that stops in good order loses no sighting."""
    for p, held in list(_HELD.items()):
        if not (held.get("pending") or {}).get("count"):
            continue
        try:
            with filestore.PathLock(p):
                if held["stamp"] is not None and held["stamp"] == _stamp(p):
                    doc = held["doc"]
                else:
                    doc = _with_held(filestore.read_json_for_write(p, empty=_empty()), held)
                filestore.write_atomic(p, encode(doc))
                _HELD.pop(p, None)
        except Exception as exc:                      # noqa: BLE001 (at exit: said, not raised)
            log.error("attention record: the held sightings were not written: %s", exc)


atexit.register(flush)
