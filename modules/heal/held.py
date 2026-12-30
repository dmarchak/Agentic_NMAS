"""What self-healing read and could not record, kept and tried again (C3333).

A reader hands each read's lines to self-healing's steps once (`reader_job.after_any_store`),
and a step moves its own cursor past them. A step that then failed lost them: a trigger the
incident store refused (its disk full, its lock not given, its file unreadable) was logged and
nothing brought it back, so the change it named was never decided.

Two things are held, and neither holds the reading back: the reader goes on to the next lines.
- **a trigger** whose incident could not be written (`hold_trigger`, from `triggers._deliver`):
  in ``heal/undelivered.json``, or in memory while that file cannot be written either;
- **the lines** a step could not judge or record (`hold_lines`): in memory, handed to the same
  step again with its reader's next store.

**A held trigger is never recorded twice.** Before it is tried again, its key is looked for in
every incident the network holds, open OR closed: an incident that took it and has since closed
is not opened a second time, which could lead to a second write to a device (the 2026-11-25
review of the first build). A still-firing alert's trigger that reopens its closed incident
(its ``reopens``) is looked for in the open ones alone: the closed one holds its key already. It ends, said in the log, when an incident holds it, when healing
is off on its network (triggers are not replayed: `triggers`' own rule), or after `KEEP_S`.
"""

import json
import logging
import os
import threading
import time
from modules import filestore

log = logging.getLogger(__name__)

DIR, FILE = "heal", "undelivered.json"
#: A held trigger is tried again at most this often: the fastest reader stores every 5 s, and
#: a store that refused is not asked by each one.
RETRY_S = 15
#: How long a trigger or a line is held: the detection read's own reach back
#: (`detect_read`, 24 h), past which a change is old news to a device read.
KEEP_S = 86400
#: The most held at once, the oldest let go first (said): a store that refuses for hours.
MOST_TRIGGERS, MOST_LINES = 500, 2000

_guard = threading.RLock()
#: What could not be written to the file, its path with it (a test's folder is its own).
_memory = {"path": "", "rows": []}
#: ``{(path, step, store): [line]}``.
_lines = {}
_tried = {"path": "", "at": 0.0}


def _path() -> str:
    from modules import config

    return os.path.join(config.DATA_DIR, DIR, FILE)


def _ident(row: dict) -> tuple:
    return (row.get("network"), row.get("device"), (row.get("trigger") or {}).get("key"))


def _in_memory() -> list:
    p = _path()
    if _memory["path"] != p:
        _memory.update(path=p, rows=[])
    return _memory["rows"]


def triggers() -> list:
    """The triggers held now, oldest first. A file that cannot be read is said, and what is in
    memory still answers."""
    with _guard:
        kept = list(_in_memory())
    p = _path()
    stored = []
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as fh:
                stored = list(json.load(fh).get("rows") or [])
        except (OSError, ValueError, AttributeError) as exc:
            log.error("heal: the held triggers cannot be read (%s)", type(exc).__name__)
    have = {_ident(r) for r in stored}
    return stored + [r for r in kept if _ident(r) not in have]


def _change(fn) -> None:
    """Change the held rows with *fn(rows)*, which returns them; in memory while the file
    cannot be written."""
    from modules import filestore

    with _guard:
        kept = _in_memory()
        try:
            p = _path()
            filestore.make_dirs(os.path.dirname(p))
            with filestore.PathLock(p):
                doc = filestore.read_json_for_write(p, empty={})
                rows = list(doc.get("rows") or [])
                have = {_ident(r) for r in rows}
                rows = fn(rows + [r for r in kept if _ident(r) not in have])
                filestore.write_atomic(p, json.dumps({"rows": rows}, indent=1, sort_keys=True))
            kept[:] = []
        except Exception as exc:                      # noqa: BLE001 (held in memory instead)
            kept[:] = fn(list(kept))
            log.error("heal: the held triggers could not be written (%s); %d held in memory",
                      type(exc).__name__, len(kept))


