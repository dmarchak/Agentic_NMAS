"""Read Grafana's alert state history into Mercury's alert history, as far back as Grafana
holds it (the operator's order of 2026-10-26; modules/alert_history.py): Monitoring › Alerts ›
History's Read Grafana's past in, a job a person starts (`start`, C4274), and the host's
`scripts/nmas-alert-backfill`, the same `main` (two entry points, one code path).

**What it reads.** Grafana keeps its alert state history in annotations (measured 2026-10-26:
`GET api/annotations?type=alert` answers each transition with its rule, its labels as tags,
its previous and new state, and its time in milliseconds; `api/v1/rules/history` answered HTTP
500 on this Grafana). It only GETs, through the network's configured Grafana integration
(`GrafanaIntegration()._get`, as `scripts/nmas-capture-grafana-alerts` does), and never prints a
token.

**The estimate, first.** Before it reads a day it finds the oldest row Grafana holds, to the
minute, by halving the span from the epoch (or `--since`) to now, one row asked each time
(about 25 asks for all time), and says how many days that is, the time per ask it just
measured, and so about how long the walk takes, then the request timeout. That minute is the
walk's end, so the end is known before it starts (rule 6: the asks cover all time).

**How far back.** A day at a time, newest first, a line for each day as it is read (flushed, so
a run that stalls says where). A day answering the page limit (5,000) is split in halves until
each half answers less, and a window of one minute still full is refused naming it (rule 5: a
full page is a truncated read). At an empty day it asks once for the newest row before that
day's start: one means a quiet stretch, and the walk jumps to that row's day.

**Grafana's window.** Grafana applies `from` and `to` only when both are above zero (measured
2026-10-26: an ask from 0 answered the newest row of all, after the window's end, and the
first form of this walk jumped back to it and walked the same days again without end), so
the earliest it asks from is 1 ms. A page holding a row after the window it asked for is
refused, naming the row and the window, never followed.

**What it does not do.** It reads only Grafana's annotations (each GET bound by the
integration's timeout, `modules/integrations/base.py`), and touches no device, Loki or
Prometheus. It builds no evidence pack: a past alert's pack is built when a person presses
Build evidence on it (`evidence_pack.build_for_episode`), one alert at a time.

**Idempotent.** Each transition is keyed as the reader keys it (`alert_history.transition_key`:
the configuration's store, the rule's title, its labels, the state and the second it began), so
a rerun, or a transition the reader already recorded, adds nothing. A move between two normal
states is not a transition and is not kept. It writes only Mercury's alert history store, and
the job its record of each run (`RUNS_FILE`: who, when, which configuration, how it ended and
its last lines), so History says whether Grafana's past was read in and how that ended.
"""
import argparse
import calendar
import json
import logging
import os
import time

log = logging.getLogger(__name__)

ANNOTATIONS = "api/annotations"
#: Grafana's page limit, asked for on every page; a page answering exactly this is truncated.
LIMIT = 5000
DAY_MS = 86_400_000
#: The narrowest window a full page is split to before the read is refused.
MIN_SPAN_MS = 60_000
#: The earliest time asked from: Grafana ignores the window when `from` is 0 (the docstring).
EPOCH_START_MS = 1


class Truncated(RuntimeError):
    """A window of the narrowest span still answered a full page."""


class OutsideWindow(RuntimeError):
    """Grafana answered a row after the end of the window asked for."""


def _iso(ms) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(ms) // 1000))


