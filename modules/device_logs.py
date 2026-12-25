"""A device's LOGS, for the device page's Logs tab (NSOT_GUI_BRIEF 3.3; step 4):
what the device sent to syslog, as Loki holds it. Read from LOKI, never from
the device, so it adds no session to one.

**One device's lines are matched by the device's own name** (`logging
origin-id hostname`, the anchored `\\s<host>:\\s`), exactly as
`scripts/nmas-heartbeat-rules` matches them, never by rsyslog's hostname
field (C13).

**Heartbeats are folded, by their exact line form**, into one count and the
time of the last: twelve an hour would crowd out everything else. They are
excluded by `HEARTBEAT_LINE`, never by the marker, because an EEM error about
the applet NAMES the marker and is exactly the line a person needs to see
(C21: counting a line that merely contains the marker read a broken applet's
own error as a sign of life).

**Times**: each line is drawn at the time the NMAS RECEIVED it (Loki's); the
device's own timestamp is shown beside it, and one IOS marks unsynchronised
(`*`) is said, because a device whose clock is wrong (s3's ran days behind,
2026-10-01) prints a time that means nothing.
"""

import logging
import re
import time

log = logging.getLogger(__name__)

MARKER = "NMAS-HEARTBEAT"
HEARTBEAT_LINE = r"%HA_EM-\d-LOG: " + re.escape(MARKER) + ": " + re.escape(MARKER)
#: The window and the page size. A cut list says it is cut.
WINDOW_HOURS = 24
LIMIT = 100
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
#: A mnemonic's facility and sub-facilities, in mixed case: IOS writes OSPFv3's adjacency
#: change as `%OSPFv3-5-ADJCHG` (C1813, C1322); the mnemonic after the severity is upper case.
#: Every mnemonic pattern is built from this one (tests/test_device_logs.py scans for others).
FACILITY = r"[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*"


def mnemonic(severity: str = "[0-7]") -> str:
    """A mnemonic's pattern without its `%`, its severity *severity* (a character class)."""
    return f"{FACILITY}-{severity}-[A-Z0-9_]+"


_MESSAGE = re.compile(
    r"^(?P<devts>\*?\.?[A-Z][a-z]{2}\s+\d+\s+[\d:.]+(?:\s+[A-Z]{3,4})?):\s+"
    rf"(?P<mnemonic>%{FACILITY}-(?P<sev>[0-7])-[A-Z0-9_]+):?\s*(?P<text>.*)$")
SEVERITY = {0: "emergency", 1: "alert", 2: "critical", 3: "error", 4: "warning",
            5: "notice", 6: "informational", 7: "debug"}
#: The same fields as a LogQL `regexp` stage, for counting the whole fleet in one query (the
#: Logs view, C652): the device's own name before its timestamp (`dev`), and the mnemonic
#: (`mn`, its severity the digit inside it). A line it does not match has neither label.
LOGQL_FIELDS = (r"\s(?P<dev>[A-Za-z][A-Za-z0-9._-]*):\s+\*?\.?[A-Z][a-z]{2}\s+\d+\s+[\d:.]+"
                r"(?:\s+[A-Z]{3,4})?:\s+(?P<mn>%" + mnemonic() + ")")
_MN_SEV = re.compile(r"-([0-7])-[A-Z0-9_]+$")


def mnemonic_severity(mnemonic: str):
    """The severity a mnemonic carries (``%LINK-3-UPDOWN`` is 3), or None."""
    m = _MN_SEV.search(mnemonic or "")
    return int(m.group(1)) if m else None


def host_pattern(hostname: str) -> str:
    return r"\s" + re.escape(hostname) + r":\s"


