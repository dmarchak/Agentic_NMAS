"""The AI's NEVERs that had no test (C3662's survey, 2026-11-14; C3681, C3682, C3683): from a
model's answer, no path in Mercury's code reaches a settings write, a secret's write, a
notification store's write, a template approval, an approval or a confirm, or a job's start.

**The graph.** Every module-level function and class of the product (`modules/`, `routes/`,
`app.py`) is a unit. A unit's edges are what it reaches by the file's own imports, parsed
(`test_ai_fix_rule.references`, an attribute of an imported name, a ``getattr`` of a constant,
an ``import_module``; a docstring or a comment names nothing), its bare calls of an imported name,
and its bare calls of a unit of its own file. **The entries** are the units of `modules/ai/` that
ask a model: those reaching `gateway.ask` or the read loop's `run`, which asks through the ask it
is given. Everything reachable from an entry is the answer's reach.

**The populations** (each a function whose call writes, every one derived or named with why):
- **settings** (C3681): the settings write path (`settings_schema.write_settings`, the file
  writer under it, `ratify`, `migrate`), each network's settings writer (`list_settings.write`);
  the heal policy's, the background switches', the device state class's and every card's writes
  all go through these, so reaching any of them is reaching one of these;
- **secrets** (C3682): `secrets_store.set_secret`, the credential store's one writer
  (`credentials._save`, under every profile, override, read-only account and notify secret);
- **notifications** (C3681): the teams store's one writer (`notify.teams._write`);
- **template approval** (C3681): the approvals file's one writer (`nsot.approval._save`, under
  `approve`, `revoke` and the acknowledgement);
- **approvals and confirms** (C3682): the approval queue's resolve (`approval_queue.mark_done` and
  its unguarded half), and every view of a route the gate table marks ``approve`` or ``confirm``
  (`route_gates.GATES`, derived from the app's own url map);
- **job starters** (C3683, measured 2026-11-14: `capture_job.start`, `deploy_job.start` and
  `deploy_job.start_restore` were NOT in tests/test_ai_fix_rule.py's derived run population, which
  holds the catalog's starters, confirm views, sends and the device hold): every module-level
  ``start`` or ``start_*`` of the product that starts a thread or a job (`Thread`, or the job
  registry's `capture_job.start`), and the plan engine's run.

**A callable handed on** (C3689): a unit reached also reaches every unit handed to it as an
argument anywhere in the product (`handed`: a name the caller's file binds, an attribute of one,
or one of its own units), so a writer handed to an AI function that calls its parameter is
reached, whoever hands it. It over-reaches on purpose: everything ever handed to a unit counts
on every path through it.

**What it assumes, and does not see.** A call through an object's attribute that no import
names (``self.x()``, a callable kept in a structure, a name built at run time) is no edge:
the read loop's ``ask`` is handed in, so `read_loop.run` is an entry by name
(tests/test_ai_fix_rule.py C scans for run functions referenced in modules/ai/). A class
reached is reached whole.
"""
import ast
import functools
import os

import pytest

from tests.source_index import tracked
from tests.test_ai_fix_rule import ROOT, _source, bindings, references

#: The asks: a unit reaching one of these asks a model.
ENTRIES = ("modules.ai.gateway.ask", "modules.ai.read_loop.run")

SETTINGS = ("modules.settings_schema.write_settings", "modules.config.save_user_settings",
            "modules.settings_schema.ratify", "modules.settings_schema.migrate",
            "modules.list_settings.write")
SECRETS = ("modules.secrets_store.set_secret", "modules.credentials._save")
NOTIFY = ("modules.notify.teams._write",)
TEMPLATES = ("modules.nsot.approval._save",)
APPROVALS = ("modules.approval_queue.mark_done", "modules.approval_queue._mark_done_unguarded")
#: Floors: the product's units, and the asking units, on 2026-11-14 (about 9,000 and 40).
UNITS_AT_LEAST = 8000
ENTRIES_AT_LEAST = 12
#: What the entries reach, at least (1,559 units before the families' executors, 2026-11-14).
REACH_AT_LEAST = 1200


