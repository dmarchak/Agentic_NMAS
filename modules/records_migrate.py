"""Moving a store of Mercury's records from its files into the records database, and back
(Phase 4, docs/NSOT_PHASE4_RECORDS_POSTGRES.md section 7: deploy receipts first). The ONE owner
of each moved store's table: its definition, its writes and its reads.

**A LINE STORE** (`LineStore`, K31): an append-only file of JSON lines, one per network or one
for the installation, whose owner module writes and reads it through one seam. Deploy receipts
were the first; every store of that shape moves by the same steps, each with its own table and
its own switch (`records_store_<name>`, P4-2: store by store, for the whole installation).
`LINE_STORES` names them, in `records_db.STORES` order.

**The table keeps the file's shape exactly**, one row per file line: `audit.<store>_lines`
(receipts: `audit.receipt_lines`), the line's JSON as `body`, its sha256, and, for a line copied
from a file, its place there (`source_line`, counted over the file's non-empty lines from 1),
unique per network, so two identical lines stay two. A line written after the move has no
`source_line`. Reads return a network's copied lines in file order, then the lines written
since, so a store's own fold (receipts' `_merged`) runs unchanged.

**Moving is a person's operation** on Settings › Installation › Connections, the Record stores
card (`MOVE_STEPS`): a preview of every network's counts, then, bound to that preview, copy (a
line already there with the same hash is skipped; one there with a DIFFERENT hash refuses,
naming the network, the line and both hashes), switch (the store's setting, recorded as the
person), copy again (a line appended in between), check, and the files made read-only for the
release that follows (P4-4), so a writer still on files fails loudly. A check that fails after
the switch switches back at once, exporting any line written to the table since, so nothing is
lost and nothing is half-moved.

**Moving back** (`BACK_STEPS`) writes the lines written to the table since the move to the end
of each network's file, then switches back: a rollback loses nothing, which is why the files
stay for a release.

**The check** (`check`), also run by the `records-check` reader each cycle while a store is on
the database: per network, the file's line count against the table's copied lines, every
line's hash, and the store's folded rows from each equal row for row. A mismatch names the
store, the network, both counts and the first differing line; Needs attention draws it.

Network = the list's folder name (`config.list_slug`), as on disk, for a store kept per
network; ``""`` for one the installation keeps. The population is every file of the store that
exists, registered list or not: a property, never the list of lists.
"""

import dataclasses
import datetime
import fcntl
import hashlib
import json
import logging
from modules import words as W
import os
import re
import threading
import time
from typing import Callable
from modules import filestore

log = logging.getLogger(__name__)

#: The first store, and every function's default: a caller from before K31 meant it.
STORE = "receipts"
SETTING = "records_store_receipts"
#: The steps each operation declares, in order, as the manual's How it works page names them.
MOVE_STEPS = ("plan", "copy", "switch", "copy-again", "check", "read-only")
BACK_STEPS = ("plan", "export", "switch", "check")
STEP_WORDS = {"plan": "the preview's counts, read again and compared",
              "copy": "every file line copied into the table",
              "switch": "the store switched to the records database, recorded",
              "copy-again": "any line appended in between copied too",
              "check": "the file and the table compared, network by network",
              "read-only": "the files made read-only for a release",
              "export": "lines written since the move appended to the files"}


def _same(rows: list) -> list:
    return rows


def _row_id(obj: dict) -> tuple:
    return "row", str(obj.get("id") or "")


@dataclasses.dataclass(frozen=True)
class LineStore:
    """One append-only store of JSON lines, as the migration and the table see it.

    *files*: ``{network: path}`` of every file of the store that exists (its owner says where);
    *path_for*: a network's file, for the move back's export; *fold*: the store's own reading of
    its lines into rows (receipts fold each completion into its row), the same on both backends;
    *kind_id*: a line's ``(kind, id)`` columns; *per_network*: kept per network (the list's
    slug) or once for the installation (network ``""``)."""

    name: str
    words: str
    table: str
    files: Callable[[], dict]
    path_for: Callable[[str], str]
    fold: Callable[[list], list] = _same
    kind_id: Callable[[dict], tuple] = _row_id
    per_network: bool = True
    #: The words of a line folded into another, on the preview ("completions"), or "".
    second_kind: str = ""
    #: The store's rows in a sentence ("receipts are on the records database now").
    noun: str = "records"

    @property
    def setting(self) -> str:
        return f"records_store_{self.name}"

    @property
    def qualified(self) -> str:
        return f"audit.{self.table}"


def _receipts() -> LineStore:
    from modules.nsot import receipts

    def kind_id(obj):
        return (("completion", str(obj.get("completes") or "")) if "completes" in obj
                else ("row", str(obj.get("id") or "")))

    return LineStore(name="receipts", words="Deploy receipts", table="receipt_lines",
                     files=receipts.files, path_for=receipts.path_for, fold=receipts._merged,
                     kind_id=kind_id, second_kind="completions", noun="receipts")


def _acknowledgements() -> LineStore:
    """Needs attention's acknowledgements: one file for the installation (K31)."""
    from modules import acknowledgements as A

    return LineStore(name="acknowledgements", words="Acknowledgements",
                     table="acknowledgement_lines", files=A.files,
                     path_for=lambda _network: A._path(), per_network=False,
                     noun="acknowledgements")


def _restart_store(name: str, words: str, noun: str):
    """One of `restarts.py`'s three records, each one file for the installation (K31)."""
    def build() -> LineStore:
        from modules import restarts as R

        file_name = next(f for f, s in R.LINE_STORES.items() if s == name)
        return LineStore(name=name, words=words, table=f"{name.rstrip('s')}_lines",
                         files=lambda: R.files(file_name),
                         path_for=lambda _network: R._data(file_name), per_network=False,
                         noun=noun)
    return build


def _rotations() -> LineStore:
    """The rotation and save record: one file for the installation (K31)."""
    from modules.nsot import credential_rotation as cr

    return LineStore(name="rotations", words="Rotations and saves", table="rotation_lines",
                     files=cr.rotation_record_files,
                     path_for=lambda _network: cr._rotation_record_path(), per_network=False,
                     noun="rotations and saves")


def _breakglass_store(name: str, words: str, noun: str):
    """One of the four break-glass logs, each one file for the installation (K31)."""
    def build() -> LineStore:
        import os

        from modules import breakglass as bg
        from modules import config

        log_name = next(f for f, s in bg.LOG_STORES.items() if s == name)
        return LineStore(name=name, words=words, table=f"{name}_lines",
                         files=lambda: bg.log_files(config.DATA_DIR, log_name),
                         path_for=lambda _network: os.path.join(config.DATA_DIR, log_name),
                         per_network=False, noun=noun)
    return build


def _installation_store(name: str, words: str, noun: str, path: Callable[[], str]):
    """A store the installation keeps once, its file named by *path* when asked (an owner's
    path read late, so a test's patch of it holds), read and written through `store_rows`
    and `store_append` (K31)."""
    def build() -> LineStore:
        return LineStore(name=name, words=words, table=f"{name}_lines",
                         files=lambda: file_of(path()), path_for=lambda _network: path(),
                         per_network=False, noun=noun)
    return build


def _reveals_path() -> str:
    from modules import reveal_audit
    return reveal_audit._path()


def _host_steps_path() -> str:
    from modules import host_steps
    return host_steps.DONE


def _heartbeat_path() -> str:
    from modules import heartbeat_windows
    return heartbeat_windows._record_path()