#: C820: the syslog JOB is MEASURED, never named in the product (a job's name is the log
#: shipper's configuration's choice, so each network names its own). It is every job whose
#: lines carry a device's syslog form (`LOGQL_FIELDS`: the device's own name, its timestamp
#: and a mnemonic) in Loki's last JOB_WINDOW_HOURS: ONE count by job across what Loki holds,
#: the way F3's builder takes its jobs from Loki rather than from a list (0.12 s on the lab's
#: Loki, which answered its one syslog job with 3,699 lines in 24 h, measured 2026-10-16).
#: Asked at most every LABEL_ASK_EVERY seconds for each Loki; a failed ask is not remembered,
#: and an ask that fails or finds none keeps the jobs last found (a stored answer keeps its
#: last good value). No setting: the store answers the question, so nothing is kept in step.
JOB_WINDOW_HOURS = 24
_JOBS = {}


#: The job Mercury's own journal reaches Loki under (scripts/host-steps/c1836-flask-app-journal.sh):
#: never a device's log, so the device reads leave it out (C2124).
OWN_JOB = "mercury"


class NoSyslogJob(RuntimeError):
    """Loki holds no device's syslog line in the window, or could not be asked which job does:
    its words say which, for the page that could not draw the lines."""


def job_query(hours: int = JOB_WINDOW_HOURS) -> str:
    """The count by job of every line carrying a device's syslog form, Mercury's own journal
    left out (C2124: an app line quoting a device's line is not that device's log)."""
    return (f'sum by (job) (count_over_time({{job=~".+", job!="{OWN_JOB}"}} |~ `{LOGQL_FIELDS}` '
            f"[{int(hours)}h]))")


def syslog_jobs(client=None, now: float = None) -> list:
    """The jobs holding the devices' syslog in *client*'s Loki (the installation's by
    default), sorted. Raises `NoSyslogJob` naming why when none is known. Remembered per Loki
    (its address) for LABEL_ASK_EVERY seconds."""
    now = time.time() if now is None else now
    if client is None:
        from modules.integrations.loki import LokiIntegration

        client = LokiIntegration()
    held = _JOBS.get(client.url) or {}
    if held.get("asked") is not None and now - held["asked"] < LABEL_ASK_EVERY:
        if held.get("jobs"):
            return list(held["jobs"])
        raise NoSyslogJob(held.get("why") or "no syslog job is known")
    r = client._get("loki/api/v1/query", query=job_query(), time=str(int(now)))  # noqa: SLF001
    if not r.get("ok"):
        from modules.integrations.base import error_words
        why = (f"Loki could not be asked which job holds the devices' syslog: "
               f"{error_words(r)}")
    else:
        try:
            rows = (r["response"].json().get("data") or {}).get("result") or []
        except (ValueError, AttributeError) as exc:
            rows, why = None, f"Loki's answer on which job holds the devices' syslog could not " \
                              f"be read: {exc}"
        if rows is not None:
            found = sorted({(row.get("metric") or {}).get("job") for row in rows
                            if isinstance(row, dict) and (row.get("metric") or {}).get("job")})
            why = (f"no job in Loki holds a device's syslog line (a device's own name, its time "
                   f"and a mnemonic) in the last {JOB_WINDOW_HOURS} h")
            if found:
                _JOBS[client.url] = {"jobs": found, "asked": now, "why": ""}
                return list(found)
            if not held.get("jobs"):
                _JOBS[client.url] = {"jobs": [], "asked": now, "why": why}
    if held.get("jobs"):
        log.warning("device_logs: %s; keeping the jobs last found, %s", why, held["jobs"])
        return list(held["jobs"])
    raise NoSyslogJob(why)


def job_matcher(client=None, now: float = None) -> str:
    """The stream selector's job matcher for the devices' syslog, as F3's `history_ask.matcher`
    builds it: an equality for one job, an alternation for several, each value one token.
    Raises `NoSyslogJob`."""
    from modules.history_ask import matcher

    return matcher("job", syslog_jobs(client, now=now))


#: C722: Alloy labels each line with its `device` (the same pattern as LOGQL_FIELDS, set by
#: scripts/host-steps/c722-device-label.sh) from the moment that step ran. When that was is
#: MEASURED, as Loki's first labelled line, and asked again at most this often (seconds).
LABEL_ASK_EVERY = 3600
_LABEL = {"since": None, "asked": None}


