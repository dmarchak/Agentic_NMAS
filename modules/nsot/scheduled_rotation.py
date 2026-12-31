"""SCHEDULED CREDENTIAL ROTATION (C724; Labs 4 and 5 Part 2, Obj 1.2b: "passwords changed
automatically on a regular basis").

A policy per credential profile (Credentials › Profiles): off, or every N days, inside a
preferred window of UTC hours, at most K devices a run. A device follows the policy of the
profile the resolver would give it a login from (`credentials.resolve`'s order after a
device's own: ``role:<role>``, then ``site:<site>``, then ``default``), the most specific
profile that EXISTS; that profile's policy alone, off included.

A timer, and "Rotate due devices now", find the devices whose credential is older than their
policy and rotate them ONE AT A TIME through `rotate_op.run`, the v2 Rotate button's own job
path (plan, rotate, verify on a fresh login, record, persist): no rotation code of its own, so
its stages, records and History rows are a manual rotation's, named "scheduled rotation
(policy set by <person>)".

What it refuses, and what it skips (each with its reason, kept in the run's record):

* never inside a no-change window (`modules/change_windows.py`, the installation's setting;
  none by default): no run starts in one, and a run that reaches one stops, the rest not
  reached;
* the timer runs a policy only inside its preferred window, once in any 24 hours; a person's "Rotate
  due devices now" runs every due device now (outside the preferred window too);
* the timer starts no run while another operation holds any device it would rotate (C2030:
  a Save All holds each device until its record lands); the next tick tries again;
* a device another operation holds (`device_ops`), or one mid-restart (a planned-restart
  window covering now, or a restart recorded in the last 10 minutes), is skipped;
* a device off its intent (its committed golden differs from what its intent renders), or one
  whose plan cannot be made (unreachable, its account line unreadable), is skipped;
* the FIRST failure stops the run: a CRITICAL Needs attention row names the device and the
  stage, and the timer starts no scheduled run until a later run finishes clean (a person's)
  or the failed device's rotation is committed after the stop (`halted`);
* never two runs at once, across processes (an exclusive `flock`, refused by name).

Credential age is the rotation record's (`credential_rotation.rotation_records_as_known`):
the device's last rotation that reached the device. None recorded: "never rotated by Mercury",
and due.

**When the timer rotates it** (`expected`, C2158) is not when it falls due: a policy's
scheduled run starts at most once in any 24 hours after its last one that ran, inside its
preferred window and no no-change window, at the timer's next tick, so a device due at 23:59
waited for the pass at about 01:10. The schedule says both, the rotation time as an estimate
from these rules with its basis.
"""

import datetime as _dt
import hashlib
import json
import logging
import os
import re
import threading
import time
from modules import filestore

log = logging.getLogger(__name__)

SETTING = "credential_rotation_policies"
#: The commit's ``Source:`` slug for a scheduled rotation's record.
SOURCE = "scheduled_rotation"           # a workflow name: repo.SOURCE_SLUG
#: Announced when a run ends or a device in it finishes (`invalidation.ANNOUNCERS`).
ANNOUNCER = "scheduled-rotation"
ANNOUNCE_KEYS = ("rotation", "credentials")
KIND = "scheduled rotation"
DEFAULT_DAYS = 30
DEFAULT_MAX = 5
#: A device name as an inventory holds it (a policy's "only these devices").
_DEVICE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
#: A policy's reason is one line (C1663): long enough for a sentence, short enough to read.
WHY_MAX = 300
#: The timer's tick. The preferred window is whole hours, so five minutes is at most a
#: twelfth of the shortest window; a tick does no device work unless a policy is due.
TICK_SECONDS = 300
#: A restart recorded this recently still counts as the device restarting
#: (`restarts.SAME_RESTART_SECONDS`, the span the tool treats as one restart).
RESTART_RECENT_SECONDS = 600
#: A run's steps, as the manual names them (docs/manual/how-it-works/rotate.md, "On a
#: schedule"): each device then runs Rotate's own steps (`rotate_op.STEPS`).
STEPS = (("refuse", "Refuse a no-change window and a second run"),
         ("select", "Select the due devices"),
         ("check", "Check each device before it"),
         ("rotate", "Rotate it, one at a time"),
         ("stop", "Stop at the first failure"),
         ("record", "Record the run"))
RUNS_LOG = "scheduled_rotation_runs.jsonl"
LOCK_FILE = "scheduled_rotation.lock"


class RunInProgress(Exception):
    """Another run holds the lock: ``holder`` says who started it and when."""

    def __init__(self, holder: dict):
        self.holder = holder or {}
        super().__init__(
            "another scheduled rotation run is going (started "
            f"{self.holder.get('started_at') or 'at an unrecorded time'} by "
            f"{self.holder.get('actor') or 'an unrecorded caller'}, "
            f"{self.holder.get('trigger') or '?'}): one run at a time; nothing was started")


# ------------------------------------------------------------------ time and windows

def _now(now=None) -> float:
    return time.time() if now is None else float(now)


def _iso(ts) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)) if ts else ""


def _epoch(iso: str):
    try:
        return _dt.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=_dt.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def in_no_change_window(now=None):
    """The installation's no-change window covering *now* (`change_windows.holding`), or
    None: none is set by default, so none applies."""
    from modules import change_windows
    return change_windows.holding(_now(now))


def _no_change_words(now=None) -> str:
    """The window covering *now* in words, or "" when none does."""
    from modules import change_windows
    w = in_no_change_window(now)
    return change_windows.words(w, _now(now)) if w else ""


#: C2032 (a): a policy's rotation day, `time.gmtime`'s weekday (Monday 0), as the form names it.
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def in_window(policy: dict, now=None) -> bool:
    """Is *now* inside the policy's preferred window ``[start, end)`` in UTC hours, on its
    day when it names one (``day``, C2032: a fleet's due devices rotated together, one export
    after)? Start equal to end is the whole day; a start after its end wraps past midnight,
    its hours after midnight belonging to the day it started on."""
    start, end = int(policy.get("window_start", 0)), int(policy.get("window_end", 24))
    t = time.gmtime(_now(now))
    hour, day = t.tm_hour, policy.get("day")
    if start == end or (start == 0 and end == 24):
        inside, began = True, t.tm_wday
    elif start < end:
        inside, began = start <= hour < end, t.tm_wday
    else:
        inside = hour >= start or hour < end
        began = t.tm_wday if hour >= start else (t.tm_wday - 1) % 7
    return inside and (day is None or int(day) == began)


# ------------------------------------------------------------------ policies

def policies() -> dict:
    """``{profile: policy}`` as set (the settings' one key); {} when none."""
    from modules.settings_schema import get_setting
    got = get_setting("credential_rotation_policies", {}) or {}     # SETTING, host-scoped
    return got if isinstance(got, dict) else {}


#: How a policy's setter was verified, for the timer to act on their authority: a verified
#: sign-in (`identity.verification_of`'s kinds). A policy set any other way carries nothing.
VERIFIED_SETTERS = ("access", "local-account")


def policy_authority(p: dict, trigger: str) -> tuple:
    """``(setter, fingerprint)`` for `identity.carried_policy` on a timer's rotation: the
    policy's setter and a hash of the policy as set, when a verified person set it; else
    ``("", "")``, which carries nothing, so the commit reads ``none`` (true). A person's
    "Rotate due devices now" carries that person instead, never the policy."""
    p = p or {}
    if trigger != "scheduled" or not p.get("set_by") or p.get("verified") not in VERIFIED_SETTERS:
        return "", ""
    digest = hashlib.sha256(json.dumps(p, sort_keys=True, default=str).encode()).hexdigest()
    return p["set_by"], digest