def _removals_path() -> str:
    from modules import netbox_guard
    return netbox_guard._REMOVALS_FILE


#: Each line store, by name, built when asked (its owner module imports late), in
#: `records_db.STORES` order.
LINE_STORES = {"receipts": _receipts, "acknowledgements": _acknowledgements,
               "restarts": _restart_store("restarts", "Restarts seen", "restarts"),
               "restart_windows": _restart_store("restart_windows", "Planned-restart windows",
                                                 "windows"),
               "restart_window_ends": _restart_store(
                   "restart_window_ends", "Planned-restart windows ended early", "ends"),
               "rotations": _rotations,
               "breakglass_exports": _breakglass_store("breakglass_exports",
                                                       "Break-glass exports", "exports"),
               "breakglass_intact": _breakglass_store("breakglass_intact",
                                                      "Break-glass download verdicts",
                                                      "verdicts"),
               "breakglass_checks": _breakglass_store("breakglass_checks",
                                                      "Break-glass checks", "checks"),
               "breakglass_drills": _breakglass_store("breakglass_drills",
                                                      "Break-glass drills", "drills"),
               "reveals": _installation_store("reveals", "Reveals", "reveals", _reveals_path),
               "host_steps_done": _installation_store("host_steps_done", "Host steps said done",
                                                      "host steps", _host_steps_path),
               "heartbeat_rules": _installation_store("heartbeat_rules",
                                                      "Heartbeat window re-measures",
                                                      "re-measures", _heartbeat_path),
               "netbox_removals": _installation_store("netbox_removals", "NetBox removals",
                                                      "removals", _removals_path)}


def store_of(name: str = STORE):
    """The `LineStore` named *name*, or the document store (`records_docs.DocStore`); `Refused`
    naming the stores there are for another."""
    from modules import records_docs

    if records_docs.is_doc_store(name):
        return records_docs.store_of(name)
    build = LINE_STORES.get(name)
    if build is None:
        raise Refused(f"no record store {name!r}: the stores are "
                      f"{', '.join(list(LINE_STORES) + list(records_docs.DOC_STORES))}")
    return build()


def _docs(store: str):
    """The document stores' module when *store* is one of them (K31 part 3), else None."""
    from modules import records_docs

    return records_docs if records_docs.is_doc_store(store) else None


def _schema_sql(st: LineStore) -> tuple:
    return (
        "create schema if not exists audit",
        f"create table if not exists {st.qualified} ("
        " seq bigserial primary key,"
        " network text not null,"
        " kind text not null,"
        " id text not null default '',"
        " at timestamptz,"
        " body jsonb not null,"
        " line_sha256 bytea not null,"
        " source_line integer,"
        " unique (network, source_line))",
        f"create index if not exists {st.table}_network"
        f" on {st.qualified} (network, source_line, seq)",
    )


#: Copied lines in file order, then the lines written since, each network apart.
_ORDER = "order by (source_line is null), source_line, seq"


class Refused(ValueError):
    """Nothing was moved; the message names what was compared and both values."""


def _now() -> float:
    return time.time()


def _iso(epoch) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(epoch))) if epoch else ""


def network_of(list_name: str, store: str = STORE) -> str:
    """The table's `network` for *list_name*: its folder name for a store kept per network, ``""``
    for one the installation keeps."""
    from modules.config import list_slug

    return list_slug(list_name) if store_of(store).per_network else ""


def sha(text: str) -> bytes:
    return hashlib.sha256(text.encode("utf-8")).digest()


