"""config.py

Central configuration for the Network Device Manager.

Defines all runtime file paths (data dir, device lists, encryption key, quick actions),
per-list data directory helpers, user settings load/save helpers, and application
constants (Flask host/port, SSH timeout, TFTP settings, connection flags).
Handles both normal Python execution and PyInstaller frozen executables by resolving
BASE_DIR at import time.
"""

import logging
from modules import words as W
import os
import sys
import json
import re as _re

log = logging.getLogger(__name__)

# Determine base path - handles both normal Python and PyInstaller frozen executable
if getattr(sys, 'frozen', False):
    # Running as compiled executable
    BASE_DIR = os.path.dirname(sys.executable)
else:
    # Running as normal Python script
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Data directory - stored alongside executable or in project root.
#
# ONE OWNER. Fifteen places computed `<repo>/data` for themselves until
# 2026-09-26, so no single setting could say where the store is. The test
# suite found out why that matters: run from a checkout, it wrote fixture lists
# into the live store, and the only guard looked for NEW paths, so paths that
# already existed made it blind. `NMAS_DATA_DIR` moves the whole store; the
# suite sets it to a temporary directory before anything imports this module.
# Every other module derives its paths from DATA_DIR, and a test (AST, with a
# floor) refuses a second computation of the path.
DATA_DIR = os.environ.get("NMAS_DATA_DIR") or os.path.join(BASE_DIR, "data")

# Per-list data directories live under data/lists/{slug}/
LISTS_DIR = os.path.join(DATA_DIR, "lists")


def script_command(script: str, *args: str) -> str:
    """The command line a person runs, from the checkout on the host, to start one of Mercury's
    scripts: it names the interpreter THIS process runs, so the script imports what the app
    imports, whatever a shell's `python3` is (Phase 4 section 8; the operator, 2026-10-09: no
    shell's PATH decides, and every command the app prints names that path). Through the
    venv's link it stays `/opt/mercury-venv/bin/python` across a swap (measured 2026-10-09)."""
    return " ".join([sys.executable, f"scripts/{script}", *args])

# ---------------------------------------------------------------------------
# File modes — set at CREATION, not by hand afterwards
# ---------------------------------------------------------------------------

#: Owner-only. `data/` holds the Fernet key, every device credential, the
#: settings file and the golden repositories.
DIR_MODE = 0o700
#: Owner-only. Anything under `data/` plus `.env`.
FILE_MODE = 0o600

_IS_WINDOWS = os.name == "nt"


def secure_dir(path: str) -> str:
    """Create *path* owner-only, and tighten it if it already exists.

    **Nothing in this program set a mode before.** `os.makedirs()` and
    `open()` take the process umask, which on the deployment host is 022 —
    so `data/` was created 0755 and every file in it 0644, world-readable,
    including `key.key`. Measured on the live install: the Anthropic API key
    sat in a 0644 `.env` on a LAN-reachable host for three weeks.

    Fixing modes by hand fixes one install. The creation site fixes every
    install, which is why this is here rather than in a runbook.

    On Windows `chmod` cannot express owner-only and is largely a no-op; the
    call is made anyway and its failure ignored, because the deployment
    target is Linux and a development box raising here would be the tail
    wagging the dog.
    """
    os.makedirs(path, exist_ok=True)
    _chmod(path, DIR_MODE)
    return path


def secure_file(path: str) -> str:
    """Tighten an existing file to owner-only. Safe if it does not exist."""
    _chmod(path, FILE_MODE)
    return path


def open_secure(path: str, mode: str = "w", **kwargs):
    """`open()` for a secret-bearing file, created owner-only.

    The mode is applied **before** anything is written: creating 0644 and
    chmod-ing afterwards leaves a window in which the secret is on disk and
    world-readable, which is the whole defect in miniature.
    """
    if "w" not in mode and "a" not in mode and "x" not in mode:
        return open(path, mode, **kwargs)
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    if not _IS_WINDOWS:
        flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if "a" in mode
                                            else os.O_TRUNC)
        fd = os.open(path, flags, FILE_MODE)
        # An existing file keeps its old mode through os.open, so tighten it
        # too -- the common case here is a file created before this existed.
        _chmod(path, FILE_MODE)
        return os.fdopen(fd, mode, **kwargs)
    handle = open(path, mode, **kwargs)
    _chmod(path, FILE_MODE)
    return handle


