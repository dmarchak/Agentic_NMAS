"""The device page in the redesign (the spike, NSOT_GUI_BRIEF 9b; the operator
approved it 2026-09-30): what its Overview and Monitoring tab read, from
records the app already keeps, never a second copy of them.

Every fact names its source and its age, so a stale one reads as stale:
- **answering** is the reachability reader's stored value (C92);
- **intent** and **golden** are the list repository's commits (C104: what is
  COMMITTED, never the working tree);
- **drift** is the drift checker's last run for this list;
- (Oxidized freshness was switched off on 2026-10-08 and removed in Phase 3; drift covers a
  change made outside Mercury);
- **reboot-safe** is the startup check's last run (C53);
- **alerts** are the Grafana reader's stored instances naming this device.

A device page reads ONE device, so its git reads are one device's work on a
person's request (the scale rule forbids per-device work per request across a
FLEET). The Monitoring tab's dashboards come from the grafana-dashboards
reader; only its panel queries are asked of Grafana while the page is open.
"""

import datetime
import logging
from modules import words as W
import re
import time

from modules import panels
from modules.words import series

log = logging.getLogger(__name__)


class NoSuchDevice(LookupError):
    """No device by that name in the list."""


def _iso(ts):
    if ts is None:
        return None
    if isinstance(ts, str):
        return ts
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def find_device(name: str, ref=None):
    """(list reference, device row) for *name* in the active list, matched
    exactly (case-insensitive), never a first fuzzy hit."""
    from modules.device import load_saved_devices
    from modules.nsot import listref

    ref = ref or listref.active()
    for dev in load_saved_devices(ref.csv_path):
        if (dev.get("hostname") or "").lower() == (name or "").lower():
            return ref, dev
    raise NoSuchDevice(f"no device named {name!r} in the list {ref.name!r}")


def networks_holding(name: str, besides: str = "") -> list:
    """The names of the networks (other than *besides*) whose inventory holds *name*, matched
    as `find_device` does, sorted: what a page says when a device is not in the network it
    looked in (C494), so a person is pointed to it instead of switching the active list. A
    list whose inventory cannot be read is skipped, logged."""
    from modules.device import load_saved_devices
    from modules.nsot import listref

    out = []
    for list_name in sorted(listref._registry()):
        if list_name == besides:
            continue
        try:
            rows = load_saved_devices(listref.resolve(list_name).csv_path)
        except Exception as exc:                   # noqa: BLE001
            log.warning("device_page: %s's inventory could not be read: %s", list_name, exc)
            continue
        if any((d.get("hostname") or "").lower() == (name or "").lower() for d in rows):
            out.append(list_name)
    return out


def find_pending(name: str, ref=None):
    """(list reference, pending row) for a device onboarded and not yet
    reached (the manifest's `pending_devices`), matched exactly, or None. A
    pending device is in no inventory BY DESIGN (it has never answered), so
    `find_device` cannot find it and the page draws its onboarding state
    instead (NSOT_GUI_BRIEF 3.3)."""
    from modules.nsot import listref, manifest

    ref = ref or listref.active()
    for p in manifest.pending_devices(ref.repo_dir):
        if (p.get("name") or "").lower() == (name or "").lower():
            return ref, p
    return None


def _cached(reader: str, list_name: str = ""):
    """A reader's last good value and its time, or (None, why). *list_name* reads that
    network's configuration of a reader that reads one per configuration (P.8 step 5)."""
    from modules import reader_job

    got = (reader_job.read_cached_for(reader, list_name) if list_name
           else reader_job.read_cached(reader))
    good = ((got.get("doc") or {}).get("last_good") or {})
    if got["state"] != "ok" or not good:
        return None, None, got.get("why") or "the reader has not stored a value yet"
    return good.get("value") or {}, good.get("value_at"), ""


def answering(dev: dict, list_name: str = "") -> dict:
    """The reachability reader's word on this device, or its planned state (board PS,
    `planned_state`): under an operation, inside its planned-restart window, or predicted
    unreachable by one, it reads as that operation, amber and linked to its card (B3, the
    operator 2026-10-17: never plain "Not reachable"); still down past it, red naming it."""
    value, at, why = _cached("reachability")
    row = (value.get("devices") or {}).get(dev.get("ip")) if value is not None else None
    planned = _planned(dev.get("hostname", ""), list_name or (row or {}).get("list") or "", row)
    if planned:
        down = bool(row) and not row.get("answering")
        return {"state": "planned" if planned["level"] == "plan" else "danger",
                "text": planned["words"], "title": planned["title"], "link": planned["link"],
                "href": planned.get("href") or "",
                "since": row.get("since") if down else None,
                "checked_at": (row or {}).get("checked_at"),
                "last_result": (row or {}).get("last_result"), "value_at": at}
    if value is None:
        return {"state": "unknown", "text": "not probed yet", "why": why}
    if not row:
        return {"state": "unknown", "text": "not probed yet", "why": "the reader has no row for it"}
    return {"state": "ok" if row.get("answering") else "danger",
            "text": "Reachable" if row.get("answering") else "Not reachable",
            "since": row.get("since"), "checked_at": row.get("checked_at"),
            "last_result": row.get("last_result"), "value_at": at}


def _planned(host: str, list_name: str, row):
    """*host*'s planned state (`planned_state.state`) from its reachability *row*, or None."""
    from modules import planned_state as PS

    return PS.state(PS.read(list_name), host, list_name, row)


def _last_commit(repo: str, rel: str) -> dict:
    from modules.nsot import repo as R

    rc, out, _ = R.git(repo, "log", "-1", "--format=%h%x1f%cI%x1f%(trailers:key=Source,valueonly)"
                       "%x1f%(trailers:key=Actor,valueonly)", "--", rel)
    if rc != 0 or not out.strip():
        return {}
    parts = out.strip().split("\x1f")
    return {"sha": parts[0], "at": parts[1], "source": (parts[2] if len(parts) > 2 else "").strip(),
            "actor": (parts[3] if len(parts) > 3 else "").strip()}


def records(ref, dev: dict) -> dict:
    """The committed intent and golden, each its last commit or absent, and
    the network's monitoring profile the intent inherits (the operator,
    2026-09-30: "Committed intent e2703d7, 5 d ago" read as unchanged for five
    days while r6's EFFECTIVE intent changed that day through the profile)."""
    from modules.nsot import profile as _profile

    from modules import device_list

    host = dev.get("hostname")
    golden = _last_commit(ref.repo_dir, f"golden/{host}.cfg")
    # WHEN IT WAS LAST MEASURED, beside when its golden last changed (2026-10-02): a Save
    # All that found it unchanged confirms the golden and moves only this. The same
    # reader as the Devices list; a golden commit is a measurement too. This device's alone
    # (C855: it read every device's to draw one).
    # ITS INTENT STATE is the Devices list's, by the one function (C532): the list drew a
    # stale departure while this page's live comparison said it matched. The Intent check
    # below is the live comparison; this is the recorded one, and the page says which.
    got = device_list.held_reads(ref.repo_dir, only=host or "")
    m = device_list.newest_measurement(host, got)
    err = got["error"]
    # The profile its intent takes, logged where it was read: Default's repository for an
    # inheriting network, whose own holds none (C1362). An unreadable one is logged in the
    # network's own, as before; its Intent check names the fault.
    try:
        taken = _profile.read_for(ref.name, ref.repo_dir)
        profile = (_last_commit(_profile.repo_of(taken, ref.name, ref.repo_dir),
                                _profile.PROFILE_REL) if taken["doc"] else {})
        if profile:
            profile["from"] = _profile.inherited_from(taken, ref.name)
    except Exception:                                  # noqa: BLE001
        profile = _last_commit(ref.repo_dir, _profile.PROFILE_REL)
    # C1811: the network's last drift run, read only when there is a measurement it could
    # postdate, and how old an "at intent" may be; C1809: a later clean read of it is the Last
    # measured, as on the Devices list (`device_list.measured_of`).
    drift = _drift_or_none(ref) if m else None
    return {"intent": _last_commit(ref.repo_dir, f"host_vars/{host}.yml"),
            "profile": profile,
            "golden": golden,
            "measured": (device_list.measured_of(host, m, drift) if m and not err else None),
            "measured_error": err,
            "intent_state": device_list.intent_state(
                host, got, drift, device_list.stale_after(ref.name) if m else None)}


def _drift_or_none(ref) -> dict:
    """The network's last drift run (`_drift_last`), or None when its record cannot be read:
    the intent state then stands on its measurement alone, and the drift row says why."""
    drift = _drift_last(ref)
    return None if drift.get("_error") else drift


_CHASSIS = re.compile(r"^! Chassis type: *(\S.*?)\s*$", re.M)
_UDI = re.compile(r"^license udi pid (\S+)", re.M)
_IMAGE = re.compile(r"^! Cisco IOS Software, (\S+) Software", re.M)


def model_from_golden(text: str) -> tuple:
    """(model, basis) from a committed golden's own lines, or ("", why not).

    The capture header carries the chassis (`! Chassis type: C8000V`); a vIOS
    switch reports only `processor` there, so its image line names it
    (`vios_l2`), said as such. NetBox is not asked: its import takes the model
    it records from here (`netbox_client._parse_facts_from_config`), so reading
    it back would say nothing more."""
    if not text:
        return "", "no committed saved config to read it from"
    m = _CHASSIS.search(text)
    if m and m.group(1).lower() != "processor":
        return m.group(1), "the saved config's Chassis type line"
    m = _UDI.search(text)
    if m:
        return m.group(1), "the saved config's license udi line"
    m = _IMAGE.search(text)
    if m:
        return m.group(1), "the saved config's image line (the device reports no chassis model)"
    return "", "the saved config names no model"