#: The stamp every Mercury record writes (``time.strftime("%Y-%m-%dT%H:%M:%SZ")``), ASCII digits
#: only. `_at` reads it by position: on the NMAS host, 2026-12-17, `strptime` was 3.9 s of the
#: AI calls record's 15.4 s first read (40,159 rows, two stamps a row, profiled), which the
#: start's warm-up pays before `/health` says ready (modules/warmup.py). Anything else takes
#: `strptime`'s own path, unchanged.
_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def _at(obj: dict):
    """The row's ``at`` as an aware UTC datetime, or None: what ``strptime(at,
    "%Y-%m-%dT%H:%M:%SZ")`` answers (a value out of range is None either way; the
    `datetime` constructor refuses what `strptime`'s does)."""
    at = obj.get("at") or ""
    if isinstance(at, str) and _STAMP.fullmatch(at):
        try:
            return datetime.datetime(int(at[0:4]), int(at[5:7]), int(at[8:10]), int(at[11:13]),
                                     int(at[14:16]), int(at[17:19]),
                                     tzinfo=datetime.timezone.utc)
        except ValueError:
            return None
    try:
        return datetime.datetime.strptime(obj.get("at") or "", "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return None


def _insert(conn, st: LineStore, network: str, text: str, source_line=None) -> None:
    from psycopg.types.json import Jsonb

    obj = json.loads(text)
    kind, ident = st.kind_id(obj)
    conn.execute(f"insert into {st.qualified} (network, kind, id, at, body, line_sha256,"
                 " source_line) values (%s, %s, %s, %s, %s, %s, %s)",
                 (network, kind, ident, _at(obj), Jsonb(obj), sha(text), source_line))


def ensure_schema(conn, store: str = STORE) -> None:
    for sql in _schema_sql(store_of(store)):
        conn.execute(sql)


# ── The store's writes and reads (each store's owner module calls these) ────────────────────

def append_lines(list_name: str, texts: list, store: str = STORE, network: str = None) -> None:
    """Insert *texts* (each a line as the file would hold it) in ONE transaction: all or none.
    Raises naming why when the database cannot take them."""
    from modules import records_db

    st = store_of(store)
    network = network if network is not None else network_of(list_name, store)
    with records_db.pooled() as conn:
        for text in texts:
            _insert(conn, st, network, text)


def table_lines(list_name: str, copied_only: bool = False, conn=None,
                store: str = STORE, network: str = None) -> list:
    """A network's lines from the table, as parsed JSON, in `_ORDER`. Raises when it cannot be
    read."""
    from modules import records_db

    st = store_of(store)
    sql = (f"select body from {st.qualified} where network = %s"
           + (" and source_line is not null " if copied_only else " ") + _ORDER)
    network = (network if network is not None else
               network_of(list_name, store) if st.per_network else "")
    if conn is not None:
        return [r[0] for r in conn.execute(sql, (network,)).fetchall()]
    with records_db.pooled() as c:
        return [r[0] for r in c.execute(sql, (network,)).fetchall()]


def store_rows(store: str, path: str, skip_unparsable: bool = False, network: str = "") -> dict:
    """A line store's rows, oldest first, from its file or, once moved, the records database:
    ``{"state": "absent"|"unreadable"|"ok", "rows", "error"}``. Absent and unreadable are
    different answers, and a database that does not answer is unreadable, never no rows.
    *skip_unparsable*: a store whose reader has always skipped a line that does not parse
    keeps doing so (C1327 names the disagreement; it is not settled here). *network*: the
    list's folder name for a store kept per network, ``""`` for one the installation keeps.
    The one read of the line stores that came after part 2b's first five."""
    from modules import records_db

    if records_db.backend(store) == records_db.POSTGRES:
        try:
            return {"state": "ok", "rows": table_lines("", store=store, network=network),
                    "error": ""}
        except Exception as exc:                      # noqa: BLE001 (said, never "none")
            first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            return {"state": "unreadable", "rows": [],
                    "error": f"the records database: {type(exc).__name__}: {first}"}
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    rows = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    if not skip_unparsable:
                        raise
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    return {"state": "ok", "rows": rows, "error": ""}


#: The block a windowed read takes from the end of a file at a time.
TAIL_BLOCK = 64 * 1024


def _tail_rows(path: str, floor, skip_unparsable: bool, upto: int = None) -> list:
    """The file's rows from its end (or byte *upto*) back to the first one recorded before
    *floor* (an aware datetime), oldest first. A line is split from the next at ``\\n``, a byte
    no UTF-8 character holds inside it, so a block's edge never cuts a character a line
    keeps."""
    out, rest = [], b""
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        pos = fh.tell() if upto is None else min(upto, fh.tell())
        while True:
            if pos == 0:
                lines, rest = ([rest] if rest.strip() else []), b""
            else:
                step = min(TAIL_BLOCK, pos)
                pos -= step
                fh.seek(pos)
                chunk = fh.read(step) + rest
                # The first piece may be a line's end whose start is in the block before.
                rest, *lines = chunk.split(b"\n")
            for raw in reversed(lines):
                if not raw.strip():
                    continue
                try:
                    obj = json.loads(raw.decode("utf-8"))
                except ValueError:
                    if not skip_unparsable:
                        raise
                    continue
                at = _at(obj) if isinstance(obj, dict) else None
                if at is not None and at < floor:
                    return list(reversed(out))
                out.append(obj)
            if pos == 0 and not rest:
                return list(reversed(out))


# ── C1973: the windowed read, kept per process ─────────────────────────────────────────────
# Every v2 page that draws AI spend (an AI control's readiness, Needs attention's caps, Settings'
# AI cards) read the AI calls record's window from the file again on every request: on the host
# on 2026-10-27, 11,508 lines parsed (5,751 calls that day) for 2.3 to 3.2 s a read in a quiet
# process, and SDN › Responses, Needs attention and Settings › Installation took 21 to 45 s
# in the app. The rows a window read are kept here, per file, and a later read parses only the
# bytes appended since: the work per request is the new lines, never the record.
#
# What it assumes (each checked at every read, the file read whole again when one fails): the
# file is appended to, never rewritten (the same device and inode, no shorter, and its last
# `KEPT_EDGE` bytes before the kept end unchanged); a line is kept only once its ``\n`` is
# written; the kept window is at least as old as the one asked (an older one is read whole and
# kept instead). The rows returned are copies: a caller changing one changes nothing kept.

#: How many bytes before the kept end are compared at each read, to see a rewrite.
KEPT_EDGE = 256

_kept = {}
_kept_lock = threading.Lock()


def _edge(fh, end: int) -> bytes:
    fh.seek(max(0, end - KEPT_EDGE))
    return fh.read(min(KEPT_EDGE, end))


def _copy(row):
    """A kept row as a caller may change it: a copy of a dict (anything else as it is)."""
    return dict(row) if isinstance(row, dict) else row


def _window(rows: list, floor, copies: bool = True) -> list:
    """*rows* (``(at, row)``, oldest first) from the end back to the first recorded before
    *floor*: what `_tail_rows` returns for *floor* over the same bytes, each row a copy beside
    its parsed time. With *copies* False each is the kept row itself, for a caller that only
    reads (History's AI calls, `calls.kept_all`): copying the AI calls record's 40,155 kept
    rows was 0.67 s of every History load on the host (2026-12-17), under `_kept_lock`, which
    every AI spend read waits on.

    With *copies* False the window is a slice of *rows*, its ``(at, row)`` pairs the kept ones
    (C3166): building a new pair for each kept row allocated one object a row, and with the AI
    calls record's rows kept in the process those allocations set off the collector's walks of
    them (measured on the host, 2026-12-22: 40,279 kept rows, 61 to 106 ms a read, 13 ms with
    the collector off; C3047 measured the same on a kept store). The cut is found from the end
    by the same rule, and nothing is made but the slice."""
    if not copies:
        cut = len(rows)
        while cut and not (rows[cut - 1][0] is not None and rows[cut - 1][0] < floor):
            cut -= 1
        return rows[cut:]
    out = []
    for at, row in reversed(rows):
        if at is not None and at < floor:
            break
        out.append((at, _copy(row) if copies else row))
    return out[::-1]


def _without(row, drop: tuple):
    """*row* without the keys in *drop* (a row that is no dict, as it is)."""
    if not drop or not isinstance(row, dict):
        return row
    return {k: v for k, v in row.items() if k not in drop}


def _tail_rows_kept(path: str, floor, skip_unparsable: bool, drop: tuple = (),
                    copies: bool = True) -> list:
    """`_tail_rows`, its rows kept in this process (the section's comment) without the keys in
    *drop*: a read parses only the lines appended since the last one. ``[(at, row)]``, oldest
    first, *at* the row's parsed time (None when it has none), so no caller parses it again.
    What is kept is the window's rows for as long as the process runs, so a caller drops what
    it never reads: the AI calls record's `request` was 125 of its 140 MiB on the host
    (2026-10-27), a month of whole rows 363 MiB in a process."""
    drop = tuple(drop)
    st = os.stat(path)
    ident = (st.st_dev, st.st_ino, bool(skip_unparsable), drop)
    with _kept_lock:
        k = _kept.get(path)
        with open(path, "rb") as fh:
            if k and k["ident"] == ident and k["floor"] <= floor and st.st_size >= k["end"] \
                    and _edge(fh, k["end"]) == k["edge"]:
                if st.st_size > k["end"]:
                    fh.seek(k["end"])
                    added = fh.read(st.st_size - k["end"])
                    whole = added.rfind(b"\n") + 1
                    # The new lines are parsed in full before anything is kept (C4558): a line
                    # that will not parse raises with the kept rows and end as they were, so
                    # the next read parses the same lines again, never keeping a row twice.
                    new, restart = [], False
                    for raw in added[:whole].split(b"\n"):
                        if not raw.strip():
                            continue
                        try:
                            row = json.loads(raw.decode("utf-8"))
                        except ValueError:
                            if not skip_unparsable:
                                raise
                            continue
                        at = _at(row) if isinstance(row, dict) else None
                        if at is not None and at < k["floor"]:
                            new, restart = [], True   # the read back from the end stops here
                            continue
                        new.append((at, _without(row, drop)))
                    if restart:
                        k["rows"] = new
                    else:
                        k["rows"].extend(new)
                    k["end"] += whole
                    k["edge"] = _edge(fh, k["end"])
                return _window(k["rows"], floor, copies)
            end = st.st_size
            fh.seek(max(0, end - 1))
            if end and fh.read(1) != b"\n":
                # A line still being written: read as before, and keep nothing this time.
                return [(_at(r) if isinstance(r, dict) else None, _without(r, drop))
                        for r in _tail_rows(path, floor, skip_unparsable)]
            rows = _tail_rows(path, floor, skip_unparsable, upto=end)
            kept = [(_at(r) if isinstance(r, dict) else None, _without(r, drop)) for r in rows]
            _kept[path] = {"ident": ident, "floor": floor, "end": end,
                           "edge": _edge(fh, end), "rows": kept}
            return _window(kept, floor, copies)


# ── C1980: the kept rows, on disk between starts ───────────────────────────────────────────
# A process's first read of a kept file parses all of it: on the host the AI calls record is
# 568 MB, 10.8 s in a quiet process and 66 s of the app's start (2026-12-20), and 500 MB of it
# is the request no kept row holds. The rows as they are kept (68 MB there, read back in 1.1 s)
# are written beside the record, so a start reads those and then, as any later read does, only
# the record's lines appended since.
#
# The side file is a copy that is never the answer on its own: one JSON row a line, each batch
# ended by a line `SIDE_MARK` and what it was copied from: the record's device and inode, the
# byte it was read to, the bytes before that (`_edge`), the keys left out, and how many rows the
# file holds. Anything that does not match (the record replaced, cut or rewritten, a batch cut
# short, a row that will not parse) and nothing is taken from it: the record is read whole, as
# before, and the side file written again. One process writes at a time (`PathLock`).

#: How a side file's closing line starts. No row can: a JSON row never starts with ``#``.
SIDE_MARK = b"# kept "
#: The most a closing line takes: the edge in hex, four numbers and the keys left out.
_SIDE_TAIL = 4096


def _side_mark(data: bytes):
    """The closing line of *data* (a side file, or its end), read; None when its last whole
    line is no closing line."""
    if not data.endswith(b"\n"):
        return None
    last = data[data.rfind(b"\n", 0, -1) + 1:-1]
    if not last.startswith(SIDE_MARK):
        return None
    try:
        mark = json.loads(last[len(SIDE_MARK):])
        return {"dev": int(mark["dev"]), "ino": int(mark["ino"]), "end": int(mark["end"]),
                "edge": bytes.fromhex(mark["edge"]), "drop": tuple(mark["drop"]),
                "rows": int(mark["rows"])}
    except (ValueError, KeyError, TypeError):
        return None


def _side_holds(mark, path: str, drop: tuple) -> bool:
    """Whether *mark* says its file was copied from *path* as it is: the same file, its bytes
    up to the mark's end still there and unchanged at that end, the same keys left out."""
    if mark is None or mark["drop"] != drop:
        return False
    with open(path, "rb") as fh:
        st = os.fstat(fh.fileno())
        return ((st.st_dev, st.st_ino) == (mark["dev"], mark["ino"])
                and 0 < mark["end"] <= st.st_size and _edge(fh, mark["end"]) == mark["edge"])


def kept_seed(path: str, side: str, drop: tuple = ()) -> int:
    """The rows of *path* a former process kept in *side* (`kept_save`), taken as this
    process's own, so its first read parses only what was appended since. How many; 0 when
    this process holds every row already, or the side file is absent or not the record's."""
    drop = tuple(drop)
    with _kept_lock:
        k = _kept.get(path)
        if k and k["floor"] <= _EVERY:
            return 0
        try:
            with open(side, "rb") as fh:
                data = fh.read()
            mark = _side_mark(data)
            if not _side_holds(mark, path, drop):
                return 0
            rows = [json.loads(raw) for raw in data.split(b"\n")
                    if raw and not raw.startswith(SIDE_MARK)]
        except FileNotFoundError:
            return 0
        except (OSError, ValueError) as exc:
            log.warning("%s could not be used (%s): the record is read whole",
                        os.path.basename(side), exc)
            return 0
        if len(rows) != mark["rows"]:
            log.warning("%s holds %d rows where its closing line says %d: the record is read "
                        "whole", os.path.basename(side), len(rows), mark["rows"])
            return 0
        _kept[path] = {"ident": (mark["dev"], mark["ino"], True, drop), "floor": _EVERY,
                       "end": mark["end"], "edge": mark["edge"],
                       "rows": [(_at(r) if isinstance(r, dict) else None, r) for r in rows]}
        return len(rows)


def kept_save(path: str, side: str, since, drop: tuple = (), whole: bool = False) -> int:
    """Write this process's kept rows of *path* (every row since *since*, unparsable lines
    passed over) to *side* for the next start: the rows past what it holds, or all of them
    where it is not this record's, or with *whole* (nothing could be taken from it, so a row of
    it may be the fault). How many were written."""
    from modules.config import open_secure
    from modules.filestore import PathLock

    drop = tuple(drop)
    with _kept_lock:
        k = _kept.get(path)
        if not k or k["floor"] > since or k["ident"][2:] != (True, drop):
            return 0
        (dev, ino), end, edge, rows = k["ident"][:2], k["end"], k["edge"], list(k["rows"])
    with PathLock(side):
        try:
            with open(side, "rb") as fh:
                size = os.fstat(fh.fileno()).st_size
                fh.seek(max(0, size - _SIDE_TAIL))
                mark = _side_mark(fh.read())
        except FileNotFoundError:
            mark = None
        add = not whole and _side_holds(mark, path, drop)
        if add and mark["end"] >= end:
            return 0
        new = rows[mark["rows"]:] if add else rows
        closing = SIDE_MARK + json.dumps(
            {"dev": dev, "ino": ino, "end": end, "edge": edge.hex(), "drop": list(drop),
             "rows": len(rows)}).encode("ascii") + b"\n"
        target = side if add else side + ".new"
        with open_secure(target, "ab" if add else "wb") as fh:
            for _when, row in new:
                fh.write(json.dumps(row).encode("ascii") + b"\n")
            fh.write(closing)
        if not add:
            os.replace(target, side)
    return len(new)


# ── C1980: a moved store's window read, kept between reads as the file's is ─────────────────
#
# On the records database a window read selected every row's whole body and dropped the keys
# in Python, and kept nothing: History's AI calls (`calls.kept_all`, the window from 2000)
# would have fetched every row's request on every load, about 568 MB on the host
# (2026-12-21), where on files the rows are kept and only what was appended is parsed. Here
# the keys are dropped by the server (jsonb ``body - text[]``), and the rows are kept per
# process by (store, network, keys dropped): a later read fetches only the rows whose `seq`
# is past the last kept, after one count that the kept rows are still the table's (a table
# emptied and copied again, by a move back and a second move, has new `seq`s, so the rows at
# or before the kept `seq` no longer number what was kept; a table made again has a new oid;
# a row committed late with an earlier `seq` changes the count; each reads the window whole). A
# fetched row that was copied from the file (`source_line` set), which `_ORDER` places before
# the rows written since, means a copy ran after the kept read: the window is read whole.
# A window older than the kept one is read whole and kept instead. A read of every row
# (*since* None: `store_rows_kept`, C3047) is a window older than any, and rows with no time
# are among its rows.

_pg_kept = {}


def _pg_covers(kept, since) -> bool:
    """Whether *kept* holds every row a read from *since* needs (None: every row)."""
    return kept is not None and (kept["floor"] is None
                                 or (since is not None and since >= kept["floor"]))


def _pg_rows_kept(store: str, network: str, since, drop: tuple, copies: bool) -> list:
    """The rows of *store*'s table for *network* recorded at or after *since* (None: every
    row, those with no time included), oldest first in `_ORDER`, each without the keys in
    *drop* (dropped by the server), kept between reads as the comment above says. Raises what
    the database raises."""
    from modules import records_db

    st = store_of(store)
    body = "body - %s::text[]" if drop else "body"
    head = [list(drop)] if drop else []
    key = (store, network, drop)
    with _kept_lock:
        kept = _pg_kept.get(key)
        with records_db.pooled() as c:
            if _pg_covers(kept, since):
                (count, oid) = c.execute(f"select count(*), '{st.qualified}'::regclass::oid "
                                         f"from {st.qualified} where network = %s and seq <= %s",
                                         (network, kept["seq"])).fetchone()
                if (count, oid) != (kept["count"], kept["oid"]):
                    kept = None
            if _pg_covers(kept, since):
                new = c.execute(f"select seq, at, source_line, {body} from {st.qualified} "
                                "where network = %s and seq > %s order by seq",
                                head + [network, kept["seq"]]).fetchall()
                if any(r[2] is not None for r in new):
                    kept = None
                else:
                    kept["rows"].extend((r[1], r[3]) for r in new)
                    if new:
                        kept["seq"] = new[-1][0]
                    kept["count"] += len(new)
            if not _pg_covers(kept, since):
                (count, top, oid) = c.execute(
                    f"select count(*), coalesce(max(seq), 0), '{st.qualified}'::regclass::oid "
                    f"from {st.qualified} where network = %s", (network,)).fetchone()
                window = "" if since is None else "and at >= %s "
                got = c.execute(f"select at, {body} from {st.qualified} where network = %s "
                                + window + "and seq <= %s " + _ORDER,
                                head + [network] + ([] if since is None else [since])
                                + [top]).fetchall()
                kept = {"floor": since, "seq": top, "count": count, "oid": oid,
                        "rows": [(r[0], r[1]) for r in got]}
            _pg_kept[key] = kept
        return [_copy(row) if copies else row for at, row in kept["rows"]
                if since is None or (at is not None and at >= since)]


def store_rows_since(store: str, path: str, since, slack_s: float,
                     skip_unparsable: bool = False, network: str = "",
                     drop: tuple = (), copies: bool = True) -> dict:
    """`store_rows`, for the rows recorded at or after *since* (an aware datetime) alone, read
    without reading the rest: from the file's end back, stopping at the first row recorded
    more than *slack_s* before *since* (rows are appended in the order their `at` was stamped
    to within a lock's wait, which the slack covers); on the records database, the rows whose
    `at` column is that late, kept between reads as the file's are (`_pg_rows_kept`, C1980).
    A row with no readable `at` is no window's. ``{"state", "rows", "error"}``, oldest first,
    as `store_rows` says. Each row comes without the keys in *drop*, on either backend: the
    file's kept rows hold none of them (`_tail_rows_kept`), and the database drops them
    before a row is sent. Each is a copy a caller may change, unless *copies* is False: then
    the rows are the kept rows themselves, for a caller that only reads them (`_window`)."""
    from modules import records_db

    floor = since - datetime.timedelta(seconds=slack_s)
    if records_db.backend(store) == records_db.POSTGRES:
        try:
            rows = _pg_rows_kept(store, network, since, tuple(drop), copies)
            return {"state": "ok", "rows": rows, "error": ""}
        except Exception as exc:                      # noqa: BLE001 (said, never "none")
            first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            return {"state": "unreadable", "rows": [],
                    "error": f"the records database: {type(exc).__name__}: {first}"}
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        rows = _tail_rows_kept(path, floor, skip_unparsable, drop, copies)
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    kept = [r for at, r in rows if isinstance(r, dict) and at is not None and at >= since]
    return {"state": "ok", "error": "", "rows": kept}


#: The floor of a kept read that keeps every row of the file (`store_rows_kept`).
_EVERY = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)


