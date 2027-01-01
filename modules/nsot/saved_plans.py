"""Saved command plans: self-heal scripts (C3696) and reusable actions (the operator, 2026-11-15,
"clumsy processes become tools"; Gate 1b). Each is a command plan (`command_plan`: data, never
code) saved from a VERIFIED run of one, with its parameters left open, run by the same runner
(`command_plan_run.run`) and held by the same rule for raw lines (`command_policy`), with no AI
call and no code of its own.

**A self-heal script** (``kind: script``, one network's): the plan, and the problem's R4 match
(`problem.MATCH_FIELDS`: condition, cause, port role, cause cleared; never an alert's name or a
raw line, `match_refusal`), and how each of its parameters is filled from the classified problem
(``fills``: each parameter named by a field of `problem.FIELDS`). It starts in Dry run: when an
incident's problem matches (`fire_matching`), Mercury fills the parameters and previews the plan
(asking no device) and records what it would run, in the script's track record. A person with
self-healing rights promotes it (`promote`, binding the plan's digest); then, when it fires, it
runs through the runner as the promotion's authority (`authority_refusal`), its run Mercury's
on the promoter's standing approval, never the AI's.

**A reusable action** (``kind: action``, the network's it was saved on, shared with every
network only when an admin chooses, off by default: 4816fadb, C3849): a named, parameterised entry
("Bounce interface" with device and interface) the catalog lists beside the built-in command
plans (`heal.catalog.entries`, a `PlanStep` each), so it is a plan step by registration and an
entry the AI may propose. Only an admin saves one.

**A saved fix is one object, both at once** (C3849, the operator, 2026-11-16: "one object, not
two"): ``kind: fix``, its network's, optionally ``shared`` with every network: the plan (its
own template copy), optionally a problem match with its fills (then it is offered on every
matching incident, `fix_offers`, and, promoted to Auto, runs by itself there, `fire_matching`),
and always a parameterised action: listed in the catalog for its network and, shared, for
every network (`actions`), runnable by any engineer, proposable by the AI. One verified run
saves one fix: a save of a run already saved answers the fix saved from it (`save_fix`).

**Expand, then contract:** the entries saved before fixes were one object (``script`` and
``action``) are kept as they were written and never rewritten in place; every read presents
each entry as a fix (`as_fix`): an old script is its network's, not shared, matched, and kept
out of the catalog as before (its run's twin action, when one was saved, is the catalog's); an
old action is the network it was saved on's, not shared, with no match (the operator,
2026-11-16: sharing is an option, off by default). New saves write the fix's shape only.

**Who** (`identity.right_refusal`, the one chokepoint): running a fix, any engineer
(``run_plan``); saving or promoting a fix with a match (matched or automatic), the
self-healing right; saving a fix with no match (manual only), the admin right; the AI proposes
and never approves or saves (`identity.ai_acting_refusal`). The store is the installation's
(`STORE`), locked and replaced atomically.
"""

import contextlib
import json
import logging
import os
import re
import threading
import time
from modules import words as W
from modules import filestore

log = logging.getLogger(__name__)

STORE = "saved_plans.json"
#: The saved reusable actions as one family of the AI's tools (tests/ai_tool_homes.py): their
#: keys are people's, so they are declared together.
FAMILY = "saved action"
#: The stored kinds: a fix (C3849, every new save), and the two read as fixes (`as_fix`).
KINDS = ("script", "action", "fix")
FIX = "fix"
MODES = ("dry_run", "auto")
#: A matched fix's mode while it is Manual only (`how_of`): never fired, offered to a person.
MANUAL = "manual"
#: How a fix runs (`how_of`): by a person only; offered on matching incidents; and, promoted,
#: by itself on them as well.
HOWS = ("manual", "matched", "automatic")
#: How many fires a script's track record keeps, newest last.
TRACK_KEPT = 50
_SLUG = re.compile(r"[^a-z0-9]+")


class Refused(ValueError):
    """Nothing was saved or run; the words say why."""


def _path() -> str:
    from modules import config

    return os.path.join(config.DATA_DIR, STORE)


def _iso(epoch: float = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if epoch is None
                                                           else epoch))


def stamp() -> tuple:
    """The store's identity now: its path, inode, size and modification time to the
    nanosecond; raises `OSError` when there is none. Every read compares it, so nothing read
    is kept past a change, in any process (a write replaces the file: a new inode)."""
    st = os.stat(_path())
    return (_path(), st.st_ino, st.st_size, st.st_mtime_ns)


def read() -> dict:
    """The store, ``{"plans": {key: entry}}``; ``{"plans": {}}`` when absent; a store that
    cannot be read is ``{"plans": {}, "unreadable": why}`` (nothing saved is then offered)."""
    path = _path()
    try:
        mtime = stamp()
    except OSError:
        return {"plans": {}}
    if _READ.get("mtime") == mtime and _READ.get("path") == path:
        return _ruled(json.loads(_READ["text"]))
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        got = json.loads(text)
    except (OSError, ValueError) as exc:
        return {"plans": {}, "unreadable": type(exc).__name__}
    if not (isinstance(got, dict) and isinstance(got.get("plans"), dict)):
        return {"plans": {}, "unreadable": "not a store"}
    _READ.update(mtime=mtime, path=path, text=text)
    # C4311: a stored fix the rule refuses as Automatic reads Manual only, at once (`_ruled`).
    return _ruled(got)


#: The store as last read, by its file's modification time (a read per question otherwise).
_READ = {}


def _update(change):
    from modules.filestore import PathLock, read_json_for_write, write_atomic

    path = _path()
    filestore.make_dirs(os.path.dirname(path))
    with PathLock(path):
        doc = read_json_for_write(path, empty={"plans": {}})
        doc.setdefault("plans", {})
        # C4311: the conversion kept and recorded, under the lock, by every write; and kept
        # BEFORE the change runs (C4387's review: a change refused because of it, an Edit… opened
        # on the version before the collapse, or Set Manual only on a fix it already held, threw
        # the collapse away with it, so every such press was refused again).
        was = json.dumps(doc, sort_keys=True)
        _ruled(doc, record=True)
        if json.dumps(doc, sort_keys=True) != was:
            write_atomic(path, json.dumps(doc, indent=1))
        out = change(doc)
        # A save carrying a repeated check (an older run's record) is collapsed in its own write.
        for e in doc["plans"].values():
            _without_repeats(e)
        # In the order written: a template's parameters keep their own order (as a person
        # reads them, and as its steps take them).
        write_atomic(path, json.dumps(doc, indent=1))
    return out


_CACHE = {"mtime": None, "templates": {}}


def templates() -> dict:
    """Every saved plan's template, by key (`command_plan.Template`), parsed again when the
    store changed; one that no longer parses is left out, logged."""
    from modules.nsot import command_plan as CP

    try:
        mtime = stamp()
    except OSError:
        return _draft_templates()
    if _CACHE["mtime"] != mtime:
        out = {}
        for key, e in (read().get("plans") or {}).items():
            try:
                out[key] = CP.parse(e.get("template"))
            except CP.Refused as exc:
                log.error("saved plans: %s no longer parses: %s", key, exc)
        _CACHE.update(mtime=mtime, templates=out)
    return dict(_CACHE["templates"], **_draft_templates())


#: A fix's editor previewing its draft (`previewing`): this thread's drafts, by key.
_DRAFTS = threading.local()
#: The key a New fix's draft previews under (`fix_editor.build`), never a saved fix's
#: (`key_refusal`).
DRAFT_KEY = "fix-draft-preview"


def _draft_templates() -> dict:
    return dict(getattr(_DRAFTS, "templates", None) or {})


@contextlib.contextmanager
def previewing(key: str, template):
    """While inside, *key* names *template* (a parsed `command_plan.Template`, a draft New
    fix… or Edit… previews) in THIS thread's `templates`, so the runner's own preview
    (`command_plan.preview`, asking no device) previews exactly the draft that Save would
    store. Never written; no other thread, process or run sees it, and it ends with the
    block."""
    before = _draft_templates()
    _DRAFTS.templates = dict(before, **{key: template})
    try:
        yield
    finally:
        _DRAFTS.templates = before


def how_of(e: dict) -> str:
    """How the fix *e* runs (`HOWS`): ``manual`` with no match, or with one held Manual only
    (mode ``manual``: a fix written on the Fixes page until its first verified run, or an
    Automatic one whose commands, checks or verify changed until its new version has one; the
    operator, 2026-11-16: offered on a matching incident, never run by itself); ``automatic``
    with one, promoted (Auto); else ``matched`` (Dry run: offered, recorded when it fires)."""
    if not e.get("match") or e.get("mode") == MANUAL:
        return "manual"
    return "automatic" if e.get("mode") == "auto" else "matched"


def as_fix(e: dict) -> dict:
    """The stored entry *e* read as a fix (a copy; the store is never rewritten in place):
    ``kind`` ``fix``, ``saved_as`` the kind it was written as, ``network``, ``shared``,
    ``catalog`` (whether it is an action of the catalog), ``match``, ``fills``, ``words`` and
    ``how`` (`how_of`). An old ``script`` is its network's, not shared, and stays out of the
    catalog as before; an old ``action`` is not shared (sharing is an option, off by default:
    the operator, 2026-11-16) with no match, its network the one it was saved on."""
    kind = e.get("kind") or ""
    out = dict(e, saved_as=kind, kind=FIX, match=dict(e.get("match") or {}),
               fills=dict(e.get("fills") or {}), track=list(e.get("track") or []),
               words=str((e.get("template") or {}).get("words") or ""))
    if kind == "script":
        out.update(network=str(e.get("network") or ""), shared=False, catalog=False)
    elif kind == "action":
        # The network it was saved on, not shared (the operator, 2026-11-16: "a saved fix
        # belongs to the network it was saved on, with sharing to all networks as an option,
        # off by default"): an old action was saved with no sharing choice.
        out.update(network=str((e.get("from_run") or {}).get("network") or ""), shared=False,
                   catalog=True, match={}, fills={}, mode="")
    else:
        out.update(network=str(e.get("network") or ""), shared=bool(e.get("shared")),
                   catalog=True)
    # Edit… changes a fix's description in place (its own ``words``, never its template's,
    # whose digest a promotion binds), and versions its template (`versions`).
    out["words"] = str(e.get("words") or out["words"])
    out["version"] = versions(e)[-1]["version"]
    out["how"] = how_of(out)
    return out


# ── Versions (the operator, 2026-11-16: "changing commands, checks or verify creates a new
# version (old versions kept, each run names its version)") ─────────────────────────────────

def versions(e: dict) -> list:
    """Every version of the stored fix *e*, oldest first: ``[{"version", "digest", "at", "by",
    "why", "template"}]``, the last the template it runs now. An entry saved before versions
    existed (expand, then contract) is version 1, its template the one it holds, from its
    save."""
    from modules.nsot import command_plan as CP

    kept = [dict(v) for v in e.get("versions") or [] if isinstance(v, dict)]
    if kept:
        return kept
    try:
        digest = CP.parse(e.get("template")).digest
    except CP.Refused:
        digest = ""
    return [{"version": 1, "digest": digest, "at": str(e.get("saved_at") or ""),
             "by": str(e.get("saved_by") or ""), "why": "saved",
             "template": e.get("template")}]


def version_at(e: dict, at: str) -> int:
    """The version of *e* that ran at the instant *at* (an ISO instant): the newest saved at
    or before it. Sound because a run binds its plan's hash, which binds its template's
    digest (`command_plan.BINDS`): a run previewed on one version and applied after the next
    was saved is refused, so a run that ran, ran the version current when it started."""
    got = 1
    for v in versions(e):
        # Strictly before: a run in the second a version was saved began on the one before
        # (a person's press needs a preview of the new version first).
        if str(v.get("at") or "") < str(at or ""):
            got = int(v.get("version") or 1)
    return got


#: The newest run records read for a version's verified run: a bound, said when reached.
VERIFIED_READ = 200


def run_verified(rec) -> bool:
    """THE one reading of "a verified run" (saving a fix from a run, `_verified_run`; a
    version's verified run, `verified_run`): a command plan's run that SENT its program and
    passed its own verify, its state ``done`` and its outcome ``done``. A run that sent
    nothing is never one, though the runner records it ``done`` (`command_plan_run.
    RECORD_STATE`: ``not_needed``, its precondition saying there was nothing to do), nor a
    refused, rolled-back, unverified or re-tripped one (the review, 2026-11-16, F1)."""
    return (isinstance(rec, dict) and rec.get("kind") == "command_plan"
            and rec.get("state") == "done" and rec.get("outcome") == "done")


def verified_run(network: str, e: dict) -> dict:
    """The newest run of *e*'s current version that sent and verified (`run_verified`),
    ``{"id", "at"}``, or ``{}``: a run record of its key started after the second the version
    was saved (`version_at`) and, for a fix held Manual only by an edit (``held_manual``, F4),
    after that edit; version 1 of a fix saved from a verified run, never edited since, counts
    that run when its record still reads verified. A read of the newest `VERIFIED_READ` run
    records."""
    from modules import config
    from modules.nsot import privileged

    vs = versions(e)
    cur = vs[-1]
    src = e.get("from_run") or {}
    held = e.get("held_manual") or {}
    if cur["version"] == 1 and src.get("run") and not held:
        try:
            rec = privileged.get(network, src["run"])
        except (OSError, ValueError):
            rec = None
        return {"id": src["run"], "at": src.get("at") or ""} if run_verified(rec) else {}
    since = max(str(cur.get("at") or ""), str(held.get("at") or ""))
    try:
        got = privileged.runs(network, limit=VERIFIED_READ,
                              data_dir=config.list_data_path(network)).get("runs") or []
    except (OSError, ValueError) as exc:
        log.error("saved plans: %s's run records could not be read: %s", network, exc)
        got = []
    for r in got:
        if (r.get("key") == e.get("key") and run_verified(r)
                and str(r.get("at") or "") > since):
            return {"id": r.get("id") or "", "at": r.get("at") or ""}
    return {}


def _is_matched(e: dict) -> bool:
    """Whether the stored entry *e* is one that fires on a match: an old script, or a fix
    saved with a match (`how_of`)."""
    return e.get("kind") == "script" or (e.get("kind") == FIX and bool(e.get("match")))


def _borrowed(f: dict) -> dict:
    """The shared fix *f* as another network than its own holds it (C3849): a person's, or a step
    of a plan a person approves, never by itself there whatever its mode is at home (`scripts`
    fires a network's own alone), with none of its home's track or holds. ``borrowed`` names
    its home, the one place it is changed."""
    out = dict(f, borrowed=f["network"], how="manual", mode=MANUAL, track=[])
    for k in ("held_manual", "manual_by_rule", "promoted_by", "promoted_at", "risk_accepted"):
        out.pop(k, None)
    return out


def fixes(network: str = None, *, deleted: bool = False) -> dict:
    """Every saved fix, by key, each read as a fix (`as_fix`); with *network*, those it may use:
    its own and the ones shared with it (`_borrowed`). A deleted fix (`retire`) is left out
    unless *deleted* (its page and the Fixes list's Deleted filter read it: its record, origin
    and runs stay)."""
    every = {k: as_fix(e) for k, e in (read().get("plans") or {}).items()
             if isinstance(e, dict) and e.get("kind") in KINDS
             and (deleted or not e.get("retired"))}
    if network is None:
        return every
    return {k: f if f["network"] == network else _borrowed(f) for k, f in every.items()
            if f["network"] == network or f["shared"]}


def actions(network: str = None) -> dict:
    """The saved fixes the catalog lists (each a parameterised action, `as_fix`'s
    ``catalog``), by key: every one, or *network*'s own and the shared ones; never a deleted
    one (`fixes`): the AI cannot propose it and the catalog's check refuses it."""
    return {k: f for k, f in fixes(network).items() if f["catalog"]}


def scripts(network: str) -> dict:
    """*network*'s own fixes with a match (an old script or a fix saved with one), by key, each
    read as a fix: those offered on its matching incidents and fired on them; never a deleted
    one (`fixes`), so it is never fired, matched, offered, batched or retried."""
    return {k: f for k, f in fixes().items() if f["match"] and f["network"] == network}