def hardware(ref, dev: dict) -> dict:
    """Platform and model, each with where it came from: the platform from the
    inventory's `platform` column (else the manifest), the model from the
    committed golden or the device's own sysDescr (`model_of`)."""
    from modules.nsot import manifest
    from modules.nsot import repo as R

    platform, platform_from = (dev.get("platform") or "").strip(), "the inventory"
    entry = None
    try:
        _ident, entry = manifest.find_by_name(ref.repo_dir, dev.get("hostname"))
    except Exception as exc:                     # noqa: BLE001
        log.info("device page: manifest unreadable for %s (%s)", dev.get("hostname"),
                 type(exc).__name__)
    if not platform and entry and entry.get("platform"):
        platform, platform_from = entry["platform"], "the manifest"
    golden = {"text": None, "commit": ""}
    if entry:
        try:
            golden = R.committed_golden_for(ref.repo_dir, entry)
        except Exception as exc:                 # noqa: BLE001
            log.info("device page: saved config unreadable for %s (%s)", dev.get("hostname"),
                     type(exc).__name__)
    model, basis, from_golden = model_of(golden.get("text") or "", dev.get("hostname") or "")
    return {"platform": platform, "platform_from": platform_from if platform else "",
            "model": model, "model_from": basis,
            "model_commit": (golden.get("commit") or "")[:7] if from_golden else ""}


def model_of(text: str, hostname: str, known: tuple = None) -> tuple:
    """``(model, basis, from the golden?)``. A chassis the golden names
    (its capture header, else its udi line) is the most exact; else the
    device's own sysDescr as the platform-facts reader stored it (C426: a
    golden captured without its header names nothing, and an unknown model
    folds no platform rule); else the golden's image line; else why not."""
    from modules.readers import platform_facts

    model, basis = model_from_golden(text)
    if model and not basis.startswith("the saved config's image line"):
        return model, basis, True
    seen, seen_why = platform_facts.measured(hostname, known)
    if seen:
        return seen, seen_why, False
    if model:
        return model, basis, True
    return "", f"{basis}, and {seen_why}", False


def _drift_last(ref) -> dict:
    """The network's last drift run, or ``{"_error": why}`` when its record cannot be read."""
    try:
        from modules import drift_check
        state = drift_check._load_state(ref.name) or {}         # noqa: SLF001
    except Exception as exc:                     # noqa: BLE001
        return {"_error": f"the drift record could not be read ({type(exc).__name__})"}
    if drift_check.UNREADABLE in state:
        return {"_error": f"the drift record could not be read: {state[drift_check.UNREADABLE]}"}
    return state.get("last_result") or {}


#: The drift check's row, named for what it measures (C1819, the operator's Walk 3, 2026-10-26:
#: "Drift: clean at the last run" sat above "Intent: departs (+1 -1)" after a Capture took in a
#: console change). The drift check compares the device with its golden, the record of its
#: last capture, so a change made by hand and then captured is no change since that capture:
#: never "clean". The row says what it compared, and flags a capture that took one in.
SINCE_CAPTURE = "Since last capture"


def intent_beside(intent: dict, drift: dict) -> dict:
    """The Intent row beside Since last capture (C2320, blind session 6's R3: the Intent row
    read "matches" while the device held a line its golden did not). The Intent row compares
    the committed golden with intent, never the device: its words name the golden, and a match
    while the drift check says the device has changed since that golden is a warning, since
    whether the device itself matches is not known until it is read again."""
    if intent.get("state") != "ok":
        return intent
    commit = intent.get("commit") or ""
    text = (f"{intent.get('text')}, read in its committed saved config"
            + (f" ({commit})" if commit else ""))
    if drift.get("state") == "warn" and drift.get("open"):
        return dict(intent, state="warn", text=(
            f"{text}; but the device has changed since that saved config ({drift.get('text')}, at the "
            f"drift check of {drift.get('at') or 'an unrecorded time'}), so whether the device "
            "itself matches is not known until the drift check reads it again"))
    return dict(intent, text=text)


def drift_row(ref, host: str, taken_in: str = "") -> dict:
    """The Overview's Since last capture row: the network's last drift run's word on *host*,
    the device against its golden. A changed row carries ``open``: the row opens onto its
    lines, its log and the three choices (C342, fetched by `drift_detail` when opened).
    Unreadable is ``unreadable`` with its reason, drawn apart from a run that found no change
    and from a network never checked. *taken_in* (`capture_taken_in`): the last capture took in
    a change made outside Mercury that departs from intent, said on the row, and a row that
    would read unchanged is a warning, never a pass (C1819)."""
    name = SINCE_CAPTURE
    last = _drift_last(ref)
    if last.get("_error"):
        return {"name": name, "state": "unknown", "unreadable": True,
                "text": last["_error"] + f"; whether {host} is at its saved config is not known"
                        + (f"; {taken_in}" if taken_in else "")}
    if not last:
        return {"name": name, "state": "unknown",
                "text": "no drift run recorded for this list" + (f"; {taken_in}" if taken_in
                                                                 else "")}
    # C2319: the lines that differ where the run counted them, else its diff's length.
    drifted = {d.get("hostname"): (f"{W.counted(d['changed_lines'], 'changed line')}"
                                   if "changed_lines" in d
                                   else f"{W.counted(d.get('diff_lines'), 'line')}")
               for d in last.get("drifted_devices") or []}
    skipped = [s if isinstance(s, str) else (s or {}).get("hostname") for s in last.get("skipped") or []]
    # A device outside config drift's population (`drift_check.not_in_config_drift`: a host, a
    # device with no login, a platform Mercury keeps no golden for) was never compared with
    # anything, so it is never "unchanged": it says why it is not checked.
    outside = {e.get("hostname"): e.get("reason") or "no reason recorded"
               for e in last.get("excluded") or [] if isinstance(e, dict)}
    if host in outside:
        return {"name": name, "state": "unknown", "at": last.get("timestamp"),
                "text": f"not in config drift, never checked: {outside[host]}"}
    if host in drifted:
        return {"name": name, "state": "warn", "at": last.get("timestamp"), "open": True,
                "text": f"changed: differs from its saved config by {drifted[host]}"}
    if host in skipped:
        return {"name": name, "state": "unknown", "at": last.get("timestamp"),
                "text": "skipped by the last run" + (f"; {taken_in}" if taken_in else "")}
    # C329: a device the run could not read, or one it never read (a run recording the devices
    # it found unchanged that does not name this one), is not known to be unchanged.
    missed = {e.get("hostname"): e.get("reason") or "no reason recorded"
              for e in last.get("errors") or [] if isinstance(e, dict)}
    if host in missed:
        return {"name": name, "state": "unknown", "at": last.get("timestamp"),
                "text": f"not read by the last run: {missed[host]}; whether {host} is at its "
                        "saved config is not known" + (f"; {taken_in}" if taken_in else "")}
    if "clean_devices" in last and host not in {
            (d.get("hostname") if isinstance(d, dict) else d)
            for d in last.get("clean_devices") or []}:
        return {"name": name, "state": "unknown", "at": last.get("timestamp"),
                "text": f"not in the last run, which never read {host}; whether it is at its "
                        "saved config is not known" + (f"; {taken_in}" if taken_in else "")}
    if taken_in:
        return {"name": name, "state": "warn", "at": last.get("timestamp"),
                "text": f"unchanged at the last run, but {taken_in}"}
    return {"name": name, "state": "ok", "at": last.get("timestamp"),
            "text": "unchanged at the last run"}


def capture_taken_in(ref, host: str, intent_result: dict) -> str:
    """The words for a device whose last golden is a capture that took in a change made outside
    Mercury that departs from intent (`out_of_band`: a capture's Source, its `Intent-Match:`
    naming the device, and a line no rule explains in the Intent check's comparison NOW, so a
    departure intent has since adopted, or one a rule explains, is never flagged), with how
    the device's log says it changed when the capture kept that; or ``""``. One `git log` of
    the device's golden (its last commit's trailers): no per-device work."""
    from modules.nsot import out_of_band as OOB
    from modules.nsot import repo as R

    if not OOB.unexplained(intent_result):
        return ""
    rc, out, _ = R.git(ref.repo_dir, "log", "-1",
                       "--format=%h%x1f%(trailers:key=Source,valueonly)%x1f"
                       "%(trailers:key=Intent-Match,valueonly)%x1f"
                       "%(trailers:key=Out-Of-Band,valueonly,separator=%x1c)",
                       "--", f"golden/{R._safe_name(host)}.cfg")          # noqa: SLF001
    parts = (out or "").strip().split("\x1f") if rc == 0 else []
    if len(parts) < 3 or parts[1].strip() not in OOB.CAPTURE_SOURCES:
        return ""
    off = OOB.departures(parts[2]).get(host)
    if off is None:
        return ""
    how = OOB.named((parts[3] if len(parts) > 3 else "").split("\x1c")).get(host, "")
    from modules.nsot.intent_match import said
    return (f"its last capture ({parts[0]}) took in a change made outside Mercury that differs "
            f"from intent ({said(off)})"
            + (f": changed out-of-band, {OOB.short(how)}" if how else "")
            + "; it is not at its intent (see Intent)")


#: The drift item's action type (`drift_check` queues one per drifted device).
DRIFT_ITEM = "update_golden_config"
_TRUNCATED = "[...truncated]"


def _diff_rows(text: str) -> list:
    """The kept diff as ``[{kind, text}]``, every line masked on the way out (secrets are
    masked on the way OUT, C342). A diff line's first character is its mark (``+``, ``-``,
    space), so the mark is set aside and the line itself masked: a pattern anchored at a
    line's start (``enable secret``, a ``password`` line) never matches behind a mark."""
    from modules.redact import redact_text

    rows = []
    for raw in (text or "").splitlines():
        if raw.startswith(("--- ", "+++ ", "@@")):
            rows.append({"kind": "hd", "text": redact_text(raw)})
        elif raw[:1] in ("+", "-", " "):
            rows.append({"kind": {"+": "add", "-": "del", " ": "ctx"}[raw[0]],
                         "text": raw[0] + redact_text(raw[1:]), "masked": None})
            # Masked now, or already masked at rest (the approval queue keeps a diff masked
            # since C2821): either way the line drawn holds a placeholder, not its value.
            rows[-1]["masked"] = rows[-1]["text"] != raw or "<redacted:" in raw
        else:                                    # a note the run appended ("~ ...")
            rows.append({"kind": "note", "text": redact_text(raw)})
    return rows


