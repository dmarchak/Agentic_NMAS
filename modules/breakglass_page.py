"""Source of truth > Credentials, its first piece: the emergency access backup (board 7, signed off
2026-10-03; NSOT_GUI_BRIEF 3.6's Credentials page).

The record is fleet-wide (every device's credential in a list, and the application key), so its
home is Credentials, and every way in opens it here: the rotation's result, Needs attention's
break-glass row, and today's Settings button.

**No per-device work per request** (the enterprise-scale rule): whether the record holds the
credentials in use is JOB HEALTH's judgement (`breakglass.currency`, every 5 minutes, which
decrypts each credential once per read), read here from its stored rows; the export log and the
browser's verdicts are one file read each. An export made after job health's last read is said
as such: it held the credentials in use when it was made, and the next read judges it.
"""

import logging
import math
import os
import time

log = logging.getLogger(__name__)


def _iso(epoch) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(epoch))) if epoch else ""


def record(list_name: str, cached=None, exports=None, intact=None) -> dict:
    """``{"list", "state", "words", "stale", "last", "checked_at", "errors"}``. *state*:
    ``current``, ``stale`` (devices the record cannot recover), ``not_intact`` (the last
    download did not arrive intact), ``never`` (no export logged), ``unjudged`` (job health has
    not judged it yet), ``unreadable``."""
    import modules.breakglass as bg
    from modules import reader_job
    from modules.config import DATA_DIR

    exports = bg.last_exports(DATA_DIR) if exports is None else exports
    intact = bg.intact_verdicts(DATA_DIR) if intact is None else intact
    cached = reader_job.read_cached("job-health") if cached is None else cached
    errors = []
    for name, got in (("the export log", exports), ("the download verdicts", intact)):
        if got.get("state") == "unreadable":
            errors.append(f"{name} could not be read ({got.get('error')})")
    last = (exports.get("by_list") or {}).get(list_name)
    verdict = (intact.get("by_sha") or {}).get((last or {}).get("sha256") or "") if last else None
    out = {"list": list_name, "stale": [], "errors": errors, "checked_at": "",
           "last": None, "intact": None if not verdict else bool(verdict.get("ok"))}
    if last:
        out["last"] = {"at": _iso(last.get("at")), "actor": last.get("actor", ""),
                       "via": last.get("via", ""), "sha256": last.get("sha256", ""),
                       "key_fingerprint": last.get("key_fingerprint", ""),
                       "devices": len(last.get("devices") or {})}
    if errors and not last:
        out.update(state="unreadable", words="The export log could not be read: whether a "
                                              "record exists is unknown")
        return out
    if not last:
        out.update(state="never", words=f"No export of {list_name}'s record is logged on this "
                                        "host, so nothing says whether one holds the "
                                        "credentials in use")
        return out
    if out["intact"] is False:
        out.update(state="not_intact", words="The last download did not arrive intact: delete "
                                             "the file you saved and export again")
        return out
    good = ((cached or {}).get("doc") or {}).get("last_good") or {}
    jobs = ((good.get("value") or {}).get("health") or {}).get("jobs") or []
    checked = good.get("value_at") or ""
    out["checked_at"] = checked
    mine = [j for j in jobs if j.get("unit") == f"breakglass:{list_name}"
            or str(j.get("unit", "")).startswith(f"breakglass:{list_name}/")]
    exported_after = (not checked) or float(last.get("at") or 0) > _epoch(checked)
    if exported_after:
        out.update(state="current", words=(
            f"Exported {_iso(last.get('at'))}, holding the credentials in use then; job health "
            "judges it again on its next read"))
        if not checked:
            out["state"] = "unjudged"
            out["words"] = ("Job health has not judged the record yet (it reads every 5 "
                            "minutes); the last export held the credentials in use when made")
        return out
    # Behind (C2032, inside its deadline) cannot recover them either: the same words, with
    # the deadline job health set.
    stale = [j for j in mine if j.get("state") in ("breakglass_stale", "breakglass_behind")]
    if stale:
        out["stale"] = sorted({d for j in stale for d in (j.get("devices") or [j.get("device", "")])})
        by = next((j.get("deadline") for j in stale
                   if j.get("state") == "breakglass_behind" and j.get("deadline")), "")
        out.update(state="stale", words=(
            f"The record cannot recover {', '.join(out['stale'])}: rotated since it was "
            f"exported ({_iso(last.get('at'))})" + (f"; export it again by {by}" if by else "")))
        return out
    if any(j.get("state") == "ok" for j in mine):
        out.update(state="current", words=f"Every device's credential in use is in the record "
                                          f"exported {_iso(last.get('at'))}")
        return out
    out.update(state="unjudged", words="Job health has no judgement of this record yet")
    return out


def _epoch(iso: str) -> float:
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def due_words(days, due_at) -> dict:
    """The drill's one answer, for the heading and the line below alike (C386: they said
    "due in 85 days" and "Due just now", a relative age drawn of a future time).
    ``{"short": "due in 85 days", "full": "due in 85 days, on 2026-12-27"}``."""
    if days is None or due_at is None:
        return {"short": "", "full": ""}
    on = time.strftime("%Y-%m-%d", time.gmtime(due_at))
    if days < 0:
        n = math.ceil(-days)
        short = f"overdue by {n} day{'' if n == 1 else 's'}"
        return {"short": short, "full": f"{short}, since {on}"}
    n = int(days)
    short = "due today" if n == 0 else f"due in {n} day{'' if n == 1 else 's'}"
    return {"short": short, "full": f"{short}, on {on}"}


def kept_name(row) -> dict:
    """What the host knows of the newest export's file (C387): the name it was GIVEN when
    downloaded (recorded since 2026-10-03), or where this host wrote it; never what it is called
    where it is kept now, which the host never sees. ``{"name", "how"}``."""
    if not row:
        return {"name": "", "how": ""}
    if row.get("filename"):
        return {"name": row["filename"], "how": "downloaded"}
    if row.get("via") != "browser" and row.get("path"):
        return {"name": os.path.basename(row["path"]), "how": "written"}
    return {"name": "", "how": "unrecorded"}


def drill(list_name: str, now: float = None, exports=None, drills=None) -> dict:
    """The offline drill's card (board 7, D): ``{"state", "days", "due_at", "due",
    "last", "newest", "errors"}``. Two file reads, no credential."""
    import modules.breakglass as bg
    from modules.config import DATA_DIR

    now = time.time() if now is None else now
    exports = bg.all_exports(DATA_DIR) if exports is None else exports
    drills = bg.drills(DATA_DIR) if drills is None else drills
    errors = [f"{n} could not be read ({g.get('error')})" for n, g in
              (("the export log", exports), ("the drill log", drills))
              if g.get("state") == "unreadable"]
    due = bg.drill_due(list_name, exports.get("rows") or [], drills.get("rows") or [], now)
    mine = [r for r in exports.get("rows") or [] if r.get("list") == list_name]
    newest = max(mine, key=lambda r: r.get("at", 0)) if mine else None
    last = due["last"]
    return {"state": due["state"], "days": None if due["days"] is None else int(due["days"]),
            "due_at": _iso(due["due_at"]) if due["due_at"] else "", "errors": errors,
            "due": due_words(due["days"], due["due_at"]),
            "newest": (dict(kept_name(newest), at=_iso(newest.get("at", 0))) if newest else None),
            "last": ({"at": _iso(last["at"]), "actor": last.get("actor", ""),
                      "created": last.get("created", ""), "devices": last.get("devices"),
                      "sha256": last.get("sha256", "")} if last else None)}