def automatic_by() -> dict:
    """``{actor: count}``: the fixes set Automatic on every network, by the person whose
    promotion each stands on (`authority_refusal` asks whether they still hold the self-healing
    right at every fire); a deleted one is none. Raises `Refused` when the store cannot be
    read, never read as none."""
    got = read()
    if got.get("unreadable"):
        raise Refused(f"the saved fixes could not be read ({got['unreadable']})")
    out = {}
    for e in got["plans"].values():
        if (isinstance(e, dict) and not e.get("retired") and _is_matched(e)
                and e.get("mode") == "auto" and not _not_a_person(e.get("promoted_by"))):
            out[e["promoted_by"]] = out.get(e["promoted_by"], 0) + 1
    return out


# ── Delete… and Restore… (the operator, 2026-11-16: kept, never removed) ───────────────────

#: Each deletion and restore kept on the entry, newest last (``retirements``).
RETIRE_ACTIONS = ("deleted", "restored")


def change_right(e: dict) -> str:
    """The right that changing the stored fix *e* takes, as saving it did (`save_fix`): the
    self-healing right for a fix with a match (an old script, or a fix saved with one), the
    admin right for one with none."""
    return "self_healing" if _is_matched(e) else "admin"


def _retire_refusal(e, key: str, network: str, reason: str, who: dict) -> str:
    from modules import identity
    from modules.nsot import authorisation

    if not isinstance(e, dict) or e.get("kind") not in KINDS:
        return f"{key} is no saved fix"
    if as_fix(e)["network"] != network:
        return f"{key} is a saved fix of {as_fix(e)['network'] or 'no network'}, not of {network}"
    never = identity.ai_acting_refusal("delete or restore a saved fix")
    if never:
        return never
    why = identity.right_refusal(change_right(e), **who)
    if why:
        return why
    words = " ".join(str(reason or "").split())
    if len(words.split()) < authorisation.MIN_WORDS or len(words) < authorisation.MIN_CHARS:
        return (f"a reason is at least {authorisation.MIN_WORDS} words and "
                f"{authorisation.MIN_CHARS} characters, and {words or 'none'!r} is not")
    return ""


def retire(key: str, *, network: str, reason: str, actor: str, actor_verified: str,
           person: bool, restore: bool = False) -> dict:
    """Delete (or, *restore*, bring back) the saved fix *key* of *network*, as a verified
    person holding the right that changing it takes (`change_right`), with *reason*: written
    under the store's lock, never removing the entry (expand, then contract): ``retired``
    ``{"by", "at", "reason"}`` set (or cleared), and the action appended to its
    ``retirements``, which History draws (`history_sources.saved_fixes`). A deleted fix is out
    of `fixes`, `scripts` and `actions`, so nothing offers, fires or proposes it; its record,
    origin and runs stay. Raises `Refused`, nothing written. The fix (`as_fix`)."""
    who = dict(actor=actor, actor_verified=actor_verified, person=person)
    words = " ".join(str(reason or "").split())[:500]

    def change(doc):
        e = doc["plans"].get(key)
        why = _retire_refusal(e, key, network, words, who)
        if why:
            raise Refused(why)
        if restore and not e.get("retired"):
            raise Refused(f"{e.get('name') or key} is not deleted: nothing to restore")
        if not restore and e.get("retired"):
            raise Refused(f"{e.get('name') or key} is deleted already, by "
                          f"{(e['retired'] or {}).get('by') or 'a person not recorded'}")
        row = {"action": RETIRE_ACTIONS[1 if restore else 0], "by": actor, "at": _iso(),
               "reason": words, "verified": who["actor_verified"]}
        e["retirements"] = list(e.get("retirements") or []) + [row]
        if restore:
            e.pop("retired", None)
        else:
            e["retired"] = {k: row[k] for k in ("by", "at", "reason")}
        return as_fix(e)
    got = _update(change)
    # The catalog's entries and plan steps follow at once in this process.
    from modules import plan_engine
    plan_engine.refresh_saved_kinds()
    return got


# ── The match: R4's fields only ─────────────────────────────────────────────────────────────

def match_refusal(match) -> str:
    """Why *match* is not a self-heal script's match (``""`` when it is): an object of the
    classified problem's match fields only (`problem.MATCH_FIELDS`), its condition one of
    `problem.CONDITIONS`, ``cleared`` one of `problem.CLEARED`, every value text. A field
    outside the schema (an alert's name, a raw line) is refused by name."""
    from modules import problem as P

    if not isinstance(match, dict) or not match:
        return "a match is an object of the problem's fields " + ", ".join(P.MATCH_FIELDS)
    outside = sorted(set(match) - set(P.MATCH_FIELDS))
    if outside:
        return (f"a match names only the classified problem's fields "
                f"({', '.join(P.MATCH_FIELDS)}), and it names {', '.join(outside)}: a saved "
                "script never matches an alert's name or a raw line")
    if not all(isinstance(v, str) for v in match.values()):
        return "each field of a match is text"
    if match.get("condition") not in P.MATCHABLE:
        return (f"a match names the problem's condition, one of Mercury's confirmed ones, and "
                f"{match.get('condition')!r} is none")
    if "cleared" in match and match["cleared"] not in P.CLEARED:
        return f"a match's cleared is one of {', '.join(c for c in P.CLEARED if c)}"
    return ""


def matches(match: dict, problem) -> bool:
    """Whether *problem* (a `problem.Problem` or its dict) holds every field of *match*."""
    got = problem.as_dict() if hasattr(problem, "as_dict") else dict(problem or {})
    return bool(match) and all(str(got.get(k) or "") == v for k, v in match.items())


def fill_of(name: str, spec) -> tuple:
    """``(field, mapping)``: where parameter *name*'s value comes from in the classified
    problem. *spec* is a field of `problem.FIELDS` (its value as it is), or a mapping from the
    problem's values to the plan's words, ``{"from": field, "map": {value: word}}`` or, from
    the field of the parameter's own name, the map alone (``cause: {BPDU guard: bpduguard}``)."""
    if isinstance(spec, str):
        return spec, None
    if isinstance(spec, dict) and set(spec) == {"from", "map"}:
        return spec["from"], spec["map"]
    return name, spec


def fills_refusal(template, fills) -> str:
    """Why *fills* does not fill every parameter of *template* from the problem's fields
    (``""`` when it does): each parameter's fill (`fill_of`) from a field of `problem.FIELDS`,
    the device's from ``device``; a choice parameter's through a map naming one of its choices
    for each problem value it takes (the problem's words are never the plan's by chance)."""
    from modules import problem as P

    names = list(template.parameters)
    if not isinstance(fills, dict) or set(fills) != set(names):
        return f"a script fills exactly its plan's parameters ({', '.join(names)})"
    for name, spec in fills.items():
        field, mapping = fill_of(name, spec)
        if field not in P.FIELDS:
            return (f"each parameter is filled from a field of the classified problem "
                    f"({', '.join(P.FIELDS)}), and {name}'s {field!r} is not one")
        kind = template.parameters[name]
        if kind.get("type") == "choice":
            of = list(kind.get("of") or [])
            if (not isinstance(mapping, dict) or not mapping
                    or not all(isinstance(k, str) and v in of for k, v in mapping.items())):
                return (f"{name} is one of {', '.join(of)}: it is filled through a map from "
                        f"the problem's {field} to those words, each named")
        elif mapping is not None and not (isinstance(mapping, dict) and all(
                isinstance(k, str) and isinstance(v, str) for k, v in mapping.items())):
            return f"{name}'s map is from the problem's words to the plan's, each text"
    if fill_of("device", fills["device"]) != ("device", None):
        return "the device parameter is filled from the problem's device"
    return ""


def fill(entry: dict, problem) -> dict:
    """The plan's values from *problem* (`fills`): each parameter its field's value, through
    its map when it has one, validated by the runner's own preview, never trusted here. A value
    a map does not name raises `Refused`, naming the parameter, the value and the map's."""
    got = problem.as_dict() if hasattr(problem, "as_dict") else dict(problem or {})
    out = {}
    for name, spec in (entry.get("fills") or {}).items():
        field, mapping = fill_of(name, spec)
        value = str(got.get(field) or "")
        if mapping is not None:
            if value not in mapping:
                raise Refused(f"{name}: the problem's {field} is {value!r}, which this script's "
                              f"map does not name ({', '.join(map(repr, mapping))}); nothing "
                              "is filled or run")
            value = mapping[value]
        out[name] = value
    return out


def incident_problems(network: str, *, closed: bool = False) -> list:
    """THE one reading of *network*'s incidents as problems: ``[(record, problem)]``, oldest
    first, each classified as its page classifies it (`problem.classify`); its open ones, and
    with *closed* its closed ones too (New fix…'s example and counts, `fix_editor`). A read."""
    from modules import problem as P
    from modules.heal import incidents

    out = []
    for rec in (incidents.read(network).get("incidents") or []):
        if not isinstance(rec, dict) or (rec.get("state") == "closed" and not closed):
            continue
        out.append((rec, P.classify({"incident": rec, "entry": {}})))
    return out


def _incidents_problems(network: str) -> list:
    """``[(incident id, problem)]`` for *network*'s open incidents (`incident_problems`)."""
    return [(str(rec.get("id") or ""), prob) for rec, prob in incident_problems(network)]


def match_preview(network: str, match: dict) -> dict:
    """What *match* would match now on *network*: ``{"ok", "refused", "matched": [{"incident",
    "problem"}], "read"}``, the open incidents read and those whose classified problem holds
    the match. A read."""
    why = match_refusal(match)
    if why:
        return {"ok": False, "refused": why, "matched": [], "read": 0}
    got = _incidents_problems(network)
    return {"ok": True, "refused": "", "read": len(got),
            "matched": [{"incident": i, "problem": p.as_dict()} for i, p in got
                        if matches(match, p)]}


# ── Saving, from a verified run ─────────────────────────────────────────────────────────────

def _verified_run(network: str, run_id: str) -> dict:
    """The command-plan run *run_id* of *network*, refused unless its own verify passed."""
    from modules.nsot import privileged

    try:
        rec = privileged.get(network, run_id)
    except (ValueError, OSError):
        rec = None
    if not isinstance(rec, dict) or rec.get("kind") != "command_plan":
        raise Refused(f"{run_id} is no command plan's run of {network}")
    if not run_verified(rec):
        raise Refused(f"{run_id} did not send its program and pass its own verify "
                      f"(state {rec.get('state') or 'none'}, outcome "
                      f"{rec.get('outcome') or 'none'}): only a verified fix is saved")
    return rec


def _key(kind: str, name: str) -> str:
    slug = _SLUG.sub("-", (name or "").lower()).strip("-")[:40]
    if not slug:
        raise Refused("a saved plan is named in words")
    return f"{kind}-{slug}"


def key_refusal(name: str) -> str:
    """Why a fix named *name* cannot be saved by that name, or ``""``: its key would be the one
    a New fix's draft previews under (`DRAFT_KEY`), so its preview and the saved fix would be
    two plans under one key (the review, 2026-11-16, F6)."""
    slug = _SLUG.sub("-", (name or "").lower()).strip("-")[:40]
    if slug and f"{FIX}-{slug}" == DRAFT_KEY:
        return (f"a fix cannot be named {name!r}: that name is the one Mercury previews every "
                "new fix under; choose another name")
    return ""


def _template_doc(template, key: str, name: str, words: str) -> dict:
    """The fix's plan from *template*, the one read whose digest Save checked (the independent
    review of 16dccdf0: a second read could store a later version), as *key* named *name*."""
    from modules.nsot import command_plan as CP

    doc = dict(template.doc, key=key, title=name)
    if words:
        doc["words"] = words
    CP.parse(doc)
    return doc


def _saved_from_run(e: dict, network: str, run_id: str) -> bool:
    """Whether the stored entry *e* was saved from *network*'s run *run_id* (`as_fix`'s
    network: an old action's is the one its run was on)."""
    return ((e.get("from_run") or {}).get("run") == run_id
            and as_fix(e)["network"] == network)


def _store(entry: dict) -> dict:
    """*entry*, a new fix, stored under the store's lock, and read back as a fix (`as_fix`,
    ``already`` False); or, when its run is saved already (in any kind), the fix saved from it
    (`_again`): one verified run, one fix."""
    from modules.nsot import command_plan as CP

    network, run_id = entry["network"], (entry.get("from_run") or {}).get("run")

    def change(doc):
        # A fix written on the Fixes page (`new_fix`) was saved from no run: none answers it.
        for old in doc["plans"].values() if run_id else ():
            if isinstance(old, dict) and _saved_from_run(old, network, run_id):
                if old.get("retired"):
                    # A deleted fix is never answered as "already saved" nor changed in place
                    # (the review, 2026-11-16): it is said, with the way back.
                    raise Refused(f"this run was saved as {old.get('name') or old.get('key')}, "
                                  "which is deleted; Restore… on its page brings it back")
                return _again(old, entry)
        if entry["key"] in doc["plans"]:
            held = as_fix(doc["plans"][entry["key"]] or {})
            if held["network"] not in ("", network) and not held["shared"]:
                # Another network's own fix (keys are one namespace): the name is taken, and
                # that network's fix is neither named nor said to exist (C4056).
                raise Refused(f"the name {entry['name']} is taken; choose another name")
            if (doc["plans"][entry["key"]] or {}).get("retired"):
                raise Refused(f"a fix named {entry['name']} is saved already and deleted; "
                              "Restore… on its page brings it back, or choose another name")
            raise Refused(f"a plan {entry['key']} is saved already")
        if entry["key"] in CP.builtin():
            raise Refused(f"{entry['key']} is the key of a plan that ships with Mercury")
        doc["plans"][entry["key"]] = entry
        return dict(as_fix(entry), already=False, changed=False)
    return _update(change)


def _again(old: dict, entry: dict) -> dict:
    """A save of a run already saved as *old* (inside `_store`'s lock): *old* as a fix,
    ``already``; but a manual fix of the fix's own shape that a save with a match (*entry*'s)
    finds takes that match, its fills and its mode (``changed``; the self-healing right that
    save asked). An old entry is never rewritten (expand, then contract)."""
    from modules.nsot import command_plan as CP

    if not (entry["match"] and old.get("kind") == FIX and not old.get("match")):
        return dict(as_fix(old), already=True, changed=False)
    if len(versions(old)) > 1 or old.get("held_manual"):
        # The run verified version 1; the fix runs another version now (or was edited since),
        # which no run of it has verified: a match is never given to it here, Automatic or not
        # (the review, 2026-11-16, F2). Its Edit… gives a match, Manual only.
        raise Refused(f"{old.get('name') or old.get('key')} is saved from this run already and "
                      f"has changed since (version {versions(old)[-1]['version']} now): its "
                      "match is added with Edit… on its page, Manual only until that version "
                      "has a verified run")
    # The fills are written onto OLD's template, so they are checked against it (the review,
    # 2026-11-16: a built-in plan changed between the two saves could name other parameters,
    # leaving an Automatic fix that every fire refuses and no incident offers).
    why = fills_refusal(CP.parse(old["template"]), entry["fills"])
    if why:
        raise Refused(f"{old.get('key')} is saved already, and this save's fills do not fit "
                      f"its plan: {why}")
    old.update(match=entry["match"], fills=entry["fills"], mode=entry["mode"],
               changed_by=entry["saved_by"], changed_at=_iso())
    if entry["mode"] == "auto":
        old.update(promoted_by=entry["promoted_by"], promoted_at=_iso(),
                   digest=CP.parse(old["template"]).digest)
    return dict(as_fix(old), already=False, changed=True)


def after_fix_hold(network: str, rec: dict, incident: str = "") -> str:
    """Why the verified run *rec* is not saved as Automatic now (C3107): a problem that opened
    on its device or a neighbour after it ran is still open, or that could not be read
    (`heal.after_fix.hold_words`); ``""`` when nothing holds it. *incident* is the one it fixed,
    else the one its record names. A read."""
    from modules.heal import after_fix
    from modules.nsot import run_links

    return after_fix.hold_words(after_fix.of_run(
        network, rec, incident=incident or run_links.named(rec)[0]))