def hold_trigger(network: str, device: str, trigger: dict, why: str, now: float) -> None:
    """Keep *trigger* to try again: its incident could not be written, *why*."""
    row = {"network": network, "device": device, "trigger": trigger, "since": float(now),
           "why": why}

    def add(rows):
        if _ident(row) in {_ident(r) for r in rows}:
            return rows
        rows = rows + [row]
        if len(rows) > MOST_TRIGGERS:
            log.error("heal: %d held trigger(s) let go unrecorded: more than %d are held",
                      len(rows) - MOST_TRIGGERS, MOST_TRIGGERS)
        return rows[-MOST_TRIGGERS:]

    _change(add)


def _ended(row: dict, now: float) -> str:
    """Why *row* is not tried again, in words; "" when it is still to be recorded. Raises when
    that cannot be told: it is then held on."""
    from modules.heal import incidents, policy

    if now - float(row.get("since") or 0) > KEEP_S:
        return (f"not recorded in {KEEP_S // 3600} h, so let go: "
                f"{(row.get('trigger') or {}).get('words') or '?'}")
    mode = policy.current(row["network"], now)
    if mode["mode"] == "off":
        if mode.get("state") != "ok" and not (mode.get("stopped") or {}).get("stopped"):
            raise OSError(mode.get("error") or "the heal policy cannot be read")
        return "healing is off on its network"
    got = incidents.read(row["network"])
    if got.get("state") == "unreadable":
        raise OSError(got.get("error") or "the incidents cannot be read")
    trigger = row.get("trigger") or {}
    holds = next((i.get("id") for i in got.get("incidents") or []
                  if trigger.get("key") in incidents._keys(i)
                  and (not trigger.get("reopens") or i.get("state") in incidents.OPEN_STATES)),
                 "")
    return f"{holds} holds it" if holds else ""


def due(now: float) -> list:
    """The held triggers to try again now, at most every `RETRY_S`; those that ended are
    dropped, each said."""
    p = _path()
    with _guard:
        if _tried["path"] == p and 0 <= now - _tried["at"] < RETRY_S:
            return []
        _tried.update(path=p, at=now)
    out, gone = [], set()
    for row in triggers():
        try:
            why = _ended(row, now)
        except Exception as exc:                      # noqa: BLE001 (held on, said)
            log.warning("heal: a held trigger on %s in %s waits: %s: %s", row.get("device"),
                        row.get("network"), type(exc).__name__, exc)
            continue
        if why:
            gone.add(_ident(row))
            log.log(logging.ERROR if "let go" in why else logging.INFO,
                    "heal: a held trigger on %s in %s ends: %s", row.get("device"),
                    row.get("network"), why)
        else:
            out.append(row)
    if gone:
        _change(lambda rows: [r for r in rows if _ident(r) not in gone])
    return out


def recorded(row: dict) -> None:
    """*row*'s trigger is in an incident now: it is held no more."""
    _change(lambda rows: [r for r in rows if _ident(r) != _ident(row)])


# ── Lines ───────────────────────────────────────────────────────────────────────────────────

def _line_ident(line: dict) -> tuple:
    return (line.get("ts"), line.get("dev"), line.get("mn"), line.get("text"))


def hold_lines(step: str, store: str, lines: list) -> None:
    """Keep *lines*, which *step* could not judge or record from *store*, for its next run."""
    with _guard:
        kept = _lines.setdefault((_path(), step, store), [])
        have = {_line_ident(l) for l in kept}
        kept += [l for l in lines if _line_ident(l) not in have]
        if len(kept) > MOST_LINES:
            log.error("heal: %d held line(s) of the %s step let go unjudged: more than %d are "
                      "held", len(kept) - MOST_LINES, step, MOST_LINES)
            del kept[:len(kept) - MOST_LINES]


def holds_lines(step: str, store: str) -> bool:
    with _guard:
        return bool(_lines.get((_path(), step, store)))


def take_lines(step: str, store: str, now: float) -> list:
    """The lines held for *step* from *store*, given back and held no more; one received more
    than `KEEP_S` ago is let go, said."""
    with _guard:
        kept = _lines.pop((_path(), step, store), [])
    fresh = [l for l in kept if now - float(l.get("ts") or 0) <= KEEP_S]
    old = len(kept) - len(fresh)
    if old:
        log.error("heal: %d line(s) the %s step could not judge in %d h are let go", old,
                  step, KEEP_S // 3600)
    return fresh
