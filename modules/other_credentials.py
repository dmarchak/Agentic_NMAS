"""OTHER CREDENTIALS: the ones this installation relies on and Mercury does not hold (C1496).

A token a script on someone's own computer uses, or a certificate another system serves, runs
out with nothing on screen: Mercury reads the expiry of the credentials it holds
(`modules/readers/credential_health.py`) and has never seen these. A person names each with
the day it expires, on Settings › Installation, Connections, Other credentials, and the same
reader warns 30 days ahead and says it is critical from 7, as it does for the ones Mercury
holds.

One setting, ``other_credentials``, one line of text: each ``YYYY-MM-DD name @ where it is
renewed``, separated by ``;``; empty for none, the default. It holds a NAME and a DATE, never a
value: a part holding what reads as a secret's value (`SECRET_LIKE`) is refused and nothing of
it is said back or written.
"""

import re
from datetime import date

SETTING = "other_credentials"
WORDS = ("each YYYY-MM-DD, its name, then @ and where it is renewed, separated by ; "
         "(such as 2030-01-31 build token @ the code host's token page), or empty for none. "
         "Never the value itself")
NAME_MAX, WHERE_MAX = 80, 200
_ITEM = re.compile(r"(\d{4}-\d{2}-\d{2})\s+([^@]+?)(?:\s*@\s*(.+))?")
#: A ``;`` separates two only where the next one's date follows it (as the no-change windows').
_BETWEEN = re.compile(r"(?:;\s*)+(?=\d{4}-\d{2}-\d{2}\s)")
#: What reads as a secret's value, not a name or a place: 20 or more characters unbroken by a
#: space, ``/``, ``.``, ``:`` or ``-``, holding both a letter and a digit.
SECRET_LIKE = re.compile(r"(?=[^\s/.:-]*\d)(?=[^\s/.:-]*[A-Za-z])[^\s/.:-]{20,}")


def parse(line: str) -> list:
    """The line as ``[{"name", "expires", "where"}]``, or ValueError saying which is refused
    and why. A part that may hold a secret's value is named by its place, never quoted."""
    out, seen = [], set()
    for n, part in enumerate(_BETWEEN.split((line or "").strip().rstrip("; ")), 1):
        part = part.strip()
        if not part:
            continue
        if SECRET_LIKE.search(part):
            raise ValueError(f"number {n} holds 20 or more letters and digits in a row, which "
                             "reads as the credential's value: give its name and its date only")
        m = _ITEM.fullmatch(part)
        if not m:
            raise ValueError(f"{part!r} is not YYYY-MM-DD then a name")
        day, name, where = m.group(1), " ".join(m.group(2).split()), " ".join(
            (m.group(3) or "").split())
        try:
            date.fromisoformat(day)
        except ValueError:
            raise ValueError(f"{part!r}: {day} is not a day in the calendar") from None
        if len(name) > NAME_MAX or len(where) > WHERE_MAX:
            raise ValueError(f"{part[:60]!r}…: its name is {len(name)} characters (at most "
                             f"{NAME_MAX}) and where it is renewed {len(where)} (at most "
                             f"{WHERE_MAX})")
        if name.lower() in seen:
            raise ValueError(f"{name!r} is named twice: one date each")
        seen.add(name.lower())
        out.append({"name": name, "expires": day, "where": where})
    return out


def text(items) -> str:
    """*items* as the one line `parse` reads back to the same."""
    return "; ".join(f"{i['expires']} {i['name']}" + (f" @ {i['where']}" if i["where"] else "")
                     for i in items)


def declared() -> list:
    """The ones declared now; ValueError when the stored line is not one (edited by hand)."""
    from modules.settings_schema import get_setting
    return parse(get_setting("other_credentials", "") or "")
