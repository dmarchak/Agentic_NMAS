"""modules/login_carry.py — a network's device logins, moved with its inventory's source (C1879).

A network with its own list keeps each device's login in that list's row; one whose inventory is
NetBox's has no rows, and each device's login is its own override in the credential store
(`credentials.resolve`). Every device Mercury rotates holds a password of its own, so a network
moved without its logins falls back to a shared profile that no device accepts.

Moved to NetBox, each row's login becomes the override at the row's address; moved back, each
override becomes its row's login, which is how a password rotated meanwhile is kept (C1876). The
side being left is never changed, so moving back needs nothing cleared: the next move replaces
what it finds (C1893).

`plan` reads and writes nothing and returns no value; its ``digest`` is of the sealed logins on
both sides, so the confirm is refused when one changed since the preview. `apply` writes the
plan read again, and reads each login back.
"""

import hashlib
import json
import logging
from modules import words as W
import os

log = logging.getLogger(__name__)

#: What the move does with a device's login. `LEFT` has its reason.
ADD, REPLACE, SAME, LEFT = "added", "replaced", "already there", "left"


class NotCarried(RuntimeError):
    """A login that was to move did not; the message names the devices, never a value."""


def _csv_path(name: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(name), "devices.csv")


def _rows(name: str) -> list:
    """The list's own rows as its file holds them, whatever the network's source is."""
    from modules.device import _load_devices_csv

    path = _csv_path(name)
    return _load_devices_csv(path) if os.path.exists(path) else []


def _row_login(row: dict) -> tuple:
    """``((username, password, enable secret), "")`` of a row, or ``(None, why)``. An enable
    secret that only repeats the password is none of its own (B14)."""
    from modules.device import open_stored

    password, why = open_stored(row, "password")
    secret, why_secret = open_stored(row, "secret")
    if why or why_secret:
        return None, why or why_secret
    if not (row.get("username") and password):
        return None, "its row holds no login"
    return (row["username"], password, "" if secret == password else secret), ""


def _used_elsewhere(name: str) -> dict:
    """``{address: (network, device)}`` of every other NetBox network's devices: the store holds
    one login an address, so this network's must not replace theirs."""
    from modules.inventory import cached_rows
    from modules.nsot import listref

    return {d["ip"]: (other, d.get("hostname") or "?") for other in listref.names()
            if other != name for d in cached_rows(other) if d.get("ip")}


def _moves(name: str, to: str) -> list:
    """Every row of *name*'s list, with what the move to *to* (``netbox``/``local``) does with
    its login, and the login itself: for this module only."""
    from modules import credentials

    rows = _rows(name)
    held = credentials.device_logins([r.get("ip", "") for r in rows])
    elsewhere = _used_elsewhere(name) if to == "netbox" else {}
    out = []
    for row in rows:
        address = (row.get("ip") or "").strip()
        own, why = _row_login(row)
        override = held.get(address)
        m = {"device": row.get("hostname") or "(no name)", "address": address, "login": None,
             "does": LEFT, "why": ""}
        if not address:
            m["why"] = "its row holds no address"
        elif to == "local":
            if override is None:
                m.update(does=SAME)                   # nothing newer: its row's own login
            else:
                m.update(does=SAME if override == own else REPLACE, login=override)
        elif own is None:
            m["why"] = why
        elif address in elsewhere:
            m["why"] = (f"{elsewhere[address][0]}'s {elsewhere[address][1]} uses the same "
                        "address, and Mercury keeps one login an address")
        else:
            m.update(does=ADD if override is None else SAME if override == own else REPLACE,
                     login=own)
        out.append(m)
    return out


def plan(name: str, to: str) -> dict:
    """What moving *name*'s inventory to *to* does with its devices' logins: ``{"to", "devices":
    [{"device", "address", "does", "why"}], "counts", "digest"}``. Writes nothing; no value."""
    from modules import credentials

    moves = _moves(name, to)
    counts: dict = {}
    for m in moves:
        counts[m["does"]] = counts.get(m["does"], 0) + 1
    sealed = [[r.get(k) or "" for k in ("hostname", "ip", "username", "password", "secret")]
              for r in _rows(name)]
    marks = credentials.device_login_marks([m["address"] for m in moves])
    return {"to": to, "counts": counts,
            "devices": [{k: m[k] for k in ("device", "address", "does", "why")} for m in moves],
            "digest": hashlib.sha256(json.dumps([to, sealed, marks, counts], sort_keys=True)
                                     .encode()).hexdigest()[:16]}


def apply(name: str, to: str) -> list:
    """Write what `plan` said, read again now, and read each login back. The names of the
    devices whose login moved. Raises `NotCarried` naming those that did not."""
    moves = [m for m in _moves(name, to) if m["does"] in (ADD, REPLACE)]
    if moves:
        (_to_store if to == "netbox" else _to_rows)(name, moves)
        log.info("login carry: %d login(s) of '%s' moved to %s", len(moves), name,
                 "the credential store" if to == "netbox" else "its own list")
    return [m["device"] for m in moves]


def _to_store(name: str, moves: list) -> None:
    from modules import credentials

    want = {m["address"]: m["login"] for m in moves}
    credentials.set_device_overrides(want)
    held = credentials.device_logins(want)
    _all_there([m["device"] for m in moves if held.get(m["address"]) != m["login"]])


def _to_rows(name: str, moves: list) -> None:
    """Each login into its row, under the list's lock; the network is its own list's by now."""
    from modules.device import devices_csv_lock, fernet, write_devices_csv

    path = _csv_path(name)
    want = {m["address"]: m["login"] for m in moves}
    with devices_csv_lock(path):
        rows = _rows(name)
        for row in rows:
            login = want.get((row.get("ip") or "").strip())
            if login:
                row["username"] = login[0]
                row["password"] = fernet.encrypt(login[1].encode()).decode()
                row["secret"] = fernet.encrypt(login[2].encode()).decode()
        write_devices_csv(rows, path)
        held = {(r.get("ip") or "").strip(): _row_login(r)[0] for r in _rows(name)}
    _all_there([m["device"] for m in moves if held.get(m["address"]) != m["login"]])


def _all_there(missing: list) -> None:
    if missing:
        raise NotCarried(f"{W.counted(len(missing), 'login')} could not be read back where they were "
                         f"written: {', '.join(sorted(missing)[:20])}")
