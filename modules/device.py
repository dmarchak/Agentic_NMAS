"""device.py

Device CRUD, credential encryption, and multi-list management.

Stores the device inventory as per-list CSV files under data/lists/{slug}/devices.csv.
Credentials (password, enable secret) are encrypted with a Fernet key stored at
data/key.key; the key is auto-generated on first run.  Provides add/update/delete
operations, list create/rename/delete/switch, and a one-time migration that moves
pre-folder-structure data into the correct per-list directories.
"""

import csv
import os
import json
import re
import logging
from typing import Any
from cryptography.fernet import Fernet
from modules.config import (
    KEY_FILE, DEVICES_FILE, DATA_DIR, LISTS_DIR, DEVICE_LISTS_CONFIG,
    DEFAULT_DEVICES_FILE, list_slug, get_list_data_dir, list_data_path,
)
from modules import filestore

logger = logging.getLogger(__name__)

# The Fernet that encrypts and decrypts the CSV's credential fields opens the application key
# on its first use, never at import (C2615: `fernet` below).


#: Columns of ``devices.csv``, defined once.
#:
#: ``device_type`` is the **Netmiko driver** — how to open a session.
#: ``platform`` is the **config dialect** — how to parse and render config.
#: They answer different questions and must not be conflated; see
#: modules/nsot/platform.py. Both ``platform`` and ``device_uid`` are additive
#: and blank-tolerant, so lists written before they existed load unchanged.
DEVICE_CSV_FIELDS = ["hostname", "device_type", "ip", "username", "password",
                     "secret", "role", "device_uid", "platform"]


def load_key() -> bytes:
    #Load or generate Fernet key stored at `KEY_FILE`.

    # Two callers, one producer: `secrets_store._get_fernet()` is the other caller,
    # deliberately, to avoid importing this module's device-list side effects. Both go
    # through `config.read_or_create_fernet_key`, owner-only, created once across processes
    # (R30), and never for a store something was sealed in (C729).
    from modules.config import read_or_create_fernet_key

    return read_or_create_fernet_key()


class _StoreFernet:
    """The application key's Fernet, opened on its first encrypt or decrypt and kept for the
    process (C2615). Importing this module had read the key, or created one in a store that
    held none, so any script or smoke check that imported the device chain with
    `NMAS_DATA_DIR` unset opened the checkout's live key. Callers use ``fernet.encrypt`` and
    ``fernet.decrypt`` as before."""

    def __init__(self):
        import threading
        self._fernet = None
        self._lock = threading.Lock()

    def _opened(self) -> Fernet:
        if self._fernet is None:
            with self._lock:
                if self._fernet is None:
                    self._fernet = Fernet(load_key())
        return self._fernet

    def encrypt(self, data: bytes) -> bytes:
        return self._opened().encrypt(data)

    def decrypt(self, token, ttl=None) -> bytes:
        return self._opened().decrypt(token, ttl)


fernet = _StoreFernet()


def decrypt_field(value: str) -> str:
    #Decrypt a Fernet-encrypted CSV field value.
    return fernet.decrypt(value.encode()).decode()


def open_stored(row: dict, field: str = "password") -> tuple:
    """``(value, "")`` for a row's stored credential, ``("", "")`` when it holds none, or
    ``("", why)`` when this host's key cannot open it, naming the device and the error (C410,
    C423: a preview that opened it crashed instead of refusing, as C384's export no longer
    does). Never raises for the value."""
    raw = row.get(field) or ""
    if not raw:
        return "", ""
    try:
        return decrypt_field(raw), ""
    except Exception as exc:                   # noqa: BLE001 (InvalidToken, a malformed value)
        return "", (f"{row.get('hostname') or '(no name)'}'s stored {field} could not be "
                    f"opened with this host's key ({type(exc).__name__}): enter it again for "
                    "the device, or restore the key that sealed it")


def _list_name_for_path(filename: str) -> str:
    """Reverse a ``data/lists/{slug}/devices.csv`` path to its list name."""
    try:
        slug = os.path.basename(os.path.dirname(os.path.abspath(filename)))
        config = _load_device_lists_config()
        for name, list_slug_value in (config.get("lists") or {}).items():
            if list_slug_value == slug:
                return name
    except Exception:                          # noqa: BLE001
        pass
    return ""