class KeyRefused(RuntimeError):
    """The application key is absent where a new one would orphan what the old one sealed."""


def key_creation_refusal(path: str) -> str:
    """Why a new application key must NOT be made at *path*, or "" (C729).

    Absent and creatable are different states. A key is made only for a store nothing was
    sealed in: a new key opens none of the old values, and `secrets_store.decrypt_value` reads
    an unopenable value as "", so a store restored without its key, or a key disk that did not
    mount, would otherwise come up looking empty rather than locked. Measured from the stores
    themselves (`breakglass.live_ciphertexts`, the break-glass check's reading), never declared;
    an unreadable store has not been checked and refuses too."""
    if os.path.islink(path):
        return (f"{path} is a link to {os.readlink(path)}, which does not exist, so the key it "
                "points at is not here")
    from modules.breakglass import live_ciphertexts
    from modules.secrets_store import _PREFIX

    found = live_ciphertexts(os.path.dirname(path), _PREFIX)
    sealed = {n: len(t) for n, t in found.items() if n != "_unreadable"}
    if sealed:
        return (f"there is no key at {path}, and {W.counted(sum(sealed.values()), 'encrypted value')} in "
                f"{', '.join(sorted(sealed))} were sealed with one; a new key would open none of "
                "them")
    if found.get("_unreadable"):
        return (f"there is no key at {path}, and {', '.join(found['_unreadable'])} could not be "
                "read, so whether a key sealed values there is unknown")
    return ""


class KeyNotHeld(RuntimeError):
    """No application key, inside a read that never makes one (`key_never_made`)."""


import threading as _key_threading  # noqa: E402

_KEY_READ_ONLY = _key_threading.local()


class key_never_made:
    """Inside it, on this thread, a missing application key is refused, never made (C4218: a
    masked read on a store with no key wrote one). A read that finds nothing sealed needs no
    key; one that finds a sealed value with no key fails as an unreadable store does."""

    def __enter__(self):
        self._was = getattr(_KEY_READ_ONLY, "on", False)
        _KEY_READ_ONLY.on = True
        return self

    def __exit__(self, *exc):
        _KEY_READ_ONLY.on = self._was
        return False


def read_or_create_fernet_key() -> bytes:
    """The application key, created only for a store nothing was sealed in (C729), and never
    inside `key_never_made` (C4218). The one producer for `device.load_key()` and
    `secrets_store._get_fernet()`."""
    from cryptography.fernet import Fernet

    if getattr(_KEY_READ_ONLY, "on", False) and not os.path.exists(KEY_FILE):
        raise KeyNotHeld(f"there is no key at {KEY_FILE}, and a read never makes one")
    return read_or_create_key(KEY_FILE, Fernet.generate_key, refuse=key_creation_refusal)


def read_or_create_key(path: str, generate, refuse=None) -> bytes:
    """The key file's bytes, creating it ONCE across processes (CONCURRENCY_AUDIT R30).

    Check-then-create raced on a fresh store: two processes that both found no key each
    wrote their own, and the last writer won, so whatever the first had already encrypted
    could never be opened again; a third reading mid-write saw a truncated key (the gate's
    three-process registry test, 2026-10-04: "Fernet key must be 32 url-safe base64-encoded
    bytes"). The key is written whole to an owner-only temporary file beside it and LINKED
    into place, which fails when the key exists: exactly one process's key is ever the key,
    and no reader sees part of one. A process that loses discards its own and reads the
    winner's. *refuse(path)*, when given, names why no key may be made here (raised as
    `KeyRefused`, and nothing is written)."""
    import tempfile

    if os.path.exists(path):
        secure_file(path)                    # created before this existed, quite possibly 0644
    else:
        reason = refuse(path) if refuse else ""
        if reason:
            log.critical("config: no key created: %s. Put the key back (nmas-breakglass "
                         "restore-key <record> --out %s) before starting.", reason, path)
            raise KeyRefused(f"no key created: {reason}. Put the key back (nmas-breakglass "
                             f"restore-key <record> --out {path}) before starting.")
        directory = os.path.dirname(path) or "."
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".key-")   # owner-only (0600)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(generate())
                fh.flush()
                os.fsync(fh.fileno())
            try:
                os.link(tmp, path)
                log.info("config: generated a new key at %s", path)
            except FileExistsError:
                pass                         # another process's key won; it is the key
        finally:
            os.unlink(tmp)
    with open(path, "rb") as fh:
        return fh.read()