def store_rows_kept(store: str, path: str, skip_unparsable: bool = False,
                    network: str = "") -> dict:
    """`store_rows`, its file's rows kept in this process (`_tail_rows_kept` over the whole
    file): a read parses only the lines appended since the last one, where `store_rows` parses
    every line at every call (C3047: a store of 100,000 rows, 772 ms a read). The same answer:
    ``{"state", "rows", "error"}``, every row oldest first, each a copy of what is kept; on the
    records database the table's rows are kept too (`_pg_rows_kept`, every row), so a read
    fetches only the rows written since. What is kept is the whole store for as long as the
    process runs, so it serves a store whose readers need every row, which each read held
    anyway."""
    from modules import records_db

    if records_db.backend(store) == records_db.POSTGRES:
        try:
            return {"state": "ok", "rows": _pg_rows_kept(store, network, None, (), True),
                    "error": ""}
        except Exception as exc:                      # noqa: BLE001 (said, never "none")
            first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            return {"state": "unreadable", "rows": [],
                    "error": f"the records database: {type(exc).__name__}: {first}"}
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        rows = file_rows_kept(path, skip_unparsable)
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    return {"state": "ok", "rows": rows, "error": ""}


def store_file_ident(store: str, path: str):
    """The store file's identity, (device, inode, size, mtime), for a reader holding what it
    derived from the rows (the evidence pack keys, C4625; the step log's fold, C4630), or None
    where its rows are not the file's (the records database) or the file cannot be stated
    (absent: nothing to hold): `filestore.file_ident`."""
    from modules import filestore, records_db

    if records_db.backend(store) == records_db.POSTGRES:
        return None
    return filestore.file_ident(path)


