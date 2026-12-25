"""SSH host keys: kept on first contact, compared on every connection after (C906).

Mercury signed in to whatever answered at a device's address: `connection_params` passed no
host-key option, so Netmiko's default (`AutoAddPolicy`, nothing loaded, nothing kept) took
any key, and the NETCONF push set `hostkey_verify=False`. A device's credential went to
anything on its path.

**The rule.** The first time Mercury meets a device's key it KEEPS it (trust on first use,
recorded with who and when). Every later connection compares the key the device presents
with the one kept, before any credential is sent (paramiko asks the policy after the key
exchange and before authentication), and a different key is REFUSED naming both
fingerprints. A key that legitimately changed (a rebuilt device) is taken in one of two ways,
each recorded: a person's reviewed re-key (`modules/nsot/rekey_op.py`, a card on the device's
page), or a planned-restart window declared BEFORE the change that says the devices it covers
come back with new host keys (`restarts.record_planned(new_host_keys=True)`: a lab redeploy,
whose fresh disks make every key anew). A window accepts one new key per device, and never a
key it was declared after Mercury had already refused. Each key a window takes is in History
with the key it replaced and the window's reason, and once the window has closed ONE summary
("<n> new host keys accepted during '<reason>'") stays on Needs attention until a person
acknowledges it (`close_windows`, written by a reader; the operator, 2026-10-16).

**A device that leaves** (Retire, or an onboarding Abandoned) has its address's key FORGOTTEN
as a recorded step of that operation (`forget`, C940): the key moves into the record's
history with when, who and why, and the next machine to answer at the address is a first
contact. Never while any other device, in any network, has that address: the key is then
still that device's, and the operation says so naming both.

**The store** is ONE file for the installation, ``<data>/ssh_host_keys.json``, keyed by the
address Mercury connects to, the way OpenSSH's `known_hosts` is: what a key proves is who
answers at an address, and the one opener (`connection.open_ssh`) knows the address and not
the network. Onboarding meets a device before it belongs to any network, and one host
reaches one machine at one address, so two networks naming that address name the same
machine; two records of it could disagree. Owner-only (written through `filestore`, mkstemp
0600, replaced atomically), one writer (this module), every read-modify-write under one lock
across processes (`filestore.PathLock`). A store that exists and cannot be read, or that
someone else can write, REFUSES every connection rather than trusting: nothing kept could be
compared, and keeping a key over an unreadable record is how every pin would be lost.

Public keys are not secrets; the record still names no credential, and nothing here logs one.
"""

import base64
import hashlib
import json
import logging
import os
import stat
import time

log = logging.getLogger(__name__)

STORE = "ssh_host_keys.json"
VERSION = 1

#: The Netmiko/paramiko port a device's SSH answers on; NETCONF's is compared with the SAME
#: record (one device, one SSH server identity).
SSH_PORT = 22
NETCONF_PORT = 830

#: How a record came to hold its key.
FIRST_CONTACT = "first contact"
REKEYED = "re-keyed by a person"
WINDOW = "a planned window that expected new host keys"


class HostKeyRefused(RuntimeError):
    """A device answered with a key Mercury does not hold, or the record cannot be compared:
    the connection is closed before anything is sent."""

    def __init__(self, message: str, *, ip: str = "", offered: dict = None,
                 held: dict = None):
        super().__init__(message)
        self.ip = ip
        self.offered = dict(offered or {})
        self.held = dict(held or {})


class HostKeyStoreUnreadable(HostKeyRefused):
    """The record of host keys exists and cannot be read (or is writable by others)."""


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _epoch(text: str) -> float:
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def path() -> str:
    from modules import config
    return os.path.join(config.DATA_DIR, STORE)


# ---------------------------------------------------------------------------
# Fingerprints, as `ssh-keygen -l` prints them
# ---------------------------------------------------------------------------

def fingerprint_of(blob: bytes) -> str:
    """``SHA256:<base64, unpadded>`` of a public key's wire form: `ssh-keygen -l`'s line."""
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")


def md5_of(blob: bytes) -> str:
    """The colon-separated MD5 form, the one ncclient reports for an unknown key."""
    return ":".join(f"{b:02x}" for b in hashlib.md5(blob).digest())


def offered(key) -> dict:
    """``{"type", "fingerprint", "key"}`` for a paramiko key: its type, its SHA256
    fingerprint and its public blob (base64), which NETCONF verifies against."""
    blob = key.asbytes()
    return {"type": key.get_name(), "fingerprint": fingerprint_of(blob),
            "key": base64.b64encode(blob).decode()}


# ---------------------------------------------------------------------------
# The store
# ---------------------------------------------------------------------------

def read() -> dict:
    """``{"version", "keys": {address: record}}``. Absent is EMPTY (no key kept yet); a file
    that cannot be read, is not a host-key record, or that a group or others may write,
    raises `HostKeyStoreUnreadable`, never empty."""
    p = path()
    if not os.path.exists(p):
        return {"version": VERSION, "keys": {}}
    try:
        mode = os.stat(p).st_mode
        if mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise HostKeyStoreUnreadable(
                f"Mercury's record of SSH host keys ({p}) may be written by others (mode "
                f"{stat.S_IMODE(mode):o}, kept 0600), so no key in it can be trusted: nothing "
                "was sent")
        with open(p, encoding="utf-8") as fh:
            doc = json.load(fh)
    except HostKeyStoreUnreadable:
        raise
    except (OSError, ValueError) as exc:
        raise HostKeyStoreUnreadable(
            f"Mercury's record of SSH host keys ({p}) could not be read "
            f"({type(exc).__name__}: {exc}), so no device's key can be compared: nothing was "
            "sent. Repair or restore the file; Mercury never keeps a key over an unreadable "
            "record") from exc
    if not isinstance(doc, dict) or not isinstance(doc.get("keys"), dict):
        raise HostKeyStoreUnreadable(
            f"Mercury's record of SSH host keys ({p}) is not a host-key record (no `keys` "
            "table), so no device's key can be compared: nothing was sent")
    return doc


def _write(doc: dict) -> None:
    from modules.filestore import write_atomic
    doc["version"] = VERSION
    write_atomic(path(), json.dumps(doc, indent=1, sort_keys=True) + "\n")


def _lock():
    from modules.filestore import PathLock
    return PathLock(path)


def held(ip: str):
    """The record kept for *ip*, or None: none kept, or the one kept was forgotten when its
    device left (`forget`; the record then holds only its history). Raises
    `HostKeyStoreUnreadable`."""
    rec = read()["keys"].get(ip)
    return dict(rec) if rec and rec.get("fingerprint") else None


