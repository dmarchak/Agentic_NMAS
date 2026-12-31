"""nsot/repo.py

The golden config repository service — the one write path.

Everything that promotes a golden config routes through :func:`save_golden`:
the AI tool, "Save All", auto-create, the approval queue, and the pipeline.

Design points:

* **One call is one commit**, even for a nine-device "Save All". That is a
  network-wide consistent snapshot, not nine unrelated commits.
* **Timestamps and metadata live in git**, not in the file. The file keeps one
  stable header line so existing readers do not break; ``! Saved:`` and
  ``! Source:`` are gone because they created a diff on every save even when
  nothing had changed.
* **Renames are their own commit.** A ``git mv`` mixed with content edits
  defeats git's rename detection, so a pending rename is committed alone,
  immediately before the content commit. That is what keeps
  ``git log --follow -- golden/<new>.cfg`` working across a rename.
* **Identity, not filename.** Devices resolve through ``.nsot/manifest.json``.

Concurrency: ONE lock per repository, held across processes (`RepoLock`, CONCURRENCY_AUDIT
R1), from the first working-tree write to the last tag: the app and every host CLI share it.
`stage_exactly` and `commit` refuse outside it. A stale ``index.lock`` is detected and
removed; readers take no optional lock (`GIT_OPTIONAL_LOCKS=0`). Post-commit hooks run on a
background thread and never hold the lock.
"""

import logging
from modules import words as W
import os
import re
import subprocess
import threading
import time

from modules.config_read import UnreliableRead
from modules.nsot import manifest as _manifest
from modules.nsot import normalize as _normalize
from modules import filestore

log = logging.getLogger(__name__)

GIT_TIMEOUT = 30
STALE_LOCK_SECONDS = 120


#: `Source:` names the workflow and is free text by design (CLAUDE.md), so
#: any lowercase slug is recorded AS GIVEN. It used to be a list, and anything
#: outside it was silently rewritten to "manual": `golden_state` until
#: 2026-09-27, and every credential rotation (`rotation`) until the same day,
#: so all eleven rotation commits on the host name the wrong workflow. A
#: coercion is a record answering a different question from the one asked.
SOURCE_SLUG = re.compile(r"[a-z][a-z0-9_]*\Z")


class GoldenItem:
    """One device's golden config in a save."""

    def __init__(self, hostname: str, config_text: str, mgmt_ip: str = "",
                 netbox_id=None, device_uid: str = "", platform: str = ""):
        self.hostname = hostname
        self.config_text = config_text
        self.mgmt_ip = mgmt_ip
        self.netbox_id = netbox_id
        self.device_uid = device_uid
        self.platform = platform

    @property
    def identity(self) -> str:
        return _manifest.identity_for(self.netbox_id, self.device_uid)


#: A wait for the repository lock longer than this is logged naming the holder: a commit
#: takes well under a second here, and a Save All's whole save a few seconds.
REPO_LOCK_WAIT_LOG_SECONDS = 5.0


class RepoLock:
    """The ONE lock on a list's repository, held ACROSS PROCESSES (CONCURRENCY_AUDIT R1).

    It was a `threading.Lock` per repository, so a host CLI (`nmas-retire`, the rotation,
    `nmas-golden-state`, the repair scripts) committing at the same moment as the app was
    serialised by nothing: another writer's staged file could ride into this commit under
    this person's `Actor:` (C175's defect, recreated), or `stage_exactly` refused naming the
    other person's in-flight file. Now a `filestore.PathLock` on ``<repo>.lock`` (beside the
    repository, never inside it, so `git init` still sees no `.git`): an RLock in the process
    and a `flock` across processes, re-entrant per thread, released by the kernel when its
    holder dies. The holder (process, thread, since) is recorded beside it, and a wait
    longer than `REPO_LOCK_WAIT_LOG_SECONDS` is logged naming who held it.
    """

    def __init__(self, repo: str):
        from modules.filestore import PathLock
        self.repo = os.path.abspath(repo)
        self._lock = PathLock(self.repo)

    @property
    def holder_path(self) -> str:
        return self.repo + ".lock.holder"

    def held(self) -> bool:
        """Whether THIS thread holds it."""
        return self._lock.depth() > 0

    def _holder(self) -> str:
        try:
            with open(self.holder_path, encoding="utf-8") as fh:
                return fh.read().strip()
        except OSError:
            return ""

    def __enter__(self):
        first = not self.held()
        if first:
            # C1092: the lock file sits beside the repository, in the network's folder, and
            # taking it made a DELETED network's folder again; its every writer is refused here.
            from modules import network_admin, network_store
            folder = os.path.dirname(self.repo)
            if network_admin.folder_deleted(folder):
                raise network_store.NetworkDeleted(
                    f"the network whose folder was {os.path.basename(folder)!r} was deleted, so "
                    "its repository is not locked or written: its folder is not made again "
                    "(its data is under lists_removed/)")
        before = self._holder() if first else ""
        started = time.monotonic()
        self._lock.__enter__()
        if first:
            waited = time.monotonic() - started
            if waited > REPO_LOCK_WAIT_LOG_SECONDS:
                log.warning("repo: waited %.1f s for the repository lock on %s, held by %s",
                            waited, self.repo, before or "a holder that recorded nothing")
            try:
                from modules.config import open_secure
                with open_secure(self.holder_path, "w", encoding="utf-8") as fh:
                    fh.write(f"pid {os.getpid()} thread {threading.current_thread().name} "
                             f"since {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")
            except OSError as exc:
                log.warning("repo: the lock's holder could not be recorded: %s", exc)
        return self

    def __exit__(self, *exc):
        if self._lock.depth() == 1:
            try:
                os.remove(self.holder_path)
            except OSError:
                pass
        return self._lock.__exit__(*exc)


def repo_lock(repo: str) -> RepoLock:
    """The repository's lock: hold it from the first working-tree write to the last tag."""
    return RepoLock(repo)


class LockNotHeld(RuntimeError):
    """A stage or commit outside the repository lock (CONCURRENCY_AUDIT R1)."""


def _require_lock(repo: str, what: str) -> None:
    if not RepoLock(repo).held():
        raise LockNotHeld(f"{what} outside the repository lock: stage and commit under "
                          "`with repo_lock(repo):`, or another process's commit can carry "
                          "this one's files, or this one theirs")


# ---------------------------------------------------------------------------
# git plumbing
# ---------------------------------------------------------------------------

def _clear_stale_lock(repo: str) -> None:
    """Remove an abandoned ``.git/index.lock``.

    Multiple writers — UI routes, the approval queue, the background agent —
    used to be able to leave one behind after a crash, wedging every later
    commit.
    """
    lock_path = os.path.join(repo, ".git", "index.lock")
    if not os.path.exists(lock_path):
        return
    try:
        age = time.time() - os.path.getmtime(lock_path)
    except OSError:
        return
    if age > STALE_LOCK_SECONDS:
        try:
            os.remove(lock_path)
            log.warning("repo: removed stale index.lock (%.0fs old) in %s", age, repo)
        except OSError as exc:
            log.error("repo: could not remove stale index.lock: %s", exc)


def _git_env() -> dict:
    """Commit identity from settings. Secrets never go on the command line."""
    from modules.settings_schema import get_setting
    env = os.environ.copy()
    name = get_setting("nsot_git_author_name", "NMAS") or "NMAS"
    email = get_setting("nsot_git_author_email", "nmas@localhost") or "nmas@localhost"
    env.update({
        "GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email,
        "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email,
        "GIT_TERMINAL_PROMPT": "0",
        # A read (status, diff) never takes the index lock to refresh stat data, so a
        # reader cannot make a writer in another process fail on `index.lock` (R24).
        "GIT_OPTIONAL_LOCKS": "0",
    })
    return env


#: Ignore rules every NSoT repo must carry, whenever it was created.
GITIGNORE_RULES = ("*.swp", "*.tmp", ".nsot/migration-backup/",
                   ".nsot/staging/", ".nsot/migrated.json",
                   ".nsot/rolled_back.json", ".nsot/retry_log.json")


def ensure_repo_hygiene(repo: str) -> None:
    """Bring an existing repo up to date with rules added after it was created.

    ``_ensure_gitignore()`` appends what is missing — but it only ever ran from
    ``init_repo()``, and ``init_repo()`` only ever ran on a write path. A repo
    created before a rule existed therefore never received it, which is the
    same failure one level up: *a rule that never reaches the artifacts that
    already existed*. The live lab repo proved it — created with a two-line
    ``.gitignore``, it committed nine migration backups and then showed the
    marker as untracked.

    Hooking :func:`git` instead means every repo this process touches, read or
    write, is brought up to date on first use. Deliberately not memoised: the
    cost is one small file read against a subprocess spawn, and a memo would
    mean a ``.gitignore`` edited *after* first touch stayed stale for the life
    of the process — reintroducing the bug in a smaller window.
    """
    if not has_repository(repo):
        return                                 # not a repo yet; init_repo will
    _ensure_gitignore(repo, list(GITIGNORE_RULES))


def with_actor_verification(message: str) -> str:
    """Add ``Actor-Verified:`` to a commit message that names an ``Actor:``.

    Every NSoT commit goes through :func:`git`, so the trailer is added HERE,
    once, rather than at each of the places a message is built: a writer that
    forgets it is the population-by-proxy failure all over again (D10, P.3
    step 10). A message that already says, or names no actor, is unchanged.
    """
    import re as _re
    m = _re.search(r"^Actor: (.+)$", message or "", _re.M)
    if not m or "\nActor-Verified:" in message:
        return message
    from modules.identity import actor_verification
    line = f"Actor-Verified: {actor_verification(m.group(1).strip())}"
    return message + (line + "\n" if message.endswith("\n") else "\n" + line)


#: The variables git itself names as local to ONE repository (`git rev-parse --local-env-vars`,
#: git 2.53, measured 2026-10-16). Inherited from a caller (a git hook sets GIT_DIR and
#: GIT_INDEX_FILE for ITS repository), any of them would point a list's git at another one.
REPO_LOCAL_ENV = ("GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_CONFIG_PARAMETERS",
                  "GIT_CONFIG_COUNT", "GIT_OBJECT_DIRECTORY", "GIT_DIR", "GIT_WORK_TREE",
                  "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE",
                  "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_PREFIX",
                  "GIT_SHALLOW_FILE", "GIT_COMMON_DIR")


def pinned_env(repo: str, env=None) -> dict:
    """*env* (or this process's) with git pinned to *repo* (C931): the repository-local
    variables removed, and ``GIT_CEILING_DIRECTORIES`` set to *repo*'s parent, so git looks
    for a repository in *repo* itself and never climbs above it.

    Without it, a list folder with no ``.git`` was a folder inside whatever repository holds
    it: on the host, ``data/`` sits inside the application's checkout, so a status read the
    APPLICATION's state (clean: ``data/`` is ignored there) and a commit or a tag landed in
    the application's repository (measured with a planted parent repository, 2026-10-16)."""
    out = dict(os.environ if env is None else env)
    for name in REPO_LOCAL_ENV:
        out.pop(name, None)
    out["GIT_CEILING_DIRECTORIES"] = os.path.dirname(os.path.realpath(repo))
    return out


def has_repository(repo: str) -> bool:
    """Whether *repo* is a repository yet: its folder holds a ``.git`` (a folder, or the file
    a worktree has). THE test a reader uses to say "no repository yet: the network's first
    commit makes it" (C945, C957), and `run_git`'s when it names a failure: decided by the
    folder, never by git's words, which differ between versions (CI #853). Every product
    module asks it here, never inline (C968); an empty *repo* is no repository, never the
    process's own working folder."""
    return bool(repo) and os.path.exists(os.path.join(repo, ".git"))


#: What a git call on a network that names no repository answers.
NO_REPOSITORY = "no repository was named, so git was not run"


def run_git(repo: str, *args, env=None, timeout=GIT_TIMEOUT, text=True, input=None):
    """THE git subprocess on a list's repository: ``git -C <repo> <args>`` pinned to *repo*
    (`pinned_env`), returning the `subprocess.CompletedProcess`. Every git call on a list's
    repository comes through here (`tests/test_git_is_pinned_to_its_repository.py`, an AST
    scan with a floor); *env* is the caller's own environment before pinning.

    Raises what `subprocess.run` raises (`FileNotFoundError`, `TimeoutExpired`). A failure in
    a folder with no ``.git`` names the folder: git's own words say only "not a git
    repository".

    An empty *repo* is refused (C4587): to git, and to every path joined to it, it is the
    folder this process runs in, which on the host is the application's own checkout."""
    if not repo:
        said = NO_REPOSITORY
        return subprocess.CompletedProcess(list(args), 128, "" if text else b"",
                                           said if text else said.encode())
    proc = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=text,
                          input=input, timeout=timeout, env=pinned_env(repo, env))
    if proc.returncode != 0 and not has_repository(repo):
        said = f"{repo} is not a git repository (it has no .git): "
        proc.stderr = (said if text else said.encode()) + (proc.stderr or ("" if text else b""))
    return proc


def head(repo: str) -> str:
    """*repo*'s HEAD commit, one `git rev-parse`; "" when it has none or git cannot say, and
    a reader holding what it derived from committed history then holds nothing (C4643)."""
    try:
        proc = run_git(repo, "rev-parse", "--verify", "-q", "HEAD", timeout=10)
    except Exception:                                  # noqa: BLE001 (then read, never held)
        return ""
    out = (proc.stdout or "").strip()
    return out if proc.returncode == 0 else ""


def git(repo: str, *args) -> tuple:
    """Run a git command in *repo*. Returns ``(rc, stdout, stderr)``."""
    if "commit" in args and "-m" in args:
        i = args.index("-m")
        if i + 1 < len(args):
            args = args[:i + 1] + (with_actor_verification(args[i + 1]),) + args[i + 2:]
    if not repo:
        return 128, "", NO_REPOSITORY
    _clear_stale_lock(repo)
    ensure_repo_hygiene(repo)
    try:
        proc = run_git(repo, *args, env=_git_env())
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return 127, "", "git is not installed or not on PATH"
    except subprocess.TimeoutExpired:
        return 124, "", f"git {args[0] if args else ''} timed out after {GIT_TIMEOUT}s"