def last_run_hold(network: str, e: dict) -> str:
    """`after_fix_hold` of the newest run the saved fix *e* made by itself that verified: an
    Automatic fix that may have just made a problem is not run by itself again while that
    problem is open. ``""`` for a fix that has made none, or whose run's record is gone. A
    read."""
    from modules.config import list_data_path
    from modules.nsot import privileged

    row = next((r for r in reversed(e.get("track") or []) if r.get("sent") and r.get("ok")
                and r.get("run")), None)
    try:
        rec = (privileged.get(network, row["run"], data_dir=list_data_path(network))
               if row else None)
    except ValueError:              # not a run id's shape: no record can be kept under it
        rec = None
    return after_fix_hold(network, rec, row.get("incident") or "") if rec else ""


def save_fix(network: str, *, run_id: str, name: str, actor: str, actor_verified: str,
             person: bool, match: dict = None, fills: dict = None, words: str = "",
             shared: bool = False, dry_run: bool = False, incident: str = "") -> dict:
    """Save the verified run *run_id* of *network* as one fix (C3849): its plan with its
    parameters open, named *name* and said in *words*, its network's (*shared*: every
    network's catalog lists it too), an action of the catalog from now (`actions`). With
    *match* (`match_refusal`) and *fills* (`fills_refusal`) it is also offered on every
    matching incident and saved in Auto, promoted by the person saving it: saving a verified
    fix is the approval (the operator, 2026-11-15); *dry_run* keeps it in Dry run until
    promoted, and the network's self-healing mode still governs whether it acts (`mode_now`).
    Needs the self-healing right with a match, the admin right without. A run already saved
    answers its fix (`_store`). *incident*, the incident whose card saved it, is kept on its
    ``from_run`` (its page's "Saved from", C3849 piece 3; an entry saved before has none, and
    its page finds the incident its run fixed). The fix (`as_fix`), with ``already`` and
    ``changed``. Raises `Refused`, nothing saved."""
    from modules import identity
    from modules.nsot import command_plan as CP

    match = dict(match or {})
    why = identity.right_refusal("self_healing" if match else "admin", actor=actor,
                                 actor_verified=actor_verified, person=person)
    if why:
        raise Refused(why)
    if match and not dry_run and _not_a_person(actor):
        # C4366 (the review's L3): a Save that would make a fix Automatic names a person, or
        # every fire of it would be refused while it read Automatic.
        raise Refused(f"Refused: {actor or 'nobody'} is no person, and a fix is made Automatic "
                      "only by a person's press; nothing was saved")
    if match:
        why = match_refusal(match)
        if why:
            raise Refused(why)
    rec = _verified_run(network, run_id)
    if match and not dry_run:
        # C3107: its verify asked only whether its own problem was gone; a problem that opened
        # beside it since, still open, keeps it from running by itself.
        why = after_fix_hold(network, rec, incident)
        if why:
            raise Refused(f"{why}: it is not made Automatic on this run. Save it as a Dry run "
                          "(under Customize…), or once that is settled; nothing was saved")
    # The plan saved is the one the run verified (the correctness review's G3-H2, 2026-11-18):
    # a plan changed since (an edited fix's new version, a built-in plan a deploy changed) is
    # no verified fix. A record from before runs kept their digest names none, and is saved as
    # before.
    plan = CP.template_of(rec.get("key"))
    ran, now = rec.get("template_digest") or "", plan.digest
    if ran and ran != now:
        raise Refused(f"{rec.get('key')} has changed since this run verified it (it ran "
                      f"{ran}, the plan is {now} now): its lines are not the ones verified; "
                      "run the plan again and save that run")
    key = _key(FIX, name)
    doc = _template_doc(plan, key, name, words)
    t = CP.parse(doc)
    if match:
        why = fills_refusal(t, fills)
        if why:
            raise Refused(why)
    e = {"key": key, "kind": FIX, "network": network, "shared": bool(shared),
         "name": name[:120], "template": doc, "match": match,
         "fills": dict(fills) if match else {}, "saved_by": actor, "saved_at": _iso(),
         "from_run": {"network": network, "run": run_id, "plan": rec.get("key"),
                      "at": rec.get("at"), "by": rec.get("actor"),
                      **({"incident": str(incident)[:64]} if incident else {})}, "track": []}
    if match:
        e["mode"] = "dry_run"
        if not dry_run and automatic_risk(e):
            # C4306, C4366: a match that is not access ports has a risk a person accepts in
            # its own press (`promote`'s *accepted*), so Save saves it Manual only, said on the
            # card before the press (`runs_on`'s *manual*). A save of a run already saved
            # (`_again`) takes this entry's mode, so it never raises such a fix to Automatic
            # either.
            e["mode"] = MANUAL
        elif not dry_run:
            # As `promote` binds it: the person, when, and the plan's digest.
            e.update(mode="auto", promoted_by=actor, promoted_at=_iso(), digest=t.digest)
    got = _store(e)
    # Registered at once in this process: the catalog's entry and the plan step.
    from modules import plan_engine
    plan_engine.refresh_saved_kinds()
    return got


def save_script(network: str, *, run_id: str, name: str, match: dict, fills: dict,
                actor: str, actor_verified: str, person: bool, dry_run: bool = False,
                shared: bool = False, incident: str = "") -> dict:
    """The card's Save (`routes/saved_plans_v2.save_script`): the verified run saved as one fix
    with *match* and *fills* (`save_fix`), in Auto unless *dry_run*. Needs the self-healing
    right. Raises `Refused`, nothing saved."""
    return save_fix(network, run_id=run_id, name=name, match=match, fills=fills,
                    dry_run=dry_run, shared=shared, actor=actor,
                    actor_verified=actor_verified, person=person, incident=incident)


#: The port roles whose fix a person's Save makes Automatic with no risk to accept (the
#: operator's ruling of 2026-11-29, C4366, replacing 2026-11-28's access-only allowlist, C4312:
#: "Any port fix is eligible for automated code (not just access) as long as its human approved
#: first. That is risk assumed by a person. It should never be implemented automatically
#: without human approval."). A fix for any other port (trunk, routed, any port, a role Mercury
#: does not recognise) is made Automatic only by a person's own Set Automatic… (Make this fix
#: automatic? on an incident's card), accepting the risk its confirm states (`automatic_risk`).
ROLES_WITHOUT_RISK = ("access",)


#: The problem conditions on one port (C4320): a fix matched on one is a port fix whatever its
#: plan takes (`acts_on_a_port`).
PORT_CONDITIONS = ("err_disabled", "port_stuck", "port_flapping", "interface_shut", "link_down")


def acts_on_a_port(e: dict) -> bool:
    """Whether the saved fix *e* is a port fix: THE one definition (C4366). The union, the safe
    direction (refusing by resemblance is safe): its plan takes an interface-typed parameter
    (the type `command_plan` holds to committed intent, the test `port_actions` makes of a fix
    a chosen port runs; the review's M2), OR its match is on a port condition
    (`PORT_CONDITIONS`), so nothing the 2026-11-28 or the first 2026-11-29 reading held a port
    fix stops being one. PURE."""
    if ((e or {}).get("match") or {}).get("condition") in PORT_CONDITIONS:
        return True
    params = ((e or {}).get("template") or {}).get("parameters") or {}
    return isinstance(params, dict) and any(
        isinstance(s, dict) and s.get("type") == "interface" for s in params.values())


def port_scope(e: dict) -> str:
    """Which ports the saved fix *e* runs on, in words, when it acts on a port
    (`acts_on_a_port`): its interface's role where its match names the problem's ("access
    ports", "trunk ports"), else "any port"; ``""`` for a fix acting on no port. The one wording
    of it (`automatic_risk`, `runs_on`, the incident card's rows, `fix_page._scope`). PURE."""
    if not acts_on_a_port(e):
        return ""
    role = str(((e or {}).get("match") or {}).get("port_role") or "")
    return f"{role} ports" if role else "any port"


#: Why acting on an uplink by itself is a risk, by the problem's condition; `_UPLINK_WHY`
#: for any other.
UPLINK_WHY = {
    "err_disabled": "an err-disable on an uplink is a loop or a rogue switch",
    "port_flapping": "a flapping uplink is a failing link or a loop, and bouncing it cuts "
                     "what lies beyond it",
    "port_stuck": "a stuck uplink may be a fault at its far end that a bounce does not cure",
    "interface_shut": "an uplink may have been shut on purpose",
    "link_down": "a downed uplink may be a cut cable or its far end down",
}
_UPLINK_WHY = "a fault seen on an uplink may lie beyond the port"


def restart_risk(e: dict) -> str:
    """What was measured of a line of the saved fix *e* that can restart the device
    (`command_policy.restart_risk`, C3905), or ``""``. PURE."""
    from modules.nsot import command_policy

    steps = ((e or {}).get("template") or {}).get("steps") or []
    return command_policy.restart_risk(
        [c for s in steps if isinstance(s, dict) for c in s.get("commands") or []])


#: A restart among what a risk covers (`risk_scope`).
RESTARTS = "a plan that can restart the device"


def risk_scope(e: dict) -> str:
    """What the risk of *e* (`automatic_risk`) covers, in a few words: the ports it runs on
    ("trunk ports") when they are not access ports alone, and that it can restart the device.
    What an acceptance is bound to (``risk_accepted``'s ``scope``) and what each sentence about
    it names; ``""`` when there is no risk. PURE."""
    scope, role = port_scope(e), str(((e or {}).get("match") or {}).get("port_role") or "")
    parts = [scope] if scope and role not in ROLES_WITHOUT_RISK else []
    if restart_risk(e):
        parts.append(RESTARTS)
    return " and ".join(parts)


def risk_said(scope: str, runs: str = "runs by itself on") -> str:
    """An accepted risk's *scope* (`risk_scope`) as a clause: "it runs by itself on trunk
    ports", "it can restart the device", or both. PURE."""
    parts = [p for p in str(scope or "").split(" and ") if p]
    ports = [p for p in parts if p != RESTARTS]
    said = [f"it {runs} {' and '.join(ports)}"] if ports else []
    if RESTARTS in parts:
        said.append("it can restart the device")
    return " and ".join(said)


def _fix_for(e: dict) -> str:
    """"a fix for trunk ports", or "a fix that can restart the device", for a sentence about
    its risk. PURE."""
    return ("a fix that can restart the device" if restart_risk(e)
            else f"a fix for {port_scope(e)}")


def automatic_risk(e: dict) -> str:
    """The risk a person accepts in making the saved fix *e* Automatic, in words, or ``""``
    when there is none to accept: THE one rule (C4366; the operator's ruling of 2026-11-29,
    `ROLES_WITHOUT_RISK`). A fix acting on a port (`port_scope`, by its plan's interface
    parameter, whatever problem it matches) whose match is not access ports (trunk, routed, any
    port, any role Mercury does not recognise) may be Automatic, but only by a verified
    person's own press stating this risk and accepting it (`promote`'s *accepted*, kept on the
    fix as ``risk_accepted``): `save_fix` saves such a fix Manual only, `promote` refuses it
    without the acceptance, a stored one Automatic with none accepted reads Manual by rule
    (`ruled_manual`) and its run is refused, and the incident card's Make this fix automatic?,
    its saved line's Promote… and a fix's page's Set Automatic… state it before the press
    (`promote_line`). An access-port fix, or a fix acting on no port, has none, unless one of
    its lines can restart the device (`restart_risk`, C3905): that is a risk whatever it
    matches. PURE."""
    m = (e or {}).get("match") or {}
    scope, crash = port_scope(e), restart_risk(e)
    restart = (f"it can restart the device with no one pressing Run ({crash}); making it "
               "Automatic, you accept that risk") if crash else ""
    if not scope or str(m.get("port_role") or "") in ROLES_WITHOUT_RISK:
        return restart
    named = "any port (its match names no port role)" if scope == "any port" else scope
    why = UPLINK_WHY.get(str(m.get("condition") or ""), _UPLINK_WHY)
    return (f"it runs by itself on {named}, not only access ports, so on uplinks too: acting "
            f"on an uplink with no one pressing Run can cut off everything beyond it ({why}); "
            + (restart or "making it Automatic, you accept that risk"))


def _plan_digest(e: dict) -> str:
    from modules.nsot import command_plan as CP

    try:
        return CP.parse((e or {}).get("template") or {}).digest
    except Exception:                                   # noqa: BLE001 (no plan: no digest)
        return ""


def risk_digest(e: dict) -> str:
    """What a press accepting *e*'s risk is bound to: the fix's key, its version's plan digest
    and `automatic_risk`'s words, hashed (the review's L4: an acceptance drawn for one fix, or
    for a version since changed, is never another's): the form sends it, and `promote` reads it
    again under the store's lock; ``""`` when there is no risk to accept. PURE."""
    import hashlib

    risk = automatic_risk(e)
    if not risk:
        return ""
    # The key is redundant today (each fix's template carries its own key, so its digest
    # differs per fix): kept as defence should two fixes ever share a template.
    body = json.dumps([str((e or {}).get("key") or ""), _plan_digest(e), risk])
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def _accepted(e: dict) -> bool:
    """Whether a person accepted the risk of *e* as it is now (``risk_accepted``, written by
    `promote` only, naming the scope it was accepted for): ``True`` when there is no risk to
    accept."""
    if not automatic_risk(e):
        return True
    took = e.get("risk_accepted") or {}
    return (bool(took.get("by")) and not _not_a_person(took.get("by"))
            and took.get("scope") == risk_scope(e))


#: Who converts a stored fix to Manual only by rule (C4311, C4366), and why, by the rule that
#: converts it (`ruled_words`).
RULED_BY = "Mercury: the automatic port-role rule"
RULED_WHY = ("made Manual only under the operator's ruling of 2026-11-28, which let "
             "only a fix for access ports be automatic; since the ruling of 2026-11-29 "
             "a person may make it Automatic again with Set Automatic…, accepting the risk it "
             "states")
RULED_WHY_RISK = ("made Manual only under the operator's ruling of 2026-11-29: a fix "
                  "for any port but access ports runs by itself only once a person accepts its "
                  "risk, and none had; Set Automatic… makes it Automatic again, stating the "
                  "risk")
RULED_WHY_RESTART = ("made Manual only: one of its lines can restart the device, and no person "
                     "had accepted that risk; Set Automatic… makes it Automatic again, stating "
                     "the risk")
RULED_WHY_NO_PERSON = ("made Manual only: it was Automatic with no person recorded as making it "
                       "so, and nothing in Mercury makes a fix Automatic by itself; a "
                       "person makes it Automatic again with Set Automatic…")


def ruled_words(e: dict) -> str:
    """The rule a fix made Manual only by rule (``manual_by_rule``) was converted under, in
    words (its page and History draw them): an Automatic fix naming no person
    (`RULED_WHY_NO_PERSON`), an err-disable fix of the 2026-11-28 ruling's reach
    (`problem.PORT_ROLE_CONDITIONS`, `RULED_WHY`), one whose lines can restart the device
    (`RULED_WHY_RESTART`, C3905), else the 2026-11-29 ruling's (`RULED_WHY_RISK`). PURE."""
    from modules import problem as P

    if _not_a_person((e or {}).get("promoted_by")):
        return RULED_WHY_NO_PERSON
    if restart_risk(e):
        return RULED_WHY_RESTART
    if ((e or {}).get("match") or {}).get("condition") in P.PORT_ROLE_CONDITIONS:
        return RULED_WHY
    return RULED_WHY_RISK


