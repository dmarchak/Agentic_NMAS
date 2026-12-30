"""modules/attention_store.py — Needs attention, held in the background (C3166, slice 1).

The operator's rule (2026-11-12, CLAUDE.md): no page load or badge poll waits on a
computation. Measured before it, on the host over 6 hours: the sidebar badge read 4,023 times
at p50 1.4 s and max 60 s, Needs attention 1,721 times at p50 2.1 s and max 64 s, each request
computing the 47 sources behind one lock (C1262's shared computation), and at a heal's end
the badge's reads queued to 26 s.

**One owner per network.** This module holds, per network, each source's last result and
when it was read, and the page assembled from them (`attention.assemble`: the same folding,
acknowledgements and badge a live computation makes). One background thread (`start`, the
app's own start-up) computes; a request reads (`read`, `badge`) and never computes. A network
never computed yet draws "Reading …" (`reading`), and fills itself when its first value lands:
the badge is pushed (`PUSH_EVENT`), the list hears `attention` (`_publish`).

**Cadence** (`cadence`): each source refreshes on its own clock, FAST_S while its network is
viewed (a page's live connection is open on it, `watch`, or a page read it within VIEWED_S) or
while the source itself has rows or failed (alerting), SLOW_S otherwise. `ON_HEAD` sources
(the template check, 4.6 s of the 5.9 s a cold computation took on the host) are computed only
when their network's repository head moves (read at the network's cadence, one `git
rev-parse`), or when one of their keys is announced. A row that clears by time
(`clears_at`) has its source read again at that moment, an acknowledgement's expiry
re-assembles the page at its end.

**Events recompute only what they touch** (`mark`): every announcement and every mutating
route's declared invalidation (modules/invalidation.py `_changed`) marks the sources whose
`attention.SOURCE_KEYS` hold one of its keys (an acknowledgement re-assembles without reading
a source), and the marked sources are computed once DEBOUNCE_S after the first mark: a heal's
many step announcements are one recompute, and a fix made through Mercury clears its row
within one debounce. A key no source reads (a running card's `device_progress`) marks nothing.

**Idle costs little** (C3230: slice 1 as first built added about 18 points of one CPU on the
host while nothing was viewed, against a budget of 5). A READER's finish (its announcement,
`invalidation.READER_BY`) is the one event that comes on a timer: most readers' values move
at every run (their probe times, measured on the host 2026-11-12), so each finish marked its
sources and each was a pass of its own, about 70 full assemblies in 10 idle minutes. So
while its network is not viewed, a reader's marks are collected for IDLE_DEBOUNCE_S and
computed in one pass; any other mark (a person's change, a job's end) still comes due within
DEBOUNCE_S, and a viewed network's within DEBOUNCE_S whatever marked it. A reader commits
nothing, so its marks never reach an ON_HEAD source (its head check does). A pass that runs
anyway takes along each source whose cadence comes due within EARLY_FRACTION of it, so the
sources' cadences do not drift apart into passes of their own. Each pass is ONE assembly,
and it is what Needs attention's record sights (`attention_record.observe`, the
installation's network, C3182): the record no longer computes every source after every
reader. tests/test_attention_store_idle_work.py counts the idle work through the real
readers, store and announcements.

**Display only** (the operator, 2026-11-12): the held values draw pages. The heal pipeline
(detect, decide, guards, apply, verify, can't-fix), deploys and their before and after reads
read live and never come here; `reads()` counts every read of a held value, and
tests/test_attention_display_only.py runs those paths through the real code and holds the
count at zero.

**Never wrong-looking-right:** every held value carries its age (each source's read time, the
assembly's, drawn as "checked … ago"); a refresh that raises keeps the last good value and
says it failed (`failed` on its line, and `store.failed`); a source past its promise is
already a row (`attention._past_promise_rows`); a network that cannot be computed keeps its
last value and its age keeps growing on the page.

Process memory: a restart starts empty, and the warm-up fills the installation's network
(modules/warmup.py) before `/health` says ready.
"""

import copy
import logging
import os
import threading
import time
from modules import filestore

log = logging.getLogger(__name__)

