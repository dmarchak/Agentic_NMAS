"""credentials.py

Encrypted credential profiles and the resolver that decides which credentials a
NetBox-sourced device uses.

NetBox holds identity, never secrets, so a NetBox-sourced device has to get its
SSH credentials from somewhere local. Resolution order, first match wins:

1. **Per-device override** — set in NMAS for one device.
2. **Designated local list** — the list named by ``credential_list`` in the
   NetBox list's ``source.json``. Exactly one list, never a scan of all of them,
   so credential origin stays predictable.
3. **Role profile** → 4. **Site profile** → 5. **Default profile**.

Every resolution records ``_cred_source`` on the device dict (for example
``"local-list:Lab Devices"`` or ``"profile:default"``) so the origin is visible
in the UI instead of inferred. A device that resolves to nothing is skipped with
a clear reason rather than failing later inside netmiko.

Stored values are Fernet-encrypted via :mod:`modules.secrets_store`. Profiles
carry ``last_rotated`` and ``rotation_policy``; both are unused here and exist
as the hook for Part 2's automatic rotation.
"""

import hashlib
import json
import logging
import os
import re
import time

from modules import filestore as _filestore
from modules.config import DATA_DIR
from modules.secrets_store import decrypt_value, encrypt_value

log = logging.getLogger(__name__)

_FILE = os.path.join(DATA_DIR, "credential_profiles.json")


class RefusedForTheAI(PermissionError):
    """A write to the credential store made as the AI (C3766; `identity.ai_refusal`): the
    AI's role never changes a credential, so the store refuses it, naming the entries it
    would have changed (names only), before anything is written."""


class CredentialStoreUnreadable(RuntimeError):
    """The credential store exists and could not be read, on a WRITE path.

    Distinct from absent, and the distinction is the whole point (C157): an
    unreadable store read as EMPTY and then saved replaces every profile,
    override and template secret with nothing, the 2026-09-23 settings
    erasure verbatim. The settings file survived that only because settings
    are reconstructible; credentials are not (the recovery would be the
    emergency access backup and a visit to every device)."""


#: Held across every READ-MODIFY-WRITE of the store (C157, C20's fix): an
#: RLock in-process and an exclusive ``flock`` on
#: ``credential_profiles.json.lock`` across processes, outermost level only.
#: The host's CLIs (rotation, retire, persist, an operator's snippet) write
#: this file while the app runs, and a `threading.Lock` let one process's
#: save put back a stale copy over another's change: a lost update, with no
#: trace (C156's leading candidate). One implementation, shared with every
#: other store the program read-modify-writes (`modules/filestore.py`, C158).
_lock = _filestore.PathLock(lambda: _FILE)

DEFAULT_PROFILE = "default"


# ---------------------------------------------------------------------------
# Profile storage
# ---------------------------------------------------------------------------

def _preserve_corrupt(reason: str) -> None:
    """Copy the damaged store aside, owner-only, before anything can
    overwrite it (the settings file's `_preserve_corrupt`)."""
    _filestore.preserve_corrupt(_FILE, reason)