def git_raw(repo: str, *args) -> tuple:
    """:func:`git` without the ``.strip()``. For file CONTENT, not for display.

    ``git()`` trims stdout, which is right for a sha or a status line and wrong
    for a file read back out of history: it silently drops the trailing
    newline. Restore commits the ref's ``host_vars`` **verbatim**, so a stripped
    read would re-commit a one-byte change and label it "restore". Same shape
    as the porcelain-offset bug — a helper that tidies for display, used where
    exactness is the requirement.
    """
    if not repo:
        return 128, "", NO_REPOSITORY
    _clear_stale_lock(repo)
    ensure_repo_hygiene(repo)
    try:
        proc = run_git(repo, *args, env=_git_env())
        return proc.returncode, proc.stdout, proc.stderr.strip()
    except FileNotFoundError:
        return 127, "", "git is not installed or not on PATH"
    except subprocess.TimeoutExpired:
        return 124, "", f"git {args[0] if args else ''} timed out after {GIT_TIMEOUT}s"


# ---------------------------------------------------------------------------
# Staging: exactly the files a commit wrote (register C175)
# ---------------------------------------------------------------------------

#: The trees a commit may never stage whole. C104 made every READER take what
#: is committed; the WRITERS still ran `git add -A host_vars` (or `golden`,
#: `templates`, `.nsot`), so another device's uncommitted hand edit was
#: committed under an unrelated commit's subject, `Actor:` and `Source:`, and
#: the deploy then read it as committed intent and SENT it. The same defect
#: from the other end. Measured on the host 2026-09-28: 102 commits and none
#: carried a file for a device it did not name (latent), while four hand
#: commits of intent on 09-24 show the trigger, a hand edit, is practice.
#: The migration is the one declared exception (a one-shot first commit).
WHOLE_TREES = ("golden", "host_vars", "templates", ".nsot", "intended", "infra")

#: The manifest: the one tracked file under ``.nsot`` (measured on the host).
MANIFEST_REL = ".nsot/manifest.json"


class StagesMoreThanItWrote(ValueError):
    """A commit asked to stage a directory, or the index already holds a path
    outside the commit's scope that ``git commit`` would carry with it."""


def _rel(path: str) -> str:
    return path.replace(os.sep, "/").strip("/")


def stage_exactly(repo: str, paths: list) -> list:
    """Stage exactly *paths* (repo-relative FILES), and return them.

    Refuses a directory, and refuses when the index already holds a path
    outside *paths*: `git commit` takes the whole index, so a path somebody
    staged by hand would ride along just as an unstaged edit did under
    `add -A <dir>`. On a refusal nothing this call staged stays staged. A
    path that is on disk nowhere and not tracked has nothing to stage and is
    skipped (a file this commit deletes is still staged as a deletion).

    Refused outside the repository lock: the index check and the commit that follows
    must be one step, or another process stages between them (R1)."""
    _require_lock(repo, "staging")
    wanted = [_rel(p) for p in paths if p]
    for p in wanted:
        if p in WHOLE_TREES or os.path.isdir(os.path.join(repo, p)):
            raise StagesMoreThanItWrote(
                f"{p} is a directory: a commit stages the files it wrote, never a "
                f"tree, or another device's uncommitted edit rides along")
    _rc, before, _err = git(repo, "diff", "--cached", "--name-only")
    outside = sorted(set(l for l in (before or "").splitlines() if l.strip()) - set(wanted))
    if outside:
        raise StagesMoreThanItWrote(
            "the index already holds " + ", ".join(outside) + ", which this commit "
            "would carry under its own name; unstage it (git reset -- <path>) or "
            "commit it on its own. Nothing was committed")
    for p in wanted:
        if (not os.path.exists(os.path.join(repo, p))
                and git(repo, "ls-files", "--error-unmatch", "--", p)[0] != 0):
            continue    # nothing to stage, or its deletion is staged already (git rm)
        rc, _out, err = git(repo, "add", "-A", "--", p)
        if rc != 0:
            unstage(repo, wanted)
            raise StagesMoreThanItWrote(f"could not stage {p}: {err}")
    return wanted


def _staged_among(repo: str, paths: list) -> list:
    """Which of *paths* the index holds now: the commit names exactly these, so it can
    never carry a file it did not stage, even one staged by something that bypassed the
    repository lock, such as a person's `git add` on the host (CONCURRENCY_AUDIT R1, 3)."""
    _rc, out, _err = git(repo, "diff", "--cached", "--name-only")
    staged = set(l for l in (out or "").splitlines() if l.strip())
    return [p for p in (_rel(x) for x in paths) if p in staged]


def unstage(repo: str, paths: list) -> None:
    """Unstage exactly *paths*: never a blanket reset of a tree."""
    if paths:
        git(repo, "reset", "-q", "--", *[_rel(p) for p in paths])


def init_repo(repo: str, actor: str = "") -> bool:
    """Create the repo and its NSoT layout. Idempotent. Under the repository lock (it
    commits; re-entrant, so a caller already holding it holds it still).

    The first commit names who made the repository (B2, W2 2026-10-16: a network created on
    v2 had a first commit reading "nobody recorded"): *actor* when the caller knows it (Create
    passes the person it verified), else `identity.recorded_actor`: the request's verified
    person, or Mercury naming what it was doing."""
    filestore.make_dirs(repo)
    with repo_lock(repo):
        return _init_repo_locked(repo, actor)


#: The first commit's subject; its trailers name who and what (`init_repo`).
INIT_SUBJECT = "Initialize NSoT configuration repository"


def _init_repo_locked(repo: str, actor: str = "") -> bool:
    if not has_repository(repo):
        rc, _, _ = git(repo, "init", "-b", "main")
        if rc != 0:
            rc, _, err = git(repo, "init")
            if rc != 0:
                log.error("repo: git init failed in %s: %s", repo, err)

    for sub in ("golden", "host_vars", "intended", ".nsot", "infra"):
        filestore.make_dirs(os.path.join(repo, sub))

    # Windows development, Linux deployment: normalise line endings in the repo.
    attributes = os.path.join(repo, ".gitattributes")
    if not os.path.exists(attributes):
        with open(attributes, "w", encoding="utf-8") as fh:
            fh.write("*.cfg text eol=lf\n*.j2 text eol=lf\n"
                     "*.yml text eol=lf\n*.yaml text eol=lf\n*.json text eol=lf\n")

    _ensure_gitignore(repo, list(GITIGNORE_RULES))

    rc, out, _ = git(repo, "rev-parse", "--verify", "HEAD")
    if rc != 0:
        git(repo, "add", ".gitattributes", ".gitignore")
        from modules import identity
        who = (actor or "").strip() or identity.recorded_actor("repository init")
        # Not published here: init_repo runs only on a write path, whose own
        # commit follows and pushes the branch, carrying this one with it.
        commit(repo, f"{INIT_SUBJECT}\n\nActor: {who}\nSource: init\n", allow_empty=True,
               publish_now=False)
        return True

    # A hygiene top-up wrote to .gitignore but nothing committed it, so the
    # tree stayed dirty forever and "no change left uncommitted" could never
    # be true again. Its own commit, so it is never mistaken for config.
    rc, dirty, _ = git(repo, "status", "--porcelain", "--", ".gitignore")
    if rc == 0 and dirty.strip():
        git(repo, "add", ".gitignore")
        # Carried by the calling write path's own commit (see above).
        rc, _, err = commit(repo, "repo: update .gitignore\n\nSource: hygiene\n",
                            publish_now=False)
        if rc == 0:
            log.info("repo: committed a .gitignore top-up in %s", repo)
        else:
            log.debug("repo: could not commit .gitignore: %s", err)
    return True


def _ensure_gitignore(repo: str, lines: list) -> None:
    """Make sure every line in *lines* is present, appending what is missing.

    Writing the file only when absent left every repo created before a new
    ignore rule existed without it — silently, since nothing reads the file
    back. Append-if-missing is idempotent and upgrades existing repos.
    """
    path = os.path.join(repo, ".gitignore")
    existing = []
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                existing = [ln.strip() for ln in fh]
        except OSError:
            return
    missing = [ln for ln in lines if ln not in existing]
    if not missing:
        return
    try:
        with open(path, "a", encoding="utf-8", newline="\n") as fh:
            if existing and existing[-1] != "":
                fh.write("\n")
            fh.write("\n".join(missing) + "\n")
    except OSError as exc:
        log.debug("repo: could not update .gitignore in %s: %s", repo, exc)


# ---------------------------------------------------------------------------
# File content
# ---------------------------------------------------------------------------

def golden_body(hostname: str, mgmt_ip: str, config_text: str) -> str:
    """Render a golden file.

    One stable header line, so existing readers keep working. ``! Saved:`` and
    ``! Source:`` are deliberately absent: they changed on every save and made
    every commit look like a modification even when the config was identical.
    Those facts live in the commit instead.
    """
    body = "\n".join(_normalize.strip_for_repo(config_text)).strip()
    return f"! Golden config — {hostname} ({mgmt_ip})\n{body}\n"


def _content_changed(repo: str, rel: str, new_content: str) -> bool:
    """Whether *new_content* differs from what is COMMITTED at *rel* (CONCURRENCY_AUDIT
    R25). It compared the working file, so a hand edit or another writer's uncommitted
    file equal to this capture read as "unchanged" and nothing was committed, while HEAD
    still held the old golden: the save reported a record it never made."""
    rc, out, _err = git_raw(repo, "show", f"HEAD:{rel}")
    return rc != 0 or out != new_content


# ---------------------------------------------------------------------------
# Renames (amendment 1)
# ---------------------------------------------------------------------------

def apply_pending_renames(repo: str, actor: str = "nmas") -> dict:
    """Commit any renames the inventory refresh recorded.

    Each rename is its own commit containing only the ``git mv``. Mixing a
    rename with content edits defeats git's rename detection and breaks
    ``git log --follow``.
    """
    pending = _manifest.pending_renames(repo)
    if not pending:
        return {"ok": True, "renamed": []}

    renamed = []
    with repo_lock(repo):
        init_repo(repo)
        for item in pending:
            identity = item["identity"]
            old_name, new_name = item["from"], item["to"]
            old_rel = f"golden/{_safe_name(old_name)}.cfg"
            new_rel = f"golden/{_safe_name(new_name)}.cfg"
            old_abs = os.path.join(repo, old_rel)

            if not os.path.exists(old_abs):
                # Nothing committed for this device yet; just record the name.
                _manifest.clear_pending_rename(repo, identity, new_name, new_rel)
                continue

            rc, _, err = git(repo, "mv", "-f", old_rel, new_rel)
            if rc != 0:
                log.error("repo: git mv %s -> %s failed: %s", old_rel, new_rel, err)
                continue

            message = (
                f"rename: {old_name} → {new_name}\n\n"
                f"Device-Id: {identity}\n"
                f"Device-Name: {new_name}\n"
                f"Previous-Name: {old_name}\n"
                f"Source: rename\n"
                f"Actor: {actor}\n"
            )
            # Update the manifest BEFORE staging, and stage .nsot with it.
            # Clearing the rename afterwards left the manifest out of the
            # rename commit entirely: a clone or bundle restore at that commit
            # got a manifest still naming the old file, so every lookup fell
            # through to the deprecated legacy header scan. The move has
            # already happened on disk, so the manifest is correct either way —
            # what matters is that the commit carries it.
            manifest_before = _read_bytes(_manifest.manifest_path(repo))
            _manifest.clear_pending_rename(repo, identity, new_name, new_rel)
            own = [old_rel, new_rel, MANIFEST_REL]
            try:
                stage_exactly(repo, own)
                rc, _, err = commit(repo, message, source="rename", actor=actor)
            except StagesMoreThanItWrote as exc:
                rc, err = 1, str(exc)
            if rc != 0:
                # Put the move and the manifest back, so the rename stays
                # PENDING and is retried alone. Left staged, the next golden
                # save's `add golden .nsot` swept it into a content commit,
                # which is exactly what "a rename is committed alone" forbids.
                log.error("repo: rename commit failed, undone: %s", err)
                unstage(repo, own)
                try:
                    os.replace(os.path.join(repo, new_rel), old_abs)
                except OSError as exc:
                    log.error("repo: could not move %s back: %s", new_rel, exc)
                _write_bytes(_manifest.manifest_path(repo), manifest_before)
                continue

            renamed.append({"identity": identity, "from": old_name, "to": new_name})
            log.info("repo: renamed %s → %s (history preserved via git mv)",
                     old_name, new_name)

    return {"ok": True, "renamed": renamed}


def _safe_name(hostname: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in (hostname or ""))


# ---------------------------------------------------------------------------
# The one write path
# ---------------------------------------------------------------------------

class IdentityRequired(ValueError):
    """A save reached the repo with no identity for a device the manifest knows."""


POST_DEPLOY_STAGING_REL = os.path.join(".nsot", "staging", "post_deploy")


def stage_post_deploy(repo: str, hostname: str, config_text: str) -> str:
    """Park a post-deploy capture where a crashed batch can recover it.

    Between stage 8.5 and the batch's single commit, a captured config exists
    on the device and in this process and nowhere else. A crash in that window
    loses the record of what was actually deployed — and the device cannot be
    re-read later to reconstruct it, because by then it may have changed again.

    Gitignored (``.nsot/staging/``): this is a crash file, not history. The
    history is the commit that follows.
    """
    directory = os.path.join(repo, POST_DEPLOY_STAGING_REL)
    filestore.make_dirs(directory)
    path = os.path.join(directory, f"{_safe_name(hostname)}.cfg")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(config_text)
    return path


def staged_post_deploy(repo: str) -> dict:
    """``{hostname: config}`` for captures a batch has not yet committed."""
    directory = os.path.join(repo, POST_DEPLOY_STAGING_REL)
    if not os.path.isdir(directory):
        return {}
    out = {}
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".cfg"):
            continue
        with open(os.path.join(directory, name), encoding="utf-8") as fh:
            out[name[:-4]] = fh.read()
    return out


def clear_post_deploy_staging(repo: str, hostnames: list = None) -> None:
    """Drop captures once they are committed."""
    directory = os.path.join(repo, POST_DEPLOY_STAGING_REL)
    if not os.path.isdir(directory):
        return
    for name in list(os.listdir(directory)):
        if not name.endswith(".cfg"):
            continue
        if hostnames is not None and name[:-4] not in {
                _safe_name(h) for h in hostnames}:
            continue
        try:
            os.remove(os.path.join(directory, name))
        except OSError:
            pass