#: How long after the first mark the marked sources are computed: a burst of announcements
#: within it is one recompute. About the operator's "about 2 s"; a heal's steps announce
#: within a second of each other (the smoke heal's end, 2026-11-12 03:46:22 to 03:47:27 UTC,
#: in flask-app's request lines).
DEBOUNCE_S = 2.0
#: How long a reader's marks are collected while their network is not viewed, before its
#: sources are computed in one pass (C3230). 30 s is the fastest periodic reader the page
#: draws (`sdn-controllers`, every 30 s), so a row a reader holds for one interval is still
#: in a pass, and Needs attention's record still sights it; in 10 idle minutes the readers'
#: finishes are at most 20 passes, against about 70 when each finish was a pass.
IDLE_DEBOUNCE_S = 30.0
#: A pass that runs anyway takes along each source whose cadence comes due within this share
#: of it (30 s of an idle source's 120 s, 5 s of a fast one's 20 s): a source is read early by
#: at most that, never late, and the cadences stay together in one pass.
EARLY_FRACTION = 0.25
#: A viewed or alerting source's cadence. The host measured the 47 sources at about 1 s warm
#: together (C3166, 2026-11-12), so a viewed network costs about 1 s of one CPU in 20 s (5%)
#: before the template check, which is ON_HEAD.
FAST_S = 20.0
#: An idle source's cadence: about 1 s in 120 s (under 1% of one CPU) with nothing viewed,
#: under the plan's 5% budget; every reader's own promise is longer than this (the fastest
#: reader's interval is 60 s, its promise 150 s), so no idle source passes its promise here.
SLOW_S = 120.0
#: A page read within this long counts as viewing its network (a page whose live connection
#: has not opened yet, or a person moving between pages): about 4.5 FAST_S.
VIEWED_S = 90.0
#: A network nobody viewed for this long, other than the installation's own, is forgotten:
#: its held value is dropped and it is computed again on its next view.
FORGET_S = 3600.0
#: The sources read only when their network's repository head moves (or their keys are
#: announced): what they read changes only with a commit.
ON_HEAD = ("template_behind_source",)
#: An open list is told to redraw when what it draws changed, and otherwise at most this often
#: while its sources were read again, so its drawn ages stay true within a minute.
REDRAW_S = 60.0
#: The live connection's event carrying a network's badge, to that network's room only.
PUSH_EVENT = "nmas_attention"
ROOM_PREFIX = "attention:"
#: Who the store's own announcement names (`invalidation.READER_BY`: it wakes no reader).
ANNOUNCED_BY = "reader:needs-attention"
#: The page keys `read` adds to a live computation's (each drawn by templates/v2/_attention.html).
STORE_KEYS = ("state", "checked_at", "oldest_at", "failed")

#: A test session computes on every read, as before (tests/conftest.py), so a test that
#: patches a source and reads the page sees it; production never does.
COMPUTE_ON_READ = False

_ASSEMBLE = "\x00assemble"        # a mark that only re-assembles (an acknowledgement)
_UNDECLARED = "\x00undeclared"    # a mark that reaches every source with no declared keys

_clock = time.time
_lock = threading.Lock()          # the held state below
_compute = threading.RLock()      # one computation at a time, whoever asks (`ensure` re-enters)
_wake = threading.Event()
_nets: dict = {}
_watchers: dict = {}              # a live connection's sid -> its page's network
_reads = [0]
_runs: dict = {}                  # a source's key -> how many times it was computed
_room_emit = None
_started = [False]


class _Net:
    """One network's held state."""

    def __init__(self):
        self.results, self.read_at, self.failed, self.timed = {}, {}, {}, {}
        # The marks of a burst: when its first mark came, and its first mark that was not a
        # reader's finish (due within DEBOUNCE_S whatever is viewed), `_marks_due_at`.
        self.dirty, self.marked_at, self.urgent_at = set(), None, None
        self.value, self.value_at, self.assemble_at = None, 0.0, None
        self.head, self.head_at = None, 0.0
        self.viewed_at = 0.0
        self.tried_at = None      # a first computation's last attempt (retried every FAST_S)
        self.pushed, self.announced, self.announced_at = None, None, 0.0


def _net(name: str) -> _Net:
    n = _nets.get(name)
    if n is None:
        n = _nets[name] = _Net()
    return n


def _iso(epoch) -> str:
    from modules.attention import _iso as iso
    return iso(epoch)


def _base(key: str) -> str:
    """A source's declared name from its key: ``grafana_source@<id>`` and a repeated name's
    ``#<n>`` are the source they were made from."""
    return key.split("@", 1)[0].split("#", 1)[0]


def _keys(sources) -> list:
    """Each source's key, its name, made unique by position where two share one."""
    out, seen = [], {}
    for src in sources:
        name = getattr(src, "__name__", "source")
        seen[name] = seen.get(name, 0) + 1
        out.append(name if seen[name] == 1 else f"{name}#{seen[name]}")
    return out


def _wanted(key: str, names) -> bool:
    from modules.attention import SOURCE_KEYS

    base = _base(key)
    return (key in names or base in names
            or (_UNDECLARED in names and base not in SOURCE_KEYS))


def _network() -> str:
    from modules.nsot import listref
    return listref.active_name()


def _current() -> str:
    from modules.config import get_current_list_name
    return get_current_list_name()


def _exists(name: str) -> bool:
    from modules.nsot import listref
    return listref.exists(name)


# ── reading the held value ─────────────────────────────────────────────────────────────────

def reads() -> int:
    """How many times a held value was read (by `read` or `badge`): display only is held by
    counting these, through the real code (tests/test_attention_display_only.py)."""
    return _reads[0]


def runs() -> dict:
    """How many times each source was computed, by its key: what the one-recompute test
    counts."""
    with _lock:
        return dict(_runs)


#: The last held page per network, kept on disk so a restart draws it at once, its own age
#: shown, while the readers refresh (the operator, 2026-11-16: "never a blank inbox after a
#: deploy"). Owner-only, replaced whole.
HELD_DIR = "attention_held"
_kept = {}