def store_mark() -> tuple:
    """What changes when the store is written, by any process: for a copy of a resolved login
    to know it is old. Reads no credential."""
    try:
        st = os.stat(_FILE)
        return (st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError:
        return ()


def _load() -> dict:
    if not os.path.exists(_FILE):
        return {"profiles": {}, "device_overrides": {}}
    try:
        with open(_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        reason = f"unreadable store ({type(exc).__name__}: {exc})"
        if _lock.depth():
            # A WRITE path: saving what an unreadable read returned would
            # erase every credential (C157). Refuse, and keep the file.
            _preserve_corrupt(reason)
            raise CredentialStoreUnreadable(
                f"the credential store could not be read ({type(exc).__name__}), so "
                "nothing was written: saving would have replaced every stored "
                "credential. The damaged file is preserved beside it.")
        # A READ path survives on empty, as the settings reader does, and
        # says so; nothing is written from here.
        log.error("credentials: %s; reading as empty, and every write is refused "
                  "until it is repaired", reason)
        return {"profiles": {}, "device_overrides": {}}
    data.setdefault("profiles", {})
    data.setdefault("device_overrides", {})
    return data


def _key_changes(before: dict, after: dict) -> str:
    """``+added -removed ~changed`` per section, NAMES only, never a value."""
    parts = []
    for section in ("profiles", "device_overrides", "template_secrets", "ssh_keys",
                    "controller_credentials", "read_accounts"):
        b, a = before.get(section) or {}, after.get(section) or {}
        add = sorted(set(a) - set(b))
        rem = sorted(set(b) - set(a))
        chg = sorted(k for k in set(a) & set(b) if a[k] != b[k])
        if add or rem or chg:
            parts.append(f"{section}: " + " ".join(
                [f"+{k}" for k in add] + [f"-{k}" for k in rem] + [f"~{k}" for k in chg]))
    return "; ".join(parts) or "no key changed"


def _writer_label() -> str:
    import sys

    frame = sys._getframe(1)
    while frame and frame.f_globals.get("__name__") == __name__:
        frame = frame.f_back
    return f"{frame.f_globals.get('__name__', '?')}:{frame.f_code.co_name}" if frame else "?"


#: Every store write, kept where it lasts (C4602): the log line above rotates out of the app's
#: log in about two weeks on a busy host, so a credential that left the store before then had
#: no trace again. One line per write beside the store: when, the process, the writer and the
#: keys it added, removed and changed, names only, never a value.
WRITES = "credential_store_writes.jsonl"


def _keep_write(writer: str, changes: str) -> None:
    """Append the write just made to `WRITES`, owner-only. Never raises: the store is already
    written, and the log line holds the write if this append cannot be made (said)."""
    from modules import config
    line = json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "pid": os.getpid(), "writer": writer, "changes": changes})
    try:
        with config.open_secure(os.path.join(os.path.dirname(_FILE), WRITES), "a",
                                encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError as exc:
        log.warning("credentials: the write by %s was not kept in %s (%s); the log line "
                    "holds it", writer, WRITES, type(exc).__name__)


def _save(data: dict) -> None:
    if not _lock.depth():
        # A save outside the lock is a read-modify-write that nothing
        # serialised (C157): refuse, never race.
        raise RuntimeError("credentials: _save() outside the store lock")
    # EVERY WRITE LOGGED, with what it changed and who made it, names only
    # (C156: a clear left no trace, so a vanished override had no cause).
    try:
        before = json.load(open(_FILE, encoding="utf-8")) if os.path.exists(_FILE) else {}
    except (json.JSONDecodeError, OSError):
        before = {}
    changes = _key_changes(before, data)
    # NEVER AS THE AI (C3766): the one write path every credential writer passes through
    # refuses a write made while the AI acts, beside the route gates, naming what it would
    # have changed; nothing is written.
    from modules import identity
    why = identity.ai_refusal(f"the credential store ({changes})")
    if why:
        log.warning("credentials: %s", why)
        raise RefusedForTheAI(why)
    _filestore.make_dirs(os.path.dirname(_FILE))
    writer = _writer_label()
    log.info("credentials: write by pid %d (%s): %s", os.getpid(), writer, changes)
    # OWNER-ONLY, and a temp file PER WRITE (C157, C20): a shared `.tmp` let
    # two writers share one inode and install a mixture. The name matches the
    # checker's `credential_profiles.json.*` pattern.
    _filestore.write_atomic(_FILE, json.dumps(data, indent=2))
    _keep_write(writer, changes)

    # EVERY write to the credential store, not just template secrets. Profiles,
    # device overrides, deletions and the scope migration all change what
    # redaction must match, and this is the one place they all pass through.
    # Invalidating at six call sites is six chances to add a seventh and forget;
    # the rotation in item (4) is precisely when a stale table would leave a
    # brand-new router password unredacted while the rotation logs its commands.
    try:
        from modules.redact import invalidate_cache
        invalidate_cache()
    except Exception:                         # noqa: BLE001
        pass                                  # never fail a write over a cache


def save_profile(name: str, username: str, password: str, secret: str = "",
                 rotation_policy: str = "") -> dict:
    """Create or update a credential profile. Values are encrypted at rest.

    An empty *password* or *secret* leaves the stored one untouched, matching
    the write-only secret fields elsewhere in Settings.
    """
    with _lock:
        data = _load()
        existing = data["profiles"].get(name, {})
        data["profiles"][name] = {
            "username":        username if username else existing.get("username", ""),
            "password":        encrypt_value(password) if password else existing.get("password", ""),
            "secret":          encrypt_value(secret) if secret else existing.get("secret", ""),
            "rotation_policy": rotation_policy or existing.get("rotation_policy", ""),
            "last_rotated":    time.time() if password else existing.get("last_rotated"),
        }
        _save(data)
    log.info("credentials: saved profile '%s'", name)
    return {"ok": True, "profile": name}


def delete_profile(name: str) -> dict:
    """Delete a profile, and its read-only account with it (H28): an account kept for a
    profile that no longer exists would be read by nothing and still held."""
    with _lock:
        data = _load()
        data["profiles"].pop(name, None)
        had_read = (data.get(READ_ACCOUNTS) or {}).pop(name, None) is not None
        _save(data)
    return {"ok": True, "read_account_removed": had_read}


def list_profiles() -> list:
    """Profiles with secrets masked — never returns a credential value."""
    data = _load()
    return [
        {"name": name,
         "username": p.get("username", ""),
         "password_set": bool(p.get("password")),
         "secret_set": bool(p.get("secret")),
         "rotation_policy": p.get("rotation_policy", ""),
         "last_rotated": p.get("last_rotated")}
        for name, p in sorted(data["profiles"].items())
    ]


class UnkeyedCredential(ValueError):
    """A credential with no device key. See :func:`set_device_override`."""


def set_device_override(device_key: str, username: str, password: str,
                        secret: str = "") -> dict:
    """Set a one-off credential for a single device, keyed by management IP.

    **An empty key is refused.** It means *"I do not know which device this is
    for"*, and a credential stored under that is worse than one not stored:
    nothing can ever look it up, nothing can attribute it, and abandoning the
    device it belonged to cannot clear it — so it accumulates in the one file
    where a device-specific credential lives.

    Measured on the live store: an `''` key, left by an onboarding that ran
    before the key was corrected for DHCP devices, still present after that
    device had been abandoned. It would also have been **collided with** by
    the next such device, which is a credential for one device being served
    for another.
    """
    return set_device_overrides({device_key: (username, password, secret)})


def set_device_overrides(logins: dict) -> dict:
    """`set_device_override` for several devices in one write: ``{address: (username, password,
    enable secret)}``, all of them or none."""
    if any(not (key or "").strip() for key in logins):
        raise UnkeyedCredential(
            "a device credential needs a key — the management address the "
            "resolver will look it up by. An empty key stores a secret "
            "nothing can find, nothing can attribute, and abandoning the "
            "device cannot clear.")
    with _lock:
        data = _load()
        for key, (username, password, secret) in logins.items():
            data["device_overrides"][key] = {
                "username": username,
                "password": encrypt_value(password) if password else "",
                "secret":   encrypt_value(secret) if secret else "",
            }
        _save(data)
    log.info("credentials: set device override for %s", ", ".join(logins))
    return {"ok": True}


def clear_device_override(device_key: str) -> dict:
    with _lock:
        data = _load()
        data["device_overrides"].pop(device_key, None)
        _save(data)
    return {"ok": True}


def device_logins(addresses) -> dict:
    """``{address: (username, password, enable secret)}``, plaintext, of each of *addresses*
    holding a login of its own: only to move it (`login_carry`), never returned, logged or
    printed."""
    held = _load()["device_overrides"]
    return {a: (held[a]["username"], decrypt_value(held[a].get("password", "")),
                decrypt_value(held[a].get("secret", "")))
            for a in addresses if (held.get(a) or {}).get("username")}


def device_login_marks(addresses) -> dict:
    """``{address: mark}``: what changes when the login held at each of *addresses* does (of the
    sealed entry, so it tells nothing of the value), "" for one holding none."""
    held = _load()["device_overrides"]
    return {a: hashlib.sha256(json.dumps(held[a], sort_keys=True).encode()).hexdigest()[:16]
            if held.get(a) else "" for a in addresses}


def has_device_override(device_key: str) -> bool:
    return device_key in _load()["device_overrides"]


# ---------------------------------------------------------------------------
# Resolution
# ---------------------------------------------------------------------------

def _from_profile(profiles: dict, name: str):
    """Return plaintext ``(username, password, secret)`` for a profile."""
    p = profiles.get(name)
    if not p or not p.get("username"):
        return None
    return (p.get("username", ""),
            decrypt_value(p.get("password", "")),
            decrypt_value(p.get("secret", "")))


def profile_login(name: str):
    """A profile's own login, plaintext ``(username, password, secret)``, or None when it holds
    none: only for the one session that signs in with it (a profile's Test, C2664); never
    returned, logged or printed."""
    return _from_profile(_load()["profiles"], name)


def _from_credential_list(credential_list: str, mgmt_ip: str):
    """Credentials for *mgmt_ip* from the designated local list (amendment 2).

    Reads the list's CSV directly rather than going through the inventory
    dispatch, so a NetBox list can never inherit from another NetBox list and
    recurse.
    """
    if not credential_list or not mgmt_ip:
        return None
    try:
        import csv as _csv

        from modules.config import list_data_path
        path = os.path.join(list_data_path(credential_list), "devices.csv")
        if not os.path.exists(path):
            return None
        from modules.device import open_stored

        with open(path, newline="", encoding="utf-8") as fh:
            for row in _csv.DictReader(fh):
                if (row.get("ip") or "").strip() == mgmt_ip:
                    # The list's file holds each credential as the device writer seals it
                    # (`device.save_device`), so it is opened by that file's own reader; the
                    # settings store's `decrypt_value` passes such a value through unopened
                    # (C1263: the password went out as ciphertext). One that cannot be opened
                    # is refused, as a list that could not be read is.
                    password, why = open_stored(row, "password")
                    secret, why_secret = open_stored(row, "secret")
                    if why or why_secret:
                        log.warning("credentials: credential list '%s': %s", credential_list,
                                    why or why_secret)
                        return None
                    return (row.get("username", ""), password, secret)
    except Exception as exc:                  # noqa: BLE001
        log.warning("credentials: could not read credential list '%s': %s",
                    credential_list, exc)
    return None


class SecretOwnedByAnotherList(Exception):
    """A write would replace a secret a different device list owns."""


def template_secret_key(list_name: str, hostname: str, ref: str) -> str:
    """The ONE place a template-secret key is built: ``<slug>:<host>:<ref>``.

    The key used to be ``<hostname>:<ref>``, built by four separate f-strings
    in three modules, in a single installation-wide store. Two lists that each
    contain a device called ``r1`` — the actual name in the reference lab, and
    the likeliest name in any second one — therefore shared one key. The second
    list's extraction silently replaced the first's, and the first network then
    rendered and deployed the second network's SNMP community, with every guard
    on the deploy path satisfied: none of them asks which network a secret
    belongs to.

    Same correction as ``sections.chains()`` and ``deploy._command_keys()``:
    a value four call sites re-derive is a value that will eventually be
    derived four different ways. Building it here means the scoping rule can
    only be changed in one place.
    """
    from modules.config import list_slug
    return f"{list_slug(list_name)}:{hostname}:{ref}"


#: The "device" slot of a network's PROFILE secrets (P.9). No device can be
#: called this: a device name starts with a letter.
PROFILE_SCOPE = "@profile"


def profile_secret_key(list_name: str, ref: str) -> str:
    """The ONE place a monitoring profile's secret key is built:
    ``<slug>:@profile:<ref>``, one per network (P.9, decision 2: one SNMP
    community per network). A device's own key, when it holds a value,
    still wins: it is an override."""
    return template_secret_key(list_name, PROFILE_SCOPE, ref)


def split_template_secret_key(name: str) -> tuple:
    """``(slug, hostname, ref)``; slug is ``""`` for a legacy unscoped key."""
    parts = (name or "").split(":")
    if len(parts) >= 3:
        return parts[0], parts[1], ":".join(parts[2:])
    if len(parts) == 2:
        return "", parts[0], parts[1]
    return "", "", name or ""


def device_credential_values() -> dict:
    """``{value: label}`` for every credential this installation stores.

    Profiles, per-device overrides, and the devices.csv rows of every list.
    Used only by :mod:`modules.redact` to keep these out of payloads leaving
    the process — a device password reaches the agent through
    ``show running-config``, a failed-login message, or a connection error,
    none of which go through the template-secret store.

    Values only, never names. Failures are logged and skipped rather than
    raised: redaction must degrade to "redact what we could read", and a
    credential store that will not open is a separate problem.
    """
    import csv as _csv
    import glob as _glob

    from modules.config import LISTS_DIR

    out = {}

    def _add(value, label):
        value = (value or "").strip()
        if value:
            out.setdefault(value, label)

    try:
        data = _load()
        for name, profile in (data.get("profiles") or {}).items():
            _add(decrypt_value(profile.get("password", "")), "device-password")
            _add(decrypt_value(profile.get("secret", "")), "enable-secret")
        for ip, override in (data.get("device_overrides") or {}).items():
            _add(decrypt_value(override.get("password", "")), "device-password")
            _add(decrypt_value(override.get("secret", "")), "enable-secret")
        for ref, entry in (data.get("ssh_keys") or {}).items():
            _add(decrypt_value(entry.get("private_key", "")), "ssh-private-key")
        # SDN controllers' credentials (PHASE8_PLAN 17.1 S2): a controller's error page or a
        # proxy's can echo one back, as a device's failed login can.
        for key, entry in (data.get("controller_credentials") or {}).items():
            _add(decrypt_value(entry.get("password", "")), "controller-password")
            _add(decrypt_value(entry.get("token", "")), "controller-token")
        # Notifications' secrets (board H, H7): the relay's password and each webhook's
        # signing secret, so a relay's or a receiver's error that echoes one back is masked by
        # value wherever it is logged or sent.
        for ref, entry in (data.get("notify_secrets") or {}).items():
            _add(decrypt_value(entry.get("value", "")), NOTIFY_LABELS.get(
                ref.split("/", 1)[0], "notify-secret"))
        # The read-only accounts (H28): a device's failed login or a read's answer can echo
        # one back, as the deploy account's.
        for entry in (data.get("read_accounts") or {}).values():
            _add(decrypt_value(entry.get("password", "")), "device-password")
            # Its new password while a rollout carries it (C3427): sent to devices before it
            # is current, so masked from the moment it is held.
            _add(decrypt_value((entry.get("pending") or {}).get("password", "")),
                 "device-password")
    except Exception as exc:                  # noqa: BLE001
        log.error("credentials: could not read profiles for redaction: %s", exc)

    # Every list, not the active one: a payload is redacted for what it holds.
    #
    # CSV fields use RAW Fernet (`gAAAAA…`); settings and profiles use
    # secrets_store's prefixed form. `decrypt_value()` returns anything
    # unprefixed unchanged, so using it here collected ciphertext — and
    # redaction then searched payloads for a string no device will ever echo.
    # Measured: every CSV credential came back 100 characters long.
    from modules.device import decrypt_field

    for path in _glob.glob(os.path.join(LISTS_DIR, "*", "devices.csv")):
        try:
            with open(path, newline="", encoding="utf-8") as fh:
                for row in _csv.DictReader(fh):
                    for field, label in (("password", "device-password"),
                                         ("secret", "enable-secret")):
                        raw = (row.get(field) or "").strip()
                        if not raw:
                            continue
                        try:
                            _add(decrypt_field(raw), label)
                        except Exception:     # noqa: BLE001
                            # Undecryptable (rotated key) — skip it rather than
                            # adding ciphertext that can never match.
                            continue
        except Exception as exc:              # noqa: BLE001
            log.debug("credentials: skipping %s for redaction: %s", path, exc)
    return out


def set_template_secret(name: str, value: str, secret_kind: str = "plaintext",
                        list_name: str = "") -> dict:
    """Store a named secret referenced by a template.

    ``secret_kind`` is ``hash`` for an IOS password hash, which must be emitted
    verbatim and can never be re-derived — Part 2's rotation must skip those,
    because "rotating" one means asking the device to generate a new hash.

    **Refuses to replace a secret another list owns.** List-scoped keys already
    make a cross-list collision impossible through
    :func:`template_secret_key`, so this guard exists for the case that
    actually caused the bug: a caller that builds the key itself. Ownership is
    recorded on the entry and checked on write, so the rule holds even when the
    key is constructed somewhere this module cannot see.
    """
    from modules.config import list_slug

    slug = list_slug(list_name) if list_name else split_template_secret_key(name)[0]
    with _lock:
        data = _load()
        store = data.setdefault("template_secrets", {})
        existing = store.get(name)
        if existing:
            owner = existing.get("list", "")
            if owner and slug and owner != slug:
                raise SecretOwnedByAnotherList(
                    f"secret '{name}' belongs to device list '{owner}'; "
                    f"'{slug}' may not overwrite it. This is the collision that "
                    "made one network deploy another network's credentials — "
                    "use a list-scoped key from template_secret_key().")
        store[name] = {
            "value": encrypt_value(value),
            "secret_kind": secret_kind,
            "list": slug,
            "device": split_template_secret_key(name)[1],
            "last_rotated": time.time() if secret_kind != "hash" else None,
        }
        _save(data)
    log.info("credentials: stored template secret '%s' (kind=%s, list=%s)",
             name, secret_kind, slug or "unscoped")
    return {"ok": True}


def template_secret_kind(name: str) -> str:
    """A named template secret's kind (``plaintext`` or ``hash``), read without decrypting
    it; empty if unknown."""
    entry = _load().get("template_secrets", {}).get(name)
    return str(entry.get("secret_kind") or "") if entry else ""


def get_template_secret(name: str) -> str:
    """Decrypt a named template secret. Empty if unknown."""
    entry = _load().get("template_secrets", {}).get(name)
    return decrypt_value(entry.get("value", "")) if entry else ""


def delete_template_secret(name: str) -> dict:
    """Remove a secret from the store — e.g. one that has just been rotated.

    The old plaintext is dead the moment the device stops accepting it, and a
    dead credential kept in the store is a live copy of something nobody needs.
    Returns ``existed`` so a caller can tell "removed" from "was not there".
    """
    with _lock:
        data = _load()
        existed = name in (data.get("template_secrets") or {})
        if existed:
            del data["template_secrets"][name]
            _save(data)
    if existed:
        log.info("credentials: deleted template secret '%s'", name)
    return {"ok": True, "existed": existed}


def template_secret_entries(names) -> dict:
    """Each named template secret's stored entry as it is now, its value still sealed, or None
    for one not stored: what `put_back_template_secrets` returns the store to (C337: a seed
    whose commit fails keeps none of the secrets it stored). Nothing is decrypted."""
    store = _load().get("template_secrets") or {}
    return {name: store.get(name) for name in names}


def put_back_template_secrets(before: dict) -> dict:
    """Return each template secret *before* names to its entry there (from
    `template_secret_entries`): an entry restored whole, value, kind, owner and age as they were,
    and one that was not stored removed. ``{"ok", "restored", "removed"}``, names only."""
    restored, removed = [], []
    with _lock:
        data = _load()
        store = data.setdefault("template_secrets", {})
        for name, entry in before.items():
            if entry is None:
                if store.pop(name, None) is not None:
                    removed.append(name)
            else:
                store[name] = entry
                restored.append(name)
        if restored or removed:
            _save(data)
    if restored or removed:
        log.info("credentials: put back template secrets (%d restored, %d removed): %s",
                 len(restored), len(removed), ", ".join(sorted(restored + removed)))
    return {"ok": True, "restored": restored, "removed": removed}


def list_template_secrets(list_name: str = "") -> list:
    """Names and kinds only — never values. Filtered to *list_name* when given."""
    from modules.config import list_slug

    want = list_slug(list_name) if list_name else ""
    out = []
    for name, entry in sorted(_load().get("template_secrets", {}).items()):
        slug = entry.get("list", "") or split_template_secret_key(name)[0]
        if want and slug != want:
            continue
        out.append({"name": name, "secret_kind": entry.get("secret_kind", "plaintext"),
                    "rotatable": entry.get("secret_kind") != "hash",
                    "list": slug, "device": entry.get("device", ""),
                    # When it was last set (P.21's age rule): metadata, never the value.
                    "last_rotated": entry.get("last_rotated")})
    return out


def migrate_template_secrets_to_list_scope(list_name: str,
                                           dry_run: bool = True) -> dict:
    """Move legacy ``<host>:<ref>`` keys into *list_name*'s namespace.

    Every key predating list scoping belongs to whichever list was the only one
    — unambiguous here because there has only ever been one. A key that already
    carries a slug is left alone, so this is idempotent and safe to re-run.

    Values are re-encrypted through ``set_template_secret``'s own path rather
    than copied, so the stored shape is whatever that function produces today.
    """
    from modules.config import list_slug

    slug = list_slug(list_name)
    data = _load()
    store = data.get("template_secrets", {})

    moves, skipped = [], []
    for name, entry in sorted(store.items()):
        key_slug, hostname, ref = split_template_secret_key(name)
        if key_slug or entry.get("list"):
            skipped.append({"name": name, "reason": "already list-scoped"})
            continue
        moves.append({"from": name,
                      "to": template_secret_key(list_name, hostname, ref),
                      "secret_kind": entry.get("secret_kind", "plaintext")})

    if dry_run or not moves:
        return {"ok": True, "dry_run": dry_run, "moved": moves,
                "skipped": skipped, "count": len(moves)}

    with _lock:
        data = _load()
        store = data.setdefault("template_secrets", {})
        for move in moves:
            entry = store.get(move["from"])
            if not entry:
                continue
            store[move["to"]] = {**entry, "list": slug,
                                 "device": split_template_secret_key(move["to"])[1]}
            del store[move["from"]]
        _save(data)
    log.warning("credentials: migrated %d template secret(s) into list '%s'",
                len(moves), slug)
    return {"ok": True, "dry_run": False, "moved": moves, "skipped": skipped,
            "count": len(moves)}


# ---------------------------------------------------------------------------
# SSH keys Mercury holds for servers that are not devices (a console server)
# ---------------------------------------------------------------------------

#: An SSH key's reference: a NAME in this store, never a value. The console-server store's
#: `credential_ref` holds one (docs/LAB9_PLAN.md section 8, piece 1): no space, quote or line
#: break, so a pasted key or password does not fit it.
SSH_KEY_REF = re.compile(r"[A-Za-z0-9@][A-Za-z0-9_.:@-]{0,127}")
#: The user an SSH key signs in as: what OpenSSH accepts as a login name.
SSH_USERNAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,31}")


