"""modules/history_index.py — History's sources, held in the background (C3166, the timeline
index: slice 3's last piece).

The operator's rule (2026-11-12, CLAUDE.md): no page load waits on a computation. History
opened as it opens is the history-newest reader's (modules/readers/history_newest.py); every
other view of the network's History (a kind or person filter, another window, Load more, a
day jumped to) read each of the timeline's 49 sources on the request: 1.65 s warm and 11.3 s
cold for the larger of its two networks on the NMAS host (2026-12-22).

**What it holds:** per network, each source's read as `history_sources.full_reads` makes it
(the network's own view, every row of all time to `MAX_READ`, no place), the network's devices
as the page reads them, and when each source was read. A request hands them to THE timeline
(`history_sources.timeline(held=...)`), which takes each as that source's first read: the
page's window, filters and place are applied to the held rows, and a source whose held rows
stop above the page (a deep Load more into the record of AI calls, the one source past
`MAX_READ` on the host) is read from its store for that page, as any short read is. So the
page is the one the timeline reads now, by the same code.

**A device's tab** is its own view: a device's rows are not the network's rows filtered (6 of
49 sources differ, measured on the host 2026-12-23), so a device asked for is held apart,
every source read as its tab reads it (`full_reads(ref, None, device=...)`), from its first
ask until it has not been asked for KEEP_S; until its first read its tab reads now, as
before. A held read serves only the view it was read for (`history_sources._held_for`).

**Not held:** History's device filter (the page gives its members, a view of its own), one
AI call and one commit still read on the request.

**When it reads:** each source a write announces (`history_sources.ANNOUNCED`, handed here by
`invalidation._changed`, as Needs attention's store is) is read again DEBOUNCE_S after the
first mark, so a burst of a job's announcements is one read; a reader's own announcement marks
nothing (a re-read is not a write). Every source is read again at least every SLOW_S (the
silent sources, `history_sources.SILENT`, and a record written outside Mercury), and while a
network's History is asked for (within VIEWED_S) its repository's refs are compared every
HEAD_S, a move re-reading the git sources (`ON_REFS`: a commit pushed to the repository). A
network's devices moving re-reads every source, since each keeps only its devices' rows.

**Cost** (measured on the NMAS host, 2026-12-23): the larger network's every source 1.6 s
warm (13.8 s for a process's first), the other's 0.8 s; so about 2.4 s of a CPU every
SLOW_S, under 1%, and about 12 MB of rows as JSON held in this process. A device held adds
its every source, 1.0 to 1.5 s warm (four devices after 4203511d, 1,355 to 2,089 rows each),
every SLOW_S while it is kept: all twelve of the larger network's at once about 15 s every
SLOW_S, about 5% of a CPU, and only while each was asked for within KEEP_S.

**Display only:** the held reads draw History's pages; nothing in the heal pipeline or a
deploy reads them. Process memory: a restart starts empty, the first pass fills every network,
and until then a request reads the timeline itself, as before.
"""

import logging
import threading
import time

log = logging.getLogger(__name__)

#: How long after the first mark the marked sources are read: a job's burst of announcements
#: is one read. As Needs attention's store (`attention_store.DEBOUNCE_S`).
DEBOUNCE_S = 2.0
#: Every source is read again at least this often: a silent source's record and one written
#: outside Mercury wait at most this. As the history-newest reader's interval.
SLOW_S = 300.0
#: How often a viewed network's repository refs are compared (one `git show-ref`).
HEAD_S = 20.0
#: A network is viewed while its History was asked for within this.
VIEWED_S = 90.0
#: A device's view is kept this long after its tab was last asked for: a device nobody opens
#: costs nothing past it.
KEEP_S = 3600.0
#: The sources whose rows are the repository's commits (`history_sources._log`): read again
#: when the refs move.
ON_REFS = ("golden", "intent", "measured", "commits", "decisions")
#: The key a read that moved a network's rows announces, and as whom (a reader's re-read:
#: it marks nothing here and wakes no reader, `invalidation.READER_BY`).
ANNOUNCED_KEY = "history_index"
ANNOUNCED_BY = "reader:history-index"


class _Net:
    __slots__ = ("reads", "read_at", "members", "refs", "refs_at", "dirty", "marked_at",
                 "asked_at", "error", "tried_at")

    def __init__(self):
        self.reads, self.read_at, self.members = {}, {}, None
        self.refs, self.refs_at = "", 0.0
        self.dirty, self.marked_at, self.asked_at = set(), None, 0.0
        self.error, self.tried_at = "", None


