"""nsot/templates_repo.py

The per-network template library, living in the list's NSoT repo under
``config_repo/templates/``.

Built-in seeds ship in ``modules/nsot/templates/``. Seeding **copies** them into
the repo on first use; it never moves them, so the built-ins stay available as a
reference and Phase 3a's fleet tests keep running against them.

Templates are **per-platform**, not per-device. A per-device template is a
config file with extra steps — it defeats the point of templatising. Per-device
divergence belongs in ``host_vars``, and the one legitimate exception (a device
that genuinely needs different structure) is an explicit override in
``bindings.yml``.

``bindings.yml`` stores only the mapping:

```yaml
platforms:
  cisco_ios:   cisco_ios/base.j2
  cisco_iosxe: cisco_iosxe/base.j2
overrides:
  s3: cisco_ios/core-switch.j2
```

It deliberately does **not** store the resolved device list. That list is
computed from the manifest on demand: a stored copy drifts from the manifest and
then the two disagree silently, which is precisely the class of bug this project
keeps finding.
"""

import logging
import os
import shutil
from modules import yaml_load
from modules import filestore

log = logging.getLogger(__name__)

BUILTIN_ROOT = os.path.join(os.path.dirname(__file__), "templates")
TEMPLATES_REL = "templates"
BINDINGS_FILE = "bindings.yml"

DEFAULT_BINDINGS = {
    "platforms": {"cisco_ios": "cisco_ios/base.j2",
                  "cisco_iosxe": "cisco_iosxe/base.j2"},
    "overrides": {},
}


def templates_dir(repo: str) -> str:
    """Where the network's templates live. PURE: resolving it creates nothing.

    It called `os.makedirs()`, so an onboarding PLAN (a read, whose own test
    is named "plan creates nothing") created `templates/` in the target list
    (found 2026-09-26, the suite's first pristine run). The writers create it
    when they write: `seed_templates`, `write_template`, `save_bindings`.
    """
    return os.path.join(repo, TEMPLATES_REL)


def bindings_path(repo: str) -> str:
    return os.path.join(templates_dir(repo), BINDINGS_FILE)


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

def builtin_platforms() -> list:
    if not os.path.isdir(BUILTIN_ROOT):
        return []
    return sorted(d for d in os.listdir(BUILTIN_ROOT)
                  if os.path.isdir(os.path.join(BUILTIN_ROOT, d)))


def seed_paths() -> set:
    """Every path, relative to ``templates/``, the seed library provides: each platform's
    templates, the shared macro file and the bindings. What a "seed library" commit may
    carry, and nothing else (C345: an untracked file there is not seeding's)."""
    out = {"_common.j2", BINDINGS_FILE}
    for plat in builtin_platforms():
        src_dir = os.path.join(BUILTIN_ROOT, plat)
        if os.path.isdir(src_dir):
            out.update(f"{plat}/{n}" for n in os.listdir(src_dir) if n.endswith(".j2"))
    return out