class SshKeyExists(ValueError):
    """A key is already stored under the reference, and the caller did not say to replace it."""


def check_ssh_key_ref(ref) -> str:
    """*ref* when it is a reference's shape; else ValueError naming it and the shape."""
    if not isinstance(ref, str) or not SSH_KEY_REF.fullmatch(ref):
        raise ValueError(f"SSH key reference {ref!r} is not a name (it must match "
                         f"{SSH_KEY_REF.pattern})")
    return ref


def set_ssh_key(ref: str, *, username: str, private_key: str, public_key: str,
                replace: bool = False) -> dict:
    """Store an SSH key pair under *ref*: the private half encrypted at rest (secrets_store),
    the public half and the user in the clear. Refused when *ref* already holds a key unless
    *replace* (a new key locks the old one's server out until it is installed there). Logs
    the reference and the user, never a key."""
    check_ssh_key_ref(ref)
    if not isinstance(username, str) or not SSH_USERNAME.fullmatch(username):
        raise ValueError(f"SSH user {username!r} is not a login name (it must match "
                         f"{SSH_USERNAME.pattern})")
    if not private_key or not public_key:
        raise ValueError(f"SSH key {ref!r}: both halves are required")
    with _lock:
        data = _load()
        store = data.setdefault("ssh_keys", {})
        if ref in store and not replace:
            raise SshKeyExists(f"SSH key {ref!r} is already stored (public key "
                               f"{store[ref].get('public_key', '?')!r}); replacing it is a "
                               "separate decision")
        store[ref] = {"username": username, "private_key": encrypt_value(private_key),
                      "public_key": public_key, "created": time.time()}
        _save(data)
    log.info("credentials: stored SSH key '%s' for user %s", ref, username)
    return {"ok": True, "ref": ref}