def label_since(now: float = None, ask=None):
    """When the first `device`-labelled line reached Loki (epoch seconds), within Loki's 30-day
    query limit; None when none is held or Loki could not say (then every window is read by the
    line regex, which matches labelled and unlabelled lines alike). *ask(query, start, end)*
    returns Loki's answer (`LokiIntegration._get`'s), for tests."""
    now = time.time() if now is None else now
    if _LABEL["asked"] is not None and now - _LABEL["asked"] < LABEL_ASK_EVERY:
        return _LABEL["since"]
    start, end = int((now - 30 * 86400) * 1e9), int(now * 1e9)
    loki = None
    if ask is None:
        from modules.integrations.loki import LokiIntegration

        loki = LokiIntegration()
        if not loki.is_configured():
            return None
    try:
        query = f'{{{job_matcher(loki, now=now)}, device=~".+"}}'
    except NoSyslogJob as exc:
        log.warning("device_logs: when the device label began could not be asked: %s", exc)
        return None                           # not remembered: asked again next time
    if ask is None:
        r = loki._get("loki/api/v1/query_range", query=query, limit=1, start=start,  # noqa: SLF001
                      end=end, direction="forward")
    else:
        r = ask(query, start, end)
    if not r.get("ok"):
        log.warning("device_logs: when the device label began could not be asked: %s",
                    r.get("error"))
        return None                           # not remembered: asked again next time
    try:
        streams = (r["response"].json().get("data") or {}).get("result") or []
    except (ValueError, AttributeError) as exc:
        log.warning("device_logs: Loki's answer on the device label could not be read: %s", exc)
        return None
    stamps = [int(ns) for s in streams for ns, _l in s.get("values") or []]
    _LABEL.update(since=min(stamps) / 1e9 if stamps else None, asked=now)
    return _LABEL["since"]


def selector(hostname: str, start: float = None, client=None) -> str:
    """This device's lines over a window from *start* (epoch seconds). By its `device` label
    when the window starts after the label began (C722); otherwise by the line itself: the
    substring stage first is only for Loki's cost, the anchored regex is the match (a prefix of
    another name never matches), and it reads labelled and unlabelled lines alike. The job is
    *client*'s Loki's syslog job (`syslog_jobs`); raises `NoSyslogJob` when none is known."""
    job = job_matcher(client)
    if start is not None:
        since = label_since(now=None)
        if since is not None and start >= since:
            return f'{{{job}, device="{hostname}"}}'
    return f'{{{job}}} |= "{hostname}:" |~ `{host_pattern(hostname)}`'


def _kind(sev):
    if sev is None:
        return "muted"
    return "danger" if sev <= 3 else "warn" if sev == 4 else "muted"


#: C1069 (the operator, W2): IOS sends a link coming UP at its error level (``%LINK-3-UPDOWN:
#: Interface Gi2, changed state to up``), which drew red beside the line that said the link
#: was back. That one mnemonic's "changed state to up" keeps the device's own level word and
#: is drawn muted; its "down", and every other line at error, stay red.
_LINK_UP = re.compile(r"\bchanged state to up\.?\s*$")


def _line_kind(mnemonic: str, sev, text: str) -> str:
    if mnemonic == "%LINK-3-UPDOWN" and _LINK_UP.search(text or ""):
        return "muted"
    return _kind(sev)


def parse(line: str, hostname: str) -> dict:
    """``{devts, unsync, mnemonic, sev, sev_word, kind, text}`` for one line.
    A line with no mnemonic keeps its text whole, never dropped."""
    m = re.search(host_pattern(hostname), line)
    rest = line[m.end():] if m else line
    mm = _MESSAGE.match(rest)
    if not mm:
        return {"devts": "", "unsync": False, "mnemonic": "", "sev": None, "sev_word": "",
                "kind": "muted", "text": rest}
    sev = int(mm.group("sev"))
    return {"devts": mm.group("devts").lstrip("*."), "unsync": mm.group("devts").startswith("*"),
            "mnemonic": mm.group("mnemonic"), "sev": sev, "sev_word": SEVERITY[sev],
            "kind": _line_kind(mm.group("mnemonic"), sev, mm.group("text")),
            "text": mm.group("text")}


