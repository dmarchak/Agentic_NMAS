"""Creating and deleting a network on v2 (board I's pattern; networks live in Settings, the
operator's decision 3 of 2026-10-05). Each is a preview, a confirm bound to it, and a record in the
installation's settings record, as a verified person.

**Create** (`CREATE_STEPS`): the name is checked as the folder it derives (`device.list_name_refusal`:
a name whose folder another network uses, or that exists on disk unregistered, is refused, C639),
then the network is registered with an empty inventory on this host, inheriting every group of
settings from Default; its own settings page offers the rest.

**Delete** (`DELETE_STEPS`): the preview counts what the network holds (devices, committed goldens,
commits, its remote) and says where the data goes; the confirm takes the network's name typed and
the preview's fingerprint. Its folder is MOVED to ``lists_removed/<folder>-<UTC>``, never erased,
inside its repository lock, refused while any of its devices is held or its drift run is in
progress (R38), and while Mercury's record says it created NetBox objects for it, or that record
cannot be read (C155, carried over from today's delete route when it left at 7.8): NetBox is never
touched, and a network gone would leave those objects out of Remove's reach. Default, the base
layer, is never deleted. Its record names the folder the data went to.

**Deleted stays deleted** (C1029, C1074): `is_deleted` is the one answer to "was this network
deleted, and is it not one now" (unregistered, its folder moved aside), and `deletion` is what
its page says (when, by whom, where the data is). `listref.exists` and the folder accessor
(`config.get_list_data_dir`) ask it, so a folder something leaves at a deleted network's path
neither makes it a network again nor is made by the accessor.
"""

import hashlib
import json
import logging
import os

log = logging.getLogger(__name__)

CREATE_STEPS = ("check", "create", "record")
DELETE_STEPS = ("check", "move", "unregister", "record")


class Refused(ValueError):
    """Nothing was done; the message names what was compared."""