def get_ssh_key(ref: str):
    """``{"username", "private_key", "public_key"}`` for *ref*, the private half DECRYPTED for
    the one caller that signs in with it (never returned to a page or logged), or None when
    nothing is stored under it. A private half that will not decrypt is ``""``."""
    entry = (_load().get("ssh_keys") or {}).get(check_ssh_key_ref(ref))
    if not entry:
        return None
    return {"username": entry.get("username", ""),
            "private_key": decrypt_value(entry.get("private_key")),   # absent: ""
            "public_key": entry.get("public_key", "")}


def ssh_key_refs() -> list:
    """The references SSH keys are stored under, sorted: names only, never a key."""
    return sorted((_load().get("ssh_keys") or {}))


def ssh_key_info(ref: str):
    """``{"ref", "username", "public_key", "created"}`` for *ref*, or None: never the private
    half."""
    entry = (_load().get("ssh_keys") or {}).get(check_ssh_key_ref(ref))
    if not entry:
        return None
    return {"ref": ref, "username": entry.get("username", ""),
            "public_key": entry.get("public_key", ""), "created": entry.get("created")}


# ---------------------------------------------------------------------------
# SDN controller connections' credentials (PHASE8_PLAN 17.1 S2)
# ---------------------------------------------------------------------------

#: A controller credential's key: the network whose settings layer holds the connection
#: (`integration_groups.group_id`: ``default`` or the list's slug), a slash, its name.
CONTROLLER_KEY = re.compile(r"[a-z0-9_]+/[A-Za-z0-9][A-Za-z0-9._-]{0,62}")
#: What a controller credential holds: a user and password (HTTP basic), or a token (bearer).
CONTROLLER_FIELDS = ("username", "password", "token")


