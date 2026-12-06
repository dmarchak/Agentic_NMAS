"""Restore intent: a device's running configuration replaced by the file its committed intent
renders (docs/RESTORE_OR_KEEP_DESIGN.md, item 2; board restore-or-keep E, signed off
2026-12-06). The one exception to merge-only (CLAUDE.md, "Merge-only; a removal is Mode B").

**This module is the preview, slice 1: it sends nothing that changes the device.** It reads
the device on one session (`read_device`: the running configuration through `config_read.read`,
``show file systems`` for the default file system and its free bytes, ``show archive`` for
whether the device can roll a replace back on its own timer), and judges (`judge`):

- the file: `intent_match.intended_config`, THE render of committed intent (its secrets
  hydrated, in memory only); refused when there is no committed intent, when it is only
  onboarding's bootstrap, or when it does not render;
- a masked value in the file (`render_artifact.contains_mask`, the deploy's own refusal words);
- an account the file would change or remove: the deploy's `assert_credentials_unchanged` for
  a change, and here a removal, since a replace removes what the file lacks (CLAUDE.md, "A
  deploy or restore may add an account, never change one");
- the management path missing from the file: each interface `removal.management_path` reads
  as the one Mercury reaches the device on in running is in the file with the same address,
  and the file has a ``line vty`` section and the account Mercury signs in with;
- the transfer: the device fetches the file from Mercury by TFTP, IPv4 only (C1245), so a
  device Mercury manages over IPv6 is refused by name;
- the device's default file system, with room for the file and the rollback file;
- the archive: with one, the replace runs on the device's own timer; without one, no timer
  rolls it back on its own, which the preview says (measured 2026-12-06: IOS-XE refuses
  ``time`` without an archive);
- observe-only and another operation holding the device, as Reload judges them.

The difference is `intent_match.intent_match`'s, the deploy plan's own comparison, with its
classes (`differs.classify`) and the lines its image prints by default named as left out
(`platform_defaults.printed`): those are not in the file and are printed again after it.

The confirm binds the file's hash, the running read's hash and intent's version (`fingerprint`);
a moved part is named by `BOUND_WORDS`. The apply (slice 2) and the route and screen (slice 3)
are not built yet.
"""

import hashlib
import ipaddress
import json
import logging
import os
import re

log = logging.getLogger(__name__)

KIND = "restore intent"
#: The file names on the device's file system, each keyed by the fingerprint (board E).
INTENT_FILE = "mercury-intent-{key}.cfg"
BEFORE_FILE = "mercury-before-{key}.cfg"
#: The reads, each a whole command on the read-only allowlist.
READS = ("show file systems", "show archive")
_READ = dict(read_timeout=60, strip_prompt=True, strip_command=True)

_FS = re.compile(r"^\*.*?\s(\S+:)(?=\s|$)", re.M)
#: ``show file systems``' line marked ``*``: its size and free bytes, then its name.
_FS_FREE = re.compile(r"^\*\s+(\d+)\s+(\d+)\s", re.M)
#: ``show archive``'s answers, measured 2026-11-29 (read-only, C4368): the IOS-XE router's
#: "Archive feature not enabled"; the vIOS-L2 switch's "The next archive file will be named …".
_ARCHIVE_OFF = re.compile(r"archive feature not enabled", re.I)
_ARCHIVE_ON = re.compile(r"next archive file will be named", re.I)

#: Each part the confirm binds, in words, for the refusal naming what moved.
BOUND_WORDS = {"file": "the file its intent renders", "running": "what it runs",
               "intent": "its committed intent"}


def file_system(text: str) -> str:
    """The default file system from ``show file systems`` (the line marked ``*``), or ""."""
    m = _FS.search(text or "")
    return m.group(1) if m else ""


def bytes_free(text: str):
    """The default file system's free bytes from ``show file systems``, or None."""
    m = _FS_FREE.search(text or "")
    return int(m.group(2)) if m else None


def archive_state(text: str) -> str:
    """``on``, ``off`` or ``unknown`` from ``show archive``'s answer: an answer neither measured
    form names is unknown, never off."""
    if _ARCHIVE_OFF.search(text or ""):
        return "off"
    if _ARCHIVE_ON.search(text or ""):
        return "on"
    return "unknown"


def _repo(list_name: str) -> str:
    from modules.config import get_list_data_dir
    return os.path.join(get_list_data_dir(list_name), "config_repo")