def _fp(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def create_preview(name: str) -> dict:
    """``{"name", "folder", "refused", "fingerprint"}``: what Create would make; writes nothing."""
    from modules import device
    from modules.config import list_slug

    name = (name or "").strip()
    why = device.list_name_refusal(name)
    return {"name": name, "folder": f"lists/{list_slug(name)}" if name else "",
            "refused": why, "fingerprint": _fp(["create", name, why])}


def create(name: str, fingerprint: str, actor: str, verified: str) -> dict:
    """Create the network as previewed. Raises `Refused` naming what moved or why not."""
    from modules import device
    from modules import installation_settings as IS

    pv = create_preview(name)                                                 # check
    if pv["refused"]:
        raise Refused(pv["refused"])
    if fingerprint != pv["fingerprint"]:
        raise Refused(f"the preview is out of date (preview {fingerprint}, now "
                      f"{pv['fingerprint']}): preview again")
    ok, msg = device.create_device_list(pv["name"], actor=actor)              # create
    if not ok:
        raise Refused(msg)
    entry = IS._record({"kind": "network_create", "actor": actor, "actor_verified": verified,
                        "fields": [pv["name"]]})                              # record
    return dict(entry, ok=True, name=pv["name"], folder=pv["folder"])


def make_current(name: str, actor: str, verified: str) -> dict:
    """Make the network *name* the installation's current one (`device.set_installation_list`),
    recorded in the installation's settings record when it moved (C2521: the laptop kit's
    `init`, so Mercury opens on its network; C2559: the picker on an installation with no
    verified person, `network_choice.choose_for_request`), while a verified person's choice
    stays their own. Raises `Refused` naming the network when it is not registered."""
    from modules import device
    from modules import installation_settings as IS

    before = device.get_current_device_list()[0]
    changed, msg = device.set_installation_list((name or "").strip())
    if not changed and before != (name or "").strip():
        raise Refused(msg)
    if not changed:
        return {"ok": True, "changed": False, "name": before, "message": msg}
    entry = IS._record({"kind": "network_current", "actor": actor, "actor_verified": verified,
                        "fields": [name.strip()],
                        "changes": [{"key": "current_list", "label": "Current network",
                                     "kind": "text", "old": before, "new": name.strip()}]})
    return dict(entry, ok=True, changed=True, name=name.strip(), message=msg)


def _git_count(repo_dir: str, *args) -> int:
    from modules.nsot.repo import run_git

    from modules.nsot.repo import has_repository
    if not has_repository(repo_dir):
        return 0
    out = run_git(repo_dir, *args, timeout=60)
    if out.returncode != 0:
        return 0
    lines = [l for l in out.stdout.splitlines() if l.strip()]
    return int(lines[0]) if args[:1] == ("rev-list",) and lines else len(lines)


def delete_preview(name: str) -> dict:
    """What deleting *name* would remove from every page, and where its data would go; writes
    nothing. ``{"name", "devices", "goldens", "commits", "remote", "busy", "refused",
    "dependents", "kept", "goes_to", "fingerprint"}``; *kept*, what stays in NetBox by design
    (`KEPT_IN_NETBOX`, C2438), counted in words."""
    from modules import device
    from modules import list_settings as L
    from modules.config import list_data_path
    from modules.nsot import listref
    from modules.nsot import remote as R

    name = (name or "").strip()
    if not listref.exists(name):
        raise Refused(f"there is no network {name!r}")
    if L.is_default(name):
        return {"name": name, "refused": "Default is the base layer every inheriting network "
                "takes its settings from: it is never deleted", "fingerprint": ""}
    folder = list_data_path(name)
    csv_path = os.path.join(folder, "devices.csv")
    devices = len(device.load_saved_devices(csv_path)) if os.path.exists(csv_path) else 0
    repo = os.path.join(folder, "config_repo")
    goldens = _git_count(repo, "ls-tree", "--name-only", "HEAD", "golden/")
    commits = _git_count(repo, "rev-list", "--count", "HEAD")
    config, unreadable = R.config_or_refusal(name)
    remote = (f"{config.get('owner')}/{config.get('repo')}" if config else
              ("its remote record cannot be read" if unreadable else ""))
    busy = device._list_busy(name)
    # C645: a NetBox network whose devices take their logins from this one loses them with it
    # (today's delete warned through /inventory/dependents; v2's said nothing).
    from modules.inventory.source_config import lists_depending_on
    dependents = lists_depending_on(name)
    held = "" if busy else _netbox_held(name)
    out = {"name": name, "devices": devices, "goldens": goldens, "commits": commits,
           "remote": remote, "busy": busy, "refused": busy or held,
           # C1233: a delete held for its NetBox objects links to where they are removed.
           "netbox_held": bool(held),
           "dependents": dependents, "kept": _kept_words(name),
           "goes_to": f"lists_removed/{os.path.basename(folder)}-<the time of the delete>"}
    out["fingerprint"] = _fp(["delete", name, devices, goldens, commits, remote, bool(busy),
                              dependents, out["kept"]])
    return out


#: What Mercury records creating in NetBox and never removes, by design, as (one, many) words:
#: kept in NetBox when its network is deleted, so it never holds the delete, and the preview
#: says it stays (C2438). A journal entry is its device's record of what self-healing did
#: (`modules/heal/journal.py`, "Never deleted": no remover walks ``extras/``,
#: `netbox_client._REMOVAL_ORDER`), so forgetting it puts nothing out of Remove's reach.
KEPT_IN_NETBOX = {"extras/journal-entries": ("journal entry", "journal entries")}


def _kept_words(name: str) -> str:
    """What *name*'s created-object record holds of `KEPT_IN_NETBOX`, counted in words
    ("3 journal entries"), or "". A record that cannot be read says nothing here:
    `_netbox_held` refuses the delete for it."""
    from modules import netbox_guard

    held, why = netbox_guard.recorded_objects(name)
    if why:
        return ""
    counts = {}
    for ep, _oid, _label in held:
        if ep in KEPT_IN_NETBOX:
            counts[ep] = counts.get(ep, 0) + 1
    return ", ".join(f"{n} {KEPT_IN_NETBOX[ep][0 if n == 1 else 1]}"
                     for ep, n in sorted(counts.items()))


def _netbox_held(name: str) -> str:
    """Why *name* cannot be deleted for what Mercury recorded creating in NetBox for it, or "".

    C155, carried over from today's DELETE /device_lists/<name> when it left at 7.8 (2026-10-17,
    P7-26; v2's delete had no such guard): deleting a network never deletes NetBox objects, and
    forgetting them would leave them out of every Remove's reach, the network gone. So a network
    whose created-object record holds anything is refused, naming what; a record that cannot be
    read is refused too, never read as holding nothing."""
    from modules import netbox_guard

    held, why = netbox_guard.recorded_objects(name)
    if why:
        return (f"{why}, so whether {name} still owns NetBox objects is unknown; delete it once "
                "the record can be read")
    # C2438: what Mercury never removes stays in NetBox and holds nothing (`KEPT_IN_NETBOX`).
    held = [h for h in held if h[0] not in KEPT_IN_NETBOX]
    if not held:
        return ""
    from modules.netbox_cascade import CASCADES

    named = ", ".join(f"{ep}/{oid} {label}".strip() for ep, oid, label in held[:8])
    more = f" and {len(held) - 8} more" if len(held) > 8 else ""
    objects = f"{len(held)} NetBox object{'' if len(held) == 1 else 's'}"
    head = (f"Mercury's record says it created {objects} for {name} ({named}{more}). Deleting a "
            "network never deletes NetBox objects, and forgetting them would leave them out of "
            "Remove's reach")
    stop = ("deletes nothing in NetBox: Mercury forgets the "
            f"{'object' if len(held) == 1 else str(len(held)) + ' objects'} it created for "
            f"{name}, and NetBox keeps every one, with its nmas-managed tag (delete them in "
            "NetBox itself if they should go)")
    # C1191 (W4 step 69): Remove is offered only when what NetBox takes with every delete is
    # established (C1097, `netbox_cascade`); a type with no measured cascade withholds it, so
    # for such a record Stop tracking is the only way through, and the card says so plainly.
    unmeasured = sorted({ep for ep, _oid, _label in held if ep not in CASCADES})
    if unmeasured:
        return (f"{head}. On this NetBox the way through is Stop tracking: on Source of truth "
                f"› NetBox, {name}'s Remove from NetBox…, then Stop tracking instead…, which "
                f"{stop}. Remove from NetBox… cannot delete them here: what NetBox takes with a "
                f"delete of {', '.join(unmeasured)} has not been measured. Then delete the "
                "network")
    return (f"{head}: remove them first on Source of truth › NetBox ({name}'s Remove from "
            f"NetBox…), or forget them there with Stop tracking instead…, which {stop}; then "
            "delete the network")


def delete(name: str, typed: str, fingerprint: str, actor: str, verified: str) -> dict:
    """Delete the network as previewed: its name typed exactly, the preview's fingerprint."""
    from modules import device
    from modules import installation_settings as IS

    pv = delete_preview(name)                                                 # check
    if pv["refused"]:
        raise Refused(pv["refused"])
    if (typed or "").strip() != pv["name"]:
        raise Refused(f"the name typed was {(typed or '').strip()!r}; to delete it, type "
                      f"{pv['name']!r} exactly")
    if fingerprint != pv["fingerprint"]:
        raise Refused(f"what the network holds changed since the preview (preview {fingerprint}, "
                      f"now {pv['fingerprint']}): preview again")
    from modules import list_settings as L
    from modules.sdn import connections as SC

    try:
        controller_keys = SC.credential_keys_of(pv["name"])   # read before its folder moves
    except L.ListSettingsUnreadable as exc:
        raise Refused(f"its controller connections could not be read, so their credentials "
                      f"could not be cleared with it: {exc}") from None
    ok, msg = device.delete_device_list(pv["name"])                           # move, unregister
    if not ok:
        raise Refused(msg)
    # C1842: its controller connections' credentials go with it, so a new network of its name
    # inherits none (its flow intent moved with its folder).
    cleared = SC.forget_credentials(controller_keys)
    from modules.sdn import detect

    detect.forget(pv["name"])                        # its detections, resolved (C1872)
    from modules import netbox_guard
    from modules.config import list_slug

    netbox_guard.forget_created(pv["name"])          # its entry, empty (the check refused any other)
    from modules import attention_store
    attention_store.forget(pv["name"])               # its kept page (C4065)

    moved = device.removed_folders(list_slug(pv["name"]))
    entry = IS._record({"kind": "network_delete", "actor": actor, "actor_verified": verified,
                        "fields": [pv["name"]],                               # record
                        "folder": _data_relative(moved[-1]) if moved else "",
                        "controller_credentials": cleared})
    return dict(entry, ok=True, name=pv["name"], said=msg)


def _data_relative(path: str) -> str:
    """*path* as the delete's own words name it: relative to the folder holding ``lists/``
    (``lists_removed/<folder>-<UTC>``)."""
    from modules import config

    return os.path.relpath(path, os.path.dirname(config.LISTS_DIR))


def is_deleted(name: str) -> bool:
    """Is *name* a network that was deleted and is not one now: not registered, and its delete
    recorded in the registry's tombstones (`device.deleted_networks`, C1185) or its folder
    moved aside under ``lists_removed/``? Reads the registry and the names of the moved-aside
    folders, nothing else, and creates nothing: the folder accessor asks it
    (`config.get_list_data_dir`), and so does `listref.exists`, so a folder a read or a write
    left at a deleted network's path since (C1074) never brings the network back, even once
    the moved-aside folder is tidied away."""
    from modules import device
    from modules.config import list_slug
    from modules.nsot import listref

    name = str(name or "").strip()
    # The tombstones first, each read raw: the registry's reader makes Default's folder on a
    # fresh install through the accessor that asks this, and a name never deleted (Default's)
    # has none, so the registry's reader is called only for a name that was.
    if not name or not _tombstoned(name, list_slug(name)):
        return False
    registry = listref._registry()
    return not (name in registry or list_slug(name) in registry.values())


def _tombstoned(name: str, slug: str) -> bool:
    """Was a network of *name*, or of the folder *slug*, deleted: its delete recorded in the
    registry (C1185), or its folder moved aside (`device.removed_folders`, deletes before the
    record)? Says nothing about whether one is registered now; creates nothing."""
    from modules import device

    if device.removed_folders(slug):
        return True
    return any(n == name or t.get("slug") == slug
               for n, t in device.deleted_networks().items())


def folder_deleted(folder: str) -> bool:
    """Is *folder* a deleted network's (C1092): absent, directly under ``lists/``, its folder
    moved aside under ``lists_removed/`` or its delete recorded (C1185), and no registered
    network's? `is_deleted` by the folder, for a writer handed a path rather than a name (the
    repository lock). An existing folder is never one, so a live network's every call costs one
    `isdir`; creates nothing."""
    from modules import config
    from modules.nsot import listref

    folder = os.path.abspath(folder)
    if os.path.isdir(folder) or os.path.dirname(folder) != os.path.abspath(config.LISTS_DIR):
        return False
    slug = os.path.basename(folder)
    if not _tombstoned("", slug):
        return False
    registry = listref._registry()
    return slug not in registry.values() and slug not in {config.list_slug(n) for n in registry}


def deletion(name: str) -> dict:
    """``{}``, unless *name* is a network that was DELETED and is not one now (C1029): not
    registered, and its folder moved aside under ``lists_removed/`` or its delete recorded in the
    registry (the delete's own acts, by either interface; C1185). Then ``{"name", "folder",
    "removed", "at", "by", "recorded"}``: *folder* the newest one moved aside for its folder's
    name, relative to the data folder; *removed* where its folder was moved when that folder is
    gone since (tidied away), and *folder* then ``""``; *at* the delete's time (its record's,
    else the registry's tombstone's, else the folder's UTC stamp); *by* who, from the
    installation's settings record (``""`` when the delete recorded none, as today's page's did
    not). Creates nothing."""
    import re

    from modules import device
    from modules import installation_settings as IS
    from modules.config import list_slug

    name = str(name or "").strip()
    if not is_deleted(name):
        return {}
    kept = device.removed_folders(list_slug(name))
    stone = device.deleted_networks().get(name) or next(
        (t for t in device.deleted_networks().values() if t.get("slug") == list_slug(name)), {})
    folder = _data_relative(kept[-1]) if kept else ""
    stamp = re.search(r"-(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z(?:-\d+)?$", folder)
    out = {"name": name, "folder": folder, "by": "", "recorded": False,
           "removed": "" if kept else (stone.get("archive") or ""),
           "at": stone.get("at") or ("{}-{}-{}T{}:{}:{}Z".format(*stamp.groups())
                                     if stamp else ""),
           "at_from": "registry" if stone.get("at") else "folder"}
    got = IS.changes(kinds=("network_delete",))
    for r in got.get("rows") or []:                                       # newest first
        if (r.get("fields") or [""])[0] != name:
            continue
        # The record of THIS delete: it names the folder (since C1029), or, written before it
        # named one, it is the newest delete of this name. Its folder tidied away since, the
        # registry's tombstone names where it went (C1185).
        if r.get("folder") in (None, "", folder or out["removed"]):
            out.update(by=r.get("actor_label") or r.get("actor") or "", recorded=True,
                       at=r.get("at_iso") or out["at"],
                       at_from="record" if r.get("at_iso") else out["at_from"])
        break
    return out