def check_controller_key(key) -> str:
    if not isinstance(key, str) or not CONTROLLER_KEY.fullmatch(key):
        raise ValueError(f"controller credential key {key!r} is not <network>/<name>")
    return key


def set_controller_credential(key: str, *, username: str = "", password: str = "",
                              token: str = "", clear: bool = False) -> dict:
    """Store a controller connection's credential under *key*, encrypted at rest as every
    credential here is (the user's name too: it is half of what opens the controller).

    **A blank keeps the stored value**, as a profile's password does: a credential is never
    drawn back into a form, so an empty field means "unchanged", never "erase". The kind
    follows what is typed: a token typed drops a stored user and password, a password typed
    drops a stored token. Erasing is *clear*, said by name. Answers ``{"ok", "auth",
    "changed", "previous"}``; ``previous`` is the entry as it was stored (encrypted), for a
    caller that must put it back when its own write fails, and never leaves the process.
    Logs the key, never a value."""
    check_controller_key(key)
    for name, value in (("username", username), ("password", password), ("token", token)):
        if not isinstance(value, str):
            raise ValueError(f"a controller's {name} is text, not a {type(value).__name__}")
    if token and (password or username):
        raise ValueError("give a user and password or a token for a controller, not both")
    with _lock:
        data = _load()
        store = data.setdefault("controller_credentials", {})
        previous = dict(store.get(key) or {})
        entry = dict(previous)
        if clear:
            entry = {}
        if token:
            entry = {"token": encrypt_value(token)}
        if password:
            entry.pop("token", None)
            entry["password"] = encrypt_value(password)
        if username:
            entry.pop("token", None)
            entry["username"] = encrypt_value(username)
        changed = entry != previous
        if changed:
            if entry:
                store[key] = entry
            else:
                store.pop(key, None)
            _save(data)
    if changed:
        log.info("credentials: %s controller credential '%s'",
                 "cleared" if not entry else "stored", key)
    return {"ok": True, "auth": _controller_auth(entry), "changed": changed,
            "previous": previous}


def restore_controller_credential(key: str, previous: dict) -> None:
    """Put back the entry `set_controller_credential` answered as ``previous`` (as stored,
    encrypted): the undo of a credential written for a connection whose own save failed."""
    check_controller_key(key)
    with _lock:
        data = _load()
        store = data.setdefault("controller_credentials", {})
        if previous:
            store[key] = dict(previous)
        else:
            store.pop(key, None)
        _save(data)


def clear_controller_credential(key: str) -> bool:
    """Remove *key*'s credential; whether one was stored."""
    check_controller_key(key)
    with _lock:
        data = _load()
        store = data.setdefault("controller_credentials", {})
        had = store.pop(key, None) is not None
        if had:
            _save(data)
    if had:
        log.info("credentials: cleared controller credential '%s'", key)
    return had


