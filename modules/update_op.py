"""UPDATE: the app updates itself from the GUI (NSOT_STAGE7_PLAN "The tool
updates itself"; docs/UPDATE.md). The app's half, which holds NO privilege.

- THE PREVIEW is what the `app-pushed` reader stored: the running commit, the
  target (origin/main), the commits between, the target's CI verdict by
  `nmas-deploy`'s own gate, the `Host-Step:` trailers, whether the checkout is
  clean, and whether the root-owned updater is installed as it should be. No
  page load fetches or asks GitHub.
- THE CONFIRM is bound to a hash of what the preview showed; the apply
  recomputes it from the same stored value and refuses a preview that moved.
- THE APPLY writes a REQUEST file and nothing else: target, the commit it
  runs, the verified person, the time, the host steps they said are done. The
  root-owned `nmas-update` (started by `nmas-update.path`) re-checks all of it
  itself, CI included, so the most a request can do is run a commit CI passed.
- THE OUTCOME is the updater's record (/var/lib/nmas-update/outcome.json),
  read on the next page load: updated, refused, rolled back, rollback failed.

A person's operation (gate `confirm`, which requires a person): CI decides
WHAT can run, the person decides WHEN.
"""

import calendar
import hashlib
import json
import logging
from modules import words as W
import os
import stat
import time

from modules import config

log = logging.getLogger(__name__)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUEST_DIR = os.path.join(config.DATA_DIR, "update", "requests")
STAGING_DIR = os.path.join(config.DATA_DIR, "update", "staging")
STATE_DIR = "/var/lib/nmas-update"
AUDIT = os.path.join(config.DATA_DIR, "update_requests.jsonl")

#: What the one-time install puts on the host, each root-owned and not
#: writable by the service user: (name, installed path, the repository file it
#: is a copy of, or None for a rendered unit).
INSTALLED = (
    ("the updater", "/usr/local/sbin/nmas-update", "deploy/update/nmas-update"),
    ("the updater's copy of the CI gate", "/usr/local/lib/nmas-update/nmas-deploy",
     "scripts/nmas-deploy"),
    ("the path unit", "/etc/systemd/system/nmas-update.path", None),
    ("the service unit", "/etc/systemd/system/nmas-update.service", None),
)

#: The updater's own bound (deploy/update/nmas-update UP_BOUND_S), stated for
#: the waiting page: the new version, then a rollback, each within it.
UP_BOUND_S = 120

#: The service's TimeoutStartSec: past it the updater cannot still be running,
#: so a page still waiting says the updater has not reported.
UPDATER_TIMEOUT_S = 15 * 60

#: The stepper, in order: the page's two steps (the request written, the
#: updater started), the UPDATER's own step keys (deploy/update/nmas-update
#: STEPS, which its record names while it runs; a test holds the two equal),
#: and the end state.
STEPS = (("request", "Request written"), ("started", "Updater started"),
         ("checkout", "Checkout checked: no local changes"), ("fetch", "Fetched origin"),
         ("ci", "CI re-checked for the target"), ("loops", "No SDN loop running"),
         ("move", "Checkout moved to <target>"),
         ("restart", "Restarting the app"), ("wait", "Waiting for the new version"),
         ("ready", "Waiting for <target> to be ready"),
         ("smoke", "Pages checked on <target>"), ("running", "Running <target>"))

#: Their stages on the card (`run_stepper.card`'s *declared*, C3163): asked, what is checked
#: before anything moves, the move and the app's restart, the new version's own checks, the end.
STAGES = (("asked", "Asked", ("request", "started")),
          ("checked", "Checked", ("checkout", "fetch", "ci", "loops")),
          ("moving", "Moving", ("move", "restart", "wait")),
          ("checking", "Checking it", ("ready", "smoke")),
          ("done", "Done", ("running",)))

#: How long the updater and `nmas-deploy` wait for the running target to say `ready`
#: (C2514; `nmas-deploy` READY_BOUND_S, about 2.5x the ~40 s the host's first pages waited on
#: 2026-11-04): stated for the page and Needs attention, which never ask the gate.
READY_BOUND_S = 100

#: `nmas-deploy`'s exit code for a release that runs and is not ready (its NOT_READY).
DEPLOY_NOT_READY = 11


def run_card(target: str) -> dict:
    """STEPS on THE stepper (`run_stepper`) under their `STAGES`, every step waiting: the
    page's script sets each one's state, and each stage's, from the updater's record (static/js/nmas_update.js), since the app itself
    restarts part way through and cannot redraw it."""
    from modules import run_stepper as RS
    short = (target or "")[:10] or "?"
    steps = [RS.step(k, w.replace("<target>", short), "waiting") for k, w in STEPS]
    return RS.card([RS.row("This server", "waiting", steps, device=False)],
                   label="Update progress", key="update-run", declared=STAGES)


#: The ONE lock a terminal deploy and the updater both take (C242): whoever
#: holds it moves the checkout; the other refuses by name. In the checkout's
#: data/, so the service user can create it and root opens it read-only.
LOCK = os.path.join(config.DATA_DIR, "update", "lock")

#: UPDATE WHEN CI PASSES (the operator, 2026-09-30): a person confirms the
#: update while CI is still checking the release, and the app requests it the
#: moment CI passes. Recorded here, released by the `app-pushed` reader after
#: each read (every 300 s, `app_pushed.INTERVAL_SECONDS`, or on Check again),
#: never by a timer of its own. The request it writes is the person's, bound
#: to the ONE commit they chose (C436): a newer push neither replaces nor ends
#: it; a failed or cancelled CI for that commit, the commit leaving
#: origin/main, or any other gate failing ends the wait in words, and nothing
#: is updated.
DEFERRED = os.path.join(config.DATA_DIR, "update", "deferred.json")
DEFERRED_OUTCOME = os.path.join(config.DATA_DIR, "update", "deferred_outcome.json")
#: nmas-deploy's own audit (one row per run), read for "the last update" by
#: the terminal route.
DEPLOY_AUDIT = os.path.join(config.DATA_DIR, "deploy_audit.jsonl")

#: How long a wait lasts: 2.5x CI's job bound (10 min in ci.yml, itself 2.7x
#: the slowest measured job, 224 s), because a run can queue before it starts.
DEFER_BOUND_S = 1500

#: CI's verdict, in a person's words. nmas-deploy's own sentence names the run
#: and tells a TERMINAL user to run `nmas-deploy --wait`; on this page the
#: button waits instead, so that sentence is the cause on hover, never the line.
CI_PERSON = {
    "verified": "CI passed this release",
    "pending": ("CI is still checking this release (a check takes about 4 minutes here). "
                "You can confirm now, and it updates when CI passes"),
    # Never a promise the tool cannot keep (the operator, 2026-10-01): it does
    # not know that the next release fixes anything.
    "failed": "CI failed for this release: it will not be installed. A fix needs a new release",
    "cancelled": "CI's check of this release was stopped, usually because a newer release "
                 "replaced it: check again for the newer one",
    "could_not_ask": "CI could not be asked about this release just now; Check again asks once more",
}