def _kept_diff(ref, host: str, run_lines) -> dict:
    """What the drift run kept for *host*: the pending drift item's diff (the queue keeps the
    FIRST run's diff for a device while its item is pending, C337), masked, with its age and
    whether the last run counted the same; or why none is kept. A read: the queue is read
    whole and nothing is written (`approval_queue.read_list`)."""
    from modules import approval_queue as Q

    try:
        items = Q.read_list(ref)
    except Exception as exc:                     # noqa: BLE001
        return {"error": f"the drift queue could not be read ({exc})"}
    mine = sorted((e for e in items if e.get("action_type") == DRIFT_ITEM
                   and host in (e.get("device_hostname"), (e.get("action_params") or {}).get("hostname"))),
                  key=lambda e: float(e.get("created_ts") or 0))
    now, life = time.time(), Q.EXPIRY_HOURS * 3600
    pending = [e for e in mine if e.get("status") == "pending"
               and not (e.get("created_ts") and float(e["created_ts"]) < now - life)]
    if not pending:
        last = mine[-1] if mine else None
        if last is None:
            why = f"the drift queue holds no item for {host}"
        elif last.get("status") == "pending" or last.get("status") == "expired":
            why = (f"the drift item for {host} expired {Q.EXPIRY_HOURS} h after it was "
                   "queued")
        elif last.get("status") == "withdrawn":
            why = (f"the drift item for {host} was withdrawn"
                   + (f": {last['withdrawn_reason']}" if last.get("withdrawn_reason") else ""))
        elif last.get("status") == "approved":
            why = (f"the drift item for {host} was closed"
                   + (f" ({last['context']})" if last.get("context") else ""))
        else:
            why = f"the drift item for {host} is {last.get('status') or 'closed'}"
        return {"absent": why, "queued_at": _iso(float(last["created_ts"]))
                if last and last.get("created_ts") else None}
    item = pending[-1]
    raw = item.get("diff") or ""
    cut = raw.rstrip().endswith(_TRUNCATED)
    body = raw.rstrip()[:-len(_TRUNCATED)].rstrip("\n") if cut else raw
    rows = _diff_rows(body)
    # C2807: the kept lines that differ (its + and - lines), compared with the run's own count
    # of them, never the kept diff's length with its headers and context.
    only_device = sum(1 for r in rows if r["kind"] == "add")
    only_golden = sum(1 for r in rows if r["kind"] == "del")
    differ = only_device + only_golden
    same = (not cut and isinstance(run_lines, int) and differ == run_lines)
    return {"rows": rows, "cut": cut, "queued_at": _iso(float(item.get("created_ts") or 0))
            if item.get("created_ts") else None,
            "only_device": only_device, "only_golden": only_golden,
            "masked": sum(1 for r in rows if r.get("masked")),
            "lines": differ, "run_lines": run_lines, "same": same}


def _epoch(iso: str):
    """Epoch seconds from git's ISO time (``%cI``), or None."""
    import datetime

    try:
        return datetime.datetime.fromisoformat(iso).timestamp()
    except (TypeError, ValueError):
        return None


def _broke_unseen(lst: str, host: str):
    """C2849's case for *host*'s drift card when self-healing holds no incident for its change:
    `attention.broke_unseen` when Needs attention's held page (`attention_store.read`, never a
    computation here) names something wrong with *host* now (`attention.drift_symptoms`), else
    None. A page not held yet names nothing."""
    from modules import attention, attention_store

    try:
        page = attention_store.read(lst) or {}
    except Exception as exc:                          # noqa: BLE001 (the card says unknown)
        log.warning("device_page: %s's Needs attention could not be read: %s", lst, exc)
        return None
    whats = attention.drift_symptoms(page.get("rows") or []).get(host)
    return attention.broke_unseen(host, whats) if whats else None


def drift_detail(ref, dev: dict, now: float = None) -> dict:
    """What the Drift row opens onto (C342, board C342Drift): the lines the drift run kept
    for the device (masked), what its own log says about when and how it changed since its
    golden was recorded (the logs-tail reader's buffer, `device_logs.held_changes`, each line
    at its receive time), and the three choices' context (its network, its golden). A READ of
    stored records only (C3166: never Loki on the request): nothing reaches the device (the
    lines are the drift run's; a fresh read is Capture's preview, a job)."""
    from modules import device_logs

    from modules import attention

    host = dev.get("hostname", "")
    last = _drift_last(ref)
    # C2807: the lines that differ as the run counted them (`drift_check.changed_lines`), the
    # count its Needs attention row says; a run from before C2319 counted its diff's length.
    run = next((d for d in last.get("drifted_devices") or [] if d.get("hostname") == host),
               {}) if not last.get("_error") else {}
    run_lines = run.get("changed_lines") if "changed_lines" in run else None
    golden = _last_commit(ref.repo_dir, f"golden/{host}.cfg")
    logs = device_logs.held_changes(ref.name, dev, since=_epoch(golden.get("at")), now=now)
    # What the part draws of each line: its receive time, the device's own time and its mark.
    logs["lines"] = [{k: line.get(k) for k in ("at_iso", "devts", "skew", "unsync", "mnemonic",
                                             "text")}
                     for line in logs["lines"]]
    # C2824: whether a change from outside Mercury broke something, so Capture is not offered.
    case = attention.drift_case(host, ref.name, attention._drift_cases(ref.name))
    if case["case"] == "unknown":
        # C2849: with no incident for the change, what Needs attention holds about the device
        # now decides (its held page, as its row reads the same rows).
        case = _broke_unseen(ref.name, host) or case
    return {"host": host, "list": ref.name, "run_at": last.get("timestamp"),
            "diff": _kept_diff(ref, host, run_lines),
            "golden": {"sha": golden.get("sha", ""), "at": golden.get("at", "")},
            "logs": logs, "case": {"capture": case["capture"], "words": case["words"]}}


#: The intent state's words in the sentence, by the Intent check's state now or the Devices
#: list's (`device_list.intent_state`): what the device runs against what it should.
_INTENT_SAID = {"ok": "runs its intent", "warn": "differs from its intent",
                "at_intent": "runs its intent", "departs": "differs from its intent",
                "no_intent": "has no committed intent", "no_golden": "has no saved config to compare"}



def sentence(dev: dict, answer: dict, records: dict, checks: list) -> dict:
    """The device's one sentence (the operator's GUI pick, 2026-11-25: C's "<device> is reachable and
    runs its intent"), from the same reachability answer, intent state and checks the Overview
    draws under it: ``{"lead", "rest"}``. The lead says whether it answers (or the operation it
    is under, or that it is not probed yet) and how it stands against its intent, the Intent
    check's answer now before the Devices list's measured one; the rest names the checks that
    need a look and those not known yet, never a check as passing that did not say so."""
    host = dev.get("hostname") or "the device"
    state = answer.get("state")
    reach = (f"{host} is reachable" if state == "ok" else
             f"{host}: {answer.get('text') or 'under an operation'}" if state == "planned" else
             f"{host} is not reachable" if state == "danger" else
             f"{host} has not been probed yet")
    live = next((c for c in checks or [] if c.get("name") == "Intent"), None)
    said = _INTENT_SAID.get((live or {}).get("state")) or \
        _INTENT_SAID.get(((records or {}).get("intent_state") or {}).get("state"))
    lead = f"{reach} and {said}." if said else f"{reach}."
    others = [c for c in checks or [] if c.get("name") not in ("Intent",)]
    look = [c["name"] for c in others if c.get("unreadable") or c.get("state") in ("warn", "danger")]
    unknown = [c["name"] for c in others
               if c.get("state") == "unknown" and not c.get("unreadable")]
    # Any other state that is not a pass (the Credential check's "off": no rotation policy).
    unchecked = [c["name"] for c in others if not c.get("unreadable")
                 and c.get("state") not in ("ok", "warn", "danger", "unknown")]
    parts = []
    if look:
        parts.append(f"{series(look)} need{'s' if len(look) == 1 else ''} a look")
    if unknown:
        parts.append(f"{series(unknown)} {'is' if len(unknown) == 1 else 'are'} not known yet")
    if unchecked:
        parts.append(f"{series(unchecked)} {'is' if len(unchecked) == 1 else 'are'} not checked")
    if not parts and others:
        parts.append("every other check passes")
    rest = "; ".join(parts)
    return {"lead": lead, "rest": (rest[:1].upper() + rest[1:] + ".") if rest else ""}


def overview_parts(ref, dev: dict) -> dict:
    """What the Overview draws from the network's repository, the slow part of the tab (C3166:
    ten git reads and a render of intent a device, 0.7 s on the host): its `records`, the Intent
    row and the comparison it rests on (`_intent_check`), and what its last capture took in
    (`capture_taken_in`). The device-overview reader computes these for every device
    (modules/readers/device_overview.py) and the tab draws what it holds (`held_overview`);
    JSON as stored."""
    host = dev.get("hostname")
    row, result = _intent_check(ref, dev)
    return {"records": records(ref, dev), "intent_row": row, "intent_result": result,
            "taken_in": capture_taken_in(ref, host, result)}


def held_overview(ref, dev: dict) -> dict:
    """*dev*'s `overview_parts` as the device-overview reader last stored them, never computed
    here (C3166: no page load waits on the repository's reads): ``{"parts", "at", "why"}``.
    *parts* None when nothing is held for it yet (the reader has not read this network or this
    device, its store is unreadable, or its own read of the device failed with nothing kept),
    and *why* says which; a held value whose newest read failed keeps it, *why* naming the
    failure beside it."""
    from modules import reader_job
    from modules.nsot import listref
    from modules.readers import device_overview as reader

    got = reader_job.read_cached(reader.NAME)
    stored = got.get("doc") or {}
    value = (stored.get("last_good") or {}).get("value") or {}
    attempt = stored.get("last_attempt") or {}
    failed = (f"the device-overview reader's newest read failed: "
              f"{attempt.get('error') or 'no reason given'}" if attempt.get("ok") is False
              else "")
    try:
        net = listref.keyed(value.get("networks") or {}, ref.name) or {}
    except listref.UnknownList as exc:
        return {"parts": None, "at": "", "why": str(exc)}
    entry = (net.get("devices") or {}).get(reader.key(dev.get("hostname"))) or {}
    if not isinstance(entry.get("parts"), dict):
        why = (got.get("why") if got.get("state") == "unreadable" else "") or (
            entry.get("error") or net.get("error") or failed
            or f"the device-overview reader has not read {dev.get('hostname')} yet")
        return {"parts": None, "at": "", "why": why}
    return {"parts": entry["parts"], "at": entry.get("at", ""),
            "why": entry.get("error") or net.get("error") or failed}