def _load_devices_csv(filename: str | None = None) -> list[dict[str, Any]]:
    """Read a device CSV. Credential fields stay encrypted; callers decrypt."""
    if not filename:
        filename = DEVICES_FILE
    logger.debug("Loading devices from: %s", filename)
    if not os.path.isabs(filename):
        filename = os.path.abspath(filename)
    if not os.path.exists(filename):
        logger.debug("Devices file not found: %s", filename)
        return []
    with open(filename, mode="r", newline="") as f:
        return list(csv.DictReader(f))


PRESENCE_STATES = ("none", "some", "unreadable")


def netbox_unread(meta: dict) -> str:
    """Why a NetBox-sourced list's empty inventory is not known to be empty, from the *meta*
    `inventory.load_netbox_devices` returns with it: never read yet (its first refresh is
    running), or its last read failed; ``""`` when the inventory was read. The one wording
    `presence` and Devices (C1880) both say."""
    if meta.get("never_loaded"):
        return "its NetBox inventory has not been read yet"
    if meta.get("error"):
        return f"its NetBox inventory's last read failed: {meta['error']}"
    return ""


def presence(list_name: str) -> dict:
    """Whether the network *list_name* holds any device: ``{"state", "why"}``, *state* one of
    `PRESENCE_STATES` (the operator, 2026-11-05: a network with no devices marks its
    device-level checks "no devices yet" instead of raising them).

    Read with no device I/O and writing nothing: the registry read as a file (never
    `_load_device_lists_config`, which creates one); for a local list, `load_saved_devices`,
    the one dispatch every check's inventory comes through (one file read per network, the
    read Needs attention already makes for its networks); for a NetBox-sourced list, the
    inventory cache `load_netbox_devices` serves (it never performs network I/O). With an empty inventory, a golden committed in the
    network's repository still counts as a device (`_goldens_presence`, one `git ls-tree`):
    drift and baselines are about it. **An unreadable list is never "none"** (absent and
    unreadable are different states): a registry or CSV that cannot be read or parsed, a
    NetBox list never loaded, or one whose last fetch failed with nothing cached, is
    ``unreadable``, and its checks stay what they were. A CSV that is absent is ``none``: a
    list with no devices yet is a real state (`load_saved_devices`)."""
    try:
        with open(DEVICE_LISTS_CONFIG, encoding="utf-8") as fh:
            lists = json.load(fh).get("lists") or {}
    except FileNotFoundError:
        lists = {}
    except (OSError, ValueError, AttributeError) as exc:
        return {"state": "unreadable",
                "why": f"the network registry could not be read ({type(exc).__name__})"}
    if list_name not in lists:
        # Never guessed from a derived folder: an unregistered name's inventory is not known.
        return {"state": "unreadable",
                "why": "it is not in the network registry, so its inventory is not known"}
    from modules import config

    # The folder through the one resolver the sources read (registered: it exists already).
    folder = config.get_list_data_dir(list_name)
    try:
        from modules.inventory.source_config import is_netbox_sourced
        netbox = is_netbox_sourced(list_name)
        if netbox:
            from modules.inventory import load_netbox_devices
            devices, _skipped, meta = load_netbox_devices(list_name)
            if devices:
                return {"state": "some", "why": f"NetBox's inventory holds {len(devices)}"}
            unread = netbox_unread(meta)
            if unread:
                return {"state": "unreadable", "why": unread}
            inventory = "its NetBox inventory holds no device"
    except Exception as exc:                           # noqa: BLE001 - said, never "none"
        return {"state": "unreadable",
                "why": f"its inventory source could not be read ({type(exc).__name__})"}
    if not netbox:
        try:
            # The one dispatch every check's inventory comes through, so "no devices" here is
            # what the checks themselves would see.
            listed = load_saved_devices(os.path.join(folder, "devices.csv"))
        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            return {"state": "unreadable",
                    "why": f"its devices file could not be read ({type(exc).__name__})"}
        if listed:
            return {"state": "some", "why": f"its devices file lists {len(listed)}"}
        inventory = "its devices file lists no device"
    return _goldens_presence(os.path.join(folder, "config_repo"), inventory)