def page(client, frm: int, to: int, limit: int = LIMIT) -> list:
    """One page of alert annotations between *frm* and *to* (ms, inclusive). Raises naming the
    window when Grafana does not answer, or answers a row after *to*."""
    frm = max(int(frm), EPOCH_START_MS)
    path = f"{ANNOTATIONS}?type=alert&from={frm}&to={int(to)}&limit={int(limit)}"
    got = client._get(path)
    if not got.get("ok"):
        raise ConnectionError(f"{ANNOTATIONS} from {_iso(frm)} to {_iso(to)}: "
                              f"{got.get('error') or 'no answer'}")
    body = got["response"].json()
    if not isinstance(body, list):
        raise ValueError(f"{ANNOTATIONS}: the answer is not a list")
    late = [r for r in body if int(r.get("time") or 0) > to]
    if late:
        raise OutsideWindow(f"{ANNOTATIONS} asked from {_iso(frm)} to {_iso(to)} answered "
                            f"annotation {late[0].get('id')} at {_iso(late[0]['time'])}, after "
                            "the window's end: Grafana did not apply the window, and the walk "
                            "stops rather than follow it")
    return body


def oldest(client, since_ms: int, now_ms: int, stats: dict):
    """A time at most a minute before the oldest row in [*since_ms*, *now_ms*], or None: the
    span halved until a minute wide, one row asked each time. Grafana answers newest first, so
    [lo, mid] answers a row exactly when one is in it; none below *lo* holds throughout."""
    lo = max(int(since_ms), EPOCH_START_MS)
    stats["probes"] += 1
    if not page(client, lo, now_ms, limit=1):
        return None
    hi = now_ms
    while hi - lo > MIN_SPAN_MS:
        mid = lo + (hi - lo) // 2
        stats["probes"] += 1
        if page(client, lo, mid, limit=1):
            hi = mid
        else:
            lo = mid + 1
    return lo


def window(client, frm: int, to: int, stats: dict) -> list:
    """Every annotation in [*frm*, *to*]: one page, or two halves of it while a page is full."""
    rows = page(client, frm, to)
    stats["pages"] += 1
    if len(rows) < LIMIT:
        return rows
    if to - frm <= MIN_SPAN_MS:
        raise Truncated(f"{ANNOTATIONS} answered {len(rows)} rows, its page limit, for the "
                        f"{(to - frm) // 1000} s from {_iso(frm)}: the read is truncated, and "
                        "nothing narrower is asked")
    stats["split"] += 1
    mid = frm + (to - frm) // 2
    return window(client, frm, mid, stats) + window(client, mid + 1, to, stats)


def walk(client, now_ms: int, since_ms: int = 0, stats: dict = None):
    """Yield each day's annotations, newest day first, back to the oldest Grafana holds (or
    *since_ms*), and a quiet stretch jumped as (the older row's time, the empty day's start,
    None). See the module's docstring for how the end is known."""
    stats = stats if stats is not None else {"pages": 0, "split": 0, "days": 0, "jumps": 0}
    to = now_ms
    while to > since_ms:
        frm = max(since_ms, to - DAY_MS + 1)
        rows = window(client, frm, to, stats)
        stats["days"] += 1
        if rows:
            yield frm, to, rows
            to = frm - 1
            continue
        if frm <= since_ms:
            return
        older = page(client, since_ms, frm - 1, limit=1)
        stats["pages"] += 1
        if not older:
            return
        stats["jumps"] += 1
        to = int(older[0]["time"])
        yield to, frm, None


def store_for(network: str) -> str:
    """The alerts reader's configuration store for *network* ("" or Default: the reader's
    own), which the reader's rows name too. Raises `ValueError` when *network* declared
    Grafana not applicable."""
    from modules import integration_groups as IG
    from modules.list_settings import is_default
    from modules.readers import grafana_alerts as G

    if not network or is_default(network):
        return G.READER.name
    gid = IG.combined_id(tuple(G.READER.per_group), network)
    if gid is None:
        raise ValueError(f"{network} declared Grafana not applicable; nothing to read")
    return IG.store_name(G.READER.name, gid)


def _say(line: str) -> None:
    print(line, flush=True)


