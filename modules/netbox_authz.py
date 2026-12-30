"""netbox_authz.py

One-shot authorization for a single NetBox write operation.

Two independent things must both be true before a write executes:

1. **``netbox_allow_writes``** — the master switch. It means "this NMAS instance
   is *permitted* to write to NetBox at all", not "writes are open". It is a
   persistent operator decision and never flips as a side effect of confirming
   an operation.
2. **A valid authorization token** — issued by a preview, bound to a hash of the
   plan that preview produced, short-lived, and consumable exactly once.

On execute the plan is **recomputed** and re-hashed. If NetBox changed between
preview and confirm the hashes differ and the operation aborts, so the operator
can never approve one set of changes and have a different set applied.

**The token store is shared by every worker process** (C1512: a confirm landing on another
process than its preview's was refused; several worker processes are a standing assumption): one
file in the data directory (`STORE_FILE`), each read-modify-write under `filestore.PathLock`
(across threads and processes) and replaced atomically. It keys each token by its SHA-256, so
the token itself, the capability, is never at rest; an unreadable store refuses, and is kept
aside, never read as empty.
"""

import hashlib
import json
import logging
import os
import secrets
import time

log = logging.getLogger(__name__)

#: Tokens are meant to be confirmed within a few minutes of previewing.
DEFAULT_TTL_SECONDS = 300

#: The store's file in the data directory: ``{"live", "spent", "expired"}``, each keyed by a
#: token's SHA-256.
STORE_FILE = "netbox_confirm_tokens.json"

#: Tokens that were USED or EXPIRED, remembered (bounded) so a refusal can say
#: WHICH, with its times. "Expired or already used" named neither and hid a
#: third state, the one that happened (2026-09-28): a token this server never
#: issued, because the preview's response had masked it on the way out.
_REMEMBER = 256


def _path() -> str:
    from modules import config
    return os.path.join(config.DATA_DIR, STORE_FILE)


def _key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _remember(store: dict, key: str, entry: dict) -> None:
    store[key] = entry
    while len(store) > _REMEMBER:
        store.pop(next(iter(store)))


def _locked():
    from modules.filestore import PathLock
    return PathLock(_path)


def _load() -> dict:
    """The store for a read-modify-write, under `_locked()`; raises `StoreUnreadable`."""
    from modules.filestore import read_json_for_write
    got = read_json_for_write(_path(), empty={})
    return {part: dict(got.get(part) or {}) for part in ("live", "spent", "expired")}


def _save(store: dict) -> None:
    from modules.filestore import write_atomic
    write_atomic(_path(), json.dumps(store, sort_keys=True))


# ---------------------------------------------------------------------------
# Plan hashing
# ---------------------------------------------------------------------------