def _kept_path(network: str) -> str:
    import re

    from modules import config
    return os.path.join(config.DATA_DIR, HELD_DIR,
                        re.sub(r"[^A-Za-z0-9_.-]", "_", network) + ".json")


#: The longest between two writes of a network's held page for the next start, and when each
#: network's was last written (monotonic, `_clock`).
KEEP_S = 30.0
_kept_at: dict = {}
#: The networks whose newest held page was not written because it came inside KEEP_S of the
#: last write: the worker's next pass past KEEP_S writes it (`_keep_late`), so the kept page
#: is at most KEEP_S behind what was held (the correctness review's G6 M4).
_unkept: set = set()


def _keep(network: str, page: dict) -> None:
    """The page just held, written whole for the next start. Logged, never raised."""
    import json

    from modules.filestore import write_atomic
    from modules.outbound import mask_payload
    try:
        path = _kept_path(network)
        filestore.make_dirs(os.path.dirname(path), mode=0o700)
        # Masked at rest, as every drawing of it is masked (`read_masked`).
        write_atomic(path, json.dumps(mask_payload(copy.deepcopy(page)), default=str))
    except Exception as exc:                          # noqa: BLE001 (the live value stands)
        log.warning("attention: %s's page was not kept for the next start: %s", network, exc)


def _keep_late(now: float) -> None:
    """Each network's newest held page that `refresh` left unwritten inside KEEP_S, written
    once KEEP_S has passed since the last write; nothing computed for it."""
    with _lock:
        due = [(name, _nets[name].value) for name in sorted(_unkept)
               if name in _nets and _nets[name].value is not None
               and now - _kept_at.get(name, float("-inf")) >= KEEP_S]
        for name, _page in due:
            _kept_at[name] = now
            _unkept.discard(name)
        _unkept.intersection_update(_nets)
    if not COMPUTE_ON_READ:
        for name, page in due:
            _keep(name, page)


def forget(network: str) -> None:
    """A deleted network's page forgotten, held and kept (C4065): a new network of the same
    name draws "Reading" until its own first value, never the deleted one's rows. Logged,
    never raised: the delete has happened."""
    with _lock:
        _drop(network)
    _unkeep(network)


def _drop(network: str) -> None:
    """*network*'s held state gone; the caller holds `_lock`."""
    _nets.pop(network, None)
    _kept_at.pop(network, None)
    _unkept.discard(network)
    _kept[network] = None


def _unkeep(network: str) -> None:
    """*network*'s kept page removed from disk. Logged, never raised."""
    try:
        os.remove(_kept_path(network))
    except FileNotFoundError:
        pass
    except OSError as exc:
        log.warning("attention: %s's kept page was not removed: %s", network, exc)


def kept(network: str):
    """The page this network last held before a restart (read once), its store marked
    ``restored`` and its ``checked_at`` its own; None when none was kept, and None once this
    start's first value of the network has landed (`refresh`), so a network forgotten later
    draws "Reading", never the start's page (the correctness review's G6 M3). A consumer
    reading the held list as a current read treats ``restored`` as not known yet
    (`incident_page.item_of`, `recheck.checked_answer`)."""
    import json

    if network not in _kept:
        try:
            with open(_kept_path(network), encoding="utf-8") as fh:
                page = json.load(fh)
            page["store"] = dict(page.get("store") or {}, state="read", restored=True)
            _kept[network] = page
        except (OSError, ValueError):
            _kept[network] = None
    return copy.deepcopy(_kept[network])


def reading(network: str) -> dict:
    """The page before its network's first value lands: nothing claimed, "Reading …" drawn,
    filled when the value is pushed."""
    return {"ok": True, "headline": "Reading Needs attention", "rows": [], "unreadable": [],
            "acknowledged": [], "in_force": [], "badge": None, "expected": [], "sources": [],
            "store": {"state": "reading", "checked_at": None, "oldest_at": None,
                      "failed": []}}


def _live(network: str) -> dict:
    """A test session's read: `attention.needs_attention()` computed now for *network*, as every
    read was before C3166 (a test that stands in for it is read), with the store's own fields:
    read now, its oldest source's read, no refresh failed."""
    from modules import attention as A
    from modules.nsot import listref

    with listref.computing_for(network):
        page = dict(A.needs_attention())
    now = _iso(_clock())
    read_times = sorted(s["read_at"] for s in page.get("sources") or [] if s.get("read_at"))
    page.setdefault("store", {"state": "read", "checked_at": now,
                              "oldest_at": read_times[0] if read_times else now, "failed": []})
    return page