def _iso(ns) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(ns) / 1e9))


#: C342: the lines in which a device says its configuration changed or it restarted, by Cisco
#: IOS's own mnemonics (the product's devices), never a lab's: configured from a terminal
#: (CONFIG_I) or programmatically (CONFIG_P), a command the configuration logger recorded
#: (CFGLOG_LOGGEDCMD), and a restart or a reload requested.
CHANGE_MNEMONICS = ("%SYS-5-CONFIG_I", "%SYS-5-CONFIG_P", "%PARSER-5-CFGLOG_LOGGEDCMD",
                    "%SYS-5-RESTART", "%SYS-5-RELOAD")
CHANGE_PATTERN = "(?:" + "|".join(re.escape(m) for m in CHANGE_MNEMONICS) + "):"
#: The page and the longest window the drift row asks over: Loki's own longest ask is 30 days
#: (its default `max_query_length`, 721 h), as `label_since` asks.
CHANGE_LIMIT = 50
CHANGE_MAX_DAYS = 30


def change_lines(dev: dict, since: float = None, *, now: float = None) -> dict:
    """What the device's own log says about when and how it changed (C342, the device page's
    drift row): its configuration and restart lines (`CHANGE_MNEMONICS`) from *since* (epoch
    seconds: the moment its golden was recorded) to now, newest first, at most `CHANGE_LIMIT`.
    Each line is masked and drawn at the time Mercury RECEIVED it, the device's own time beside
    it (never the device clock, never its uptime). A window longer than Loki is asked over
    starts `CHANGE_MAX_DAYS` back and says so (`capped`). A page returned full is cut and says
    so. Never raises: Loki unconfigured, unaskable or unreadable is its own answer (`error`),
    never "no lines". One device, read from Loki on a person's request; nothing reaches the
    device."""
    from modules.integrations.loki import LokiIntegration
    from modules.redact import redact_text

    host = dev.get("hostname", "")
    now = time.time() if now is None else now
    floor = now - CHANGE_MAX_DAYS * 86400
    start = floor if since is None or since < floor else since
    view = {"configured": True, "error": "", "lines": [], "cut": False, "limit": CHANGE_LIMIT,
            "start_iso": _iso(int(start * 1e9)), "capped": since is None or since < floor,
            "max_days": CHANGE_MAX_DAYS, "unsync": 0}
    if not _NAME.match(host or ""):
        view["error"] = f"the name {host!r} cannot be matched safely in a log query"
        return view
    loki = LokiIntegration()
    if not loki.is_configured():
        view["configured"] = False
        return view
    try:
        sel = selector(host, start=start, client=loki)
    except NoSyslogJob as exc:
        view["error"] = f"the syslog job could not be found: {exc}"
        return view
    r = loki._get("loki/api/v1/query_range", query=f"{sel} |~ `{CHANGE_PATTERN}`",  # noqa: SLF001
                  limit=CHANGE_LIMIT, start=int(start * 1e9), end=int(now * 1e9),
                  direction="backward")
    if not r.get("ok"):
        from modules.integrations.base import error_words
        view["error"] = f"Loki could not be asked: {error_words(r)}"
        return view
    try:
        streams = (r["response"].json().get("data") or {}).get("result") or []
    except (ValueError, AttributeError) as exc:
        view["error"] = f"Loki's answer could not be read: {exc}"
        return view
    rows = []
    for stream in streams:
        for ns, line in stream.get("values") or []:
            row = parse(redact_text(line), host)
            row.update(ns=int(ns), at_iso=_iso(ns), skew=skew_words(row["devts"], ns))
            rows.append(row)
    rows.sort(key=lambda x: x["ns"], reverse=True)
    view["lines"] = rows[:CHANGE_LIMIT]
    view["cut"] = len(rows) >= CHANGE_LIMIT
    view["unsync"] = sum(1 for x in view["lines"] if x["unsync"])
    return view