def policy_words(p) -> str:
    """A policy in words, for the page, the record and History."""
    if not p or p.get("state") != "on":
        return "off"
    days = int(p.get("days", DEFAULT_DAYS))
    start, end = int(p.get("window_start", 0)), int(p.get("window_end", 24))
    window = ("any hour" if start == end or (start == 0 and end == 24)
              else f"{start:02d}:00 to {end:02d}:00 UTC")
    if p.get("day") is not None:                  # C2032 (a): its devices rotated together
        window = f"{DAYS[int(p['day'])]}s, {window}"
    only = f", only {', '.join(p['devices'])}" if p.get("devices") else ""
    cap = (f"at most {int(p['max_per_run'])} a run" if p.get("max_per_run")
           else "every due device a run")
    attended = (f", {', '.join(p['attended'])} by a person only" if p.get("attended") else "")
    why = f" (why: {p['why']})" if p.get("why") else ""
    return f"every {days} day{'s' if days != 1 else ''}, {window}, {cap}{only}{attended}{why}"


#: The most devices a policy cell names one by one; past it, a count with the names on hover.
LEFT_OUT_NAMED = 3


def left_out_words(names) -> str:
    """The devices a profile covers that its policy's scope leaves out, as the cell says them
    (C1676: "(1 outside its scope)" read as one of the scope's own): "edge1 left out by the
    policy", or "5 devices left out by the policy" past `LEFT_OUT_NAMED`; "" for none."""
    names = sorted(names or ())
    if not names:
        return ""
    who = (", ".join(names) if len(names) <= LEFT_OUT_NAMED else f"{len(names)} devices")
    return f"{who} left out by the policy"


def attended_by(hostname: str, pols: dict = None, governing: str = ""):
    """``(profile, policy)`` of the policy that names *hostname* attended only (C1665: a
    device whose credential a person rotates, its console proven first, never the timer), or
    None. The *governing* profile's policy first, then any, by name: a device named by two is
    held to the first. On or off, the policy's period is what its age is judged against."""
    pols = policies() if pols is None else pols
    names = ([governing] if governing in pols else []) + sorted(p for p in pols if p != governing)
    for profile in names:
        p = pols.get(profile)
        if isinstance(p, dict) and hostname in (p.get("attended") or []):
            return profile, p
    return None


def set_policy(profile: str, form: dict, *, actor: str, verified: str,
               person: bool) -> dict:
    """Set *profile*'s policy from *form* (``state``, ``days``, ``window_start``,
    ``window_end``, ``max_per_run``) as *actor*, and record it (who, when, what).
    ``{"ok", "error", "policy", "words", "recorded", "record_error"}``. Refused, nothing
    written, unless a verified PERSON asks (*person* and ``verified == "access"``)."""
    from modules import credential_changes, credentials
    from modules.settings_schema import write_settings

    if not person or verified != "access":
        return {"ok": False, "error": (
            "a rotation policy is set only by a verified person (this request is "
            f"{actor or 'nobody named'}, verified {verified or 'none'}): nothing was changed")}
    if profile not in {p["name"] for p in credentials.list_profiles()}:
        return {"ok": False, "error": f"no profile is named {profile!r}: nothing was changed"}
    state = (form.get("state") or "").strip()
    if state not in ("on", "off"):
        return {"ok": False, "error": f"a policy is on or off, not {state!r}"}

    def number(name, default, low, high=None):
        """A whole number from *low*; *high* only where a clock bounds it (an hour). How often
        and how many are the customer's, with no program maximum (the operator, 2026-10-27)."""
        raw = str(form.get(name, "") if form.get(name, "") != "" else default).strip()
        try:
            value = int(raw)
        except ValueError:
            raise ValueError(f"{name.replace('_', ' ')} is a whole number, not {raw!r}") from None
        if high is None and value < low:
            raise ValueError(f"{name.replace('_', ' ')} is {low} or more, not {value}")
        if high is not None and not low <= value <= high:
            raise ValueError(f"{name.replace('_', ' ')} is between {low} and {high}, "
                             f"not {value}")
        return value

    try:
        policy = {"state": state, "days": number("days", DEFAULT_DAYS, 1),
                  "window_start": number("window_start", 0, 0, 23),
                  "window_end": number("window_end", 24, 0, 24)}
        # "At most N a run" is optional: blank takes every due device, one after another.
        if str(form.get("max_per_run") or "").strip():
            policy["max_per_run"] = number("max_per_run", 1, 1)
        # C2032 (a): its day, optional: blank is any day; a day rotates the policy's due
        # devices together, so one export of the emergency access backup follows them.
        if str(form.get("day") or "").strip():
            policy["day"] = number("day", 0, 0, 6)
    except ValueError as exc:
        return {"ok": False, "error": f"{exc}: nothing was changed"}
    # Only these devices (a pilot set): names, by comma or space; none = every device the
    # profile covers.
    devices = sorted({d for d in re.split(r"[\s,]+", str(form.get("devices") or "")) if d})
    bad = [d for d in devices if not _DEVICE_NAME.match(d)]
    if bad:
        return {"ok": False, "error": f"{', '.join(bad)} is not a device name: nothing was "
                                      "changed"}
    if devices:
        policy["devices"] = devices
    # Attended only (C1665): devices a person rotates, its console proven first, never the
    # timer; judged against this policy's period all the same.
    attended = sorted({d for d in re.split(r"[\s,]+", str(form.get("attended") or "")) if d})
    bad = [d for d in attended if not _DEVICE_NAME.match(d)]
    if bad:
        return {"ok": False, "error": f"{', '.join(bad)} is not a device name: nothing was "
                                      "changed"}
    both = sorted(set(attended) & set(devices))
    if both:
        return {"ok": False, "error": (
            f"{', '.join(both)} is named both in Only these devices (rotated by the timer) and "
            "in Attended only (never by the timer): name it in one: nothing was changed")}
    # Why this policy is as it is (C1663): one line, kept with the policy and its record.
    why = " ".join(str(form.get("why") or "").split())
    if len(why) > WHY_MAX or not why.isprintable():
        return {"ok": False, "error": f"the reason is one printable line of at most {WHY_MAX} "
                                      f"characters, not {len(why)}: nothing was changed"}
    if attended and not why:
        return {"ok": False, "error": (
            f"{', '.join(attended)} is attended only, and the policy gives no reason: say why "
            "in Why, so nobody takes it for a device the timer forgot: nothing was changed")}
    if attended:
        policy["attended"] = attended
    if why:
        policy["why"] = why
    policy.update(set_by=actor, set_at=_iso(time.time()), verified=verified)
    merged = dict(policies())
    merged[profile] = policy
    got = write_settings({SETTING: merged}, actor=actor)
    if not got["ok"]:
        return {"ok": False, "error": f"the setting was refused, nothing changed: {got['error']}"}
    words = policy_words(policy)
    rec = credential_changes.record(action="rotation_policy", profile=profile, fields=[],
                                    actor=actor, verified=verified, policy=words)
    log.info("scheduled rotation: %s set %s's policy: %s", actor, profile, words)
    return {"ok": True, "error": "", "profile": profile, "policy": policy, "words": words,
            "recorded": rec["ok"], "record_error": rec["error"]}


def policies_naming(hostname: str) -> dict:
    """``{profile: [devices]}``: each policy whose device list (its pilot set) or attended
    list (C1665) names *hostname*, with its pilot set: a policy whose pilot set is *hostname*
    alone is the one its removal turns off, and an attended name widens nothing."""
    return {profile: list(p.get("devices") or [])
            for profile, p in sorted(policies().items())
            if isinstance(p, dict) and hostname in ((p.get("devices") or [])
                                                    + (p.get("attended") or []))}


