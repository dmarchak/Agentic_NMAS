"""nsot/manifest.py

``config_repo/.nsot/manifest.json`` — the identity map for a network's repo.

Devices are keyed on **stable identity**, never on hostname:

* ``nb:<netbox_id>`` for a device that comes from NetBox
* ``uid:<uuid4>``    for a device that comes from a CSV list

That is what lets a rename be a ``git mv`` of the device's golden file rather
than a new file plus an orphaned old one, so ``git log --follow`` keeps working
across renames.

```json
{
  "schema_version": 1,
  "devices": {
    "nb:42": {
      "name": "R1", "mgmt_ip": "…", "netbox_id": 42,
      "platform": "cisco_iosxe", "golden": "golden/R1.cfg",
      "pending_rename": null
    }
  }
}
```

**Inventory refresh never writes to git.** A refresh that notices a renamed
device records ``pending_rename`` here and stops. The ``git mv`` happens at the
next :func:`modules.nsot.repo.save_golden`, or when the operator runs "Sync
device names to repo". Reads resolve through the manifest while a rename is
pending, so the golden config stays reachable under either name.
"""

import calendar
import copy
import json
import logging
import os
import threading
import time
import uuid
from modules import filestore

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1
_MANIFEST_REL = os.path.join(".nsot", "manifest.json")
def _lock_for(repo: str):
    """The manifest's lock: the repository's own, held ACROSS PROCESSES (CONCURRENCY_AUDIT R6).

    It was a `threading.Lock` per repository, so a host CLI (`nmas-retire`, the dedupe script)
    and the app could interleave their read-modify-writes and one erase the other's entries,
    and a rename's rollback (which holds the repository lock) could erase a concurrent
    `sync_platforms`. The repository lock is re-entrant per thread, so a writer called inside
    a commit path that already holds it does not wait on itself."""
    from modules.nsot.repo import repo_lock
    return repo_lock(repo)


def lock(repo: str):
    """``with manifest.lock(repo):`` around a read-modify-write outside this module."""
    return _lock_for(repo)


def manifest_path(repo: str) -> str:
    return os.path.join(repo, _MANIFEST_REL)


def identity_for(netbox_id=None, device_uid: str = "") -> str:
    """Build a manifest key from whichever stable identifier exists."""
    if netbox_id not in (None, ""):
        return f"nb:{netbox_id}"
    if device_uid:
        return device_uid if device_uid.startswith("uid:") else f"uid:{device_uid}"
    return ""


def new_device_uid() -> str:
    """Mint a local identity for a CSV device."""
    return f"uid:{uuid.uuid4()}"


def load(repo: str) -> dict:
    path = manifest_path(repo)
    if not os.path.exists(path):
        return {"schema_version": SCHEMA_VERSION, "devices": {}}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        log.error("manifest: unreadable at %s (%s) — starting empty", path, exc)
        return {"schema_version": SCHEMA_VERSION, "devices": {}}
    data.setdefault("schema_version", SCHEMA_VERSION)
    data.setdefault("devices", {})
    return data


def _outside(repo: str) -> str:
    """A folder beside the repository, on its filesystem: where a write's temp file and an
    unreadable manifest's preserved copy go, never inside it (a stager would see them: C345)."""
    return os.path.dirname(os.path.abspath(repo))


def load_for_write(repo: str) -> dict:
    """The manifest for a read-modify-write: empty when ABSENT; `filestore.StoreUnreadable`
    when it exists and cannot be read (R6: `load()` read that as empty, and the next save
    wrote a one-device identity map), its bytes preserved beside the repository."""
    from modules.filestore import read_json_for_write

    path = manifest_path(repo)
    data = read_json_for_write(path, empty={"schema_version": SCHEMA_VERSION, "devices": {}},
                               aside=os.path.join(_outside(repo), "manifest.json"))
    data.setdefault("schema_version", SCHEMA_VERSION)
    data.setdefault("devices", {})
    return data