def main(argv=None, client=None, now_ms: int = None, out=_say) -> int:
    from modules import alert_history as H

    ap = argparse.ArgumentParser(prog="nmas-alert-backfill",
                                 description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--network", default="",
                    help="read this network's Grafana (default: Default's)")
    ap.add_argument("--since", default="",
                    help="stop at this UTC day (YYYY-MM-DD); default: all Grafana holds")
    ap.add_argument("--dry-run", action="store_true", help="read and count; record nothing")
    args = ap.parse_args(argv)
    since_ms = 0
    if args.since:
        try:
            since_ms = calendar.timegm(time.strptime(args.since, "%Y-%m-%d")) * 1000
        except ValueError:
            ap.error(f"--since {args.since!r} is not a day (YYYY-MM-DD)")
    if client is None:
        from modules.integrations.grafana import GrafanaIntegration
        client = GrafanaIntegration(list_name=args.network)
    try:
        store = store_for(args.network)
    except ValueError as exc:
        out(f"nmas-alert-backfill: REFUSED: {exc}")
        return 2
    networks = H._networks().get(store) or ([args.network] if args.network else [])
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    stats = {"pages": 0, "split": 0, "days": 0, "jumps": 0, "probes": 0}
    total = {"rows": 0, "transitions": 0, "not_transitions": 0, "added": 0, "held": 0}
    oldest_at = None
    timeout = getattr(client, "timeout", None)
    try:
        began = time.monotonic()
        end = oldest(client, since_ms, now_ms, stats)
        per_ask = (time.monotonic() - began) / stats["probes"]
        if end is None:
            out(f"estimate: Grafana's {store} holds no alert annotations from "
                f"{_iso(max(since_ms, EPOCH_START_MS))} to {_iso(now_ms)} ({stats['probes']} ask); "
                "nothing to read")
            out("dry run: nothing recorded" if args.dry_run else "recorded 0, already held 0")
            return 0
        days = -(-(now_ms - end) // DAY_MS)
        out(f"estimate: Grafana's {store} holds alert annotations back to {_iso(end)} (found in "
            f"{stats['probes']} asks of one row, {per_ask:.2f} s each): at most {days} days to "
            f"read, a page each (more where a day is full, fewer across a quiet stretch), about "
            f"{days * per_ask:.0f} s at that rate; every request bound at "
            f"{timeout if timeout is not None else 'the client'}"
            f"{' s' if timeout is not None else ''}; the source is Grafana's annotations only, "
            "no device, Loki or Prometheus; no evidence pack is built")
        n = 0
        for frm, to, rows in walk(client, now_ms, end, stats):
            if rows is None:
                out(f"quiet from {_iso(frm)} to {_iso(to)}: no annotations, jumped")
                continue
            n += 1
            total["rows"] += len(rows)
            batch = []
            for a in rows:
                row = H.from_annotation(a, store, networks)
                if row is None:
                    total["not_transitions"] += 1
                    continue
                batch.append(row)
                oldest_at = min(oldest_at or row["at"], row["at"])
            total["transitions"] += len(batch)
            if not args.dry_run and batch:
                got = H.record(batch)
                if not got["ok"]:
                    out(f"nmas-alert-backfill: STOPPED: {got['error']}; {total['added']} added "
                        "before it")
                    return 1
                total["added"] += got["added"]
                total["held"] += got["held"]
            out(f"day {n} of at most {days}, {_iso(frm)} to {_iso(to)}: "
                f"{len(rows)} annotations, {len(batch)} transitions; so far {total['rows']} "
                f"annotations, {total['transitions']} transitions"
                + ("" if args.dry_run else f", {total['added']} recorded"))
    except (ConnectionError, ValueError, H.Refused) as exc:
        out(f"nmas-alert-backfill: STOPPED: {exc}; {total['added']} added before it")
        return 1
    except RuntimeError as exc:
        out(f"nmas-alert-backfill: REFUSED: {exc}; {total['added']} added before it")
        return 2
    out(f"read {total['rows']} annotations in {stats['pages']} pages ({stats['days']} days, "
        f"{stats['split']} split, {stats['jumps']} quiet stretches skipped) from {store}: "
        f"{total['transitions']} transitions, {total['not_transitions']} moves between normal "
        f"states left out; oldest {oldest_at or 'none'}")
    if args.dry_run:
        out("dry run: nothing recorded")
    else:
        out(f"recorded {total['added']}, already held {total['held']}")
    return 0



# ---------------------------------------------------------------------------- the job (C4274)

#: Each alert configuration's last run, by its store: who, when, how it ended and its lines
#: (`KEEP_LINES`). Owner-only and replaced whole (`filestore.write_atomic`).
RUNS_FILE = "alert_backfill_runs.json"
KIND = "alert backfill"
#: Its end announces `alerts` (`invalidation.ANNOUNCERS`), so History draws what it recorded.
ANNOUNCER = "alert-backfill"
#: A run's record keeps its estimate and its last lines: where it ended, and why.
KEEP_LINES = 4
#: The job's steps announce no more often than this: a day read is about half a second
#: (C1829, two days profiled at 0.47 s), and each announcement redraws every open card.
MOVED_EVERY_S = 2.0
PAGE = "/v2/monitoring/alerts/history?job={job}"


def _runs_path() -> str:
    from modules.config import DATA_DIR
    return os.path.join(DATA_DIR, RUNS_FILE)


def runs() -> dict:
    """``{"state": "ok" | "absent" | "unreadable", "error", "rows": {store: run}}``: each
    configuration's last run as `start` recorded it. A READ."""
    path = _runs_path()
    try:
        with open(path, encoding="utf-8") as fh:
            rows = json.load(fh)
    except FileNotFoundError:
        return {"state": "absent", "error": "", "rows": {}}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "error": f"{RUNS_FILE} could not be read: {exc}",
                "rows": {}}
    if not isinstance(rows, dict):
        return {"state": "unreadable", "error": f"{RUNS_FILE} holds no record of runs",
                "rows": {}}
    return {"state": "ok", "error": "", "rows": rows}