def unread_parts(dev: dict, why: str) -> dict:
    """`overview_parts`' shape for a device nothing is held for: its records said as not read
    yet (never "none committed"), its Intent row not known with why, nothing taken in."""
    words = f"not read yet: {why}"
    return {"records": {"unread": words},
            "intent_row": {"name": "Intent", "state": "unknown",
                           "text": f"not compared yet: {why}"},
            "intent_result": {}, "taken_in": ""}


def checks(ref, dev: dict, held: dict = None) -> list:
    """The checks the Overview draws, each with its state, words, source and
    the time of the value it rests on. An unreadable source is its own row,
    never a pass. *held*: `overview_parts` as the device-overview reader holds them (the tab's
    page), whose Intent row, comparison and capture words are drawn as held; None computes
    them now (`overview_parts`' own reads)."""
    host, ip = dev.get("hostname"), dev.get("ip")
    out = []

    # Intent: does the committed golden match what the device SHOULD run (its
    # own intent and what it inherits from the profile)? Since last capture says device
    # against golden; this says golden against intent, and the two together
    # are the difference plan 1c promises (the operator, 2026-09-30: r6 read
    # "Drift: clean" while carrying `cdp run` its intent no longer has).
    held = overview_parts(ref, dev) if held is None else held
    intent_row, taken_in = held["intent_row"], held["taken_in"]

    # Since last capture: this list's last drift run. An unreadable record is its own state
    # (C342), never "no run" and never clean: `_load_state` answers ``{UNREADABLE: why}`` for a
    # file it cannot read. A last capture that took in an out-of-band change departing from
    # intent is said on it, and it is never a pass (C1819).
    drift = drift_row(ref, host, taken_in)
    out.append(drift)
    out.append(intent_beside(intent_row, drift))

    # Reboot-safe: the startup check's last run.
    try:
        from modules.nsot import startup_check
        res = startup_check.read_results()
    except Exception as exc:                     # noqa: BLE001
        res = {"_error": f"the startup check's record could not be read ({type(exc).__name__})"}
    srow = next((d for d in (res or {}).get("devices") or [] if d.get("device") == host), None)
    if res.get("_error"):
        out.append({"name": "Reboot-safe", "state": "unknown", "text": res["_error"]})
    elif srow is None:
        out.append({"name": "Reboot-safe", "state": "unknown", "text": "the hourly startup check has no row for it"})
    else:
        st = srow.get("state")
        row = {"name": "Reboot-safe",
               "state": {"persisted": "ok", "not_persisted": "danger"}.get(st, "unknown"),
               "at": _iso(res.get("at")),
               "text": ("its startup config carries its credential" if st == "persisted"
                        else (srow.get("detail") or st or "unknown") if st == "not_persisted"
                        else "the hourly check could not read it ("
                             + startup_check.brief(srow.get("detail") or st or "unknown")
                             + "); it reads it again at the next run")}
        out.append(_newer_save(ref, host, row, res.get("at")) or row)

    out.append(credential_check(ref.name, dev))
    out.append(alerts_check(host, ip, ref.name))
    return out


def _epoch_of(at):
    """An epoch, or an ISO UTC stamp, as an epoch; None when it is neither."""
    if isinstance(at, (int, float)):
        return float(at)
    try:
        return datetime.datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def _newer_save(ref, host: str, hourly: dict, hourly_at):
    """The Reboot-safe row from a Persist's (or a save's) own read-back of startup when it is
    newer than the hourly check's run (C3713: a device's card kept the hourly check's "does not
    carry" after a Persist read startup back clean), naming both and their times; None
    when no read-back is newer or it could not verify (the hourly check's answer stands)."""
    from modules.list_settings import same_network
    from modules.nsot import credential_rotation as cr

    try:
        saves = [r for r in cr.rotation_records_as_known()
                 if r.get("device") == host and r.get("state") in (cr.SAVE_PERSISTED,
                                                                   cr.SAVE_NOT_PERSISTED)
                 and (not r.get("list") or same_network(r["list"], ref.name))]
    except OSError as exc:
        log.warning("device page: %s's saves could not be read: %s", host, exc)
        return None
    newest = max(saves, key=lambda r: _epoch_of(r.get("at")) or 0.0, default=None)
    then, now = _epoch_of(hourly_at), _epoch_of((newest or {}).get("at"))
    if newest is None or now is None or (then is not None and now <= then):
        return None
    kept = newest["state"] == cr.SAVE_PERSISTED
    return {"name": "Reboot-safe", "state": "ok" if kept else "danger", "at": _iso(now),
            "text": (("its startup config carries its credential" if kept else
                      "its startup config does NOT carry a running credential line")
                     + f", read back by its save at {_iso(now)}, after the hourly check's run"
                     + (f" at {hourly['at']}" if hourly.get("at") else "")
                     + f" (which said: {hourly['text']})")}


def login_from(dev: dict) -> str:
    """Where *dev*'s login came from (C1360): the resolver's source its inventory row carries
    (``_cred_source``, `credentials.login_source_words`); a local inventory's row holds its own
    login, so it says that. Read from the row the page already holds: nothing is resolved or
    decrypted to draw it."""
    from modules.credentials import login_source_words
    if "_cred_source" in dev:
        return "login: " + login_source_words(dev.get("_cred_source") or "")
    return ("login: its own row in the network's inventory" if dev.get("username")
            else "login: none in its inventory row")


def credential_check(list_name: str, dev: dict) -> dict:
    """The Credential check: the device's credential age and its next rotation under its
    profile's policy (C724), and when the timer would rotate it (C2158: this device alone,
    so its policy's limit is not judged here, and the words say so)."""
    try:
        from modules.nsot import scheduled_rotation
        cs = scheduled_rotation.device_state(list_name, dev)
        if cs is not None:
            cs = scheduled_rotation.expected([cs], whole=False)[0]
    except Exception as exc:                     # noqa: BLE001
        cs = {"_error": f"its credential age could not be read ({type(exc).__name__})"}
    if cs is None or cs.get("_error"):
        return {"name": "Credential", "state": "unknown",
                "text": (cs or {}).get("_error") or "not in its list's inventory"}
    return {"name": "Credential",
            # C1665: an attended-only device past its period is due for a person's rotation.
            "state": ("warn" if cs["due"] or cs.get("attended_due") else
                      "ok" if cs["on"] or cs.get("attended") else "off"),
            "at": cs["rotated_at"] or None,
            "text": f"{login_from(dev)}; {cs['age_words']}; {cs['words']}"
                    + (f"; {cs['expected_words']}, from the timer's rules (its basis on "
                       "Credentials › Profiles)" if cs.get("expected_words") else "")}


#: An open alert instance that is not firing, said by its kind (C2252; the reader's kinds,
#: `grafana_alerts._kind`).
KIND_SAID = {"no_data": " (no data: its query returned nothing)",
             "error": " (in error: the rule could not be evaluated)"}


def alerts_check(host: str, ip: str, list_name: str) -> dict:
    """The Alerts check: Grafana's instances naming this device, by label, line or address.
    Inside its planned-restart window and the settle margin after it, the firing alerts are
    the restart: amber, and said as held for it (W3, the operator 2026-10-17: r6's page listed
    "Critical syslog received; NMAS heartbeat missing: r6" with no word of the restart)."""
    from modules import restarts as R

    # C972: the network's own store (the reader keeps one per network's Grafana, `per_group`),
    # never Default's for every network.
    value, at, why = _cached("grafana-alerts", list_name)
    if value is None:
        return {"name": "Alerts", "state": "unknown", "text": why}
    mine = [i for i in value.get("instances") or []
            if i.get("kind") in ("condition", "no_data", "error")
            and (i.get("device") == host or i.get("address") == ip)]
    acked, open_ = _acknowledged_alerts(mine, value.get("bands") or {})
    words = [f"{i.get('rule') or '?'} (acknowledged by {a.get('by')}, within its band: "
             f"{reading:.3g} at or under {float(a['band']):.3g})" for i, a, reading in acked]
    # C2252: "firing" is the condition holding, as Monitoring counts it
    # (`evidence_pack.firing`); a rule with no data or in error is a problem here too, said
    # by its kind, never counted as firing.
    text = ("; ".join(sorted({(i.get("rule") or "?") + KIND_SAID.get(i.get("kind"), "")
                              for i in open_} | set(words)))
            if mine else "none firing")
    state = "danger" if open_ else "ok"
    if open_:
        try:
            got = R.holding(host, list_name, time.time(), margin=R.SETTLE_SECONDS)
            # C2796: a link of its own taken down on purpose (a bounce, a clear) holds its
            # alerts as Needs attention does (`attention._planned_alert_hold`), and its window
            # keeps its Grafana silence.
            near = None if got else R.explained_by(host, list_name, time.time(),
                                                   margin=R.SETTLE_SECONDS)
            got = got or (near if near and near["how"] == "near_end" else None)
        except RuntimeError:
            got = None
        if got:
            state = "warn"
            set_ = ((got["window"].get("silence") or {}).get("state") == "set")
            text += (f"; held: {got['words']}, its alerts held {R.SETTLE_SECONDS // 60} min "
                     "after it to settle, "
                     + ("and silenced in Grafana for it" if set_ else
                        "but NOT silenced in Grafana: its alerts page as an outage's would"))
    return {"name": "Alerts", "state": state, "at": at, "text": text}


