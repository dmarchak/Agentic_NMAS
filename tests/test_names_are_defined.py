"""Every name the product reads is one something defines (C4575).

A name misspelt, or used without its import, raises only when its line runs: C3917 ended every
self-heal at its first check, and C4574 broke Run… on every built-in fix's page for a day, each
with the suite green, because no test ran that line. Two reads of the code itself, so a line no
test runs is read too:

- a bare name no scope, module or builtin defines (Python's own scoping, `symtable`);
- `module.NAME` on a product module imported in that scope which defines no such name.

Not covered: a local name read before it is bound or after `del` (C3917's other half), and a
name reached through an object, a module held in a variable, or `getattr`.
"""

import ast
import builtins
import os
import symtable

from tests import source_index

ROOT = source_index.ROOT
#: What Python gives every module, beside the builtins.
GIVEN = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__path__", "__spec__",
                              "__package__", "__builtins__", "__class__"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def product() -> dict:
    """``{repository path: its file}``: app.py, every file of routes/ and modules/, and the
    Python programs of scripts/."""
    out = {}
    for path in source_index.tracked("app.py", "routes", "modules", "scripts"):
        with open(path, "rb") as fh:
            if path.endswith(".py") or b"python" in fh.readline():
                out[os.path.relpath(path, ROOT)] = path
    return out


def undefined(source: str, name: str) -> list:
    """The bare names *source* reads and nothing defines, as ``name: where``."""
    top = symtable.symtable(source, name, "exec")
    tables, stack = [], [top]
    while stack:
        tables.append(stack.pop())
        stack += tables[-1].get_children()
    held = GIVEN | {s.get_name() for s in top.get_symbols()
                    if s.is_assigned() or s.is_imported() or s.is_namespace()}
    held |= {s.get_name() for t in tables for s in t.get_symbols()
             if s.is_declared_global() and s.is_assigned()}
    return sorted({f"{name}:{t.get_lineno()} {t.get_name()} reads {s.get_name()}"
                   for t in tables for s in t.get_symbols()
                   if s.is_referenced() and s.get_name() not in held
                   and (t is top or s.is_global())})


def defined(tree) -> set:
    """Every name a module's text binds anywhere; ``None`` for one whose names cannot be read
    (a star import, a module `__getattr__`)."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out |= {(a.asname or a.name).split(".")[0] for a in n.names}
    return None if out & {"*", "__getattr__"} else out


def not_there(trees: dict) -> tuple:
    """``(findings, how many were read)``: each ``module.NAME`` in *trees* (``{path: tree}``)
    whose module is one of them and binds no such name, and each such name imported from it."""
    modules = {p[:-3].replace("/", ".").removesuffix(".__init__"): t
               for p, t in trees.items() if p.endswith(".py")}
    binds, found, read = {m: defined(t) for m, t in modules.items()}, [], [0]

    def lacks(module, name):
        read[0] += 1
        held = binds[module]
        return not (held is None or name in held or f"{module}.{name}" in modules
                    or name.startswith("__"))

    def visit(path, scope, names):
        own, inner, stack = [], [], list(ast.iter_child_nodes(scope))
        while stack:
            n = stack.pop()
            if isinstance(n, FUNCTIONS + (ast.ClassDef,)):
                inner.append(n)
                stack += getattr(n, "decorator_list", [])
                continue
            own.append(n)
            stack += ast.iter_child_nodes(n)
        names = dict(names)
        bound = {n.id for n in own if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
        if isinstance(scope, FUNCTIONS):
            a = scope.args
            bound |= {x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg)
                      if x}
        for name in bound:
            names.pop(name, None)                     # a local of that name is not the module
        for n in own:
            if isinstance(n, ast.Import):
                names.update({a.asname: a.name for a in n.names if a.asname and a.name in modules})
            elif isinstance(n, ast.ImportFrom) and not n.level:
                for a in n.names:
                    whole = f"{n.module}.{a.name}"
                    names.pop(a.asname or a.name, None)
                    if whole in modules:
                        names[a.asname or a.name] = whole
                    elif n.module in modules and a.name != "*" and lacks(n.module, a.name):
                        found.append(f"{path}:{n.lineno} imports {n.module}.{a.name}")
        for n in own:
            if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) \
                    and isinstance(n.value, ast.Name) and n.value.id in names \
                    and lacks(names[n.value.id], n.attr):
                found.append(f"{path}:{n.lineno} reads {names[n.value.id]}.{n.attr}")
        for n in inner:
            visit(path, n, names)

    for path, tree in trees.items():
        visit(path, tree, {})
    return sorted(found), read[0]


def test_every_bare_name_is_defined():
    files = product()
    assert len(files) >= 600, f"only {len(files)} files read: the scan lost its population"
    found = []
    for name, path in files.items():
        with open(path, encoding="utf-8") as fh:
            found += undefined(fh.read(), name)
    assert found == []


def test_every_name_read_from_a_product_module_is_defined_there():
    found, read = not_there({name: source_index.tree(path) for name, path in product().items()})
    assert read >= 12000, f"only {read} names read: the scan lost its population"
    assert found == []


def test_a_name_without_its_import_is_found_and_a_defined_one_is_not():
    planted = ("import os\nLATE = None\n\n"
               "def card(t, *rest, **kw):\n"
               "    from modules import fix_page as FP\n"
               "    global MADE\n"
               "    MADE = [x for x in rest if os.sep]\n"
               "    return CP.name_of(t), FP, kw, LATE, MADE, __file__, len(rest)\n")
    assert undefined(planted, "p.py") == ["p.py:4 card reads CP"]
    assert undefined("print(nowhere)\n", "p.py") == ["p.py:0 top reads nowhere"]


def test_a_name_its_module_does_not_bind_is_found_wherever_it_is_read():
    trees = {name: ast.parse(text) for name, text in {
        "modules/__init__.py": "",
        "modules/plans.py": "BOUND = 1\ndef name_of(t):\n    return t\n",
        "modules/any.py": "def __getattr__(name):\n    return name\n",
        "routes/card.py": (
            "from modules import plans as P, any as A\n"
            "from modules.plans import name_of, gone\n"
            "def ok(t):\n    return P.name_of(t), P.BOUND, A.whatever, P.__name__\n"
            "def local(P):\n    return P.anything\n"
            "def bad():\n    return lambda: P.derived_bound(1)\n")}.items()}
    assert not_there(trees)[0] == ["routes/card.py:2 imports modules.plans.gone",
                                   "routes/card.py:8 reads modules.plans.derived_bound"]