def file_rows_kept(path: str, skip_unparsable: bool = False) -> list:
    """Every row of the line file *path*, oldest first, kept in this process: a read parses
    only the lines appended since the last one (`_tail_rows_kept` over the whole file), each
    row a shallow copy of what is kept. `store_rows_kept`'s file side, and a plain file
    store's that is not one of the records stores (the heal decisions, C4615). Raises
    `OSError` or, a line that will not parse unless *skip_unparsable*, `ValueError`."""
    return [r for _, r in _tail_rows_kept(path, _EVERY, skip_unparsable)]


def store_append(store: str, path: str, row: dict, network: str = ""):
    """Append *row* to a line store: its file, owner-only and under its cross-process lock
    (C1328), or, once moved, the records database. Raises naming why when it could not be kept:
    the caller decides whether its record failing stops it. Returns ``(offset, length)``, the
    bytes the row's line holds in the file, read under the same lock (C3839: the AI calls
    record's offsets, `calls.find` one seek), or None on the records database."""
    from modules import records_db

    if records_db.backend(store) == records_db.POSTGRES:
        append_lines("", [json.dumps(row, sort_keys=True)], store=store, network=network)
        return None
    return file_append(path, row)


def file_append(path: str, row: dict) -> tuple:
    """Append *row* as one line to the file *path*, owner-only and under its cross-process
    lock (C1328): `store_append`'s file half, and the whole of it for a line file kept on the
    host alone (the installation's settings record). Raises naming why when it could not be
    written. ``(offset, length)``: the bytes the row's line holds, read under the lock."""
    from modules.config import open_secure
    from modules.filestore import PathLock

    filestore.make_dirs(os.path.dirname(path))
    data = json.dumps(row, sort_keys=True) + "\n"
    with PathLock(path):
        with open_secure(path, "a", encoding="utf-8") as fh:
            # Under the lock no other writer moves the end: the file's size is where it starts.
            offset = os.fstat(fh.fileno()).st_size
            fh.write(data)
    return offset, len(data.encode("utf-8"))


def file_of(path: str) -> dict:
    """``{"": path}`` when *path* exists, else ``{}``: a store kept once for the installation,
    as the migration counts its files."""
    return {"": path} if os.path.exists(path) else {}


def network_files(name: str) -> dict:
    """``{network: path}`` for every list folder holding file *name*: a store kept per network,
    as the migration counts its files (every file that exists, registered list or not: a
    property, never the list of lists)."""
    from modules.config import list_folders

    out = {}
    for network, folder in list_folders().items():
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            out[network] = path
    return out


def network_path(name: str, network: str) -> str:
    """A per-network store's file for *network* (its list folder), for the move back: the
    folder on disk named so, else the one `list_data_path` derives (C4552)."""
    from modules.config import list_data_path, list_folders

    return os.path.join(list_folders().get(network) or list_data_path(network), name)


def _network_store(name: str, words: str, noun: str, file_name: str):
    """A store kept one file per network, in each list's folder (K31)."""
    def build() -> LineStore:
        return LineStore(name=name, words=words, table=f"{name}_lines",
                         files=lambda: network_files(file_name),
                         path_for=lambda network: network_path(file_name, network),
                         per_network=True, noun=noun)
    return build