def _device(list_name: str, host: str):
    from modules.nsot.restore import _devices_of
    return next((d for d in _devices_of(list_name) if d.get("hostname") == host), None)


def read_device(device: dict) -> dict:
    """ONE session: the running configuration (`config_read.read`), then each of `READS`.
    ``{"running", "file_systems", "archive"}``. Reads only, so it takes no hold."""
    from modules import config_read
    from modules.connection import with_temp_connection

    def read(conn):
        out = {"running": config_read.read(conn, device.get("hostname", ""))}
        out["file_systems"] = conn.send_command("show file systems", **_READ) or ""
        out["archive"] = conn.send_command("show archive", **_READ) or ""
        return out

    return with_temp_connection(device, read)


def _h(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def _gate(key: str, name: str, state: str, detail: str) -> dict:
    return {"key": key, "name": name, "state": state, "detail": detail}


def _accounts_gate(host: str, text: str, running: str) -> dict:
    """No account the device holds is changed or removed by the file (the deploy's own
    comparison for a change, `deploy.assert_credentials_unchanged`; a removal here, since a
    replace removes what the file lacks). Names the account and the form, never a value."""
    from types import SimpleNamespace

    from modules.nsot.deploy import assert_credentials_unchanged
    from modules.nsot.render_artifact import CredentialWouldChange, credential_lines

    held = credential_lines(running)
    problems = []
    try:
        assert_credentials_unchanged(
            text, SimpleNamespace(capture_credentials=held, device=host), operation="restore")
    except CredentialWouldChange as exc:
        problems.append(str(exc))
    gone = sorted(set(held) - set(credential_lines(text)))
    if gone:
        problems.append(f"the file lacks {len(gone)} account(s) {host} holds, so the replace "
                        f"would remove them: {', '.join(gone)}. A restore may add an account, "
                        "never change or remove one; rotate or remove an account through its "
                        "own path")
    if problems:
        return _gate("accounts", "No account changes", "fail", "; ".join(problems))
    return _gate("accounts", "No account changes", "pass",
                 f"each of the {len(held)} account(s) {host} holds is in the file, unchanged")


def _path_gate(host: str, text: str, running: str, mgmt_ip: str, username: str) -> dict:
    """The management path is in the file: each interface running holds Mercury's address on
    (`removal.management_path`) is in the file with the same address, a ``line vty`` section,
    and the account Mercury signs in with. Running naming none is refused: an unreadable path
    neither passes nor fails."""
    from modules.nsot.removal import _chains, management_path
    from modules.nsot.render_artifact import credential_lines

    name = "The management path is in the file"
    have = management_path(_chains(running), mgmt_ip)
    if not have:
        return _gate("path", name, "fail", (
            f"no interface in {host}'s running configuration holds its management address "
            f"{mgmt_ip or '(none in the inventory)'} or takes one by DHCP, so whether the file "
            "keeps the path Mercury reaches it on cannot be judged"))
    got = management_path(_chains(text), mgmt_ip)
    problems = [f"{header} holds {how} in running and "
                + (f"{got[header]} in the file" if header in got else "not in the file")
                for header, how in sorted(have.items()) if got.get(header) != how]
    if not re.search(r"^line vty ", text or "", re.M):
        problems.append("the file has no `line vty` section, and running's is how Mercury "
                        "signs in")
    if username and f"username:{username}" not in credential_lines(text):
        problems.append(f"the file has no `username {username}` line, the account Mercury "
                        "signs in with")
    if problems:
        return _gate("path", name, "fail", "; ".join(problems))
    shown = ", ".join(f"{h.removeprefix('interface ')} with {how}" for h, how in sorted(have.items()))
    return _gate("path", name, "pass",
                 f"{shown}, `line vty`, and the account Mercury signs in with")


def _transfer_gate(host: str, mgmt_ip: str) -> dict:
    """The device fetches the file from Mercury by TFTP, IPv4 only (C1245)."""
    name = "The file can reach it"
    try:
        family = ipaddress.ip_address((mgmt_ip or "").split("/")[0]).version
    except ValueError:
        return _gate("transfer", name, "fail", (
            f"{host}'s management address {mgmt_ip!r} is not an address, so the TFTP fetch "
            "the restore uses has no family to judge"))
    if family == 6:
        return _gate("transfer", name, "fail", (
            f"{host} is managed over IPv6 ({mgmt_ip}), and the device fetches the file by "
            "TFTP from Mercury over IPv4 only (C1245): Restore intent cannot serve a device "
            "managed over IPv6 yet"))
    return _gate("transfer", name, "pass", (
        f"{host} fetches the file from Mercury by TFTP over IPv4, served to {mgmt_ip} alone "
        "while the restore holds it"))


def _storage_gate(host: str, reads: dict, size: int, running: str) -> dict:
    """The default file system, with room for the file and the rollback file."""
    name = "Room on its file system"
    fs = file_system(reads.get("file_systems"))
    if not fs:
        return _gate("storage", name, "fail", (
            f"`show file systems` on {host} names no default file system (no line marked "
            "`*`), so there is nowhere to put the file"))
    free = bytes_free(reads.get("file_systems"))
    need = size + len((running or "").encode("utf-8"))
    if free is None:
        return _gate("storage", name, "fail", (
            f"`show file systems` on {host} gives no free bytes for {fs}, so whether the "
            f"file and the rollback file ({need} bytes) fit is not known"))
    if free < need:
        return _gate("storage", name, "fail", (
            f"{fs} has {free} bytes free and the file and the rollback file need {need}"))
    return _gate("storage", name, "pass",
                 f"{fs} has {free} bytes free; the file and the rollback file need {need}")


def _archive_gate(host: str, reads: dict) -> dict:
    """Whether the device can roll a replace back on its own timer."""
    state = archive_state(reads.get("archive"))
    name = "Its own timer"
    if state == "on":
        return _gate("archive", name, "pass", (
            f"{host} has an archive, so the replace runs with its own timer: if the session "
            "is lost, the device rolls itself back"))
    if state == "off":
        return _gate("archive", name, "ack", (
            f"{host} has no archive, so no timer rolls the replace back on its own: if the "
            "replace cut the path, the repair route is the way back. Your reason is recorded "
            "as acknowledging it"))
    return _gate("archive", name, "fail", (
        f"`show archive` on {host} answered neither 'Archive feature not enabled' nor a next "
        "archive file, so whether it can roll back on its own timer is not known"))


def printed_left_out(running: str, platform: str) -> list:
    """The lines *running* holds that its image prints by default (`platform_defaults.printed`):
    not in the file, printed again after it, never a difference."""
    from modules.nsot import platform_defaults
    from modules.nsot.removal import _chains

    return [line.strip() for line, chain in _chains(running)
            if platform_defaults.printed(" > ".join(chain), line, platform)]


def _difference(repo: str, list_name: str, host: str, running: str, platform: str,
                text: str) -> dict:
    """What the replace changes, as the deploy plan compares (`intent_match`), masked, with its
    classes and the printed defaults left out."""
    from modules.nsot.intent_match import intent_match

    got = intent_match(repo, list_name, host, running, platform)
    left = printed_left_out(running, platform)
    return {"state": got["state"], "adds": got["adds"], "removes": got["removes"],
            "reordered": got["reordered"], "lines": got["lines"], "classes": got["classes"],
            "why": got["why"], "printed_left_out": len(left),
            "file_lines": len((text or "").splitlines())}


def fingerprint(text: str, running: str, intent_base: str) -> str:
    """What the confirm binds: the file, what the device runs, and intent's version."""
    shown = json.dumps({"file": _h(text), "running": _h(running), "intent": intent_base or ""},
                       sort_keys=True)
    return hashlib.sha256(shown.encode("utf-8")).hexdigest()[:16]


def _bound(text: str, running: str, intent_base: str) -> dict:
    return {"file": _h(text)[:12], "running": _h(running)[:12],
            "intent": (intent_base or "")[:12]}


def moved(bound: dict, now: dict) -> list:
    """Each part of *bound* that differs in *now*, in words with both values."""
    return [f"{BOUND_WORDS[k]} ({bound.get(k) or 'none'} at the preview, {now.get(k) or 'none'} "
            "now)" for k in BOUND_WORDS if bound.get(k) != now.get(k)]


def _refused(host: str, why: str) -> dict:
    return {"ok": False, "host": host, "error": f"Not restored: {why}. Nothing was sent."}


def judge(list_name: str, host: str, device: dict, reads: dict, *, holding: bool = False) -> dict:
    """The preview from *reads*: the file, the difference, the gates, the steps and the
    fingerprint; or a refusal (``{"ok": False, "error"}``) when there is no file to judge.
    *holding*: the apply judging under its own hold. Writes nothing."""
    from modules import redact
    from modules.inventory import management
    from modules.nsot import device_ops, intent_edit
    from modules.nsot.intent_match import first_boot, first_boot_words, intended_config
    from modules.nsot.render_artifact import contains_mask, refusal_words

    repo = _repo(list_name)
    platform = device.get("platform") or ""
    running = reads.get("running") or ""
    if first_boot(repo, host):
        return _refused(host, first_boot_words(host))
    rendered = intended_config(repo, list_name, host, platform)
    text = rendered.get("text")
    if not text:
        return _refused(host, f"{host} has no file to restore: {rendered.get('why')}")
    opened = intent_edit.open_doc(list_name, host)
    base = opened.get("base") or "" if opened.get("ok") else ""
    gates = []
    observe = management.hold_refusal(list_name, host, KIND)
    gates.append(_gate("management", "Mercury may change it", "fail" if observe else "pass",
                       observe.removeprefix("REFUSED: ").removesuffix(" Nothing was sent.")
                       if observe else "it is not marked observe-only in NetBox"))
    if contains_mask(text):
        gates.append(_gate("mask", "The file is whole", "fail",
                           refusal_words(text, "restore intent")))
    else:
        gates.append(_gate("mask", "The file is whole", "pass", (
            f"it renders from {host}'s committed intent"
            + (f" (document {base[:7]})" if base else "") + " by its template, with no value "
            "masked or missing")))
    mgmt_ip = str(device.get("ip") or "")
    gates.append(_path_gate(host, text, running, mgmt_ip, str(device.get("username") or "")))
    gates.append(_accounts_gate(host, text, running))
    gates.append(_transfer_gate(host, mgmt_ip))
    gates.append(_storage_gate(host, reads, len(text.encode("utf-8")), running))
    gates.append(_archive_gate(host, reads))
    busy = "" if holding else device_ops.busy_text(list_name, host)
    gates.append(_gate("busy", "No other operation holds it", "fail" if busy else "at_apply",
                       busy or "checked again when the restore takes the device"))
    key = fingerprint(text, running, base)
    fs = file_system(reads.get("file_systems")) or "<fs>:"
    intent_file, before_file = INTENT_FILE.format(key=key), BEFORE_FILE.format(key=key)
    difference = _difference(repo, list_name, host, running, platform, text)
    return {"ok": True, "host": host, "list": list_name, "platform": platform,
            "gates": gates, "failing": [g for g in gates if g["state"] == "fail"],
            "at_intent": difference["state"] == "match", "difference": difference,
            "file": redact.redact_text(text), "file_name": f"{fs}{intent_file}",
            "timed": archive_state(reads.get("archive")) == "on",
            "steps": steps(fs, intent_file, before_file),
            "fingerprint": key, "bound": _bound(text, running, base)}


def steps(fs: str, intent_file: str, before_file: str) -> list:
    """Every step in order, each device command exact (board E's "In order")."""
    return [
        "Hold the device; read its running configuration again and compare it with this "
        "preview's; if it moved, stop with nothing sent.",
        f"copy running-config {fs}{before_file}: the rollback file, read back by dir.",
        f"copy tftp://<Mercury>/{intent_file} {fs}: the device fetches the file, served to its "
        "address alone while it is held; its size checked.",
        f"configure replace {fs}{intent_file} list force: what it lists as removed and added "
        "is compared with this preview.",
        "Read it again on a new session, its host key compared, and compare it with its "
        "intent: at intent, or roll back.",
        f"To roll back: configure replace {fs}{before_file} list force, then say what it "
        "achieved.",
        "Record: the receipt, a new saved config, and both files removed from the device.",
    ]


def plan(list_name: str, host: str) -> dict:
    """The preview: read the device, judge. Sends nothing that changes the device."""
    device = _device(list_name, host)
    if device is None:
        return _refused(host, f"{host} is not in {list_name}'s inventory")
    try:
        reads = read_device(device)
    except Exception as exc:                          # noqa: BLE001 (said on the card)
        return _refused(host, f"{host} could not be read: {type(exc).__name__}: {exc}")
    return judge(list_name, host, device, reads)