def drop_device(hostname: str, *, actor: str, why: str, verified: str = "") -> dict:
    """Take *hostname* out of every policy's device list (a device retired, C1336): one
    settings write as *actor*, each policy changed recorded with the credential changes. A
    policy naming ONLY *hostname* is turned off rather than left naming no device, which
    would widen it to every device its profile covers. ``{"ok", "error", "changed", "off"}``."""
    from modules import credential_changes
    from modules.settings_schema import write_settings

    if not actor:
        return {"ok": False, "error": "a policy change records who made it",
                "changed": [], "off": []}
    merged = dict(policies())
    changed, off = [], []
    for profile, p in sorted(merged.items()):
        if not isinstance(p, dict) or hostname not in ((p.get("devices") or [])
                                                       + (p.get("attended") or [])):
            continue
        new = dict(p, set_by=actor, set_at=_iso(time.time()), verified=verified)
        # Attended only (C1665): the name leaves the list; the rest of the policy stands.
        if hostname in (p.get("attended") or []):
            kept = [d for d in p["attended"] if d != hostname]
            if kept:
                new["attended"] = kept
            else:
                new.pop("attended", None)
        if hostname in (p.get("devices") or []):
            rest = [d for d in p["devices"] if d != hostname]
            if rest:
                new["devices"] = rest
            else:
                new.pop("devices", None)
                new["state"] = "off"
                off.append(profile)
        merged[profile] = new
        changed.append(profile)
    if not changed:
        return {"ok": True, "error": "", "changed": [], "off": []}
    got = write_settings({SETTING: merged}, actor=actor)
    if not got["ok"]:
        return {"ok": False, "error": f"the setting was refused, nothing changed: {got['error']}",
                "changed": [], "off": []}
    for profile in changed:
        credential_changes.record(action="rotation_policy", profile=profile, fields=[],
                                  actor=actor, verified=verified,
                                  policy=f"{policy_words(merged[profile])} ({why})")
    log.info("scheduled rotation: %s left %s's policies (%s)", hostname, ", ".join(changed), why)
    return {"ok": True, "error": "", "changed": changed, "off": off}


def governing_profile(dev: dict, names: set) -> str:
    """The profile whose policy *dev* follows: the most specific that exists, in the
    resolver's order (platform, role, site, default; `credentials.PROFILE_SCOPES`), or "".
    A NetBox inventory's row names its platform and site as ``_platform`` and ``_site``."""
    from modules.credentials import DEFAULT_PROFILE
    platform = dev.get("_platform") or dev.get("platform")
    site = dev.get("site") or dev.get("_site")
    for name in (f"platform:{platform}" if platform else "",
                 f"role:{dev.get('role')}" if dev.get("role") else "",
                 f"site:{site}" if site else "", DEFAULT_PROFILE):
        if name and name in names:
            return name
    return ""


# ------------------------------------------------------------------ credential age

def last_rotations() -> dict:
    """``{device: (epoch, iso)}``: each device's last rotation that reached the device
    (the rotation record's `rotate` rows whose state is rotated), newest."""
    from modules.nsot import credential_rotation as cr
    out = {}
    for r in cr.rotation_records_as_known():
        if r.get("phase") != "rotate" or not cr.rotation_succeeded(r):
            continue
        at = _epoch(r.get("at", ""))
        if at is not None and at >= out.get(r.get("device", ""), (0, ""))[0]:
            out[r.get("device", "")] = (at, r.get("at", ""))
    return out


_SHA = re.compile(r"^[0-9a-f]{40}$")


def last_rotation_commits() -> dict:
    """``{device: sha}``: the commit each device's last successful rotation made, read from the
    record's own commit stage (its `reason` is the full sha), for the same row `last_rotations`
    takes. A device whose row names no sha (a record from before the stage held one) is absent:
    the caller then compares times. C1472: the record is written about a second after its own
    commit, so a golden that IS the rotation's commit read as older than it by time."""
    from modules.nsot import credential_rotation as cr
    out, at_of = {}, {}
    for r in cr.rotation_records_as_known():
        if r.get("phase") != "rotate" or not cr.rotation_succeeded(r):
            continue
        at = _epoch(r.get("at", ""))
        dev = r.get("device", "")
        if at is None or at < at_of.get(dev, 0):
            continue
        at_of[dev] = at
        sha = next((str(s.get("reason") or s.get("detail") or "")
                    for s in r.get("stages") or r.get("steps") or []
                    if isinstance(s, dict) and s.get("name") == "commit" and s.get("ok")), "")
        if _SHA.match(sha):
            out[dev] = sha
        else:
            out.pop(dev, None)
    return out


#: A rotation's commit subject (credential_rotation._commit): the device is its second word.
_ROTATION_SUBJECT = re.compile(r"^credential: (?P<device>\S+) rotated ")


def committed_rotations(list_name: str) -> dict:
    """``{device: (epoch, iso)}``: each device's newest rotation COMMIT in *list_name*'s config
    repository. The rotation record (`last_rotations`) began after the first rotations: on
    2026-10-12 it held s1's and r2's while the repository held every device's from 2026-09-21,
    so a device read only from the record said "never rotated by Mercury" falsely. One `git
    log` a network; {} when the repository cannot be read (the record alone then answers)."""
    from modules.config import list_data_path
    from modules.nsot.repo import git

    # A read creates no list (C51): the path WITHOUT creating it, and none read when absent.
    repo = os.path.join(list_data_path(list_name), "config_repo")
    from modules.nsot.repo import has_repository
    if not has_repository(repo):
        return {}
    try:
        rc, out, _err = git(repo, "log", "--format=%ct\t%cI\t%s",
                            "--grep=^credential: .* rotated ")
    except Exception as exc:                            # noqa: BLE001
        log.warning("scheduled rotation: %s's rotation commits could not be read: %s",
                    list_name, exc)
        return {}
    if rc != 0:
        return {}
    found = {}
    for line in (out or "").splitlines():
        try:
            ct, iso, subject = line.split("\t", 2)
        except ValueError:
            continue
        m = _ROTATION_SUBJECT.match(subject)
        if m and int(ct) > found.get(m.group("device"), (0, ""))[0]:
            found[m.group("device")] = (int(ct), iso)
    return found


def _age_words(seconds: float) -> str:
    days = seconds / 86400
    if days >= 1:
        return f"{int(days)} day{'s' if int(days) != 1 else ''}"
    hours = seconds / 3600
    return f"{int(hours)} h" if hours >= 1 else f"{max(1, int(seconds // 60))} min"


