"""routes/v2.py — the redesign's pages beyond the device page (option A,
approved 2026-09-30): the landing page (Needs attention) and Help > About.

Every route here is a READ under the strict policy, drawn from what the app
already computes: Needs attention is `attention.needs_attention()`, masked on
the way out (`outbound.mask_payload`; today's JSON `/attention` did the same until it left at
7.8, P7-27); About's version is
`routes.health.version_facts()`, the one composition (its JSON form, `/health/version`, left
with today's status bar at 7.8);
whether the running commit is what is pushed is the `app-pushed` reader.
"""

import logging
from modules import words as W
import os
import re
import subprocess

from flask import Blueprint, render_template, request
from modules.outbound import no_store
from html import escape

from routes.device_v2 import _strict, _who

log = logging.getLogger(__name__)

bp = Blueprint("v2", __name__, url_prefix="/v2")

@bp.app_template_filter("one_run")
def one_run(steps, name, label="Progress", device=True, op="") -> dict:
    """A one-device operation's steps (`device_actions.job_steps`) as THE stepper's card
    (`run_stepper.single`), for `run_stepper(c.steps | one_run(c.host, 'Deploy progress'))`;
    *device* False for a device with no page to link to yet; *op* the operation whose declared
    stages it is drawn as (`device_actions.job_stages`, C3163), when it declares them."""
    from modules import device_actions, run_stepper
    return run_stepper.single(steps or [], name, label, device=bool(device),
                              declared=device_actions.job_stages(op) if op else None)


@bp.app_template_filter("took")
def took(seconds) -> str:
    """How long a step took, or has run: its seconds as measured under a minute (``4.6 s``), a
    person's words past it (`run_stepper.duration_words`; C4593: a device waited for since
    October read "6107306 s")."""
    from modules import run_stepper
    return f"{seconds} s" if seconds < 60 else run_stepper.duration_words(seconds)


@bp.app_template_filter("window_words")
def window_words(window) -> str:
    """A kept range's words beside its from and to (an evidence pack's logs window): its
    length, as a pack built since C3290 keeps it. A pack built before kept the range itself in
    UTC's words ("21 Oct 01:00 to 21 Oct 03:00 UTC", C3415), which its from and to already
    draw in the viewer's zone; its length is drawn from them instead, the record unchanged."""
    from modules.history_ask import duration_words
    window = window if isinstance(window, dict) else {}
    words = str(window.get("words") or "")
    if not words.endswith(" UTC"):
        return words
    start, end = instant(window.get("from")), instant(window.get("to"))
    return duration_words(end - start) if start is not None and end is not None else ""


@bp.app_template_filter("verify_verdict")
def verify_verdict(checks) -> dict:
    """A receipt's checks as THE verify verdict (`preview_confirm.verify_verdict`, C1541): the
    batch card draws the receipt's own decision, the one the device card and the level take."""
    from modules.preview_confirm import verify_verdict as verdict
    return verdict(checks or {})


@bp.app_template_filter("masked_parts")
def masked_parts(text) -> list:
    """A masked line as ``[(piece, is_a_mask)]``, so each masked value is marked where the line
    is drawn (board F3's Lines view). The pieces join back to *text* exactly."""
    from modules.redact import PLACEHOLDER

    mask = re.compile(re.escape(PLACEHOLDER).replace(re.escape("{label}"), r"[^<>\s]+"))
    text, out, at = str(text or ""), [], 0
    for m in mask.finditer(text):
        if m.start() > at:
            out.append((text[at:m.start()], False))
        out.append((m.group(0), True))
        at = m.end()
    if at < len(text) or not out:
        out.append((text[at:], False))
    return out


@bp.app_template_filter("people")
def people(text) -> str:
    """A recorded text, or a recorded actor, as a screen draws it (board E2a): each email-shaped
    token replaced by that person's display name (`identity.display_name`: the name they set,
    else the part before the "@"), and a service token by its label. Every other word is left
    as recorded; the record itself is never rewritten."""
    from html import escape as _esc

    from modules import display_names

    class Markup(str):
        """Already-escaped HTML: Jinja's autoescape honours `__html__` (as
        `preview_confirm.control_gate` draws its own; no third import for one class)."""

        def __html__(self):
            return str(self)

    if hasattr(text, "__html__"):
        # Markup a macro already drew: each name is escaped as it goes in, as the page's own
        # text would be (a display name is a person's typed text).
        return Markup(display_names.EMAIL.sub(
            lambda m: _esc(display_names.shown(m.group(0))), str(text)))
    return display_names.people(text)


@bp.app_template_filter("first_action")
def first_action(row) -> str:
    """Which one action a Needs attention row offers first (`attention.first_action`, the one
    resolver): asked by the row's line (`_attention.html`'s ``primary``) and by its incident's
    own page (What to do's primary button), so the two never offer different actions."""
    from modules import attention

    return attention.first_action(row or {})


@bp.app_template_filter("devices_sentence")
def devices_sentence(d) -> dict:
    """The Devices list's one sentence (`device_list.sentence`), from the rows it draws."""
    from modules import device_list

    return device_list.sentence(d or {})


@bp.app_template_filter("devices_groups")
def devices_groups(d) -> list:
    """The Devices list's groups past `device_list.GROUP_OVER` rows (C450), else []."""
    from modules import device_list

    return device_list.groups(d or {})


@bp.app_template_filter("coverage_groups")
def coverage_groups(c) -> list:
    """Coverage's grid groups past `device_list.GROUP_OVER` devices (C450), else []."""
    from modules import monitoring_coverage

    return monitoring_coverage.groups(c or {})


@bp.app_template_filter("coverage_decline_groups")
def coverage_decline_groups(c) -> list:
    """The not-in-intent and declined table's parts past the bound (C450), else []."""
    from modules import monitoring_coverage

    return monitoring_coverage.decline_groups(c or {})


@bp.app_template_filter("attention_sentence")
def attention_sentence(a) -> dict:
    """Needs attention's one sentence (`attention.sentence`), from the rows the list draws."""
    from modules import attention

    return attention.sentence(a or {})


_DATA_OP = re.compile(r'\bdata-op="([a-z0-9-]+)"')


@bp.app_template_filter("data_ops")
def data_ops(html) -> list:
    """The operations a drawn block's controls start (each `data-op`, once, in order): a list's
    one "How do these work?" names what its rows offer now (C4738, board how-per-card's C)."""
    return list(dict.fromkeys(_DATA_OP.findall(str(html or ""))))


@bp.app_template_filter("series")
def series(names, most=None) -> str:
    """Names joined for a sentence ("a, b and c"), from the one helper, `words.series`."""
    from modules import words

    return words.series(list(names or ()), most)


@bp.app_template_filter("counted")
def counted(n, one, many="") -> str:
    """A count and its noun agreeing with it ("1 line", "3 lines"), from `words.counted`."""
    from modules import words

    return words.counted(n, one, many)


@bp.app_template_filter("plural")
def plural(n, one, many="") -> str:
    """The noun alone agreeing with *n*, for a count drawn apart from it (`words.plural`)."""
    from modules import words

    return words.plural(n, one, many)


@bp.app_template_filter("resolved")
def resolved(text, n) -> str:
    """A unit written with its "(s)" marker, settled by the count drawn beside it
    (`words.resolved`)."""
    from modules import words

    return words.resolved(text, n)


@bp.app_template_filter("platform_words")
def platform_words(key) -> str:
    """A platform's dialect key in words (the IOS-XE dialect → "IOS-XE") from
    `platform.FACT_WORDS`, the key itself where the table has none."""
    from modules.nsot.platform import FACT_WORDS

    return FACT_WORDS.get(key or "", key or "")


@bp.app_template_filter("capital")
def capital(text) -> str:
    """A reason drawn as a sentence's start (`words.capital`): after a full stop."""
    from modules import words

    return words.capital(text)


@bp.app_template_filter("pack_heading")
def pack_heading(section) -> str:
    """An evidence pack section's heading (`evidence_pack.heading`, C4565)."""
    from modules import evidence_pack

    return evidence_pack.heading(section)


#: A check row's state → what its count is called in a Details summary (C4452, the fork's
#: step 4). Waiting states are left for a later moment; a state that asks something of the
#: person, or says a value differs, opens the fold the way a failure does.
CHECK_WAITING = {"at_apply": "at confirm", "pending": "at confirm", "apply": "at confirm",
                 "at commit": "at commit"}
CHECK_ASKS = {"ack": ("needs your reason", "need your reason"), "warn": ("differs", "differ")}


@bp.app_template_filter("check_summary")
def check_summary(rows) -> dict:
    """An operation card's checks counted for its Details summary: `{"open", "failed", "lead",
    "rest"}`. A row is a state string, a `(state, text)` pair, or a mapping or object with a
    `state`. `lead` counts the failures when any failed, else the passes; `rest` names the
    waiting, asking and noted rows in that order. `open` is true while a check fails or asks
    something, so its reason is never folded away (CLAUDE.md, "Never let a wrong thing look
    like a working thing")."""
    def state(r):
        if isinstance(r, str):
            return r
        if isinstance(r, (tuple, list)):
            return r[0]
        return r.get("state") if isinstance(r, dict) else getattr(r, "state", None)

    def checks(n, word):
        return f"{n} check{'' if n == 1 else 's'} {word}"

    states = [state(r) for r in rows or ()]
    failed, passed = states.count("fail"), states.count("pass")
    rest, asks = [], 0
    for word in dict.fromkeys(CHECK_WAITING.values()):
        n = sum(1 for s in states if CHECK_WAITING.get(s) == word)
        if n:
            rest.append(f"{n} {word}")
    for key, (one, many) in CHECK_ASKS.items():
        n = states.count(key)
        asks += n
        if n:
            rest.append(f"{n} {one if n == 1 else many}")
    notes = states.count("note")
    if notes:
        rest.append(f"{notes} note{'' if notes == 1 else 's'}")
    return {"open": bool(failed or asks), "failed": failed,
            "lead": checks(failed, "failed") if failed else checks(passed, "passed"),
            "rest": rest}


@bp.app_template_filter("setting_label")
def setting_label(key) -> str:
    """A setting's key as its field is labelled on a Settings card (`settings_page.field_label`,
    the one label builder; C2820's survey, item 25): a save notice or a switch preview names
    the field a person saw, its key on hover, never the key as the text."""
    from modules import settings_page

    return settings_page.field_label(str(key or ""))


@bp.app_template_filter("ai_feature")
def ai_feature(key) -> str:
    """An AI feature in words (`spend_view.feature_words`): a background one as Settings › AI's
    list names it ("Self-healing analyses what it could not fix"; C2820's survey, item 25), a
    pressed one as its control does: a screen names the feature, its key on hover, never the key
    as the text; a key not listed is said as it is."""
    from modules.ai import spend_view

    return spend_view.feature_words(str(key or ""))


@bp.app_template_filter("task_words")
def task_words(key) -> str:
    """An AI task as its words name it, "Troubleshoot an incident with AI" (`profiles.TASKS`'
    ``words``), the key on hover where a screen draws it, never the key as the text (C4563)."""
    from modules.ai import profiles

    return profiles.task_words(key)


@bp.app_template_filter("model_words")
def model_words(model) -> str:
    """An AI model as people name it, "Claude Haiku 5.5" (`profiles.MODELS`' ``words``, the
    names the estimates and Settings › AI already draw; C2914's shots), never its id as the
    text; a model Mercury has no profile for is said as it is (`profiles.words_of`)."""
    from modules.ai import profiles

    return profiles.words_of(model)


@bp.app_template_filter("usd")
def usd(value, exact=False) -> str:
    """An amount as every screen draws it, "$0.25" (`modules.money.usd`, the one formatter; the
    operator, 2026-11-13: "money shown as $"): a figure to the cent, or *exact*, to four places
    when it is no whole number of cents (one call's cost). A template says what an amount it
    does not have is ("unknown", "no cap"); None never reaches here."""
    from modules import money

    return money.usd(value, exact)


@bp.app_template_filter("answer_text")
def answer_text(value):
    """An AI answer's words as the page draws them (`modules.ai.answer_text.render`): a small
    markdown subset, every character escaped first, no link or HTML the model wrote."""
    from modules.ai import answer_text as AT

    return AT.render(value)


#: `clock`'s modes (templates/v2/_macros.html) as the server words them, the browser's own
#: forms (static/js/nmas_v2.js `clockWords`): "19:41", "19:41:07", "Nov 8 19:41",
#: "Nov 8 19:41:07", "Nov 8 2026 19:41" (a read that may be a year old, History › Query's
#: limits and a label's first line, C3291), "Nov 8 2026" (a day carries no zone).
CLOCK_FORMS = {"": "%H:%M", "seconds": "%H:%M:%S", "date": "%b %-d %H:%M",
               "date-seconds": "%b %-d %H:%M:%S", "date-year": "%b %-d %Y %H:%M",
               "day": "%b %-d %Y"}


def instant(value):
    """A recorded instant as epoch seconds: epoch seconds, an ISO time ("…Z", "+00:00", or
    none, as the records keep UTC) or "YYYY-MM-DD HH:MM[:SS]" (UTC, as the log lines keep
    it); None for an empty or unreadable one."""
    from datetime import datetime, timezone

    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        t = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.timestamp()


def viewer_zone():
    """The zone this request's viewer reads times in: their stored zone (modules/time_zones.py)
    as a `ZoneInfo`, else None, the host's own (`time.localtime`): a viewer with no identity,
    or none stored yet (their first visit, whose page sends the browser's). Asked once per
    request."""
    from flask import g, has_request_context

    if not has_request_context():
        return None
    if not hasattr(g, "nmas_time_zone"):
        from modules import identity, time_zones

        ident = identity.viewer()
        person = bool(ident.is_identified and ident.kind == "person")
        g.nmas_time_zone = time_zones.zone_of(ident.actor if person else "")
    return g.nmas_time_zone


@bp.app_template_global("is_viewer")
def is_viewer(actor) -> bool:
    """Whether *actor* (a record's recorded person) is this request's viewer, a verified
    person (`identity.viewer`): a record drawn to its own author says "you", however it is
    drawn (C2851: a mark's own answer said "by you" and History's redraw of it "by" their
    name, so the redraw took the answer's words). It draws; it authorises nothing."""
    from flask import has_request_context

    if not actor or not has_request_context():
        return False
    from modules import identity

    try:
        ident = identity.viewer()
    except Exception as exc:                            # noqa: BLE001 (a page still draws)
        log.warning("v2: the viewer could not be read (%s)", type(exc).__name__)
        return False
    return bool(ident.is_identified and ident.kind == "person" and ident.actor == actor)


@bp.app_template_global("viewer_zone_name")
def viewer_zone_name(host: bool = True) -> str:
    """The name of the zone this request's viewer reads times in (`viewer_zone`), for a field
    that takes a time in it and a confirm that names it (Self-healing's "Auto until", C3158):
    their kept zone's IANA name ("America/Denver"), else the host's own as `time.localtime`
    names it; with *host* false, "" where none is kept (base.html's `data-tz-kept`, which the
    charts draw in, C4539: a browser with no kept zone draws in its own)."""
    tz = viewer_zone()
    if tz is not None:
        return str(getattr(tz, "key", "") or tz)
    if not host:
        return ""
    from modules import time_zones

    return time_zones.host_zone_name()


def _zone_said(d) -> str:
    """An aware datetime's zone as a person reads it: its abbreviation ("MST"), or its offset
    from UTC where the zone has none ("UTC+05:45")."""
    name = d.tzname() or ""
    if name and not name.startswith(("+", "-")):
        return name
    off = int(d.utcoffset().total_seconds())
    sign, off = ("+", off) if off >= 0 else ("-", -off)
    return "UTC" if off == 0 else f"UTC{sign}{off // 3600:02d}:{off % 3600 // 60:02d}"


@bp.app_template_filter("clock_words")
def clock_words(value, mode="", named=False) -> dict:
    """A recorded instant as `_macros.clock` draws it (one time zone per screen, docs/UI_RULES.md:
    "local time, with UTC on hover"; the operator, 2026-11-12: "The server draws times in the
    viewer's stored time zone ... so no UTC flashes before the script runs"):
    ``{"iso", "utc", "words"}``, *iso* the machine-readable UTC instant for ``datetime=``, *utc*
    its words for the hover ("2026-11-08 19:41:07 UTC"), *words* the time in the viewer's zone
    (`viewer_zone`). The zone is named ONCE per response, beside its first time, and again
    beside a time whose zone differs from that one (a daylight-saving change); a fragment a
    page asks for (htmx) names it only on such a difference, its page having named it; a day
    never. Outside a request every time names its zone, and so does one asked *named* (a
    picker's choice), without counting as the response's naming. None for an empty or
    unreadable instant."""
    import time as _time
    from datetime import datetime

    at = instant(value)
    if at is None:
        return None
    tz = viewer_zone()
    d = datetime.fromtimestamp(at, tz) if tz is not None else datetime.fromtimestamp(at).astimezone()
    words = d.strftime(CLOCK_FORMS.get(mode or "", CLOCK_FORMS[""]))
    if mode != "day":
        zone = _zone_said(d)
        now = datetime.now(tz) if tz is not None else datetime.now().astimezone()
        if named or _names_zone(zone, _zone_said(now)):
            words = f"{words} {zone}"
    kept = isinstance(value, str) and "T" in value and value.endswith("Z")
    return {"iso": value if kept else _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(at)),
            "utc": _utc_said(at), "words": words}


def _utc_said(at: float) -> str:
    """An instant's hover words, "2026-11-08 19:41:07 UTC": the one form `clock` and `stamp`
    both say it in (C4540)."""
    import time as _time

    return _time.strftime("%Y-%m-%d %H:%M:%S UTC", _time.gmtime(at))


@bp.app_template_filter("utc_words")
def utc_words(value) -> str:
    """A recorded instant's hover words (`_utc_said`), for `_macros.stamp` (C4540: its hover
    said the raw ISO instant where `clock`'s says these); "" for an empty or unreadable
    one."""
    at = instant(value)
    return "" if at is None else _utc_said(at)


@bp.app_template_filter("day_heading")
def day_heading(value) -> str:
    """The day a recorded instant falls on in the viewer's zone (`viewer_zone`), as Activity's
    list heads its days (C4459; the proposal: "Today", "Yesterday", then the date): "Today",
    "Yesterday", else e.g. "Thu Dec 3 2026"; "" for an empty or unreadable instant."""
    got = _in_viewer_zone(value)
    if got is None:
        return ""
    d, now = got
    gap = (now.date() - d.date()).days
    return "Today" if gap == 0 else "Yesterday" if gap == 1 else d.strftime("%a %b %-d %Y")


@bp.app_template_filter("day_of")
def day_of(value) -> str:
    """The date a recorded instant falls on in the viewer's zone, ISO ("2026-12-13"); "" for an
    empty or unreadable instant. A day heading's key among the rows (C4529): its words move at
    midnight ("Today" becomes "Yesterday") while the day it heads does not, so a live merge
    matches each heading to its own day, and a new day's heading is new, held above the reader
    with the rows it heads."""
    got = _in_viewer_zone(value)
    return got[0].date().isoformat() if got else ""


def _in_viewer_zone(value):
    """A recorded instant and now, both in the viewer's zone (`viewer_zone`, else the host's),
    or None for an empty or unreadable instant: the one reading `day_heading` and `day_of`
    share, so a heading's words and its key name the same day."""
    from datetime import datetime

    at = instant(value)
    if at is None:
        return None
    tz = viewer_zone()
    if tz is None:
        return datetime.fromtimestamp(at).astimezone(), datetime.now().astimezone()
    return datetime.fromtimestamp(at, tz), datetime.now(tz)


#: An instant a builder wrote into its words (C3290): ISO, in UTC (``Z``) or at an offset, whole.
#: A colon after it ends a sentence's words ("Attempt 1, <iso>: …"); only ":<digit>" would be
#: more of a time.
INSTANT_IN_WORDS = re.compile(r"(?<![\w:.+-])\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?"
                              r"(?:Z|[+-]\d\d:\d\d)(?!\w|:\d)")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December")
#: A moment words kept elsewhere wrote in UTC, its date whole (C3290's remainder): words that
#: also leave Mercury (an email, the model's conversation, an export) or are kept at rest say
#: UTC by name ("until 1 November 2026 00:00 UTC", "2026-11-01 00:00 UTC"), and a screen draws
#: them as it draws an instant. A time without its date ("14:02 UTC") names no day, so it is
#: never read as one.
UTC_IN_WORDS = re.compile(
    r"(?<![\w:.+-])(?:(?P<iso>\d{4}-\d\d-\d\d)[ T]|(?P<day>\d{1,2}) (?P<month>"
    + "|".join(_MONTHS) + r") (?P<year>\d{4}) )(?P<hm>\d\d:\d\d(?::\d\d)?) UTC\b")
#: Either: what `times` and `times_text` read as a moment in words. An ISO instant a record
#: kept before C3290 followed by " UTC" ("until 2026-11-12T10:00:00Z UTC", an SDN loop line)
#: takes the word with it, so it never reads as a local time named UTC (C3415).
MOMENT_IN_WORDS = re.compile(f"(?P<instant>{INSTANT_IN_WORDS.pattern})(?: UTC\\b)?|"
                             f"{UTC_IN_WORDS.pattern}")


def _moment_iso(m) -> str:
    """The ISO instant a `MOMENT_IN_WORDS` match names (``…Z`` for one said in UTC's words)."""
    if m.group("hm") is None:
        return m.group("instant")
    hm = m.group("hm") if m.group("hm").count(":") == 2 else f"{m.group('hm')}:00"
    if m.group("iso"):
        return f"{m.group('iso')}T{hm}Z"
    month = _MONTHS.index(m.group("month")) + 1
    return f"{m.group('year')}-{month:02d}-{int(m.group('day')):02d}T{hm}Z"


#: How far from now an instant in a sentence is drawn with its year (C4591: a clock stuck in
#: 2019 read "Sep 23 at Sep 21", the year only on hover): about half a year, past which the
#: month and day alone could be this year's or another's.
YEAR_AFTER_DAYS = 182


def _now(tz):
    """Now, aware, in *tz* (the viewer's zone), else the host's: the one clock both sentence
    filters judge "today" and "half a year off" by."""
    from datetime import datetime

    return datetime.now(tz) if tz is not None else datetime.now().astimezone()


def sentence_mode(d, now) -> str:
    """`clock`'s mode for an instant *d* inside a sentence drawn at *now* (both aware, in the
    viewer's zone): '' today, 'date-year' about half a year or more away (`YEAR_AFTER_DAYS`),
    else 'date'."""
    if d.date() == now.date():
        return ""
    return "date-year" if abs((d - now).days) >= YEAR_AFTER_DAYS else "date"


@bp.app_template_filter("times_text")
def times_text(text: str) -> str:
    """Words a builder wrote, each instant in them as plain words in the viewer's zone
    (`clock_words`; the time of day when it is today there, else the date and time), for an
    answer a script draws as text (C3416: an acknowledgement's note, drawn by `x-text`, cannot
    reach the server's clock). The screen's own words go through `times`, which also keeps
    the UTC on hover; a script's plain text has no hover, so each instant names its zone."""
    from datetime import datetime

    raw = str(text or "")
    zone = []                     # the viewer's zone, read at the first instant found (C4672:
                                  # Devices draws every row's status through here, most with none)

    def said(m):
        iso = _moment_iso(m)
        at = instant(iso)
        if at is None:
            return m.group(0)
        if not zone:
            zone.append(viewer_zone())
        tz = zone[0]
        d = datetime.fromtimestamp(at, tz) if tz is not None else datetime.fromtimestamp(
            at).astimezone()
        got = clock_words(iso, sentence_mode(d, _now(tz)), named=True)
        return got["words"] if got else m.group(0)

    return MOMENT_IN_WORDS.sub(said, raw)


