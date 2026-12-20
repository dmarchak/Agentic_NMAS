"""Each deploy's follow-up, closed once its window is over (C60; `modules/nsot/follow_up.py`):
what opened on the device or a neighbour after a run that sent something, and what was watching,
written into the run's own receipt, which History and its result card draw.

**What it reads**, for each network: the last day's receipts (its records' tail alone), and, for
a run whose window has just ended, the network's incidents, its committed intent and how far
each watcher had read. Every one is Mercury's own: no device, no Grafana and no Loki is asked.
"""

import logging

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "deploy-follow-up"
#: A window is ten minutes: a minute's read closes it within one of its end.
INTERVAL_SECONDS = 60


def read(lists=None, run=None, now=None) -> dict:
    """``{"lists": {network id: {"closed", "waiting", "error"}}}`` for every registered network.
    Raises when every one failed. *run* and *now* stand in for `follow_up.run` in a test."""
    from modules.device import get_device_lists
    from modules.nsot import follow_up, listref

    out = {}
    for name in (lists if lists is not None else [d["name"] for d in get_device_lists()]):
        try:
            got = (run or follow_up.run)(name, now)
        except Exception as exc:                     # noqa: BLE001 (one network's, said)
            log.exception("deploy follow-up: %s could not be closed", name)
            got = {"closed": 0, "waiting": 0, "error": f"{type(exc).__name__}: {exc}"[:300]}
        out[listref.network_id(name)] = got
    failed = sorted({v["error"] for v in out.values() if v["error"]})
    if out and all(v["error"] for v in out.values()):
        raise RuntimeError("; ".join(failed)[:300])
    return {"lists": out}


def _closed_any(_previous, value) -> bool:
    return any(v["closed"] for v in (value or {}).get("lists", {}).values())


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what=("each deploy's follow-up: what opened on its device or a neighbour in the ten minutes "
          "after it, and what was watching, recorded on its receipt"),
    endpoints=("this host: the deploy receipts' last day, the incidents, committed intent and "
               "the watchers' stored values",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("a follow-up window is ten minutes; a minute's read closes it within one of "
                    "its end, and reads only the receipts' last day"),
    read=read,
    announce_if=_closed_any,
    announce_at_least_every=900,
    invalidates=("history",),
    remedy="Read the error above: it names the record that could not be read or written",
    window="the runs of the last 24 hours",
))