def _goldens_presence(repo: str, inventory: str) -> dict:
    """With an empty inventory, a committed golden still means the network has had a device
    whose record governs (drift and baselines read it): one `git ls-tree` of HEAD's golden/,
    never a read per device. No repository (a fresh Default) holds none; a repository git
    cannot read is ``unreadable``."""
    from modules.nsot.repo import has_repository
    if not has_repository(repo):
        return {"state": "none", "why": f"{inventory}, and it has no repository yet"}
    from modules.nsot.repo import git

    rc, out, err = git(repo, "ls-tree", "--name-only", "HEAD", "--", "golden/")
    if rc != 0 and "Not a valid object name HEAD" not in (err or "") \
            and "not a tree object" not in (err or ""):
        return {"state": "unreadable",
                "why": f"its repository could not be read ({(err or '').strip()[:120] or rc})"}
    if rc == 0 and out.strip():
        return {"state": "some", "why": f"{inventory}, and its repository holds saved configs"}
    return {"state": "none", "why": f"{inventory}, and its repository holds no saved config"}


class UnknownDeviceList(ValueError):
    """A path that names no list and is not on disk. See `load_saved_devices`."""


def active_devices_file() -> str:
    """The **active list's** CSV path.

    `DEVICES_FILE` is `data/Devices.csv`, a pre-lists constant kept "for
    backwards compatibility" that nothing has written since lists existed. It
    was also `load_saved_devices()`'s no-argument default, so an ad-hoc call
    read a file that does not exist and got `[]` — an honestly empty fleet,
    and every count downstream honestly zero.

    **A read may derive the active list; a write may not.** This is a read.
    """
    from modules.config import get_current_list_data_dir

    return os.path.join(get_current_list_data_dir(), "devices.csv")


def load_saved_devices(filename: str | None = None) -> list[dict[str, Any]]:
    """Load the devices for the list owning *filename*.

    The single dispatch point between a local CSV list and a NetBox-sourced one.
    There are ~87 call sites for this function across the codebase; routing the
    decision through here means none of them need to know which kind of list
    they are looking at.

    NetBox-sourced lists are served from a cache that a background thread keeps
    fresh — **this function never performs network I/O**, because several of its
    callers sit in request handlers and tight loops.

    **It takes a PATH, not a list name**, and two failures of that this week
    both ended in a silently empty fleet rather than a refusal:
    `nmas-netbox-repair-addresses` passed a name and reported *"nothing to
    create"*; and a no-argument call read `DEVICES_FILE` and returned zero
    rows. With ~87 call sites the blast radius is the point — every downstream
    count is *honestly* zero, which is the hardest kind of wrong to notice.

    So the two ways of not knowing which list was meant are now separated:

    * **no argument** resolves the **active list** (:func:`active_devices_file`)
      rather than a pre-lists constant nothing writes;
    * **a string that is not a path at all** — no separator, no `.csv`, and
      not a file — raises :class:`UnknownDeviceList`. Measured before changing
      it: of 87 call sites, **none** passes no argument and **none** passes a
      name-shaped variable, so no in-repo caller can reach the refusal, which
      is what makes refusing safe rather than brave.

    A correctly built path whose file is absent still returns `[]`: a list with
    no devices yet is a real state, and onboarding writes that file only at
    promotion. The first version of the refusal missed that and broke twelve
    tests passing `<tmpdir>/devices.csv` — the discriminator had to be measured
    against the real callers, not reasoned about.
    """
    if not filename:
        filename = active_devices_file()

    # THE REFUSAL IS SHAPE-BASED, and the shape was MEASURED against the real
    # callers rather than reasoned about. The first version refused any path
    # that named no known list and did not exist -- and broke twelve tests
    # passing `<tmpdir>/devices.csv`, which is a correctly built path for a
    # directory that has no file yet. That is a legitimate state; a bare list
    # name is not.
    #
    # So: no separator and no `.csv` suffix is not a path at all. It is the
    # `nmas-netbox-repair-addresses` shape exactly -- `"Default"` where
    # `data/lists/default/devices.csv` was wanted -- and no legitimate caller
    # can produce it.
    looks_like_a_path = (os.sep in filename or "/" in filename
                         or filename.lower().endswith(".csv"))
    if not looks_like_a_path and not os.path.exists(filename):
        raise UnknownDeviceList(
            f"{filename!r} is not a path. load_saved_devices() takes the PATH "
            "to a list's devices.csv, never a list NAME — resolve it through "
            "get_device_lists() or get_current_device_list(). Refusing rather "
            "than returning an empty fleet, which reads as 'this network has "
            "no devices' and makes every count downstream honestly zero.")

    list_name = _list_name_for_path(filename)
    if list_name:
        try:
            from modules.inventory.source_config import is_netbox_sourced
            if is_netbox_sourced(list_name):
                from modules.inventory import load_netbox_devices
                devices, _skipped, _meta = load_netbox_devices(list_name)
                return devices
        except Exception as exc:               # noqa: BLE001
            # A broken NetBox path must not take down every caller of this
            # function; fall through to whatever the CSV holds.
            logger.error("Inventory dispatch failed for '%s': %s", list_name, exc)

    return _load_devices_csv(filename)


