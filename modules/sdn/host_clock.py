"""modules/sdn/host_clock.py — a controller host's clock against Mercury's own (C2982).

A controller booted with a wrong hardware clock read 2019 until NTP corrected it, so its
start time and the files it wrote then carried 2019 dates, and nothing in Mercury said so.

**The read is one Mercury makes already.** An HTTP answer carries the time of the host that
gave it (``Date``), so the SDN reader's own connection test, every 30 s, reads the controller
host's clock with no account there and no second request (measured 2026-12-20 on the lab's
Ryu: the header is sent, and stood 0.7 s from Mercury's clock, inside its one second). A
controller reached through a proxy answers with the proxy's clock: the words say "the host
that answers for it".

**The skew is what the answer proves, never an estimate.** The header holds whole seconds and
was written somewhere between the request and the answer, so the host's clock is off by at
least the distance from that whole range (`heard`): a slow answer can hide a small skew and
never makes one.

**Which clock is wrong is not decided here.** Both are named, and Mercury's own host says
whether NTP sets its clock (`own_ntp`). The controller host's NTP state is read by a person, on
Show commands: ``timedatectl status --no-pager`` (a Linux host's listed read).
"""

import calendar
import email.utils
import time

#: From here a skew is said. A host NTP sets is within a fraction of a second (0.7 s measured,
#: the header's own second included); 5 s is past any answer's rounding, and far under what
#: breaks a certificate check or puts a record before the event it follows.
SKEW_SECONDS = 5.0


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def heard(date_header, asked: float, answered: float):
    """What one answer says of its host's clock: ``{"offset_s", "said", "ours"}``, or None when
    it carries no readable time. *asked* and *answered* are Mercury's own clock around the
    request; ``offset_s`` is the least the host's clock is off by (negative: behind), 0 when the
    header's second lies inside the request."""
    parsed = email.utils.parsedate_tz(str(date_header or ""))
    if not parsed:
        return None
    try:
        said = calendar.timegm(parsed[:6] + (0, 0, 0)) - (parsed[9] or 0)
        out = {"said": _iso(said), "ours": _iso(answered)}
    except (ValueError, OverflowError, OSError):
        return None
    low, high = said - answered, said + 1 - asked
    off = low if low > 0 else high if high < 0 else 0.0
    return dict(out, offset_s=round(off, 1))


def skewed(clock) -> bool:
    return bool(clock) and abs(clock.get("offset_s") or 0) >= SKEW_SECONDS


def kept(clock, before, now_iso: str, ntp=None):
    """*clock* as the reader stores it: with ``since``, the first read of this skew (the last
    read's, *before*, while it lasts; "" for a clock that agrees), and Mercury's own NTP state,
    asked only while a skew stands."""
    if not clock:
        return None
    if not skewed(clock):
        return dict(clock, since="")
    return dict(clock, since=(before or {}).get("since") or now_iso,
                own_ntp=(ntp or own_ntp)())


def own_ntp() -> str:
    """Whether NTP has set the clock of the host Mercury runs on: "yes", "no", or "" when it
    could not be asked (no systemd)."""
    from modules import job_health

    rc, out = job_health._run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"])
    said = out.strip()
    return said if rc == 0 and said in ("yes", "no") else ""


def words(clock) -> str:
    """The skew in a few words: "4 min 10 s behind Mercury's", "agrees with Mercury's"."""
    from modules.run_stepper import duration_words

    if not skewed(clock):
        return "agrees with Mercury's"
    off = clock["offset_s"]
    return f"{duration_words(abs(off))} {'ahead of' if off > 0 else 'behind'} Mercury's"


OWN_NTP_WORDS = {"yes": "Mercury's own host is set by NTP, so the other clock is the wrong one",
                 "no": "Mercury's own host is not set by NTP either, so this says only that the "
                       "two differ",
                 "": "whether NTP sets Mercury's own host could not be read, so this says only "
                     "that the two differ"}