# The stores kept one file per network, registered here, below the helpers they need.
LINE_STORES.update({
    "network_settings_record": _network_store("network_settings_record",
                                              "Network settings changes", "changes",
                                              "settings_record.jsonl"),
    "onboarding_runs": _network_store("onboarding_runs", "Onboarding runs", "runs",
                                      "onboarding_runs.jsonl"),
    "inventory_edits": _network_store("inventory_edits", "Inventory edits", "edits",
                                      "inventory_edits.jsonl"),
})


def _interrupted_holds() -> LineStore:
    """The operations interrupted while they held a device: one kept log per list folder under
    `device_ops/`, the folder's name the network (K31)."""
    from modules import config
    from modules.nsot import device_ops as D

    return LineStore(name="interrupted_holds", words="Interrupted operations",
                     table="interrupted_hold_lines", files=D.interrupted_files,
                     path_for=lambda network: os.path.join(config.DATA_DIR, "device_ops",
                                                           network, D.INTERRUPTED_LOG),
                     per_network=True, noun="interrupted operations")


LINE_STORES["interrupted_holds"] = _interrupted_holds


def _ai_calls_path() -> str:
    from modules.ai import calls
    return calls._path()


# Phase 8's record of every AI call (modules/ai/calls.py; the operator, 2026-10-25: a records
# store with the per-store switch), one file for the installation.
LINE_STORES["ai_calls"] = _installation_store("ai_calls", "AI calls", "calls", _ai_calls_path)


def _evidence_packs_path() -> str:
    from modules import evidence_pack
    return evidence_pack._path()


# The alerts' evidence packs (PHASE8_PLAN 15.9, P1): one file for the installation, one line per
# pack, written and read through `store_append` and `store_rows` (`modules/evidence_pack.py`).
LINE_STORES["evidence_packs"] = _installation_store("evidence_packs", "Alert evidence packs",
                                                    "packs", _evidence_packs_path)


def _alert_history_path() -> str:
    from modules import alert_history
    return alert_history._path()


# Every alert's state transitions, as Grafana timed them (the operator, 2026-10-26): one file
# for the installation, one line per transition, through `store_append` and `store_rows`
# (`modules/alert_history.py`).
LINE_STORES["alert_history"] = _installation_store("alert_history", "Alert history",
                                                   "transitions", _alert_history_path)

# Every flow Mercury installs on an SDN controller, with what it expects of it (PHASE8_PLAN
# 17.1 S5): one file per network, one line per installed or withdrawn flow, through
# `store_append` and `store_rows` (`modules/sdn/flow_intent.py`).
LINE_STORES["flow_intent"] = _network_store("flow_intent", "SDN flow intent", "flows",
                                            "flow_intent.jsonl")


def _explain_answers_path() -> str:
    from modules.ai import explain_answers
    return explain_answers._path()


# Explain's answers, kept with their frozen packs (C1853): one file for the installation, one
# line per answer, through `store_append` and `store_rows` (`modules/ai/explain_answers.py`).
LINE_STORES["explain_answers"] = _installation_store("explain_answers", "Explain answers",
                                                     "answers", _explain_answers_path)


def _alert_rule_changes_path() -> str:
    from modules import alert_rule_changes
    return alert_rule_changes._path()


# Each change to a Grafana alert rule made in Grafana, as the ruler shows it (C1886): one file
# for the installation, one line per rule seen, added, changed or removed, through
# `store_append` and `store_rows` (`modules/alert_rule_changes.py`).
LINE_STORES["alert_rule_changes"] = _installation_store("alert_rule_changes",
                                                        "Alert rule changes in Grafana",
                                                        "rule changes", _alert_rule_changes_path)


def _ai_feedback_path() -> str:
    from modules.ai import feedback
    return feedback._path()


# Was this right? on every AI answer, and the review of the answers said wrong (PHASE8_PLAN
# 16.11 item 1): one file for the installation, one line per verdict or review, through
# `store_append` and `store_rows` (`modules/ai/feedback.py`).
LINE_STORES["ai_feedback"] = _installation_store("ai_feedback", "AI answers said right or wrong",
                                                 "verdicts and reviews", _ai_feedback_path)

# The self-healing step log (board H, H6; docs/HEAL_TO_INTENT.md section 8): one file per
# network, one line per decision, act or interruption, every step masked, through
# `store_append` and `store_rows` (`modules/heal/steplog.py`).
LINE_STORES["heal_steps"] = _network_store("heal_steps", "Self-healing step log", "steps",
                                           "heal_steps.jsonl")

# Each change of where an endpoint is attached (C1793): one file per network, one line per
# change, through `store_append` and `store_rows_kept` (`modules/endpoint_history.py`).
LINE_STORES["endpoint_history"] = _network_store("endpoint_history", "Endpoint history",
                                                 "changes", "endpoint_history.jsonl")


# ── The files ────────────────────────────────────────────────────────────────────────────────

def file_networks(store: str = STORE) -> dict:
    """``{network: path}`` for every file of *store* that exists (its owner says where)."""
    return store_of(store).files()


def _file(path: str) -> list:
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [line.rstrip("\n") for line in fh if line.strip()]


#: Each line file's count as last taken (`line_count`, C4624): ``{path: (inode, offset after
#: the last newline counted, the lines before it)}``.
_line_counts = {}
_line_counts_lock = threading.Lock()


def line_count(path: str) -> int:
    """How many lines `_file` would return for *path*, counting only the bytes appended since
    the last count (C4624: the records-check reader read every store's file whole every five
    minutes to count it; on the NMAS host, 2026-12-22, the AI calls record alone was 40,283
    lines in 567.6 MB, 1.9 s and a list of every line each time). A line store is only
    appended to; a file replaced (another inode) or shorter than the place counted to is
    counted again from its start. An unterminated last line counts, as `_file` counts it, and
    is counted again next time, never kept."""
    try:
        st = os.stat(path) if path else None
    except FileNotFoundError:
        st = None
    if st is None:
        with _line_counts_lock:
            _line_counts.pop(path, None)
        return 0
    with _line_counts_lock:
        ino, offset, lines = _line_counts.get(path, (None, 0, 0))
    if ino != st.st_ino or st.st_size < offset:
        offset, lines = 0, 0
    tail = b""
    with open(path, "rb") as fh:
        fh.seek(offset)
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            *whole, tail = (tail + chunk).split(b"\n")
            for line in whole:
                offset += len(line) + 1
                if line.decode("utf-8", errors="replace").strip():
                    lines += 1
    with _line_counts_lock:
        _line_counts[path] = (st.st_ino, offset, lines)
    return lines + (1 if tail.decode("utf-8", errors="replace").strip() else 0)


def _counts(texts: list, st: LineStore = None) -> dict:
    """Lines, rows and the lines folded into them, or the first line that does not parse."""
    st = st or store_of(STORE)
    rows = folded = 0
    for n, text in enumerate(texts, 1):
        try:
            obj = json.loads(text)
        except ValueError as exc:
            return {"lines": len(texts), "unparsable": f"line {n} is not JSON ({exc})"}
        if st.kind_id(obj)[0] == "row":
            rows += 1
        else:
            folded += 1
    return {"lines": len(texts), "rows": rows, "completions": folded, "unparsable": ""}


# ── Plan, copy, check ────────────────────────────────────────────────────────────────────────