def refused() -> list:
    """Every record whose device last answered with a key Mercury refused, as
    ``[(address, record)]``. Raises `HostKeyStoreUnreadable`."""
    return sorted((ip, dict(rec)) for ip, rec in read()["keys"].items() if rec.get("refused"))


def _announce() -> None:
    """`host_keys`: a key was kept, replaced or refused, so Needs attention reads again."""
    try:
        from modules import invalidation
        invalidation.announce(["host_keys"], "host-keys", True)
    except RuntimeError:
        pass                              # a host script's process: nobody to tell
    except Exception:                     # noqa: BLE001 - a refusal never fails on telling
        log.warning("host_keys: the change could not be announced", exc_info=True)


# ---------------------------------------------------------------------------
# Who met the key, and which device answers at an address
# ---------------------------------------------------------------------------

def who(owner: str, ip: str) -> str:
    """Who and what made this connection: the operation holding the device in this thread
    and its actor, else the verified person of this request (or of the request that started
    this job), else Mercury's own job named by the code that opened the session (*owner*,
    "Mercury: <owner>", C1085), else, in a request no person is verified in, said as no
    verified person; a person is always named with *owner*."""
    owner = owner or "an unnamed caller"
    try:
        from modules.nsot import device_ops
        hold = device_ops.held_by_this_thread(ip)
    except Exception:                     # noqa: BLE001 - attribution never blocks a connect
        hold = None
    if hold:
        return (f"{hold.get('actor') or 'an unnamed actor'} "
                f"({hold.get('operation') or 'an operation'}; {owner})")
    try:
        from modules import identity
        actor = identity.recorded_actor(owner)
        if actor == identity.MERCURY_ACTOR.format(job=owner):
            return actor
        if actor and actor != identity.UNVERIFIED:
            return f"{actor} ({owner})"
    except Exception:                     # noqa: BLE001
        pass
    return f"no verified person ({owner})"


def _networks():
    """Every network in the registry as ``(ref, rows, error)``: its inventory's rows, or why
    they could not be read. Raises when the registry itself cannot be read."""
    from modules.device import get_device_lists, load_saved_devices
    from modules.nsot import listref
    for item in get_device_lists():
        try:
            ref = listref.resolve(item["name"])
            yield ref, load_saved_devices(ref.csv_path), ""
        except Exception as exc:          # noqa: BLE001 - said by the caller that needs it
            yield None, [], f"{item.get('name', '?')}: {type(exc).__name__}: {exc}"


def names_for(ip: str) -> list:
    """``[(network, device)]`` whose inventory names *ip*: read only on a refusal or a
    re-key, never on an ordinary connection."""
    out = []
    try:
        for ref, rows, error in _networks():
            if error:
                continue                  # one unreadable list names fewer
            out += [(ref.name, d.get("hostname", "")) for d in rows
                    if (d.get("ip") or "").strip() == ip and d.get("hostname")]
    except Exception:                     # noqa: BLE001
        log.debug("host_keys: no device named for %s", ip, exc_info=True)
    return out


def label(ip: str) -> str:
    """"r1 (192.0.2.1)", or the address alone when no inventory names it."""
    hosts = sorted({h for _l, h in names_for(ip)})
    return f"{', '.join(hosts)} ({ip})" if hosts else ip


def held_words(rec: dict) -> str:
    """"SHA256:… (ssh-rsa, kept 2026-10-16 by …)"."""
    return (f"{rec.get('fingerprint', '?')} ({rec.get('type', '?')}, kept "
            f"{str(rec.get('kept_at', ''))[:10] or 'at an unrecorded time'} by "
            f"{rec.get('kept_by') or 'an unrecorded caller'})")


#: What a refused device key tells the person to do: the device page's Re-key…. A host that is
#: not a device (a console server, C1560) passes its own (`check`'s *remedy*).
DEVICE_REMEDY = ("If the device was rebuilt or its key generated anew, accept its new key on its page "
                 "(Accept new host key…); otherwise something else answers at its address")


def refusal_words(ip: str, got: dict, rec: dict, remedy: str = "") -> str:
    """The refusal, naming both operands (CLAUDE.md: a refusal names the comparison), and what
    to do: *remedy*, or the device page's re-key."""
    return (f"{label(ip)} answered with SSH host key {got.get('fingerprint')} "
            f"({got.get('type')}) where Mercury holds {held_words(rec)}: nothing was sent. "
            f"{remedy or DEVICE_REMEDY}")


# ---------------------------------------------------------------------------
# The comparison: every SSH session's key, before any credential
# ---------------------------------------------------------------------------

def window_id(p: dict) -> str:
    """One planned window's identity: its list, when it was recorded, and when it opens. An
    internal key (a record's `window.id`, a summary's `window`, an acknowledgement's event),
    never drawn for a person: `window_words` says a window."""
    return f"{p.get('list', '')}|{p.get('recorded_at', '')}|{p.get('from', '')}"


def window_words(w: dict) -> str:
    """A window as a person reads it, by its own times (C1389: the raw id
    "<network>|<recorded>|<from>" read as a start and an end that were equal): "from
    2026-10-19T19:25:29Z until 2026-10-19T20:25:29Z, recorded 2026-10-19T19:25:29Z", with its
    early end when it had one. The instants as recorded, ISO UTC: the screens draw each in the
    viewer's zone through `times` (routes/v2.py, C3290), its date with it when it is not today
    there, so an `until` past midnight names its day."""
    out = (f"from {w.get('from') or 'an unrecorded time'} "
           f"until {w.get('until') or 'an unrecorded time'}")
    if w.get("ended_at"):
        out += f", ended early at {w['ended_at']}"
    if w.get("recorded_at"):
        out += f", recorded {w['recorded_at']}"
    return out


def key_end(p: dict) -> float:
    """When window *p* stops taking new keys: at its early end when it was ended (a person
    ended it, its reload is back, or every device it expected a new key from has answered
    with one: `restarts._with_ends`), with NO slack after it, since Mercury's own clock times
    each key it meets; else its declared end plus the slack in which a restart is still the
    plan's (`restarts.PLANNED_SLACK_SECONDS`)."""
    from modules import restarts
    if p.get("ended_at"):
        return min(restarts._epoch(p["ended_at"]),
                   restarts._epoch(p.get("until", "")) + restarts.PLANNED_SLACK_SECONDS)
    return restarts._epoch(p.get("until", "")) + restarts.PLANNED_SLACK_SECONDS