def get_controller_credential(key: str) -> dict:
    """*key*'s credential DECRYPTED, for the one caller that sends it (the driver's
    credentials callable, at each request): ``{"username", "password"}``, ``{"token"}`` or
    ``{}``. Never returned to a page, printed or logged."""
    entry = (_load().get("controller_credentials") or {}).get(check_controller_key(key)) or {}
    return {k: decrypt_value(entry[k]) for k in CONTROLLER_FIELDS if entry.get(k)}


def controller_credential_info(key: str) -> dict:
    """``{"set", "auth"}`` for *key*: whether a credential is stored and its kind
    (``basic``, ``token`` or ``none``), never a value or the user's name."""
    entry = (_load().get("controller_credentials") or {}).get(check_controller_key(key)) or {}
    return {"set": bool(entry), "auth": _controller_auth(entry)}


def _controller_auth(entry: dict) -> str:
    if entry.get("token"):
        return "token"
    if entry.get("username") or entry.get("password"):
        return "basic"
    return "none"


# ---------------------------------------------------------------------------
# Notifications' secrets (board H, H7; docs/HEAL_TO_INTENT.md section 10)
# ---------------------------------------------------------------------------

#: A notification secret's reference: ``relay`` (the SMTP relay's password, the
#: installation's one) or ``webhook/<id>`` (one webhook's signing secret). The teams store
#: holds the reference; the value lives here alone, encrypted as every credential here is.
NOTIFY_REF = re.compile(r"relay|webhook/[a-f0-9]{8,32}")
#: Each reference kind's label in the redaction table (`device_credential_values`).
NOTIFY_LABELS = {"relay": "notify-relay-password", "webhook": "notify-webhook-secret"}


def check_notify_ref(ref) -> str:
    if not isinstance(ref, str) or not NOTIFY_REF.fullmatch(ref):
        raise ValueError(f"notification secret reference {ref!r} is not relay or "
                         "webhook/<id>")
    return ref


def set_notify_secret(ref: str, value: str) -> dict:
    """Store the secret a person typed for *ref*, encrypted at rest. A blank is refused, never
    an erase (erasing is `clear_notify_secret`, said by name), so a form that draws no value
    back cannot clear one by being saved. Logs the reference, never the value."""
    check_notify_ref(ref)
    if not isinstance(value, str) or not value:
        raise ValueError(f"a value for {ref} is text and not empty: clearing it is said by name")
    if any(c in value for c in "\r\n\x00"):
        raise ValueError(f"a value for {ref} is one line")
    with _lock:
        data = _load()
        data.setdefault("notify_secrets", {})[ref] = {"value": encrypt_value(value),
                                                      "set_at": time.time()}
        _save(data)
    from modules import redact
    redact.invalidate_cache()       # masked by value from the next read, not in 30 s
    log.info("credentials: stored notification secret '%s'", ref)
    return {"ok": True}


def get_notify_secret(ref: str) -> str:
    """*ref*'s secret DECRYPTED, for the one caller that uses it (the relay's login, a
    webhook's signature, at each send). Never returned to a page, printed, logged or sent."""
    entry = (_load().get("notify_secrets") or {}).get(check_notify_ref(ref)) or {}
    return decrypt_value(entry.get("value", "")) if entry else ""


def notify_secret_set(ref: str) -> bool:
    """Whether *ref* holds a secret, without decrypting it."""
    return bool(((_load().get("notify_secrets") or {}).get(check_notify_ref(ref)) or {})
                .get("value"))


def clear_notify_secret(ref: str) -> bool:
    """Remove *ref*'s secret; whether one was stored."""
    check_notify_ref(ref)
    with _lock:
        data = _load()
        had = (data.get("notify_secrets") or {}).pop(ref, None) is not None
        if had:
            _save(data)
    if had:
        log.info("credentials: cleared notification secret '%s'", ref)
    return had


#: The scopes a profile name may carry, in the resolver's order after a device's own login and
#: its network's credential list (C2605, the SDN design (revision 4) section 9a): ``platform:<NetBox
#: platform slug>``, ``role:<Mercury kind>`` (the role's `mercury_kind`, never the NetBox role
#: slug: C2604), ``site:<NetBox site slug>``, then ``default``. Platform comes before role
#: because logins differ by vendor, and a kind such as ``switch`` spans vendors.
PROFILE_SCOPES = ("platform", "role", "site")


def login_source_words(source: str, whose: str = "its") -> str:
    """Where a login `resolve` gave came from (its ``source``, carried on an inventory row as
    ``_cred_source``), in words: ``a login of <whose> own`` (a device override), ``<list>'s
    list``, ``the <scope:value> profile``, or ``no login``. The one wording, for a network's
    move (`network_source`) and a device's Credential check (C1360)."""
    if source == "device-override":
        return f"a login of {whose} own"
    kind, _sep, rest = source.partition(":")
    if kind == "local-list":
        return f"{rest}'s list"
    return f"the {rest} profile" if kind == "profile" else "no login"


def resolve(mgmt_ip: str, role: str = "", site: str = "",
            credential_list: str = "", platform: str = "") -> dict:
    """Resolve credentials for one device.

    The order: the device's own login (its override), its network's credential list, a
    ``platform:<slug>`` profile, a ``role:<kind>`` profile (*role* is Mercury's kind), a
    ``site:<slug>`` profile, then ``default`` (`PROFILE_SCOPES`).

    Returns ``{"ok", "username", "password", "secret", "source"}`` with
    **plaintext** values; the caller re-encrypts to match the CSV dict shape.
    ``ok`` is False when nothing matched, which the adapter turns into the device's "no
    login" state (C2607).
    """
    data = _load()
    profiles = data["profiles"]

    override = data["device_overrides"].get(mgmt_ip)
    if override and override.get("username"):
        return {"ok": True, "username": override["username"],
                "password": decrypt_value(override.get("password", "")),
                "secret":   decrypt_value(override.get("secret", "")),
                "source":   "device-override"}

    inherited = _from_credential_list(credential_list, mgmt_ip)
    if inherited and inherited[0]:
        return {"ok": True, "username": inherited[0], "password": inherited[1],
                "secret": inherited[2], "source": f"local-list:{credential_list}"}

    for scope, value in (("platform", platform), ("role", role), ("site", site)):
        if not value:
            continue
        found = _from_profile(profiles, f"{scope}:{value}")
        if found:
            return {"ok": True, "username": found[0], "password": found[1],
                    "secret": found[2], "source": f"profile:{scope}:{value}"}

    found = _from_profile(profiles, DEFAULT_PROFILE)
    if found:
        return {"ok": True, "username": found[0], "password": found[1],
                "secret": found[2], "source": f"profile:{DEFAULT_PROFILE}"}

    return {"ok": False, "username": "", "password": "", "secret": "",
            "source": "",
            "error": ("no credentials — set a device override, a default profile, "
                      "or a credential list for this NetBox list")}