def _keep(store: str, run: dict) -> str:
    """*run* kept as *store*'s last, under the file's lock; "" or why it was not kept (an
    unreadable record is never overwritten)."""
    from modules.filestore import PathLock, write_atomic

    with PathLock(_runs_path):
        got = runs()
        if got["state"] == "unreadable":
            return got["error"]
        rows = dict(got["rows"], **{store: run})
        write_atomic(_runs_path(), json.dumps(rows, indent=1, sort_keys=True))
    return ""


def configurations() -> list:
    """``[(store, network)]``: each alert configuration the alerts reader reads, once, with the
    network whose client reads it ("" for Default's), Default's first (`integration_groups.
    groups`, as `alert_history._networks` lists them). Raises when the networks cannot be
    listed: the caller says it."""
    from modules import integration_groups as IG
    from modules.readers import grafana_alerts as G

    return [(IG.store_name(G.READER.name, g["id"]),
             "" if g["id"] == IG.DEFAULT_GROUP else g["list"])
            for g in IG.groups(tuple(G.READER.per_group))]


def running():
    """This process's running backfill job (`capture_job.card_jobs`), or None."""
    from modules.nsot import capture_job

    return next((j for j in capture_job.card_jobs()
                 if j["kind"] == KIND and j["state"] == "running"), None)


def _iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _run_one(store: str, network: str, actor: str, step: dict, moved) -> dict:
    """*store*'s backfill (`main`), each line said into *step*; its record kept."""
    lines = []

    def say(line):
        lines.append(line)
        step["words"] = line[:300]
        moved()

    try:
        code = main(["--network", network] if network else [], out=say)
    except (Exception, SystemExit) as exc:               # noqa: BLE001
        # SystemExit too: argparse's refusal exits, and a job's thread must still end.
        log.exception("alert backfill of %s failed", store)
        say(f"nmas-alert-backfill: STOPPED: {type(exc).__name__}: {exc}")
        code = 1
    step["result"] = "done" if code == 0 else "failed"
    kept = lines[:1] + lines[1:][-(KEEP_LINES - 1):]
    run = {"at": _iso_now(), "actor": actor, "network": network, "code": code,
           "lines": kept}
    why = _keep(store, run)
    if why:
        log.warning("alert backfill: %s's run was not recorded: %s", store, why)
    return dict(run, store=store, not_kept=why)