def takes_keys(p: dict, host: str, lst: str, at: float) -> bool:
    """Whether window *p* takes a new key from *host* of *lst* at *at*: it expects new host
    keys, names the device, was recorded by then, and is open (its start, less a minute, to
    `key_end`)."""
    from modules import restarts
    return (bool(p.get("new_host_keys")) and restarts._names(p, host, lst)
            and _epoch(p.get("recorded_at", "")) <= at
            and restarts._epoch(p.get("from", "")) - 60 <= at <= key_end(p))


def operative_window(planned: list, names: list, at: float):
    """The ONE window that may take a new key for a device named *names* (``[(list,
    device)]``) at *at*, as ``(window, list, device)``, or None: of the windows that take
    keys from it then (`takes_keys`), the MOST RECENTLY RECORDED (a tie in the same second:
    the later line of the record). The operator, 2026-10-19 (C1389): a later declaration for
    a device supersedes an earlier one from its recording on, because the earlier one was
    abandoned and the later one is the operative statement; a lapsed window is never the one
    a later key is credited to."""
    best = None
    for i, p in enumerate(planned):
        for lst, host in names:
            if takes_keys(p, host, lst, at):
                rank = (_epoch(p.get("recorded_at", "")), i)
                if best is None or rank > best[0]:
                    best = (rank, p, lst, host)
                break
    return best[1:] if best else None


def _credit(p: dict, host: str, lst: str) -> dict:
    """The window as a key's record keeps it."""
    out = {"id": window_id(p), "by": p.get("by", ""), "why": p.get("why", ""),
           "from": p.get("from", ""), "until": p.get("until", ""),
           "recorded_at": p.get("recorded_at", ""), "device": host, "list": lst}
    if p.get("ended_at"):
        out["ended_at"] = p["ended_at"]
    return out


def _window_for(ip: str, rec: dict, got: dict, now: float):
    """The planned-restart window that accepts this new key, or None. Only the operative
    window (`operative_window`: the most recently recorded of those open for a device at
    *ip* now that expect new host keys) may, and only when it was not already used by this
    device's record and was recorded BEFORE Mercury first refused this same key (a window
    declared after a refusal is not a review of it: that is the re-key's). A superseded
    window never takes the key instead (C1389)."""
    try:
        from modules import restarts
        planned = restarts.planned_rows()
    except Exception as exc:              # noqa: BLE001 - unreadable plans accept nothing
        log.warning("host_keys: the planned-restart record could not be read (%s); no window "
                    "can accept a new key", exc)
        return None
    refused_at = 0.0
    prior = rec.get("refused") or {}
    if prior.get("fingerprint") == got["fingerprint"]:
        refused_at = _epoch(prior.get("first_at") or prior.get("at") or "")
    return _eligible(operative_window(planned, names_for(ip), now),
                     (rec.get("window") or {}).get("id"), refused_at)


def _eligible(found, used: str, refused_at: float):
    """*found* (`operative_window`'s answer) as the credit a key is kept under, or None when
    that window already took a key for this device (*used*) or was recorded at or after this
    key's first refusal (*refused_at*)."""
    if not found:
        return None
    p, lst, host = found
    if used == window_id(p):
        return None                       # this window already took one new key for it
    if refused_at and _epoch(p.get("recorded_at", "")) >= refused_at:
        return None
    return _credit(p, host, lst)


def _retired(rec: dict, at: float, by: str, why: str) -> dict:
    """An earlier key, kept in the record's history when a new one replaces it."""
    old = {k: rec.get(k) for k in ("type", "fingerprint", "kept_at", "kept_by", "how")}
    # A key kept under a window keeps its window and the key it replaced when it is replaced
    # in turn, so History and the window's summary still name both (the operator, 2026-10-16).
    # A key whose window was corrected keeps each earlier crediting (`recredit`, C1389).
    old.update({k: rec[k] for k in ("window", "replaced", "recredited") if rec.get(k)})
    old.update(replaced_at=_iso(at), replaced_by=by, replaced_why=why)
    return old


def check(ip: str, key, *, owner: str = "", port: int = SSH_PORT, remedy: str = "") -> dict:
    """Compare the key *ip* presents with the one kept, before anything is sent.
    ``{"state": "kept" | "matched" | "window", "record"}``; raises `HostKeyRefused` (a
    different key, nothing sent, the refusal recorded for Needs attention) or
    `HostKeyStoreUnreadable`. *remedy* is what the refusal tells the person to do, for a host
    that is not a device (a console server's, C1560); a device's is its page's Re-key…."""
    got = offered(key)
    with _lock():
        # The time is taken UNDER the lock: a window's summary (`close_windows`) counts its
        # keys under this same lock once the window has closed, so no key can be kept under a
        # window after its summary was written.
        now = time.time()
        doc = read()
        rec = doc["keys"].get(ip)
        if rec is None or not rec.get("fingerprint"):
            # Nothing kept, or the key kept was forgotten when its device left (`forget`,
            # C940): the machine answering now is a first contact, and the record's history
            # (the forgotten key, who forgot it and why) stays with it.
            by = who(owner, ip)
            rec = dict(got, ip=ip, kept_at=_iso(now), kept_by=by, how=FIRST_CONTACT,
                       port=port, history=list((rec or {}).get("history") or []))
            doc["keys"][ip] = rec
            _write(doc)
            log.warning("ssh host key: kept %s's %s %s on first contact, for %s (C906)",
                        ip, got["type"], got["fingerprint"], by)
            state = "kept"
        elif rec.get("fingerprint") == got["fingerprint"] and rec.get("type") == got["type"]:
            if rec.get("refused"):
                rec.pop("refused", None)
                _write(doc)
                log.info("ssh host key: %s answers with the key Mercury holds again; its "
                         "refusal is cleared", ip)
                state = "matched"
            else:
                return {"state": "matched", "record": dict(rec)}
        else:
            window = _window_for(ip, rec, got, now)
            if window:
                by = who(owner, ip)
                new = dict(got, ip=ip, kept_at=_iso(now), kept_by=by, how=WINDOW,
                           port=port, window=window, replaced=rec.get("fingerprint", ""),
                           history=list(rec.get("history") or []) + [_retired(
                               rec, now, by, f"replaced under the planned window declared by "
                                             f"{window['by']}: {window['why']}")])
                prior = rec.get("refused") or {}
                if prior.get("fingerprint") == got["fingerprint"]:
                    # Kept with the key, so a later correction (`recredit`) can apply the
                    # same rule at `kept_at` that this crediting applied (C1389).
                    new["refused_first_at"] = prior.get("first_at") or prior.get("at") or ""
                doc["keys"][ip] = new
                _write(doc)
                log.warning("ssh host key: %s answered with a new key %s (was %s), kept under "
                            "the planned window declared by %s that expected new host keys",
                            ip, got["fingerprint"], rec.get("fingerprint"), window["by"])
                rec, state = new, "window"
            else:
                prior = rec.get("refused") or {}
                same = prior.get("fingerprint") == got["fingerprint"]
                rec["refused"] = {"type": got["type"], "fingerprint": got["fingerprint"],
                                  "at": _iso(now), "by": who(owner, ip), "port": port,
                                  "first_at": prior.get("first_at") if same else _iso(now),
                                  "count": (int(prior.get("count") or 0) + 1) if same else 1}
                _write(doc)
                words = refusal_words(ip, got, rec, remedy)
                log.error("ssh host key refused: %s", words)
                _announce()
                raise HostKeyRefused(words, ip=ip, offered=got, held=rec)
    _announce()
    return {"state": state, "record": dict(rec)}


