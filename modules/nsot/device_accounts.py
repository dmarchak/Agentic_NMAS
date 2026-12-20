"""nsot/device_accounts.py — every local login account the devices hold, per network, each
against intent (C3861; Credentials › Profiles, the card Accounts on the devices).

A login account on some devices and not others is how a fleet drifts: a contractor's account
left behind, a break-glass one a replaced switch never got. Nothing drew it but one device's
configuration at a time. This compares two things Mercury already holds and asks no device:

- **saved**: the ``username`` lines of the device's committed saved configuration
  (`usernames`): the device as last captured;
- **intent**: the ``users`` of its committed intent (`intent_users`), the read-only account's
  entry named by the credential store's account.

Both are read by the read-account-coverage reader (`read_account.read_network`), which already
reads each device's intent and each new saved configuration; the page draws its held value.
Names and levels only: never a password, its hash, nor whose form it is.

`view` groups by account, because a fleet holds few accounts and many devices: how many devices
hold each, which do not, and where a device and its intent disagree. Those that need a look come
first. Being on some devices only is said, never judged: an account may belong there.

IPv6: nothing here parses or compares an address; an account's line is the same on both.
"""

import re

#: Devices named in one list; past it the count says how many more.
NAMED = 40
#: Accounts drawn per network; past it the card says how many it leaves.
ACCOUNTS = 100

_LINE = re.compile(r"^username\s+(\S+)(.*)$")
_LEVEL = re.compile(r"\bprivilege\s+(\d{1,2})\b")
_SECRET = re.compile(r"\b(?:secret|password)\s")


def usernames(text: str) -> dict:
    """``{account: {"level", "password"}}`` for each ``username`` in *text*, a saved
    configuration. IOS may print one account on several lines, so they are read together: its
    level from the line naming one (1 when none does, as the device takes it), and whether any
    line gives it a password. The line itself is never kept."""
    out = {}
    for line in (text or "").splitlines():
        m = _LINE.match(line)
        if not m:
            continue
        # What follows a secret is its value: nothing after it is read.
        said = _SECRET.split(m[2], maxsplit=1)
        held = out.setdefault(m[1], {"level": 1, "password": False})
        lvl = _LEVEL.search(said[0])
        held["level"] = int(lvl[1]) if lvl else held["level"]
        held["password"] = held["password"] or len(said) > 1
    return out


def intent_users(doc, accounts: dict):
    """``{account: level}`` for each of *doc*'s ``users`` (a committed intent), or None when
    there is none. A read-only account's entry carries its profile, not a name: *accounts*
    (`credentials.read_accounts`, names only) gives it."""
    from modules.nsot import hostvars

    if not isinstance(doc, dict):
        return None
    out = {}
    for user in doc.get("users") or []:
        if not isinstance(user, dict):
            continue
        profile = hostvars.read_account_profile(user.get("secret_ref"))
        name = ((accounts.get(profile) or {}).get("username") if profile else "") \
            or str(user.get("name") or "")
        if not name:
            continue
        try:
            out[name] = int(user.get("privilege", 1))
        except (TypeError, ValueError):
            out[name] = 1
    return out


def disagreement(account: str, saved: dict, intent) -> str:
    """Where one device and its intent disagree about *account*, in words that say what puts it
    right, or ``""``. *saved* None (no saved configuration) compares nothing."""
    if saved is None:
        return ""
    held, want = saved.get(account), (intent or {}).get(account)
    if held is not None and intent is None:
        return ""                                  # no intent is committed: nothing to differ from
    if held is not None and want is None:
        return "on the device and not in its intent: keep it in intent, or remove it"
    if held is None and want is not None:
        return "in its intent and not on the device: deploy it"
    if held is not None and held["level"] != want:
        return (f"level {held['level']} on the device and {want} in its intent: a deploy never "
                "changes an account, so one of the two is corrected")
    return ""


def _account(name: str, devices: dict) -> dict:
    """One account's row over *devices* (``{device: {"saved", "intent"}}``), each list of
    devices in their names' order, edge9 before edge10."""
    from modules.sdn.openflow_cli import _natural

    order = sorted((d for d in devices if devices[d]["saved"] is not None), key=_natural)
    read = {d: devices[d] for d in order}
    on = [d for d, v in read.items() if name in v["saved"]]
    missing = [d for d in read if name not in read[d]["saved"]]
    differs = [{"device": d, "words": w} for d, v in read.items()
               if (w := disagreement(name, v["saved"], v["intent"]))]
    open_ = [d for d in on if not read[d]["saved"][name]["password"]]
    levels = sorted({read[d]["saved"][name]["level"] for d in on})
    kind = "warn" if differs or open_ else ("info" if missing else "ok")
    return {"account": name, "on": len(on), "of": len(read), "levels": levels,
            "kind": kind, "on_some": on[:NAMED] if missing else [],
            "on_more": max(0, len(on) - NAMED) if missing else 0,
            "missing": missing[:NAMED], "missing_more": max(0, len(missing) - NAMED),
            "differs": differs[:NAMED], "differ_count": len(differs),
            "no_password": open_[:NAMED], "no_password_count": len(open_)}


def view(value: dict, q: str = "") -> dict:
    """The card, from the reader's *value*: ``{"networks": [{"network", "accounts", "left",
    "read", "unread", "error"}], "look", "total", "q", "held"}``. *q* narrows to the accounts
    whose name holds it, or that a device whose name holds it has or should have. ``held`` is
    False for a value kept before this was read: the next read fills it."""
    want = q.strip().lower()
    by_net = (value or {}).get("accounts")
    out = {"networks": [], "look": 0, "total": 0, "q": q.strip(), "held": by_net is not None}
    for nid, net in sorted(((value or {}).get("networks") or {}).items(),
                           key=lambda kv: (kv[1].get("name") or kv[0]).lower()):
        devices = (by_net or {}).get(nid) or {}
        names = {a for v in devices.values() for a in (*(v["saved"] or {}), *(v["intent"] or {}))
                 if v["saved"] is not None}
        rows = [_account(a, devices) for a in names
                if not want or want in a.lower()
                or any(want in d.lower() for d, v in devices.items()
                       if a in (v["saved"] or {}) or a in (v["intent"] or {}))]
        rows.sort(key=lambda r: (("warn", "info", "ok").index(r["kind"]), r["account"].lower()))
        out["look"] += sum(1 for r in rows if r["kind"] == "warn")
        out["total"] += len(rows)
        unread = sorted(d for d, v in devices.items() if v["saved"] is None)
        out["networks"].append({
            "network": net.get("name") or nid, "error": net.get("error") or "",
            "accounts": rows[:ACCOUNTS], "left": max(0, len(rows) - ACCOUNTS),
            "read": len(devices) - len(unread), "unread": len(unread)})
    return out