_nets = {}                   # (network id, device or "") -> _Net
_lock = threading.Lock()
_wake = threading.Event()
_started = [False]
_clock = time.time


def _iso(t) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def _key(name: str) -> str:
    from modules.nsot import listref
    return listref.network_id(name)


def refresh(name: str, names=None, device: str = "") -> None:
    """Read *name*'s sources again (*names* only, or every one) and hold them: the network's
    view, or *device*'s (its tab's: no members given, as the tab reads). The network's devices
    are read first; when they moved, every source is read. A read that raises is kept as the
    view's error, its last reads held and their age growing."""
    from modules import history_sources as HS
    from modules.nsot import listref
    from modules.readers import history_newest

    key = (_key(name), device or "")
    try:
        ref = listref.resolve(name)
        members = None if device else history_newest.members(ref)
        with _lock:
            n = _nets.setdefault(key, _Net())
            n.tried_at = _clock()
            if not n.reads or members != n.members:
                names = None
        got = (HS.full_reads(ref, None, names, device=device) if device
               else HS.full_reads(ref, members, names))
        refs = HS._refs(ref.repo_dir) if getattr(ref, "repo_dir", None) else ""
    except Exception as exc:                          # noqa: BLE001 (kept, said on the page)
        log.error("history index: %s%s could not be read (its last reads are kept): %s",
                  name, f"'s device {device}" if device else "", exc)
        with _lock:
            _nets.setdefault(key, _Net()).error = f"{type(exc).__name__}: {exc}"
        return
    now = _clock()
    with _lock:
        n = _nets.setdefault(key, _Net())
        moved = names is None or any(_drawn(n.reads.get(s)) != _drawn(r) for s, r in got.items())
        if names is None:
            n.reads, n.read_at = {}, {}
        n.reads.update(got)
        n.read_at.update({s: now for s in got})
        n.members, n.refs, n.refs_at, n.error = members, refs, now, ""
        n.dirty -= set(got)
        if not n.dirty:
            n.marked_at = None
    if moved:
        # An open History page redraws its card on this (`_history_timeline.html`): a write's
        # own `history` comes before this read, so the card reads again once it has landed.
        from modules import invalidation
        try:
            invalidation.announce([ANNOUNCED_KEY], by=ANNOUNCED_BY)
        except Exception as exc:                      # noqa: BLE001 (no socket: nobody to tell)
            log.warning("history index: open pages were not told %s moved: %s", name, exc)


def _drawn(read) -> tuple:
    """What a page draws of one source's read: its rows whole, and its errors. A mark, a
    verdict, an outcome or a person changes a row in place, its time the same and most rows
    carrying no id (C4651: a Right pressed on History's dry-run record was read here and
    never told, so the page that redrew before it landed kept the record unmarked). Two
    reads with nothing changed are equal whole (every source on both of the host's
    networks, 2026-12-23), so a read tells open pages only when a row moved."""
    if not read:
        return ()
    return (read["events"], tuple(read["errors"]), tuple(read["unborn"]))


def held(ref, device: str = ""):
    """*ref*'s held reads, ``{"reads", "members", "at", "why"}`` (*at* the oldest source's
    read time; *why* a failed newest read, its reads kept), or None while none are held (a
    process's first seconds, a device's first ask: the caller reads the timeline itself). The
    network's view, or *device*'s tab's (*members* None, as the tab reads). Marks the view
    viewed; a device's is held from its first ask (the worker woken)."""
    try:
        key = (_key(ref.name), device or "")
    except Exception:                                 # noqa: BLE001 (an unknown network: read)
        return None
    with _lock:
        n = _nets.get(key)
        if n is None:
            n = _nets[key] = _Net()
        n.asked_at = _clock()
        if not n.reads:
            _wake.set()
            return None
        return {"reads": dict(n.reads), "members": n.members,
                "at": _iso(min(n.read_at.values())),
                "why": f"the history index's newest read failed: {n.error}" if n.error else ""}


