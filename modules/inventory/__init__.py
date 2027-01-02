"""inventory — where a device list's devices come from.

A list is either ``local`` (a CSV, the default and the behaviour of every list
that predates this) or ``netbox`` (built by querying NetBox).

**Dispatch never performs network I/O.** ``load_saved_devices`` sits on 79 call
sites across 11 modules, several inside request handlers and tight loops, so a
NetBox round trip there would put remote latency on every one. Instead:

* A background refresh queries NetBox, adapts the records, resolves and
  **encrypts credentials once per refresh**, and stores the finished dicts.
* Dispatch serves those finished dicts from memory. It is a dict copy.
* The last good inventory is persisted to
  ``data/lists/{slug}/netbox_inventory_cache.json`` — **identity fields only,
  never credentials** — so a restart during a NetBox outage still yields the
  last known device list, flagged stale.

Credentials are re-resolved when the persisted cache is rehydrated, because they
are deliberately not written to that file.
"""

import copy
import json
import logging
import os
import threading
import time

from modules.config import get_list_data_dir
from modules.inventory.source_config import (
    SOURCE_LOCAL, SOURCE_NETBOX, apply_device_order, is_netbox_sourced, load as load_source,
)

log = logging.getLogger(__name__)

_CACHE_FILE = "netbox_inventory_cache.json"

#: Presentation-only keys, stripped before a dict reaches netmiko.
_METADATA_KEYS = ("_source", "_netbox_id", "_cred_source", "_platform", "_site", "_stale",
                  "_role_slug", "_model", "_tags",
                  # C2607: the "no login" state's words; C2606: the observe-only mark and
                  # where NetBox set it (modules/inventory/management.py).
                  "_login", "_management", "_management_from", "_management_problem",
                  # C2625: the device's management addresses beside `ip`, never sent (C2564:
                  # `_ip4` too, since `ip` may be its OOB IP or IPv6).
                  "_ip4", "_ip6", "_oob_ip",
                  # C2984: NetBox's names for the platform and the site, for a picker.
                  "_platform_name", "_site_name")

# In-memory cache: list_name -> {devices, skipped, warnings, fetched_at, stale, error}
_memory: dict = {}
_lock = threading.Lock()
_refreshing: set = set()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def strip_metadata(device: dict) -> dict:
    """Return *device* without NMAS presentation-only keys."""
    return {k: v for k, v in device.items() if k not in _METADATA_KEYS}


def _cache_path(list_name: str) -> str:
    return os.path.join(get_list_data_dir(list_name), _CACHE_FILE)


#: The last refresh's outcome, on disk beside the cache (C1259): the failure that flags a list
#: stale lived only in the process that refreshed it, and several worker processes serve the
#: pages, so Needs attention reads it here, the same in every process.
_ATTEMPT_FILE = "netbox_inventory_attempt.json"


def _record_attempt(list_name: str, ok: bool, error: str = "", filters: dict = None) -> None:
    """Write the refresh's outcome (``ok``, NetBox's answer when not, its time, the list's
    filter), replaced atomically. A failure to write is logged; the refresh's own answer
    stands."""
    from modules.config import list_data_path

    folder = list_data_path(list_name)
    if not os.path.isdir(folder):
        return
    path = os.path.join(folder, _ATTEMPT_FILE)
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"ok": bool(ok), "error": error, "at": time.time(),
                       "filters": filters or {}}, fh, indent=2)
        os.replace(tmp, path)
    except OSError as exc:
        log.warning("inventory: could not record the refresh of '%s': %s", list_name, exc)


def last_attempt(list_name: str) -> dict:
    """The list's last refresh outcome (`_record_attempt`'s), ``{}`` when none was recorded,
    or ``{"unreadable": why}``. Creates nothing (C51)."""
    from modules.config import list_data_path

    path = os.path.join(list_data_path(list_name), _ATTEMPT_FILE)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
        return got if isinstance(got, dict) else {"unreadable": "not a JSON object"}
    except (OSError, ValueError) as exc:
        return {"unreadable": f"{type(exc).__name__}: {exc}"}