def save(repo: str, data: dict) -> None:
    """Replace the manifest atomically: a temp file per write, beside the repository (R6: a
    shared `.tmp` inside it let two processes install a mixed file)."""
    from modules.filestore import write_atomic

    path = manifest_path(repo)
    filestore.make_dirs(os.path.dirname(path))
    write_atomic(path, json.dumps(data, indent=2, sort_keys=True), tmp_dir=_outside(repo))


#: A device onboarded but not yet reached. Past this it is **flagged**, not
#: merely listed.
#:
#: 24 hours, because the gap between phase 1 and phase 2 is one human action
#: -- write the generated config into the topology and boot the node -- and a
#: C8000v boots in about six and a half minutes. Within a session that is
#: minutes; across a maintenance window, hours. **A device still pending
#: after a working day means the plan changed or it was forgotten**, and
#: neither is visible from a count. An hour is normal and must not draw
#: attention, or the flag stops meaning anything.
PENDING_OVERDUE_SECONDS = 24 * 3600

#: Past this it is almost certainly abandoned, and the banner offers the
#: abandon action inline rather than making the operator go and find it.
PENDING_STALE_SECONDS = 7 * 24 * 3600


def upsert_device(repo: str, identity: str, name: str, mgmt_ip: str = "",
                  netbox_id=None, platform: str = "", golden: str = "",
                  pending: bool = False,
                  address_source: str = "", mgmt_mac: str = "",
                  reserved_address: str = "",
                  mgmt_prefix_len: int = 0, adopted: bool = False,
                  role: str = "", created: dict = None) -> dict:
    """Record or update a device. Returns its manifest entry.

    *pending* marks a device **onboarded but never reached**: it stamps
    ``onboarded_at`` once and sets ``verified_at`` to ``None``. See
    :func:`mark_verified` for the exit, which is the only thing that makes
    this a state rather than a trap. *created* is what the Create confirmed
    (``{"by", "fingerprint", "lines"}``: the verified person, the preview's
    fingerprint and the first-boot config's line count, C1297), written with
    ``onboarded_at`` and, like it, once.

    **Both timestamps are written once and never touched again**, which is
    what keeps the rule above them intact: there is deliberately no
    ``last_seen`` here, because a timestamp touched on every call would
    produce a one-line diff on every inventory refresh and make the
    migration non-idempotent. These two are set by onboarding and by
    promotion, each exactly once, and no refresh path writes either.
    """
    if not identity:
        raise ValueError("a manifest entry needs a stable identity")
    with _lock_for(repo):
        data = load_for_write(repo)
        entry = data["devices"].get(identity, {})
        entry.update({
            "name":      name or entry.get("name", ""),
            "mgmt_ip":   mgmt_ip or entry.get("mgmt_ip", ""),
            "netbox_id": netbox_id if netbox_id is not None else entry.get("netbox_id"),
            "platform":  platform or entry.get("platform", ""),
            "golden":    golden or entry.get("golden", f"golden/{name}.cfg"),
        })
        # Deliberately no "last_seen" here. The manifest is version-controlled,
        # so a timestamp touched on every call would produce a one-line diff on
        # every refresh and make the migration non-idempotent. Freshness is
        # runtime state and lives in the (gitignored) inventory cache.
        # WHERE THE ADDRESS COMES FROM. Written only when given, so a
        # refresh that does not know does not erase what onboarding recorded.
        for key, value in (("address_source", address_source),
                           ("mgmt_mac", mgmt_mac),
                           ("reserved_address", reserved_address),
                           # The subnet the leased address is on. Absent means
                           # unknown; NetBox then keeps its /32 last resort,
                           # which is honest about not knowing rather than
                           # wrong about the network.
                           ("mgmt_prefix_len", mgmt_prefix_len),
                           # The role the person chose at onboarding or adopt
                           # (C225): promotion writes it into the inventory
                           # row and the NetBox record takes it from here.
                           ("role", role)):
            if value:
                entry[key] = value
        entry.setdefault("pending_rename", None)
        # ADOPTED (7.3): a device the tool did not build, taken into management.
        # Stamped once, like `onboarded_at`, and deliberately NOT that key: a
        # pending ONBOARDING is offered Verify (which rotates) and Abandon
        # (which removes what onboarding made), and neither is right for a
        # device somebody else built. `verified_at` stays the one exit.
        if adopted and not entry.get("adopted_at"):
            entry["adopted_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            entry.setdefault("verified_at", None)
        if pending and not entry.get("onboarded_at"):
            entry["onboarded_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                  time.gmtime())
            entry.setdefault("verified_at", None)
            if created:
                entry["created"] = {"by": str(created.get("by") or ""),
                                    "fingerprint": str(created.get("fingerprint") or ""),
                                    "lines": int(created.get("lines") or 0)}
        data["devices"][identity] = entry
        save(repo, data)
        return entry


# ---------------------------------------------------------------------------
# Platform, from the inventory source
# ---------------------------------------------------------------------------

def inventory_index(list_name: str) -> dict:
    """``{mgmt_ip | lowercase hostname: {platform, netbox_id}}`` for a list.

    The inventory — a CSV ``platform`` column for local lists, the NetBox
    platform slug for NetBox lists — is the only thing that knows which config
    dialect a device speaks. A ``.cfg`` file cannot tell you whether the box is
    a C8000v or a vIOS-L2, so migration must not try to infer it from one.

    Reads the dispatch layer, which never does network I/O: a NetBox list is
    served from its cache.
    """
    try:
        from modules.config import get_list_data_dir
        from modules.device import load_saved_devices
        from modules.nsot.platform import platform_for_device
    except ImportError:
        return {}

    try:
        csv_path = os.path.join(get_list_data_dir(list_name), "devices.csv")
        devices = load_saved_devices(csv_path)
    except Exception as exc:                   # noqa: BLE001
        log.debug("manifest: inventory unavailable for '%s': %s", list_name, exc)
        return {}

    index = {}
    for dev in devices:
        record = {"platform": platform_for_device(dev),
                  "netbox_id": dev.get("_netbox_id"),
                  "device_uid": dev.get("device_uid", "")}
        ip = (dev.get("ip") or "").strip()
        name = (dev.get("hostname") or "").strip().lower()
        if ip:
            index[ip] = record
        if name:
            index.setdefault(name, record)
    return index


def sync_platforms(repo: str, list_name: str) -> dict:
    """Refresh every manifest entry's platform from the inventory.

    Called when the inventory changes (`follow_inventory`), not only at migration time. A
    platform can be corrected after the fact, and Phase 4 onboarding reads it from the
    manifest, so a stale value here is a wrong answer given confidently.

    Writes the manifest and commits nothing: `follow_inventory`, the one caller, does.
    """
    if not os.path.isdir(repo):
        return {"ok": True, "updated": [], "unchanged": 0}

    index = inventory_index(list_name)
    if not index:
        return {"ok": True, "updated": [], "unchanged": 0}

    updated, unchanged = [], 0
    with _lock_for(repo):
        data = load_for_write(repo)
        for identity, entry in data["devices"].items():
            record = (index.get((entry.get("mgmt_ip") or "").strip())
                      or index.get((entry.get("name") or "").strip().lower()))
            if not record:
                continue
            resolved = record.get("platform", "")
            if not resolved:
                continue
            if entry.get("platform") == resolved:
                unchanged += 1
                continue
            updated.append({"name": entry.get("name", ""),
                            "from": entry.get("platform", ""), "to": resolved})
            entry["platform"] = resolved
        if updated:
            save(repo, data)

    if updated:
        log.info("manifest: platform updated for %d device(s) in '%s'",
                 len(updated), list_name)
    return {"ok": True, "updated": updated, "unchanged": unchanged}


def record_pending_rename(repo: str, identity: str, new_name: str) -> dict:
    """Note that a device has been renamed, in the manifest; the golden's own ``git mv`` waits
    for the next save (`repo.apply_pending_renames`).

    A name put back before that save withdraws the rename, and a rename already noted is left
    as it is: the refresh asks again every few minutes, and each write would be a change to
    commit. Commits nothing: `follow_inventory`, the refresh's caller, does."""
    with _lock_for(repo):
        data = load_for_write(repo)
        entry = data["devices"].get(identity)
        if entry is None:
            return {"ok": False, "error": f"unknown device identity '{identity}'"}
        old_name = entry.get("name", "")
        noted = entry.get("pending_rename")
        if old_name == new_name:
            if not noted:
                return {"ok": True, "changed": False}
            entry["pending_rename"] = None
            save(repo, data)
            log.info("manifest: %s keeps its name (identity %s): the rename to %s is withdrawn",
                     old_name, identity, noted.get("to"))
            return {"ok": True, "changed": True, "from": noted.get("to"), "to": new_name}
        if noted and (noted.get("from"), noted.get("to")) == (old_name, new_name):
            return {"ok": True, "changed": False}
        entry["pending_rename"] = {"from": old_name, "to": new_name,
                                   "noticed_at": time.time()}
        save(repo, data)
    log.info("manifest: pending rename %s → %s (identity %s) — git mv deferred",
             old_name, new_name, identity)
    return {"ok": True, "changed": True, "from": old_name, "to": new_name}


def follow_inventory(list_name: str, devices=None) -> dict:
    """Carry what *list_name*'s inventory now says into its manifest, and commit it: each
    device's platform, and, given a NetBox network's *devices*, each changed name as a pending
    rename. ``{"ok", "changed": [words], "commit", "error"}``.

    The one path for both inventories: a NetBox refresh (`inventory.refresh_list`) and a row
    leaving a local list (`device.delete_device`). Committed as Mercury, because the change
    follows an inventory a person edited elsewhere; left uncommitted, it refused every operation
    that needs a clean repository, such as Retire, until a golden was next saved (C1468). A
    manifest already holding another run's uncommitted change (a Verify in progress) is written
    and not committed: that run's own commit carries both."""
    from modules.config import get_list_data_dir

    repo = os.path.join(get_list_data_dir(list_name), "config_repo")
    out = {"ok": True, "changed": [], "commit": "", "error": ""}
    if not os.path.isdir(repo):
        return out                                    # nothing committed yet
    with _lock_for(repo):
        before = load(repo)["devices"]
        for dev in devices or []:
            name = dev.get("hostname", "")
            identity, entry = find_by_netbox_id(repo, dev.get("_netbox_id"), before)
            if not (name and entry) or (entry.get("name") == name
                                        and not entry.get("pending_rename")):
                continue
            got = record_pending_rename(repo, identity, name)
            if got.get("changed"):
                out["changed"].append(f"{got['from']} renamed to {name}")
        out["changed"] += [f"{u['name']} is {u['to']}"
                           for u in sync_platforms(repo, list_name)["updated"]]
        if not out["changed"]:
            return out
        from modules.nsot.leased_address import committed_manifest
        from modules.nsot.repo import save_manifest

        was, unread = committed_manifest(repo)
        if unread or (was.get("devices") or {}) != before:
            log.info("manifest: '%s' follows its inventory (%s), left for the commit of the "
                     "run already changing it", list_name, "; ".join(out["changed"]))
            return out
        more = len(out["changed"]) - 1
        kept = save_manifest(
            list_name, f"inventory: {out['changed'][0]}" + (f" and {more} more" if more else ""),
            actor="Mercury", source="inventory")
    out.update(commit=kept.get("commit", ""), ok=bool(kept.get("ok")),
               error=kept.get("error", ""))
    if not kept.get("ok"):
        log.error("manifest: what '%s' took from its inventory was NOT committed: %s",
                  list_name, kept.get("error"))
    return out


def pending_renames(repo: str) -> list:
    """Renames noticed but not yet applied to the repo."""
    out = []
    for identity, entry in load(repo)["devices"].items():
        pending = entry.get("pending_rename")
        if pending:
            out.append({"identity": identity, **pending})
    return out


def clear_pending_rename(repo: str, identity: str, new_name: str,
                         new_golden: str) -> None:
    """Mark a rename as applied to the repo."""
    with _lock_for(repo):
        data = load_for_write(repo)
        entry = data["devices"].get(identity)
        if entry is None:
            return
        entry["name"] = new_name
        entry["golden"] = new_golden
        entry["pending_rename"] = None
        save(repo, data)


# ---------------------------------------------------------------------------
# Resolution — the fallback chain
# ---------------------------------------------------------------------------

def find_by_identity(repo: str, identity: str, devices: dict = None):
    """The entry keyed *identity*, or None. *devices* is the manifest's, already read."""
    return (load(repo)["devices"] if devices is None else devices).get(identity)


def find_by_netbox_id(repo: str, netbox_id, devices: dict = None):
    """``(identity, entry)`` of the device NetBox knows as *netbox_id*, else ``(None, None)``.

    Keyed ``nb:<id>``, or recording the id under another key: a device onboarded before its
    network moved to NetBox keeps its ``uid:``, so looking up the key alone never found it and
    its rename was never noted (C1878). Two entries recording one id answer none: which of them
    is the device is not this lookup's to guess. *devices* is the manifest's, already read."""
    if netbox_id in (None, ""):
        return None, None
    devices = load(repo)["devices"] if devices is None else devices
    key = identity_for(netbox_id)
    if key in devices:
        return key, devices[key]
    found = [(i, e) for i, e in devices.items() if str(e.get("netbox_id") or "") == str(netbox_id)]
    if len(found) > 1:
        log.warning("manifest: %d entries record NetBox device %s (%s): none is taken for it",
                    len(found), netbox_id, ", ".join(i for i, _e in found))
    return found[0] if len(found) == 1 else (None, None)


def find_by_ip(repo: str, mgmt_ip: str, devices: dict = None):
    """Resolve by management IP. Returns ``(identity, entry)`` or ``(None, None)``. *devices*
    is the manifest's, already read."""
    if not mgmt_ip:
        return None, None
    for identity, entry in (load(repo)["devices"] if devices is None else devices).items():
        if entry.get("mgmt_ip") == mgmt_ip:
            return identity, entry
    return None, None


def find_by_name(repo: str, name: str):
    """Resolve by current name, or by a pending rename in either direction.

    While a rename is pending the golden file is still on disk under the old
    name, so both names must resolve or the config would appear to vanish.
    """
    if not name:
        return None, None
    devices, index = _name_index(repo)
    identity = index.get(name.lower())
    if identity is None:
        return None, None
    return identity, copy.deepcopy(devices[identity])


#: C876: each manifest's name index, held while its file's bytes are unchanged (compared
#: whole: a file's times and inode can repeat across two quick saves of one size): ``{path:
#: (bytes, devices, {name lowercased: identity})}``. `find_by_name` re-read and parsed the file
#: and passed over every entry on each call, so a caller asking per device was quadratic
#: (425 ms a pass at 900 devices, measured 2026-10-16); reading the bytes is the small part.
_names_held: dict = {}
_names_lock = threading.Lock()


def _name_index(repo: str) -> tuple:
    """``(devices, {name lowercased: identity})`` of *repo*'s manifest: each entry's current
    name and either name of its pending rename, the first entry in the file's order winning
    a name (as the walk it replaces returned the first that matched)."""
    path = manifest_path(repo)
    try:
        with open(path, "rb") as fh:
            key = fh.read()
    except OSError:
        key = None
    with _names_lock:
        held = _names_held.get(path)
    if key is not None and held is not None and held[0] == key:
        return held[1], held[2]
    devices = _devices_in(path, key)
    index = {}
    for identity, entry in devices.items():
        pending = entry.get("pending_rename") or {}
        for n in (entry.get("name"), pending.get("from"), pending.get("to")):
            if n:
                index.setdefault(n.lower(), identity)
    if key is not None:
        with _names_lock:
            _names_held[path] = (key, devices, index)
    return devices, index


def _devices_in(path: str, raw) -> dict:
    """The devices of the manifest whose bytes are *raw* (None: absent or unreadable), read as
    `load` reads the file: an unreadable one is empty, and said."""
    if raw is None:
        return {}
    try:
        data = json.loads(raw)
    except ValueError as exc:
        log.error("manifest: unreadable at %s (%s) — starting empty", path, exc)
        return {}
    devices = data.get("devices") if isinstance(data, dict) else None
    return devices if isinstance(devices, dict) else {}


def golden_path_for(repo: str, entry: dict) -> str:
    """Absolute path of a device's golden file, honouring a pending rename.

    While a rename is pending the file has not moved yet, so the on-disk path is
    still the one recorded in ``golden``.
    """
    return os.path.join(repo, entry.get("golden", ""))


def references(repo: str, identity: str, list_name: str = "",
               against: str = "HEAD") -> list:
    """Everything that still names this device, with how to clear each.

    **Checked, not assumed.** Each entry is
    ``{"kind", "what", "how_to_clear"}`` and the list is what
    :func:`release` refuses on.

    The order matches the abandon sequence, so an operator reading a refusal
    is reading the steps in the order they must be taken.
    """
    import os

    entry = load(repo)["devices"].get(identity) or {}
    name = entry.get("name", "")
    found = []
    if not name:
        return found

    # ON DISK **OR** AT HEAD. Checking only the working tree was wrong in
    # exactly the way this function exists to prevent: abandon deletes the
    # file and then commits, so a commit that failed left no file and a
    # committed artefact — and `release()` would hand the name back while
    # HEAD still carried the device's intent. Found by the test written for
    # the discarded `git()` return value, which is the defect one layer up.
    for kind, rel in (("intent", os.path.join("host_vars", f"{name}.yml")),
                      ("golden", os.path.join("golden", f"{name}.cfg"))):
        on_disk = os.path.exists(os.path.join(repo, rel))
        at_head = False
        if not on_disk:
            try:
                from modules.nsot import repo as _repo

                # `against="index"` is for a caller that has STAGED the
                # removal and commits it together with the release (retire):
                # the file is gone from the index and still at HEAD, and the
                # release and the removal are one commit.
                if against == "index":
                    rc, _out, _err = _repo.git(
                        repo, "ls-files", "--error-unmatch", "--",
                        rel.replace(os.sep, "/"))
                else:
                    rc, _out, _err = _repo.git(
                        repo, "cat-file", "-e",
                        "HEAD:" + rel.replace(os.sep, "/"))
                at_head = rc == 0
            except Exception:                  # noqa: BLE001
                # A check that could not run has not passed.
                at_head = True
        if on_disk or at_head:
            found.append({
                "kind": kind,
                "what": rel + ("" if on_disk else " (committed at HEAD)"),
                "how_to_clear": "abandon removes it and commits the removal"})

    if list_name:
        try:
            from modules import netbox_guard

            created = netbox_guard.get_created(list_name) or {}
            # A retired device's entry is never matched by name (C1342): it is not this one.
            hits = [e for e in netbox_guard.live_created(created.get("dcim/devices", []))
                    if (e.get("name") or "").lower() == name.lower()]
            if hits:
                found.append({
                    "kind": "netbox",
                    "what": f"dcim/devices id {hits[0].get('id')}",
                    "how_to_clear": "abandon runs the provenance-based "
                                    "removal for this device"})
        except Exception as exc:               # noqa: BLE001
            # A check that could not run has not passed -- the same rule the
            # plan applies to its collision checks.
            found.append({"kind": "netbox", "what": "could not be checked",
                          "how_to_clear": f"resolve first: {exc}"})

    mgmt_ip = entry.get("mgmt_ip", "")
    if mgmt_ip:
        try:
            from modules import credentials

            if credentials.has_device_override(mgmt_ip):
                found.append({
                    "kind": "credential", "what": f"device override {mgmt_ip}",
                    "how_to_clear": "abandon clears it"})
        except Exception as exc:               # noqa: BLE001
            found.append({"kind": "credential", "what": "could not be checked",
                          "how_to_clear": f"resolve first: {exc}"})

    return found


def release(repo: str, identity: str, list_name: str = "",
            actor: str = "", against: str = "HEAD",
            retained: tuple = ()) -> dict:
    """Give a device name back. **Refuses while anything still names it.**

    A name that can be taken and never given back means one typo permanently
    consumes a hostname: `_name_in_manifest` then blocks the wizard from
    re-onboarding it, and nothing anywhere removes the entry. That turned a
    failed onboarding from annoying into unrecoverable.

    **It refuses rather than warning.** "You must clear these first" is
    actionable; "released, and by the way three things still reference it"
    is a note nobody reads, and it would leave the hostname free while a
    commit and a NetBox object still named the old device -- a wrong thing
    wearing a working result.

    So the refusal is the CHECK THAT ABANDON WORKED, not an obstacle to
    routine use: `abandon_onboarding()` removes the artefacts and then calls
    this, and a refusal here means the sequence did not finish.

    Returns ``{"ok", "released", "references", "error"}``.
    """
    entry = load(repo)["devices"].get(identity)
    if entry is None:
        return {"ok": False, "error": f"no device with identity '{identity}'",
                "references": []}

    # *retained* names reference KINDS the caller deliberately keeps and
    # states it keeps -- retire keeps NetBox, because NetBox records what
    # exists, not what NMAS manages. Only "netbox" may be retained: an
    # intent file, a golden or a credential left behind is a half-retirement.
    if set(retained) - {"netbox"}:
        return {"ok": False, "released": "", "references": [],
                "error": f"only 'netbox' may be retained, not {sorted(set(retained) - {'netbox'})}"}
    blocking = [r for r in references(repo, identity, list_name, against=against)
                if r["kind"] not in retained]
    if blocking:
        return {"ok": False, "released": "", "references": blocking,
                "error": ("%s still referenced by %d artefact(s): %s"
                          % (entry.get("name", identity), len(blocking),
                             ", ".join(f"{r['kind']} ({r['what']})"
                                       for r in blocking)))}

    with _lock_for(repo):
        data = load_for_write(repo)
        removed = data["devices"].pop(identity, None)
        if removed is None:
            return {"ok": False, "error": "released by another caller",
                    "references": []}
        save(repo, data)

    log.info("manifest: released identity %s (%s) by %s",
             identity, removed.get("name", ""), actor or "unknown")
    return {"ok": True, "released": removed.get("name", ""),
            "identity": identity, "references": []}


def mark_verified(repo: str, identity: str, actor: str = "") -> dict:
    """The exit from pending: the tool has reached this device.

    **A state with no exit is a name with no release.** Pending was added
    only once this existed, because a flag an operator cannot clear is the
    trap that was just removed from the identity map wearing a new name.

    Written once. A device that has been reached stays reached; if it later
    stops answering that is drift or an outage, which the drift checker and
    the ping worker already report. Re-stamping it here would turn a
    provenance record into a liveness one and put a diff in the manifest on
    every poll.
    """
    with _lock_for(repo):
        data = load_for_write(repo)
        entry = data["devices"].get(identity)
        if entry is None:
            return {"ok": False, "error": f"no device with identity '{identity}'"}
        if entry.get("verified_at"):
            return {"ok": True, "already": True,
                    "verified_at": entry["verified_at"]}
        entry["verified_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        save(repo, data)
    log.info("manifest: %s verified by %s", identity, actor or "unknown")
    return {"ok": True, "already": False, "verified_at": entry["verified_at"]}


def _age_seconds(stamp: str) -> int:
    if not stamp:
        return 0
    try:
        parsed = time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError):
        return 0
    return max(0, int(time.time() - calendar.timegm(parsed)))


def _credential_findable(entry: dict) -> bool:
    """Is the staged credential under the key `resolve()` will look up?

    The override is keyed on the management address. For a DHCP device that is
    the **reserved** address, which is what `bind_credentials_step` now uses —
    a device staged before that correction has its credential under the empty
    string, and no lookup will ever find it.

    Never raises: an unreadable credential store answers **True**, because
    flagging every pending device as broken when the store cannot be read
    would be a worse lie than the one this is here to catch.
    """
    key = entry.get("mgmt_ip") or entry.get("reserved_address") or ""
    if not key:
        return False
    try:
        from modules import credentials

        return bool(credentials.has_device_override(key))
    except Exception:                          # noqa: BLE001
        return True


def pending_devices(repo: str) -> list:
    """Devices onboarded and never reached, **with their age and state**.

    The wrong-and-looks-right state for a pending flag is *pending for ever
    and nobody notices*, so a count is not enough and neither is a list: the
    caller gets `age_seconds` and a `state` of ``in_flight`` /
    ``overdue`` / ``stale``, and the banner is required to distinguish them.
    A row that has sat for a week must not look like one added a minute ago.
    """
    out = []
    for identity, entry in (load(repo)["devices"] or {}).items():
        if not entry.get("onboarded_at") or entry.get("verified_at"):
            continue
        age = _age_seconds(entry["onboarded_at"])
        if age >= PENDING_STALE_SECONDS:
            state = "stale"
        elif age >= PENDING_OVERDUE_SECONDS:
            state = "overdue"
        else:
            state = "in_flight"
        # WHERE THE ADDRESS COMES FROM, and what is expected if it has not
        # arrived. An empty `mgmt_ip` is honest and useless: a reader cannot
        # tell a device with no address from one whose address is simply not
        # known YET, and for a DHCP device the second is the normal state
        # until it boots. The manifest carries no reservation, so the row
        # says what was RESERVED rather than claiming an address.
        out.append({"identity": identity, "name": entry.get("name", ""),
                    "mgmt_ip": entry.get("mgmt_ip", ""),
                    "address_source": entry.get("address_source", "static"),
                    "mgmt_mac": entry.get("mgmt_mac", ""),
                    "reserved_address": entry.get("reserved_address", ""),
                    "onboarded_at": entry["onboarded_at"],
                    # What its Create confirmed (C1297), ``{}`` for a device created
                    # before Mercury kept it.
                    "created": dict(entry.get("created") or {}),
                    "age_seconds": age, "state": state,
                    # CAN THE STAGED CREDENTIAL BE FOUND?
                    #
                    # The override is keyed on the address `resolve()` will
                    # look under, and a device staged before that key was
                    # corrected for DHCP has its credential under the empty
                    # string -- unreachable, unrecoverable, and previously
                    # with no signal at all. **A device in an unrecoverable
                    # state and nothing saying so is the pending-forever shape
                    # the banner exists to prevent**, so the row carries it and
                    # the banner says "re-create" rather than the operator
                    # discovering it at Verify.
                    "credential_findable": _credential_findable(entry)})
    return sorted(out, key=lambda r: -r["age_seconds"])