def read(network: str = None) -> dict:
    """The page for *network* (the request's own, by default) as the background holds it, a
    copy for this caller; `reading(network)` before its first value. Never computes (but in a
    test session, `COMPUTE_ON_READ`). Counts as a view of the network."""
    name = network or _network()
    with _lock:
        _reads[0] += 1
        n = _net(name)
        n.viewed_at = _clock()
        held, pending = n.value, n.marked_at is not None
    if COMPUTE_ON_READ:
        return _live(name)
    if held is None or pending:
        # Viewed now: marks collected while it was not are due within DEBOUNCE_S (C3230).
        _wake.set()
    if held is None:
        return kept(name) or reading(name)
    return copy.deepcopy(held)


#: `read_masked`'s masked copy of each network's held value, by the value it masked (C3788).
_masked = {}


def read_masked(network: str = None) -> dict:
    """`read`, masked on the way out (`outbound.mask_payload`, what every drawing of the page
    does), the mask applied ONCE per held value and kept beside it (C3788: 1.6 s of every
    Needs attention request on the host was masking the same 104 KB value again); a copy for
    this caller. "Reading …" and a test session's live value are masked each time."""
    from modules.outbound import mask_payload

    name = network or _network()
    with _lock:
        held = _net(name).value
    if COMPUTE_ON_READ or held is None:
        return mask_payload(read(name))
    read(name)                                    # counted as a view, its wake rule kept
    with _lock:
        kept = _masked.get(name)
    if kept is None or kept[0] is not held:
        kept = (held, mask_payload(copy.deepcopy(held)))
        with _lock:
            _masked[name] = kept
    return copy.deepcopy(kept[1])


def badge(network: str = None):
    """*network*'s badge as held (`attention.badge_of`'s), a copy with ``at``, when it was
    assembled (a page drops a pushed badge older than the one it drew); None before its first
    value. Never computes (but in a test session). Counts as a view of the network."""
    name = network or _network()
    if COMPUTE_ON_READ:
        page = read(name)
        return dict(page["badge"], at=page["store"]["checked_at"]) if page["badge"] else None
    with _lock:
        _reads[0] += 1
        n = _net(name)
        n.viewed_at = _clock()
        held, pending = n.value, n.marked_at is not None
    if held is None or pending:
        _wake.set()
    if held is None:
        held = kept(name)                             # the last page before a restart
        if not held or not held.get("badge"):
            return None
    return dict(held["badge"], at=held["store"]["checked_at"])


# ── events ─────────────────────────────────────────────────────────────────────────────────

def _touched(keys) -> set:
    """The sources (by declared name) a change under *keys* moves, `_ASSEMBLE` for an
    acknowledgement, and `_UNDECLARED` for any source that declares nothing (only a test's)."""
    from modules.attention import SOURCE_KEYS

    keys = set(keys or ()) - {"attention"}         # the store's own announcement moves nothing
    if not keys:
        return set()
    out = {name for name, ks in SOURCE_KEYS.items() if keys & set(ks)}
    if "acknowledgements" in keys:
        out.add(_ASSEMBLE)
    out.add(_UNDECLARED)
    return out if out - {_UNDECLARED} or _undeclared_sources() else set()


def _undeclared_sources() -> bool:
    """Whether any source in `attention.SOURCES` declares no keys (a test's planted source;
    tests/test_attention_badge.py holds SOURCES and SOURCE_KEYS equal in the product)."""
    from modules import attention as A

    return any(_base(k) not in A.SOURCE_KEYS for k in _keys(A.SOURCES))


def mark(keys, by: str = "") -> None:
    """A change under *keys* (an announcement, or a mutating route's declared invalidation):
    the sources it moves are marked in every held network, computed once DEBOUNCE_S after the
    first mark of a burst. Cheap and never raises into its caller's change.

    An acknowledgement (a person's own press, whose page redraws on its response) re-assembles
    every held network at once, reading no source: the acknowledged row has left the held
    value before the response is sent, so the acting page's redraw and its count are already
    right, and every other open page is told. Only when no computation holds the store: one
    that does assembles after it from the same mark, so the press never waits on it.

    A reader's finish (*by* `invalidation.READER_BY`) marks no ON_HEAD source (a reader
    commits nothing; the head check reads them), and is collected for IDLE_DEBOUNCE_S while
    its network is not viewed (C3230); every other mark comes due within DEBOUNCE_S."""
    from modules.invalidation import READER_BY

    reader = str(by or "").startswith(READER_BY)
    touched = _touched(keys)
    if reader:
        touched -= set(ON_HEAD)
        if not touched - {_UNDECLARED} and not _undeclared_sources():
            touched = set()
    if not touched:
        return
    now = _clock()
    with _lock:
        for n in _nets.values():
            n.dirty |= touched
            if n.marked_at is None:
                n.marked_at = now
            if not reader and n.urgent_at is None:
                n.urgent_at = now
        held = [name for name, n in _nets.items() if n.value is not None]
    if _ASSEMBLE in touched and held and _compute.acquire(blocking=False):
        try:
            for name in held:
                refresh(name, compute=False)
        except Exception as exc:                      # noqa: BLE001 (the debounce assembles it)
            log.error("attention store: an acknowledgement's assembly failed: %s", exc)
        finally:
            _compute.release()
    _wake.set()


# ── computing ──────────────────────────────────────────────────────────────────────────────