def _copied(conn, st: LineStore, network: str) -> dict:
    return {r[0]: bytes(r[1]) for r in conn.execute(
        f"select source_line, line_sha256 from {st.qualified}"
        " where network = %s and source_line is not null", (network,)).fetchall()}


def _table_exists(conn, st: LineStore) -> bool:
    return conn.execute("select to_regclass(%s) is not null", (st.qualified,)).fetchone()[0]


def plan(connector=None, store: str = STORE) -> dict:
    """What a move (or a move back) of *store* would do, writing nothing: ``{"store", "words",
    "backend", "db": {"ok", "error"}, "networks": [{"network", "lines", "rows", "completions",
    "unparsable", "copied", "since"}], "fingerprint"}``. ``copied``: the network's lines
    already in the table; ``since``: lines written there after a move. Both ``None`` when the
    database could not be asked."""
    from modules import records_db

    if _docs(store):
        return _docs(store).plan(connector, store)
    st = store_of(store)
    backend = records_db.backend(st.name)
    nets = {n: _counts(_file(p), st) for n, p in file_networks(store).items()}
    db = {"ok": False, "error": ""}
    table = {}
    try:
        with (connector or records_db.pooled)() as conn:
            if _table_exists(conn, st):
                for n, copied, since in conn.execute(
                        "select network, count(source_line), count(*) - count(source_line)"
                        f" from {st.qualified} group by network").fetchall():
                    table[n] = (copied, since)
            db["ok"] = True
    except Exception as exc:                          # noqa: BLE001 (named on the preview)
        db["error"] = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
    out = []
    for n in sorted(set(nets) | set(table)):
        c = nets.get(n) or {"lines": 0, "rows": 0, "completions": 0, "unparsable": ""}
        copied, since = table.get(n, (0, 0)) if db["ok"] else (None, None)
        out.append(dict(c, network=n, copied=copied, since=since))
    basis = json.dumps([st.name, backend, db["ok"], [(r["network"], r["lines"], r["copied"],
                                                      r["since"]) for r in out]], sort_keys=True)
    return {"store": st.name, "words": st.words, "second_kind": st.second_kind, "noun": st.noun,
            "unit": "line",
            "backend": backend, "db": db, "networks": out,
            "fingerprint": hashlib.sha256(basis.encode()).hexdigest()[:16]}


def copy(conn, store: str = STORE) -> dict:
    """Copy every file line of *store* into its table, one transaction per network.
    ``{network: {"copied", "skipped"}}``. Raises `Refused` for a line there with a different
    hash, before that network's transaction commits."""
    st = store_of(store)
    out = {}
    for network, path in file_networks(store).items():
        texts = _file(path)
        have = _copied(conn, st, network)
        copied = skipped = 0
        with conn.transaction():
            for n, text in enumerate(texts, 1):
                h = sha(text)
                if n in have:
                    if have[n] != h:
                        raise Refused(f"{network}: line {n} of the file has sha256 {h.hex()[:16]} "
                                      f"and the table holds {have[n].hex()[:16]} for it: the "
                                      f"file changed after it was copied; {network}'s copy was "
                                      "rolled back")
                    skipped += 1
                    continue
                _insert(conn, st, network, text, source_line=n)
                copied += 1
        conn.commit()
        out[network] = {"copied": copied, "skipped": skipped}
    return out


def check(connector=None, store: str = STORE) -> dict:
    """Per network, *store*'s file against its table's copied lines: counts, every hash, and the
    folded rows row for row. ``{"ok", "networks": [{"network", "file", "table", "merged":
    [file, table], "ok", "differs"}], "words"}``. Raises when the database cannot be asked."""
    from modules import records_db

    if _docs(store):
        return _docs(store).check(connector, store)
    st = store_of(store)
    results = []
    with (connector or records_db.pooled)() as conn:
        exists = _table_exists(conn, st)
        files = file_networks(store)
        nets = sorted(set(files) | set(
            r[0] for r in (conn.execute(f"select distinct network from {st.qualified}")
                           .fetchall() if exists else [])))
        for network in nets:
            texts = _file(files.get(network, ""))
            have = _copied(conn, st, network) if exists else {}
            differs = ""
            for n, text in enumerate(texts, 1):
                if n not in have:
                    differs = f"line {n} is in the file and not in the table"
                    break
                if have[n] != sha(text):
                    differs = (f"line {n} differs: file {sha(text).hex()[:16]}, table "
                               f"{have[n].hex()[:16]}")
                    break
            if not differs and len(have) > len(texts):
                differs = f"the table holds {W.counted(len(have) - len(texts), 'copied line')} the file does not"
            from_file = st.fold([json.loads(t) for t in texts])
            from_table = (st.fold(_copied_lines(conn, st, network)) if exists else [])
            if not differs and from_file != from_table:
                first = next((i for i, (a, b) in enumerate(zip(from_file, from_table)) if a != b),
                             min(len(from_file), len(from_table)))
                differs = f"the merged {st.noun} differ from row {first + 1}"
            results.append({"network": network, "file": len(texts), "table": len(have),
                            "merged": [len(from_file), len(from_table)], "ok": not differs,
                            "differs": differs})
    ok = all(r["ok"] for r in results)
    words = "; ".join(f"{r['network'] or 'the installation'}: file {r['file']} lines, table "
                      f"{r['table']}, merged {r['merged'][0]} = {r['merged'][1]}" if r["ok"] else
                      f"{r['network'] or 'the installation'}: file {r['file']} lines, table "
                      f"{r['table']}: {r['differs']}"
                      for r in results) or f"no {st.noun} in any network"
    return {"ok": ok, "networks": results, "words": words}


def _copied_lines(conn, st: LineStore, network: str) -> list:
    return [r[0] for r in conn.execute(
        f"select body from {st.qualified} where network = %s and source_line is not null "
        + _ORDER, (network,)).fetchall()]


# ── The operations ───────────────────────────────────────────────────────────────────────────

class _Lock:
    """One move or move back of any store at a time, across processes."""

    def __enter__(self):
        from modules.config import DATA_DIR, open_secure

        self.fh = open_secure(os.path.join(DATA_DIR, "records_migrate.lock"), "a")
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.fh.close()
            raise Refused("another move of a record store is running; nothing was "
                          "changed") from None
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def _switch(to: str, actor: str, verified: str, store: str = STORE) -> dict:
    from modules import installation_settings as IS
    from modules.settings_schema import write_settings

    setting = store_of(store).setting
    out = write_settings({setting: to}, actor=actor)
    if not out.get("ok"):
        raise Refused(f"the switch to {to} was refused by the settings store: {out.get('error')}")
    return IS._record({"kind": "records_store_move" if to == "postgres" else "records_store_back",
                       "actor": actor, "actor_verified": verified, "fields": [setting]})


def _chmod(mode: int, store: str = STORE) -> list:
    done = []
    for path in file_networks(store).values():
        os.chmod(path, mode)
        done.append(path)
    return done


def _preconditions(p: dict, want_backend: str, fingerprint: str) -> None:
    if fingerprint != p["fingerprint"]:
        raise Refused(f"the preview's counts moved since it was drawn (preview {fingerprint}, "
                      f"now {p['fingerprint']}): preview again")
    if p["backend"] != want_backend:
        raise Refused(f"{p['noun']} are on {p['backend']} now, not {want_backend}")
    if not p["db"]["ok"]:
        raise Refused(f"the records database does not answer: {p['db']['error']}")
    bad = [f"{r['network']}: {r['unparsable']}" for r in p["networks"] if r.get("unparsable")]
    if bad:
        raise Refused("a file line is not JSON, so it cannot be moved: " + "; ".join(bad))


