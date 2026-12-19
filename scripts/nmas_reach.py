"""The test files nearest a change, by what the coverage nightly MEASURED each test to run
(scripts/nmas-pregate's `--nearest`, one of the operator's five speed-ups, 2026-12-18).

`nmas-pregate` alone chooses every test file that could meet a change: 854 of the suite's for the
commit of 2026-12-19 that closed C1527 (28 files), which is a gate's own work, so tests were
chosen by hand and the one that failed the gate was not among them. This ranks instead.

- **The map** (`distil`): the nightly's drill-down (`coverage.json`, each function's tests from
  per-test contexts) cut to `{module: {function: [test file]}}`, with its commit and date, kept
  at STORE. `scripts/nmas-coverage reach` fetches it.
- **What changed** (`changed_functions`): the functions whose lines the change touches, on either
  side; the functions reading a module-level name it touches; and, for a template, the functions
  that name it or a template using it.
- **The rank** (`nearest`): each changed function gives one point, shared equally by the test files
  that ran it, so a file that is one of three to run a function counts for far more than one of
  four hundred.

**What it cannot see:** a function written since the map's commit (named as unmeasured), a test
written since, what a child process ran, and a template's own branches (a test that ran the
route may not have drawn the line). It is for the runs BEFORE a gate. The gate runs everything.
"""
import ast
import json
import os

STORE = os.path.expanduser(os.environ.get("NMAS_TEST_REACH", "~/.cache/nmas/test-reach.json"))


def distil(report: dict, commit: str, date: str, run) -> dict:
    """The nightly's report (`nmas_coverage.measure`'s) cut to each function's test files."""
    if report.get("data") != "per test":
        raise ValueError(f"the report was measured {report.get('data')!r}, not per test")
    index, files, modules = {}, [], {}
    for path, m in report["modules"].items():
        fns = {}
        for fn in m["function_list"]:
            reached = {t.split("::", 1)[0] for t in fn["unit_tests"] + fn["other_tests"]}
            for t in sorted(reached):
                if t not in index:
                    index[t] = len(files)
                    files.append(t)
            fns[fn["name"]] = sorted(index[t] for t in reached)
        modules[path] = fns
    return {"commit": commit, "date": date, "run": run, "files": files, "modules": modules}


def load(path: str = None) -> dict:
    """The kept map, or `{}` when none is kept or it cannot be read."""
    try:
        with open(path or STORE, encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) and got.get("modules") else {}


def save(reach: dict, path: str = None) -> str:
    path = path or STORE
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(reach, fh)
    os.replace(tmp, path)
    return path


def _tops(text):
    try:
        return ast.parse(text or "").body
    except (SyntaxError, ValueError):
        return []


def _bound(node) -> set:
    """The names a top-level statement binds; none for an import, an `if` or a docstring."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return {x.id for t in targets for x in ast.walk(t) if isinstance(x, ast.Name)}
    return set()


def touched(text: str, spans) -> set:
    """The top-level names of *text* a change at *spans* touches, and the defs that read a
    module-level value (not a def) it touches."""
    tops = _tops(text)
    out, values = set(), set()
    for n in tops:
        first = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
        if any(a <= n.end_lineno and b >= first for a, b in spans):
            names = _bound(n)
            out |= names
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                values |= names
    if values:
        for n in tops:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and any(
                    isinstance(x, ast.Name) and x.id in values for x in ast.walk(n)):
                out.add(n.name)
    return out


def rendering(texts: dict, templates: set) -> dict:
    """`{module path: {def}}`: the top-level defs of *texts* (`{path: source}`) naming one of
    *templates* by a whole string."""
    out = {}
    for path, text in texts.items():
        if not any(t in text for t in templates):
            continue
        for n in _tops(text):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and any(
                    isinstance(x, ast.Constant) and x.value in templates for x in ast.walk(n)
                    if isinstance(getattr(x, "value", None), str)):
                out.setdefault(path, set()).add(n.name)
    return out


def nearest(reach: dict, changed: dict, limit: int) -> tuple:
    """``([(test file, points, functions)], [unmeasured])``: the *limit* files with the most
    points for *changed* (`{module path: {top-level name}}`), each with how many changed
    functions it ran, and each changed name the map holds no function of."""
    points, count, unmeasured = {}, {}, []
    for path, names in sorted(changed.items()):
        fns = reach["modules"].get(path, {})
        held = {}
        for name in fns:
            held.setdefault(name.split(".", 1)[0], []).append(name)
        for top in sorted(names):
            if top not in held:
                unmeasured.append(f"{path}::{top}")
            for name in held.get(top, ()):
                for i in fns[name]:
                    t = reach["files"][i]
                    points[t] = points.get(t, 0) + 1 / len(fns[name])
                    count[t] = count.get(t, 0) + 1
    order = sorted(points, key=lambda t: (-points[t], t))
    return [(t, points[t], count[t]) for t in order[:limit]], unmeasured
