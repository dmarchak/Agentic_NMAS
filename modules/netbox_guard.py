"""netbox_guard.py

Write safety for NetBox.

Three things live here:

1. **The write gate.** ``netbox_allow_writes`` defaults to off. With it off,
   :func:`assert_writes_allowed` raises and no POST / PATCH / DELETE can reach
   NetBox. ``_nb_post`` / ``_nb_patch`` / ``_nb_delete`` in
   :mod:`modules.netbox_client` are the only write paths, so gating those three
   gates everything.

2. **Dry run.** Inside :func:`dry_run`, those same three helpers record the
   operation they *would* have performed and return a synthetic object instead
   of writing. The sync logic runs unmodified and produces a create/update
   preview. Reads still hit NetBox, which is what makes the preview accurate.

3. **Provenance.** NMAS tags every object it creates ``nmas-managed`` and
   records the ids per device list in ``data/netbox_created_ids.json``.
   Removal deletes only objects in the intersection of those two — never a
   pre-existing region, site, VRF, or device.

Background: ``remove_list_from_netbox`` used to collect devices with
``site_id=`` and delete everything it found, whether NMAS had created it or
not, and that cascade also ran automatically when a device list was deleted.
Against a hand-curated NetBox that is unrecoverable data loss.
"""

import datetime
import hashlib
import json
import logging
import os
import stat
import threading

from modules import filestore as _filestore

from modules.config import DATA_DIR, list_slug

log = logging.getLogger(__name__)

#: Tag applied to every object NMAS creates.
MANAGED_TAG = "nmas-managed"
MANAGED_TAG_SLUG = "nmas-managed"

_CREATED_IDS_FILE = os.path.join(DATA_DIR, "netbox_created_ids.json")

#: What NMAS has MODIFIED, which is a different claim from what it created.
#:
#: Deliberately a **separate file**, keyed the same way. The created-id record
#: means *"NMAS created this"* and is one half of removal's `tagged AND
#: recorded` test -- so putting an update in it would make a human's object
#: deletable by NMAS, which is exactly the ownership claim an update must not
#: make. Two files means *"what has NMAS touched here"* is answerable without
#: being confusable with *"what may NMAS remove"*.
#:
#: This exists because the 2026-09-24 address incident was a PATCH:
#: ``_ensure_ip_address()`` moved one object between six devices, the object
#: never disappeared, and so the tag, the created-id record and the census
#: -- every defence there was -- had nothing to report. Weeks of silence.
_MODIFIED_FILE = os.path.join(DATA_DIR, "netbox_modified.json")

#: What a Remove DELETED, skipped and was refused, per run (C121). Nothing
#: recorded a removal: the sync status is cleared and the objects are gone,
#: so what was removed existed only in a toast and NetBox's changelog. Names
#: and ids only; a NetBox object name is not a secret. Append-only, 0600.
_REMOVALS_FILE = os.path.join(DATA_DIR, "netbox_removals.jsonl")
#: The removals record's store on the records database (K31: one file for the installation).
REMOVALS_STORE = "netbox_removals"

#: What NMAS ADOPTED: per-device objects that EXISTED in NetBox before an
#: adoption (7.3), made by a person. A third record, never merged into the
#: created one: that record is half of Remove's `tagged AND created`, so an
#: adopted object written there would become deletable, the one claim an
#: adoption must never make (the operator, 2026-09-27: a record answers ONE
#: question). Names and ids only, 0600.
_ADOPTED_FILE = os.path.join(DATA_DIR, "netbox_adopted.json")

#: A before-value that could not be read. **Not** ``None`` and not absent: a
#: field NetBox did not return and a field that was genuinely null are
#: different facts, and the second is a real before-value.
UNKNOWN_BEFORE = "<unknown>"

#: Longest before/after value recorded, measured on the **serialised** form.
#:
#: Measured by SIZE, never by type. The first version capped strings only, so
#: `local_context_data` -- a dict holding a device's whole running config --
#: went in untouched: **113,767 bytes from one sync of ten devices**, two
#: complete configs per device. *Bulk is not evidence*, which the
#: `skipped_drifted` entry proved by carrying a whole device config and
#: neither of the two hashes it had compared; this is the same error inside
#: the fix for a different one.
#:
#: Anything larger is recorded as *changed, this big, this hash* -- which is
#: the finding. The bytes are not.
_MAX_VALUE_BYTES = 200
#: One lock per record, across PROCESSES (C158): the host's scripts
#: (`nmas-netbox-status-reset`, `-mask-context`, `-repair-addresses`) write
#: these records while the app runs, and a `threading.Lock` serialised one
#: process only. Callables, so a test that re-points a path locks that file.
_created_lock = _filestore.PathLock(lambda: _CREATED_IDS_FILE)
_modified_lock = _filestore.PathLock(lambda: _MODIFIED_FILE)
_adopted_lock = _filestore.PathLock(lambda: _ADOPTED_FILE)

# Per-thread dry-run state: sync runs on a background thread, so this must not
# be global. None = writes execute normally.
_local = threading.local()


class NetBoxWriteBlocked(RuntimeError):
    """Raised when a write is attempted with ``netbox_allow_writes`` off."""


class NetBoxWriteUnauthorised(NetBoxWriteBlocked):
    """A real write with no declared authority (C155)."""


# ---------------------------------------------------------------------------
# The gate
# ---------------------------------------------------------------------------

def writes_allowed() -> bool:
    """True if the operator has enabled NetBox writes."""
    from modules.settings_schema import get_setting
    return bool(get_setting("netbox_allow_writes", False))


def assert_writes_allowed(operation: str = "write") -> None:
    """Raise :class:`NetBoxWriteBlocked` unless writes are enabled.

    A dry run is always permitted — it performs no write.
    """
    if is_dry_run():
        return
    if not writes_allowed():
        raise NetBoxWriteBlocked(
            f"NetBox {operation} blocked: writes are off for every network (Writes allowed, "
            "on Settings › Installation › Connections, NetBox connection). Use the import "
            "preview, which asks for confirmation before writing and can turn writes on with "
            "it (Source of truth › NetBox, Import into NetBox…)."
        )
    # THE CONFIRMATION IS CHECKED WHERE THE WRITE HAPPENS (C155, the operator's
    # decision). The one-shot token was consumed by the NetBox routes (today's
    # tab's then, which left at 7.8; v2's NetBox page's confirm now) before they
    # called the writer, and this checked only the switch, so any other path
    # wrote on the switch alone. Every path now declares the confirmation it
    # stands on (`for_list(..., authority=...)`): the NetBox page's token, a
    # person's Verify or Abandon, a host script's --apply. A path that declares
    # none is refused here, on first use.
    if not get_current_authority():
        raise NetBoxWriteUnauthorised(
            f"NetBox {operation} refused: this write declares no authority. Every "
            "NetBox write names the confirmation it stands on (the NetBox page's "
            "one-time confirmation, a person's Verify or Abandon, or a host "
            "script's --apply); a path that names none is refused here.")