def ensure(network: str):
    """*network*'s first value: computed unless one is held when the computation's turn comes
    (the warm-up and the worker both ask for it at start; one computes)."""
    with _compute:
        with _lock:
            held = _nets.get(network)
            if held is not None and held.value is not None:
                return held.value
        return refresh(network)


def refresh(network: str, names=None, *, publish: bool = True, compute: bool = True):
    """Compute *names* (each source when None; a source never computed is computed whatever
    *names* says) for *network* now, keep each result with its read time, assemble the page
    and hold it; then push the badge and tell the list, when what they draw moved (unless
    not *publish*). A source whose adapter raises keeps its last good value and says its
    refresh failed. Not *compute*: no source is read, the page is assembled again from what
    is held (an acknowledgement, `mark`). The worker's one step and the warm-up's. (The worker
    asks only for networks that exist, `_known`.)"""
    from modules import attention as A
    from modules.nsot import listref

    with _compute:
        with listref.computing_for(network):
            sources = A.every_source()
            keys = _keys(sources)
            with _lock:
                n = _net(network)
                have = set(n.results)
            for key, src in zip(keys, sources):
                if not compute:
                    break
                if not (names is None or key not in have or _wanted(key, names)):
                    continue
                res, error = A.run_source(src)
                stamp = _clock()
                with _lock:
                    _runs[key] = _runs.get(key, 0) + 1
                    kept = n.results.get(key)
                    if error and kept is not None and kept.get("state") == "read":
                        n.failed[key] = {"at": _iso(stamp), "error": error}
                    else:
                        n.results[key] = res
                        n.failed.pop(key, None)
                    n.read_at[key] = stamp
            with _lock:
                for gone in set(n.results) - set(keys):
                    n.results.pop(gone, None)
                    n.read_at.pop(gone, None)
                    n.failed.pop(gone, None)
                results = [copy.deepcopy(n.results[k]) for k in keys if k in n.results]
                failed = {n.results[k]["source"]: dict(v, label=n.results[k]["label"])
                          for k, v in n.failed.items() if k in n.results}
                checked = {k: _checked_at(n, k) for k in keys if k in n.read_at}
                read_times = list(checked.values())
                for res, k in zip(results, [k for k in keys if k in n.results]):
                    if _base(k) in ON_HEAD and k in checked:
                        # Checked when its head was last read unmoved (C3402); its value keeps
                        # the time it was computed (``value_at``).
                        res["value_at"] = res.get("value_at") or res.get("read_at")
                        res["read_at"] = _iso(checked[k])
                timed = {k: _clears_at(n.results[k]) for k in keys if k in n.results}
            page = A.assemble(results)
        _keep_first_since(page)
        now = _clock()
        for line in page["sources"]:
            if line["source"] in failed:
                line["failed"] = {"at": failed[line["source"]]["at"],
                                  "error": failed[line["source"]]["error"]}
        page["store"] = {"state": "read", "checked_at": _iso(now),
                         "oldest_at": _iso(min(read_times)) if read_times else _iso(now),
                         "failed": sorted(v["label"] for v in failed.values())}
        with _lock:
            # C4556: the store cleared while this pass read (`clear`, a test's start): its
            # value belongs to the dropped holder, so it is neither held nor pushed. Pushed,
            # it was recorded as the new holder's (`_publish`), and that holder's own equal
            # value was then never pushed to a page that connected in between.
            dropped = _nets.get(network) is not n
            if not dropped:
                n.value, n.value_at = page, now
                n.timed = {k: t for k, t in timed.items() if t}
                n.assemble_at = _ack_ends(page)
                # This start's own value: the page kept before it is never drawn again (G6 M3).
                _kept[network] = None
        if dropped:
            return page
        # Kept for the next start at most every KEEP_S (the overnight speed pass, 2026-11-17:
        # the masked write was 0.17 s of a 0.85 s heal-only recompute, measured on the host,
        # paid every DEBOUNCE_S while a heal runs); a start restores a page that old at most,
        # drawn "restored" with its own age: one skipped here is written by the worker's next
        # pass past KEEP_S (`_keep_late`, the correctness review's G6 M4).
        with _lock:
            due = now - _kept_at.get(network, float("-inf")) >= KEEP_S
            if due:
                _kept_at[network] = now
                _unkept.discard(network)
            else:
                _unkept.add(network)
        if not COMPUTE_ON_READ and due:
            _keep(network, page)
    if publish:
        _publish(network, page)
    if compute:
        _sight(network, page, now)
    return page