def policy(ip: str, owner: str = "", port: int = SSH_PORT):
    """The paramiko policy every SSH session is opened with (`connection.open_ssh` sets it as
    Netmiko's `key_policy`). With nothing loaded into the client, paramiko asks it for every
    connection, after the key exchange and BEFORE authentication, so a refusal sends
    nothing."""
    import paramiko

    class _Pinned(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self, client, hostname, key):
            check(ip, key, owner=owner, port=port)

    p = _Pinned()
    p.nmas_ip = ip
    return p


# ---------------------------------------------------------------------------
# NETCONF: the same record, never a first contact of its own
# ---------------------------------------------------------------------------

def _pinned_handler(device: str):
    """ncclient's device handler for *device*, kept from replacing Mercury's unknown-host
    answer. MEASURED against a real server (tests/test_host_keys.py): ncclient's IOS-XE
    handler (and its CSR and IOS-XR ones) sets ``unknown_host_cb`` to a function that answers
    True, "ignore the unknown host check", overriding the caller's, so `hostkey_verify=True`
    with a pinned key still signed in to ANY key. This subclass lets the handler add what it
    adds, then puts Mercury's answer back."""
    from ncclient import manager

    base = type(manager.make_device_handler({"name": device}))

    class Pinned(base):
        def add_additional_ssh_connect_params(self, kwargs):
            ours = kwargs.get("unknown_host_cb")
            super().add_additional_ssh_connect_params(kwargs)
            if ours is not None:
                kwargs["unknown_host_cb"] = ours

    Pinned.__name__ = f"Pinned{base.__name__}"
    return Pinned


def netconf_args(ip: str, device: str = "iosxe") -> tuple:
    """``(kwargs, seen)`` for `ncclient.manager.connect`: verify against the key kept for
    *ip* (``hostkey_b64``), and refuse anything else (``unknown_host_cb``), before
    authentication, with *device*'s handler kept from overriding that answer
    (`_pinned_handler`). *seen* collects what the device offered when it was refused.
    NETCONF keeps no key on first contact: a device with no record is refused, since its SSH
    session (every operation reads over SSH first) is where a key is kept and attributed."""
    rec = held(ip)
    if rec is None:
        raise HostKeyRefused(
            f"{label(ip)} has no SSH host key on record, and NETCONF never keeps one: "
            "nothing was sent. A session over SSH (any read of the device) keeps it first",
            ip=ip)
    seen = {}

    def unknown_host(host, fingerprint):
        seen["md5"] = fingerprint
        return False

    return {"hostkey_verify": True, "hostkey_b64": rec["key"],
            "unknown_host_cb": unknown_host,
            "device_params": {"name": device, "handler": _pinned_handler(device)}}, seen


def netconf_refusal(ip: str, md5: str) -> HostKeyRefused:
    """The refusal for a NETCONF session whose key was not the one kept. ncclient reports the
    offered key's MD5 only, so both are named in that form, with the held key's SHA256."""
    now = time.time()
    with _lock():
        doc = read()
        rec = doc["keys"].get(ip) or {}
        held_md5 = md5_of(base64.b64decode(rec.get("key") or "")) if rec.get("key") else "?"
        if rec:
            prior = rec.get("refused") or {}
            rec["refused"] = {"type": "", "fingerprint": f"MD5:{md5}", "at": _iso(now),
                              "by": who("pipeline:netconf", ip), "port": NETCONF_PORT,
                              "first_at": prior.get("first_at") or _iso(now),
                              "count": int(prior.get("count") or 0) + 1}
            _write(doc)
    _announce()
    words = (f"{label(ip)} answered NETCONF (port {NETCONF_PORT}) with a host key whose MD5 is "
             f"{md5}, where Mercury holds MD5 {held_md5}, {held_words(rec)}: nothing was "
             "sent")
    log.error("ssh host key refused: %s", words)
    return HostKeyRefused(words, ip=ip, offered={"md5": md5}, held=rec)


# ---------------------------------------------------------------------------
# A reviewed re-key: replace the kept key, compare-and-swap
# ---------------------------------------------------------------------------

def replace(ip: str, *, expected: str, new: dict, by: str, why: str) -> dict:
    """Keep *new* (``{"type", "fingerprint", "key"}``) for *ip* in place of the key whose
    fingerprint is *expected*, as *by*, keeping the old one in the record's history.
    ``{"ok", "error", "record"}``: refused, naming both, when the held key is not *expected*
    (someone re-keyed or it was kept meanwhile). The re-key operation's record."""
    now = time.time()
    with _lock():
        doc = read()
        rec = doc["keys"].get(ip)
        if rec is None or rec.get("fingerprint") != expected:
            return {"ok": False, "error": (
                f"Mercury now holds {held_words(rec) if rec else 'no key'} for {ip}, not the "
                f"{expected} the preview showed: nothing was replaced")}
        new_rec = dict({k: new[k] for k in ("type", "fingerprint", "key")}, ip=ip,
                       kept_at=_iso(now), kept_by=by, how=REKEYED, port=SSH_PORT, why=why,
                       history=list(rec.get("history") or []) + [_retired(rec, now, by, why)])
        doc["keys"][ip] = new_rec
        _write(doc)
    log.warning("ssh host key: %s re-keyed by %s: %s -> %s (%s)", ip, by, expected,
                new["fingerprint"], why)
    _announce()
    return {"ok": True, "error": "", "record": dict(new_rec)}