def _normalize(value):
    """Canonicalise a plan value so the hash is stable across runs.

    Synthetic ids assigned during a dry run are negative and depend on the order
    objects happened to be visited, which varies because the sync scans devices
    in a thread pool. They carry no identity, so they collapse to a placeholder.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value < 0:
        return "<new>"
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    if isinstance(value, dict):
        return {k: _normalize(v) for k, v in sorted(value.items())}
    return value


#: What a plan may hold. "forgets": Stop tracking's plan (C954), the created-record entries it
#: would drop.
KINDS = ("creates", "updates", "deletes", "forgets")


def compute_plan_hash(plan: dict) -> str:
    """Return a stable SHA-256 over the operations a plan describes: its creates, updates
    and deletes, or Stop tracking's forgets.

    Order-insensitive: entries are sorted, because the plan is built from a
    thread pool and the same NetBox state must always produce the same hash.

    A plan that names none of those is refused (C2973): every such plan would hash the same,
    so a confirm bound to it would be bound to nothing.
    """
    entries = []
    if plan and not any(kind in plan for kind in KINDS):
        raise ValueError(f"a plan to hash names none of {', '.join(KINDS)}: "
                         f"{', '.join(sorted(map(str, plan)))[:200]}")
    for kind in KINDS:
        for entry in (plan or {}).get(kind, []):
            entries.append(json.dumps({
                "kind":     kind,
                "endpoint": entry.get("endpoint", ""),
                "name":     entry.get("name", ""),
                "id":       _normalize(entry.get("id")),
                "payload":  _normalize(entry.get("payload") or {}),
            }, sort_keys=True))
    entries.sort()
    digest = hashlib.sha256()
    for item in entries:
        digest.update(item.encode("utf-8"))
        digest.update(b"\x1e")
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------

def _purge_expired(store: dict, now: float) -> None:
    live = store["live"]
    for key in [k for k, e in live.items() if e["expires_at"] <= now]:
        _remember(store["expired"], key, live.pop(key))


def issue_token(operation: str, list_name: str, plan_hash: str,
                ttl: int = DEFAULT_TTL_SECONDS) -> dict:
    """Issue a single-use authorization token for one previewed operation. Raises
    `filestore.StoreUnreadable` when the store cannot be read: no token is issued over it."""
    token = secrets.token_urlsafe(32)
    now = time.time()
    with _locked():
        store = _load()
        _purge_expired(store, now)
        store["live"][_key(token)] = {
            "operation":  operation,
            "list_name":  list_name,
            "plan_hash":  plan_hash,
            "expires_at": now + ttl,
            "issued_at":  now,
            "ttl":        ttl,
        }
        _save(store)
    log.info("netbox_authz: issued token for %s on '%s' (ttl %ds)",
             operation, list_name, ttl)
    return {"token": token, "expires_in": ttl, "plan_hash": plan_hash}


def consume_token(token: str, operation: str, list_name: str) -> tuple:
    """Consume a token. Returns ``(ok, error, plan_hash)``.

    The token is removed whether or not it validates, so a token can never be
    replayed — not even after a failed attempt. A store that cannot be read refuses, naming
    why, and consumes nothing.
    """
    from modules.filestore import StoreUnreadable

    now = time.time()
    key = _key(token or "")
    try:
        with _locked():
            store = _load()
            _purge_expired(store, now)
            entry = store["live"].pop(key, None)
            if entry is not None:
                # A spent confirmation keeps only when it was used, which is all a refusal
                # reads (`_refusal`): what it confirmed stays out of the store at rest.
                _remember(store["spent"], key, {"used_at": now})
            _save(store)
            spent, expired = store["spent"].get(key), store["expired"].get(key)
    except StoreUnreadable as exc:
        return False, f"{exc} Run the preview again once it is repaired.", ""

    if entry is None:
        return False, _refusal(now, spent, expired), ""
    if entry["operation"] != operation:
        return False, "This confirmation was issued for a different operation.", ""
    if entry["list_name"] != list_name:
        return False, "This confirmation was issued for a different device list.", ""
    return True, "", entry["plan_hash"]


def _refusal(now: float, spent, expired) -> str:
    """Which of three states, with its operands. Never "expired or used"."""
    if spent is not None:
        return (f"This confirmation was already used, {now - spent['used_at']:.0f} s ago: "
                "each preview confirms once. Run the preview again.")
    if expired is not None:
        ttl = expired.get("ttl", DEFAULT_TTL_SECONDS)
        return (f"This confirmation expired {now - expired['expires_at']:.0f} s ago. The window "
                f"is {ttl} s from when the preview was computed, and it was computed "
                f"{now - expired.get('issued_at', expired['expires_at'] - ttl):.0f} s ago. "
                "Run the preview again.")
    return ("This confirmation is not one this server issued: the confirmation did not "
            "arrive intact, or it is older than the last "
            f"{_REMEMBER} confirmations remembered. Run the preview again.")


def verify_plan_unchanged(expected_hash: str, current_plan: dict) -> tuple:
    """Compare a freshly recomputed plan against the approved one."""
    current = compute_plan_hash(current_plan)
    if current != expected_hash:
        return False, ("NetBox changed since preview — the operation was not "
                       "performed. Review the new preview and confirm again.")
    return True, ""


def active_token_count() -> int:
    """Outstanding unconsumed tokens. For tests and diagnostics."""
    with _locked():
        store = _load()
        _purge_expired(store, time.time())
        return len(store["live"])


def clear_tokens() -> None:
    """Drop every token, live, used and expired. Used by tests."""
    with _locked():
        _save({"live": {}, "spent": {}, "expired": {}})


def _clear_live() -> None:
    """Drop every outstanding token, keeping the used and expired. Used by tests."""
    with _locked():
        store = _load()
        store["live"].clear()
        _save(store)