def resolve_identity(repo: str, item, devices: dict = None):
    """The identity this device **already has**, or ``None``. *devices* is the manifest's,
    already read (`manifest.load`): a caller resolving many devices reads it once (C1285,
    Save's plan); the name lookup keeps its own index of the file.

    This function cannot create an identity. That is the point, and it is a
    stronger guarantee than checking carefully inside one that can.

    The first version took an ``allow_new`` flag and minted when it was set.
    That put creation on a code path whose job is resolution, and the failure
    followed directly: an item arriving with a well-formed ``uid:`` that the
    manifest had never seen was *trusted outright*, because a supplied identity
    looked like a resolved one. ``devices.csv`` and the manifest turned out to
    hold different uid sets — migration minted into both independently — so six
    of nine devices carried a CSV uid naming nothing, and every deploy created
    a second manifest entry for a device that already had one.

    **A wrong identity is indistinguishable from a new device**, so a resolver
    that can create cannot tell them apart. Creation is
    :func:`adopt_identity`, named for what it does, called only by a caller
    that has decided this really is a new device.
    """
    if item.identity:
        # Supplied — but only if the manifest actually knows it. A uid that
        # names nothing is not evidence of anything.
        if _manifest.find_by_identity(repo, item.identity, devices) is not None:
            return item.identity
        if item.identity.startswith("nb:"):
            # A device onboarded before its network moved to NetBox keeps its uid (C1895).
            known, _entry = _manifest.find_by_netbox_id(repo, item.identity[3:], devices)
            if known:
                return known
        log.warning("repo: %s supplied identity %s, which the manifest does "
                    "not hold — resolving by address instead",
                    item.hostname, item.identity)

    identity, _entry = _manifest.find_by_ip(repo, item.mgmt_ip, devices)
    if not identity:
        identity, _entry = _manifest.find_by_name(repo, item.hostname)
    return identity or None


def adopt_identity(netbox_id=None, device_uid: str = "", *, hostname: str,
                   mgmt_ip: str) -> str:
    """Mint an identity for a device the manifest has never seen: from its NetBox id or its
    device uid when it has one (`manifest.identity_for`), else a new uid, logged with the
    device's name and address. It takes only what it reads (the operator, 2026-10-24: no
    repository it never opened, no stand-in item).

    The only place a device identity is created outside migration. Separate
    from :func:`resolve_identity` so that "I am looking this up" and "I am
    onboarding something new" cannot be the same call with a different
    argument.

    **That separation was a convention, not a rule, until the default moved.**
    ``save_golden``'s ``allow_new`` defaulted to ``True``, so four of its seven
    call sites could mint without anybody deciding they should: Save All, a
    pipeline path, ``config_git``, and a path reachable from the AI assistant.
    A device that appeared in the inventory got an identity as a side effect of
    the next routine capture, and the caller that was least entitled to create
    one — the assistant — was among those that could.

    The default is now ``False``. Exactly two callers pass ``True``: the
    onboarding wizard and the Add Device form, both of which exist to onboard.
    Everything else resolves or refuses.

        A rule enforced by a parameter whose default breaks it is a
        convention. The default is the behaviour.
    """
    identity = _manifest.identity_for(netbox_id, device_uid) or _manifest.new_device_uid()
    log.info("repo: adopting %s (%s) as %s", hostname, mgmt_ip or "no ip", identity)
    return identity


#: Structural section kinds counted before a golden is overwritten. Each is a
#: top-level construct whose disappearance means the capture is not the same
#: device — not a config change, a different KIND of document.
SECTION_KINDS = {
    "interface": re.compile(r"^interface \S", re.M),
    "routing": re.compile(r"^router \S", re.M),
    "vrf": re.compile(r"^(?:vrf definition|ip vrf) \S", re.M),
    "line": re.compile(r"^line \S", re.M),
    "acl": re.compile(r"^ip access-list \S", re.M),
}


def section_counts(text: str) -> dict:
    """How many of each structural kind a config holds."""
    return {kind: len(rx.findall(text or "")) for kind, rx in SECTION_KINDS.items()}


def lost_sections(previous: str, incoming: str) -> dict:
    """Kinds the incoming config has FEWER of than the one it replaces.

    Returns ``{kind: (before, after)}``, empty when nothing was lost.
    """
    before, after = section_counts(previous), section_counts(incoming)
    return {kind: (before[kind], after[kind])
            for kind in SECTION_KINDS
            if after[kind] < before[kind]}


class GoldenWouldLoseSections(Exception):
    """A save that would drop structural sections from a device's record."""

    def __init__(self, message: str, lost: dict = None):
        super().__init__(message)
        self.lost = dict(lost or {})


def _guard_content(abs_path: str, hostname: str, incoming: str,
                   acknowledge, explained: bool = False) -> str:
    """Refuse a save that silently shrinks a device's configuration.

    The chokepoint, not the caller. The credential rotation replaced r1's and
    r2's goldens with a two-line fragment — the output of
    ``show running-config | include ^username``, stored by mistake as a whole
    configuration — and every existing guard passed it, because all of them
    are about identity, emptiness, encoding and commit shape. None of them
    asked whether the content is plausibly the same device.

    Putting the check in ``save_golden`` means the next caller to make that
    mistake is refused without having to know the mistake exists. A guard that
    lives in one caller protects one caller.

    The comparison is against the PREVIOUS golden for this device, in the same
    spirit as the lab sync's truncation guard: counts of interfaces, routing
    processes, VRFs, lines and ACLs must not go DOWN. A genuine structural
    change — decommissioning interfaces, removing a routing process — is a
    real thing that must remain possible, so it is allowed with
    ``acknowledge_structural_change=True``. Explicit, recorded in the call,
    and impossible to reach by accident.

    **A shrink committed intent explains is accepted** (C310, 2026-10-01: the
    vty standardisation took r1's `line` sections from 5 to 3, and the guard
    refused the deploy's own capture and then Save All for all nine). When
    the incoming capture IS what committed intent renders (*explained*), the
    smaller structure is the change the tool made, not a filtered read.
    *acknowledge* is a person's reason (text) or the older ``True``. Returns
    the words a commit records for an accepted shrink, ``""`` when nothing
    shrank.
    """
    previous = None
    if os.path.exists(abs_path):
        with open(abs_path, encoding="utf-8") as fh:
            previous = fh.read()
    # FIRST, and never acknowledgeable: is this one configuration of this
    # device at all (the operator, 2026-10-01: r2's capture was two configs
    # stitched by a retried read, and only the intent comparison noticed).
    # Every path that records a golden comes through here, so a reader that
    # skipped its own check is refused anyway.
    from modules import config_read
    config_read.check(incoming, hostname, previous, strict=False)
    if previous is None:
        return ""

    lost = lost_sections(previous, incoming)
    if not lost:
        return ""
    detail = ", ".join(f"{kind} {before}->{after}"
                       for kind, (before, after) in sorted(lost.items()))
    if explained:
        return f"{detail}, which is what committed intent renders"
    if isinstance(acknowledge, str) and acknowledge.strip():
        return f"{detail}, acknowledged: {acknowledge.strip()}"
    if acknowledge is True:
        return f"{detail}, acknowledged by the caller"
    raise GoldenWouldLoseSections(
        f"{hostname}: the capture has fewer structural sections than the golden it would "
        f"replace ({detail}), and committed intent does not explain it. A filtered or "
        f"truncated read looks like this. If the device really did change structurally, "
        f"acknowledge it with a reason on the capture's preview.", lost)


#: The workflows that repair the devices they name and never judge the network: a heal's
#: golden commit (`routes.deploy.HEAL_SOURCE`).
REPAIRS = ("heal_to_intent",)

#: A SAFETY RECORD among a denial's reasons: a program that cut Mercury's path to a device,
#: or one whose cut could not be computed (C2270). Both sentences
#: `routes.deploy._reach_cut` writes hold these words.
_SAFETY_REASON = re.compile(r"cut Mercury's path to ")


def safety_record(reason: str) -> bool:
    """Is *reason* (one reason, or a `Baseline: denied:` trailer's whole text) a safety
    record, or does it carry one? The operator, 2026-11-12 (C3167): "safety records are never
    skipped." Neither the save, for a heal's commit, nor a reader of one already written
    leaves one out."""
    return bool(_SAFETY_REASON.search(str(reason or "")))


def decides_for_network(source: str) -> bool:
    """Does a commit made by workflow *source* make a decision about the NETWORK's baseline?
    The one rule, asked by the save that writes the decision (`save_golden`), by the batch
    that words its result (`routes.deploy._commit_batch_golden`) and, for the records written
    before it, by the readers (`network_decision`).

    The operator, 2026-11-12 (C3165): "a) A heal's (or any one-device) commit makes no network
    baseline decision." The first live Auto heal re-applied one device's applet, and its
    commit recorded "Baseline: denied: not every inventory device was captured (1 of an
    unstated number)", which Needs attention drew as the network's last baseline not earned.
    And his decision on what that covers, the same day (C3167): "only heals exempt. Keep
    C1454 (2) and C2270 for a person's one-device deploy. A heal makes no network baseline
    decision (no earned baseline and no coverage denial), but a management-path cut by a heal
    still records its C2270 denial: safety records are never skipped."

    So: a heal's commit (`REPAIRS`) earns nothing and is denied nothing for coverage, a
    departure or a hold, and records only a safety record (`safety_record`) its caller
    passes. Every other commit decides as it always did, a person's one-device deploy
    included: judged with the devices outside it by their record, earned or denied."""
    return source not in REPAIRS


def no_decision_words(measured_count: int, inventory_size: int = 0) -> str:
    """Why a heal's commit made no baseline decision, for the result that would otherwise
    say "no baseline": the devices in the commit and the inventory's size, both named."""
    of = (f"{measured_count} of {inventory_size} inventory devices" if inventory_size > 0
          else f"{W.counted(measured_count, 'device')}; the inventory's size was not read")
    return ("a heal's commit makes no decision about the network's baseline: it repairs the "
            f"devices it names ({of}); Save All captures every device and takes one")


def _baseline_asked(baseline, source: str, changed_count: int, caller_reasons=None) -> bool:
    """Did the save's CALLER ask for a baseline decision, whatever `decides_for_network` then
    says of the commit? A batch (a deploy, a restore, a heal) passes ``baseline`` True, or
    False with its reasons; a capture of one device passes False with none, and asks nothing."""
    if baseline is False:
        return bool(caller_reasons)
    if baseline is not None:
        return True
    return source in ("save_all", "migration") or changed_count > 1


def _baseline_wanted(baseline, source: str, changed_count: int) -> bool:
    """Does this save claim to mark the state of the whole network? Never a heal's
    (`decides_for_network`), whatever its caller passed."""
    if not decides_for_network(source):
        return False
    if baseline is not None:
        return bool(baseline)
    return source in ("save_all", "migration") or changed_count > 1


def _recorded_denial(source: str, baseline, caller_reasons) -> list:
    """The reasons a caller that decided for itself (``baseline=False`` with its reasons) has
    recorded in the commit: all of them, or, for a commit that makes no network decision (a
    heal's), only its safety records (`safety_record`), which are never left out."""
    if baseline is not False or not caller_reasons:
        return []
    reasons = [str(r) for r in caller_reasons]
    return reasons if decides_for_network(source) else [r for r in reasons if safety_record(r)]


def _in_flight_denial(list_name: str, judged) -> list:
    """Why a baseline judgement of *judged* is not of one moment, or ``[]`` (C2030): another
    operation holds a device whose committed intent and Mercury's stored secrets it just read.
    A rotation stores the device's new secret before it commits the intent and golden that
    render it, so a judgement made in between reads a device that is at its intent as off it
    (2026-10-28: a router judged off intent while its rotation stored its secret, and the
    baseline was refused). A device this thread holds cannot move under it; asked inside the
    repository's lock, after the reads, so an operation that ended before this answer had
    committed before the reads began. A hold that cannot be read counts as held (C988)."""
    from modules.nsot import device_ops

    try:
        others = device_ops.held_elsewhere(list_name, judged)
    except device_ops.HoldsUnreadable as exc:
        return [f"what is held in {list_name} could not be read ({exc}), so whether an "
                "operation was changing a judged device's intent or stored secrets is not "
                "known; Save All again"]
    return [f"{device_ops.describe(h).split(' One operation')[0]} It may be changing that "
            "device's intent or Mercury's stored secrets, so this judgement is not of one "
            "moment; Save All again once it ends" for h in others]


def _standing_moved(repo: str, standing) -> list:
    """Why the standing a deploy judged its outside devices by no longer holds, or ``[]``
    (C1454 (2)): *standing* (`startup_source.standing`) was read at commit ``head``, before
    this save took the repository's lock. A commit since then to any judged device's golden,
    or to what intent is rendered from, means the judgement is not of this commit's moment,
    and the baseline resting on it is refused, naming the files. Asked inside the lock."""
    if not standing or not (standing.get("devices") or {}):
        return []
    from modules.device_list import _intent_paths     # noqa: SLF001 (one list of intent's paths)

    head = standing.get("head") or ""
    paths = [f"golden/{_safe_name(h)}.cfg" for h in sorted(standing["devices"])]
    rc, out, err = (git(repo, "log", "--format=", "--name-only", f"{head}..HEAD", "--",
                        *paths, *_intent_paths()) if head and repo
                    else (1, "", "no commit was recorded"))
    if rc != 0:
        return [f"the devices outside this deploy were judged at a commit that cannot be "
                f"compared with now ({(err or out or 'git log failed').strip()}): Save All"]
    moved = sorted({l.strip() for l in (out or "").splitlines() if l.strip()})
    if not moved:
        return []
    return [f"what the devices outside this deploy were judged by moved after the judgement "
            f"({', '.join(moved)}), so it is not of this commit's moment: Save All"]