def _acknowledged_alerts(instances: list, bands: dict):
    """``(acknowledged, open)``: each firing instance a person acknowledged within its
    measured band, and inside it now (C433, the same judgement Needs attention makes:
    `attention._without_acknowledged`), with the acknowledgement and the reading; and the
    rest. An unreadable record acknowledges nothing."""
    from modules import acknowledgements as ACK
    from modules.alert_bands import series_key

    got = ACK.read()
    if got["state"] == "unreadable" or not instances:
        return [], list(instances)
    acked, open_ = [], []
    # One made for an earlier device of the name covers nothing of this one's (C1476).
    acks = ACK.current(got["rows"])
    for i in instances:
        series = series_key(i.get("rule_uid"), i.get("labels"))
        a = ACK.covering(f"grafana:series:{series}", series, acks)
        # The acknowledgement's band governs, against the newest value (C533): the one
        # judgement Needs attention makes (`acknowledgements.within_band`).
        judged = (ACK.within_band(a, bands.get(series))
                  if a and a.get("band") is not None else {})
        if judged.get("in_band"):
            acked.append((i, a, float(judged["value"])))
        else:
            open_.append(i)
    return acked, open_


def intent_check(ref, dev: dict) -> dict:
    """The Overview's Intent row, from the deploy plan's own comparison
    (`intent_match`) of the COMMITTED golden against effective intent: each
    line on the device that intent lacks, and each in intent the device lacks,
    masked on the way out."""
    return _intent_check(ref, dev)[0]


def _intent_check(ref, dev: dict) -> tuple:
    """``(the Intent row, the comparison's result or {})``: the row, and the result the
    Since last capture row judges a capture by (C1819)."""
    from modules import redact
    from modules.nsot import manifest
    from modules.nsot import repo as R
    from modules.nsot.intent_match import explain, intent_match

    host = dev.get("hostname")
    try:
        _ident, entry = manifest.find_by_name(ref.repo_dir, host)
        golden = R.committed_golden_for(ref.repo_dir, entry) if entry else {}
    except Exception as exc:                     # noqa: BLE001
        return {"name": "Intent", "state": "unknown",
                "text": f"the committed saved config could not be read ({type(exc).__name__})"}, {}
    if not golden.get("text"):
        return {"name": "Intent", "state": "unknown",
                "text": "no committed saved config to compare with its intent"}, {}
    r = intent_match(ref.repo_dir, ref.name, host, golden["text"],
                     platform=(dev.get("platform") or "").strip())
    from modules.nsot.intent_match import first_boot, first_boot_words
    if r["state"] == "unknown" and first_boot(ref.repo_dir, host):
        # Its intent is onboarding's bootstrap (C1188): the next step, never the template's
        # exception (W4: `_common.j2` line 6 and the intent's 34 keys, as the row's words).
        # The comparison's own words wait one level down (C1213), masked as every line is.
        return {"name": "Intent", "state": "unknown", "text": first_boot_words(host),
                "details": redact.redact_text(r.get("why") or ""),
                "on_device": [], "in_intent": [], "commit": (golden.get("commit") or "")[:7]}, r
    on_device =[redact.redact_text(l[2:]) for l in r["lines"] if l.startswith("- ")]
    in_intent = [redact.redact_text(l[2:]) for l in r["lines"] if l.startswith("+ ")]
    # P2's rules (`differs`): each class's count and its few words, after the departure's own,
    # in the row's one text. The state stays the comparison's: a class explains a difference,
    # it never clears one. The text names up to three of the lines themselves (`explain`), so
    # it is masked on the way out as the lines beside it are.
    from modules.nsot import differs
    by_rule = differs.words(r.get("classes") or [], r.get("vtp_mode") or "")
    # Each line's own explanation beside it (C1832), aligned with its list.
    classes, mode = r.get("classes") or [], r.get("vtp_mode") or ""
    return {"name": "Intent", "state": {"match": "ok", "differs": "warn"}.get(r["state"], "unknown"),
            "text": redact.redact_text(explain(r) + (f". {by_rule}" if by_rule else "")),
            "on_device": on_device, "in_intent": in_intent,
            # From the lines unmasked, as the classes hold them; the words name no line.
            "on_device_why": [differs.line_words(l[2:], classes, mode, "+")
                              for l in r["lines"] if l.startswith("- ")],
            "in_intent_why": [differs.line_words(l[2:], classes, mode, "-")
                              for l in r["lines"] if l.startswith("+ ")],
            "commit": (golden.get("commit") or "")[:7]}, r


# ---------------------------------------------------------------- Monitoring

def grafana_client(list_name: str):
    """The Grafana of the network *list_name* (P.8 step 8): every live ask a page makes for
    that network goes to it, never to Default's. Default's is built as it was before lists
    had settings, so a single-network installation asks exactly what it did."""
    from modules.integrations.grafana import GrafanaIntegration
    from modules.list_settings import is_default

    return GrafanaIntegration() if is_default(list_name) else GrafanaIntegration(list_name=list_name)


def grafana_whose(list_name: str):
    """Whose Grafana the network *list_name* reads, for the page to say: its own name when it
    set Grafana itself, ``"Default"`` when it inherits Default's, None when it declared Grafana
    not applicable (P.8 section 5: a page names the network its reads used)."""
    from modules import integration_groups as IG

    gid = IG.group_id("grafana", list_name)
    if gid is None:
        return None
    return "Default" if gid == IG.DEFAULT_GROUP else list_name


def _not_configured(out: dict, list_name: str):
    """The network's Grafana is its own and names no Grafana at all (a standalone network, or
    one that chose its own and set nothing: NSOT_P8_DESIGN section 8). Said as that, with
    Settings as the action, never "not read yet", which would wait for ever on a reader that
    is never asked (`integration_groups.unconfigured`). None when Grafana is configured."""
    from modules import integration_groups as IG

    if not IG.unconfigured(("grafana",), list_name):
        return None
    out.update(state="not_configured", why=(
        f"Grafana is not configured for {list_name}: nothing is set for it there, and "
        f"{list_name} takes nothing from Default's"))
    return out


def _not_applicable(out: dict, list_name: str) -> dict:
    out.update(state="not_applicable", why=f"{list_name} declared Grafana not applicable in its "
                                           "settings, so it has no dashboards to draw")
    return out


def device_dashboard_settings(list_name: str) -> dict:
    """The device dashboard role of the network *list_name*: a device page passes its
    device's list (P.8 step 8; the operator, 2026-09-30: the roles are per network)."""
    from modules.list_settings import value

    return {"uid": (value(list_name, "grafana_device_dashboard_uid", "") or "").strip(),
            "variable": (value(list_name, "grafana_device_variable", "device") or "device").strip(),
            "value_from": value(list_name, "grafana_device_variable_value", "hostname")
            or "hostname"}


def variable_value(dev: dict, value_from: str) -> str:
    return dev.get("ip") if value_from == "address" else dev.get("hostname")


_LABEL_VALUES = re.compile(r"^\s*label_values\(\s*(?:(?P<sel>.+?)\s*,\s*)?(?P<label>[A-Za-z_][A-Za-z0-9_]*)\s*\)\s*$")

_VALUES_CACHE: dict = {}
VALUES_CACHE_SECONDS = 60


def device_variable_state(dashboard: dict, variable: str, value: str, values_fill: dict,
                          datasources: list, client=None, clock=time.time,
                          network: str = "") -> dict:
    """Does the dashboard's device variable list this device? Asked of
    Prometheus through Grafana's data-source proxy with the variable's own
    query, cached a minute. Five answers, each drawn in its own words:
    listed, none (the variable lists nothing at all, C232), not_listed,
    unparsed (a query this reads no further), could_not_ask. The cache is keyed by
    *network* too: two Grafanas may hold a data source of the same UID."""
    v = panels.variable_of(dashboard, variable)
    q = (v or {}).get("query") or ""
    m = _LABEL_VALUES.match(q)
    if not m:
        return {"state": "unparsed", "query": q}
    sel = panels.interpolate(m.group("sel") or "", values_fill)
    label = m.group("label")
    ds = panels.default_datasource(datasources, "prometheus")
    key = (network, ds.get("uid"), sel, label)
    hit = _VALUES_CACHE.get(key)
    if hit and clock() - hit[0] < VALUES_CACHE_SECONDS:
        values = hit[1]
    else:
        client = client or grafana_client(network)
        params = {"match[]": sel} if sel else {}
        got = client._get(f"api/datasources/proxy/uid/{ds.get('uid')}/api/v1/label/{label}/values", **params)
        if not got.get("ok"):
            return {"state": "could_not_ask", "query": q, "error": got.get("error")}
        values = (got["response"].json() or {}).get("data") or []
        _VALUES_CACHE[key] = (clock(), values)
    if not values:
        return {"state": "none", "query": q, "label": label, "selector": sel}
    if value not in values:
        return {"state": "not_listed", "query": q, "label": label, "count": len(values)}
    return {"state": "listed", "query": q, "label": label, "count": len(values)}


def streams_telemetry(ref, dev: dict) -> tuple:
    """``(True | False | None, why)``: does this device stream model-driven
    telemetry, decided from its COMMITTED configuration (a subscription),
    never from whether series exist right now: a router whose stream just
    stopped must show the failure, not hide its panels (the operator,
    2026-09-30). None when the configuration could not be read."""
    from modules import prometheus_targets as P
    from modules.monitoring_coverage import configured

    host = dev.get("hostname", "")
    try:
        text = P.read_golden(ref, host)
    except Exception as exc:                            # noqa: BLE001
        return None, f"{host}'s committed configuration could not be read ({type(exc).__name__})"
    if not text:
        return False, f"{host} has no committed configuration"
    if configured(text)["telemetry"]:
        return True, f"{host}'s configuration subscribes model-driven telemetry"
    return False, f"{host} doesn't stream model-driven telemetry (its configuration has no subscription)"