# ---------------------------------------------------------------------------
# A device that leaves: its address's key forgotten, kept in the history (C940)
# ---------------------------------------------------------------------------
#
# Retire and Abandon kept the key of the device that left, so the next machine at its address
# (a reused address, a throwaway onboarding) was refused as a changed key, and a pending device
# has no page to re-key from: onboarding there was blocked with no remedy. Now each forgets it
# as a recorded step, named in its preview: the key moves into the record's history with when,
# who and why, the record holds no key, and the next machine to answer there is a first
# contact (`check`). Never while any OTHER device, in any network, names the address: what a
# key proves is who answers at an address, so that device's key is the same key.

#: How a forgotten key is said in the record's history and on History.
FORGOTTEN = "forgotten when its device left"


def holders(ip: str, *, network: str = "", device: str = "") -> dict:
    """Every device but *device* in *network* whose address is *ip*, in every network: its
    inventory row, or its onboarding record (a pending device is in the manifest only).
    ``{"others": [(network, device)], "unreadable": [why]}``. A network that cannot be read
    is UNREADABLE, never "no other device": whether it names the address cannot be told."""
    from modules.nsot import listref, manifest

    ip = (ip or "").strip()
    me = (listref.resolve(network).name if network else "", device)
    others, unreadable = set(), []
    try:
        networks = list(_networks())
    except Exception as exc:              # noqa: BLE001 - said as the refusal
        return {"others": [], "unreadable": [f"the network registry: {exc}"]}
    for ref, rows, error in networks:
        if error:
            unreadable.append(error)
            continue
        others |= {(ref.name, d.get("hostname", "")) for d in rows
                   if (d.get("ip") or "").strip() == ip and d.get("hostname")}
        path = manifest.manifest_path(ref.repo_dir)
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    entries = (json.load(fh) or {}).get("devices") or {}
            except (OSError, ValueError, AttributeError) as exc:
                unreadable.append(f"{ref.name}'s onboarding record ({path}): {exc}")
                continue
            others |= {(ref.name, e.get("name", "")) for e in entries.values()
                       if isinstance(e, dict) and e.get("name") and ip in (
                           (e.get("mgmt_ip") or "").strip(),
                           (e.get("reserved_address") or "").strip())}
    return {"others": sorted(o for o in others if o != me), "unreadable": unreadable}


def forget_plan(ip: str, *, network: str, device: str) -> dict:
    """What forgetting *ip*'s key for *device* leaving *network* would do, reading only:
    ``{"state": "held" | "none" | "shared" | "unreadable", "words", "fingerprint",
    "others"}``. *words* is the preview's sentence; *fingerprint* the key it would forget
    (the apply's compare-and-swap)."""
    ip = (ip or "").strip()
    out = {"state": "none", "fingerprint": "", "others": [], "ip": ip}
    if not ip:
        return dict(out, words=f"{device} has no address: no SSH host key to forget")
    try:
        rec = held(ip)
    except HostKeyStoreUnreadable as exc:
        return dict(out, state="unreadable", words=str(exc))
    if rec is None:
        return dict(out, words=f"Mercury keeps no SSH host key for {ip}: nothing to forget")
    found = holders(ip, network=network, device=device)
    if found["unreadable"]:
        return dict(out, state="unreadable", words=(
            f"whether another device has {ip} could not be told ("
            + "; ".join(found["unreadable"]) + "), so the SSH host key Mercury kept for it "
            "cannot be forgotten: could not read is not no other device"))
    if found["others"]:
        names = ", ".join(f"{h} in {n}" for n, h in found["others"])
        return dict(out, state="shared", others=found["others"], words=(
            f"the SSH host key Mercury kept for {ip} ({rec.get('fingerprint')}) is KEPT, not "
            f"forgotten: {device} in {network} leaves, and {ip} is also the address of "
            f"{names}, so the key is still that device's"))
    return dict(out, state="held", fingerprint=rec.get("fingerprint", ""), words=(
        f"forget the SSH host key Mercury kept for {ip}: {held_words(rec)}. The next machine "
        "to answer there is a first contact; the key stays in the record's history, with who "
        "forgot it and why"))


def forget(ip: str, *, network: str, device: str, by: str, why: str,
           expected: str = "") -> dict:
    """Forget the key kept for *ip* as *device* leaves *network*, as *by*, for *why*: the key
    moves into the record's history (`_retired`, with the device and network it was
    forgotten for) and the record holds no key. ``{"ok", "state", "error", "record",
    "forgot"}``; *state* is ``forgotten``, ``none`` (nothing kept: done already), ``shared``
    or ``unreadable`` (refused, naming why), or ``moved`` (the key held is not *expected*,
    the one the preview showed: nothing forgotten)."""
    from modules.nsot import listref

    ip = (ip or "").strip()
    network = listref.resolve(network).name if network else ""
    plan = forget_plan(ip, network=network, device=device)
    if plan["state"] in ("shared", "unreadable"):
        return {"ok": False, "state": plan["state"], "error": plan["words"], "record": None,
                "others": plan["others"]}
    now = time.time()
    with _lock():
        doc = read()
        rec = doc["keys"].get(ip)
        if not rec or not rec.get("fingerprint"):
            return {"ok": True, "state": "none", "error": "", "record": None,
                    "words": f"Mercury keeps no SSH host key for {ip}: nothing to forget"}
        if expected and rec.get("fingerprint") != expected:
            return {"ok": False, "state": "moved", "record": None, "error": (
                f"Mercury now holds {held_words(rec)} for {ip}, not the {expected} the "
                "preview showed: nothing was forgotten")}
        old = dict(_retired(rec, now, by, why), forgotten=True, device=device,
                   network=network)
        new = {"ip": ip, "history": list(rec.get("history") or []) + [old],
               "forgotten_at": _iso(now), "forgotten_by": by, "forgotten_why": why}
        doc["keys"][ip] = new
        _write(doc)
    log.warning("ssh host key: %s's %s forgotten by %s as %s left %s (%s)", ip,
                old.get("fingerprint"), by, device, network, why)
    _announce()
    return {"ok": True, "state": "forgotten", "error": "", "record": dict(new),
            "forgot": dict(old)}


