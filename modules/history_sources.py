"""History as ONE timeline (C369; board D, signed off 2026-10-03; NSOT_PLAN 1c's one timeline,
extended to every operation by C359).

The sidebar's History read git commits only, and a device's History tab read every per-device
record: two readers of one history, so the place a person looks for "what happened recently"
lacked most of it. Here is ONE reader, `timeline()`, behind both: every record about a device,
across every device, and the records that belong to no one device (a commit to the profile, a
Save All's baseline decision, an update of the app). The History page draws it filtered by
device, person, kind and time; a device's History tab IS it filtered to the device, the same
rows by the same code (tests/test_history_one_timeline.py holds the two to the same rows).

A source is ``fn(ctx) -> {"events", "errors", "cut"}``, *ctx* being ``{"ref", "device",
"limit", "since", "members", "until", "call"}``: *device* "" for every device; *since* an epoch
or None for all time; *members* the list's device names, for a store whose rows name no list;
*until* the page's place (an epoch, or None for the newest), which a source keeps its rows at
or before BEFORE its newest-*limit* cut (`_recent`; those that cannot are `UNPAGED`); *call*
one AI call's id, or "". Each source
reads its store ONCE for the request, whatever the number of devices (the enterprise-scale
rule); a git source passes a device's paths to git itself. An event is ``{"at", "kind",
"what", "devices", "who", "detail", "sha", "outcome", "marks", "record"}``: *devices* the
devices it is about, ``[]`` for the fleet's own records and ``["*"]`` for every device of the
list; *record* ``[(label, value)]``, the full record drawn where the line expands. A store that
cannot be read is an ERROR said on the page, never a shorter timeline. Reads only: git, the
stores' files, nothing from a device.
"""

import hashlib
import logging

from modules import words as W
import re
import threading
import time

from modules import money as _money
from modules.nsot.deploy import config_line_count  # C3413: lines as a person reads them

log = logging.getLogger(__name__)


def iso(value) -> str:
    """Any stored time as ISO UTC: epoch floats (the break-glass log, interrupted holds), ISO
    with an offset (the approval queue's since C1797), and the queue's older local naive
    "%Y-%m-%d %H:%M:%S", read in the host's zone as it was written."""
    if value in (None, ""):
        return ""
    if isinstance(value, (int, float)):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(value)))
    text = str(value)
    if len(text) == 19 and text[10] == " ":
        try:
            return time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime(time.mktime(time.strptime(text, "%Y-%m-%d %H:%M:%S"))))
        except ValueError:
            return text
    return text