def ask_lines(loki, query: str, since: float, until: float, limit: int,
              direction: str = "backward") -> dict:
    """The lines LogQL *query* matches from *since* to *until* (epoch seconds), oldest first,
    masked: ``{"error", "lines": [{"line", "at", "epoch"}], "cut"}``, *cut* when Loki returned
    a full page of *limit*. The one read of a line query that errdisable's port problem and
    known noise share (C534). Never raises: unaskable or unreadable is its error, never "no
    lines"."""
    from modules.redact import redact_text

    out = {"error": "", "lines": [], "cut": False}
    r = loki._get("loki/api/v1/query_range", query=query, limit=limit,  # noqa: SLF001
                  start=int(since * 1e9), end=int(until * 1e9), direction=direction)
    if not r.get("ok"):
        return dict(out, error=f"Loki could not be asked: {r.get('error')}")
    try:
        streams = (r["response"].json().get("data") or {}).get("result") or []
    except (ValueError, AttributeError) as exc:
        return dict(out, error=f"Loki's answer could not be read: {exc}")
    rows = [{"line": redact_text(line), "epoch": int(ns) / 1e9, "at": _iso(int(ns))}
            for s in streams for ns, line in s.get("values") or []]
    rows.sort(key=lambda x: x["epoch"])
    return dict(out, lines=rows, cut=len(rows) >= limit)


def lines_held(dev: dict, start: float, end: float) -> dict:
    """How many lines of the device Loki holds from *start* to *end* (epoch seconds):
    ``{"configured", "error", "count"}``, *count* None when it could not be asked. It is what
    makes "no configuration change was logged then" a finding (`modules/heal/seen_before.py`):
    a log that holds nothing of the device from a window cannot say nothing changed in it. One
    count over the window, asked at its end; never raises, and nothing reaches the device."""
    from modules.integrations.loki import LokiIntegration

    host = dev.get("hostname", "")
    out = {"configured": True, "error": "", "count": None}
    if not _NAME.match(host or ""):
        return dict(out, error=f"the name {host!r} cannot be matched safely in a log query")
    loki = LokiIntegration()
    if not loki.is_configured():
        return dict(out, configured=False, error="Loki is not configured")
    try:
        sel = selector(host, start=start, client=loki)
    except NoSyslogJob as exc:
        return dict(out, error=f"the syslog job could not be found: {exc}")
    span = max(1, int(end - start))
    r = loki._get("loki/api/v1/query",  # noqa: SLF001
                  query=f"sum(count_over_time({sel} [{span}s]))", time=int(end * 1e9))
    if not r.get("ok"):
        from modules.integrations.base import error_words
        return dict(out, error=f"Loki could not be asked: {error_words(r)}")
    try:
        rows = (r["response"].json().get("data") or {}).get("result") or []
        return dict(out, count=int(float(rows[0]["value"][1])) if rows else 0)
    except (ValueError, AttributeError, KeyError, IndexError, TypeError) as exc:
        return dict(out, error=f"Loki's answer could not be read: {exc}")


_DEVTS = re.compile(r"^(?P<mon>[A-Z][a-z]{2})\s+(?P<day>\d+)\s+(?P<h>\d+):(?P<m>\d+):(?P<s>\d+)"
                    r"(?:\.\d+)?(?:\s+(?P<zone>[A-Z]{3,4}))?$")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
#: Below this the device's time and the receipt agree as far as delivery can tell.
SKEW_SAID_PAST_S = 60


def skew_words(devts: str, ns) -> str:
    """C1794: how far a line's device time is from when Mercury received it ("34.3 h behind"),
    measured line by line, never assumed; "" when the two agree within a minute or the
    device time cannot be compared. IOS names no year, so the year is the one nearest the
    receipt; a line with no zone is read as UTC (IOS's default) and says so, and a zone other
    than UTC or GMT is not converted."""
    import calendar

    m = _DEVTS.match((devts or "").strip())
    if not m or not ns or m.group("mon") not in _MONTHS:
        return ""
    zone = m.group("zone") or ""
    if zone and zone not in ("UTC", "GMT"):
        return ""
    got = int(ns) / 1e9
    year = time.gmtime(got).tm_year
    try:
        dev = min((calendar.timegm((y, _MONTHS.index(m.group("mon")) + 1, int(m.group("day")),
                                    int(m.group("h")), int(m.group("m")), int(m.group("s"))))
                   for y in (year - 1, year, year + 1)), key=lambda t: abs(got - t))
    except (ValueError, OverflowError):
        return ""
    d = got - dev
    if abs(d) < SKEW_SAID_PAST_S:
        return ""
    a = abs(d)
    size = (f"{round(a / 60)} min" if a < 5400 else f"{a / 3600:.1f} h" if a < 172800
            else f"{a / 86400:.1f} d")
    return f"{size} {'behind' if d > 0 else 'ahead'}" + ("" if zone else ", read as UTC")