# ---------------------------------------------------------------------------
# A window's keys, summed up once it has closed (the operator, 2026-10-16)
# ---------------------------------------------------------------------------
#
# A window that expects new host keys takes each one without a person looking at it. Each is
# in History (`history_sources.host_keys`: the device, the new key, the key it replaced, the
# window's reason); once the window can take no more, ONE summary row says how many it took,
# and Needs attention shows it until a person acknowledges it (`attention.host_key_source`).
# The close is OBSERVED by a reader that runs each minute (`modules/readers/
# host_key_windows.py`), never inferred when a page is read, and written once per window.

#: The summaries, one line per closed window: append-only, owner-only (a person's name and
#: reason are in it).
SUMMARIES = "host_key_windows.jsonl"


def summaries_path() -> str:
    from modules import config
    return os.path.join(config.DATA_DIR, SUMMARIES)


def closes_at(p: dict) -> float:
    """When window *p* can take no more keys (`key_end`): its early end when it was ended,
    else its end plus the slack in which a restart (and so a new key) is still the plan's."""
    return key_end(p)


def accepted_under(wid: str, doc: dict = None) -> list:
    """Every key kept under window *wid*, held now or replaced since: ``[{"device", "list",
    "ip", "type", "fingerprint", "replaced", "kept_at", "kept_by"}]``, by address. *replaced*
    is the key it took the place of. Raises `HostKeyStoreUnreadable`."""
    doc = read() if doc is None else doc
    out = []
    for ip, rec in sorted(doc["keys"].items()):
        chain = list(rec.get("history") or []) + [rec]
        for i, k in enumerate(chain):
            w = k.get("window") or {}
            if k.get("how") != WINDOW or w.get("id") != wid:
                continue
            before = k.get("replaced") or (chain[i - 1].get("fingerprint", "") if i else "")
            out.append({"device": w.get("device", ""), "list": w.get("list", ""), "ip": ip,
                        "type": k.get("type", ""), "fingerprint": k.get("fingerprint", ""),
                        "replaced": before, "kept_at": k.get("kept_at", ""),
                        "kept_by": k.get("kept_by", "")})
    return out


def summaries() -> dict:
    """``{"state": "ok"|"absent"|"unreadable", "rows", "error"?}``: the closed windows'
    summaries, oldest first. Unreadable is its own answer, never "none written"."""
    from modules import restarts
    return restarts._read_jsonl(summaries_path())


def summary_words(s: dict) -> str:
    """"2 new host keys accepted during 'lab redeploy'" (the operator's words)."""
    n = int(s.get("count") or 0)
    return f"{n} new host key{'' if n == 1 else 's'} accepted during '{s.get('why', '')}'"


def latest_summaries(rows: list) -> list:
    """One summary per window, the LATEST written for it (a correction, `recredit`, appends
    a later one counting the keys by the window each is credited to now), in the order the
    windows were first summed up. What Needs attention draws; History draws every one."""
    last = {}
    for r in rows:
        last[r.get("window")] = r
    out, seen = [], set()
    for r in rows:
        if r.get("window") not in seen:
            seen.add(r.get("window"))
            out.append(last[r.get("window")])
    return out


def summary_event(s: dict) -> str:
    """The event a summary's acknowledgement covers: the window, and for a corrected summary
    the correction too, so acknowledging what was said before never covers what was
    corrected after it (modules/acknowledgements.py: one event, never a later one)."""
    c = s.get("corrected") or {}
    return f"{s['window']}|corrected {c.get('at', '')}" if c else s["window"]


# ---------------------------------------------------------------------------
# A window every device of which has answered with its new key ends then (C1389)
# ---------------------------------------------------------------------------
#
# The operator, 2026-10-19: "a window covering nothing more must not stay open for a stray key
# or restart." The redeploy's window stayed open about 40 minutes after the last device had
# answered with its new key. So the reader that sums windows up first ENDS each open window
# expecting new keys once every device it covers is MET: a key is credited to the window for
# it (`accepted_under`), or a later window that takes keys for it has opened (that one
# supersedes this one for the device: `operative_window`). It ends at the latest of those
# moments, through `restarts.end_window`, the end a reload that is back records. The WHOLE
# window ends, its restart coverage too: each device answering with its new key is back from
# the restart the window was declared for, so a restart after it is not the plan's (a
# restart's estimated time still gets the slack after the end, `restarts._window_covers`).
# A device Mercury held no key for (its first key is a first contact, never a window's) or
# that never answers is never met, and the window then runs to its declared end.

#: Who ends a window every device of which was met: the reader, never a person.
COMPLETED_BY = "Mercury (the host-key windows reader)"


def _covered(p: dict) -> list:
    """The devices window *p* covers, by name: its own, or its network's for ``"*"``."""
    from modules import restarts
    return restarts._targets(p)[0]


def complete_windows(now: float = None, planned: list = None) -> dict:
    """End each open window that expects new host keys once every device it covers has been
    met (above). ``{"ended": [{"window", "at", "words"}], "skipped": [why]}``. A window whose
    devices cannot be read is skipped, said, and runs to its declared end. Raises
    `HostKeyStoreUnreadable` or RuntimeError (the planned record), as `close_windows`."""
    from modules import restarts

    planned = restarts.planned_rows() if planned is None else planned
    now = time.time() if now is None else now
    open_ = [(pi, p) for pi, p in enumerate(planned)
             if p.get("new_host_keys") and not p.get("ended_at")
             and restarts._epoch(p.get("from", "")) - 60 <= now <= key_end(p)]
    out = {"ended": [], "skipped": []}
    if not open_:
        return out
    doc = read()
    for pi, p in open_:
        try:
            names = _covered(p)
        except Exception as exc:          # noqa: BLE001 - said, and the window runs on
            out["skipped"].append(f"the window recorded {p.get('recorded_at')}: its devices "
                                  f"could not be read ({type(exc).__name__}: {exc})")
            continue
        if not names:
            continue
        lst, wid = p.get("list", ""), window_id(p)
        met, over = {}, {}
        for k in accepted_under(wid, doc):
            at = _epoch(k.get("kept_at", ""))
            met[k["device"]] = max(met.get(k["device"], 0.0), at)
        mine = (_epoch(p.get("recorded_at", "")), pi)
        for i, q in enumerate(planned):
            if (_epoch(q.get("recorded_at", "")), i) <= mine:
                continue
            opens = max(_epoch(q.get("recorded_at", "")),
                        restarts._epoch(q.get("from", "")) - 60)
            for n in names:
                if n not in met and opens <= now and takes_keys(q, n, lst, opens):
                    over[n] = min(over.get(n, opens), opens)
        if any(n not in met and n not in over for n in names):
            continue
        at = max([met[n] if n in met else over[n] for n in names])
        taken = sum(1 for n in names if n in met)
        why = (f"every device it covers has answered with its new SSH host key ({taken} of "
               f"{len(names)}"
               + (f"; {len(names) - taken} taken over by a later window" if taken < len(names)
                  else "")
               + f"), the last at {_iso(at)}: it covers nothing more")
        got = restarts.end_window(p, at, why, by=COMPLETED_BY, via="host-key-windows")
        if got.get("ok"):
            out["ended"].append({"window": wid, "at": _iso(at), "words": got["words"]})
            log.warning("ssh host keys: the window recorded %s ended at %s: %s",
                        p.get("recorded_at"), _iso(at), why)
        else:
            out["skipped"].append(f"the window recorded {p.get('recorded_at')}: {got['error']}")
    return out