def last_good(list_name: str) -> dict:
    """The persisted last good inventory's time and device names, ``{}`` when none, and
    ``skipped``: each device NetBox listed that it left out, ``{name: why}`` (C1989: Devices
    says why an OpenFlow switch is not one of its devices). Creates nothing (C51)."""
    from modules.config import list_data_path

    path = os.path.join(list_data_path(list_name), _CACHE_FILE)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, ValueError):
        return {}
    return {"fetched_at": payload.get("fetched_at", 0),
            "devices": [d.get("hostname") or d.get("ip") or "?"
                        for d in payload.get("devices") or []],
            "skipped": {str(s.get("name")): str(s.get("reason") or "")
                        for s in payload.get("skipped") or []
                        if isinstance(s, dict) and s.get("name")}}


def _persist(list_name: str, entry: dict) -> None:
    """Write identity fields of the last good inventory. Never credentials."""
    payload = {
        "fetched_at": entry.get("fetched_at", 0),
        "devices": [
            {k: v for k, v in d.items()
             if k not in ("username", "password", "secret")}
            for d in entry.get("devices", [])
        ],
        "skipped":  entry.get("skipped", []),
        "warnings": entry.get("warnings", []),
    }
    from modules.filestore import write_atomic

    try:
        # A temp file per write (C159): two processes persisting at once each replace the
        # cache whole; one shared ".tmp" let one writer rename the other's half-written file.
        write_atomic(_cache_path(list_name), json.dumps(payload, indent=2))
    except OSError as exc:
        log.warning("inventory: could not persist cache for '%s': %s", list_name, exc)


def _rehydrate(list_name: str) -> dict:
    """Load the persisted inventory and re-resolve credentials.

    Credentials are not persisted, so they are resolved again here. A device
    whose credentials no longer resolve becomes a skip, exactly as it would on a
    live refresh.
    """
    path = _cache_path(list_name)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("inventory: unreadable cache for '%s': %s", list_name, exc)
        return {}

    from modules import credentials

    logins_at = credentials.store_mark()              # before the logins are resolved
    return {"devices": _with_logins(payload.get("devices", []), load_source(list_name)),
            "skipped": list(payload.get("skipped", [])),
            "warnings": payload.get("warnings", []),
            "fetched_at": payload.get("fetched_at", 0),
            "stale": True, "error": "",
            "stale_reason": "restored from cache — not yet refreshed from NetBox",
            "logins_at": logins_at}


def _with_logins(rows: list, cfg: dict) -> list:
    """*rows* with each device's login resolved from the credential store as it is now."""
    from modules.credentials import resolve as resolve_credentials
    from modules.inventory.netbox_source import _encrypt_for_shape, no_login_words

    devices = []
    for dev in rows:
        creds = resolve_credentials(dev.get("ip", ""), role=dev.get("role", ""),
                                    site=dev.get("_site", ""),
                                    credential_list=cfg.get("credential_list", ""),
                                    platform=dev.get("_platform", ""))
        if not creds["ok"]:
            # C2607: a device NetBox lists and no login covers is loaded in its "no login"
            # state, as a live refresh loads it, never dropped.
            devices.append({**dev, "username": "", "password": _encrypt_for_shape(""),
                            "secret": _encrypt_for_shape(""), "_cred_source": "",
                            "_login": no_login_words(dev.get("_platform", ""),
                                                     dev.get("role", ""),
                                                     dev.get("_site", ""))})
            continue
        dev = {k: v for k, v in dev.items() if k != "_login"}
        devices.append({**dev,
                        "username": creds["username"],
                        "password": _encrypt_for_shape(creds["password"]),
                        "secret":   _encrypt_for_shape(creds["secret"]),
                        "_cred_source": creds["source"]})
    return devices