def _baseline_decision(baseline, source: str, changed_count: int, measured: list,
                       inventory_size: int, skipped, intent: dict,
                       require_coverage: bool, list_name: str = "", repo: str = "",
                       standing: dict = None) -> tuple:
    """``(earned, reasons)``: ONE decision for both of save_golden's paths.

    A baseline asserts the network is at its committed intent (register C89
    (c), decided 2026-09-27), so beyond being wanted it needs coverage and
    every capture MATCHING COMMITTED INTENT. Against the golden it would be
    empty by construction, because the capture becomes the golden.

    Coverage is checked whenever the caller did not decide it (C91: a Save
    All that CHANGED a device took a baseline with another device skipped,
    because coverage was checked only on the no-change path). A caller that
    passes ``baseline=True`` has measured coverage itself (the deploy and
    restore paths' `_baseline_earned`), unless it names a device it skipped (C1458): coverage
    is then checked, and the skipped device denies it. A deploy's caller that judged the devices outside its
    batch by their record passes that *standing* (C1454 (2)): it is re-checked here, inside
    the lock, and its devices are among those no other operation may hold.

    The operator, 2026-11-12 (C3165): "c) A full capture with no departures earns the baseline,
    even if nothing changed." It did for a Save All; a deploy whose every capture equalled its
    golden was denied "not every inventory device was captured (N of an unstated number)"
    (C2105), because the nothing-changed path checks coverage and the deploy stated no
    inventory size. The deploy states it now, and the devices its caller judged by their
    record (*standing*) count as covered, as they do when a golden changes. And the same
    words' (b): the reason "names the count ("1 of 13")"."""
    if not _baseline_wanted(baseline, source, changed_count):
        return False, []
    from modules.nsot.intent_match import baseline_denial

    reasons = []
    judged = [h for h in ((standing or {}).get("devices") or {}) if h not in measured]
    if require_coverage and not _covers_inventory(list(measured) + judged, inventory_size,
                                                  skipped):
        named = ", ".join(sorted(s.get("hostname", "?") for s in (skipped or [])))
        count = (f"{len(measured)} of {inventory_size}" if inventory_size > 0 else
                 f"{len(measured)} captured; the save was given no inventory size")
        reasons.append("not every inventory device was captured"
                       + (f" ({named} skipped)" if named else
                          f" ({count}"
                          + (f"; {len(judged)} more judged by their record" if judged else "")
                          + ")"))
    reasons += baseline_denial(intent)
    reasons += _standing_moved(repo, standing)
    # Intent and stored secrets as of one moment, no device judged held elsewhere (C2030).
    reasons += _in_flight_denial(
        list_name, sorted(set(intent) | set((standing or {}).get("devices") or {})))
    return not reasons, reasons


def _baseline_trailer(earned: bool, denied: list, baseline, source: str,
                      changed_count: int, caller_reasons) -> str:
    """The baseline DECISION as a trailer, or "" when none was made (7.2). A heal's commit
    makes none (`decides_for_network`) and carries the trailer only for a safety record its
    caller passed (`_recorded_denial`).

    The reasons a baseline was denied lived only in `save_golden()`'s return
    value, so a denial was drawn once on the result screen and could not be
    read again: Needs attention's "a baseline that was not earned, with its
    reason" had no durable source. It is decided BEFORE the commit now (every
    input is known by then) and recorded IN it, beside what it judged.
    ``baseline=False`` with no reasons means the save never claimed to mark
    the network (a single-device capture): no decision, no trailer.
    ``earned`` records the decision; the `baseline/<ts>` tag is the fact."""
    def one_line(text):
        return " ".join(str(text).split())

    own = _recorded_denial(source, baseline, caller_reasons)
    if own:
        return "Baseline: denied: " + "; ".join(one_line(r) for r in own)
    if not _baseline_wanted(baseline, source, changed_count):
        return ""
    if earned:
        return "Baseline: earned"
    return "Baseline: denied: " + ("; ".join(one_line(r) for r in denied)
                                   or "no reason was recorded")


#: A `Baseline: denied:` reason that says only that the commit did not cover the network:
#: devices a deploy or restore did not target (`routes.deploy._baseline_earned`), and, for a
#: restore, the same devices not measured against its ref.
#: Both spellings are read (C901, 2026-12-31): commits before it say "device(s)" and "were", later
#: ones the count's own noun and verb ("1 device was", "3 devices were").
_COVERAGE_REASON = re.compile(r"(\d+) (?:device\(s\)|devices?) "
                              r"(?:not targeted|(?:was|were) not measured against )")


def not_targeted_only(reasons: str) -> int:
    """How many devices a denied baseline decision's *reasons* (the trailer after
    "denied:") say were not targeted, when that is ALL they say; 0 otherwise (C885).

    Such a denial is a partial operation's decision (a deploy to one device does not cover
    the network), not a Save All denied for departures: nothing was judged to depart from its
    intent, and Save All alone takes the baseline. A reason of any other kind (a device that
    did not succeed, one that departs, one still differing from a ref) makes it a denial."""
    parts = [p.strip() for p in (reasons or "").split("; ") if p.strip()]
    found = [_COVERAGE_REASON.match(p) for p in parts]
    if not parts or not all(found):
        return 0
    return max((int(m.group(1)) for m in found if "not targeted" in m.group(0)), default=0)


#: `_baseline_decision`'s coverage reason, with what it names in brackets: the devices
#: skipped, or the count.
_UNCAPTURED = re.compile(r"not every inventory device was captured(?: \(([^()]*)\))?")


def uncaptured(reasons: str) -> dict:
    """What a denied decision's *reasons* say about COVERAGE: ``{"any", "only", "skipped",
    "detail"}``. ``any``: the save did not capture every inventory device; ``only``: that is
    all the reasons say (no device was judged to depart); ``skipped``: the devices it names as
    skipped; ``detail``: its bracket as written ("1 of 13").

    The operator, 2026-11-12 (C3165): "b) The row's "What to do" must match its cause: a
    coverage reason says to capture the missing devices, not to resolve departures." The row
    said "Resolve each departure the reasons name" under a reason that named none."""
    text = reasons or ""
    m = _UNCAPTURED.search(text)
    if not m:
        return {"any": False, "only": False, "skipped": [], "detail": ""}
    detail = (m.group(1) or "").strip()
    rest = (text[:m.start()] + text[m.end():]).strip(" ;")
    skipped = ([n.strip() for n in detail[:-len(" skipped")].split(",") if n.strip()]
               if detail.endswith(" skipped") else [])
    return {"any": True, "only": not rest, "skipped": skipped, "detail": detail}


#: A coverage count recorded before a save stated the inventory's size (C2105, C3165): the
#: bracket "1 of an unstated number", which the save now writes "1 captured; the save was
#: given no inventory size" (`_baseline_decision`).
_UNSTATED = re.compile(r"\b(\d+) of an unstated number\b")


def reason_words(reasons: str) -> str:
    """A recorded decision's *reasons* in the words a save writes now (the operator,
    2026-11-13, C3400: "draw the details by the corrected rule too"): a count recorded as "N of
    an unstated number" is said "N captured; the save was given no inventory size", as
    `_baseline_decision` writes it since C3165. Every other word is the record's own. The
    record is not changed; every reader that draws a decision's reasons draws them through
    this (Needs attention's baseline rows, History's Baseline column and its record)."""
    return _UNSTATED.sub(r"\1 captured; the save was given no inventory size", reasons or "")


def network_decision(source: str, decision: str) -> bool:
    """Is a recorded `Baseline:` *decision* (the trailer's value), in a commit by workflow
    *source*, a decision about the NETWORK? What `decides_for_network` asks of a commit being
    written, asked of one already written, for every reader of the trailer
    (`attention.baseline_source`, History's Baseline column).

    The operator, 2026-11-12 (C3165): "d) Clear the current row by the corrected rule. Don't
    acknowledge it, and don't hand-edit the record." The record stays as it was written; a
    reader passes over a denial a heal's commit recorded before the save stopped writing one,
    and reads the decision before it.

    Refused by resemblance, never allowed by it. Never passed over: an EARNED decision (its
    `baseline/<ts>` tag is the fact); any other workflow's denial, a person's one-device
    deploy's included (C3167: "only heals exempt"); and a heal's denial that carries a cut
    path, whatever else it says (the same decision: "safety records are never skipped")."""
    d = (decision or "").strip()
    if not d.startswith("denied") or decides_for_network(source):
        return True
    return safety_record(d)


def _covers_inventory(measured: list, inventory_size: int, skipped) -> bool:
    """Was EVERY device in the inventory actually measured?

    A baseline taken with a device skipped would claim the network matches
    these goldens while saying nothing about one of its members. The caller
    supplies the inventory size and the skip list because only it knows them;
    absent that, coverage is unproven and the answer is no. Unproven is the
    right default — a baseline is a claim, and an unmade measurement cannot
    support one.
    """
    if inventory_size <= 0 or skipped:
        return False
    return len(measured) >= inventory_size


def _supersede_drift_items(list_name: str, hosts: list, sha: str, source: str,
                           actor: str, leave=()) -> list:
    """A golden just recorded (or measured unchanged) for *hosts* supersedes
    every older drift item proposing to record them (the operator,
    2026-10-01): an item never waits for someone to approve a diff a newer
    capture has replaced. The one place every capture commits, so every path
    (Save All, a capture, a deploy, a restore) supersedes alike."""
    if not hosts:
        return []
    from modules.approval_queue import supersede_drift

    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    what = f"commit {sha[:10]}" if sha else "a capture that found it unchanged"
    # The stored drift run's rows for these devices are answered too: the new
    # golden is the device as captured (the operator, 2026-10-01).
    try:
        from modules.drift_check import answer_by_golden
        answer_by_golden(list_name, hosts, f"recorded by {what} ({source}) at {at}")
    except Exception as exc:                   # noqa: BLE001
        log.error("repo: could not answer drift rows for %s: %s", hosts, exc)
    try:
        return supersede_drift(hosts, f"superseded by {what} ({source}) at {at}: a newer "
                                      "golden records the device, so this diff no longer "
                                      "describes it", by=actor or source, list_name=list_name,
                               leave=leave)
    except Exception as exc:                   # noqa: BLE001
        log.error("repo: could not supersede drift items for %s: %s", hosts, exc)
        return []


def _platforms(repo: str, list_name: str, items: list) -> tuple:
    """``({hostname: dialect}, {hostname: why})``: each item's config dialect,
    or why it is unknown (C452).

    The dialect comes from, in order: the item's own platform; the device's
    inventory row (by address, then name); the platform its manifest entry
    recorded. The one found is what the manifest records for the device. None
    of them a known dialect is a refusal naming the device, its row and what it
    reports, never `cisco_ios` by default."""
    from modules.nsot.platform import is_dialect, platform_for_device, unknown_words

    rows = {}
    try:
        from modules.config import get_list_data_dir
        from modules.device import load_saved_devices
        for dev in load_saved_devices(os.path.join(get_list_data_dir(list_name), "devices.csv")):
            for key in ((dev.get("ip") or "").strip(), (dev.get("hostname") or "").strip().lower()):
                if key:
                    rows.setdefault(key, dev)
    except Exception as exc:                   # noqa: BLE001 - the manifest still answers
        log.debug("repo: inventory unavailable for '%s': %s", list_name, exc)
    recorded = {(e.get("name") or "").lower(): e.get("platform") or ""
                for e in _manifest.load(repo).get("devices", {}).values()}

    dialects, unknown = {}, {}
    for item in items:
        row = rows.get((item.mgmt_ip or "").strip()) or rows.get(item.hostname.lower()) or {}
        for candidate in (item.platform, platform_for_device(row) if row else "",
                          recorded.get(item.hostname.lower(), "")):
            dialect = platform_for_device({"platform": candidate}) if candidate else ""
            if is_dialect(dialect):
                dialects[item.hostname] = dialect
                break
        else:
            unknown[item.hostname] = unknown_words(dict(row, hostname=item.hostname))
    return dialects, unknown


def _carried_intent(repo: str, hostname: str, extra_paths) -> dict:
    """`intent_match`'s *carried* for *hostname*: ``{}`` (HEAD's intent) unless the commit
    names the device's host_vars in *extra_paths*, then the text it commits, or ``None`` when
    it removes the file (C2103). The file as written is what `git add` takes into the commit."""
    from modules.nsot import hostvars

    if hostvars.committed_rel(hostname) not in (extra_paths or []):
        return {}
    return {"carried": hostvars.read_pending(repo, hostname)}