def _refuse_if_netbox_sourced(filename: str | None, operation: str) -> None:
    """Raise if *filename* belongs to a NetBox-sourced list.

    Identity is owned by NetBox for those lists, so NMAS never writes the CSV.
    The UI disables these actions too; this is the backend half of that.
    """
    list_name = _list_name_for_path(filename or DEVICES_FILE)
    if not list_name:
        return
    try:
        from modules.inventory.source_config import is_netbox_sourced
    except ImportError:
        return
    if is_netbox_sourced(list_name):
        raise PermissionError(
            f"'{list_name}' takes its inventory from NetBox, so Mercury cannot {operation} "
            "a device here. Edit the device in NetBox and refresh the list."
        )


def save_device(device: dict, filename: str | None = None) -> None:
    #Add or update a device in the devices CSV (encrypting creds).
    _refuse_if_netbox_sourced(filename, "add or edit")
    if not filename:
        filename = DEVICES_FILE
    fieldnames = DEVICE_CSV_FIELDS
    encrypted = device.copy()
    encrypted["password"] = fernet.encrypt(device["password"].encode()).decode()
    encrypted["secret"] = fernet.encrypt(device["secret"].encode()).decode()
    encrypted.setdefault("role", "router")

    with devices_csv_lock(filename):
        devices: list[dict] = []
        if os.path.exists(filename):
            with open(filename, mode="r", newline="") as f:
                devices = [row for row in csv.DictReader(f)]
                # replace if exists
                devices = [
                    encrypted if row.get("ip") == device.get("ip") else row
                    for row in devices
                ]
        if not any(row.get("ip") == device.get("ip") for row in devices):
            devices.append(encrypted)
        _write_csv_atomic(filename, devices, fieldnames, extrasaction="raise")


def devices_csv_lock(path: str | None = None):
    """``with devices_csv_lock(path):`` around every read-modify-write of a
    list's devices.csv (C160), across processes.

    The file is the inventory AND the only store of each device's encrypted
    credential, and five paths read it, change a row and write it back: the
    rotation's record, onboarding's promotion, Reorder, Refresh Hostnames
    (with an SSH session per device in between) and the uid reconciler. None
    held a lock, so two of them at once kept one's rows and lost the other's:
    a rotation's new credential could be written over by a reorder holding
    the old one, which is a device the tool can no longer log in to."""
    from modules.filestore import PathLock
    return PathLock(os.path.abspath(path or DEVICES_FILE))


def _write_csv_atomic(path: str, rows: list, fieldnames: list,
                      extrasaction: str = "ignore") -> None:
    """The one way a devices.csv is written (C160): a temp file per write,
    0600 (the file holds every device's encrypted credential; measured
    2026-09-25 at 0664), fsynced, then ``os.replace``.

    It was ``open(path, "w")``, a truncate in place, so a reader during a
    write saw a FRAGMENT, and ``csv.DictReader`` over a fragment raises
    nothing: it returns the rows that happened to be there. Every writer
    saved what it read, so a torn read became a smaller inventory, with the
    missing devices' credentials gone from the only store holding them."""
    import io
    from modules.filestore import write_atomic
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction=extrasaction)
    writer.writeheader()
    writer.writerows(rows)
    with devices_csv_lock(path):
        write_atomic(path, buf.getvalue(), newline="")
    # The inventory moved: Prometheus's generated targets follow it (C232).
    try:
        from modules import prometheus_targets
        prometheus_targets.inventory_changed(
            f"{os.path.basename(os.path.dirname(path)) or path}: devices.csv was written")
    except Exception as exc:                   # noqa: BLE001
        logger.error("prometheus targets: the inventory change could not be sent: %s", exc)


def delete_device(ip: str, filename: str | None = None) -> None:
    _refuse_if_netbox_sourced(filename, "delete")
    #Delete a device by IP from the CSV file.
    if not filename:
        filename = DEVICES_FILE
    with devices_csv_lock(filename):
        devices = [d for d in load_saved_devices(filename) if d.get("ip") != ip]
        _write_csv_atomic(filename, devices, DEVICE_CSV_FIELDS)
    _sync_manifest_platforms(filename)