def _chmod(path: str, mode: int) -> None:
    try:
        os.chmod(path, mode)
    except OSError:
        # Windows, or a file owned by someone else. Not fatal: the caller's
        # job is to write the file, and a mode that cannot be set is reported
        # by `scripts/nmas-check-secret-storage`, not by a crash here.
        pass


# Ensure the data directories exist, owner-only
secure_dir(DATA_DIR)
secure_dir(LISTS_DIR)

# Runtime file paths
DEFAULT_DEVICES_FILE = os.path.join(DATA_DIR, "Devices.csv")
DEVICES_FILE = DEFAULT_DEVICES_FILE  # For backwards compatibility
DEVICE_LISTS_CONFIG = os.path.join(DATA_DIR, "device_lists.json")
KEY_FILE = os.path.join(DATA_DIR, "key.key")
SECRET_KEY_FILE = os.path.join(DATA_DIR, "secret.key")
USER_SETTINGS_FILE = os.path.join(DATA_DIR, "user_settings.json")


# ---------------------------------------------------------------------------
# Per-list data directory helpers
# ---------------------------------------------------------------------------

def list_slug(name: str) -> str:
    """Convert a list name to a filesystem-safe folder slug."""
    return _re.sub(r"[^\w]+", "_", name.lower()).strip("_") or "default"


def list_data_path(list_name: str) -> str:
    """The data directory for a list, WITHOUT creating it (register C51).

    `get_list_data_dir()` below creates the directory, so merely resolving a
    path with it brings a list into existence. That is right for a writer
    and wrong for anything that only asks: 24 GETs created the list they
    were asked about, a mistyped name included.
    """
    return os.path.join(LISTS_DIR, list_slug(list_name))


def list_folders() -> dict:
    """``{folder name: path}`` for every folder under the lists folder now, registered list or
    not, sorted by name; none when the lists folder is absent (C4552).

    The one enumeration of what is on disk, beside `list_data_path`, the one derivation of a
    network's folder from its name: nothing else joins the lists folder with a name (held by
    tests/test_listref.py's scan). A dot-folder is skipped, as the globs this replaced did.
    A reader keyed by folder (a store kept per network, a move that copies every file) takes
    this; a reader keyed by a registered network takes `list_data_path`."""
    try:
        names = sorted(os.listdir(LISTS_DIR))
    except FileNotFoundError:
        return {}
    return {n: os.path.join(LISTS_DIR, n) for n in names
            if not n.startswith(".") and os.path.isdir(os.path.join(LISTS_DIR, n))}


def get_list_data_dir(list_name: str) -> str:
    """Return (and create) the data directory for a specific device list.

    Derived through `list_data_path()`, so the resolver that creates and the
    one that only asks cannot disagree about where a list lives.

    **A deleted network's folder is never made again** (C1074): when the
    folder is absent and the network was deleted (`network_admin.is_deleted`:
    unregistered, its folder moved aside under ``lists_removed/``), the path
    is returned and NOT created, whoever asks, a read or a write. W2 walk's
    folder was made again, empty, by a drift read 3 s after its delete; a
    write that reaches here for a deleted network then fails on the missing
    folder rather than bringing the network back. Asked only when the folder
    is absent, so a network's every later call costs one `isdir`."""
    path = list_data_path(list_name)
    if not os.path.isdir(path):
        from modules.network_admin import is_deleted

        if is_deleted(list_name):
            log.warning("config: not creating %s: the network %r was deleted (its data is "
                        "under lists_removed/)", path, list_name)
            return path
        os.makedirs(path, exist_ok=True)
    return path