# ---------------------------------------------------------------------------
# A key credited to the wrong window, corrected as a recorded correction (C1389)
# ---------------------------------------------------------------------------
#
# Before the operative-window rule, `_window_for` credited a new key to the FIRST window in
# the record that covered the device, so with two overlapping windows (an abandoned attempt's
# and the redeploy's) eight keys named the abandoned one. `recredit` moves a key's crediting
# to the window the rule gives at the key's own `kept_at`, under the same lock and atomic
# replace as every write here; the earlier crediting stays on the record (`recredited`: the
# window, when, by whom, why and the finding) and History draws it. Each closed window whose
# summary no longer counts what is credited to it gets a later summary, marked corrected.

#: The register row of the correction (docs/OPEN_FINDINGS.md).
RECREDIT_FINDING = "C1389"
RECREDIT_WHY = ("credited to the earlier of two overlapping windows; the later declaration "
                "supersedes it")


def recredit_plan(ip: str, rec: dict, planned: list) -> dict:
    """What the rule gives for the key *rec* holds at *ip*, read only: ``{"state": "move" |
    "same" | "none" | "not_window" | "no_key", "words", "from", "to"}``. The rule is
    `operative_window` at the key's `kept_at`, over the windows recorded by then, for the
    device and network the key was credited for, with the conditions `_window_for` applied:
    not the window the key before it was kept under, and recorded before this key's first
    refusal when one is kept with it."""
    if not rec or not rec.get("fingerprint"):
        return {"state": "no_key", "words": f"Mercury holds no SSH host key for {ip}"}
    old = rec.get("window") or {}
    if rec.get("how") != WINDOW or not old:
        return {"state": "not_window", "from": old, "words": (
            f"the key Mercury holds for {ip} ({rec.get('fingerprint')}) was kept "
            f"{rec.get('how') or 'in an unrecorded way'}, not under a planned window: there is "
            "no crediting to correct")}
    at = _epoch(rec.get("kept_at", ""))
    history = rec.get("history") or []
    used = ((history[-1].get("window") or {}).get("id") if history else None)
    found = operative_window(planned, [(old.get("list", ""), old.get("device", ""))], at)
    new = _eligible(found, used, _epoch(rec.get("refused_first_at") or ""))
    said = f"{old.get('device') or ip} ({ip}) {rec.get('fingerprint')}, kept {rec.get('kept_at')}"
    if not rec.get("refused_first_at"):
        # C1396: a record written before 2026-10-19 keeps no first refusal, so that condition
        # was not applied to it: said, never passed in silence.
        said += (" (whether the window was recorded before this key's first refusal could "
                 "not be checked: its record keeps no first refusal)")
    if not new:
        return {"state": "none", "from": old, "words": (
            f"{said}: the rule gives no window at that time, so it cannot be credited "
            f"elsewhere; it stays with the window {window_words(old)} ('{old.get('why')}')")}
    if new["id"] == old.get("id"):
        return {"state": "same", "from": old, "to": new, "words": (
            f"{said}: the rule gives the window it is credited to already, "
            f"{window_words(old)} ('{old.get('why')}'), so there is nothing to correct")}
    return {"state": "move", "from": old, "to": new, "words": (
        f"{said}: credited to the window {window_words(old)} ('{old.get('why')}'); the rule "
        f"gives the window {window_words(new)} ('{new.get('why')}')")}


def recredit_planned(ips=None) -> list:
    """``[(ip, plan)]`` for *ips*, or for every key held under a window when none are named:
    what `recredit` would do, read only. Raises `HostKeyStoreUnreadable` or RuntimeError (the
    planned record)."""
    from modules import restarts
    planned = restarts.planned_rows()
    keys = read()["keys"]
    ips = sorted(ip for ip, r in keys.items() if r.get("how") == WINDOW) if ips is None else ips
    return [(ip, recredit_plan(ip, keys.get(ip), planned)) for ip in ips]