def _dashboard(value: dict, uid: str) -> tuple:
    """``(dashboard | None, live)``: from the stored list, or, on a miss, from Grafana's own
    answer for that UID as the grafana-dashboards reader holds it (`roles`: it asks Grafana
    about every dashboard a network's settings name that its listing lacks, rule 11, at once
    when a setting changes). *live* is ``{}`` when the stored list held it; else the held
    answer, ``{"state": "found" | "absent" | "unknown", "asked_at", "error"}``, or
    ``{"state": "unchecked"}`` when no answer for *uid* is held (a dashboard chosen only for
    the view, or a setting the reader has not read yet). C3166: a page asks Grafana nothing;
    rule 11 still holds, "gone" said only on Grafana's own answer."""
    stored = value.get("dashboards") or {}
    if uid in stored:
        return stored[uid], {}
    for r in value.get("roles") or ():
        if r.get("uid") == uid:
            live = {"state": r.get("state") or "unknown", "asked_at": r.get("asked_at"),
                    "error": r.get("error") or ""}
            if live["state"] == "found" and not r.get("dashboard"):
                # Held by the release before, which kept the state and not the model: not
                # drawable, and never "could not be asked" (expand, then contract).
                return None, {"state": "unchecked"}
            return (r.get("dashboard") if live["state"] == "found" else None), live
    return None, {"state": "unchecked"}


def _dashboard_refused(uid: str, live: dict) -> tuple:
    """A panel's answer when *uid*'s dashboard cannot be drawn, by the held answer."""
    if live.get("state") == "absent":
        return {"ok": False, "error": (f"Grafana answered (asked {live.get('asked_at')} by the "
                                       f"dashboards reader): no dashboard with UID {uid}")}, 404
    if live.get("state") == "unchecked":
        return {"ok": False, "error": (f"{uid} is not in the stored dashboard list, and no "
                                       "answer from Grafana for it is held")}, 503
    return {"ok": False, "error": (f"{uid} is not in the stored dashboard list, and Grafana "
                                   f"could not be asked about it: {live.get('error')}")}, 503


def monitoring(dev: dict, list_name: str, chosen_uid: str = "", range_text: str = "1h",
               client=None, streams: tuple = (None, ""), model: tuple = ("", ""),
               held: dict = None) -> dict:
    """Everything the Monitoring tab draws, or the state that replaces it:
    no dashboard set, the dashboards not read yet, the configured UID gone,
    no such variable, the variable listing nothing, or the panels. All of it is the
    network *list_name*'s: its role settings, its Grafana's stored read and its Grafana.

    *held*: the device's checks as the device-folds reader holds them (`held_checks`; the tab
    passes it, C3166: a load asks Grafana nothing), drawn with when they were read; a dashboard
    they hold nothing for draws every panel, saying the checks are not read yet. None asks
    them now (`performance_checks`, the reader's one code path)."""
    cfg = device_dashboard_settings(list_name)
    client = client or grafana_client(list_name)
    value, at, why = _cached("grafana-dashboards", list_name)
    out = {"settings": cfg, "network": list_name, "grafana_from": grafana_whose(list_name),
           "value_at": at, "range": range_text, "limit_words": panels.limit_words(panels.stores((value or {}).get("datasources") or [], list_name)), "offered": [], "state": "ok"}
    if out["grafana_from"] is None:
        return _not_applicable(out, list_name)
    if _not_configured(out, list_name):
        return out
    if value is None:
        out.update(state="not_read", why=why)
        return out
    dashboards, datasources = value.get("dashboards") or {}, value.get("datasources") or []
    out["offered"] = [{"uid": d["uid"], "title": d["title"]}
                      for d in panels.dashboards_with_variable(dashboards, cfg["variable"])]
    out["total_dashboards"] = len(dashboards)
    offered = {d["uid"] for d in out["offered"]}
    # The rest, each with why: a one-option selector reads as broken unless it
    # says the others exist and cannot show one device (the operator, 2026-09-30).
    out["not_offered"] = sorted(
        ({"uid": uid, "title": d.get("title") or uid,
          "why": (f"no variable named {cfg['variable']}; its variables: "
                  + (", ".join(v.get("name") or "?" for v in d.get("variables") or []) or "none"))}
         for uid, d in dashboards.items() if uid not in offered),
        key=lambda d: d["title"].lower())
    uid = chosen_uid or cfg["uid"]
    if not uid:
        out.update(state="not_set")
        return out
    dash, live = _dashboard(value, uid)
    if dash is None:
        # Said only on Grafana's own answer (rule 11), as the reader holds it: "gone" when it
        # answered 404, "not confirmed" when it could not be asked or no answer is held.
        out.update(state="uid_gone" if live.get("state") == "absent" else "uid_unconfirmed",
                   uid=uid, live=live)
        return out
    if live:
        out["live"] = live
    out.update(dashboard={"uid": uid, "title": dash["title"]}, is_default=(uid == cfg["uid"]))
    if not panels.variable_of(dash, cfg["variable"]):
        out.update(state="no_variable",
                   variables=[v.get("name") for v in dash.get("variables") or []])
        return out
    try:
        seconds = panels.parse_range(range_text)
        panels.check_range(seconds, "prometheus", panels.stores(datasources, list_name))
    except panels.RangeRefused as exc:
        out.update(state="range_refused", why=str(exc))
        return out
    device_value = variable_value(dev, cfg["value_from"])
    drawn, left_out = panels.split_device_panels(dash, cfg["variable"])
    if held is None:
        got = performance_checks(dev, list_name, dash, cfg, datasources, client=client,
                                 streams=streams, model=model)
    else:
        got = (held.get("parts") or {}).get(uid)
        if got is None:
            out["checks_unread"] = held.get("why") or (
                f"the device-folds reader holds no checks of {uid} for "
                f"{dev.get('hostname', '')} yet")
            got = {"variable_state": {}, "folds": [], "streams": [None, ""]}
    out["variable_state"] = got["variable_state"]
    streams = tuple(got.get("streams") or streams)
    if streams[0] is None and streams[1]:
        out["streams_unknown"] = streams[1]
    folds = got["folds"]
    if folds:
        out["folded"] = fold_summary(dev.get("hostname", ""), folds)
        if held is not None and held.get("at"):
            out["folded"]["checked_at"] = held["at"]
    out.update(device_value=device_value, drawn=[p for p in drawn if p.get("id") not in
                                                 {f["id"] for f in folds}],
               left_out=left_out,
               layout=panels.drawn_elsewhere(panels.layout(drawn, [f["id"] for f in folds]), uid,
                                             _grafana_url(list_name)),
               seconds=seconds, step=panels.step_for(seconds), range_words=panels.describe(seconds))
    # A panel a declared platform rule explains leads, when empty, with its reason (C429).
    for cell in out["layout"]:
        if cell.get("kind") == "panel" and panels.known_limit(cell["panel"], (model or ("",))[0]):
            cell["limit"] = True
    return out


def performance_checks(dev: dict, list_name: str, dash: dict, cfg: dict, datasources: list,
                       client=None, streams: tuple = (None, ""),
                       model: tuple = ("", "")) -> dict:
    """What the Performance tab asks Grafana about *dev* on the dashboard *dash*: whether its
    device variable lists the device (`device_variable_state`) and the panels that do not
    apply to it (`fold_panels`), with the streams answer they were judged by:
    ``{"variable_state", "folds", "streams"}``. Asked by the device-folds reader for every
    device (`fold_parts`), never on a tab's load (C3166)."""
    device_value = variable_value(dev, cfg["value_from"])
    fill = panels.variable_values(dash, cfg["variable"], device_value, datasources)
    drawn, _left_out = panels.split_device_panels(dash, cfg["variable"])
    return {"variable_state": device_variable_state(dash, cfg["variable"], device_value, fill,
                                                    datasources, client=client,
                                                    network=list_name),
            "folds": fold_panels(drawn, dev, dash, fill, datasources, streams=streams,
                                 model=model, client=client),
            "streams": list(streams)}


def fold_parts(ref, dev: dict, client=None) -> dict:
    """`performance_checks` for *dev* on every dashboard its network's Performance tab offers
    (a dashboard with the device variable, from the grafana-dashboards reader's stored list):
    ``{uid: checks}``, empty when the network draws no Performance panels (Grafana not
    applicable or not configured, the dashboards not read yet). The device-folds reader's
    read of one device (modules/readers/device_folds.py)."""
    list_name = ref.name
    if grafana_whose(list_name) is None or _not_configured({}, list_name):
        return {}
    value, _at, _why = _cached("grafana-dashboards", list_name)
    if value is None:
        return {}
    cfg = device_dashboard_settings(list_name)
    dashboards, datasources = value.get("dashboards") or {}, value.get("datasources") or []
    offered = panels.dashboards_with_variable(dashboards, cfg["variable"])
    if not offered:
        return {}
    client = client or grafana_client(list_name)
    streams = streams_telemetry(ref, dev)
    hw = hardware(ref, dev)
    model = (hw.get("model") or "", hw.get("model_from") or "")
    return {d["uid"]: performance_checks(dev, list_name, dashboards[d["uid"]], cfg,
                                         datasources, client=client, streams=streams,
                                         model=model)
            for d in offered if d["uid"] in dashboards}


def held_checks(ref, dev: dict) -> dict:
    """*dev*'s `fold_parts` as the device-folds reader last stored them, never asked here
    (C3166: a Performance tab's load asks Grafana nothing): ``{"parts", "at", "why"}``,
    *parts* None when nothing is held for it yet, *why* saying which (the reader has not read
    the network or the device, its store is unreadable, its read of the device failed with
    nothing kept); a held value whose newest read failed keeps it, *why* naming the failure."""
    from modules import reader_job
    from modules.nsot import listref
    from modules.readers import device_folds as reader

    got = reader_job.read_cached(reader.NAME)
    stored = got.get("doc") or {}
    value = (stored.get("last_good") or {}).get("value") or {}
    attempt = stored.get("last_attempt") or {}
    failed = (f"the device-folds reader's newest read failed: "
              f"{attempt.get('error') or 'no reason given'}" if attempt.get("ok") is False
              else "")
    try:
        net = listref.keyed(value.get("networks") or {}, ref.name) or {}
    except listref.UnknownList as exc:
        return {"parts": None, "at": "", "why": str(exc)}
    entry = (net.get("devices") or {}).get(reader.key(dev.get("hostname"))) or {}
    if not isinstance(entry.get("parts"), dict):
        why = (got.get("why") if got.get("state") == "unreadable" else "") or (
            entry.get("error") or net.get("error") or failed
            or f"the device-folds reader has not read {dev.get('hostname')} yet")
        return {"parts": None, "at": "", "why": why}
    return {"parts": entry["parts"], "at": entry.get("at", ""),
            "why": entry.get("error") or net.get("error") or failed}