# ---------------------------------------------------------------------------
# The read-only account: the credential chain's read role (H28; HEAL_TO_INTENT 19.5)
# ---------------------------------------------------------------------------
#
# A second account per device, for reads only: every AI read signs in with it, never with the
# deploy account (19.5, prerequisite 1). It is held per profile, beside the profile's deploy
# login and never inside it (a profile save rewrites the profile's entry whole), in its own
# section of the one store, sealed as every credential is (`encrypt_value`), and masked by
# value wherever it could be echoed (`device_credential_values`). Its password is typed by the
# operator; nothing here returns, logs or prints it, but `resolve_read`, which hands it to the
# one session that signs in with it.
#
# **Resolution** walks the profiles in the deploy chain's order after a device's own login and
# its network's list (`PROFILE_SCOPES`, then default) and takes the FIRST profile that carries
# a read-only account. A device override and a credential list carry no read account (a
# list's file has one login per device), so neither is a step of it. **It never falls back to
# the deploy account**: a device no profile's read account covers resolves to nothing, and the
# reads engine refuses that device by name.
#
# **Added, never changed** (CLAUDE.md, "A deploy or restore may add an account, never change
# one"): a profile's read account keeps its name for good; Replace its password… sets a new
# password under the same name, and a different name is refused, naming both.

READ_ACCOUNTS = "read_accounts"
#: What a read account's password may hold: printable ASCII, no space (CLAUDE.md's rule
#: "Send, read, decide": what reaches a device's command line is printable ASCII; a space
#: would end the IOS `secret` argument).
READ_PASSWORD = re.compile(r"[!-~]{8,128}")


class ReadAccountRefused(ValueError):
    """A read-only account that was not set; the words name the comparison and its operands,
    never a value."""


def set_read_account(profile: str, username: str, password: str, *, actor: str,
                     verified: str = "", now: float = None) -> dict:
    """Set *profile*'s read-only account: its name (once) and its password, sealed, with who
    set it and when. ``{"ok", "profile", "username", "replaced"}``; raises
    `ReadAccountRefused` with nothing written, naming why."""
    profile = (profile or "").strip()
    username = (username or "").strip()
    if not actor:
        raise ReadAccountRefused("a read-only account is set by a named person, and no actor "
                                 "was given")
    if not password:
        raise ReadAccountRefused("a read-only account needs its password, typed here: none "
                                 "was given")
    now = time.time() if now is None else now
    with _lock:
        data = _load()
        owner = data["profiles"].get(profile)
        if not owner:
            raise ReadAccountRefused(
                f"no profile is named {profile!r}: a read-only account belongs to a profile, "
                f"and the profiles are {', '.join(sorted(data['profiles'])) or 'none'}")
        store = data.setdefault(READ_ACCOUNTS, {})
        held = store.get(profile) or {}
        name = held.get("username") or username
        if held and username and username != held.get("username"):
            raise ReadAccountRefused(
                f"{profile}'s read-only account is {held.get('username')}, and the form named "
                f"{username}: an account is added, never changed, so its name stays; Replace "
                "its password… keeps the name")
        if not SSH_USERNAME.fullmatch(name or ""):
            raise ReadAccountRefused(
                f"the account name {name!r} is not one word of letters, digits, dot, dash and "
                "underscore, starting with a letter or underscore, at most 32 characters")
        if name == owner.get("username"):
            raise ReadAccountRefused(
                f"the read-only account's name {name} is {profile}'s deploy account's: the AI's "
                "reads must never sign in as the account that changes devices")
        _check_read_password(profile, owner, password)
        store[profile] = {"username": name, "password": encrypt_value(password),
                          "set_at": now, "set_by": actor, "set_verified": verified or ""}
        _save(data)
    log.info("credentials: %s set %s's read-only account %s (%s)", actor, profile, name,
             "password replaced" if held else "added")
    return {"ok": True, "profile": profile, "username": name, "replaced": bool(held)}


def _check_read_password(profile: str, owner: dict, password: str) -> None:
    """`set_read_account`'s checks of a password, raising `ReadAccountRefused` naming why."""
    if not password:
        raise ReadAccountRefused("a read-only account needs its password, typed here: none "
                                 "was given")
    if not READ_PASSWORD.fullmatch(password):
        raise ReadAccountRefused(
            f"the password is {len(password)} characters; it must be 8 to 128 printable ASCII "
            "characters with no space (it reaches the device's command line)")
    if password == decrypt_value(owner.get("password", "")):
        raise ReadAccountRefused(
            f"the password typed is {profile}'s deploy account's password: two accounts "
            "with one password are one account; type another")


def set_read_account_pending(profile: str, password: str, *, actor: str, verified: str = "",
                             now: float = None) -> dict:
    """Hold *password* as *profile*'s read-only account's PENDING password (C3427): sealed
    beside the current one, which stays the one every read and render uses, until a rollout
    has carried the new one to each device that holds the account and `promote_read_pending`
    makes it current. One pending at a time. ``{"ok", "profile", "username"}``; raises
    `ReadAccountRefused` with nothing written, naming why. Never returns the value."""
    profile = (profile or "").strip()
    if not actor or verified in ("", "none"):
        raise ReadAccountRefused("a read-only account's password is replaced by a verified "
                                 "person")
    now = time.time() if now is None else now
    with _lock:
        data = _load()
        owner = data["profiles"].get(profile)
        held = (data.get(READ_ACCOUNTS) or {}).get(profile) or {}
        if not owner or not held.get("password"):
            raise ReadAccountRefused(f"{profile!r} carries no read-only account: there is no "
                                     "password to replace")
        if held.get("pending"):
            p = held["pending"]
            raise ReadAccountRefused(
                f"{profile}'s read-only account already has a new password waiting, held by "
                f"{p.get('by', '?')}: finish its rollout or drop it first")
        _check_read_password(profile, owner, password)
        if password == decrypt_value(held["password"]):
            raise ReadAccountRefused("the password typed is the account's current one: "
                                     "nothing would change")
        held["pending"] = {"password": encrypt_value(password), "at": now, "by": actor,
                           "verified": verified}
        _save(data)
    log.info("credentials: %s holds a new password for %s's read-only account %s, pending its "
             "rollout", actor, profile, held.get("username"))
    return {"ok": True, "profile": profile, "username": held.get("username", "")}