def ruled_manual(e: dict) -> str:
    """Why the stored entry *e*, in Auto, reads Manual only, or ``""`` (C4311, C4366): an
    Automatic fix whose promotion names no verified person (`_not_a_person`: written past every
    writer, or imported), or one with a risk to accept (`automatic_risk`) that no person
    accepted (`_accepted`): the 2026-11-28 conversion's err-disable fixes, and since the review
    of C4366 (M1) every port fix a Save made Automatic before the ruling of 2026-11-29. A fix a
    person made Automatic since, accepting its risk, is never converted. PURE."""
    if not (isinstance(e, dict) and e.get("mode") == "auto"):
        return ""
    name = e.get("name") or e.get("key") or "this fix"
    if _not_a_person(e.get("promoted_by")):
        return (f"{name} was Automatic with no person recorded as making it so (promoted by "
                f"{e.get('promoted_by') or 'nobody recorded'}): nothing in Mercury makes a fix "
                "Automatic by itself, so it is Manual only until a person sets it Automatic")
    if not automatic_risk(e) or _accepted(e):
        return ""
    if restart_risk(e):
        return (f"{name} has a line that can restart the device, and no person has accepted "
                "that risk, so it is Manual only; Set Automatic… makes it Automatic again, "
                "stating the risk")
    scope = port_scope(e)
    named = "any port (its match names no port role)" if scope == "any port" else scope
    return (f"{name} matches {named} and was made Automatic before a person could accept that "
            "risk, so it is Manual only; Set Automatic… makes it Automatic again, stating the "
            "risk")


def _ruled(doc: dict, record: bool = False) -> dict:
    """*doc* (the store) with every entry `ruled_manual` names in Manual only (C4311, the
    operator, 2026-11-28: "any stored fix the guard would refuse as Automatic is converted to
    Manual and shown as Manual"), its reason kept on it (``manual_by_rule``). Applied by every
    read (`read`), so the entry reads Manual before the conversion lands, and, *record*, by the
    store's one write path (`_update`, under its lock), which keeps the conversion and records
    it once as a change (`_change`: Mercury, the rule's words, `ruled_words`, when). It
    converts only to Manual, never to Automatic. The store's normalise seam. *doc* is changed
    in place. With *record*, each entry's repeated checks are collapsed first
    (`_without_repeats`: the write's alone, never a read's)."""
    for e in (doc.get("plans") or {}).values():
        if record:
            _without_repeats(e)
        why = ruled_manual(e)
        if why:
            words = ruled_words(e)
            e.update(mode=MANUAL, manual_by_rule=why)
            if record:
                # The rule's sentence alone: the role it refused is the entry's own
                # `manual_by_rule`, so History's record is never cut mid-sentence (`_change`
                # keeps 300 characters).
                _change(e, "made_manual", RULED_BY, words)
    return doc


#: Who collapses a fix's repeated check (`_without_repeats`), as History names it.
REPEATS_BY = "Mercury: a repeated check removed"


#: The named checks that read what they judge themselves, whatever a check item's own ``read``
#: (C4387), each with where that is so. Only for these may two items differing in their read
#: alone be the same check; every other check judges the answer of its item's own read
#: (`command_plan.matched`), so a different read is a different check.
READ_IGNORED = {
    "errdisable.not_recovering_itself": "it reads `show errdisable recovery` itself, whatever "
    "the item's read (heal.errdisable `_ahead_no_recovery` and `check_no_recovery`'s fallback: "
    "the old saved scripts' `show running-config | include errdisable recovery` is never "
    "judged)",
}


def check_key(item, kind: str = "preconditions") -> str:
    """What makes two of a fix's checks the same check (C4387): the whole item, every key and
    value (its name, read, expect, expect_line, poll, within, after), its read left out only
    for a precondition that reads for itself (`READ_IGNORED`; in verify the item's own read is
    judged when its answer holds the table, so there a different read is another check: the
    second review's LOW-5). Refusing to merge by resemblance is safe; merging by it is not,
    so anything else that differs keeps both."""
    if not isinstance(item, dict):
        return repr(item)
    same = dict(item)
    same["name"] = " ".join(str(item.get("name") or "").split())
    if kind == "preconditions" and str(item.get("expect") or "") in READ_IGNORED:
        same.pop("read", None)
    return json.dumps(same, sort_keys=True, default=str)


def unrepeated(items, kind: str = "preconditions") -> list:
    """*items* (a template's *kind*: preconditions or verify) with each check after its first
    copy left out (`check_key`), in their order. PURE."""
    seen, out = set(), []
    for item in items or []:
        k = check_key(item, kind)
        if k in seen:
            continue
        seen.add(k)
        out.append(item)
    return out


def _new_version(e: dict, template: dict, digest: str, *, by: str, why: str, at: str,
                 was_auto: bool) -> tuple:
    """THE one step a stored fix takes to a new version (`edit_fix`'s and `_without_repeats`'):
    the version kept on ``versions`` with *template* run from now; an Automatic fix held Manual
    only until that version has a verified run, and a fix held already waiting for that
    version's run instead. ``(n, held)``, *held* whether it was held here. Changed in place."""
    n = versions(e)[-1]["version"] + 1
    e["versions"] = versions(e) + [{"version": n, "digest": digest, "at": at, "by": by,
                                    "why": why, "template": template}]
    e["template"] = template
    return n, _hold_for_a_run(e, n, at, was_auto)


def _hold_for_a_run(e: dict, n: int, at: str, was_auto: bool) -> bool:
    """An Automatic fix that now runs differently held Manual only until version *n* has a
    verified run; one held already waits for that version's run. Whether it was held here."""
    if was_auto:
        e.update(mode=MANUAL, held_manual={"from": "auto", "version": n, "at": at})
        return True
    if e.get("held_manual"):
        e["held_manual"] = dict(e["held_manual"], version=n, at=at)
    return False


def _without_repeats(e: dict) -> None:
    """The stored fix *e* with each repeated check collapsed to its first copy (C4387: New
    fix… offered the same check twice, once from an old saved script with an older read, and
    "BPDU guard recovery (any port)" was saved with check 5 the same as check 3). The checks
    change, so it is a new version, Mercury's (`_new_version`, as an edit's), kept as a change
    (`_change`). Only the store's write does it (`_update`, under its lock), never a read, so
    the version's time is the write's. A deleted fix or a catalog action is left as it is.
    Changed in place."""
    from modules.nsot import command_plan as CP

    t = e.get("template") if isinstance(e, dict) else None
    if not isinstance(t, dict) or e.get("retired") or e.get("kind") not in (FIX, "script"):
        return
    new = dict(t)
    for kind in ("preconditions", "verify"):
        if isinstance(t.get(kind), list):
            new[kind] = unrepeated(t[kind], kind)
    gone = sum(len(t.get(k) or []) - len(new.get(k) or []) for k in ("preconditions", "verify")
               if isinstance(t.get(k), list))
    if not gone:
        return
    try:
        digest = CP.parse(new).digest
        int(versions(e)[-1]["version"])
    except (CP.Refused, KeyError, TypeError, ValueError, IndexError) as exc:
        # Left as it is, said: one malformed entry never breaks the store's every write (the
        # second review's LOW-3).
        log.warning("saved fixes: %s's repeated checks are left as they are: %s",
                    e.get("key") or e.get("name") or "an entry", type(exc).__name__)
        return
    words = f"{gone} repeated check{'s' if gone != 1 else ''} removed"
    n, held = _new_version(e, new, digest, by=REPEATS_BY, why=words, at=_iso(),
                           was_auto=e.get("mode") == "auto")
    _change(e, "new_version", REPEATS_BY,
            f"version {n} saved, version {n - 1} kept: {words} (the same check twice)"
            + ("; Manual only until its next verified run" if held else ""))


def _not_a_person(who: str) -> bool:
    """Whether *who*, a promotion's recorded actor, names no verified person: nobody, the
    unverified, the AI, a service, or Mercury itself (`identity.MERCURY_ACTOR`'s
    ``Mercury: <job>``, `RULED_BY`), anchored on those exact forms so a person whose name
    starts "Mercury" is a person (the review's L3). An Automatic fix stands only on a
    person's press; `promote` and `save_fix` ask it at the press, `authority_refusal` and
    `ruled_manual` at every fire and read."""
    from modules import identity

    who = str(who or "")
    mercury = identity.MERCURY_ACTOR.split("{", 1)[0]
    return (not who or who == identity.UNVERIFIED or identity.is_ai(who)
            or who.startswith(identity.SERVICE_ACTOR_PREFIX) or who.startswith(mercury)
            or who == RULED_BY)


def promote(key: str, *, actor: str, actor_verified: str, person: bool,
            network: str = "", accepted: str = "") -> dict:
    """Promote the script *key* of *network* from Dry run (or Manual only) to Auto, binding its
    plan's digest: needs the self-healing right, and a verified run of the version it runs now
    (`verified_run`; the operator, 2026-11-16: a fix "can be set Automatic after its first
    verified run", and one whose commands, checks or verify changed only once its new version
    has one). A fix whose match has a risk to accept (`automatic_risk`: not access ports)
    needs *accepted*, the digest of the risk its press stated (`risk_digest`), read again here
    under the store's lock; the acceptance is kept on it (``risk_accepted``: who, when, how
    verified, the scope and the statement) and on its History (C4366). Refused (`Refused`) for
    a key of another network, and for a script in Auto already (its promoter is kept). The
    change is kept on its ``changes`` (History)."""
    from modules import identity
    from modules.nsot import command_plan as CP

    why = identity.right_refusal("self_healing", actor=actor, actor_verified=actor_verified,
                                 person=person)
    if why:
        raise Refused(why)
    if _not_a_person(actor):
        # C4366 (the review's L3): refused at the press, never silently at every fire after.
        raise Refused(f"Refused: {actor or 'nobody'} is no person, and a fix is made Automatic "
                      "only by a person's press; nothing was changed")
    def change(doc):
        e = doc["plans"].get(key)
        if not e or not _is_matched(e) or e.get("retired"):
            raise Refused(f"{key} is no saved self-heal script"
                          + (" (it is deleted: Restore… on its page brings it back)"
                             if (e or {}).get("retired") else ""))
        if network and e.get("network") != network:
            raise Refused(f"{key} is a self-heal script of {e.get('network')}, not of {network}")
        if e.get("mode") == "auto":
            raise Refused(f"{key} is in Auto already, promoted by {e.get('promoted_by')}")
        # C4366 (the operator, 2026-11-29): a fix whose match is not access ports is made
        # Automatic only by a person's press that stated its risk and accepted it (the incident
        # card's Make this fix automatic?, its saved line's Promote…, a fix page's Set
        # Automatic…): all come here, under the store's lock, and a risk that moved since the
        # press drew it refuses, naming both.
        risk = automatic_risk(e)
        bound = risk_digest(dict(e, key=key))
        if risk and accepted != bound:
            raise Refused(
                f"{e.get('name') or key} is made Automatic only by a person accepting its risk: "
                f"{risk}; " + (f"the risk its press accepted ({accepted}) is not the one this "
                               f"fix's version carries now ({bound}; it binds the fix, its "
                               "version's plan and the risk): read it again"
                               if accepted else "its press states that risk, and this request "
                               "accepted none") + "; nothing was changed")
        n = versions(e)[-1]["version"]
        # Read under the store's lock (C2): an edit that lands meanwhile, a new version or a
        # match-only one (``held_manual``), is the entry judged here, never a copy read before.
        ran = verified_run(e.get("network") or network, dict(e, key=key))
        if not ran:
            raise Refused(f"{e.get('name') or key} version {n} has no verified run yet: run it "
                          "once with Run… (a person's press), and once it verifies it can be "
                          "set Automatic")
        e.update(mode="auto", promoted_by=actor, promoted_at=_iso(),
                 digest=CP.parse(e["template"]).digest)
        e.pop("held_manual", None)
        # The rule's mark (`_ruled`) answers an earlier match or a promotion made before its
        # risk could be accepted; this person's press has just answered the rule of this one
        # (`automatic_risk`), so a mark left would refuse every automatic run of a fix now
        # Automatic (the third review's finding 1).
        e.pop("manual_by_rule", None)
        said = (f"set Automatic on version {n}'s verified run "
                f"{str(ran.get('id') or '')[-8:]}")
        if risk:
            e["risk_accepted"] = {"by": actor, "at": e["promoted_at"],
                                  "verified": actor_verified,
                                  "scope": risk_scope(e), "words": risk}
            # History keeps 300 characters (`_change`): the scope is the statement's own.
            said += f"; its risk accepted: {risk_said(risk_scope(e))}"
        else:
            e.pop("risk_accepted", None)
        _change(e, "automatic", actor, said)
        return as_fix(e)
    return _update(change)


#: The modes a fix is lowered to by one press (`lower`), and their words: Automatic is
#: `promote`'s alone, behind its stated risk.
LOWER_TO = {"dry_run": "Dry run", MANUAL: "Manual only"}
#: `how_of`'s answer for each mode `lower` sets.
_LOWER_HOW = {"dry_run": "matched", MANUAL: "manual"}


def lower(key: str, *, to: str, actor: str, actor_verified: str, person: bool,
          network: str = "") -> dict:
    """Set the fix *key* of *network* to Dry run or Manual only (*to*, `LOWER_TO`), whatever it
    is now (the operator, 2026-11-29, the walk's step 8: "Every fix's How it runs offers all
    three modes whatever it is now", "Lowering (Automatic → Dry run or Manual) is one press, no
    confirm, recorded with who and when"; C4385). One press: the self-healing right, as
    `promote`'s, and a person's. Leaving Automatic drops what its promotion bound (who, when,
    the plan's digest, the risk accepted), so only `promote`, stating the risk again, makes it
    Automatic again; the change is kept on its ``changes`` (History) with who and when.
    Refused (`Refused`), nothing changed: a key of another network, a deleted fix, the mode it
    is in already, and Dry run for a fix with no match (nothing to match). Sends nothing to a
    device."""
    from modules import identity

    if to not in LOWER_TO:
        raise Refused(f"{to!r} is not a mode a fix is set to by one press (Dry run or Manual "
                      "only; Automatic is Set Automatic…'s, with its risk stated)")
    why = identity.right_refusal("self_healing", actor=actor, actor_verified=actor_verified,
                                 person=person)
    if why:
        raise Refused(why)
    if _not_a_person(actor):
        raise Refused(f"Refused: {actor or 'nobody'} is no person, and a fix's mode is changed "
                      "only by a person's press; nothing was changed")

    def change(doc):
        e = doc["plans"].get(key)
        if not e or e.get("retired"):
            raise Refused(f"{key} is no saved fix"
                          + (" (it is deleted: Restore… on its page brings it back)"
                             if (e or {}).get("retired") else ""))
        if network and e.get("network") != network:
            raise Refused(f"{key} is a fix of {e.get('network')}, not of {network}")
        name = e.get("name") or key
        now = how_of(e)
        if now == _LOWER_HOW[to]:
            raise Refused(f"{name} is in {LOWER_TO[to]} already; nothing was changed")
        if to == "dry_run" and not e.get("match"):
            raise Refused(f"{name} matches no problem, so Dry run has nothing to match: a fix "
                          "with no match is Manual only; nothing was changed")
        was = {"automatic": "Automatic", "matched": "Dry run", "manual": "Manual only"}[now]
        for k in ("promoted_by", "promoted_at", "digest", "risk_accepted", "held_manual",
                  "manual_by_rule"):
            e.pop(k, None)
        e.update(mode=to, lowered_by=actor, lowered_at=_iso())
        _change(e, "dry_run" if to == "dry_run" else "made_manual", actor,
                f"set {LOWER_TO[to]} from {was}")
        return as_fix(e)
    return _update(change)


