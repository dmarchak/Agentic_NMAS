"""A notice told once for each thing that stands, and again only when it comes back.

The record is one small file beside what the notice is about: ``{"told": {key: result}}``, a
key per raise. A key no longer standing is forgotten, so the same thing raised again later is
a new notice. The file is held under its lock while the notices are sent, so two processes
asking at once tell it once. A delivery's own retries and its failure's row are
`notify.delivery`'s: a notice that could not be delivered is told, never sent again on every
pass.

Used by self-healing's blind notice (`heal.blind_notice`), the fight notice (`heal.findings`)
and an unanswered SDN incident's (`sdn.escalation`).
"""

import json
import logging
import os
import time
from modules import filestore

log = logging.getLogger(__name__)


def read(path: str) -> dict:
    """``{key: {"at", "sent", ...}}`` as recorded; none, and said in the log, when the file
    cannot be read."""
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        told = doc.get("told") if isinstance(doc, dict) else None
        return told if isinstance(told, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.error("notify: the record of what was told, %s, cannot be read (%s): read as none",
                  os.path.basename(path), exc)
        return {}


def tell(path: str, live: dict, send, now: float = None) -> list:
    """Send each of *live* (``{key: thing}``) not told yet, through *send(key, thing)* (its
    result dict, kept; None keeps nothing, so it is asked again), and forget what no longer
    stands. The keys sent, in *live*'s order."""
    from modules import filestore

    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if now is None else now))
    if not live and not os.path.exists(path):
        return []
    filestore.make_dirs(os.path.dirname(path))
    sent = []
    with filestore.PathLock(path):
        before = read(path)
        told = {k: v for k, v in before.items() if k in live}
        for key, thing in live.items():
            if key in told:
                continue
            result = send(key, thing)
            if result is None:
                continue
            told[key] = dict(result, at=at)
            sent.append(key)
        if told != before:
            filestore.write_atomic(path, json.dumps({"told": told}, indent=1, sort_keys=True))
    return sent