def move(fingerprint: str, actor: str, verified: str, connector=None,
         store: str = STORE) -> dict:
    """Move *store* to the records database (`MOVE_STEPS`), bound to the preview's
    *fingerprint*. ``{"ok", "steps": [{"name", "ok", "detail"}], "check", "recorded",
    "switched_back"}``. Raises `Refused` (nothing changed) before the switch; after it, a failed
    check switches back and says so."""
    from modules import records_db

    if _docs(store):
        return _docs(store).move(fingerprint, actor, verified, connector, store)
    st = store_of(store)
    steps = []

    def step(name, detail, ok=True):
        steps.append({"name": name, "ok": ok, "detail": detail})

    with _Lock():
        _preconditions(plan(connector, store), records_db.FILE, fingerprint)
        step("plan", "the counts the preview drew, read again: unchanged")
        with (connector or records_db.pooled)() as conn:
            ensure_schema(conn, store)
            conn.commit()
            got = copy(conn, store)
        step("copy", ", ".join(f"{n or 'the installation'}: {v['copied']} copied, "
                               f"{v['skipped']} already there" for n, v in got.items())
             or f"no {st.noun} file in any network")
        entry = _switch(records_db.POSTGRES, actor, verified, store)
        step("switch", f"{st.noun} now read and write the records database"
             + ("" if entry.get("recorded", True) else
                f"; its record could not be written: {entry.get('record_error')}"))
        try:
            with (connector or records_db.pooled)() as conn:
                again = copy(conn, store)
            step("copy-again", ", ".join(f"{n or 'the installation'}: {v['copied']} more"
                                         for n, v in again.items()) or "nothing more")
            result = check(connector, store)
        except Exception as exc:                      # noqa: BLE001 (after the switch: undo it)
            first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            step("copy-again" if len(steps) == 3 else "check", first, ok=False)
            return {"ok": False, "steps": steps, "check": None,
                    "switched_back": _back(actor, verified, connector, store),
                    "recorded": entry.get("recorded", True)}
        step("check", result["words"], ok=result["ok"])
        if not result["ok"]:
            back = _back(actor, verified, connector, store)
            return {"ok": False, "steps": steps, "check": result, "switched_back": back,
                    "recorded": entry.get("recorded", True)}
        _chmod(0o400, store)
        step("read-only", f"{W.counted(len(file_networks(store)), 'file')} now read-only, kept for a release")
    return {"ok": True, "steps": steps, "check": result, "switched_back": None,
            "recorded": entry.get("recorded", True)}


def _back(actor: str, verified: str, connector=None, store: str = STORE) -> dict:
    """Export the lines written to *store*'s table since the move to the end of each file, then
    switch to files. The exported lines leave the table in the transaction that read them, only
    after the file holds them."""
    from modules import records_db
    from modules.config import open_secure

    st = store_of(store)
    _chmod(0o600, store)
    exported = {}
    with (connector or records_db.pooled)() as conn:
        if _table_exists(conn, st):
            for network, in conn.execute(f"select distinct network from {st.qualified}"
                                         " where source_line is null").fetchall():
                with conn.transaction():
                    got = conn.execute(f"select seq, body from {st.qualified} where network"
                                       " = %s and source_line is null order by seq",
                                       (network,)).fetchall()
                    path = st.path_for(network)
                    filestore.make_dirs(os.path.dirname(path))
                    with open_secure(path, "a", encoding="utf-8") as fh:
                        for _seq, body in got:
                            fh.write(json.dumps(body, sort_keys=True) + "\n")
                        fh.flush()
                        os.fsync(fh.fileno())
                    conn.execute(f"delete from {st.qualified} where network = %s and seq ="
                                 " any(%s)", (network, [s for s, _b in got]))
                exported[network] = len(got)
    entry = _switch(records_db.FILE, actor, verified, store)
    return {"exported": exported, "recorded": entry.get("recorded", True),
            "record_error": entry.get("record_error", "")}


def move_back(fingerprint: str, actor: str, verified: str, connector=None,
              store: str = STORE) -> dict:
    """Move *store* back to its files (`BACK_STEPS`), bound to the preview's *fingerprint*:
    the folded rows read the same before and after."""
    from modules import records_db

    if _docs(store):
        return _docs(store).move_back(fingerprint, actor, verified, connector, store)
    st = store_of(store)
    steps = []
    with _Lock():
        p = plan(connector, store)
        _preconditions(p, records_db.POSTGRES, fingerprint)
        steps.append({"name": "plan", "ok": True,
                      "detail": "the counts the preview drew, read again: unchanged"})
        names = list(file_networks(store)) or []
        with (connector or records_db.pooled)() as conn:
            if _table_exists(conn, st):
                names = sorted(set(names) | {r[0] for r in conn.execute(
                    f"select distinct network from {st.qualified}").fetchall()})
            before = {n: st.fold([r[0] for r in conn.execute(
                f"select body from {st.qualified} where network = %s " + _ORDER,
                (n,)).fetchall()]) for n in names}
        back = _back(actor, verified, connector, store)
        steps.append({"name": "export", "ok": True,
                      "detail": ", ".join(f"{n or 'the installation'}: {W.counted(c, 'line')}"
                                          for n, c in back["exported"].items())
                      or "no line was written since the move"})
        steps.append({"name": "switch", "ok": True,
                      "detail": f"{st.noun} now read and write their files again"
                      + ("" if back["recorded"] else
                         f"; its record could not be written: {back['record_error']}")})
        files = file_networks(store)
        after = {n: st.fold([json.loads(t) for t in _file(files.get(n, ""))]) for n in names}
        moved = [n for n in names if before[n] != after[n]]
        steps.append({"name": "check", "ok": not moved,
                      "detail": (f"the merged {st.noun} read the same from the files: "
                                 + ", ".join(f"{n or 'the installation'} {len(after[n])}"
                                             for n in names)
                                 if not moved else
                                 "the files read differently from the table for: "
                                 + ", ".join(moved))})
    return {"ok": not moved, "steps": steps, "recorded": back["recorded"]}


def changed() -> dict:
    """Who last moved each store, and when, for the Record stores card (C3768)."""
    from modules import records_db, settings_changed

    return settings_changed.recorded(
        [(store_of(s).setting, records_db.STORE_WORDS[s]) for s in records_db.STORES],
        ("records_store_move", "records_store_back"))


def view(cached=None) -> list:
    """The Record stores card's rows, from each store's setting and the `records-check`
    reader's stored check (never a read of the database per page view): ``[{"store", "words",
    "backend", "files", "check": {...} | None, "check_at", "check_error"}]``."""
    from modules import reader_job, records_db

    got = reader_job.read_cached("records-check") if cached is None else cached
    doc = got.get("doc") or {}
    good = (doc.get("last_good") or {})
    value = good.get("value") or {}
    attempt = doc.get("last_attempt") or {}
    # A value stored before K31 is receipts' alone, its fields at the top.
    per = value.get("stores") or ({STORE: value} if "check" in value else {})
    return [{"store": s, "words": records_db.STORE_WORDS[s], "backend": records_db.backend(s),
             "files": (per.get(s) or {}).get("files") or {},
             "check": (per.get(s) or {}).get("check"), "check_at": good.get("value_at", ""),
             "unit": "item" if _docs(s) else "line",
             "check_error": attempt.get("error", "") if attempt.get("ok") is False else ""}
            for s in records_db.STORES]