def share(key: str, *, to: bool, actor: str, actor_verified: str, person: bool,
          network: str = "") -> dict:
    """Share the fix *key* of *network* with every network (*to*), or keep it to its own again
    (the operator, 2026-11-16: "a saved fix belongs to the network it was saved on, with
    sharing to all networks as an option, off by default"; C3849). Shared, every network's
    catalog lists it: a person there runs it, and a plan a person approves may hold it; it runs
    by itself only at home (`_borrowed`). The admin right, as saving a reusable action takes,
    and a person's; one press, undone by the other, kept on its ``changes`` (History). Refused
    (`Refused`), nothing changed: a key of another network, a deleted fix, one stored before
    fixes were one object, and what it is already. Sends nothing to a device."""
    from modules import identity

    why = identity.right_refusal("admin", actor=actor, actor_verified=actor_verified,
                                 person=person)
    if why:
        raise Refused(why)
    if _not_a_person(actor):
        raise Refused(f"Refused: {actor or 'nobody'} is no person, and a fix is shared only by "
                      "a person's press; nothing was changed")

    def change(doc):
        e = doc["plans"].get(key)
        if not e or e.get("retired"):
            raise Refused(f"{key} is no saved fix"
                          + (" (it is deleted: Restore… on its page brings it back)"
                             if (e or {}).get("retired") else ""))
        if as_fix(e)["network"] != network:
            raise Refused(f"{key} is a fix of {as_fix(e)['network']}, not of {network}: it is "
                          "shared, or kept, on its own network's page")
        name = e.get("name") or key
        if e.get("kind") != FIX:
            raise Refused(f"{name} was saved before a fix could be shared: save it again from a "
                          "verified run to share it; nothing was changed")
        if bool(e.get("shared")) == bool(to):
            raise Refused(f"{name} is " + ("shared with every network" if to else
                                           f"{network}'s only") + " already; nothing was changed")
        e["shared"] = bool(to)
        _change(e, "shared" if to else "kept_own", actor,
                "every network may run it" if to else f"only {network} may run it")
        return as_fix(e)
    return _update(change)


#: Each change kept on a fix (`_change`), in words: THE one table its page's How it runs
#: (`fix_page.page`) and History (`history_sources.saved_fixes`) draw it by.
CHANGE_WORDS = {"written": "written on the Fixes page", "edited": "edited",
                "new_version": "saved as a new version", "automatic": "set Automatic",
                "made_manual": "made Manual only", "dry_run": "set to Dry run",
                "shared": "shared with every network", "kept_own": "kept to its own network"}


def _change(e: dict, action: str, by: str, words: str) -> None:
    """One change of the fix *e* kept on it (``changes``, newest last; History draws each,
    `history_sources.saved_fixes`): written, edited, a new version, set Automatic."""
    e["changes"] = list(e.get("changes") or []) + [
        {"action": action, "by": by, "at": _iso(), "words": str(words)[:300],
         "version": versions(e)[-1]["version"]}]


def save_action(network: str, *, run_id: str, name: str, words: str, actor: str,
                actor_verified: str, person: bool, shared: bool = False,
                incident: str = "") -> dict:
    """The card's Save as a reusable action (`routes/saved_plans_v2.save_action`): the verified
    run saved as one fix with no match (`save_fix`), named *name* and said in *words*, its
    network's; shared with every network only when *shared* is True (an option, off by
    default: the operator, 2026-11-16). Needs the admin right. Raises `Refused`."""
    return save_fix(network, run_id=run_id, name=name, words=words, shared=shared,
                    actor=actor, actor_verified=actor_verified, person=person,
                    incident=incident)


# ── New fix… and Edit… on the Fixes pages (board fix-manual-controls, the operator, ─────────
# 2026-11-16): a fix written from Mercury's own choices (`modules/fix_editor.py` builds the
# template), and a fix's name, description and match changed in place, its commands, checks
# or verify as a new version.

def _write_refusal(e_match: dict, who: dict, what: str) -> str:
    """The AI never writes a fix; a person holds the right a fix with *e_match* takes
    (`change_right`: the self-healing right with a match, the admin right without)."""
    from modules import identity

    return (identity.ai_acting_refusal(what)
            or identity.right_refusal("self_healing" if e_match else "admin", **who))


def _template_refusal(t, network: str = "") -> str:
    """Why the parsed template *t* may not be a fix's: a line that would last (the operator's
    correction 1: `command_policy.lasting_refusal`, in their words)."""
    from modules.nsot import command_policy

    return (command_policy.lasting_refusal(t.commands, network=network)
            or command_policy.pair_refusal(t.commands, t.doc.get("preconditions"), network))


def _propose_shapes(network: str, t, by: str, name: str) -> list:
    """Each line shape of *t* no dialect has measured, held PROVISIONAL on *network* for an
    admin's approval (`command_policy.propose`): the fix cannot run until it is approved
    (the runner's policy check refuses it). The shapes proposed now."""
    from modules.nsot import command_policy

    out = []
    for _raw, shape in command_policy.shapes(t.commands):
        for dialect, measured in command_policy.MEASURED.items():
            if shape in measured:
                continue
            got = command_policy.propose(network, dialect, shape, by=by,
                                         why=f"a line of the fix {name}, written on the "
                                             "Fixes page")
            if got.get("ok") and shape not in out:
                out.append(shape)
    return out


def new_fix(network: str, *, name: str, words: str, match: dict, fills: dict,
            template: dict, actor: str, actor_verified: str, person: bool) -> dict:
    """New fix… (the operator, 2026-11-16): a fix of *network* written from Mercury's choices,
    *template* the command plan `fix_editor.build` made (its key set here, from *name*),
    *match* and *fills* as a saved fix's (`match_refusal`, `fills_refusal`), said in *words*.
    It starts Manual only (mode ``manual`` with a match: offered on a matching incident, never
    fired) and can be set Automatic once a person's run of it verifies (`promote`). Refused,
    nothing saved: the AI; a person without the right (`_write_refusal`); a line that would
    last (`_template_refusal`). A line shape not measured is held provisional for an admin
    (`_propose_shapes`). The fix (`as_fix`), ``proposed`` the shapes held now."""
    from modules.nsot import command_plan as CP

    who = dict(actor=actor, actor_verified=actor_verified, person=person)
    match = dict(match or {})
    why = _write_refusal(match, who, "write a fix")
    if why:
        raise Refused(why)
    if match:
        why = match_refusal(match)
        if why:
            raise Refused(why)
    name = " ".join(str(name or "").split())[:80]
    why = key_refusal(name)
    if why:
        raise Refused(why)
    key = _key(FIX, name)
    doc = dict(template or {}, key=key)
    try:
        t = CP.parse(doc)
    except CP.Refused as exc:
        raise Refused(str(exc)) from exc
    why = _template_refusal(t, network) or (fills_refusal(t, fills) if match else "")
    if why:
        raise Refused(why)
    at = _iso()
    e = {"key": key, "kind": FIX, "network": network, "shared": False, "name": name,
         "words": " ".join(str(words or "").split())[:200], "template": doc, "match": match,
         "fills": dict(fills) if match else {}, "saved_by": actor, "saved_at": at,
         "written": True, "track": [],
         "versions": [{"version": 1, "digest": t.digest, "at": at, "by": actor,
                       "why": "written on the Fixes page", "template": doc}]}
    if match:
        e["mode"] = MANUAL
    _change(e, "written", actor, "Manual only until its first verified run")
    got = _store(e)
    proposed = _propose_shapes(network, t, actor, name)
    from modules import plan_engine
    plan_engine.refresh_saved_kinds()
    return dict(got, proposed=proposed)


#: What a template change compares: a change to any of these is a new version.
VERSIONED = ("parameters", "preconditions", "steps", "verify")


def template_changed(old: dict, new: dict) -> bool:
    """Whether *new* (a template) runs differently from *old*: its commands, checks, verify or
    parameters differ (`VERSIONED`); its title, words and reason are not compared."""
    return any((old or {}).get(k) != (new or {}).get(k) for k in VERSIONED)


def edit_fix(key: str, *, network: str, version: int, name: str, words: str, match: dict,
             fills: dict, template: dict, actor: str, actor_verified: str,
             person: bool) -> dict:
    """Edit… on a fix's page (the operator, 2026-11-16): *name*, *words* (its description)
    and *match* with its *fills* saved in place, the same version; *template* (the editor's
    `fix_editor.build`), when it runs differently from the fix's own (`template_changed`), saved
    as a new version: the old kept with its digest (`versions`). An Automatic fix whose match,
    fills, lines, checks or verify change (one rule for every edit, F4) returns to Manual only
    until its next verified run (``held_manual``; `promote` sets
    it Automatic again). *version* is the version the editor opened: a fix changed since is
    refused, naming both. Needs the right changing it takes before and after (`change_right`;
    the AI none). Raises `Refused`, nothing written. The fix (`as_fix`) with ``new_version``
    and ``proposed`` (shapes held for an admin)."""
    from modules.nsot import command_plan as CP

    who = dict(actor=actor, actor_verified=actor_verified, person=person)
    match = dict(match or {})
    if match:
        why = match_refusal(match)
        if why:
            raise Refused(why)
    name = " ".join(str(name or "").split())[:80]
    if not name:
        raise Refused("a fix is named in words")
    parsed = {}

    def change(doc):
        e = doc["plans"].get(key)
        if not isinstance(e, dict) or e.get("kind") not in (FIX, "script"):
            raise Refused(f"{key} is no saved fix that can be edited here"
                          + (" (it was saved as a reusable action before fixes were one "
                             "object: save it again from a verified run to edit it)"
                             if isinstance(e, dict) and e.get("kind") == "action" else ""))
        if as_fix(e)["network"] != network:
            raise Refused(f"{key} is a saved fix of {as_fix(e)['network'] or 'no network'}, "
                          f"not of {network}")
        if e.get("retired"):
            raise Refused(f"{e.get('name') or key} is deleted: Restore… brings it back first")
        for right_of in (e.get("match"), match):
            why = _write_refusal(right_of, who, "change a fix")
            if why:
                raise Refused(why)
        now = versions(e)[-1]["version"]
        if int(version or 0) != now:
            raise Refused(f"{e.get('name') or key} changed since this was opened (opened "
                          f"version {version or 'none'}, version {now} now): open Edit… again")
        new_doc = dict(template or e["template"], key=e["template"].get("key") or key)
        bump = template_changed(e["template"], new_doc)
        try:
            t = CP.parse(new_doc if bump else e["template"])
        except CP.Refused as exc:
            raise Refused(str(exc)) from exc
        if bump:
            why = _template_refusal(t, network)
            if why:
                raise Refused(why)
        if match:
            why = fills_refusal(t, fills)
            if why:
                raise Refused(why)
        said = []
        if name != e.get("name"):
            said.append(f"named {name}")
        if (" ".join(str(words or "").split())[:200]
                != " ".join(as_fix(e)["words"].split())[:200]):
            said.append("its description changed")
        new_fills = dict(fills) if match else {}
        if match != (e.get("match") or {}):
            said.append("its match changed" if match else "its match removed")
        elif new_fills != (e.get("fills") or {}):
            said.append("its fills changed")
        # One rule for every edit (the operator, 2026-11-16, F4): an Automatic fix whose
        # match, fills, lines, checks or verify change drops to Manual only until its next
        # verified run of the version it runs then (`verified_run` reads runs after this).
        was_auto = e.get("mode") == "auto"
        runs_differently = bump or match != (e.get("match") or {}) or \
            new_fills != (e.get("fills") or {})
        if match != (e.get("match") or {}):
            # The rule's mark answered the old match; the entry is Manual either way, and a
            # later promote asks the rule of the new one.
            e.pop("manual_by_rule", None)
        e.update(name=name, words=" ".join(str(words or "").split())[:200], match=match,
                 fills=new_fills)
        if (match and not e.get("mode")) or (not match and e.get("mode")):
            # A match added starts Manual only; one removed leaves no promotion standing.
            e["mode"] = MANUAL
        at = _iso()
        n = versions(e)[-1]["version"]
        if bump:
            # THE one version step (`_new_version`, the repeated checks' collapse's too); held
            # already, the run it waits for is one after this edit too.
            n, _held = _new_version(e, new_doc, t.digest, by=actor,
                                    why="commands, checks or verify changed", at=at,
                                    was_auto=was_auto)
        elif runs_differently:
            _hold_for_a_run(e, n, at, was_auto)
        held = "; Manual only until its next verified run" if (was_auto and runs_differently) \
            else ""
        if bump:
            _change(e, "new_version", actor, f"version {n} saved, version {n - 1} kept" + held)
        elif said:
            _change(e, "edited", actor, "; ".join(said) + held)
        else:
            raise Refused("nothing changed: the fix is as it was")
        parsed["t"] = t
        return dict(as_fix(e), new_version=bump)
    got = _update(change)
    proposed = _propose_shapes(network, parsed["t"], actor, name) if got["new_version"] else []
    from modules import plan_engine
    plan_engine.refresh_saved_kinds()
    return dict(got, proposed=proposed)


# ── Firing: Dry run records, Auto runs, no AI call ──────────────────────────────────────────

def authority_refusal(key: str, authority, network: str = "") -> str:
    """``""``, or why *authority* (``{"script": key}``, a promoted script's) does not stand
    for a person's approval of the run of *key* on *network*: the script exists, is *network*'s,
    is in Auto, its plan's digest is the one promoted, its promoter still holds the self-healing
    right, and no AI entry point is running (the AI approves nothing)."""
    from modules import identity
    from modules.nsot import command_plan as CP

    if not isinstance(authority, dict) or authority.get("script") != key:
        return "the run's authority names no saved script of this plan"
    never = identity.ai_acting_refusal("run a saved script")
    if never:
        return never
    e = (read().get("plans") or {}).get(key) or {}
    if e.get("retired"):
        # A deleted fix's standing approval stands for nothing (Delete…, 2026-11-16).
        r = e["retired"] or {}
        return (f"{e.get('name') or key} was deleted by {r.get('by') or 'a person not '
                'recorded'} at {r.get('at') or 'an unrecorded time'}")
    if e.get("manual_by_rule"):
        # C4311: stored Automatic, read Manual only by the rule (`_ruled`): said by its rule.
        return f"its automatic run is refused: {e['manual_by_rule']}"
    if not _is_matched(e) or e.get("mode") != "auto":
        return f"{key} is not a saved script in Auto"
    # C4306, C4366: an Automatic entry the 2026-11-28 conversion names (`ruled_manual`: stored
    # before a person could accept its risk) authorises no run by itself, in every fire: the
    # decision's, a batch's and the retry's all come here. Every read converts it already; this
    # is the check at the run itself.
    why = ruled_manual(e)
    if why:
        return f"its automatic run is refused: {why}"
    # C4366 (the operator, 2026-11-29: "It should never be implemented automatically without
    # human approval"): an Automatic entry stands only on a verified person's promotion; one
    # naming nobody, the AI, a service or Mercury itself (written past every writer, or
    # imported) authorises nothing, whoever holds the self-healing right.
    if _not_a_person(e.get("promoted_by")):
        return (f"{key} is Automatic with no person recorded as making it so (promoted by "
                f"{e.get('promoted_by') or 'nobody recorded'}): nothing in Mercury makes a fix "
                "Automatic by itself, so it runs only when a person sets it Automatic")
    if e.get("network") != network:
        return (f"{key} is a self-heal script of {e.get('network') or 'no network'}, and this "
                f"run is on {network or 'no network'}")
    if CP.parse(e["template"]).digest != e.get("digest"):
        return f"{key}'s plan is not the one promoted"
    # The promoter's current right (the operator's ruling 4, 2026-11-18, C4043): a promotion
    # authorises a fire only while its promoter still holds the self-healing right.
    who = e.get("promoted_by") or ""
    if not identity.holds("self_healing", who):
        return (f"{who or 'nobody recorded'}, who promoted {key}, no longer holds self-healing "
                "rights (the self_healing right, read now, does not name them), so the "
                "promotion authorises nothing; a person who holds it promotes it again")
    return ""


def _track(key: str, row: dict) -> None:
    def change(doc):
        e = doc["plans"].get(key)
        if e is not None:
            e["track"] = (list(e.get("track") or []) + [row])[-TRACK_KEPT:]
    _update(change)


