"""Is each list's repository published? HEAD against the REMOTE's own branch
(C223, the operator, 2026-09-29).

**What it answers.** Abandon's commit `7a72258` stayed on the host while
GitHub held `cf4d96d`, and nothing said so: the Git tab read "Everything is
committed", the Remote card showed the last push the hook recorded, and
Needs attention had no source for it. The hook's own record cannot answer
this, because a commit that never reached the hook leaves no record (C223),
and a record that cannot be read used to read as no remote at all (C172). So the
answer is derived from two facts nothing in NMAS writes:

- the repository's HEAD, and
- the remote's branch, asked with `git ls-remote` at read time. The
  repository's own `origin` is asked (the push hook creates it), and only
  when there is none is the URL in `remote.json` used. So an unreadable
  record still gets an answer.

States per list: `in_sync`; `ahead` (N commits not pushed, with the oldest
one's sha and commit time); `remote_ahead` (the remote holds commits this
repository lacks); `diverged`; `no_branch` (the remote has no such branch);
`not_asked` (the remote could not be asked, with the reason); and
`record_unreadable` beside any of them, when `remote.json` exists and does
not read (the push hook then refuses every push, naming the file; C172).

A list with no `remote.json` and no `origin` has no remote, and is not a
row: "history on this host only" is the configuration, drawn by the card.
"""

import os
from modules import words as W
import re
import subprocess
import time

from modules import reader_job

INTERVAL_SECONDS = 120
#: One sample on the host, 2026-09-29: `git ls-remote origin refs/heads/main`
#: over the SSH alias took 0.99 s, and a second attempt got no answer before
#: the session closed. So the bound is wider than 2.5x the sample, until there
#: are more samples; a timeout reads as `not_asked`, never as in sync.
LS_REMOTE_TIMEOUT_S = 10
#: An unpushed commit with no hold is LATE past this: the push hook sends a
#: commit within seconds (on the host, 3887670: committed 22:23:35, pushed
#: 22:23:39 on 2026-09-29), and this reader re-reads after each commit and
#: every 120 s, so five reads that still find it are not lag (the operator,
#: 2026-10-01: four hours of amber was too quiet).
UNPUSHED_DANGER_S = 5 * INTERVAL_SECONDS
#: C1076: how long a commit auto-push has not sent yet reads as being pushed, not as a commit not
#: pushed. The reader's wake on a commit runs before the push hook ends; the host's log measured
#: the push at 2, 6 and 5 s after its commit (2026-10-17), so about 2.5x the longest.
PUSHING_S = 15
LOCAL_GIT_TIMEOUT_S = 15


def _lists() -> dict:
    """name -> slug, from the lists' own map (resolving creates nothing, C51)."""
    from modules.device import _load_device_lists_config

    return dict((_load_device_lists_config().get("lists") or {}))


def _git(repo: str, *args, timeout=LOCAL_GIT_TIMEOUT_S):
    from modules.nsot.repo import run_git

    # A read takes no optional lock (`repo._git_env`, R24): `status` would otherwise take the
    # index lock to refresh its stat data, and a commit racing it fails on `index.lock`
    # (C4553: CI #2724, a heal's commit beside this reader's read after the commit before).
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    proc = run_git(repo, *args, env=env, timeout=timeout)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _record(list_dir: str):
    """(state, config) of `remote.json`: absent, unreadable or ok."""
    import json

    from modules.nsot.remote import REMOTE_FILE

    path = os.path.join(list_dir, REMOTE_FILE)
    if not os.path.exists(path):
        return "absent", None
    try:
        with open(path, encoding="utf-8") as fh:
            config = json.load(fh)
        if not isinstance(config, dict):
            raise ValueError("not a mapping")
        return "ok", config
    except (OSError, ValueError) as exc:
        return f"unreadable: {exc}", None


def judge(repo: str, list_dir: str) -> dict:
    """One list's publication state. Never raises for a git failure: it names it.

    Beside the branch: a HOLD the push hook recorded (``held``, and whether a
    person acknowledged publication since, ``acknowledged_since_hold``), and
    the tool's tags the remote lacks (``tags_not_pushed``): a branch in step
    with a baseline tag left on the host is not published (2026-10-01)."""
    out = _judge_heads(repo, list_dir)
    out["uncommitted"] = uncommitted(repo)
    _state, config = _record(list_dir)
    held = (config or {}).get("auto_push_held") or {}
    if held:
        out["held"] = held
        ack = ((config or {}).get("acknowledged_secrets") or {}).get("at") or ""
        out["acknowledged_since_hold"] = bool(ack and ack > (held.get("at") or ""))
    # C1076: a push that failed is recorded (`remote.record_push_failure`); a commit whose push
    # already failed is never "being pushed".
    failed = ((config or {}).get("last_push_failure") or {}).get("at") or ""
    if failed:
        out["push_failed_at"] = failed
    if out.get("state") in ("in_sync", "ahead"):
        from modules.nsot.archive import unpushed_tool_tags

        rc, origin, _ = _git(repo, "remote", "get-url", "origin")
        if rc == 0 and origin:
            out["tags_not_pushed"] = unpushed_tool_tags(repo, "origin",
                                                        timeout=LS_REMOTE_TIMEOUT_S)
    return out