OUTCOME_WORDS = {
    "updated": "updated",
    "updated_partly": ("updated, but not every unit that runs the checkout restarted: the one "
                       "named still runs the code it started with"),
    "refused": "refused: nothing was changed",
    "rolled_back": "rolled back: the new version did not come up, the previous one runs again",
    "rollback_failed": "ROLLBACK FAILED: neither the new version nor the previous one came up",
    "not_ready": ("FAILED, NOT READY: the new version runs and could not serve within the "
                  "bound; it was not rolled back (Needs attention offers the rollback)"),
    "failed": "failed: the updater stopped with an error",
    "running": "running",
}


# ---------------------------------------------------------------------------
# What the updater recorded
# ---------------------------------------------------------------------------

def _read_json(path: str) -> dict:
    """``{"state": absent|unreadable|ok, "value"|"error"}``."""
    if not os.path.exists(path):
        return {"state": "absent"}
    try:
        with open(path, encoding="utf-8") as fh:
            return {"state": "ok", "value": json.load(fh)}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "error": f"{type(exc).__name__}: {exc}"}


def outcome() -> dict:
    """The updater's latest record, as it wrote it; absent before any run."""
    return _read_json(os.path.join(STATE_DIR, "outcome.json"))


def history(limit: int = 10) -> dict:
    """The updater's records, newest first: its newest *limit* (None: every one)."""
    path = os.path.join(STATE_DIR, "history.jsonl")
    if not os.path.exists(path):
        return {"state": "absent", "rows": []}
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
        kept = lines if limit is None else lines[-limit:]
        return {"state": "ok", "rows": [json.loads(l) for l in kept if l.strip()][::-1]}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}