def mark(keys, by: str = "") -> None:
    """A write announced under *keys*: the sources it touches (`history_sources.ANNOUNCED`)
    are read again DEBOUNCE_S after the first mark. A reader's announcement marks nothing."""
    from modules import history_sources as HS
    from modules.invalidation import READER_BY

    if str(by).startswith(READER_BY):
        return
    keys = set(keys or ())
    touched = {s for s, ks in HS.ANNOUNCED.items() if keys & set(ks)}
    if not touched:
        return
    now = _clock()
    with _lock:
        for n in _nets.values():
            n.dirty |= touched
            n.marked_at = n.marked_at or now
    _wake.set()


def _due(n: _Net, now: float):
    """``(names, check_refs)``: the sources due on *n* (None for every one) and whether its
    refs are compared now."""
    if not n.reads:
        return (None if n.tried_at is None or now - n.tried_at >= DEBOUNCE_S else set()), False
    names = {s for s, at in n.read_at.items() if now - at >= SLOW_S}
    if n.dirty and n.marked_at is not None and now - n.marked_at >= DEBOUNCE_S:
        names |= n.dirty
    viewed = now - n.asked_at < VIEWED_S
    return names, viewed and now - n.refs_at >= HEAD_S


def step(now: float = None) -> int:
    """One pass: every view's due sources read (each network's, and each device's kept).
    Returns how many views were read."""
    from modules import history_sources as HS
    from modules.nsot import listref

    now = _clock() if now is None else now
    done = 0
    try:
        names = listref.names()
    except Exception as exc:                          # noqa: BLE001 (the next pass tries again)
        log.error("history index: the networks could not be listed: %s", exc)
        return 0
    keys = {}
    for name in names:
        try:
            keys[_key(name)] = name
        except Exception:                             # noqa: BLE001 (a network going away)
            continue
    with _lock:
        # A network gone takes its devices' views with it; a device's view not asked for
        # within KEEP_S is dropped (its tab reads now again, and is held from that ask).
        for gone in [k for k, n in _nets.items() if k[0] not in keys
                     or (k[1] and now - n.asked_at >= KEEP_S)]:
            del _nets[gone]
        for k in keys:
            _nets.setdefault((k, ""), _Net())
        plan = [(keys[k[0]], k, *_due(n, now)) for k, n in _nets.items()]
    for name, key, todo, check_refs in plan:
        if check_refs:
            try:
                ref = listref.resolve(name)
                refs = HS._refs(ref.repo_dir) if getattr(ref, "repo_dir", None) else ""
            except Exception as exc:                  # noqa: BLE001 (the cadence reads it)
                log.error("history index: %s's refs could not be read: %s", name, exc)
                refs = None
            with _lock:
                n = _nets.get(key)
                if n is not None:
                    n.refs_at = now
                moved = n is not None and refs is not None and refs != n.refs
            if moved:
                git = set(ON_REFS) & set(HS.SOURCES)
                todo = git | (todo or set()) if todo is not None else None
        if todo is None or todo:
            refresh(name, todo, device=key[1])
            done += 1
    return done


def _seconds_to_next(now: float) -> float:
    soon = [SLOW_S]
    with _lock:
        for n in _nets.values():
            if not n.reads:
                soon.append(0.0 if n.tried_at is None else n.tried_at + DEBOUNCE_S - now)
                continue
            soon += [at + SLOW_S - now for at in n.read_at.values()]
            if n.dirty and n.marked_at is not None:
                soon.append(n.marked_at + DEBOUNCE_S - now)
            if now - n.asked_at < VIEWED_S:
                soon.append(n.refs_at + HEAD_S - now)
    return max(0.0, min(soon))


def run(stop: threading.Event = None) -> None:
    """The worker: a pass, then sleep until the next thing is due or a mark wakes it."""
    while stop is None or not stop.is_set():
        _wake.clear()
        try:
            step()
        except Exception as exc:                      # noqa: BLE001 (the loop goes on)
            log.error("history index: a pass failed: %s", exc)
        # At least 0.5 s between passes: a failing network retried at once cannot spin.
        _wake.wait(timeout=max(0.5, _seconds_to_next(_clock())))


def start(spawn=None) -> bool:
    """Start the worker once a process (the app's start-up); *spawn* starts ``spawn(target)``.
    False when it was already started."""
    with _lock:
        if _started[0]:
            return False
        _started[0] = True
    if spawn is None:
        threading.Thread(target=run, name="nmas-history-index", daemon=True).start()
    else:
        spawn(run)
    return True


def clear() -> None:
    """Everything held, dropped (a test's start)."""
    with _lock:
        _nets.clear()