def recredit(ips, *, by: str, why: str = RECREDIT_WHY, finding: str = RECREDIT_FINDING,
             expected: dict = None) -> dict:
    """Credit the key held at each of *ips* to the window the rule gives at its `kept_at`
    (`recredit_plan`), as *by*, for *why*, keeping the earlier crediting on the record
    (`recredited`) with when, who, why and *finding*; then ONE corrected summary per window
    whose count moved (`_resum`). All or nothing, in one hold of the record's lock and one
    atomic replace. ``{"ok", "state", "error", "records": {ip: record}, "words",
    "summaries", "summaries_error"}``.

    Refused, nothing written, naming both windows or why for each address refused: the rule
    gives the window the key is credited to already, or none; the key is not one kept under
    a window; the key held is not the one *expected* names for it (``{ip: fingerprint}``, the
    plan's); the record or the planned windows cannot be read (an unreadable record is never
    written over)."""
    from modules import restarts

    ips = [ips] if isinstance(ips, str) else list(ips or [])
    refused = {"ok": False, "records": {}, "summaries": [], "summaries_error": ""}
    if not ips:
        return dict(refused, state="refused", error="name the address of each key to correct")
    if not by or not (why or "").strip():
        return dict(refused, state="refused", error="a correction names who made it and why")
    try:
        planned = restarts.planned_rows()
    except RuntimeError as exc:
        return dict(refused, state="unreadable", error=str(exc))
    now = time.time()
    try:
        with _lock():
            doc = read()
            plans, problems = {}, []
            for ip in ips:
                rec = doc["keys"].get(ip)
                want = (expected or {}).get(ip)
                if want and (rec or {}).get("fingerprint") != want:
                    problems.append(f"Mercury now holds {held_words(rec) if rec else 'no key'} "
                                    f"for {ip}, not the {want} the plan showed")
                    continue
                plans[ip] = recredit_plan(ip, rec, planned)
                if plans[ip]["state"] != "move":
                    problems.append(plans[ip]["words"])
            if problems and len(plans) == len(ips) and all(
                    p["state"] == "same" for p in plans.values()):
                # C1397: every key already where the rule puts it (an earlier re-credit moved
                # them and could not correct the summaries): the summaries alone are put right.
                entry = {"at": _iso(now), "by": by, "why": why.strip(), "finding": finding}
                # Each window a key is credited to now, and the one its last re-credit moved
                # it from (kept on its record), as the first run would have corrected.
                wids = []
                for ip, plan in plans.items():
                    last = (doc["keys"][ip].get("recredited") or [{}])[-1].get("window") or {}
                    wids += [w for w in (last.get("id"), plan["to"]["id"])
                             if w and w not in wids]
                try:
                    fixed = _resum(wids, doc, now, entry)
                except RuntimeError as exc:
                    return dict(refused, state="unreadable", error=str(exc))
                if fixed:
                    return {"ok": True, "state": "summaries", "error": "", "records": {},
                            "words": [], "summaries": fixed, "summaries_error": ""}
            if problems:
                states = {p["state"] for p in plans.values() if p["state"] != "move"}
                return dict(refused, state=states.pop() if len(states) == 1 else "refused",
                            error="nothing was corrected: " + "; ".join(problems))
            entry = {"at": _iso(now), "by": by, "why": why.strip(), "finding": finding}
            records, wids = {}, []
            for ip, plan in plans.items():
                rec = doc["keys"][ip]
                records[ip] = dict(rec, window=plan["to"], recredited=list(
                    rec.get("recredited") or []) + [dict(entry, window=plan["from"])])
                doc["keys"][ip] = records[ip]
                wids += [w for w in (plan["from"].get("id"), plan["to"]["id"]) if w not in wids]
            _write(doc)
            try:
                fixed, unsummed = _resum(wids, doc, now, entry), ""
            except RuntimeError as exc:   # the keys' correction stands; said on the result
                fixed, unsummed = [], str(exc)
    except HostKeyStoreUnreadable as exc:
        return dict(refused, state="unreadable", error=str(exc))
    for ip, plan in plans.items():
        log.warning("ssh host key: %s re-credited by %s: %s (%s)", ip, by, plan["words"],
                    finding)
    _announce()
    return {"ok": True, "state": "moved", "error": "", "records": records,
            "words": [plans[ip]["words"] for ip in ips], "summaries": fixed,
            "summaries_error": unsummed}


def _resum(wids: list, doc: dict, now: float, entry: dict) -> list:
    """Append a corrected summary for each of *wids* already summed up whose latest summary
    no longer counts the keys credited to it now, under the summaries' lock (the caller holds
    the record's). The earlier summary stays as it was written; the later one says what it
    corrects. A window not yet summed up is counted by its credited keys when it closes."""
    from modules.config import open_secure
    from modules.filestore import PathLock

    out = []
    with PathLock(summaries_path):
        got = summaries()
        if got["state"] == "unreadable":
            raise RuntimeError(f"the host-key windows' summaries ({summaries_path()}) could "
                               f"not be read ({got.get('error')}): the key was re-credited and "
                               "no summary was corrected")
        latest = {r.get("window"): r for r in got["rows"]}
        for wid in wids:
            prev = latest.get(wid)
            if not prev:
                continue
            keys = accepted_under(wid, doc)
            if sorted((k["ip"], k["fingerprint"]) for k in keys) == sorted(
                    (k.get("ip"), k.get("fingerprint")) for k in prev.get("keys") or []):
                continue
            row = dict(prev, count=len(keys), keys=keys, written_at=_iso(now),
                       corrected={"at": entry["at"], "by": entry["by"], "why": entry["why"],
                                  "finding": entry["finding"],
                                  "was_count": int(prev.get("count") or 0),
                                  "was_written_at": prev.get("written_at", "")})
            with open_secure(summaries_path(), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
            out.append(row)
    return out


def close_windows(now: float = None, planned: list = None) -> dict:
    """Write ONE summary for every window that expected new host keys and has CLOSED (its end
    plus the slack has passed) and has none yet. ``{"written": [summary], "closed",
    "open"}``. Idempotent across runs and processes: under the host-key record's lock (so no
    key is kept meanwhile: `check` takes its time under it) and the summaries' own lock, a
    window already summed up is skipped. Raises `HostKeyStoreUnreadable` or RuntimeError (a
    record that cannot be read), so the reader's failure is a job-health row."""
    from modules import restarts
    from modules.config import open_secure
    from modules.filestore import PathLock

    planned = restarts.planned_rows() if planned is None else planned
    expecting = [p for p in planned if p.get("new_host_keys")]
    with _lock():
        now = time.time() if now is None else now
        closed = [p for p in expecting if now > closes_at(p)]
        written = []
        if closed:
            doc = read()
            with PathLock(summaries_path):
                got = summaries()
                if got["state"] == "unreadable":
                    raise RuntimeError(f"the host-key windows' summaries ({summaries_path()}) "
                                       f"could not be read ({got.get('error')}), so whether a "
                                       "window was summed up already cannot be told: nothing "
                                       "was written")
                done = {r.get("window") for r in got["rows"]}
                for p in closed:
                    wid = window_id(p)
                    if wid in done:
                        continue
                    keys = accepted_under(wid, doc)
                    row = {"window": wid, "list": p.get("list", ""), "by": p.get("by", ""),
                           "why": p.get("why", ""), "from": p.get("from", ""),
                           "until": p.get("until", ""), "devices": list(p.get("devices") or []),
                           "closed_at": _iso(closes_at(p)), "written_at": _iso(now),
                           "count": len(keys), "keys": keys,
                           "recorded_at": p.get("recorded_at", "")}
                    if p.get("ended_at"):
                        row.update(ended_at=p["ended_at"], ended_why=p.get("ended_why", ""),
                                   ended_by=p.get("ended_by", ""))
                    with open_secure(summaries_path(), "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(row, sort_keys=True) + "\n")
                    done.add(wid)
                    written.append(row)
                    log.warning("ssh host keys: %s (window declared by %s, closed %s)",
                                summary_words(row), row["by"], row["closed_at"])
    if written:
        _announce()
    return {"written": written, "closed": len(closed), "open": len(expecting) - len(closed)}