def lock_holder() -> str:
    """"" when nothing holds the shared lock (C242), else who might: a
    terminal deploy or the updater. Asked without creating anything: no lock
    file means nobody has ever taken it, so nobody holds it now."""
    import fcntl

    try:
        fd = os.open(LOCK, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return ""
    except OSError as exc:
        return f"the lock could not be opened ({exc.strerror}), so whether one runs is unknown"
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return ""
    except BlockingIOError:
        return "a terminal deploy (nmas-deploy) or the updater is moving the checkout now"
    finally:
        os.close(fd)


def pending() -> list:
    """Request files the updater has not taken yet."""
    try:
        return sorted(n for n in os.listdir(REQUEST_DIR) if n.endswith(".json"))
    except FileNotFoundError:
        return []


# ---------------------------------------------------------------------------
# The install: root-owned, and not writable by this process's user
# ---------------------------------------------------------------------------

def _sha(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def install_state(root: str = ROOT, installed=INSTALLED, active=None, self_test=None) -> dict:
    """``{"state": ok|not_installed|writable|cannot_run|differs|inactive, "files": [...], ...}``.

    WRITABLE is asked of THIS process (`os.access`): the app runs as the
    service user, so "not writable by the service user" is measured, not
    inferred from modes. A file root does not own, or one the service user
    can write, is the danger: the updater runs it as root."""
    files, missing, writable, differs = [], [], [], []
    for name, path, source in installed:
        row = {"name": name, "path": path}
        try:
            st = os.stat(path, follow_symlinks=False)
        except FileNotFoundError:
            missing.append(name)
            files.append(dict(row, state="absent"))
            continue
        except OSError as exc:
            files.append(dict(row, state="unreadable", error=exc.strerror))
            writable.append(f"{name} ({path}) could not be examined: {exc.strerror}")
            continue
        parent = os.path.dirname(path)
        bad = []
        if st.st_uid != 0:
            bad.append("not owned by root")
        if not stat.S_ISREG(st.st_mode):
            bad.append("not a regular file")
        if st.st_mode & 0o022:
            bad.append(f"mode {stat.S_IMODE(st.st_mode):04o} lets others write it")
        if os.access(path, os.W_OK):
            bad.append("the service user can write it")
        if os.access(parent, os.W_OK):
            bad.append(f"the service user can write its directory {parent}")
        if bad:
            writable.append(f"{name} ({path}): " + ", ".join(bad))
        row["problems"] = bad
        if source:
            try:
                same = _sha(path) == _sha(os.path.join(root, source))
            except OSError as exc:
                same = None
                row["compare_error"] = exc.strerror
            row["matches_release"] = same
            if same is False:
                differs.append(f"{name} ({path}) differs from this release's {source}")
        files.append(dict(row, state="present"))
    out = {"files": files, "missing": missing, "writable": writable, "differs": differs}
    if len(missing) == len(installed):
        return dict(out, state="not_installed")
    if writable:
        return dict(out, state="writable")
    if missing:
        return dict(out, state="not_installed")
    # CAN it run (C246)? Owned and unwritable said nothing about whether the
    # programs it runs exist: the first real run died on `runuser`. The
    # INSTALLED copy's own self-test, reached only now that it is known to be
    # root-owned and writable by nobody else.
    if self_test is None:
        updater = next((p for _n, p, src in installed if src == "deploy/update/nmas-update"), None)
        self_test = (lambda: installed_self_test(updater)) if updater else (lambda: [])
    try:
        cannot = [str(p) for p in self_test()]
    except Exception as exc:                              # noqa: BLE001
        cannot = [f"its self-test raised {type(exc).__name__}: {exc}"]
    out["cannot_run"] = cannot
    if cannot:
        return dict(out, state="cannot_run")
    if active is None:
        active = _path_active()
    out["path_active"] = active
    if active is not True:
        return dict(out, state="inactive")
    if differs:
        return dict(out, state="differs")
    return dict(out, state="ok")


def installed_self_test(path: str) -> list:
    """The INSTALLED updater's own `self_test()` (C246): every program it runs,
    by the absolute path it runs it by, exists and is root's. Loaded from the
    root-owned copy, never the repository's, because the copy is what runs; a
    copy with no self-test predates the fix and cannot be trusted to run."""
    import importlib.machinery
    import importlib.util

    loader = importlib.machinery.SourceFileLoader("nmas_update_installed", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    fn = getattr(mod, "self_test", None)
    if fn is None:
        return ["the installed updater has no self-test: it predates the release that runs "
                "every program by absolute path, and its first run died on `runuser`; "
                "re-install it"]
    return fn()


def _path_active():
    import subprocess

    try:
        out = subprocess.run(["systemctl", "is-active", "nmas-update.path"],
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() == "active"


INSTALL_ACTION = {"label": "Install the updater, once, on the host, in this checkout as the "
                           "service user (sudo asks for the password):",
                  "reference": "docs/UPDATE.md, \"The one-time install\""}
REINSTALL_ACTION = {"label": "Re-install the updater's root-owned copies from this release, on "
                             "the host, in this checkout as the service user:",
                    "reference": "docs/UPDATE.md, \"Re-install\""}

#: The exact commands, ONE owner: the row shows them with a copy button, and
#: `nmas-update-check` (so `nmas-deploy`'s last lines) prints them. A root step
#: is the one-time exception to "no console command on a row" (the operator,
#: 2026-09-30: a row pointing at a document made them go looking). A test holds
#: each line equal to docs/UPDATE.md's own.
#: The updater's two units, rendered into a FRESH directory and installed by
#: name, in ONE line: a shared folder held units rendered for earlier installs,
#: and a glob over it would have reinstalled them (the operator, 2026-10-01).
#: One line, so nothing depends on a variable set on an earlier line.
UNITS_COMMAND = ('d=$(mktemp -d) && scripts/nmas-render-units --out "$d" '
                 'deploy/systemd/nmas-update.path deploy/systemd/nmas-update.service && '
                 'cat "$d/nmas-update.path" "$d/nmas-update.service" && '
                 'sudo install -o root -g root -m 0644 "$d/nmas-update.path" '
                 '"$d/nmas-update.service" /etc/systemd/system/')
REINSTALL_COMMANDS = (
    "sudo install -o root -g root -m 0755 deploy/update/nmas-update /usr/local/sbin/nmas-update",
    "sudo install -o root -g root -m 0644 scripts/nmas-deploy /usr/local/lib/nmas-update/nmas-deploy",
    UNITS_COMMAND,
    "sudo systemctl daemon-reload",
    "scripts/nmas-update-check",
)
INSTALL_COMMANDS = (
    "sudo install -o root -g root -m 0755 deploy/update/nmas-update /usr/local/sbin/nmas-update",
    "sudo install -d -o root -g root -m 0755 /usr/local/lib/nmas-update",
    "sudo install -o root -g root -m 0644 scripts/nmas-deploy /usr/local/lib/nmas-update/nmas-deploy",
    UNITS_COMMAND,
    "sudo install -d -o root -g root -m 0755 /var/lib/nmas-update",
    "install -d -m 0700 data/update/requests data/update/staging",
    "sudo systemctl daemon-reload",
    "sudo systemctl enable --now nmas-update.path",
    "scripts/nmas-update-check",
)


def commands_for(commands: tuple, root: str = ROOT) -> str:
    """The commands as one block to paste, starting in this checkout."""
    return "\n".join((f"cd {root}",) + tuple(commands))


def condition_since(installed: str = INSTALLED[0][1], started: float = None) -> tuple:
    """(epoch, basis) of when the installed updater and the RUNNING release
    began to disagree (the operator, 2026-09-30: the row read "since not
    recorded"). It cannot be earlier than either of two measured moments, and
    it is the later one: this release starting to run, or the installed copy
    being written. Asked of the app process, whose start is the release's."""
    if started is None:
        from routes import health
        started = health._STARTED                           # noqa: SLF001
    try:
        written = os.stat(installed).st_mtime
    except OSError:
        written = None
    if written is not None and written > started:
        return written, "when the installed copy was written"
    return started, "when this release started running"


def install_rows(state: dict = None) -> list:
    """Job health's row for the updater's install (the operator's check: the
    script and units are root-owned and not writable by the service user)."""
    what = ("the Update button's root-owned updater is installed, and nothing the service "
            "user can write is run as root")
    try:
        s = install_state() if state is None else state
    except Exception as exc:                              # noqa: BLE001
        return [{"unit": "updater", "what": what, "state": "unknown", "max_age_minutes": 0,
                 "detail": f"the check raised {type(exc).__name__}: {exc} -- not the same as ok"}]
    st = s["state"]
    if st == "ok":
        return [{"unit": "updater", "what": what, "state": "ok", "max_age_minutes": 0,
                 "detail": "installed, root-owned, not writable by the service user, "
                           "every program it runs present and root's (its self-test), "
                           "matching this release, and the path unit is watching"}]
    if st == "writable":
        return [{"unit": "updater", "what": what, "state": "writable", "max_age_minutes": 0,
                 "action": {"label": "Make each named file and its directory root-owned and "
                                     "writable only by root, then re-install from this release "
                                     "(docs/UPDATE.md)", "reference": "docs/UPDATE.md"},
                 "detail": "RUN AS ROOT and writable by someone else: " + "; ".join(s["writable"])}]
    since, basis = condition_since() if st in ("cannot_run", "differs") else (None, "")
    if st == "cannot_run":
        return [{"unit": "updater", "what": what, "state": "cannot_run", "max_age_minutes": 0,
                 "since": since, "since_basis": basis,
                 "action": dict(REINSTALL_ACTION, command=commands_for(REINSTALL_COMMANDS)),
                 "detail": ("the updater CANNOT RUN: a request would fail before moving "
                            "anything (its self-test): " + "; ".join(s["cannot_run"])
                            + f". It began {basis}")}]
    if st == "not_installed":
        return [{"unit": "updater", "what": what, "state": "not_installed", "max_age_minutes": 0,
                 "action": dict(INSTALL_ACTION, command=commands_for(INSTALL_COMMANDS)),
                 "detail": ("the Update button cannot act until it is installed; missing: "
                            + ", ".join(s["missing"]))}]
    if st == "inactive":
        return [{"unit": "updater", "what": what, "state": "path_inactive", "max_age_minutes": 0,
                 "action": {"label": "Enable the path unit on the host",
                            "command": "sudo systemctl enable --now nmas-update.path"},
                 "detail": ("nmas-update.path is not active, so a request would wait for ever"
                            if s.get("path_active") is False else
                            "whether nmas-update.path is active could not be asked")}]
    return [{"unit": "updater", "what": what, "state": "differs", "max_age_minutes": 0,
             "since": since, "since_basis": basis,
             "action": dict(REINSTALL_ACTION, command=commands_for(REINSTALL_COMMANDS)),
             "detail": "; ".join(s["differs"]) + ". The installed copy still works; it is "
                                                 f"the one that runs. It began {basis}"}]


# ---------------------------------------------------------------------------
# The preview
# ---------------------------------------------------------------------------

def _stored(cached=None) -> dict:
    from modules import reader_job

    got = reader_job.read_cached("app-pushed") if cached is None else cached
    good = ((got.get("doc") or {}).get("last_good") or {}) if got.get("state") == "ok" else {}
    return {"value": good.get("value") or {}, "value_at": good.get("value_at"),
            "why": got.get("why") or "", "state": got.get("state")}


def person_ci(ci: dict, target: str = "") -> str:
    """The CI gate's line, in a person's words."""
    if not ci or (target and ci.get("tip") != target):
        return "CI has not been asked about this release yet; Check again asks now"
    if ci.get("state") == "failed":
        # The run, named (the operator, 2026-10-01): "CI failed for this
        # release (run #241): it won't be installed".
        # The run, by the verdict's own parser (C421: "run #" missed a run of its own).
        from modules.readers import ci_verdict as CV

        n = CV.run_of(ci.get("sentence"))["number"]
        return ("CI failed for this release" + (f" (run #{n})" if n else "")
                + ": it will not be installed. A fix needs a new release")
    words = CI_PERSON.get(ci.get("state"), f"CI answered {ci.get('state')!r}")
    if ci.get("state") == "verified" and ci.get("source") in CI_SOURCE_WORDS:
        # Which runner passed it (workstream 0, the operator: "accept a green verdict from
        # either the local runner or GitHub, and say which").
        words += f" ({CI_SOURCE_WORDS[ci['source']]})"
    return words


#: Which CI runner a verdict came from, in a person's words (`nmas-deploy`'s `verdict_source`;
#: "gate" since the deploy bar of 2026-11-11: the commit gate's verdict, recorded on origin).
CI_SOURCE_WORDS = {"gate": "the commit gate's recorded verdict",
                   "local": "the local CI runner on this host", "github": "GitHub's CI",
                   "override": "the operator's override of the two runners' disagreement"}


#: A CI verdict's badge, in words (the operator: "could_not_ask" leaked as text).
CI_BADGE = {"verified": "passed", "failed": "failed", "cancelled": "cancelled",
            "pending": "checking", "could_not_ask": "not asked", "not_judged": "not judged"}

#: The updater's step keys, in words, for a record that names one.
STEP_WORDS = dict(STEPS)


def terminal_deploy(path: str = None) -> dict:
    """The last terminal deploy that moved the app (`nmas-deploy`'s audit row,
    exit 0 with a target), in the updater's record's shape; ``{}`` when none
    is recorded or the record cannot be read."""
    path = path or DEPLOY_AUDIT
    last = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("exit") == 0 and row.get("to") and row.get("from") != row.get("to"):
                    last = row
                elif row.get("exit") == DEPLOY_NOT_READY and row.get("to"):
                    # It moved the app and ended FAILED, not ready (C2514): the last update.
                    last = row
    except OSError:
        return {}
    if not last:
        return {}
    return _terminal_shape(last)


def _terminal_shape(row: dict) -> dict:
    """An `nmas-deploy` audit row in the updater's record's shape."""
    code = row.get("exit")
    return {"outcome": ("updated" if code == 0 else "not_ready" if code == DEPLOY_NOT_READY
                        else "failed"),
            "from": row.get("from") or "", "to": row.get("to") or "",
            "requested_by": row.get("user") or "", "route": "terminal",
            "reason": str(row.get("verdict") or ""), "ready": row.get("ready") or {},
            "ended_at": str(row.get("ended_at") or "")[:19] + "Z" if row.get("ended_at") else ""}


#: The updater's outcomes after which a release was put running by a restart (C2514): what
#: "the deployed release" is, whatever came after it that moved nothing (a refused request).
MOVED = ("updated", "updated_partly", "not_ready", "rolled_back", "rollback_failed")

#: How much of the end of `nmas-deploy`'s audit is read for the last deploy: about 400 rows
#: at the ~600 bytes a row is, far more than the deploys since the last one that restarted.
AUDIT_TAIL_BYTES = 256 * 1024


def _audit_tail(path: str) -> list:
    """The audit's last rows that parse, oldest first; [] when it cannot be read."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - AUDIT_TAIL_BYTES))
            raw = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    lines = raw.splitlines()[1:] if size > AUDIT_TAIL_BYTES else raw.splitlines()
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def audit_rows_whole() -> list:
    """Every row of `nmas-deploy`'s audit that parses, oldest first, kept in this process: a
    read parses only the lines appended since the last (`records_migrate.file_rows_kept`).
    History's updates read it, to reach any depth (C1768: the tail `last_deployed` reads held
    141 of the host's 1,168 restarting deploys, measured 2026-12-27, so History drew the newest
    141 and said nothing of the rest). [] when it cannot be read."""
    from modules import records_migrate

    try:
        rows = records_migrate.file_rows_kept(DEPLOY_AUDIT, skip_unparsable=True)
    except OSError:
        return []
    return [r for r in rows if isinstance(r, dict)]


def epoch_of(text) -> float:
    try:
        return calendar.timegm(time.strptime(str(text or "")[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return 0.0


def terminal_moves(audit_rows: list = None) -> list:
    """`nmas-deploy`'s runs that issued a restart (a release put running, or tried), oldest
    first, each in the updater's record's shape with ``route`` "terminal": what History draws
    beside the updater's records (C1664) and what `last_deployed` reads. The updater writes no
    row here (deploy/update/nmas-update loads the gate's functions and keeps its own history),
    so the two records never name one update twice."""
    rows = _audit_tail(DEPLOY_AUDIT) if audit_rows is None else audit_rows
    return [_terminal_shape(r) for r in rows
            if isinstance(r, dict) and r.get("to") and r.get("restart_issued_at")]


def last_deployed(updater_rows: list = None, audit_rows: list = None) -> dict:
    """The newest record of a release put running, by EITHER route (C2514): the updater's
    newest record that restarted the app (`MOVED`, from its history), or `nmas-deploy`'s
    newest audit row that issued a restart, in the updater's record's shape with its
    ``route``; ``{}`` when neither records one. What the not-ready row reads, so a FAILED
    terminal deploy and a FAILED Update both raise it, and a later deploy by either route
    (a rollback among them) supersedes it."""
    if updater_rows is None:
        updater_rows = history(limit=50).get("rows") or []
    upd = next((dict(r, route="updater") for r in updater_rows
                if isinstance(r, dict) and r.get("outcome") in MOVED), {})
    term = next(iter(reversed(terminal_moves(audit_rows))), {})
    if not upd or not term:
        return upd or term
    return term if epoch_of(term.get("ended_at")) > epoch_of(upd.get("ended_at")) else upd


def last_update(updater: dict = None, terminal: dict = None) -> dict:
    """"The last update" by EITHER route (the operator, 2026-10-01: the panel
    showed the button's e7b80c7 -> 771bead and not the terminal deploy 771bead
    -> 1954ce7 after it): the newer of the updater's record and the last terminal
    deploy, in the updater's record's shape ``{"state", "value"}``."""
    updater = outcome() if updater is None else updater
    terminal = terminal_deploy() if terminal is None else terminal
    uv = (updater.get("value") or {}) if updater.get("state") == "ok" else {}
    u_at = str(uv.get("ended_at") or uv.get("at") or "")
    if terminal and str(terminal.get("ended_at") or "") > u_at:
        return {"state": "ok", "value": terminal}
    return updater


def deferred() -> dict:
    """The wait in force, ``{}`` when none (an unreadable file is said)."""
    got = _read_json(DEFERRED)
    if got["state"] == "unreadable":
        return {"unreadable": got["error"]}
    return got.get("value") or {}


def deferred_outcome() -> dict:
    """How the last wait ended, ``{}`` when none has. Its ``words`` are
    computed now from the outcome and the target (`wait_end_words`), never the
    sentence stored when it ended: that sentence says whatever the code that
    wrote it promised (the operator, 2026-10-01: a stored "The next release
    fixes it" outlived the change that removed the promise)."""
    doc = _read_json(DEFERRED_OUTCOME).get("value") or {}
    return dict(doc, words=wait_end_words(doc)) if doc else {}


BOUND_WORDS = "the wait's bound"


def wait_end_words(doc: dict) -> str:
    """How a wait ended, in words built from its OUTCOME, its TARGET and the
    one variable fact it recorded (``detail``: who stopped it, the newer
    release, the refusal), never from stored prose."""
    short = (doc.get("target") or "")[:10] or "the release"
    o, detail = doc.get("outcome") or "", doc.get("detail") or ""
    if o.startswith("ci_"):
        return (person_ci({"state": o[3:], "tip": doc.get("target"), "sentence": detail},
                          doc.get("target") or "")
                + f"; nothing was updated (asked for {short})")
    words = {
        "requested": f"CI passed {short}; the update was requested",
        "stopped": f"stopped{' by ' + detail if detail else ''}: nothing was updated",
        "gave_up": (f"CI had not passed {short} within {detail or BOUND_WORDS}, "
                    "so nothing was updated: Check again, then update"),
        "superseded": (f"a newer release{' (' + detail + ')' if detail else ''} was pushed after "
                       f"you asked for {short}, so nothing was updated: the page shows the newer one"),
        "not_on_main": (f"{short} is no longer between the running commit and origin/main"
                        f"{' (' + detail + ')' if detail else ''}, so nothing was updated: "
                        "the page shows what can be installed now"),
        "refused": f"CI passed {short}, but it was not updated" + (f": {detail}" if detail else ""),
        "unreadable": ("the wait record could not be read" + (f" ({detail})" if detail else "")
                       + "; nothing was updated"),
    }
    return words.get(o, f"it ended ({o or 'with no outcome recorded'}); nothing was updated")


CI_GATE = "CI passed the target"
#: The laptop kit (`installation_kind` laptop_kit, modules/installation_kind.py) is pinned to
#: one commit and moved only by `kit repin`; it installs no updater. Its Update chip is drawn
#: held with these words, its preview fails this gate, and a confirm is refused naming the kind.
KIT_GATE = "this installation takes the in-app update"
KIT_WORDS = "a laptop kit updates by `kit repin <sha>`, docs/LAB9_LAPTOP_RUN.md"


def kit_refusal() -> str:
    """Why the in-app update is refused on this installation, naming its kind, or "" on a
    ``host`` (the default, where nothing changes)."""
    from modules import installation_kind as K

    if not K.is_laptop_kit():
        return ""
    return f"this installation's kind is {K.LAPTOP_KIT} (installation_kind): {KIT_WORDS}"


#: The gate an update cannot pass while an operation holds a device (CONCURRENCY_AUDIT R5).
OPERATIONS_GATE = "no operation is running on a device"
#: C1681: the installation's no-change windows (`change_windows`; none by default) hold an update
#: as they hold every other change Mercury starts. The preview's gate alone: Return to the
#: release before (`update_return`) puts a bad release right, so no window holds it.
WINDOW_GATE = "no no-change window holds changes now"
#: C2337 (the operator, 2026-11-03: "one deploy path"): the safe-deploy script refuses while an
#: SDN loop runs and checks the pages after the restart, rolling back on a failure; the in-app
#: update is offered only once its updater runs the same. Each gate's name in the updater's own
#: `GATES` declaration, and its words.
SDN_LOOP_GATE = "no SDN loop is running"
SAFE_DEPLOY_GATE = "the updater runs the terminal deploy's gates"
SAFE_DEPLOY_GATES = ("sdn_loop", "smoke")
SAFE_DEPLOY_WORDS = {"sdn_loop": "the refusal while an SDN loop runs",
                     "smoke": "the page smoke after the restart (rolling back on a failure)"}
#: The repository's updater, whose `GATES = (...)` names what it runs.
UPDATER_SOURCE = os.path.join(ROOT, "deploy", "update", "nmas-update")


def updater_gates(install: dict = None, source: str = UPDATER_SOURCE) -> set:
    """The gates the INSTALLED updater runs (C2337): those the repository's updater declares
    (`GATES = ("...", ...)` in deploy/update/nmas-update), and only while the installed copy is
    that file (`install_state` "ok"); an installed copy that differs is an older updater, so it
    runs none of the declared ones for certain. An unreadable source declares none."""
    import re

    if (install or {}).get("state") != "ok":
        return set()
    try:
        with open(source, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return set()
    m = re.search(r"^GATES = \(([^)]*)\)", text, re.M)
    return set(re.findall(r'"([a-z_]+)"', m.group(1))) if m else set()


def sdn_loops_running() -> list:
    """The networks whose SDN loop runs now, read from each loop's own log as the app's start-up
    reads it (`loop.ran_until_now`: a start with no stop after it), the safe-deploy script's
    check. A log that cannot be read is named too: unread is never "not running"."""
    from modules.nsot import listref
    from modules.sdn import loop

    out = []
    for network in listref.names():
        got = loop._read(network, loop.LOG_FILE)                   # noqa: SLF001
        if got["state"] == "absent":
            continue
        if got["state"] != "ok":
            out.append(f"{network} (its loop's log is {got['state']})")
        elif loop.ran_until_now(got["rows"]):
            out.append(network)
    return out


def operations_words(ops: list) -> str:
    """Each operation holding a device, in words: what a restart would cut off."""
    def one(h):
        started = h.get("started") or 0
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)) if started else "?"
        return (f"{h.get('device', '?')} ({h.get('operation', '?')} by "
                f"{h.get('actor') or 'someone'} since {at}, list {h.get('list', '?')})")
    return "; ".join(one(h) for h in ops)


def _host_gates(gate, *, install, pend, last, holder, wait, operations, loops,
                gates_run) -> None:
    """The gates about this host, whichever way the app is about to move (an update, or a
    return to the release before, `update_return`): the installed updater, nothing already
    moving the app, no device held, no SDN loop running, and the updater's own gates. Each is
    said through *gate*; the arguments are `plan`'s."""
    gate("the updater is installed, root-owned, can run, and the path unit is watching",
         install["state"] in ("ok", "differs"),
         {"ok": "yes", "differs": "yes; " + "; ".join(install.get("differs") or []),
          "not_installed": "not installed (docs/UPDATE.md)",
          "writable": "DANGER: " + "; ".join(install.get("writable") or []),
          "cannot_run": "it would fail before moving anything: "
                        + "; ".join(install.get("cannot_run") or []),
          "inactive": "nmas-update.path is not active"}.get(install["state"], install["state"]))
    running_now = (last.get("value") or {}).get("outcome") == "running"
    held = lock_holder() if holder is None else holder
    gate("no update or terminal deploy is waiting or running",
         not pend and not running_now and not held and not wait,
         ("the updater is running: " + str((last.get("value") or {}).get("step") or "")
          if running_now else f"{W.counted(len(pend), 'request')} not taken yet" if pend
          else held if held
          else (f"an update to {str(wait.get('target') or '?')[:10]} is waiting for CI, asked "
                f"by {wait.get('requested_by') or 'someone'}" if wait.get("target")
                else f"the wait record could not be read ({wait['unreadable']})")
          if wait else "none"))
    unread = ""
    if operations is None:
        from modules.nsot import device_ops
        try:
            operations = device_ops.held_anywhere()
        except OSError as exc:
            # Unreadable is not "nothing held" (C988): the restart might cut one off.
            log.error("update: the device holds could not be read: %s", exc)
            operations, unread = [], f"the device holds could not be read: {exc}"
    gate(OPERATIONS_GATE, not operations and not unread,
         (f"{unread}. Nothing can say no device is held, so the restart is refused until "
          "they can be read" if unread else "none" if not operations else
          "the restart would end it half-applied: " + operations_words(operations)
          + ". Update when it finishes"))
    # C2337 (the operator, 2026-11-03): one deploy path, with the safe-deploy script's gates.
    # A restart stops a running SDN loop and it does not resume by itself (C2000).
    loops_now = sdn_loops_running() if loops is None else loops
    gate(SDN_LOOP_GATE, not loops_now,
         "none" if not loops_now else
         f"{', '.join(loops_now)}: the restart would stop it, and it does not resume by itself; "
         "a person stops it first")
    # The page smoke and the rest of the safe-deploy script's gates run by the updater itself.
    runs = updater_gates(install) if gates_run is None else set(gates_run)
    lacking = [g for g in SAFE_DEPLOY_GATES if g not in runs]
    gate(SAFE_DEPLOY_GATE, not lacking,
         "yes" if not lacking else
         ("the installed updater does not run " + ", ".join(SAFE_DEPLOY_WORDS[g] for g in lacking)
          + ", which the terminal deploy (nmas-deploy) does: install this release's updater, "
          "which runs them (a host step, docs/UPDATE.md, \"Re-install\")"))


def plan(cached=None, install=None, running=None, pending_now=None, now_outcome=None,
         holder=None, waiting=None, operations=None, pin=None, loops=None,
         gates_run=None, kit=None) -> dict:
    """What the Update preview draws, with its gates and its hash.

    The target is the newest commit since the running one that CI passed (the reader's
    ``target``), or *pin*, the one commit a wait for CI was confirmed for (C436).

    *waiting* is the wait in force (``deferred()`` when None); the release
    passes ``{}`` so its own wait does not refuse it. *operations* is every device held
    now (`device_ops.held_anywhere()` when None): the restart an update ends in would cut
    each off half-applied, with no receipt, no golden and no rollback (CONCURRENCY_AUDIT
    R5)."""
    from modules.readers import app_pushed
    from routes import health

    stored = _stored(cached)
    v = stored["value"]
    running = health._COMMIT if running is None else running
    install = install_state() if install is None else install
    pend = pending() if pending_now is None else pending_now
    last = outcome() if now_outcome is None else now_outcome
    gates = []

    def gate(name, ok, detail):
        gates.append({"name": name, "state": "pass" if ok else "fail", "detail": detail})

    # First, so "Not now" leads with it: on a laptop kit no other gate's advice applies.
    kit_now = kit_refusal() if kit is None else kit
    gate(KIT_GATE, not kit_now, kit_now or "yes (installation_kind host)")
    fresh =bool(v) and v.get("running") == running
    gate("the comparison is for the commit running now", fresh,
         (f"stored {stored['value_at']}" if fresh else
          ("the reader has not compared the running commit yet"
           + (f": {stored['why']}" if stored["why"] else ""))))
    behind = fresh and v.get("state") == "behind"
    gate("origin/main is ahead of the running commit, and fetched", behind,
         app_pushed.words(v) if v else "nothing stored yet")
    # THE TARGET (C436, the operator, 2026-10-04): the newest commit since the running one
    # that CI passed, not the tip, whose CI is nearly always running while commits are
    # pushed; or, for a wait, the ONE commit it was confirmed for (*pin*). The commits, host
    # steps and updater changes are those up to the target; the ones beyond it are said, for
    # information, and never offered.
    tip = v.get("tip") or ""
    chain = [c["sha"] for c in v.get("commits") or []]
    target = (pin if pin is not None else v.get("target")) or ""
    on_chain = target in chain
    upto = chain[chain.index(target):] if on_chain else ([] if target else chain)
    tip_ci = v.get("ci") or {}
    ci = ((v.get("verdicts") or {}).get(target) or {}) if target else tip_ci
    gate(CI_GATE, behind and on_chain and ci.get("tip") == target
         and ci.get("state") == "verified",
         (person_ci(ci, target) if on_chain else
          f"{target[:10]} is no longer between the running commit and origin/main"
          if target else
          person_ci(tip_ci, tip) + ("; no commit since the running one has passed CI"
                                    if tip_ci.get("state") in ("failed", "cancelled") else "")))
    changes = v.get("checkout_changes")
    gate("the checkout has no local changes", changes == [],
         "clean" if changes == [] else ("could not be read" if changes is None
                                        else "; ".join(changes)))
    wait = deferred() if waiting is None else waiting
    _host_gates(gate, install=install, pend=pend, last=last, holder=holder, wait=wait,
                operations=operations, loops=loops, gates_run=gates_run)
    from modules import change_windows
    held = change_windows.holding()
    gate(WINDOW_GATE, not held,
         "none" if not held else
         f"{change_windows.words(held)} holds every change now: update after it ends, or change "
         "the window in Settings › Installation, No-change windows")
    from modules import host_steps as HS
    # Each BEFORE step checked where the tool can check it (the operator,
    # 2026-09-30): a step the check finds done needs no box; one it finds not
    # done blocks, saying what it found; only a step no check can answer is
    # said done by the person.
    # Exactly the steps of the commits up to the target (C436): a step in a commit beyond it
    # is not this update's.
    mine = set(upto)
    steps = [dict(s, **{("check_" + k): c for k, c in HS.check(s).items()})
             for s in (v.get("host_steps") or []) if s.get("sha") in mine]
    after = [dict(s, **{("check_" + k): c for k, c in HS.check(s).items()})
             for s in (v.get("after_steps") or []) if s.get("sha") in mine]
    by_sha = v.get("updater_by_sha") or {}
    commits = [c for c in v.get("commits") or [] if c["sha"] in mine]
    later = app_pushed.beyond(v, target) if on_chain else []
    facts = {"running": running, "target": target or tip,
             "behind": len(upto) if chain else v.get("behind"),
             "commits": commits[:app_pushed.COMMITS_SHOWN],
             "commits_cut": bool(v.get("commits_cut")) or len(commits) > app_pushed.COMMITS_SHOWN,
             "ci": ci, "host_steps": steps, "after_steps": after,
             "updater_changes": sorted({p for s in upto for p in by_sha.get(s, [])}),
             "beyond": later, "beyond_words": app_pushed.beyond_words(later), "tip": tip,
             "behind_since": v.get("behind_since") or "",
             "behind_since_basis": v.get("behind_since_basis") or "",
             "value_at": stored["value_at"], "state": v.get("state") or ""}
    digest = hashlib.sha256(json.dumps(
        {"running": running, "target": facts["target"], "ci": ci.get("state"),
         "steps": [s["sha"] + s["step"] for s in steps]}, sort_keys=True).encode()).hexdigest()[:16]
    ok = all(g["state"] == "pass" for g in gates)
    # Waitable: every gate passes but CI's, and CI is still checking THIS
    # target. Then the button reads "Update when CI passes".
    # With no commit since the running one passed, the tip's CI still checking is the wait.
    waitable = (not ok and behind and (pin is not None or not target)
                and ci.get("tip") == facts["target"] and ci.get("state") == "pending"
                and all(g["state"] == "pass" for g in gates if g["name"] != CI_GATE))
    ended = deferred_outcome()
    last_end = (last.get("value") or {}).get("ended_at") or ""
    ended_unshown = bool(ended and ended.get("outcome") != "requested"
                         and str(ended.get("ended_at") or "") > last_end)
    return {"facts": facts, "gates": gates, "selectable": ok, "hash": digest,
            "why_not": "; ".join(f"{g['name']}: {g['detail']}" for g in gates
                                 if g["state"] != "pass"),
            "waitable": waitable, "waiting": wait, "ci_words": person_ci(ci, facts["target"]),
            # A pinned or offered target no longer between the running commit and origin/main.
            "target_gone": bool(target) and not on_chain and fresh,
            # How the last wait ended, when it ended without an update and
            # after the updater's last record: otherwise "The last update" says it.
            # Above the button only while it concerns the release OFFERED (the
            # operator, 2026-10-01: "CI failed ... (asked for 9fd781bcbf)" sat
            # above "Update to 8f1676c02d", after the newer release passed);
            # about another release it is history, under "Earlier updates".
            "wait_ended": (ended if ended_unshown and ended.get("target") == facts["target"]
                           else {}),
            "wait_ended_earlier": (ended if ended_unshown
                                   and ended.get("target") != facts["target"] else {}),
            "following": following(ended, last, running),
            "last": last, "last_shown": last_update(updater=last), "install": install}


#: The updater's outcomes that end a run (its record names one of these last).
FINISHED = ("updated", "updated_partly", "refused", "rolled_back", "rollback_failed", "failed",
            "not_ready")


def following(ended: dict, last: dict, running: str, clock=time.time) -> str:
    """The request a wait released, while its update has not finished: the
    page follows its stepper from this id (a redraw can land between the
    release and the page hearing of it). "" once the updater has finished it,
    once the app runs its target, or past the updater's own limit."""
    ended = ended or {}
    rid = ended.get("request_id") or ""
    if ended.get("outcome") != "requested" or not rid or ended.get("target") == running:
        return ""
    lv = (last or {}).get("value") or {}
    if lv.get("id") == rid and lv.get("outcome") in FINISHED:
        return ""
    try:
        at = calendar.timegm(time.strptime(str(ended.get("ended_at")), "%Y-%m-%dT%H:%M:%SZ"))
    except ValueError:
        return ""
    return rid if clock() - at <= UPDATER_TIMEOUT_S else ""


# ---------------------------------------------------------------------------
# The request
# ---------------------------------------------------------------------------

def request(confirmed_hash: str, acknowledged: list, actor: str, **plan_kw) -> dict:
    """Write the request the root-owned updater acts on, after recomputing
    the preview. ``{"ok": False, "reason"}`` when refused; nothing written."""
    p = plan(**plan_kw)
    kit = _kit_refused(p)
    if kit:
        return {"ok": False, "reason": kit, "plan": p}
    if not actor:
        return {"ok": False, "reason": "no verified person: an update is a person's step"}
    if not p["selectable"]:
        return {"ok": False, "reason": "Not now: " + p["why_not"], "plan": p}
    bad, ack = _confirmed(p, confirmed_hash, acknowledged)
    if bad:
        return {"ok": False, "plan": p, "reason": bad}
    return _write_request(p, ack, actor)


def _kit_refused(p: dict) -> str:
    """The kit gate's refusal from *p* (it names the installation kind), or "": checked before
    any other, so a kit is never told to install the updater or to wait for CI."""
    g = next((g for g in p["gates"] if g["name"] == KIT_GATE), None)
    return "" if g is None or g["state"] == "pass" else g["detail"]


def _confirmed(p: dict, confirmed_hash: str, acknowledged) -> tuple:
    """(refusal or "", the acknowledged host steps) for a confirm of *p*."""
    if p["hash"] != confirmed_hash:
        return (f"what the preview showed has changed ({confirmed_hash} -> {p['hash']}): the "
                "target, its CI verdict or its host steps moved. Nothing was requested; the "
                "page shows the new preview"), []
    return step_gate(p["facts"]["host_steps"], acknowledged)


def step_gate(steps: list, acknowledged) -> tuple:
    """(refusal or "", the acknowledged commits) for the BEFORE steps: a step
    its check finds done needs nothing; one it finds NOT done refuses, naming
    what it found, whatever was ticked; any other is said done by the person
    (their tick). The updater acknowledges by commit, so a commit is
    acknowledged when every one of its steps is."""
    said = set(acknowledged or [])
    blocked, unsaid, ok = [], [], set()
    for s in steps:
        state = s.get("check_state") or "not_checkable"
        if state == "done":
            continue
        if state == "not_done":
            blocked.append(f"{s['sha'][:10]}: {s['step']} (checked: {s.get('check_detail')})")
        elif s["sha"] not in said:
            unsaid.append(f"{s['sha'][:10]}: {s['step']}")
    if blocked:
        return ("a host step this release needs BEFORE it runs is not done yet, as checked: "
                + "; ".join(blocked)), []
    if unsaid:
        return ("a host step this release needs before it runs has not been ticked as done: "
                + "; ".join(unsaid)), []
    ok = sorted({s["sha"] for s in steps})
    return "", ok


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _write_request(p: dict, ack: list, actor: str, back: bool = False) -> dict:
    """Write *p*'s request for the updater; *back*: it returns to the release that ran before
    (`update_return`), which the request says and an update's never does."""
    from modules.filestore import write_atomic

    rid = os.urandom(8).hex()
    doc = {"id": rid, "target": p["facts"]["target"], "from": p["facts"]["running"],
           "requested_by": actor, "requested_at": _now(),
           "acknowledged_host_steps": ack, **({"return": True} if back else {})}
    config.secure_dir(STAGING_DIR)
    config.secure_dir(REQUEST_DIR)
    # Written OUTSIDE the watched directory and renamed in: the path unit
    # starts the updater on a directory that is not empty, and must never see
    # a half-written temporary file there.
    staged = os.path.join(STAGING_DIR, f"{rid}.json")
    write_atomic(staged, json.dumps(doc, sort_keys=True))
    os.replace(staged, os.path.join(REQUEST_DIR, f"{rid}.json"))
    try:
        _append_audit(dict(doc, preview_hash=p["hash"]))
    except OSError as exc:
        log.error("update: the request %s could not be recorded in %s: %s", rid, AUDIT, exc)
    log.info("update: %s requested %s -> %s (request %s)", actor, doc["from"][:10],
             doc["target"][:10], rid)
    return {"ok": True, "id": rid, "target": doc["target"], "from": doc["from"],
            "up_bound_s": UP_BOUND_S, "updater_timeout_s": UPDATER_TIMEOUT_S}


# ---------------------------------------------------------------------------
# Update when CI passes
# ---------------------------------------------------------------------------

def defer(confirmed_hash: str, acknowledged: list, actor: str, **plan_kw) -> dict:
    """Confirm the update now and have it requested when CI passes. Refused,
    with nothing recorded, unless CI's check of this target is the ONLY thing
    in the way."""
    from modules.filestore import PathLock, write_atomic

    kit = kit_refusal() if plan_kw.get("kit") is None else plan_kw["kit"]
    if kit:
        return {"ok": False, "reason": kit}
    if not actor:
        return {"ok": False, "reason": "no verified person: an update is a person's step"}
    with PathLock(DEFERRED):
        p = plan(**plan_kw)
        if p["selectable"]:
            # CI passed between the preview and the click: update now.
            return request(confirmed_hash, acknowledged, actor, **plan_kw)
        if not p["waitable"]:
            return {"ok": False, "plan": p, "reason": "Not now: " + p["why_not"]}
        bad, ack = _confirmed(p, confirmed_hash, acknowledged)
        if bad:
            return {"ok": False, "plan": p, "reason": bad}
        doc = {"target": p["facts"]["target"], "from": p["facts"]["running"],
               "requested_by": actor, "requested_at": _now(),
               "acknowledged_host_steps": ack, "preview_hash": p["hash"],
               "bound_s": DEFER_BOUND_S}
        config.secure_dir(os.path.dirname(DEFERRED))
        write_atomic(DEFERRED, json.dumps(doc, sort_keys=True))
    _audit(dict(doc, waiting_for_ci=True))
    log.info("update: %s asked for %s -> %s when CI passes", actor, doc["from"][:10],
             doc["target"][:10])
    return {"ok": True, "waiting": True, "target": doc["target"], "from": doc["from"],
            "bound_s": DEFER_BOUND_S}


def stop_waiting(actor: str) -> dict:
    """End the wait without updating, as *actor*."""
    from modules.filestore import PathLock

    if not actor:
        return {"ok": False, "reason": "no verified person"}
    with PathLock(DEFERRED):
        d = deferred()
        if not d:
            return {"ok": False, "reason": "nothing is waiting for CI"}
        _end(d, "stopped", actor)
    return {"ok": True}


def _append_audit(row: dict) -> None:
    """One line on the update requests' record, owner-only and under the file's cross-process
    lock (C1328: it appended with no lock, while every line store takes one)."""
    from modules import records_migrate

    records_migrate.file_append(AUDIT, row)


def wait_rows() -> dict:
    """The update requests' record's waits for CI, oldest first (C1325: the record had no
    reader): each wait asked for (``waiting_for_ci``) and each wait's end (``wait_ended``), the
    only record of either, since a wait that ends without an update never reaches the updater.
    Its request lines are left out: each is the updater's own record's too (`history`), which
    History draws already. ``{"state": ok|absent|unreadable, "rows", "error"}``."""
    from modules import records_migrate

    if not os.path.exists(AUDIT):
        return {"state": "absent", "rows": []}
    try:
        rows = records_migrate.file_rows_kept(AUDIT, skip_unparsable=True)
    except OSError as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    return {"state": "ok", "rows": [r for r in rows if isinstance(r, dict)
                                    and (r.get("waiting_for_ci") or r.get("wait_ended"))]}


def _audit(row: dict) -> None:
    try:
        _append_audit(row)
    except OSError as exc:
        log.error("update: %s could not be recorded in %s: %s", row, AUDIT, exc)


def _end(d: dict, outcome: str, detail: str = "", request_id: str = "") -> dict:
    """End the wait: the outcome, its target and its ONE variable fact
    (``detail``). ``words`` is stored for the audit's reader, and never drawn:
    the page computes them (`wait_end_words`)."""
    from modules.filestore import write_atomic

    doc = {"outcome": outcome, "detail": detail, "target": d.get("target") or "",
           "requested_by": d.get("requested_by") or "", "requested_at": d.get("requested_at") or "",
           "ended_at": _now(), **({"request_id": request_id} if request_id else {})}
    words = doc["words"] = wait_end_words(doc)
    write_atomic(DEFERRED_OUTCOME, json.dumps(doc, sort_keys=True))
    try:
        os.remove(DEFERRED)
    except FileNotFoundError:
        pass
    _audit(dict(doc, wait_ended=True))
    (log.info if outcome == "requested" else log.warning)(
        "update: the wait for CI on %s ended: %s", doc["target"][:10], words)
    return doc


def release_deferred(clock=time.time, **plan_kw):
    """After each `app-pushed` read: request the waiting update if CI has
    passed its target, end the wait in words if it never will, else keep
    waiting. Returns how the wait ended, or None while it continues."""
    from modules.filestore import PathLock

    with PathLock(DEFERRED):
        d = deferred()
        if not d:
            return None
        if d.get("unreadable"):
            return _end({}, "unreadable", d["unreadable"])
        target = str(d.get("target") or "")
        try:
            asked = calendar.timegm(time.strptime(str(d.get("requested_at")), "%Y-%m-%dT%H:%M:%SZ"))
        except ValueError:
            return _end(d, "unreadable", "it has no readable time")
        if clock() - asked > int(d.get("bound_s") or DEFER_BOUND_S):
            return _end(d, "gave_up", f"{int(d.get('bound_s') or DEFER_BOUND_S) // 60} min")
        # An operation holding a device keeps the wait waiting (R5): the request would end
        # in a restart that cuts it off half-applied. The next read after it finishes asks
        # again; the wait's own bound still ends it.
        ops = plan_kw.get("operations")
        if ops is None:
            from modules.nsot import device_ops
            try:
                ops = device_ops.held_anywhere()
            except OSError as exc:
                # Unreadable keeps it waiting, as held does (C988): never released blind.
                log.warning("update: the waiting update is held back: the device holds "
                            "could not be read: %s", exc)
                return None
        if ops:
            log.info("update: the waiting update is held back while %s",
                     operations_words(ops))
            return None
        # The wait is for the ONE commit confirmed (C436): a newer push, passed or not, never
        # replaces it; it is released for exactly that commit while it is still between the
        # running commit and origin/main, and ends when it is not.
        p = plan(waiting={}, pin=target, **dict(plan_kw, operations=ops))
        f, ci = p["facts"], p["facts"]["ci"] or {}
        if p["target_gone"]:
            return _end(d, "not_on_main", f.get("tip", "")[:10])
        if ci.get("tip") != target or ci.get("state") in ("pending", "could_not_ask", None):
            return None
        if ci.get("state") != "verified":
            from modules.readers import ci_verdict as CV

            n = CV.run_of(ci.get("sentence"))["number"]
            return _end(d, f"ci_{ci.get('state')}", f"run #{n}" if n else "")
        if not p["selectable"]:
            return _end(d, "refused", p["why_not"])
        bad, ack = step_gate(f["host_steps"], d.get("acknowledged_host_steps") or [])
        if bad:
            return _end(d, "refused", bad)
        # The request is the updater's exact fields (its validate() refuses any
        # other), dated now; the wait itself is in this app's audit and the
        # outcome record.
        got = _write_request(p, ack, d.get("requested_by") or "")
        return _end(d, "requested", request_id=got["id"])


def status() -> dict:
    """The waiting page's facts: what runs, what is waiting, what the updater
    last said. Never a guess: absent and unreadable are said."""
    from routes import health

    return {"running": health._COMMIT or "", "pending": pending(), "outcome": outcome(),
            "outcome_words": OUTCOME_WORDS, "waiting": deferred(),
            "wait_ended": deferred_outcome()}
