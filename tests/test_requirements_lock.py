"""The lock is AUTHORED and compiled (Phase 4 section 8.2; the operator, 2026-10-09), and it
covers everything the code imports (register C37).

requirements.txt is the authored input; requirements.lock is compiled from it and
requirements-overrides.txt by `uv pip compile`, with a hash for every file of every release;
CI installs it as the host's virtualenv does (--require-hashes --no-deps). Before this the lock
was READ from the host (scripts/nmas-lock-from-host, retired), because CI had to test what apt
and pip had put there; three environments had run three sets of versions (C35, C37).
"""

import ast
import os
import re
import subprocess
import sys

from packaging.requirements import Requirement

from tests import source_index
from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Import name -> distribution, for every third-party module the code imports. A new import
#: not listed here is refused by test_every_third_party_import_is_mapped.
IMPORT_TO_DIST = {
    "cryptography": "cryptography",
    "dotenv": "python-dotenv", "flask": "Flask", "flask_socketio": "Flask-SocketIO",
    "jinja2": "Jinja2", "markupsafe": "MarkupSafe",
    "jsonschema": "jsonschema", "jwt": "PyJWT", "pydantic": "pydantic",
    "boto3": "boto3", "botocore": "botocore", "psycopg": "psycopg",
    "psycopg_pool": "psycopg-pool",
    "minio": "minio", "ncclient": "ncclient", "netmiko": "netmiko",
    "paramiko": "paramiko", "ping3": "ping3", "psutil": "psutil",
    "requests": "requests", "urllib3": "urllib3",
    "werkzeug": "Werkzeug", "yaml": "PyYAML", "packaging": "packaging",
    "networkx": "networkx",
}
#: Local packages and paths, not distributions.
LOCAL = {"modules", "routes", "tests", "app", "telnetlib", "conftest", "fixtures",
         # scripts/' own helper modules, imported by its tools (Lab 7, 2026-10-14)
         "nmas_coverage", "nmas_mutation", "nmas_reach", "pydefs"}
#: The tools of CI's coverage job and the laptop, never the host's: each import, the ONLY file
#: that may make it, pinned exactly in requirements-ci.txt instead of the host's lock
#: (test_each_ci_tool_is_pinned_exactly_in_the_ci_requirements).
CI_TOOLS = {"coverage": "scripts/nmas_coverage.py"}
#: The command uv records in the lock's header: the lock is compiled, never edited.
COMMAND = ("uv pip compile requirements.txt --override requirements-overrides.txt "
           "--generate-hashes --python-version 3.12 --python-platform x86_64-unknown-linux-gnu "
           "-o requirements.lock")


def _norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def static_imports(root=ROOT):
    """Third-party top-level module names the code imports (app.py, modules/, routes/,
    scripts/: what git tracks), at any depth of its code."""
    paths = [p for p in tracked("app.py", "modules", "routes", "scripts", root=root)
             if p.endswith(".py") or ("/scripts/" in p and "." not in os.path.basename(p))]
    found = {}
    for path in paths:
        try:
            tree = source_index.tree(path)             # one parse a process (C3594)
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        rel = os.path.relpath(path, root)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    found.setdefault(a.name.split(".")[0], set()).add(rel)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                found.setdefault(node.module.split(".")[0], set()).add(rel)
    return sorted(n for n, where in found.items()
                  if n not in sys.stdlib_module_names and n not in LOCAL
                  and not (n in CI_TOOLS and where == {CI_TOOLS[n]}))


def _lock_text():
    with open(os.path.join(ROOT, "requirements.lock"), encoding="utf-8") as fh:
        return fh.read()


def _pins():
    """{normalised name: version} from the lock (a pin line, then its hash lines)."""
    return {_norm(m.group(1)): m.group(2)
            for m in re.finditer(r"^([A-Za-z0-9_.-]+)==(\S+)", _lock_text(), re.M)}


def _authored(name):
    out = []
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        for line in fh:
            line = line.split("#", 1)[0].strip()
            if line:
                out.append(Requirement(line))
    return out


def test_the_scan_finds_the_imports():
    imported = static_imports()
    assert len(imported) >= 15, imported
    assert {"flask", "netmiko", "cryptography"} <= set(imported)