def _sync_manifest_platforms(csv_path: str) -> None:
    """Carry the CSV ``platform`` column into the manifest, committed.

    The local-list counterpart of the NetBox refresh hook, after a row is removed. Best effort:
    a failure here must never prevent the inventory itself from being saved.
    """
    try:
        from modules.nsot import manifest as _m
        list_name = _list_name_for_path(csv_path)
        if list_name:
            _m.follow_inventory(list_name)
    except Exception as exc:                   # noqa: BLE001
        logger.warning("device: the manifest could not follow %s: %s", csv_path, exc)


def write_devices_csv(devices: list[dict], filename: str | None = None) -> None:
    _refuse_if_netbox_sourced(filename, "rewrite the device list for")
    #Write a list of device dicts to the CSV file.
    # Device passwords and enable secrets live here and are part of what
    # redaction matches, so a rewrite must invalidate the cached table — a new
    # password is otherwise unredacted until the TTL expires.
    try:
        from modules.redact import invalidate_cache
        invalidate_cache()
    except Exception:                          # noqa: BLE001
        pass
    if not filename:
        filename = DEVICES_FILE
    _write_csv_atomic(filename, devices, DEVICE_CSV_FIELDS)


# ---------------------------------------------------------------------------
# Device List Management Functions
# ---------------------------------------------------------------------------

def _load_device_lists_config() -> dict:
    """Load the device lists configuration file, migrating old format if needed."""
    if os.path.exists(DEVICE_LISTS_CONFIG):
        with open(DEVICE_LISTS_CONFIG, "r") as f:
            config = json.load(f)
        # Migrate old format (values are CSV filenames) to new format (values are folder slugs)
        if _needs_migration(config):
            config = _migrate_to_folder_structure(config)
        return config
    # Fresh install — create default list folder and config
    default_slug = list_slug("Default")
    default_dir  = get_list_data_dir("Default")
    _ensure_devices_csv(default_dir)
    config = {"current_list": "Default", "lists": {"Default": default_slug}}
    _save_device_lists_config(config)
    return config


def _needs_migration(config: dict) -> bool:
    """Return True if device_lists.json still uses the old CSV-filename format."""
    for value in config.get("lists", {}).values():
        if isinstance(value, str) and value.endswith(".csv"):
            return True
    return False


def _migrate_to_folder_structure(config: dict) -> dict:
    """
    One-time migration: move each list's CSV into data/lists/{slug}/devices.csv,
    and move shared data (playbooks, KB, notes) into the current list's folder.
    """
    import shutil

    lists   = config.get("lists", {})
    current = config.get("current_list", "Default")

    # 1. Move each CSV into its list folder
    for name, value in list(lists.items()):
        if not (isinstance(value, str) and value.endswith(".csv")):
            continue
        slug     = list_slug(name)
        list_dir = get_list_data_dir(name)
        old_csv  = os.path.join(DATA_DIR, value)
        new_csv  = os.path.join(list_dir, "devices.csv")
        if os.path.exists(old_csv) and not os.path.exists(new_csv):
            shutil.move(old_csv, new_csv)
            logger.info("Migrated %s → %s", old_csv, new_csv)
        elif not os.path.exists(new_csv):
            _ensure_devices_csv(list_dir)
        lists[name] = slug

    # 2. Move shared data into the current list's folder
    current_dir = get_list_data_dir(current)
    _move_if_absent(os.path.join(DATA_DIR, "playbooks"),   os.path.join(current_dir, "playbooks"))
    _move_if_absent(os.path.join(DATA_DIR, "network_kb.json"), os.path.join(current_dir, "network_kb.json"))
    _move_if_absent(os.path.join(DATA_DIR, "lab_notes.md"),    os.path.join(current_dir, "lab_notes.md"))

    config["lists"] = lists
    _save_device_lists_config(config)
    logger.info("Device list migration complete. Current list: %s → %s", current, current_dir)
    return config


def _move_if_absent(src: str, dst: str) -> None:
    """Move src to dst only if src exists and dst does not."""
    import shutil
    if os.path.exists(src) and not os.path.exists(dst):
        shutil.move(src, dst)
        logger.info("Migrated %s → %s", src, dst)