def _logins_kept_current(list_name: str, entry: dict, cfg: dict) -> dict:
    """*entry* with its logins resolved again when the credential store changed since they were:
    a password rotated or a profile edited, in this process or another, is the next read's,
    never the old one until NetBox is next asked (C1876)."""
    from modules import credentials

    mark = credentials.store_mark()
    if entry.get("logins_at", mark) == mark:
        return entry
    now = dict(entry, devices=_with_logins(entry["devices"], cfg), logins_at=mark)
    with _lock:
        if _memory.get(list_name) is entry:           # a refresh that landed meanwhile is newer
            _memory[list_name] = now
    return now


# ---------------------------------------------------------------------------
# Refresh (the only place that talks to NetBox)
# ---------------------------------------------------------------------------

def refresh_list(list_name: str, block: bool = True) -> dict:
    """Query NetBox and rebuild the cached inventory for *list_name*."""
    from modules import credentials
    from modules.inventory.netbox_source import adapt_devices, fetch_netbox_devices

    cfg = load_source(list_name)
    if cfg["source"] != SOURCE_NETBOX:
        return {"ok": False, "error": f"'{list_name}' is not a NetBox-sourced list"}

    result = fetch_netbox_devices(cfg["filters"])
    if not result["ok"]:
        with _lock:
            entry = _memory.get(list_name)
            if entry:
                # Keep serving the last good inventory, flagged stale.
                entry["stale"] = True
                entry["error"] = result["error"]
                # C1254: NetBox's own answer, never a guessed cause ("unreachable" was said
                # of a 400 naming a site slug that no longer exists).
                entry["stale_reason"] = f"the refresh from NetBox failed: {result['error']}"
        log.warning("inventory: refresh failed for '%s': %s", list_name, result["error"])
        _record_attempt(list_name, False, result["error"], cfg.get("filters"))
        return {"ok": False, "error": result["error"]}

    logins_at = credentials.store_mark()              # before the logins are resolved
    devices, skipped, warnings = adapt_devices(
        result["devices"], credential_list=cfg.get("credential_list", ""),
        kinds=result.get("kinds"))
    devices = apply_device_order(list_name, devices)

    # Capture what the previous refresh saw BEFORE overwriting the cache —
    # _previous_ips reads that same file, so persisting first would make every
    # refresh compare the new list against itself and never detect a departure.
    previous_ips = _previous_ips(list_name)

    entry = {"devices": devices, "skipped": skipped, "warnings": warnings,
             "fetched_at": time.time(), "stale": False, "error": "", "stale_reason": "",
             "logins_at": logins_at}
    with _lock:
        _memory[list_name] = entry
    _persist(list_name, entry)
    _record_attempt(list_name, True, "", cfg.get("filters"))

    _record_stale_devices(list_name, devices, previous_ips)
    _follow_in_manifest(list_name, devices)
    try:
        from modules import prometheus_targets
        prometheus_targets.inventory_changed(f"{list_name}: the NetBox inventory was refreshed")
    except Exception as exc:                   # noqa: BLE001
        log.error("prometheus targets: the inventory change could not be sent: %s", exc)

    log.info("inventory: refreshed '%s' — %d device(s), %d skipped, %d warning(s)",
             list_name, len(devices), len(skipped), len(warnings))
    return {"ok": True, "device_count": len(devices), "skipped": skipped,
            "warnings": warnings}


def _names(entry) -> list:
    return [(d.get("hostname"), d.get("ip")) for d in (entry or {}).get("devices") or []]