def fold_panels(drawn: list, dev: dict, dash: dict, fill: dict, datasources: list,
                streams: tuple = (None, ""), model: tuple = ("", ""), client=None) -> list:
    """The panels that do NOT APPLY to this device, each with why (the
    operator, 2026-09-30: one rule for "nothing to show here"). Three
    reasons, each declared, never inferred from an empty answer:

    - no source: a panel reading only telemetry, on a device whose COMMITTED
      configuration has no subscription (`streams_telemetry`);
    - not collected on this platform: a measured rule (`panels.PLATFORM_FOLDS`)
      matching the device's model (`model_of`: its golden, else its sysDescr), CHECKED by
      asking whether the panel's selectors match a series for the device in the last hour
      (C412): one that does is drawn, the rule wrong for it;
    - withheld: the panel's own guard holds its value back, decided by asking
      Grafana for both halves now (`panels.withheld`).

    A panel that SHOULD show data and does not never folds: a router whose
    stream stopped, an unknown model, a guard whose value is itself missing,
    or a Grafana that could not be asked. Each stays in place with its own
    words. The explanation is the panel's own sentence (its noValue),
    unchanged: it moves out of the grid, it is not rewritten."""
    host = dev.get("hostname", "")
    model_name, model_from = (model or ("", ""))[:2]
    out = []

    def fold(p, short, kind, basis, words=None, hover=None):
        # ONE visible sentence per item, its provenance on hover (C425, the operator,
        # 2026-10-04: "Up for" showed its raw PromQL; a telemetry entry gave two reasons).
        detail = p.get("no_value") or short
        out.append({"id": p.get("id"), "title": p.get("title") or "", "short": short,
                    "kind": kind, "detail": detail, "basis": basis,
                    "words": words or detail, "hover": hover or basis})

    default_ds = panels.default_datasource(datasources, "prometheus")

    def asker():
        # The device's network's Grafana, passed by `monitoring` (P.8 step 8); never a
        # default built here, which would be Default's for a device of any network.
        return client

    for p in drawn:
        if streams[0] is False and panels.telemetry_only(p):
            # The configuration's reason is the one sentence; the dashboard's, about a stream
            # that stopped, is not this device's case and goes on hover.
            reason = str(streams[1] or "it does not stream").strip()
            fold(p, "not streamed", "no_source", streams[1],
                 words=reason + ("" if reason.endswith(".") else "."),
                 hover=("The dashboard says: " + p["no_value"]) if p.get("no_value") else "")
            continue
        rule = panels.platform_fold(p, model_name)
        if rule is not None:
            # A declared fold is CHECKED, never trusted (C412): if the panel's own selectors
            # match a series for this device in the last hour, the rule is wrong for it and the
            # panel draws. Not asked is said in the fold's basis.
            try:
                got = asker().query(panels.series_request(p, dash, fill, default_ds))
                found = (panels.has_data(got.get("body") or {}, "S") if got.get("ok")
                         else None)
            except Exception as exc:                    # noqa: BLE001
                log.info("device page: %s's fold for %s could not be checked (%s)",
                         p.get("title"), host, type(exc).__name__)
                found = None
            if found:
                log.warning("device page: %s folds %s for %s (%s), and its selectors match a "
                            "series: the panel is drawn", rule.short, p.get("title"), host,
                            model_name)
                continue
            checked = (f"; no series matched {' or '.join(panels.selectors_of(p, fill))} in "
                       "the last hour" if found is False else
                       "; whether a series matches could not be asked now")
            fold(p, rule.short, "platform",
                 f"{host}'s model is {model_name} ({model_from}); {rule.basis}{checked}")
    guarded = [p for p in drawn if p.get("id") not in {f["id"] for f in out}
               and panels.guard_of(p)]
    if guarded:
        client = asker()
        for p in guarded:
            try:
                got = client.query(panels.guard_request(p, dash, fill, default_ds))
            except Exception as exc:                    # noqa: BLE001
                log.info("device page: %s's guard for %s could not be asked (%s)",
                         p.get("title"), host, type(exc).__name__)
                continue
            if got.get("ok") and panels.withheld(got.get("body") or {}):
                g = panels.guard_of(p)
                # The condition with this device's values filled (C425: `$device` showed).
                fold(p, g["short"], "withheld",
                     f"its own condition ({panels.interpolate(g['cond'], fill)}) does not hold "
                     f"for {host} now, while its value does: the dashboard withholds it by "
                     "design")
    where = {p.get("id"): ((p.get("gridPos") or {}).get("y") or 0, (p.get("gridPos") or {}).get("x") or 0)
             for p in drawn}
    return sorted(out, key=lambda f: where.get(f["id"], (0, 0)))


def fold_summary(host: str, folds: list) -> dict:
    """ONE line above the panels: the count and each reason with its panels,
    in the dashboard's order; the full explanations one level down."""
    groups = []
    for f in folds:
        g = next((g for g in groups if g["short"] == f["short"]), None)
        if g is None:
            groups.append({"short": f["short"], "titles": [f["title"]]})
        else:
            g["titles"].append(f["title"])
    parts = [series(g["titles"]) + f" ({g['short']})"
             for g in groups]
    n = len(folds)
    return {"count": n, "panels": folds, "groups": groups,
            "titles": [f["title"] for f in folds],
            "line": f"{n} panel{'' if n == 1 else 's'} hidden for {host}: " + ", ".join(parts)}


def panel_data(dev: dict, list_name: str, uid: str, panel_id: int, range_text: str,
               client=None, streams: tuple = (None, "")) -> tuple:
    """(payload, http status) for one panel, drawn by the browser. Only a panel
    the dashboard holds AND that selects the device; the query is the
    dashboard's, never the browser's, asked of the device's network's Grafana."""
    cfg = device_dashboard_settings(list_name)
    client = client or grafana_client(list_name)
    value, _at, why = _cached("grafana-dashboards", list_name)
    if value is None:
        return {"ok": False, "error": f"the dashboards are not read yet: {why}"}, 503
    dash, live = _dashboard(value, uid)
    if dash is None:
        return _dashboard_refused(uid, live)
    drawn, _ = panels.split_device_panels(dash, cfg["variable"])
    panel = next((p for p in drawn if p.get("id") == panel_id), None)
    if panel is None:
        return {"ok": False, "error": f"panel {panel_id} is not a device panel of {uid}"}, 404
    if panel.get("type") not in panels.NATIVE_TYPES:
        return {"ok": False, "error": (f"panel {panel_id} is a {panel.get('type')} panel: Grafana "
                                       "draws it, this page does not")}, 400
    try:
        seconds = panels.parse_range(range_text)
        fill = panels.variable_values(dash, cfg["variable"], variable_value(dev, cfg["value_from"]),
                                      value.get("datasources") or [])
        default_ds = panels.default_datasource(value.get("datasources") or [], "prometheus")
        st = panels.stores(value.get("datasources") or [], list_name)
        body = panels.build_request(panel, dash, fill, seconds, default_ds, st)
    except panels.RangeRefused as exc:
        return {"ok": False, "error": str(exc)}, 400
    got = client.query(body)
    if not got.get("ok"):
        return {"ok": False, "error": f"Grafana: {got.get('error')}"}, 502
    errors = panels.answer_errors(got["body"])
    payload = panels.render_payload(panel, got["body"], seconds)
    payload["store"] = panels.store_words(seconds, panel, dash, fill, default_ds, st)
    payload["errors"] = errors
    # What was asked, so an empty panel says what matched nothing, the panel's own sentence on
    # hover (C412).
    payload["asked"] = panels.selectors_of(panel, fill)
    if payload.get("implausible") and panels.reads_uptime(panel):
        # A reading outside its range from sysUpTime is a restart: say when.
        try:
            probe = panels.build_request(panels.restart_panel(panel, cfg["variable"]), dash, fill,
                                         max(seconds, 7200), default_ds, st)
            back = client.query(probe)
            at = panels.last_restart(back["body"]) if back.get("ok") else None
        except Exception as exc:                      # noqa: BLE001
            log.info("panel %s: the restart time could not be read: %s", panel_id, exc)
            at = None
        if at:
            # The instant (C3290): the panel's route says it in the viewer's zone
            # (`routes.v2.times_text`), as the script draws the words as they come.
            payload["implausible"]["words"] = f"Restarted about {_iso(at)}: measuring"
            payload["implausible"]["restarted_at"] = _iso(at)
    payload["read_at"] = _iso(time.time())
    # A STOPPED STREAM STAYS VISIBLE AND RED: a telemetry-only panel with
    # nothing to draw, on a device whose configuration subscribes, is the
    # failure itself, never a neutral "no data".
    empty = (payload.get("value") is None if "value" in payload
             else not (payload.get("series") or payload.get("rows")))
    if streams[0] is True and panels.telemetry_only(panel) and empty:
        payload["no_value"] = (f"No stream: {streams[1]}, and nothing arrived for this panel in "
                               "the last 5 minutes")
        payload["no_value_kind"] = "danger"
    return payload, 200


# ---------------------------------------------------------------------------
# The Monitoring page: the FLEET dashboard (NSOT_GUI_BRIEF 14.2; the operator,
# 2026-10-01: Monitoring opens on the fleet Grafana dashboard, with the
# selector, and Coverage is a tab beside it). The same stored models, the same
# panel logic and the same renderer as the device page, with no device: every
# panel of the chosen dashboard is drawn, its variables at their own values.
# ---------------------------------------------------------------------------

def _grafana_url(list_name: str) -> str:
    """The network's Grafana address, for a link a person opens (reachable from the LAN
    only)."""
    from modules.list_settings import value
    return (value(list_name, "grafana_url", "") or "").strip()


def fleet_dashboard_uid(list_name: str) -> str:
    from modules.list_settings import value
    return (value(list_name, "grafana_fleet_dashboard_uid", "") or "").strip()