def device_states(now=None, *, lists=None, devices_of=None, rotations=None,
                  pols=None, profile_names=None) -> list:
    """Every managed device's credential age and its policy: ``[{"list", "device", "profile",
    "policy", "policy_words", "rotated_at", "never", "age_words", "due", "due_at",
    "words"}]``. Reads files only (the registry, each inventory, the rotation record, the
    settings): no device is asked."""
    from modules import credentials
    from modules.device import load_saved_devices
    from modules.nsot import listref

    now = _now(now)
    names = (set(profile_names) if profile_names is not None
             else {p["name"] for p in credentials.list_profiles()})
    pols = policies() if pols is None else pols
    read_commits = rotations is None                  # a caller's *rotations* is the whole truth
    rotations = last_rotations() if rotations is None else rotations
    out = []
    from modules.nsot import retire as _retire

    for list_name in (sorted(listref._registry()) if lists is None else lists):
        committed = committed_rotations(list_name) if read_commits else {}
        # A rotation of a NAME at or before its newest retirement was the retired device's,
        # never a new device's of that name (C1336): its age starts again.
        retired = _retire.retirements(list_name)
        try:
            rows = (devices_of(list_name) if devices_of else
                    load_saved_devices(listref.resolve(list_name).csv_path))
        except Exception as exc:                        # noqa: BLE001
            log.warning("scheduled rotation: %s's inventory could not be read: %s",
                        list_name, exc)
            continue
        for dev in rows:
            host = dev.get("hostname", "")
            if not host:
                continue
            profile = governing_profile(dev, names)
            pol = pols.get(profile) if profile else None
            on = bool(pol and pol.get("state") == "on")
            # A policy limited to named devices (a pilot set) covers only those.
            outside = bool(on and pol.get("devices") and host not in pol["devices"])
            on = on and not outside
            at, iso = max(rotations.get(host, (None, "")), committed.get(host, (None, "")),
                          key=lambda r: r[0] or 0)
            if at is not None and _retire.before_retirement(retired, host, at):
                at, iso = None, ""
            s = {"list": list_name, "device": host, "profile": profile, "policy": pol or {},
                 "outside": outside,
                 "policy_words": policy_words(pol), "on": on, "rotated_at": iso,
                 "never": at is None, "attended": False, "attended_due": False,
                 "age_words": ("never rotated by Mercury" if at is None
                               else f"rotated {_age_words(now - at)} ago")}
            att = attended_by(host, pols, profile)
            if att:
                # C1665: a person rotates it, never the timer; past its policy's period it is
                # due for an attended rotation (credential health's row says so).
                aprof, apol = att
                days = int(apol.get("days", DEFAULT_DAYS))
                period = f"{aprof}'s {days}-day period"
                s.update(profile=aprof, policy=apol, policy_words=policy_words(apol), on=False,
                         outside=False, attended=True, due=False)
                if at is None:
                    s.update(attended_due=True, due_at="", words=(
                        f"rotated by a person only, and never by Mercury: an attended rotation "
                        f"is due ({period})"))
                else:
                    due_at = at + days * 86400
                    s.update(attended_due=now >= due_at, due_at=_iso(due_at), words=(
                        f"rotated by a person only: past {period}, an attended rotation is due"
                        if now >= due_at else
                        f"rotated by a person only: next due {_iso(due_at)} ({period})"))
                out.append(s)
                continue
            if outside:
                s.update(due=False, due_at="", words=(
                    f"{profile}'s rotation policy names other devices "
                    f"({', '.join(pol['devices'])}), not this one"))
            elif not on:
                s.update(due=False, due_at="", words=(
                    "no profile covers it, so no rotation policy" if not profile else
                    f"{profile}'s rotation policy is off"))
            elif at is None:
                s.update(due=True, due_at="", words=(
                    f"never rotated by Mercury: due now under {profile}'s policy "
                    f"({policy_words(pol)})"))
            else:
                due_at = at + int(pol.get("days", DEFAULT_DAYS)) * 86400
                s.update(due=now >= due_at, due_at=_iso(due_at), words=(
                    f"due now under {profile}'s policy ({policy_words(pol)})"
                    if now >= due_at else f"next due {_iso(due_at)} under {profile}'s policy"))
            out.append(s)
    return out


def device_state(list_name: str, dev: dict, now=None) -> dict:
    """One device's entry (its page's Credential line), from its inventory row *dev* (the page
    found it there), or None for a row without a name: `device_states` on that one row, so
    the page no longer reads and judges every device of the network to draw one (C855)."""
    for s in device_states(now, lists=[list_name], devices_of=lambda _l: [dev]):
        return s
    return None


# ------------------------------------------------------------------ when the timer rotates it

def last_scheduled_starts(rows) -> dict:
    """``{profile: epoch}``: when each profile's latest scheduled run that ran (``done``)
    started, from the runs record *rows*: what the timer's once-in-any-24-hours rule counts
    (`tick`, `run`'s *ran_today*)."""
    out = {}
    for r in rows or []:
        if r.get("trigger") != "scheduled" or r.get("state") != "done":
            continue
        at = _epoch(r.get("started", ""))
        for p in r.get("policies") or []:
            if at is not None and at > out.get(p, 0):
                out[p] = at
    return out