def epoch(value) -> float:
    from datetime import datetime
    try:
        return datetime.fromisoformat(iso(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _event(at, kind, what, devices, *, who="", detail="", sha="", outcome="", marks=None,
           record=None, call="", subject=""):
    """One row. *call*: an AI call's id, whose prompt and answer the opened row fetches.
    *subject*: what the row is about when that is no device of the inventory (an OpenFlow
    switch NetBox names), said in the Device column in place of "fleet" (`devices_words`)."""
    row = {"at": iso(at), "kind": kind, "what": what,
           "devices": sorted({d for d in devices if d}), "who": who or "", "detail": detail,
           "sha": sha or "", "outcome": outcome, "marks": list(marks or []),
           "record": [(k, v) for k, v in (record or []) if v not in (None, "", [], {})],
           "call": call or ""}
    if subject:
        row["subject"] = subject
    return row


def _out(events=None, errors=None, cut=None, unborn=None):
    return {"events": events or [], "errors": errors or [], "cut": cut or [],
            "unborn": unborn or []}


def _unborn(ctx, words):
    """A source that reads the network's repository, for a network with no repository yet
    (C957): ``_out(unborn=[words])``, or None when the repository exists. Decided by
    `repo.has_repository` (the folder's ``.git``, the header's test, C945), never by git's
    words: its first commit makes the repository, so there is nothing to read yet, which is a
    state, not a failure. Any other failure stays an error, naming git's."""
    from modules.nsot import repo as R

    return None if R.has_repository(ctx["ref"].repo_dir) else _out(unborn=[words])


def about(event: dict, device: str) -> bool:
    """Whether *event* is about *device*: named, or one for every device of the list."""
    devices = event.get("devices") or []
    return device in devices or "*" in devices


def _mine(ctx, device: str) -> bool:
    """A row about *device*, from a store that is the NETWORK'S OWN (its repository, its receipts,
    its runs), belongs to this read: the device asked for, or any of the list's. *members* None
    (a caller that passed none) filters no device out of the network's own records."""
    if ctx["device"]:
        return device == ctx["device"]
    return ctx["members"] is None or device in ctx["members"]


#: The stores every network SHARES whose rows name a device and no network (each with why), so
#: the network's own devices are the only way to tell its rows (C1028). Their sources ask
#: `_ours`, never `_mine`: an empty network has none of their rows, never everyone's.
SHARED_BY_DEVICE = {
    "rotation": "the rotation and save record (`rotation_audit.jsonl`): one file for the "
                "installation, each row naming its device and no network (C361)",
    "acknowledgements": "the acknowledgement record: one file for the installation, a row "
                        "naming its devices (or an alert's address) and no network, or a row "
                        "about the installation itself (a scheduled job's, C3140), on every "
                        "network's History",
    "reveals": "the reveal record: a row recorded before reveals named their network names "
               "only its device",
    "restart_windows": "the planned-restart windows: a window declared with no network names "
                       "only its devices (one naming every device, `*`, is every network's)",
    "host_keys": "the host-key windows' summaries: one closed with no network names only its "
                 "devices",
    "heartbeat_windows": "the heartbeat windows' re-measures (`heartbeat_rules.jsonl`): one "
                         "file for the installation, each naming its devices' windows and no "
                         "network",
}


def _ours(ctx, device: str, at=None) -> bool:
    """A row about *device* from a store every network shares (`SHARED_BY_DEVICE`), naming no
    network: the network's only when *device* is one of its own (`inventory`, always a set:
    an empty network has none, and an inventory that could not be read has none, said as an
    error). C1028: W2 walk, with no devices, drew Default's persists and rotations.

    A row dated *at* about a device this network has since RETIRED is still its own when the
    retirement (the retire commit in this network's repository) is at or after the row
    (C1206: W4, a retired device's rotations and saves left its network's History while the
    device filter still drew them). A row after the retirement is a later device's of that
    name, never the retired one's, so it is the network's only by the inventory."""
    if ctx["device"]:
        return device == ctx["device"]
    # A source called alone, with no `timeline` context: the members it was given, else none.
    inventory = ctx["inventory"] if "inventory" in ctx else ctx.get("members")
    if device in (inventory or ()):
        return True
    return at is not None and bool(device) and _retired_here(ctx, device, at)


def _retired_here(ctx, device: str, at) -> bool:
    """Was *device* retired from this network at or after *at* (`retire.before_retirement`)?
    The network's retirements are read once per context; none when it has no ``ref``."""
    from modules.nsot import retire

    if "retired" not in ctx:
        ref = ctx.get("ref")
        try:
            ctx["retired"] = retire.retirements(ref.name) if ref is not None else {}
        except Exception:                             # noqa: BLE001 (no retirement read: none)
            log.warning("history: the retirements of %s could not be read", ref, exc_info=True)
            ctx["retired"] = {}
    return retire.before_retirement(ctx["retired"], device, at)


def _inventory(ref, members, device: str) -> tuple:
    """``(names, error)``: the network's devices, for `_ours`. The *members* its caller read,
    else the device asked for (a device's own view), else its inventory read once here. An
    inventory that cannot be read is no devices, and says so: never every network's."""
    if members is not None:
        return set(members), ""
    if device:
        return {device}, ""
    try:
        from modules.device import load_saved_devices

        return {d.get("hostname", "") for d in load_saved_devices(ref.csv_path)
                if d.get("hostname")}, ""
    except Exception as exc:                          # noqa: BLE001 (said on the page)
        return set(), (f"the network's inventory could not be read ({type(exc).__name__}: "
                       f"{exc}): the records every network shares (rotations, saves, "
                       "acknowledgements) are not drawn, since which are this network's "
                       "cannot be told")


def _recent(ctx, at) -> bool:
    """Within the read's window: at or after *since* (the Since filter), and at or before
    *until* (the place a page starts, 15.14 part B: Load more's cursor or a jumped-to day).
    A source that asks this BEFORE its newest-N cut reads its rows older than the cursor, so
    its cut never hides an older record from the next page."""
    if ctx.get("since") is None and ctx.get("until") is None:
        return True
    t = epoch(at)
    if ctx.get("since") is not None and t < ctx["since"]:
        return False
    return ctx.get("until") is None or t <= ctx["until"]


def _newest_within(ctx, rows: list, slack_s: float) -> list:
    """*rows*, NEWEST first, those `_recent` keeps: read from the newest back only until one
    stamped *slack_s* before the window's start, for a record in time order to within
    *slack_s* (the AI calls record, `calls.ORDER_SLACK_S`), where every older row is outside
    the window too. Each build of History read every AI call ever made to keep a fortnight's
    (29,375 of 40,155 rows parsed for their time, about 0.2 s of the timeline's, on the host,
    2026-12-22). A row whose time does not read is left out as `_recent` leaves it, and never
    stops the read."""
    since = ctx.get("since")
    if since is None:
        return [r for r in rows if _recent(ctx, r.get("at"))]
    out, floor, until = [], since - slack_s, ctx.get("until")
    for r in rows:
        t = epoch(r.get("at"))
        if 0 < t < floor:
            break
        if t >= since and (until is None or t <= until):     # `_recent`'s, its time read once
            out.append(r)
    return out


# ---------------------------------------------------------------------------- git records

_FIELD, _RECORD, _END = "\x1f", "\x1e", "\x1d"
_HEAD = _FIELD.join(["%H", "%cI", "%(trailers:key=Source,valueonly)",
                     "%(trailers:key=Actor,valueonly)",
                     "%(trailers:key=Devices,valueonly,separator=%x2c)",
                     "%(trailers:key=Device-Name,valueonly,separator=%x2c)",
                     "%(trailers:key=Devices-Measured,valueonly,separator=%x2c)",
                     "%(trailers:key=Baseline,valueonly)", "%s",
                     "%(trailers:key=Actor-Verified,valueonly)", "%D",
                     # Feature 7's part 2: an intent commit drafted in words names its call.
                     "%(trailers:key=AI-Call,valueonly)",
                     # C1819: whether each device's capture matched its intent, and how the
                     # device's log says a departing one was changed (one value per device).
                     "%(trailers:key=Intent-Match,valueonly)",
                     "%(trailers:key=Out-Of-Band,valueonly,separator=%x1c)",
                     # C3698: a plan's step names the plan's run, and whose proposal it was.
                     "%(trailers:key=Plan-Run,valueonly)", "%(trailers:key=Proposed-By,valueonly)"])
_PATH = re.compile(r"^(golden|host_vars)/([^/]+)\.(cfg|yml)$")


# ── C3166: the repository's reads kept while nothing in it moves ───────────────────────────
# History's git sources ran 7 `git log`s a load, 0.58 s of a 1.77 s warm load of Default's
# timeline on the host (2026-12-17), on every load and every live redraw. What a `git log`
# prints is fixed by the commits it reaches and the refs it names (`%D`), so its answer is kept
# keyed by the sha256 of the repository's HEAD and every ref (`git show-ref --head`, about
# 20 ms) and the arguments: a commit, a moved branch or a new tag changes the key, and the read
# runs again.
# Readers take what is committed, so nothing uncommitted is in any answer.

#: How many answers are kept in a process (the least recently used go first), and the largest
#: answer kept (a bigger one is read again each time).
GIT_KEPT_MAX = 64
GIT_KEPT_BYTES = 4 * 1024 * 1024

_git_kept = {}
_git_kept_lock = threading.Lock()


def _refs(repo_dir: str) -> str:
    """The repository's HEAD and every ref, as `git show-ref --head` prints them, or "" when
    it cannot say (an unborn repository, an error): then nothing is kept."""
    from modules.nsot import repo as R

    if not R.has_repository(repo_dir):
        return ""                              # unborn: no source asks git (`_unborn`)
    rc, out, _err = R.git(repo_dir, "show-ref", "--head")
    return out if rc == 0 and out else ""


def _git(ctx, *args):
    """``R.git(ctx's repository, *args)``, its answer kept while the repository's refs are
    those *ctx* read (`_refs`: `timeline` reads them once a load; a *ctx* without them reads
    them here)."""
    from modules.nsot import repo as R

    repo_dir = ctx["ref"].repo_dir
    if "refs" not in ctx:
        ctx["refs"] = _refs(repo_dir)
    if not ctx["refs"]:
        return R.git(repo_dir, *args)
    key = (repo_dir, hashlib.sha256(ctx["refs"].encode()).hexdigest(), args)
    with _git_kept_lock:
        got = _git_kept.pop(key, None)
        if got is not None:
            _git_kept[key] = got                  # the most recently used, last
            return got
    got = R.git(repo_dir, *args)
    if got[0] == 0 and len(got[1] or "") <= GIT_KEPT_BYTES:
        with _git_kept_lock:
            _git_kept[key] = got
            while len(_git_kept) > GIT_KEPT_MAX:
                _git_kept.pop(next(iter(_git_kept)))
    return got


def _log(ctx, paths, *extra, follow=False, count=None):
    """ONE bounded `git log` with each commit's files: ``(rows, error)``, newest first. Each row
    is ``{"sha", "at", "source", "actor", "devices_trailer", "measured", "baseline",
    "subject", "files": [(status, path, old_path)]}``."""
    count = count or ctx["limit"] + 1
    since = [f"--since=@{int(ctx['since'])}"] if ctx["since"] is not None else []
    # The page's place (15.14 part B): git keeps the commits at or before it, before the count.
    if ctx.get("until") is not None:
        since.append(f"--until=@{int(ctx['until'])}")
    if follow:
        # ONE device's file followed across renames, as `golden_history` did; git refuses
        # --follow with --full-diff (2.53), so a second bounded read takes those commits' whole
        # file lists, which the fleet's read sees too (the two views must agree).
        rc, out, err = _git(ctx, "log", f"--max-count={count}", "--follow",
                             "--format=%H", *since, *extra, "--", *paths)
        if rc != 0:
            return [], (err or out or "").strip()
        shas = [s for s in (out or "").split() if re.fullmatch(r"[0-9a-f]{40}", s)]
        if not shas:
            return [], ""
        rc, out, err = _git(ctx, "log", "--no-walk", "-M", "--name-status",
                             f"--format={_RECORD}{_HEAD}{_END}", *shas)
    else:
        rc, out, err = _git(ctx, "log", f"--max-count={count}", "-M",
                             "--name-status", f"--format={_RECORD}{_HEAD}{_END}", *since, *extra,
                             *(["--", *paths] if paths else []))
    if rc != 0:
        return [], (err or out or "").strip()
    rows = []
    for chunk in (out or "").split(_RECORD):
        if not chunk.strip():
            continue
        # A trailer's value ends with a newline, so the header ends with its own separator.
        head, _sep, rest = chunk.partition(_END)
        parts = [p.strip() for p in head.split(_FIELD)]
        if len(parts) < 11:
            continue
        files = []
        for line in rest.splitlines():
            cols = line.split("\t")
            if len(cols) >= 2:
                files.append((cols[0], cols[-1], cols[1] if len(cols) == 3 else ""))
        split = lambda s: {x.strip() for x in s.split(",") if x.strip()}    # noqa: E731
        rows.append({"sha": parts[0], "at": parts[1], "source": parts[2].strip(),
                     "actor": parts[3].strip(),
                     "devices_trailer": split(parts[4]) | split(parts[5]),
                     "measured": split(parts[6]), "baseline": parts[7].strip(),
                     "subject": parts[8], "files": files,
                     "who": _commit_who(parts[2].strip(), parts[3].strip(), parts[9].strip(),
                                        parts[15].strip() if len(parts) > 15 else ""),
                     "plan_run": parts[14].strip() if len(parts) > 14 else "",
                     "verified": parts[9].strip(),
                     "tags": [d.strip()[len("tag: "):] for d in parts[10].split(",")
                              if d.strip().startswith("tag: ")],
                     "ai_call": parts[11].strip() if len(parts) > 11 else "",
                     "intent_match": parts[12].strip() if len(parts) > 12 else "",
                     "out_of_band": [v.strip() for v in parts[13].split("\x1c") if v.strip()]
                     if len(parts) > 13 else []})
    return rows, ""


# ---------------------------------------------------------------------------- a commit's words
# (from modules/fleet_history.py, folded in with C369: one module owns History)

#: How an ``Actor-Verified:`` value is said beside the actor.
VERIFIED_WORDS = {"access": "", "host-shell": "host login, not verified",
                  "policy": "by the policy they confirmed",
                  "local-account": "local account, kit",
                  "none": "not verified", "": "before verification was recorded"}


def actor_words(actor: str, verified: str) -> dict:
    """``{"who", "how"}``: the actor, and how it was established."""
    return {"who": actor or "nobody recorded", "how": VERIFIED_WORDS.get(verified, verified)}


def record_how(rec: dict) -> str:
    """How a stored record's person was established, in History's words (a verified sign-in
    says nothing more): the retired record's "Retired by" (C1300)."""
    rec = rec or {}
    return actor_words(rec.get("actor") or "", rec.get("verified") or "")["how"]


def baseline_words(decision: str, tags: list, source: str = "") -> dict:
    """``{"state", "words", "tag"}`` for the Baseline column: earned (its tag),
    not taken (a deploy that did not cover the network, or a heal's commit, which decides
    nothing for the network: `repo.network_decision`, C3165, the one reading Needs
    attention's row shares), denied (and why), unrecorded (a tag on a commit that recorded
    nothing), or none. *source* is the commit's `Source:`."""
    tag = next((t for t in tags if t.startswith("baseline/")), "")
    d = (decision or "").strip()
    if d == "earned":
        return {"state": "earned", "words": "earned", "tag": tag}
    if d.startswith("denied"):
        from modules.nsot.repo import network_decision, not_targeted_only

        if not network_decision(source, d):
            return {"state": "not_taken", "tag": tag,
                    "words": "not taken: a heal decides nothing for the network"}
        why = d.partition(":")[2].strip()
        # Not taken only when not covering the network is ALL it says (C885's one reading).
        n = not_targeted_only(why)
        if n:
            return {"state": "not_taken", "words": f"not taken: {n} not targeted", "tag": tag}
        m = re.search(r"\(([^)]*skipped)\)", why)
        from modules.nsot.repo import reason_words
        return {"state": "denied", "words": "denied: " + (m.group(1) if m else
                                                          reason_words(why))[:80],
                "tag": tag}
    if tag:
        return {"state": "unrecorded", "words": "not recorded", "tag": tag}
    return {"state": "", "words": "", "tag": ""}


def baseline_detail(decision: str, tags: list, source: str = "") -> str:
    """The Baseline line of a row's record (the operator, 2026-11-13, C3400: "draw the details
    by the corrected rule too"): the decision read as its Baseline column reads it
    (`baseline_words`, the one reading Needs attention shares), so the details say the
    title's cause first, then the recorded reasons in the words a save writes now
    (`repo.reason_words`: never "1 of an unstated number"). A heal's denial, recorded before a
    heal stopped recording one, is "not taken" with its reasons named as what that commit
    recorded; the record is not changed."""
    from modules.nsot.repo import reason_words

    b = baseline_words(decision, tags, source)
    d = (decision or "").strip()
    if not d.startswith("denied"):
        return b["words"] or d
    why = reason_words(d.partition(":")[2].strip()) or "no reason recorded"
    if b["state"] == "denied":
        return f"denied: {why}"
    if b["words"].endswith("not targeted"):
        return f"{b['words']} ({why})"
    return (f"{b['words']}. Its commit recorded this before a heal stopped recording a "
            f"decision: {why}")


def diff(repo: str, sha: str, max_lines: int = 400, git=None) -> dict:
    """One commit's change, MASKED (C77), for the row a person opens:
    ``{"ok", "stat", "text", "cut", "error"}``."""
    from modules.nsot import repo as R
    from modules.redact import redact_text

    git = git or R.git
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha or ""):
        return {"ok": False, "error": f"{sha!r} is not a commit id", "stat": "", "text": "",
                "cut": False}
    rc, out, err = git(repo, "show", "--format=", "--stat", "--patch", sha)
    if rc != 0:
        return {"ok": False, "error": f"the commit could not be read: {(err or '').strip()}",
                "stat": "", "text": "", "cut": False}
    lines = redact_text(out or "").splitlines()
    return {"ok": True, "error": "", "text": "\n".join(lines[:max_lines]),
            "cut": len(lines) > max_lines, "stat": ""}


#: A block larger than this is drawn folded, its size said (15.14: "a large prompt is
#: collapsed, with a note of its size").
AI_BLOCK_FOLD = 4000
_BLOCK = re.compile(r'<(context|data) name="([^"]+)">\n(.*?)\n</\1>', re.S)


STOP_WORDS = {"end_turn": "the model finished its answer",
              "max_tokens": "cut off at the most tokens out: the answer is incomplete",
              "refusal": "the model declined"}


def ai_call(call_id: str) -> dict:
    """One AI call's prompt as it was sent and its answer as received, for the row a person
    opens (15.14; the operator, 2026-10-26: "the exact wording of the prompt that was given
    and the exact structured response", as a commit's change window): ``{"ok", "error",
    "meta", "sent", "received", "raw"}``. *sent* is each part of the request in the order it
    left the host (the instructions, then each context and data block by its name), each
    ``{"name", "text", "size", "fold"}``; *received* the answer, laid out for reading when it
    is JSON, else as it came; *raw* the answer's bytes as recorded. All of it is the record's
    own masked text, masked again here on the way out: the unmasked prompt never left the host
    and is never stored."""
    import json as _json

    from modules.ai import calls
    from modules.redact import redact_text

    if not re.fullmatch(r"ai-[0-9a-f]{16}", call_id or ""):
        return {"ok": False, "error": f"{call_id[:40]!r} is not an AI call's id"}
    got = calls.find(call_id)
    if got["state"] != "ok":
        return {"ok": False, "error": ("the record of AI calls could not be read: "
                                       f"{got['error']}" if got["state"] == "unreadable" else
                                       f"no AI call {call_id} is recorded")}
    r = got["row"]
    body = r.get("request") or {}

    from modules import display_names

    def names(text):
        """Whether *text* names a person by their identity (board E2a): such a part is the
        record exactly as sent, so it is drawn folded, a collapsed record, never rewritten."""
        return bool(display_names.EMAIL.search(text or ""))

    def part(name, text):
        text = redact_text(text or "")
        return {"name": name, "text": text, "size": len(text), "names": names(text),
                "fold": len(text) > AI_BLOCK_FOLD or names(text)}
    sent = []
    for block in body.get("system") or []:
        text = block.get("text") or ""
        blocks = _BLOCK.findall(text)
        if blocks:
            sent += [part(f"{kind}: {name}", inner) for kind, name, inner in blocks]
        else:
            sent.append(part(f"the instructions ({r.get('prompt', '?')})", text))
    for m in body.get("messages") or []:
        content = m.get("content") if isinstance(m.get("content"), str) else ""
        blocks = _BLOCK.findall(content)
        sent += ([part(f"{kind}: {name}", inner) for kind, name, inner in blocks]
                 or [part(m.get("role", "user"), content)])
    raw = redact_text(r.get("response") or "")
    try:
        received = _json.dumps(_json.loads(raw), indent=2, ensure_ascii=False)
    except ValueError:
        received = raw
    # Only what the row's record above does not already say (its model, prompt, schema,
    # tokens, cost and verdict): the request's bound and thinking, and why the answer ended.
    stop = r.get("stop_reason") or ""
    meta = [("Most tokens out", body.get("max_tokens")),
            ("Thinking", (r.get("thinking") or "the model's default") if body else ""),
            ("Stopped", STOP_WORDS.get(stop, stop))]
    # What Copy gives for Sent (C3839): every part in the order it left the host, each under
    # its name, the same masked text the parts draw.
    sent_text = "\n\n".join(f"── {p['name']} ──\n{p['text']}" for p in sent)
    return {"ok": True, "error": "", "meta": [(k, v) for k, v in meta if v not in (None, "")],
            "sent": sent, "sent_text": sent_text,
            "received": received, "raw": raw, "received_names": names(received),
            "not_sent": not body, "verdict": r.get("verdict") or "", "id": call_id}


def _who(actor: str, verified: str) -> str:
    """The actor, with how it was established when that is not a verified sign-in: "alex (host
    login, not verified)". The line draws the name; the detail draws it whole."""
    w = actor_words(actor, verified)
    return w["who"] + (f" ({w['how']})" if w["how"] else "")


def _commit_who(source: str, actor: str, verified: str, proposed: str = "") -> str:
    """A commit's who: a heal's commit (`Source: heal_to_intent`, routes.deploy.HEAL_SOURCE,
    made as the policy, `Actor-Verified: policy`) in the one attribution every row of a heal
    reads (C3174, `run_card.recorded_by`), never "<setter> (by the policy they confirmed)"; a
    step of a plan the AI proposed (*proposed*, its ``Proposed-By:``) by whom it was asked for
    and approved (C3698); every other commit as `_who` says it."""
    from routes.deploy import HEAL_SOURCE

    if source == HEAL_SOURCE and verified == "policy":
        from modules.heal import run_card

        return run_card.recorded_by(actor)
    if proposed:
        from modules import plan_engine

        asked = plan_engine.proposed_of(proposed)
        if asked:
            how = actor_words(actor, verified)["how"]
            return (plan_engine.by_words({"actor": actor, "proposed": asked})
                    + (f" ({how})" if how else ""))
    return _who(actor, verified)


def _known_wrong(sha: str) -> str:
    """Why a commit's record is known to be wrong (record_exceptions), or "". The table's
    reason is `why` (C363: reading `reason`, which no exception has, drew none)."""
    from modules.nsot.record_exceptions import exception_for
    exc = exception_for(sha) or {}
    return exc.get("why", "") if isinstance(exc, dict) else ""


def _from_commit(r, kind, what, devices, **kw):
    """A commit's event: its person and how established, and a known-wrong record marked."""
    why = _known_wrong(r["sha"])
    e = _event(r["at"], kind, what, devices, who=r["who"], detail=kw.pop("detail", r["subject"]),
               sha=r["sha"], marks=["record known wrong"] if why else [], **kw)
    # Its Actor-Verified value, for the window's identity line (7.5): "" on a commit made
    # before the trailer existed.
    e["verified"] = r.get("verified", "")
    if why:
        e["exception"] = why
    # A change drafted in words (feature 7, part 2) links back to the AI call that drafted it,
    # as the call's row links to what it produced: one id, read from the commit's own trailer.
    if r.get("ai_call") and re.fullmatch(r"ai-[0-9a-f]{16}", r["ai_call"]):
        e["from_call"] = r["ai_call"]
    if r.get("plan_run"):
        e["record"].append(("Plan", f"a step of run {r['plan_run']}"))        # C3698
    return e


#: The identity line's words for each Actor-Verified value other than a verified sign-in.
#: ``policy`` (board H, H6): a job acting on a standing policy a verified person confirmed by
#: its fingerprint, its actor that person (`identity.carried_policy`): counted under its own
#: words, never as not verified, and never as a sign-in.
IDENTITY_KINDS = (("host-shell", "host login"), ("none", "not verified"),
                  ("policy", "by the policy a verified person confirmed"),
                  # C3002: the installation's one local account (`identity.LOCAL_ACCOUNT`,
                  # modules/local_account.py), a sign-in as the proxy's is.
                  ("local-account", "signed in with the local account"),
                  ("", "before verification was recorded"))
#: The values that are an identity a person established: a sign-in (the access proxy's or the
#: local account's), or a policy they confirmed.
ESTABLISHED = ("access", "local-account", "policy")


#: The kinds whose failure is a mark on the row (a stopped or failed run), not its outcome.
_MARKED_KINDS = ("rotation", "persist", "onboarding", "reload")
#: An update row's outcomes that are not a failure (C901, W1: a successful update drew red):
#: the app updated, or still running, and a wait for CI asked for, ended by a person, or
#: overtaken by a newer release or by main, with nothing changed and nothing gone wrong
#: (`update_op.OUTCOME_WORDS`, `wait_end_words`). A partial update, a roll back, a refusal and
#: a wait CI never passed stay red.
_UPDATE_OK = ("confirmed", "done", "ok", "updated", "running", "waiting", "requested",
              "stopped", "superseded", "not_on_main")


def failed(e: dict) -> bool:
    """Whether a timeline row records something that went wrong: its kind's badge is drawn red
    on the row (_timeline.html) and its hour counts as failed on Activity's bars (the UX fork's
    step 12b). One rule for both, so a bar's red and the rows under it never disagree."""
    kind, outcome, marks = e.get("kind"), e.get("outcome") or "", e.get("marks") or []
    return bool(
        (kind == "receipt" and outcome and outcome != "deployed")
        or (kind == "receipt" and "NOT verified" in marks)       # never green over it (C1661)
        or (kind in _MARKED_KINDS and ("failed" in marks or "stopped" in marks))
        or (kind == "restart" and outcome == "crash")
        or (kind == "update" and outcome and outcome not in _UPDATE_OK)
        or (kind == "breakglass" and outcome == "not_intact")
        or (kind == "netbox" and outcome in ("failed", "partial"))
        or (kind == "grafana" and outcome == "failed")
        or (kind == "ai_call" and outcome and outcome != "ok")
        or (kind == "ai_read" and outcome in ("refused", "failed"))
        or (kind == "heal" and outcome in ("rolled_back", "failed", "interrupted")))


def identity(events) -> dict:
    """The 7.5 line for the commits in *events* (the window the filters draw): ``{commits,
    verified, policy, others: [(words, n)], unverified}``. *verified* counts sign-ins,
    *policy* the commits made under a confirmed policy, and *unverified* the rest. A value
    the table does not name counts as not verified."""
    # One commit can be two events (a Save All's measurement and its baseline decision, the
    # same sha; measured on the host 2026-10-11): each commit is counted once.
    seen, commits = set(), []
    for e in events:
        if "verified" in e and (e.get("sha") or id(e)) not in seen:
            seen.add(e.get("sha") or id(e))
            commits.append(e)
    counts = {}
    named = {"access"} | {k for k, _w in IDENTITY_KINDS}
    for e in commits:
        v = e["verified"] if e["verified"] in named else "none"
        counts[v] = counts.get(v, 0) + 1
    return {"commits": len(commits), "verified": counts.get("access", 0),
            "policy": counts.get("policy", 0),
            "others": [(w, counts.get(k, 0)) for k, w in IDENTITY_KINDS],
            "unverified": len(commits) - sum(counts.get(k, 0) for k in ESTABLISHED)}


def _renames(ctx, folder):
    """``([(epoch, sha, old, new)], error)``: every rename under *folder*, newest first, in ONE read.
    Both views attribute a commit by these, so a device's view (which follows one file and never
    sees another device's rename) and the fleet's name the same devices."""
    rc, out, err = _git(ctx, "log", "-M", "--diff-filter=R", "--name-status",
                         f"--format={_RECORD}%ct %H", "--", f"{folder}/")
    if rc != 0:
        return [], (err or out or "").strip()
    found = []
    for chunk in (out or "").split(_RECORD):
        lines = [l for l in chunk.strip().splitlines() if l.strip()]
        head = lines[0].split() if lines else []
        if len(head) != 2 or not head[0].isdigit():
            continue
        for line in lines[1:]:
            cols = line.split("\t")
            o, n = (_PATH.match(cols[1]), _PATH.match(cols[2])) if len(cols) == 3 else (None, None)
            if o and n and o.group(1) == n.group(1) == folder:
                found.append((int(head[0]), head[1], o.group(2), n.group(2)))
    return found, ""


def _named(rows, folder, renames):
    """Each row's devices under *folder* (golden, host_vars), by the name each file has NOW: a
    commit older than a rename is attributed to the new name, as `git log --follow` follows one
    device's file (C369: one reader, so a device's view and the fleet's must agree)."""
    for r in rows:
        t = epoch(r["at"])
        names = set()
        for _status, path, _old in r["files"]:
            m = _PATH.match(path)
            if not m or m.group(1) != folder:
                continue
            name = m.group(2)
            for tr, sha, old, new in reversed(renames):   # oldest first
                # Older than the rename: git's time is to the second, so a commit in the same
                # second counts as older unless it is the rename itself.
                if (tr > t or (tr == int(t) and r["sha"] != sha)) and name == old:
                    name = new
            names.add(name)
        r["named"] = names
    return rows


def _change_verb(r: dict, folder: str, verb: str) -> str:
    """What a commit did to *folder*'s files, from its own file statuses (C367): "renamed"
    when each is a pure rename (git's R100), "removed" when each is a deletion (an abandoned
    onboarding's, a restore's un-onboarding), else *verb*."""
    mine = [s for s, path, _old in r.get("files") or ()
            if (_PATH.match(path) or [None, None])[1] == folder]
    if mine and all(s == "R100" for s in mine):
        return "renamed"
    if mine and all(s == "D" for s in mine):
        return "removed"
    return verb


def _departure_marks(r: dict, devices, device: str) -> list:
    """A golden commit that recorded a device departing from its intent, marked (C1819, the
    operator's Walk 3: a capture that took in an out-of-band change read as any other):
    "captured, differs from intent (1 line in intent not on the device, 1 line on the device
    not in intent); changed out-of-band, by console per SYS-5-CONFIG_I".
    From the commit's own `Intent-Match:` and `Out-Of-Band:` trailers (`out_of_band`), so
    nothing is read per row. A device's view marks that device; the fleet's names each."""
    from modules.nsot import out_of_band as OOB
    from modules.nsot.intent_match import said

    off = OOB.departures(r.get("intent_match", ""))
    how = OOB.named(r.get("out_of_band") or [])
    verb = "captured" if r.get("source") in OOB.CAPTURE_SOURCES else "recorded"
    marks = []
    for d in sorted(devices):
        if d not in off or (device and d != device):
            continue
        mark = f"{verb}, differs from intent ({said(off[d])})"
        if d in how:
            mark += f"; changed out-of-band, {OOB.short(how[d])}"
        marks.append(mark if device else f"{d} {mark}")
    return marks


def _commit_source(folder, kind, words):
    def source(ctx):
        unborn = _unborn(ctx, f"the {words} history")
        if unborn:
            return unborn
        ext = "cfg" if folder == "golden" else "yml"
        paths = [f"{folder}/{ctx['device']}.{ext}"] if ctx["device"] else [f"{folder}/"]
        rows, err = _log(ctx, paths, follow=bool(ctx["device"]))
        if err:
            return _out(errors=[f"the {words} history could not be read: {err}"])
        renames, err = _renames(ctx, folder)
        if err:
            return _out(errors=[f"the {words} history's renames could not be read: {err}"])
        rows = _named(rows, folder, renames)
        events = []
        for r in rows[:ctx["limit"]]:
            # A row names EVERY device it is about, and is kept when one is the one asked for:
            # a device's view and the fleet's must be the same rows (C369). --follow only finds
            # the candidates; it also follows a new file into a near-identical OTHER device's
            # history, which the commit's own files then refuse.
            devices = r["named"]
            if not any(_mine(ctx, d) for d in devices):
                continue
            what = (f"Saved config {_change_verb(r, folder, 'recorded')} "
                    f"({r['source'] or 'no Source: trailer'})" if kind == "golden"
                    else "Intent " + _change_verb(r, folder, "committed")
                    + (f" ({r['source']})" if r["source"] else ""))
            marks = _departure_marks(r, devices, ctx["device"]) if kind == "golden" else []
            e = _from_commit(r, kind, what, devices,
                             record=[("Commit", r["sha"][:12]), ("Source", r["source"]),
                                     ("By", r["who"])]
                             + ([("Intent-Match", r.get("intent_match", "")),
                                 ("Out-of-band", "; ".join(r.get("out_of_band") or []))]
                                if marks else []))
            e["marks"] += marks
            events.append(e)
        return _out(events, cut=[f"the {words} history's newest {ctx['limit']}"]
                    if len(rows) > ctx["limit"] else [])
    source.__name__ = folder
    return source


_golden = _commit_source("golden", "golden", "saved config")
_intent = _commit_source("host_vars", "intent", "intent")


def golden(ctx):
    """Each commit that recorded a golden, naming every device it recorded."""
    return _golden(ctx)


def intent(ctx):
    """Each commit that changed a device's committed intent, naming every device."""
    return _intent(ctx)


def measured(ctx):
    """A save that READ the device and changed no golden (a capture that found it unchanged, a
    Save All that measured it): its commit names it in `Devices-Measured:` and touches no
    `golden/<device>` file, so the golden history alone never shows it."""
    unborn = _unborn(ctx, "the saves that measured devices")
    if unborn:
        return unborn
    # No pathspec: a measurement that changed no file is an EMPTY commit, which `-- .` skips.
    rows, err = _log(ctx, [], "--grep=^Devices-Measured: ", count=ctx["limit"] * 4)
    if err:
        return _out(errors=[f"the saves that measured devices could not be read: {err}"])
    events = []
    for r in rows:
        devices = r["measured"] - r["devices_trailer"]
        if not any(_mine(ctx, d) for d in devices):
            continue
        events.append(_from_commit(r, "measured", f"Measured, saved config unchanged ({r['source']})",
                                 devices,
                                 record=[("Commit", r["sha"][:12]), ("Source", r["source"]),
                                         ("Fleet snapshot", baseline_detail(r["baseline"], r["tags"],
                                                                      r["source"])),
                                         ("By", r["who"])]))
        if len(events) >= ctx["limit"]:
            break
    return _out(events)


def fleet_commits(ctx):
    """The fleet's own commits: those that touch no device's golden or intent and measured no
    device (the monitoring profile, the templates, an IP SLA policy). About no one device, so a
    device's view has none."""
    if ctx["device"]:
        return _out()
    unborn = _unborn(ctx, "the repository's other commits")
    if unborn:
        return unborn
    # A reload's record commit is drawn as its reload (`reloads`), a set value's as its set
    # (`secret_values`), never a second row.
    rows, err = _log(ctx, [".", ":(exclude)golden", ":(exclude)host_vars",
                           ":(exclude).nsot/reloads.jsonl",
                           ":(exclude).nsot/secret_values.jsonl"])
    if err:
        return _out(errors=[f"the repository's other commits could not be read: {err}"])
    events = [_from_commit(r, "commit", r["subject"], [],
                         detail=f"{W.counted(len(r['files']), 'file')}: "
                                + ", ".join(p for _s, p, _o in r["files"][:6])
                                + (" …" if len(r["files"]) > 6 else ""),
                         record=[("Commit", r["sha"][:12]), ("Source", r["source"]),
                                 ("By", r["who"])])
              for r in rows[:ctx["limit"]] if not r["measured"]]
    return _out(events, cut=[f"the other commits' newest {ctx['limit']}"]
                if len(rows) > ctx["limit"] else [])


def decisions(ctx):
    """A Save All's baseline decision (its commit's `Baseline:` trailer): the fleet's record of
    whether every device was at its intent. About the list, so a device's view has none."""
    if ctx["device"]:
        return _out()
    unborn = _unborn(ctx, "the fleet snapshot decisions")
    if unborn:
        return unborn
    rows, err = _log(ctx, [], "--grep=^Baseline: ")
    if err:
        return _out(errors=[f"the fleet snapshot decisions could not be read: {err}"])
    events = []
    for r in rows[:ctx["limit"]]:
        b = baseline_words(r["baseline"], r["tags"], r["source"])
        events.append(_from_commit(r, "decision",
                                 f"Fleet snapshot {b['words'] or 'recorded'} "
                                 f"({r['source'] or 'no Source: trailer'})", [],
                                 outcome=b["state"],
                                 record=[("Commit", r["sha"][:12]),
                                         ("Fleet snapshot", baseline_detail(r["baseline"], r["tags"],
                                                                      r["source"])),
                                         ("Tag", b["tag"]),
                                         ("Measured", ", ".join(sorted(r["measured"]))),
                                         ("By", r["who"])]))
    return _out(events)


# ---------------------------------------------------------------------------- the stores

def _pair_words(pair) -> str:
    """A paired deploy's facts on one end's receipt (`receipts._pair_record`, masked there), in
    words for its History record (C1960): the link, its verify and why it rolled back; "" for a
    receipt of no paired deploy."""
    if not pair:
        return ""
    verify = pair.get("verify") or "not recorded"
    out = (f"the link {pair.get('link') or 'not recorded'}; its verify {verify}"
           + (f": {pair['verify_words']}" if pair.get("verify_words") else ""))
    if pair.get("rolled_back_for"):
        out += f"; rolled back for {pair['rolled_back_for']}"
    return out


def _intent_words(r: dict) -> str:
    """A receipt's intent commit in words (C1775): the commit; "not recorded" for a receipt
    written before the receipt recorded it (2026-10-26), never a blank; "not read" when it
    could not be read; and a restore's or re-apply's, which sends a golden, not intent."""
    if "intent_commit" not in r:
        return "not recorded (this receipt is from before the intent commit was recorded)"
    sha = r.get("intent_commit")
    if sha is None:
        return "none: a restore or re-apply sends a saved config, not intent"
    return sha[:12] if sha else "not read when the receipt was written"


def _verify_words(row: dict) -> dict:
    """How a receipt's verify ended, for its History row (C1661), from the receipt's own
    decision (`preview_confirm.verify_verdict`, the one the cards draw): ``short`` for the
    row's line ("verified", "NOT verified", "verify not run"), ``full`` for its record (each
    cause, masked, or why it did not run), ``failed`` for its mark. A run that sent nothing
    has no verify to say: all empty."""
    from modules.nsot import receipts as R
    from modules.pipeline import STAGE_WORDS
    from modules.preview_confirm import verify_verdict

    verdict = verify_verdict(row.get("checks") or {})
    if verdict["ran"]:
        return {"short": "verified" if verdict["ok"] else "NOT verified",
                "full": "; ".join(verdict["lines"]), "failed": not verdict["ok"]}
    if row.get("outcome") in R.NOTHING_SENT or R.skipped(row):
        return {"short": "", "full": "", "failed": False}
    stage = row.get("stage") or ""
    why = (f"the run ended at its {STAGE_WORDS[stage][0]} step" if stage in STAGE_WORDS
           else "its receipt records no verify")
    return {"short": "verify not run", "full": f"Verify not run: {why}", "failed": False}


def _plan_words(plan) -> str:
    """The approved plan a receipt was a step of, in words, "" for none (C3698)."""
    return (f"step {plan.get('step')} of {plan.get('title') or 'a plan'}, run {plan.get('run')}"
            if plan else "")


def receipts(ctx):
    """The deploy and restore receipts. Each text a row carries (its reason, a removed line, an
    authorised line and its reason, its source ref) is masked again on the way out: the rows
    are masked at write, and this is the second layer, as GET /deploy/receipts's was until it
    left with today's device page at 7.8 (P7-22, 2026-10-17). A row written before masking,
    or by hand, never draws a secret."""
    from modules import plan_engine as PE
    from modules.heal import run_card
    from modules.nsot import follow_up
    from modules import preview_confirm as PC
    from modules.nsot import receipts as R
    from modules.redact import redact_text

    def m(value):
        return redact_text(str(value)) if value not in (None, "") else ""

    # Read whole (as the reader parses the file either way) and kept to the read's window
    # BEFORE the newest-N cut (`_recent`), so a page's place reaches any depth (C1768: read by
    # count only, a page past the newest 3,200 receipts could not be reached).
    got = R.read(ctx["ref"].name, device=ctx["device"], limit=None)
    if got["state"] == "unreadable":
        return _out(errors=[f"the deploy receipts could not be read: {got.get('error', '')}"])
    events = []
    for r in [r for r in got.get("rows") or [] if _recent(ctx, r.get("at"))][:ctx["limit"]]:
        if not _mine(ctx, r.get("device", "")):
            continue
        pending = R.is_pending(r)
        removals = r.get("removals") or []
        rb = r.get("rollback") or {}
        verify = _verify_words(r)
        e = _event(r.get("at", ""), "receipt",
                   f"{R.past(r)}: "
                   f"{r.get('outcome', '?').replace('_', ' ')}"
                   + (f", {R.PENDING_WORDS}" if pending else ""), [r.get("device", "")],
                   # A heal's receipt is Mercury's work, under the policy its setter confirmed
                   # (the operator, 2026-11-12), in the one attribution every row of a heal
                   # reads (C3174, `run_card.recorded_by`), and counts the lines it re-applied.
                   who=(run_card.recorded_by(r.get("actor") or "")
                        if R.is_heal(r) else PE.by_words(r["plan"] | {"actor": r.get("actor")})
                        if (r.get("plan") or {}).get("proposed") else r.get("actor", "")),
                   # C1540: a run that stopped before its send says so, never its program's
                   # size as lines sent (a pre-apply refusal read "3 line(s) sent").
                   detail=(("nothing sent" if not R.row_sent(r) else
                            f"{W.counted(R.config_lines(r), 'line')} re-applied" if R.is_heal(r) else
                            f"{W.counted(r.get('program_lines', 0), 'line')} sent")
                           + (f"; {verify['short']}" if verify["short"] else "")
                           + (f"; {len(removals)} removed" if removals else "")
                           + (f"; {m(r['reason'])}" if r.get("reason") else "")),
                   sha=r.get("golden_commit", ""), outcome=r.get("outcome", ""),
                   marks=(["NOT verified"] if verify["failed"] else [])
                   + (["lines removed"] if removals else [])
                   + (["rolled back"] if rb.get("performed") else []),
                   record=[("Program", f"{W.counted(r.get('program_lines', 0), 'line')}, hash "
                                       f"{(r.get('program_hash') or '')[:12]}"),
                           ("Verify", verify["full"]),
                           # C1129: what verify read (its scope, before and after, the
                           # read-back) and the save to startup, the words the deploy card draws.
                           ("Verify read", "; ".join(PC.verify_words(r.get("checks")))),
                           ("Saved to startup", PC.saved_after(r)["words"]
                            if R.row_sent(r) else ""),
                           # C1481: the send's start and verify's pass, the row's own time
                           # being when its receipt was written.
                           ("Sent at", r.get("applied_at")),
                           ("Verified at", r.get("verified_at")),
                           ("Matches what was confirmed", {True: "yes", False: "NO"}.get(
                               r.get("matches_confirmed"))),
                           ("Removed", "; ".join(m(x.get("line")) for x in removals)),
                           # C1385: what the capture guard let through as new hardware.
                           ("New hardware", m(" ".join(PC.new_hardware_words(
                               r.get("new_hardware"))))),
                           ("Authorised", "; ".join(f"{m(a.get('line'))}: {m(a.get('reason'))}"
                                                    for a in r.get("authorised") or [])),
                           ("Rollback", (rb.get("state", "") + (f": {m(rb['detail'])}"
                                                                if rb.get("detail") else ""))
                            if rb.get("performed") else ""),
                           # C1129: what the rollback could not put back, masked again.
                           ("Rollback left", "; ".join(m(x) for x in rb.get("remaining") or [])),
                           # C60: what opened near it afterwards, and what was watching.
                           ("After it", m(follow_up.words(r))),
                           ("Plan", _plan_words(r.get("plan"))),
                           ("AI call", ((r.get("plan") or {}).get("proposed") or {}).get("call")),
                           ("Commit", (r.get("golden_commit") or "")[:12]),
                           ("Intent deployed", _intent_words(r)),
                           # C1960: a paired deploy's link, its verify and its rollback.
                           ("Paired deploy", _pair_words(r.get("pair"))),
                           ("Source ref", m(r.get("source_ref"))),
                           # A heal's receipt (board H, H6): the decision its step log keeps.
                           ("Heal decision", m((r.get("heal") or {}).get("decision")))])
        e["pending"] = pending
        # C1775: the intent commit it deployed, the link to it and back (`?commit=`).
        if re.fullmatch(r"[0-9a-f]{40}", str(r.get("intent_commit") or "")):
            e["intent_commit"] = r["intent_commit"]
        if R.has_card(r):
            # C3177: the run's own result card on its device's page, drawn from this receipt.
            e["card"] = {"device": r["device"], "list": ctx["ref"].name, "run": r["id"]}
        events.append(e)
    return _out(events, cut=[f"the receipts' newest {ctx['limit']}"]
                if len(got.get("rows") or []) >= ctx["limit"] else [])


def restarts(ctx):
    """Every restart, planned or not (the operator, 2026-10-02), with a person's acknowledgement
    of an unplanned one: it stays unplanned, marked acknowledged, by whom and why."""
    from modules import acknowledgements as _acks
    from modules import restarts as _restarts
    errors = []
    rs = _restarts.events(device=ctx["device"], list_name=ctx["ref"].name)
    if rs["state"] == "unreadable":
        errors.append(f"the restart record could not be read: {rs.get('error', '')}")
    limit = ctx["limit"]
    # The page's window before the newest-N cut (15.14 part B), so a cut hides no older row.
    found = [r for r in rs["rows"] if _recent(ctx, r.get("at", ""))]
    try:
        rows = _restarts.judged(found[:limit], _restarts.planned_rows())
    except RuntimeError as exc:
        errors.append(str(exc))
        rows = found[:limit]
    acks = _acks.read()
    if acks["state"] == "unreadable" and any(not r.get("planned") for r in rows):
        errors.append(f"the acknowledgement record could not be read: {acks.get('error', '')}")
    events, receipts_read = [], {}
    for r in rows:
        if not _mine(ctx, r.get("device", "")):
            continue
        # C3905: a change of Mercury's sent to the device around an unplanned restart is named.
        change = "" if r.get("planned") else _restarts.change_words(r, receipts_read)
        ack = None if r.get("planned") else _acks.covering(
            f"restarts:{r.get('list', '')}|{r.get('device', '')}|{r.get('at', '')}",
            r.get("at", ""), acks["rows"])
        e = _event(r.get("at", ""), "restart",
                   "Restarted as planned" if r.get("planned") else "Restarted unexpectedly",
                   [r.get("device", "")],
                   who=r.get("planned_by", "") or (ack or {}).get("by", ""),
                   detail=(("reason: " + r["reason"]) if r.get("reason") else
                           f"reason not read ({r.get('reason_error') or 'no answer'})")
                   + (f"; crash file {r['crash_file']}" if r.get("crash_file") else "")
                   + (f"; planned: {r['planned_why']}" if r.get("planned_why") else "")
                   + (f"; {change}" if change else ""),
                   outcome="crash" if r.get("crash_file") else
                   ("planned" if r.get("planned") else "unplanned"),
                   marks=[m for m, on in (("corrected", r.get("planned_correction")),
                                          ("acknowledged", ack),
                                          ("crash file", r.get("crash_file"))) if on])
        # C2971: an acknowledgement in force carries its Withdraw (a withdrawn one is not read
        # here: `acknowledgements.read` takes those in force, so the restart is unacknowledged).
        e["acknowledged"] = ({"by": ack.get("by"), "why": ack.get("why"), "at": ack.get("at"),
                              "withdraw": _acks.handle(ack)} if ack else None)
        e["correction"] = r.get("planned_correction", "")
        events.append(e)
    return _out(events, errors,
                [f"the restarts' newest {limit}"] if len(found) > limit else [])


def restart_windows(ctx):
    """Each planned-restart window declared for a device (or the whole list), whether or not a
    restart came: a reload that failed is a window with no restart."""
    from modules import restarts as _restarts
    try:
        rows = _restarts.planned_rows()
    except RuntimeError as exc:
        return _out(errors=[str(exc)])
    events = []
    for w in reversed(rows):
        devices = w.get("devices") or []
        if w.get("list") not in (ctx["ref"].name, None, "") or \
                not _recent(ctx, w.get("recorded_at") or w.get("from")):
            continue
        # A window naming this network is its own; one naming none is told by its devices.
        mine = _mine if w.get("list") else _ours
        if "*" in devices:
            devices = ["*"]
        elif not any(mine(ctx, d) for d in devices):
            continue
        # A window that restarts nothing (a deploy's links, C2751) is never called a restart.
        events.append(_event(w.get("recorded_at") or w.get("from"), "window",
                             ("Planned window declared (links taken down, nothing restarted)"
                              if w.get("restarts") is False else
                              "Planned-restart window declared")
                             + (" (a correction)" if w.get("correction") else ""), devices,
                             # With how they were verified (C3023), as a commit's who is.
                             who=_who(w.get("by", ""), w.get("by_verified", "")),
                             detail=w.get("why", ""),
                             marks=["correction"] if w.get("correction") else [],
                             record=[("From", iso(w.get("from"))), ("Until", iso(w.get("until"))),
                                     ("Devices", ", ".join(w.get("devices") or [])),
                                     ("Interfaces", ", ".join(w.get("interfaces") or [])),
                                     # Each link's far end the window covers (C2749, C2751).
                                     ("Far ends", ", ".join(
                                         f"{f['device']} {f.get('interface') or ''}".strip()
                                         for f in _restarts.far_ends_of(w))),
                                     ("Via", w.get("via")), ("Correction", w.get("correction")),
                                     # Ended early (C1389): when, by whom, why.
                                     ("Ended early", (f"{iso(w['ended_at'])} by "
                                                      + (_who(w["ended_by"],
                                                              w.get("ended_by_verified", ""))
                                                         if w.get("ended_by") else
                                                         "an unrecorded caller") + ": "
                                                      f"{w.get('ended_why', '')}"
                                                      + (f" (a correction: {w['ended_correction']})"
                                                         if w.get("ended_correction") else ""))
                                      if w.get("ended_at") else None),
                                     # As set, then as the end moved it (C1106).
                                     ("Grafana", "; ".join(x for x in (
                                         _restarts.silence_words(w["silence"])
                                         if w.get("silence") else "",
                                         _restarts.moved_words(w.get("ended_silences"))
                                         if w.get("ended_at") else "") if x))]))
        if len(events) >= ctx["limit"]:
            break
    return _out(events)


def fault_drills(ctx):
    """Each fault drill declared on a device of the network (modules/fault_drills.py; the
    operator's decision, 2026-11-11): who, the device, the fault expected and until when. A
    declaration silences, holds and explains nothing; its incident's own row says it was a
    drill. A drill ended early (`fault_drills.record_ended`) is a second row, "Fault drill
    ended", with who ended it and when."""
    from modules import fault_drills as FD
    from modules.redact import redact_text

    try:
        rows = FD.declared(ctx["ref"].name)
    except RuntimeError as exc:
        return _out(errors=[str(exc)])
    events = []
    for r in rows:
        # G7 (C3712): a drill exercise is one declaration over several devices.
        devs = [d for d in r.get("devices") or [r.get("device") or ""] if d]
        devs = [d for d in devs if _mine(ctx, d)]
        if not devs:
            continue
        what = "Fault drill exercise" if r.get("kind") == "exercise" else "Fault drill"
        on = ", ".join(devs)
        expects = redact_text(r.get("expects") or "")
        ended = iso(r.get("ended_at")) if r.get("ended_at") else ""
        if _recent(ctx, r.get("from")):
            events.append(_event(r.get("from"), "fault_drill",
                                 f"{what} declared on {on}: {expects}",
                                 devs, who=r.get("by", ""),
                                 detail=redact_text(r.get("reason") or ""),
                                 record=[("Declaration", r.get("id")),
                                         ("From", iso(r.get("from"))),
                                         ("Until", iso(r.get("until"))), ("Ended", ended),
                                         ("Expects", expects),
                                         ("Script", redact_text(r.get("script") or "")),
                                         ("Via", r.get("via"))]
                                 + ([("Preview", redact_text(r.get("preview") or ""))]
                                    if r.get("preview") else [])))
        if ended and _recent(ctx, r.get("ended_at")):
            events.append(_event(r.get("ended_at"), "fault_drill",
                                 f"{what} ended on {on}: {expects}",
                                 devs, who=r.get("ended_by", ""),
                                 record=[("Declaration", r.get("id")), ("Ended", ended),
                                         ("Its bound", iso(r.get("until"))),
                                         ("Via", r.get("ended_via"))]))
    events.sort(key=lambda e: e["at"], reverse=True)
    return _out(events[:ctx["limit"]])


#: A save's line (the device's own save, C362): its own words, never a rotation's.
SAVE_WORDS = {"persisted": "Persisted: the startup config carries the running credential",
              "saved_not_persisted": "Saved: the startup config does NOT carry a running "
                                     "credential line",
              "save_unverified": "Save not verified: it could not run or be read back"}
#: A rotation's rows, by phase: the rotation itself, its persistence chain, a recovery.
ROTATION_WORDS = {"rotate": "Rotation", "persist": "Rotation's persistence",
                  "recover": "Rotation recovery"}
#: A rotation state worded as what it is, where its own name reads as something else (C896:
#: "rotated persistence not attempted", the rotation's own row before its persistence runs,
#: read as a failure; the persistence's row follows it).
ROTATION_STATE_WORDS = {"rotated_persistence_not_attempted":
                        "rotated, its persistence the next step (its own row follows)"}


def rotation(ctx):
    """Persist, rotate and recover: the rotation record job health's row reads (C359: a
    persist was readable now and not later). A row names its network (`list`, C361) and is
    this network's only when it is this one and the device is ours; an older row names none,
    so the list's own devices (`members`) choose it, said on the row. A device's own save is
    kind `persist` and
    worded by ITS state (C362: a save recorded with a rotation's state read as a rotation); a
    row `record_exceptions` corrects is drawn as what is known, marked corrected, with what it
    recorded and why."""
    from modules.list_settings import same_network
    from modules.nsot import credential_rotation as cr

    def mine(r):
        if r.get("list") and not same_network(r["list"], ctx["ref"].name):
            return False
        return _ours(ctx, r.get("device", ""), r.get("at", ""))

    try:
        known_rows = cr.rotation_records_as_known()
        runs = cr.rotation_runs(known_rows)
        rows = [(r, run) for r, run in zip(known_rows, runs)
                if mine(r) and _recent(ctx, r.get("at", ""))]
    except OSError as exc:
        return _out(errors=[f"the rotation record could not be read: {exc}"])
    events = []
    for r, run in reversed(rows[-ctx["limit"]:]):
        state, phase = r.get("state", ""), r.get("phase", "")
        failed = r.get("failed_stage", "")
        save = state in cr.SAVE_STATES
        what = (SAVE_WORDS[state] if save else
                f"{ROTATION_WORDS.get(phase, phase or 'Rotation')}: "
                + (ROTATION_STATE_WORDS.get(state) or state.replace('_', ' ')
                   or 'no state recorded'))
        # C724: a scheduled rotation's rows say so, and whose policy ran it (its `via`).
        if not save and str(r.get("via") or "").startswith("scheduled rotation"):
            what = f"{r['via'][0].upper()}{r['via'][1:]}: {what[0].lower()}{what[1:]}"
        known = r.get("exception") or {}
        marks = (["failed"] if failed or state == cr.SAVE_NOT_PERSISTED else []) + (
            ["corrected"] if known else [])
        e = _event(r.get("at", ""), "persist" if save else "rotation", what, [r.get("device", "")],
                   who=r.get("actor", ""),
                   detail=(f"stopped at {failed}" if failed else "every stage passed")
                   + f"; via {r.get('via') or known.get('via') or 'not named'}"
                   + ("" if r.get("list") else "; an older row naming no network, matched "
                      "by the device's name alone"),
                   outcome=state, marks=marks,
                   record=[("Phase", phase), ("State", state)]
                   + ([("Recorded as", r.get("recorded_state", "")),
                       ("Corrected by", known.get("finding", ""))] if known else [])
                   + [("Via", r.get("via") or known.get("via") or "not named")]
                   + [(s.get("name", "?"), ("ok" if s.get("ok") else "FAILED")
                       + (f": {s['reason']}" if s.get("reason") else ""))
                      for s in r.get("stages") or []])
        if known:
            e["exception"] = known.get("why", "")
        if run:
            # C3177: the rotation's card, from its record, on its device's page; its
            # persistence's row opens the same one.
            e["card"] = {"device": r.get("device", ""), "list": ctx["ref"].name,
                         "run": run["id"]}
        events.append(e)
    return _out(events, cut=[f"the rotation record's newest {ctx['limit']}"]
                if len(rows) > ctx["limit"] else [])


def retries(ctx):
    """Each authorised retry of a change that was rolled back (gitignored, so no commit)."""
    from modules.nsot import hostvars
    rows = [r for r in hostvars.retry_log(ctx["ref"].repo_dir)
            if _mine(ctx, r.get("device", "")) and _recent(ctx, r.get("at", ""))]
    return _out([_event(r.get("at", ""), "retry", "Retry authorised after a rollback",
                        [r.get("device", "")], who=r.get("actor", ""), detail=r.get("reason", ""),
                        record=[("Reason", r.get("reason")), ("The rollback it lifted", r.get("note"))])
                 for r in reversed(rows[-ctx["limit"]:])])


def onboarding(ctx):
    """Onboarding's and adopt's runs (create, verify, abandon, adopt), from their run record."""
    from modules.nsot import onboard
    got = onboard.read_runs(ctx["ref"].repo_dir)
    if got["state"] == "unreadable":
        return _out(errors=[f"the onboarding runs could not be read: {got.get('error', '')}"])
    rows = [r for r in got["rows"] if _mine(ctx, r.get("device", ""))
            and _recent(ctx, r.get("at", ""))][:ctx["limit"]]
    events = [_onboarding_event(r) for r in rows]
    for r, e in zip(rows, events):
        if r.get("kind") == "verify" and r.get("device") in (
                ctx["inventory"] if "inventory" in ctx else ctx.get("members") or ()):
            # C3177: a Verify's card, from its record, on its device's page, once the device
            # has one (in the inventory); a pending device's page draws its last run itself.
            e["card"] = {"device": r["device"], "list": ctx["ref"].name, "run": onboard.run_id(r)}
    return _out(events)


def _onboarding_event(r: dict) -> dict:
    """One onboarding or adopt run's row."""
    return _event(r.get("at", ""), "onboarding",
                  f"{'Adopted' if r.get('kind') == 'adopt' else 'Onboarding ' + str(r.get('kind', 'run'))}"
                  f": {'done' if r.get('ok') else 'stopped'}", [r.get("device", "")],
                  who=r.get("actor", ""), detail=r.get("reason") or r.get("error") or "",
                  sha=r.get("golden_commit", ""), outcome="ok" if r.get("ok") else "failed",
                  marks=[] if r.get("ok") else ["stopped"],
                  record=[("Kind", r.get("kind")), ("Promoted", r.get("promoted")),
                          ("Saved config commit", (r.get("golden_commit") or "")[:12]),
                          ("Steps", "; ".join(_onboarding_step(s) for s in r.get("steps") or [])),
                          ("Remaining", "; ".join(_onboarding_step(x)
                                                  for x in r.get("remaining") or []))])


def _onboarding_step(s) -> str:
    """One recorded step in words: its name (the record keeps it as ``step``, C4599), and
    whether it ran, never the record's own dict."""
    if not isinstance(s, dict):
        return str(s)
    name = str(s.get("step") or s.get("name") or "a step").replace("_", " ")
    if "ok" not in s:
        return name
    if not s["ok"] and s.get("detail") == "did not run":
        return f"{name} did not run"
    return f"{name} {'ok' if s['ok'] else 'FAILED'}"


#: Acknowledged kinds another source draws on its own event (a restart's acknowledgement is a
#: mark on the restart), so this source does not draw them twice.
DRAWN_ELSEWHERE = ("restarts/unplanned",)

#: Needs attention's sources about the installation itself, no device's and no network's
#: (C3140): a row's id is `<source>:<key>` (`attention.row`), so an acknowledgement of one, or
#: its withdrawal, names no device, and every network's History lists it, as it lists the
#: installation's own records (`reader_restarts`); a device's timeline does not, as it keeps
#: only rows about its device (`_kept`'s `about`).
INSTALLATION_ROWS = ("scheduled_jobs", "job_health")


def _installation_row(r: dict) -> bool:
    """Whether acknowledgement *r* is of a row about the installation (`INSTALLATION_ROWS`)."""
    return str(r.get("row", "")).split(":", 1)[0] in INSTALLATION_ROWS


def _hosts_by_address(ref) -> dict:
    """The list's devices by management address, for an older acknowledgement that names an
    alert's `instance` and no device."""
    try:
        from modules.device import load_saved_devices
        return {(d.get("ip") or "").strip(): d.get("hostname", "")
                for d in load_saved_devices(ref.csv_path) if d.get("ip")}
    except Exception:                                # noqa: BLE001 - the record still reads
        return {}


def acknowledgements(ctx):
    """A person's acknowledgement of a row about a device, of EVERY kind acknowledged on Needs
    attention but a restart (drawn on the restart): a repeated authorisation, an interrupted
    operation, and an alert acknowledged within its measured band (C433, 2026-10-05: the
    first real one, s3's discards, was recorded and drawn nowhere). Its devices come from the
    record, or from its row (`acknowledgements.devices_of`)."""
    from modules import acknowledgements as _acks
    # C2971: the whole record, withdrawals and what they withdrew included; an acknowledgement
    # in force carries its Withdraw, one withdrawn says by whom, when and why.
    got = _acks.read(every=True)
    if got["state"] == "unreadable":
        return _out(errors=[f"the acknowledgement record could not be read: {got.get('error', '')}"])
    gone = _acks.withdrawn(got["rows"])
    hosts = None
    rows = []
    for r in got["rows"]:
        if r.get("kind") in DRAWN_ELSEWHERE or not _recent(ctx, r.get("at", "")):
            continue
        row_id = str(r.get("row", ""))
        if row_id.startswith("authorisations:") and not row_id.startswith(
                f"authorisations:{ctx['ref'].name}:"):
            continue
        if hosts is None and not r.get("devices") and row_id.startswith("grafana:"):
            hosts = _hosts_by_address(ctx["ref"])
        devices = [d for d in _acks.devices_of(r, hosts) if _ours(ctx, d, r.get("at", ""))]
        if devices:
            rows.append((devices, r))
        elif _installation_row(r):
            rows.append(([], r))
    events = []
    for devices, r in reversed(rows[-ctx["limit"]:]):
        what = r.get("what") or r.get("kind") or "a row"
        if r.get("kind") == _acks.WITHDRAWAL:
            # C2971: the withdrawal, its own row, naming the acknowledgement it withdrew.
            w = r.get("withdraws") or {}
            events.append(_event(
                r.get("at", ""), "acknowledged", f"Acknowledgement withdrawn: {what}", devices,
                who=r.get("by", ""), detail=r.get("why", ""),
                record=[("Row", r.get("row")), ("Reason", r.get("why")),
                        ("Withdraws", f"the acknowledgement made at {w.get('at')}"),
                        ("Verified", r.get("verified"))]))
            continue
        band = r.get("band")
        title = (f"Acknowledged within its band: {what}" if band is not None
                 else f"Acknowledged: {what}")
        off = gone.get(_acks.key(r))
        e = _event(
            r.get("at", ""), "acknowledged", title, devices, who=r.get("by", ""),
            detail=(r.get("why", "") + (f" (band {float(band):.3g}, value then "
                                         f"{float(r['value']):.3g})" if band is not None
                                         and r.get("value") is not None else "")),
            marks=["withdrawn"] if off else None,
            record=[("Row", r.get("row")), ("Reason", r.get("why")),
                    ("Band", f"{float(band):.4g}" if band is not None else None),
                    ("Value then", f"{float(r['value']):.4g}" if r.get("value") is not None else None),
                    ("Verified", r.get("verified")),
                    ("Withdrawn", f"by {off.get('by')} at {off.get('at')}: {off.get('why')}"
                     if off else None)])
        e["ack_withdraw"] = None if off else _acks.handle(r)
        events.append(e)
    return _out(events)


def breakglass(ctx):
    """Each break-glass export of the list's record, about every device whose credential it
    sealed."""
    from modules import breakglass as bg
    from modules import config
    # Through its owner (C1324): once moved, the log is on the records database (K31).
    got = bg.all_exports(config.DATA_DIR)
    if got["state"] == "unreadable":
        return _out(errors=[f"the break-glass export log could not be read: "
                            f"{got.get('error')}"])
    rows = got["rows"]
    verdicts = bg.intact_verdicts(config.DATA_DIR)
    if verdicts.get("state") == "unreadable":
        return _out(errors=[f"the break-glass download verdicts could not be read: "
                            f"{verdicts.get('error')}"])
    events = []
    for r in reversed(rows):
        held = list(r.get("devices") or {})
        v = (verdicts.get("by_sha") or {}).get(r.get("sha256") or "")
        if r.get("list") != ctx["ref"].name or not any(_mine(ctx, d) for d in held) \
                or not _recent(ctx, r.get("at")):
            continue
        events.append(_event(r.get("at"), "breakglass",
                             f"Emergency access backup exported ({len(held)} device"
                             f"{'' if len(held) == 1 else 's'})", held,
                             who=r.get("actor", ""), detail=f"via {r.get('via', '?')}",
                             marks=(["downloaded intact"] if v and v.get("ok") else
                                    ["not intact"] if v else []),
                             outcome="" if not v or v.get("ok") else "not_intact",
                             record=[("Key fingerprint", r.get("key_fingerprint")),
                                     ("Devices", ", ".join(sorted(held))),
                                     ("Written to", r.get("path")), ("Via", r.get("via"))]))
        if len(events) >= ctx["limit"]:
            break
    done = bg.drills(config.DATA_DIR)
    if done["state"] == "unreadable":
        return _out(events, errors=[f"the break-glass drills could not be read: {done.get('error')}"])
    for r in reversed([r for r in done["rows"] if _recent(ctx, r.get("at"))][-ctx["limit"]:]):
        if r.get("list") != ctx["ref"].name or ctx["device"]:
            continue
        events.append(_event(r.get("at"), "breakglass",
                             f"Offline drill recorded: the file opened without the tool, "
                             f"{W.counted(r.get('devices'), 'device')}", [], who=r.get("actor", ""),
                             detail=f"the file made {r.get('created') or '(no date)'}, opened "
                                    f"{r.get('opened', '?')}",
                             record=[("File sha256", r.get("sha256")), ("Key", r.get("key")),
                                     ("Opened", r.get("opened"))]))
    got = bg.checks(config.DATA_DIR)
    if got["state"] == "unreadable":
        return _out(events, errors=[f"the break-glass checks could not be read: {got.get('error')}"])
    for r in reversed([r for r in got["rows"] if _recent(ctx, r.get("at"))][-ctx["limit"]:]):
        held = list(r.get("devices") or {})
        if r.get("list") != ctx["ref"].name or not any(_mine(ctx, d) for d in held):
            continue
        bad = sorted(d for d, st in (r.get("devices") or {}).items() if st in ("differs", "missing"))
        events.append(_event(r.get("at"), "breakglass",
                             "Break-glass file checked: " + (f"{len(bad)} of {len(held)} not current"
                                                            if bad else "every device current"),
                             held, who=r.get("actor", ""),
                             detail=(f"the file made {r.get('created') or '(no date)'}; the key "
                                     f"{r.get('key', '?')}"
                                     + (f"; it cannot recover {', '.join(bad)}" if bad else "")),
                             marks=["not current"] if bad or r.get("key") != "current" else [],
                             outcome="not_intact" if bad or r.get("key") != "current" else "",
                             record=[("File sha256", r.get("sha256")), ("Made", r.get("created")),
                                     ("Key", r.get("key")),
                                     ("Not current", ", ".join(bad))]))
    return _out(events)


def interrupted(ctx):
    """An operation whose process ended while it held a device (CONCURRENCY_AUDIT R5)."""
    from modules.nsot import device_ops
    try:
        rows = [r for r in device_ops.interrupted(ctx["ref"].name)
                if _mine(ctx, r.get("device", "")) and _recent(ctx, r.get("started"))]
    except OSError as exc:
        return _out(errors=[f"the device holds could not be read: {exc}"])
    return _out([_event(r.get("started"), "interrupted",
                        f"A {r.get('operation', 'operation')} was cut off: its process ended",
                        [r.get("device", "")], who=r.get("actor", ""),
                        detail=f"last step {(r.get('progress') or {}).get('step') or 'started'}",
                        outcome="interrupted", marks=["did not finish"],
                        record=[("Operation", r.get("operation")), ("Process", r.get("pid")),
                                ("Last step", (r.get("progress") or {}).get("step")),
                                ("Found", iso(r.get("found_at")))])
                 for r in rows[:ctx["limit"]]])


def approvals(ctx):
    """Each approval-queue item about a device that a person or a capture resolved."""
    from modules import approval_queue
    from modules.filestore import StoreUnreadable
    try:
        rows = approval_queue.read_list(ctx["ref"])
    except StoreUnreadable as exc:
        return _out(errors=[str(exc)])
    rows = [r for r in rows if _mine(ctx, r.get("device_hostname", "")) and r.get("resolved_at")
            and _recent(ctx, r.get("resolved_at"))]

    def withdrawn(r):
        # C368: a withdrawal records `withdrawn_by` and its reason, never `resolved_by`, so it
        # was drawn with no person; who or what withdrew it, and why, are its record.
        if r.get("status") != "withdrawn":
            return {"who": r.get("resolved_by", ""), "detail": str(r.get("context") or ""),
                    "record": []}
        return {"who": r.get("withdrawn_by", ""),
                "detail": "withdrawn: " + str(r.get("withdrawn_reason") or "no reason recorded"),
                "record": [("Withdrawn by", r.get("withdrawn_by")),
                           ("Why", r.get("withdrawn_reason"))]}

    return _out([_event(r.get("resolved_at"), "approval",
                        f"{str(r.get('action_type', 'item')).replace('_', ' ').capitalize()}: "
                        f"{r.get('status', '?')}", [r.get("device_hostname", "")],
                        who=w["who"], detail=w["detail"], outcome=r.get("status", ""),
                        record=[("Raised", iso(r.get("created_at"))), ("Status", r.get("status")),
                                ("Item", r.get("id"))] + w["record"])
                 for r in rows[-ctx["limit"]:] for w in (withdrawn(r),)])


#: Which path made an update, in words (C1664): the updater's record and `nmas-deploy`'s.
UPDATE_ROUTE_WORDS = {"updater": "by the Update button", "terminal": "by nmas-deploy on the host"}


def updates(ctx):
    """Each update of the app, by either path (C1664: History drew the Update button's alone,
    while `nmas-deploy`'s runs never appeared): the updater's records (deploy/update) and
    `nmas-deploy`'s runs that issued a restart (`update_op.terminal_moves`), each saying which
    path made it. The fleet's, never a device's."""
    from modules import update_op
    if ctx["device"]:
        return _out()
    # Both records read whole and kept to the read's window BEFORE the newest-N cut (C1768:
    # read by count, and the audit by its last 256 KB, a page held only the newest updates).
    got = update_op.history(limit=None)
    errors = ([f"the updater's record could not be read: {got.get('error', '')}"]
              if got["state"] == "unreadable" else [])
    rows = [dict(o, route="updater") for o in got.get("rows") or [] if isinstance(o, dict)]
    rows += update_op.terminal_moves(update_op.audit_rows_whole())
    # C1325: each wait for CI asked for on the Update page, and how it ended, from the update
    # requests' record, the only record of a wait that ended without an update.
    waits = update_op.wait_rows()
    if waits["state"] == "unreadable":
        errors.append(f"the update requests' record could not be read: {waits.get('error', '')}")
    rows += [dict(w, route="wait", at=w.get("ended_at") if w.get("wait_ended")
                  else w.get("requested_at")) for w in waits["rows"]]
    # Newest first; within one second the later line of its record first (a wait asked for
    # and stopped in the same second reads ended, then asked).
    rows = [o for _, o in sorted(
        ((i, o) for i, o in enumerate(rows) if _recent(ctx, o.get("ended_at") or o.get("at"))),
        key=lambda io: (epoch(io[1].get("ended_at") or io[1].get("at")), io[0]),
        reverse=True)][:ctx["limit"]]
    return _out([_wait_event(o) if o["route"] == "wait" else
                 _event(o.get("ended_at") or o.get("at"), "update",
                        f"The app updated to {(o.get('to') or '')[:10] or '?'}: "
                        f"{str(o.get('outcome', '?')).replace('_', ' ')}", [],
                        who=o.get("requested_by", ""),
                        detail=f"from {(o.get('from') or '')[:10] or '?'}, "
                               f"{UPDATE_ROUTE_WORDS[o['route']]}",
                        outcome=o.get("outcome", ""),
                        record=[("From", o.get("from")), ("To", o.get("to")),
                                ("Outcome", o.get("outcome")),
                                ("Made", UPDATE_ROUTE_WORDS[o["route"]])])
                 for o in rows], errors=errors)


def _wait_event(w: dict) -> dict:
    """A wait for CI on the Update page (`update_op.wait_rows`): asked for, or ended, in the
    words the Update page draws for its end (`update_op.wait_end_words`)."""
    from modules import update_op
    to = (w.get("target") or "")[:10] or "?"
    if w.get("wait_ended"):
        return _event(w.get("ended_at"), "update",
                      f"The wait for CI on {to} ended: {update_op.wait_end_words(w)}", [],
                      who=w.get("requested_by", ""), detail="asked for on the Update page",
                      outcome=w.get("outcome", ""),
                      record=[("To", w.get("target")), ("Asked", w.get("requested_at")),
                              ("Ended", w.get("ended_at")), ("Outcome", w.get("outcome")),
                              ("Update request", w.get("request_id"))])
    return _event(w.get("requested_at"), "update",
                  f"Update to {to} asked for when CI passes", [],
                  who=w.get("requested_by", ""),
                  detail=f"from {(w.get('from') or '')[:10] or '?'}, on the Update page",
                  outcome="waiting",
                  record=[("From", w.get("from")), ("To", w.get("target")),
                          ("Asked", w.get("requested_at"))])


def host_steps(ctx):
    """A person's word on the Update page about a host step a release asked for: said done, or
    declined with a reason (the operator, 2026-11-11: "It is no longer owed; History keeps
    it"). The installation's record, never a device's. One word given for a step several
    commits asked for is one row naming each commit."""
    from modules import host_steps as HST
    from modules.redact import redact_text
    if ctx["device"]:
        return _out()
    got = HST.done_records()
    if "__unreadable__" in got:
        return _out(errors=["the host-step record could not be read: "
                            + got["__unreadable__"]["error"]])
    merged = {}
    for r in sorted(got.values(), key=lambda r: str(r.get("at") or "")):
        if not _recent(ctx, r.get("at", "")):
            continue
        key = (HST.is_declined(r), r.get("step"), r.get("by"), r.get("at"))
        merged.setdefault(key, dict(r, shas=[]))["shas"].append(str(r.get("sha") or ""))
    events = []
    for (declined, step, by, at), r in list(merged.items())[-ctx["limit"]:]:
        commits = ", ".join(s[:10] for s in r["shas"] if s)
        why = redact_text(str(r.get("why") or ""))
        events.append(_event(
            at, "host_step",
            (f"Host step declined: {step}" if declined else f"Host step said done: {step}"),
            [], who=_who(by or "", r.get("verified", "")),
            detail=((f"{why}; " if declined else "") + f"asked for by {commits or '?'}"),
            outcome="declined" if declined else "done",
            record=[("Step", step), ("Commits", ", ".join(r["shas"])),
                    ("Decision", "declined" if declined else "said done"),
                    ("Reason", why if declined else None),
                    ("Verified", r.get("verified"))]))
    return _out(list(reversed(events)))


def inventory_edits(ctx):
    """Each edit of a device's inventory row recorded by `inventory_edit.apply` (a role today,
    `scripts/nmas-inventory-role`): who, when, the field from and to, and the reason (C1329:
    the record had a reader and nothing drew it). The network's own record, per device."""
    from modules import inventory_edit
    from modules.redact import redact_text

    got = inventory_edit.history(ctx["ref"].name, ctx["device"], ref=ctx["ref"])
    if got["state"] == "unreadable":
        return _out(errors=["the inventory edits' record could not be read: "
                            f"{got.get('error', '')}"])
    events = []
    for r in got["rows"]:                              # newest first
        if not _recent(ctx, r.get("at", "")):
            continue
        if len(events) >= ctx["limit"]:
            return _out(events, cut=[f"the inventory edits' newest {ctx['limit']}"])
        dev, field = str(r.get("device") or ""), str(r.get("field") or "a field")
        reason = redact_text(str(r.get("reason") or ""))
        before, after = r.get("before") or "none", r.get("after") or "none"
        events.append(_event(
            r.get("at"), "inventory_edit", f"{dev}'s {field}: {before} → {after}",
            [dev] if ctx["members"] is None or dev in ctx["members"] else [],
            who=_who(r.get("actor", ""), r.get("actor_verified", "")), detail=reason,
            record=[("Device", dev), ("Field", field), ("Before", before), ("After", after),
                    ("Reason", reason), ("Verified", r.get("actor_verified")),
                    ("Previewed as", r.get("fingerprint"))]))
    return _out(events)


#: A subject's words (15.14): what the call was about, from the row's own `subject`.
SUBJECT_WORDS = {"alert": "the alert", "query": "a question on", "device": "the device",
                 "intent": "an intent change on", "sdn_detection": "the SDN detection",
                 "sdn_collection": "an SDN collection no rule fired on",
                 "deploy_preview": "a change record for the deploy to",
                 "manual_question": "a question on the manual, asked from",
                 # C3042: every subject kind a gateway call names has its words, so none is
                 # drawn as its code key.
                 "sdn_policy": "an SDN policy drafted from words on",
                 "sdn_snapshot": "the SDN analyst's snapshot",
                 "heal_incident": "the incident on",
                 "": "the installation"}


def subject_words(subject: dict) -> str:
    """What a call was about, in words: an older row with no subject (before 15.14) and the
    installation's own calls (Test connection) read as the installation."""
    s = subject or {}
    kind = s.get("kind") or ""
    head = SUBJECT_WORDS.get(kind, kind)
    if kind == "alert":
        return f"{head} {s.get('rule') or s.get('id') or ''}".strip()
    if kind == "query":
        return f"{head} {s.get('id') or 'the network'}"
    if kind == "intent":
        return f"{head} {', '.join(s.get('devices') or []) or 'no device'}"
    if kind == "deploy_preview":
        # PHASE8_PLAN 16.11 item 3: the device and the program the draft was for.
        return (f"{head} {', '.join(s.get('devices') or []) or 'no device'}, program "
                f"{str(s.get('id') or '')[:12] or 'unknown'}")
    if kind == "sdn_detection":
        # PHASE8_PLAN 17.1 S7: the rule that fired and the detection's key.
        return f"{head} {s.get('rule') or ''} {s.get('id') or ''}".replace("  ", " ").strip()
    if kind == "sdn_collection":
        # The Lab 8 walk's objective 2.3: a collection classified as an evaluation, by its time.
        return f"{head}, collected {s.get('id') or 'at an unrecorded time'}"
    if kind == "sdn_policy":
        return f"{head} {s.get('id') or 'the network'}"
    if kind == "sdn_snapshot":
        return f"{head} {s.get('id') or ''}".strip()
    if kind == "heal_incident":
        return f"{head} {', '.join(s.get('devices') or []) or 'no device'}"
    return head


def ai_calls(ctx):
    """Each call to a model through Phase 8's gateway (modules/ai/calls.py), as 15.14 draws
    it: when, who, the feature and its subject (written with the call), the model, the tokens
    in and out, the cache's write and read, the cost, and the outcome (the gateway's verdict,
    then what became of the answer, its own use row). Opened, the row fetches the prompt as
    sent and the answer as received (`/v2/history/ai-call/<id>`). A device's tab shows the
    calls whose subject names the device; the installation's own calls are no device's."""
    from modules.ai import calls, profiles, spend_view, triggers
    from modules.ai.triggers import JOB_PREFIX
    # One kept read (`calls.kept_all`), its calls and their use rows both: the whole record
    # read twice (`read` and `uses`) was this page's 13 s on the host (2026-10-29).
    # The kept rows themselves, uncopied: this source only reads them (a copy of each was
    # 0.67 s of every load on the host, 2026-12-17).
    got = calls.kept_all(copies=False)
    if got["state"] == "unreadable":
        return _out(errors=[f"the record of AI calls could not be read: {got.get('error', '')}"])
    used = {}
    for r in got.get("rows") or []:
        if "use_of" in r:
            used.setdefault(r["use_of"], []).append(r)
    rows = [r for r in reversed(got.get("rows") or []) if "use_of" not in r]
    # A press that joined another's call (C1854) is its own row, drawn as a join of that call:
    # its outcome the call's, its detail opening the call's prompt and answer; the call names
    # who joined it.
    by_id = {r.get("id"): r for r in rows}
    # A needs round's follow-up (C1780; `needs.run`, its subject's ``parent``): each call of the
    # round names the other and the round's cost, the two calls' costs together.
    follow_ups = {}
    for r in rows:
        parent = (r.get("subject") or {}).get("parent") if isinstance(r.get("subject"),
                                                                     dict) else None
        if parent:
            follow_ups.setdefault(parent, []).append(r)
    joins = {}
    for r in reversed(rows):
        if r.get("verdict") == calls.JOINED:
            joins.setdefault(r.get("joined"), []).append(r)
    if ctx["device"]:
        rows = [r for r in rows if ctx["device"] in ((r.get("subject") or {}).get("devices")
                                                     or [])]
    # One call by its id (a feature's link to its row, 15.14), and the page's window, both
    # before the newest-N cut, so an old call is found and a page reads older calls.
    if ctx.get("call"):
        rows = [r for r in rows if r.get("id") == ctx["call"]]
    rows = _newest_within(ctx, rows, calls.ORDER_SLACK_S)

    def batched(r):
        # An evaluation round's request sent in a batch (PHASE8_PLAN 15.12, the operator's
        # decision of 2026-10-29): its batch's id and the request's custom_id, at the batch
        # rate (`gateway.ask_batch`).
        b = r.get("batch") if isinstance(r.get("batch"), dict) else None
        if b is None:
            return ""
        rate = b.get("multiplier")
        return (f"{b.get('id') or 'not submitted'}, request {b.get('custom_id') or '?'}"
                + (f", at {float(rate) * 100:.0f}% of the standard rates" if rate else ""))

    def what(r):
        verdict = r.get("verdict") or "?"
        last = (used.get(r.get("id")) or [{}])[-1].get("use", "")
        head = (f"AI call{' (batched)' if batched(r) else ''}: "
                f"{spend_view.feature_words(str(r.get('feature') or '?'))} · "
                f"{subject_words(r.get('subject'))}: ")
        if verdict == calls.JOINED:
            head += f"joined call {r.get('joined', '?')}, nothing sent"
        else:
            head += (last or "answered") if verdict == "ok" else verdict.replace("_", " ")
        return head + f" ({profiles.words_of(r.get('model') or '?')}, {_money.usd(float(r.get('cost_usd') or 0), exact=True)})"

    def outcome(r):
        # The gateway's verdict; an answer it passed that its feature then refused showed the
        # person nothing, so it is no success either (drawn as a failure, as every kind's is).
        # A join's is the call's it joined; a call no longer in the record, "joined" (unknown).
        if r.get("verdict") == calls.JOINED:
            joined = by_id.get(r.get("joined"))
            return outcome(joined) if joined and joined.get("verdict") != calls.JOINED \
                else calls.JOINED
        last = (used.get(r.get("id")) or [{}])[-1].get("use", "")
        return ("refused_by_validation" if r.get("verdict") == "ok"
                and last.startswith("refused") else r.get("verdict", ""))

    def tokens(r):
        t = r.get("tokens") or {}
        return (f"{int(t.get('input_tokens') or 0)} in, {int(t.get('output_tokens') or 0)} "
                f"out, cache {int(t.get('cache_creation_input_tokens') or 0)} written, "
                f"{int(t.get('cache_read_input_tokens') or 0)} read") if t else "none (not sent)"
    def event(r):
        # A background call's actor is its job (`triggers.actor_of`: ``job:<job>``), an id: the
        # row says who in words, and the job's id is the record's.
        actor = str(r.get("actor") or "")
        job = actor if actor.startswith(JOB_PREFIX) else ""
        e = _event(r.get("at"), "ai_call", what(r),
                   list((r.get("subject") or {}).get("devices") or []),
                   who="Mercury's background AI" if job else actor,
                   detail=r.get("detail", "") or f"prompt {r.get('prompt', '?')}",
                   outcome=outcome(r), call=r.get("joined") or r.get("id", ""),
                   record=[("Call", r.get("id")), ("Job", job), ("Joined call", r.get("joined")),
                           ("About", subject_words(r.get("subject"))),
                           ("Feature", r.get("feature")),
                           ("Prompt", r.get("prompt")), ("Schema", r.get("schema")),
                           ("Model", profiles.words_of(r.get("model"))), ("Batch", batched(r)),
                           ("Tokens", tokens(r)),
                           ("Cost", f"{_money.usd(float(r.get('cost_usd') or 0), exact=True)}"),
                           ("Verdict", r.get("verdict")),
                           ("Then", "; ".join(u.get("use", "") + (f" ({u['detail']})"
                                                                  if u.get("detail") else "")
                                              for u in used.get(r.get("id")) or [])
                            or "nothing recorded"),
                           ("Joined by", "; ".join(f"{j.get('actor', '?')} at {j.get('at', '?')}"
                                                   for j in joins.get(r.get("id")) or []))])
        subject = r.get("subject") if isinstance(r.get("subject"), dict) else {}
        parent = by_id.get(subject.get("parent")) if subject.get("parent") else None
        round_ = ([parent, r] if parent else [r] + follow_ups.get(r.get("id"), [])) \
            if subject.get("parent") or follow_ups.get(r.get("id")) else []
        if subject.get("parent"):
            e["record"].append(("Follow-up of", subject["parent"]
                                + ("" if parent else " (no longer in the record)")))
        for child in follow_ups.get(r.get("id"), []):
            e["record"].append(("Its follow-up", child.get("id")))
        if len(round_) > 1:
            e["record"].append(("The round's cost", _money.usd(
                sum(float(c.get("cost_usd") or 0) for c in round_), exact=True)
                + f", {len(round_)} calls"))
        # An evaluation run's call (C1784; `triggers.evaluation_run_of`, the one test of it):
        # filtered as one (`filter_kind`), so the Timeline with no kind chosen leaves it out.
        run = triggers.evaluation_run_of(r)
        if run:
            e["evaluation"] = run
            e["record"].append(("Evaluation run", run))
            case = triggers.evaluation_case_of(r)
            if case:
                e["record"].append(("Evaluation case", case))
        # What the answer produced (15.14's links both ways): the last use row's page and
        # anchor, drawn as "Open what it produced".
        e["produced"] = produced((used.get(r.get("id")) or [{}])[-1].get("links"))
        # Its identifiers (the call's id, the job that asked) are the record's, under a
        # collapsed "Details for the record" (the charter's "Human-facing means
        # human-readable", rule 2).
        e["record_closed"] = True
        return e
    return _out([event(r) for r in rows[:ctx["limit"]]],
                cut=[f"the AI calls' newest {ctx['limit']}"] if len(rows) > ctx["limit"] else [])


def ai_missing(ctx):
    """What the AI wanted that Mercury lacks (C3663, `modules/ai/missing.py`), kind
    ``ai_missing``, listed for review beside the AI calls: a read the allowlist refused or the
    read family does not hold, or a gap no catalog operation fills; what was wanted, why,
    Mercury's reason and the incident or question it was for. Never acted on. The network's own
    rows; a device's tab shows those naming it."""
    from modules.ai import missing, spend_view, triggers
    from modules.redact import redact_text

    got = missing.rows()
    if got["state"] == "unreadable":
        return _out(errors=[got["error"]])
    events = []
    for r in got["rows"]:
        if r.get("network") != ctx["ref"].name or not _recent(ctx, r.get("at")):
            continue
        dev = r.get("device") or ""
        if (ctx["device"] and dev != ctx["device"]) or (dev and not _mine(ctx, dev)):
            continue
        about = r.get("about") or {}
        kind_words = missing.KIND_WORDS.get(r.get("kind"), r.get("kind") or "?")
        what = (f"AI wanted {kind_words}: {redact_text(str(r.get('what') or ''))}, for "
                f"{about.get('kind') or '?'} {about.get('id') or '?'}")
        events.append(_event(
            r.get("at"), "ai_missing", what, [dev] if dev else [],
            who=f"the AI, for {spend_view.feature_words(str(r.get('feature') or '?'))}",
            detail=redact_text(str(r.get("reason") or "")), outcome="for review",
            record=[("Kind", kind_words), ("Wanted", redact_text(str(r.get("what") or ""))),
                    ("Why", redact_text(str(r.get("why") or ""))),
                    ("Mercury's reason", redact_text(str(r.get("reason") or ""))),
                    ("For", f"{about.get('kind') or '?'} {about.get('id') or '?'}"),
                    ("Feature", r.get("feature")), ("Device", dev)]))
        # An evaluation's question (C4362; `triggers.evaluation_run_of`, the one test): filed
        # as one (`filter_kind`), so it is counted apart from what people asked.
        run = triggers.evaluation_run_of(r)
        if run:
            events[-1]["evaluation"] = run
            events[-1]["record"].append(("Evaluation run", run))
        if len(events) >= ctx["limit"]:
            break
    return _out(events)


def _loop_who(loop: dict) -> str:
    """Whose reads a loop's were (C3698): the AI's, for the person who pressed, for a feature
    looking by itself, or in an evaluation; "(job ?)" was drawn for the first and the last. A
    loop kept before its person was says a person pressed, and no name."""
    from modules.ai import spend_view

    trig = loop.get("trigger") or {}
    if trig.get("kind") == "person":
        return f"the AI, requested by {trig.get('by') or 'a person, whose name was not kept'}"
    if trig.get("kind") == "evaluation":
        return "the AI, in an evaluation run"
    return (f"the AI, looking by itself: "
            f"{spend_view.feature_words(trig.get('feature') or loop.get('task') or '')}"
            f" (job {trig.get('job') or 'not recorded'})")


def ai_reads(ctx):
    """Each read an AI call asked Mercury for (docs/HEAL_TO_INTENT.md 19.5, "Between the two
    passes, each read request is a row, linked to both"; board H artboard M; the send log,
    `modules/ai/read_log.py`), kind ``ai_read``, beside the AI calls: what was asked (the
    device, the operation and the command as matched, why and the hypothesis it tests), the
    verdict with its reason, the egress class it goes out under, the reads engine's run on
    History › Reads and whom it signed in as, the bytes and sha256 sent (masked, cut) and of
    the whole answer, the lines withheld, and whether it left the host in pass 2's call. Never
    the answer's text: the masked bytes that left the host are pass 2's prompt, opened from its
    call's row. The network's own rows; a device's tab shows the reads of it."""
    from modules.ai import read_log
    from modules.nsot import listref
    from modules.redact import redact_text

    def m(value):
        return redact_text(str(value)) if value not in (None, "") else ""

    got = read_log.loops()
    if got["state"] == "unreadable":
        return _out(errors=[f"the read loop's send log could not be read: {got['error']}"])
    try:
        mine = listref.network_id(ctx["ref"].name)
    except Exception:                                   # noqa: BLE001 (an unknown network)
        mine = ""
    events = []
    for loop in reversed(got["loops"]):
        if not mine or loop.get("network") != mine or not _recent(ctx, loop.get("at")):
            continue
        subject = loop.get("subject") or {}
        about = subject_words(subject) if subject.get("kind") != "heal_incident" else \
            f"incident {subject.get('id') or '?'}"
        sent = loop.get("sent") or {}
        for e in reversed(loop.get("reads") or []):
            dev = e.get("device") or ""
            if (ctx["device"] and dev != ctx["device"]) or (dev and not _mine(ctx, dev)):
                continue
            n = (e.get("id") or "read:?").split(":", 1)[-1]
            command = "; ".join(e.get("commands") or []) or e.get("op") or "?"
            verdict = e.get("verdict") or ""
            gone = read_log.left_host_words(loop, e.get("id") or "")
            if verdict == "run":
                what = (f"AI read {n} of {about}: {dev or '?'} {command}: run, "
                        f"{int(e.get('sent_bytes') or 0)} bytes as "
                        f"{(e.get('egress_class') or '?').replace('_', ' ')}, "
                        f"{int(e.get('withheld') or 0)} lines withheld")
            else:
                what = f"AI read {n} of {about}: {dev or '?'} {command}: {verdict}"
            who = (e.get("signed_in_as") or {})
            ev = _event(
                loop.get("at"), "ai_read", what, [dev] if dev else [],
                who=_loop_who(loop),
                detail=m(e.get("reason")) if verdict != "run" else f"Why: {m(e.get('why'))}",
                outcome=verdict,
                record=[("Read", e.get("id")), ("Loop", loop.get("loop")),
                        ("About", about), ("Device", dev), ("Operation", e.get("op")),
                        ("Command as matched", m(command)), ("Why", m(e.get("why"))),
                        ("Hypothesis", m(e.get("hypothesis"))), ("Verdict", verdict),
                        ("Reason", m(e.get("reason"))),
                        ("Egress class", (e.get("egress_class") or "").replace("_", " ")),
                        ("Signed in as", (f"{who.get('username')} ({who.get('source')})"
                                          if who.get("username") else "")),
                        ("On History › Reads", e.get("run")),
                        ("Bytes sent (masked)", e.get("sent_bytes") if verdict == "run" else ""),
                        ("sha256 sent", e.get("sent_sha256")),
                        ("Whole answer (masked)", (f"{e.get('bytes')} bytes, sha256 "
                                                   f"{e.get('sha256')}"
                                                   + (", cut for the model" if e.get("cut")
                                                      else "")) if verdict == "run" else ""),
                        ("Lines withheld", str(e.get("withheld")) if verdict == "run" else ""),
                        ("Left the host", gone),
                        ("Pass 1's call", loop.get("first_call")),
                        ("Pass 2's call", sent.get("second_call"))])
            # Both calls linked (19.5: "a row, linked to both"), and its read on History ›
            # Reads (`reads_v2.show_commands_result`).
            ev["read_of"] = {"first": loop.get("first_call") or "",
                             "second": sent.get("second_call") or "",
                             "run": e.get("run") or "", "list": ctx["ref"].name}
            events.append(ev)
            if len(events) >= ctx["limit"]:
                break
        if len(events) >= ctx["limit"]:
            break
    return _out(events, cut=[f"the AI reads' newest {ctx['limit']}"]
                if len(events) >= ctx["limit"] else [])


#: A use row's page is one of Mercury's own (`/v2/...`, a path and its query): any other value
#: (another host, a scheme, a path outside v2) is not drawn as a link.
_PRODUCED = re.compile(r"^/v2/[A-Za-z0-9/_.~%-]*(\?[A-Za-z0-9_.~%=&+-]*)?$")
_ANCHOR = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


def produced(links) -> str:
    """The address of what an AI call's answer produced, from its use row's *links*
    (``{"page", "anchor"}``): the page and ``#anchor``, or "" when the row names none or names
    anything but a page of Mercury's own."""
    links = links if isinstance(links, dict) else {}
    page, anchor = str(links.get("page") or ""), str(links.get("anchor") or "")
    if not _PRODUCED.match(page):
        return ""
    return page + (f"#{anchor}" if _ANCHOR.match(anchor) else "")


#: The read-only account's record actions, as a History row says them.
READ_ACCOUNT_WORDS = {
    "read_account_added": "added", "read_account_replaced": "password replaced",
    "read_account_pending": "new password held, to be carried to the devices holding it",
    "read_account_promoted": "new password carried to every device holding it, and made current",
    "read_account_dropped": "new password dropped before it was carried; the current one kept",
}


def credential_profiles(ctx):
    """Each change to a credential profile from Credentials › Profiles: who, which profile, and
    the fields set, never a value. Installation-wide, so the fleet's, never one device's."""
    from modules import credential_changes
    if ctx["device"]:
        return _out()
    got = credential_changes.entries()
    if got["error"]:
        return _out(errors=[f"the credential profile record could not be read: {got['error']}"])
    def what(r):
        if r.get("action") == "rotation_policy":
            return (f"Credential profile {r.get('profile', '?')}'s rotation policy set: "
                    f"{r.get('policy') or 'not recorded'}")
        if r.get("action") in READ_ACCOUNT_WORDS:
            # H28: the read-only account, its name and password set, never a value; C3427:
            # a new password held, carried to every device and made current, or dropped.
            return (f"Credential profile {r.get('profile', '?')}'s read-only account "
                    + READ_ACCOUNT_WORDS[r["action"]])
        return (f"Credential profile {r.get('profile', '?')} "
                f"{'deleted' if r.get('action') == 'deleted' else 'saved'}"
                + (f": {', '.join(r.get('fields') or [])} set" if r.get("fields") else ""))
    return _out([_event(r.get("at"), "credential", what(r), [],
                        who=_who(r.get("actor", ""), r.get("verified", "")),
                        record=[("Profile", r.get("profile")), ("Action", r.get("action")),
                                ("Fields set", ", ".join(r.get("fields") or []))]
                        + ([("Rotation policy", r.get("policy"))] if r.get("policy") else []))
                 for r in reversed(got["rows"]) if _recent(ctx, r.get("at"))])


#: The installation's settings record's kinds, as a row says them (a kind not here is said by
#: its own name, never dropped).
SETTING_WORDS = {
    "card_replace": "replaced", "netbox_writes_off": "NetBox writes turned off",
    "netbox_writes_on": "NetBox writes turned on",
    "ai_hosted_allow": "hosted AI allowed", "ai_hosted_off": "hosted AI turned off",
    "records_db_save": "saved", "records_db_replace": "password replaced",
    "ratify": "decision recorded", "network_create": "network created",
    "network_delete": "network deleted", "inventory_source": "inventory source set",
    # C2521: the laptop kit's `init` makes its network the installation's current one.
    "network_current": "the installation's current network set",
    "drift_interval": "drift check interval set", "drift_on": "drift checks turned on",
    "drift_off": "drift checks turned off",
    "records_store_move": "a store moved to the records database",
    "records_store_back": "a store moved back to its files",
    # PHASE8_PLAN 18.3 rule 2 (C1843; modules/ai/background.py): a background AI feature.
    "ai_background_on": "a background AI feature turned on",
    "ai_background_off": "a background AI feature turned off",
    "ai_background_caps": "a background AI feature's caps changed",
    # Gate 2 (C3769; modules/troubleshoot_control.py): a network's AI troubleshooting.
    "ai_troubleshoot_limits": "AI troubleshooting's spending limits set and their estimate "
                              "acknowledged",
    "ai_troubleshoot_mode": "AI troubleshooting's mode set for a network",
    # C3597 (modules/agent_role.py): a write by the agent outside its network, refused.
    "agent_refused": "a write by the agent refused, outside its network or its role",
}


def installation_settings(ctx):
    """Each change to the installation's own settings (Settings › Installation): who, when, the
    card, and for a card's Save each field's old and new value ("AI (hosted): Cap per day $50
    → $80", the operator, 2026-10-27: a cap change is an admin action recorded in History).
    Installation-wide, so the fleet's on every network, never one device's. A row recorded
    before values were kept names its fields only."""
    from modules import installation_settings as I
    if ctx["device"]:
        return _out()
    got = I.changes()
    if got["state"] == "unreadable":
        return _out(errors=["the installation's settings record could not be read: "
                            f"{got.get('error', '')}"])

    def title(r):
        card = r.get("card") or ""
        if card in I.CARDS:
            return I.CARDS[card]["title"]
        if r.get("kind", "").startswith("records_"):
            return "Records database"
        return card.replace("_", " ").capitalize() or "Installation"

    def what(r):
        kind = r.get("kind", "")
        if kind == "card_save" and r.get("changes"):
            return f"{title(r)}: " + "; ".join(I.change_words(c) for c in r["changes"])
        if kind in ("card_save", "records_db_save"):
            return f"{title(r)} saved: {', '.join(r.get('fields') or []) or 'no fields named'}"
        words = SETTING_WORDS.get(kind, kind.replace("_", " ") or "a change")
        return f"{title(r)}: {words}"
    return _out([_event(r.get("at"), "setting", what(r), [],
                        who=_who(r.get("actor", ""), r.get("actor_verified", "")),
                        record=[("Card", title(r)), ("Recorded as", r.get("kind")),
                                ("Changes", "; ".join(I.change_words(c)
                                                      for c in r.get("changes") or [])),
                                ("Fields", ", ".join(r.get("fields") or [])),
                                ("Logins moved", ", ".join(r.get("logins_moved") or [])),
                                ("Reason", r.get("reason"))])
                 for r in got["rows"] if _recent(ctx, r.get("at"))])


def network_settings(ctx):
    """Each change in the network's own settings record (`list_settings.changes`, C2404): a
    group's fields saved or switched, the network's mode, self-healing's policy confirmed,
    turned off or its Auto expired, Who is told, the network's stage and its code repository:
    who, when and what moved. The network's own row, about no one device, so a device's
    History tab draws none; the Self-healing tab's History of this policy draws the same
    record's policy rows. A kind not worded here is said by its own name, never dropped."""
    if ctx["device"]:
        return _out()
    from modules import list_settings as L
    from modules.heal import steplog
    from modules.redact import redact_text
    from modules.settings_scope import group_label

    got = L.changes(ctx["ref"].name)
    if got["state"] == "unreadable":
        return _out(errors=["the network's settings record could not be read: "
                            f"{got.get('error', '')}"])

    def said(value) -> str:
        if isinstance(value, dict):
            value = ", ".join(f"{k} {v}" for k, v in value.items())
        return redact_text(str(value)) if value not in (None, "") else "none"

    def what(r) -> str:
        kind = r.get("kind") or ""
        if kind == "values":
            return (f"Settings › {group_label(r.get('group') or '')}: saved "
                    f"{', '.join(r.get('written') or []) or 'no fields named'}")
        if kind == "group":
            return (f"Settings › {r.get('label') or group_label(r.get('group') or '')}: "
                    f"{L.CHOICE_WORDS.get(r.get('from'), r.get('from') or '?')} → "
                    f"{L.CHOICE_WORDS.get(r.get('to'), r.get('to') or '?')}")
        if kind == "mode":
            return (f"The network's settings: {L.MODE_WORDS.get(r.get('from'), r.get('from'))}"
                    f" → {L.MODE_WORDS.get(r.get('to'), r.get('to'))}")
        if kind == "heal_policy":
            mode = steplog.MODE_WORDS.get(r.get("mode") or "", r.get("mode") or "?")
            return (f"Self-healing's policy confirmed: {mode}"
                    + (f" until {r['until']}" if r.get("until") else ""))
        if kind == "heal_off":
            return "Self-healing turned off"
        if kind == "heal_auto_expired":
            return "Self-healing's Auto reached its expiry: the mode is dry run"
        if kind == "heal_notify":
            return "Self-healing's Who is told saved"
        if kind == "network_stage":
            return f"The network's stage: {said(r.get('before'))} → {said(r.get('after'))}"
        if kind == "code_repository":
            return "The network's code repository set"
        if kind == "code_review":
            return (f"The code repository's review policy: {said(r.get('before'))} → "
                    f"{said(r.get('after'))}")
        return f"The network's settings: {kind.replace('_', ' ') or 'a change'}"

    events = []
    for r in got["rows"]:
        if not _recent(ctx, r.get("at")):
            continue
        events.append(_event(
            r.get("at"), "network_setting", what(r), [],
            who=_who(r.get("actor", ""), r.get("actor_verified", "")),
            detail=redact_text(str(r.get("reason") or r.get("why") or "")),
            record=[("Recorded as", r.get("kind")),
                    ("Fields", ", ".join(r.get("written") or [])),
                    ("Before", said(r["before"]) if "before" in r else ""),
                    ("After", said(r["after"]) if "after" in r else ""),
                    ("Policy fingerprint", r.get("policy_fingerprint")),
                    ("Reason", redact_text(str(r.get("reason") or r.get("why") or "")))]))
        # Rule 2 (the charter's "Human-facing means human-readable"): its kind key and the
        # policy's fingerprint under a collapsed "Details for the record".
        events[-1]["record_closed"] = True
        if len(events) >= ctx["limit"]:
            break
    return _out(events)


def heal_halts(ctx):
    """Each halt of self-healing on the network and each lift of one (`heal.decisions`' halt
    and lift rows, C2498): the guard that halted it and why, and the person who lifted it with
    their reason. The network's own row, about no one device, so a device's History tab draws
    none. Every text masked again on the way out."""
    if ctx["device"]:
        return _out()
    from modules.heal import decisions
    from modules.redact import redact_text

    got = decisions.read(ctx["ref"].name, kept=True)
    if got["state"] == "unreadable":
        return _out(errors=[f"the self-healing halts could not be read: {got['error']}"])
    halts = {r.get("id"): r for r in got["rows"] if r.get("row") == "halt"}
    events = []
    for r in reversed(got["rows"]):
        kind = r.get("row")
        if kind not in ("halt", "lift") or not _recent(ctx, r.get("at")):
            continue
        if kind == "halt":
            events.append(_event(
                r.get("at"), "heal_halt",
                f"Self-healing halted by guard {r.get('guard')} ({r.get('name') or 'a guard'})",
                [], who="Mercury", detail=redact_text(str(r.get("words") or "")),
                outcome="halted", record=[("Halt", r.get("id")), ("Guard", r.get("guard")),
                                          ("Why", redact_text(str(r.get("words") or "")))]))
        else:
            h = halts.get(r.get("halt")) or {}
            events.append(_event(
                r.get("at"), "heal_halt",
                f"Self-healing's halt lifted (guard {h.get('guard', '?')}"
                f"{', ' + h['name'] if h.get('name') else ''})",
                [], who=_who(r.get("by", ""), r.get("actor_verified", "")),
                detail=redact_text(str(r.get("reason") or "")), outcome="lifted",
                record=[("Halt", r.get("halt")), ("Halted at", h.get("at")),
                        ("Reason", redact_text(str(r.get("reason") or "")))]))
        # Rule 2: the halt's id under a collapsed "Details for the record".
        events[-1]["record_closed"] = True
        if len(events) >= ctx["limit"]:
            break
    return _out(events)


#: A Grafana write's action, as a row says it.
_GRAFANA_VERBS = {"silence_set": "set", "silence_moved": "moved", "silence_expired": "expired"}


def _silences_device(matchers, device: str) -> bool:
    """Whether a recorded silence's matchers (``device=name`` or ``device=~regex``, as
    `grafana_writes.record` keeps them) select *device*: Grafana anchors a regex, so the
    whole name must match; an unparseable regex selects nothing."""
    for m in matchers or []:
        name, op, value = re.match(r"^([^=!~]*)(=~|=)?(.*)$", m or "").groups()
        if name != "device" or not op:
            continue
        if op == "=" and value == device:
            return True
        if op == "=~":
            try:
                if re.fullmatch(value, device):
                    return True
            except re.error:
                continue
    return False


def grafana_writes(ctx):
    """Each write Mercury sent to Grafana (a silence set, moved or expired, C1089): who it was
    for, the silence, its matchers and Grafana's answer, a refused one in danger. A row names
    the network whose Grafana client sent it (a planned-restart window's); one naming none is
    the installation's own, drawn on every network as app updates are. On a device's History,
    the silences whose `device` matcher names that device, and each later write to the same
    silence (C1114)."""
    from modules import grafana_writes as gw
    got = gw.entries()
    if got["error"]:
        return _out(errors=[f"the Grafana write record could not be read: {got['error']}"])
    if ctx["device"]:
        # C1114: a silence is the device's when its recorded `device` matcher selects the name
        # as Grafana would (anchored); a move or expiry is recorded by silence id alone.
        ids = {r.get("silence_id") for r in got["rows"]
               if r.get("silence_id") and _silences_device(r.get("matchers"), ctx["device"])}
        got = dict(got, rows=[r for r in got["rows"] if r.get("silence_id") in ids])

    def what(r):
        verb = _GRAFANA_VERBS.get(r.get("action"), r.get("action") or "?")
        target = ", ".join(r.get("matchers") or []) or r.get("silence_id") or "?"
        until = (f" until {r['ends_at']}" if r.get("ends_at")
                 and r.get("action") != "silence_expired" else "")
        return (f"Grafana silence {verb}: {target}{until}" if r.get("ok") else
                f"Grafana silence NOT {verb}: {target}: {r.get('error') or 'no reason recorded'}")
    return _out([_event(r.get("at"), "grafana", what(r), [],
                        who=_who(r.get("by", ""), r.get("verified", "")),
                        outcome="done" if r.get("ok") else "failed",
                        record=[("Silence", r.get("silence_id")),
                                ("Matchers", ", ".join(r.get("matchers") or [])),
                                ("Ends", r.get("ends_at")), ("Asked by", r.get("via")),
                                ("Reason", r.get("comment")),
                                ("Network", r.get("network") or "the installation's"),
                                ("Grafana's answer", r.get("error") or "taken")])
                 for r in reversed(got["rows"])
                 if r.get("network") in (ctx["ref"].name, None, "") and _recent(ctx, r.get("at"))])


def page_stalls(ctx):
    """Each stall a page recorded as it showed its stale note (C2003, `stall_capture`): the
    page and tab, what the note said, the page's live connection (its state, session,
    transport, reconnect attempts, last error, last announcement and heartbeat heard) and the
    app's view of it (whether the process knew the session, its last heartbeat and
    announcement sent), and the page's recent live events. A row names the network the page
    was on; never one device's."""
    from modules import stall_capture as SC
    if ctx["device"]:
        return _out()
    got = SC.entries()
    if got["error"]:
        return _out(errors=[f"the page stall record could not be read: {got['error']}"])

    def what(r):
        page, live = r.get("page") or {}, r.get("live") or {}
        return (f"A page showed its stale note: {page.get('page') or '?'} (live updates "
                f"{live.get('state') or '?'}; the app: "
                f"{(r.get('server') or {}).get('session') or 'not asked'})")

    def rows(r):
        page, live, server = r.get("page") or {}, r.get("live") or {}, r.get("server") or {}
        return [("Page", page.get("page")), ("Tab", page.get("tab")),
                ("The note said", page.get("words")), ("Shown at", page.get("shown_at")),
                ("Drawn at", page.get("drawn_at")),
                ("Promise", f"{page.get('promise_s')} s" if page.get("promise_s") else ""),
                ("Held for", page.get("held")),
                ("Live state", f"{live.get('state')} since {live.get('since') or '?'}"),
                ("Session", live.get("sid")), ("Transport", live.get("transport")),
                ("Connected at", live.get("connected_at")),
                ("Reconnect attempts", str(live.get("reconnect_attempts", ""))),
                ("Last error", f"{live.get('last_error')} at {live.get('last_error_at')}"
                 if live.get("last_error") else ""),
                ("Last announcement heard", f"{live.get('last_announce_at')} "
                 f"({live.get('last_announce_keys')})" if live.get("last_announce_at") else
                 "none since the page loaded"),
                ("Last heartbeat heard", live.get("last_heartbeat_at") or "none"),
                ("The app's view", f"{server.get('session')}; process {server.get('pid')}; "
                 f"heartbeat sent {server.get('server_last_heartbeat_at') or 'never'}; "
                 f"announcement sent {server.get('server_last_announce_at') or 'never'} "
                 f"({', '.join(server.get('server_last_announce_keys') or [])})"),
                ("Recent live events", " | ".join(r.get("events") or [])),
                ("Network", r.get("network") or "none named")]
    return _out([_event(r.get("at"), "stall", what(r), [], who=_who(r.get("by", ""), ""),
                        outcome="", record=rows(r))
                 for r in reversed(got["rows"])
                 if r.get("network") in (ctx["ref"].name, None, "") and _recent(ctx, r.get("at"))])


def reader_restarts(ctx):
    """Each reader thread Mercury started again after it stopped (C3330, `reader_job`'s
    supervisor): who ("Mercury's self-healing"), the reader, why, and the exception's type. The
    installation's own record, so a row names no device and every network's History shows it."""
    from modules import reader_job
    if ctx["device"]:
        return _out()
    got = reader_job.restarts()
    if got["error"]:
        return _out(errors=[f"the reader restarts record could not be read: {got['error']}"])
    return _out([_event(r.get("at"), "reader_restart",
                        f"Reader {r.get('reader') or '?'} started again: {r.get('why') or '?'}",
                        [], who=r.get("who") or reader_job.RESTART_DOER,
                        record=[("Reader", r.get("reader")), ("Why", r.get("why")),
                                ("Exception", r.get("type") or "none recorded"),
                                ("Restart in the last hour", str(r.get("attempt", ""))),
                                ("Process", str(r.get("pid", "")))])
                 for r in reversed(got["rows"]) if _recent(ctx, r.get("at"))])


#: An alert rule change's kind of row, as its line says it.
_RULE_CHANGE_WORDS = {"added": "added", "changed": "changed", "removed": "removed"}


def alert_rule_changes(ctx):
    """Each change to a Grafana alert rule made in Grafana (C1886; `modules/alert_rule_changes.
    py`, recorded by the alerts reader from the ruler): the rule, its old and new version, what
    changed in words, who Grafana says saved it (or that it does not say) and when. The first
    read of a configuration is one row ("first recorded"), never a change per rule. A row names
    the networks reading that Grafana; one naming none is drawn on every network. A device's
    History draws only a rule whose ``device`` label names it: any other rule is the
    network's."""
    from modules import alert_rule_changes as ARC
    got = ARC.read()
    if got["state"] == "unreadable":
        return _out(errors=[f"the alert rule record could not be read: {got['error']}"])
    name = ctx["ref"].name
    rows = [r for r in got["rows"] if r.get("kind") == "rule"
            and (not r.get("networks") or name in r["networks"])]
    if ctx["device"]:
        rows = [r for r in rows if ctx["device"] in (r.get("devices") or [])]
    rows = [r for r in rows if _recent(ctx, r.get("at"))]

    def version(r):
        if r.get("change") == "changed":
            return f"version {r.get('version_from')} → {r.get('version')}"
        if r.get("change") == "removed":
            return f"was version {r.get('version_from')}"
        return f"version {r.get('version')}"

    def record(r):
        return [("Rule", f"{r.get('title')} ({r.get('uid')})"),
                ("Folder and group", f"{r.get('folder')} › {r.get('group')}"),
                ("Version", version(r)),
                ("Definition hash", (f"{r.get('hash_from') or '—'} → {r.get('hash') or '—'}"
                                     if r.get("change") != "baseline" else r.get("hash"))),
                ("What changed", r.get("summary")),
                ("Saved by (as Grafana says)", r.get("who")),
                ("Saved in Grafana", r.get("updated")),
                ("Seen by Mercury", r.get("seen_at")),
                ("Time shown", r.get("at_basis")),
                ("Read from", f"Grafana's ruler, by the alerts reader ({r.get('store')})"),
                ("Networks", ", ".join(r.get("networks") or []) or "every network"),
                ("Devices", ", ".join(r.get("devices") or [])
                 or "none by label: the network's record only")] + written_by(r)

    remeasures = []

    def written_by(r):
        """C1901: a heartbeat rule Grafana's file provisioning loaded names the re-measure
        whose file it loaded: the newest one at or before the change that wrote this rule's
        uid (`heartbeat_windows.device_uid`), or removed it."""
        if r.get("provenance") != "file" or r.get("change") == "baseline":
            return []
        from modules import heartbeat_windows as hw
        if not remeasures:
            remeasures.append(hw.records()["rows"])
        t = epoch(r.get("at"))
        hit = [w for w in remeasures[0] if epoch(w.get("at")) <= t
               and r.get("uid") in {hw.device_uid(d) for d in
                                    set(w.get("windows") or {}) | set(w.get("removed") or [])}]
        if not hit:
            return []
        w = hit[-1]
        return [("Written by Mercury", f"the heartbeat windows' re-measure by "
                                       f"{w.get('actor') or 'an unnamed actor'} at {w.get('at')} "
                                       "(History, Heartbeat windows): this provisioning loaded "
                                       "its file")]

    def unmoved(r):
        """A save that changed nothing the rule evaluates or sends: its version moved, its
        definition hash (`alert_rule_changes.definition_hash`) did not."""
        return (r.get("change") == "changed" and bool(r.get("hash"))
                and r.get("hash_from") == r.get("hash"))

    def one(r):
        verb = _RULE_CHANGE_WORDS.get(r.get("change"), r.get("change") or "?")
        what = f"Alert rule {verb} in Grafana: {r.get('title')}, {version(r)}"
        if r.get("change") == "changed" and r.get("summary"):
            what += f": {r['summary']}"
        return _event(r.get("at"), "alert_rule", what, r.get("devices") or [],
                      who=r.get("who", ""), detail=r.get("at_basis", ""),
                      outcome=r.get("change", ""), record=record(r))

    events, firsts, resaved = [], {}, {}
    for r in rows:
        if r.get("change") == "baseline":
            firsts.setdefault((r.get("store"), r.get("seen_at")), []).append(r)
            continue
        if unmoved(r):
            resaved.setdefault((r.get("store"), r.get("seen_at"), r.get("who", "")),
                               []).append(r)
            continue
        events.append(one(r))
    # A save burst (C3399; the operator, 2026-11-13: "History groups Grafana saves whose
    # definition hash didn't change into one row per save burst ("Grafana re-saved 27 rules: no
    # change to what they evaluate"), and only real changes stand alone"): the saves one read of
    # the ruler found (its ``seen_at``) by one person whose definition hash did not move, one
    # row, each rule listed where it opens. A save whose hash moved is never among them.
    for (store, seen, who), rs in resaved.items():
        if len(rs) == 1:
            events.append(one(rs[0]))
            continue
        ats = sorted(iso(r.get("at")) for r in rs)
        events.append(_event(ats[-1], "alert_rule",
                             f"Grafana re-saved {len(rs)} rules: no change to what they "
                             "evaluate",
                             sorted({d for r in rs for d in r.get("devices") or []}),
                             who=who, detail=f"Saved from {ats[0]} to {ats[-1]}",
                             outcome="unchanged",
                             record=[("Read from", f"Grafana's ruler, by the alerts reader "
                                                   f"({store})"), ("Seen by Mercury", seen)]
                             + [(r.get("title"), f"{version(r)}, saved {r.get('updated')}, "
                                                 f"definition hash {r.get('hash')} unchanged")
                                for r in rs]))
    for (store, seen), rs in firsts.items():
        n = len(rs)
        events.append(_event(seen, "alert_rule",
                             f"Alert rules first recorded from Grafana: {n} rule"
                             f"{'' if n == 1 else 's'}, each at its version",
                             sorted({d for r in rs for d in r.get("devices") or []})
                             if ctx["device"] else [],
                             who="Mercury's alerts reader",
                             detail=("the first read of this Grafana's rules: no change, the "
                                     "state each later change is judged against"),
                             outcome="baseline",
                             record=[("Read from", f"Grafana's ruler, by the alerts reader "
                                                   f"({store})")]
                             + [(r.get("title"), f"version {r.get('version')}, hash "
                                                 f"{r.get('hash')}, saved by {r.get('who')}")
                                for r in rs]))
    events.sort(key=lambda e: e["at"], reverse=True)
    return _out(events[:ctx["limit"]],
                cut=([f"the alert rule changes' newest {ctx['limit']}"]
                     if len(events) > ctx["limit"] else []))


def heartbeat_windows(ctx):
    """Each re-measure of the heartbeat windows written from Monitoring (C360: `heartbeat_apply`
    kept a record nothing drew): who, how many windows changed, and each device's window. The
    record is the installation's (`SHARED_BY_DEVICE`), so a network draws a re-measure that
    named one of its own devices, and a device's page one that named it."""
    from modules import heartbeat_windows as hw
    got = hw.records()
    if got["error"]:
        return _out(errors=[f"the heartbeat windows' record could not be read: {got['error']}"])
    events = []
    for r in reversed(got["rows"]):
        windows = r.get("windows") or {}
        # A retirement's removal of one device's rule (C1338) names the device it removed.
        removed = [d for d in r.get("removed") or [] if d]
        ours = sorted(d for d in set(windows) | set(removed) if _ours(ctx, d, r.get("at", "")))
        if not ours or not _recent(ctx, r.get("at")):
            continue
        events.append(_event(r.get("at"), "heartbeat",
                             (f"Heartbeat rule removed: {', '.join(removed)}" if removed else
                              f"Heartbeat windows re-measured: {r.get('changes', 0)} changed"),
                             ours, who=r.get("actor", ""),
                             detail=((r.get("why") or "retired") + "; " if removed else "")
                             + "written for Grafana's next restart (its host step)",
                             outcome="done",
                             record=[("File", r.get("path"))]
                             + [(d, "rule removed" if d in removed else
                                 f"{windows[d]} s" if windows[d] else "no window")
                                for d in ours]))
    return _out(events[:ctx["limit"]])


def topology_expected(ctx):
    """Each island declared expected on Topology, or withdrawn: who, which device, why."""
    from modules import topology_expected as TE
    got = TE.history(getattr(ctx["ref"], "data_dir", ""))
    if got["error"]:
        return _out(errors=[f"the expected-island record could not be read: {got['error']}"])
    def said(r):
        key = r.get("device", "?")
        if key == TE.words_for(key):
            return key + (" declared an expected island: " + r.get("reason", "")
                          if r.get("action") == "declared" else " no longer an expected island")
        # C1487: a weak point accepted by design, or no longer.
        return (("Accepted by design: " if r.get("action") == "declared"
                 else "No longer accepted: ") + TE.words_for(key)
                + (f" ({r.get('reason', '')})" if r.get("action") == "declared" else ""))

    def devices(key):
        if key.startswith(TE.SPOF):
            return [key[len(TE.SPOF):]]
        if key.startswith(TE.BRIDGE):
            return key[len(TE.BRIDGE):].split("~")
        return [key]

    return _out([_event(r.get("at"), "expected", said(r), devices(r.get("device", "")),
                        who=r.get("actor", ""),
                        record=[("Device", r.get("device")), ("Action", r.get("action")),
                                ("Reason", r.get("reason"))])
                 for r in reversed(got["rows"])
                 if any(_mine(ctx, d) for d in devices(r.get("device", "")))
                 and _recent(ctx, r.get("at"))])


def topology_layout(ctx):
    """Each device a person moved on Topology, and each Reset layout (C661): who, which device,
    where to. A device's History lists its own moves; a reset belongs to the network."""
    from modules import topology_positions as TP
    got = TP.history(getattr(ctx["ref"], "data_dir", ""))
    if got["error"]:
        return _out(errors=[f"the Topology layout record could not be read: {got['error']}"])
    rows = []
    for r in reversed(got["rows"]):
        device = r.get("device", "")
        if not _recent(ctx, r.get("at")) or (ctx.get("device") and not device) or \
                (device and not _mine(ctx, device)):
            continue
        to = r.get("to") or []
        rows.append(_event(r.get("at"), "layout",
                           f"{device} moved on Topology"
                           + (f" to ({to[0]}, {to[1]})" if len(to) == 2 else "")
                           + ", the network's layout saved for everyone"
                           if r.get("action") == "moved" else
                           f"{device}'s place removed from Topology's layout: it was retired"
                           if r.get("action") == "forgot" else
                           "Topology's layout reset: the generated one drawn for everyone",
                           [device] if device else [], who=r.get("actor", ""),
                           record=[("Action", r.get("action")), ("Device", device),
                                   ("Places", r.get("places"))]))
    return _out(rows)


def saved_fixes(ctx):
    """Each saved fix deleted or restored on its own page (the operator, 2026-11-16: "recorded
    in History"): who, when, the fix's name and the reason, from the fix's own ``retirements``
    in the saved-plans store (`saved_plans.retire`), the network's fixes (its own and the
    shared ones, deleted ones included). The network's; no device's History lists them."""
    from modules.nsot import saved_plans as S
    if ctx.get("device"):
        return _out()
    got = S.read()
    if got.get("unreadable"):
        return _out(errors=[f"the saved-plans store could not be read: {got['unreadable']}"])
    events = []
    for key, f in S.fixes(ctx["ref"].name, deleted=True).items():
        for r in f.get("retirements") or []:
            if not _recent(ctx, r.get("at")):
                continue
            action = "Deleted" if r.get("action") == "deleted" else "Restored"
            events.append(_event(
                r.get("at"), "fix", f"Saved fix “{f.get('name') or key}” {action.lower()}", [],
                who=r.get("by", ""), detail=r.get("reason", ""),
                record=[("Action", action), ("Fix", f.get("name") or key),
                        ("Reason", r.get("reason")), ("Verified", r.get("verified"))]))
        # Written, edited, a new version, set Automatic (board fix-manual-controls, the
        # operator, 2026-11-16: "said on the page and in History"), each kept on the fix.
        for ch in f.get("changes") or []:
            if not _recent(ctx, ch.get("at")):
                continue
            what = str(S.CHANGE_WORDS.get(ch.get("action"), ch.get("action")) or "")
            if ch.get("action") == "new_version":
                what += f" ({ch.get('version')})"
            events.append(_event(
                ch.get("at"), "fix", f"Saved fix “{f.get('name') or key}” {what}", [],
                who=ch.get("by", ""), detail=ch.get("words", ""),
                record=[("Action", what), ("Fix", f.get("name") or key),
                        ("Version", ch.get("version")), ("What", ch.get("words"))]))
    events.sort(key=lambda e: e["at"], reverse=True)
    return _out(events[:ctx["limit"]])


def saved_views(ctx):
    """Each History › Query view saved, pinned, unpinned or removed (C667): who, its title and
    the question it opens. The network's; no device's History lists them."""
    from modules import saved_views as SV
    if ctx.get("device"):
        return _out()
    got = SV.history(getattr(ctx["ref"], "data_dir", ""))
    if got["error"]:
        return _out(errors=[f"the saved-views record could not be read: {got['error']}"])
    return _out([_event(r.get("at"), "view",
                        f"History › Query view “{r.get('title', '?')}” "
                        f"{r.get('action', '?')}", [], who=r.get("actor", ""),
                        record=[("Action", r.get("action")), ("Title", r.get("title")),
                                ("Opens", r.get("address"))])
                 for r in reversed(got["rows"]) if _recent(ctx, r.get("at"))])


def remote_verifies(ctx):
    """Each Verify of the network's remote (C1075): who, when, the read-only checks or every
    check with the write probe, and each failed check with its remedy, as the remote card
    draws the latest. The network's; no device's History lists them."""
    from modules.nsot import remote as R
    from modules.redact import redact_text
    if ctx.get("device"):
        return _out()
    got = R.verify_history(getattr(ctx["ref"], "data_dir", ""))
    if got["error"]:
        return _out(errors=[f"the remote's record could not be read: {got['error']}"])
    events = []
    for v in reversed(got["rows"]):
        if not _recent(ctx, v.get("at")):
            continue
        which = "every check, the write probe among them" if v.get("write_probe") else \
            "the read-only checks"
        # Each failed check's words are the check's, masked on the way out as the card's are.
        failed = [{k: redact_text(str(f.get(k) or "")) for k in ("name", "detail", "fix")}
                  for f in v.get("failed") or [] if isinstance(f, dict)]
        said = "Remote verified: every check passed" if v.get("ok") else \
            "Remote verify failed: " + ", ".join(f["name"] or "?" for f in failed)
        events.append(_event(
            v.get("at"), "remote_verify", said, [],
            who=v.get("by", ""), detail=which, outcome="ok" if v.get("ok") else "failed",
            record=[("Checks", which)] + [
                (f"Failed: {f['name'] or '?'}",
                 " ".join(x for x in (f["detail"], f"To fix: {f['fix']}" if f["fix"] else "")
                          if x))
                for f in failed]))
    return _out(events)


def _netbox_import(name, j):
    """One import's row (B8) from its job record (`netbox_jobs.history`): its result as the
    NetBox page's card draws it, read from the job, never recomputed."""
    result = (j.get("results") or {}).get(name) or {}
    said = str((result.get("happened") or {}).get("summary") or "")
    every = j.get("operation") == "import_all"
    head = "NetBox import" + (" of every network" if every else "")
    if j.get("state") == "importing":
        what, outcome = (f"{head} started: it has recorded no end (running, or cut off by a "
                         "restart of the app)"), "running"
    elif j.get("outcome") == "failed":
        # The result beside a failed import is the network's LAST recorded one, which may be an
        # earlier import's: it is not drawn as this one's.
        what, outcome = f"{head} failed before it finished: the app's log names why", "failed"
    else:
        what = f"{head}: " + (said or "it ended and recorded no result")
        outcome = result.get("level") or "nothing recorded"
    # A confirmed job's `actor` is who confirmed it, `previewed_by` who previewed it (B2's
    # shape); a record without `previewed_by` predates that, and its `actor` previewed it.
    confirmed = "previewed_by" in j
    who = j.get("actor") or ""
    if who and not confirmed:
        who += " (who previewed it: this record predates naming who confirmed it)"
    return _event(j.get("started_at") if j.get("state") == "importing" else j.get("at"),
                  "netbox", what, [], who=who, outcome=outcome,
                  record=[("Network", "every network" if every else name),
                          ("Outcome", outcome), ("Started", j.get("started_at")),
                          ("Ended", j.get("at") if j.get("state") != "importing" else ""),
                          ("Confirmed by", j.get("actor") if confirmed else ""),
                          ("Previewed by", j.get("previewed_by") if confirmed
                           else j.get("actor")), ("Job", j.get("id"))])


def _netbox_hosts(name, j):
    """One Add hosts to NetBox…, or one moved host's cable, as its row (C2973), from its job's
    record (modules/nsot/hosts_op.py): who confirmed it, each host written by name, and each one
    that was not, with why."""
    result, move = j.get("result") or {}, (j.get("plan") or {}).get("move") or {}
    rows = result.get("rows") or []
    done, failed = ([r for r in rows if bool(r.get("ok")) is ok] for ok in (True, False))
    if j.get("state") == "importing":
        what, outcome = ("Hosts to NetBox started: it has recorded no end (running, or cut off "
                         "by a restart of the app)"), "running"
    elif not rows:
        what = f"Hosts to NetBox: nothing was written: {result.get('error') or 'no reason kept'}"
        outcome = "refused" if result.get("refused") else "failed"
    elif move:
        what = (f"NetBox: {move.get('name')}'s cable "
                + (f"moved from {move.get('was')} to {move.get('at')}" if done else
                   f"was not moved to {move.get('at')}: {failed[0].get('error')}"))
        outcome = "done" if done else "failed"
    else:
        what = (f"{len(done)}{f' of {len(rows)}' if failed else ''} "
                f"{'host' if len(rows) == 1 else 'hosts'} added to NetBox"
                + (": " + ", ".join(r["name"] for r in done) if done else ""))
        outcome = "done" if not failed else "partly done" if done else "failed"
    return _event(j.get("started_at") if j.get("state") == "importing" else j.get("at"),
                  "netbox", what, [], who=j.get("actor") or "", outcome=outcome,
                  record=[("Network", name), ("Outcome", outcome),
                          ("Started", j.get("started_at")),
                          ("Ended", j.get("at") if j.get("state") != "importing" else ""),
                          ("Confirmed by", j.get("actor")),
                          ("Previewed by", j.get("previewed_by")),
                          *([] if move else [("Not added", f"{r['name']}: {r.get('error')}"
                                              + (f"; {r['left']}" if r.get("left") else ""))
                                             for r in failed]),
                          ("Job", j.get("id"))])


def _netbox_removal(r):
    """One Remove or Stop tracking's row (C954) from the removal record, in the words its
    result is drawn in on the NetBox page (`netbox_removal_result`, the same computation)."""
    from modules.preview_confirm import netbox_removal_result

    drawn = netbox_removal_result(r)
    forget = bool(r.get("forget_only"))
    what = ("NetBox: stopped tracking: " if forget else "NetBox removal: ") + \
        str((drawn.get("happened") or {}).get("summary") or "")
    return _event(r.get("at"), "netbox", what, [], who=r.get("actor", ""),
                  outcome=drawn.get("level", ""),
                  record=[("Network", r.get("list")), ("Outcome", drawn.get("level")),
                          ("Operation", "Stop tracking (deletes nothing in NetBox)" if forget
                           else "Remove from NetBox"),
                          ("Deleted", str(len(r.get("deleted") or [])) if not forget else ""),
                          ("Left alone", str(len(r.get("skipped") or [])) if not forget else ""),
                          ("Refused by NetBox", str(len(r.get("failed") or []))
                           if r.get("failed") else ""),
                          ("Forgotten", str(len(r.get("forgotten") or [])) if forget else ""),
                          ("Error", r.get("error"))])


def netbox(ctx):
    """Each import of this network into NetBox, each Add hosts to NetBox… (C2973), and each
    Remove from NetBox and Stop tracking (C954), from the records those operations write (B8: the operator's import was in neither
    History nor any record History read): who confirmed it, when, its counts in the NetBox
    page's own words, and its outcome. The network's own records, so no device's History lists
    them; an import of every network is each network's it names."""
    from modules import netbox_guard, netbox_jobs
    if ctx.get("device"):
        return _out()
    name = ctx["ref"].name
    events, errors = [], []
    got = netbox_jobs.history(name)
    if got["error"]:
        errors.append(f"the NetBox import record could not be read: {got['error']}")
    events += [(_netbox_hosts if j["operation"] == "hosts" else _netbox_import)(name, j)
               for j in got["rows"]]
    removals = netbox_guard.read_removals(name)
    if removals["state"] == "unreadable":
        errors.append(f"the NetBox removal record could not be read: {removals['error']}")
    events += [_netbox_removal(r) for r in removals["rows"]]
    events = [e for e in events if _recent(ctx, e["at"])]
    events.sort(key=lambda e: epoch(e["at"]), reverse=True)
    return _out(events[:ctx["limit"]], errors,
                cut=[f"NetBox's newest {ctx['limit']}"] if len(events) > ctx["limit"] else [])


#: The reveal record's kinds this view leaves to another, each with why. Every other kind, a
#: new one included, is drawn by `reveals` (who, when, which object; never a value).
REVEALS_ELSEWHERE = {
    "breakglass_record": "the break-glass export: History's `breakglass` source draws it from "
                         "the export's own log, with its download verdicts, under Reveals too "
                         "(C849)",
    "bootstrap_config_refused": "a TFTP request the ZTP responder refused: nothing was served, "
                                "so nothing was revealed (a pending device's page reads it, "
                                "modules/nsot/ztp.py)",
}


def _reveal_network(r) -> str:
    """The network a reveal row names: its `list`, or a bootstrap's ``list=<name>`` detail;
    "" for a row recorded before reveals named one."""
    name = str(r.get("list") or "").strip()
    if not name:
        m = re.match(r"list=(.+)$", str(r.get("detail") or ""))
        name = m.group(1).strip() if m else ""
    return name


def _reveal_drawn(r) -> tuple:
    """``(what, record)`` for one reveal row: the object revealed, from the fields its kind
    records, each masked again on the way out. Only named fields are read, so a field holding
    a value is never drawn whatever it is called."""
    from modules.redact import redact_text

    def m(value):
        return redact_text(str(value)) if value not in (None, "") else ""

    what, dev, detail = str(r.get("what") or ""), m(r.get("target")), m(r.get("detail"))
    if what == "log_line":
        stream = ", ".join(f'{k}="{m(v)}"' for k, v in sorted((r.get("stream") or {}).items()))
        at = m(r.get("line_at"))
        # C3290: the line's instant to the second (its nanoseconds stay in the record), which
        # the timeline draws in the viewer's zone (`times`).
        said = at[:19] + "Z" if re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", at) else at
        return (f"Log line revealed: {dev or 'a line'} at {said}",
                [("Line", f"{{{stream}}} at {at}"),
                 ("What was shown", f"the masked line, sha256 {m(r.get('shown_sha256'))}")])
    if what == "golden_config":
        return (f"Saved config revealed: {dev} at {detail[:10]}",
                [("Device", dev), ("Version", detail)])
    if what == "golden_diff":
        return f"Saved config diff revealed: {dev}, {detail}", [("Device", dev), ("Versions", detail)]
    if what == "bootstrap_config" and str(r.get("actor") or "").startswith("ztp:"):
        return (f"Bootstrap config served to {dev} over TFTP",
                [("Device", dev), ("Asked from", m(r.get("peer"))), ("File", m(r.get("file"))),
                 ("What was served", f"sha256 {m(r.get('sha256'))}" if r.get("sha256")
                  else "")])
    if what == "bootstrap_config":
        return f"Bootstrap config revealed: {dev}", [("Device", dev)]
    return (f"{what.replace('_', ' ').capitalize() or 'Something'} revealed: {dev or '?'}",
            [("Kind", m(what)), ("Object", dev)])


def reveals(ctx):
    """Every reveal the reveal record holds (C837; C818's log lines first): a golden version,
    a golden diff, a bootstrap config (to a person, or served to a device over TFTP), a log
    line, and any kind added later; who, when, which object and the reason where the kind
    records one, never the value, which the record does not hold (and a field that did is not
    read). The break-glass export is its own source (`REVEALS_ELSEWHERE`). A reveal about a
    device outside the list's inventory is the network's own record; one recorded before
    reveals named their network is drawn by its device's name, and says so."""
    from modules import reveal_audit
    from modules.redact import redact_text
    got = reveal_audit.read()
    if got["state"] == "unreadable":
        return _out(errors=[f"the reveal record could not be read: {got['error']}"])
    events, more = [], False
    for r in got["rows"]:
        if r.get("what") in REVEALS_ELSEWHERE:
            continue
        dev = str(r.get("target") or "")
        net = _reveal_network(r)
        if net and net != ctx["ref"].name:
            continue
        if not net and not (dev and _ours(ctx, dev, r.get("at", ""))):
            continue
        if (ctx["device"] and dev != ctx["device"]) or not _recent(ctx, r.get("at")):
            continue
        if len(events) >= ctx["limit"]:
            more = True
            break
        what, record = _reveal_drawn(r)
        reason = redact_text(str(r.get("reason") or ""))
        devices = [dev] if dev and (ctx["members"] is None or dev in ctx["members"]) else []
        events.append(_event(
            r.get("at"), "reveal", what, devices, who=r.get("actor", ""), detail=reason,
            record=record + [("Reason", reason), ("Verified", r.get("kind")),
                             ("Network", "" if net else "not recorded (drawn by its device's "
                                                        "name)")]))
    return _out(events, cut=[f"the reveals' newest {ctx['limit']}"] if more else [])


def show_commands(ctx):
    """Each Show commands run (C547, C548; board D's row): who (the agent, for a person), the
    commands, the devices, and each one's outcome. Its answers stay on the run's own page.
    A read an operation or a heal made as part of its own run (``part_of``, `reads.within`)
    is no row here: it is listed in that run's record, under the step that made it
    (the operator, 2026-11-11). A read kept before that rule carries no such field and stays a
    row, as it was recorded."""
    from modules.nsot import reads
    got = reads.runs(ctx["ref"].name, device=ctx["device"], limit=ctx["limit"],
                     data_dir=getattr(ctx["ref"], "data_dir", ""), part=False,
                     until=ctx.get("until"))
    errors = ([f"{W.counted(len(got['unreadable']), 'Show commands record')} could not be read: "
               f"{', '.join(got['unreadable'][:5])}"] if got["unreadable"] else [])
    events = []
    for r in got["runs"]:
        hosts = [h for h in r.get("devices") or [] if _mine(ctx, h)]
        if not hosts or not _recent(ctx, r.get("started_at")):
            continue
        s = r.get("summary") or {}
        outcome = ("refused" if r.get("state") == "refused" else
                   "running" if r.get("state") == "running" else
                   # The run's job raised (`reads.fail`): what it had read, then that it failed.
                   f"failed ({s.get('words') or 'nothing read'})" if r.get("state") == "failed"
                   else s.get("words", ""))
        what = f"Show commands: {'; '.join(r.get('commands') or [])[:120]}"
        lp = r.get("logging_path") or {}
        if r.get("purpose") == "test the logging path":
            # Board F's History row: what to act on first, in the test's own words.
            n = len(r.get("devices") or [])
            what = f"Logging path on {n} device{'s' if n != 1 else ''}"
            if lp.get("state") == "done":
                order = ("not received", "not sent", "unknown", "received")
                outcome = ", ".join(f"{lp['counts'][k]} {k}" for k in order
                                    if lp.get("counts", {}).get(k))
            elif r.get("state") not in ("refused", "failed"):
                outcome = "watching"
        # Whom each device's read signed in as (H28's read-only account, C2661): its account's
        # name and the profile it came from, never a password.
        signed = "; ".join(
            f"{h}: {s['username']} ({s.get('source') or 'no profile recorded'})"
            for h in hosts
            for s in [((r.get("results") or {}).get(h) or {}).get("signed_in_as") or {}]
            if s.get("username"))
        events.append(_event(r.get("started_at"), "show_commands", what,
                             hosts, who=reads.actor_words(r),
                             detail=(r.get("refused") or r.get("failed") or r.get("purpose")
                                     or (f"Why: {r['reason']}" if r.get("reason") else "")),
                             outcome=outcome,
                             record=[("Run", r.get("id")), ("Devices", len(r.get("devices") or [])),
                                     ("Outcome", outcome), ("Signed in as", signed)]))
    return _out(events, errors)


def _run_reads(steps) -> list:
    """An operation's own reads, as its record keeps them under each step (`reads.keep_read`):
    one line a step, counted, never a row a read (the operator, 2026-11-11). The answers stay
    in the reads store, each named by its id in the run's record."""
    from modules.nsot import reads
    from modules.redact import redact_text
    out = []
    for s in steps or []:
        words = reads.reads_words(s) if isinstance(s, dict) else ""
        if words:
            out.append((f"Reads, {s.get('step') or 'a step'}", redact_text(words)))
    return out


def _read_answers(steps, network: str) -> list:
    """Where each step's newest stored read answer opens (C3087: one press from the
    operation's record to what it read): ``[{"step", "run", "list"}]``, one per step that kept
    a read through the reads engine (its ``read_id``, the engine's run holding the masked
    answer), in the steps' order; a read with no id (not a device's through the engine) opens
    nothing."""
    out = []
    for s in steps or []:
        if not isinstance(s, dict):
            continue
        ids = [e.get("read_id") for e in s.get("reads") or []
               if isinstance(e, dict) and e.get("read_id")]
        if ids:
            out.append({"step": str(s.get("step") or "a step"), "run": str(ids[-1]),
                        "list": network})
    return out


def privileged(ctx):
    """Each Tier 2 run (Run a privileged command…, modules/nsot/privileged.py): who, why, the
    command, and its verdict. Its kept before-state stays in the record."""
    from modules.nsot import privileged as P
    from modules import plan_engine as PE
    got = P.runs(ctx["ref"].name, device=ctx["device"], limit=ctx["limit"],
                 data_dir=getattr(ctx["ref"], "data_dir", ""), plans=True,
                 until=ctx.get("until"))
    errors = ([f"{len(got['unreadable'])} Tier 2 record(s) could not be read: "
               f"{', '.join(got['unreadable'][:5])}"] if got["unreadable"] else [])
    events = []
    for r in got["runs"]:
        # An approved plan's record names no device: its steps' are its own (C4594: every plan's
        # run was left out here), and one whose steps act on none is the network's.
        hosts = PE.devices_of(r) if r.get("key") == PE.KEY else [r.get("device", "")]
        host = hosts[0] if hosts else ""
        if not (any(_mine(ctx, h) for h in hosts) if hosts else not ctx["device"]) \
                or not _recent(ctx, r.get("started_at")):
            continue
        state = r.get("state", "")
        outcome = {"done": "done, verified", "unverified": "done, not verified",
                   "refused": "not sent", "failed": "failed", "running": "running"}.get(state, state)
        # C2838: a telemetry re-subscribe or re-add keeps its record here too, said as itself;
        # an approved plan's run by its title, never its key (the operator, 2026-11-16: "No
        # IDs as titles").
        title = (f"Telemetry: {r.get('command', '')}" if str(r.get("key") or "").startswith(
            "telemetry-") else f"Plan: {r.get('title') or PE.words_of(r.get('plan'))}"
            if r.get("key") == PE.KEY else f"Privileged: {r.get('command', '')}")
        # A record that says how its person was verified (a re-subscribe's ``actor_verified``)
        # is drawn with it; one that does not (a Tier 2 run's) names its actor as before.
        how = r.get("actor_verified")
        who = _who(r.get("actor", ""), how) if how else r.get("actor", "")
        if (r.get("proposed") or {}).get("source") == "ai":
            who = PE.by_words(r)            # the AI's plan, who asked and who approved (C3698)
        script = (r.get("authority") or {}).get("script")
        if script:
            # A saved script's run is Mercury's self-healing, never the promoter's own press
            # (the operator, 2026-11-15).
            from modules.nsot import saved_plans
            who = saved_plans.actor_words(saved_plans.scripts(ctx["ref"].name).get(script)
                                          or {"name": script})
        events.append(_event(r.get("started_at"), "privileged",
                             title, hosts,
                             who=who,
                             detail=r.get("reason", ""), outcome=outcome,
                             record=[("Run", r.get("id")), ("Reason", r.get("reason")),
                                     ("Verify", (r.get("verify") or {}).get("words")),
                                     ("Why", r.get("why")), ("Verified by", how),
                                     ("AI call", (r.get("proposed") or {}).get("call"))]
                             + _run_reads(r.get("steps"))))
        events[-1]["read_answers"] = _read_answers(r.get("steps"), ctx["ref"].name)
        # C3172: a re-subscribe or re-add opens its card, drawn from this record on its
        # device's page (`run_card.named_record`); a Tier 2 run's (one of its commands), its
        # result card drawn from this record there too (`device_v2._tier2_result`, C3177).
        from modules.heal import resubscribe as RS
        # A run an incident's approved plan made (the plan's own record, or a step's run whose
        # record names the incident) opens the run's one home, its incident's card at its
        # stepper (`plan_engine.run_page`; the operator, 2026-11-16).
        incident = (r.get("incident") if r.get("key") == PE.KEY else
                    (r.get(RS.FIXIT_FIELD) or {}).get("incident")
                    if isinstance(r.get(RS.FIXIT_FIELD), dict) else "")
        home = (PE.run_page(ctx["ref"].name, PE.INCIDENT_FIX, {"incident": incident},
                            r.get("id") or "") if incident else "")
        if home and r.get("id"):
            events[-1]["card"] = {"device": host, "list": ctx["ref"].name, "run": r["id"],
                                  "page": home}
        elif r.get("key") == PE.KEY and r.get("id"):
            # Any other plan's run, its own page, drawn from this record.
            events[-1]["card"] = {"device": host, "list": ctx["ref"].name, "run": r["id"],
                                  "page": PE.run_page(ctx["ref"].name, r.get("plan"), None,
                                                      r["id"]).replace("{job}", "")}
        elif ((r.get("key") in RS.RUN_KEYS or (r.get("key") in P.COMMANDS and state != "running"))
              and r.get("id") and host):
            events[-1]["card"] = {"device": host, "list": ctx["ref"].name, "run": r["id"]}
    return _out(events, errors)


#: What an SDN operation's record is called, by its ``response.kind`` (a person's own flow
#: change carries none).
SDN_KINDS = {"response": "Response", "expiry": "Meter expiry",
             # A lost response put back (C2018); its record names the operation it re-applies.
             "reapply": "Re-apply", "policy": "Policy", "dhcp-steering": "DHCP steering",
             # A committed policy ended whole, or its missing flows put back (C1913).
             "policy_withdraw": "Policy withdrawn", "policy_put_back": "Policy put back",
             # A switch's OpenFlow configuration (modules/sdn/openflow_config.py).
             "openflow_config": "OpenFlow configuration"}
#: What each request a flow operation sent did (`flow_ops`' roles), singular and plural.
SDN_SENT = (("add_flow", "flow added", "flows added"),
            ("remove_flow", "flow removed", "flows removed"),
            ("edit_flow", "flow changed", "flows changed"),
            ("add_meter", "meter added", "meters added"),
            ("remove_meter", "meter removed", "meters removed"))


def _sdn_switch_names(ref, rows: list) -> dict:
    """``{datapath id (16 hex): the switch's name}`` for the network *ref*, from stored state
    only and one read for the whole page: the committed NSOT export's devices
    (`openflow_values.datapath_names`, read in the reference's own repository, so nothing is
    resolved or created by name), then each datapath a recorded OpenFlow configuration
    read from its own switch (a switch NetBox gives no datapath id for). A datapath in neither
    has no name here, and its row says so rather than naming a guess."""
    from modules.nsot import export as X
    from modules.sdn import openflow_values

    names = {}
    for r in rows:
        response = r.get("response") or {}
        if response.get("kind") == "openflow_config" and response.get("device") \
                and r.get("dpid_hex"):
            names[str(r["dpid_hex"]).lower()] = response["device"]
    try:
        from modules.nsot.repo import has_repository
        # A network with no repository yet has no export, and nothing is made to find out.
        got = (X.read_in(ref.repo_dir, network=ref.name) if has_repository(ref.repo_dir)
               else {"ok": False})
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        log.warning("history: %s's NSOT export could not be read for its switches' names: %s",
                    ref.name, type(exc).__name__)
        return names
    if got.get("ok"):
        names.update(openflow_values.datapath_names(got["export"]))
    return names


def _sdn_sent(r: dict, configured: bool) -> str:
    """What the run sent, in words: an OpenFlow configuration's lines or transaction
    (`openflow_config.sent_words`), a flow operation's requests counted by what each did."""
    sent = r.get("sent") or []
    if configured:
        from modules.sdn import openflow_config
        return openflow_config.sent_words(sent) and f"{openflow_config.sent_words(sent)} sent"
    said = []
    for role, one, many in SDN_SENT:
        n = sum(1 for s in sent if s.get("role") == role)
        if n:
            said.append(f"{n} {one if n == 1 else many}")
    return ", ".join(said)


def sdn_refused_by(row: dict) -> str:
    """What of the protected set refused a write, from its record (`flow_intent.
    record_refusal`): each class, object or the control channel by name, with its invariant
    and its citation, "dhcp (untouchable; B, C2379); dns (must_reach dns; B, C2379)"."""
    said = []
    for b in row.get("refused_by") or []:
        inside = "; ".join(x for x in (b.get("invariant"), b.get("citation")) if x)
        said.append(f"{b.get('name') or 'the protected set'}" + (f" ({inside})" if inside else ""))
    return "; ".join(said)


def _sdn_refusal(r: dict, switch: str, members) -> dict:
    """One press the protected set refused, as History's row (C2944): what was refused and
    where, the switch by its name, who with how they were verified, the refusal's words, and
    under the record what was asked and each thing that refused it. Nothing was sent."""
    from modules.sdn import flow_intent

    what = flow_intent.REFUSED_WHAT.get(r.get("what"), "flow change")
    stage = flow_intent.REFUSED_STAGE.get(r.get("stage"), "")
    policy = r.get("policy") or {}
    where = switch or ("a switch no stored read names" if r.get("dpid_hex") else "")
    head = f"{what[0].upper()}{what[1:]} refused by the protected set"
    event = _event(
        r.get("at"), "sdn",
        f"{head}{' on ' + where if where else ''} {stage}: nothing sent".replace("  ", " "),
        [switch] if switch and (members is None or switch in members) else [],
        subject=switch, who=_who(r.get("actor", ""), r.get("actor_verified", "")),
        detail=str(r.get("words") or ""), outcome="refused",
        record=[("Refusal", r.get("id")), ("Asked", "; ".join(r.get("asked") or [])),
                ("Refused by", sdn_refused_by(r)),
                ("From", "; ".join(b.get("source") or "" for b in r.get("refused_by") or []
                                   if b.get("source"))),
                ("Policy", policy.get("id")), ("AI call", r.get("call_id")),
                ("Datapath", r.get("dpid_hex")), ("Controller", r.get("connection")),
                ("Verified by", r.get("actor_verified"))])
    event["record_closed"] = True
    return event


def _sdn_auto_who(r: dict) -> str:
    """Who an SDN operation was by: its actor, with how they were verified when that was not a
    verified sign-in (C3023, `_who`), and for AUTO who turned it on, their reason and the basis
    AUTO acted on for the source (C4154: NetBox's declaration, C4133, or the flows)."""
    who = r.get("actor", "")
    if r.get("mode") != "auto":
        return _who(who, r.get("actor_verified", ""))
    auto = r.get("autonomous") or {}
    return (f"{who} (autonomous: AUTO by {auto.get('by')}, {auto.get('reason')}"
            + (f"; its source: {auto['source']}" if auto.get("source") else "") + ")")


def sdn_operations(ctx):
    """Each SDN operation (PHASE8_PLAN 17.1 S8 and S16, modules/sdn/flow_ops.py; a switch's
    OpenFlow configuration, modules/sdn/openflow_config.py): a person's flow change, a response
    or a configuration, who confirmed it (or AUTO, with its reason), what it sent, Verify's
    checks and the outcome.

    **The row names its switch** (the operator, 2026-11-10: "The History record's Device column
    says 'fleet' instead of the switch"): a configuration's is the device it was sent to; a flow
    operation's is the one the network's stored state gives its datapath
    (`_sdn_switch_names`). A switch of the inventory is the
    row's device, so its own History tab draws it; one NetBox names that is not in the
    inventory is the row's subject (drawn in the Device column, no device page to open); a
    datapath no stored state names stays the network's own row. **What is one readable line**:
    the kind, the switch, what was sent and the outcome; the datapath id, the operation's id
    and the hashes sit under "Details for the record". An OpenFlow configuration says what it
    was built from (`openflow_config.built_from`) and each value before and after, as its
    record kept them."""
    from modules.sdn import flow_intent, openflow_config
    got = flow_intent.operations(ctx["ref"].name)
    if got["state"] == "unreadable":
        return _out(errors=[f"the SDN operations could not be read: {got['error']}"])
    # With them, by time, each press the protected set refused (C2944, `_sdn_refusal`): the
    # same store's rows of another kind, each kind in its own order.
    refused = flow_intent.refusals(ctx["ref"].name)
    if refused["state"] == "unreadable":
        return _out(errors=["the SDN refusals by the protected set could not be read: "
                            f"{refused['error']}"])
    kept = sorted(got["rows"] + refused["rows"], key=lambda r: str(r.get("at") or ""))
    names = _sdn_switch_names(ctx["ref"], kept)
    # A confirmed response's latency, kept on its confirm by the operation it applied (C2007).
    from modules.sdn import loop
    took = loop.latencies(ctx["ref"].name)
    members = ctx.get("members")
    events = []
    for r in kept:
        if not _recent(ctx, r.get("at")):
            continue
        if r.get("kind") == "refused":
            switch = names.get(str(r.get("dpid_hex") or "").lower()) or ""
            if ctx["device"] and switch != ctx["device"]:
                continue
            events.append(_sdn_refusal(r, switch, members))
            continue
        response = r.get("response") or {}
        kind = response.get("kind") or ""
        configured = kind == "openflow_config"
        dpid = str(r.get("dpid_hex") or "").lower()
        switch = str((response.get("device") if configured else "") or names.get(dpid) or "")
        if ctx["device"] and switch != ctx["device"]:
            continue
        what = SDN_KINDS.get(kind, "Flow change")
        if kind == "response" and response.get("action"):
            what = f"Response ({str(response['action']).replace('_', ' ')})"
        elif kind == "dhcp-steering" and response.get("rollback_of"):
            what = "DHCP steering put back"
        elif kind == "dhcp-steering" and response.get("operation_kind") == "remove":
            what = "DHCP steering removed"
        sent = _sdn_sent(r, configured)
        if configured and not sent and r.get("outcome") in ("verified", "unverified"):
            sent = "already as intended, nothing sent"
        outcome = str(r.get("outcome") or "").replace("_", " ")
        checks = "; ".join(f"{c.get('state')}: {c.get('words')}"
                           for c in (r.get("verify") or {}).get("checks") or [])
        seconds = (r.get("verify") or {}).get("seconds")
        who = _sdn_auto_who(r)
        # The recorded words name the switch by its datapath id; the row says its name. A
        # configuration that kept its changes says those; one from before they were kept, its
        # template's lines, as it always did.
        words = [w.replace(r["dpid_hex"], switch) if switch and r.get("dpid_hex") else w
                 for w in ([] if configured and "changes" in r else r.get("words") or [])]
        if configured and "changes" in r:
            # Verify, with how long it took.
            done = (r.get("verify") or {}).get("checks") or []
            passed = sum(1 for c in done if c.get("state") == "pass")
            words = [f"Verify: {passed} of {len(done)} check{'s' if len(done) != 1 else ''} "
                     f"passed" + (f" in {seconds} s" if seconds is not None else "")] \
                if done else []
        # Why it ended as it did, in the row and not only its record: the switch named, its
        # datapath id left to the record's details.
        why = str(r.get("error") or "")
        if why and switch and r.get("dpid_hex"):
            why = why.replace(f"datapath {r['dpid_hex']}", f"{switch}'s datapath")\
                .replace(r["dpid_hex"], switch)
        if why:
            words.append(why)
        device = [switch] if switch and (members is None or switch in members) else []
        events.append(_event(
            r.get("at"), "sdn",
            f"{what} on {switch or 'a switch no stored read names'}: "
            + ", ".join(x for x in (sent, outcome) if x),
            device, subject=switch, who=who,
            detail="; ".join(words), outcome=r.get("outcome", ""),
            record=[("Operation", r.get("id")), ("Datapath", r.get("dpid_hex")),
                    ("Controller", r.get("connection")),
                    ("Requests' hash", r.get("hash")),
                    ("NSOT export", (r.get("source") or {}).get("export_sha256")
                     or r.get("export_sha256")),
                    ("Export's commit", (r.get("source") or {}).get("export_commit")),
                    ("Action", response.get("action")),
                    ("Re-applies", response.get("of")),
                    ("Detection", (response.get("detection") or {}).get("words")),
                    ("Response time", loop.latency_words(took.get(r.get("id")) or {})),
                    ("Verify", checks),
                    ("Verify took", f"{seconds} s" if seconds is not None else ""),
                    ("Error", r.get("error")), ("Verified by", r.get("actor_verified"))]))
        # Rule 2 (C2817): the ids and hashes under a collapsed "Details for the record".
        events[-1]["record_closed"] = True
        if configured:
            built = openflow_config.built_from(ctx["ref"].name, r.get("source"))
            if built:
                events[-1]["built_from"] = built
            if r.get("changes") and r.get("sent"):
                events[-1]["changes"] = [dict(c) for c in r["changes"]]
    events = events[-ctx["limit"]:]
    return _out(events)


def sdn_collections(ctx):
    """Each collection SDN › Flows' Collect now ran (C3001; `analyst.collections`, the
    network's own record): who started it and how they were verified, when it ended, and the
    snapshot it kept with how many switches and flows that holds, or why it kept nothing.
    The network's own row, about no one device, so a device's History tab draws none. The
    snapshot's id sits under "Details for the record"; SDN › Flows' Kept snapshots lists it
    with its seal."""
    if ctx["device"]:
        return _out()
    from modules.sdn import analyst

    got = analyst.collections(ctx["ref"].name)
    if got["state"] == "unreadable":
        return _out(errors=[f"the SDN collections could not be read: {got['error']}"])
    events = []
    for r in got["rows"]:
        if not _recent(ctx, r.get("at")):
            continue
        kept = r.get("outcome") == "kept"
        switches, flows, read = r.get("switches"), r.get("flows"), r.get("flows_read")
        held = (f"{switches} switch{'es' if switches != 1 else ''}, {flows} "
                f"flow{'s' if flows != 1 else ''}"
                + (f" of the {read} read" if read not in (None, flows) else ""))
        partly = " (partly read)" if kept and r.get("state") not in (None, "", "ok") else ""
        events.append(_event(
            r.get("at"), "sdn",
            (f"SDN collection kept a snapshot{partly}: {held}" if kept
             else "SDN collection kept nothing"),
            [], who=_who(r.get("by", ""), r.get("by_verified", "")),
            detail="" if kept else str(r.get("error") or ""),
            outcome="kept" if kept else "failed",
            record=[("Snapshot", r.get("snapshot")), ("Collected", r.get("collected_at")),
                    ("Switches", switches), ("Flows it holds", flows), ("Flows read", read),
                    ("Verified by", r.get("by_verified"))]))
        events[-1]["record_closed"] = True
    return _out(events[-ctx["limit"]:])


#: What each change of a network's SDN mode reads as (`modes.history`).
SDN_MODE_CHANGES = {"on": "AUTO turned on for SDN responses",
                    "dry_run": "Dry run started for SDN responses",
                    "off": "AUTO turned off for SDN responses",
                    "expired": "AUTO for SDN responses reached its expiry",
                    "tripped": "Mercury turned AUTO off for SDN responses"}
#: A declaration about the network's hosts, and its end (C2010, C2262), by its kind.
SDN_DECLARED = {"never": "Host never targeted by SDN responses",
                "expected": "Activity declared expected by SDN responses",
                "auto": "Rule approved for AUTO SDN responses"}


def sdn_modes(ctx):
    """Each change of the network's SDN mode (`modules/sdn/modes.py`, its own record): AUTO
    turned on, with who, why, until when and the risk it allows; off; at its expiry; and turned
    off by Mercury at one of its own limits, with which (C2011). The network's own row, about no
    one device, so a device's History tab draws none."""
    if ctx["device"]:
        return _out()
    from modules.sdn import modes

    got = modes.history(ctx["ref"].name)
    if got["state"] == "unreadable":
        return _out(errors=[f"the SDN mode's record could not be read: {got['error']}"])
    events = []
    for r in got["rows"]:
        if not _recent(ctx, r.get("at")):
            continue
        kind = r.get("kind") or ""
        events.append(_event(
            r.get("at"), "sdn", SDN_MODE_CHANGES.get(kind, f"SDN mode: {kind}"), [],
            who=_who(r.get("by", ""), r.get("actor_verified", "")),
            detail=str(r.get("reason") or r.get("why") or ""),
            outcome={"on": "on", "dry_run": "on"}.get(kind, "off"),
            record=[("Until", r.get("until")), ("Risk allowed", r.get("allowed_risk")),
                    ("Verified by", r.get("actor_verified"))]))
    from modules.sdn import declared

    said = declared.history(ctx["ref"].name)
    if said["state"] == "unreadable":
        return _out(events[-ctx["limit"]:], errors=[
            f"the hosts declared to SDN responses could not be read: {said['error']}"])
    for r in said["rows"]:
        if not _recent(ctx, r.get("at")):
            continue
        ended = r.get("kind") == "ended"
        what = SDN_DECLARED.get(r.get("of") if ended else r.get("kind"), "SDN declaration")
        events.append(_event(
            r.get("at"), "sdn", what + (": ended" if ended else ""), [],
            who=_who(r.get("by", ""), r.get("actor_verified", "")),
            detail=f"{r.get('address') or ', '.join(r.get('rules') or ())}: "
                   f"{r.get('why') if ended else r.get('reason')}".rstrip(": "),
            outcome="off" if ended else "on",
            record=[("Until", r.get("until")), ("Rules", ", ".join(r.get("rules") or ())),
                    ("Highest risk", r.get("risk")), ("Owner", r.get("owner")),
                    ("Approved on", r.get("record")),
                    ("Verified by", r.get("actor_verified"))]))
    events.sort(key=lambda e: str(e.get("at") or ""))
    return _out(events[-ctx["limit"]:])


def controller_deploys(ctx):
    """Each controller app deploy (P6, modules/apps/deploy_op.py; board controller-app-deploy,
    artboard H): what changed on which controller, the outcome, who confirmed it and the
    receipt's facts, every text masked again on the way out (the receipt is masked at write;
    this is the second layer, as the device receipts' is). Drawn on History and on the
    controller host's own tab."""
    from modules import controller_deploy_receipts as DR
    from modules.redact import redact_text

    # The whole file, then the page's window, then the newest-N cut (15.14 part B), so a cut
    # hides no row older than the page's place.
    got = DR.read(ctx["ref"].name, limit=10 ** 6)
    if got["state"] == "unreadable":
        return _out(errors=[f"the controller deploy receipts could not be read: {got['error']}"])
    events = []
    for r in got["rows"]:
        if not _recent(ctx, r.get("at")):
            continue
        if ctx["device"] and r.get("controller") != ctx["device"]:
            continue
        pc = r.get("post_check") or {}
        before = r.get("before") or {}
        events.append(_event(
            r.get("at"), "controller_deploy",
            f"{r.get('controller')}: {redact_text(r.get('change_words') or 'the set')}: "
            f"{r.get('outcome')}", [r.get("controller", "")], who=r.get("actor", ""),
            detail=redact_text(str(r.get("error") or "")), outcome=r.get("outcome", ""),
            marks=["rolled back"] if r.get("outcome") == "rolled back" else [],
            record=[("Receipt", r.get("id")), ("Plan", r.get("plan_sha256")),
                    ("Request", r.get("request_sha256")),
                    ("Before", before.get("request_sha256") or before.get("kind")),
                    ("Post-check", redact_text(str(pc.get("words") or ""))),
                    ("Verified by", r.get("actor_verified"))]))
    return _out(events[:ctx["limit"]], cut=[f"the controller deploys' newest {ctx['limit']}"]
                if len(events) > ctx["limit"] else [])


def reloads(ctx):
    """Each Reload run from the device page (P.14, modules/nsot/reload_op.py): who, why, and
    how it ended, each step's outcome in the record. The restart and its window are their own
    sources."""
    from modules.nsot import reload_op
    got = reload_op.read_records(ctx["ref"].repo_dir)
    if got["state"] == "unreadable":
        return _out(errors=[f"the reload record could not be read: {got.get('error', '')}"])
    events, errors = [], []
    # C1104: each row names the commit that recorded it (`reload_op.record`'s
    # `Reload-Record:` trailer, the row's own id), from one bounded read of the record's
    # commits; a row recorded before that trailer, or whose commit was never made, names none.
    commits, err = _reload_commits(ctx, len(got["rows"])) if got["rows"] else ({}, "")
    if err:
        errors.append(f"the reload record's commits could not be read: {err}")
    for r in got["rows"]:
        host = r.get("device", "")
        if not _mine(ctx, host) or not _recent(ctx, r.get("at")):
            continue
        # C2240: a Verify again's row sits beside the reloads', named as itself.
        what = "Verify again" if r.get("kind") == "verify_again" else "Reload"
        sha = commits.get(reload_op.record_id(r), "")
        events.append(_event(r.get("at", ""), "reload",
                             f"{what}: {'back, verified' if r.get('ok') else r.get('outcome', '')}",
                             [host], who=r.get("by", ""), detail=r.get("reason", ""), sha=sha,
                             outcome="ok" if r.get("ok") else "failed",
                             marks=[] if r.get("ok") else ["stopped"],
                             record=[("Commit", sha[:12]),
                                     ("Reason", r.get("reason")), ("Outcome", r.get("outcome")),
                                     ("Steps", "; ".join(f"{s.get('step')}: {s.get('detail')}"
                                                         for s in r.get("steps") or [])),
                                     ("Window", (r.get("window") or {}).get("end_words"))]))
        # C3177: its own result card, drawn from this row.
        events[-1]["card"] = {"device": host, "list": ctx["ref"].name,
                              "run": reload_op.record_id(r)}
        if len(events) >= ctx["limit"]:
            break
    return _out(events, errors)


def _reload_commits(ctx, count: int) -> tuple:
    """``({record id: sha}, error)``: the commits of the reload record (at most *count*, one
    per row it holds), each keyed by its `Reload-Record:` trailer (C1104). One `git log`."""
    from modules.nsot import reload_op
    rc, out, err = _git(ctx, "log", f"--max-count={max(1, count)}",
                        "--format=%H%x1f%(trailers:key=Reload-Record,valueonly)%x1e",
                        "--", reload_op.RECORDS_REL)
    if rc != 0:
        return {}, (err or out or "").strip()
    found = {}
    for chunk in (out or "").split("\x1e"):
        sha, _sep, rid = chunk.strip().partition("\x1f")
        if re.fullmatch(r"[0-9a-f]{40}", sha) and rid.strip():
            found.setdefault(rid.strip(), sha)
    return found, ""


def secret_values(ctx):
    """Each value a person set for a secret reference on the Intent tab (C235, board H-S;
    modules/nsot/secret_refs.py): who, which reference, why. Never a value: the record holds
    none."""
    from modules.nsot import secret_refs
    got = secret_refs.read_records(ctx["ref"].repo_dir)
    if got["state"] == "unreadable":
        return _out(errors=[f"the secret values' record could not be read: {got['error']}"])
    events = []
    for r in got["rows"]:
        host = r.get("device", "")
        if not _mine(ctx, host) or not _recent(ctx, r.get("at")):
            continue
        events.append(_event(r.get("at", ""), "secret_value",
                             f"A value set for {r.get('ref', '')}", [host], who=r.get("by", ""),
                             detail=r.get("reason", ""), outcome="ok",
                             record=[("Reference", r.get("ref")), ("Reason", r.get("reason")),
                                     ("State", r.get("state"))]))
        if len(events) >= ctx["limit"]:
            break
    return _out(events)


#: A delivery's outcome, as History says it (modules/notify/delivery.py).
NOTIFY_OUTCOMES = {"sent": "sent", "failed": "failed", "refused": "refused: not sent"}


def notifications(ctx):
    """Each attempt to deliver a notification (board H, H7; modules/notify/delivery.py): the
    channel, the recipient masked to its domain (a webhook its host), the event, the outcome
    and its error. Never a message's text, a code or a secret: the record holds none. A row
    about an incident is its network's (its `network`, this list's name), and its device's;
    a test send or a verification code is the installation's, drawn on every network's
    History and never on a device's."""
    from modules.notify import delivery, message
    got = delivery.read_log()
    if got["state"] == "unreadable":
        return _out(errors=[f"the delivery log could not be read: {got['error']}"])
    events = []
    for r in got["rows"]:
        network, host = r.get("network", ""), r.get("device", "")
        if network and network != ctx["ref"].name:
            continue
        if ctx["device"] and (host != ctx["device"] or not network):
            continue
        if not _recent(ctx, r.get("at")):
            continue
        outcome = r.get("outcome", "")
        words = message.EVENTS.get(r.get("event", ""), r.get("event", "a notice"))
        events.append(_event(
            r.get("at", ""), "notification",
            f"Notification ({words}) to {r.get('recipient', '?')} by {r.get('channel', '?')}: "
            f"{NOTIFY_OUTCOMES.get(outcome, outcome)}", [host], who=r.get("by", ""),
            detail=r.get("error") or f"attempt {r.get('attempt')} of {r.get('of')}",
            outcome=outcome, marks=[] if outcome == "sent" else ["not delivered"],
            record=[("Delivery", r.get("id")), ("Team", r.get("team_name")),
                    ("Channel", r.get("channel")), ("Recipient", r.get("recipient")),
                    ("Incident", r.get("incident")), ("Attempt", f"{r.get('attempt')} of "
                                                                 f"{r.get('of')}"),
                    ("Took", f"{r.get('duration_s')} s"), ("Error", r.get("error"))]))
        # The delivery's and the incident's ids are the record's, collapsed (as the AI calls').
        events[-1]["record_closed"] = True
        if len(events) >= ctx["limit"]:
            break
    return _out(events)


def heal(ctx):
    """Self-healing's step log (board H, H6; docs/HEAL_TO_INTENT.md sections 8 and 9;
    modules/heal/steplog.py): ONE row per incident, its line the newest outcome (healed, would
    heal, proposed, can't fix, held, halted, interrupted) with the mode on it ("dry run" is
    never read as AUTO), opening to every step Mercury took, the program (masked) and its hash,
    and the records: the golden commit (its own row, linked by its sha), the deploy receipt
    (its own row, naming the decision), the golden re-check, the change record (its
    markdown downloadable from the row when it was made, C2773) and the NetBox journal entry.
    The network's own store: a device's History draws its device's rows. Every
    text masked again on the way out."""
    from modules import incident_page
    from modules.heal import run_card, said, steplog
    from modules.redact import redact_text

    def m(value):
        return redact_text(str(value)) if value not in (None, "") else ""

    # The whole network's entries (the store is read whole either way): an action's far end
    # (C2749's window, H23) draws it on its own History too.
    # Kept between reads (C3166): only the rows appended since are parsed, and nothing here
    # changes what it is given (`steplog.read`).
    got = steplog.incidents(ctx["ref"].name, kept=True)
    if got["state"] == "unreadable":
        return _out(errors=[f"the self-healing step log could not be read: {got['error']}"])
    marks = _heal_marks(ctx["ref"].name, got["entries"])
    made, trig = _heal_titled(ctx["ref"].name, got["entries"])
    # The AI analysis's one step per incident (19.5, H26), drawn on its incident's row after
    # Mercury's own steps: advice, which nothing in self-healing reads.
    advice = steplog.advisories(ctx["ref"].name, kept=True).get("by_incident") or {}
    events = []
    for e in reversed(got["entries"]):
        host = e["device"]
        far = [f["device"] for f in steplog.far_ends(e)]
        if not any(_mine(ctx, d) for d in [host] + far) or not _recent(ctx, e["at"]):
            continue
        outcome = e["outcome"]
        mode = steplog.MODE_WORDS.get(e["mode"], e["mode"] or "no mode recorded")
        # An action is named as an action (19.4): "would bounce", "cleared, not verified".
        mark = steplog.mark(outcome, e.get("kind") or "")
        rec = e.get("records") or {}
        cr = rec.get("change_record") or {}
        journal = rec.get("journal") or {}
        pol = e.get("policy") or {}
        by_whom = run_card.entry_by(e)
        # A step's own reads (a decision's fresh reads, an act's reads of the symptom) follow
        # its words in one line, counted (`reads.reads_words`; the operator, 2026-11-11).
        from modules.nsot import reads as reads_store
        # C3173: a finished record reads every step's outcome, never "running"
        # (`steplog.finished_steps`: a step with no end of its own ended when the next began).
        steps = [(f"{i}. {s.get('step')}", f"{s.get('result')}: {m(s.get('words'))}"
                  + (f" (ended {s['ended_at']}, when the next step began)"
                     if s.get("result") == "done" and s.get("ended_at") else "")
                  + (f". Reads: {m(said)}" if said else ""))
                 for i, s in enumerate(steplog.finished_steps(e), 1)
                 for said in [reads_store.reads_words(s)]]
        # C2817 (the mocks' History lines): an entry its decision ended leads with what
        # happened and what Mercury did or would do, in plain words; an act's end, an action
        # and a record written before the words were kept, as before.
        # Its line leads with what happened as its incident's title says it (THE title
        # builder, `said.title`, through `said.headline`: never the configuration line, which
        # its detail holds; C3453), drawn again from its decision's record.
        dec = next((made[i] for i in reversed(e.get("decisions") or []) if i in made), None)
        plain = (((said.headline(dec, ctx["ref"].name, trig.get(e["incident"]))
                   if dec and e.get("headline") else "") or e.get("headline"))
                 if e.get("state") == "decided" and outcome in (
                     "would_heal", "propose", "cant_fix", "heal") else "")
        # A declared fault drill's incident (its tag at creation) says so on its line, and its
        # declaration in the record (the operator, 2026-11-11: counted as a drill, never real).
        from modules import fault_drills
        drill = fault_drills.tag_of(e)
        events.append(_event(
            e["at"], "heal", ("Fault drill: " if drill else "") + (
                m(plain) if plain else
                f"Self-healing ({mode}): {steplog.subject(e)} {mark}"), [host] + far,
            # C2808, C3174: a heal run as the policy is Mercury's, under the policy its setter
            # confirmed, in ONE attribution on every row of it (this one, its receipt and its
            # commits): "Mercury's self-healing · policy set by <name>" (`run_card.recorded_by`;
            # the line draws the name, "The identity as recorded" the identity). An approved
            # proposal's act ran as the person who approved it, as its receipt and commits
            # say, so its row names them as themself.
            who=(by_whom[0] if by_whom[1] == "approval" else run_card.recorded_by(*by_whom)),
            detail=m((e.get("outcome_words") if plain and e.get("cause") else "")
                     or e.get("words")),
            sha=rec.get("golden") or "", outcome=outcome,
            marks=[mark, mode] + (["halted"] if e.get("halted") else [])
            + (["applying"] if e["state"] == "applying" else []),
            record=[("Incident", e["incident"]), ("Decisions", ", ".join(e["decisions"])),
                    ("Fault drill", (f"{drill['id']}, declared by "
                                     f"{short_who(drill['declared_by'])}: "
                                     f"{m(drill['expects'])}, until {iso(drill['until'])}"
                                     if drill else "")),
                    ("Mode", mode), ("Fix", e.get("kind")),
                    ("Policy", (f"{pol.get('fingerprint')} confirmed by {pol.get('by')}"
                                if pol.get("fingerprint") else "")),
                    ("Program", (f"{W.counted(config_line_count(e['program']), 'line')}, hash {e['program_hash']}"
                                 if e["program_hash"] else "")),
                    ("Program lines (masked)", "; ".join(m(x) for x in e["program"])),
                    ("Saved config commit", (rec.get("golden") or "")[:12]),
                    ("Receipt", m(rec.get("receipt"))),
                    ("Saved config re-check", m(rec.get("recheck"))),
                    ("Change record", m(cr.get("words"))),
                    ("NetBox journal", m(journal.get("words")))]
            # A Tier 2 proposal a person approved or declined (board H, H5): who, and why.
            + ([("Approval", m(rec["approval"]))] if rec.get("approval") else [])
            + _action_lines(e, m) + steps
            + _advisory_lines(advice.get(e["incident"]) or [], m)))
        # C2817, C2820 (rule 2): the record, its ids, hashes and steps, under a collapsed
        # "Details for the record" (`_timeline.html`); the cause drawn above it, facts first,
        # its times in the viewer's zone (C2823).
        events[-1]["record_closed"] = True
        # C2850: the row is its incident's (one row per incident), so its id is the incident's,
        # never the hash of its newest time and words (`row_id`): an incident decided again
        # (C2813) is the same row, drawn again where it now sorts, and a person's open row is
        # not replaced by a live refresh. `_read` keeps a source's own id.
        if e["incident"]:
            events[-1]["id"] = "h-" + re.sub(r"[^A-Za-z0-9_-]", "", str(e["incident"]))[:60]
        # C3172: a run (its act started) opens its card, drawn from this record on its
        # device's page (`run_card.named_heal`); a decision alone ran nothing, and has none.
        if run_card.acted_entry(e) and (e["incident"] or e.get("decisions")):
            events[-1]["card"] = {"device": host, "list": ctx["ref"].name,
                                  "run": e["incident"] or e["decisions"][-1]}
        # The incident page's first slice (board incident-page, part F): the row opens its
        # incident's own page (`routes/incident_v2.py`; Open the incident, beside Open the
        # card), for an id of the shape that page takes. A decision alone ran nothing and has
        # no card, but its incident has its page.
        if incident_page.HI.match(e["incident"] or ""):
            events[-1]["incident_page"] = {"id": e["incident"], "list": ctx["ref"].name}
        # C2773 (board H, artboards C and K): "Download the change record (.md)", for a heal to
        # intent and an action alike, only when its record was made (a dry run or a refusal
        # before its program has none, C2442); `heal_proposal_v2.change_record_md` serves it.
        if cr.get("state") == "made" and cr.get("markdown") and e["incident"]:
            events[-1]["heal_record"] = {"list": ctx["ref"].name, "incident": e["incident"]}
        if plain and e.get("cause"):
            events[-1]["heal_cause"] = said.drawn(steplog.masked(e["cause"]))
        # Board H artboard C's dry-run record: "Was this the right fix?" Right / Wrong… (H9,
        # C2399), marking the incident's dry-run decision, its mark read from the network's
        # heal decisions (one read for the page, `_heal_marks`). C2841: the incident's newest
        # dry-run decision, also when a later decision followed it (C2813: a standing incident
        # judged again, held), so the record Needs attention asks a person to mark is still
        # markable here; with the decisions unread, the newest decision when it is the dry run.
        would = marks.get(":would") or {}
        did = next((x for x in reversed(e.get("decisions") or []) if x in would), None)
        if did is None and outcome == "would_heal" and e.get("decisions") and \
                marks.get(":unreadable"):
            did = e["decisions"][-1]
        if did and did in (marks.get(":later_fixed") or {}):
            did = None
        if did:
            got_mark = marks.get(did)
            events[-1]["heal_mark"] = {
                "list": ctx["ref"].name, "decision": did,
                "unreadable": marks.get(":unreadable", ""),
                "mark": ({"right": bool(got_mark["right"]), "by": got_mark.get("by") or "",
                          "at": got_mark.get("at") or "", "why": m(got_mark.get("why"))}
                         if got_mark else None)}
        if len(events) >= ctx["limit"]:
            break
    # G6 (Gate 2's review): Turn on self-healing and fix all's approval and its outcome, from
    # the network's heal decisions (`heal.batch`'s ``batch`` and ``batch_done`` rows), each a
    # row on History: who approved which batch, and how it ended.
    events.extend(_heal_batches(ctx))
    return _out(events, cut=[f"the self-healing step log's newest {ctx['limit']} incidents"]
                if len(events) >= ctx["limit"] else [])


def _heal_batches(ctx) -> list:
    """G6's batch rows on History (`heal`): an approval (``batch``: who, the hash, each device)
    and its outcome (``batch_done``), for the network's devices or the one asked for. A heal
    decisions store that cannot be read gives none here; the heal row's own read says it."""
    from modules import identity
    from modules.heal import decisions as HD

    got = HD.read(ctx["ref"].name, kept=True)
    if got["state"] != "ok":
        return []
    out = []
    for r in got["rows"]:
        if r.get("row") not in ("batch", "batch_done") or not _recent(ctx, r.get("at")):
            continue
        devs = [i.get("device") for i in r.get("items") or r.get("devices") or []
                if isinstance(i, dict)]
        if not any(_mine(ctx, d) for d in devs) and (ctx["device"] or devs):
            continue
        if r["row"] == "batch":
            out.append(_event(r.get("at"), "heal", (
                f"Turn on self-healing and fix all approved: {W.counted(len(devs), 'device')}, "
                f"batch {r.get('id')}"), devs, who=identity.display_name(r.get("by") or ""),
                record=[("Batch", r.get("id")), ("Hash", r.get("hash")),
                        ("Approved by", r.get("by")), ("How verified", r.get("actor_verified")),
                        ("Devices", ", ".join(d for d in devs if d)),
                        ("AI started on", ", ".join(r.get("ai") or []))]))
        else:
            out.append(_event(r.get("at"), "heal", (
                f"Turn on self-healing and fix all {r.get('outcome') or 'ended'}: "
                f"{r.get('words') or ''}"), devs, who="Mercury's self-healing",
                outcome=r.get("outcome") or "",
                record=[("Batch", r.get("batch")), ("Outcome", r.get("outcome")),
                        ("Devices", ", ".join(d for d in devs if d))]))
    return out


def _action_lines(e: dict, m) -> list:
    """An action's record lines (board H's amendment, 19.4's "Records and History", H23): what
    it acted on, its planned window and the far end the window named (C2749), whether anything
    was sent, verify's result, its rollback (the repair, the device's revert, or why none
    applies), and its own records (the dampening proposal it raised, the privileged command's
    run, the intent commit and its put-back, the verify read). Nothing for a heal to intent:
    its lines are the ones above."""
    from modules.heal import steplog

    a = e.get("action") or {}
    fam = steplog.ACTION_FAMILY.get(a.get("kind") or e.get("kind") or "")
    if not fam:
        return []
    rec = e.get("records") or {}
    w = rec.get("window") or {}
    far = steplog.far_ends(e)
    last = {}
    for s in e.get("steps") or []:
        last[s.get("step")] = s
    verify = [f"{n}: {last[n].get('result')}: {m(last[n].get('words'))}"
              for n in ("confirm", "verify", "stable") if n in last]
    window = (f"not recorded: {m(w['error'])}" if w.get("error") else
              f"{w.get('from')} to {w.get('until')}, naming "
              f"{', '.join(w.get('interfaces') or []) or 'no interface'} (by "
              f"{w.get('via') or 'self-healing'})" if w else "")
    return [("Action", m(steplog.subject(e))),
            ("Planned window", window),
            ("Far end", "; ".join(m(f"{f['device']} {f.get('interface') or ''}".strip())
                                  for f in far)),
            ("Sent to the device", ("" if e.get("state") != "done" else
                                    "yes: the program above, once" if e.get("sent") else
                                    "nothing was sent")),
            ("Verify", "; ".join(verify)),
            ("Rollback", m(rec.get("rollback"))),
            ("Dampening proposal", m(rec.get("dampening"))),
            ("Privileged command run", m(rec.get("privileged"))),
            ("Intent commit", m(rec.get("intent"))),
            ("Intent put back", m(rec.get("put_back"))),
            ("Verify read", m(rec.get("verify")))]


def _advisory_lines(rows: list, m) -> list:
    """An incident's AI analysis step (its newest advisory row, `steplog.record_advisory`) as
    its row's record lines: the step's words, then each of its parts (pass 1, each refusal with
    its reason, the reads run, pass 2), all masked again on the way out."""
    if not rows:
        return []
    last = rows[-1]
    return ([("AI analysis (advice; self-healing never reads it)", m(last.get("words")))]
            + [(f"AI · {s.get('step')}", f"{s.get('result')}: {m(s.get('words'))}")
               for s in last.get("steps") or []])


def _heal_titled(network: str, entries: list) -> tuple:
    """What a decided heal row's line is drawn from (`heal`): ``({decision id: decision},
    {incident id: its triggers})``, one read of each of the network's heal stores, made only
    when an entry its decision ended is among *entries*. Unreadable, each is empty, and the
    row's stored line stands."""
    from modules.heal import decisions as HD
    from modules.heal import incidents

    if not any(e.get("state") == "decided" for e in entries):
        return {}, {}
    try:
        made = {d.get("id"): d for d in HD.decisions(network, kept=True) if d.get("id")}
    except Exception as exc:                            # noqa: BLE001 (the stored line stands)
        log.info("history: %s's heal decisions could not be read: %s", network, exc)
        made = {}
    trig = {i.get("id"): i.get("triggers") or [] for i in incidents.read(network)["incidents"]}
    return made, trig


def _heal_marks(network: str, entries: list) -> dict:
    """``{decision id: its newest mark}`` for the dry-run incidents among *entries*, from ONE
    read of the network's heal decisions, and ``":would"``: ``{decision id: True}`` for every
    dry-run decision (would heal) they hold (C2841: an incident decided again after its dry run
    is still that record's); ``":later_fixed"``: ``{decision id: True}`` for each unmarked one a
    later verified fix closed (C3855), offered no mark; ``{":unreadable": why}`` when they
    cannot be read (the Right / Wrong control then says so, never "unmarked")."""
    from modules.heal import decisions as HD

    if not any(e.get("outcome") == "would_heal" or len(e.get("decisions") or []) > 1
               for e in entries):
        return {}
    try:
        rows = HD.decisions(network, kept=True)
    except Exception as exc:                            # noqa: BLE001 (said on the control)
        return {":unreadable": f"{network}'s heal decisions could not be read ({exc})"}
    out = {d.get("id"): d.get("mark") for d in rows if d.get("mark")}
    out[":would"] = {d.get("id"): True for d in rows if d.get("outcome") == "would_heal"}
    # C3855: an unmarked dry run whose problem a later verified fix closed is no longer asked
    # "Was that right?", here as on Needs attention (`findings.later_fix`, one rule). With
    # the incidents unread, every record keeps its question.
    asked = [d for d in rows if d.get("outcome") == "would_heal" and not d.get("mark")]
    if asked:
        from modules.heal import findings as HF
        fixed = HF.verified_fixes_of(network, rows)
        if fixed["incidents"] is not None:
            out[":later_fixed"] = {d.get("id"): True for d in asked
                                   if HF.later_fix(d, fixed["incidents"], fixed["fixes"])}
    return out


def diagnoses(ctx):
    """A person's diagnosis (board H's amendment, artboards I and J; docs/HEAL_TO_INTENT.md
    19.3, part H16), kind ``diagnosis``: ONE row per diagnosis Diagnose… ran, its line the
    runbook, its target and what it found ("3 hypotheses, the first decisive"), on every device
    it read (so each device's History draws it), opening to its ranked hypotheses, what was
    ruled out and not checked, the hops for "can't reach", every step and its reads' runs on
    History › Reads. A diagnosis the heal ran for an incident is that incident's (the heal
    row), never a row of its own. The network's own store (`steplog.diagnoses`); every text
    masked again on the way out."""
    from modules.heal import steplog
    from modules.redact import redact_text

    def m(value):
        return redact_text(str(value)) if value not in (None, "") else ""

    got = steplog.diagnoses(ctx["ref"].name, device=ctx["device"], kept=True)
    if got["state"] == "unreadable":
        return _out(errors=[f"the diagnoses in the self-healing step log could not be read: "
                            f"{got['error']}"])
    events = []
    for d in got["diagnoses"]:
        if d.get("incident") or not _recent(ctx, d.get("at")):
            continue
        devices = [x for x in d.get("devices") or [] if x]
        if not any(_mine(ctx, x) for x in devices):
            continue
        hyps = d.get("hypotheses") or []
        state = d.get("state") or ""
        found = ("not diagnosed" if state in ("refused", "busy") else
                 f"{len(hyps) + (d.get('more') or 0)} hypothes"
                 f"{'i' if len(hyps) == 1 and not d.get('more') else 'e'}s, the first "
                 f"{hyps[0].get('strength')}" if hyps else "no cause found")
        target = d.get("target") or {}
        about = (target.get("address") or target.get("peer")
                 or " ".join(x for x in (target.get("neighbour"), target.get("interface"))
                             if x))
        runbook = d.get("runbook_words") or d.get("runbook")
        if d.get("runbook") == "cant_reach":
            # C2829: by its two ends, which name the address, so it is not said again.
            from modules.heal import diagnose_reach as R

            runbook = R.named(target.get("device") or "", target.get("address") or "")
            about = "" if runbook != R.named("", "") else about
        events.append(_event(
            d.get("at"), "diagnosis",
            f"Diagnosis on {devices[0] if devices else 'no device'}: {m(runbook)}"
            + (f" ({m(about)})" if about else "") + f": {found}",
            devices, who=d.get("actor") or "", detail=m(d.get("words")),
            outcome="refused" if state in ("refused", "busy") else "done",
            marks=["diagnosis", found],
            record=[("Diagnosis", d.get("id")), ("Runbook", runbook),
                    ("Devices read", ", ".join(devices)),
                    ("Device commands", (f"{d.get('commands') or 0} of at most "
                                         f"{d.get('cap') or 0}")),
                    ("Stopped", m(d.get("stopped"))),
                    ("Started", d.get("started_at")), ("Finished", d.get("finished_at"))]
            + [(f"Hypothesis {i}", f"{h.get('layer')} · {h.get('strength')}: "
                                   f"{m(h.get('claim'))}")
               for i, h in enumerate(hyps, 1)]
            + [("Ruled out", "; ".join(m(r.get("check")) for r in d.get("ruled_out") or []))]
            + [("Not checked", "; ".join(f"{m(r.get('check'))}: {m(r.get('why'))}"
                                         for r in d.get("not_checked") or []))]
            + [(f"Hop {h.get('n')} · {h.get('device')}",
                f"{m(h.get('read'))}" + (f"; {m(h.get('against'))}" if h.get("against")
                                         else ""))
               for h in d.get("hops") or []]
            + [("Reads on History › Reads", ", ".join(sorted(set(d.get("runs") or []))))]
            + [(f"{i}. {s.get('step')}", f"{s.get('result')}: {m(s.get('words'))}")
               for i, s in enumerate(d.get("steps") or [], 1)]))
        # C3177: a diagnosis that ran opens its card on its first device's page, drawn from
        # this record (`diagnose_page.record_card`); one refused or busy read nothing.
        if devices and d.get("id") and state not in ("refused", "busy"):
            events[-1]["card"] = {"device": devices[0], "list": ctx["ref"].name,
                                  "run": d["id"]}
        if len(events) >= ctx["limit"]:
            break
    return _out(events, cut=[f"the step log's newest {ctx['limit']} diagnoses"]
                if len(events) >= ctx["limit"] else [])


#: A console run's outcome, as History says it (modules/nsot/console_ztp.py's outcomes).
CONSOLE_OUTCOMES = {"surveyed": "surveyed", "stopped": "stopped: found signed in",
                    "done": "done, verified", "unverified": "done, not verified",
                    "not_blank": "not blank: nothing typed", "unreachable": "console unreachable",
                    "refused_state": "refused: found signed in", "running": "running",
                    # The one-decision out-of-band onboarding's (modules/nsot/oob_onboard.py).
                    "signed_in": "found signed in: nothing typed",
                    "login": "asked for a login: nothing typed",
                    "unexpected": "stopped: an unexpected prompt",
                    "create_failed": "Create failed: undone",
                    "refused_line": "a line was refused: undone",
                    "read_back": "read-back differs: undone", "copy_failed": "copy failed: undone",
                    "not_answering": "copied, not reachable", "busy": "held by another operation"}


def console_ztp(ctx):
    """Each console survey and kick-start (out-of-band ZTP, modules/nsot/console_ztp.py) in the
    network's own records: who, what it found or typed, how it ended, and the masked transcript
    kept in the record. A device being onboarded is in no inventory yet, so every run in the
    network's folder is the network's (never filtered by its members); a device's History
    keeps its own."""
    from modules.nsot import console_ztp as Z
    got = Z.runs(ctx["ref"].name, limit=max(ctx["limit"], 1), until=ctx.get("until"))
    errors = ([f"{W.counted(len(got['unreadable']), 'console run record')} could not be read: "
               f"{', '.join(got['unreadable'][:5])}"] if got["unreadable"] else [])
    events = []
    for r in got["runs"]:
        host = r.get("device", "")
        if (ctx["device"] and host != ctx["device"]) or not _recent(ctx, r.get("started_at")):
            continue
        survey = r.get("kind") == Z.KIND_SURVEY
        outcome = CONSOLE_OUTCOMES.get(r.get("outcome", ""), r.get("outcome", ""))
        if survey:
            blank = {True: "factory-blank", False: "not factory-blank"}.get(r.get("blank"),
                                                                           "blank unknown")
            what = f"Console survey: {blank}"
        elif r.get("kind") == "onboard":          # oob_onboard.KIND
            what = f"Out-of-band onboarding: {outcome}"
        else:
            what = f"Console kick-start: {outcome}"
        good = r.get("outcome") in ("surveyed", "done") and (not survey or r.get("blank") is True)
        events.append(_event(r.get("started_at"), "console", what, [host],
                             who=r.get("actor", ""), detail=r.get("reason", ""),
                             outcome=outcome, marks=[] if good else ["stopped"],
                             record=[("Run", r.get("id")), ("Outcome", outcome),
                                     ("Reasons", "; ".join(r.get("reasons") or [])),
                                     ("MAC", r.get("mac")),
                                     ("Console-server port", r.get("port_id")),
                                     ("Lines sent", "\n".join(r.get("lines") or [])),
                                     ("Transcript (masked)", r.get("transcript"))]))
    return _out(events, errors)


def _host_key_window_summaries(ctx, hk) -> tuple:
    """``(events, errors)``: each closed window's ONE summary of the keys it kept
    (`host_keys.close_windows`), for this list, when it closed: the devices are those whose
    keys it took, else every device of the window. An unreadable summaries file is an
    error, never "none"."""
    got = hk.summaries()
    if got.get("state") == "unreadable":
        return [], [f"the host-key windows' summaries could not be read: {got.get('error')}"]
    out = []
    for s in got.get("rows") or []:
        if s.get("list") and s.get("list") != ctx["ref"].name:
            continue
        keys = s.get("keys") or []
        devices = sorted({k.get("device") for k in keys if k.get("device")}) or \
            list(s.get("devices") or [])
        mine = _mine if s.get("list") else _ours      # one naming no network: by its devices
        if not _recent(ctx, s.get("closed_at")) or not (
                "*" in devices or any(mine(ctx, d) for d in devices)):
            continue
        c = s.get("corrected") or {}
        if c:
            # A correction (C1389) is its own row, when it was made: the summary written
            # before it stays as it was said.
            out.append(_event(
                c.get("at", ""), "hostkey", hk.summary_words(s) + " (corrected)", devices,
                who=c.get("by", ""),
                detail=(f"the planned window {hk.window_words(s)} said "
                        f"{c.get('was_count', '?')} when it closed; it counts the keys credited "
                        f"to it now: {c.get('why', '')} ({c.get('finding', '')})"),
                outcome="window", marks=["corrected"],
                record=[("Window", f"{s.get('by', '')}: {s.get('why', '')}"),
                        ("Window times", hk.window_words(s)),
                        ("Keys", "; ".join(f"{k.get('device')}: {k.get('fingerprint')} (was "
                                           f"{k.get('replaced') or 'none recorded'})"
                                           for k in keys) or "none"),
                        ("Said before", f"{c.get('was_count', '?')}, written "
                                        f"{c.get('was_written_at', '?')}"),
                        ("Corrected by", c.get("by")), ("Why", c.get("why")),
                        ("Finding", c.get("finding"))]))
            continue
        out.append(_event(
            s.get("closed_at", ""), "hostkey", hk.summary_words(s), devices,
            who=s.get("by", ""), detail=f"the planned window {hk.window_words(s)} closed",
            outcome="window",
            record=[("Window", f"{s.get('by', '')}: {s.get('why', '')}"),
                    ("Keys", "; ".join(f"{k.get('device')}: {k.get('fingerprint')} (was "
                                       f"{k.get('replaced') or 'none recorded'})"
                                       for k in keys) or "none"),
                    ("Ended early", f"{s.get('ended_at')}: {s.get('ended_why', '')}"
                     if s.get("ended_at") else None),
                    ("Written", s.get("written_at"))]))
    return out, []


def host_keys(ctx):
    """Each SSH host key Mercury kept for a device of the list (C906): on first contact, by a
    person's re-key, or under a planned window that expected new keys, the key it replaced in
    the record. The store is keyed by address, so the list's addresses name the devices."""
    from modules import host_keys as _hk
    words = {_hk.FIRST_CONTACT: "SSH host key kept on first contact",
             _hk.REKEYED: "New SSH host key accepted",
             _hk.WINDOW: "SSH host key kept under a planned window"}
    try:
        keys = _hk.read()["keys"]
    except _hk.HostKeyStoreUnreadable as exc:
        return _out(errors=[str(exc)])
    hosts = _hosts_by_address(ctx["ref"])
    events = []
    for ip, rec in sorted(keys.items()):
        chain = list(rec.get("history") or []) + [rec]
        # Whose each key was (C940): a key forgotten when its device left names that device
        # and network, and so does every key before it at this address; a key after the last
        # forgotten one is the device the inventory names at the address now.
        owners, owner = [], hosts.get(ip)
        for k in reversed(chain):
            if k.get("forgotten"):
                owner = (k.get("device") if k.get("network") == ctx["ref"].name else None)
            owners.append(owner)
        owners.reverse()
        for i in reversed(range(len(chain))):
            k, host = chain[i], owners[i]
            if not host or not _mine(ctx, host):
                continue
            if k.get("forgotten") and _recent(ctx, k.get("replaced_at")):
                events.append(_event(
                    k.get("replaced_at", ""), "hostkey", "SSH host key forgotten", [host],
                    who=k.get("replaced_by", ""),
                    detail=f"{k.get('fingerprint', '')} ({k.get('type', '')}): "
                           f"{k.get('replaced_why', '')}",
                    outcome="forgotten",
                    record=[("Address", ip), ("Fingerprint", k.get("fingerprint")),
                            ("Type", k.get("type")), ("How", _hk.FORGOTTEN),
                            ("Network", k.get("network")), ("Why", k.get("replaced_why")),
                            ("Forgotten at", k.get("replaced_at")),
                            ("Forgotten by", k.get("replaced_by"))]))
            # Each correction of the window this key was credited to (C1389), when it was made:
            # the window it named before, the one it names after, who, why and the finding.
            fixes = list(k.get("recredited") or [])
            for j, fix in enumerate(fixes):
                if not k.get("fingerprint") or not _recent(ctx, fix.get("at")):
                    continue
                was = fix.get("window") or {}
                now_w = (fixes[j + 1].get("window") if j + 1 < len(fixes)
                         else k.get("window")) or {}
                events.append(_event(
                    fix.get("at", ""), "hostkey", "SSH host key's window corrected", [host],
                    who=fix.get("by", ""),
                    detail=(f"{k.get('fingerprint', '')} ({k.get('type', '')}): credited to "
                            f"the window {_hk.window_words(was)} ('{was.get('why', '')}'), now "
                            f"to {_hk.window_words(now_w)} ('{now_w.get('why', '')}'): "
                            f"{fix.get('why', '')} ({fix.get('finding', '')})"),
                    outcome="window", marks=["corrected"],
                    record=[("Address", ip), ("Fingerprint", k.get("fingerprint")),
                            ("Kept at", k.get("kept_at")),
                            ("Credited before", f"{was.get('by', '')}: {was.get('why', '')} "
                                                f"({_hk.window_words(was)})"),
                            ("Credited now", f"{now_w.get('by', '')}: {now_w.get('why', '')} "
                                             f"({_hk.window_words(now_w)})"),
                            ("Corrected by", fix.get("by")), ("Why", fix.get("why")),
                            ("Finding", fix.get("finding"))]))
            if not k.get("fingerprint") or not _recent(ctx, k.get("kept_at")):
                continue
            current = k is rec
            # The key this one took the place of: recorded with it since 2026-10-16, else the
            # one before it in the record's history, unless that one was forgotten (a first
            # contact after a forget replaced nothing).
            before = k.get("replaced") or (chain[i - 1].get("fingerprint", "")
                                           if i and not chain[i - 1].get("forgotten") else "")
            window = k.get("window") or {}
            detail = f"{k.get('fingerprint', '')} ({k.get('type', '')})"
            if window:
                # The operator, 2026-10-16: every key a window takes is a row naming the new
                # key, the one it replaced and the window's reason.
                detail += (f", replacing {before or 'no recorded key'}, during "
                           f"'{window.get('why', '')}'")
            events.append(_event(
                k.get("kept_at", ""), "hostkey",
                words.get(k.get("how", ""), "SSH host key kept"), [host],
                who=k.get("kept_by", ""), detail=detail,
                outcome=("held" if current else
                         "forgotten" if k.get("forgotten") else "replaced"),
                record=[("Address", ip), ("Fingerprint", k.get("fingerprint")),
                        ("Type", k.get("type")), ("How", k.get("how")),
                        ("Replaced", before),
                        ("Why", rec.get("why") if current else k.get("replaced_why")),
                        ("Window", f"{window.get('by', '')}: {window.get('why', '')}"
                         if window else None),
                        ("Window from", window.get("from")),
                        ("Window until", window.get("until")),
                        ("Replaced at", None if current else k.get("replaced_at")),
                        ("Replaced by", None if current else k.get("replaced_by"))]))
    summed, errors = _host_key_window_summaries(ctx, _hk)
    events += summed
    events.sort(key=lambda e: epoch(e["at"]), reverse=True)
    return _out(events[:ctx["limit"]], errors, cut=[f"the host keys' newest {ctx['limit']}"]
                if len(events) > ctx["limit"] else [])


def read_account_probes(ctx):
    """Each read-only account probe (board R's R8, `modules/nsot/read_account_op.py`, and the
    command line's): who confirmed it, its verdict and why, and the account it signed in as. Its
    store is the network's own probe records, kept by device identity; one device's History
    reads that device's folder only (`read_account_op.records`), so a former device of the same
    name lends it none. Every row at or before the page's place is kept before the newest-N
    cut."""
    from modules.nsot import read_account_op as RAO

    got = RAO.records(ctx["ref"].name, device=ctx["device"] or "",
                      repo=getattr(ctx["ref"], "repo_dir", "") or "")
    errors = ([f"{W.counted(len(got['unreadable']), 'probe record')} could not be read: "
               f"{', '.join(got['unreadable'][:5])}"] if got["unreadable"] else [])
    events = []
    for r in got["records"]:
        host = r.get("device", "")
        if not _mine(ctx, host) or not _recent(ctx, r.get("at")):
            continue
        v = RAO.view(r)
        events.append(_event(r.get("at"), "read_account_probe",
                             f"Read-only account probe: {v['result']}", [host],
                             who=r.get("actor", ""), detail=v["why"][:200], outcome=v["result"],
                             record=[("Record", r.get("file")), ("Account", v["account"]),
                                     ("Program", r.get("hash")),
                                     ("Results", ", ".join(f"{n} {k}" for k, n in v["counts"])),
                                     ("Proposal", v["proposal"])]))
    cut = len(events) > ctx["limit"]
    return _out(events[:ctx["limit"]], errors,
                cut=[f"the probe records' newest {ctx['limit']}"] if cut else [])


def endpoint_place(p: dict) -> str:
    """A place of the endpoint history in words: the device and its interface, or a controller's
    switch and port."""
    from modules.sdn import topology as SDN

    device = p.get("device") or ""
    if device.startswith(SDN.SWITCH_PREFIX):
        return f"switch {SDN.short(device)} {p.get('port_name') or p.get('interface') or ''}".strip()
    return f"{device} {p.get('interface') or ''}".strip()


def endpoint_moves(ctx):
    """Each change of where an endpoint is attached (C1793, `modules/endpoint_history.py`):
    placed, moved, or its device gone from the network. About the device it is on and the one it
    left; on a controller's switch, about no device. A network of many hosts makes many, so the
    Timeline shows them only when asked (`HIDDEN_UNLESS_ASKED`)."""
    from modules import endpoint_history as EH
    from modules.sdn.topology import SWITCH_PREFIX

    got = EH.read(ctx["ref"].name)
    if got["state"] == "unreadable":
        return _out(errors=[f"the endpoint history could not be read: {got['error']}"])
    events = []
    for r in reversed(EH.changes(got["rows"])):
        was = r.get("was") or {}
        devices = [d for d in (r.get("device"), was.get("device"))
                   if d and not d.startswith(SWITCH_PREFIX)]
        if ctx["device"] and ctx["device"] not in devices or not _recent(ctx, r.get("at")):
            continue
        if len(events) > ctx["limit"]:
            break
        names = [n for n in (r.get("hostname"), *(r.get("addresses") or []), r["mac"]) if n]
        what = {EH.PLACED: f"{names[0]} seen on {endpoint_place(r)}",
                EH.MOVED: f"{names[0]} moved from {endpoint_place(was)} to {endpoint_place(r)}",
                EH.LEFT: f"{names[0]} no longer placed: {endpoint_place(was)} left the "
                         "network"}[r["event"]]
        events.append(_event(
            r.get("at"), ENDPOINT_KIND, what, devices,
            subject="" if devices else "an SDN controller's switch",
            record=[("MAC", r["mac"]), ("Hostname", r.get("hostname")),
                    ("Addresses", ", ".join(r.get("addresses") or [])),
                    ("Now on", endpoint_place(r)), ("VLAN", r.get("vlan")),
                    ("Was on", endpoint_place(was)), ("Its VLAN there", was.get("vlan")),
                    ("First seen there", was.get("since")),
                    ("Last seen there", was.get("last_seen")
                     or ("not recorded" if was.get("device") else ""))]))
    events.sort(key=lambda e: epoch(e["at"]), reverse=True)
    return _out(events[:ctx["limit"]],
                cut=[f"the endpoint history's newest {ctx['limit']}"]
                if len(events) > ctx["limit"] else [])


#: Every store History reads, in the order it asks them. A source absent here is read nowhere;
#: `operation_stages.HISTORY` names one per operation, `WRITTEN_ELSEWHERE` the rest.
SOURCES = {
    "golden": golden, "intent": intent, "measured": measured, "commits": fleet_commits,
    "decisions": decisions, "receipts": receipts, "restarts": restarts,
    "restart_windows": restart_windows, "fault_drills": fault_drills, "rotation": rotation,
    "retries": retries,
    "onboarding": onboarding, "acknowledgements": acknowledgements, "breakglass": breakglass,
    "interrupted": interrupted, "approvals": approvals,
    "updates": updates, "host_steps": host_steps, "inventory_edits": inventory_edits,
    "show_commands": show_commands,
    "privileged": privileged,
    "reloads": reloads, "console_ztp": console_ztp, "credential_profiles": credential_profiles,
    "topology_expected": topology_expected, "topology_layout": topology_layout,
    "saved_views": saved_views, "saved_fixes": saved_fixes, "reveals": reveals,
    "remote_verifies": remote_verifies,
    "host_keys": host_keys, "netbox": netbox, "grafana_writes": grafana_writes, "heartbeat_windows": heartbeat_windows,
    "ai_calls": ai_calls, "installation_settings": installation_settings,
    "network_settings": network_settings, "heal_halts": heal_halts,
    "sdn_operations": sdn_operations, "sdn_collections": sdn_collections,
    "sdn_modes": sdn_modes,
    "controller_deploys": controller_deploys,
    "alert_rule_changes": alert_rule_changes, "secret_values": secret_values,
    "page_stalls": page_stalls, "notifications": notifications, "heal": heal,
    "diagnoses": diagnoses, "ai_reads": ai_reads, "ai_missing": ai_missing,
    "reader_restarts": reader_restarts,
    "read_account_probes": read_account_probes, "endpoint_moves": endpoint_moves,
}

#: The keys each source's writers announce when they record a row in it (C2406, a survey of
#: each store's writers' declared and announced keys, 2026-12-08): a write announced under one
#: of them (a job's, a route's, never a reader's re-read) also tells every open History page
#: that a record landed (`invalidation.HISTORY_KEY`). Every source is here or in `SILENT`.
ANNOUNCED = {
    "golden": ("goldens",), "intent": ("intent", "remote"), "measured": ("goldens", "baselines"),
    "commits": ("templates", "nsot_export", "remote"), "decisions": ("baselines", "goldens"),
    "receipts": ("deploy_job", "restore_intent", "rolled_back"), "restarts": ("restarts",),
    "restart_windows": ("restarts",), "fault_drills": ("fault_drills",),
    # A persist's route declares `device_state` alone (`device_v2.persist_confirm`).
    "rotation": ("rotation", "device_state"), "retries": ("rolled_back",),
    "onboarding": ("inventory", "pending"), "acknowledgements": ("acknowledgements",),
    "breakglass": ("breakglass",), "approvals": ("approvals",), "updates": ("app_version",),
    "host_steps": ("app_version",), "show_commands": ("reads",), "privileged": ("privileged",),
    "reloads": ("reload",), "console_ztp": ("console_ztp",),
    "credential_profiles": ("credentials",), "topology_expected": ("topology",),
    "topology_layout": ("topology",), "saved_views": ("saved_views",),
    "remote_verifies": ("remote",),
    "saved_fixes": ("saved_plans",), "reveals": ("reveals",), "host_keys": ("host_keys",),
    "netbox": ("netbox",), "grafana_writes": ("restarts", "alerts"), "ai_calls": ("ai_calls",),
    "installation_settings": ("settings",), "network_settings": ("settings",),
    # A halt is recorded by the heal's decision (`heal-decide`), a lift by its route.
    "heal_halts": ("heal_decisions",),
    "sdn_operations": ("sdn",),
    "sdn_collections": ("sdn",), "sdn_modes": ("sdn",),
    "controller_deploys": ("controller_deploy",),
    "alert_rule_changes": ("alerts",), "secret_values": ("credentials",),
    "notifications": ("notifications",), "heal": ("heal_decisions",),
    "diagnoses": ("diagnosis",), "ai_reads": ("ai_calls",), "ai_missing": ("ai_calls",),
    "read_account_probes": ("read_account_probe",),
}
#: The sources whose writers announce nothing yet (C2406's survey): History shows their rows
#: when it is next drawn, or when another source's write redraws it.
SILENT = {
    "interrupted": "an operation found interrupted when a device is next acquired",
    "heartbeat_windows": "the heartbeat windows' Apply",
    "page_stalls": "a page's stall capture",
    "reader_restarts": "the reader supervisor's restart",
    "endpoint_moves": "the endpoint reader's after-store step",
    # C1329: a role edit is made by a host command (`scripts/nmas-inventory-role`), which has
    # no page to announce to; the page draws it at its next read.
    "inventory_edits": "the role script on the host (scripts/nmas-inventory-role)",
}

#: The kind filter (board D): each a group of event kinds, in the board's four headings.
KIND_GROUPS = (
    ("The repository", (("golden", "Saved configs", ("golden",)),
                        ("intent", "Intent", ("intent",)),
                        ("commits", "Commits (saved config, intent, profile)", ("golden", "intent", "commit")),
                        ("measured", "Measured, unchanged", ("measured",)),
                        ("remote_verifies", "Remote verifies", ("remote_verify",)))),
    ("What ran on a device", (("receipts", "Deploys and restores", ("receipt",)),
                              ("rotations", "Rotations", ("rotation",)),
                              ("persists", "Persists", ("persist",)),
                              ("privileged", "Privileged commands (Tier 2)", ("privileged",)),
                              ("read_account_probes", "Read-only account probes",
                               ("read_account_probe",)),
                              ("reloads", "Reloads", ("reload",)),
                              ("console", "Console surveys and kick-starts", ("console",)),
                              ("onboarding", "Onboarding and adopt", ("onboarding",)),
                              ("interrupted", "Cut off mid-run", ("interrupted",)),
                              ("retries", "Retries authorised", ("retry",)),
                              ("heal", "Self-healing", ("heal",)),
                              ("diagnoses", "Diagnoses", ("diagnosis",)))),
    ("What happened to a device", (("restarts", "Restarts", ("restart",)),
                                   ("windows", "Planned windows", ("window",)),
                                   ("fault_drills", "Fault drills declared", ("fault_drill",)),
                                   ("endpoints", "Endpoints seen and moved", ("endpoint",)))),
    ("Decisions and records", (("approvals", "Approvals", ("approval",)),
                               ("acknowledged", "Acknowledgements", ("acknowledged",)),
                               ("breakglass", "Break-glass exports", ("breakglass",)),
                               ("credentials", "Credential profiles", ("credential",)),
                               ("settings", "Installation settings", ("setting",)),
                               ("network_settings", "Network settings",
                                ("network_setting",)),
                               ("heal_halts", "Self-healing halts and lifts",
                                ("heal_halt",)),
                               ("expected", "Expected islands", ("expected",)),
                               ("layout", "Topology layouts", ("layout",)),
                               ("views", "Saved views", ("view",)),
                               ("fixes", "Saved fixes deleted or restored", ("fix",)),
                               # C849: the one Reveals view draws the break-glass export
                               # too (every secret, the largest reveal), from its own source.
                               ("reveals", "Reveals", ("reveal", "breakglass")),
                               ("hostkeys", "SSH host keys", ("hostkey",)),
                               ("secret_values", "Secret values set", ("secret_value",)),
                               ("decisions", "Fleet snapshot decisions", ("decision",)),
                               ("updates", "App updates", ("update",)),
                               ("host_steps", "Host steps done or declined", ("host_step",)),
                               ("inventory_edits", "Inventory edits (a device's role)",
                                ("inventory_edit",)),
                               ("ai_calls", "AI calls", ("ai_call", "ai_read")),
                               ("ai_evaluations", "AI evaluation calls", ("ai_evaluation",)),
                               ("ai_missing", "AI missing capabilities", ("ai_missing",)),
                               # C3044: its rows are flow operations, collections and
                               # protected-flow refusals, each named.
                               ("sdn", "SDN flow operations, collections and refusals",
                                ("sdn",)),
                               ("controller_deploy", "Controller app deploys",
                                ("controller_deploy",)),
                               ("netbox", "NetBox imports and removals", ("netbox",)),
                               ("grafana", "Grafana writes", ("grafana", "heartbeat")),
                               ("alert_rules", "Alert rule changes in Grafana",
                                ("alert_rule",)),
                               ("show_commands", "Show commands", ("show_commands",)),
                               ("stalls", "Page stalls (live updates)", ("stall",)),
                               ("reader_restarts", "Reader threads restarted",
                                ("reader_restart",)),
                               ("notifications", "Notifications delivered and failed",
                                ("notification",)))),
)
KIND_FILTERS = {key: kinds for _h, group in KIND_GROUPS for key, _w, kinds in group}
#: An AI call an evaluation run made (C1784, the operator's design of 2026-10-26: "hidden from
#: the default Timeline, with an Evaluations filter"): drawn as the AI call it is (kind
#: ``ai_call``), filtered by this kind (`filter_kind`), so the Timeline with no kind chosen
#: leaves it out and "AI evaluation calls" shows it; an evaluation's missing capability is
#: filed by it too, so its question is never counted as a person's (C4362, `ai_missing`).
EVALUATION_KIND = "ai_evaluation"
#: A change of where an endpoint is attached (C1793): a network of many hosts makes many, and
#: none is an operation's, so the Timeline leaves them out until "Endpoints seen and moved" asks.
ENDPOINT_KIND = "endpoint"
#: The filter kinds a Timeline with no kind chosen leaves out: only a filter naming one, a
#: call's own link or a commit's shows them.
HIDDEN_UNLESS_ASKED = (EVALUATION_KIND, ENDPOINT_KIND)


def filter_kind(e: dict) -> str:
    """The kind *e* is filtered and counted by: `EVALUATION_KIND` for an evaluation run's AI
    call (``e["evaluation"]``, set by `ai_calls`), else the row's own kind."""
    return EVALUATION_KIND if e.get("evaluation") else e["kind"]


#: The kinds one click away, above the timeline on the History page and on a device's History
#: tab, Goldens first (the operator's walk, 2026-10-18, B: r2's last golden sat behind daily
#: Save All rows, past the tab's newest 30, and was found only by scrolling the fleet's page).
#: Each a KIND_FILTERS key, so the reader keeps only its rows BEFORE its newest-N cut.
QUICK_KINDS = (("golden", "Saved configs"), ("intent", "Intent"), ("receipts", "Deploys and restores"),
               ("measured", "Measured, unchanged"), ("restarts", "Restarts"))


def kind_filter(values) -> tuple:
    """``(kinds, error)``: the KIND_FILTERS keys among an address's ``kind`` values, in order,
    each once; a value that is no key is IGNORED (the rest still filter, and none left is every
    kind) and named in *error*, said on the page, never dropped unsaid."""
    kinds, unknown = [], []
    for v in values or ():
        (kinds if v in KIND_FILTERS else unknown).append(v)
    kinds = list(dict.fromkeys(kinds))
    unknown = list(dict.fromkeys(unknown))
    if not unknown:
        return kinds, ""
    names = ", ".join(repr(u[:64]) for u in unknown)
    return kinds, (f"the kind filter {names} is not a kind History records"
                   if len(unknown) == 1 else
                   f"the kind filters {names} are not kinds History records")
SINCE_CHOICES = (("7", "7 days"), ("30", "30 days"), ("365", "a year"), ("", "all time"))
DEFAULT_LIMIT = 50
MAX_LIMIT = 800


def short_who(who: str) -> str:
    """A person's name for a one-line summary: "alex" for "alex (host login, not a verified
    identity)". How they were identified is said in full where the row expands. The line draws
    it by display name (`shown_who`); this is the recorded actor, which an evidence pack
    keeps."""
    return (who or "").split(" (", 1)[0].strip()


def shown_who(who: str) -> str:
    """`short_who` as History's line, its people filter and an export draw it (board E2a): the
    person's display name (`identity.display_name`), never their identity."""
    from modules import display_names

    return display_names.people(short_who(who))


def devices_words(devices: list, subject: str = "") -> str:
    """The Device column: the fleet's own record, every device, one, a few, or how many; a
    record about one named thing that is no device of the inventory (*subject*, an OpenFlow
    switch NetBox names) says that name."""
    if not devices:
        return subject or "fleet"
    if "*" in devices:
        return "every device"
    if len(devices) <= 3:
        return ", ".join(devices)
    return f"{len(devices)} devices"


#: What makes two rows one run (C3399; the operator, 2026-11-13: "group runs of identical
#: History rows (e.g. "Show commands ×25")"): the same kind, words, devices and person, and the
#: same outcome and marks, so a failed or marked row never folds among ones that were not.
RUN_FIELDS = ("kind", "what", "devices", "devices_words", "who", "outcome", "marks")


def _alike(a: dict, b: dict) -> bool:
    """Whether *b* continues *a*'s run. A row carrying a commit (``sha``: a change of its own,
    with its change to show) or an AI call (``call``: its own prompt and answer, which a
    feature's link opens) always stands alone."""
    if any(e.get("sha") or e.get("call") for e in (a, b)):
        return False
    return all(a.get(f) == b.get(f) for f in RUN_FIELDS)


def runs(events: list, alike=None) -> list:
    """*events* (a page of the timeline, in its order) as runs: each a list of the ADJACENT
    rows alike by `RUN_FIELDS`, one row for any other. The page draws a run of two or more as
    one row, "×N" with its first and last times, opening to each row; never a run across a
    row that differs, and every row is in exactly one run, in order, so a count of the rows is
    the count of the runs' rows. The one grouping of History's rows; a page boundary ends a
    run (Load more's rows are grouped among themselves). *alike* (the run's last row, the next
    one) is another table's own sameness, grouped the same way: a log table's identical lines
    (`device_logs.same_line`, C3452)."""
    alike = alike or _alike
    out = []
    for e in events or []:
        if out and alike(out[-1][-1], e):
            out[-1].append(e)
        else:
            out.append([e])
    return out


def name_reused(ref, device: str):
    """The newest retirement of *device*'s name while a live device holds the name again
    (C1420): ``{"sha", "at", "epoch", "who"}`` (*who* its Actor), or None (no retirement, the
    name in neither the inventory nor the manifest now, or either unreadable: then nothing is
    cut). Name-keyed records before it are the retired device's, which a device onboarded
    again under the name inherits nothing of; a device still being onboarded (in the
    manifest, not yet the inventory) is live too (C1476's member 12)."""
    from modules.nsot import manifest, retire

    try:
        from modules.device import load_saved_devices

        live = {d.get("hostname", "") for d in load_saved_devices(ref.csv_path)}
        live |= {e.get("name") or "" for e in
                 (manifest.load(ref.repo_dir).get("devices") or {}).values()}
        rec = retire.retired_record(ref.repo_dir, device) if device in live else None
    except Exception as exc:                          # noqa: BLE001 (nothing cut, logged)
        log.warning("history: whether %s's name was used before could not be read: %s",
                    device, exc)
        return None
    if not rec:
        return None
    return {"sha": rec["sha"], "at": rec["at"], "epoch": epoch(rec["at"]),
            "who": rec.get("actor") or ""}


def _from_reuse(events: list, device: str, reused: dict) -> list:
    """*events* about *device* from its name's retirement on (C1420): the retirement's own row
    kept and saying where the earlier records are, the rows before it left out."""
    kept = [e for e in events if epoch(e["at"]) >= reused["epoch"]]
    said = (f"the records about {device} before this retirement are the retired device's: "
            "History of every device still holds them")
    row = next((e for e in kept if e.get("sha") == reused["sha"]), None)
    if row is not None:
        row["detail"] = (row["detail"] + "; " if row.get("detail") else "") + said
    else:
        # C2184: the retirement's own Actor, as every other row names its person.
        kept.append(_event(reused["at"], "intent", f"{device} retired (the device before)",
                           [device], who=reused.get("who", ""), sha=reused["sha"], detail=said))
    return kept


# ---------------------------------------------------------------------------- paging (15.14 B)
# The operator, 2026-10-25: "Load more" fetches the next 50 older than the last one shown, by a
# keyset cursor on the time and the id, never an offset or page numbers, so rows that arrive
# meanwhile do not shift it; a jump to a day starts there; the filters apply on the server and
# combine with both; the cursor and the filters live in the address.

#: Each source's event kinds: a kind filter asks only the sources that can hold its kinds, so a
#: load filtered to Goldens reads no other store (and its cut cannot send the reader back to a
#: store none of whose rows it keeps). A source absent here is read for every filter;
#: tests/test_history_paging.py holds every source's rows to the kinds named here.
SOURCE_KINDS = {
    "golden": ("golden",), "intent": ("intent",), "measured": ("measured",),
    "commits": ("commit",), "decisions": ("decision",), "receipts": ("receipt",),
    "restarts": ("restart",), "restart_windows": ("window",), "fault_drills": ("fault_drill",),
    "rotation": ("rotation", "persist"), "retries": ("retry",), "onboarding": ("onboarding",), "acknowledgements": ("acknowledged",),
    "breakglass": ("breakglass",), "interrupted": ("interrupted",), "approvals": ("approval",),
    "updates": ("update",), "host_steps": ("host_step",), "inventory_edits": ("inventory_edit",),
    "show_commands": ("show_commands",),
    "privileged": ("privileged",),
    "reloads": ("reload",), "console_ztp": ("console",), "credential_profiles": ("credential",),
    "topology_expected": ("expected",), "topology_layout": ("layout",), "saved_views": ("view",),
    "remote_verifies": ("remote_verify",),
    "saved_fixes": ("fix",), "reveals": ("reveal",), "host_keys": ("hostkey",), "netbox": ("netbox",),
    "grafana_writes": ("grafana",), "heartbeat_windows": ("heartbeat",),
    "ai_calls": ("ai_call", EVALUATION_KIND),
    "installation_settings": ("setting",), "network_settings": ("network_setting",),
    "heal_halts": ("heal_halt",),
    "sdn_operations": ("sdn",),
    "sdn_collections": ("sdn",), "sdn_modes": ("sdn",),
    "controller_deploys": ("controller_deploy",),
    "alert_rule_changes": ("alert_rule",), "secret_values": ("secret_value",),
    "page_stalls": ("stall",), "notifications": ("notification",), "heal": ("heal",),
    "diagnoses": ("diagnosis",), "ai_reads": ("ai_read",),
    "ai_missing": ("ai_missing", EVALUATION_KIND),
    "reader_restarts": ("reader_restart",),
    "read_account_probes": ("read_account_probe",), "endpoint_moves": ("endpoint",),
}

#: The sources that cannot be asked for rows older than a page's place, each with why: their
#: store's reader takes only a newest-N count. The reader asks them again for more (`GROWTH`
#: times as many, at most `ROUNDS` reads a load, never past `MAX_READ` rows), and a page that
#: needed more than that says so by name. Every other source keeps its rows at or before the
#: place (`_recent`, or git's ``--until``) BEFORE its newest-N cut, so one read reaches as far
#: back as the place is. None since C1768 (2026-12-27: the receipts, the updates and the three
#: one-file-a-run stores each take the place now); kept for a store that cannot.
UNPAGED = {}
#: At most this many reads of one source for one load (the first, and three asking for more).
ROUNDS = 4
#: Each further read asks for this many times the rows of the one before.
GROWTH = 4
#: No read of one source asks for more rows than this (50 rows, grown three times).
MAX_READ = DEFAULT_LIMIT * GROWTH ** (ROUNDS - 1)

_CURSOR_ID = re.compile(r"^[A-Za-z0-9_-]{0,80}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def row_id(e: dict) -> str:
    """A row's stable id, its address on the page (``#<id>``) and the second half of the
    cursor: an AI call's own id (``ai-<hex>``, 15.14's link to its row); any other row the sha1
    of what makes it that row (kind, time, commit, devices, what, who). The same record read
    again has the same id; the same words by two people in one second are two ids, never one
    id and its `-2` (C3441)."""
    call = re.sub(r"[^A-Za-z0-9_-]", "", str(e.get("call") or ""))[:64]
    if call:
        return call if call.startswith("ai-") else f"ai-{call}"
    import hashlib
    parts = [e.get("kind", ""), e.get("at", ""), e.get("sha", ""),
             ",".join(e.get("devices") or []), e.get("what", "")]
    # Who joins the key only when the row names someone, so a row naming nobody keeps the id
    # it had before C3441.
    if e.get("who"):
        parts.append(str(e["who"]))
    key = "\x1f".join(parts)
    return "r-" + hashlib.sha1(key.encode("utf-8", "replace")).hexdigest()[:16]


def parse_cursor(text: str) -> tuple:
    """``(cursor, error)`` from an address's ``before=<time>~<id>`` (Load more's): *cursor*
    ``(epoch, id)``, the page holding the rows older than it; None and the reason when it is
    not a time and an id (the filter then is not applied, and the page says so)."""
    from datetime import datetime
    text = str(text or "")
    if not text:
        return None, ""
    at, sep, rid = text.rpartition("~")
    try:
        when = datetime.fromisoformat(at.replace("Z", "+00:00"))
    except ValueError:
        when = None
    if not sep or when is None or not _CURSOR_ID.match(rid):
        return None, f"the place {text[:80]!r} is not a time and a row (Load more's before=)"
    if when.tzinfo is None:
        return None, f"the place {text[:80]!r} names no time zone"
    return (when.timestamp(), rid), ""


def day_span(text: str, zone) -> tuple:
    """``(start, end)``, the UTC instants (epoch seconds) at which the day ``YYYY-MM-DD``
    begins and ends in *zone*: its 00:00 and the next day's 00:00 on that zone's own clock, so
    a day a daylight-saving change falls in is its 23 or 25 hours. *zone* is a `tzinfo` (the
    viewer's kept zone, `routes.v2.viewer_zone`), or None for the host's own, in which a viewer
    with no zone kept reads every time. None when *text* is not a date."""
    from datetime import datetime, timedelta
    try:
        day = datetime.strptime(text, "%Y-%m-%d") if _DAY.match(str(text or "")) else None
    except ValueError:
        day = None
    if day is None:
        return None
    # A day later on the wall clock, THEN the instant: an aware datetime plus a day keeps its
    # wall time, and a naive one's `timestamp()` reads the host's zone.
    edges = (day, day + timedelta(days=1))
    return tuple((d.replace(tzinfo=zone) if zone is not None else d).timestamp() for d in edges)


def parse_day(text: str, zone) -> tuple:
    """``(cursor, error)`` from an address's ``on=YYYY-MM-DD`` (Jump to): the day is the
    VIEWER's, read in *zone* (`day_span`; C3466: it was a UTC day, said "(UTC)", beside rows
    drawn in the viewer's zone). The page holds the rows at or before the END of that day
    there: the cursor is that zone's next midnight as a UTC instant (which no row at it
    passes), so the page's first rows are that day's, from its 24:00 back to its 00:00."""
    text = str(text or "")
    if not text:
        return None, ""
    span = day_span(text, zone)
    if span is None:
        return None, f"the day {text[:40]!r} is not a date (YYYY-MM-DD)"
    return (span[1], ""), ""


def after(events: list, cursor) -> list:
    """The rows of *events* (in the timeline's order: newest first, rows of one time in the
    order their stores hold them, which a read gives the same each time) that come after
    *cursor*, ``(epoch, id)``: every row older than its time, and of the rows AT its time those
    after the row with its id. Git's commits within one second keep git's order this way (a
    sort by id would shuffle them). A cursor whose row is no longer among them (or a day's,
    whose id is "") keeps the rows at its time whose id sorts below it."""
    t, rid = cursor
    at_t = [e["id"] for e in events if epoch(e["at"]) == t]
    later = set(at_t[at_t.index(rid) + 1:]) if rid in at_t else {i for i in at_t if i < rid}
    return [e for e in events if epoch(e["at"]) < t
            or (epoch(e["at"]) == t and e["id"] in later)]


def place(*cursors):
    """The earliest of the places given (a jumped-to day and Load more's cursor together:
    the page starts at whichever is further back), or None."""
    given = [c for c in cursors if c]
    return min(given) if given else None


def _read(name, source, ctx) -> dict:
    """One read of one source: its rows, each given its id, and whether the store holds more
    than it returned (*more*: it said it was cut, or it returned as many rows as it was asked
    for, which is a truncated read), and the oldest row it returned (*floor*; with none
    returned and more held, nothing below is known: +inf)."""
    try:
        got = source(ctx)
    except Exception as exc:                          # noqa: BLE001
        log.warning("history: source %s failed: %s", name, exc)
        return {"events": [], "errors": [f"the {name.replace('_', ' ')} record could not be "
                                         f"read ({type(exc).__name__}: {exc})"],
                "cut": [], "unborn": [], "more": False, "floor": None}
    events = list(got.get("events") or [])
    # Identical records (one kind, time, commit, devices and words: an emergency access backup
    # exported twice in one second) are still two rows, so the second and later of them carry
    # their place among them (`-2`, `-3`, in the store's order, which a read gives the same each
    # time): one id is one row on the page, its address and the key a live refresh merges it
    # by (C2810). Drawn under one id, the merge took the second for a new row on every refresh,
    # hid it above the window and counted it in "N new, show them" (measured 2026-11-09 by
    # tests/test_live_marks.py after the break-glass tests: "7 new" for one new row).
    # A source may name its row's id itself (a self-healing row is its incident's, C2850); any
    # other row's is `row_id`'s.
    seen = {}
    for e in events:
        base = str(e.get("id") or "") or row_id(e)
        seen[base] = seen.get(base, 0) + 1
        e["id"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
    more =bool(got.get("cut")) or len(events) >= ctx["limit"]
    floor = min((epoch(e["at"]) for e in events), default=float("inf") if more else None)
    # The last row the store returned at its oldest time: rows it did not return come after it.
    last = [e["id"] for e in events if epoch(e["at"]) == floor][-1:] or [""]
    # When this store was read (C1899): a row's provenance on hover names its store and this.
    return {"events": events, "errors": list(got.get("errors") or []),
            "cut": list(got.get("cut") or []), "unborn": list(got.get("unborn") or []),
            "more": more, "floor": floor, "last": last[0], "read_at": iso(time.time())}


def full_reads(ref, members, names=None, device: str = "") -> dict:
    """Each source's read as the timeline index holds it (C3166, `modules.history_index`):
    one view's (the network's, or *device*'s own: its tab's), every row of all time to
    `MAX_READ`, no place, with *members* as `timeline` is then given them. *names*: those
    sources only (every one by default). Each is `_read`'s, so `timeline(held=...)` takes it
    as a first read, and carries the view it was read for (`_held_for`): a timeline takes a
    held read only for that view. Measured on the NMAS host (2026-12-23, read-only): the
    larger network's 49 sources held 9,549 rows of all time, 8.8 MB as JSON, read in 1.6 s
    warm and 13.8 s cold; only the record of AI calls reached `MAX_READ`. A device's every
    source: 1.0 to 1.5 s warm (four devices, 1,355 to 2,089 rows each)."""
    inventory, _error = _inventory(ref, members, device or "")
    ctx = {"ref": ref, "device": device or "", "limit": MAX_READ, "since": None,
           "members": set(members) if members is not None else None, "inventory": inventory,
           "until": None, "call": "", "commit": ""}
    repo_dir = getattr(ref, "repo_dir", None)
    ctx["refs"] = _refs(repo_dir) if repo_dir else ""
    view = _held_for(device, members)
    return {n: dict(_read(n, SOURCES[n], dict(ctx)), held_for=view) for n in (names or SOURCES)}


def _held_for(device, members) -> tuple:
    """The view a read is made for: the device asked (``""`` the network's) and the members
    given (None, or each name once, sorted). A device's rows are not the network's rows
    filtered (6 of 49 sources differ, measured on the host 2026-12-23: the rows' device
    lists, the AI calls' depth, the saved configs' marks), and the members change a view
    (the shared stores' inventory, a reveal's device, a Verify's card), so a held read
    serves the one view it was read for."""
    return (device or "", None if members is None else tuple(sorted(set(members))))


def _short(r: dict, horizon: float, page_last: str) -> bool:
    """Whether read *r* stopped short of the page: its store holds rows it did not return, and
    those can sort inside the page, above its *horizon* (the last row's time). At the horizon's
    own time only when the page's last row is not this store's own last one returned (its
    unreturned rows of that time come after its returned ones, so after the page)."""
    if not r["more"] or r["floor"] is None:
        return False
    return r["floor"] > horizon or (r["floor"] == horizon and r["last"] != page_last)


#: C870: the timeline's keys only History's Kind menu draws (`_history_body.html`, on
#: /v2/history): which kinds were read, and which a cut source holds more of.
KIND_MENU_KEYS = ("counts_read", "counts_cut")


def rows_only(h: dict) -> dict:
    """*h* without the Kind menu's keys, for a view that redraws the rows and no Kind menu
    (the timeline card, Load more, a device's History tab)."""
    return {k: v for k, v in h.items() if k not in KIND_MENU_KEYS}


def timeline(ref, device: str = "", person: str = "", kinds=None, since_days: str = "",
             limit: int = DEFAULT_LIMIT, members=None, unverified: bool = False,
             before=None, call: str = "", commit: str = "", held=None) -> dict:
    """THE reader (C369): ``{"events", "errors", "unreached", "unborn", "limit", "total",
    "more", "next", "people", "counts", "identity"}``, newest first. Both the History page and a
    device's History tab call it; the tab with *device* set. *kinds*: KIND_FILTERS keys to keep
    (None or empty: every kind); *since_days*: "" for all time. *people* and *counts* are of
    the rows before the person and kind filters, for the filters' choices. *members*: the
    list's devices as its caller read them (an empty network's is ``[]``, which keeps none of
    another network's rows); None reads the inventory here, for the stores every network
    shares (`SHARED_BY_DEVICE`, C1028), and filters no device out of the network's own.
    *unborn*: the records that live in the network's repository, for a network with no
    repository yet (C957): drawn as that state, once, never as errors.

    **Paging (15.14 part B).** *before* is the page's place, ``(epoch, id)`` (`parse_cursor`,
    `parse_day`, `place`): the page holds the newest *limit* rows older than it. Each source
    is asked for its newest rows at or before the place (``ctx["until"]``), the keyset
    (`after`: the time, then the row's id among the rows of that time) decides the rest, and
    *next* is the last row's place, Load more's cursor, when *more* rows are older. Each source read its own newest N, so the page is exact once
    every source that held more had reached back past the page's last row; one that had not
    is read again with `GROWTH` times as many (at most `ROUNDS` reads a load, `MAX_READ` rows
    a read), and one still short after that is named in *unreached*: older rows of it are not
    on this page or the next, said, never drawn as none. *call*: one AI call by its id (a
    feature's link to its row), whatever its age.

    **Held reads (C3166, the timeline index):** *held* maps each source's name to its read as
    `modules.history_index` holds it (`full_reads`: one view's, the network's or a device's,
    every row of all time to `MAX_READ`, no place), and stands in for that source's first
    read. A read with more rows and no place is a read like any other here: `_kept` applies
    the window and the place to its rows, and `_short` sends a source whose held rows stop
    above the page back to its own store in the next round, as any short read is. So a page
    drawn from held reads is the page read now, rows and paging alike; only *total*, *people*
    and *counts*, which are of the rows a load kept, count more. A held read made for another
    view (another device, the network's for a device, other members: `_held_for`) is not
    taken: that source reads its store. Refused with a call or a commit, which no index
    holds."""
    if held is not None and (call or commit):
        raise ValueError("held reads are a network's or a device's view: no call or commit")
    if held is not None:
        view = _held_for(device, members)
        held = {n: r for n, r in held.items() if r.get("held_for") == view}
    limit = max(1, min(int(limit or DEFAULT_LIMIT), MAX_LIMIT))
    since = (time.time() - int(since_days) * 86400) if str(since_days or "").isdigit() else None
    if call or commit:
        since = None
    inventory, inventory_error = _inventory(ref, members, device or "")
    ctx = {"ref": ref, "device": device or "", "limit": limit, "since": since,
           "members": set(members) if members is not None else None, "inventory": inventory,
           "until": before[0] if before else None, "call": call or "",
           "commit": commit or ""}
    # The repository's refs, read once for the load (each source reads a copy of *ctx*): every
    # git source's kept answer is keyed by them (`_git`). No network, no read.
    repo_dir = getattr(ref, "repo_dir", None)
    # With held reads, only a source sent back to its store reads git: the refs then.
    ctx["refs"] = (_refs(repo_dir) if repo_dir else "") if held is None else None
    # The kind filter keeps its rows BEFORE the newest-*limit* cut below: each source read its
    # own newest *limit*, so a golden older than the page's other rows is still found under
    # "Goldens" (the operator's walk, 2026-10-18, B; tests/test_history_kind_filter.py).
    wanted = {"ai_call", EVALUATION_KIND} if call else \
        {k for key in (kinds or ()) for k in KIND_FILTERS.get(key, ())}
    # With no kind chosen, a source whose every kind is shown only when asked is not read: its
    # rows would be left out, and its cut would make the page say it stopped short (C1793).
    names = [n for n in SOURCES if n not in SOURCE_KINDS
             or (wanted & set(SOURCE_KINDS[n]) if wanted
                 else set(SOURCE_KINDS[n]) - set(HIDDEN_UNLESS_ASKED))]
    reused = name_reused(ref, device) if device else None
    # A read at or before the place returns the row the cursor names too (the last one shown),
    # which the keyset then leaves out: one more, so a page of *limit* is still read whole.
    first = min(limit + 1, MAX_READ) if before else limit
    asked, reads, pending = {n: first for n in names}, {}, list(names)
    for n_round in range(1, ROUNDS + 1):
        for name in pending:
            if n_round == 1 and held is not None and name in held:
                reads[name] = held[name]
                continue
            if ctx["refs"] is None:
                ctx["refs"] = _refs(repo_dir) if repo_dir else ""
            reads[name] = _read(name, SOURCES[name], dict(ctx, limit=asked[name]))
        # C3440: kept whole first (the people and counts are the same either way), so the row
        # the place names, the last the page above showed and which a read at or before the
        # place returns too, says whether this page's first run goes on from the run above.
        events, people, counts = _kept(reads, ctx, device, person, wanted, unverified, call,
                                       None, reused)
        above = next((e for e in events if e["id"] == before[1]
                      and epoch(e["at"]) == before[0]), None) if before else None
        if before:
            events = after(events, before)
        page = events[:limit]
        # Below the page's last row (a full page), or the Since bound, a source's unread rows
        # cannot change the page; above it, they can.
        horizon = epoch(page[-1]["at"]) if len(page) >= limit else float("-inf")
        if since is not None:
            horizon = max(horizon, since)
        page_last = page[-1]["id"] if len(page) >= limit else ""
        pending = [n for n in names if _short(reads[n], horizon, page_last)]
        if not pending or n_round == ROUNDS:
            break
        pending = [n for n in pending if asked[n] < MAX_READ]
        for n in pending:
            asked[n] = min(asked[n] * GROWTH, MAX_READ)
        if not pending:
            break
    unreached = [n for n in names if _short(reads[n], horizon, page_last)]
    errors = ([inventory_error] if inventory_error else []) + \
        [x for n in names for x in reads[n]["errors"]]
    unborn = [x for n in names for x in reads[n]["unborn"]]
    # Older rows exist when this load kept more than a page, or a source holds rows it did not
    # return that can still be inside the Since window (a source whose oldest row returned is
    # older than Since has none left inside it).
    more = len(events) > limit or any(
        reads[n]["more"] and (since is None or reads[n]["floor"] >= since)
        for n in names if n not in unreached)
    # C870: what each kind's count is of. *counts* are of the rows this load read, before the
    # person and kind filters; a kind no source read was not counted (*counts_read* leaves it
    # out), and a kind a source feeds that holds older rows it did not return, which may fall
    # inside the Since range (the newest-N read, or the index's `MAX_READ`), is counted only
    # so far (*counts_cut*): the same test as *more* above.
    cut = [n for n in names if reads[n]["more"]
           and (since is None or reads[n]["floor"] is None or reads[n]["floor"] >= since)]
    # *total*: the rows this load kept, the page's and those past it (board D's "of 41"; the
    # evidence pack's subset); never the store's own count, which paging does not read.
    return {"events": page, "errors": errors, "unborn": unborn, "limit": limit,
            "total": len(events),
            "unreached": [f"the {n.replace('_', ' ')} record, read to its newest {asked[n]}"
                          + (f" ({UNPAGED[n]})" if n in UNPAGED else "") for n in unreached],
            "more": bool(more and page),
            "next": f"{page[-1]['at']}~{page[-1]['id']}" if more and page else "",
            # C3440: this page's first row is alike the row its place names, so Load more's
            # rows go on with the run the page above ended on (each page groups its own rows).
            "continues": bool(above and page and _alike(above, page[0])),
            "people": people, "counts": counts, "identity": identity(events),
            "counts_read": sorted({k for n in names for k in SOURCE_KINDS.get(n, ())}),
            "counts_cut": sorted({k for n in cut for k in SOURCE_KINDS.get(n, ())}),
            "read_at": {n: {"at": reads[n].get("read_at") or "", "words": store_words(n)}
                        for n in names}}


#: A store's name as a row's provenance says it, where its own name would mislead (C1899):
#: the rotation store holds a save's persistence too, which is never drawn as a rotation (C362).
STORE_WORDS = {"rotation": "credential", "commits": "fleet commits", "ai_calls": "AI calls",
               "sdn_operations": "SDN operations", "sdn_collections": "SDN collections",
               "sdn_modes": "SDN modes", "ai_reads": "AI reads", "ai_missing": "AI missing reads"}


def store_words(name: str) -> str:
    """*name*, a History source, as its row's provenance names it: "the <words> record"."""
    return STORE_WORDS.get(name, name.replace("_", " "))


def _kept(reads, ctx, device, person, wanted, unverified, call, before, reused) -> tuple:
    """``(events, people, counts)``: every row read, filtered as the address says, newest
    first, and after the page's place (`after`). Each row is a copy, so a read kept from an
    earlier round is filtered again unchanged."""
    # Each row names the store it was read from (C1899, its provenance on hover).
    events = [dict(e, read_from=n) for n, r in reads.items() for e in r["events"]]
    events = [e for e in events if _recent(ctx, e["at"]) and (not device or about(e, device))]
    # A name onboarded again starts its history at the name's retirement (C1420): the device
    # view only; History of every device keeps every row.
    if reused:
        events = _from_reuse(events, device, reused)
    for e in events:
        e.setdefault("id", row_id(e))
        # The row's ONE line (the operator, 2026-10-02): what, its marks and the person's short
        # name; the full wording, who with how they were identified, expands under the row.
        e["who_short"] = short_who(e.get("who", ""))
        e["devices_words"] = devices_words(e["devices"], e.pop("subject", ""))
    # The people filter names each person as the line draws them, by display name; a row shown
    # only when asked (an evaluation run's call, C1784) names no person unless it is asked for.
    people = sorted({shown_who(e["who_short"]) for e in events if e["who_short"]
                     and (filter_kind(e) not in HIDDEN_UNLESS_ASKED
                          or filter_kind(e) in (wanted or ()))})
    counts = {}
    for e in events:
        counts[filter_kind(e)] = counts.get(filter_kind(e), 0) + 1
    if person:
        # The filter names a person as the line draws them, by display name; an address kept
        # from before display names carries the identity, and still finds the same rows.
        events = [e for e in events if shown_who(e["who_short"]) == shown_who(person)]
    if wanted:
        events = [e for e in events if filter_kind(e) in wanted]
    elif not ctx.get("commit"):
        # No kind chosen: every kind but those shown only when asked (an evaluation run's AI
        # calls, C1784).
        events = [e for e in events if filter_kind(e) not in HIDDEN_UNLESS_ASKED]
    if call:
        events = [e for e in events if e.get("call") == call]
    if ctx.get("commit"):
        # One commit (C1775): its own row and every row naming it as the intent it deployed,
        # the links both ways between an intent change and its deploys.
        c = ctx["commit"]
        events = [e for e in events if str(e.get("sha") or "").startswith(c)
                  or str(e.get("intent_commit") or "").startswith(c)]
    if unverified:
        events = [e for e in events if "verified" in e and e["verified"] not in ESTABLISHED]
    # Newest first; rows of one time keep their stores' order (a stable sort), as before paging.
    events.sort(key=lambda e: epoch(e["at"]), reverse=True)
    if before:
        events = after(events, before)
    return events, people, counts