def _ensure_devices_csv(list_dir: str) -> None:
    """Create an empty devices.csv with headers if it doesn't exist."""
    csv_path = os.path.join(list_dir, "devices.csv")
    with devices_csv_lock(csv_path):
        if not os.path.exists(csv_path):
            _write_csv_atomic(csv_path, [], DEVICE_CSV_FIELDS)


def _lists_lock():
    """The list registry's lock, across processes (CONCURRENCY_AUDIT R3, its store half): held
    from a mutation's read to its write, so two people creating or deleting networks at once
    do not erase each other's change (the switch left at 7.8, 2026-10-17: the active list is
    frozen)."""
    from modules.filestore import PathLock
    return PathLock(lambda: DEVICE_LISTS_CONFIG)


def _holding_lists_lock(func):
    import functools

    @functools.wraps(func)
    def held(*args, **kwargs):
        with _lists_lock():
            return func(*args, **kwargs)
    return held


def _save_device_lists_config(config: dict) -> None:
    """Replace the device lists configuration file ATOMICALLY (R3: it was truncated in place,
    so a read during the write saw a torn file, which `get_current_list_name()` maps to
    "Default", and the next derived write landed in another list)."""
    from modules.filestore import write_atomic
    with _lists_lock():
        write_atomic(DEVICE_LISTS_CONFIG, json.dumps(config, indent=2))


def get_device_lists() -> list[dict]:
    """Get all available device lists with their device counts."""
    config  = _load_device_lists_config()
    current = config.get("current_list", "Default")
    lists   = config.get("lists", {})

    result = []
    for name, slug in lists.items():
        csv_path     = os.path.join(list_data_path(name), "devices.csv")
        device_count = len(load_saved_devices(csv_path)) if os.path.exists(csv_path) else 0
        result.append({
            "name":         name,
            "filename":     slug,
            "device_count": device_count,
            "is_current":   name == current,
        })

    return sorted(result, key=lambda x: x["name"].lower())


def get_current_device_list() -> tuple[str, str]:
    """Return (list_name, full_path_to_devices.csv) for the installation's active list.

    FROZEN since 7.8 (2026-10-17, P7-26): its setter left with today's list bar and
    /select_device_list, so `current_list` changes only when the network it names is deleted
    (`delete_device_list`). It is the default for what runs outside a v2 request (a job,
    the host scripts) and for a v2 page with no network named and no choice of its person's."""
    config  = _load_device_lists_config()
    current = config.get("current_list", "Default")
    csv_path = os.path.join(list_data_path(current), "devices.csv")
    return current, csv_path


REMOVED_DIR = "lists_removed"


def _lists_dir() -> str:
    """The lists folder as configured NOW (read at the call, as every reader of a list's folder
    reads it), never the value bound when this module was imported."""
    from modules import config

    return config.LISTS_DIR


def removed_path(slug: str, now: float = None) -> str:
    """Where a deleted network's folder is moved: beside the lists, dated in UTC, so nothing is
    erased and two deletes of one name never collide."""
    import time

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(now if now is not None else time.time()))
    base = os.path.join(os.path.dirname(_lists_dir()), REMOVED_DIR, f"{slug}-{stamp}")
    path, n = base, 1
    while os.path.exists(path):                       # two deletes in one second
        n += 1
        path = f"{base}-{n}"
    return path


def deleted_networks() -> dict:
    """``{name: {"slug", "at", "archive"}}``: each network deleted and not made again since, as
    the registry records it (C1185; `delete_device_list` writes it, `create_device_list` clears
    a folder made again). *archive* is where its folder was moved, relative to the data folder,
    ``""`` when it had none. Reads the registry FILE as it stands and creates nothing: absent,
    unreadable or malformed is none recorded, so the folder accessor can ask it on a fresh
    install, before the registry exists, and never recurses into the registry's reader (which
    makes Default's folder through that accessor). The moved-aside folders stay the other
    tombstone (`removed_folders`), for deletes made before this record."""
    try:
        with open(DEVICE_LISTS_CONFIG, encoding="utf-8") as fh:
            gone = json.load(fh).get("deleted")
    except (OSError, ValueError, AttributeError):
        return {}
    if not isinstance(gone, dict):
        return {}
    return {n: t for n, t in gone.items() if isinstance(t, dict) and t.get("slug")}