def seed_templates(repo: str, platform: str = "", overwrite: bool = False) -> dict:
    """Copy built-in seed templates into the repo. Idempotent.

    Existing files are left alone unless *overwrite* is set, so seeding can
    never silently discard an operator's edits.
    """
    root = templates_dir(repo)
    filestore.make_dirs(root)        # a writer: it creates what it seeds
    copied, skipped = [], []

    platforms = [platform] if platform else builtin_platforms()
    for plat in platforms:
        src_dir = os.path.join(BUILTIN_ROOT, plat)
        if not os.path.isdir(src_dir):
            continue
        dst_dir = os.path.join(root, plat)
        filestore.make_dirs(dst_dir)
        for name in sorted(os.listdir(src_dir)):
            if not name.endswith(".j2"):
                continue
            src, dst = os.path.join(src_dir, name), os.path.join(dst_dir, name)
            rel = f"{plat}/{name}"
            if os.path.exists(dst) and not overwrite:
                skipped.append(rel)
                continue
            shutil.copy2(src, dst)
            copied.append(rel)

    # The shared macro file lives at the root of the template tree.
    shared = os.path.join(BUILTIN_ROOT, "_common.j2")
    shared_dst = os.path.join(root, "_common.j2")
    if os.path.exists(shared) and (overwrite or not os.path.exists(shared_dst)):
        shutil.copy2(shared, shared_dst)
        copied.append("_common.j2")

    if not os.path.exists(bindings_path(repo)):
        save_bindings(repo, DEFAULT_BINDINGS)
        copied.append(BINDINGS_FILE)

    log.info("templates: seeded %d file(s) into %s (%d already present)",
             len(copied), root, len(skipped))
    return {"ok": True, "copied": copied, "skipped": skipped}


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def list_templates(repo: str) -> list:
    root = templates_dir(repo)
    found = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in sorted(filenames):
            if not name.endswith(".j2"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
            found.append({"path": rel,
                          "size": os.path.getsize(os.path.join(dirpath, name))})
    return sorted(found, key=lambda t: t["path"])


def read_template(repo: str, rel_path: str):
    full = _safe_join(repo, rel_path)
    if full is None or not os.path.isfile(full):
        return None
    with open(full, encoding="utf-8") as fh:
        return fh.read()


def committed_blob(repo: str, rel_path: str) -> str:
    """The git blob of *rel_path* at HEAD, or "" when it is not committed.

    The editor's BASE (CONCURRENCY_AUDIT R14), as `hostvars.committed_blob` is intent's (R2):
    the editor's open hands it out with the text, the save sends it back, and a save whose
    base is no longer HEAD's is refused instead of writing over another person's commit."""
    from modules.nsot.repo import git

    if _safe_join(repo, rel_path) is None:
        return ""
    rc, out, _ = git(repo, "rev-parse", "--verify", "-q", f"HEAD:{TEMPLATES_REL}/{rel_path}")
    return out if rc == 0 and out else ""


def last_commit(repo: str, rel_path: str) -> dict:
    """The newest commit that changed *rel_path*: short sha, time, actor and subject, or {}."""
    from modules.nsot.repo import git

    rc, out, _ = git(repo, "log", "-1",
                     "--format=%h%x1f%cI%x1f%(trailers:key=Actor,valueonly)%x1f%s",
                     "--", f"{TEMPLATES_REL}/{rel_path}")
    parts = out.split("\x1f") if rc == 0 and out else []
    if len(parts) < 4:
        return {}
    return {"commit": parts[0], "at": parts[1], "by": parts[2].strip(), "subject": parts[3]}


def write_template(repo: str, rel_path: str, content: str) -> dict:
    """Write a template after a Jinja syntax check. Does not commit."""
    full = _safe_join(repo, rel_path)
    if full is None:
        return {"ok": False, "error": "Invalid template path"}

    ok, error = check_syntax(content)
    if not ok:
        return {"ok": False, "error": error}

    filestore.make_dirs(os.path.dirname(full))
    from modules.filestore import write_atomic
    # Replaced atomically (R14): a render reading it mid-write saw a truncated template.
    write_atomic(full, content, newline="\n", tmp_dir=_outside(repo))
    return {"ok": True, "path": rel_path}


def check_syntax(content: str) -> tuple:
    """Parse a template without rendering it. Returns ``(ok, error)``."""
    from jinja2 import Environment, StrictUndefined, TemplateSyntaxError
    try:
        Environment(undefined=StrictUndefined, trim_blocks=True).parse(content)
        return True, ""
    except TemplateSyntaxError as exc:
        return False, f"line {exc.lineno}: {exc.message}"
    except Exception as exc:                  # noqa: BLE001
        return False, str(exc)


def _safe_join(repo: str, rel_path: str):
    """Resolve *rel_path* inside the template tree, refusing traversal."""
    root = os.path.abspath(templates_dir(repo))
    full = os.path.abspath(os.path.join(root, rel_path))
    if not full.startswith(root + os.sep):
        log.warning("templates: refused path outside the template tree: %r", rel_path)
        return None
    if not full.endswith((".j2", ".yml")):
        return None
    return full


# ---------------------------------------------------------------------------
# Bindings
# ---------------------------------------------------------------------------

class BindingsUnreadable(ValueError):
    """`bindings.yml` exists and cannot be read (CONCURRENCY_AUDIT R14)."""


def load_bindings(repo: str) -> dict:
    """The bindings: the defaults when the file is ABSENT; `BindingsUnreadable` when it exists
    and cannot be read (R14: that read as the defaults, so a read during a write, or a damaged
    file, rendered a device through the wrong template, silently)."""
    import yaml

    path = bindings_path(repo)
    if not os.path.exists(path):
        return {k: dict(v) for k, v in DEFAULT_BINDINGS.items()}
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml_load.safe_load(fh) or {}
        if not isinstance(data, dict):
            raise ValueError("not a mapping")
    except Exception as exc:                  # noqa: BLE001
        log.error("templates: unreadable bindings (%s)", exc)
        raise BindingsUnreadable(
            f"templates/bindings.yml could not be read ({type(exc).__name__}: {exc}), so no "
            "template is chosen for any device: the defaults would be a guess. Repair the file "
            "(its last committed version is in history), then try again") from exc
    return {"platforms": dict(data.get("platforms") or {}),
            "overrides": dict(data.get("overrides") or {})}


def _outside(repo: str) -> str:
    """Beside the repository, on its filesystem: a write's temp file goes there (C345)."""
    return os.path.dirname(os.path.abspath(repo))


def save_bindings(repo: str, bindings: dict) -> dict:
    import yaml

    payload = {"platforms": dict(bindings.get("platforms") or {}),
               "overrides": dict(bindings.get("overrides") or {})}
    path = bindings_path(repo)
    filestore.make_dirs(os.path.dirname(path))
    from modules.filestore import write_atomic
    # Replaced atomically (R14): a render reading it mid-write saw a truncated file.
    write_atomic(path, yaml.safe_dump(payload, sort_keys=True, default_flow_style=False),
                 newline="\n", tmp_dir=_outside(repo))
    return {"ok": True}


def template_for_device(repo: str, device: str, platform: str) -> str:
    """The template governing *device*: an override, else its platform's."""
    bindings = load_bindings(repo)
    override = bindings["overrides"].get(device)
    if override:
        return override
    return bindings["platforms"].get(platform, f"{platform}/base.j2")


def devices_for_template(repo: str, rel_path: str) -> list:
    """Devices currently bound to *rel_path*.

    Computed from the manifest every time. Never persisted: a stored device
    list drifts from the manifest and then the two disagree silently.
    """
    from modules.nsot import manifest as _manifest

    bindings = load_bindings(repo)
    devices = []
    for identity, entry in _manifest.load(repo)["devices"].items():
        name = entry.get("name", "")
        if not name:
            continue
        platform = _platform_slug(entry.get("platform", ""))
        bound = bindings["overrides"].get(name) or bindings["platforms"].get(
            platform, f"{platform}/base.j2")
        if bound == rel_path:
            devices.append({"device": name, "identity": identity,
                            "platform": platform})
    return sorted(devices, key=lambda d: d["device"])


def _platform_slug(platform: str) -> str:
    """Map a NetBox platform slug to the parser platform the templates key on."""
    from modules.nsot.parsers import REGISTRY
    cls = REGISTRY.get((platform or "").strip().lower())
    # No `cisco_ios` default (C452): an unknown platform binds to no template.
    return cls.platform if cls else (platform or "")


def render_source(repo: str, device: str, platform: str) -> dict:
    """THE one answer to "which template renders this device" (C239):
    ``{"root", "template", "name", "from"}``, the device's BOUND template in
    this network's library. Every render of a device's intent or capture takes
    its root and name from here, and a scan fails on one that does not.

    C239: the deploy plan rendered through the network's library while the
    intent editor's previews, bulk intent and the template preview rendered
    through the BUILT-IN seeds, and restore validation through the built-in
    `base.j2` whatever the device was bound to. So a template edited in the
    library was what deployed and not what the editor showed.

    A network whose library does not hold the bound template (never seeded)
    renders through the built-in seeds, and says so: ``from`` is
    ``"built-in"`` with ``why``. A deploy then refuses on approval, which is
    asked of the library alone."""
    from modules.nsot import roundtrip

    rel = template_for_device(repo, device, platform)
    root = templates_dir(repo)
    name = os.path.basename(rel)
    if os.path.isfile(os.path.join(root, rel)):
        return {"root": root, "template": rel, "name": name, "from": "library"}
    log.warning("templates: %s is not in %s's library; rendering %s through the built-in seeds",
                rel, repo, device)
    return {"root": roundtrip.TEMPLATE_ROOT, "template": rel, "name": name, "from": "built-in",
            "why": f"{rel} is not in this network's template library"}


# ---------------------------------------------------------------------------
# Seed status: has the SHIPPED template moved since this network's copy?
# ---------------------------------------------------------------------------

#: The four answers (OPEN_FINDINGS C6). **"edited" is not a defect**: a
#: network may change a template deliberately, and a tool that reports that
#: as a problem gets ignored. The one that asks for attention is "stale" --
#: the shipped template changed and this network's copy did not -- and
#: "edited_and_stale", where both moved and a person has to merge.
SEED_STATES = ("current", "stale", "edited", "edited_and_stale")

#: When history cannot answer. Named, never folded into one of the four.
SEED_UNCLASSIFIED = ("absent", "no_shipped_history", "no_common_base",
                     "not_classified")


def _git_ro(cwd: str, *args) -> tuple:
    """Read-only git, deliberately NOT `repo.git()`: that tops up
    `.gitignore` on every call, which is right for a config repo and wrong
    for the application checkout this also reads."""
    import subprocess

    try:
        p = subprocess.run(["git", "-C", cwd, *args], capture_output=True,
                           text=True, timeout=30)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _git_list_repo(repo: str, *args) -> tuple:
    """`_git_ro` on a LIST's repository: read-only too (no `.gitignore` top-up), but pinned
    to *repo* (`repo.run_git`, C931), never the repository a folder with no `.git` sits in."""
    import subprocess

    from modules.nsot.repo import run_git

    try:
        p = run_git(repo, *args, timeout=30)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _blob_of_file(path: str) -> str:
    """The git blob id of *path*'s raw bytes.

    ABSOLUTE, and with no filters. Measured live: `git -C <dir> hash-object
    <relative path>` resolves the path from inside <dir>, doubles it, fails,
    and returns "" -- so every file compared unequal and the whole library
    read `edited_and_stale` while two files were byte-identical to shipped.
    The tests passed, because they only ever passed absolute paths.
    `--no-filters` keeps a repository's `.gitattributes` from changing what
    is hashed."""
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        return ""
    rc, out, _ = _git_ro(os.path.dirname(path), "hash-object", "--no-filters",
                         path)
    return out if rc == 0 else ""


def _history(cwd: str, rel: str, git=None) -> list:
    """``[(commit, iso date, blob)]`` for *rel*, newest first; commits where
    the path did not exist are skipped. *git*: `_git_ro` (the application's checkout) unless
    given; a list's repository passes `_git_list_repo`."""
    git = git or _git_ro
    rc, out, _ = git(cwd, "log", "--format=%H %cI", "--", rel)
    if rc != 0:
        return []
    rows = []
    for line in out.splitlines():
        commit, _, date = line.partition(" ")
        rc, blob, _ = git(cwd, "rev-parse", "--verify", "-q", f"{commit}:{rel}")
        if rc == 0 and blob:
            rows.append((commit, date, blob))
    return rows


def _shipped_files(builtin_root: str) -> list:
    out = []
    for base, _dirs, files in os.walk(builtin_root):
        for name in files:
            if name.endswith(".j2"):
                out.append(os.path.relpath(os.path.join(base, name),
                                           builtin_root).replace(os.sep, "/"))
    return sorted(out)


def library_signature(root: str = "") -> str:
    """A cheap identity of a template library as it is on disk (every file's path, size and
    modification time), for caching what its templates render (C565); "" when unreadable."""
    import hashlib

    root = root or BUILTIN_ROOT
    parts = []
    try:
        for dirpath, _dirs, files in os.walk(root):
            for f in sorted(files):
                p = os.path.join(dirpath, f)
                st = os.stat(p)
                parts.append(f"{os.path.relpath(p, root)}:{st.st_size}:{st.st_mtime_ns}")
    except OSError:
        return ""
    return hashlib.sha256("\n".join([root] + sorted(parts)).encode()).hexdigest()[:16]


def behind_shipped(repo: str) -> list:
    """The network's templates that are not today's shipped file, each ``{"path", "state"}``
    (`seed_status`'s stale, edited_and_stale or unclassified), to say WHY a template may not
    render what the shipped one does. ``[]`` when every seeded file is current or edited."""
    report = seed_status(repo)
    out = [{"path": f["path"], "state": f["state"]} for f in report.get("files") or []
           if f["state"] in ("stale", "edited_and_stale")]
    return out


def seed_status(repo: str, builtin_root: str = "") -> dict:
    """Classify every seeded template in *repo* against the shipped one.

    **Read-only, and needs no record that does not already exist.** Git holds
    both histories: the application's (every shipped version of each file)
    and the network's (every version its copy has been). For each file:

    * ``current`` -- the network copy IS today's shipped file;
    * ``stale`` -- it is an OLDER shipped version, unedited: the shipped fix
      has not reached this network;
    * ``edited`` -- it matches no shipped version, and the shipped file has
      not moved since the version it was last in step with. Deliberate local
      change; nothing to do;
    * ``edited_and_stale`` -- edited here AND the shipped file moved since:
      a merge a person has to make.

    Where history cannot answer, the file is ``unclassified`` with the
    reason, never guessed into one of the four.
    """
    builtin_root = builtin_root or BUILTIN_ROOT
    rc, app_root, err = _git_ro(builtin_root, "rev-parse", "--show-toplevel")
    report = {"ok": True, "reason": "", "files": [], "unclassified": []}
    if rc != 0:
        report.update(ok=False, reason=(
            "the application is not a git checkout, so no shipped version "
            f"but today's is known: {err or 'no repository'}"))
    tdir = templates_dir(repo)

    for rel in _shipped_files(builtin_root):
        shipped_path = os.path.join(builtin_root, rel)
        net_path = os.path.join(tdir, rel)
        entry = {"path": rel}
        if not os.path.exists(net_path):
            report["unclassified"].append({**entry, "state": "absent",
                "reason": "not seeded into this network yet; the Templates "
                          "tab seeds missing files when it loads"})
            continue
        shipped_now = _blob_of_file(shipped_path)
        mine = _blob_of_file(net_path)
        if mine and mine == shipped_now:
            report["files"].append({**entry, "state": "current"})
            continue
        if not report["ok"]:
            report["unclassified"].append({**entry,
                "state": "no_shipped_history", "reason": report["reason"]})
            continue
        app_rel = os.path.relpath(shipped_path, app_root).replace(os.sep, "/")
        shipped = {}
        for commit, date, blob in _history(app_root, app_rel):
            shipped.setdefault(blob, (commit, date))   # newest commit wins
        if mine in shipped:
            commit, date = shipped[mine]
            report["files"].append({**entry, "state": "stale",
                "detail": f"this network has the shipped version of "
                          f"{commit[:8]} ({date}); the shipped file has "
                          "changed since and the change has not reached it"})
            continue
        base = next(((c, d, b) for c, d, b in
                     _history(repo, f"templates/{rel}", git=_git_list_repo)
                     if b in shipped), None)
        if base is None:
            report["unclassified"].append({**entry, "state": "no_common_base",
                "reason": "no version of this network's copy ever equalled a "
                          "shipped version, so whether the shipped file moved "
                          "since cannot be said"})
            continue
        s_commit, s_date = shipped[base[2]]
        if base[2] == shipped_now:
            report["files"].append({**entry, "state": "edited",
                "detail": f"changed here (last in step with shipped "
                          f"{s_commit[:8]}); the shipped file has not moved "
                          "since -- a deliberate local change, nothing to do"})
        else:
            report["files"].append({**entry, "state": "edited_and_stale",
                "detail": f"changed here since it matched shipped "
                          f"{s_commit[:8]} ({s_date}), AND the shipped file "
                          "has changed since then -- a person has to merge"})

    report["unclassified"].append({
        "path": BINDINGS_FILE, "state": "not_classified",
        "reason": "seeded from a code constant (DEFAULT_BINDINGS), not a "
                  "file, and bindings are per-network by design"})
    return report
