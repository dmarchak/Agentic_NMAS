"""pytest.ini's two run-shaping settings, read as pytest reads them (configparser).

- C1173: `--strict-markers`, so a misspelt marker is a collection error and never a test run
  silently without it (the `real_*` markers change how a test runs); every marker the suite
  uses is registered, found by parsing each test file's decorators.
- C1177: third-party DeprecationWarnings are ignored and the product's own (modules, routes,
  app) are shown, never one blanket ignore.
"""

import ast
import configparser
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILT_IN = {"parametrize", "skip", "skipif", "xfail", "usefixtures", "filterwarnings"}


def _ini() -> configparser.SectionProxy:
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(os.path.join(ROOT, "pytest.ini"), encoding="utf-8")
    return cp["pytest"]


def _registered() -> set:
    return {line.split(":", 1)[0].strip()
            for line in _ini()["markers"].splitlines() if line.strip()}


def _used() -> dict:
    """``{marker: [file, ...]}`` for every ``pytest.mark.<name>`` attribute in tests/."""
    used = {}
    folder = os.path.join(ROOT, "tests")
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute)
                    and node.value.attr == "mark"
                    and isinstance(node.value.value, ast.Name)
                    and node.value.value.id == "pytest"):
                used.setdefault(node.attr, []).append(name)
    return used


def test_c1173_markers_are_strict_and_every_one_used_is_registered():
    assert "--strict-markers" in _ini().get("addopts", "").split()
    used = _used()
    assert "real_identity" in used and len(used) >= 5, "the scan's floor: it finds markers"
    unregistered = {m: f for m, f in used.items() if m not in BUILT_IN | _registered()}
    assert not unregistered, unregistered


def test_c1177_only_third_party_deprecations_are_ignored():
    lines = [l.strip() for l in _ini()["filterwarnings"].splitlines() if l.strip()]
    assert lines[0] == "ignore::DeprecationWarning"
    shown = [l for l in lines if l.startswith("default::DeprecationWarning:")]
    assert len(shown) == 1, lines
    module = re.compile(shown[0].split(":", 3)[3])
    for ours in ("modules", "modules.nsot.repo", "routes.v2", "app"):
        assert module.match(ours), ours
    for theirs in ("netmiko", "urllib3.connectionpool", "applications"):
        assert not module.match(theirs), theirs