# ---------------------------------------------------------------------------
# Dry run
# ---------------------------------------------------------------------------

#: Endpoints excluded from a plan: NMAS's own bookkeeping, not network
#: inventory. The ``nmas-managed`` tag object is created at most once per
#: NetBox and would only be noise in a preview of what is about to change.
PLAN_EXCLUDED_ENDPOINTS = ("extras/tags",)


#: A cable filter on one end -> the field holding that end's terminations (NetBox 4.x's
#: ``CableFilterSet``: ``termination_a_id`` matches a termination on end A, whatever its type).
CABLE_END_FILTERS = {"termination_a_id": "a_terminations",
                     "termination_b_id": "b_terminations"}
#: A cable filter on a termination's type (C1556): NetBox 4.6.9's ``termination_a_type`` and
#: ``termination_b_type`` both filter ``terminations__termination_type``, a termination of
#: that type on EITHER end (dcim/filtersets.py `CableFilterSet`, read 2026-12-08).
CABLE_TYPE_FILTERS = ("termination_a_type", "termination_b_type")


#: An object filter's NULL CHOICE: ``vrf_id=null`` names the objects holding no VRF, NetBox's global
#: table (C4734; measured on the lab's NetBox 4.6.9, 2027-01-01: ``ipam/prefixes/?vrf_id=null``
#: answered the 13 of 55 prefixes holding no VRF; a VRF's prefix asked so, none).
NULL_CHOICE = "null"


def params_match(obj: dict, params: dict) -> bool:
    """Approximate NetBox's list filtering against a locally-held object.

    Only needs to be good enough for the get-or-create pattern, which filters on
    ``slug``, ``name``, or a foreign key like ``device_id``.

    A cable is filtered by one of its ends (``termination_a_id``/``termination_b_id``, as
    `netbox_client._ensure_cable` looks one up) and holds its ends as ``a_terminations`` and
    ``b_terminations``, each a list of ``{object_type, object_id}``, as NetBox's cable filter
    matches any termination on that end (C1220: a planned cable was never found by its ends, so
    a dry run planned a second cable for the reciprocal CDP/LLDP pass the real run finds).
    """
    for key, value in (params or {}).items():
        if key in ("limit", "offset", "brief", "depth"):
            continue
        if key in CABLE_TYPE_FILTERS:
            held = [t for e in CABLE_END_FILTERS.values() for t in obj.get(e) or []
                    if isinstance(t, dict)] if isinstance(obj.get("a_terminations"), list) \
                else None
            if held is None or not any(str(t.get("object_type")) == str(value) for t in held):
                return False
            continue
        end = CABLE_END_FILTERS.get(key)
        if end is not None:
            held = obj.get(end)
            if not isinstance(held, list):
                return False        # not a cable: the object carries no such end
            if not any(isinstance(t, dict) and str(t.get("object_id")) == str(value)
                       for t in held):
                return False
            continue
        if key.endswith("_id") and value == NULL_CHOICE:
            # NetBox's null choice: an object holding no such reference (C4734), as a planned
            # global prefix holds no `vrf` at all.
            held = obj.get(key[:-3], obj.get(key))
            if isinstance(held, dict):
                held = held.get("id")
            if held is not None:
                return False
            continue
        candidates = [key]
        if key.endswith("_id"):
            candidates.append(key[:-3])
        for cand in candidates:
            if cand in obj:
                actual = obj[cand]
                if isinstance(actual, dict):
                    actual = actual.get("id", actual.get("name"))
                if str(actual) != str(value):
                    return False
                break
        else:
            return False        # filtered on a field the object does not carry
    return True


class _DryRunPlan:
    """Collects the operations a dry run would have performed.

    Also holds a **virtual store** of the objects it pretended to create. Without
    it, a get-or-create helper called once per device would miss the object the
    dry run "created" for the previous device and plan a duplicate — so a
    three-device import would preview three manufacturers instead of one.
    """

    def __init__(self):
        self.creates: list = []
        self.updates: list = []
        self.deletes: list = []
        self.virtual: dict = {}
        self._next_id = -1

    def synthetic_id(self) -> int:
        """A negative placeholder id, so callers chaining on ``result['id']`` work."""
        self._next_id -= 1
        return self._next_id

    def add_virtual(self, endpoint: str, obj: dict) -> None:
        """Remember an object this dry run pretended to create."""
        self.virtual.setdefault(endpoint.strip("/"), []).append(obj)

    def find_virtual(self, endpoint: str, params: dict) -> list:
        """Objects this dry run already pretended to create that match *params*."""
        return [o for o in self.virtual.get(endpoint.strip("/"), [])
                if params_match(o, params)]

    def summary(self) -> dict:
        def _counts(items):
            out: dict = {}
            for it in items:
                out[it["endpoint"]] = out.get(it["endpoint"], 0) + 1
            return out
        return {
            "creates": self.creates,
            "updates": self.updates,
            "deletes": self.deletes,
            "create_count": len(self.creates),
            "update_count": len(self.updates),
            "delete_count": len(self.deletes),
            "creates_by_type": _counts(self.creates),
            "updates_by_type": _counts(self.updates),
            "deletes_by_type": _counts(self.deletes),
        }


class dry_run:
    """Context manager putting NetBox writes into preview mode.

    >>> with dry_run() as plan:
    ...     sync_list_to_netbox("Lab", devices)
    >>> plan.summary()["create_count"]
    """

    def __enter__(self) -> _DryRunPlan:
        self.plan = _DryRunPlan()
        self._previous = getattr(_local, "plan", None)
        _local.plan = self.plan
        return self.plan

    def __exit__(self, *exc):
        _local.plan = self._previous
        return False


def is_dry_run() -> bool:
    return getattr(_local, "plan", None) is not None


def current_plan():
    return getattr(_local, "plan", None)