def start(actor: str) -> str:
    """Read Grafana's past in, for each alert configuration, as a job *actor* started: In
    progress lists it with History as its link, each configuration a step saying its latest
    line, and its end announces `alerts`. Raises `RuntimeError` naming the running one when a
    backfill already runs in this process (one press, one run; a second process's run reads
    the same rows and records nothing twice, `alert_history.record` being keyed)."""
    from modules import invalidation, op_progress
    from modules.nsot import capture_job

    now = running()
    if now:
        raise RuntimeError(f"a backfill {now['actor'] or 'Mercury'} started is still running")

    def work(_job_id):
        confs = configurations()
        steps = []
        op_progress.attach(tuple((s, f"Read {s}'s past in") for s, _n in confs), steps,
                           labels={s: "Read Grafana's past" for s, _n in confs})
        last = {"at": 0.0}

        def moved(force=False):
            if force or time.monotonic() - last["at"] >= MOVED_EVERY_S:
                last["at"] = time.monotonic()
                op_progress.moved()

        done = []
        for store, network in confs:
            step = {"step": store, "result": "running", "words": "", "at": _iso_now()}
            steps.append(step)
            moved(force=True)
            done.append(_run_one(store, network, actor, step, moved))
            moved(force=True)
        failed = [r for r in done if r["code"] != 0]
        return {"ok": not failed and bool(done), "runs": done,
                "error": "; ".join(f"{r['store']}: {r['lines'][-1] if r['lines'] else ''}"
                                   for r in failed)
                         or ("" if done else "no alert configuration is read by the alerts "
                                         "reader, so there is no Grafana to read")}

    return capture_job.start("", "Read Grafana's alert history in", actor, work, kind=KIND,
                             page=PAGE, announce_keys=invalidation.ANNOUNCERS[ANNOUNCER],
                             announcer=ANNOUNCER)


def summary(job: str = "") -> dict:
    """What History says of Grafana's past, and only what it draws: each configuration's last
    run (``never`` when none is recorded), the running job's latest line, and *job*'s end when
    In progress opened History on it. A READ of the record and this process's jobs."""
    from modules import op_progress
    from modules.nsot import capture_job

    got = runs()
    rows, listed = [], ""
    try:
        confs = configurations()
    except Exception as exc:                             # noqa: BLE001
        confs, listed = [], f"the alert configurations could not be listed ({exc})"
    for store, _network in confs:
        r = got["rows"].get(store) or {}
        state = "never" if not r else ("done" if r.get("code") == 0 else "failed")
        rows.append({"store": store, "state": state, "at": r.get("at", ""),
                     "actor": r.get("actor", ""), "last": (r.get("lines") or [""])[-1]})
    now = running()
    if now:
        newest = ((op_progress.run_of(now["job"]) or {}).get("steps") or [{}])[-1]
        now = {"actor": now.get("actor", ""), "store": newest.get("step", ""),
               "line": newest.get("words") or "finding how far back Grafana holds"}
    opened = capture_job.get(job) if capture_job.job_id(job) else None
    if opened and opened.get("kind") == KIND:
        payload = opened.get("payload") or {}
        opened = {"job": opened["job"], "state": opened["state"], "error": opened["error"],
                  "payload": {"ok": payload.get("ok"), "error": payload.get("error", "")}}
    else:
        opened = None
    return {"record": {"state": got["state"], "error": got["error"]}, "rows": rows,
            "listed": listed, "running": now, "opened": opened,
            "offer": (not now and got["state"] != "unreadable"
                      and any(r["state"] != "done" for r in rows))}