def _stands(row: dict, incident: str, mode: str, retry: str = "") -> bool:
    """Whether a track *row* stands for *mode*'s fire on *incident*: a Dry run's record, or an
    Auto run in flight (``firing``) or one that sent anything (``sent``), passed or not, so a
    rolled-back or refused-at-the-device run is never tried again on every pass. A row held by
    a guard sent nothing, and stands for nothing. Under a *retry* (the retry pass's key for one
    trigger on one incident, `modules/heal/retry.py`; the operator, 2026-11-16: a failed fix is
    tried once more per trigger), only a row in flight, a run that verified (never a fix that
    worked run again, even when its close was refused) or that retry's own row stands, so the
    retry fires each script once and never twice. A run whose port tripped again
    (``retripped``, its row's ``outcome``) stands under every retry too (C4105, decided
    2026-12-11): the device that tripped it is still connected, so a retry would only bounce
    the port into err-disable again each day; it waits for a person."""
    from modules.nsot.command_plan_run import RETRIPPED

    if row.get("incident") != incident or row.get("mode") != mode:
        return False
    if row.get("state") == "firing":
        return True
    if retry:
        return (row.get("retry") == retry or (mode == "auto" and bool(row.get("ok")))
                or row.get("outcome") == RETRIPPED)
    return mode == "dry_run" or bool(row.get("sent"))


#: What a claimed row says once the process that claimed it is gone (C3820).
ORPHAN_WORDS = ("interrupted: the process that fired it stopped before it finished, so its "
                "claim was let go")


def _release_orphans(entry: dict) -> list:
    """Every ``firing`` row of *entry*'s track whose claiming process runs no longer, let go
    (C3820): a fire, or a batch, that died after `_claim` left its row standing, so the script
    never fired on that incident again and nothing said why. Judged by the claimer's identity
    (`process_claim.claimer_alive`: its pid and start), never a timer, so a slow run is never
    let go; a row naming no process (written before this) is taken as alive. Finished with
    nothing verified and said (`ORPHAN_WORDS`), so it stands for nothing (`_stands`) and the
    next fire runs; a device the dead process held is the device's own interrupted operation
    (`device_ops.interrupted`). Called under the store's lock; the rows let go."""
    from modules.process_claim import claimer_alive

    gone = []
    for row in entry.get("track") or []:
        if (row.get("state") == "firing" and row.get("proc")
                and not claimer_alive(row["proc"])):
            row.update(state="done", ok=False, sent=False, words=ORPHAN_WORDS)
            gone.append(dict(row))
    return gone


def _claim(key: str, incident: str, mode: str, retry: str = ""):
    """``(row, None)``: a ``firing`` row of *key* on *incident* in *mode*, written under the
    store's lock before anything runs, its ``id`` the one `_settle` finishes; or ``(None,
    row)``, the row already standing for it (`_stands`): the heal decision and the
    investigation never both run one, and neither runs while the other's is in flight.
    *retry*: the retry pass's key, kept on the row (`_stands`)."""
    import uuid

    from modules.process_claim import process_id

    def change(doc):
        e = doc["plans"].get(key)
        if e is None:
            raise Refused(f"{key} is no saved script")
        _release_orphans(e)
        for row in reversed(e.get("track") or []):
            if _stands(row, incident, mode, retry):
                return None, dict(row)
        row = {"id": uuid.uuid4().hex, "at": _iso(), "incident": incident, "mode": mode,
               "state": "firing", "sent": False, "ok": False, "hash": "", "run": "",
               "words": "firing", "proc": process_id(), **({"retry": retry} if retry else {})}
        e["track"] = (list(e.get("track") or []) + [row])[-TRACK_KEPT:]
        return dict(row), None
    return _update(change)


def _settle(key: str, row_id: str, **done) -> dict:
    """The claimed row *row_id* of *key* finished with *done*, its state ``done``."""
    def change(doc):
        e = doc["plans"].get(key) or {}
        for row in e.get("track") or []:
            if row.get("id") == row_id:
                row.update(done, state="done")
                return dict(row)
        return {}
    return _update(change)


def mode_now(entry: dict, heal_mode: str) -> str:
    """What a script does when it fires, under self-healing's mode on its network (*heal_mode*,
    `heal.policy.current`): nothing while self-healing is off (``off``); ``auto`` only when
    both the script was promoted and self-healing is in Auto; else ``dry_run``."""
    if heal_mode not in MODES:
        return "off"
    return "auto" if entry.get("mode") == "auto" and heal_mode == "auto" else "dry_run"


def fire(network: str, key: str, problem, incident: str, *, sources=None,
         heal_mode: str = "auto", record: dict = None, force_dry: bool = False,
         claimed: dict = None, batch: dict = None, expect_hash: str = "",
         retry: str = "") -> dict:
    """Script *key* fired on *problem* in *incident*, in the mode self-healing allows it now
    (`mode_now`; Dry run when *force_dry*, another script having sent already), claimed first
    (`_claim`: one standing fire per incident and mode): its values filled from the problem
    (`fill`, a value its map does not name refused by name) and the plan previewed by the
    runner's own preview (asking no device). In Dry run, what it would run is recorded and
    nothing is sent; in Auto, the heal guards for its device are asked first (`decide.
    script_hold`, on the incident's *record*): one holding it sends nothing and the row says
    which; else the plan runs through the runner (`command_plan_run.run`) on the promotion's
    authority. No AI call either way. ``{"mode", "ok", "sent", "words", "hash", "values",
    "run", "already", "state"}``.

    G6's batch (C3819) fires its scripts here too, named: *claimed* the row it claimed before
    turning self-healing on (`claim_for_batch`; no second claim is taken), *batch* its
    approval (``{"id", "by", "by_shown", "hash"}``: guard 6 resolved for this run, the batch
    named on the run's reason and authority) and *expect_hash* the plan hash the person
    approved: a plan whose hash moved since is refused, naming both, with nothing sent.

    *retry*: the retry pass's key (`modules/heal/retry.py`, through the decision's
    `fire_matching`): a run of it that sent and failed before is tried once more for that
    retry, never twice (`_stands`)."""
    from modules.nsot import command_plan as CP
    from modules.nsot import command_plan_run as CR

    e = scripts(network).get(key)
    if not e:
        if claimed is not None:
            release(key, claimed.get("id") or "", f"not run: {key} is no longer a script here")
        raise Refused(f"{key} is no self-heal script of {network}")
    if e.get("mode") == MANUAL:
        # Manual only (`how_of`): a person's Run… alone runs it; nothing fires, nothing is
        # recorded as a Dry run.
        if claimed is not None:
            release(key, claimed.get("id") or "", f"not run: {e.get('name')} is Manual only")
        return {"mode": MANUAL, "ok": False, "sent": False, "hash": "", "values": {},
                "run": "", "state": "done",
                "words": f"{e.get('name') or key} is Manual only: it runs only when a person "
                         "presses Run…; nothing fired"}
    mode ="dry_run" if force_dry and mode_now(e, heal_mode) != "off" else mode_now(e, heal_mode)
    if claimed is not None and mode != claimed.get("mode"):
        words = (f"not run: the batch claimed its {claimed.get('mode')} run, and self-healing "
                 f"allows {mode} now; nothing was sent")
        release(key, claimed.get("id") or "", words)
        return {"mode": mode, "ok": False, "sent": False, "hash": "", "values": {}, "run": "",
                "words": words, "state": "done"}
    if mode == "off":
        return {"mode": "off", "ok": False, "sent": False, "hash": "", "values": {}, "run": "",
                "words": "self-healing is off on this network: nothing fired"}
    if claimed is not None:
        row = claimed
    else:
        row, before = _claim(key, incident, mode, retry)
        if before is not None:
            if retry and before.get("outcome") == CR.RETRIPPED and before.get("retry") != retry:
                # C4105: a re-trip waits for a person; this retry sent nothing.
                return dict(before, already=True, sent=False, ok=False,
                            words=("not run again: its port tripped again on its last run, "
                                   "so it waits for a person"))
            return dict(before, already=True)
    out = {"mode": mode, "ok": False, "sent": False, "hash": "", "values": {}, "run": ""}
    try:
        values = fill(e, problem)
    except Refused as exc:
        return dict(out, **_settle(key, row["id"], words=f"refused: {exc}"))
    # Strict, as the run's own preview is for an Automatic fire (`command_plan_run.run`): a
    # shape still PROVISIONAL refuses (the operator's ruling 4, 2026-11-18, C4043).
    p = CP.preview(network, key, values, sources=sources)
    out.update(ok=bool(p["ok"]), hash=p["hash"], values=p["values"],
               words=("would run" if p["ok"] else "would be refused: "
                      + "; ".join(p["refusals"])))
    if p["ok"] and expect_hash and p["hash"] != expect_hash:
        out.update(ok=False, words=(f"its plan moved since the batch was previewed (approved "
                                    f"{expect_hash[:12]}, now {p['hash'][:12]}); nothing was "
                                    "sent"))
    elif mode == "auto" and p["ok"]:
        from modules.heal import decide
        held = decide.script_hold(network, record or {"id": incident,
                                                     "device": values.get("device")},
                                  batch=bool(batch))
        # C3107: a batch is a person's approval of every run in it; any other fire is the fix's
        # own, and one that may have just made a problem beside it waits for a person.
        beside = "" if held or batch else last_run_hold(network, e)
        if beside:
            out.update(ok=False, words=(f"held: on its last run, {beside}. It waits for a "
                                        "person's Run…; nothing was sent"))
        elif held:
            out.update(ok=False, words=(f"held by guard {held['guard']} ({held['name']}): "
                                        f"{held['words']}; nothing was sent"))
        else:
            rec = _run_as_job(network, e, values, p["hash"], incident, batch=batch)
            # A run that sent nothing (``not_needed``) is never a verified fix, and closes
            # nothing (C3, `run_verified`): said as not needed, with why.
            nothing = rec.get("outcome") in ("refused", CR.NOT_NEEDED)
            # The run's outcome is kept on its row: a re-trip stands for every retry (C4105).
            out.update(run=rec.get("id") or "", ok=run_verified(rec), sent=not nothing,
                       outcome=rec.get("outcome") or "",
                       words=(f"not needed: {rec.get('not_needed') or rec.get('why') or ''}"
                              .rstrip(": ") if rec.get("outcome") == CR.NOT_NEEDED else
                              CR.OUTCOME_WORDS.get(rec.get("outcome") or "", "")
                              or str(rec.get("why") or "")))
            # Every verified script run closes its incident Fixed, whichever path fired it
            # (the heal decision, a re-decide): one close (the operator, 2026-11-16).
            out["words"] = close_verified(network, incident, rec, values, e,
                                          e.get("promoted_by") or "", out["words"])
    _settle(key, row["id"], ok=out["ok"], sent=out["sent"], hash=out["hash"],
            run=out["run"], words=out["words"][:300], outcome=out.get("outcome") or "")
    return dict(out, state="done")


def heal_mode(network: str) -> str:
    """Self-healing's mode on *network* now (`heal.policy.current`): ``off``, ``dry_run`` or
    ``auto``; ``off`` when it cannot be read (nothing fires on an unread policy)."""
    try:
        from modules.heal import policy
        return str(policy.current(network).get("mode") or "off")
    except Exception as exc:                          # noqa: BLE001 (said; nothing fires)
        log.error("saved plans: %s's self-healing mode could not be read: %s", network, exc)
        return "off"


def script_for(network: str, found: dict) -> tuple:
    """``(entry, problem)``: the first Automatic script whose match the incident *found*'s
    classified problem holds, else ``(None, None)`` (C3805)."""
    from modules import problem as P

    prob = P.classify(found)
    if not prob.condition:
        return None, None
    hit = sorted((e for e in scripts(network).values()
                  if e.get("mode") == "auto" and matches(e.get("match") or {}, prob)),
                 key=lambda e: e.get("key") or "")
    return (hit[0], prob) if hit else (None, None)


def script_preview(network: str, found: dict, refused: list = None) -> dict:
    """The incident *found*'s matching Automatic script (`script_for`) and its plan as `fire`
    would preview it (`fill`, then the runner's own preview, `command_plan.preview`, asking no
    device), without claiming or firing anything: ``{"key", "name", "hash", "values",
    "program", "title", "problem"}``, *program* and *title* masked (the preview's ``drawn``),
    *problem* the classified problem as `fire` takes it; ``{}`` when none matches or its
    preview is refused. A read (G6's batch, C3819; the incident's offer, `script_offer`).
    *refused*, a list, gains ``{"key", "name", "why"}`` when a script matched and its preview
    was refused (C4100: the batch says what it leaves out)."""
    e, prob = script_for(network, found)
    return _previewed(network, e, prob, refused=refused) if e else {}


def _previewed(network: str, e: dict, prob, person: bool = False,
               refused: list = None) -> dict:
    """The fix *e* filled from the classified problem *prob* (`fill`) and previewed by the
    runner's own preview (`command_plan.preview`, asking no device): `script_preview`'s
    answer, with ``mode`` and ``how``; ``{}`` when its map does not name a value or its
    preview is refused, said in *refused* when it is a list (masked, `redact_text`)."""
    from modules.nsot import command_plan as CP
    from modules.redact import redact_text

    def said(why: str) -> dict:
        if refused is not None:
            refused.append({"key": e["key"], "name": e.get("name") or e["key"],
                            "why": redact_text(why or "its preview was refused")})
        return {}

    try:
        values = fill(e, prob)
    except Refused as exc:
        return said(str(exc))
    # *person*: a person's press offers it (`fix_offers`), so a provisional shape refuses
    # nothing (the operator, 2026-11-17); an Automatic fire (`script_preview`) stays strict
    # (the operator's ruling 4, 2026-11-18, C4043).
    p = CP.preview(network, e["key"], values, person_plan=person)
    if not p["ok"]:
        return said("; ".join(p.get("refusals") or []))
    d = p.get("drawn") or {}
    return {"key": e["key"], "name": e.get("name") or e["key"], "hash": p["hash"],
            "values": p["values"], "program": list(d.get("program") or []),
            "title": d.get("title") or "", "problem": prob.as_dict(),
            "mode": e.get("mode") or "", "how": how_of(e)}


#: What an incident's offer of one fix carries (`fix_offers`): *program* the runner's
#: preview's, masked (``drawn``), what the card's Fixes for this problem says the fix sends on
#: this incident (C4301 to C4304), never a second preview.
OFFER_FIELDS = ("key", "name", "hash", "values", "mode", "how", "program")


def fix_offers(network: str, found: dict) -> list:
    """Every fix of *network* whose match the incident *found*'s classified problem holds
    (C3849, the operator, 2026-11-16: "any matching fix is offered as a button"), Automatic
    ones first, then by key, each filled and previewed by the runner's own preview (no device;
    `_previewed`): ``[{"key", "name", "hash", "values", "mode", "how", "program"}]``
    (`OFFER_FIELDS`), each a row of the incident card's Fixes for this problem since C4301;
    one whose preview is refused is left out. Each is run once by the person who presses it
    (`routes/fixit_v2.fix_with_script`); an Automatic one also runs by itself (`fire_matching`).
    A read."""
    from modules import problem as P

    prob = P.classify(found)
    if not prob.condition:
        return []
    hit = sorted((e for e in scripts(network).values() if matches(e.get("match") or {}, prob)),
                 key=lambda e: (e.get("mode") != "auto", e.get("key") or ""))
    out = []
    for e in hit:
        got = _previewed(network, e, prob, person=True)
        if got:
            out.append({k: got[k] for k in OFFER_FIELDS})
    return out


def script_offer(network: str, found: dict) -> dict:
    """The incident's first offered fix (`fix_offers`: an Automatic one first), its "Fix with
    saved script: <name>" (C3805), or ``{}`` when none matches or every preview is refused. A
    read."""
    got = fix_offers(network, found)
    return got[0] if got else {}


def standing_fire(network: str, key: str, incident: str, mode: str = "auto") -> dict:
    """The track row of *key* standing for *mode*'s fire on *incident* now (`_stands`: in
    flight, or one that sent anything), or ``{}``: a fire on it would answer that row and run
    nothing. A read."""
    e = scripts(network).get(key) or {}
    return next((dict(r) for r in reversed(e.get("track") or []) if _stands(r, incident, mode)),
                {})