def _held_row(e: dict) -> dict:
    """A buffer line (modules/logs_buffer.py) as the tab and the drift row draw it."""
    sev = e.get("sev")
    return {"ns": int(e.get("ns") or 0), "at_iso": e.get("at", ""), "devts": e.get("devts", ""),
            "skew": skew_words(e.get("devts", ""), e.get("ns")),
            "unsync": bool(e.get("unsync")), "mnemonic": e.get("mn", ""), "sev": sev,
            "sev_word": SEVERITY.get(sev, "") if sev is not None else "",
            "kind": _line_kind(e.get("mn", ""), sev, e.get("text", "")),
            "text": e.get("text", "")}


#: What makes two log lines one (C3452; the GUI review's item 4, approved 2026-11-13: "identical
#: adjacent lines one "×N" row"): the same device, mnemonic, severity and words; their times
#: aside. The sidebar's tail names a line's device (``dev``) and mnemonic (``mn``); a device's
#: own lines (``mnemonic``) name no device, all being one device's.
LINE_FIELDS = ("dev", "mn", "mnemonic", "sev", "text")
#: C3522 (the review's LG2; the recommended option taken under the standing approval,
#: 2026-12-08): lines ALIKE but for their numbers fold too, so a device's 57
#: `%DBAL-4-DELAYED_BATCH` lines, each with its own counters, are one row; the run says its
#: lines are alike, never that they are one line.
_DIGITS = re.compile(r"\d+")


def _shape(text) -> str:
    """*text* with every run of digits one ``#``: what two alike lines share."""
    return _DIGITS.sub("#", str(text or ""))


def _line_key(line: dict) -> tuple:
    return tuple(_shape(line.get(f)) if f == "text" else line.get(f) for f in LINE_FIELDS)


def same_line(a: dict, b: dict) -> bool:
    """Whether log line *b* repeats *a*, its time aside, or is alike to it but for its numbers
    (`LINE_FIELDS`, the words compared with their digits masked, C3522)."""
    return _line_key(a) == _line_key(b)


def line_runs(lines: list, across: bool = False) -> list:
    """*lines* (in a log table's order, newest first) as runs of identical adjacent lines, by
    History's one grouping (`history_sources.runs`, with `same_line`): each ``{"lines", "n",
    "key"}``, every line in exactly one run and in order, so the table's counts stay counts
    of lines. A run of one is drawn as its line; a longer one as one row, "×N" with its first
    and last times, opening to each line. ``key`` is the run's device and a digest of its
    words' sameness, never a time, so neither a newer repeat joining the run nor its oldest line leaving
    the tail's window changes it (C3524: keyed by the oldest line's time, an opened run closed
    when that line aged out), and the live merge keeps an opened run open; unique on the table
    (an older run of the same words takes ``-2``, counted from the newest).

    *across* (Monitoring › Logs, the UX fork's step 10c, board monitoring-logs): every copy of
    a line in *lines* is one run, wherever the copies fall, at its newest copy's place; the
    runs keep the table's order by their newest line, and each run's lines theirs."""
    import zlib

    from modules import history_sources

    if across:
        groups = {}
        for line in lines or []:
            groups.setdefault(_line_key(line), []).append(line)
        found = list(groups.values())
    else:
        found = history_sources.runs(lines, alike=same_line)
    out, seen = [], {}
    for run in found:
        old = run[-1]
        # Its sameness (`_line_key`: digits masked), so the run keeps its key whichever of
        # its alike lines is the oldest still in the window.
        words = "\n".join(str(v) for v in _line_key(old))
        key = re.sub(r"[^A-Za-z0-9_.-]+", "-", f"{old.get('dev') or ''}"
                     f"-{zlib.crc32(words.encode('utf-8')):08x}").strip("-")
        seen[key] = seen.get(key, 0) + 1
        # ``alike``: its lines' words differ in their numbers (C3522), so the row says so.
        out.append({"lines": run, "n": len(run),
                    "alike": len({str(l.get("text") or "") for l in run}) > 1,
                    "key": key if seen[key] == 1 else f"{key}-{seen[key]}"})
    return out