@bp.app_template_filter("times")
def times(text, clock_mode=None):
    """Words a builder wrote, each instant in them drawn by `_macros.clock` (C3290; the operator,
    2026-11-13: "every time a person sees, in the page or in record details, goes through the
    viewer's zone"). Python builds no time words for a screen: it writes the instant (ISO UTC)
    into its words, and the screen draws it here, in the viewer's zone with its UTC on the hover,
    through the one clock; words also kept for elsewhere, which say a moment in UTC by name with
    its date (`UTC_IN_WORDS`: the AI gateway's usage-limit refusal), are drawn the same way. A
    value that IS an instant (a record's "Saved in Grafana") is drawn
    'date-seconds'; an instant inside a sentence '' when it is today in the viewer's zone,
    'date-year' about half a year or more away (C4591), else 'date' (`sentence_mode`);
    *clock_mode* names one instead. Every other word is left as written: escaped, or as
    the Markup it came as (the `people` filter's)."""
    from datetime import datetime

    from flask import get_template_attribute
    from markupsafe import Markup, escape as _esc

    if text is None or text == "":
        return text
    raw = str(text)
    found = list(MOMENT_IN_WORDS.finditer(raw))
    if not found:
        return text
    clock = get_template_attribute("v2/_macros.html", "clock")
    whole = len(found) == 1 and found[0].group(0) == raw.strip()
    tz = viewer_zone()

    def mode(iso):
        if clock_mode is not None:
            return clock_mode
        if whole:
            return "date-seconds"
        at = instant(iso)
        d = (datetime.fromtimestamp(at).astimezone() if tz is None
             else datetime.fromtimestamp(at, tz))
        return sentence_mode(d, _now(tz))

    def drawn(words: str) -> str:
        out, at = [], 0
        for m in MOMENT_IN_WORDS.finditer(words):
            out.append(words[at:m.start()])
            iso = _moment_iso(m)
            # A date no calendar holds ("32 November") is no moment: its words stay.
            out.append(m.group(0) if instant(iso) is None else str(clock(iso, mode(iso))))
            at = m.end()
        return "".join(out) + words[at:]

    if not hasattr(text, "__html__"):
        return Markup(drawn(str(_esc(raw))))
    # Markup (a block drawn under `{% filter times %}`, or the `people` filter's): only its
    # text is a person's words; a tag and its attributes (a hover, a machine field) are left,
    # and so is everything inside an element that draws a time already or quotes a source.
    out, skip, at = [], None, 0
    for tag in _TAG.finditer(raw):
        between = raw[at:tag.start()]
        out.append(between if skip is not None else drawn(between))
        part, at = tag.group(0), tag.end()
        closing, name = tag.group(1) == "/", (tag.group(2) or "").lower()
        if skip is None and not closing and name not in _VOID_TAGS and (
                name in _DRAWN_INSIDE or "data-verbatim" in part):
            skip = [name, 1]
        elif skip is not None and name == skip[0] and name not in _VOID_TAGS:
            skip[1] += -1 if closing else (0 if part.endswith("/>") else 1)
            if skip[1] == 0:
                skip = None
        out.append(part)
    rest = raw[at:]
    out.append(rest if skip is not None else drawn(rest))
    return Markup("".join(out))


#: A tag in drawn HTML, its quoted attribute values read whole (a ``>`` inside one is no end).
_TAG = re.compile(r"""<(/?)([a-zA-Z][\w-]*)(?:[^"'>]|"[^"]*"|'[^']*')*>|<!--.*?-->""", re.S)
#: Elements whose text `times` leaves: a time already drawn, a script, a style, a typed field,
#: an SVG hover.
_DRAWN_INSIDE = frozenset({"time", "script", "style", "textarea", "title"})
_VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
                        "meta", "param", "source", "track", "wbr"})


@bp.app_context_processor
def _time_zone_first():
    """``tz_first``: where a verified person's first visit sends their browser's zone (the
    page's <body data-tz-first>, static/js/nmas_v2.js `firstVisitZone`), drawn only while no
    zone is kept for them and the store can be read; "" otherwise."""
    from flask import url_for

    from modules import identity, time_zones

    try:
        ident = identity.viewer()
        if not (ident.is_identified and ident.kind == "person"):
            return {"tz_first": ""}
        if time_zones.unreadable() or time_zones.stored(ident.actor):
            return {"tz_first": ""}
        return {"tz_first": url_for("settings_v2.time_zone")}
    except Exception as exc:                            # noqa: BLE001 (a page still draws)
        log.warning("v2: the first visit's time zone could not be judged (%s)",
                    type(exc).__name__)
        return {"tz_first": ""}


#: C3292: the header a page's script sends with each fragment it asks for (the zone a region
#: outside the fragment's target named, or `ZONE_NAMED_NONE`), and the header a fragment
#: answers with when it named one, which the script marks on the region it swapped
#: (static/js/nmas_v2.js `zoneNamed`, `zoneMarked`). A page's shell says it in a hidden
#: `data-zone-named` marker at the end of its body (templates/v2/base.html).
ZONE_NAMED_HEADER = "X-NMAS-Zone-Named"
ZONE_NAMED_NONE = "none"


def _names_zone(zone: str, current: str) -> bool:
    """Whether this time names *zone*: the response's first, or one whose zone differs from
    the one it named (`clock_words`). A fragment's page says which zone it named in the
    `ZONE_NAMED_HEADER` (C3292): the fragment names a zone unlike it, and the first when the
    page named none. A fragment asked without the header (no page script asked it) takes its
    page to have named the viewer's zone now (*current*). The first zone a response names is
    kept (`named_zone`) for its marker or its answer's header."""
    from flask import g, has_request_context, request

    if not has_request_context():
        return True
    named = getattr(g, "nmas_zone_named", None)
    if named is None:
        said = ""
        if request.headers.get("HX-Request"):
            said = (request.headers.get(ZONE_NAMED_HEADER) or "").strip() or current
        if said and said != ZONE_NAMED_NONE:
            g.nmas_zone_named = said
            out = zone != said
        else:
            g.nmas_zone_named = zone
            out = True
    else:
        out = zone != named
    if out and not getattr(g, "nmas_zone_said", ""):
        g.nmas_zone_said = zone
    return out


@bp.app_template_global("named_zone")
def named_zone() -> str:
    """The first zone this response named beside a time (`_names_zone`), or ""."""
    from flask import g, has_request_context

    return getattr(g, "nmas_zone_said", "") if has_request_context() else ""


@bp.after_app_request
def _zone_named_answer(response):
    """C3292: a fragment that named a zone says which in `ZONE_NAMED_HEADER`, for the script
    to mark the region it swapped."""
    try:
        if request.headers.get("HX-Request") and named_zone():
            response.headers[ZONE_NAMED_HEADER] = named_zone()
    except Exception:                                   # noqa: BLE001 (never breaks a response)
        pass
    return response


@bp.app_template_filter("history_runs")
def history_runs(events) -> list:
    """A page of History's rows as its runs of alike adjacent rows (`history_sources.runs`,
    C3399), for `{% for run in h.events | history_runs %}`."""
    from modules import history_sources

    return history_sources.runs(events)


@bp.app_template_filter("log_runs")
def log_runs(lines, across: bool = False) -> list:
    """A log table's lines as runs of identical adjacent lines (`device_logs.line_runs`, by
    History's one grouping, C3452), for `{% for run in g.lines | log_runs %}`; ``across``,
    every copy in the lines one run (Monitoring › Logs, the fork's step 10c)."""
    from modules import device_logs

    return device_logs.line_runs(lines, across=across)


@bp.app_template_filter("age_words")
def age_words(iso, now=None) -> str:
    """An ISO time as the page's own age words ("just now", "3 min ago", "2 h ago"), the
    SAME words `ageWords` in static/js/nmas_v2.js draws and keeps fresh.

    Drawn on the server so a fragment's first paint already reads right (C459, 2026-10-05:
    `stamp()` drew the raw ISO time, and the script rewrote it only after htmx settled, so
    every live redraw flashed "2026-10-05T02:31:00Z" and back). An unreadable time is drawn
    as itself, as before."""
    import time as _time
    from datetime import datetime

    try:
        then = datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return str(iso or "")
    s = round((_time.time() if now is None else now) - then)
    s = max(s, 0)
    if s < 45:
        return "just now"
    if s < 90:
        return "1 min ago"
    m = round(s / 60)
    if m < 60:
        return f"{m} min ago"
    h = round(m / 60)
    if h < 36:
        return f"{h} h ago"
    return f"{round(h / 24)} d ago"


#: How many receipts the landing shows under "Recent changes".
RECENT_RECEIPTS = 5


def _attention() -> dict:
    from modules import attention_store

    # Rows quote their sources' own words: masked on the way out, once per held value
    # (`read_masked`, C3788). The value the background holds, never computed for this request
    # (C3166): "Reading …" before its first value.
    from modules import display_names
    # And every person in those words by display name (board E2a): a copy, as the mask's is.
    a = display_names.people_payload(attention_store.read_masked())
    # The late source's name is the sidebar count's hover (C2329), drawn by `_count.html`;
    # this page carries no key it does not draw (tests/test_v2_context_is_drawn.py).
    (a.get("badge") or {}).pop("stale_source", None)
    # A row whose action would change a device a run holds NOW draws it disabled, with the
    # run (the operator, 2026-11-11): read for this request from the holds themselves, never
    # kept with the held value, which a hold's start does not move.
    from modules import in_flight
    from routes.operations import viewer_key
    try:
        # With the rows folded under one (C2970's collector row): each still offers its action.
        # Mercury's own rows too: System health draws them as this list (the fork's step 5).
        in_flight.mark_held([x for r in (a.get("rows") or []) + (a.get("mercury") or [])
                             for x in [r] + (r.get("folded") or [])], viewer_key())
    except Exception as exc:                          # noqa: BLE001 (the server still refuses)
        log.warning("v2: which rows' devices are held could not be read: %s", exc)
    # A row whose check is running again draws its Run the check again busy (the overnight
    # item 9): from this process's memory of the runs, for this request, never the store.
    from modules import recheck
    try:
        recheck.mark((a.get("rows") or []) + (a.get("mercury") or []))
    except Exception as exc:                          # noqa: BLE001 (the control stays idle)
        log.warning("v2: which rows' checks are running again could not be read: %s", exc)
    # The GUI review's item 10 (C3457): rows of one shape drawn as one row, its members under
    # it, after the holds and the checks are marked on each; the count stays the findings'.
    from modules import attention
    from modules.nsot import listref
    # C2335: this network's own rows; each other network's are one line.
    attention.for_network(a, listref.active_name())   # the name alone: a read makes no folder
    a["rows"] = attention.group_alike(a["rows"])
    # The fork's step 5 (C4452): Mercury's own items, counted for Home's one line as findings
    # and grouped alike for Settings › System health, as the list's are.
    a["mercury_count"] = len(a.get("mercury") or [])
    a["mercury"] = attention.group_alike(a.get("mercury") or [])
    return a


def _system_view(a: dict) -> dict:
    """Settings › System health's value (the fork's step 5, C4452): the page `_attention`
    holds, its rows Mercury's own, drawn by Home's own list (templates/v2/_attention.html, its
    'system' view), so each row there opens, acts, runs its check again and is acknowledged as
    on Home. The count is the items' (`mercury_count`); acknowledgements, an operation's
    expected effects and the line about Mercury itself are Home's alone."""
    return dict(a, rows=a.get("mercury") or [], mercury=[], mercury_count=0,
                badge=dict(a.get("badge") or {}, n=a.get("mercury_count") or 0),
                acknowledged=[], in_force=[], expected=[], elsewhere=[])


def _receipts_read() -> dict:
    """The active list's receipts, every row, newest first: read ONCE for a Home request, for
    its Recent changes (the newest `RECENT_RECEIPTS`) and its Changes tile (the last 24 hours,
    the UX fork's step 5b, C4452). Every row, never a page of them: a page as long as its
    limit would be a truncated count (`10 ** 6`, as receipts' own whole-record readers ask)."""
    from modules.nsot import listref, receipts

    return receipts.read(listref.active().name, limit=10 ** 6)


def _recent(got: dict = None) -> dict:
    """The last deploys and restores of the active list, from their receipts (*got*, read by
    the caller with `_receipts_read`, or read here)."""
    from modules.nsot import listref, receipts

    from modules.redact import redact_text

    ref = listref.active()
    got = got if got is not None else receipts.read(ref.name, limit=RECENT_RECEIPTS)
    got = dict(got, rows=(got.get("rows") or [])[:RECENT_RECEIPTS])
    # The rows as the receipts hold them (masked at write), the reason masked again on the way
    # out (C1128: a row written before masking, or by hand, is the second layer's case, as
    # History's receipts are); the template reads device, action, outcome, at, actor, reason
    # and program_lines.
    rows = [dict(r, reason=redact_text(str(r["reason"]))) if r.get("reason") else r
            for r in got.get("rows") or []]
    # Each outcome in colour, by one rule, and in words naming a rollback by its state (the
    # UX fork's step 5c, C4452; board recent-changes): read from the receipt as recorded.
    rows = [dict(r, level=receipts.level(r), words=receipts.words(r)) for r in rows]
    # A heal's receipt (the operator, 2026-11-12): "Heal <device> · by Mercury's self-healing",
    # the policy's setter after it, and the lines it re-applied as its card counts them.
    rows = [dict(r, heal=True, doer=receipts.HEAL_DOER, config_lines=receipts.config_lines(r))
            if receipts.is_heal(r) else r for r in rows]
    # A command plan is "Reviewed commands", never its action's key, and one its precondition
    # refused with nothing sent is "skipped: nothing to fix", never "failed" (the operator,
    # 2026-11-16; C3821's words, said by `receipts.words` above).
    rows = [dict(r, label="Reviewed commands") if r.get("action") == "command_plan" else r
            for r in rows]
    return {"state": got["state"], "rows": rows, "list": ref.name}


def _page(template: str, **ctx):
    from modules.nsot import listref

    ctx.setdefault("list_name", listref.active().name)
    return _strict(render_template(template, who=_who(), **ctx))


@bp.route("/", methods=["GET"])
def landing():
    """Needs attention: what is wrong and what needs a person, worst first. The control strip
    (C3748) is on Troubleshoot › Incidents alone (C3789); here, its run part, where G6's batch
    card's press answers (`control_strip.run_view`)."""
    from modules import control_strip, home_tiles
    from modules.nsot import listref
    from routes.device_v2 import _page_ref

    got = _receipts_read()
    return _page("v2/landing.html", a=_attention(), recent=_recent(got),
                 tiles=home_tiles.tiles(listref.active().name, got), active_nav="attention",
                 batch_run=control_strip.run_view(_page_ref().name), show=_attention_show())


@bp.route("/home-tiles", methods=["GET"])
def home_tiles():
    """Home's four health tiles alone (the UX fork's step 5b, C4452), redrawn when a reading
    they show moves (templates/v2/_home_tiles.html's trigger)."""
    from modules import home_tiles as HT
    from modules.nsot import listref

    return _strict(render_template("v2/_home_tiles.html",
                                   t=HT.tiles(listref.active().name, _receipts_read())))


#: Needs attention's filter chips (Stage 5 step 3, B's queue): the group a chip shows, by its
#: address's `show`; "" shows every group.
ATTENTION_SHOWS = ("", "danger", "warning", "unknown", "ack")


def _attention_show() -> str:
    """The chip chosen by the address (`?show=`), or "" (every group) for any other value."""
    show = (request.args.get("show") or "").strip()
    return show if show in ATTENTION_SHOWS else ""


@bp.route("/recent", methods=["GET"])
def recent():
    """Recent changes alone, redrawn when a deploy or restore announces (C1189)."""
    return _strict(render_template("v2/_recent.html", recent=_recent()))


@bp.route("/ai/chip", methods=["GET"])
def ai_chip():
    """The top bar's AI chip (board AI1; C1843), asked by every v2 page after it loads and again
    on `ai_calls` and `settings`: today's AI spend against the day cap, or AI off, never blank.
    A read of today's window of the record of AI calls and the settings: no provider request,
    no per-device work (`spend_view.chip`)."""
    from modules.ai import amounts, spend_view

    return _strict(render_template("v2/_ai_chip.html",
                                   c=spend_view.chip(amounts=amounts.request_seen())))


@bp.route("/ai/spend", methods=["GET"])
def ai_spend():
    """The spend panel the chip opens (board AI2; C1843): asked when it opens and again on
    `ai_calls` while open; one window of at most 31 days (`spend_view.panel`), the viewer's own
    spend by `identity.viewer()`."""
    from modules.ai import amounts, spend_view
    from modules.nsot import listref
    from routes.operations import viewer_key

    # C1953 part 3: a viewer the network shows no amounts to reads board AI2's line saying so;
    # the figures themselves are hidden as the response leaves (`amounts.install`).
    hidden_on = "" if amounts.request_seen() else listref.active_name()
    return _strict(render_template("v2/_ai_spend.html",
                                   s=spend_view.panel(viewer_key()), hidden_on=hidden_on))


@bp.route("/attention", methods=["GET"])
def attention_list():
    """The list alone, re-fetched when a source's reader announces, with its chip kept."""
    return _strict(render_template("v2/_attention.html", a=_attention(),
                                   show=_attention_show()))


@bp.route("/search", methods=["GET"])
def search():
    """The top bar's one search (C4462, board top-search): the answers for what is typed in it
    (`name`, the field the device box always sent), devices, endpoints (C1783), commands,
    pages, settings and incidents (C3589), drawn under the box. Reads only what is held
    (`modules/search.py`): no device or service is asked."""
    from modules import endpoint_history, endpoints, reads_page, search as S
    from modules.nsot import listref
    from routes.list_param import named_list
    name = named_list(request) or listref.active().name
    unreadable = ""
    try:
        devices = reads_page.inventory(name)
    except Exception as exc:                      # noqa: BLE001
        log.warning("search: %s's inventory could not be read: %s", name, exc)
        devices, unreadable = [], str(exc) or type(exc).__name__
    try:
        ends = endpoints.stored(name)
    except Exception as exc:                      # noqa: BLE001 (said when an address is typed)
        log.warning("search: %s's endpoints could not be read: %s", name, exc)
        ends = {"state": "unreadable", "why": str(exc) or type(exc).__name__}
    from flask import url_for

    from modules import incidents_list, settings_index
    try:
        # As Home's tile reads it (C3589): the list the background holds.
        held = incidents_list.held_shared(name)
    except Exception as exc:                      # noqa: BLE001 (said under the box)
        log.warning("search: %s's incidents could not be read: %s", name, exc)
        held = {"rows": [], "unreadable": [str(exc) or type(exc).__name__]}
    s = S.find(name, request.args.get("name", ""), devices, unreadable=unreadable,
               endpoints=ends, stale_hours=endpoints.stale_after_hours(name),
               history=lambda: endpoint_history.read(name),
               settings=lambda q: settings_index.find(q, name), incidents=held)
    for group in ("devices", "endpoints", "earlier", "commands", "pages"):
        s[group] = [{"words": r["words"], "where": r["where"],
                     "href": url_for(r["endpoint"], **r["args"])} for r in s[group]]
    return _strict(render_template("v2/_search_results.html", s=s))


@bp.route("/system-health", methods=["GET"])
def system_health():
    """Settings › System health (the fork's step 5, C4452): Mercury's own health, the rows
    `attention.about_mercury` keeps off Home's list, and What was checked, from the same held
    value Home draws (`_system_view`), never computed for this request. Then the logging
    path's test (C4461, board run-pick C), on the network's inventory as held (no I/O)."""
    from modules import reads_page
    from modules.nsot import listref
    return _page("v2/system_health.html", a=_system_view(_attention()), view="system",
                 show=_attention_show(), active_nav="system_health",
                 lp=reads_page.logging_card(listref.active().name))


@bp.route("/system-health/list", methods=["GET"])
def system_health_list():
    """System health's list alone, re-fetched when a source's reader announces, with its chip
    kept, as Home's (`attention_list`)."""
    return _strict(render_template("v2/_attention.html", a=_system_view(_attention()),
                                   view="system", show=_attention_show()))