def record_intent(kind: str, endpoint: str, payload: dict = None,
                  obj_id=None, name: str = "", changed=False) -> None:
    """Record an operation a dry run would have performed. For an update,
    *changed* is `changed_fields()`'s answer: ``{field: {before, after}}``,
    ``{}`` for a PATCH that changes nothing, ``None`` when the object could
    not be read (unknown, which is not nothing)."""
    plan = current_plan()
    if plan is None:
        return
    if endpoint.strip("/") in PLAN_EXCLUDED_ENDPOINTS:
        return
    entry = {"endpoint": endpoint.strip("/"), "name": name, "id": obj_id,
             "payload": payload or {}}
    if changed is not False:
        entry["changed"] = changed
    getattr(plan, kind).append(entry)


# ---------------------------------------------------------------------------
# Provenance — what NMAS created
# ---------------------------------------------------------------------------

class CreatedRecordUnreadable(_filestore.StoreUnreadable):
    """The created-object record exists and cannot be read, on a write path."""


def _load_created() -> dict:
    """The record for a READ: ``{}`` when absent or unreadable. A reader that
    must tell those apart uses :func:`recorded_objects`."""
    if not _doc_exists(_CREATED_IDS_FILE):
        return {}
    try:
        return _read_doc(_CREATED_IDS_FILE)
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("netbox_guard: could not read created-id record: %s", exc)
        return {}


def _load_created_for_write() -> dict:
    """The record for a read-modify-write (C158). Unreadable is NOT empty:
    appending one entry to ``{}`` and saving it would replace every list's
    provenance, leaving each object NMAS made *tagged and unrecorded*, the
    one combination Remove cannot act on. Refuses, keeps the damaged file as
    ``.corrupt-<ts>`` and counts it."""
    try:
        return _read_doc_for_write(_CREATED_IDS_FILE)
    except _filestore.StoreUnreadable as exc:
        _FAILURES["unreadable"] += 1
        _FAILURES["last_error"] = str(exc)
        raise CreatedRecordUnreadable(str(exc)) from exc


def _save_created(data: dict) -> None:
    _write_json_atomic(_CREATED_IDS_FILE, data)


#: Each of the three documents and its store on the records database (K31 part 3), by the
#: constant naming its path, read at each call so a test's patch of the path holds.
_DOC_STORES = {"_CREATED_IDS_FILE": "netbox_created", "_MODIFIED_FILE": "netbox_modified",
               "_ADOPTED_FILE": "netbox_adopted"}


def _db_store(path: str):
    """The document store *path* is kept in once moved to the records database, else None."""
    from modules import records_docs

    for attr, store in _DOC_STORES.items():
        if globals()[attr] == path and records_docs.on_database(store):
            return store
    return None


def _read_doc(path: str):
    """The document at *path* for a READ: its file's JSON, or, once moved, the records
    database's (none there reads as ``{}``, as these readers answer an absent file). A database
    that does not answer raises `OSError`, which each reader already says as unreadable."""
    store = _db_store(path)
    if store:
        from modules import records_docs
        try:
            got = records_docs.load(store, "", {})
        except _filestore.StoreUnreadable as exc:
            raise OSError(str(exc)) from exc
        return got
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _doc_exists(path: str) -> bool:
    """Whether a reader should read *path*: once moved, always (the database answers)."""
    return bool(_db_store(path)) or os.path.exists(path)


def _read_doc_for_write(path: str):
    """The document for a read-modify-write: `filestore.read_json_for_write` on its file, or,
    once moved, the database's (`StoreUnreadable` when it cannot be asked, never ``{}``)."""
    store = _db_store(path)
    if store:
        from modules import records_docs
        return records_docs.load(store, "", {})
    return _filestore.read_json_for_write(path)


def _write_json_atomic(path: str, data: dict) -> bool:
    """Write *data* to *path* via a temp file and :func:`os.replace`.

    Never ``open(path, "w")``. Truncate-in-place leaves a window in which the
    file is a fragment, and a fragment of either of these records reads as
    **empty** -- which for the created-id record means Remove can no longer
    find objects it created (they become *tagged and unrecorded*, the one
    combination it cannot act on) and for the modified record means *"NMAS
    changed nothing"*. That is how `user_settings.json` erased itself: a
    partial read returned ``{}``, the next write persisted it.
    """
    # A PREVIEW WRITES NOTHING (C1596): every write of the created, modified and adopted
    # records comes here, so one rule covers every caller. A dry run's delete "succeeds" and its
    # caller forgets the object; that forgetting, written, disowned an object the preview only
    # simulated removing (Abandon's preview of a Planned record, Lab 9, 2026-10-23).
    if is_dry_run():
        log.debug("netbox_guard: a dry run, so %s is not written", os.path.basename(path))
        return True
    # A temp file PER WRITE (C158): the shared ``<path>.tmp`` let two writers
    # land two documents in one inode (C20's corruption). mkstemp creates it
    # 0600, and the replace carries that mode.
    store = _db_store(path)
    if store:
        from modules import records_docs
        try:
            records_docs.save(store, "", data)
            return True
        except Exception as exc:                      # noqa: BLE001 (said: False)
            log.error("netbox_guard: could not persist %s to the records database: %s",
                      os.path.basename(path), exc)
            return False
    try:
        _filestore.write_atomic(path, json.dumps(data, indent=2))
        return True
    except OSError as exc:
        log.error("netbox_guard: could not persist %s: %s",
                  os.path.basename(path), exc)
        return False


#: Fields whose list value is a **set** in NetBox's model, so a different
#: order is not a different value.
#:
#: **Named, never "every list".** Order carries meaning in plenty of places —
#: an ACL, a route-map, a prefix-list — and this project already learned that
#: once for config sections, where `section_is_unordered()` is an allowlist
#: and *order-significant anywhere wins*. The default here is likewise
#: **ordered**, and a field earns its place by being a many-to-many reference,
#: which NetBox returns in whatever order it pleases:
#:
#: * ``tags``          — m2m to tags; reaches a PATCH via the protocol-tag merge
#: * ``tagged_vlans``  — m2m to VLANs on an interface; reaches the interface PATCH
#: * ``object_types``  — m2m to content types on a custom-field definition
#:
#: Cable ``a_terminations``/``b_terminations`` are deliberately absent: they
#: are POST-only today, and a list of dicts needs a stable identity to sort on,
#: which is a different problem from this one.
UNORDERED_LIST_FIELDS = frozenset({"tags", "tagged_vlans", "object_types"})