def _keep_first_since(page: dict) -> None:
    """C2028: a row whose ``since`` is its source's latest read (`attention.SINCE_IS_A_READ`)
    takes its open life's first sighting from Needs attention's record, so a standing
    condition keeps its age. The record is read only when the page holds such a row, outside
    the computation's hold; a read writes nothing, and a failure is logged and leaves the
    rows' own."""
    from modules import attention as A

    if not any((str(x.get("source") or "").split("@", 1)[0], x.get("kind")) in A.SINCE_IS_A_READ
               for r in (page.get("rows") or []) + (page.get("mercury") or [])
               for x in [r] + list(r.get("attached") or [])):
        return
    try:
        from modules import attention_record
        got = attention_record.read()
        lives = ((got.get("doc") or {}).get("open") or {}) if got["state"] == "read" else {}
        A.keep_first_since(page, {rid: life.get("first_seen") for rid, life in lives.items()
                                  if isinstance(life, dict)})
    except Exception as exc:                          # noqa: BLE001 (the rows keep their own)
        log.error("attention store: the record's first sightings were not read: %s", exc)


def _sight(network: str, page: dict, now: float) -> None:
    """Needs attention's record of sightings takes this assembly (C1192, C3182): what the page
    now draws, for the installation's own network, in the worker's process (a process that
    started no worker sights nothing, as one that started no readers did). Outside the
    computation's hold, so a person's acknowledgement never waits on the record's write. An
    acknowledgement's own assembly (`mark`, no source read) is sighted by the pass after its
    debounce. A failure is logged and never stops the store."""
    if not _started[0]:
        return
    try:
        if network != _current():
            return
        from modules import attention_record
        attention_record.observe(page, now=now)
    except Exception as exc:                          # noqa: BLE001 (the next pass sights)
        log.error("attention store: %s's sighting was not recorded: %s", network, exc)


def _clears_at(result: dict):
    """The soonest moment one of *result*'s rows clears or changes by time (`clears_at`,
    `changes_at`, C2129), as an epoch; None if none."""
    from modules.attention import _ts

    # Mercury's own rows clear by time too (drawn on System health, the UX fork's step 5a).
    at = [_ts(r.get(k))
          for top in (result.get("rows") or []) + (result.get("mercury") or [])
          for r in [top] + (top.get("folded") or [])
          for k in ("clears_at", "changes_at") if r.get(k)]
    at = [t for t in at if t]
    return min(at) if at else None


def _ack_ends(page: dict):
    """When an acknowledgement with a declared expiry ends, and its row comes back."""
    from modules.attention import _ts

    at = [_ts(k.get("until")) for k in page.get("acknowledged") or [] if k.get("expires")]
    at = [t for t in at if t]
    return min(at) if at else None


def _head(network: str) -> str:
    """*network*'s repository head ("" when it has none, or it cannot be read): what moves
    when a commit lands. One `git rev-parse`, about 3 ms."""
    from modules.nsot import listref
    from modules.nsot.repo import has_repository, run_git

    try:
        repo = listref.resolve(network).repo_dir
        if not has_repository(repo):
            return ""
        proc = run_git(repo, "rev-parse", "HEAD", timeout=10)
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except Exception as exc:                          # noqa: BLE001 (read at the next cadence)
        log.warning("attention store: %s's head could not be read: %s", network, exc)
        return ""


def _checked_at(n: _Net, key: str) -> float:
    """When *key* on network *n* was last checked: its computation, or for an ON_HEAD source
    the later of that and the last read of its head (C3402: the template check is recomputed
    only when the head moves, so a head read unmoved finds its value current; drawn as the
    time of its computation, it was "the oldest, 3 h ago" while nothing was stale). A head not
    read ("") checks nothing."""
    at = n.read_at[key]
    if _base(key) in ON_HEAD and n.head:
        return max(at, n.head_at)
    return at


def cadence(n: _Net, key: str, viewed: bool):
    """How long *key*'s held result stands on network *n* before it is computed again: None
    for an ON_HEAD source (its head decides), FAST_S while viewed or while it alerts (it has
    rows, could not be read, or its last refresh failed), else SLOW_S."""
    if _base(key) in ON_HEAD:
        return None
    res = n.results.get(key) or {}
    alerting = bool(res.get("rows")) or res.get("state") not in ("read", None) \
        or key in n.failed
    return FAST_S if (viewed or alerting) else SLOW_S


def _viewed(name: str, n: _Net, now: float) -> bool:
    return name in _watchers.values() or now - n.viewed_at <= VIEWED_S


def _known(now: float) -> list:
    """The networks the worker keeps: the installation's own, each a live connection shows,
    and each held, less those nobody viewed for FORGET_S and those deleted (computing one
    would make its folder again, C638)."""
    try:
        own = _current()
    except Exception as exc:                          # noqa: BLE001
        log.warning("attention store: the installation's network could not be read: %s", exc)
        own = ""
    names = set(_nets) | set(_watchers.values()) | ({own} if own else set())
    for name in sorted(names):
        idle = name != own and name not in _watchers.values() and (
            name not in _nets or now - _nets[name].viewed_at > FORGET_S)
        try:
            gone = not _exists(name)
        except Exception as exc:                      # noqa: BLE001 (kept: asked again next pass)
            log.warning("attention store: whether %s exists could not be read: %s", name, exc)
            gone = False
        if gone:
            # A network deleted by another process: its kept page goes too (C4065).
            _drop(name)
            _unkeep(name)
            names.discard(name)
        elif idle and name in _nets:
            _nets.pop(name, None)
            names.discard(name)
    return sorted(names)