def claim_for_batch(key: str, incident: str) -> tuple:
    """G6's batch claims its Auto fire of *key* on *incident* before it turns self-healing on
    (C3819): `_claim`'s ``(row, None)``, or ``(None, row)`` the row already standing. Taken
    under the store's lock across processes, so the retry a turn-on starts
    (`heal.retry.run_soon`), the heal decision's `fire_matching` and any other worker answer the
    batch's ``firing`` row and run nothing; the batch fires it later with ``claimed=``."""
    return _claim(key, incident, "auto")


def release(key: str, row_id: str, words: str) -> dict:
    """The batch's claimed row *row_id* of *key* given back, unrun (its first device did not
    heal, or self-healing was not turned on): finished with nothing sent, so it stands for
    nothing (`_stands`) and a later fire may run. Only a row still ``firing`` that sent
    nothing is released; any other is left as it is (never a sent run made re-runnable)."""
    def change(doc):
        e = doc["plans"].get(key) or {}
        for row in e.get("track") or []:
            if (row.get("id") == row_id and row.get("state") == "firing"
                    and not row.get("sent")):
                row.update(state="done", ok=False, sent=False, words=str(words)[:300])
                return dict(row)
        return {}
    return _update(change)


def close_fixed(network: str, incident_id: str, run: dict, e: dict, by: str) -> dict:
    """Close *incident_id* as Fixed by the script *e*'s verified *run* (``{"id", "device",
    "interface"?}``) through the one close path (`decide.end_standing`, the close keeping
    ``fixed``); a watching incident too (self-healing Off leaves one watching, 1e49b3a9), as a
    plan's verified run closes one (`detect.close_verified`); ``{}`` when it is neither
    standing nor watching (the detect pass ends it then); ``{"standing": words}`` when the run
    fixed one port and the incident holds more than that port's events
    (`errdisable.beyond_port`): it stands on them, and the detect pass ends it once they are
    gone (the correctness review's G3 M3, 2026-11-18); *words* say why, for the run's own
    result (C4018: only the log said it)."""
    from modules.heal import decide, errdisable, incidents

    port = str(run.get("interface") or "")
    inc = next((i for i in incidents.read(network).get("incidents") or []
                if i.get("id") == incident_id), None)
    # C4499: a run naming no port fixed its device, and heals nothing the incident holds on
    # another device (`errdisable.beyond_device`), as a port's run heals no other port.
    where = port or str(run.get("device") or (inc or {}).get("device") or "")
    left = ((errdisable.beyond_port(inc, port) if port else
             errdisable.beyond_device(inc, where)) if inc else [])
    if left:
        log.info("saved plans: %s's %s is not closed on %s's verified run on %s: it "
                 "holds %s", network, incident_id, run.get("id"), where, "; ".join(left))
        return {"standing": standing_words(where, left)}
    now = time.time()
    rid = str(run.get("id") or "")
    # C3904: a built-in fix (*e* ``builtin``) is never saved: only a person's press runs one
    # (`fixit_v2.fix_with_script`), so its close names that run and is filed as theirs.
    what = "the built-in fix" if e.get("builtin") else "saved script"
    said = (f"a person's run of the built-in fix {e.get('name')} ({rid[-8:]})"
            if e.get("builtin") else f"saved script {e.get('name')}'s run {rid[-8:]}")
    return decide.end_standing(
        network, incident_id,
        (f"fixed: {said} verified on {run.get('device') or '?'} at {_iso(now)}"), now=now,
        by=by, also_watching=True,
        read_words=f"the {'fix' if e.get('builtin') else 'script'}'s run {rid} read the "
                   "device back and verified",
        # The correctness review's G4-D5: the moment its verify passed (``epoch``) and the fix
        # that made it (``operation``), as every verified fix's proof carries them, so the
        # findings count it (`heal.findings._fixes`: a later fix, a fight).
        fixed={"run": rid, "device": run.get("device") or "", "at": _iso(now), "epoch": now,
               "operation": f"{what} {e.get('name') or e.get('key') or '?'}",
               "script": e.get("key") or "", "name": e.get("name") or "",
               **({"builtin": True} if e.get("builtin") else {})})


#: What a script's run is doing now, by its newest finished step (`command_plan_run.STEPS`).
NOW_DOING = {"approve": "holding the device", "hold": "checking preconditions",
             "read_before": "checking preconditions", "preconditions": "sending",
             "send": "verifying", "verify": "recording", "rollback": "recording"}
#: A script run's job (`capture_job`), so In progress, the row and the card see it running.
JOB_KIND = "saved script"


def standing_words(port: str, left: list) -> str:
    """Why a run verified on *port* left its incident open: what else it holds (*left*,
    `errdisable.beyond_port`'s words), which that port's fix does not heal (C4018)."""
    return (f"the incident stays open: besides {port} it holds {'; '.join(left)}, which this "
            "fix does not heal, and it ends once they are gone")


def close_verified(network: str, incident_id: str, rec: dict, values: dict, e: dict, by: str,
                   words: str) -> str:
    """A script run *rec*'s close, for self-healing's run (`fire`) and a person's Run… alike
    (`routes/fixit_v2.fix_with_script`, C4018): a verified run closes its incident Fixed
    (`close_fixed`), and its result *words* then say why the incident stays open when it does
    (`with_standing`); a run that sent nothing closes nothing (C3, `run_verified`)."""
    if not run_verified(rec):
        return words
    closed = close_fixed(network, incident_id, {"id": rec.get("id"),
                                                "device": values.get("device"),
                                                "interface": values.get("interface")},
                         e, by)
    return with_standing(words, closed)


def with_standing(words: str, closed: dict) -> str:
    """A run's result *words* with `close_fixed`'s answer *closed*: why its incident stays
    open, when it does (C4018), else the words as they are."""
    why = (closed or {}).get("standing") or ""
    return f"{words}; {why}" if why and words else (why or words)


def actor_words(e: dict) -> str:
    """Who a script's automatic run is by, everywhere it is said (the operator, 2026-11-15)."""
    from modules import display_names
    by = e.get("promoted_by") or e.get("saved_by") or ""
    return (f"Self-healing, saved script {e.get('name')}"
            + (f" (approved by {display_names.people(by)} at save)" if by else ""))


def run_name(network: str, key: str) -> str:
    """The name a running fix of *key* is said by (`running_on`'s ``key``): its saved fix's
    name, else a built-in plan's own words (its first clause, as Fixes lists it), else the key
    itself; "a saved fix" with no key. A read."""
    from modules.nsot import command_plan as CP

    if not key:
        return "a saved fix"
    f = fixes(network, deleted=True).get(key)
    if f:
        return str(f.get("name") or key)
    t = CP.builtin().get(key)
    return (str(t.words or "").split(":")[0].strip() or key) if t is not None else key


def running_words(network: str, run: dict, name: str = "") -> str:
    """What a fix running on an incident (*run*, `running_on`'s answer) is said as, the one home
    of the words the incident's card and the Incidents list both draw (C4310): a person's press
    "Running <name>", self-healing's own run "Self-healing: fixing with saved script <name>";
    *name* the caller's own name for the fix (the card's offer), else its key's (`run_name`).
    A read."""
    name = name or run_name(network, run.get("key") or "")
    return (f"Running {name}" if run.get("by") == "person"
            else f"Self-healing: fixing with saved script {name}")


#: What `running_on` says a run of another process is doing: its steps are that process's
#: (`op_progress`), so only that it runs is known here.
ELSEWHERE_STEP = "in progress"


def running_on(network: str, incident_id: str) -> dict:
    """The saved script's run on *incident_id* still running (its job's page is the
    incident's), ``{"job", "step"}`` with what it is doing now, or ``{}``; with ``key`` (the
    fix that runs, its job's page naming it: ``fix=``) and ``by`` (``policy`` for
    self-healing's own run, else ``person``) where its page names the fix. This process's jobs
    (`capture_job.card_jobs`), then the runs other processes said on their devices' holds
    (`command_plan_run._say_job_on_hold`, C4307), which every process reads: there the step is
    `ELSEWHERE_STEP`. A read."""
    from urllib.parse import parse_qs, urlsplit

    from modules import op_progress
    from modules.nsot import capture_job, device_ops

    def mine(j):
        own = op_progress.run_of(j["job"]) or {}
        done = [s.get("step") for s in own.get("steps") or []]
        return NOW_DOING.get(done[-1], "starting") if done else "starting"

    def elsewhere():
        try:
            holds = device_ops.held(network)
        except device_ops.HoldsUnreadable as exc:
            log.warning("saved plans: %s's holds could not be read: %s", network, exc)
            return []
        return [((h.get("about") or {}).get("job"), None) for h in holds
                if h.get("pid") != os.getpid()
                and isinstance((h.get("about") or {}).get("job"), dict)]

    for j, step in ([(j, mine) for j in capture_job.card_jobs()] + elsewhere()):
        if (j.get("kind") == JOB_KIND and j.get("state") == "running"
                and j.get("list") == network
                and f"/v2/incident/{incident_id}?" in str(j.get("page") or "")):
            out = {"job": str(j.get("job") or ""),
                   "step": step(j) if step else ELSEWHERE_STEP}
            key = (parse_qs(urlsplit(str(j.get("page") or "")).query).get("fix") or [""])[0]
            if key:
                out.update(key=key, by="policy" if j.get("actor_kind") == "policy"
                           else "person")
            return out
    return {}


# A save, a promote and self-healing switched on try each open incident's failed fixes again
# through the retry pass (`modules/heal/retry.py`, the operator, 2026-11-16), its one home: it
# sends the incident back for a fresh decision, and the decision fires its matching scripts
# (`fire_matching` with the retry's key). It replaced C3805's `redecide`.


def _run_as_job(network: str, e: dict, values: dict, confirmed: str, incident: str, *,
                batch: dict = None) -> dict:
    """A script's automatic run (the runner) as a job of its own, waited for: In progress, the
    row and the card see it running (`running_on`), its actor Mercury's (`actor_words`),
    whichever path fired it. *batch*, G6's approval that fired it (C3819), is named on the
    run's reason and authority. The run's record, or ``{}`` when the job ended without one."""
    from urllib.parse import quote

    from modules.nsot import capture_job
    from modules.nsot import command_plan_run as CR

    out = {}
    reason = f"self-heal script {e['name']}, promoted by {e.get('promoted_by')}"
    authority = {"script": e["key"]}
    if batch and batch.get("named"):
        # C3823: a switch-on's batch is named after the switch-on.
        reason += (f"; run by {batch['named']} (the batch {batch.get('id')}, approved by its "
                   f"hash {str(batch.get('hash') or '')[:12]})")
    elif batch:
        reason += (f"; run by the batch {batch.get('id')}, approved by "
                   f"{batch.get('by_shown') or batch.get('by')} by its hash "
                   f"{str(batch.get('hash') or '')[:12]}")
        authority["batch"] = batch.get("id") or ""

    def work(_job):
        out.update(CR.run(network, e["key"], values, actor=e.get("promoted_by") or "",
                          actor_verified="", person=False, confirmed=confirmed,
                          incident=incident, reason=reason, authority=authority))
        return {"state": out.get("state"), "words": out.get("why") or ""}
    job = capture_job.start(network, actor_words(e), e.get("promoted_by") or "", work,
                            kind=JOB_KIND, actor_kind="policy",
                            page=f"/v2/incident/{incident}?list={quote(network)}"
                                 f"&fix={quote(e['key'])}")
    capture_job.wait(job, 900)
    return out


def fire_matching(network: str, found: dict, *, sources=None, mode: str = None,
                  retry: str = "") -> list:
    """Every script of *network* whose match the incident *found* (`incident_page.resolve`)
    holds, fired (`fire`) under self-healing's mode now (*mode*, else `heal_mode`), Auto ones
    first; one already standing on the incident (`_claim`) answers what it did then, so the
    heal decision and the investigation never fire one twice. Once one Auto script has sent
    anything, the rest only record a Dry run: one incident, one change. *retry*: the retry
    pass's key, each script fired once for it (`fire`). Its answers, in order."""
    from modules import problem as P

    prob = P.classify(found)
    if not prob.condition:
        return []
    record = found.get("incident") if isinstance(found.get("incident"), dict) else {}
    iid = str(record.get("id") or found.get("id") or "")
    # A Manual only fix (`how_of`) is offered to a person on its incident, never fired.
    hit = [e for e in scripts(network).values() if matches(e.get("match") or {}, prob)
           and e.get("mode") != MANUAL]
    if not hit:
        return []
    mode = heal_mode(network) if mode is None else mode
    out, sent = [], False
    for e in sorted(hit, key=lambda x: (x.get("mode") != "auto", x.get("key"))):
        try:
            got = fire(network, e["key"], prob, iid, sources=sources, heal_mode=mode,
                       record=record or None, force_dry=sent, retry=retry)
            sent = sent or bool(got.get("sent")) or (got.get("already") and got.get("mode")
                                                     == "auto" and got.get("state") == "firing")
            out.append(dict(got, key=e["key"]))
        except Exception as exc:                      # noqa: BLE001 (said; the next is tried)
            log.error("saved plans: %s did not fire on %s: %s", e["key"], iid, exc)
            out.append({"key": e["key"], "mode": e.get("mode"), "ok": False,
                        "words": f"{type(exc).__name__}: {exc}"})
    return out


# ── A device's interface view: the saved actions an interface fills ────────────────────────

def interface_actions(network: str = None) -> dict:
    """The saved fixes a device's interface fills alone, exactly a device and an interface
    (``Bounce interface``), by key, each read as a fix: `port_actions`' (the one list a chosen
    port's path reads) that take no choice."""
    return {k: v["fix"] for k, v in port_actions(network).items() if not v["choices"]}


def port_actions(network: str = None) -> dict:
    """The saved fixes of the catalog (`actions`) a chosen port runs: their parameters a device,
    one ``interface`` and any choices (a fix's Run… asks each choice beside the port; the
    operator, 2026-11-16: a fix's first run is a person's, on a matching incident or a chosen
    port), by key: ``{key: {"fix", "choices": {name: [choice]}}}``. Every `interface_actions`
    entry is one, with no choices. A read."""
    every = templates()
    out = {}
    for key, e in actions(network).items():
        t = every.get(key)
        form = port_form(t) if t is not None else None
        if (form and form["iface"] and not form["subs"]
                and (t.parameters.get("device") or {}).get("type") == "device"):
            out[key] = {"fix": e, "choices": form["choices"]}
    return out


def port_form(t) -> dict:
    """How Run… on a chosen device fills command plan *t*: ``{"iface", "choices", "subs"}``,
    *iface* whether it takes an ``interface`` (chosen from committed intent), *choices* each
    choice it declares with its own values, *subs* each subscription parameter (chosen from
    the device's committed intent); ``None`` when a parameter is of a type Run… cannot choose
    from what Mercury holds. Never typed free. The one reader of a plan's port parameters, for
    a saved fix (`port_actions`) and a built-in (`fix_page.builtin_port`; C3904). PURE."""
    iface, choices, subs = False, {}, []
    for name, spec in t.parameters.items():
        kind = spec.get("type")
        if kind == "device" and name == "device":
            continue
        if kind == "interface" and name == "interface":
            iface = True
        elif kind == "choice":
            choices[name] = list(spec.get("of") or [])
        elif kind == "subscription" and not subs:
            subs.append(name)
        else:
            return None
    return {"iface": iface, "choices": choices, "subs": subs}


def device_offer(network: str, device: str, *, actor: str, actor_verified: str,
                 person: bool) -> dict:
    """What *device*'s page offers of the saved actions: ``{"actions": [{"key", "name",
    "words", "choices"}], "interfaces": [names], "right", "why"}``: every action a chosen port
    runs (`port_actions`, the one list its run path, `device_run`, holds them to), each choice
    it takes asked beside the interface; the interfaces from its committed intent, *right* the
    viewer's (`identity.right_refusal`, running a plan), *why* when there is nothing to offer.
    A read."""
    from modules import identity
    from modules.nsot import hostvars, listref

    acts = port_actions(network)
    out = {"actions": [{"key": k, "name": v["fix"].get("name") or k,
                        "words": (v["fix"].get("template") or {}).get("words") or "",
                        "choices": dict(v["choices"])}
                       for k, v in sorted(acts.items())],
           "interfaces": [], "why": "",
           "right": identity.right_refusal("run_plan", actor=actor,
                                           actor_verified=actor_verified, person=person)}
    if not acts:
        return dict(out, why="no saved action acts on one interface")
    doc = hostvars.read_committed(listref.resolve(network).repo_dir, device)
    names = [str(i.get("name")) for i in (doc or {}).get("interfaces") or []
             if isinstance(i, dict) and i.get("name")]
    if not names:
        return dict(out, why=f"{device} has no interface in its committed intent")
    return dict(out, interfaces=names)


