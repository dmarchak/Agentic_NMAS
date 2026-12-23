"""The config repository's pin follows the release that runs (C1602).

A network's config repository can hold a GitHub workflow that runs Mercury's own config check on
every push (C725, `deploy/config-repo/`), from the Mercury release its `.nsot/nmas-pin` names. The
pin was written once, by a host step, so after a deploy that changed the check the repository went
on being checked by the older one, and went red when the two diverged. Now, once at each start of
the app (`after_start`, on its own thread), each network that holds a committed pin has it moved to
the running commit, when what the check reads (`CHECKED`) differs between the two. One commit
through Mercury's one commit path (`repo._commit_paths`), as Mercury, `Source: pipeline`; its push
runs the workflow, so the first run against the new release is the pin's own.

Left as it is: a network with no pin (it has no pipeline), a pin whose release reads the same, and a
running commit that is not on origin/main, which GitHub could not check out.
"""

import logging
import os
import re

log = logging.getLogger(__name__)

PIN = ".nsot/nmas-pin"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#: What the check reads of Mercury: its code and the modules it loads, the shipped templates and
#: platform tables (all under modules/nsot), the dangerous-line patterns its notes come from
#: (`pipeline.dangerous_commands`), and the versions it is installed with.
CHECKED = ("modules/nsot", "modules/pipeline.py", "modules/redact.py", "modules/config_read.py",
           "modules/yaml_load.py", "modules/words.py", "scripts/nmas-config-check",
           "requirements.lock")
_SHA = re.compile(r"^sha=([0-9a-f]{40})[ \t]*$", re.M)


def _app_git(*args) -> tuple:
    """git in the APPLICATION's own checkout: ``(returncode, stdout)``."""
    from modules.readers import app_pushed

    rc, out, _err = app_pushed._git(ROOT, *args)                             # noqa: SLF001
    return rc, out


def follow(list_name: str, running: str, app_git=_app_git) -> dict:
    """*list_name*'s pin moved to *running* when it must be: ``{"state", "words", "commit"}``,
    ``state`` ``none`` (no pin), ``current``, ``same`` (the two releases' check reads the same),
    ``moved``, ``not_published`` or ``failed``."""
    from modules.config import get_list_data_dir
    from modules.nsot import repo as R

    def answer(state, words, commit=""):
        return {"list": list_name, "state": state, "words": words, "commit": commit}

    repo = os.path.join(get_list_data_dir(list_name), "config_repo")
    if not R.has_repository(repo):
        return answer("none", "no config repository")
    rc, text, _err = R.git_raw(repo, "show", f"HEAD:{PIN}")
    held = _SHA.search(text or "") if rc == 0 else None
    if rc != 0:
        return answer("none", "no pin: this repository has no pipeline")
    pinned = held.group(1) if held else ""
    if pinned == running:
        return answer("current", f"already at {running[:10]}")
    if app_git("merge-base", "--is-ancestor", running, "origin/main")[0] != 0:
        return answer("not_published", f"{running[:10]} is not on origin/main, so GitHub could "
                                       "not check it out: the pin stays")
    # 0 is no difference; 1 a difference; anything else a pin this checkout does not know.
    if pinned and app_git("diff", "--quiet", pinned, running, "--", *CHECKED)[0] == 0:
        return answer("same", f"{pinned[:10]} and {running[:10]} check alike")
    new = (_SHA.sub(f"sha={running}", text) if held else
           text.rstrip("\n") + f"\nsha={running}\n")
    try:
        with R.repo_lock(repo):
            with open(os.path.join(repo, PIN), "w", encoding="utf-8") as fh:
                fh.write(new)
            got = R._commit_paths(                                           # noqa: SLF001
                list_name, [PIN], f"pipeline: the config check runs from {running[:10]}, the "
                                  "release Mercury runs",
                ["Actor: Mercury", "Actor-Verified: system"], "pipeline")
    except Exception as exc:                          # noqa: BLE001 (said, with its type)
        got = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    if not got.get("ok"):
        return answer("failed", f"the pin could not be moved from {pinned[:10] or 'no release'} "
                                f"to {running[:10]}: {got.get('error') or 'not committed'}")
    return answer("moved", f"moved from {pinned[:10] or 'no release'} to {running[:10]}",
                  got.get("commit") or "")


def after_start(running: str = None, names=None, app_git=_app_git) -> list:
    """`follow` on every network, each its own answer, logged; one that fails leaves the next."""
    from modules.nsot import listref

    if running is None:
        from routes import health
        running = health._COMMIT or ""                                       # noqa: SLF001
    if not re.fullmatch(r"[0-9a-f]{40}", running or ""):
        log.info("config pin: the running commit is not known, so no pin was moved")
        return []
    out = []
    for name in listref.names() if names is None else names:
        try:
            got = follow(name, running, app_git)
        except Exception as exc:                      # noqa: BLE001 (said, with its type)
            got = {"list": name, "state": "failed", "commit": "",
                   "words": f"{type(exc).__name__}: {exc}"}
        (log.error if got["state"] == "failed" else log.info)(
            "config pin: %s: %s", name, got["words"])
        out.append(got)
    return out