def test_every_third_party_import_is_mapped():
    unmapped = [n for n in static_imports() if n not in IMPORT_TO_DIST]
    assert unmapped == [], f"add to IMPORT_TO_DIST, requirements.txt, and recompile: {unmapped}"


def test_every_import_is_authored_and_pinned_exactly():
    pins = _pins()
    assert len(pins) >= 40, len(pins)
    authored = {_norm(r.name) for r in _authored("requirements.txt")}
    dists = {_norm(IMPORT_TO_DIST[n]) for n in static_imports()}
    assert sorted(dists - authored) == [], "imported, not a line of requirements.txt"
    assert sorted(dists - set(pins)) == [], "imported, not in the lock: recompile"


def test_each_ci_tool_is_pinned_exactly_in_the_ci_requirements():
    """A CI tool's import is outside the host's lock only because requirements-ci.txt pins it
    exactly, and only its one file imports it (a second importer would be the host's)."""
    ci = {_norm(r.name): r for r in _authored("requirements-ci.txt")}
    for name, only in CI_TOOLS.items():
        req = ci.get(_norm(name))
        assert req is not None and str(req.specifier).startswith("=="), (name, req)
        assert os.path.exists(os.path.join(ROOT, only)), only


def test_the_lock_is_compiled_from_the_authored_input_never_edited():
    head = _lock_text()[:600]
    assert "autogenerated by uv" in head and COMMAND in head, head


def test_the_lock_satisfies_every_authored_line_and_override():
    pins = _pins()
    for name in ("requirements.txt", "requirements-overrides.txt"):
        for req in _authored(name):
            if req.marker and not req.marker.evaluate():
                assert _norm(req.name) not in pins, f"{req.name} is excluded by {name}"
                continue
            got = pins.get(_norm(req.name))
            assert got and req.specifier.contains(got, prereleases=True), (name, str(req), got)


def test_every_pin_carries_its_hashes():
    """The host installs with --require-hashes: a pin with no hash refuses the whole build."""
    blocks = re.split(r"(?m)^(?=[A-Za-z0-9_.-]+==)", _lock_text())[1:]
    assert len(blocks) == len(_pins())
    bare = [b.split()[0] for b in blocks if "--hash=sha256:" not in b]
    assert bare == []


def _not_the_locks():
    """The lock's pins this interpreter does not hold at their versions."""
    from importlib import metadata

    out = []
    for name, version in _pins().items():
        try:
            have = metadata.version(name)
        except metadata.PackageNotFoundError:
            have = None
        if have != version:
            out.append(f"{name} {have} (lock {version})")
    return out


def test_pip_check_complains_of_exactly_the_overrides():
    """Each override replaces what a dependency declares, so each causes one `pip check`
    complaint; anything else unsatisfied in the installed set is a finding. Offline: pip
    check reads the installed metadata only. It judges an interpreter installed from the lock
    (CI's, the gate's): elsewhere it says why it cannot, and in CI it never skips."""
    import pytest

    differ = _not_the_locks()
    if differ and not os.environ.get("CI"):
        pytest.skip(f"this interpreter is not the lock's ({len(differ)} differ, e.g. {differ[0]})")
    assert differ == [], "CI installs the lock: every pin at its version"
    out = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True,
                         timeout=60)
    # A clean pip check exits 0 and still prints "No broken requirements found.": the exit code
    # decides, never the line count.
    complaints = ([] if out.returncode == 0 else
                  [ln for ln in out.stdout.splitlines() if ln.strip()])
    overridden = {_norm(r.name) for r in _authored("requirements-overrides.txt")}
    # None since 2026-10-10 (the three came off in their own lock change): pip check is clean.
    if not overridden:
        assert out.returncode == 0 and complaints == [], out.stdout
        return

    def names(line):
        return {_norm(w) for w in re.findall(r"[A-Za-z0-9_.-]+", line)} & overridden

    assert [c for c in complaints if not names(c)] == [], "unsatisfied beyond the overrides"
    assert overridden == set().union(*map(names, complaints)), complaints


def test_the_pair_that_dropped_a_message_is_not_what_ci_installs():
    """C35: Flask-SocketIO 5.3.5 with python-socketio 5.10.0 dropped a Socket.IO message."""
    pins = _pins()
    assert pins["flask-socketio"] == "5.3.6" and pins["python-socketio"] == "5.7.2"