def _held_words(h: dict, kind: str, start: float = None) -> dict:
    """What a view says about the buffer it drew: its age (``value_at``), its last refresh
    (``failed``), and ``loading`` with ``from_iso`` while the background has not yet read back
    to *start* (the kind's whole horizon when none)."""
    c = (h.get("cover") or {}).get(kind) or {}
    reach = c.get("reach")
    short = (not c.get("whole")) if start is None else bool(reach) and reach > start + 1
    return {"state": h.get("state"), "value_at": h.get("value_at", ""),
            "failed": h.get("failed", ""), "stale": h.get("stale", ""),
            "from_iso": _iso(int(reach * 1e9)) if reach else "",
            "loading": h.get("state") == "ok" and short}


def held_tab(list_name: str, dev: dict, *, now: float = None) -> dict:
    """The Logs tab's view from the device's buffer, which the `logs-tail` reader keeps (C3166:
    no page load waits on Loki): `for_device`'s shape, and ``held``, what the buffer is and how
    old. Never raises and never asks Loki; a buffer not yet read, or one still reading back, is
    said, never drawn as a quiet device."""
    from modules import logs_buffer

    host = dev.get("hostname", "")
    view = {"configured": True, "errors": [], "lines": [], "cut": False, "heartbeat": None,
            "window_hours": WINDOW_HOURS, "limit": LIMIT, "unsync": 0, "held": {}}
    if not _NAME.match(host or ""):
        view["errors"].append(f"the name {host!r} cannot be matched safely in a log query")
        return view
    h = logs_buffer.held(list_name, host, now=now)
    view["held"] = _held_words(h, "lines")
    if h["state"] == "not_configured":
        view["configured"] = False
        return view
    if h["state"] in ("not_applicable", "unreadable"):
        view["errors"].append(f"The logs reader's buffer cannot be read: {h['why']}")
        return view
    if h["state"] != "ok":
        return view
    rows = [_held_row(e) for e in h["lines"]]
    view["lines"] = rows[:LIMIT]
    view["cut"] = len(rows) > LIMIT
    view["unsync"] = sum(1 for r in view["lines"] if r["unsync"])
    beats = h["cover"].get("beats") or {}
    if beats.get("to"):
        view["heartbeat"] = {"count": len(h["beats"]),
                             "last_iso": _iso(max(h["beats"])) if h["beats"] else "",
                             "loading": not beats.get("whole"),
                             "from_iso": _iso(int(beats["reach"] * 1e9)) if beats.get("reach")
                             else ""}
    return view