def _sort_key(value):
    """Total order over mixed scalars, so sorting cannot raise."""
    return (type(value).__name__, repr(value))


def _unordered(field: str, value):
    """*value*, sorted, when *field* is a set rather than a sequence."""
    if field in UNORDERED_LIST_FIELDS and isinstance(value, list):
        return sorted(value, key=_sort_key)
    return value


def _comparable(value):
    """NetBox's nested form reduced to what a payload would carry.

    A PATCH sends ``{"region": 5}``; a GET returns
    ``{"region": {"id": 5, "name": "...", "url": "..."}}``. Comparing those
    raw makes **every** field look changed, so the log would record a
    modification on every no-op sync and stop meaning anything.
    """
    if isinstance(value, dict):
        if "id" in value:
            return value["id"]
        # NetBox renders an ENUM as {"value": x, "label": X} and accepts a
        # bare "x" — so without this an unchanged enum compares unequal and
        # the record logs a change that did not happen. Reachable today:
        # `_ensure_ip_address` PATCHes its whole payload when only the
        # description or VRF differs, and that payload carries `status`.
        # The same churn class as the sync timestamps, living in the
        # comparison itself rather than in a field.
        #
        # Keyed on the exact shape, so an arbitrary dict that happens to have
        # a "value" key is left alone.
        if set(value) <= {"value", "label"} and "value" in value:
            return value["value"]
        return {k: _comparable(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_comparable(v) for v in value]
    return value


def _redact(text: str) -> str:
    """Mask a value on its way into the record. **Fails closed.**

    The log filter fails *open* -- a record that cannot be redacted is written
    unredacted, because a log that silently loses entries is the worse failure
    in the file an operator reaches for when something has already gone wrong.
    **This file is not that file.** Nobody diagnoses an outage from the
    modification record, so a dropped value costs a detail and a leaked one
    costs a credential. It therefore returns a marker rather than the value
    when redaction cannot run.
    """
    try:
        from modules.redact import redact_text
        return redact_text(text)
    except Exception as exc:               # noqa: BLE001 - fails closed; tested (C1167)
        log.warning("netbox_guard: could not redact a recorded value: %s", exc)
        return "<unredactable — not recorded>"


def _redact_leaves(value):
    """Redact every string inside a structure, leaving the shape intact.

    Per leaf rather than over the serialised blob: positional redaction reads
    config-line syntax, and running it across JSON punctuation would mangle
    the document it is meant to protect.
    """
    if isinstance(value, str):
        return _redact(value)
    if isinstance(value, dict):
        return {k: _redact_leaves(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_leaves(v) for v in value]
    return value


def _serialise(value) -> str:
    return json.dumps(value, sort_keys=True, default=str)


def record_value(value):
    """What is safe to write down for *value*.

    Small values are kept, **redacted**. Large ones become
    ``{summarised, bytes, sha256}`` -- *"changed, 14.2 KB → 15.1 KB, sha
    3f2a… → 9c81…"* is the finding, and it is also the only form that stays
    readable.

    **The hash is of the RAW value, deliberately.** Hashing the masked form
    would make a credential rotation hash-identical to no change at all --
    the one movement most worth noticing, rendered invisible by the masking
    meant to protect it. A truncated digest of a multi-kilobyte config is no
    practical oracle, and a value short enough to be guessable never reaches
    this path: it is under the cap, so it is redacted and stored instead.
    """
    if isinstance(value, dict) and value.get("summarised"):
        return value                      # already a summary; do not re-wrap
    blob = _serialise(value)
    if len(blob) > _MAX_VALUE_BYTES:
        return {
            "summarised": True,
            "bytes": len(blob),
            "sha256": hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12],
        }
    return _redact_leaves(value)


def changed_fields(before_obj, payload: dict):
    """What this payload actually changes: ``{field: {before, after}}``.

    ``None`` when *before_obj* is ``None`` -- the object could not be read, so
    what changed is **unknown**, which is not the same as nothing having
    changed. ``{}`` means the payload sets every field to the value it already
    holds, and that is genuinely not a modification.

    **The before is the whole point.** *"NMAS set assigned_object_id to 60"* is
    a fact; *"NMAS moved it from 44 to 60"* is the finding.
    """
    if before_obj is None:
        return None
    out = {}
    for field, after in (payload or {}).items():
        before = (_unordered(field, _comparable(before_obj[field]))
                  if field in before_obj else UNKNOWN_BEFORE)
        now = _unordered(field, _comparable(after))
        if before == now:
            continue
        # COMPARE RAW, RECORD SAFE. The comparison must see the real values
        # or a rotation looks like no change; the record must not carry them.
        out[field] = {"before": record_value(before), "after": record_value(now)}
    return out


#: Recording failures since this process started, reported rather than
#: swallowed. In memory, like `redact.health()`, and for the same reason: a
#: record that cannot be written cannot write down that it could not be
#: written. Lost on restart, which is stated rather than hidden.
_FAILURES: dict = {"writes": 0, "unreadable": 0, "last_error": ""}
# The window the counters cover, stated with them (C4, decided 2026-09-25:
# the counters stay in-process; durable counts come from the app log). It is
# the time this module was imported -- when counting began -- not the
# process's start time, because that is what a zero here is a claim about.
_COUNTING_SINCE = datetime.datetime.now(datetime.timezone.utc).strftime(
    "%Y-%m-%dT%H:%M:%SZ")


def health() -> dict:
    """What this recorder has failed to do since the process started.

    **Silence is the success condition here**, which is exactly what a
    recorder that has stopped working also produces — so a failure that is
    only logged is a failure nobody reads. Every caller that reports "N
    modifications" reports this beside it.
    """
    return {**_FAILURES, "pid": os.getpid(), "counting_since": _COUNTING_SINCE}


def _as_pair(field: str, value) -> dict:
    """*value* as the ``{before, after}`` pair every reader of the record draws (C641): a
    pair is kept as `changed_fields` made it; anything else (a writer that did not use
    `changed_fields`) is recorded as its after, masked, with its before unknown, and said in
    the log, so no record holds a field its readers cannot draw."""
    if isinstance(value, dict) and set(value) == {"before", "after"}:
        return value
    log.warning("netbox_guard: field %r was recorded without its before (not a before and "
                "after pair); recorded as unknown before", field)
    return {"before": UNKNOWN_BEFORE, "after": record_value(value)}


def record_modified(list_name: str, endpoint: str, obj_id: int, fields,
                    name: str = "", actor: str = "") -> None:
    """Record that NMAS modified *obj_id*. Does **not** claim it created it.

    *fields* is :func:`changed_fields`' answer: a mapping (recorded), ``{}``
    (nothing changed -- recorded nowhere, because the object's content did not
    move) or ``None`` (the before-state was unreadable, recorded **as
    unknown** so the count cannot quietly omit it).
    """
    if obj_id is None or obj_id < 0:
        return
    if fields == {}:
        return
    endpoint = endpoint.strip("/")
    entry = {
        "id": obj_id,
        "name": name,
        "at": datetime.datetime.now(
            datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # An actor nothing set is named rather than blank: an empty string
        # reads as "nobody", and the truth is "this write carried no
        # identity" -- the same distinction as inconclusive against failed.
        "actor": actor or get_current_actor() or "unattributed",
        # ON WHAT BASIS (C155): the confirmation the write stood on.
        "authority": get_current_authority() or "undeclared",
    }
    if fields is None:
        entry["before_unknown"] = True
        entry["note"] = ("the object could not be read before the write, so "
                         "what changed is unknown")
    else:
        entry["fields"] = {f: _as_pair(f, v) for f, v in fields.items()}
    with _modified_lock:
        data, reason = read_modified()
        if reason:
            # ABSENT IS FINE; UNREADABLE IS NOT.
            #
            # `_load_modified()` turns an unreadable file into `{}`, and
            # appending to that and writing it back would replace the whole
            # history with one entry — the settings-file erasure verbatim: a
            # partial read returned `{}` and the next write persisted it.
            # Refuse, count it, and leave the damaged file alone.
            _FAILURES["unreadable"] += 1
            _FAILURES["last_error"] = reason
            log.error("netbox_guard: NOT recording a modification — the "
                      "existing record could not be read (%s). Nothing was "
                      "overwritten.", reason)
            return
        slug = list_slug(list_name) if list_name else "_unattributed"
        data.setdefault(slug, {}).setdefault(endpoint, []).append(entry)
        if not _write_json_atomic(_MODIFIED_FILE, data):
            # A WRITE THAT FAILED MUST NOT BE SILENT. The caller does not
            # check, and an ERROR line in a log nobody is reading while the
            # record reads "0 modifications" is how "the noise is gone" and
            # "the recorder stopped" became indistinguishable.
            _FAILURES["writes"] += 1
            _FAILURES["last_error"] = f"could not write {_MODIFIED_FILE}"


def _load_modified() -> tuple:
    """The modified record, or ``{}``. See :func:`read_modified` for the
    version that can say *unreadable*."""
    data, _ = read_modified()
    return data or {}


def read_modified() -> tuple:
    """``(data, None)`` or ``(None, reason)``.

    **Absent and unreadable are different facts.** No file means nothing has
    ever been recorded -- an honest zero. An unreadable file means the count
    is unknown, and a reader told *"0 modified"* in that case has been given
    the most reassuring of the possible answers.
    """
    if not _doc_exists(_MODIFIED_FILE):
        return {}, None
    try:
        data = _read_doc(_MODIFIED_FILE)
    except json.JSONDecodeError as exc:
        return None, f"{_MODIFIED_FILE} is not readable JSON: {exc}"
    except OSError as exc:
        return None, f"{_MODIFIED_FILE} could not be read: {exc}"
    if not isinstance(data, dict):
        return None, f"{_MODIFIED_FILE} is not a modification record"
    return data, None


def modified_since(since: str = "", list_name: str = "") -> dict:
    """Summarise recorded modifications, optionally after an ISO timestamp.

    ``scope`` says which question was answered: ``since`` when *since* was
    supplied, ``all`` when it was not -- because a baseline with no
    ``taken_at`` cannot scope the answer, and reporting an unscoped count as
    though it were scoped would attribute old modifications to this run.
    """
    data, reason = read_modified()
    if reason:
        return {"ok": False, "reason": reason, "count": 0,
                "unknown_before": 0, "entries": [], "scope": "unknown",
                "total_recorded": 0, "exists": True, "health": health()}

    want = list_slug(list_name) if list_name else ""
    entries = []
    for slug, endpoints in data.items():
        if want and slug != want:
            continue
        for endpoint, rows in (endpoints or {}).items():
            for row in rows:
                # Strictly before is outside the window; the SAME second is
                # inside. Both sides are whole seconds, so `<=` dropped a
                # write made in the second the baseline was stamped, and a
                # scope may over-report but never miss.
                if since and (row.get("at") or "") < since:
                    continue
                entries.append({**row, "endpoint": endpoint, "list": slug})

    entries.sort(key=lambda e: e.get("at") or "")

    # `total_recorded` and `exists` are what stop a zero reading as assurance.
    # "0 modified since the baseline" out of 40 recorded proves the mechanism
    # runs and found nothing in this window. The same zero with NO RECORD AT
    # ALL is the mechanism never having written anything -- which on an
    # install that has run imports means it is not reaching the file, and a
    # bare "0 modified" would be the most reassuring reading of a broken
    # recorder. Same shape as "checked 7 of 9" against a number that reads
    # as complete.
    total = sum(len(rows) for endpoints in data.values()
                for rows in (endpoints or {}).values())
    return {
        "ok": True,
        "reason": "",
        "count": len(entries),
        "unknown_before": sum(1 for e in entries if e.get("before_unknown")),
        "entries": entries,
        "scope": "since" if since else "all",
        "total_recorded": total,
        "exists": os.path.exists(_MODIFIED_FILE),
        "health": health(),
    }


def sanitise_modified() -> dict:
    """Rewrite the existing record through today's summarisation and masking.

    The first version of this recorder capped strings only, so a sync wrote
    two complete running configs per device -- 113,767 bytes in one run, with
    a device's `secret 9` hash and a `username … password 0` line among them.
    Fixing the writer does nothing about what is already on disk, and *"a
    tightened mode does not undo exposure"* applies to a record as much as to
    a file: this is what makes the existing one safe to keep.

    Kept rather than deleted, because that file holds two genuine findings --
    r6's loopback prefix, and a month-stale config copy the sync refreshed --
    and the summary preserves both. Returns counts; writes nothing when
    nothing changes.
    """
    data, reason = read_modified()
    if reason:
        return {"ok": False, "reason": reason, "entries": 0, "rewritten": 0,
                "bytes_before": 0, "bytes_after": 0}
    if not data:
        return {"ok": True, "reason": "", "entries": 0, "rewritten": 0,
                "bytes_before": 0, "bytes_after": 0}

    before_bytes = len(_serialise(data))
    entries = rewritten = 0
    for endpoints in data.values():
        for rows in (endpoints or {}).values():
            for row in rows:
                entries += 1
                fields = row.get("fields")
                if not fields:
                    continue
                new_fields = {
                    name: {side: record_value(pair.get(side))
                           for side in ("before", "after") if side in pair}
                    for name, pair in fields.items()
                }
                if new_fields != fields:
                    row["fields"] = new_fields
                    rewritten += 1

    after_bytes = len(_serialise(data))

    # ALWAYS write, even with nothing to rewrite.
    #
    # Measured: with `rewritten == 0` the old version returned without
    # touching the file, so a record already within the cap but created
    # group-readable by an older version stayed that way -- and
    # `nmas-check-secret-storage` reports the mode while naming THIS command
    # as the remedy. A refusal whose named remedy does not fix the thing is
    # the "says what to do without saying how to do it right" failure, one
    # step worse: here the remedy runs, reports success, and changes nothing.
    #
    # The write is what tightens the mode, because `os.replace` swaps in the
    # temp file's 0600 inode.
    with _modified_lock:
        wrote = _write_json_atomic(_MODIFIED_FILE, data)

    mode = ""
    try:
        mode = oct(stat.S_IMODE(os.stat(_MODIFIED_FILE).st_mode))
    except OSError:
        pass

    return {"ok": True, "reason": "", "entries": entries, "rewritten": rewritten,
            "bytes_before": before_bytes, "bytes_after": after_bytes,
            "written": wrote, "mode": mode}


def get_modified(list_name: str, endpoint: str = "") -> dict:
    """Recorded modifications for *list_name*, optionally one endpoint."""
    data = _load_modified().get(list_slug(list_name), {})
    if endpoint:
        return {endpoint.strip("/"): data.get(endpoint.strip("/"), [])}
    return data


def record_created(list_name: str, endpoint: str, obj_id: int, name: str = "") -> None:
    """Record that NMAS created *obj_id* at *endpoint* for *list_name*."""
    if not list_name or obj_id is None or obj_id < 0:
        return
    endpoint = endpoint.strip("/")
    with _created_lock:
        data = _load_created_for_write()
        slug = list_slug(list_name)
        bucket = data.setdefault(slug, {}).setdefault(endpoint, [])
        if not any(e.get("id") == obj_id for e in bucket):
            # WHO and ON WHAT BASIS, beside the id (C149, C155).
            bucket.append({"id": obj_id, "name": name,
                           "actor": get_current_actor() or "unattributed",
                           "authority": get_current_authority() or "undeclared"})
            _save_created(data)


def mark_created_retired(list_name: str, endpoint: str, ids, *, device: str, by: str) -> list:
    """Mark the created-object entries *ids* at *endpoint* RETIRED (a device retired, C1342):
    each kept, with its id, and a ``retired`` record of which device left, who and when. A
    reader that finds a device's record by NAME skips a retired entry (`live_created`), so a
    new device of the name never inherits it; one by id still finds it. Returns the ids
    marked now."""
    endpoint = endpoint.strip("/")
    wanted = set(ids or [])
    marked = []
    with _created_lock:
        data = _load_created_for_write()
        for e in data.get(list_slug(list_name), {}).get(endpoint, []):
            if e.get("id") in wanted and not e.get("retired"):
                e["retired"] = {"device": device, "by": by or "unattributed",
                                "at": datetime.datetime.now(datetime.timezone.utc)
                                .strftime("%Y-%m-%dT%H:%M:%SZ")}
                marked.append(e.get("id"))
        if marked:
            _save_created(data)
    return marked


def live_created(entries) -> list:
    """The created-object entries a device's NAME may match: every one but a retired
    device's (:func:`mark_created_retired`)."""
    return [e for e in entries or [] if not e.get("retired")]


def get_created(list_name: str, endpoint: str = "") -> dict:
    """Return objects NMAS created for *list_name*, optionally one endpoint."""
    data = _load_created().get(list_slug(list_name), {})
    if endpoint:
        return {endpoint.strip("/"): data.get(endpoint.strip("/"), [])}
    return data


def was_created_by_nmas(list_name: str, endpoint: str, obj_id: int) -> bool:
    """True if NMAS's own record says it created this object."""
    entries = _load_created().get(list_slug(list_name), {}).get(endpoint.strip("/"), [])
    return any(e.get("id") == obj_id for e in entries)


def recorded_objects(list_name: str) -> tuple:
    """``(entries, reason)``: every object NMAS's created-object record holds
    for *list_name*, as ``[(endpoint, id, name), ...]``. *reason* is non-empty
    when the record exists and cannot be read, which is NOT "owns nothing":
    `_load_created()` collapses the two, and list deletion must not (C155)."""
    if not _doc_exists(_CREATED_IDS_FILE):
        return [], ""
    try:
        data = _read_doc(_CREATED_IDS_FILE)
    except (json.JSONDecodeError, OSError) as exc:
        return [], f"the created-object record could not be read ({type(exc).__name__})"
    held = []
    for endpoint, rows in (data.get(list_slug(list_name)) or {}).items():
        for row in rows or []:
            held.append((endpoint, row.get("id"), row.get("name", "")))
    return held, ""


def record_adopted(list_name: str, hostname: str, objects, *, actor: str, reason: str,
                   authority: str) -> dict:
    """Record the objects that EXISTED before *hostname* was adopted:
    ``objects`` is ``[(endpoint, id, name), ...]``. ``{"ok", "count", "error"}``.

    WHO, WHEN, WHY and ON WHAT BASIS, beside each (the created record's
    fields, plus the reason). Never touches the created record, so nothing
    here can make an object deletable. Unreadable is not empty: refused,
    and the damaged file kept (C158)."""
    import time as _time

    stamp = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())
    try:
        with _adopted_lock:
            data = _read_doc_for_write(_ADOPTED_FILE)
            bucket = data.setdefault(list_slug(list_name), {})
            added = 0
            for endpoint, obj_id, name in objects or ():
                if obj_id is None:
                    continue
                rows = bucket.setdefault(endpoint.strip("/"), [])
                if any(r.get("id") == obj_id for r in rows):
                    continue
                rows.append({"id": obj_id, "name": name, "device": hostname, "at": stamp,
                             "actor": actor or "unattributed", "reason": reason,
                             "authority": authority or "undeclared"})
                added += 1
            if not _write_json_atomic(_ADOPTED_FILE, data):
                return {"ok": False, "count": 0,
                        "error": f"{os.path.basename(_ADOPTED_FILE)} could not be written"}
    except _filestore.StoreUnreadable as exc:
        return {"ok": False, "count": 0, "error": str(exc)}
    return {"ok": True, "count": added, "error": ""}


def get_adopted(list_name: str) -> tuple:
    """``(entries, reason)``: ``[(endpoint, id, name, device), ...]`` adopted for
    *list_name*; *reason* non-empty when the record exists and cannot be read
    (not the same as "nothing adopted")."""
    if not _doc_exists(_ADOPTED_FILE):
        return [], ""
    try:
        data = _read_doc(_ADOPTED_FILE)
    except (json.JSONDecodeError, OSError) as exc:
        return [], f"the adoption record could not be read ({type(exc).__name__})"
    return [(ep, r.get("id"), r.get("name", ""), r.get("device", ""))
            for ep, rows in (data.get(list_slug(list_name)) or {}).items()
            for r in rows or []], ""


def forget_created(list_name: str, endpoint: str = "", obj_id: int = None,
                   entries=None) -> list:
    """Drop entries from the created-id record; the entries dropped, as
    ``[{"endpoint", "id", "name"}, ...]``.

    With no endpoint, forgets the whole list — this is what "remove from NMAS's
    records without deleting anything in NetBox" does. *entries*
    (``[(endpoint, id), ...]``) forgets exactly those and nothing else (C954:
    v2's Stop tracking forgets the set its confirm was bound to, so an object an
    import recorded after the preview stays recorded).
    """
    def _rows(ep, rows):
        return [{"endpoint": ep, "id": e.get("id"), "name": e.get("name", "")} for e in rows]

    with _created_lock:
        data = _load_created_for_write()
        slug = list_slug(list_name)
        if slug not in data:
            return []
        if entries is not None:
            wanted = {(str(ep).strip("/"), oid) for ep, oid in entries}
            dropped = []
            for ep in list(data[slug]):
                keep = [e for e in data[slug][ep] if (ep, e.get("id")) not in wanted]
                dropped += _rows(ep, [e for e in data[slug][ep] if (ep, e.get("id")) in wanted])
                if keep:
                    data[slug][ep] = keep
                else:
                    data[slug].pop(ep)
            if not data[slug]:
                data.pop(slug)
        elif not endpoint:
            dropped = [r for ep, rows in data[slug].items() for r in _rows(ep, rows)]
            data.pop(slug, None)
        elif obj_id is None:
            ep = endpoint.strip("/")
            dropped = _rows(ep, data[slug].pop(ep, []))
        else:
            ep = endpoint.strip("/")
            dropped = _rows(ep, [e for e in data[slug].get(ep, []) if e.get("id") == obj_id])
            data[slug][ep] = [e for e in data[slug].get(ep, []) if e.get("id") != obj_id]
        _save_created(data)
        return dropped


def has_managed_tag(obj: dict) -> bool:
    """True if a NetBox object carries the ``nmas-managed`` tag."""
    for tag in (obj.get("tags") or []):
        if isinstance(tag, dict):
            if tag.get("slug") == MANAGED_TAG_SLUG or tag.get("name") == MANAGED_TAG:
                return True
        elif tag == MANAGED_TAG:
            return True
    return False


# ---------------------------------------------------------------------------
# Which device list a write belongs to
# ---------------------------------------------------------------------------
# The write chokepoints are generic helpers with no notion of a device list, so
# sync_list_to_netbox declares the list for the duration of its run. Thread-local
# because sync runs on a background thread.

class for_list:
    """Attribute writes made inside this block to *list_name*.

    *actor* is optional and only ever **adds** attribution: a block that does
    not name one leaves modifications recorded as ``unattributed``, which is
    what they were. It cannot loosen anything, so its absence is safe -- the
    rule about a default fallback being how a caller bypasses a resolver
    applies to an argument whose absence *weakens a check*.
    """

    def __init__(self, list_name: str, actor: str = "", authority: str = ""):
        self.list_name = list_name
        self.actor = actor
        #: The confirmation the writes in this block stand on (C155). The
        #: write gate refuses a real write without one, so its absence
        #: TIGHTENS, never loosens.
        self.authority = authority

    def __enter__(self):
        self._previous = getattr(_local, "list_name", None)
        self._previous_actor = getattr(_local, "actor", None)
        self._previous_authority = getattr(_local, "authority", None)
        _local.list_name = self.list_name
        if self.actor:
            _local.actor = self.actor
        if self.authority:
            _local.authority = self.authority
        return self

    def __exit__(self, *exc):
        _local.list_name = self._previous
        _local.actor = self._previous_actor
        _local.authority = self._previous_authority
        return False


class NetBoxBusy(RuntimeError):
    """Another writer holds this list's NetBox objects (CONCURRENCY_AUDIT R21)."""

    def __init__(self, list_name: str, holder: dict):
        self.holder = holder
        who = holder.get("actor") or "someone"
        what = holder.get("operation") or "a NetBox write"
        since = holder.get("started", "")
        super().__init__(f"{what} by {who} is writing {list_name}'s NetBox objects"
                         + (f" (since {since}, process {holder.get('pid')})" if since else ""))


_writers = threading.local()


class list_writer:
    """``with list_writer(list_name, operation, actor):`` ONE NetBox writer per list at a time,
    across processes (CONCURRENCY_AUDIT R21). Two imports of one list raced get-then-create on
    its shared objects (site, region, VRF), and onboarding's phase two, adopt, retire's mask
    and the mask script took nothing either.

    A second writer is REFUSED, naming the first (:class:`NetBoxBusy`), never queued: the
    rule for device holds. Re-entrant on the holding thread, so an operation that calls
    another (phase two calling the import) holds once. Taken at each operation's entry, never
    inside `for_list`, which the import's worker threads enter themselves."""

    def __init__(self, list_name: str, operation: str, actor: str = ""):
        self.list_name, self.operation, self.actor = list_name, operation, actor
        self._fd = None

    def _path(self) -> str:
        import re

        from modules import config

        folder = os.path.join(config.DATA_DIR, "locks")
        _filestore.make_dirs(folder)
        safe = re.sub(r"[^a-z0-9_.-]", "_", (self.list_name or "").lower()) or "_"
        return os.path.join(folder, f"netbox-{safe}.lock")

    def __enter__(self):
        held = getattr(_writers, "held", None)
        if held is None:
            held = _writers.held = {}
        key = (self.list_name or "").lower()
        if key in held:
            held[key][1] += 1
            return self
        import fcntl
        import time

        path = self._path()
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                holder = json.loads(os.read(fd, 1 << 16).decode("utf-8", "replace") or "{}")
            except ValueError:
                holder = {}
            os.close(fd)
            raise NetBoxBusy(self.list_name, holder) from None
        os.ftruncate(fd, 0)
        os.write(fd, json.dumps({"operation": self.operation, "actor": self.actor,
                                 "pid": os.getpid(), "started": time.strftime(
                                     "%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
        held[key] = [fd, 1]
        return self

    def __exit__(self, *exc):
        import fcntl

        key = (self.list_name or "").lower()
        slot = _writers.held.get(key)
        slot[1] -= 1
        if slot[1] == 0:
            del _writers.held[key]
            os.ftruncate(slot[0], 0)
            fcntl.flock(slot[0], fcntl.LOCK_UN)
            os.close(slot[0])
        return False


def list_writer_now(list_name: str):
    """Who writes *list_name*'s NetBox objects now, by any process, or None. A READ."""
    import fcntl

    path = list_writer(list_name, "")._path()
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return None
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                return json.loads(os.read(fd, 1 << 16).decode("utf-8", "replace") or "{}")
            except ValueError:
                return {}
        fcntl.flock(fd, fcntl.LOCK_UN)
        return None
    finally:
        os.close(fd)


def get_current_authority() -> str:
    return getattr(_local, "authority", None) or ""


def get_current_list() -> str:
    return getattr(_local, "list_name", None) or ""


def get_current_actor() -> str:
    return getattr(_local, "actor", None) or ""


#: Endpoints that accept a ``tags`` field and should carry ``nmas-managed``.
#: ``extras/tags/`` is excluded deliberately — tagging the tag endpoint would
#: recurse through ``_ensure_tag``.
#: The console model (O4, `modules/nsot/console_path.py`) and cables: each accepts ``tags``
#: (NetBox 4.6.9's OPTIONS, tests/fixtures/netbox/console_shapes.json), and a console path
#: Mercury creates is removable only when tagged AND recorded, its cable included. Tagging
#: cables also tags the import's CDP/LLDP cables from now on (they were created untagged).
#: A heal's journal entry (board H, H6; C2437): the lab NetBox 4.6.9 answers OPTIONS on
#: ``extras/journal-entries/`` with a writable, optional ``tags`` (measured 2026-11-04), so it
#: carries ``nmas-managed`` like every object Mercury creates. Tagged is not removable: no
#: remover walks ``extras/`` (`netbox_client._REMOVAL_ORDER`).
TAGGABLE_ENDPOINTS = (
    "dcim/regions/", "dcim/sites/", "dcim/devices/", "dcim/interfaces/",
    "ipam/vrfs/", "ipam/prefixes/", "ipam/vlans/", "ipam/ip-addresses/",
    "vpn/tunnels/", "dcim/console-ports/", "dcim/console-server-ports/", "dcim/cables/",
    "extras/journal-entries/", "dcim/mac-addresses/",
)


def is_taggable(endpoint: str) -> bool:
    return endpoint.strip("/") + "/" in TAGGABLE_ENDPOINTS


# ---------------------------------------------------------------------------
# Removal record (C121)
# ---------------------------------------------------------------------------

def record_removal(list_name: str, actor: str, result: dict, *,
                   forget_only: bool = False) -> dict:
    """Append one removal's outcome: ``{"ok", "row", "error"}``. Never raises:
    a removal has happened whether or not its record could be written, and
    the result says which."""
    import time

    def _objs(key):
        return [{"endpoint": o.get("endpoint", ""), "id": o.get("id"),
                 "name": o.get("name", ""), "reason": o.get("reason", "")}
                for o in (result.get(key) or [])]
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "list": list_name, "actor": actor, "forget_only": bool(forget_only),
           "ok": bool(result.get("ok")), "error": result.get("error", ""),
           "complete": bool(result.get("complete", result.get("ok"))),
           "deleted": _objs("deleted"), "skipped": _objs("skipped"),
           "failed": _objs("failed"), "message": result.get("message", ""),
           # Stop tracking (C954): each entry Mercury's created record dropped, so the
           # record says WHICH objects it no longer tracks, not only that it forgot.
           "forgotten": _objs("forgotten")}
    if result.get("read_back") is not None:
        # C150: NetBox read again after the deletes, so the row says what is gone, not only
        # what NetBox accepted. A row written before it carries none, and is drawn as before.
        row["read_back"] = result["read_back"]
    try:
        from modules import records_migrate
        # Its file, or the records database once moved (K31).
        records_migrate.store_append(REMOVALS_STORE, _REMOVALS_FILE, row)
        return {"ok": True, "row": row, "error": ""}
    except Exception as exc:                  # noqa: BLE001
        log.error("netbox: removal record NOT written for %s: %s", list_name, exc)
        return {"ok": False, "row": row, "error": str(exc)}


def read_removals(list_name: str = "") -> dict:
    """``{"state": "ok"|"absent"|"unreadable", "rows": [...newest first],
    "error"}``. Absent and unreadable are different facts."""
    from modules import records_migrate

    got = records_migrate.store_rows(REMOVALS_STORE, _REMOVALS_FILE)
    if got["state"] != "ok":
        return {"state": got["state"], "rows": [], "error": got["error"]}
    rows = got["rows"]
    if list_name:
        rows = [r for r in rows if r.get("list") == list_name]
    return {"state": "ok", "rows": list(reversed(rows)), "error": ""}


def removal_heading(row: dict) -> dict:
    """When and by whom, from a RECORDED removal row: ``{"at", "by"}``. The
    person recorded at the time, read back, never one from a request."""
    return {"at": row.get("at", ""), "by": row.get("actor", "")}