def _announce_if_moved(list_name: str, before, after) -> bool:
    """Announce `inventory` when a background refresh moved what a list draws (C1880): its
    first read landed (a page drawing "not read yet" then draws the devices), or its devices'
    names or addresses changed. A refresh that found the same devices announces nothing, so
    the every-few-minutes refresh wakes no page. A process with no socket has nobody to tell.
    Whether it announced."""
    if after is None or (before is not None and _names(before) == _names(after)):
        return False
    from modules import invalidation
    try:
        invalidation.announce(["inventory"], by="inventory-refresh", ok=True)
        return True
    except RuntimeError:                       # no socket in this process
        return False
    except Exception as exc:                   # noqa: BLE001 (the refresh stands)
        log.warning("inventory: the refresh of '%s' was not announced: %s", list_name, exc)
        return False


def refresh_async(list_name: str) -> None:
    """Refresh in the background, one refresh per list at a time."""
    with _lock:
        if list_name in _refreshing:
            return
        _refreshing.add(list_name)

    def _run():
        try:
            with _lock:
                before = _memory.get(list_name)
            refresh_list(list_name)
            with _lock:
                after = _memory.get(list_name)
            _announce_if_moved(list_name, before, after)
        except Exception as exc:              # noqa: BLE001
            log.error("inventory: background refresh failed for '%s': %s", list_name, exc)
        finally:
            with _lock:
                _refreshing.discard(list_name)

    threading.Thread(target=_run, daemon=True,
                     name=f"inventory-refresh-{list_name}").start()


# ---------------------------------------------------------------------------
# Dispatch — no network I/O
# ---------------------------------------------------------------------------

def load_netbox_devices(list_name: str, use_cache: bool = True) -> tuple:
    """Return ``(devices, skipped, meta)`` for a NetBox-sourced list.

    Serves the in-memory cache, rehydrating from disk on first access. Triggers
    a background refresh when the entry is missing or past its refresh interval;
    it never waits on one.
    """
    cfg = load_source(list_name)
    with _lock:
        entry = _memory.get(list_name)

    if entry is None:
        entry = _rehydrate(list_name)
        if entry:
            with _lock:
                _memory[list_name] = entry
        refresh_async(list_name)

    if not entry:
        # Nothing cached and nothing on disk: a refresh is already running.
        return [], [], {"stale": True, "fetched_at": 0, "never_loaded": True,
                        "stale_reason": "loading from NetBox…", "warnings": []}

    entry = _logins_kept_current(list_name, entry, cfg)
    age = time.time() - entry.get("fetched_at", 0)
    if use_cache and age > cfg["refresh_interval"]:
        refresh_async(list_name)

    meta = {"stale": entry.get("stale", False), "fetched_at": entry.get("fetched_at", 0),
            "age_seconds": int(age), "error": entry.get("error", ""),
            "stale_reason": entry.get("stale_reason", ""),
            "warnings": entry.get("warnings", []), "never_loaded": False}
    return copy.deepcopy(entry["devices"]), list(entry.get("skipped", [])), meta


def read_state(list_name: str) -> dict:
    """Whether a NetBox-sourced *list_name*'s inventory has been read, as `load_netbox_devices`'s
    meta says it (``never_loaded``, ``error``), from the cache alone: the in-memory entry, else
    the persisted last good one (`last_good`). Starts no refresh and creates nothing; for
    Devices saying an unread inventory is unread, never empty (C1880)."""
    with _lock:
        entry = _memory.get(list_name)
    if entry is None:
        return {"never_loaded": not last_good(list_name), "error": ""}
    return {"never_loaded": False, "error": entry.get("error", "")}


def cached_row(list_name: str, hostname: str):
    """*hostname*'s row in a NetBox-sourced *list_name*'s loaded inventory (the cache, never
    NetBox), or None: a local list, or no such device. Read in place (no copy) from memory, or
    from the persisted last good inventory when this process has not loaded it; starts no
    refresh. A caller only reads it. For the per-device checks that run on every hold
    (`inventory.management`)."""
    return next((d for d in cached_rows(list_name) if d.get("hostname") == hostname), None)