def held_changes(list_name: str, dev: dict, since: float = None, *, now: float = None) -> dict:
    """`change_lines`' view from the device's buffer (C3166): its configuration and restart
    lines from *since* (its golden's time) to the buffer's read, newest first, at most
    `CHANGE_LIMIT`, and ``held``: the buffer's age, and ``loading`` while the buffer does not
    yet reach back to *since* (the background is reading back; the part redraws when it has).
    Never raises and never asks Loki."""
    from modules import logs_buffer

    host = dev.get("hostname", "")
    now = time.time() if now is None else now
    floor = now - CHANGE_MAX_DAYS * 86400
    start = floor if since is None or since < floor else since
    view = {"configured": True, "error": "", "lines": [], "cut": False, "limit": CHANGE_LIMIT,
            "start_iso": _iso(int(start * 1e9)), "capped": since is None or since < floor,
            "max_days": CHANGE_MAX_DAYS, "unsync": 0, "held": {}}
    if not _NAME.match(host or ""):
        view["error"] = f"the name {host!r} cannot be matched safely in a log query"
        return view
    h = logs_buffer.held(list_name, host, now=now)
    view["held"] = _held_words(h, "changes", start)
    if h["state"] == "not_configured":
        view["configured"] = False
        return view
    if h["state"] in ("not_applicable", "unreadable"):
        view["error"] = f"the logs reader's buffer cannot be read: {h['why']}"
        return view
    if h["state"] != "ok":
        return view
    c = h["cover"].get("changes") or {}
    rows = [_held_row(e) for e in h["changes"] if int(e.get("ns") or 0) >= int(start * 1e9)]
    view["lines"] = rows[:CHANGE_LIMIT]
    # More than are held: the device's list is full and its oldest is after *start*.
    view["cut"] = len(rows) > CHANGE_LIMIT or (bool(c.get("full")) and
                                               (c.get("from") or 0) > start)
    view["unsync"] = sum(1 for x in view["lines"] if x["unsync"])
    return view


def for_device(dev: dict, *, now: float = None) -> dict:
    """The Logs tab's view. Never raises; a source that could not be read is
    said, never drawn as a quiet device."""
    from modules.integrations.loki import LokiIntegration
    from modules.redact import redact_text

    host = dev.get("hostname", "")
    view = {"configured": True, "errors": [], "lines": [], "cut": False,
            "heartbeat": None, "window_hours": WINDOW_HOURS, "limit": LIMIT, "unsync": 0}
    if not _NAME.match(host or ""):
        view["errors"].append(f"the name {host!r} cannot be matched safely in a log query")
        return view
    loki = LokiIntegration()
    if not loki.is_configured():
        view["configured"] = False
        return view
    now = now if now is not None else time.time()
    start, end = int((now - WINDOW_HOURS * 3600) * 1e9), int(now * 1e9)
    try:
        sel = selector(host, start=now - WINDOW_HOURS * 3600, client=loki)
    except NoSyslogJob as exc:
        view["errors"].append(f"The syslog job could not be found: {exc}")
        return view

    def ask(path, query, **extra):
        r = loki._get(path, query=query, **extra)
        if not r.get("ok"):
            view["errors"].append(f"Loki could not be asked: {r.get('error')}")
            return None
        try:
            return (r["response"].json().get("data") or {}).get("result") or []
        except ValueError as exc:
            view["errors"].append(f"Loki's answer could not be read: {exc}")
            return None

    streams = ask("loki/api/v1/query_range", f"{sel} !~ `{HEARTBEAT_LINE}`",
                  limit=LIMIT, start=start, end=end, direction="backward")
    if streams is None:
        return view
    rows = []
    for stream in streams:
        for ns, line in stream.get("values") or []:
            row = parse(redact_text(line), host)
            row.update(ns=int(ns), at_iso=_iso(ns), skew=skew_words(row["devts"], ns))
            rows.append(row)
    rows.sort(key=lambda r: r["ns"], reverse=True)
    view["lines"] = rows[:LIMIT]
    view["cut"] = len(rows) >= LIMIT
    view["unsync"] = sum(1 for r in view["lines"] if r["unsync"])

    last = ask("loki/api/v1/query_range", f"{sel} |~ `{HEARTBEAT_LINE}`",
               limit=1, start=start, end=end, direction="backward")
    count = ask("loki/api/v1/query",
                f"sum(count_over_time({sel} |~ `{HEARTBEAT_LINE}` [{WINDOW_HOURS}h]))",
                time=end)
    if last is not None and count is not None:
        stamps = [int(ns) for s in last for ns, _l in s.get("values") or []]
        try:
            n = int(float(count[0]["value"][1])) if count else 0
        except (KeyError, IndexError, ValueError, TypeError):
            n = 0
        view["heartbeat"] = {"count": n, "last_iso": _iso(max(stamps)) if stamps else ""}
    return view