def save_golden(list_name: str, items: list, source: str = "manual",
                actor: str = "nmas", message: str = "", allow_new: bool = False,
                pipeline_id: str = None, baseline: bool = None,
                extra_trailers: list = None, extra_paths: list = None,
                acknowledge_structural_change=False,
                inventory_size: int = 0, skipped: list = None,
                operational: dict = None, baseline_reasons: list = None,
                leave_items=(), standing: dict = None) -> dict:
    """Promote golden configs for one or more devices in a single commit.

    *baseline_reasons*: a caller that decided the baseline itself (deploy and
    restore measure coverage, then pass ``baseline``) passes WHY it was not
    earned, so the commit can record it (`Baseline:` trailer, 7.2).

    *standing*: a deploy whose baseline rests on devices outside its batch, judged by their
    record (`startup_source.standing`, C1454 (2)), passes that judgement; the decision
    refuses the baseline if anything it judged moved before this commit's lock.

    Returns ``{"ok", "commit", "changed", "unchanged", "tags", "renamed", "error"}``.
    An unchanged device produces no commit but is still reported.
    """
    from modules.config import get_list_data_dir

    if not SOURCE_SLUG.match(source or ""):
        # Refused before anything is written. Recording it as "manual" would
        # be the coercion this replaced.
        return {"ok": False, "changed": [], "unchanged": [], "tags": [],
                "error": (f"source {source!r} is not a workflow name (lowercase "
                          f"letters, digits and underscores); nothing was saved")}
    repo = os.path.join(get_list_data_dir(list_name), "config_repo")

    rename_result = apply_pending_renames(repo, actor)

    changed, unchanged, pending = [], [], []
    tag_failures = []
    with repo_lock(repo):
        init_repo(repo)
        filestore.make_dirs(os.path.join(repo, "golden"))

        # NEVER A GOLDEN FROM A DEVICE THE TOOL DOES NOT UNDERSTAND (C452): a device
        # whose platform is unknown is refused here, alone, before its manifest entry
        # or its file is touched.
        dialects, unknown_platform = _platforms(repo, list_name, items)
        # A device with no manifest identity is refused ALONE, as an unknown platform is
        # (C597): one such device refused the whole batch, and a capture drew its reason on
        # every row.
        no_identity = {}
        for item in items:
            if item.hostname in unknown_platform:
                continue
            identity = resolve_identity(repo, item)
            if identity is None:
                if not allow_new:
                    error = (
                        f"{item.hostname} ({item.mgmt_ip or 'no ip'}) is not in "
                        f"the manifest, so this save has nothing to attach it "
                        f"to. Onboard it first: the onboarding wizard is where "
                        f"an identity is created, and an existing device waits "
                        f"for adopt (7.10).")
                    log.error("repo: %s", error)
                    no_identity[item.hostname] = error
                    continue
                identity = adopt_identity(item.netbox_id, item.device_uid,
                                          hostname=item.hostname, mgmt_ip=item.mgmt_ip)
            rel = f"golden/{_safe_name(item.hostname)}.cfg"
            abs_path = os.path.join(repo, rel)
            content = golden_body(item.hostname, item.mgmt_ip, item.config_text)

            _manifest.upsert_device(repo, identity, item.hostname, item.mgmt_ip,
                                    netbox_id=item.netbox_id,
                                    platform=item.platform or dialects[item.hostname], golden=rel)

            if not _content_changed(repo, rel, content):
                unchanged.append(item.hostname)
                continue

            pending.append((item, identity, rel, abs_path, content))

        # Validate EVERY pending write before performing ANY of them.
        #
        # Refusing mid-loop would leave the devices already written sitting on
        # disk, uncommitted, in the live repo — the same dirty-working-tree
        # failure the extra_paths handling below was fixed for. A Save All is
        # one commit over nine devices; a ninth device failing the guard must
        # not leave eight rewritten.
        #
        # EACH DEVICE IS JUDGED ALONE (C310, 2026-10-01): one device's refusal
        # was the whole save's error, and the capture drew it on all nine rows.
        # A refused device is left out of this commit, named with its own
        # reason, and counted as skipped, so no baseline is taken without it.
        #
        # Every capture in this save against its COMMITTED INTENT, computed
        # once, read by the guard, the trailer and the baseline decision (C89).
        # A device whose intent THIS commit carries (a restore names its host_vars in
        # extra_paths) is judged against that intent, as written, not HEAD's (C2103).
        from modules.nsot.intent_match import intent_match, trailer as _intent_trailer
        intent = {item.hostname: intent_match(repo, list_name, item.hostname,
                                               item.config_text, item.platform or "",
                                               **_carried_intent(repo, item.hostname,
                                                                 extra_paths))
                  for item in items}
        acks = acknowledge_structural_change
        refused = [{"device": host, "kind": "platform", "lost": {},
                    "reason": why + ". Nothing was recorded for it"}
                   for host, why in unknown_platform.items()]
        refused += [{"device": host, "kind": "identity", "lost": {},
                     "reason": why + " Nothing was recorded for it"}
                    for host, why in no_identity.items()]
        structural, kept = [], []
        for entry in pending:
            _item, _identity, _rel, abs_path, content = entry
            ack = (acks.get(_item.hostname, False) if isinstance(acks, dict) else acks)
            try:
                why = _guard_content(abs_path, _item.hostname, content, ack,
                                     explained=(intent.get(_item.hostname) or {})
                                     .get("state") == "match")
            except (GoldenWouldLoseSections, UnreliableRead) as exc:
                log.error("repo: %s", exc)
                refused.append({"device": _item.hostname,
                                "kind": ("unreliable" if isinstance(exc, UnreliableRead)
                                         else "structure"),
                                "lost": {k: list(v) for k, v in
                                         getattr(exc, "lost", {}).items()},
                                "reason": str(exc) + (". Nothing was recorded for it"
                                                      if isinstance(exc, UnreliableRead)
                                                      else "")})
                continue
            if why:
                structural.append(f"Structural-Change: {_item.hostname} {why}")
            kept.append(entry)
        pending = kept
        if refused:
            skipped = list(skipped or []) + [{"hostname": r["device"], "reason": r["reason"]}
                                             for r in refused]
            if not pending and not unchanged:
                return {"ok": False, "error": "; ".join(r["reason"] for r in refused),
                        "refused": refused, "changed": [], "unchanged": unchanged,
                        "tags": [], "renamed": rename_result["renamed"]}
        extra_trailers = list(extra_trailers or []) + structural

        # What each file held before this call, so a commit that fails can
        # put it back (None: the file is new). See _undo_golden_writes.
        before = {}
        for item, identity, rel, abs_path, content in pending:
            before[abs_path] = _read_bytes(abs_path)
            with open(abs_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
            changed.append({"hostname": item.hostname, "identity": identity,
                            "path": rel})

        # `extra_paths` is explicit so a template deploy's commit never starts
        # silently carrying intent. A restore passes "host_vars" because device
        # and intent are one unit for that event; nothing else does.
        own = [c["path"] for c in changed] + [MANIFEST_REL] + list(extra_paths or [])
        try:
            stage_exactly(repo, own)
        except StagesMoreThanItWrote as exc:
            log.error("repo: %s", exc)
            _undo_golden_writes(repo, before, [])
            return {"ok": False, "error": str(exc), "changed": [],
                    "unchanged": unchanged, "tags": []}

        # "No content changed" has to mean the whole commit, not just golden/.
        # A restore to a ref a device already matches changes no golden and
        # still moves that device's committed intent; returning early there
        # left the intent written but uncommitted — a dirty working tree in the
        # live repo, and a restore with no record.
        extra_dirty = []
        for rel in (extra_paths or []):
            _rc, out, _err = git(repo, "diff", "--cached", "--name-only", "--", rel)
            extra_dirty.extend(l for l in (out or "").splitlines() if l.strip())

        if not changed and not extra_dirty:
            # Scoped: unstage exactly what this function staged, never a
            # blanket reset of whatever else might be in the index.
            unstage(repo, own)

            # NO CHANGES IS A MEASUREMENT, AND IT IS THE BEST ONE.
            #
            # A baseline claims "the network matches the goldens at this
            # commit". Every device here was captured and compared against its
            # committed golden and found equal — which is precisely that
            # claim, established by observation rather than inferred from a
            # deploy having succeeded. Yet this branch returned before any
            # tagging, so a fleet that was perfectly in sync produced no
            # restore point, while one that had drifted did. The stronger the
            # evidence, the less the operator got.
            #
            # The tag goes on the EXISTING HEAD. Nothing is committed: an
            # empty commit to hang a tag on would be a false record of a
            # change, and the commit is not what the baseline is about.
            tags, baseline_tag = [], ""
            earned, denied = _baseline_decision(baseline, source, 0, unchanged,
                                                inventory_size, skipped, intent,
                                                require_coverage=True, list_name=list_name,
                                                repo=repo, standing=standing)
            # A DECISION MADE WITH NOTHING TO COMMIT IS STILL RECORDED
            # (2026-09-28, the operator's first real occurrence): Save All read
            # nine devices, all unchanged, denied the baseline because r2
            # departs from its intent, and wrote nothing, so the reason was in
            # a toast and nowhere else, and "take a current baseline" went on
            # recommending the action that had just been refused. The decision
            # is the thing worth keeping when no configuration moved, so it
            # gets a commit of its own, empty, whose subject SAYS nothing
            # changed (so it is no false record of a change), carrying the
            # same `Baseline:` and `Intent-Match:` trailers a changing save
            # carries. An earned tag then marks that commit.
            decision = _baseline_trailer(earned, denied, baseline, source, 0,
                                         baseline_reasons)
            # A HEAL'S MEASUREMENT IS STILL RECORDED, THOUGH ITS COMMIT DECIDES NOTHING FOR
            # THE NETWORK (C3165): its caller asked, and `decides_for_network` says the commit
            # makes no decision. The commit is the record the heal's step log and receipt
            # link to (a heal with no golden commit ends partial, `modules.heal.act`) and the
            # measurement `startup_source` reads (`Intent-Match:`); it carries no `Baseline:`
            # trailer and its subject says so.
            measured_only = (not decision
                             and _baseline_asked(baseline, source, 0, baseline_reasons))
            decision_commit = ""
            if decision or measured_only:
                denied = _recorded_denial(source, baseline, baseline_reasons) or denied
                # The subject names what HAPPENED (C83): nothing changed, a
                # decision was recorded. Only the tag, if earned, claims one.
                message = (f"golden: no configuration changed; "
                           f"{'decision' if decision else 'measurement'} recorded "
                           f"({W.counted(len(unchanged), 'device')} measured via {source})\n\n"
                           + "\n".join([line for line in (
                               f"Source: {source}", f"Actor: {actor}",
                               f"Devices-Measured: {','.join(unchanged)}",
                               _intent_trailer(intent), decision,
                               "Not-Done: no golden changed: every capture "
                               "equals its committed golden") if line]
                                       + list(extra_trailers or [])) + "\n")
                rc, _o, err = commit(repo, message, allow_empty=True, publish_now=False)
                if rc == 0:
                    decision_commit = git(repo, "rev-parse", "HEAD")[1].strip()
                else:
                    log.error("repo: the baseline decision could not be recorded: %s", err)
            if earned:
                _rc, head, _err = git(repo, "rev-parse", "HEAD")
                head = (head or "").strip()
                if _rc == 0 and head:
                    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
                    baseline_tag = _unique_tag(repo, f"baseline/{stamp}", head)
                    if _make_tag(repo, baseline_tag,
                                 _baseline_message(
                                     f"network baseline — no changes; all "
                                     f"{W.counted(len(unchanged), 'capture')} verified equal to "
                                     f"HEAD, via {source}", operational), tag_failures):
                        tags.append(baseline_tag)
                        tags += _golden_state_tag(repo, stamp, head, operational,
                                                  tag_failures)
                        log.info("repo: baseline %s at existing HEAD %s "
                                 "(%d device(s) verified equal)",
                                 baseline_tag, head[:12], len(unchanged))
                    else:
                        baseline_tag = ""

            # The hook fires here too, and for a reason that is easy to miss:
            # a baseline earned with nothing to commit is still a new PUBLIC
            # fact. Returning without it left the tag local forever -- the
            # restore point existed on this host and nowhere else, which is
            # the one property an off-host archive is for.
            #
            # Guarded on `tags`: a no-op save that earns no baseline has
            # produced nothing to publish, and waking the push path to do
            # nothing would make every unchanged Save All hit the network.
            if tags or decision_commit:
                _rc, head_sha, _e = git(repo, "rev-parse", "HEAD")
                publish(repo, (head_sha or "").strip(), list_name=list_name,
                        source=source, actor=actor, tags=tags)
            _supersede_drift_items(list_name, unchanged, decision_commit, source, actor,
                                   leave_items)
            return {"ok": True, "commit": decision_commit, "changed": [],
                    "refused": refused,
                    "decision_only": bool(decision_commit and decision),
                    "measured_only": bool(decision_commit and not decision),
                    "unchanged": unchanged, "tags": tags, "tag_failures": tag_failures,
                    "baseline": baseline_tag, "baseline_denied": denied,
                    "intent": intent,
                    "renamed": rename_result["renamed"],
                    "message": (("No configuration changed; the baseline decision is "
                                 f"recorded in commit {decision_commit[:12]}."
                                 if decision_commit and decision else
                                 "No configuration changed; the measurement is recorded in "
                                 f"commit {decision_commit[:12]}, which makes no baseline "
                                 "decision."
                                 if decision_commit else
                                 "No content changed — no commit created.")
                                + (f" Baseline {baseline_tag} tagged: every capture was "
                                   "verified equal to its golden and at its committed "
                                   "intent." if baseline_tag else ""))}

        names = ", ".join(c["hostname"] for c in changed)
        subject = message or (
            # The subject names what HAPPENED. It said "golden: baseline N
            # device(s)" on every commit, tagged or not (C83): 15 of the host's
            # last 20 golden commits claimed a baseline none of them earned.
            # A baseline is the `baseline/<ts>` tag, decided after this commit
            # and able to be denied; the subject makes no claim about it.
            f"golden: {W.counted(len(changed), 'device')} via {source}"
            + (f" {pipeline_id}" if pipeline_id else "")
        )
        trailers = [f"Source: {source}", f"Actor: {actor}"]
        if changed:
            trailers.append(f"Devices: {','.join(c['hostname'] for c in changed)}")
            # EVERY device this save read, unchanged ones included (2026-10-02): `Devices:`
            # names only the goldens that moved, so a device read and found equal in the
            # same Save All left no record that it was measured, and the Devices list
            # dated its last measurement to its last CHANGE. `Intent-Match:` already
            # judged all of them; this says which "all" was.
            if unchanged:
                trailers.append("Devices-Measured: "
                                + ",".join([c["hostname"] for c in changed] + list(unchanged)))
        elif extra_dirty:
            # No golden moved; the commit is here for what extra_paths carries.
            trailers.append(f"Paths: {','.join(sorted(extra_paths or []))}")
        for c in changed:
            trailers.append(f"Device-Id: {c['identity']}")
            trailers.append(f"Device-Name: {c['hostname']}")
        if pipeline_id:
            trailers.append(f"Pipeline-Id: {pipeline_id}")
        # COMPUTED, whatever the path (C89 (d)): which captures enshrined a
        # state that departs from committed intent, answerable from git.
        trailers.append(_intent_trailer(intent))
        # The baseline is DECIDED here, before the commit, and the decision
        # rides in it (7.2): every input is known now, and a denial's reasons
        # otherwise lived only in the return value.
        earned, denied = _baseline_decision(
            baseline, source, len(changed), [c["hostname"] for c in changed] + unchanged,
            inventory_size, skipped, intent,
            # A caller that decided (``baseline=True``) and still names a device it could not
            # read has not measured coverage (C1458: nmas-golden-state passes its failures
            # as *skipped*): a save naming a skipped device never earns one, whoever decided.
            require_coverage=baseline is None or bool(skipped),
            list_name=list_name, repo=repo, standing=standing)
        denied = _recorded_denial(source, baseline, baseline_reasons) or denied
        decision = _baseline_trailer(earned, denied, baseline, source, len(changed),
                                     baseline_reasons)
        if decision:
            trailers.append(decision)
        trailers.extend(extra_trailers or [])

        commit_message = f"{subject}\n\n" + "\n".join(trailers) + "\n"
        rc, _, err = commit(repo, commit_message, publish_now=False,
                            paths=_staged_among(repo, own))
        if rc != 0:
            _undo_golden_writes(repo, before, own)
            return {"ok": False, "error": f"commit failed: {err}",
                    "changed": [], "unchanged": unchanged, "tags": []}

        _, sha, _ = git(repo, "rev-parse", "HEAD")

        # Annotated tags are the "golden config saved with timestamp" the lab
        # asks for. UTC basic ISO, no colons, so they are valid ref names.
        # The stamp has one-second resolution, so two saves in the same second
        # would collide and the second would silently lose its tag — hence the
        # short-sha suffix on collision.
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        tags = []
        for c in changed:
            tag = _unique_tag(repo, f"golden/{_safe_name(c['hostname'])}/{stamp}", sha)
            if _make_tag(repo, tag, f"golden {c['hostname']} via {source}", tag_failures):
                tags.append(tag)
        # A baseline marks the state of the network at a moment. That is true
        # of a completed batch regardless of how many devices it changed, so a
        # caller that knows it is one says so rather than the count implying
        # it. Without this a single-device deploy left no reference to restore
        # the network to — the change was recorded and the moment was not.
        baseline_tag = ""
        if earned:
            baseline_tag = _unique_tag(repo, f"baseline/{stamp}", sha)
            if _make_tag(repo, baseline_tag,
                         _baseline_message(f"network baseline — {W.counted(len(changed), 'device')} "
                                           f"via {source}", operational), tag_failures):
                tags.append(baseline_tag)
                tags += _golden_state_tag(repo, stamp, sha, operational, tag_failures)
            else:
                baseline_tag = ""

        _prune_device_tags(repo, [c["hostname"] for c in changed], list_name)
        git(repo, "gc", "--auto")

    log.info("repo: saved golden for %d device(s) in '%s' — %s (%d unchanged)",
             len(changed), list_name, sha[:8], len(unchanged))

    publish(repo, sha, list_name=list_name, source=source, actor=actor, tags=tags,
            devices=[c["hostname"] for c in changed])

    _supersede_drift_items(list_name, [c["hostname"] for c in changed] + unchanged, sha,
                           source, actor, leave_items)

    # `baseline` on both return paths, so a caller never has to sift `tags`
    # to find out whether a restore point exists.
    return {"ok": True, "commit": sha, "changed": [c["hostname"] for c in changed],
            "refused": refused,
            "unchanged": unchanged, "tags": tags, "baseline": baseline_tag,
            "tag_failures": tag_failures,
            "baseline_denied": denied, "intent": intent,
            # The commit's `Structural-Change:` lines, so a result can say what it recorded
            # (C486: a reason is drawn as recorded only where the commit carries it).
            "structural": list(structural),
            "renamed": rename_result["renamed"], "error": ""}


def _baseline_message(first_line: str, operational: dict = None) -> str:
    """A baseline tag's message: what it captured, and WHICH CLAIM it makes
    (register E7). Without a snapshot the claim is "configured", stated, so
    nobody reads a config-only baseline as a working network."""
    import json

    from modules.nsot.golden_state import claim_lines

    body = "\n".join(claim_lines(operational))
    message = f"{first_line}\n\n{body}"
    if operational:
        compact = {"taken_at": operational.get("taken_at"),
                   "claim": operational.get("claim"),
                   "outside_management": operational.get("outside_management"),
                   "devices": {h: {k: r.get(k) for k in ("working", "declared", "why",
                                                         "outside_management",
                                                         "interfaces_up", "routes")}
                               for h, r in (operational.get("devices") or {}).items()}}
        message += "\n\nOperational: " + json.dumps(compact, sort_keys=True)
    return message


def _golden_state_tag(repo: str, stamp: str, sha: str, operational: dict = None,
                      failures: list = None) -> list:
    """``golden-state/<stamp>`` at the same commit, ONLY when the snapshot says
    every device is working. A listing of these tags is the list of moments
    the network was known good; a baseline without one made the weaker claim."""
    if not operational or not operational.get("working"):
        return []
    from modules.nsot.golden_state import claim_lines

    tag = _unique_tag(repo, f"golden-state/{stamp}", sha)
    if _make_tag(repo, tag, "golden state — configured and working\n\n"
                 + "\n".join(claim_lines(operational)),
                 failures if failures is not None else []):
        return [tag]
    return []


def _make_tag(repo: str, tag: str, message: str, failures: list) -> bool:
    """Create an annotated tag; a failure is REPORTED, never dropped (CONCURRENCY_AUDIT
    R24): it is logged and added to *failures*, which the save returns as
    `tag_failures`. A dropped baseline tag read as a baseline never earned."""
    rc, _out, err = git(repo, "tag", "-a", tag, "-m", message)
    if rc == 0:
        return True
    failures.append(f"{tag}: {err or f'git exited {rc}'}")
    log.error("repo: tag %s could not be created: %s", tag, err or f"git exited {rc}")
    return False


def _read_bytes(path: str):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except FileNotFoundError:
        return None


def _write_bytes(path: str, data) -> None:
    """Put *data* back at *path*; None means the file did not exist."""
    if data is None:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    with open(path, "wb") as fh:
        fh.write(data)


def _undo_golden_writes(repo: str, before: dict, staged=None) -> None:
    """A save whose commit FAILED leaves nothing behind (register C104).

    It used to return `changed: []` with every golden it had written still on
    disk AND staged. The drift checker, the NetBox import, onboarding and the
    agent read the golden from the working tree, so they treated content no
    save had committed as the approved golden; and the Git tab's manual
    commit (since removed) offered to commit it under any message, with no
    Intent-Match trailer. The index is unstaged for everything this call
    staged, each golden is put back as it was, and a new one is removed. The
    manifest is left as it is: it is updated eagerly by design, on the refusal
    paths too, and committed with the next save.
    """
    unstage(repo, staged or [])
    for path, data in before.items():
        _write_bytes(path, data)


def _unique_tag(repo: str, tag: str, sha: str) -> str:
    """Return *tag*, suffixed with a short sha if that name already exists."""
    rc, _, _ = git(repo, "rev-parse", "--verify", f"refs/tags/{tag}")
    if rc != 0:
        return tag
    return f"{tag}-{sha[:7]}"


def list_of_repo(repo: str) -> str:
    """The registered list whose config repository is *repo*, or "".

    Resolved from the lists' name-to-slug map, never through
    `get_list_data_dir()`, which creates a directory (C51): a commit must not
    bring a list into existence by asking which list it belongs to.
    """
    from modules.config import list_data_path
    from modules.device import _load_device_lists_config

    target = os.path.realpath(repo)
    for name in (_load_device_lists_config().get("lists") or {}):
        if os.path.realpath(os.path.join(list_data_path(name), "config_repo")) == target:
            return name
    return ""


def publish(repo: str, sha: str, *, list_name: str = "", source: str = "",
            actor: str = "", tags=None, devices=None, shas=None) -> None:
    """Hand a commit to the post-commit hooks (push, archive). Returns at once.

    Called by :func:`commit`, and directly ONLY by a caller that commits with
    ``publish_now=False`` because it must tag between committing and pushing
    (`save_golden`, the batch's baseline). `tests/test_every_commit_publishes.py`
    holds every such caller to calling this.
    """
    from modules.nsot.hooks import run_post_commit

    context = {"list_name": list_name or list_of_repo(repo), "repo": repo,
               "sha": sha, "source": source, "actor": actor,
               "tags": list(tags or []), "devices": list(devices or [])}
    if shas:
        # A held run's one publish (hooks.held): every commit it made, the last being *sha*.
        context["shas"] = list(shas)
    run_post_commit(context)


def mask_message(message: str) -> str:
    """*message* masked as :func:`masked_message` commits it, and nothing logged: what a screen
    draws as the subject committed (C2202: the Intent tab's result drew the line as typed, so a
    person whose line held a secret shape never learned it was committed masked)."""
    from modules import redact

    values = redact.known_secret_values()
    return "\n".join(redact.redact_typed(line, values) for line in (message or "").split("\n"))


def masked_message(message: str) -> str:
    """*message* as a commit in a list's repository carries it (C2059, 2026-10-29): masked as
    typed text leaving the host is (C1845's mask, `redact.redact_egress`): by position, by
    every stored value, and by the egress shapes, which read a secret wherever it stands on a
    line (a typed summary follows `host_vars: <device> `, where no rule anchored at a line's
    start, `enable secret`'s among them, can read it). A commit's subject is often typed by a
    person ("Why, in one line" on the Intent tab, an intent editor's summary, a decline's or a
    retirement's reason) and the repository is pushed to its remote, so a secret typed or
    pasted there would leave the host in the history, which is never rewritten. Applied in
    :func:`commit`, the one place every commit message passes, so no path can skip it.
    Addresses, names and the trailers' values are not secret shapes and are kept; a masking
    is said in the log, never the value.

    Masked a line at a time: the egress shapes read `\\s+` after `secret` or `password`, so
    over the whole message a subject ending in either word ("… a device-generated type-9
    secret") took the next line's first word, the `Source:` trailer's key, for its value."""
    masked = mask_message(message)
    if masked != (message or ""):
        log.warning("repo: a commit message held a secret (by its position or a stored value); "
                    "it is committed masked")
    return masked


def commit(repo: str, message: str, *, list_name: str = "", paths=(), allow_empty=False,
           git_config=(), publish_now: bool = True, source: str = "", actor: str = "",
           tags=None, devices=None) -> tuple:
    """THE commit in a list's repository: commit, then publish (C223).

    Pushing is a property of committing, never something each caller
    remembers. Abandon committed through `git(... "commit" ...)` directly, so
    its commit stayed on the host while onboarding's, one step earlier on the
    same list and remote, went out; the same was true of the rename commit, the
    migration and the list repository's first commit. No call outside this
    function names `"commit"` to git (`tests/test_every_commit_publishes.py`,
    an AST scan of the program and its scripts with a floor), and a caller that
    defers publishing must call :func:`publish` itself.

    Returns ``(rc, sha, stderr)``; ``sha`` is empty when the commit failed. Refused
    outside the repository lock, which the caller holds from its first write (R1); the
    sha is read under it, so it is this commit's and never a later one's (R24).
    """
    _require_lock(repo, "a commit")
    # THE CONFIG CHECK, before git commits (C725): a golden, intent, profile, template or
    # DHCP change is checked by `scripts/nmas-config-check`'s own code, scoped to what this
    # commit touches, and refused naming the check, the file and the line. Here because every
    # commit in a list's repository comes through this function. A check that cannot run
    # refuses too: it cannot say the change is sound.
    from modules.nsot import config_check
    try:
        refused = config_check.precommit(repo, paths, list_name=list_name)
    except Exception as exc:                   # noqa: BLE001 - named in the refusal
        log.exception("repo: the config check could not run in %s", repo)
        refused = (f"refused: the config check (scripts/nmas-config-check) could not run: "
                   f"{type(exc).__name__}: {exc}")
    if refused:
        log.warning("repo: commit refused in %s: %s", repo, refused)
        return 1, "", refused
    message = masked_message(message)
    config_args = [a for kv in git_config for a in ("-c", kv)]
    flags = ["--allow-empty"] if allow_empty else []
    tail = ["--", *paths] if paths else []
    rc, _out, err = git(repo, *config_args, "commit", *flags, "-m", message, *tail)
    if rc != 0:
        return rc, "", err
    _rc, sha, _e = git(repo, "rev-parse", "HEAD")
    if publish_now:
        publish(repo, sha, list_name=list_name, source=source, actor=actor,
                tags=tags, devices=devices)
    return rc, sha, err


def _commit_paths(list_name: str, paths: list, subject: str, trailers: list,
                  source: str) -> dict:
    """Stage and commit specific paths. Shared plumbing for non-golden commits.

    Deliberately does **not** create ``golden/<device>`` or ``baseline/`` tags:
    those mark a network snapshot, and a template or host_vars change is not
    one. Phase 2's restore reads ``golden/*`` at a ref, so a template commit
    must never be mistakable for a golden promotion.
    """
    from modules.config import get_list_data_dir

    repo = os.path.join(get_list_data_dir(list_name), "config_repo")
    with repo_lock(repo):
        init_repo(repo)
        try:
            paths = stage_exactly(repo, paths)
        except StagesMoreThanItWrote as exc:
            log.error("repo: %s", exc)
            return {"ok": False, "error": str(exc)}

        # What this commit carries is what it staged (C238): the working tree's status also
        # listed untracked paths, so a commit reported them changed, and an untracked path
        # with nothing staged attempted a commit.
        changed = _staged_among(repo, paths)
        if not changed:
            return {"ok": True, "commit": "", "changed": [],
                    "message": "No changes to commit."}

        message = f"{subject}\n\n" + "\n".join(
            trailers + [f"Source: {source}"]) + "\n"
        rc, _, err = commit(repo, message, publish_now=False, paths=changed)
        if rc != 0:
            # Unstaged, never left for another commit to carry. The file stays
            # on disk: it is the person's edit, and the status bar names it.
            git(repo, "reset", "-q", "--", *paths)
            return {"ok": False, "error": f"commit failed: {err}"}
        _, sha, _ = git(repo, "rev-parse", "HEAD")
        git(repo, "gc", "--auto")

    log.info("repo: %s commit %s in '%s' (%d path(s))",
             source, sha[:8], list_name, len(changed))

    # Published after the lock is released and `gc` has run, as before.
    publish(repo, sha, list_name=list_name, source=source)
    return {"ok": True, "commit": sha, "changed": changed}


def save_templates(list_name: str, files: list, actor: str = "user",
                   message: str = "", paths: list = None) -> dict:
    """Commit template-library changes.

    Separate from :func:`save_golden` in every way that matters: its own
    subject namespace (``template:`` rather than ``golden:``), its own
    ``Source`` trailer, and **no tags**. They share the lock and the plumbing
    and nothing else.

    *files* names the change for the subject and trailer. *paths* is what gets
    staged, defaulting to the whole ``templates`` tree; pass specific paths when
    a commit must not sweep in unrelated work sitting in the same directory.
    """
    names = ", ".join(files) if files else "templates"
    subject = message or f"template: update {names}"
    trailers = [f"Actor: {actor}", f"Template-Files: {','.join(files)}"]
    # *files* are relative to ``templates/``; only they are staged (C175).
    out = _commit_paths(list_name, paths or [f"templates/{f}" for f in files],
                        subject, trailers, "template")
    if out.get("ok"):
        _announce_templates()
    return out


def _announce_templates() -> None:
    """Tell every open page the template library moved (C516): an approval, a revocation, an
    edit or a binding committed here is drawn by another tab's Templates table without a
    reload. A route's own response tells only the tab that made it. An announcement that
    cannot be made is logged and the commit stands: it is a notice, never the record."""
    from modules import invalidation

    try:
        invalidation.announce(("templates",), by="template-library")
    except (RuntimeError, ValueError) as exc:
        log.warning("save_templates: committed, and the announcement failed: %s", exc)


#: What an ``Actor:`` trailer may hold, and why the distinction is load-bearing.
#:
#: **An actor is who is accountable — not what ran.** The identity layer
#: already draws this line: it records a ``kind`` alongside the actor because
#: "a person approved this" and "a script approved this" are different facts
#: about a change, and it prefixes service tokens (``service:``) so no reader
#: mistakes a client id for a person.
#:
#: Three legitimate kinds:
#:
#: * a **person** — an email, or the OS user for a command run on the host;
#: * ``ai-agent`` — the autonomous agent, which is the exception that proves
#:   the rule: it genuinely decides and acts without anyone typing a command;
#: * ``service:<client-id>`` — a Cloudflare Access service token.
#:
#: A one-off script is **none of these**. Nobody is accountable to a program;
#: the person who ran it is. So a script records the person in ``Actor:`` and
#: names itself in ``Tool:``, which answers "what produced this commit"
#: without the history claiming a program decided something.
#:
#: The first repair commit (`host_vars: restore description text (ifname
#: expansion, 1.4)`) predates this and carries `Actor: description-repair`.
#: It is left as it is — rewriting published history to tidy a trailer costs
#: more than the inconsistency does — and is the reason the convention is
#: written down.
ACTOR_CONVENTION = ("person | ai-agent | service:<client-id>; a script names "
                    "the person in Actor and itself in Tool")


def save_host_vars(list_name: str, devices: list, actor: str = "user",
                   message: str = "", *, source: str,
                   tool: str = "", extra_trailers: list = None,
                   paths: list = None) -> dict:
    """Commit ``host_vars`` after human review.

    Phase 3a writes extractions to a gitignored staging area precisely so that
    this — the first commit of a device's modelled configuration — has a person
    looking at a diff first.

    **``actor`` is who is accountable, never what ran.** See
    :data:`ACTOR_CONVENTION`. A one-off repair script passes the person who
    ran it and names itself in ``tool``; passing the script's own name as the
    actor makes the history claim a program decided something.

    ``source`` names the workflow (``extraction``, ``repair``, …) and is free
    text by design — the vocabulary grows with the tool, and an enum here
    would have to be edited before any new workflow could commit. It has no
    default (C365): a person's intent edit, passing none, was recorded as an
    ``extraction``, so every write path names its own.
    """
    names = ", ".join(devices) if devices else "devices"
    subject = message or f"host_vars: commit extraction for {names}"
    trailers = [f"Actor: {actor}"]
    if tool:
        trailers.append(f"Tool: {tool}")
    trailers.append(f"Devices: {','.join(devices)}")
    trailers.extend(extra_trailers or [])
    # Exactly the named devices' files (C175): staging the whole tree
    # carried ANOTHER device's uncommitted edit under this commit's subject
    # and `Devices:` trailer, and the deploy then read it as committed intent.
    from modules.nsot.hostvars import committed_rel
    return _commit_paths(list_name, paths or [committed_rel(d) for d in devices],
                         subject, trailers, source)


def save_manifest(list_name: str, subject: str, *, actor: str, source: str,
                  devices=()) -> dict:
    """Commit the identity map (`.nsot/manifest.json`), and nothing else, as *actor*.

    For an operation whose LAST writes are to the manifest, after its last golden commit:
    adopt and onboarding's Verify record the device's NetBox id and then promote it
    (`verified_at`). Left uncommitted, those two fields made the repository dirty, and
    the next operation that needs a clean one (Retire) refused (C1180, W4 2026-10-17).

    ``{"ok", "commit", "error"}``; ``commit`` is empty when the manifest did not change,
    and then nothing is committed. Through `_commit_paths`, the one non-golden commit
    path, which stages exactly this file and publishes."""
    from modules.config import get_list_data_dir

    repo = os.path.join(get_list_data_dir(list_name), "config_repo")
    trailers = [f"Actor: {actor or 'unknown'}"]
    if devices:
        trailers.append(f"Devices: {','.join(devices)}")
    try:
        with repo_lock(repo):
            _rc, dirty, _err = git(repo, "status", "--porcelain", "--", MANIFEST_REL)
            if not (dirty or "").strip():
                return {"ok": True, "commit": "", "error": ""}
            got = _commit_paths(list_name, [MANIFEST_REL], subject, trailers, source)
    except Exception as exc:                   # noqa: BLE001 - named in the result
        log.exception("repo: the manifest could not be committed in '%s'", list_name)
        return {"ok": False, "commit": "", "error": f"{type(exc).__name__}: {exc}"}
    if not got.get("ok"):
        return {"ok": False, "commit": "", "error": got.get("error") or "not committed"}
    return {"ok": True, "commit": got.get("commit", ""), "error": ""}


def _prune_device_tags(repo: str, hostnames: list, list_name: str) -> None:
    """Amendment 4: keep the last N per-device tags; baselines are never pruned.

    Commits keep full history regardless — only the tag refs are trimmed.
    """
    from modules.list_settings import value as list_value
    keep = list_value(list_name, "nsot_device_tag_retention", 50)
    try:
        keep = int(keep)
    except (TypeError, ValueError):
        keep = 50
    if keep <= 0:
        return

    for hostname in hostnames:
        prefix = f"golden/{_safe_name(hostname)}/"
        rc, out, _ = git(repo, "tag", "--list", f"{prefix}*")
        if rc != 0:
            continue
        tags = sorted(t for t in out.splitlines() if t.strip())
        for stale in tags[:-keep] if len(tags) > keep else []:
            git(repo, "tag", "-d", stale)
            log.debug("repo: pruned old tag %s", stale)


# ---------------------------------------------------------------------------
# Reading history
# ---------------------------------------------------------------------------

_LOG_FORMAT = "%H%x1f%cI%x1f%(trailers:key=Source,valueonly)%x1f%(trailers:key=Actor,valueonly)%x1f%s"


def golden_history(repo: str, hostname: str, limit: int = 50) -> list:
    """Promotion timeline for one device, following renames."""
    rel = f"golden/{_safe_name(hostname)}.cfg"
    rc, out, _ = git(repo, "log", "--follow", f"--format={_LOG_FORMAT}%x1e",
                     f"-{limit}", "--", rel)
    if rc != 0 or not out:
        return []
    entries = []
    for record in out.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        parts = record.split("\x1f")
        if len(parts) < 5:
            continue
        entry = {"sha": parts[0], "timestamp": parts[1],
                 "source": parts[2].strip(), "actor": parts[3].strip(),
                 "subject": parts[4]}
        # `source` stays what the RECORD says; a known misstatement rides
        # beside it (record_exceptions), never over it.
        from modules.nsot.record_exceptions import exception_for
        known = exception_for(parts[0])
        if known:
            entry["exception"] = dict(known)
        entries.append(entry)
    return entries


RESTORED_INTENT_STAGING_REL = os.path.join(".nsot", "staging", "restored_intent")


def stage_restored_intent(repo: str, hostname: str, yaml_text: str) -> str:
    """Park restored intent across the same crash window as a capture.

    Device and intent are one unit per device, and the intent is committed with
    the batch at the end. Between a device's restore succeeding and that commit
    there is a window where the device is at the ref and the intent is not —
    the fight-itself state, arrived at by failure rather than by design.
    """
    directory = os.path.join(repo, RESTORED_INTENT_STAGING_REL)
    filestore.make_dirs(directory)
    path = os.path.join(directory, f"{_safe_name(hostname)}.yml")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(yaml_text)
    return path


def staged_restored_intent(repo: str) -> dict:
    """``{hostname: yaml}`` for intent a restore has not yet committed."""
    directory = os.path.join(repo, RESTORED_INTENT_STAGING_REL)
    if not os.path.isdir(directory):
        return {}
    out = {}
    for name in sorted(os.listdir(directory)):
        if name.endswith(".yml"):
            with open(os.path.join(directory, name), encoding="utf-8") as fh:
                out[name[:-4]] = fh.read()
    return out


def clear_restored_intent_staging(repo: str, hostnames: list = None) -> None:
    directory = os.path.join(repo, RESTORED_INTENT_STAGING_REL)
    if not os.path.isdir(directory):
        return
    keep = None if hostnames is None else {_safe_name(h) for h in hostnames}
    for name in list(os.listdir(directory)):
        if not name.endswith(".yml"):
            continue
        if keep is not None and name[:-4] not in keep:
            continue
        try:
            os.remove(os.path.join(directory, name))
        except OSError:
            pass


class ScopeRefused(PermissionError):
    """A read at a ref asked for a path the caller did not declare."""


class RefSource:
    """Read-only access to a declared subset of the repo at a ref.

    The scope rule for restore was a sentence in a docstring and a test that
    inspected one function's AST. That guards ``build_targets``; it does not
    guard the *capability*. A second restore path — item 2's intent restore is
    already scheduled — would read whatever it liked and inherit nothing.

    So the allowlist is a **constructor argument**. Widening it is a visible,
    deliberate act at the call site:

        RefSource(repo, ref)                          # golden/ only
        RefSource(repo, ref, allow=("golden/", "host_vars/"))

    Restore takes the first. It must never read ``templates/``,
    ``bindings.yml`` or ``.approvals.json``: templates are code, and rolling
    them back to restore a *network* would silently revert template fixes.
    Item 2 will take the second, and saying so at the call site is the point.

    Same move as ``resolve_identity`` losing the ability to mint and
    ``_command_keys`` refusing a raw line: turn "this function is careful" into
    "this capability is bounded".
    """

    def __init__(self, repo: str, ref: str, allow: tuple = ("golden/",)):
        self.repo = repo
        self.ref = ref
        self.allow = tuple(allow)

    def _check(self, rel_path: str) -> str:
        rel = (rel_path or "").lstrip("./")
        if ".." in rel.split("/"):
            raise ScopeRefused(f"{rel_path!r} escapes the repository")
        if not any(rel.startswith(prefix) for prefix in self.allow):
            raise ScopeRefused(
                f"{rel_path!r} is outside this source's declared scope "
                f"{self.allow}. Widen `allow` at the call site if the read is "
                "intended — restore must never read templates, bindings or "
                "approvals, because templates are code.")
        return rel

    def read(self, rel_path: str):
        """File content at the ref, or ``None`` if absent. Refuses out of scope."""
        rel = self._check(rel_path)
        # git_raw, not git: content is returned byte-for-byte. See git_raw().
        rc, out, _ = git_raw(self.repo, "show", f"{self.ref}:{rel}")
        return out if rc == 0 else None

    def listdir(self, rel_dir: str) -> list:
        """Names in a directory at the ref. Refuses out of scope."""
        rel = self._check(rel_dir.rstrip("/") + "/")
        rc, out, _ = git(self.repo, "ls-tree", "--name-only",
                         f"{self.ref}:{rel.rstrip('/')}")
        if rc != 0 or not out:
            return []
        return out.splitlines()

    # ── the two reads restore actually makes ───────────────────────────────

    def devices(self) -> list:
        """Device names with a golden config at this ref."""
        return [os.path.splitext(n)[0] for n in self.listdir("golden")
                if n.endswith(".cfg")]

    def golden(self, hostname: str):
        """One device's golden config at this ref."""
        return self.read(f"golden/{_safe_name(hostname)}.cfg")


def golden_commit_times(repo: str) -> dict:
    """``{relative path: ISO commit time}`` for everything under ``golden/``.

    **One subprocess for the whole store, not one per device.** The naive shape
    is `git log -1` per file, which on the reference fleet is nine processes
    every time a panel refreshes -- and enumeration is called from the drift
    checker, the event monitor, the AI tool layer and three routes.

    `--name-only` prints each commit's files after its own line, newest first,
    so the FIRST time a path appears is its most recent commit. Paths already
    seen are skipped rather than overwritten.
    """
    rc, out, _ = git(repo, "log", "--name-only", "--format=%x1e%cI", "--",
                     "golden")
    times = {}
    if rc != 0 or not out:
        return times
    for record in out.split("\x1e"):
        lines = [ln for ln in record.splitlines() if ln.strip()]
        if not lines:
            continue
        stamp, paths = lines[0], lines[1:]
        for rel in paths:
            times.setdefault(rel, stamp)
    return times


def list_goldens(list_name: str) -> list:
    """Every device that HAS a golden config, enumerated from the manifest.

    **This is the one enumerator.** Before it, enumeration and content came
    from different stores: `ai_assistant._list_golden_configs()` was
    `os.listdir(golden_configs/)` and nothing else, while
    `_load_golden_config_file()` resolved through the manifest. Every reader
    that asked "which devices have a golden?" -- the drift checker, the event
    monitor, `/templatize/report`, `check_runner`, `pipeline_builder`, the AI
    tool layer -- was answered by the deprecated store.

    The nine reference devices were therefore enumerable only because their
    pre-migration files still sat in `golden_configs/`. That coverage was
    inherited, not designed: a device onboarded AFTER the migration has a
    golden in the repo and no legacy file, so it was invisible to all of them
    -- checked by nothing, and reported by the event monitor as having no
    golden at all.

    Entries present only in the legacy store are still returned, flagged
    ``legacy``, so retiring the enumerator does not silently drop a device on
    the day it changes. :func:`legacy_only_goldens` is what reports them.

    ``saved_at`` comes from the COMMIT, not the file's mtime -- the same
    correction as the template preview, applied everywhere rather than at one
    call site.
    """
    from modules.config import get_list_data_dir
    from modules.nsot import manifest as _m

    list_dir = get_list_data_dir(list_name)
    repo = os.path.join(list_dir, "config_repo")

    times = golden_commit_times(repo)
    results, seen_names = [], set()
    # What HEAD holds, with sizes: a golden is a COMMITTED file (C104), so a
    # file on disk that no save committed is not enumerated as one.
    _rc, tree, _err = git(repo, "ls-tree", "-r", "-l", "HEAD", "--", "golden")
    committed = {}
    for line in (tree or "").splitlines():
        meta, _tab, name = line.partition("\t")
        parts = meta.split()
        if len(parts) >= 4 and parts[3].isdigit():
            committed[name] = int(parts[3])

    for identity, entry in sorted(_m.load(repo)["devices"].items(),
                                  key=lambda kv: (kv[1].get("name") or "").lower()):
        rel = entry.get("golden") or ""
        path = os.path.join(repo, rel)
        if not rel or rel.replace(os.sep, "/") not in committed:
            continue
        name = entry.get("name") or ""
        seen_names.add(name.lower())
        results.append({
            "identity":   identity,
            "hostname":   name,
            "device_ip":  entry.get("mgmt_ip", "") or name,
            "path":       path,
            "file":       os.path.basename(rel),
            "rel":        rel.replace(os.sep, "/"),
            "saved_at":   times.get(rel.replace(os.sep, "/"), ""),
            "size_bytes": committed[rel.replace(os.sep, "/")],
            "legacy":     False,
        })

    for entry in legacy_only_goldens(list_dir, seen_names):
        results.append(entry)

    return results


def legacy_only_goldens(list_dir: str, known_names: set = None) -> list:
    """Devices present in ``golden_configs/`` and NOT in the manifest.

    The deprecated store's **retirement condition**: when this returns
    nothing for every list, `_find_golden_config_file`'s header scan and the
    directory itself can go. "Deprecated" with no exit criterion never ends.
    No screen draws the number today (C980): retirement's legacy step reads
    it, and `list_goldens` appends what it returns.
    """
    import re as _re
    import time as _time

    known = {n.lower() for n in (known_names or set())}
    gdir = os.path.join(list_dir, "golden_configs")
    if not os.path.isdir(gdir):
        return []

    out = []
    for fname in sorted(os.listdir(gdir)):
        if not fname.endswith(".cfg"):
            continue
        path = os.path.join(gdir, fname)
        hostname = fname[:-4]
        device_ip = hostname
        try:
            with open(path, encoding="utf-8") as fh:
                first = fh.readline()
            # The legacy header carries an em dash. Do not "fix" it: it is what
            # the scan matches on.
            m = _re.search(r"—\s*(.+?)\s*\((\d[\d.]+)\)", first)
            if m:
                hostname = m.group(1).strip()
                device_ip = m.group(2).strip()
        except OSError:
            pass
        if hostname.lower() in known:
            continue
        stat = os.stat(path)
        out.append({
            "identity":   "",
            "hostname":   hostname,
            "device_ip":  device_ip,
            "path":       path,
            "file":       fname,
            # An mtime, and labelled as one: there is no commit behind a
            # legacy file, so this is the only timestamp that exists.
            "saved_at":   _time.strftime("%Y-%m-%d %H:%M",
                                         _time.localtime(stat.st_mtime)),
            "size_bytes": stat.st_size,
            "legacy":     True,
        })
    return out


#: Paths already warned about in this process, so a reader on a schedule (the
#: drift check, the agent's context) names a divergence once, not every pass.
_WORKTREE_WARNED: set = set()


def committed_golden(repo: str, rel: str) -> dict:
    """A golden AS COMMITTED, never as it sits on disk (C104's consumers).

    ``{"text", "commit", "source", "refused"}``. Every reader used to open the
    working-tree file, so a golden a failed or interrupted save had written,
    or one edited by hand on the host, was read as the approved golden by the
    drift check, the NetBox import, onboarding, the freshness gate and the
    agent. Now:

    * the text is ``HEAD:<rel>``, byte for byte (``git_raw``);
    * a working file that differs from it is IGNORED and named in the log,
      once per path per process, and the Git tab's status names it too;
    * a file on disk with no commit is refused, naming the path: a file
      nothing committed is not a golden;
    * the commit that last touched it must carry ``Source:``, the save path's
      trailer. Measured on the host 2026-09-27: all nine goldens' latest
      commits carry it (and ``Device-Id:``), so this refuses only a golden
      committed some other way, such as a hand ``git commit`` on the host.
    """
    rel = rel.replace(os.sep, "/")
    rc, text, _ = git_raw(repo, "show", f"HEAD:{rel}")
    if rc != 0:
        on_disk = os.path.exists(os.path.join(repo, rel))
        return {"text": None, "commit": "", "source": "",
                "refused": (f"{rel} is on disk and has never been committed; a "
                            f"file no save committed is not a golden. Capture "
                            f"the device to record it through the save path."
                            if on_disk else "")}
    rc, meta, _ = git(repo, "log", "-1",
                      "--format=%H%x1f%(trailers:key=Source,valueonly,separator=%x2C)",
                      "--", rel)
    sha, _sep, source = (meta or "").partition("\x1f")
    source = source.strip()
    _warn_if_worktree_differs(repo, rel, text)
    if not source:
        return {"text": None, "commit": sha, "source": "",
                "refused": (f"the last commit touching {rel} ({sha[:8]}) carries "
                            f"no Source: trailer, so it did not come through the "
                            f"save path. Capture the device to record it through "
                            f"that path.")}
    return {"text": text, "commit": sha, "source": source, "refused": ""}


def committed_golden_for(repo: str, entry) -> dict:
    """:func:`committed_golden` for a manifest entry: THE way a reader that
    holds an entry gets a golden. ``text`` is None with no ``refused`` when the
    entry names no committed golden. A refusal is logged by path, once per
    process, so a reader that only needs the text still leaves it visible.

    Every function that resolves a golden's path must read it through here,
    never `open()` it (tests/test_readers_use_what_is_committed.py). The first
    version of C104's fix changed one resolver and left six readers opening
    the file themselves, the deploy plan's capture among them."""
    from modules.nsot import manifest as _mf

    if not entry or not entry.get("golden"):
        return {"text": None, "commit": "", "source": "", "refused": "", "path": ""}
    rel = os.path.relpath(_mf.golden_path_for(repo, entry), repo).replace(os.sep, "/")
    record = committed_golden(repo, rel)
    record["path"] = rel
    if record["refused"] and ("refused", rel) not in _WORKTREE_WARNED:
        _WORKTREE_WARNED.add(("refused", rel))
        log.warning("repo: golden refused: %s", record["refused"])
    return record


def _warn_if_worktree_differs(repo: str, rel: str, committed_text: str) -> None:
    path = os.path.join(repo, rel)
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            on_disk = fh.read()
    except OSError:
        on_disk = None
    key = os.path.join(repo, rel)
    if on_disk != committed_text and key not in _WORKTREE_WARNED:
        _WORKTREE_WARNED.add(key)
        log.warning("repo: %s differs from its commit on disk; the committed "
                    "version is what every reader uses", rel)


def golden_at(repo: str, hostname: str, ref: str):
    """The golden config for *hostname* as of *ref*."""
    rel = f"golden/{_safe_name(hostname)}.cfg"
    rc, out, _ = git(repo, "show", f"{ref}:{rel}")
    return out if rc == 0 else None


def list_baselines(repo: str) -> list:
    """Network-wide restore points, newest first."""
    # `git tag --format` does not expand %x1f — that is a `git log` feature —
    # so use a literal separator that cannot occur in a ref name or subject.
    sep = "@@|@@"
    rc, out, _ = git(repo, "tag", "--list", "baseline/*",
                     f"--format=%(refname:short){sep}%(creatordate:iso-strict){sep}%(subject)")
    if rc != 0 or not out:
        return []
    from modules.nsot.record_exceptions import WITHDRAWN_BASELINES, withdrawn_baseline

    baselines, present = [], set()
    for line in (out or "").splitlines() if rc == 0 else []:
        parts = line.split(sep)
        if len(parts) >= 3:
            commit = git(repo, "rev-parse", f"{parts[0]}^{{commit}}")[1].strip()
            present.add(commit)
            baselines.append({"tag": parts[0], "created": parts[1], "subject": parts[2],
                              "commit": commit, "withdrawn": withdrawn_baseline(commit),
                              "deleted": False,
                              **_baseline_claim(repo, parts[0]),
                              **_baseline_recorded(repo, commit)})
    # A withdrawn baseline whose tag is gone is drawn as that, where it was:
    # a row that vanished would read as a restore point that never existed.
    for sha, w in WITHDRAWN_BASELINES.items():
        if sha not in present and git(repo, "cat-file", "-e", f"{sha}^{{commit}}")[0] == 0:
            created = git(repo, "log", "-1", "--format=%aI", sha)[1].strip()
            baselines.append({"tag": w["tag"], "created": created, "subject": "",
                              "commit": sha, "withdrawn": w, "deleted": True})
    # Newest first; the tag's own UTC name breaks a tie between tags made in
    # the same second.
    return sorted(baselines, key=lambda b: (b["created"], b["tag"]), reverse=True)


def _baseline_recorded(repo: str, commit: str) -> dict:
    """What the baseline's own commit says it EARNED (7.2's `Baseline:` and
    C89's `Intent-Match:` trailers). A baseline taken before those were
    recorded says nothing, and is drawn as "not recorded", never as fine: its
    tag was taken on coverage alone, and the newest such tag on the host holds
    a device broken by hand (C70)."""
    _rc, body, _ = git(repo, "log", "-1", "--format=%B", commit)
    decision = intent = ""
    for line in (body or "").splitlines():
        if line.startswith("Baseline: "):
            decision = line[len("Baseline: "):].strip()
        elif line.startswith("Intent-Match: "):
            intent = line[len("Intent-Match: "):].strip()
    if not decision:
        return {"decision": "unrecorded", "intent_match": intent,
                "decision_detail": ("taken before baselines recorded what they earned: "
                                    "nothing says every device was at its committed intent"
                                    + (f" (Intent-Match: {intent})" if intent else ""))}
    return {"decision": "earned" if decision == "earned" else "denied",
            "intent_match": intent, "decision_detail": decision}


def withdrawn_ref(repo: str, ref: str):
    """The withdrawal recorded for the commit *ref* names, or None. The
    restore routes refuse a withdrawn baseline, whichever screen asked."""
    from modules.nsot.record_exceptions import withdrawn_baseline

    rc, sha, _ = git(repo, "rev-parse", f"{ref}^{{commit}}")
    return withdrawn_baseline(sha.strip()) if rc == 0 else None


def device_restore_points(repo: str, hostname: str) -> list:
    """Where ONE device can be restored from, newest first (C80, 7.1 step 5).

    Its golden now (``HEAD``), its own golden tags, and every baseline that
    holds a golden for it. A baseline predating the device is not a restore
    point for it: re-applying it would leave the device exactly as it is, so
    offering it would be a choice that does nothing. Each point says which
    kind it is and, for a baseline, which claim the baseline makes.

    ONLY THIS DEVICE'S (C1332): a point at or before the newest retirement of
    its NAME (an ancestor of that retire commit) is the retired device's, and a
    new device of the name is never offered it, whatever its tag is called. The
    retirement also archives the old device's tags out of ``golden/`` (retire's
    ``tags`` step); this holds for a tag fetched back or a baseline as well."""
    from modules.nsot.retire import retirements_in

    sep = "@@|@@"
    name = _safe_name(hostname)
    cut = retirements_in(repo).get((hostname or "").lower())

    def current(ref: str) -> bool:
        return not cut or git(repo, "merge-base", "--is-ancestor", ref, cut["sha"])[0] != 0

    points = [{"ref": "HEAD", "kind": "head", "created": "",
               "subject": "its golden now"}]
    rc, out, _ = git(repo, "tag", "--list", f"golden/{name}/*",
                     f"--format=%(refname:short){sep}%(creatordate:iso-strict){sep}%(subject)")
    own = []
    for line in (out.splitlines() if rc == 0 else []):
        parts = line.split(sep)
        if len(parts) >= 3 and current(parts[0]):
            own.append({"ref": parts[0], "kind": "device", "created": parts[1],
                        "subject": parts[2]})
    for b in list_baselines(repo):
        if b["deleted"] or b["withdrawn"]:
            continue    # a withdrawn restore point is not offered (C70)
        if name in devices_at(repo, b["tag"]) and current(b["tag"]):
            own.append({"ref": b["tag"], "kind": "baseline", "created": b["created"],
                        "subject": b["subject"], "claim": b["claim"],
                        "claim_detail": b["claim_detail"]})
    return points + sorted(own, key=lambda p: p["created"], reverse=True)


def later_saves(repo: str, ref: str, paths: dict) -> dict:
    """The saves of each device's golden committed after *ref*, which re-applying *ref* takes
    back (C1455, C1456): ``{device: {"count": N, "newest": {"sha", "when"}}}`` for *paths*
    (``{device: golden path in the repo}``), the newest by its commit and time (never its
    subject, which a fleet save words for the fleet, C408). ONE
    ``git log`` over every path, so a fleet's re-apply reads once, never per device. A device
    with no later save is absent; a failed read answers ``{}``, which draws nothing."""
    paths = {d: p for d, p in (paths or {}).items() if p}
    if not ref or ref == "HEAD" or not paths:
        return {}
    sep = "@@|@@"
    rc, out, _err = git(repo, "log", f"--format={sep}%h{sep}%cI", "--name-only",
                        f"{ref}..HEAD", "--", *sorted(set(paths.values())))
    if rc != 0:
        return {}
    by_path = {}
    for p, d in ((p, d) for d, p in paths.items()):
        by_path.setdefault(p, []).append(d)
    found, commit = {}, None
    for line in out.splitlines():
        if line.startswith(sep):
            parts = line.split(sep)
            commit = {"sha": parts[1], "when": parts[2]} if len(parts) >= 3 else None
            continue
        for d in by_path.get(line.strip(), []) if commit else []:
            row = found.setdefault(d, {"count": 0, "newest": commit})   # git log: newest first
            row["count"] += 1
    return found


def _baseline_claim(repo: str, tag: str) -> dict:
    """WHICH CLAIM a baseline makes (register E7), from its own message.

    A baseline written before E7 carries no `Claim:` line and can only have
    captured configuration, so it reads "configured": the weaker claim, drawn
    as that, never implying the stronger. ``claim_detail`` says why."""
    from modules.nsot.golden_state import CONFIGURED, WORKING

    _rc, body, _ = git(repo, "tag", "-l", "--format=%(contents)", tag)
    for line in (body or "").splitlines():
        if line.startswith("Claim: "):
            text = line[len("Claim: "):]
            working = text.startswith(WORKING)
            return {"claim": WORKING if working else CONFIGURED, "claim_detail": text}
    return {"claim": CONFIGURED,
            "claim_detail": "taken before baselines recorded an operational "
                            "snapshot: configuration only"}


def devices_at(repo: str, ref: str) -> list:
    """Device names with a golden config at *ref*."""
    rc, out, _ = git(repo, "ls-tree", "--name-only", f"{ref}:golden")
    if rc != 0 or not out:
        return []
    return [os.path.splitext(n)[0] for n in out.splitlines() if n.endswith(".cfg")]


def add_ci_note(repo: str, sha: str, job: str, build: int, result: str,
                url: str = "") -> dict:
    """Attach CI evidence to the exact commit it validated (``refs/notes/ci``)."""
    note = f"job={job}\nbuild={build}\nresult={result}\nurl={url}\n"
    with repo_lock(repo):
        rc, _, err = git(repo, "notes", "--ref=ci", "add", "-f", "-m", note, sha)
    if rc != 0:
        return {"ok": False, "error": err}
    return {"ok": True}


def get_ci_note(repo: str, sha: str):
    rc, out, _ = git(repo, "notes", "--ref=ci", "show", sha)
    if rc != 0 or not out:
        return None
    note = {}
    for line in out.splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            note[key.strip()] = value.strip()
    return note