#: History's header names this many uncommitted paths, and how many more (C637).
UNCOMMITTED_NAMED = 5


def uncommitted(repo: str) -> dict:
    """What the working tree holds that no commit does, for History's header (C3166: read
    here, so the header draws the held answer and runs no git on a request):
    ``{"count": n, "paths": [the first UNCOMMITTED_NAMED]}``, or ``{"unreadable": why}``."""
    from modules.redact import redact_text

    rc, text, err = _git(repo, "status", "--porcelain")
    if rc != 0:
        return {"unreadable": redact_text(err or f"git status exited {rc}")}
    # Parsed, never sliced: `_git` strips its output, so the first line's leading space
    # (" M golden/r1.cfg") is gone and a fixed column slice ate the path's first letter
    # ("olden/r1.cfg"; found on History's header, 7.8, 2026-10-17).
    paths = [m.group(2).split(" -> ")[-1].strip('"')
             for m in (re.match(r"^\s*(\S{1,2})\s+(.*)$", line)
                       for line in (text or "").splitlines()) if m]
    return {"count": len(paths), "paths": paths[:UNCOMMITTED_NAMED]}


def _judge_heads(repo: str, list_dir: str) -> dict:
    """The branch half of `judge`."""
    from modules.nsot.remote import remote_url

    record, config = _record(list_dir)
    out = {"record": "ok" if record == "ok" else record.split(":")[0],
           "record_detail": "" if record in ("ok", "absent") else record}
    rc, origin, _ = _git(repo, "remote", "get-url", "origin")
    target = "origin" if rc == 0 and origin else (remote_url(config) if config else "")
    if not target:
        out["state"] = "no_remote" if record == "absent" else "not_asked"
        if record != "absent":
            out["reason"] = ("remote.json cannot be read and the repository has no origin, "
                             "so there is nothing to ask")
        return out
    branch = (config or {}).get("branch") or "main"
    out.update(branch=branch,
               remote=(f"{config['owner']}/{config['repo']}" if config and config.get("owner")
                       else (origin or target)))
    rc, head, err = _git(repo, "rev-parse", "HEAD")
    if rc != 0:
        out.update(state="not_asked", reason=f"this repository has no HEAD: {err[:200]}")
        return out
    out["head"] = head
    try:
        rc, line, err = _git(repo, "ls-remote", target, f"refs/heads/{branch}",
                             timeout=LS_REMOTE_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        # C2241: no answer at all, the one case Needs attention draws as a line, never a
        # row (an optional remote); an error the remote answered with stays a row.
        out.update(state="not_asked", unanswered=True,
                   reason=f"the remote did not answer within {LS_REMOTE_TIMEOUT_S} s")
        return out
    out["asked_at"] = time.time()
    if rc != 0:
        out.update(state="not_asked", reason=f"git ls-remote failed: {err[:300]}")
        return out
    remote_sha = line.split()[0] if line.split() else ""
    out["remote_head"] = remote_sha
    if not remote_sha:
        n = _git(repo, "rev-list", "--count", "HEAD")[1]
        out.update(state="no_branch", ahead=int(n or 0))
        return out
    if remote_sha == head:
        out.update(state="in_sync", ahead=0)
        return out
    if _git(repo, "cat-file", "-e", f"{remote_sha}^{{commit}}")[0] != 0:
        out.update(state="remote_ahead", reason="the remote holds a commit this repository "
                                                "does not have; Mercury never force-pushes")
        return out
    if _git(repo, "merge-base", "--is-ancestor", remote_sha, head)[0] == 0:
        n = int(_git(repo, "rev-list", "--count", f"{remote_sha}..{head}")[1] or 0)
        oldest = _git(repo, "log", "--reverse", "--format=%H %ct %s",
                      f"{remote_sha}..{head}")[1].splitlines()
        sha, at, subject = (oldest[0].split(" ", 2) + ["", ""])[:3] if oldest else ("", "0", "")
        out.update(state="ahead", ahead=n, oldest_sha=sha, oldest_at=float(at or 0),
                   oldest_subject=subject)
        return out
    if _git(repo, "merge-base", "--is-ancestor", head, remote_sha)[0] == 0:
        out.update(state="remote_ahead", reason="the remote is ahead of this repository")
        return out
    out.update(state="diverged", reason="this repository and the remote have each moved; "
                                        "Mercury never force-pushes, so a person resolves it")
    return out


def read(lists=None) -> dict:
    """``{"lists": {network id: judge(...)}}``: each network keyed by its id (C1944, C1903's
    rule); `status_for` and Needs attention read it by either spelling."""
    from modules.config import list_data_path
    from modules.nsot import listref
    from modules.nsot.repo import has_repository

    names = _lists() if lists is None else lists
    out = {}
    for name, _slug in sorted(names.items()):
        # The network's folder by the one accessor a read uses (`config.list_data_path`,
        # which creates nothing, C51), never a second join of LISTS_DIR with the registry's
        # slug (C4552: a walk placing its network by the accessor was not found here).
        list_dir = list_data_path(name)
        repo = os.path.join(list_dir, "config_repo")
        # THE test of whether a network has a repository yet (`repo.has_repository`): a `.git`
        # file that does not open is read, and its header says git's error, not "not read".
        if not has_repository(repo):
            continue
        try:
            out[listref.network_id(name)] = judge(repo, list_dir)
        except Exception as exc:                     # noqa: BLE001
            out[listref.network_id(name)] = {
                "state": "not_asked", "reason": f"the check raised {type(exc).__name__}: {exc}"}
    return {"lists": out}


def status_for(list_name: str, cached=None) -> dict:
    """The stored answer for one list, with the read's age. {} before any read, and for a
    name no network answers to. Read by either spelling (`listref.keyed`): a value stored
    before C1944 is keyed by the display name."""
    from modules.nsot import listref

    got = reader_job.read_cached(READER.name) if cached is None else cached
    good = ((got.get("doc") or {}).get("last_good") or {})
    try:
        value = listref.keyed((good.get("value") or {}).get("lists"), list_name)
    except listref.UnknownList:
        value = None
    if value is None:
        return {}
    return {**value, "value_at": good.get("value_at"),
            "stale_after_seconds": INTERVAL_SECONDS * reader_job.STALE_AFTER_INTERVALS}


def age_words(seconds) -> str:
    s = max(0, int(seconds or 0))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    if s < 86400:
        return f"{s // 3600} h {s % 3600 // 60} min"
    return f"{s // 86400} d {s % 86400 // 3600} h"


def describe(pub: dict, now: float = None, uncommitted: int = 0) -> dict:
    """The ONE sentence about publication, and its level, for History's header
    and Needs attention (C223; today's Git tab and Remote card drew it until
    7.8). Computed here, so no screen composes its own and none decides a
    colour.

    ``{"level", "state", "clause", "detail"}``: *clause* follows "Everything
    is committed ·"; *detail* is the evidence (both heads, the read's age).

    *uncommitted* is how many paths the working tree holds that no commit does (History's
    header counts them): with any, the repository is never "in sync" (B5 of the W2 walk,
    2026-10-17: "in sync · 1 path(s) are not committed" read as both). Its commits may all
    be on the remote; what is not committed is on this host only, and the state says so."""
    d = _describe(pub, now)
    if uncommitted and d["state"] == "in_sync" and d["level"] != "danger":
        remote = (pub or {}).get("remote") or "the remote"
        return dict(d, level="warning", state="uncommitted",
                    clause=(f"its commits are on {remote}, and what is not committed is on "
                            "this host only"))
    return d


def _failed_since(failed_at: str, commit_at: float) -> bool:
    """Whether a push failure recorded at *failed_at* (``%Y-%m-%dT%H:%M:%SZ``) came at or after
    the commit made at *commit_at* (epoch seconds): its push was tried and did not go."""
    import datetime as _dt

    if not failed_at:
        return False
    try:
        at = _dt.datetime.strptime(failed_at, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=_dt.timezone.utc).timestamp()
    except ValueError:
        return True                    # unreadable: never drawn as a push in progress
    return at >= commit_at


def _describe(pub: dict, now: float = None) -> dict:
    now = time.time() if now is None else now
    if not pub:
        return {"level": "secondary", "state": "not_read", "clause":
                "not yet compared with the remote (the check runs every "
                f"{INTERVAL_SECONDS // 60} min, and after every commit)", "detail": ""}
    state, remote = pub.get("state"), pub.get("remote") or "the remote"
    asked = (f"compared {age_words(now - pub['asked_at'])} ago"
             if pub.get("asked_at") else "")
    heads = (f"HEAD {str(pub.get('head', ''))[:7]}, {remote} {pub.get('branch', '')} at "
             f"{str(pub.get('remote_head', ''))[:7] or 'nothing'}")
    unreadable = pub.get("record") == "unreadable"
    record = (" The remote record (remote.json) cannot be read, so the push hook refuses "
              f"every push until it is repaired: {pub.get('record_detail')}."
              if unreadable else "")
    if state == "no_remote":
        return {"level": "secondary", "state": state,
                "clause": "no remote: the history is on this host only", "detail": ""}
    tags = list(pub.get("tags_not_pushed") or [])
    tag_words = (f"{W.counted(len(tags), 'tag')} not on it ({', '.join(tags[:3])}"
                 + (", …" if len(tags) > 3 else "") + ")") if tags else ""
    if state == "in_sync" and tags and not unreadable:
        return {"level": "warning", "state": "tags_not_pushed",
                "clause": f"and its commits pushed to {remote}, but {tag_words}",
                "detail": "; ".join(x for x in (heads, asked) if x)}
    if state == "in_sync":
        return {"level": "danger" if unreadable else "success", "state": state,
                "clause": f"and pushed to {remote}" + record,
                "detail": "; ".join(x for x in (heads, asked) if x)}
    if state == "ahead":
        n = pub.get("ahead", 0)
        waited = now - pub["oldest_at"] if pub.get("oldest_at") else None
        age = age_words(waited) if waited is not None else "unknown age"
        head_clause = (f"{W.counted(n, 'commit')} not pushed to {remote} (oldest: "
                       f"{str(pub.get('oldest_sha', ''))[:7]}, {age})")
        detail = "; ".join(x for x in (heads, asked, f"oldest: {pub.get('oldest_subject', '')}",
                                       tag_words) if x)
        held = pub.get("held") or {}
        if held:
            # The push hook HELD it at the publication gate: nothing will send
            # it until a person decides, so it is red at once, with the gate's
            # reason and the real remedy (the operator, 2026-10-01).
            why = ("publication was acknowledged since, so Push now sends them"
                   if pub.get("acknowledged_since_hold") else
                   f"{held.get('reason') or 'what would be published grew'}; a person "
                   "acknowledges publication in History's Remote set-up…, then pushes")
            return {"level": "danger", "state": "held",
                    "clause": f"{head_clause}: auto-push is HELD, {why}" + record,
                    "detail": detail}
        if (not unreadable and waited is not None and 0 <= waited < PUSHING_S
                and not _failed_since(pub.get("push_failed_at"), pub["oldest_at"])):
            # C1076: every commit drew "1 commit(s) not pushed", a warning, for the 2 to 6 s
            # its push takes. Past PUSHING_S it reads as not pushed, as before.
            return {"level": "info", "state": "pushing",
                    "clause": (f"{W.counted(n, 'commit')} being pushed to {remote} by auto-push ("
                               f"{age}); a commit not on it {PUSHING_S} s after it was made "
                               "reads as not pushed"),
                    "detail": detail}
        late = waited is not None and waited >= UNPUSHED_DANGER_S
        return {"level": "danger" if unreadable or late else "warning", "state": state,
                "clause": head_clause + (": auto-push has not sent it, and a commit "
                                         "pushes within seconds" if late else "") + record,
                "detail": detail}
    if state == "no_branch":
        return {"level": "warning", "state": state,
                "clause": (f"none of its {W.counted(pub.get('ahead', 0), 'commit')} is on {remote}: the "
                           f"remote has no {pub.get('branch')} branch" + record),
                "detail": asked}
    if state in ("remote_ahead", "diverged"):
        return {"level": "danger", "state": state,
                "clause": f"{remote} does not match: {pub.get('reason', '')}" + record,
                "detail": "; ".join(x for x in (heads, asked) if x)}
    return {"level": "warning", "state": state or "not_asked",
            "clause": ("whether it is pushed is unknown: "
                       + (pub.get("reason") or "the remote could not be asked") + record),
            "detail": asked}


def refresh_hook(context: dict) -> dict:
    """A post-commit hook, registered after the push: re-read at once, so a
    commit or a push is reflected without waiting for the next cycle."""
    reader_job.run_once(READER, announce=reader_job.announce_via_page,
                        trigger={"kind": "after_commit"})
    return {"ok": True, "message": "publication state re-read"}


READER = reader_job.register(reader_job.Reader(
    name="remote-publication",
    what="whether each list's repository is published: HEAD against the remote's own branch",
    endpoints=("each list's config repository: HEAD and its commit log",
               "each list's remote, by `git ls-remote <origin> refs/heads/<branch>`"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("a commit left on the host matters in minutes, not seconds; one "
                    "ls-remote is about 1 s over SSH (measured on the host, 2026-09-29), and "
                    "a commit re-reads at once through the post-commit hook"),
    read=read,
    invalidates=("remote",),
    remedy="Read the reason above: it names the list and what could not be asked",
    window="the repository and the remote at the read",
))