def product_files() -> dict:
    """``{path: source}`` of every product file: what git tracks (`source_index.tracked`), and
    the files git does not track yet but does not ignore (a build in the working tree is
    product code too, and is scanned), both named by git, never by a walk of the disk. A
    planted module is added to this map by its test. A fresh map each call, read once a run
    (`_product_files`: about 40 s a test was this read and every file's parse, each test
    alike; the full suite of 2026-11-23, Phase 1)."""
    return dict(_product_files())


@functools.lru_cache(maxsize=None)
def _product_files() -> dict:
    import subprocess

    rels = [os.path.relpath(p, ROOT) for p in tracked("modules", "routes", suffix=".py")]
    rels.append("app.py")
    new = subprocess.run(["git", "-C", ROOT, "ls-files", "--others", "--exclude-standard",
                          "--", "modules", "routes"], capture_output=True, text=True,
                         check=True).stdout.split()
    rels += [p for p in new if p.endswith(".py")]
    return {r: _source(r) for r in sorted(set(rels)) if os.path.isfile(os.path.join(ROOT, r))}


def module_of(rel: str) -> str:
    rel = rel[:-3]
    if rel.endswith("/__init__"):
        rel = rel[: -len("/__init__")]
    return rel.replace("/", ".")


@functools.lru_cache(maxsize=None)
def units_of(rel: str, source: str) -> dict:
    """``{unit name: (reached dotted names, own-file units called)}`` for one file, kept by its
    path and exact source (a planted module's own source is its own key); read, never
    changed, by its callers."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    package = module_of(rel) if rel.endswith("__init__.py") else os.path.dirname(rel).replace(
        "/", ".")
    bound, _imported = bindings(tree, package)
    refs = references(source, package)
    out = {}
    tops = [n for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    names = {n.name for n in tops}
    for node in tops:
        lo, hi = node.lineno, node.end_lineno or node.lineno
        reached = {name for line, name in refs if lo <= line <= hi}
        local = set()
        for n, shadowed in _names_in_scope(node):
            if n.id in shadowed:
                # A parameter or a local of the function it is read in (``run`` the keyword of
                # a method, beside a module-level ``run``): that name, never the unit.
                continue
            if n.id in bound and n.called:
                reached.add(bound[n.id])
            elif n.id in names and (n.called or n.id != node.name):
                local.add(n.id)              # a call, or a unit handed on (a job, a callback)
        out[node.name] = (reached, local)
    return out


class _Read(ast.Name):
    """A name read, and whether it is called (`_names_in_scope`)."""


def _bound_in(fn) -> set:
    """The names *fn* binds itself, so a read of them in its body is its own (Python's rule: a
    name assigned anywhere in a function is local to it): its parameters, every name it stores
    or deletes, imports, and the functions and classes it defines, less those it declares
    ``global`` or ``nonlocal``. Nested functions' own bindings are theirs, not *fn*'s."""
    a = fn.args
    out = {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs}
    out |= {x.arg for x in (a.vararg, a.kwarg) if x}
    free = set()
    todo = list(fn.body) if not isinstance(fn, ast.Lambda) else [fn.body]
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            todo.extend(n.decorator_list)
            continue
        if isinstance(n, ast.Lambda):
            continue
        if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            # A comprehension's targets are its own scope's, never the function's: only what
            # it computes is walked, so its loop name shadows nothing outside it.
            todo.extend(x for x in (getattr(n, "elt", None), getattr(n, "key", None),
                                    getattr(n, "value", None)) if x is not None)
            for g in n.generators:
                todo.append(g.iter)
                todo.extend(g.ifs)
            continue
        if isinstance(n, (ast.Global, ast.Nonlocal)):
            free |= set(n.names)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            out.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out |= {(al.asname or al.name).split(".")[0] for al in n.names}
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        todo.extend(ast.iter_child_nodes(n))
    return out - free


def _names_in_scope(node):
    """Each name *node* reads, as ``(name, shadowed)``: *shadowed* the names the functions
    around the read bind themselves (`_bound_in`), so a parameter or a local that shares a
    module-level unit's name is not read as that unit. ``name.called`` says whether the read is
    a call's function. A class body's own names do not shadow its methods' reads (Python's
    class scope is not enclosing)."""
    calls = {id(n.func) for n in ast.walk(node)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}

    def walk(n, shadowed):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            for d in getattr(n, "decorator_list", ()):
                yield from walk(d, shadowed)
            a = n.args
            outer = a.defaults + [d for d in a.kw_defaults if d is not None]
            # Annotations are read where the function is defined, as its defaults are.
            outer += [x.annotation for x in a.posonlyargs + a.args + a.kwonlyargs
                      + [v for v in (a.vararg, a.kwarg) if v] if x.annotation is not None]
            if getattr(n, "returns", None) is not None:
                outer.append(n.returns)
            for d in outer:
                yield from walk(d, shadowed)
            inner = shadowed | _bound_in(n)
            for child in (n.body if isinstance(n.body, list) else [n.body]):
                yield from walk(child, inner)
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            read = _Read(id=n.id, ctx=n.ctx)
            read.called = id(n) in calls
            yield read, shadowed
            return
        for child in ast.iter_child_nodes(n):
            yield from walk(child, shadowed)

    yield from walk(node, frozenset())


def graph(files: dict) -> dict:
    """``{"module.unit": (reached dotted names, own-module units)}`` over *files*."""
    out = {}
    for rel, source in files.items():
        module = module_of(rel)
        for name, (reached, local) in units_of(rel, source).items():
            out[f"{module}.{name}"] = (reached, {f"{module}.{n}" for n in local})
    return out


@functools.lru_cache(maxsize=None)
def handed_of(rel: str, source: str) -> tuple:
    """``((callee, handed), ...)``: each call in *rel* whose function is a name the file binds
    or one of its own module-level units, with each argument that is such a name too (C3689: a
    writer handed to an AI function, which calls its parameter, is reached through the call,
    wherever the call is written). A parameter or a local is never a unit (the shadowing
    `units_of` applies), and an argument that is called there is the callee's input, not a
    callable handed on."""
    from tests.test_ai_fix_rule import resolved

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return ()
    module = module_of(rel)
    package = module if rel.endswith("__init__.py") else os.path.dirname(rel).replace("/", ".")
    bound, _imported = bindings(tree, package)
    own = {n.name for n in tree.body
           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    shadow = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            names = _bound_in(fn)
            if names:
                for n in ast.walk(fn):
                    shadow.setdefault(id(n), set()).update(names)

    def unit(expr) -> str:
        names = shadow.get(id(expr), set())
        if isinstance(expr, ast.Name):
            if expr.id in names:
                return ""
            if expr.id in own:
                return f"{module}.{expr.id}"
        root = expr
        while isinstance(root, ast.Attribute):
            root = root.value
        if isinstance(root, ast.Name) and root.id in names:
            return ""
        return resolved(expr, bound) if isinstance(expr, (ast.Name, ast.Attribute)) else ""

    out = set()
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        callee = unit(call.func)
        if not callee:
            continue
        for arg in list(call.args) + [k.value for k in call.keywords]:
            if isinstance(arg, ast.Starred):
                arg = arg.value
            got = unit(arg)
            if got:
                out.add((callee, got))
    return tuple(sorted(out))


#: Callees whose handed units are not reached through them, each with why (C3689, measured
#: 2026-12-31: the one path the widening added on the product ran an AI read's announce through
#: the reader wake into `Reader`, and from there into every reader's own read).
RUN_ON_THEIR_OWN = {
    "modules.reader_job.Reader": "each reader's read is handed to it once, at registration; the "
                                 "reader job runs it on its own cadence over its own reads, and "
                                 "a wake asks it to run sooner, handing it nothing",
}


def handed(files: dict, units: dict) -> dict:
    """``{unit: the units handed to it as an argument anywhere in *files*}`` (`handed_of`),
    each name landed on its unit (`_unit_for`); a name that is no unit (a library's) is left,
    and so is a callee of `RUN_ON_THEIR_OWN`."""
    out = {}
    for rel, source in files.items():
        for callee, got in handed_of(rel, source):
            c, g = _unit_for(callee, units), _unit_for(got, units)
            if c in RUN_ON_THEIR_OWN:
                continue
            if c and g and g != c:
                out.setdefault(c, set()).add(g)
    return out


def _unit_for(name: str, units: dict) -> str:
    """The unit a dotted name lands on: itself, or the unit it is an attribute of."""
    while name and name not in units:
        name = name.rpartition(".")[0]
    return name


def family_runs(files: dict) -> set:
    """Every read family's executor (`read_loop.ReadFamily(..., run=...)` in modules/ai/): the
    read loop calls it with what a model asked for, through the family, never by name, so it
    is an entry of its own."""
    out = set()
    for rel, source in files.items():
        if rel.startswith("modules/ai/"):
            out |= _family_runs_of(rel, source)
    return {o for o in out if o}


@functools.lru_cache(maxsize=None)
def _family_runs_of(rel: str, source: str) -> frozenset:
    """`family_runs` of one file under modules/ai/, kept by its path and exact source."""
    out = set()
    module = module_of(rel)
    tree = ast.parse(source)
    bound, _ = bindings(tree, os.path.dirname(rel).replace("/", "."))
    own = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(
                node.func, "id", "")) == "ReadFamily"):
            continue
        for kw in node.keywords:
            if kw.arg == "run" and isinstance(kw.value, ast.Name):
                name = kw.value.id
                out.add(f"{module}.{name}" if name in own else bound.get(name, ""))
            elif kw.arg == "run" and isinstance(kw.value, ast.Attribute):
                from tests.test_ai_fix_rule import resolved
                out.add(resolved(kw.value, bound))
    return frozenset(o for o in out if o)


def entries(units: dict, files: dict = None) -> list:
    asking = {u for u, (reached, _l) in units.items() if u.startswith("modules.ai.")
              and any(r == e or r.startswith(e + ".") for r in reached for e in ENTRIES)}
    runs = family_runs(files) if files is not None else set()
    return sorted(asking | {r for r in runs if r in units})


def reach(units: dict, start, given: dict = None) -> dict:
    """``{unit: the unit it was reached from}`` for everything reachable from *start*; a unit
    reached reaches what it is handed too (*given*, `handed`'s map: C3689)."""
    given = given or {}
    seen = {s: "" for s in start}
    todo = list(start)
    while todo:
        u = todo.pop()
        reached, local = units.get(u, (set(), set()))
        for nxt in sorted({_unit_for(r, units) for r in reached} | set(local)
                          | given.get(u, set())):
            if nxt and nxt not in seen:
                seen[nxt] = u
                todo.append(nxt)
    return seen


def path_to(seen: dict, unit: str) -> list:
    out = [unit]
    while seen.get(out[-1]):
        out.append(seen[out[-1]])
    return out[::-1]


def job_starters(units: dict) -> set:
    """Every module-level ``start``/``start_*`` that starts a thread or a job, and the plan
    engine's run (C3683)."""
    out = set()
    for u, (reached, _local) in units.items():
        name = u.rpartition(".")[2]
        if not (name == "start" or name.startswith("start_")):
            continue
        if any(r.endswith(".Thread") or r == "modules.nsot.capture_job.start"
               for r in reached):
            out.add(u)
    if "modules.plan_engine.run" in units:
        out.add("modules.plan_engine.run")
    return out


def gated_views(app, kinds=("approve", "confirm")) -> set:
    """The views of every route the gate table marks one of *kinds*, dotted."""
    import inspect

    from modules import route_gates as G

    out = set()
    for endpoint, gate in G.GATES.items():
        if gate.kind not in kinds:
            continue
        view = app.view_functions.get(endpoint)
        if view is not None:
            view = inspect.unwrap(view)
            out.add(f"{view.__module__}.{view.__name__}")
    return out


def findings(seen: dict, population) -> list:
    return sorted(" -> ".join(path_to(seen, u)) for u in seen if u in set(population))


@pytest.fixture(scope="module")
def world():
    import app as A
    files = product_files()
    units = graph(files)
    start = entries(units, files)
    given = handed(files, units)
    return {"app": A.app, "units": units, "entries": start, "given": given,
            "seen": reach(units, start, given)}


class TestThePopulations:
    def test_the_graph_and_its_entries_have_their_floors(self, world):
        assert len(world["units"]) >= UNITS_AT_LEAST, len(world["units"])
        assert len(world["entries"]) >= ENTRIES_AT_LEAST, world["entries"]
        # The read families' executors are entries (the loop calls them through the family).
        assert {"modules.ai.router_reads.run", "modules.ai.fixit_reads.run"} <= set(
            world["entries"]), world["entries"]
        # The reach is real: an answer's own path through the door, the incident's record,
        # the catalog's preview and the reads engine is in it (measured 2026-11-14: about 1,600
        # units of 10,500).
        seen = world["seen"]
        assert len(seen) >= REACH_AT_LEAST, len(seen)
        for one in ("modules.ai.fix_proposal.for_incident",
                    "modules.fixit.incident.record_proposal", "modules.heal.catalog.preview",
                    "modules.nsot.reads.run", "modules.ai.calls.record_use"):
            assert one in seen, one
        for one in ("modules.ai.fixit_troubleshoot.troubleshoot",
                    "modules.ai.heal_analysis.analyse", "modules.ai.explain.explain"):
            assert one in world["entries"] or any(
                e.startswith(one.rpartition(".")[0] + ".") for e in world["entries"]), one

    def test_every_named_writer_is_a_unit_of_the_product(self, world):
        for name in SETTINGS + SECRETS + NOTIFY + TEMPLATES + APPROVALS:
            assert name in world["units"], name

    def test_the_job_starters_are_derived_and_hold_the_three_measured(self, world):
        found = job_starters(world["units"])
        assert {"modules.nsot.capture_job.start", "modules.deploy_job.start",
                "modules.deploy_job.start_restore"} <= found, sorted(found)
        assert len(found) >= 6, sorted(found)

    def test_the_gated_views_are_derived_from_the_gate_table(self, world):
        views = gated_views(world["app"])
        assert len(views) >= 20, len(views)
        assert all(v in world["units"] for v in views), sorted(v for v in views
                                                             if v not in world["units"])


class TestNoAnswerReaches:
    """From every unit that asks a model, nothing reachable writes."""

    def test_no_settings_write(self, world):
        assert findings(world["seen"], SETTINGS) == []

    def test_no_secret_write(self, world):
        assert findings(world["seen"], SECRETS) == []

    def test_no_notification_or_template_approval_write(self, world):
        assert findings(world["seen"], NOTIFY + TEMPLATES) == []

    def test_no_approval_and_no_confirm(self, world):
        assert findings(world["seen"], APPROVALS + tuple(gated_views(world["app"]))) == []

    def test_no_job_is_started(self, world):
        assert findings(world["seen"], job_starters(world["units"])) == []


PLANTED = {
    "a settings write": ("from modules.settings_schema import write_settings\n"
                         "from modules.ai import gateway\n\n"
                         "def act(answer):\n    gateway.ask('x')\n"
                         "    write_settings({'heal_mode': answer})\n", SETTINGS),
    "through a helper": ("from modules.ai import gateway\n\n"
                         "def _apply(v):\n    from modules import list_settings\n"
                         "    list_settings.write('Default', v)\n\n"
                         "def act(answer):\n    gateway.ask('x')\n    _apply(answer)\n",
                         SETTINGS),
    "a secret": ("import modules.secrets_store as S\nfrom modules.ai import gateway\n\n"
                 "def act(answer):\n    gateway.ask('x')\n    S.set_secret('k', answer)\n",
                 SECRETS),
    "a credential": ("from modules import credentials\nfrom modules.ai import read_loop\n\n"
                     "def act(a):\n    read_loop.run(a)\n    credentials.save_profile('p', a)\n",
                     SECRETS),
    "an approval": ("from modules import approval_queue as Q\nfrom modules.ai import gateway\n\n"
                    "def act(a):\n    gateway.ask('x')\n    Q.mark_done(a)\n", APPROVALS),
    "a template approval": ("from modules.nsot.approval import approve\n"
                            "from modules.ai import gateway\n\n"
                            "def act(a):\n    gateway.ask('x')\n    approve('r', 't', [])\n",
                            TEMPLATES),
    "a job": ("from modules import deploy_job\nfrom modules.ai import gateway\n\n"
              "def act(a):\n    gateway.ask('x')\n    deploy_job.start('Default', [], {}, {})\n",
              "starters"),
}


@pytest.mark.parametrize("writer", SETTINGS + SECRETS + NOTIFY + TEMPLATES + APPROVALS)
def test_each_named_writer_is_held_by_its_own_name(world, writer):
    """Each writer of the populations, called by a planted answer handler, is found as itself:
    a path ending at that writer (so no writer is held only through another one under it)."""
    module, _, name = writer.rpartition(".")
    files = dict(product_files())
    files["modules/ai/planted_fixer.py"] = (
        f"from {module} import {name} as target\nfrom modules.ai import gateway\n\n"
        "def act(a):\n    gateway.ask('x')\n    target(a)\n")
    units = graph(files)
    seen = reach(units, entries(units, files))
    found = findings(seen, (writer,))
    assert found and all(f.endswith(" -> " + writer) for f in found), found
    assert any(f.startswith("modules.ai.planted_fixer.act -> " + writer) for f in found), found


@pytest.mark.parametrize("name", sorted(PLANTED))
def test_a_planted_answer_handler_reaching_a_writer_is_found(world, name):
    """The control beside each property: a planted module under modules/ai/ that asks a model
    and then writes is found, its path named, by the same graph over the real product."""
    source, population = PLANTED[name]
    files = dict(product_files())
    files["modules/ai/planted_fixer.py"] = source
    units = graph(files)
    start = entries(units, files)
    assert "modules.ai.planted_fixer.act" in start
    seen = reach(units, start)
    pop = job_starters(units) if population == "starters" else population
    found = findings(seen, pop)
    assert found and all(f.startswith("modules.ai.planted_fixer.act") for f in found), found
    # The first writer on the path is the one the planted module calls: each is held by name.
    first = {"through a helper": "modules.list_settings.write",
             "a credential": "modules.credentials._save",
             "a template approval": "modules.nsot.approval._save",
             "a job": "modules.deploy_job.start"}.get(name)
    if first:
        assert any(f.endswith(" -> " + first) for f in found), (first, found)


def test_what_reaches_no_writer_is_not_found(world):
    """A planted answer handler that only reads settings and records its call is not found."""
    files = dict(product_files())
    files["modules/ai/planted_reader.py"] = (
        "from modules.settings_schema import get_setting\nfrom modules.ai import gateway\n\n"
        "def act(a):\n    gateway.ask('x')\n    return get_setting('heal_mode')\n")
    units = graph(files)
    seen = reach(units, ["modules.ai.planted_reader.act"])
    assert findings(seen, SETTINGS + SECRETS + NOTIFY + TEMPLATES + APPROVALS) == []


#: A module with a writer named ``store`` at module level, and an answer handler whose own
#: parameter, local or loop name is also ``store`` (`units_of`'s shadowing).
SHADOW = ("import modules.secrets_store as S\nfrom modules.ai import gateway\n\n"
          "def store(v):\n    S.set_secret('k', v)\n\n"
          "class Kept:\n    def keep(self, store=''):\n        return {'store': str(store)}\n\n"
          "def act(a, store=None):\n    gateway.ask('x')\n    return store(a) if store else a\n\n"
          "def act_local(a):\n    gateway.ask('x')\n    store = len\n    return store(a)\n\n"
          "def act_kept(a):\n    gateway.ask('x')\n    return Kept().keep(a)\n")


def test_a_parameter_or_local_named_as_a_unit_is_not_that_unit(world):
    """The scan's false path of 2026-11-18 (`modules.ai.read_loop._read_key` reached
    `command_plan_run.Reused` for its pure `key`, and `Reused.keep`'s keyword parameter named
    ``run`` was read as the module's `command_plan_run.run`, so the AI's answer appeared to reach
    the pipeline, a credential's write and a teams note): a parameter, a local or a method's
    keyword that shares a module-level unit's name is that name, never the unit. The real
    product's `Reused` reaches no run; the controls beside it, a unit handed on by name and one
    called, are still found."""
    files = dict(product_files())
    files["modules/ai/planted_shadow.py"] = SHADOW
    units = graph(files)
    for name in ("act", "act_local", "act_kept"):
        seen = reach(units, [f"modules.ai.planted_shadow.{name}"])
        assert findings(seen, SECRETS) == [], name
    assert "modules.nsot.command_plan_run.run" not in \
        units["modules.nsot.command_plan_run.Reused"][1]
    # The controls: the module-level writer handed on, and called, is found.
    handed = SHADOW + "\ndef act_handed(a, job=None):\n    gateway.ask('x')\n    return job or store\n"
    called = SHADOW + "\ndef act_called(a):\n    gateway.ask('x')\n    store(a)\n"
    for source, name in ((handed, "act_handed"), (called, "act_called")):
        files["modules/ai/planted_shadow.py"] = source
        units = graph(files)
        seen = reach(units, [f"modules.ai.planted_shadow.{name}"])
        assert findings(seen, SECRETS) == [
            f"modules.ai.planted_shadow.{name} -> modules.ai.planted_shadow.store -> "
            "modules.secrets_store.set_secret"], name


#: C3689: an answer handler that calls the callable it is given, and a caller outside the AI's
#: modules that hands it a secret's writer (an attribute of an imported module, a bare imported
#: name, an own-file unit), or only its own parameter that shares the writer's name.
HANDED_AI = ("from modules.ai import gateway\n\n"
             "def act(a, keep=None):\n    gateway.ask('x')\n    keep(a)\n")
HANDED_CALLERS = {
    "attribute": ("import modules.secrets_store as S\nfrom modules.ai import planted_handed\n\n"
                  "def view():\n    planted_handed.act('x', keep=S.set_secret)\n"),
    "imported": ("from modules.secrets_store import set_secret\n"
                 "from modules.ai.planted_handed import act\n\n"
                 "def view():\n    act('x', set_secret)\n"),
    "own": ("import modules.secrets_store as S\nfrom modules.ai import planted_handed as P\n\n"
            "def _store(v):\n    S.set_secret('k', v)\n\n"
            "def view():\n    P.act('x', keep=_store)\n"),
}


@pytest.mark.parametrize("how", sorted(HANDED_CALLERS))
def test_c3689_a_writer_handed_to_an_answer_handler_is_reached(how):
    """C3689: the graph saw no call of a parameter, so a writer handed to an AI function by a
    caller outside the AI's reach was never reached. A unit reached now reaches every unit
    handed to it as an argument anywhere in the product (`handed`), each way a name is
    handed."""
    files = dict(product_files())
    files["modules/ai/planted_handed.py"] = HANDED_AI
    files["routes/planted_handing.py"] = HANDED_CALLERS[how]
    units = graph(files)
    seen = reach(units, ["modules.ai.planted_handed.act"], handed(files, units))
    found = findings(seen, SECRETS)
    assert found and found[0].startswith("modules.ai.planted_handed.act -> "), found
    assert found[0].endswith("modules.secrets_store.set_secret"), found


def test_c3689_the_widening_reaches_further_and_each_exception_is_live(world):
    """The widened reach is larger than the reach by calls alone (3,195 units to 3,281 on the
    product, 2026-12-31; 4,559 before the reader job's exception), and each callee
    `RUN_ON_THEIR_OWN` names is a unit of the product that something is handed to, so an
    exception outliving its callee is found."""
    units, files = world["units"], product_files()
    assert len(world["given"]) >= 20, len(world["given"])
    assert len(world["seen"]) > len(reach(units, world["entries"])), len(world["seen"])
    for callee in RUN_ON_THEIR_OWN:
        assert callee in units, callee
        assert any(_unit_for(c, units) == callee
                   for rel, source in files.items() for c, _g in handed_of(rel, source)), callee


def test_c3689_a_parameter_sharing_a_writer_s_name_is_not_the_writer():
    """The control: a caller handing on only its own parameter named ``set_secret`` hands no
    writer (the shadowing `units_of` applies, here too)."""
    files = dict(product_files())
    files["modules/ai/planted_handed.py"] = HANDED_AI
    files["routes/planted_handing.py"] = (
        "from modules.secrets_store import set_secret\n"
        "from modules.ai.planted_handed import act\n\n"
        "def view(set_secret=print):\n    act('x', set_secret)\n")
    units = graph(files)
    assert findings(reach(units, ["modules.ai.planted_handed.act"], handed(files, units)),
                    SECRETS) == []


# ── C3682: a model's text never fills a secret field ─────────────────────────────────────────

#: A field a secret goes in, by its name: a password, a passphrase, a secret, a token, a key.
SECRETISH = r"(password|passphrase|secret|token|api_key|private_key|community)"


def _fields(schema, path=""):
    """``(where, field name)`` for every property of a JSON schema, at any depth (its
    properties, items, any/all/one of, and its definitions)."""
    if not isinstance(schema, dict):
        return
    for name, sub in (schema.get("properties") or {}).items():
        yield f"{path}.{name}", name
        yield from _fields(sub, f"{path}.{name}")
    for key in ("items", "additionalProperties"):
        if isinstance(schema.get(key), dict):
            yield from _fields(schema[key], f"{path}.{key}")
    for key in ("anyOf", "allOf", "oneOf"):
        for i, sub in enumerate(schema.get(key) or []):
            yield from _fields(sub, f"{path}.{key}[{i}]")
    for name, sub in (schema.get("$defs") or {}).items():
        yield from _fields(sub, f"$defs.{name}")


def secret_fields(models) -> list:
    """Each field of *models* (``{label: a pydantic model}``) a secret would go in: one of
    `secrets_store.SECRET_KEYS`, or one named as a secret (`SECRETISH`)."""
    import re

    from modules import secrets_store

    keys, pattern = set(secrets_store.SECRET_KEYS), re.compile(SECRETISH, re.I)
    return sorted(f"{label}{where}" for label, model in models.items()
                  for where, field in _fields(model.model_json_schema())
                  if field in keys or pattern.search(field))


def test_no_ai_schema_has_a_field_a_secret_goes_in():
    """Every registered AI answer schema (`schemas.REGISTRY`): no field, at any depth, is one a
    secret goes in, so a model's answer has nowhere to type one, and nothing filled from an
    answer can carry one into a secret field (C3682)."""
    from modules.ai import schemas

    assert len(schemas.REGISTRY) >= 20, len(schemas.REGISTRY)
    assert secret_fields({f"{n}.v{v}": m for (n, v), m in schemas.REGISTRY.items()}) == []


def test_no_catalog_operation_or_plan_takes_a_secret():
    """What an answer may fill: the catalog's operations' parameters (`heal.catalog.CATALOG`)
    and the plan engine's steps and plans (`plan_engine.STEP_KINDS`, `PLANS`, the forms it fills
    from an answer): none is a secret's, so a pre-filled form leaves every secret empty."""
    import re

    from modules import plan_engine
    from modules.heal import catalog

    pattern, names = re.compile(SECRETISH, re.I), []
    for key, op in catalog.CATALOG.items():
        names += [(f"catalog {key}", p.name) for p in op.params]
    for key, kind in plan_engine.STEP_KINDS.items():
        names += [(f"step {key}", p.name) for p in kind.params]
    for key, plan in plan_engine.PLANS.items():
        names += [(f"plan {key}", p.name) for p in plan.params]
    assert len(names) >= 10, names
    assert [n for n in names if pattern.search(n[1])] == []


def test_the_secret_field_scan_finds_a_planted_one():
    """The control: a planted answer schema with a secret field two levels down, and one named
    by a secret's settings key, are both found."""
    from typing import Optional

    from modules import secrets_store
    from modules.ai.schemas import StrictModel

    class Inner(StrictModel):
        enable_secret: Optional[str]

    class Planted(StrictModel):
        operation: str
        params: list[Inner]

    key = sorted(secrets_store.SECRET_KEYS)[0]
    Keyed = type("Keyed", (StrictModel,), {"__annotations__": {key: str}})
    found = secret_fields({"planted": Planted, "keyed": Keyed})
    assert any(f.endswith("enable_secret") for f in found), found
    assert any(f.endswith(key) for f in found), found
