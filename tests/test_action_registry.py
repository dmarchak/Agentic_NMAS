"""Every person-facing action says why a person does it (C3585, the operator, 2026-11-14).

Purpose: a new button, form or "run this" cannot ship without somebody saying whether Mercury
also does it by itself, and if not, which of the operator's four reasons keeps it a person's.

The population comes from two places that know nothing of the registry: `route_gates.GATES` (what
a press may change) and the product's own strings, parsed (the commands it names).
"""

import ast
import importlib
import os
import re
import subprocess

import pytest

from modules import route_gates

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#: A script of ours, however it is named, and systemd's own command.
NAMED = re.compile(r"scripts/host-steps/[a-z0-9-]+\.sh|\bnmas-[a-z0-9-]+|\bsudo (systemctl)\b")


def _registry():
    return importlib.import_module("modules.action_registry")


def gated() -> set:
    return {e for e, g in route_gates.GATES.items() if g.kind != route_gates.NOT_DEVICE}


def commands_in(text: str) -> set:
    """The commands named by *text*'s strings, its docstrings aside (a docstring tells a
    developer, never a person at a screen)."""
    tree, docs = ast.parse(text), set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = n.body[0] if n.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            out |= {m.group(1) or m.group(0) for m in NAMED.finditer(n.value)}
    return out


def product_commands() -> set:
    files = subprocess.check_output(
        ["git", "ls-files", "modules/*.py", "routes/*.py", "app.py"], cwd=ROOT,
        text=True).split()
    assert len(files) > 300, len(files)
    found = set()
    for f in files:
        if f != "modules/action_registry.py":
            with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
                found |= commands_in(fh.read())
    # A retired helper is named so its installed copy is found and removed; nothing runs it.
    from modules.nsot import credential_rotation
    found.discard(os.path.basename(credential_rotation.HELPER_INSTALLED))
    # `nmas-managed` is a NetBox tag and `nmas-v2` a stylesheet: a command is a name with a
    # script behind it.
    return {c for c in found if c == "systemctl" or os.path.exists(os.path.join(
        ROOT, c if "/" in c else f"scripts/{c}"))}


def undeclared(population: set, table: dict) -> list:
    return sorted(population - set(table))


def open_rows() -> set:
    with open(os.path.join(ROOT, "docs", "OPEN_FINDINGS.md"), encoding="utf-8") as fh:
        head, closed = fh.read().split("\n## Closed", 1)
    assert closed
    return set(re.findall(r"^\| (C\d+) \|", head, re.M))


class TestEveryActionIsDeclared:
    def test_every_gated_route_is_declared_and_nothing_else_is(self):
        R = _registry()
        routes = gated()
        assert len(routes) > 200, len(routes)
        assert undeclared(routes, R.ACTIONS) == [], (
            "declare each in modules/action_registry.py: automated, or manual with one of "
            f"{list(R.REASONS)}, or labour naming the register row that removes it")
        assert sorted(set(R.ACTIONS) - routes) == [], "declared, and no longer a gated route"

    def test_every_command_the_product_names_is_declared_and_nothing_else_is(self):
        R = _registry()
        commands = product_commands()
        assert len(commands) > 25, sorted(commands)
        assert undeclared(commands, R.COMMANDS) == []
        assert sorted(set(R.COMMANDS) - commands) == [], "declared, and named nowhere"

    def test_a_planted_route_and_a_planted_command_are_found(self):
        R = _registry()
        assert undeclared({"v2.save_confirm", "v2.planted"}, R.ACTIONS) == ["v2.planted"]
        planted = ('def f():\n    """Run nmas-in-a-docstring."""\n'
                   '    return {"command": "bash scripts/host-steps/planted.sh"}, '
                   'f"run `sudo systemctl restart {f}`, then nmas-planted --apply"\n')
        assert commands_in(planted) == {"scripts/host-steps/planted.sh", "systemctl",
                                        "nmas-planted"}


class TestEachDeclarationHolds:
    def test_a_manual_action_has_one_of_the_operators_four_reasons(self):
        R = _registry()
        assert sorted(R.REASONS) == ["approve", "judgment", "secret", "spend"]
        manual = [a for t in (R.ACTIONS, R.COMMANDS) for a in t.values() if a.kind == "manual"]
        assert manual and {a.reason for a in manual} <= set(R.REASONS)
        with pytest.raises(ValueError, match="not one of the operator's reasons"):
            R._manual("not built yet", "nobody got to it", "v2.planted", table={})

    def test_an_action_is_declared_once(self):
        R, table = _registry(), {}
        R._own("a view", "v2.planted", table=table)
        with pytest.raises(ValueError, match="declared twice"):
            R._manual("approve", "a plan", "v2.planted", table=table)

    def test_an_automated_action_names_code_that_exists(self):
        R = _registry()
        named = {a.by for t in (R.ACTIONS, R.COMMANDS) for a in t.values()
                 if a.kind == "automated"}
        assert len(named) > 8, named
        for by in named:
            if by.startswith("static/"):
                assert os.path.exists(os.path.join(ROOT, by)), by
                continue
            module, attribute = by.rsplit(".", 1)
            assert getattr(importlib.import_module(module), attribute, None) is not None, by

    def test_a_persons_labour_names_a_row_that_is_still_open(self):
        R, rows = _registry(), open_rows()
        labour = R.summary()["labour"]
        assert labour, "no labour is left: say so in docs/MANUAL_STEPS.md and drop this check"
        assert {f: n for f, n in labour.items() if f not in rows} == {}, (
            "the row closed, so the action is no longer labour: declare it as what it became")

    def test_every_declaration_says_why_in_words(self):
        R = _registry()
        for table in (R.ACTIONS, R.COMMANDS):
            for name, a in table.items():
                assert a.kind in R.KINDS and len(a.why.split()) >= 4, (name, a)
                assert (a.kind == "manual") == bool(a.reason), (name, a)
                assert (a.kind == "automated") == bool(a.by), (name, a)
                assert (a.kind == "labour") == bool(a.finding), (name, a)

    def test_the_summary_counts_every_declaration_once(self):
        R = _registry()
        assert sum(R.summary()["counts"].values()) == len(R.ACTIONS) + len(R.COMMANDS)