def get_current_list_name() -> str:
    """Return the name of the currently active device list."""
    try:
        with open(DEVICE_LISTS_CONFIG) as fh:
            return json.load(fh).get("current_list", "Default")
    except Exception:
        return "Default"


def get_current_list_data_dir() -> str:
    """Return (and create) the data directory for the current device list."""
    return get_list_data_dir(get_current_list_name())


# ---------------------------------------------------------------------------
# User Settings Functions
# ---------------------------------------------------------------------------

class SettingsUnreadable(RuntimeError):
    """The settings file exists and could not be read.

    **Distinct from absent, and that distinction is the whole point.** This
    function used to catch the parse error and return ``{}`` -- so an
    unreadable file was indistinguishable from a first run, and the next
    write persisted the empty dict. Measured: one truncated read followed by
    a single `set_user_setting()` left a file containing exactly that one
    key. Everything else was gone, including ``settings_schema_version``,
    which made the file read as v0 so the next panel load seeded 107
    defaults over it -- and the Cloudflare Access configuration materialised
    as empty strings.

    Same shape as `inconclusive` against `failed`, one layer under every
    setting in the program.
    """


#: Read failures, for the posture panel. A settings layer running on
#: defaults because it could not read its own file is the wrong-thing-
#: looking-right state, and `device_manager.log` is not read until something
#: else has already gone wrong.
_read_failure: dict = {}


def settings_read_health() -> dict:
    """``{}`` when the file reads cleanly, else what failed and when."""
    return dict(_read_failure)


def kept_copy(base: str, data: bytes) -> str:
    """The path of a copy already kept of exactly *data* (``<base>.corrupt-<when>``), or "".
    A damaged store is read again by every request and job until a person corrects it: one copy
    of one damage is kept, never one a second (C4584)."""
    import glob

    for path in sorted(glob.glob(glob.escape(base) + ".corrupt-*")):
        try:
            if os.path.getsize(path) == len(data):
                with open(path, "rb") as fh:
                    if fh.read() == data:
                        return path
        except OSError:
            continue
    return ""


def _preserve_corrupt(reason: str) -> str:
    """Copy the damaged file aside before anything can overwrite it, once for one damage
    (`kept_copy`).

    Owner-only: it is a settings file, and settings files hold secrets --
    true of this one in general even when the particular values are already
    lost.
    """
    import shutil
    import time

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    target = f"{USER_SETTINGS_FILE}.corrupt-{stamp}"
    try:
        with open(USER_SETTINGS_FILE, "rb") as src:
            data = src.read()
        kept = kept_copy(USER_SETTINGS_FILE, data)
        if kept:
            return kept
        if not os.path.exists(target):
            with open_secure(target, "wb") as dst:
                dst.write(data)
        log.error("settings: %s — preserved the damaged file as %s",
                  reason, os.path.basename(target))
    except OSError as exc:
        log.error("settings: %s — and it could not be preserved: %s",
                  reason, exc)
        return ""
    return target


def load_user_settings(strict: bool = False) -> dict:
    """Load user settings.

    A **missing** file is a first run and returns ``{}``. A file that exists
    and cannot be parsed raises :class:`SettingsUnreadable` -- because the
    caller that matters is the one about to write, and writing defaults over
    an unreadable file is what destroyed it.

    *strict* is accepted for callers that want the raise regardless; the
    raise is now the default behaviour for a parse failure either way.
    """
    global _read_failure

    if not os.path.exists(USER_SETTINGS_FILE):
        _read_failure = {}
        return {}
    try:
        with open(USER_SETTINGS_FILE, "r") as f:
            data = json.load(f)
        _read_failure = {}
        return data
    except (json.JSONDecodeError, OSError) as exc:
        import time

        reason = f"{type(exc).__name__}: {exc}"
        preserved = _preserve_corrupt(reason)
        _read_failure = {
            "unreadable": True,
            "reason": reason,
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "preserved_as": os.path.basename(preserved) if preserved else "",
            "effect": ("settings are being read from defaults; writes are "
                       "refused until the file is repaired or removed"),
        }
        raise SettingsUnreadable(
            f"Mercury's settings file cannot be read ({reason}), so every page waits until it is "
            f"put right: on the host, correct {os.path.basename(USER_SETTINGS_FILE)} in "
            "Mercury's data folder, or put back a good copy of it. Nothing is written over it"
            + (f"; the damaged file is kept as {_read_failure['preserved_as']}"
               if preserved else "")) from exc