def _fleet_panels(dash: dict) -> list:
    return [p for p in dash.get("panels") or [] if p.get("type") != "row"]


def fleet_monitoring(list_name: str, chosen_uid: str = "", range_text: str = "1h",
                     client=None) -> dict:
    """Everything the Monitoring page draws for the network *list_name*, or the state that
    replaces it: the dashboards not read yet, no fleet dashboard set, the UID gone, a range
    refused, or the panels. The selector lists EVERY dashboard that network's Grafana holds;
    choosing one changes the view, never the setting."""
    default = fleet_dashboard_uid(list_name)
    client = client or grafana_client(list_name)
    value, at, why = _cached("grafana-dashboards", list_name)
    out = {"default": default, "network": list_name, "grafana_url": _grafana_url(list_name),
           "grafana_from": grafana_whose(list_name),
           "value_at": at, "range": range_text, "limit_words": panels.limit_words(panels.stores((value or {}).get("datasources") or [], list_name)), "offered": [], "state": "ok"}
    if out["grafana_from"] is None:
        return _not_applicable(out, list_name)
    if _not_configured(out, list_name):
        return out
    if value is None:
        out.update(state="not_read", why=why)
        return out
    dashboards, datasources = value.get("dashboards") or {}, value.get("datasources") or []
    out["offered"] = sorted(({"uid": uid, "title": d.get("title") or uid}
                             for uid, d in dashboards.items()), key=lambda d: d["title"].lower())
    uid = chosen_uid or default
    if not uid:
        out.update(state="not_set")
        return out
    dash, live = _dashboard(value, uid)
    if dash is None:
        out.update(state="uid_gone" if live.get("state") == "absent" else "uid_unconfirmed",
                   uid=uid, live=live)
        return out
    if live:
        out["live"] = live
    out.update(dashboard={"uid": uid, "title": dash["title"]}, is_default=(uid == default))
    try:
        seconds = panels.parse_range(range_text)
        panels.check_range(seconds, "prometheus", panels.stores(datasources, list_name))
    except panels.RangeRefused as exc:
        out.update(state="range_refused", why=str(exc))
        return out
    drawn = _fleet_panels(dash)
    out.update(drawn=drawn, layout=panels.drawn_elsewhere(panels.layout(drawn), uid,
                                                          _grafana_url(list_name)),
               seconds=seconds,
               step=panels.step_for(seconds), range_words=panels.describe(seconds),
               variables={k: v for k, v in panels.variable_values(dash, "", "", datasources).items()})
    return out


def fleet_panel_data(list_name: str, uid: str, panel_id: int, range_text: str,
                     client=None) -> tuple:
    """(payload, http status) for one panel of a fleet dashboard of the network
    *list_name*. Only a panel the dashboard holds; the query is the dashboard's, with its
    variables at their own values, never anything the browser sends."""
    client = client or grafana_client(list_name)
    value, _at, why = _cached("grafana-dashboards", list_name)
    if value is None:
        return {"ok": False, "error": f"the dashboards are not read yet: {why}"}, 503
    dash, live = _dashboard(value, uid)
    if dash is None:
        return _dashboard_refused(uid, live)
    panel = next((p for p in _fleet_panels(dash) if p.get("id") == panel_id), None)
    if panel is None:
        return {"ok": False, "error": f"{uid} holds no panel {panel_id}"}, 404
    if panel.get("type") not in panels.NATIVE_TYPES:
        return {"ok": False, "error": (f"panel {panel_id} is a {panel.get('type')} panel: Grafana "
                                       "draws it, this page does not")}, 400
    datasources = value.get("datasources") or []
    try:
        seconds = panels.parse_range(range_text)
        st = panels.stores(datasources, list_name)
        panels.check_range(seconds, "prometheus", st)
        fill = panels.variable_values(dash, "", "", datasources)
        body = panels.build_request(panel, dash, fill, seconds,
                                    panels.default_datasource(datasources, "prometheus"), st)
    except panels.RangeRefused as exc:
        return {"ok": False, "error": str(exc)}, 400
    got = client.query(body)
    if not got.get("ok"):
        return {"ok": False, "error": f"Grafana: {got.get('error')}"}, 502
    payload = panels.render_payload(panel, got["body"], seconds)
    payload["store"] = panels.store_words(seconds, panel, dash, fill,
                                          panels.default_datasource(datasources, "prometheus"), st)
    payload["errors"] = panels.answer_errors(got["body"])
    payload["read_at"] = _iso(time.time())
    return payload, 200


# ---------------------------------------------------------------------------
# The History tab (NSOT_GUI_BRIEF 3.3, step 4): ONE timeline of what was done
# to this device and its record, from the records the app keeps: its golden
# commits (captures, deploys, restores, rotations, onboarding: each names its
# workflow in `Source:`), its intent commits, and the deploy and restore
# receipts. A record that cannot be read is said, never a shorter timeline.
# ---------------------------------------------------------------------------

#: How many rows the tab draws at once, the History page's 50 (15.14 part B: "the timeline
#: loads 50 rows", for both); Load more reads the next as many.
HISTORY_LIMIT = 50


def history(ref, dev: dict, limit: int = None, kinds=None, before=None) -> dict:
    """The History tab: THE timeline (`history_sources.timeline`, C369) filtered to this
    device, all time, newest first: the History page's reader, the same rows. Each event is
    ``{"at", "kind", "what", "devices", "who", "detail", "sha", "outcome", "marks",
    "record"}``; a store that cannot be read is said, never a shorter timeline. *kinds*:
    `history_sources.KIND_FILTERS` keys, kept by the reader before its newest-*limit* cut;
    *before*: the page's place (`history_sources.parse_cursor`, `parse_day`), Load more's.

    C3166: the device's sources as the timeline index holds them (`history_index.held`, the
    tab's own view), the same timeline given them as its first reads, so the page is the one
    read now; *held_at* and *held_why* say when they were read and why the newest read
    failed. Before the index holds the device (its first ask), the stores are read now."""
    from modules import history_index, history_sources

    device = dev.get("hostname", "")
    idx = history_index.held(ref, device=device) if device else None
    h = history_sources.rows_only(history_sources.timeline(
        ref, device=device, kinds=kinds, limit=limit or HISTORY_LIMIT, before=before,
        held=idx["reads"] if idx else None))
    return dict(h, held_at=idx["at"], held_why=idx["why"]) if idx else h


# ---------------------------------------------------------------------------
# The Intent tab (NSOT_GUI_BRIEF 3.3, step 4), READ-ONLY for now: what this
# device is supposed to look like, as COMMITTED (read from git at HEAD, never
# the working tree, C104), its last intent commit, and what the network's
# monitoring profile adds on top or the device excludes. Editing stays on
# today's page until the redesign carries the editor and its form mode.
# ---------------------------------------------------------------------------

def intent_view(ref, dev: dict) -> dict:
    """``{"state", "text", "commit", "note", "bootstrap", "normalise", "profile", "layers"}``.
    *layers* is `intent_layers.provenance` (FC3), masked. *state*
    is ``committed``, ``never_committed`` or ``unreadable`` (said, never an
    empty document); *normalise*, whether the committed document is hand-formatted (C1693)."""
    from modules.nsot import hostvars
    from modules.nsot import profile as _p
    from modules.nsot.platform import platform_for_device
    from modules.redact import redact_text

    host = dev.get("hostname", "")
    out = {"state": "", "text": "", "commit": {}, "note": "", "bootstrap": False,
           "normalise": False, "layers": {"layers": [], "rows": [], "own": [], "error": ""},
           "profile": {"committed": False, "applies": [], "excluded": {}, "error": ""}}
    try:
        text, state = hostvars.committed_at_head(ref.repo_dir, host)
    except Exception as exc:                          # noqa: BLE001
        out.update(state="unreadable", note=f"its committed intent could not be read: {exc}")
        return out
    if text is None:
        gap = hostvars.intent_gap_note(ref.repo_dir, host)
        out.update(state="never_committed", note=str(gap.get("note", "")).replace("**", ""))
        return out
    # Committed intent names secret REFERENCES, never values; masked on the
    # way out all the same, as every config text is.
    out.update(state="committed", text=redact_text(text))
    # Normalise the formatting… (C1693, board H-N): offered only for a document that does not
    # round-trip, which feature 7 and bulk intent cannot patch. One document, read above.
    from modules.nsot.intent_normalise import offered
    out["normalise"] = offered(text)
    change = hostvars.intent_change(ref.repo_dir, host)
    out["commit"] = {"sha": change.get("sha", ""), "subject": change.get("subject", ""),
                     # When, for the tab's sentence (Stage 5 step 6: "Intent last changed 2 min
                     # ago by extraction").
                     "at": change.get("date", "")}
    try:
        doc = hostvars.read_committed(ref.repo_dir, host) or {}
        out["bootstrap"] = bool(hostvars.is_bootstrap_only(doc))
        prof = _p.read_for(ref.name, ref.repo_dir)["doc"]              # inherited (K11)
        out["profile"]["committed"] = bool(prof)
        if prof:
            out["profile"]["applies"] = sorted(_p.sections_for(
                prof, platform_for_device(dev) or "", dev.get("role", ""), doc))
        out["profile"]["excluded"] = _p.excluded(doc)
    except Exception as exc:                          # noqa: BLE001
        out["profile"]["error"] = f"{type(exc).__name__}: {exc}"
    # Where each value comes from (board FC3): the committed layers this device takes, the
    # values they supply and the device's own that override one; the inventory is read only
    # when the network has a layer. Masked on the way out as the document is.
    from modules.nsot import intent_layers
    try:
        doc = hostvars.read_committed(ref.repo_dir, host) or {}
        lay = intent_layers.provenance(ref.repo_dir, lambda: _p._row_of(ref.name, host), doc)
    except Exception as exc:                          # noqa: BLE001
        lay = {"layers": [], "rows": [], "own": [], "error": f"{type(exc).__name__}: {exc}"}
    for r in lay["rows"]:
        r["value"] = redact_text(r["value"])
        if r["over"]:
            r["over"]["value"] = redact_text(r["over"]["value"])
    out["layers"] = lay
    return out
