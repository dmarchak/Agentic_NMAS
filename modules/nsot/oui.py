"""Who made a network card, from the first digits of its MAC: IEEE's public registry (C2973; the
operator's decision of 2026-11-10, "Use IEEE's public registry (MA-L, plus MA-M/MA-S if simple),
vendored").

`TABLE` is the registry as vendored, one line an assignment: its hexadecimal digits (6, 7 or 9 of
them: MA-L, MA-M, MA-S), a tab, the organisation. Its source, date and licence are in
docs/THIRD_PARTY.json. It is made again, and refreshed with a release, by
``python -m modules.nsot.oui <folder holding IEEE's oui.csv, mam.csv and oui36.csv>``, which
prints it.

Nothing is looked up outside this host: a MAC is never sent anywhere to be named.
"""

import csv
import functools
import os
import re

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ieee_oui.tsv")
FILES = ("oui.csv", "mam.csv", "oui36.csv")
#: The registry's own words for a block it divides further, or whose owner asked not to be named.
NOBODY = ("ieee registration authority", "private")


@functools.lru_cache(maxsize=1)
def _table() -> dict:
    with open(TABLE, encoding="utf-8") as fh:
        return dict(line.rstrip("\n").split("\t", 1) for line in fh if "\t" in line)


def vendor(mac: str) -> str:
    """The organisation *mac*'s digits are assigned to, or ``""``: not listed, or no maker's at
    all, a MAC a system chose for itself (the locally administered bit, as every randomised
    Wi-Fi address sets) or a group's."""
    digits = re.sub(r"[^0-9A-F]", "", str(mac or "").upper())
    if len(digits) != 12 or int(digits[1], 16) & 3:
        return ""
    for n in (9, 7, 6):                      # the longest assignment is the true one
        name = _table().get(digits[:n])
        if name and name.lower() not in NOBODY:
            return name
    return ""


def short(name: str) -> str:
    """*name* as the first part of a host name: its first word, in a host name's own letters
    ("HUAWEI TECHNOLOGIES CO.,LTD" is ``huawei``), or ``""`` where that leaves none."""
    return re.sub(r"[^a-z0-9]", "", (str(name or "").lower().split() or [""])[0])[:20]


def rows(folder: str) -> list:
    """``[(digits, organisation)]`` of IEEE's three files in *folder*, in order, each once."""
    out = {}
    for f in FILES:
        with open(os.path.join(folder, f), encoding="utf-8", errors="replace", newline="") as fh:
            for r in csv.DictReader(fh):
                name = " ".join((r["Organization Name"] or "").split())
                if name:
                    out[r["Assignment"].strip().upper()] = name
    return sorted(out.items())


def main(argv=None) -> int:
    import sys

    for digits, name in rows((argv or sys.argv[1:])[0]):
        print(f"{digits}\t{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