import threading as _threading
from contextlib import contextmanager as _contextmanager

_settings_rlock = _threading.RLock()
_settings_lock_depth = 0


@_contextmanager
def settings_lock():
    """Hold this across a READ-MODIFY-WRITE of ``user_settings.json``.

    Measured 2026-09-25 (register C20): two threads each calling
    `set_user_setting()` 150 times left the file UNREADABLE in both runs
    (`JSONDecodeError: Extra data`), and 141 writes failed. Two defects:
    every writer used the same temp name, so one truncated the temp file
    while the other was renaming it into place and two documents landed in
    one file; and nothing serialised the read-modify-write, so a writer that
    read before another's write put back its stale copy. The unreadable-file
    guard then refused every write -- nothing was erased, and nothing could
    be saved until the `.corrupt` copy was restored by hand.

    In-process, an RLock, re-entrant so `write_settings()` may call helpers
    that also take it. Across processes (a CLI such as `nmas-retire` writes
    settings while the app runs), an exclusive `flock` on
    ``user_settings.json.lock``, taken only at the outermost level: a second
    `flock` from the same process on a new descriptor would block on itself.
    `fcntl` does not exist on Windows (the development box); there the lock
    is in-process only.
    """
    global _settings_lock_depth
    with _settings_rlock:
        outermost = _settings_lock_depth == 0
        _settings_lock_depth += 1
        fd = None
        try:
            if outermost:
                fd = _acquire_settings_file_lock()
            yield
        finally:
            _settings_lock_depth -= 1
            if fd is not None:
                _release_settings_file_lock(fd)


def _acquire_settings_file_lock():
    try:
        import fcntl
    except ImportError:
        return None
    path = f"{USER_SETTINGS_FILE}.lock"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    return fd


def _release_settings_file_lock(fd) -> None:
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def save_user_settings(settings: dict) -> bool:
    """Save user settings to JSON file, owner-only.

    It holds every integration secret `secrets_store` covers. Encrypted at
    rest, but the key sits beside it in the same directory -- so the file
    mode is not redundant with the encryption, it is what stops the two being
    readable together.

    A caller that READ the settings to build *settings* must hold
    :func:`settings_lock` across the read and this call, or a concurrent
    writer's change is lost.
    """
    # ATOMIC. This used to open the real path with "w", which truncates in
    # place: a reader arriving mid-write got a partial document, and
    # `load_user_settings()` turned that into `{}`. Two settings requests
    # 10ms apart is enough. `credentials._save()` already had this shape;
    # this one did not, and the two defects together erased the file.
    #
    # A temp file PER WRITE (C20). A fixed `<file>.tmp` shared by every
    # writer let two of them write into one inode and install the result.
    # `mkstemp` creates it 0600, like `open_secure`, and in the same
    # directory so `os.replace` stays a rename. The name matches the
    # checker's `user_settings.json.*` secret pattern, so a crash leftover
    # is classified rather than unknown.
    import tempfile

    directory = os.path.dirname(USER_SETTINGS_FILE) or "."
    tmp = None
    try:
        with settings_lock():
            fd, tmp = tempfile.mkstemp(
                prefix=os.path.basename(USER_SETTINGS_FILE) + ".tmp-", dir=directory)
            with os.fdopen(fd, "w") as f:
                json.dump(settings, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, USER_SETTINGS_FILE)
        return True
    except OSError:
        log.error("settings: could not write %s", USER_SETTINGS_FILE)
        try:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        return False