def removed_folders(slug: str) -> list:
    """Where the networks whose folder was *slug* went when they were deleted
    (`removed_path`'s ``lists_removed/<slug>-<UTC>[-n]``), oldest first, ``[]`` for none.
    Reads the folder's names only: no registry, no record, and it creates nothing (the folder
    accessor asks it, `config.get_list_data_dir`)."""
    import re

    base = os.path.join(os.path.dirname(_lists_dir()), REMOVED_DIR)
    shape = re.compile(re.escape(slug) + r"-(\d{8}T\d{6}Z)(?:-(\d+))?$")
    try:
        names = os.listdir(base)
    except OSError:
        return []
    found = []
    for name in names:
        m = shape.match(name)
        if m and os.path.isdir(os.path.join(base, name)):
            found.append((m.group(1), int(m.group(2) or 1), name))
    return [os.path.join(base, name) for _s, _n, name in sorted(found)]


def list_name_refusal(list_name: str, lists: dict = None) -> str:
    """Why *list_name* cannot be a new network, or "". Its folder is DERIVED from its name
    (`list_slug`), as every reader derives it, so a name whose folder another network has or
    that already exists on disk is refused, naming it (C639: create used to append "_1", and
    every reader then read the other folder)."""
    name = (list_name or "").strip()
    if not name:
        return "List name cannot be empty"
    if not re.match(r'^[\w\s\-]+$', name):
        return "List name can only contain letters, numbers, spaces, hyphens, and underscores"
    if len(name) > 50:
        return "List name must be 50 characters or less"
    lists = _load_device_lists_config().get("lists", {}) if lists is None else lists
    for existing, slug in lists.items():
        if existing.lower() == name.lower():
            return f"A list named '{existing}' already exists"
        if slug == list_slug(name) or list_slug(existing) == list_slug(name):
            return (f"'{name}' would use the folder lists/{list_slug(name)}, which '{existing}' "
                    "already uses: choose a name that differs in its letters or digits")
    if os.path.exists(list_data_path(name)):
        return (f"the folder lists/{list_slug(name)} already exists and no network is registered "
                "for it: it may hold a network's data, so it is not reused; move it aside first")
    return ""


@_holding_lists_lock
def create_device_list(list_name: str, actor: str = "") -> tuple[bool, str]:
    """Create a new device list, its folder derived from its name. Returns (success, message).
    *actor* is who its repository's first commit names (B2); empty, `init_repo` resolves it."""
    config = _load_device_lists_config()
    lists  = config.get("lists", {})
    why = list_name_refusal(list_name, lists)
    if why:
        return False, why
    list_name = list_name.strip()
    slug = list_slug(list_name)

    list_dir = list_data_path(list_name)
    os.makedirs(list_dir, exist_ok=True)
    _ensure_devices_csv(list_dir)
    # The repository exists from the moment the network does (C931), made by the one init
    # (`repo.init_repo`), before the network is registered, so nothing can reach it first. A
    # network with no `.git` was a folder inside whatever repository holds the store: Seed
    # read the APPLICATION's status, committed nothing and said the network had every file.
    from modules.nsot.repo import init_repo
    repo = os.path.join(list_dir, "config_repo")
    init_repo(repo, actor=actor)
    from modules.nsot.repo import has_repository
    if not has_repository(repo):
        import shutil
        shutil.rmtree(list_dir, ignore_errors=True)      # this call made it, holding nothing
        return False, (f"'{list_name}' was not created: git could not make lists/{slug}/"
                       "config_repo a repository (it has no .git after `git init`); see the "
                       "application log")

    lists[list_name] = slug
    config["lists"] = lists
    # A network made again under a deleted one's folder is a network now: its tombstone goes.
    gone = config.get("deleted")
    if isinstance(gone, dict):
        config["deleted"] = {n: t for n, t in gone.items()
                             if not (isinstance(t, dict) and t.get("slug") == slug)}
    _save_device_lists_config(config)

    logger.info("Created device list: %s (folder: %s)", list_name, slug)
    return True, f"Device list '{list_name}' created successfully"