def _plan(now: float) -> list:
    """What is due at *now*: ``(network, names or None, whether its head is due)`` per
    network, each network's marked sources taken off its marks."""
    out = []
    with _lock:
        for name in _known(now):
            n = _net(name)
            if n.value is None:
                # Never computed: at once, and a first computation that failed again after
                # FAST_S, never in a loop.
                if n.tried_at is None or now - n.tried_at >= FAST_S:
                    n.tried_at = now
                    out.append((name, None, False))
                continue
            todo = set()
            viewed = _viewed(name, n, now)
            due_at = _marks_due_at(n, viewed)
            if due_at is not None and now >= due_at:
                todo |= n.dirty
                n.dirty, n.marked_at, n.urgent_at = set(), None, None
            for key, at in n.read_at.items():
                every = cadence(n, key, viewed)
                if every is not None and now - at >= every:
                    todo.add(key)
            todo |= {k for k, t in n.timed.items() if now >= t}
            if n.assemble_at and now >= n.assemble_at:
                todo.add(_ASSEMBLE)
            head_due = now - n.head_at >= (FAST_S if viewed else SLOW_S)
            if todo:
                # A pass that runs anyway takes along each source due within EARLY_FRACTION of
                # its cadence: one pass, one assembly, where they would drift into several.
                for key, at in n.read_at.items():
                    every = cadence(n, key, viewed)
                    if every is not None and now - at >= every * (1 - EARLY_FRACTION):
                        todo.add(key)
            if todo or head_due:
                out.append((name, todo, head_due))
    return out


def _marks_due_at(n: _Net, viewed: bool):
    """When network *n*'s marked sources are computed: DEBOUNCE_S after the burst's first
    mark while it is viewed, or after its first mark that was not a reader's finish (a
    person's change, a job's end); otherwise IDLE_DEBOUNCE_S after its first mark (C3230).
    None when nothing is marked."""
    if n.marked_at is None:
        return None
    at = n.marked_at + (DEBOUNCE_S if viewed else IDLE_DEBOUNCE_S)
    if n.urgent_at is not None:
        at = min(at, n.urgent_at + DEBOUNCE_S)
    return at


def step(now: float = None) -> int:
    """The worker's one pass at *now*: every network's due sources computed, each network's in
    one refresh (one assembly, one push). Returns how many networks were refreshed."""
    now = _clock() if now is None else now
    done = 0
    for name, todo, head_due in _plan(now):
        if head_due:
            head = _head(name)
            with _lock:
                n = _net(name)
                moved = n.head is not None and head != n.head
                n.head, n.head_at = head, now
            if moved:
                todo = set(todo) | set(ON_HEAD)
        if todo is None or todo:
            try:
                ensure(name) if todo is None else refresh(name, todo)
                done += 1
            except Exception as exc:                  # noqa: BLE001 (kept; its age says so)
                log.error("attention store: %s could not be computed (its last value is kept "
                          "and its age shows it): %s", name, exc)
    _keep_late(now)
    return done


def _seconds_to_next(now: float) -> float:
    """How long the worker may sleep: until the soonest debounce, cadence, timed row,
    acknowledgement end or head check of any held network, or a held page's late keep."""
    soon = [SLOW_S]
    with _lock:
        soon += [_kept_at.get(name, now) + KEEP_S - now for name in _unkept if name in _nets]
        for name, n in _nets.items():
            if n.value is None:
                soon.append(0.0 if n.tried_at is None else n.tried_at + FAST_S - now)
                continue
            viewed = _viewed(name, n, now)
            due_at = _marks_due_at(n, viewed)
            if due_at is not None:
                soon.append(due_at - now)
            for key, at in n.read_at.items():
                every = cadence(n, key, viewed)
                if every is not None:
                    soon.append(at + every - now)
            soon += [t - now for t in n.timed.values()]
            if n.assemble_at:
                soon.append(n.assemble_at - now)
            soon.append(n.head_at + (FAST_S if viewed else SLOW_S) - now)
    return max(0.0, min(soon))


def run(stop: threading.Event = None) -> None:
    """The worker: a pass, then sleep until the next thing is due or a mark wakes it."""
    while stop is None or not stop.is_set():
        _wake.clear()
        try:
            step()
        except Exception as exc:                      # noqa: BLE001 (the loop goes on)
            log.error("attention store: a pass failed: %s", exc)
        # At least 0.2 s between passes: a source due at once again (a clock step) cannot spin.
        _wake.wait(timeout=max(0.2, _seconds_to_next(_clock())))


def start(spawn=None) -> bool:
    """Start the worker once a process (the app's start-up, `_start_background_daemons`);
    *spawn* starts ``spawn(target)``. False when it was already started."""
    with _lock:
        if _started[0]:
            return False
        _started[0] = True
    if spawn is None:
        threading.Thread(target=run, name="nmas-attention-store", daemon=True).start()
    else:
        spawn(run)
    return True