def set_user_setting(key: str, value) -> bool:
    """Set a specific user setting.

    **Refuses while the file is unreadable.** `load_user_settings()` raises
    rather than returning `{}`, and that raise propagates here on purpose: a
    write built on defaults is exactly what erased every other key.
    """
    with settings_lock():
        settings = load_user_settings()
        settings[key] = value
        return save_user_settings(settings)


def get_user_setting(key: str, default=None):
    """Read one setting, surviving an unreadable file.

    **A read on defaults is survivable; a write on defaults destroyed the
    file.** So this catches what `set_user_setting()` deliberately does not,
    and the failure is recorded in `settings_read_health()` for the posture
    panel rather than only logged.
    """
    try:
        settings = load_user_settings()
    except SettingsUnreadable:
        return default
    return settings.get(key, default)

# Application settings
PING_INTERVAL = 5
FAST_CLI = True


# ---------------------------------------------------------------------------
# Portability
# ---------------------------------------------------------------------------
# Development is on Windows 11; the deployment target is headless Ubuntu. These
# resolve in the order: environment variable → user setting → OS-appropriate
# default, so neither platform needs a code change.
#
# Settings are read with get_user_setting rather than modules.settings_schema:
# settings_schema imports this module, so importing it here would be circular.

def _env_or_setting(env_key: str, setting_key: str, default):
    """Resolve a setting: environment wins, then user settings, then *default*."""
    raw = os.environ.get(env_key)
    if raw not in (None, ""):
        if isinstance(default, bool):
            return raw.strip().lower() in ("1", "true", "yes", "on")
        if isinstance(default, int):
            try:
                return int(raw)
            except ValueError:
                pass
            return default
        return raw
    value = get_user_setting(setting_key, None)
    return default if value is None else value


IS_WINDOWS = os.name == "nt"

# Flask web server settings. FLASK_HOST and FLASK_PORT are read on their first use, never at
# import (`__getattr__` below, C2615).
_BIND = {"FLASK_HOST": ("NMAS_HOST", "flask_host", "0.0.0.0"),
         "FLASK_PORT": ("NMAS_PORT", "flask_port", 5000)}
FLASK_DEBUG = False


def __getattr__(name: str):
    """The server's bind settings (`config.FLASK_HOST`, `config.FLASK_PORT`: the environment,
    else the setting, else the default), read on their first use and kept as the module's own
    attribute, so every later read is the first one's and a change still needs a restart, as
    when they were read at import (C2615: importing this module read the settings file, so any
    script importing Mercury with `NMAS_DATA_DIR` unset opened the checkout's settings)."""
    if name in _BIND:
        value = _env_or_setting(*_BIND[name])
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

# Open a browser at startup. Historically unconditional, which is wrong for a
# headless systemd unit; NMAS_HEADLESS=1 forces it off. The environment alone decides (C815,
# the operator 2026-10-15): the `auto_open_browser` setting had no control on any page once
# today's Settings modal left, and is retiring (modules/settings_scope.py).
_HEADLESS = os.environ.get("NMAS_HEADLESS", "").strip().lower() in ("1", "true", "yes", "on")
AUTO_OPEN_BROWSER = False if _HEADLESS else (
    os.environ.get("NMAS_AUTO_OPEN_BROWSER", "1").strip().lower() in ("1", "true", "yes", "on"))

# The TFTP root (`NMAS_TFTP_ROOT`, the `tftp_root` setting) left with its last readers, the
# device and bulk file routes (D16, 2026-10-13; restore point tag pre-remove/tftp-root).

# File transfer method: 'tftp' or 'scp'
# SCP is more reliable and secure but requires SCP to be enabled on the device
# NOTE: SCP requires 'ip scp server enable' on Cisco devices
FILE_TRANSFER_METHOD = "tftp"  # Options: 'tftp', 'scp'

# Connection timeouts
SSH_TIMEOUT = 60  # Seconds for SSH command execution
SSH_PORT = 22  # Default SSH port