@_holding_lists_lock
def set_installation_list(list_name: str) -> tuple[bool, str]:
    """Make *list_name*, a registered network, the installation's current list: what a page
    with no network named and no person's own choice shows, and what a job or host script
    reads. ``(changed, message)``; an unregistered name is refused, naming it.

    For an installation with no verified person to choose (C2521: the laptop kit, whose `init`
    makes its network current, `network_admin.make_current`, and C2559: its picker does the
    same, `network_choice.choose_for_request`). A verified person's pick records only their own
    choice (`network_choice`), and no other screen moves the installation's list
    (`get_current_device_list`, P7-26)."""
    config = _load_device_lists_config()
    lists = config.get("lists", {})
    if list_name not in lists:
        return False, (f"there is no network {list_name!r} (registered: "
                       f"{', '.join(sorted(lists)) or 'none'}): nothing was made current")
    before = config.get("current_list", "Default")
    if before == list_name:
        return False, f"'{list_name}' is already the installation's current network"
    config["current_list"] = list_name
    _save_device_lists_config(config)
    logger.info("The installation's current list: %s (was %s)", list_name, before)
    return True, f"'{list_name}' is the installation's current network (was '{before}')"


@_holding_lists_lock
def _list_busy(list_name: str) -> str:
    """Why *list_name* cannot be deleted now, naming what runs on it, or "" (R38)."""
    from modules import drift_check
    from modules.nsot import device_ops

    try:
        running = [device_ops.describe(h) for h in device_ops.held(list_name)]
    except OSError as exc:
        # Unreadable is not "nothing held" (C988): the delete is refused, naming why.
        logger.error("List '%s' was not deleted: its device holds could not be read: %s",
                     list_name, exc)
        return (f"List '{list_name}' was not deleted: its device holds could not be read "
                f"({exc}), so nothing can say no operation is writing to it. Nothing was "
                "changed; delete it once they can be read.")
    drift = drift_check.running_now(list_name)
    if drift is not None:
        running.append("its drift run is in progress"
                       + (f" (started by {drift.get('by') or drift.get('triggered_by')})"
                          if isinstance(drift, dict) and (drift.get("by") or
                                                          drift.get("triggered_by")) else ""))
    if not running:
        return ""
    return (f"List '{list_name}' was not deleted: {'; '.join(running)}. Deleting it would "
            "remove the repository and stores those operations are writing. Nothing was "
            "changed; delete it once they finish.")


def delete_device_list(list_name: str) -> tuple[bool, str]:
    """Delete a device list and all its data. Returns (success, message)."""
    import shutil

    if not list_name:
        return False, "List name is required"

    config  = _load_device_lists_config()
    lists   = config.get("lists", {})
    current = config.get("current_list", "Default")

    if list_name not in lists:
        return False, f"List '{list_name}' not found"

    if len(lists) <= 1:
        return False, "Cannot delete the last device list"

    # The folder the app derives from the name, as every reader and writer of the network
    # does (C4552), and its archive named by that slug, as `network_admin.is_deleted` reads it.
    slug     = list_slug(list_name)
    list_dir = list_data_path(list_name)
    # Never under a running operation (CONCURRENCY_AUDIT R38): refused, naming each, while a
    # device of the list is held or its drift run is in progress, by any process; checked
    # again under the list's repository lock, which every commit on the list takes, and the
    # folder removed inside it.
    busy = _list_busy(list_name)
    if busy:
        return False, busy
    archive = ""
    if os.path.exists(list_dir):
        from modules.nsot.repo import repo_lock

        with repo_lock(os.path.join(list_dir, "config_repo")):
            busy = _list_busy(list_name)
            if busy:
                return False, busy
            # Moved aside, never erased (the Phase 7 mode's choice, 2026-10-10): the network
            # leaves every page and its data survives, dated, under lists_removed/.
            archive = removed_path(slug)
            filestore.make_dirs(os.path.dirname(archive), mode=0o700)
            shutil.move(list_dir, archive)
        logger.info("Removed list folder %s to %s", list_dir, archive)

    del lists[list_name]
    config["lists"] = lists
    # The tombstone (C1185): the delete recorded in the registry itself, so a deleted network
    # stays deleted (never made again by a stale tab's read, C1074) even once its moved-aside
    # folder is tidied away. Read by `deleted_networks`.
    import time

    gone = config.get("deleted") if isinstance(config.get("deleted"), dict) else {}
    gone[list_name] = {
        "slug": slug, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "archive": os.path.relpath(archive, os.path.dirname(_lists_dir())) if archive else ""}
    config["deleted"] = gone

    if current == list_name:
        config["current_list"] = next(iter(lists.keys()))
        logger.info("Switched current list to: %s", config["current_list"])

    _save_device_lists_config(config)
    if archive:
        return True, (f"Device list '{list_name}' deleted; its data survives at "
                      f"{os.path.relpath(archive, os.path.dirname(_lists_dir()))}")
    return True, f"Device list '{list_name}' deleted; it had no folder"

