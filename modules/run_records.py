"""The newest run records of a store kept one JSON file a run, read the one way (C1768).

Tier 2's runs (`modules.nsot.privileged`), Show commands' runs (`modules.nsot.reads`) and the
console runs (`modules.nsot.console_ztp`) each keep a folder of ``<run id>.json`` files whose
names sort by time, and each read its newest N the same way, three copies of one loop. A
History page's place (Load more's cursor, a jumped-to day) is a time to read at or before:
read by count only, a place behind more than History's deepest read (`MAX_READ`) of newer
runs held none of a store's runs. `newest` keeps the runs at or before *until* before it
counts, so a place reaches any depth.
"""

import json
import logging
import os
from datetime import datetime

log = logging.getLogger(__name__)


def when(value) -> float:
    """A run's time as an epoch: a number as itself, ISO 8601 text read, anything else 0.0
    (kept by *until*, as a record whose time cannot be read is no newer than any place)."""
    if isinstance(value, bool):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def newest(folder: str, keep=None, limit=50, until: float = None,
           at_key: str = "started_at") -> dict:
    """``{"runs": [newest first], "unreadable": [names]}`` from *folder*'s ``*.json`` files, in
    the reverse order of their names (each a run id led by its time), creating nothing. A file
    that will not read, or holds no record, is named, never skipped in silence. *keep*: a
    record's own filter (a device, a part), applied before *limit* counts; *until*: an epoch,
    the runs whose *at_key* is later than it left out before *limit* counts; *limit* None:
    every run."""
    out, bad = [], []
    try:
        names = sorted((n for n in os.listdir(folder) if n.endswith(".json")), reverse=True)
    except FileNotFoundError:
        names = []
    for name in names:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                r = json.load(fh)
        except (OSError, ValueError):
            bad.append(name)
            continue
        if not isinstance(r, dict):
            bad.append(name)
            continue
        if until is not None and when(r.get(at_key)) > until:
            continue
        if keep is not None and not keep(r):
            continue
        out.append(r)
        if limit is not None and len(out) >= limit:
            break
    return {"runs": out, "unreadable": bad}