# ── What the incident card offers (templates/v2/_saved_plans_saves.html) ────────────────────

#: The match fields a person may keep or leave out at Save (the condition is always kept).
OPTIONAL_MATCH = ("cause", "port_role", "cleared")


def default_fills(t, problem, values: dict) -> dict:
    """A script's fills offered for plan *t* from the run's *values* and the incident's
    *problem*: the device from the problem's device, an interface from its object, a choice
    through a map from the problem's field of its name (else its cause) to the value the run
    took, and anything else from the field of its name. A person sees them before saving."""
    from modules import problem as P

    got = problem.as_dict() if hasattr(problem, "as_dict") else dict(problem or {})
    out = {}
    for name, spec in t.parameters.items():
        if spec.get("type") == "device":
            out[name] = "device"
        elif spec.get("type") == "interface":
            out[name] = "object"
        elif spec.get("type") == "choice":
            field = name if name in P.FIELDS else "cause"
            fill_ = {str(got.get(field) or ""): str(values.get(name) or "")}
            out[name] = fill_ if field == name else {"from": field, "map": fill_}
        else:
            out[name] = name
    return out


def offer(network: str, incident_id: str, *, actor: str, actor_verified: str,
          person: bool) -> dict:
    """What the incident's card offers to save and promote, read from records only:
    ``{"state", "why", "run", "plan", "problem", "match", "optional", "fills", "preview",
    "rights", "actions", "parameters"}``, *parameters* the verified run's plan's (what Save's
    line asks of it, `runs_on`). *state* ``ready`` when the incident's newest command-plan attempt
    passed its own verify (its *run*); ``saved`` when the fix that ran is a saved fix already
    (C4304: never offered for saving again); else ``none`` with why. *rights* the viewer's,
    ``{"script", "action"}``, each ``""`` or the refusal (`identity.right_refusal`). The fixes
    this problem matches are the incident card's own list, Fixes for this problem, each with
    Make this fix automatic? (`fix_page.offered`), never listed here again (C4301 to C4304).
    *actions* the saved reusable actions, *unset* the rights `access_rights` names no one for (every verified
    person holds each, and the card says so), *saved* what is saved from the run already
    (`saved_from`), *name* the name Save gives it by default (`default_name`) and *dismissed*
    whether Not now put the offer off (`put_off`), *runs_on* what the default Save runs on
    besides this incident (`runs_on`); *hold* why Save does not make it Automatic now
    (`after_fix_hold`, C3107), ``""`` for none. A read."""
    from modules import identity, incident_page
    from modules import problem as P
    from modules.fixit import incident as F
    from modules.fixit import section
    from modules.heal import catalog
    from modules.nsot import command_plan as CP
    from modules.nsot import privileged

    who = dict(actor=actor, actor_verified=actor_verified, person=person)
    out = {"state": "none", "why": "", "run": "", "plan": "", "problem": {}, "match": {},
           "optional": list(OPTIONAL_MATCH), "fills": {}, "preview": {},
           "rights": {"script": identity.right_refusal("self_healing", **who),
                      "action": identity.right_refusal("admin", **who)},
           "unset": identity.rights_unset(), "actions": sorted(actions(network)),
           "saved": {"script": None, "action": None}, "name": "", "dismissed": None,
           "parameters": {}, "runs_on": {"count": 0, "devices": [], "words": ""}, "hold": ""}
    found = incident_page.resolve(network, incident_id)
    if found.get("found") != "page":
        return dict(out, why=f"{incident_id} has no page")
    prob = P.classify(found)
    out["problem"] = prob.as_dict()
    inc = section.incident_of(network, found).get("incident")
    if inc is None:
        return dict(out, why=f"{incident_id}'s record could not be read")
    passed = [a for a in F.attempts(inc).get("attempts") or [] if a.get("passed")]
    # C4304 and C4299: a saved fix that ran is saved already, never offered for saving again:
    # the incident's close names it (`close_fixed`'s ``fixed.script``, whoever ran it), or the
    # newest passed attempt is a saved fix's run (a fix of the catalog is a command plan too).
    saved_fix = _ran_saved(network, found, passed[-1] if passed else {})
    if saved_fix:
        return dict(out, state="saved", why=f"the fix that ran, {saved_fix}, is a saved fix "
                                             "already")
    tried = [a for a in passed if catalog.is_command_plan(a.get("operation"))]
    if not tried:
        return dict(out, why="no command plan ran and passed its own verify on this incident")
    run_id = tried[-1]["run"]
    rec = privileged.get(network, run_id) or {}
    try:
        t = CP.template_of(rec.get("key"))
    except CP.Refused as exc:
        return dict(out, why=str(exc))
    match = {"condition": prob.condition, **{k: str(getattr(prob, k) or "")
                                             for k in OPTIONAL_MATCH if getattr(prob, k, "")}}
    fills = default_fills(t, prob, rec.get("params") or {})
    out.update(state="ready", run=run_id, plan=rec.get("title") or t.title, match=match,
               fills=fills, drawn=drawn_digest(run_id, match, fills),
               preview=match_preview(network, match),
               saved=_with_promote_line(network, saved_from(network, run_id),
                                        incident_id),
               name=default_name(prob, rec.get("title") or t.title),
               dismissed=put_off(inc), hold=after_fix_hold(network, rec, incident_id),
               parameters=dict(t.parameters),
               commands=list(t.commands),
               runs_on=runs_on(network, match, incident_id, parameters=t.parameters,
                               commands=t.commands))
    return out


def _ran_saved(network: str, found: dict, newest: dict) -> str:
    """The name of the saved fix whose run fixed the incident *found* (its close's
    ``fixed.script``, `close_fixed`), else of the one whose run is its *newest* passed attempt
    (its operation a saved fix's key), or ``""``. A read."""
    fixed = ((found or {}).get("incident") or {}).get("fixed") or {}
    every = fixes(network)
    key = str(fixed.get("script") or "")
    if key in every:
        # Only a saved fix: a built-in plan pressed through Run… closes with its own key here
        # (`fixit_v2.fix_with_script`), and it is never saved (the review of C4304).
        return str(every[key].get("name") or fixed.get("name") or key)
    op = str((newest or {}).get("operation") or "")
    return str((every.get(op) or {}).get("name") or op) if op in every else ""


def drawn_digest(run_id: str, match: dict, fills: dict) -> str:
    """What the card's Save is bound to (C4057): the verified run it saves, the problem's
    match and the fills, as drawn. A Save posted with another is refused, naming both, so a run
    verified between the draw and the press is never the one saved. PURE."""
    import hashlib
    import json

    body = json.dumps({"run": run_id, "match": match, "fills": fills}, sort_keys=True,
                      default=str)
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def drawn_refusal(offered: dict, posted: str) -> str:
    """"" when *posted* is the offer's own `drawn_digest`, else the refusal naming both and
    what the card would draw now (C4057)."""
    now = offered.get("drawn") or ""
    if posted and posted == now:
        return ""
    what = ", ".join(f"{k} {v}" for k, v in (offered.get("match") or {}).items())
    return (f"the fix this card drew moved since it was drawn (drawn {posted or 'none'}, now "
            f"{now}: {offered.get('plan') or 'its verified run'}, its match {what}); read the "
            "card again and save what it draws; nothing was saved")


def promote_line(network: str, key: str, incident_id: str = "", *, press: str = "") -> dict:
    """What Promote (Set Automatic… on a fix's page) runs on now, said before the press
    (C4261, as Save's line, C4050): ``{"runs_on", "runs_on_words"}``, the digest its press is
    bound to and the line's words, for the saved script *key*'s match. *incident_id* (the card
    it is pressed on) names the press only: the card's own incident is counted, as the retry
    has always sent it back too when it stands (the review of C4261), unlike Save's line, whose
    own incident is the one just fixed. *press*, the words naming the press where they are
    not those (the incident card's "Making it automatic", C4304). With them, the risk the
    press accepts (C4366: ``risk_words``, `automatic_risk`'s, ``""`` for none, and ``risk``,
    the digest the press sends back, `risk_digest`). A read."""
    f = scripts(network).get(key) or {}
    on = runs_on(network, f.get("match") or {"condition": ""}, "",
                 press=press or ("Set Automatic" if not incident_id else "Promote"))
    return {"runs_on": on["digest"], "runs_on_words": on["words"],
            "risk": risk_digest(dict(f, key=key)) if f else "", "risk_words": automatic_risk(f)}


def _with_promote_line(network: str, saved: dict, incident_id: str) -> dict:
    """*saved* (`saved_from`) with its script's Promote line, and the risk its press accepts
    (C4366), when it is not Automatic yet."""
    s = (saved or {}).get("script")
    if not s or s.get("mode") == "auto":
        return saved
    return dict(saved, script=dict(s, **promote_line(network, s["key"], incident_id)))


#: The most devices Save's line names; the rest are counted ("and 3 more").
RUNS_ON_NAMED = 10


def kept_match(match: dict, keep) -> dict:
    """The match Save sends: *match*'s condition always, and each of its `OPTIONAL_MATCH`
    fields for which ``keep(field)`` is true (the Customize… ticks). The one home for it, read
    by Save and by the line naming what Save runs on (C4205)."""
    return {"condition": match["condition"],
            **{k: v for k, v in match.items() if k in OPTIONAL_MATCH and keep(k)}}


def runs_on(network: str, match: dict, incident_id: str, dry_run: bool = False, *,
            press: str = "Save", parameters: dict = None, commands=()) -> dict:
    """What Save (Automatic, or Dry run when *dry_run*, with *match*) runs on besides
    *incident_id* ("" for none: a fix's own page), said before the press (*press* names it:
    Save, Promote or Set Automatic, C4261) (ruling 3, the operator, 2026-11-18: "Save names the
    count and the devices it will run on. No new confirm"; C4205: the match the ticks keep,
    redrawn as they change): ``{"count", "devices", "words", "manual"}``, read from the
    script-saved retry's own selection (`heal.retry.would_run`), never a second matching;
    *manual* when Save saves this match Manual only (`automatic_risk`, C4306, C4366, of the
    fix Save would make: *match* on the verified run's plan, *parameters* its parameters and
    *commands* its lines), its words saying so and naming nothing it runs on. A read."""
    from modules.heal import retry

    # C4306, C4366: a Save (not Dry run) of a port fix whose match is not access ports saves
    # Manual only (`save_fix`): its risk is a person's to accept in its own press, so it runs on
    # nothing by itself, said so before the press (*manual*).
    would = {"match": match or {}, "name": "this fix",
             "template": {"parameters": dict(parameters or {}),
                          "steps": [{"commands": list(commands or ())}]}}
    manual = press == "Save" and not dry_run and bool(automatic_risk(would))
    if manual:
        got = {"auto": False, "incidents": [], "devices": [], "error": ""}
    else:
        try:
            got = retry.would_run(network, match, exclude=(incident_id,))
        except Exception as exc:                        # noqa: BLE001 (said on the card)
            log.error("saved plans: what %s's %s runs on could not be read: %s", incident_id,
                      press, exc)
            got = {"auto": False, "incidents": [], "devices": [], "error": str(exc)}
    n, devices = len(got["incidents"]), got["devices"]
    other = "other " if incident_id else ""
    if manual:
        words = (f"Saved Manual only: {_fix_for(would)} is made automatic only by a "
                 "person accepting its risk, with Promote… once it is saved; until then it "
                 "runs only when a person presses Run")
    elif got["error"]:
        words = (f"Which {other}open incidents {press} runs it on could not be read "
                 f"({got['error']})")
    elif not n:
        words = f"It runs on no {other}open incident now"
    else:
        named = devices[:RUNS_ON_NAMED]
        more = len(devices) - len(named)
        on = W.series(named + ([f"{more} more"] if more else []))
        what = f"{n} {other}open incident{'s' if n != 1 else ''}" + (f", on {on}" if on else "")
        # A Dry run save starts no retry (the second review's N4): each records what it would
        # do when it is next decided.
        words = (f"In Dry run it changes nothing: it records what it would do on {what}, "
                 "each when it is next decided" if dry_run else f"{press} runs it now on {what}" if got["auto"]
                 else f"It runs on {what}, once self-healing is on")
    # What the press is bound to (C4050): the incidents named, by id, and whether they run now.
    import hashlib
    import json

    ids = sorted(str(i.get("incident") or "") for i in got["incidents"])
    body = json.dumps({"ids": ids, "auto": bool(got["auto"]) and not dry_run,
                       "error": bool(got["error"])}, sort_keys=True)
    # *ids* the incidents named, the only ones the press's retry may run on (`retry.run`'s
    # *only*); *unread* when the list could not be read, so nothing can be named.
    return {"count": n, "devices": devices, "words": words, "ids": ids,
            "unread": bool(got["error"]), "auto": bool(got["auto"]) and not dry_run,
            "manual": manual, "digest": hashlib.sha256(body.encode()).hexdigest()[:16]}


def default_name(problem, plan_title: str) -> str:
    """The name Save gives a script by default (board R5's screen 5: "the name from the
    problem"): the cause's recovery, on the port role it matched ("BPDU guard recovery (access
    ports)"), else the plan's own title. At most 120 characters, as a saved name is kept."""
    cause = str(getattr(problem, "cause", "") or "").strip()
    role = str(getattr(problem, "port_role", "") or "").strip()
    # A title's "it can restart <device>" is added wherever the plan is named (C3905), for the
    # device it names then: never kept in a name, which would say it twice.
    from modules.nsot.command_plan import CAN_RESTART

    name = (f"{cause} recovery" + (f" ({role} ports)" if role else "")) if cause else \
        str(plan_title or "Saved fix").split(CAN_RESTART)[0]
    return name[:120]


def put_off(incident) -> dict:
    """Whether the offer to save *incident*'s verified fix was put off (Not now, board R5's
    screen 5): its troubleshooting record's newest save choice ``dont_save``, ``{"by", "at"}``,
    or None (none, a later choice, or a record that cannot be read). A read."""
    from modules.fixit import incident as F

    try:
        lines = F.read(incident).get("lines") or []
    except Exception:                                   # noqa: BLE001 (offered as before)
        return None
    saves = [ln for ln in lines if ln.get("choice") == "save"]
    if not saves or saves[-1].get("saved") != "dont_save":
        return None
    return {"by": saves[-1].get("by") or "", "at": saves[-1].get("at") or ""}


def saved_from(network: str, run_id: str) -> dict:
    """What is saved from *network*'s run *run_id* (item 7, the operator, 2026-11-15: every
    save shows its result in place, and its form collapses): ``{"script", "action"}``, each
    ``{"key", "name", "mode"}`` of the newest fix its ``from_run`` names, or None: *script*
    one with a match, *action* one the catalog lists. One fix saved since C3849 is both, so
    it answers both. Read from the store, so a redraw after the save's
    announcement draws the same result. A read."""
    got = sorted((f for f in fixes().values() if f["network"] == network
                  and (f.get("from_run") or {}).get("run") == run_id),
                 key=lambda f: str(f.get("saved_at") or ""))

    def newest(role):
        hit = [f for f in got if role(f)]
        return ({"key": hit[-1]["key"], "name": hit[-1].get("name") or hit[-1]["key"],
                 "mode": hit[-1].get("mode") or ""} if hit else None)
    return {"script": newest(lambda f: bool(f["match"])),
            "action": newest(lambda f: f["catalog"])}