def read_pending_login(profile: str) -> dict:
    """*profile*'s read-only account with its PENDING password, for the rollout that carries
    it to the devices and nothing else: `read_account_login`'s shape, not ok naming why when
    none is pending."""
    profile = (profile or "").strip()
    e = (_load().get(READ_ACCOUNTS) or {}).get(profile) or {}
    p = e.get("pending") or {}
    if e.get("username") and p.get("password"):
        return {"ok": True, "username": e["username"], "password": decrypt_value(p["password"]),
                "error": ""}
    return {"ok": False, "username": "", "password": "",
            "error": f"{profile!r}'s read-only account has no new password waiting"}


def note_read_pending_taken(profile: str, network: str, device: str) -> dict:
    """Record that *device* of *network* took *profile*'s pending read-only password (its
    rotation ended with the device holding it): the AI's reads of that device then sign in with
    the new one (`resolve_read`), a run carrying it again passes it over, and dropping the new
    password is refused while any device holds it. Names only; raises `ReadAccountRefused` when
    none is pending."""
    profile = (profile or "").strip()
    with _lock:
        data = _load()
        p = ((data.get(READ_ACCOUNTS) or {}).get(profile) or {}).get("pending")
        if not p:
            raise ReadAccountRefused(f"{profile!r}'s read-only account has no new password "
                                     "waiting")
        taken = [list(t) for t in p.get("taken") or []]
        if [network, device] not in taken:
            taken.append([network, device])
            p["taken"] = taken
            _save(data)
    return {"ok": True, "taken": len(taken)}


def _end_pending(profile: str, *, promote: bool, actor: str, verified: str, now: float) -> dict:
    with _lock:
        data = _load()
        e = (data.get(READ_ACCOUNTS) or {}).get(profile) or {}
        p = e.get("pending")
        if not p:
            raise ReadAccountRefused(f"{profile!r}'s read-only account has no new password "
                                     "waiting")
        if not promote and p.get("taken"):
            names = [f"{d} ({n})" for n, d in p["taken"]]
            raise ReadAccountRefused(
                f"{len(names)} device{'s' if len(names) != 1 else ''} already hold{'' if len(names) != 1 else 's'} "
                f"the new password ({', '.join(names[:8])}{' and more' if len(names) > 8 else ''}): "
                "dropping it would leave them with a password Mercury no longer holds; carry it "
                "to the rest instead. Nothing was dropped")
        if promote:
            e.update(password=p["password"], set_at=now, set_by=actor,
                     set_verified=verified or "")
        del e["pending"]
        _save(data)
    log.info("credentials: %s %s the new password of %s's read-only account %s", actor,
             "made current" if promote else "dropped", profile, e.get("username"))
    return {"ok": True, "profile": profile, "username": e.get("username", ""),
            "promoted": promote}


def promote_read_pending(profile: str, *, actor: str, verified: str = "",
                         now: float = None) -> dict:
    """Make *profile*'s pending read-only password the current one (its rollout reached every
    device holding the account), recording who and when as `set_read_account` does."""
    return _end_pending((profile or "").strip(), promote=True, actor=actor, verified=verified,
                        now=time.time() if now is None else now)


def drop_read_pending(profile: str, *, actor: str, verified: str = "") -> dict:
    """Drop *profile*'s pending read-only password; the current one stays."""
    return _end_pending((profile or "").strip(), promote=False, actor=actor, verified=verified,
                        now=time.time())


def read_accounts() -> dict:
    """``{profile: {"username", "password_set", "set_at", "set_by", "set_verified",
    "pending"}}``, never a value: *pending* is None, or ``{"at", "by", "taken"}`` of a new
    password waiting for its rollout (C3427), *taken* the ``[network, device]`` pairs that
    already hold it."""
    out = {}
    for profile, e in sorted((_load().get(READ_ACCOUNTS) or {}).items()):
        p = e.get("pending") or {}
        out[profile] = {"username": e.get("username", ""),
                        "password_set": bool(e.get("password")),
                        "set_at": e.get("set_at"), "set_by": e.get("set_by", ""),
                        "set_verified": e.get("set_verified", ""),
                        "pending": ({"at": p.get("at"), "by": p.get("by", ""),
                                     "taken": [list(t) for t in p.get("taken") or []]}
                                    if p.get("password") else None)}
    return out


def read_account_login(profile: str) -> dict:
    """*profile*'s own read-only account, by its exact name and no chain: ``{"ok", "username",
    "password", "error"}`` with the password in plaintext, for the one render that adds the
    account to a device through intent (C2657, `hostvars.stored_value`'s ``read-account:``
    reference) and nothing else. Not ok, naming the profile, when it carries none."""
    profile = (profile or "").strip()
    data = _load()
    e = (data.get(READ_ACCOUNTS) or {}).get(profile) or {}
    if e.get("username") and e.get("password") and profile in data["profiles"]:
        return {"ok": True, "username": e["username"], "password": decrypt_value(e["password"]),
                "error": ""}
    return {"ok": False, "username": "", "password": "",
            "error": f"the profile {profile!r} carries no read-only account"}


def read_chain(role: str = "", site: str = "", platform: str = "") -> list:
    """The profile names a device's read-only account is looked for under, in order."""
    out = [f"{scope}:{value}" for scope, value in
           (("platform", platform), ("role", role), ("site", site)) if value]
    return out + [DEFAULT_PROFILE]


def resolve_read(role: str = "", site: str = "", platform: str = "", *, network: str = "",
                 device: str = "", reveal: bool = True) -> dict:
    """The read-only account for a device of *platform*, *role* (Mercury's kind) and *site*:
    ``{"ok", "username", "password", "source", "error"}`` with the password in plaintext, for
    the one session that signs in with it. Not ok, naming every profile it looked under, when
    none carries one; never the deploy account. *network* and *device*, when the caller knows
    them: a device that already took its profile's pending password (C3427,
    `note_read_pending_taken`) gets that one, since it no longer holds the current one.
    *reveal* False: whether one resolves only, its password "" and never decrypted (C2684:
    a check that only asks whether an account exists has no use for the value)."""
    data = _load()
    store = data.get(READ_ACCOUNTS) or {}
    chain = read_chain(role, site, platform)
    for name in chain:
        e = store.get(name) or {}
        if e.get("username") and e.get("password") and name in data["profiles"]:
            p = e.get("pending") or {}
            took = bool(device) and [network, device] in [list(t) for t in p.get("taken") or []]
            return {"ok": True, "username": e["username"],
                    "password": decrypt_value(p["password"] if took and p.get("password")
                                              else e["password"]) if reveal else "",
                    "source": f"read-account:profile:{name}", "error": ""}
    return {"ok": False, "username": "", "password": "", "source": "",
            "error": (f"no read-only account: none of the profiles it is looked for under "
                      f"({', '.join(chain)}) carries one")}