def cached_rows(list_name: str) -> list:
    """A NetBox-sourced *list_name*'s loaded inventory rows (the cache, never NetBox), read as
    `cached_row` reads one; [] for a local list. A caller only reads them."""
    if not is_netbox_sourced(list_name):
        return []
    with _lock:
        entry = _memory.get(list_name)
    return (entry.get("devices") or []) if entry is not None else loaded_rows(list_name)


def loaded_rows(list_name: str) -> list:
    """A NetBox-sourced *list_name*'s loaded devices, as identity fields (no credential): the
    in-memory inventory, else the persisted last good one; ``[]`` for a local list or none.
    Starts no refresh and creates nothing: for a page saying what exists (Credentials ›
    Profiles, C2604)."""
    if not is_netbox_sourced(list_name):
        return []
    with _lock:
        entry = _memory.get(list_name)
    if entry is not None:
        rows = entry.get("devices") or []
    else:
        from modules.config import list_data_path
        path = os.path.join(list_data_path(list_name), _CACHE_FILE)
        try:
            with open(path, encoding="utf-8") as fh:
                rows = (json.load(fh) or {}).get("devices") or []
        except (OSError, ValueError):
            rows = []
    return [{k: v for k, v in d.items() if k not in ("username", "password", "secret")}
            for d in rows if isinstance(d, dict)]


def no_login(list_name: str) -> dict:
    """``{"devices": [names], "scopes": [words]}``: the devices of *list_name*'s last good
    inventory in the "no login" state (C2607), from the persisted cache (the same in every
    process; creates nothing), and the scopes a profile would cover them by."""
    from modules.config import list_data_path

    path = os.path.join(list_data_path(list_name), _CACHE_FILE)
    if not os.path.exists(path):
        return {"devices": [], "scopes": []}
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, ValueError):
        return {"devices": [], "scopes": []}
    names, scopes = [], []
    for d in payload.get("devices") or []:
        if not d.get("_login"):
            continue
        names.append(d.get("hostname") or d.get("ip") or "?")
        scope = (f"platform:{d['_platform']}" if d.get("_platform") else
                 f"role:{d['role']}" if d.get("role") else
                 f"site:{d['_site']}" if d.get("_site") else "default")
        if scope not in scopes:
            scopes.append(scope)
    return {"devices": names, "scopes": scopes}


def load_devices_for_list(list_name: str, csv_path: str = "") -> list:
    """Devices for *list_name*, from whichever source it is configured to use. A local list
    with no *csv_path* reads its own ``devices.csv``, never the installation-wide
    ``DEVICES_FILE`` an empty path falls back to (C972)."""
    if is_netbox_sourced(list_name):
        devices, _skipped, _meta = load_netbox_devices(list_name)
        return devices
    from modules.device import _load_devices_csv
    if not csv_path:
        from modules.config import list_data_path
        csv_path = os.path.join(list_data_path(list_name), "devices.csv")
    return _load_devices_csv(csv_path)


def get_status(list_name: str) -> dict:
    """Freshness, skips, and warnings for the UI banner."""
    if not is_netbox_sourced(list_name):
        return {"source": SOURCE_LOCAL}
    devices, skipped, meta = load_netbox_devices(list_name)
    return {"source": SOURCE_NETBOX, "device_count": len(devices),
            "skipped": skipped, **meta}


def invalidate(list_name: str = "") -> None:
    """Drop cached inventory so the next access refetches."""
    with _lock:
        if list_name:
            _memory.pop(list_name, None)
        else:
            _memory.clear()


# ---------------------------------------------------------------------------
# The manifest
# ---------------------------------------------------------------------------

def _follow_in_manifest(list_name: str, devices: list) -> None:
    """Each changed name (as a pending rename) and platform into the network's manifest,
    committed as Mercury (`manifest.follow_inventory`). The golden's ``git mv`` waits for the
    next save; until then the manifest resolves either name. A failure here never costs the
    refresh, which has its devices."""
    from modules.nsot import manifest

    try:
        manifest.follow_inventory(list_name, devices)
    except Exception as exc:                   # noqa: BLE001 (logged, with its type)
        log.warning("inventory: the manifest of '%s' could not follow the refresh: %s: %s",
                    list_name, type(exc).__name__, exc)