def next_start(policy: dict, t: float, windows=()):
    """The first moment at or after *t* at which the timer may start *policy*'s scheduled
    run: inside its preferred window (`in_window`) and inside no no-change window of
    *windows* (`change_windows.holding`). None when none is found within a few days' steps (a
    window set that holds every hour)."""
    from modules import change_windows

    x = float(t)
    for _ in range(24 * 8 + 96):        # a week to the policy's day, then a few days' steps
        if not in_window(policy, x):
            x = (int(x) // 3600 + 1) * 3600            # the window is whole UTC hours
            continue
        w = change_windows.holding(x, given=list(windows))
        if w:
            t_ = time.gmtime(x)
            minute = t_.tm_hour * 60 + t_.tm_min
            ahead = (change_windows._minute(w["end"]) - minute) % 1440 or 1440
            x = (int(x) // 60) * 60 + ahead * 60       # where that window ends
            continue
        return x
    return None


def expected(states: list, now=None, *, rows=None, windows=None, whole: bool = True) -> list:
    """*states* (`device_states`'s) each with when the TIMER would rotate it (C2158: the
    schedule named when a device falls due, and the timer rotated it at its next pass, an hour
    later): ``expected_at`` (the earliest moment its scheduled run may start, "" when none
    will), ``expected_words`` (that, said as an estimate) and ``expected_basis`` (the rules
    and the measurements it came from). Estimated from the timer's own rules, never a
    device's clock: a policy's scheduled run starts at most once in any 24 hours after its
    last one that ran (*rows*, the runs record), inside its preferred window and no
    no-change window (*windows*, the installation's), and takes at most its limit a run,
    oldest first (`select`); the timer then starts it at its next tick, up to
    :data:`TICK_SECONDS` later, and a run rotates its devices one after another. A stopped
    timer (`halted`) rotates nothing. *whole* False: *states* are not every device of their
    policy (one device's page), so the limit is not judged and the words say so. Files only:
    the runs record and the settings."""
    from modules import change_windows

    now = _now(now)
    rows = runs()["rows"] if rows is None else rows
    windows = change_windows.windows() if windows is None else windows
    out = [dict(s, expected_at="", expected_words="", expected_basis="") for s in states]
    for s in out:
        if s.get("attended"):                          # C1665: a person's, never the timer's
            s.update(expected_words="never: a person rotates it (attended only)",
                     expected_basis=f"{s.get('profile')}'s policy names it attended only")
    if halted(rows) is not None:
        for s in out:
            if s.get("on"):
                s.update(expected_words=(
                    "the timer rotates nothing while it is stopped (the last run stopped on a "
                    "failure)"), expected_basis="the timer's halt (`halted`)")
        return out
    starts = last_scheduled_starts(rows)
    tick_min = TICK_SECONDS // 60
    by_profile = {}
    for s in out:
        if s.get("on") and s.get("profile"):
            by_profile.setdefault(s["profile"], []).append(s)
    for profile, members in by_profile.items():
        pol = members[0]["policy"]
        limit = int(pol.get("max_per_run") or 0)
        # `select`'s order: never rotated first, then the oldest credential, which under one
        # policy's days is also the earliest due.
        members.sort(key=lambda s: (now if s["never"] else (_epoch(s["due_at"]) or now),
                                    not s["never"], _epoch(s["rotated_at"]) or 0,
                                    s["list"], s["device"]))
        last = starts.get(profile)
        after = now if last is None else max(now, last + 86400)
        basis = [f"{profile}'s policy runs on the timer at most once in any 24 hours"
                 + (f", its last scheduled run having started {_iso(last)}" if last else
                    ", and no scheduled run of it is recorded")]
        w_start, w_end = int(pol.get("window_start", 0)), int(pol.get("window_end", 24))
        if (not (w_start == w_end or (w_start == 0 and w_end == 24))     # `in_window`'s whole day
                or pol.get("day") is not None):                          # or only its day
            basis.append(f"inside its preferred window ({policy_words(pol)})")
        if windows:
            basis.append("outside " + "; ".join(change_windows.words(w, now) for w in windows))
        if limit:
            basis.append(f"at most {limit} a run, oldest first"
                         + ("" if whole else ", the devices ahead of this one not counted "
                                             "here (Credentials › Profiles counts them)"))
        basis.append(f"the timer starts it at its next tick, up to {tick_min} min later, and a "
                     "run rotates its devices one after another")
        said = "; ".join(basis)
        i, n, passes = 0, len(members), 0
        while i < n and passes < 1000:
            first = members[i]
            due = now if first["never"] else (_epoch(first["due_at"]) or now)
            at = next_start(pol, max(after, due), windows)
            if at is None:
                for s in members[i:]:
                    s.update(expected_basis=said, expected_words=(
                        "no moment the timer may start it was found: its preferred window and "
                        "the no-change windows leave none"))
                break
            j = i
            while j < n and (not limit or not whole or j - i < limit) and (
                    members[j]["never"] or (_epoch(members[j]["due_at"]) or now) <= at):
                members[j].update(expected_at=_iso(at), expected_basis=said, expected_words=(
                    f"the timer rotates it at about {_iso(at)}, an estimate (up to {tick_min} min "
                    "later)"))
                j += 1
            i, after, passes = max(j, i + 1), at + 86400, passes + 1
    return out


# ------------------------------------------------------------------ the runs record

def _data(name: str) -> str:
    from modules import config
    return os.path.join(config.DATA_DIR, name)


def runs() -> dict:
    """``{"state": "ok"|"absent"|"unreadable", "rows", "error"}``, oldest first."""
    path = _data(RUNS_LOG)
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        with open(path, encoding="utf-8") as fh:
            return {"state": "ok", "rows": [json.loads(l) for l in fh if l.strip()],
                    "error": ""}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{RUNS_LOG}: {exc}"}


def _append(row: dict) -> None:
    from modules.config import open_secure
    from modules.filestore import PathLock
    path = _data(RUNS_LOG)
    try:
        with PathLock(path):
            with open_secure(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError as exc:
        log.error("scheduled rotation: COULD NOT RECORD run %s (%s)", row.get("run"), exc)


#: A run's end states that decide whether the timer is stopped (a refused run decides
#: nothing: it changed nothing).
DECISIVE = ("done", "stopped", "nothing_due")


def last_decisive(rows=None):
    """The last run that ran (done, stopped on a failure, or found nothing due), or None."""
    rows = runs()["rows"] if rows is None else rows
    return next((r for r in reversed(rows) if r.get("state") in DECISIVE), None)


def _clears(row) -> bool:
    """A clean run, for the halt (the operator, 2026-10-18 UTC, C1168): it finished without a
    failure AND rotated at least one device. A run that found nothing due, or rotated none,
    proves nothing about the cause of a stop, so it neither clears a halt nor resets the
    strikes (it still counts for the 24-hour rule, `last_decisive`)."""
    return row.get("state") == "done" and bool(row.get("rotated"))


def _halt_runs(rows) -> list:
    """The runs the halt is judged by: each stop, and each clean run (`_clears`)."""
    return [r for r in rows if r.get("state") == "stopped" or _clears(r)]


def second_strike(rows=None) -> bool:
    """Is the last stop the timer's second halt with no clean run between (C1168)? The timer
    starts no run while halted, so a timer stop whose previous stop-or-clean run is also a stop
    followed an automatic clear of that one."""
    rows = runs()["rows"] if rows is None else rows
    judged = _halt_runs(rows)
    if len(judged) < 2:
        return False
    last, before = judged[-1], judged[-2]
    return (last.get("state") == "stopped" and last.get("trigger") == "scheduled"
            and before.get("state") == "stopped")


def halted(rows=None):
    """The stopped run that halts the timer, or None. A run that stopped on a failure halts it
    until a later run finishes clean, or until the device it failed on has a ROTATION COMMIT
    after the stop, settled through Mercury's rotation and recorded with its trailers; a
    recovery into the store alone commits nothing, so it settles nothing. The commit-clears
    rule was cad26b37's (2026-10-13), written there as the operator's decision when it was the
    agent's inference; the operator decided it 2026-10-18 UTC, with a second strike (C1168): if
    the TIMER halts again with no clean run between, the commit no longer clears it, and only a
    clean run does (12345397's rule) until one happens. A clean run rotates at least one device
    and finishes without failure (`_clears`, the operator, 2026-10-18 UTC); a nothing-due run
    does not clear it. The paths that can commit a device's rotation are each a confirm needing
    a verified person."""
    rows = runs()["rows"] if rows is None else rows
    judged = _halt_runs(rows)
    last = judged[-1] if judged else None
    if not last or last.get("state") != "stopped":
        return None
    if second_strike(rows):
        return last
    f = last.get("failed") or {}
    stopped_at = _epoch(last.get("finished") or "") or 0
    if f.get("device") and f.get("list"):
        at, _iso_ = committed_rotations(f["list"]).get(f["device"], (0, ""))
        if at > stopped_at:
            return None
    return last


# ------------------------------------------------------------------ the lock

class RunLock:
    """One run at a time across processes: an exclusive `flock` the kernel releases with its
    holder (drift_check's shape, CONCURRENCY_AUDIT R19); a second run raises
    `RunInProgress` naming the first, never waits."""

    def __init__(self, actor: str, trigger: str):
        self.actor, self.trigger, self.fd = actor, trigger, None

    def __enter__(self):
        import fcntl
        path = _data(LOCK_FILE)
        filestore.make_dirs(os.path.dirname(path))
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            text = os.read(fd, 1 << 16).decode("utf-8", "replace")
            os.close(fd)
            try:
                holder = json.loads(text) if text.strip() else {}
            except ValueError:
                holder = {}
            raise RunInProgress(holder) from None
        os.ftruncate(fd, 0)
        os.write(fd, json.dumps({"pid": os.getpid(), "actor": self.actor,
                                 "trigger": self.trigger,
                                 "started_at": _iso(time.time())}).encode())
        self.fd = fd
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            import fcntl
            try:
                os.ftruncate(self.fd, 0)
                fcntl.flock(self.fd, fcntl.LOCK_UN)
            finally:
                os.close(self.fd)
                self.fd = None
        return False


# ------------------------------------------------------------------ selection

def select(states: list, now=None, *, scheduled: bool, ran_today=()) -> tuple:
    """``(chosen, waiting)``: the due devices this run takes, oldest credential first (never
    rotated first), at most each policy's ``max_per_run``; and the due ones it leaves, each
    with why. A scheduled run takes a policy only inside its preferred window and only once a
    24 hours (*ran_today*: the profiles a scheduled run took in the last 24 hours, C724)."""
    now = _now(now)
    due = sorted((s for s in states if s.get("due")),
                 key=lambda s: (not s["never"], _epoch(s["rotated_at"]) or 0,
                                s["list"], s["device"]))
    chosen, waiting, taken = [], [], {}
    for s in due:
        pol = s["policy"]
        if scheduled and not in_window(pol, now):
            waiting.append(dict(s, why=f"outside {s['profile']}'s preferred window "
                                       f"({policy_words(pol)})"))
            continue
        if scheduled and s["profile"] in ran_today:
            waiting.append(dict(s, why=f"{s['profile']}'s scheduled run ran in the last 24 hours"))
            continue
        limit = pol.get("max_per_run")        # blank: every due device, one after another
        if limit and taken.get(s["profile"], 0) >= int(limit):
            waiting.append(dict(s, why=f"past {s['profile']}'s limit of {limit} a run: the "
                                       "next run takes it"))
            continue
        taken[s["profile"]] = taken.get(s["profile"], 0) + 1
        chosen.append(s)
    return chosen, waiting


def selection_hash(chosen: list) -> str:
    """What a person confirms on "Rotate due devices now": the devices it would take."""
    return hashlib.sha256(json.dumps(sorted([s["list"], s["device"]] for s in chosen))
                          .encode()).hexdigest()[:16]


def preview(now=None) -> dict:
    """"Rotate due devices now"'s preview: the due devices it takes and those it leaves, the
    hash to confirm. Reads files only; asks no device."""
    from modules.nsot import device_ops

    now = _now(now)
    states = device_states(now)
    chosen, waiting = select(states, now, scheduled=False)
    # The queue in its order (oldest password first), each device that would be skipped NOW
    # named with why: the run checks again when its turn comes.
    for c in chosen:
        try:
            h = device_ops.holder(c["list"], c["device"])
            why = (f"held by another operation: {device_ops.describe(h)}" if h
                   else restarting(c["list"], c["device"], now))
        except OSError as exc:                     # C988: unreadable is treated as held
            why = f"its hold could not be read ({exc}), so it is treated as held"
        if why:
            c["now"] = f"{why}: skipped when its turn comes unless that has ended"
    return {"chosen": chosen, "waiting": waiting, "hash": selection_hash(chosen),
            "no_change": _no_change_words(now),
            "covered": sum(1 for s in states if s["on"]), "total": len(states)}


# ------------------------------------------------------------------ the checks before each

def restarting(list_name: str, host: str, now=None) -> str:
    """Why *host* counts as mid-restart now, or "". An unreadable restart record is a reason
    too: whether it is restarting cannot be told."""
    from modules import restarts
    now = _now(now)
    try:
        planned = restarts.planned_rows()
    except RuntimeError as exc:
        return str(exc)
    for p in planned:
        if restarts._window_covers(p, host, now, list_name):
            return (f"a planned restart window covers it now ({p.get('from')} to "
                    f"{p.get('until')}, declared by {p.get('by') or '?'})")
    seen = restarts.events(host, list_name)
    if seen["state"] == "unreadable":
        return f"the restart record could not be read ({seen.get('error')})"
    for r in seen["rows"]:
        at = _epoch(r.get("at", ""))
        if at is not None and now - at < RESTART_RECENT_SECONDS:
            return f"it restarted at {r.get('at')}, under {RESTART_RECENT_SECONDS // 60} min ago"
    return ""


def off_intent(list_name: str, host: str) -> str:
    """Why *host* is off its intent (its committed golden differs from its intent), or ""."""
    from modules import device_page
    from modules.device import load_saved_devices
    from modules.nsot import listref
    ref = listref.resolve(list_name)
    dev = next((d for d in load_saved_devices(ref.csv_path) if d.get("hostname") == host), None)
    if dev is None:
        return "it is no longer in its list's inventory"
    got = device_page.intent_check(ref, dev)
    return f"off its intent: {got.get('text')}" if got.get("state") == "warn" else ""


def failed_stage(out: dict) -> str:
    """The stage a rotation stopped at, in the code's own step names."""
    from modules.nsot import credential_rotation as cr
    step = next((s for s in out.get("steps") or [] if not s.get("ok")), None)
    if step:
        return step.get("name", "?")
    if out.get("persist_skipped"):
        return "persist (not attempted)"
    stage = cr._failed_stage(out)
    return f"persist: {stage}" if stage else (out.get("state") or "unknown")


# ------------------------------------------------------------------ the run

#: Live progress of the runs in THIS process, for the card: ``{run: {...}}``.
_progress = {}
_progress_lock = threading.Lock()


def progress(run_id: str):
    with _progress_lock:
        got = _progress.get(run_id)
        return json.loads(json.dumps(got)) if got else None


def _set_progress(run_id: str, **kw) -> None:
    with _progress_lock:
        _progress.setdefault(run_id, {"rows": {}, "skipped": []}).update(kw)


def _row_progress(run_id: str, key: str, **kw) -> None:
    with _progress_lock:
        _progress.setdefault(run_id, {"rows": {}, "skipped": []})["rows"].setdefault(
            key, {}).update(kw)


def _announce() -> None:
    try:
        from modules import invalidation
        invalidation.announce(ANNOUNCE_KEYS, by=ANNOUNCER)
    except Exception as exc:                            # noqa: BLE001
        log.info("scheduled rotation: not announced (%s)", exc)


def _first_held(chosen: list, held) -> str:
    """The first of *chosen* another operation holds, in words naming it and its holder, or
    "". *held* is ``(list, device) -> holder or None``; a hold that cannot be read counts as
    held (C988)."""
    from modules.nsot import device_ops

    for c in chosen:
        try:
            h = held(c["list"], c["device"])
        except OSError as exc:
            return (f"{c['list']}/{c['device']}'s hold could not be read ({exc}), so it is "
                    "treated as held")
        if h:
            return f"held by another operation: {device_ops.describe(h).split(' One operation')[0]}"
    return ""


def run(*, trigger: str, actor: str = "", now=None, run_id: str = "", confirmed: str = "",
        plan=None, rotate=None, checks=None, clock=None) -> dict:
    """One run. *trigger*: ``scheduled`` (the timer; each rotation's actor is its policy's
    setter) or ``request`` (a person's "Rotate due devices now", *actor* that person, bound to
    the preview's *confirmed* hash). *plan*, *rotate*, *checks* (``{"held", "restarting",
    "off_intent"}``) and *clock* stand in for the real ones in tests.

    ``{"ok", "state", "run", "rotated", "skipped", "failed", "not_reached", "waiting",
    "error"}``; recorded whether it rotated anything or not."""
    from modules import identity
    from modules.nsot import credential_rotation as cr
    from modules.nsot import device_ops, rotate_op

    # The run's clock MOVES from its start (C727: it read the tick's moment throughout, so the
    # run's finish was its start and a run reaching a no-change window would not have stopped).
    t0 = time.time()
    clock = clock or (lambda: _now(now) + (time.time() - t0))
    plan = plan or rotate_op.plan
    rotate = rotate or rotate_op.run
    checks = checks or {}
    held = checks.get("held") or (lambda l, h: device_ops.holder(l, h))
    is_restarting = checks.get("restarting") or (lambda l, h: restarting(l, h, clock()))
    is_off_intent = checks.get("off_intent") or off_intent
    run_id = run_id or f"{int(clock())}-{os.getpid()}"
    started = clock()
    record = {"run": run_id, "trigger": trigger, "actor": actor, "started": _iso(started),
              "rotated": [], "skipped": [], "failed": None, "not_reached": [], "waiting": [],
              "policies": [], "error": ""}

    def finish(state, error=""):
        record.update(state=state, error=error, finished=_iso(clock()))
        _append(record)
        _set_progress(run_id, state=state, error=error, finished=record["finished"])
        _announce()
        return dict(record, ok=state in ("done", "nothing_due"))

    if in_no_change_window(started):
        return finish("refused", f"inside {_no_change_words(started)}: no run starts then; "
                                 "nothing was sent")
    try:
        lock = RunLock(actor or "the timer", trigger)
        lock.__enter__()
    except RunInProgress as exc:
        record.update(state="refused", error=str(exc), finished=_iso(clock()))
        _append(record)
        return dict(record, ok=False)
    hold = None
    try:
        prior = runs()["rows"]
        if trigger == "scheduled":
            last = halted(prior)
            if last:
                f = last.get("failed") or {}
                return finish("refused", (
                    f"the last run stopped on {f.get('device', '?')} at {f.get('stage', '?')} "
                    f"({last.get('finished')}): the timer starts no run until a later run "
                    "finishes clean (Rotate due devices now on Credentials › Profiles) or "
                    f"{f.get('device', '?')}'s rotation is committed (its device page's Rotate)"))
        today = started - 86400            # a scheduled run per policy in any 24 h (C724)
        ran_today = {p for r in prior if r.get("trigger") == "scheduled"
                     and (_epoch(r.get("started", "")) or 0) > today
                     and r.get("state") == "done" for p in r.get("policies") or []}
        states = device_states(started)
        chosen, waiting = select(states, started, scheduled=trigger == "scheduled",
                                 ran_today=ran_today)
        if trigger == "request" and confirmed and selection_hash(chosen) != confirmed:
            return finish("refused", (
                f"the due devices changed since the preview you confirmed ({confirmed} -> "
                f"{selection_hash(chosen)}): a rotation, a policy or the inventory moved. "
                "Nothing was sent; preview again"))
        record["waiting"] = [{"list": s["list"], "device": s["device"], "why": s["why"]}
                             for s in waiting]
        record["policies"] = sorted({s["profile"] for s in chosen})
        if trigger == "scheduled":
            # The timer never starts while another operation holds a device it would rotate
            # (C2030): a person's batch (a Save All) holds its devices until its record lands,
            # and a rotation taken in its gap committed a golden the batch then wrote over.
            # Refused, not skipped: the next tick tries again; a person's run keeps the
            # per-device check below.
            busy = _first_held(chosen, held)
            if busy:
                return finish("refused", (
                    f"{busy}: the timer starts no run while another operation holds a device "
                    f"it would rotate ({len(chosen)} due); the next tick, in "
                    f"{TICK_SECONDS // 60} min, tries again. Nothing was sent"))
        _set_progress(run_id, state="running", trigger=trigger, actor=actor,
                      started=record["started"],
                      order=[f"{s['list']}/{s['device']}" for s in chosen])
        for s in chosen:
            _row_progress(run_id, f"{s['list']}/{s['device']}", list=s["list"],
                          device=s["device"], group="waiting", detail="waiting its turn")
        if not chosen:
            return finish("nothing_due")
        # One commit and golden tag a device, ONE push for the run, at its end or its stop
        # (the operator, 2026-10-13): the repositories' post-commit hooks held until then.
        from modules.config import list_data_path
        from modules.nsot import hooks
        hold = hooks.held([os.path.join(list_data_path(lst_), "config_repo")
                           for lst_ in {c["list"] for c in chosen}])
        hold.__enter__()
        for i, s in enumerate(chosen):
            key, lst, host = f"{s['list']}/{s['device']}", s["list"], s["device"]
            at = clock()
            if in_no_change_window(at):
                record["not_reached"] = [{"list": c["list"], "device": c["device"]}
                                         for c in chosen[i:]]
                for c in chosen[i:]:
                    _row_progress(run_id, f"{c['list']}/{c['device']}", group="not_reached",
                                  detail="not reached: a no-change window began")
                return finish("done", f"stopped at {_no_change_words(at)}: "
                                      "the rest wait for the next run")
            reason = ""
            try:
                holder = held(lst, host)
            except OSError as exc:                 # C988: unreadable is treated as held
                holder, reason = None, (f"its hold could not be read ({exc}), so it is "
                                        "treated as held")
            if holder:
                reason = f"held by another operation: {device_ops.describe(holder)}"
            reason = reason or is_restarting(lst, host)
            if not reason:
                try:
                    reason = is_off_intent(lst, host)
                except Exception as exc:                # noqa: BLE001
                    reason = f"its intent could not be compared ({type(exc).__name__}: {exc})"
            p = None
            if not reason:
                _row_progress(run_id, key, group="running", detail="reading its account line")
                p = plan(lst, host)
                if not p.get("ok"):
                    reason = ("its plan could not be made (unreachable, or its account "
                              f"line unreadable): {p.get('error') or 'the preflight failed'}")
            if reason:
                record["skipped"].append({"list": lst, "device": host, "why": reason})
                _row_progress(run_id, key, group="skipped", detail=f"skipped: {reason}")
                with _progress_lock:
                    _progress[run_id]["skipped"].append({"device": host, "why": reason})
                continue
            setter = (s["policy"] or {}).get("set_by") or "nobody recorded"
            who = actor if trigger == "request" else setter
            via = (f"scheduled rotation (policy set by {setter})"
                   + (f", run now by {actor}" if trigger == "request" else ""))
            _row_progress(run_id, key, group="running", detail="")
            # The timer's commits name the policy's setter and read `Actor-Verified: policy`
            # when a verified person set it (C901: they read "(not verified)", true of the
            # timer's thread and wrong about the authority); a request carries its person.
            with identity.carried_policy(*policy_authority(s["policy"] or {}, trigger)):
                out = rotate(lst, host, actor=who, fingerprint=p.get("fingerprint", ""),
                             via=via, actor_kind="person" if trigger == "request" else "policy",
                             source=SOURCE)
            if out.get("state") == cr.ROTATED_PERSISTED:
                record["rotated"].append({"list": lst, "device": host, "actor": who})
                _row_progress(run_id, key, group="done", detail="rotated and persisted")
                _announce()
                continue
            stage = failed_stage(out)
            record["failed"] = {"list": lst, "device": host, "stage": stage,
                                "state": out.get("state", ""),
                                "detail": str(out.get("reason") or out.get("persist_skipped")
                                              or "")[:300]}
            record["not_reached"] = [{"list": c["list"], "device": c["device"]}
                                     for c in chosen[i + 1:]]
            _row_progress(run_id, key, group="failed",
                          detail=f"stopped at {stage} ({out.get('state', '?')})")
            for c in chosen[i + 1:]:
                _row_progress(run_id, f"{c['list']}/{c['device']}", group="not_reached",
                              detail="not reached: the run stopped on the failure before it")
            log.error("scheduled rotation: run %s stopped on %s/%s at %s", run_id, lst, host,
                      stage)
            return finish("stopped", f"{host} failed at {stage}: the run stopped")
        return finish("done")
    finally:
        if hold is not None:
            hold.__exit__(None, None, None)            # the run's one push
        lock.__exit__(None, None, None)


def start_now(*, actor: str, confirmed: str) -> tuple:
    """"Rotate due devices now": the run as a job, as the verified person (the request's
    identity carried into the job, so its commits read ``Actor-Verified: access``):
    ``(job id, run id)``."""
    from modules.nsot import capture_job

    run_id = f"{int(time.time())}-{os.getpid()}-{threading.get_ident() % 10000}"
    _set_progress(run_id, state="starting", trigger="request", actor=actor)

    def work(_job):
        result = run(trigger="request", actor=actor, run_id=run_id, confirmed=confirmed)
        return dict(outcome(result), ok=True, run=run_id, result=result)

    # In progress lists the run with Credentials › Profiles opened on it as its link (C3601),
    # so a run started and left is never reachable only by its job's id.
    job = capture_job.start("", "rotating due devices", actor, work, kind=KIND,
                            announce_keys=ANNOUNCE_KEYS, announcer=ANNOUNCER,
                            page=f"/v2/credentials/profiles?rot_job={{job}}&rot_run={run_id}")
    with _progress_lock:
        _progress[run_id]["job"] = job
    return job, run_id


def outcome(result: dict) -> dict:
    """How a run ended, as In progress draws it (`in_flight.page_finished_row`: ``state`` and
    ``words``, else its ``stopped`` or ``error``): never green over a run that stopped on a
    failure, stopped at a no-change window with devices left, or was refused."""
    state, why = result.get("state"), result.get("error") or ""
    n, skipped = len(result.get("rotated") or []), len(result.get("skipped") or [])
    if state == "nothing_due":
        return {"state": "done", "words": "nothing was due"}
    if state == "done" and why:
        return {"state": "partial", "words": f"{n} rotated; {why}"}
    if state == "done" and skipped:
        # Amber, as the run's card is (`_credential_profiles.html`): a skipped device waits.
        return {"state": "partial", "words": f"{n} rotated, {skipped} skipped"}
    if state == "done":
        return {"state": "done", "words": f"{n} rotated and persisted"}
    if state == "stopped":
        return {"state": "stopped", "stopped": why}
    return {"state": "refused", "error": why or "no reason was recorded"}


def run_card(run_id: str) -> dict:
    """A run on the one stepper (`modules.run_stepper`): a row per device it takes, each on
    Rotate's own steps (`rotate_op.STEPS`, read from the device's hold while it runs), the
    skipped devices beside it with their reasons. None when this process has no such run."""
    from modules import device_actions
    from modules import run_stepper as RS
    from modules.nsot import rotate_op

    got = progress(run_id)
    if not got:
        return None
    rows, skipped = [], []
    for key in got.get("order") or []:
        r = (got.get("rows") or {}).get(key) or {}
        group, host, lst = r.get("group", "waiting"), r.get("device", key), r.get("list", "")
        if group == "skipped":
            skipped.append({"device": host, "why": r.get("detail", "")})
            continue
        if group == "running":
            steps = RS.from_stepper(device_actions.job_steps("rotate", lst, host))
        elif group in ("done", "failed"):
            steps = RS.finished(RS.from_stepper(device_actions.stepper(rotate_op.STEPS, None)),
                                group) if group == "done" else []
        else:
            steps = []
        rows.append(RS.row(host, group, steps, detail=r.get("detail", "")))
    # The run in one line (the operator, 2026-10-13): "device 2 of 3: r1, verify".
    order = got.get("order") or []
    headline = ""
    for i, row_ in enumerate(rows, 1):
        if row_["group"] == "running":
            step_now = next((s["words"] for s in row_["steps"] if s["state"] == "running"),
                            row_.get("detail") or "starting")
            headline = f"device {i} of {len(order)}: {row_['name']}, {step_now}"
    card = RS.card(rows, label="Rotate due devices", key="scheduled-rotation",
                   declared=rotate_op.STAGES)
    return {"card": card, "skipped": skipped, "state": got.get("state", "running"),
            "headline": headline,
            "error": got.get("error", ""), "finished": got.get("finished", ""),
            "running": got.get("state") in ("starting", "running")}


# ------------------------------------------------------------------ the page

def page_view(now=None, *, states=None) -> dict:
    """Credentials › Profiles' rotation part: each profile's policy and what it covers (devices,
    due, the next due), every device's credential age and next due (grouped by state), the
    last run, and whether the timer is stopped. Files only. *states*, `device_states`'s
    answer when the caller holds it already; read here when None."""
    from modules import change_windows
    now = _now(now)
    got = runs()
    try:
        # Each device with when the timer would rotate it (C2158), beside when it falls due.
        states = expected(device_states(now) if states is None else states, now,
                          rows=got["rows"])
        error = ""
    except Exception as exc:                            # noqa: BLE001
        states, error = [], f"the devices' credential ages could not be read: {exc}"
    pols = policies()
    by_profile = {}
    for s in states:
        if not s["profile"]:
            continue
        p = by_profile.setdefault(s["profile"], {"devices": 0, "due": 0, "never": 0,
                                                 "next_due": "", "outside": 0,
                                                 "left_out": []})
        # The policy's devices are its SCOPE (the operator, 2026-10-13: the cell said 9 where
        # the scope named 8); a device the profile covers outside it is counted apart, by name.
        if s.get("outside"):
            p["outside"] += 1
            p["left_out"].append(s["device"])
            continue
        p["devices"] += 1
        p["due"] += 1 if s["due"] else 0
        p["never"] += 1 if s["never"] else 0
        if s["on"] and not s["due"] and s["due_at"] and (not p["next_due"]
                                                          or s["due_at"] < p["next_due"]):
            p["next_due"] = s["due_at"]
    last = got["rows"][-1] if got["rows"] else None
    decisive = last_decisive(got["rows"])
    groups = [("due", "due now", [s for s in states if s["due"]]),
              ("later", "rotated within their policy",
               [s for s in states if s["on"] and not s["due"]]),
              # C1665: never the timer's; those past their period first.
              ("attended", "rotated by a person only",
               sorted((s for s in states if s.get("attended")),
                      key=lambda s: (not s["attended_due"], s["device"]))),
              ("off", "no policy on",
               [s for s in states if not s["on"] and not s.get("attended")])]
    return {"profiles": {name: dict(by_profile.get(name, {"devices": 0, "due": 0, "never": 0,
                                                          "next_due": ""}),
                                    policy=pols.get(name) or {},
                                    words=policy_words(pols.get(name)),
                                    left_out_words=left_out_words(
                                        (by_profile.get(name) or {}).get("left_out")))
                         for name in set(by_profile) | set(pols)},
            "groups": [{"key": k, "words": w, "rows": rows, "count": len(rows)}
                       for k, w, rows in groups],
            "due": sum(1 for s in states if s["due"]), "total": len(states),
            # The installation's rotation (profiles are the installation's): every network's
            # devices, so the summary names the networks it counts (C1993).
            "networks": sorted({s.get("list") or "" for s in states} - {""}),
            "covered": sum(1 for s in states if s["on"]), "error": error,
            "runs_error": got.get("error", ""), "last": last,
            "stopped": halted(got["rows"]) is not None,      # the same rule as the timer
            "no_change": _no_change_words(now), "now": _iso(now),
            "no_change_set": [change_windows.words(w, now) for w in change_windows.windows()]}


# ------------------------------------------------------------------ the timer

_timer = {"thread": None}


def tick(now=None) -> dict:
    """One timer tick: a scheduled run when any policy is on and inside its window now;
    otherwise nothing, and nothing recorded."""
    now = _now(now)
    pols = {k: v for k, v in policies().items() if (v or {}).get("state") == "on"}
    if not pols or in_no_change_window(now) or not any(in_window(p, now) for p in pols.values()):
        return {"ok": True, "state": "idle"}
    states = device_states(now)
    today = now - 86400                    # a scheduled run per policy in any 24 h (C724)
    ran_today = {p for r in runs()["rows"] if r.get("trigger") == "scheduled"
                 and (_epoch(r.get("started", "")) or 0) > today
                 and r.get("state") == "done" for p in r.get("policies") or []}
    chosen, _w = select(states, now, scheduled=True, ran_today=ran_today)
    if not chosen:
        return {"ok": True, "state": "idle"}
    return run(trigger="scheduled", now=now)


def _loop(sleep=time.sleep) -> None:
    while True:
        sleep(TICK_SECONDS)
        try:
            tick()
        except Exception as exc:                        # noqa: BLE001
            log.error("scheduled rotation: the timer's tick raised: %s", exc)


def start() -> None:
    """Start the timer in this process (the app's `_start_background_daemons`, only)."""
    if _timer["thread"] is not None:
        return
    t = threading.Thread(target=_loop, daemon=True, name="scheduled-rotation")
    _timer["thread"] = t
    t.start()