def clear() -> None:
    """Everything held, dropped (a test's start), the kept pages' copies read from disk and
    their write times too, as a start begins with none (`kept` reads the file again)."""
    with _lock:
        _nets.clear()
        _watchers.clear()
        _runs.clear()
        _kept.clear()
        _kept_at.clear()
        _unkept.clear()


# ── pushing ────────────────────────────────────────────────────────────────────────────────

def _badge_message(network: str, b: dict, at: str) -> dict:
    """What the live connection carries: the network and its badge's count, worst level, and
    the two moments the page marks (`next_change_at`, `stale_at`), the name of the source
    whose promise passes first (`stale_source`, C2329), and *at*, when it was assembled;
    counts, times and that label only."""
    return {"network": network, "at": at,
            "badge": {k: b.get(k) for k in ("n", "level", "next_change_at", "stale_at",
                                            "stale_source", "unreadable")}}


def _drawn(page: dict) -> tuple:
    """What the list draws, less the reading times (those tick on the page by themselves)."""
    import json

    lines = [(s["source"], s["state"], s.get("checked"), s.get("count"),
              bool(s.get("failed"))) for s in page.get("sources") or []]
    # Mercury's own rows too: Settings › System health draws them (the UX fork's step 5a,
    # C4452), so a change in them is a change drawn.
    return (json.dumps(page.get("rows"), sort_keys=True, default=str),
            json.dumps(page.get("mercury"), sort_keys=True, default=str),
            json.dumps(page.get("acknowledged"), sort_keys=True, default=str),
            json.dumps(page.get("in_force"), sort_keys=True, default=str),
            tuple(page.get("unreadable") or ()), json.dumps(page.get("expected"), default=str),
            tuple(lines), tuple(page["store"].get("failed") or ()))


def _publish(network: str, page: dict) -> None:
    """Push the badge to the network's room when it moved, and announce `attention` when what
    the list draws moved (or REDRAW_S passed while it was read again)."""
    b = _badge_message(network, page["badge"], page["store"]["checked_at"])
    drawn = _drawn(page)
    now = _clock()
    with _lock:
        n = _net(network)
        push = b["badge"] != n.pushed
        tell = drawn != n.announced or now - n.announced_at >= REDRAW_S
        n.pushed = b["badge"]
        if tell:
            n.announced, n.announced_at = drawn, now
    if push and _room_emit is not None:
        try:
            _room_emit(PUSH_EVENT, b, ROOM_PREFIX + network)
        except Exception as exc:                      # noqa: BLE001 (the next change pushes)
            log.error("attention store: %s's badge was not pushed: %s", network, exc)
    if tell:
        from modules import invalidation
        try:
            invalidation.announce(["attention"], by=ANNOUNCED_BY)
        except Exception as exc:                      # noqa: BLE001 (no socket: nobody to tell)
            log.warning("attention store: the list was not told %s moved: %s", network, exc)


def watch(sid: str, network: str) -> None:
    """A page's live connection opened on *network*: it is viewed while the connection is."""
    with _lock:
        _watchers[sid] = network
        _net(network).viewed_at = _clock()
    _wake.set()


def unwatch(sid: str) -> None:
    with _lock:
        _watchers.pop(sid, None)


def _connection_network(request) -> str:
    """The network a page's live connection is about: the one the page names (`network` in
    the connection's address, nmas_invalidation.js reads it from the sidebar's count), else
    the person's own choice, else the installation's. Any person who can open a page can
    name any network on it (`?list=`), so naming one here shows nothing more."""
    named =str(request.args.get("network") or "").strip()
    if named and _exists(named):
        return named
    try:
        from modules import network_choice
        chosen = network_choice.for_request()
    except Exception:                                 # noqa: BLE001 (no identity: no choice)
        chosen = ""
    return chosen if chosen and _exists(chosen) else _current()


def install_socket(socketio) -> None:
    """The live connection's two handlers (registration only; nothing starts): a connection
    joins its network's room and is sent the badge held now (a page that connected after the
    last push, or reconnected, is current at once); a disconnection stops counting as a view.
    And the room's sender, for `_publish`."""
    global _room_emit
    from flask import request
    from flask_socketio import emit, join_room

    _room_emit = lambda event, msg, room: socketio.emit(event, msg, to=room)  # noqa: E731

    @socketio.on("connect")
    def _attention_connect(auth=None):
        try:
            network = _connection_network(request)
            watch(request.sid, network)
            join_room(ROOM_PREFIX + network)
            with _lock:
                held = _nets.get(network)
                msg = (_badge_message(network, held.value["badge"],
                                      held.value["store"]["checked_at"])
                       if held and held.value else None)
            if msg is not None:
                emit(PUSH_EVENT, msg)
        except Exception as exc:                      # noqa: BLE001 (the page still connects)
            log.warning("attention store: a connection's network was not joined: %s", exc)

    @socketio.on("disconnect")
    def _attention_disconnect(*_args):
        try:
            unwatch(request.sid)
        except Exception as exc:                      # noqa: BLE001
            log.warning("attention store: a disconnection was not counted: %s", exc)