# ---------------------------------------------------------------------------
# Stale devices (amendment 4)
# ---------------------------------------------------------------------------

_STALE_FILE = "stale_devices.json"


def _stale_path(list_name: str) -> str:
    return os.path.join(get_list_data_dir(list_name), _STALE_FILE)


def _record_stale_devices(list_name: str, current_devices: list,
                          previous_ips: dict = None) -> None:
    """Record devices that have disappeared from NetBox.

    Their golden configs, backups, and history stay on disk — a NetBox-side
    change never destroys local artifacts — but the device itself becomes
    inert: see :func:`is_stale`.
    """
    path = _stale_path(list_name)
    try:
        known = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                known = json.load(fh)
    except (json.JSONDecodeError, OSError):
        known = {}

    current_ips = {d["ip"]: d.get("hostname", "") for d in current_devices}
    for ip, hostname in current_ips.items():
        known.pop(ip, None)                   # back in NetBox: no longer stale

    previous = previous_ips if previous_ips is not None else _previous_ips(list_name)
    for ip, hostname in previous.items():
        if ip not in current_ips and ip not in known:
            known[ip] = {"hostname": hostname, "last_seen": time.time(),
                         "reason": "no longer returned by NetBox for this list's filters"}
            log.info("inventory: '%s' device %s (%s) is now stale", list_name, hostname, ip)

    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(known, fh, indent=2)
        os.replace(tmp, path)
    except OSError as exc:
        log.warning("inventory: could not record stale devices for '%s': %s", list_name, exc)
    # No pooled session is swept here any more: the one long-lived pool, app.py's for today's
    # /run_command, left with that route at 7.8 (P7-22, 2026-10-17). drift_check, the
    # pipeline and NetBox's cable read build theirs per run, and every other session is opened
    # per operation, so a stale device holds no session past the run that opened it.


def _previous_ips(list_name: str) -> dict:
    """IP → hostname from the persisted cache, i.e. the previous refresh."""
    path = _cache_path(list_name)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        return {d["ip"]: d.get("hostname", "") for d in payload.get("devices", [])
                if d.get("ip")}
    except (json.JSONDecodeError, OSError, KeyError):
        return {}


def get_stale_devices(list_name: str) -> dict:
    """Devices that have vanished from NetBox but whose artifacts remain."""
    path = _stale_path(list_name)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError):
        return {}


def _named(list_name: str) -> str:
    """The network a stale-device read is about: the one its caller carried, never the
    installation's active list (C1140: every caller carries its network). An empty name is
    refused, naming it."""
    if not str(list_name or "").strip():
        raise ValueError("inventory: no network named (the list name is empty); a device is "
                         "stale in one network, carried by its caller")
    return list_name


def is_stale(device_ip: str, list_name: str) -> bool:
    """True if *device_ip* is a stale device of the NetBox-sourced list *list_name*.

    Amendment 4: stale devices are inert. The approval executor, the drift
    checker, and the AI device tools all refuse to act on one.
    """
    list_name = _named(list_name)
    if not device_ip:
        return False
    if not is_netbox_sourced(list_name):
        return False
    return device_ip in get_stale_devices(list_name)


def stale_message(device_ip: str, list_name: str) -> str:
    """The refusal message shown when something tries to act on a stale device of
    *list_name*."""
    list_name = _named(list_name)
    entry = get_stale_devices(list_name).get(device_ip, {})
    hostname = entry.get("hostname", device_ip)
    return (f"{hostname} ({device_ip}) is no longer in NetBox for this list, so Mercury "
            "will not act on it. Its saved configs and backups are still available. "
            "Re-add it in NetBox, or adjust the list's filters, to make it active again.")