def _cleared() -> dict:
    """Recently cleared's model (C1319, board recently-cleared) from Needs attention's record
    as stored (`attention_record.read`, one local file), filtered by the address: `range`,
    `level`, `q`, `show` (the group opened whole) and `at` (a time in the viewer's zone, as
    the date-time picker sends it, read by Self-healing's one conversion). Never computed."""
    import calendar
    import time

    from modules import attention_record, heal_page

    args = request.args
    at_text = str(args.get("at") or "").strip()[:20]
    at_epoch, at_error = None, ""
    if at_text:
        iso = heal_page.parse_until_local(at_text, viewer_zone())
        try:
            at_epoch = float(calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")))
        except ValueError:
            at_error = (f"{at_text!r} is not a time this reads: pick a date and a time with "
                        "the picker, in your zone")
    v = attention_record.view(attention_record.read(), time.time(),
                              range_key=args.get("range", "24h"), level=args.get("level", ""),
                              q=args.get("q", ""), show=args.get("show", ""), at_epoch=at_epoch)
    v.update(at_text=at_text, at_error=at_error)
    return v


@bp.route("/attention/cleared", methods=["GET"])
def attention_cleared():
    """Recently cleared (C1319): Needs attention's rows that went away, from its record (C1192),
    counted by how they cleared, grouped, filtered, and which were open at a moment (C2703)."""
    return _page("v2/attention_cleared.html", c=_cleared(), active_nav="attention")


@bp.route("/attention/cleared/list", methods=["GET"])
def attention_cleared_list():
    """Recently cleared's region alone, read again when Needs attention's store announces
    `attention` (each assembly that moved what the list draws is also a sighting)."""
    return _strict(render_template("v2/_attention_cleared.html", c=_cleared()))


def _subject(commit: str) -> str:
    if not commit:
        return ""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        out = subprocess.run(["git", "-C", root, "log", "-1", "--format=%s", commit],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _run_words(run: dict, me: str) -> str:
    """One run's cause and duration, for a hover: "checked on your request, 1.1 s"."""
    from modules import reader_job

    words = reader_job.trigger_words((run or {}).get("trigger"), me)
    took = (run or {}).get("took_ms")
    return f"{words}, {took / 1000:.1f} s" if isinstance(took, int) else words


def check_state(name: str = "app-pushed") -> dict:
    """What Check again draws (reader_job rule 13), for the person looking: a
    run on request still owed an answer and for how long it has run, how long
    the page waits before calling the answer late, and a last attempt that
    failed. The stored answer's cause and duration are `hover`, for the
    timestamp's title and never the row (the operator, 2026-09-30: the
    timestamp changing to "just now" IS the confirmation). Ages, never epochs:
    the browser's clock is not the host's."""
    import time

    from modules import identity, reader_job

    who = identity.viewer()
    me = who.actor if who.is_identified else ""
    doc = reader_job.read_cached(name).get("doc") or {}
    good = doc.get("last_good") or {}
    attempt = doc.get("last_attempt") or {}
    flight = reader_job.request_in_flight(name)
    bound = reader_job.answer_bound(name)
    failed = None
    if attempt and not attempt.get("ok"):
        failed = {"at": attempt.get("at"), "error": attempt.get("error") or "no reason recorded",
                  "words": _run_words(attempt, me)}
    return {"off": reader_job.outside_off(name),
            "running_for": round(time.time() - flight["since"], 1) if flight else None,
            "bound_seconds": bound["seconds"], "bound_basis": bound["basis"],
            "hover": _run_words(good, me) if good else "", "failed": failed}


def _ci_badge(state) -> str:
    """A CI verdict's state in words for its badge (`update_op.CI_BADGE`, Update's own), a
    state that table does not hold said as its words, never its key (C814)."""
    from modules import update_op

    if not state:
        return "unknown"
    return update_op.CI_BADGE.get(state) or str(state).replace("_", " ")


def installation() -> dict:
    """About this installation: the running commit, its CI verdict, whether it
    is what is pushed, and who is looking. Each from its one source."""
    from modules import reader_job
    from modules.readers import app_pushed
    from routes import health

    facts = health.version_facts()
    got = reader_job.read_cached("app-pushed")
    good = ((got.get("doc") or {}).get("last_good") or {})
    value = good.get("value") or {}
    if got["state"] != "ok" or not good:
        pushed = {"state": "unknown", "words": "not compared yet: "
                  + (got.get("why") or "the reader has stored nothing")}
    elif value.get("running") != facts.get("running"):
        pushed = {"state": "not_judged", "words": "the stored comparison is for another commit; "
                  "this one is compared at the reader's next run"}
    else:
        pushed = {"state": value.get("state"), "words": app_pushed.words(value),
                  "value_at": good.get("value_at")}
    from modules import update_op

    last = update_op.outcome()
    lv = last.get("value") or {}
    last["words"] = (f"{update_op.OUTCOME_WORDS.get(lv.get('outcome'), lv.get('outcome'))}: "
                     f"{str(lv.get('from') or '')[:10]} to {str(lv.get('to') or '')[:10]}"
                     + (f" by {lv['requested_by']}" if lv.get("requested_by") else "")) if lv else ""
    from modules.attention import BEHIND_TOO_LONG_S
    return {"running": facts.get("running") or "", "subject": _subject(facts.get("running")),
            "started_at": facts.get("started_at"), "pid": os.getpid(),
            "version": facts.get("version") or {}, "ci": facts.get("ci") or {}, "pushed": pushed,
            # The CI badge in words, as Update's (C814: About drew the state's key).
            "ci_badge": _ci_badge((facts.get("ci") or {}).get("state")),
            "last_update": last, "check": check_state(),
            # When a host behind becomes a Needs attention row (the footer says it; the
            # operator's walk, 2026-10-18: the words said it always was).
            "behind_row_hours": BEHIND_TOO_LONG_S // 3600}


@bp.route("/help/about", methods=["GET"])
def about():
    """Help > About: the software, moved out of the top bar."""
    from modules import manual
    return _page("v2/about.html", inst=installation(), nav=manual.nav(), active_nav="help")


# ------------------------------------------------------------------ History
# (NSOT_GUI_BRIEF 3.4; board D, History as one timeline, signed off 2026-10-03, C369:
# modules/history_sources.timeline, the one reader behind this page and every device's tab)

#: Board D's tabs, and Query between Timeline and Baselines (C667: History › Query, boards A to
#: C on the canvas page "History, Query").
HISTORY_TABS = (("timeline", "Timeline"), ("query", "Query"), ("baselines", "Fleet snapshots"),
                # Lab 9 B5 (board H of docs/boards/lab9-sdn.html): the call and cost log and
                # the false-positive and failure log, downloaded (modules/history_export.py).
                ("export", "Export"))
_SAFE_NAME = re.compile(r"^[A-Za-z0-9._@+-]{1,128}$")


def _history_filters(request) -> dict:
    """The timeline's filters, each in the address so a view is a link. A device or person
    that is not a name is refused (said), never passed on."""
    from modules import history_sources as HS

    a = request.args
    since = a.get("since", "7")
    # A kind the reader does not know is ignored and said by name (the operator's walk,
    # 2026-10-18, B), never dropped unsaid.
    kinds, kind_error = HS.kind_filter(a.getlist("kind"))
    # The Commits tab became a kind (board D): its old links open the timeline on commits.
    if a.get("tab") == "commits" and not kinds:
        kinds = ["commits"]
    from modules import display_names
    # The person filter is a display name (board E2a); an address kept from before, naming an
    # identity, is drawn and filtered as that person's name.
    f = {"device": a.get("device", "").strip(),
         "person": display_names.people(a.get("person", "").strip()),
         "kinds": kinds,
         "since": since if since in [s for s, _w in HS.SINCE_CHOICES] else "7",
         "limit": a.get("limit", ""), "error": "",
         # 7.5's identity line: "unverified" keeps only the commits not signed in through the
         # access proxy; any other value is no filter.
         "identity": "unverified" if a.get("identity") == "unverified" else "",
         # 15.14 part B: the page's place (Load more's cursor, `before=<time>~<id>`), a day
         # jumped to (`on=YYYY-MM-DD`), and one AI call by its id (a feature's link to its
         # row), each in the address so Back and a shared link return to the same place.
         "before": a.get("before", "").strip(), "on": a.get("on", "").strip(),
         "call": a.get("call", "").strip(),
         # C1775: one commit, its row and the deploys that sent it (`HS.timeline` *commit*).
         "commit": a.get("commit", "").strip().lower()}
    errors = []
    for name in ("device", "person"):
        if f[name] and not _SAFE_NAME.match(f[name]):
            errors.append(f"the {name} filter {f[name]!r} is not a name")
            f[name] = ""
    # The day jumped to is the viewer's, in their kept zone (C3466), as every time drawn is.
    for name, parse in (("before", HS.parse_cursor),
                        ("on", lambda text: HS.parse_day(text, viewer_zone()))):
        _place, err = parse(f[name])
        if err:
            errors.append(err)
            f[name] = ""
    f["before_at"] = f["before"].rpartition("~")[0]
    if f["call"] and not _CALL_ID.match(f["call"]):
        errors.append(f"the call {f['call'][:64]!r} is not an AI call's id")
        f["call"] = ""
    if f["commit"] and not re.fullmatch(r"[0-9a-f]{7,40}", f["commit"]):
        errors.append(f"the commit {f['commit'][:64]!r} is not a commit's id")
        f["commit"] = ""
    f["error"] = "; ".join(errors + ([kind_error] if kind_error else []))
    # Every filter the timeline's own addresses keep (its redraw, Load more's fragment and the
    # page address it pushes, Back to the newest): one list, so none drops one (15.14 part B:
    # Load more carries them all; the redraw had dropped `identity`). The address's own pairs,
    # (name, value), a value None left out by `url_for`.
    f["keep"] = [("device", f["device"] or None), ("person", f["person"] or None),
                 ("kind", f["kinds"] or None), ("since", f["since"]),
                 ("limit", f["limit"] or None), ("identity", f["identity"] or None),
                 ("on", f["on"] or None), ("commit", f["commit"] or None)]
    return f


#: An AI call's id (`modules/ai/calls.new_id`: "ai-" and hex), as the call filter takes it.
_CALL_ID = re.compile(r"^ai-[0-9a-f]{1,32}$")


#: What an uncommitted path is, by the folder it is in, and what clears it (C1136). Every write
#: Mercury makes commits in its own call, so a path left over is a finding.
_UNCOMMITTED_MEANS = {
    "golden": "a saved config no save committed; readers of the working tree take it as the device's "
              "saved config. Capture as saved config on the device's page records what it holds through the "
              "save path.",
    "host_vars": "intent not committed; a deploy reads committed intent only. Save it from the "
                 "device's Configuration tab to commit it.",
    "templates": "a template not committed; its approval is refused while it differs. Save it "
                 "again from Source of truth › Templates (Edit…).",
    ".nsot": "Mercury's own record (identity changes, reloads), committed with the network's "
             "next commit.",
}
_UNCOMMITTED_ELSE = ("nothing in Mercury writes here, so it was changed outside Mercury on this "
                     "host; whoever administers the host commits or removes it.")


def _history_remote(ref) -> dict:
    """The header: the remote's one sentence (``remote_publication.describe``),
    and whether anything is uncommitted, both as the remote-publication reader holds them."""
    from modules.nsot import repo as R
    from modules.readers import remote_publication as RP

    from modules.nsot import remote as NR
    from modules.redact import redact_text

    pub = RP.status_for(ref.name)
    out = {"d": RP.describe(pub), "value_at": pub.get("value_at"), "dirty": None,
           "list": ref.name}
    # The last failed push and the last Verify, from the list's own record (the operator,
    # 2026-10-05): a push's answer announces `remote`, which redraws this card, so an answer
    # held only in the browser vanished as it arrived. Drawn from the store, any redraw keeps
    # it. A successful push clears the failure (`record_push`). Masked on the way out.
    # An unreadable record is drawn as itself (C172): read as nothing, the card lost the last
    # failure and said nothing of why pushes stopped.
    rec, out["record_unreadable"] = NR.config_or_refusal(ref.name)
    # Whether a remote is RECORDED, for the set-up link's words: the reader's state cannot say
    # it before its first read ("not read" is not "no remote").
    out["configured"] = bool(rec)
    rec = rec or {}
    failure = rec.get("last_push_failure") or None
    if failure:
        failure = dict(failure, reason=redact_text(str(failure.get("reason") or "")))
    verify = rec.get("last_verify") or None
    if verify:
        # Each failed check's remedy as the check wrote it (C1016), masked like its detail.
        verify = dict(verify, failed=[dict(f, detail=redact_text(str(f.get("detail") or "")),
                                           fix=redact_text(str(f.get("fix") or "")))
                                      for f in verify.get("failed") or []])
    out.update(push_failure=failure, last_verify=verify, dirty_paths=[], dirty_items=[],
               no_repository=False, unreadable="")
    # A network with no repository yet (C945): its folder has no `.git`, the property
    # `repo.run_git` names when a read fails there (C931), decided by the folder and never by
    # git's words (`repo.has_repository`, the timeline's test too, C957). Its first commit
    # makes the repository; that is said, not "could not be read".
    if not R.has_repository(ref.repo_dir):
        out["no_repository"] = True
        return out
    # What is uncommitted, as the remote-publication reader last read it (C3166: no git on a
    # request; the reader reads after every commit and every two minutes, and the header draws
    # its age). Before its first read that is not known, which is not "could not be read".
    held = pub.get("uncommitted")
    if not held:
        out["uncommitted_not_read"] = True
        return out
    if held.get("unreadable"):
        out["unreadable"] = held["unreadable"]
        return out
    paths = list(held.get("paths") or [])
    out["dirty"] = int(held.get("count") or 0)
    # Named here, never "see today's Git tab" (C637): the first five, and how many more.
    out["dirty_paths"] = paths
    # Each with what it is and what clears it (C1136: today's Git tab said so, and left at 7.8,
    # P7-21), by the folder it is in; never a terminal step.
    out["dirty_items"] = [{"path": p, "means": _UNCOMMITTED_MEANS.get(
        p.split("/", 1)[0], _UNCOMMITTED_ELSE)} for p in paths]
    # Never "in sync" beside paths no commit holds (B5): the sentence says what is on the
    # remote and what is on this host only.
    out["d"] = RP.describe(pub, uncommitted=out["dirty"])
    return out


def _history_members(ref):
    """The network's devices, ``[]`` for a network with none, or None when its inventory
    cannot be read (absent and unreadable are different: the timeline then says so): the
    history-newest reader's one reading of them (`history_newest.members`)."""
    from modules.readers import history_newest
    return history_newest.members(ref)


def _history_view(ref, f) -> tuple:
    """``(h, members)``: the timeline the address asks for and the network's devices. History
    opened as it opens (`_history_filters`' defaults: no filter, no place, the last 7 days) is
    the history-newest reader's, never read here (C3166: 4.1 s a load at the median on the
    host). Any other view is the person's own question, read now (`_history_timeline`), and
    so is the default before the reader has ever stored the network's rows (a fresh install's
    first seconds: its store outlives a restart)."""
    from modules.readers import history_newest
    default = not (f["device"] or f["person"] or f["kinds"] or f["identity"] or f["before"]
                   or f["on"] or f["call"] or f["commit"] or f["limit"] or f["error"]
                   or f["since"] != history_newest.SINCE)
    got = history_newest.held(ref) if default else {"h": None}
    if got["h"] is None:
        return _history_asked(ref, f)
    return dict(got["h"], held_at=got["at"], held_why=got["why"]), got["members"]


def _history_asked(ref, f) -> tuple:
    """``(h, members)``: a view the person asked for. The network's own (no device, one call
    or one commit) from History's held reads (C3166, `history_index`: the timeline applies the
    address to them, and reads a store only for a page its held rows stop above), drawn with
    their age; a device's view, one call, one commit, or any view before the index holds the
    network (a process's first seconds), read now."""
    from modules import history_index
    idx = None if (f["device"] or f["call"] or f["commit"]) else history_index.held(ref)
    if idx is None:
        members = _history_members(ref)
        return _history_timeline(ref, f, members), members
    h = _history_timeline(ref, f, idx["members"], held=idx["reads"])
    return dict(h, held_at=idx["at"], held_why=idx["why"]), idx["members"]


def _history_timeline(ref, f, members, held=None) -> dict:
    """THE timeline (C369), filtered as the address says. *members* as `_history_members`
    read them, passed AS READ: an empty network's ``[]`` keeps none of another network's rows
    (C1028: ``members or None`` made it "every network's"), and None (unreadable) lets the
    timeline read it again and say why it cannot. *held*: History's held reads
    (`_history_asked`), with the members they were read with."""
    from modules import history_sources as HS
    h = HS.timeline(ref, device=f["device"], person=f["person"], kinds=f["kinds"],
                    since_days=f["since"],
                    limit=int(f["limit"]) if str(f["limit"]).isdigit() else HS.DEFAULT_LIMIT,
                    members=members, unverified=f.get("identity") == "unverified",
                    before=HS.place(HS.parse_cursor(f.get("before"))[0],
                                    HS.parse_day(f.get("on"), viewer_zone())[0]),
                    call=f.get("call", ""), commit=f.get("commit", ""), held=held)
    # A filter not applied (`f["error"]`) is drawn by the timeline card as itself, "Not
    # applied: ...", never among the stores that could not be read: the rows are all there.
    return h


def _history_ctx(request) -> dict:
    from modules import history_sources as HS
    from modules import reader_job
    from modules.nsot import listref

    ref = listref.active()
    tab = request.args.get("tab", "timeline")
    if tab == "commits":
        tab = "timeline"
    if tab not in [t for t, _l in HISTORY_TABS]:
        tab = "timeline"
    f = _history_filters(request)
    ctx = {"tab": tab, "tabs": HISTORY_TABS, "f": f, "ref": ref,
           "since_choices": HS.SINCE_CHOICES,
           "kind_groups": HS.KIND_GROUPS, "quick_kinds": HS.QUICK_KINDS}
    if tab != "query":
        # The repository's header is drawn above Timeline, Baselines and Export; Query's
        # pages open on their question (Stage 5 step 6: it repeated above every query).
        ctx["remote"] = _history_remote(ref)
    if tab == "timeline":
        ctx["h"], members = _history_view(ref, f)
        ctx["devices"] = members or []
        # The UX fork's step 12b: the bars over the last 14 days, the activity-days reader's
        # held counts in the viewer's days (board activity-days).
        from modules.device_page import _cached
        from modules.readers import activity_days
        value, ctx["days_at"], ctx["days_why"] = _cached(activity_days.NAME)
        ctx["days"] = activity_days.days(value, ref.name, viewer_zone())
    elif tab == "query":
        from modules import history_query
        ctx["lib"] = history_query.library(ref.name)
    elif tab == "baselines":
        got = reader_job.read_cached("baseline-usability")
        good = (got.get("doc") or {}).get("last_good") or {}
        try:    # keyed by the network's id since C1944, by its display name before
            ctx["b"] = listref.keyed((good.get("value") or {}).get("lists"), ref.name) or {}
        except listref.UnknownList:
            ctx["b"] = {}
        ctx["b_at"] = good.get("value_at")
    elif tab == "export":
        from modules import history_export
        ctx["x"] = history_export.view(request.args.get("network") or "",
                                       request.args.get("start") or "",
                                       request.args.get("end") or "", default=ref.name,
                                       zone=viewer_zone())  # C3485: the viewer's days
    return ctx


# ---------------------------------------------------------------------------
# History › Baselines › Re-apply… (a nice-to-have after the cutover blockers, 2026-10-10; drawn
# under the Phase 7 mode): every device a baseline holds, restored to it as ONE batch, through
# THE restore plan (`routes.golden.restore_plan`) and the restore job a device's own Restore
# runs (`deploy_job.start_restore`). The page is the preview; the confirm starts the job.
# ---------------------------------------------------------------------------

#: A device's row on the re-apply page: why it is, or is not, part of the batch.
REAPPLY_STATES = {"ready": ("will be restored", "ok"),
                  "needs_reason": ("needs a stated reason: restore it on its own page", "warn"),
                  "blocked": ("blocked: nothing is sent", "danger"),
                  "nothing": ("already as the fleet snapshot holds it", "muted")}


def _reapply_ctx(req) -> dict:
    """The baseline's re-apply, planned: every device's program and checks (masked on the way
    out, after every hash is computed), the counts by state first, and the confirm body built
    HERE from the hashes drawn, for the devices that can go as they are."""
    from modules.nsot import listref
    from modules.nsot.restore import WithdrawnBaseline, later_saves_words
    from modules.outbound import mask_payload
    from routes.golden import restore_plan
    from routes.list_param import named_list

    name = named_list(req) or listref.active().name
    tag = (req.args.get("tag") or "").strip()
    ctx = {"list_name": name, "tag": tag, "rows": [], "counts": {}, "error": "",
           "confirm_body": None, "states": REAPPLY_STATES, "skipped": []}
    if not tag.startswith("baseline/"):
        # Stage 5 step 6: with no tag this read "nothing is not a baseline"; it says what to
        # do, and the page links the Baselines tab a re-apply starts from.
        ctx["error"] = (f"{tag} is not a fleet snapshot: a re-apply starts from a fleet snapshot" if tag
                        else "No fleet snapshot was chosen: a re-apply starts from a fleet snapshot")
        ctx["choose_baseline"] = True
        return ctx
    try:
        plan = restore_plan(name, tag, None, req=req)
    except WithdrawnBaseline as exc:
        ctx["error"] = str(exc)
        return ctx
    shown = mask_payload(plan)
    rows, ready = [], []
    for raw, d in zip(plan.get("devices") or [], shown.get("devices") or []):
        intent = d.get("intent") or {}
        if d.get("error") or not d.get("deployable") or d.get("busy"):
            state = "blocked"
        elif d.get("authorisation_ok") is False:
            state = "needs_reason"
        elif not d.get("commands") and intent.get("action") != "restore":
            state = "nothing"
        else:
            state = "ready"
            ready.append(raw)
        rows.append({"name": d.get("device", ""), "state": state,
                     "program": d.get("commands") or [], "error": d.get("error", ""),
                     "blocking": list(d.get("blocking_reasons") or [])
                     + ([d["busy"]] if d.get("busy") else []),
                     "checks": d.get("checks") or [], "intent": intent,
                     "residue": len(d.get("residue") or []),
                     "takes_back": later_saves_words(d.get("later_saves")),
                     "excluded": d.get("excluded_unrenderable") or []})
    ctx["rows"] = sorted(rows, key=lambda r: (list(REAPPLY_STATES).index(r["state"]),
                                              r["name"]))
    ctx["counts"] = {s: sum(1 for r in rows if r["state"] == s) for s in REAPPLY_STATES}
    ctx["skipped"] = [{"name": s.get("hostname", ""),
                       "why": s.get("reason") or ("the fleet snapshot predates it"
                                                  if s.get("not_at_ref") else "")}
                      for s in (plan.get("skipped") or [])]
    if ready:
        ctx["confirm_body"] = {"list": name, "tag": tag,
                               "confirmations": {d["device"]: d.get("capture_hash", "")
                                                 for d in ready},
                               "command_hashes": {d["device"]: d.get("command_hash", "")
                                                  for d in ready}}
    from modules.preview_confirm import confirm_part
    ctx["may"] = confirm_part(req, "confirm")
    return ctx


@bp.route("/history/reapply", methods=["GET"])
def history_reapply():
    """Re-apply a baseline: the preview of every device it holds, restored to it as one batch.
    The page draws at once (C3166): its preview region asks `history_reapply_preview` once the
    page has drawn, which plans; a tag that is no fleet snapshot is said here, with nothing
    planned. A READ."""
    from flask import request

    from modules.nsot import listref
    from routes.list_param import named_list

    name = named_list(request) or listref.active().name
    tag = (request.args.get("tag") or "").strip()
    if not tag.startswith("baseline/"):
        return _page("v2/reapply.html", active_nav="history", **_reapply_ctx(request))
    # The region's address is drawn by the page (`url_for` in reapply.html), so the preview
    # and its confirm are reached from the page's source as every other region is.
    return _page("v2/reapply.html", active_nav="history", list_name=name, tag=tag,
                 plan_after=True,
                 starting_words=(f"Planning the re-apply: each device {name}'s fleet snapshot "
                                 "holds, against its last capture…"))


@bp.route("/history/reapply/preview", methods=["GET"])
def history_reapply_preview():
    """Re-apply's preview region, planned (`_reapply_ctx`: every device's program and checks,
    the confirm bound to their hashes), asked by the page once it has drawn (C3166). A READ:
    the plan reads captured configs only."""
    from flask import request
    return _strict(render_template("v2/_reapply_preview.html", **_reapply_ctx(request)))


@bp.route("/history/reapply/confirm", methods=["POST"])
def history_reapply_confirm():
    """Start the confirmed re-apply as a job, as the verified person: each device's program is
    computed again and a different hash refuses that device alone, with nothing sent to it
    (`deploy_job.start_restore`, a device's own Restore's job). Posted by htmx from the page's
    confirm, the body the page drew in its fields (C850); answers 202 with the job's card,
    drawn in place below the preview, or 400 with the refusal and nothing sent."""
    from flask import request

    from modules import deploy_job, identity
    from modules.nsot import listref

    form = request.form
    list_name, tag = (form.get("list") or "").strip(), (form.get("tag") or "").strip()
    if not list_name or not listref.exists(list_name) or not tag.startswith("baseline/"):
        return _apply_answer("", 400, refused=(
            "Nothing was sent: the confirm names no known network and fleet snapshot "
            f"({list_name or 'no network'}, {tag or 'no fleet snapshot'})."))
    try:
        data = _confirm_fields(form, ("confirmations", "command_hashes"))
    except ValueError as exc:
        return _apply_answer("", 400, refused=f"Nothing was sent: {exc}.")
    confirmations, hashes = data["confirmations"], data["command_hashes"]
    if not confirmations or any(not hashes.get(d) for d in confirmations):
        return _apply_answer("", 400, refused=(
            "Nothing was sent: every device needs the capture and command hashes its preview "
            "showed."))
    job = deploy_job.start_restore(
        list_name, tag, confirmations, hashes, authorise={}, un_onboard=None,
        actor=identity.request_actor(),
        actor_kind=getattr(identity.identify(request), "kind", ""),
        ident=identity.verified_identity())
    return _apply_answer(job, 202, started_op="restore")


@bp.route("/history", methods=["GET"])
def history_page():
    """History: one timeline of everything that happened to the network and its devices,
    its baselines and authorisations, with the remote's state at the top."""
    from flask import request
    return _page("v2/history.html", active_nav="history", **_history_ctx(request))


@bp.route("/history/export/<kind>/<fmt>", methods=["GET"])
def history_export_download(kind, fmt):
    """History › Export's downloads (Lab 9 B5, board H of docs/boards/lab9-sdn.html): the call
    and cost log (``calls``) or the false-positive and failure log (``failures``), as ``csv`` or
    ``json``, for the network and the whole UTC days the address names (`network`, `start`,
    `end`; modules/history_export.py). A read: nothing is written. Each part a path segment of
    its own, so every page's link resolves to it. A refusal (a range past 31 days, a network no
    one has) answers 400 naming it."""
    from flask import Response

    from modules import history_export, identity
    from modules.nsot import listref

    got = history_export.download(kind, fmt, request.args.get("network") or "",
                                  request.args.get("start") or "",
                                  request.args.get("end") or "",
                                  by=identity.viewer().actor, default=listref.active().name,
                                  zone=viewer_zone())  # C3485: the viewer's days
    if not got["ok"]:
        return Response(f"Nothing to download: {got['error']}.\n", status=400,
                        mimetype="text/plain", headers={"Cache-Control": "no-store"})
    return Response(got["body"], mimetype=got["mime"], headers={
        "Content-Disposition": f'attachment; filename="{got["filename"]}"',
        "Cache-Control": "no-store"})


@bp.route("/history/query/syslog", methods=["GET"])
def history_query_syslog():
    """History › Query › Syslog by device (board C, AskLogs): the logs reader's stored counts,
    and a device's lines from Loki when it is opened. A read; the view redraws through
    `logs_v2.region` when the reader announces `logs`."""
    from flask import request

    return _page("v2/history_syslog.html", active_nav="history", **syslog_ctx(request))


@bp.route("/history/query/metric/<key>", methods=["GET"])
def history_query_metric(key):
    """History › Query › a metrics question (board B, AskMetric): the question, its device and
    interface, the range, and the chart, which reads `history_query_metric_data`. A read."""
    from flask import abort, request

    from modules import history_query
    from modules.nsot import listref
    from routes.list_param import named_list

    if history_query.question(key) is None:
        abort(404)
    ref = listref.active()
    m = history_query.metric_view(key, named_list(request) or ref.name, request.args)
    return _page("v2/history.html", active_nav="history", tab="query", tabs=HISTORY_TABS,
                 ref=ref, f=_history_filters(request), metric=m)


@bp.route("/history/query/metric/<key>/names", methods=["GET"])
def history_query_metric_names(key):
    """The interface choices for the device chosen: the part a metrics question asks for once
    its page has drawn (C3166), one instant Grafana query for the names the question's own
    series carries. A read."""
    from flask import abort, request

    from modules import history_query
    from modules.nsot import listref
    from routes.list_param import named_list

    if history_query.question(key) is None:
        abort(404)
    n = history_query.metric_names(key, named_list(request) or listref.active().name,
                                   request.args)
    return _strict(render_template("v2/_history_metric_names.html", n=n, pending=False))


@bp.route("/history/query/metric/<key>/logql", methods=["GET"])
def history_query_metric_logql(key):
    """Your own LogQL query's answer: the part Ask your own asks for once its page has drawn
    (C3166), Loki asked once over the range, bounded and masked (`logql_answer`). A read."""
    from flask import abort, request

    from modules import history_query
    from modules.nsot import listref
    from routes.list_param import named_list

    if history_query.question(key) is None:
        abort(404)
    got = history_query.metric_logql(key, named_list(request) or listref.active().name,
                                     request.args)
    return _strict(render_template("v2/_history_metric_logql.html", got=got))


@bp.route("/history/query/metric/<key>/data", methods=["GET"])
def history_query_metric_data(key):
    """The question's series for the chart (the Monitoring panel's payload): the question's
    PromQL, never the browser's, asked of the network's Grafana. A read."""
    from flask import jsonify, request

    from modules import history_query
    from modules.nsot import listref
    from routes.list_param import named_list

    payload, code = history_query.metric_data(key, named_list(request) or listref.active().name,
                                              request.args)
    return jsonify(payload), code


# ---------------------------------------------------------------------------
# History › Query › Ask your own, the logs builder (board F3, QueryBuilderLogs3, approved
# 2026-10-15; modules/history_logq.py): the choices in the address, the query Mercury forms
# from them, and, asked, the answer. Reads: nothing is written and no list is created.
# ---------------------------------------------------------------------------

def _ask_logs_ctx(q: dict = None) -> dict:
    from modules import history_logq
    from modules.nsot import listref
    from routes.list_param import named_list

    ref = listref.active()
    if q is None:
        q = history_logq.view(named_list(request) or ref.name, request.args)
    _words_model(q)
    # The builder is drawn under Monitoring › Explore (the UX fork's step 10b), never in
    # History's body: the builder's own model is all its page and region draw.
    return {"q": q}


def _words_model(q: dict) -> None:
    """Ask in words' row on either builder: the result so far (none) and the model it calls."""
    from modules.ai import profiles

    pin = profiles.task("nl_query")
    q.setdefault("words", None)
    q["words_model"] = f"{profiles.profile(pin['model'])['words']}, {pin['model']}"


@bp.route("/history/query/ask/logs", methods=["GET"])
def history_ask_logs():
    """History › Query › Ask your own, logs (board F3): the builder, the query as the choices
    form it, and the answer once asked. A read.

    The page never waits on Loki (C3204): an address carrying ask=1 (a saved view, a count's
    drill-down, a copied link) draws the builder at once from the loki-labels reader, and its
    answer slot asks the region with the same address, the Ask press's own route, drawn in
    place while Ask is busy on itself."""
    from urllib.parse import urlencode

    from flask import url_for

    from modules import history_logq
    from modules.nsot import listref
    from routes.list_param import named_list

    args = [(k, v) for k, v in request.args.items(multi=True)]
    pending = ""
    if request.args.get("ask") == "1":
        pending = url_for("v2.history_ask_logs_region") + "?" + urlencode(args)
        args = [(k, v) for k, v in args if k != "ask"]
    from werkzeug.datastructures import MultiDict
    q = history_logq.view(named_list(request) or listref.active().name, MultiDict(args))
    q["answer_pending"] = pending
    return _page("v2/history_ask_logs.html", active_nav="history", **_ask_logs_ctx(q))


@bp.route("/history/query/ask/logs/region", methods=["GET"])
def history_ask_logs_region():
    """The builder and its answer alone, redrawn as a choice is made or Ask is pressed; the
    page's own address for the choices is pushed, so what is drawn is a link. A read."""
    from flask import url_for

    ctx = _ask_logs_ctx()
    resp = _strict(render_template("v2/_history_ask_logs.html", **ctx))
    resp.headers["HX-Push-Url"] = url_for("v2.history_ask_logs") + ctx["q"]["qs"]()
    return resp


@bp.route("/history/query/ask/logs/reveal", methods=["POST"])
@no_store
def history_ask_logs_reveal():
    """Reveal one log line (C818; board F3's Reveal…): to a verified person with a stated
    reason, the line read from Loki again by its stream and time, recorded before it is drawn
    (modules/log_reveal.py), drawn in place under its row and kept nowhere."""
    from modules import identity, log_reveal
    from modules.nsot import listref

    ident, refused = identity.require(request, "reveal", operation="log_line")
    name = (request.form.get("list") or "").strip()
    if name and not listref.exists(name):
        c, status = log_reveal.refusal(request.form, f"there is no network named "
                                                     f"{name[:60]!r}: nothing was read"), 404
    else:
        c, status = log_reveal.reveal(name or listref.active().name, request.form, ident,
                                      refused=refused)
    return _strict(render_template("v2/_history_reveal.html", c=c), status)


# ---------------------------------------------------------------------------
# History › Query › Ask your own, the metrics builder (board E3, QueryBuilderMetrics3, approved
# 2026-10-15; modules/history_promq.py): the choices in the address, the PromQL Mercury forms
# from them, and, asked, the answer. Reads: nothing is written and no list is created.
# ---------------------------------------------------------------------------

def _ask_metrics_ctx(q: dict = None) -> dict:
    from modules import history_promq
    from modules.nsot import listref
    from routes.list_param import named_list

    ref = listref.active()
    if q is None:
        q = history_promq.view(named_list(request) or ref.name, request.args)
    _words_model(q)
    # Drawn under Monitoring › Explore (the fork's step 10b): the builder's model alone.
    return {"q": q}


@bp.route("/history/query/ask/metrics", methods=["GET"])
def history_ask_metrics():
    """History › Query › Ask your own, metrics (board E3): the builder, the PromQL as the
    choices form it, and the answer once asked. A read.

    The page never waits on Prometheus (C3166): it draws Explore's heading and the builder's
    starting slot, which asks the region with the page's own address once the page has drawn
    (the network's metrics for the range, the chosen metric's labels and, with ask=1, the
    answer, each read live as a person's choice is)."""
    from urllib.parse import urlencode

    from flask import url_for

    from modules.nsot import listref
    from routes.list_param import named_list

    args = list(request.args.items(multi=True))
    starting = url_for("v2.history_ask_metrics_region") + ("?" + urlencode(args) if args else "")
    return _page("v2/history_ask_metrics.html", active_nav="history", starting=starting,
                 q={"list": named_list(request) or listref.active().name})


@bp.route("/history/query/ask/metrics/region", methods=["GET"])
def history_ask_metrics_region():
    """The metrics builder and its answer alone, drawn into its page's starting slot once the
    page has drawn, and redrawn as a choice is made or Ask is pressed; the page's own address
    for the choices is pushed, so what is drawn is a link (replaced, not pushed, for the
    starting slot: the page's address already is it, and Back leaves the page). A read."""
    from flask import url_for

    ctx = _ask_metrics_ctx()
    resp = _strict(render_template("v2/_history_ask_metrics.html", **ctx))
    header = "HX-Replace-Url" if request.headers.get("HX-Trigger") == "lq" else "HX-Push-Url"
    resp.headers[header] = url_for("v2.history_ask_metrics") + ctx["q"]["qs"]()
    return resp


@bp.route("/history/query/ask/metrics/words", methods=["POST"])
def history_ask_metrics_words():
    """Ask in words (PHASE8_PLAN feature 1, 8.1; modules/ai/nl_query.py): the question becomes
    the builder's choices through the AI gateway, one recorded call as the person who asked,
    read back by the builder and test-run; the region is drawn filled and its address pushed.
    Nothing runs as an answer until the person presses Ask. Refused, the builder is drawn as
    it was (the form carries its choices) with the reason."""
    from modules import history_promq
    from modules.ai import nl_query, triggers

    def fill(name, question, actor):
        # "Today" is midnight in the viewer's browser's timezone (the form's `tz`, or its
        # `tz_off` minutes east of UTC), until an installation timezone exists (C1740).
        zone = nl_query.zone(request.form.get("tz", ""), request.form.get("tz_off", ""))
        return nl_query.metrics(name, question, actor=actor, trigger=triggers.person(actor),
                                viewer_zone=zone)
    return _ask_words(fill, history_promq.view, "v2/_history_ask_metrics.html",
                      _ask_metrics_ctx, "v2.history_ask_metrics")


@bp.route("/history/query/ask/logs/words", methods=["POST"])
def history_ask_logs_words():
    """Ask in words on the logs builder (8.1's LogQL half): as the metrics builder's, the
    logs builder filled, read back and test-run; nothing runs until Ask."""
    from modules import history_logq
    from modules.ai import nl_query, triggers

    def fill(name, question, actor):
        # The named days and weeks in the viewer's browser's timezone, as the metrics
        # builder's (C1740).
        zone = nl_query.zone(request.form.get("tz", ""), request.form.get("tz_off", ""))
        return nl_query.logs(name, question, actor=actor, trigger=triggers.person(actor),
                             viewer_zone=zone)
    return _ask_words(fill, history_logq.view, "v2/_history_ask_logs.html",
                      _ask_logs_ctx, "v2.history_ask_logs")


def _ask_words(fill, view, template: str, ctx, page: str):
    """Both builders' Ask in words, one path: the network the form names (refused, with the
    builder drawn on the active one, 409), the fill as the person who asked, the region drawn
    with the result and, filled, its address pushed."""
    from flask import url_for

    from modules import identity
    from modules.ai import nl_query
    from modules.nsot import listref
    from routes.list_param import submitted_list

    name, refused = submitted_list(request)
    question = request.form.get("words", "")
    if refused:
        got = {"ok": False, "error": "network", "detail": refused}
        q = view(listref.active().name, request.form)
    else:
        got = fill(name, question, actor=identity.request_actor())
        if got["ok"]:
            q = got.pop("view")
            q["errors"] = got["errors"]
        else:
            q = view(name, request.form)
    typed = " ".join(question.split())[:nl_query.QUESTION_MAX]
    if got.get("typed_masked"):
        # What was masked before sending (C1845) is drawn back masked too: the value is
        # never in the page, and the box holds the words as the model read them.
        from modules import redact
        typed = redact.redact_typed(typed)
    got["question"] = typed
    q["words"] = got
    if not got["ok"] and q.get("built"):
        # Not filled (refused, a question back, or Mercury's own $0 answer): the builder still
        # holds what it held before these words, and Ask would answer THAT (the operator's walk
        # of 2026-10-26). It is marked, and Ask is off until one click keeps it or a choice
        # changes (each redraws the region without the words).
        from urllib.parse import parse_qsl
        chosen = [k for k, _v in parse_qsl(q["qs"]({"ask": "", "hl": ""})[1:]) if k != "list"]
        q["left"] = {"previous": bool(chosen)}
    resp = _strict(render_template(template, **ctx(q)))
    if refused:
        return resp, 409
    if got["ok"]:
        resp.headers["HX-Push-Url"] = url_for(page) + q["qs"]()
    return resp


# ---------------------------------------------------------------------------
# History › Query's saved views (C667; board A's "Saved by your team", board B's "Save this
# view…"): links to reads, kept per network (modules/saved_views.py). Each write answers with
# what it did, in place, and announces `saved_views`, on which the list redraws.
# ---------------------------------------------------------------------------

def _views_region(status: int = 200, op: dict = None, name: str = ""):
    from modules import saved_views
    from modules.nsot import listref
    from routes.list_param import named_list

    name = name or named_list(request)
    if not name or not listref.exists(name):
        name = listref.active().name          # a refused write's network may be none
    op = op or {}
    html = render_template("v2/_history_views.html", views=saved_views.read(name),
                           list_name=name, op=op)
    if request.method == "POST":
        html += "\n" + render_template("v2/_history_views_result.html", op=op)
    return _strict(html), status


def _save_slot(status: int = 200, **op):
    return _strict(render_template("v2/_history_save.html", op=op)), status


@bp.route("/history/query/views", methods=["GET"])
def history_views():
    """Saved by your team, redrawn when `saved_views` is announced. A read."""
    return _views_region()


@bp.route("/history/query/views/remove", methods=["GET"])
def history_view_remove_form():
    """Remove…: what removing does, asked in place; nothing written."""
    return _views_region(op={"state": "removing", "id": (request.args.get("id") or "").strip()})


@bp.route("/history/query/views/save", methods=["GET"])
def history_view_save_form():
    """Save this view…'s link without a script: the title asked, the modal drawn to open again;
    nothing written. The form carries the page's network, so the save lands on it (C838)."""
    from modules.nsot import listref
    from routes.list_param import named_list

    return _save_slot(state="form", address=(request.args.get("address") or "").strip(),
                      list_name=named_list(request) or listref.active().name)


@bp.route("/history/query/views", methods=["POST"])
def history_view_save():
    """Save the view the page shows, with a title, for the network its form names (C838), as
    the verified person; recorded."""
    from modules import identity, saved_views
    from routes.list_param import submitted_list

    where = (request.form.get("address") or "").strip()
    name, refused = submitted_list(request)
    if refused:
        return _save_slot(409, state="form", address=where, refused=refused,
                          title=request.form.get("title", ""),
                          list_name=(request.form.get("list") or "").strip())
    got = saved_views.save(name, request.form.get("title", ""), where,
                           identity.request_actor())
    if not got["ok"]:
        return _save_slot(400, state="form", address=where, refused=got["error"],
                          title=request.form.get("title", ""), list_name=name)
    return _save_slot(state="saved", view=got["view"], record_error=got["record_error"],
                      address=where, list_name=name)


@bp.route("/history/query/views/<view_id>/pin", methods=["POST"])
def history_view_pin(view_id):
    """Pin or unpin a view, for everyone, on the network its form names (C838), as the
    verified person; recorded."""
    from modules import identity, saved_views
    from routes.list_param import submitted_list

    name, refused = submitted_list(request)
    if refused:
        return _views_region(409, op={"state": "refused", "refused": refused})
    pinned = request.form.get("pinned") == "1"
    got = saved_views.pin(name, view_id, pinned, identity.request_actor())
    if not got["ok"]:
        return _views_region(409, op={"state": "refused", "refused": got["error"]}, name=name)
    return _views_region(op=dict(got, state=got["action"]), name=name)


@bp.route("/history/query/views/<view_id>/remove", methods=["POST"])
def history_view_remove(view_id):
    """Remove a view, on the network its form names (C838), as the verified person: only the
    saved link goes, the history it asks is untouched; recorded."""
    from modules import identity, saved_views
    from routes.list_param import submitted_list

    name, refused = submitted_list(request)
    if refused:
        return _views_region(409, op={"state": "refused", "refused": refused})
    got = saved_views.remove(name, view_id, identity.request_actor())
    if not got["ok"]:
        return _views_region(409, op={"state": "refused", "refused": got["error"]}, name=name)
    return _views_region(op=dict(got, state="removed"), name=name)


def syslog_ctx(request) -> dict:
    """History › Query › Syslog by device's context, for its home and for the sidebar's Logs,
    which draws the same page (C667): only what the tab draws, never the timeline's reads."""
    from modules import logs_page
    from modules.nsot import listref
    from routes.list_param import named_list

    ref = listref.active()
    return {"tab": "query", "tabs": HISTORY_TABS, "ref": ref,
            "f": _history_filters(request), "syslog": True,
            "g": logs_page.view(named_list(request) or ref.name, request.args)}


@bp.route("/history/timeline", methods=["GET"])
def history_timeline():
    """The timeline alone, redrawn when a record lands."""
    from flask import request

    from modules import history_sources as HS
    from modules.nsot import listref
    ref = listref.active()
    f = _history_filters(request)
    return _strict(render_template("v2/_history_timeline.html",
                                   h=HS.rows_only(_history_view(ref, f)[0]), f=f,
                                   kind_groups=HS.KIND_GROUPS))


@bp.route("/history/timeline/more", methods=["GET"])
def history_timeline_more():
    """Load more (15.14 part B): the next rows older than the address's place (`before`, the
    last row shown), filtered as the address says, appended in place under the rows shown,
    with the next Load more. A read; its button pushes the History page's own address with
    the same place, so Back and a shared link return to it."""
    from flask import request

    from modules import history_sources as HS
    from modules.nsot import listref
    ref = listref.active()
    f = _history_filters(request)
    return _strict(render_template("v2/_history_timeline.html", page_only=True,
                                   h=HS.rows_only(_history_asked(ref, f)[0]), f=f))


@bp.route("/history/ai-spend", methods=["GET"])
def history_ai_spend():
    """What AI cost, by feature, by who asked and by day (board AI4; C1953), drawn when its
    fold on History's AI calls is opened and again on `ai_calls`: this network's calls, or
    every network's (`every`), over the last `days` of the viewer's own days. A read of the
    record of AI calls."""
    from flask import request

    from modules.ai import spend_view
    from modules.nsot import listref

    name, every = listref.active().name, request.args.get("every") == "1"
    return _strict(render_template(
        "v2/_history_ai_spend.html", network=name, every=every, ranges=spend_view.HISTORY_DAYS,
        s=spend_view.history("" if every else name,
                             request.args.get("days", 30, type=int), zone=viewer_zone())))


@bp.route("/history/ai-gaps", methods=["GET"])
def history_ai_gaps():
    """What the answers lacked, by kind (board ai-context-gaps; C1780), drawn when its fold on
    History's AI calls is opened and again on `ai_calls`: the needs rounds of this network's
    calls, or every network's (`every`), over the last `days` of the viewer's own days, as
    What it cost counts them. A read of the record of AI calls."""
    from flask import request

    from modules.ai import spend_view
    from modules.nsot import listref

    name, every = listref.active().name, request.args.get("every") == "1"
    return _strict(render_template(
        "v2/_history_ai_gaps.html", network=name, every=every, ranges=spend_view.HISTORY_DAYS,
        g=spend_view.gaps("" if every else name, request.args.get("days", 30, type=int),
                          zone=viewer_zone())))


@bp.route("/history/ai-call/<call_id>", methods=["GET"])
def history_ai_call(call_id):
    """One AI call's prompt as sent and answer as received, masked (15.14), drawn when a
    person opens its row, as a commit's change is."""
    from modules import history_sources as HS
    return _strict(render_template("v2/_history_ai_call.html", c=HS.ai_call(call_id)))


@bp.route("/history/commit/<sha>", methods=["GET"])
def history_commit(sha):
    """One commit's change, masked (C77), drawn when a person opens its row."""
    from modules import history_sources as HS
    from modules.nsot import listref
    d = HS.diff(listref.active().repo_dir, sha)
    return _strict(render_template("v2/_history_diff.html", d=d, sha=sha))


@bp.route("/history/remote", methods=["GET"])
def history_remote():
    """The header alone, redrawn when the remote is re-read (``remote``)."""
    from modules.nsot import listref
    return _strict(render_template("v2/_history_remote.html",
                                   remote=_history_remote(listref.active())))


# ------------------------------------------------------------------ Credentials
# Source of truth > Credentials, its first piece: the emergency access backup (board 7, signed off
# 2026-10-03; modules/breakglass_page.py). The export itself is routes/breakglass.py's, the
# one implementation; these draw it, and record the browser's word on the download.

def _credentials_list(req) -> str:
    """The list named in the address (every way in names it), else the active one; a name
    that is no list is said by the page, never replaced by another list."""
    from modules.nsot import listref
    from routes.list_param import named_list
    return named_list(req) or listref.active().name


def _breakglass_export_ctx(list_name: str) -> dict:
    from flask import request

    from modules.breakglass_export import export_plan
    from modules.outbound import mask_payload
    from modules.preview_confirm import breakglass_preview

    return {"list_name": list_name,
            "p": mask_payload(breakglass_preview(export_plan(list_name), request=request))}


@bp.route("/credentials", methods=["GET"])
def credentials():
    """The emergency access backup: whether it holds the credentials in use, its last export, and
    the export opened in place when the address asks (``open=export``)."""
    from flask import request

    from modules import breakglass_page
    from modules.nsot import listref

    name = _credentials_list(request)
    ctx = {"list_name": name, "known": listref.exists(name),
           "r": breakglass_page.record(name) if listref.exists(name) else None,
           "open": request.args.get("open", "")}
    if ctx["known"] and ctx["open"] == "export":
        ctx.update(_breakglass_export_ctx(name))
    ctx["check"] = ctx["known"] and ctx["open"] == "check"
    ctx["drill"] = breakglass_page.drill(name) if ctx["known"] else None
    return _page("v2/credentials.html", active_nav="credentials", **ctx)


@bp.route("/credentials/export", methods=["GET"])
def credentials_export():
    """The export card alone, opened in place by the record's button."""
    from flask import request

    from modules.nsot import listref

    name = _credentials_list(request)
    if not listref.exists(name):
        return _strict(render_template("v2/_breakglass_refused.html",
                                       why=f"No list is named {name!r}: nothing to export.")), 404
    return _strict(render_template("v2/_breakglass_export.html", **_breakglass_export_ctx(name)))


@bp.route("/credentials/check", methods=["GET"])
def credentials_check_form():
    """"Check a break-glass file" (board 7, C), opened in place: a file and its passphrase."""
    from flask import request

    from modules.nsot import listref

    name = _credentials_list(request)
    if not listref.exists(name):
        return _strict(render_template("v2/_breakglass_refused.html",
                                       why=f"No list is named {name!r}: nothing to check.")), 404
    return _strict(render_template("v2/_breakglass_check.html", list_name=name, c=None))


@bp.route("/credentials/check", methods=["POST"])
def credentials_check():
    """Open the kept file IN MEMORY, compare each credential and the key with the ones in use,
    record who, when, the file's sha256 and the verdict, and draw the verdict in place. The
    passphrase and the file leave in nothing this route writes or answers."""
    from flask import request

    from modules import identity
    from modules.breakglass_export import check_file
    from modules.nsot import listref

    name = (request.form.get("list") or "").strip()
    if not listref.exists(name):
        return _strict(render_template("v2/_breakglass_refused.html", why=(
            f"No list is named {name!r}: nothing was opened."))), 404
    upload = request.files.get("file")
    blob = upload.read() if upload else b""
    actor = identity.identify(request).actor
    out = check_file(name, blob, request.form.get("passphrase") or "", actor=actor)
    blob = None
    log.info("breakglass: %s checked a file for %s: %s", actor, name,
             out.get("counts") if out.get("ok") else f"refused at {out.get('stage')}")
    return _strict(render_template("v2/_breakglass_check.html", list_name=name, c=out,
                                   filename=(upload.filename if upload else "")))


@bp.route("/credentials/drill", methods=["POST"])
def credentials_drill():
    """Record the offline drill (board 7, D): the receipt line `nmas-breakglass drill` printed
    where the file is kept, checked against a logged export of the list (its sha256, device
    count and key), then recorded; the drill's card redrawn in place. A receipt that matches no
    export is refused naming what it said and what the log holds."""
    import modules.breakglass as bg
    from flask import request

    from modules import breakglass_page, identity
    from modules.config import DATA_DIR
    from modules.nsot import listref

    name = (request.form.get("list") or "").strip()
    if not listref.exists(name):
        return _strict(render_template("v2/_breakglass_refused.html", why=(
            f"No list is named {name!r}: nothing was recorded."))), 404
    error = ""
    try:
        receipt = bg.parse_drill_receipt(request.form.get("receipt", ""))
        if receipt["list"] != name:
            raise bg.BreakglassError(f"the receipt is for {receipt['list']}, not {name}: record it "
                                     f"on {receipt['list']}'s Credentials")
        rows = [r for r in bg.all_exports(DATA_DIR).get("rows") or [] if r.get("list") == name]
        match = next((r for r in rows if r.get("sha256") == receipt["sha256"]), None)
        if not match:
            raise bg.BreakglassError(
                f"no export of {name} logged here has sha256 {receipt['sha256'][:12]}: this host "
                f"logged {W.counted(len(rows), 'export')}, the newest {str((rows[-1] if rows else {}).get('sha256', 'none'))[:12]}")
        held = len(match.get("devices") or {})
        if receipt["devices"] != held or receipt["key"] != (match.get("key_fingerprint") or "none"):
            raise bg.BreakglassError(
                f"the receipt says {W.counted(receipt['devices'], 'device')} and the key {receipt['key']}; that "
                f"export holds {held} and the key {match.get('key_fingerprint') or 'none'}")
        bg.record_drill(DATA_DIR, list_name=name, actor=identity.identify(request).actor,
                        receipt=receipt)
    except bg.BreakglassError as exc:
        error = f"Not recorded: {exc}."
    return _strict(render_template("v2/_breakglass_drill.html", list_name=name,
                                   d=breakglass_page.drill(name), error=error))


@bp.route("/credentials/intact", methods=["POST"])
def credentials_intact():
    """The browser's word on the download it just received (board 7, B): its sha256 of the
    bytes against the server's. Recorded either way, then the result card is drawn in place;
    a download not intact is said in danger and the export is not counted as current."""
    import modules.breakglass as bg
    from flask import request

    from modules import identity
    from modules.config import DATA_DIR
    from modules.nsot import listref

    name = (request.form.get("list") or "").strip()
    sha = (request.form.get("sha256") or "").strip().lower()
    got = (request.form.get("browser_sha256") or "").strip().lower()
    if not listref.exists(name) or not re.fullmatch(r"[0-9a-f]{64}", sha or "x"):
        return _strict(render_template("v2/_breakglass_refused.html", why=(
            f"Not recorded: the list {name!r} or the file's sha256 {sha[:16]!r} is not one the "
            "export sent."))), 400
    last = (bg.last_exports(DATA_DIR).get("by_list") or {}).get(name) or {}
    if last.get("sha256") != sha:
        return _strict(render_template("v2/_breakglass_refused.html", why=(
            f"Not recorded: {name}'s newest export is sha256 {str(last.get('sha256', ''))[:12]}, "
            f"and this download is {sha[:12]}: an export made since replaced it."))), 409
    actor = identity.identify(request).actor
    row = bg.record_intact(DATA_DIR, list_name=name, sha256=sha, browser_sha256=got,
                           actor=actor)
    log.info("breakglass: %s's download of %s %s intact", actor, name,
             "arrived" if row["ok"] else "did NOT arrive")
    from modules import breakglass_page
    # The record's card above redraws with the answer (out of band): a change leaves the screen
    # showing the new state, never "none exported" above a finished export.
    return _strict(render_template("v2/_breakglass_done.html", list_name=name, last=last,
                                   row=row, at=breakglass_page._iso(row["at"]),
                                   filename=request.form.get("filename", ""),
                                   devices=len(last.get("devices") or {}),
                                   r=breakglass_page.record(name), oob=True))


@bp.route("/help/<slug>", methods=["GET"])
def help_page(slug):
    """A manual page (NSOT_GUI_BRIEF section 10): ``docs/manual/``, rendered
    by ``modules.manual``. An unknown page is a 404 naming the pages there are."""
    from flask import abort

    from modules import manual
    try:
        doc = manual.load(slug)
    except manual.ManualError:
        abort(404)
    # The page draws `page`: its blocks with the lead diagram in the flow of the text. `html`
    # (the text without that diagram) and `lead` are the side panel's, which draws the
    # diagram first (`help_panel`), so the page is not handed them.
    doc = {k: v for k, v in doc.items() if k not in ("html", "lead")}
    return _page("v2/help.html", doc=doc, nav=manual.nav(), active_nav="help")


@bp.route("/help/panel", methods=["GET"])
def help_panel_list():
    """The side panel a card's one "How does this work?" opens when the card offers several
    operations (C4738, board how-per-card B): each page's title and first sentence
    (`manual.gist`, read from the page's own file) and Open, which opens that page in the same
    panel. ``pages`` names them, comma-separated; a name the manual lacks is said, never
    dropped."""
    from flask import request

    from modules import manual
    items, missing = [], []
    for entry in [s for s in (request.args.get("pages") or "").split(",") if s][:MOST_HOW_PAGES]:
        # An entry names a page, or one of its sections (`slug#section`), as one link's does.
        slug, _h, anchor = entry.partition("#")
        try:
            title = manual.page(slug)["title"]
            if anchor:
                title = f"{title} › {manual.section_title(slug, anchor)}"
            items.append({"entry": entry, "slug": slug, "anchor": anchor, "title": title,
                          "gist": manual.gist(slug, anchor)})
        except manual.ManualError:
            missing.append(entry)
    status = 200 if items and not missing else 404
    return _strict(render_template("v2/_help_panel_list.html", items=items,
                                   missing=missing)), status


#: The most operations one card's panel lists: the More menu's, the largest, offers 19.
MOST_HOW_PAGES = 30


@bp.route("/help/<slug>/panel", methods=["GET"])
def help_panel(slug):
    """One manual section for the side help panel an info link opens: the
    SAME file the Help page renders, never a second copy of the words."""
    from flask import request

    from modules import manual
    try:
        sec = manual.section(slug, request.args.get("section", ""))
    except manual.ManualError as exc:
        return _strict(render_template("v2/_help_panel.html", sec=None, error=str(exc))), 404
    return _strict(render_template("v2/_help_panel.html", sec=sec, error=""))


@bp.route("/help/installation", methods=["GET"])
def installation_card():
    """About's installation card alone, re-fetched when the CI verdict or the
    pushed comparison is re-read."""
    return _strict(render_template("v2/_installation.html", inst=installation(), who=_who()))


# ------------------------------------------------------------- the Update button
# (the operator, 2026-09-30; modules/update_op.py; docs/UPDATE.md). ONE page,
# two entry points: Needs attention's "behind what is pushed" row and Help >
# About. The page draws the preview from the `app-pushed` reader's stored
# value (no page load fetches or asks GitHub), confirms by the preview's hash,
# then waits on /health for the new commit, never on a timer.

def _update_ctx() -> dict:
    from flask import request

    from modules import update_op
    from modules.outbound import mask_payload
    from modules.preview_confirm import confirm_part

    from modules import host_steps
    from routes import health

    p = update_op.plan()
    return {"p": mask_payload(p), "hist": update_op.history(5),
            "owed": host_steps.owed(health._COMMIT) if health._COMMIT else None,
            "confirm": confirm_part(request, "confirm"),
            "words": update_op.OUTCOME_WORDS, "up_bound_s": update_op.UP_BOUND_S,
            "ci_badge": update_op.CI_BADGE, "step_words": update_op.STEP_WORDS,
            "check": check_state(),
            "update_run": update_op.run_card(p["facts"].get("target") or ""),
            "updater_timeout_s": update_op.UPDATER_TIMEOUT_S,
            # The host steps the person ticked, carried through a live redraw (C472): the
            # panel's redraw sends its boxes, and each stays ticked exactly when it was. The
            # confirm's own answer (routes/update.py) carries the boxes it posted the same way.
            "host_steps_ticked": set(request.values.getlist("host_step"))}


@bp.route("/update", methods=["GET"])
def update():
    """Update NMAS: the preview, the confirm, and the last update's outcome."""
    from modules import update_return
    from routes import health
    # The way back is the page's own card, outside the panel that redraws (C2523).
    return _page("v2/update.html", active_nav="help",
                 back=update_return.previous(health._COMMIT or ""), **_update_ctx())


@bp.route("/update/panel", methods=["GET"])
def update_panel():
    """The preview alone, re-fetched when the reader announces `app_version`."""
    return _strict(render_template("v2/_update.html", who=_who(), **_update_ctx()))


def _coverage() -> dict:
    """Monitoring > Coverage for the active list (P.9 (d)): the grid the coverage-fleet reader
    holds, with its age (C3166: no page load reads every device's saved config)."""
    from modules import monitoring_coverage
    from modules.nsot import listref

    return monitoring_coverage.held(listref.active().name)


@bp.route("/monitoring/coverage", methods=["GET"])
def coverage():
    """Monitoring > Coverage: each device by integration, from its committed
    golden, and the monitoring profile's batch Apply (NSOT_GUI_BRIEF 14.3)."""
    return _page("v2/coverage.html", c=_coverage(), active_nav="monitoring",
                 monitoring_tab="coverage")


@bp.route("/monitoring/coverage/table", methods=["GET"])
def coverage_table():
    """The table alone, re-fetched when goldens, intent or job health move.

    THE PERSON'S SELECTION SURVIVES THE REDRAW (C435): another person's deploy announces
    `goldens` and `intent` to every page, and the redraw ticked every offered row, so an
    untick reverted while its person chose. The redraw sends its form (`picked` and the
    ticked `device`s), and an offered row is ticked exactly when its person had it ticked.
    A row newly offered since arrives unticked: nothing joins a selection unseen."""
    from flask import request

    c = _coverage()
    if request.args.get("picked") == "1":
        kept = set(request.args.getlist("device"))
        for row in c["devices"]:
            if row.get("selectable"):
                row["checked"] = row["host"] in kept
    return _strict(render_template("v2/_coverage.html", c=c))


# ── Monitoring › Profile (C566, board A, signed off 2026-10-07) ──────────────────────────────

def _profile_ctx(op: dict = None, name: str = "") -> dict:
    """The Profile region's context for network *name*: the one the request's `list` names
    (`_monitoring_network`) when none is given, never the active network for every link
    (C972: a not-monitored row's Propose on Profile… for another network opened Default's)."""
    from modules import monitoring_profile_page as MP
    from modules.nsot import listref

    return {"p": MP.sections(listref.resolve(name or _monitoring_network())), "op": op}


def _profile_op(list_name: str, refused: str = "", choose: dict = None) -> dict:
    from modules import monitoring_profile_page as MP, preview_confirm
    from modules.nsot import profile as _p

    try:
        q = MP.proposal(list_name, choose=choose)
    except _p.ProfileRefused as exc:
        return {"state": "refused", "list": list_name,
                "why": (f"{list_name}'s committed profile cannot be read, so nothing is "
                        f"proposed: {exc}")}
    return {"state": "propose", "q": q, "may": preview_confirm.confirm_part(request, "approve"),
            "refused": refused, "list": list_name}


@bp.route("/monitoring/profile", methods=["GET"])
def monitoring_profile():
    """Monitoring › Profile: the committed profile, section by section, with how many devices
    hold each, of the network the link's `list` names (else the active one); ``propose=1``
    opens Propose's card in place (the button's link, and a deep link), with any ``choose`` of
    a section's version (C1269) the link carries."""
    from modules import monitoring_profile_page as MP

    name = _monitoring_network()
    op = (_profile_op(name, choose=MP.parse_choose(request.args.getlist("choose")))
          if request.args.get("propose") == "1" else None)
    return _page("v2/monitoring_profile.html", active_nav="monitoring",
                 monitoring_tab="profile", **_profile_ctx(op, name))


@bp.route("/monitoring/profile/table", methods=["GET"])
def monitoring_profile_table():
    """The region (the table, no card): what Cancel and Close put back."""
    return _strict(render_template("v2/_profile.html", **_profile_ctx()))


@bp.route("/monitoring/profile/rows", methods=["GET"])
def monitoring_profile_rows():
    """The table alone, re-read when intent, goldens or templates move; the card below is left
    as it is. Writes nothing."""
    return _strict(render_template("v2/_profile_table.html", **_profile_ctx()))


@bp.route("/monitoring/profile/recommended/<key>", methods=["GET"])
def monitoring_recommended(key):
    """C4471 (board recommended-configs): a recommended configuration's Add to the devices
    missing it… draws THE plan configuring it on them (`prerequisites.offer_many`: each
    device's intent change, then its deploy, the first `per_plan()` devices Coverage finds
    lacking it) by the plan's own card, in the slot under the profile; or the refusal in place.
    ``close`` is Cancel. A READ: one allowlisted read per device at most, and the preview writes
    nothing."""
    from flask import url_for

    from modules import monitoring_coverage, monitoring_profile_page as MP
    from modules.nsot import listref, prerequisites as PR
    from routes.device_v2 import prerequisite_drawn

    name = (request.args.get("list") or "").strip() or listref.active().name
    o = {"key": key, "network": name, "slot": "rec-" + PR.slug(key, "").rstrip("-"),
         "across": True, "url": url_for("v2.monitoring_recommended", key=key, list=name)}
    if request.args.get("close"):
        return _strict(render_template("v2/_prerequisite_offer.html", o=dict(o, state="closed")))
    if key not in PR.PREREQUISITES or not PR.PREREQUISITES[key].recommended:
        got = {"ok": False, "refused": f"{key!r} is not a recommended configuration"}
    elif not listref.exists(name):
        got = {"ok": False, "refused": f"{name!r} is not a network Mercury holds"}
    else:
        c = monitoring_coverage.fleet(listref.resolve(name), recommended=True)
        row = next(r for r in MP.recommended(c) if r["key"] == key)
        got = PR.offer_many(name, row["missing"], key)
    return prerequisite_drawn(dict(o, device=", ".join((got.get("devices") or []))),
                              name, got)


@bp.route("/monitoring/profile/propose", methods=["GET"])
def profile_propose_form():
    """Propose from the connectors: the preview, `profile_propose.propose`, with whether the
    network's templates render each changed section. Writes nothing. ``choose`` (repeated,
    ``<section>:<version id>``) is a person's choice between the versions of a section's shared
    fields the devices hold (C1269), previewed here and carried to the confirm."""
    from modules import monitoring_profile_page as MP
    from modules.nsot import listref

    name = (request.args.get("list") or "").strip() or listref.active().name
    return _strict(render_template("v2/_profile_op.html", op=_profile_op(
        name, choose=MP.parse_choose(request.args.getlist("choose")))))


@bp.route("/monitoring/profile/propose", methods=["POST"])
def profile_propose_commit():
    """The confirm: the proposal recomputed and refused when it moved, else committed as the
    verified person; the region redrawn with the result. The list is CARRIED from the card."""
    from modules import identity, monitoring_profile_page as MP

    name = (request.form.get("list") or "").strip()
    confirmed = (request.form.get("hash") or "").strip()
    if not name or not confirmed:
        op = {"state": "refused", "why": "No list or no proposal was named: nothing committed."}
        return _strict(render_template("v2/_profile.html", **_profile_ctx(op)), 400)
    actor = identity.request_actor()
    # The version choices the card previewed (C1269): in the hash, so a confirm carrying other
    # choices than it previewed is refused as moved.
    choose = MP.parse_choose(request.form.getlist("choose"))
    out = MP.commit(name, confirmed, actor, choose=choose)
    if out.get("outcome") == "committed":
        op = {"state": "committed", "r": out, "actor": actor, "list": name}
        code = 200
    elif out.get("outcome") == "moved":
        op, code = _profile_op(name, refused=out.get("reason", ""), choose=choose), 409
    else:
        op = {"state": "refused", "list": name,
              "why": out.get("reason") or out.get("why") or out.get("outcome")}
        code = 409 if out.get("outcome") != "nothing" else 200
    # The region redrawn is the confirmed network's, whichever network is active (C972).
    return _strict(render_template("v2/_profile.html", **_profile_ctx(op, name)), code)


def _monitoring_network() -> str:
    """The network a Monitoring request shows (P.8 step 8; decided 2026-10-04, the URL is
    authoritative): the one its `list` names, which `list_param` has already refused when no
    such list exists, else the active list. Every link the page draws carries it, so a copied
    link shows the same network."""
    from flask import request

    from modules.nsot import listref
    from routes.list_param import named_list

    named = named_list(request)
    return listref.resolve(named).name if named else listref.active().name


def _fleet_ctx() -> dict:
    from flask import request

    from modules import device_page
    return {"m": device_page.fleet_monitoring(_monitoring_network(),
                                              chosen_uid=request.args.get("dashboard", ""),
                                              range_text=request.args.get("range", "1h"))}


@bp.route("/monitoring", methods=["GET"])
def monitoring_page():
    """Monitoring: the FLEET dashboard by default, with the selector, and
    Coverage as a tab beside it (the operator, 2026-10-01). The top bar names the network
    the page shows, the address's when it names one (Stage 5 step 6: the page has no Network
    menu of its own)."""
    return _page("v2/monitoring.html", active_nav="monitoring", monitoring_tab="dashboards",
                 list_name=_monitoring_network(), **_fleet_ctx())


@bp.route("/monitoring/overview", methods=["GET"])
def monitoring_overview():
    """Monitoring › Overview (the UX fork's step 10a, board monitoring-overview): small charts
    on one range, each from a value the background holds, drawn with its age
    (`modules/monitoring_overview.py`). Its own address, so Dashboards keeps `/v2/monitoring`."""
    from flask import request

    from modules import monitoring_overview
    network = _monitoring_network()
    return _page("v2/monitoring.html", active_nav="monitoring", monitoring_tab="overview",
                 list_name=network,
                 o=monitoring_overview.view(network, request.args.get("range", "")))


@bp.route("/monitoring/dashboard", methods=["GET"])
def monitoring_dashboard():
    """The fleet dashboard alone: the selector, the range and the panels."""
    return _strict(render_template("v2/_fleet.html", **_fleet_ctx()))


@bp.route("/monitoring/panel/<uid>/<int:panel_id>", methods=["GET"])
def monitoring_panel(uid, panel_id):
    """One fleet panel's data, for the browser to draw: a panel the dashboard
    holds, with the dashboard's own query."""
    from flask import jsonify, request

    from modules import device_page
    payload, code = device_page.fleet_panel_data(_monitoring_network(), uid, panel_id,
                                                 request.args.get("range", "1h"))
    return jsonify(payload), code


# ---------------------------------------------------------------------------
# Monitoring > Alerts: every firing alert with the evidence pack Mercury gathered when it began
# (PHASE8_PLAN 15.9, P1, no AI; modules/evidence_pack.py). Reads only: the alerts reader's
# stores and the pack store, once each; the pack itself opens on expand.
# ---------------------------------------------------------------------------

_PACK_KEY = re.compile(r"^[0-9a-f]{20}$")


def _alerts_ctx() -> dict:
    from modules import evidence_pack

    want = request.args.get("open", "")
    return {"e": evidence_pack.tab(request.args.get("q", ""), request.args.get("kind", "")),
            "open_key": want if _PACK_KEY.match(want) else ""}


@bp.route("/monitoring/alerts", methods=["GET"])
def monitoring_alerts():
    """Monitoring > Alerts: each firing alert, grouped, a closed card with its pack."""
    return _page("v2/monitoring.html", active_nav="monitoring", monitoring_tab="alerts",
                 **_alerts_ctx())


@bp.route("/monitoring/alerts/list", methods=["GET"])
def monitoring_alerts_list():
    """The list alone, re-fetched when the alerts reader announces, with the tab's "Firing · N"
    out of band, so the count moves with the list (C2251: it kept the page-load count)."""
    ctx = _alerts_ctx()
    return _strict(render_template("v2/_alert_evidence.html", **ctx)
                   + render_template("v2/_alerts_firing_count.html", e=ctx["e"], oob=True))


@bp.route("/monitoring/alerts/pack/<pack_id>", methods=["GET"])
def monitoring_alert_pack(pack_id):
    """One pack, drawn in its card when the card opens; one that is not kept says so, in
    place (404)."""
    from modules import evidence_pack

    pid = pack_id[:64]
    got = (evidence_pack.read() if pid.startswith("ep-")
           else {"state": "ok", "error": "", "rows": []})
    match = [r for r in got["rows"] if r.get("id") == pid]
    pack = match[-1] if match else None
    html = render_template("v2/_evidence_pack.html", pack=pack, state=got["state"],
                           error=got["error"], pid=pid,
                           intact=evidence_pack.intact(pack) if pack else False,
                           **_explain_ctx(pack), explained=_explained(pack),
                           **_pack_context(pack, got["rows"]))
    return _strict(html, 200 if pack else 404)


def _pack_lineage(pack, rows) -> dict:
    """What a pack's card says of the packs of its alert (C1862): the pack built again from it
    (``successor``, the newest), and, on a pack of an older schema with none, whether Build
    again is offered (``rebuild``: its past alert found in the alert history) or why not.
    Reads the alert history only for such a pack."""
    from modules import alert_history, evidence_pack

    out = {"schema_now": evidence_pack.SCHEMA, "successor": None, "rebuild": None}
    if not pack:
        return out
    after = evidence_pack.superseded(rows).get(pack.get("id"))
    if after:
        out["successor"] = evidence_pack.pack_summary(after)
    elif evidence_pack.older_schema(pack):
        e, state, error = alert_history.episode_of(pack)
        out["rebuild"] = {"offered": e is not None, "why": "" if e is not None else (
            f"the alert history cannot be read ({error})" if state == "unreadable" else
            "the alert history holds no past alert this pack is of (its alert began before "
            "the history was kept, or it is still firing)")}
    return out


def _pack_context(pack, rows) -> dict:
    """What every drawing of one pack's card is handed beside the pack: its lineage
    (`_pack_lineage`, C1862) and, for an SDN detection's pack, ``sdn`` (C1867,
    `evidence_pack.sdn_view`: the switch's name, the pieces' references by evidence id and
    the meters its flows name, from the SDN reader's stored value, one read); {} otherwise.
    And ``section_counts``, each section's count by its reference as its collapsed summary
    names it (`evidence_pack.section_count`; board AlertsExplain revised 2026-10-29)."""
    from modules import evidence_pack
    from modules.heal import diagnose_page

    counts = {s.get("ref"): evidence_pack.section_count(s)
              for s in ((pack or {}).get("sections") or [])}
    # Diagnose… beside Explain (board H's amendment, artboard I; H16): from the pack alone,
    # reading nothing (`diagnose_page.from_pack`).
    return dict(_pack_lineage(pack, rows), sdn=evidence_pack.sdn_view(pack) if pack else {},
                section_counts=counts,
                diagnose=diagnose_page.from_pack(pack) if pack else None)


def _explain_ctx(pack) -> dict:
    """What an Explain control and answer draw for *pack*: its task (`explain.feature_for`: an
    SDN detection's pack is explained on its own pin, Haiku; the operator's replan of
    2026-11-09) and that task's model, in words."""
    from modules.ai import explain, profiles

    task = explain.feature_for(pack) if pack else explain.FEATURE
    pin = profiles.task(task)
    return {"explain_task": task,
            "explain_model": f"{profiles.profile(pin['model'])['words']}, {pin['model']}"}


def _pack_by_id(pid: str):
    """The evidence pack *pid*, or None (one read of the store)."""
    from modules import evidence_pack

    got = evidence_pack.read() if pid.startswith("ep-") else {"rows": []}
    match = [r for r in got.get("rows") or [] if r.get("id") == pid]
    return match[-1] if match else None


def _explained(pack):
    """The answer kept with *pack* as its card draws it (C1853), or None: a read of the
    answers store, never a call. A store that cannot be read is said in place."""
    from modules.ai import explain_answers

    if not pack:
        return None
    have = explain_answers.kept(pack)
    if have["state"] == "unreadable":
        return {"ok": False, "error": "answers_unreadable", "pack_id": pack.get("id", ""),
                "detail": f"the kept Explain answers cannot be read ({have['error']}), so an "
                          "answer kept with this pack cannot be shown"}
    return explain_answers.as_drawn(have["answer"], have["earlier"]) if have["answer"] else None


@bp.route("/attention/explain/<pack_id>", methods=["GET"])
def attention_explain(pack_id):
    """Board NA-R: an alert-backed item's Explain, drawn when the item is opened: the answer
    kept with its alert's evidence pack, the SAME block Monitoring › Alerts draws (`_explained`,
    a read of the answers store, never a call); with none, Explain offered, click only, behind
    its cost. A pack not built yet says so and links Monitoring › Alerts."""
    from modules import evidence_pack

    pid = pack_id[:64]
    got = (evidence_pack.read() if re.match(evidence_pack.PACK_ID, pid)
           else {"state": "ok", "error": "", "rows": []})
    match = [r for r in got["rows"] if r.get("id") == pid]
    pack = match[-1] if match else None
    return _strict(render_template("v2/_attention_explain.html", pack=pack, pid=pid,
                                   state=got["state"], error=got["error"],
                                   x=_explained(pack), **_explain_ctx(pack)))


#: A heal incident's id as the route takes one (`heal.incidents._new`).
_HEAL_INCIDENT = re.compile(r"^hi-[0-9a-f]{12}$")


@bp.route("/attention/heal-analysis/<network>/<incident_id>", methods=["GET"])
def attention_heal_analysis(network, incident_id):
    """Board H, H8 (docs/HEAL_TO_INTENT.md section 12): a can't-fix row's AI analysis, drawn
    when the item is opened, after Mercury's facts: what the analysis kept with the incident
    (`heal_analysis.drawn`, a read of its store, never a call), advisory; pending, off,
    capped, couldn't analyse or the provider not answering said in place. An incident id out
    of shape, or a network Mercury does not hold, is said and reads nothing."""
    iid = incident_id[:40]
    return _strict(render_template("v2/_heal_analysis.html",
                                   got=heal_analysis_of(network, iid), incident=iid))


def heal_analysis_of(network: str, incident_id: str) -> dict:
    """What `_heal_analysis.html` draws of one incident's AI analysis (its ``got``):
    `heal_analysis.drawn`, a read of what it kept and never a call; ``unknown`` for an id out
    of shape or a network Mercury does not hold, which reads nothing. The one page-side reader
    of the analysis: a can't-fix's Needs attention row asks it through its fragment, and the
    incident's own page through `with_heal_analysis`."""
    from modules.ai import heal_analysis
    from modules.nsot import listref

    iid = str(incident_id or "")[:40]
    if not _HEAL_INCIDENT.match(iid) or not listref.exists(str(network or "")[:80]):
        return {"state": "unknown", "error": "", "block": {}, "provenance": {}}
    got = heal_analysis.drawn(network[:80], iid)
    # C2490: an analysis "pending" for a can't-fix that will never be told is never asked; said.
    if (got.get("block") or {}).get("state") == "pending":
        from modules import heal_notice

        if heal_notice.missed(network[:80], iid):
            got = dict(got, block=dict(got["block"], state="missed",
                                       words=heal_notice.MISSED_WORDS + "."))
    # C3769 (Gate 2): the can't-fix analysis is folded into AI troubleshooting's investigation.
    # Where no analysis answered and the AI investigated this incident, its findings are drawn
    # in the analysis's place; an analysis kept before stays readable, drawn as it was.
    if (got.get("block") or {}).get("state") != "answered":
        inv = investigation_of(network[:80], iid)
        if inv:
            return {"state": "investigation", "error": "", "block": {}, "provenance": {},
                    "investigation": inv}
    return got


def investigation_of(network: str, incident_id: str) -> dict:
    """The AI's investigation of *incident_id* as a row draws it (`incidents_list._fixit_of`'s
    ``ai``: investigating since its start, or its one-line outcome), with its incident's page;
    ``{}`` when the AI never started on it or it cannot be read (the analysis's own state is
    drawn then). A read of the incident's records."""
    from modules import incident_page, incidents_list, troubleshoot_job

    try:
        found = incident_page.resolve(network, incident_id)
        if found.get("found") != "page":
            return {}
        ai = incidents_list._fixit_of(network, found)["ai"]
    except Exception as exc:                          # noqa: BLE001 (the analysis's state is drawn)
        log.warning("v2: %s's investigation could not be read: %s", incident_id, exc)
        return {}
    return dict(ai, href=troubleshoot_job.page_of(network, incident_id)) if ai else {}


def with_heal_analysis(section: dict) -> dict:
    """An incident's AI troubleshooting section (`fixit.section.drawn`'s) with its kept AI
    analysis in full (``analysis``), where the section says the incident is a can't-fix
    (``cant_fix``; C3488, the GUI review's item 2): the page drew only its one advisory line,
    and the answer itself only on the incident's Needs attention row. Changed in place. Where
    the analysis is folded into the AI's investigation (C3769), the section itself is the
    investigation's findings, so no analysis is added beside it."""
    if section.get("cant_fix"):
        got = heal_analysis_of(section.get("network"), section.get("id"))
        if got.get("state") != "investigation":
            section["analysis"] = got
    return section


@bp.route("/monitoring/alerts/pack/<pack_id>/explain", methods=["POST"])
def monitoring_alert_explain(pack_id):
    """Explain (PHASE8_PLAN 15.9, P1's one AI step; modules/ai/explain.py): the pack's
    hypotheses, each citing it, from one recorded call as the person who pressed Explain,
    drawn in the pack; a refusal says why in place. Nothing runs. The answer is kept with the
    pack (modules/ai/explain_answers.py, C1853): a pack that has one draws it and sends
    nothing, unless the press is Explain again (``again``), a new call."""
    from modules import identity
    from modules.ai import explain_answers, triggers

    pid = pack_id[:64]
    actor = identity.request_actor()
    got = explain_answers.press(pid, actor=actor, trigger=triggers.person(actor),
                                again=request.form.get("again") == "1")
    return _strict(render_template("v2/_explain_block.html", x=got, pack={"id": pid},
                                   **_explain_ctx(_pack_by_id(pid))))


# ---------------------------------------------------------------------------
# Monitoring > Alerts > History: the alerts that fired and resolved, from Mercury's alert
# history (modules/alert_history.py; the operator, 2026-10-26), each with its evidence pack or
# Build evidence. Reads only: the history store, the pack store and the alerts reader's stores,
# once each.
# ---------------------------------------------------------------------------

_ALERT_HISTORY_ARGS = ("q", "rule", "device", "range", "show")


def _alert_history_ctx() -> dict:
    from modules import alert_backfill, alert_history

    return {"h": alert_history.tab({k: request.args.get(k, "") for k in _ALERT_HISTORY_ARGS}),
            "bf": alert_backfill.summary(request.args.get("job", ""))}


@bp.route("/monitoring/alerts/history", methods=["GET"])
def monitoring_alerts_history():
    """Monitoring > Alerts > History: resolved alerts, grouped by rule and collapsed."""
    return _page("v2/monitoring.html", active_nav="monitoring", monitoring_tab="alerts",
                 alerts_view="history", **_alert_history_ctx())


@bp.route("/monitoring/alerts/history/list", methods=["GET"])
def monitoring_alerts_history_list():
    """The history alone, re-fetched when the alerts reader announces."""
    return _strict(render_template("v2/_alert_history.html", **_alert_history_ctx()))


@bp.route("/monitoring/alerts/history/backfill", methods=["GET"])
def monitoring_alerts_history_backfill():
    """Whether Grafana's past was read in, alone: re-read at each step of a running read and
    when the alerts announce (modules/alert_backfill.summary). Writes nothing."""
    from modules import alert_backfill

    return _strict(render_template("v2/_alert_backfill.html",
                                   bf=alert_backfill.summary(request.args.get("job", ""))))


@bp.route("/monitoring/alerts/history/backfill/start", methods=["POST"])
def monitoring_alerts_history_backfill_start():
    """Read Grafana's past in (C4274): the backfill as a job the person who pressed it started
    (modules/alert_backfill.start), the part drawn running at once. A read already running is
    refused, naming who started it."""
    from modules import alert_backfill, identity

    try:
        job = alert_backfill.start(identity.request_actor())
    except RuntimeError as exc:
        return _strict(f'<p class="refusal" id="ah-backfill">Couldn\'t start: {escape(str(exc))}; '
                       'nothing new was started.</p>', 409)
    return _strict(render_template("v2/_alert_backfill.html",
                                   bf=alert_backfill.summary(job)))


@bp.route("/monitoring/alerts/history/<episode_id>/evidence", methods=["POST"])
def monitoring_alert_history_evidence(episode_id):
    """Build evidence for a past alert that has no pack (modules/evidence_pack.
    build_for_episode): its pack rebuilt as of its time, each section marked captured,
    rebuilt or missing, kept frozen, as the person who pressed it; drawn in place with Explain.
    A pack already kept for it is drawn, never built again."""
    from modules import alert_history, evidence_pack, identity
    from modules.filestore import PathLock

    eid = episode_id[:40]
    if not _PACK_KEY.match(eid):
        return _strict('<p class="refusal">Couldn\'t load: no alert in the history is named '
                       f'{escape(eid)}.</p>', 404)
    actor = identity.request_actor()
    # One build at a time across processes (two tabs pressing it build one pack); its own lock,
    # so a build reading Loki never holds the pack store the reader appends to.
    with PathLock(alert_history.build_lock_path):
        e, state, error = alert_history.find(eid)
        if e is None:
            why = (f"the alert history cannot be read ({error})" if state == "unreadable"
                   else f"no alert {eid} is in the alert history")
            return _strict(f'<p class="refusal">Couldn\'t load: {escape(why)}; nothing was '
                           'built.</p>', 404)
        packs = evidence_pack.read()
        if packs["state"] == "unreadable":
            return _strict('<p class="refusal">Couldn\'t load: the evidence packs cannot be '
                           f'read ({escape(packs["error"])}); nothing was built.</p>', 503)
        kept = alert_history.pack_for(e, alert_history._pack_index(packs["rows"]))
        rows = packs["rows"]
        if kept:
            pack = next(r for r in reversed(rows) if r.get("id") == kept["id"])
        else:
            pack = evidence_pack.build_for_episode(e, actor=actor)
            got = evidence_pack.record(pack)
            if not got["ok"]:
                return _strict('<p class="refusal">Couldn\'t keep the evidence pack: '
                               f'{escape(got["error"])}; nothing was kept.</p>', 503)
            log.info("alert history: %s built the evidence pack %s for %s on %s", actor,
                     pack["id"], e["rule"], e["device"] or e["address"] or "no one device")
            rows = rows + [pack]
    html = render_template("v2/_evidence_pack.html", pack=pack, state="ok", error="",
                           pid=pack["id"], intact=evidence_pack.intact(pack),
                           **_explain_ctx(pack), explained=_explained(pack),
                           **_pack_context(pack, rows))
    return _strict(html)


@bp.route("/monitoring/alerts/pack/<pack_id>/rebuild", methods=["POST"])
def monitoring_alert_pack_rebuild(pack_id):
    """Build again (C1862): a kept pack of an older schema than this release's built again from
    the alert history as of its alert's time, with this release's evidence, as the person who
    pressed it (modules/evidence_pack.build_for_episode, *rebuild_of*). The kept pack is never
    rewritten: the new one is kept beside it with its own id, names it, and is the one History
    and Explain read from now. One already built again from it is drawn, never built twice."""
    from modules import alert_history, evidence_pack, identity
    from modules.filestore import PathLock

    pid = pack_id[:64]
    if not re.match(evidence_pack.PACK_ID, pid):
        return _strict('<p class="refusal">Couldn\'t load: no evidence pack is named '
                       f'{escape(pid)}; nothing was built.</p>', 404)
    actor = identity.request_actor()
    # Build evidence's lock, across processes: two tabs or two workers pressing it build one
    # pack, and what is already kept is read only while the lock is held.
    with PathLock(alert_history.build_lock_path):
        packs = evidence_pack.read()
        if packs["state"] == "unreadable":
            return _strict('<p class="refusal">Couldn\'t load: the evidence packs cannot be '
                           f'read ({escape(packs["error"])}); nothing was built.</p>', 503)
        match = [r for r in packs["rows"] if r.get("id") == pid]
        if not match:
            return _strict(f'<p class="refusal">Couldn\'t load: no evidence pack {escape(pid)} '
                           'is kept; nothing was built.</p>', 404)
        old, rows = match[-1], packs["rows"]
        pack = evidence_pack.superseded(rows).get(pid)
        if pack is None:
            if not evidence_pack.older_schema(old):
                return _strict(
                    f'<p class="refusal">Couldn\'t build again: pack {escape(pid)} is of schema '
                    f'{evidence_pack.schema_of(old)}, this release\'s '
                    f'({evidence_pack.SCHEMA}); nothing was built.</p>', 409)
            e, state, error = alert_history.episode_of(old)
            if e is None:
                why = (f"the alert history cannot be read ({error})" if state == "unreadable"
                       else "the alert history holds no past alert this pack is of")
                return _strict(f'<p class="refusal">Couldn\'t build again: {escape(why)}; '
                               'nothing was built.</p>', 404)
            pack = evidence_pack.build_for_episode(e, actor=actor, rebuild_of=old)
            got = evidence_pack.record(pack)
            if not got["ok"]:
                return _strict('<p class="refusal">Couldn\'t keep the evidence pack: '
                               f'{escape(got["error"])}; nothing was kept.</p>', 503)
            log.info("alert history: %s built the evidence pack %s again as %s (schema %s to "
                     "%s) for %s on %s", actor, pid, pack["id"], evidence_pack.schema_of(old),
                     evidence_pack.SCHEMA, e["rule"], e["device"] or e["address"]
                     or "no one device")
            rows = rows + [pack]
    html = render_template("v2/_evidence_pack.html", pack=pack, state="ok", error="",
                           pid=pack["id"], intact=evidence_pack.intact(pack),
                           **_explain_ctx(pack), explained=_explained(pack),
                           **_pack_context(pack, rows))
    return _strict(html)


# ---------------------------------------------------------------------------
# Monitoring > Coverage's batch Apply (P.9 step d2): the preview, the confirm
# and the result, drawn server-side from the six-part contract (today's
# renderer emits inline handlers, which the strict policy refuses). The
# devices are applied in the ROLLOUT ORDER the preview shows and sets:
# sequential, the circuit breaker stopping after repeated failed devices.
# ---------------------------------------------------------------------------

#: The scopes this page applies, each with its words: the network's
#: monitoring profile's lines (P.9 b), or only the IP SLA probes committed to
#: the devices' intent (P.9 d4's add path, from the IP SLA page).
SCOPE_WORDS = {
    "profile": {"title": "Apply the monitoring profile",
                "sub": ("To the devices chosen, one at a time in the order below. Each "
                        "receives exactly the program shown, and only the profile's lines."),
                "has_all": "it already has every line the profile supplies",
                "only": ("No line outside the profile's is sent, and nothing on a device is removed "
                         "unless you ticked it above."),
                "none_can": "No device here can receive the profile now: each says why above.",
                "all_nothing": ("Nothing to apply: every device chosen already has every line the "
                                "profile supplies.")},
    "ip_sla": {"title": "Send the IP SLA probes",
               "sub": ("The probes just committed to these devices' intent, one device at a time in "
                       "the order below. Each receives exactly the program shown: its new IP SLA "
                       "operations and their schedules, nothing else."),
               "has_all": "it already runs every IP SLA probe its intent declares",
               "only": ("No line but an IP SLA operation or its schedule is sent, and nothing on a "
                        "device is removed."),
               "none_can": "No device here can receive its probes now: each says why above.",
               "all_nothing": ("Nothing to send: every device chosen already runs every probe its "
                               "intent declares.")},
    # Devices › Plan a deploy for the ticked devices (7.4's board B, signed off 2026-10-04;
    # built 2026-10-10): each device's WHOLE committed intent, merge-only, in a rollout order.
    "intent": {"title": "Deploy committed intent",
               "sub": ("To the devices ticked on Devices, one at a time in the order below. Each "
                       "receives exactly the program shown: what its committed intent renders "
                       "that it lacks, verified and rolled back alone if it fails."),
               "has_all": "it already holds everything its committed intent renders",
               "only": "Merge-only: nothing on a device is removed.",
               "none_can": "No device here can be deployed to now: each says why above.",
               "all_nothing": ("Nothing to deploy: every device chosen already holds everything "
                               "its committed intent renders.")},
    # Coverage's combined deploy (artboard A2, signed off 2026-10-02): its own page.
    "templates": {"title": "Deploy missing templates",
                  "sub": ("Each device gets ONE program: every template it is missing, in the order "
                          "shown, sent and verified as one change, rolled back as one. Nothing else "
                          "in its intent is sent. Devices go one at a time, in this order; the "
                          "first that fails stops the rest."),
                  "has_all": "it already has every template the profile and its intent supply",
                  "only": ("No line outside the missing templates is sent, and nothing on a device "
                           "is removed."),
                  "none_can": "No device here can receive its templates now: each says why above.",
                  "all_nothing": ("Nothing to deploy: every device chosen already has every "
                                  "template the profile and its intent supply.")},
}


class UnknownScope(ValueError):
    """A scope this page does not apply; nothing is planned or sent."""


#: The page's scope -> the deploy plan's (`routes.deploy.SCOPES`): `intent` is the whole
#: committed intent, the plan's empty scope, named here so it is never a default.
PLAN_SCOPE = {"intent": ""}


def plan_scope(scope: str) -> str:
    return PLAN_SCOPE.get(scope, scope)


def _scope(req=None) -> str:
    """The scope the request carries (the preview's form, or the confirm's
    body), `profile` when none is named. An unknown one is refused, never
    read as the profile (a lookup that misses is a fact about the query)."""
    from modules.nsot import profile_apply
    if req is None:
        return profile_apply.SCOPE
    got = req.args.get("scope")
    if got is None and req.method == "POST":
        got = req.form.get("scope")
    got = (got or profile_apply.SCOPE).strip()
    if got not in SCOPE_WORDS:
        raise UnknownScope(f"unknown scope {got!r}: this page applies "
                           + " or ".join(sorted(SCOPE_WORDS)) + "; nothing was planned or sent")
    return got


def _apply_args(req, names: list = None) -> dict:
    """What the preview form carries: the list, the devices in the rollout
    order (a move or a leave-out applied), the superseded lines ticked for
    removal (by id) and each one's stated reason. A `move` comes from Coverage's
    combined deploy (`_coverage_deploy_preview.html`); the batch Apply's preview
    reorders in the page and sends its devices in the order shown (C888). *names*, when
    given, are the devices in place of the request's (Devices' all matching, resolved by
    `devices_deploy`)."""
    from routes.list_param import named_list

    order = []
    for d in (req.args.getlist("device") if names is None else names):
        d = d.strip()
        if d and d not in order:
            order.append(d)
    move = (req.args.get("move") or "").strip()
    if ":" in move:
        way, name = move.split(":", 1)
        if name in order:
            i = order.index(name)
            j = i - 1 if way == "up" else i + 1 if way == "down" else i
            if 0 <= j < len(order):
                order[i], order[j] = order[j], order[i]
    drop = (req.args.get("drop") or "").strip()
    order = [d for d in order if d != drop]
    picked, reasons = {}, {}
    for d in order:
        ids = [i for i in req.args.getlist(f"rm::{d}") if i]
        if ids:
            picked[d] = ids
        for i in ids:
            reasons[(d, i)] = (req.args.get(f"why::{d}::{i}") or "").strip()
    # The paired deploy (C1909): the link the two ticked devices are both ends of, as a
    # two-device commit offers it (`paired_deploy.link_text`).
    return {"list": named_list(req), "order": order, "picked": picked, "reasons": reasons,
            "pair": (req.args.get("pair") or "").strip()}


#: A template's name in Coverage's words, for a section of the program (CDP has no column).
_TEMPLATE_WORDS = {"snmp": "SNMP", "syslog": "Syslog", "heartbeat": "Heartbeat", "ntp": "NTP",
                   "management": "Management sources",
                   "lldp": "LLDP", "telemetry": "Telemetry", "ip_sla": "IP SLA", "cdp": "CDP"}


def _sent_templates(sc: dict) -> list:
    """The templates the program SENDS, in Coverage's words (`monitoring_coverage.sent_columns`,
    the one home the arrival watch shares)."""
    from modules.monitoring_coverage import sent_columns
    return [_TEMPLATE_WORDS.get(k, k) for k in sent_columns(sc)]


def _coverage_words(list_name: str, rows: list) -> None:
    """Artboard A2's not-reporting words on each row, from Coverage's own reading of the chosen
    devices (one stored read, `monitoring_coverage.fleet`): each configured template whose data
    is not arriving, NOT part of the deploy, with where its cause is looked for."""
    from modules import monitoring_coverage as MC
    from modules.device import load_saved_devices
    from modules.nsot import listref

    names = {r["name"] for r in rows}
    words = dict(MC.COLUMNS)
    try:
        ref = listref.resolve(list_name)
        devs = [(ref, d) for d in load_saved_devices(ref.csv_path)
                if (d.get("hostname") or "").strip() in names]
        by_host = {r["host"]: r for r in MC.fleet(ref, devices=devs)["devices"]}
    except Exception as exc:                            # noqa: BLE001
        log.warning("coverage deploy: Coverage could not be read for %s: %s", list_name, exc)
        by_host, why = {}, f"Coverage could not be read ({type(exc).__name__}: {exc})"
    else:
        why = ""
    for r in rows:
        cov = by_host.get(r["name"])
        r["coverage_unread"] = why or ("" if cov else "not in Coverage's reading")
        r["not_reporting"] = [{"name": words[k], "words": cov["cells"][k]["words"],
                               "where": cov["cells"][k].get("where", "")}
                              for k in (cov or {}).get("not_reporting") or []]


def _apply_page_ctx(req, scope: str, names: list = None) -> dict:
    """The batch preview's PAGE as it draws at once (C3166: no page load waits on a
    computation): its words, its network and the devices chosen, and ``starting``, the address
    its preview region asks once the page has drawn (`profile_apply_preview`, which plans every
    device with `_apply_ctx`, 0.5 to 1.7 s a device on the host). The address carries what the
    page's own request carried for the plan (the devices in their order, a move or a leave-out
    already applied, each ticked removal and its reason, the paired link), so the region plans
    what the page would have. With nothing chosen, the page's one sentence, as before."""
    from urllib.parse import urlencode

    from flask import url_for

    args = _apply_args(req, names)
    ctx = _apply_base(args, scope)
    if args["order"]:
        params = [("list", ctx["list_name"]), ("scope", scope)]
        params += [("device", d) for d in args["order"]]
        params += [(k, v) for k, v in req.args.items(multi=True)
                   if k.startswith(("rm::", "why::")) or k == "pair"]
        ctx["starting"] = url_for("v2.profile_apply_preview") + "?" + urlencode(params)
    return ctx


def _apply_base(args: dict, scope: str) -> dict:
    """What the batch preview's page and its preview both start from (`_apply_page_ctx`,
    `_apply_ctx`): the network, the devices in their order and the scope's words, nothing
    planned yet."""
    from modules.nsot import listref

    return {"list_name": args["list"] or listref.active().name, "order": args["order"],
            "rows": [], "preview": None, "confirm_body": None, "ready": [], "scope": scope,
            "words": SCOPE_WORDS[scope], "pair": None, "starting": ""}


def _apply_ctx(req, scope: str = None, names: list = None) -> dict:
    """The batch preview: every device's profile-scoped plan, as
    `routes.deploy.plan_devices` with scope `profile` computes it, masked on the way out
    AFTER every hash is computed, and the confirm body built from those
    hashes, so the confirm sends exactly what this preview showed."""
    from modules.outbound import mask_payload
    from modules.preview_confirm import deploy_preview
    from routes.deploy import plan_devices

    args = _apply_args(req, names)
    scope = scope or _scope(req)
    ctx = _apply_base(args, scope)
    list_name = ctx["list_name"]
    if not args["order"]:
        return ctx
    devices = plan_devices(list_name, args["order"], remove=args["picked"], scope=plan_scope(scope))
    # Each ticked removal needs its stated reason in the confirm hash (Mode B,
    # C140): the keys are known only once the removal is planned, so a ticked
    # line with a reason is planned again carrying it.
    authorise = {}
    for d in devices:
        rm = d.get("removals") or {}
        auth = [{"line": key, "reason": args["reasons"].get((d.get("device"), rid), "")}
                for rid, key in zip(rm.get("ids") or [], rm.get("keys") or [])]
        if any(a["reason"] for a in auth):
            authorise[d["device"]] = [a for a in auth if a["reason"]]
    if authorise:
        devices = plan_devices(list_name, args["order"], remove=args["picked"],
                               authorise=authorise, scope=plan_scope(scope))
    preview = deploy_preview(devices, req, scope=plan_scope(scope))
    out = mask_payload({"devices": devices, "preview": preview})
    # Each masked secret named by its reference, never its kind (C2293), each device by its own
    # committed intent; after masking.
    from modules.nsot import secret_refs
    intents = {d.get("device"): secret_refs.intent_for_names(list_name, d.get("device"))
               for d in out["devices"] if d.get("device")}
    out["devices"] = [secret_refs.label_by_ref(d, intents.get(d.get("device")) or {})
                      for d in out["devices"]]
    out["preview"]["targets"] = [secret_refs.label_by_ref(t, intents.get(t.get("name")) or {})
                                 for t in out["preview"].get("targets") or []]
    # The six parts keep a target's state and selectability under "what", and
    # its program, operands and gates under "targets": one row of both.
    by_name = {t["name"]: dict(t) for t in out["preview"]["targets"]}
    for w in out["preview"]["what"]["targets"]:
        by_name.setdefault(w["name"], {}).update(state=w.get("state", ""),
                                                 selectable=w.get("selectable"),
                                                 why_not=w.get("why_not", ""))
    rows, ready = [], []
    for d in out["devices"]:
        name = d.get("device", "")
        t = by_name.get(name) or {}
        sc = d.get("profile_scope") or {}
        chosen = set((d.get("removals") or {}).get("ids") or [])
        superseded = [{"id": s.get("id", ""),
                       "text": " > ".join(list(s.get("chain") or []) + [s["line"].strip()]),
                       "why_not": s.get("why_not", ""), "picked": s.get("id") in chosen,
                       "reason": args["reasons"].get((name, s.get("id")), "")}
                      for s in sc.get("superseded") or []]
        row = {"name": name, "state": t.get("state", ""), "selectable": t.get("selectable"),
               "program": (t.get("program") or {}).get("lines") or [],
               "none": (t.get("program") or {}).get("none", ""),
               "notes": (t.get("program") or {}).get("notes") or [],
               "verify": (t.get("program") or {}).get("verify"),
               "templates": _sent_templates(sc),
               "gates": t.get("gates") or [], "operands": t.get("operands") or [],
               "superseded": superseded,
               "authorisation_error": d.get("authorisation_error", ""),
               "blocking": list(d.get("blocking_reasons") or []),
               "refused": d.get("refused") or d.get("error") or "",
               "busy": d.get("busy") or ""}
        # A ticked removal with no stated reason (or any line awaiting one)
        # is not confirmable: the apply would refuse it, so it is not offered
        # (the shared preview checks only dangerous and re-added lines).
        if t.get("selectable") and d.get("authorisation_ok") is False:
            row.update(selectable=False, state="not_authorised")
        # NOTHING TO SEND (C295, the operator, 2026-10-01): a device that
        # already holds every line the profile supplies reads so, leaves the
        # rollout order (no Earlier, Later or Leave out to give it), and is no
        # part of the confirm.
        row["nothing"] = bool(row["selectable"] and not row["program"])
        if row["nothing"]:
            row.update(selectable=False, state="nothing")
        rows.append(row)
        if row["selectable"]:
            ready.append(name)
    if scope == "templates":
        _coverage_words(list_name, rows)
    # The devices with nothing to send go last in the order the page carries,
    # so Earlier and Later move a device past a neighbour the person can see.
    rows = [r for r in rows if not r["nothing"]] + [r for r in rows if r["nothing"]]
    ctx["order"] = [r["name"] for r in rows]
    ctx.update(rows=rows, preview=out["preview"], ready=ready,
               all_nothing=bool(rows) and all(r["nothing"] for r in rows))
    if args["pair"]:
        ctx["pair"] = _pair_ctx(list_name, scope, args, devices, ready)
        if ctx["pair"]["refused"]:
            # Both ends, or neither: never a batch of the two deployed one by one.
            ready = ctx["ready"] = []
        elif ctx["pair"]["order"]:
            # The order is Mercury's, from its management path to each end (C1965): the rows,
            # the page's order and the confirm's, in it.
            rank = {n: i for i, n in enumerate(ctx["pair"]["order"])}
            rows.sort(key=lambda r: rank.get(r["name"], len(rank)))
            ready = ctx["ready"] = sorted(ready, key=lambda n: rank.get(n, len(rank)))
            ctx["order"] = [r["name"] for r in rows]
    if ready:
        # The confirm body, computed HERE from the hashes this preview drew: the
        # browser sends it back unchanged, in the rollout order.
        plan = {d["device"]: d for d in devices}
        ctx["confirm_body"] = {
            "list": list_name, "order": ready, "scope": scope,
            "confirmations": {n: plan[n].get("capture_hash", "") for n in ready},
            "command_hashes": {n: plan[n].get("command_hash", "") for n in ready},
            "remove": {n: list((plan[n].get("removals") or {}).get("ids") or [])
                       for n in ready if (plan[n].get("removals") or {}).get("ids")},
            "authorise": {n: authorise[n] for n in ready if n in authorise}}
        if ctx["pair"]:
            ctx["confirm_body"]["pair"] = ctx["pair"]["link"]
    return ctx


def _pair_ctx(list_name: str, scope: str, args: dict, devices: list, ready: list) -> dict:
    """The paired deploy on the plan (C1909, board F7-Q): the link the two ticked devices are
    both ends of, what verify will read across it (`paired_deploy.link_checks`, from the
    programs drawn and committed intent), and why it is refused when it is: a scope other than
    the whole intent, a link that does not read, devices other than its two ends, an end not
    in its device's committed intent, an end that cannot be deployed now (both or neither), or
    an order Mercury's management path cannot give (C1965, `paired_deploy.order_for`: which end
    goes first, and why, from the Topology read). ``{"link", "words", "checks", "refused",
    "order", "order_words"}``."""
    from modules.nsot import paired_deploy as PD
    from routes.deploy import _committed_intents_of

    try:
        link = PD.link_of(args["pair"])
    except PD.LinkRefused as exc:
        return {"link": args["pair"], "words": args["pair"], "checks": [], "refused": str(exc),
                "order": [], "order_words": ""}
    out = {"link": PD.link_text(link), "words": PD.link_words(link), "checks": [],
           "refused": "", "order": [], "order_words": ""}
    if scope != "intent":
        return dict(out, refused="a paired deploy sends each device's whole committed intent, "
                                 f"and this plan is scoped to {scope}")
    intents, err = _committed_intents_of(list_name)
    why = (f"committed intent could not be read ({err})" if err
           else PD.link_problem(link, intents, args["order"]))
    if why:
        return dict(out, refused=why)
    not_ready = [h for h, _p in PD.ends(link) if h not in ready]
    if not_ready:
        return dict(out, refused=(
            f"{' and '.join(not_ready)} has nothing to send or cannot be deployed now (each says "
            "why below), and both ends of the link change together, or neither does"))
    programs = {d.get("device"): d.get("commands") or [] for d in devices}
    decided = PD.order_for(link, PD.topology(list_name), programs)
    if decided["refused"]:
        return dict(out, refused=decided["refused"])
    return dict(out, checks=PD.checks_words(PD.link_checks(link, programs, intents)),
                order=decided["order"], order_words=decided["words"])


@bp.route("/monitoring/apply", methods=["GET"])
def profile_apply():
    """Apply the monitoring profile to the devices chosen: one
    batch preview, the rollout order drawn and settable, then one confirm."""
    from flask import request
    try:
        scope = _scope(request)
        # C3166: the page draws at once, its preview region planning once the page has drawn;
        # Coverage's combined deploy's heading takes its count (the devices with something to
        # send) from the region's answer, which carries it out of band.
        ctx = _apply_page_ctx(request, scope)
    except UnknownScope as exc:
        return _strict(str(escape(str(exc))), 400)
    # Coverage's combined deploy is its own page (artboard A2); the profile and IP SLA
    # scopes keep the stepper's (signed off 2026-10-02).
    page = "v2/coverage_deploy.html" if ctx["scope"] == "templates" else "v2/apply.html"
    return _page(page, active_nav="monitoring", monitoring_tab="coverage", **ctx)


@bp.route("/monitoring/apply/preview", methods=["GET"])
def profile_apply_preview():
    """The preview alone, planned again: a device moved or left out, a
    superseded line ticked for removal, or a reason typed."""
    from flask import request
    try:
        ctx = _apply_ctx(request)
    except UnknownScope as exc:
        return _strict(str(escape(str(exc))), 400)
    part = ("v2/_coverage_deploy_preview.html" if ctx["scope"] == "templates"
            else "v2/_apply_preview.html")
    return _strict(render_template(part, **ctx))


#: The confirm body's structured fields, each sent as JSON in its own form field (C850: the
#: preview draws them into the confirm's `hx-vals`, as the device page's Deploy does), and what
#: each is when absent.
CONFIRM_JSON_FIELDS = {"order": [], "confirmations": {}, "command_hashes": {}, "remove": {},
                       "authorise": {}}


def _confirm_fields(form, names) -> dict:
    """The confirm's structured fields, read from *form*: {name: value}. A field that is not
    JSON of its kind raises ValueError naming it."""
    import json

    out = {}
    for name in names:
        default = CONFIRM_JSON_FIELDS[name]
        raw = form.get(name)
        try:
            value = json.loads(raw) if raw else default
        except ValueError:
            raise ValueError(f"the field {name} is not readable JSON") from None
        if not isinstance(value, type(default)):
            raise ValueError(f"the field {name} is not a {type(default).__name__}")
        out[name] = value
    return out


def _apply_answer(job: str, code: int = 200, started_op: str = "", refused: str = ""):
    """The batch's card (`v2/_apply_job.html`): where it is, then its result; or, as the
    confirm's answer, the batch just started (the confirm drawn again as started) or the
    confirm refused with nothing sent."""
    if refused:
        return _strict(render_template("v2/_apply_job.html", j=None, job="", run=None,
                                       arrivals=None, refused=refused), code)
    from modules import arrival_watch, deploy_job
    got = deploy_job.state(job)
    if got and not (got.get("list") or "").strip():
        # C839: a record naming no network is refused, naming that, never a 500: where its
        # devices are held, and so where it is, is read in a network.
        return _strict(str(escape(
            f"Couldn't load: the batch {job} has a record that names no network (its `list` "
            "is missing or empty), so where it is cannot be read. What each device received "
            "is in its receipts and in the saved config history.")), 409)
    run = deploy_job.run_card(got, got["list"], q=request.args.get("q", "")) if got else None
    # C1499: a finished batch on a scope this page previews offers each failed device's Retry:
    # a new preview of that device alone, never a resend of this batch's hash.
    scope = (got or {}).get("scope") or ""
    retry = deploy_job.failed_devices(got) if scope in SCOPE_WORDS else []
    # A paired deploy (C1909) is never retried one end at a time: a failed pair offers its plan
    # again, both ends ticked, the link carried.
    pair = ((got or {}).get("payload") or {}).get("pair")
    if pair:
        retry = []
    again = pair if pair and deploy_job.failed_devices(got) else None
    return _strict(render_template("v2/_apply_job.html", j=got, job=job, run=run,
                                   arrivals=arrival_watch.state(job), started_op=started_op,
                                   retry=retry, retry_scope=scope, pair=pair, again=again),
                   code if got or started_op else 404)


@bp.route("/monitoring/apply/confirm", methods=["POST"])
def profile_apply_confirm():
    """Start the confirmed batch as a job, as the verified person, in the
    rollout order. Every device's program is computed again by the apply and
    compared with the hash this confirm carries; a moved one is refused alone,
    with nothing sent to it. Posted by htmx from the preview's confirm, the body the preview
    drew in its fields (C850), its `order` the rollout list as the page shows it (C888);
    answers 202 with the job's card, drawn in place below the preview, or 400 with the
    refusal and nothing sent: an order that is not exactly the confirmed devices, each once,
    is refused naming both."""
    from flask import request

    from modules import deploy_job, identity
    from modules.nsot import listref

    form = request.form
    try:
        scope = _scope(request)
    except UnknownScope as exc:
        return _apply_answer("", 400, refused=str(exc))
    list_name = (form.get("list") or "").strip()
    if not list_name or not listref.exists(list_name):
        return _apply_answer("", 400, refused=(
            "No known list named: the batch records into one list's repository, so the list "
            "comes from the preview you confirmed. Nothing was sent."))
    try:
        data = _confirm_fields(form, CONFIRM_JSON_FIELDS)
    except ValueError as exc:
        return _apply_answer("", 400, refused=f"Nothing confirmed: {exc}. Nothing was sent.")
    order = [d for d in data["order"] if isinstance(d, str) and d]
    confirmations, hashes = data["confirmations"], data["command_hashes"]
    # A device in the order with no confirmation is refused by the order check below, which
    # names both sides (C1265: a second check of it here could not be observed).
    if not order or any(not hashes.get(d) for d in order):
        return _apply_answer("", 400, refused=(
            "Nothing confirmed: every device needs the capture and command hashes its preview "
            "showed. Nothing was sent."))
    # The order is the person's, set in the page (C888: a move plans nothing, since no
    # device's program or hash depends on its place), and is bound HERE: it must be exactly
    # the devices whose hashes this confirm carries, each once. A device dropped from it or
    # named twice would run a batch the preview never showed.
    if len(order) != len(set(order)) or set(order) != set(confirmations):
        return _apply_answer("", 400, refused=(
            f"Nothing confirmed: the rollout order sent ({', '.join(order)}) is not exactly the "
            f"devices this confirm carries hashes for ({', '.join(sorted(confirmations))}), "
            "each once. Nothing was sent."))
    job = deploy_job.start(
        list_name, order, confirmations, hashes,
        authorise=data["authorise"], remove=data["remove"],
        scope=plan_scope(scope), actor=identity.request_actor(),
        actor_kind=getattr(identity.identify(request), "kind", ""),
        ident=identity.verified_identity())
    return _apply_answer(job, 202,
                         started_op="deploy" if scope == "intent" else "monitoring-templates")


@bp.route("/monitoring/apply/confirm-pair", methods=["POST"])
def pair_apply_confirm():
    """Start the paired deploy (C1908, C1909; board F7-Q) as a job, as the verified person: both
    ends of the link the preview drew, each device's program computed again by the apply and
    compared with the hash this confirm carries (a moved one refuses BOTH, nothing sent to
    either), the second end sent only when the first deployed, the link verified once both
    applied, both rolled back if either end or the link fails (`modules.nsot.paired_deploy`).
    Posted by htmx from the plan's confirm, as the batch Apply's is; answers 202 with the job's
    card, or 400 with the refusal and nothing sent: a scope other than the whole intent, a
    link that does not read, an order that is not exactly the link's two ends, or an order
    other than the one Mercury's management path gives now (C1965), or none it can give."""
    from flask import request

    from modules import deploy_job, identity
    from modules.nsot import listref
    from modules.nsot import paired_deploy as PD
    from routes.deploy import _committed_intents_of

    form = request.form
    scope = (form.get("scope") or "").strip()
    if scope != "intent":
        return _apply_answer("", 400, refused=(
            "Nothing confirmed: a paired deploy sends each device's whole committed intent "
            f"(scope intent), and this confirm carries {scope or 'no scope'!r}. Nothing was "
            "sent."))
    list_name = (form.get("list") or "").strip()
    if not list_name or not listref.exists(list_name):
        return _apply_answer("", 400, refused=(
            "No known list named: the paired deploy records into one list's repository, so the "
            "list comes from the preview you confirmed. Nothing was sent."))
    try:
        data = _confirm_fields(form, ("order", "confirmations", "command_hashes", "authorise"))
        link = PD.link_of(form.get("pair", ""))
    except (ValueError, PD.LinkRefused) as exc:
        return _apply_answer("", 400, refused=f"Nothing confirmed: {exc}. Nothing was sent.")
    order = [d for d in data["order"] if isinstance(d, str) and d]
    confirmations, hashes = data["confirmations"], data["command_hashes"]
    if not order or any(not hashes.get(d) for d in order):
        return _apply_answer("", 400, refused=(
            "Nothing confirmed: every device needs the capture and command hashes its preview "
            "showed. Nothing was sent."))
    if len(order) != len(set(order)) or set(order) != set(confirmations):
        return _apply_answer("", 400, refused=(
            f"Nothing confirmed: the rollout order sent ({', '.join(order)}) is not exactly the "
            f"devices this confirm carries hashes for ({', '.join(sorted(confirmations))}), "
            "each once. Nothing was sent."))
    intents, err = _committed_intents_of(list_name)
    why = (f"committed intent could not be read ({err})" if err
           else PD.link_problem(link, intents, order))
    if why:
        return _apply_answer("", 400, refused=f"Nothing confirmed: {why}. Nothing was sent.")
    # The order (C1965): Mercury's, from its management path to each end, judged again; one
    # that moved since the preview is refused, naming both (the apply judges it a third time,
    # with the programs, `routes.deploy.apply_batch`).
    decided = PD.order_for(link, PD.topology(list_name))
    if decided["refused"]:
        return _apply_answer("", 400, refused=(
            f"Nothing confirmed: {decided['refused']}. Nothing was sent."))
    if decided["order"] != order:
        return _apply_answer("", 400, refused=(
            f"Nothing confirmed: the order moved. This confirm carries {', '.join(order)}; "
            f"Mercury's management path now gives {decided['words']}. Plan both ends again. "
            "Nothing was sent."))
    job = deploy_job.start(
        list_name, order, confirmations, hashes, authorise=data["authorise"], remove={},
        scope="", actor=identity.request_actor(),
        actor_kind=getattr(identity.identify(request), "kind", ""),
        ident=identity.verified_identity(), pair=link)
    return _apply_answer(job, 202, started_op="deploy")


@bp.route("/monitoring/apply/job/<job>", methods=["GET"])
def profile_apply_job(job):
    """Where the batch is, in the rollout order, then its result: drawn from
    the receipts the apply wrote. Redrawn when the job announces."""
    return _apply_answer(job)


# ---------------------------------------------------------------------------
# Monitoring > IP SLA (P.9 d4, the ADD path): the profile's policy, the probes
# it suggests for the chosen devices (where each lives, what path it
# measures, why there, its expected CPU cost), one commit of the ticked ones
# into the devices' intent, then the batch Apply scoped to IP SLA lines.
# Changing a running probe is the re-create (C290), gated on staged run 9.
# ---------------------------------------------------------------------------

def _ip_sla_unsent(ref, name: str) -> tuple:
    """C1499: ``(rows, error)``, a row per device whose committed IP SLA intent its golden does
    not run (`ip_sla_policy.unsent`): ``{on, ops, last}``, ``last`` its newest IP SLA send when
    that one did not deploy (``{at, words, reason}``). Every golden read in one `cat-file`
    batch and the receipts once, never a read per device (the scale rule)."""
    from modules.neighbours import committed_intents
    from modules.nsot import ip_sla_policy, receipts
    from modules.preview_confirm import OUTCOME_WORDS
    from modules.readers.netbox_lag import goldens_by_device

    intents, err = committed_intents(ref.repo_dir)
    if err:
        return [], err
    holding = {h: hv for h, hv in (intents or {}).items() if (hv or {}).get("ip_sla")}
    if not holding:
        return [], ""
    goldens, _ids, gerr = goldens_by_device(name, ref, list(holding))
    if gerr:
        return [], gerr
    by_on = {}
    for r in ip_sla_policy.unsent(holding, goldens):
        by_on.setdefault(r["on"], []).append(r)
    if not by_on:
        return [], ""
    newest = {}
    for row in receipts.read(name, limit=400).get("rows") or []:      # newest first
        dev = row.get("device")
        if dev in by_on and dev not in newest and row.get("scope") == ip_sla_policy.SCOPE:
            newest[dev] = row
    out = []
    for on, ops in by_on.items():
        last = newest.get(on)
        if last and last.get("outcome") != "deployed":
            # The instant as recorded: the page draws it by the one clock (C3290).
            last = {"at": last.get("at") or "",
                    "words": OUTCOME_WORDS.get(last.get("outcome"), last.get("outcome", "")),
                    "reason": " ".join(str(last.get("reason") or "").split())}
        else:
            last = None
        out.append({"on": on, "ops": ops, "last": last})
    return out, ""


def _ip_sla_ctx(req) -> dict:
    from modules.nsot import ip_sla_policy, listref, profile
    from routes.list_param import named_list

    name = named_list(req) or listref.active().name
    ref = listref.resolve(name) if listref.exists(name) else None
    chosen = []
    for d in req.args.getlist("device"):
        d = d.strip()
        if d and d not in chosen:
            chosen.append(d)
    ctx = {"list_name": name, "chosen": chosen, "policy": None, "plan": None, "error": "",
           "defaulted": False,
           "policies": [(p, ip_sla_policy.POLICY_WORDS[p]) for p in profile.IP_SLA_POLICIES],
           "default_frequency": ip_sla_policy.DEFAULT_FREQUENCY}
    if ref is None:
        # Said once, under the title, in words (Stage 5 step 6: the survey's IP SLA line, two
        # boxes each saying "no list named 'Lab'"); the two sections are not drawn.
        ctx["error"] = f"no list named {name!r}"
        ctx["missing"] = (f"IP SLA probes can't be shown for {name}: Mercury holds no network "
                          "by that name, so it has no policy or probe to read.")
        return ctx
    ctx["policy"] = ip_sla_policy.policy_view(ref)
    # C1499: probes committed and not on their device (a send that failed after the batch
    # committed intent), listed whatever was chosen, each with its Retry.
    ctx["unsent"], ctx["unsent_error"] = _ip_sla_unsent(ref, name)
    if not chosen:
        # Opened from the tab: every device whose committed intent declares no
        # probe, said as such (a population the page chose is named).
        chosen, err = ip_sla_policy.without_probes(ref)
        ctx.update(chosen=chosen, defaulted=True, error=err)
        if err:
            return ctx
    # The plan whenever there is a policy (C1491): its frequency changes for probes that already
    # run concern every device, not only the chosen ones without a probe.
    if (ctx["policy"]["section"] or {}).get("policy"):
        try:
            got = ip_sla_policy.plan(ref, chosen)
        except ip_sla_policy.Refused as exc:
            ctx["error"] = str(exc)
        else:
            by_on = {}
            for s in got["suggestions"]:
                by_on.setdefault(s["on"], []).append(s)
            got["by_on"] = [{"on": on, "rows": rows, "cost": got["cost_by_device"].get(on, "")}
                            for on, rows in by_on.items()]
            ctx["commit_body"] = {"list": name, "devices": chosen,
                                  "fingerprint": got["fingerprint"]}
            # Carried only as the page draws it (every carried field is drawn): the
            # suggestions and their costs as `by_on`, the fingerprint in the commit's body, and
            # no row's platform, which only the costs and the operation's text needed.
            for k in ("suggestions", "cost_by_device", "fingerprint"):
                got.pop(k, None)
            for row in [r for g in got["by_on"] for r in g["rows"]] + got.get("retunes", []):
                row.pop("platform", None)
            ctx["plan"] = got
    return ctx


def _decline_ctx(req, values) -> dict:
    """The decline card's context (C718's board B and D): the list it carries, the entry
    (`decline.entry`, a read), and who would confirm."""
    from modules import identity
    from modules.nsot import decline, listref
    from modules.nsot.intent_ops import public
    from modules.preview_confirm import confirm_part

    name = (values.get("list") or "").strip() or listref.active().name
    device = (values.get("device") or "").strip()
    section = (values.get("section") or "").strip()
    undo = values.get("undo") == "1"
    if not listref.exists(name):
        return {"state": "refused", "list": name, "device": device, "section": section,
                "undo": undo, "error": f"no network named {name!r}: nothing was committed"}
    ident = identity.identify(req)
    e = decline.entry(name, device, section, reason=values.get("reason", ""),
                      actor=ident.actor if ident.is_identified else "",
                      at=(values.get("at") or "").strip(), undo=undo)
    return {"state": "refused" if e["error"] else "preview", "list": name, "device": device,
            "section": section, "undo": undo, "e": public(e), "error": e["error"],
            "confirm": confirm_part(req, "approve"),
            "words": decline.WORDS.get(section, section)}


@bp.route("/monitoring/decline", methods=["GET"])
def decline_card():
    """Decline… or Undo decline… (C718, board B and D): the reason, the intent change it
    records and its checks, bound by hash. A READ: nothing is written; typing the reason asks
    again. `close=1` answers the empty slot (Cancel)."""
    if request.args.get("close") == "1":
        return _strict('<div id="decline-card"></div>')
    return _strict(render_template("v2/_decline.html", d=_decline_ctx(request, request.args)))


@bp.route("/monitoring/decline/confirm", methods=["POST"])
def decline_confirm():
    """Record the confirmed decline (or its undo) in the device's intent as the verified
    person: computed again under the device's hold and refused if it moved; one intent commit
    (`decline.apply`). Nothing is sent to the device."""
    from modules import identity
    from modules.nsot import decline, listref

    f = request.form
    name = (f.get("list") or "").strip()
    d = {"list": name, "device": (f.get("device") or "").strip(),
         "section": (f.get("section") or "").strip(), "undo": f.get("undo") == "1"}
    d["words"] = decline.WORDS.get(d["section"], d["section"])
    if not listref.exists(name):
        d.update(state="refused", error=f"no network named {name!r}: nothing was committed")
        return _strict(render_template("v2/_decline.html", d=d)), 400
    if not (f.get("hash") or "").strip():
        d.update(state="refused", error="the confirm carried no preview hash: nothing was "
                                        "committed; open Decline… again")
        return _strict(render_template("v2/_decline.html", d=d)), 400
    out = decline.apply(name, d["device"], d["section"], (f.get("hash") or "").strip(),
                        actor=identity.identify(request).actor or "",
                        reason=f.get("reason", ""), at=(f.get("at") or "").strip(),
                        undo=d["undo"])
    d.update(state="result", out=out)
    return _strict(render_template("v2/_decline.html", d=d))


@bp.route("/monitoring/ip-sla", methods=["GET"])
def ip_sla():
    """The IP SLA policy and the probes it suggests for the devices chosen on
    Coverage (those running none)."""
    from flask import request
    return _page("v2/ip_sla.html", active_nav="monitoring", monitoring_tab="coverage",
                 **_ip_sla_ctx(request))


# ---------------------------------------------------------------------------
# Monitoring > Heartbeat (NSOT_PLAN P.7's heartbeat generator, as an action):
# re-measure every device's window, preview old against new, confirm, write
# the rules file, then the one host step with every value filled in.
# ---------------------------------------------------------------------------

def _heartbeat_ctx() -> dict:
    """The page's plan as the heartbeat-plan reader holds it (C3166: measured on every load
    before, about 14 s for 12 devices), with its age; whether the written file is installed
    is read here (two local files' hashes)."""
    import json

    from modules import heartbeat_windows as HW
    h = HW.held()
    plan = h["plan"] or {}
    # The page carries what it draws (C871: the walk, reaching a held plan, found the
    # installed rules' whole text, their hash and paths and the datasource carried and never
    # drawn); the confirm's body, sent back whole, is one string.
    shown = {k: plan[k] for k in ("rows", "restarts", "heartbeat", "not_expected", "needs")
             if k in plan} or None
    # A refusal with no plan held is the page's error; beside a held plan it is said with it.
    ctx = {"plan": shown, "error": "" if h["plan"] else h["error"],
           "refused": h["error"] if h["plan"] else "", "no_store": h["no_store"],
           "held_at": h["at"], "failed": h["failed"], "reading": h["reading"],
           "state": {}, "host_step": "",
           # Who wrote the newest re-measure, and when: all the page says of the record.
           "last": {k: v for k, v in HW.last_written().items() if k in ("actor", "at")},
           "confirm_body": json.dumps({"fingerprint": plan.get("fingerprint", ""),
                                       "bound": plan.get("bound") or {}}) if plan else ""}
    path = plan.get("written_path", "")
    ctx["state"] = HW.state(path)
    if ctx["state"].get("pending"):
        ctx["host_step"] = HW.host_step(path or HW._script().OUT)
    return ctx


@bp.route("/monitoring/heartbeat", methods=["GET"])
def heartbeat():
    """Each device's heartbeat window: installed against measured now, the
    check's own verdict, and the re-measure's confirm. The windows are the installation's
    (every network's devices told to heartbeat, Default's log store, one rules file), so the
    page says so under any network's header, naming the chosen one (C1993)."""
    from modules import list_settings
    from modules.nsot import listref

    name = listref.active_name()
    return _page("v2/heartbeat.html", active_nav="monitoring", monitoring_tab="heartbeat",
                 chosen=name,
                 chosen_is_default=list_settings.is_default(name), **_heartbeat_ctx())


@bp.route("/monitoring/heartbeat/apply", methods=["POST"])
def heartbeat_apply():
    """Write the re-measured rules as the verified person, refusing a moved
    measurement; the page then names the host step that installs them."""
    from flask import jsonify, request

    from modules import heartbeat_windows as HW
    from modules import identity

    data = request.get_json(silent=True) or {}
    try:
        picked = data.get("picked")
        out = HW.apply(data.get("fingerprint") or "", identity.request_actor(),
                       picked=picked if isinstance(picked, list) else None,
                       bound=data.get("bound") if isinstance(data.get("bound"), dict) else None)
    except HW.Refused as exc:
        return jsonify({"ok": False, "error": str(exc)}), 409
    return jsonify({"ok": True, **out})


def _ip_sla_ref(data):
    from modules.nsot import listref
    name = (data.get("list") or "").strip()
    if not name or not listref.exists(name):
        return None
    return listref.resolve(name)


@bp.route("/monitoring/ip-sla/policy", methods=["POST"])
def ip_sla_policy_set():
    """Commit the profile's IP SLA policy and frequency as the verified
    person, bound to the profile the page showed."""
    from flask import jsonify, request

    from modules import identity
    from modules.nsot import ip_sla_policy

    data = request.get_json(silent=True) or {}
    ref = _ip_sla_ref(data)
    if ref is None:
        return jsonify({"ok": False, "error": "no known list named: nothing was committed"}), 400
    try:
        freq = int(data.get("frequency"))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "the frequency is a whole number of seconds: "
                                              "nothing was committed"}), 400
    if not 10 <= freq <= 3600:
        return jsonify({"ok": False, "error": "the frequency is 10 to 3600 seconds: nothing was "
                                              "committed"}), 400
    try:
        out = ip_sla_policy.set_policy(ref, (data.get("policy") or "").strip(), freq,
                                       identity.request_actor(), data.get("profile_hash") or "")
    except ip_sla_policy.Refused as exc:
        return jsonify({"ok": False, "error": str(exc)}), 409
    return jsonify({"ok": True, **out})


@bp.route("/monitoring/ip-sla/commit", methods=["POST"])
def ip_sla_commit():
    """Commit the ticked suggestions into the devices' intent (one commit, as
    the verified person), refusing a plan that moved; answers with the scoped
    batch Apply that sends them."""
    from flask import jsonify, request, url_for

    from modules import identity
    from modules.nsot import ip_sla_policy

    data = request.get_json(silent=True) or {}
    ref = _ip_sla_ref(data)
    if ref is None:
        return jsonify({"ok": False, "error": "no known list named: nothing was committed"}), 400
    chosen = [d for d in (data.get("devices") or []) if isinstance(d, str) and d]
    picked = [k for k in (data.get("picked") or []) if isinstance(k, str) and k]
    try:
        out = ip_sla_policy.apply(ref, chosen, picked, data.get("fingerprint") or "",
                                  identity.request_actor())
    except ip_sla_policy.Refused as exc:
        return jsonify({"ok": False, "error": str(exc)}), 409
    out["url"] = url_for("v2.profile_apply", list=ref.name, scope=ip_sla_policy.SCOPE,
                         device=out["devices"])
    return jsonify({"ok": True, **out})


# ---------------------------------------------------------------------------
# Devices (NSOT_GUI_BRIEF 3.3; step 4): the list, from a fixed number of
# reads whatever its size (modules/device_list.py).
# ---------------------------------------------------------------------------

def _devices_ctx(req) -> dict:
    from modules import device_list
    from modules.nsot import listref

    ref = listref.active()
    return {"d": device_list.listing(ref, q=req.args.get("q", ""),
                                     state=req.args.get("state", ""),
                                     platform=req.args.get("platform", "")),
            "list_name": ref.name, "states": device_list.STATES}


@bp.route("/devices", methods=["GET"])
def devices():
    """Devices: every device of the active list, pending onboardings among
    them, searchable and filtered; ticking rows raises the selection bar. Opened from In
    progress on an adoption (``adopt_job``, C3601), its card loads that job's result."""
    from flask import request

    from modules.nsot import capture_job
    return _page("v2/devices.html", active_nav="devices",
                 adopt_job=capture_job.job_id(request.args.get("adopt_job")),
                 adopt_host=(request.args.get("hostname") or "").strip()[:64],
                 **_devices_ctx(request))


@bp.route("/devices/table", methods=["GET"])
def devices_table():
    """The list alone: searched or filtered, or redrawn when a reader moves it.

    THE PERSON'S TICKS SURVIVE THE REDRAW (C472, C435's shape): a reader or another person's
    commit redraws the list, and the redraw sends its form, so a row is ticked exactly when
    its person had it ticked. Rows start unticked, so nothing joins a selection unseen."""
    from flask import request

    ctx = _devices_ctx(request)
    ticked = set(request.args.getlist("device"))
    for row in ctx["d"].get("rows") or []:
        row["checked"] = row.get("name") in ticked
    return _strict(render_template("v2/_devices.html", **ctx))


@bp.route("/devices/reported", methods=["GET"])
def devices_reported():
    """The switches this network's controllers report that are not devices here (C1989): the
    Devices list's own part, loaded after it so the list never waits on it."""
    from modules import device_list
    from modules.nsot import listref

    ref = listref.active()
    return _strict(render_template("v2/_devices_reported.html", list_name=ref.name,
                                   r=device_list.reported(ref.name)))


# ---------------------------------------------------------------------------
# Devices › Save (C593, boards A and C, approved 2026-10-04): the ticked devices, or every
# device of the network, saved to startup and recorded as golden together
# (`modules/nsot/save_op.py`). The page is the plan; the confirm starts a job; the card is
# redrawn when the job announces `save`, and as each device steps.
# ---------------------------------------------------------------------------

def _save_selection(req, ref) -> list:
    """The devices a Save names: ``all=1`` for every device of the network; ``match=1`` for
    every device the Devices list's search and filters match, resolved here
    (`device_list.matching`); else each ``device`` the Devices page's form ticked, in its
    order."""
    from modules import device_list
    from modules.nsot.restore import _devices_of

    if req.values.get("all") == "1":
        return [d["hostname"] for d in _devices_of(ref.name) if d.get("hostname")]
    every = device_list.matching(ref, req.values)
    if every is not None:
        return every
    return list(dict.fromkeys(d for d in req.values.getlist("device") if d))


@bp.route("/devices/deploy", methods=["GET"])
def devices_deploy():
    """Devices › Plan a deploy for the ticked devices (7.4's board B): each device's whole
    committed intent, one preview in a rollout order, then one confirm whose run is a job,
    drawn in place (the batch Apply's page, preview, confirm and job, with scope `intent`).
    Devices' ALL MATCHING (``match=1``) is resolved here from the list's search and filters
    (`device_list.matching`); the preview then carries each device it planned by name."""
    from flask import request

    from modules import device_list
    from modules.nsot import listref
    from routes.list_param import named_list

    every = device_list.matching(listref.resolve(named_list(request) or listref.active().name),
                                 request.args)
    # C3166: the page draws at once; its preview region plans once the page has drawn.
    ctx = _apply_page_ctx(request, "intent", names=every)
    return _page("v2/apply.html", active_nav="devices", **ctx)


@bp.route("/devices/save", methods=["GET"])
def save():
    """Devices › Save: what Save would do for the selection, from stored records only, and
    its confirm; opened on a Save's job (``job``: In progress's link, C3601), that run's
    card."""
    from modules import save_page
    from modules.nsot import capture_job, listref
    from modules.preview_confirm import confirm_part
    from routes.list_param import named_list

    # An unknown named list is refused before this runs (routes/list_param.py).
    ref = listref.resolve(named_list(request) or listref.active().name)
    # A scope in place of a selection (C1232: `no_golden`, every device with no committed
    # golden); an unknown one is refused, naming the ones there are.
    scope = (request.values.get("scope") or "").strip()
    job = (request.args.get("job") or "").strip()
    if job:
        s = save_page.job_card(ref.name, job, capture_job.get(job),
                               q=request.args.get("q", ""),
                               outcome=request.args.get("outcome", ""))
    elif scope:
        s = save_page.scope_card(ref.name, scope, may=confirm_part(request, "confirm"))
    else:
        s = save_page.plan_card(ref.name, _save_selection(request, ref),
                                may=confirm_part(request, "confirm"))
    return _page("v2/save.html", active_nav="devices", s=s, list_name=ref.name), \
        (400 if s["state"] == "refused" and not job else 200)


@bp.route("/devices/save/confirm", methods=["POST"])
def save_confirm():
    """Start the confirmed Save as a job, as the verified person, bound to the plan's hash: a
    plan that moved is refused with nothing sent. The card then waits for the job."""
    from modules import identity, save_page
    from modules.nsot import capture_job, listref, save_op

    name = (request.form.get("list") or "").strip()
    if not name or not listref.exists(name):
        return _strict(render_template("v2/_save.html", s={
            "state": "refused", "list": name, "error": (
                f"the confirm names no network this server knows ({name or 'none given'}), "
                "and a Save records into one network's repository. Nothing was sent.")}), 400)
    hosts = list(dict.fromkeys(d for d in request.form.getlist("device") if d))
    confirmed = (request.form.get("hash") or "").strip()
    if not hosts or not confirmed:
        return _strict(render_template("v2/_save.html", s={
            "state": "refused", "list": name, "devices": hosts, "error": (
                "the confirm carried no devices or no plan to be bound to. Nothing was "
                "sent.")}), 400)
    got = save_op.start(name, hosts, identity.request_actor(), confirmed)
    if "refused" in got:
        return _strict(render_template("v2/_save.html", s={
            "state": "refused", "list": name, "devices": hosts, "error": got["refused"]}), 409)
    s = save_page.job_card(name, got["job"], capture_job.get(got["job"]))
    return _strict(render_template("v2/_save.html", s=s))


@bp.route("/devices/save/job/<job>", methods=["GET"])
def save_job(job):
    """The Save card for its job: running, its result, or why there is none. Re-read when the
    job announces `save` or a device steps; the search and outcome filter ride along."""
    from modules import save_page
    from modules.nsot import capture_job

    s = save_page.job_card(request.args.get("list", ""), job, capture_job.get(job),
                           q=request.args.get("q", ""), outcome=request.args.get("outcome", ""))
    return _strict(render_template("v2/_save.html", s=s))


@bp.route("/diagnostics/stall", methods=["POST"])
def stall_capture():
    """C2003: a page that has just shown its stale note records the stall (static/js/nmas_v2.js,
    `reportStall`): the page's own view of its live connection, with the app's view of that
    connection added here (`stall_capture.server_view`), kept for History's "Page stalls".
    JSON, answered with ``{"ok", "error"}``: 400 for a body that is not a stall, 429 for a tab
    past its per-minute count, 500 when the record could not be written."""
    from flask import current_app, jsonify

    from modules import identity
    from modules import stall_capture as SC
    from modules.nsot import listref

    from urllib.parse import parse_qs, urlsplit

    sent = request.get_json(silent=True)
    sent = sent if isinstance(sent, dict) else {}
    live = sent.get("live") if isinstance(sent.get("live"), dict) else {}
    # The network the stalled page was on: its own address's (`?list=`), else the person's.
    page = str((sent.get("page") or {}).get("page") or "") if isinstance(sent.get("page"),
                                                                         dict) else ""
    named = (parse_qs(urlsplit(page).query).get("list") or [""])[0]
    got = SC.record(sent, actor=identity.request_actor(),
                    network=named or listref.active_name(),
                    server=SC.server_view(str(live.get("sid") or ""),
                                          current_app.extensions.get("socketio")))
    if got["ok"]:
        return jsonify({"ok": True, "error": ""})
    code = 500 if got["entry"] else (429 if "last minute" in got["error"] else 400)
    return jsonify({"ok": False, "error": got["error"]}), code


@bp.route("/operations/seen", methods=["POST"])
def seen_run():
    """A verified person marks one entry of the In progress list's "Finished, not opened yet"
    opened or dismissed (C3081). A v2 route, so the press is one of the page's own; its one
    handler is the In progress chip's, `routes.operations.mark_seen`, beside the chip it
    draws again."""
    from routes import operations
    return operations.mark_seen()


@bp.route("/attention/recheck", methods=["POST"])
def attention_recheck():
    """Run the check again on a Needs attention row (the operator's overnight item 9,
    2026-11-12): a v2 route, so the press is one of the page's own; its one handler is
    `routes.attention.recheck`, beside the row's acknowledge."""
    from routes import attention
    return attention.recheck()


@bp.route("/attention/withdraw", methods=["POST"])
def attention_withdraw():
    """Withdraw one acknowledgement (C2971): form ``row``, ``event`` and ``at`` name it, ``why``
    is the person's reason. Recorded by `acknowledgements.withdraw` as the verified caller
    beside the acknowledgement it names (both kept); its row comes back on Needs attention
    while its event stands. Answers with the control drawn again in place: withdrawn (200), or
    the refusal naming what it compared with the reason kept (409). Sends nothing."""
    from modules import acknowledgements as ACK
    from modules import identity
    from routes.device_v2 import _strict

    form = request.form
    w = ACK.handle({"row": form.get("row") or "", "event": form.get("event") or "",
                    "at": form.get("at") or ""})
    why = form.get("why") or ""
    actor = identity.request_actor()
    try:
        ACK.withdraw(w["row"], w["event"], w["at"], why=why, by=actor,
                     verified=identity.actor_verification(actor))
    except ACK.Refused as exc:
        return _strict(render_template("v2/_ack_withdraw.html", w=w, withdrawn=False,
                                       refused=str(exc), why=why), 409)
    return _strict(render_template("v2/_ack_withdraw.html", w=w, withdrawn=True, refused=None,
                                   why=""))
