"""What a v2 route hands its template, and what the template reads of it.

**Not a test module.** Stage 7 section 10, acceptance criterion 4 ("payloads drawn"), re-based
on v2 (P7-04, 2026-10-15). Today's pages draw in the browser from JSON, and
`tests/payload_render.py` compares a JSON payload with the shipped JavaScript that reads it.
v2 draws on the server: a route builds a context and `render_template` draws it, so the
payload IS the context, and the renderer IS the template.

**What it compares, and at what grain:**

* **Carried keys** come from a REAL render: Flask's `template_rendered` signal, connected while
  the pages and fragments are requested through the test client, records the context each
  route passed (`render_template(name, **ctx)`), never a hand-built dict. A key is every
  top-level name the route passed and every key NAME at every depth beneath it: a dict's keys,
  a dataclass's fields, a named tuple's fields. What every page receives without its route
  asking (Flask's `request`, `session`, `g`, `config`, and the context processors' names) is
  not the route's payload and is left out, when it holds the value injected: a route that
  passes its own value under one of those names (`g=` for its payload) has shadowed it, and
  that value is examined (`given`; C2082).
* **Template reads** come from the template's Jinja AST, parsed by the app's own environment
  (`jinja_env.parse`), and from every template it extends, includes or imports, followed by
  name: a name loaded, an attribute (`x.name`), a constant subscript (`x['name']`), a
  constant `.get('name')`, a constant `'name' in x`, and a filter's or test's attribute
  argument (`map(attribute='name')`, `selectattr('name')`, `sort(attribute='name')`,
  `groupby('name')`). Parsed, never matched as text: a template's comments and prose name
  fields they do not draw.
* **Keys read as data:** a dict the template iterates (`for k in x`, `x.items()`,
  `x.values()`, `x.keys()`, `x | dictsort`) or indexes by a variable (`x[row.kind]`) has DATA
  as its keys (a device, an outcome), drawn by iteration, never by name: its keys are not
  examined, its values are. So is a dict its PRODUCER keys by data (`DATA_KEYED`, each
  recognised by the dict holding it, with its reason): the comparison is by name, so where a
  page reads a dict of the same name on another object, the producer's data keys would
  otherwise be compared as names.
* **Handed on whole:** a value passed to `tojson` reaches the page whole (a confirm body, a
  script's data); nothing beneath it is examined.

**What it cannot see, stated so it is not read as seen:** the comparison is by key NAME
within one template's closure, not by path, so a key read on another object with the same
name (`name`, `host`, `ok`) counts as read; a key the fixture's render does not carry is not
examined; a Python filter or global the template calls (`gate`, `one_run`, `age_words`) may
read keys itself, and those keys read as undrawn unless the template also names them; and a
template no measured request renders is not examined at all (the test names those).

**The loops, which state the test data reaches (C1274):** a key carried in an EMPTY list hides
every field its items would carry, from the comparison above and from every check that
photographs the page: the loop's body never drew. So while the walk runs, every `{% for %}` in
a v2 template is compiled with one mark more, first in its body (`recording_loops`): the body
ran at least once, on this template's line. The population is every `{% for %}` in every
template the measured renders reach (`loops`), each named by its template and its iterable as
written (`{% for d in s.skipped %}` is `s.skipped`), a second loop over the same iterable in
the same template numbered `#2`. A loop whose body never drew is one the fixtures do not reach:
its collection was empty (or absent) in every render, or the branch holding it never ran. What
it cannot see: a collection drawn by a filter (`join`, `map`, `length`) rather than a loop, and
which item reached a nested field (a loop over rows drew if ANY row was drawn).
"""

import contextlib
import dataclasses
import os
import re
import weakref
from html import unescape
from typing import NamedTuple

from jinja2 import nodes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: The approved title rule (docs/UI_RULES.md, "A title is a summary of at most 70 characters"),
#: its one bound `said.TITLE_MAX`, read for every h1, h2 and h3 the walk draws (C3543).
from modules.heal.said import TITLE_MAX as HEADING_MAX  # noqa: E402
from tests.fake_clock import patch_product_clock
_HEADING = re.compile(r"<h([123])\b[^>]*>(.*?)</h\1>", re.S)
_TAG = re.compile(r"<[^>]+>")

#: Filters and tests whose constant first argument names an attribute read on each item.
_ATTR_FIRST = {"selectattr", "rejectattr", "groupby", "attr"}
#: Filters whose `attribute=` keyword names an attribute read on each item.
_ATTR_KW = {"map", "sort", "sum", "min", "max", "unique", "groupby", "selectattr", "rejectattr"}
#: A dict's keys as data: these methods and filters iterate it.
_ITERATES = {"items", "values", "keys"}
_ITER_FILTERS = {"dictsort", "items"}


def _terminal(node):
    """The name a value is reached by: `x` for Name, `b` for `a.b`, `'b'` for `a['b']`."""
    if isinstance(node, nodes.Name):
        return node.name
    if isinstance(node, nodes.Getattr):
        return node.attr
    if isinstance(node, nodes.Getitem) and isinstance(node.arg, nodes.Const) \
            and isinstance(node.arg.value, str):
        return node.arg.value
    # `(m.variables or {})` and `x | default({})` are still `variables` and `x`.
    if isinstance(node, nodes.Or):
        return _terminal(node.left)
    if isinstance(node, nodes.Filter) and node.name in ("default", "d") and node.node is not None:
        return _terminal(node.node)
    return None


def _const_str(node):
    return node.value if isinstance(node, nodes.Const) and isinstance(node.value, str) else None


class Reads:
    """What one template, with everything it extends, includes and imports, reads."""

    def __init__(self):
        self.names = set()       # every name and key it reads
        self.iterated = set()    # names whose dict value is iterated or indexed by data
        self.whole = set()       # names handed whole to `tojson`
        self.templates = set()   # the closure, by name
        self.dynamic = set()     # an include or import by a non-constant name, by template
        self.aliases = {}        # `{% set ops = r.operands %}`: ops -> operands

    def merge(self, other):
        for field in ("names", "iterated", "whole", "templates", "dynamic"):
            getattr(self, field).update(getattr(other, field))
        self.aliases.update(other.aliases)

    def resolve(self):
        """A name set or bound to another value stands for it: iterating or handing on the
        alias iterates or hands on what it names."""
        for _ in range(len(self.aliases) + 1):
            grew = False
            for alias, source in self.aliases.items():
                for field in (self.iterated, self.whole):
                    if alias in field and source not in field:
                        field.add(source)
                        grew = True
            if not grew:
                break


def _scan(ast, reads: Reads, follow: list):
    for node in ast.find_all(nodes.Node):
        if isinstance(node, nodes.Name) and node.ctx == "load":
            reads.names.add(node.name)
        elif isinstance(node, nodes.Getattr):
            reads.names.add(node.attr)
            if node.attr in _ITERATES:
                t = _terminal(node.node)
                if t:
                    reads.iterated.add(t)
        elif isinstance(node, nodes.Getitem):
            key = _const_str(node.arg)
            if key is not None:
                reads.names.add(key)
            elif not isinstance(node.arg, (nodes.Const, nodes.Slice)):
                t = _terminal(node.node)
                if t:
                    reads.iterated.add(t)
        elif isinstance(node, nodes.Call):
            if isinstance(node.node, nodes.Getattr) and node.node.attr == "get" and node.args:
                key = _const_str(node.args[0])
                if key is not None:
                    reads.names.add(key)
                else:                     # `words.get(o.outcome, ...)`: keys looked up by data
                    t = _terminal(node.node.node)
                    if t:
                        reads.iterated.add(t)
        elif isinstance(node, (nodes.Filter, nodes.Test)):
            if node.name in _ATTR_FIRST and node.args:
                key = _const_str(node.args[0])
                if key is not None:
                    reads.names.add(key)
            if node.name in _ATTR_KW:
                for kw in node.kwargs:
                    if kw.key == "attribute" and _const_str(kw.value) is not None:
                        # `attribute='a.b'` reads a, then b
                        reads.names.update(_const_str(kw.value).split("."))
            if isinstance(node, nodes.Filter) and node.node is not None:
                t = _terminal(node.node)
                if t and node.name in _ITER_FILTERS:
                    reads.iterated.add(t)
                if t and node.name == "tojson":
                    reads.whole.add(t)
        elif isinstance(node, nodes.Compare):
            key = _const_str(node.expr)
            if key is not None and any(op.op in ("in", "notin") for op in node.ops):
                reads.names.add(key)
        elif isinstance(node, nodes.For):
            t = _terminal(node.iter)
            if t:
                reads.iterated.add(t)
        elif isinstance(node, nodes.Assign) and isinstance(node.target, nodes.Name):
            t = _terminal(node.node)
            if t and t != node.target.name:
                reads.aliases[node.target.name] = t
        elif isinstance(node, nodes.With):
            for target, value in zip(node.targets, node.values):
                t = _terminal(value)
                if isinstance(target, nodes.Name) and t and t != target.name:
                    reads.aliases[target.name] = t
        elif isinstance(node, (nodes.Include, nodes.Import, nodes.FromImport, nodes.Extends)):
            name = _const_str(node.template)
            if name is not None:
                follow.append(name)
            elif isinstance(node.template, (nodes.List, nodes.Tuple)):
                follow.extend(n for n in (_const_str(i) for i in node.template.items) if n)
            else:
                reads.dynamic.add(True)


_READS: dict = {}

#: Each template's parsed tree, by its environment (held weakly) and then by its name AND its
#: exact text, so a changed text is parsed again. Each page's closure parsed every template
#: it reaches again (the base, the macros), 1,023 parses and about 13 s of a profiled walk's
#: 93 s (the week plan's Stage 2, C4184); `_scan` reads a tree and never changes it.
_PARSED = weakref.WeakKeyDictionary()


def _parse(env, name: str, source: str):
    trees = _PARSED.setdefault(env, {})
    key = (name, source)
    if key not in trees:
        trees[key] = env.parse(source)
    return trees[key]


def template_reads(env, name: str) -> Reads:
    """*name*'s reads, with its whole closure, parsed by *env* (the app's own environment, so
    its extensions and syntax are the ones that draw the page)."""
    if name in _READS:
        return _READS[name]
    out, todo = Reads(), [name]
    while todo:
        t = todo.pop()
        if t in out.templates:
            continue
        out.templates.add(t)
        source, _filename, _up = env.loader.get_source(env, t)
        follow: list = []
        _scan(_parse(env, t, source), out, follow)
        if out.dynamic and True in out.dynamic:
            out.dynamic.discard(True)
            out.dynamic.add(t)
        todo += follow
    out.resolve()
    _READS[name] = out
    return out


def _fields(obj):
    """A value's named parts, or None when it has none a template could read by name."""
    if isinstance(obj, dict):
        return obj.items()
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return ((f.name, getattr(obj, f.name, None)) for f in dataclasses.fields(obj))
    if isinstance(obj, tuple) and hasattr(obj, "_fields"):
        return zip(obj._fields, obj)
    return None


#: Dicts whose PRODUCER keys them by data, whatever a template reads by the same name:
#: ``{key: (the keys of the dict holding it that recognise it, why its keys are data)}``. The
#: walk compares by name within a closure, not by path, so a page that reads a dict of the
#: same name on another object would have the walk compare these data keys as names, and a
#: key passes or fails by whether it happens to be a name some template reads.
DATA_KEYED = {
    "counts": (frozenset({"events", "counts", "people", "identity", "unreached", "unborn"}),
               "history_sources.timeline's rows by kind ({'golden': 3, 'window': 1}): each "
               "key is a row's kind, a value the reader takes from the row. Only History's Kind "
               "menu draws them, summed by kind (C870; KIND_COUNTS in "
               "tests/test_v2_context_is_drawn.py), but the device "
               "page's closure reads a `counts` of other objects (Neighbours' `n.counts`, "
               "NetBox's `nb.counts`), so on the History tab the walk reached the timeline's "
               "by that name and compared each kind as a key name: `golden` and `intent` "
               "passed, being names templates read, and `window`, `hostkey`, `reveal` and "
               "`ai_call` failed "
               "(measured 2026-11-13, once a provider drew r3's tab after rows of those kinds "
               "were written)"),
}


def _data_keyed(k, v, holder) -> bool:
    """Whether *v*, under *k* in *holder*, is a `DATA_KEYED` dict: its holder recognised."""
    if k not in DATA_KEYED or not isinstance(v, dict) or not isinstance(holder, dict):
        return False
    return DATA_KEYED[k][0] <= holder.keys()


def carried(context: dict, reads: Reads) -> tuple:
    """``(carried, undrawn)``: every key NAME the route's *context* carries, as far down as
    the template reads, and the ones it never reads.

    A key the template never names is undrawn, and nothing beneath it is examined (its whole
    value is undrawn: one entry, not one per key inside it). A dict reached by an iterated
    name, or one its producer keys by data (`DATA_KEYED`), gives no key names (its keys are
    data) and its values are walked; a value handed whole to `tojson` is not walked; a key
    that is not an identifier (an anchor, an address, a panel number) is data, since a
    template can name it only by a constant subscript."""
    out, undrawn, seen = set(), set(), set()

    def walk(obj, depth):
        if depth > 40 or id(obj) in seen:
            return
        parts = _fields(obj)
        if parts is None:
            if isinstance(obj, (list, tuple, set, frozenset)):
                seen.add(id(obj))
                for v in obj:
                    walk(v, depth + 1)
            return
        seen.add(id(obj))
        for k, v in parts:
            key(k, v, depth, obj)

    def key(k, v, depth, holder=None):
        if not isinstance(k, str) or not k.isidentifier():
            walk(v, depth + 1)
            return
        out.add(k)
        if k not in reads.names:
            undrawn.add(k)
            return
        if k in reads.whole:
            return
        if (k in reads.iterated and isinstance(v, dict)) or _data_keyed(k, v, holder):
            for inner in v.values():
                walk(inner, depth + 1)
            return
        walk(v, depth + 1)

    for k, v in context.items():
        key(k, v, 0, context)
    return out, undrawn


# --- the loops: every `{% for %}` a v2 template holds, and which of them drew an item ---------

#: The environment attribute the marked loops call: ``environment.<this>("<template>#<n>")``.
LOOP_HOOK = "nmas_loop_drew"


def _expr(node) -> str:
    """An iterable as written, from its AST: `s.skipped`, `rows | selectattr()`, `x.items()`."""
    if isinstance(node, nodes.Name):
        return node.name
    if isinstance(node, nodes.Getattr):
        return f"{_expr(node.node)}.{node.attr}"
    if isinstance(node, nodes.Getitem):
        key = node.arg.value if isinstance(node.arg, nodes.Const) else "…"
        return f"{_expr(node.node)}[{key!r}]" if isinstance(key, str) and key != "…" \
            else f"{_expr(node.node)}[{key}]"
    if isinstance(node, nodes.Filter):
        return f"{_expr(node.node)} | {node.name}" if node.node is not None else node.name
    if isinstance(node, nodes.Call):
        return f"{_expr(node.node)}()"
    if isinstance(node, (nodes.Or, nodes.And)):
        op = "or" if isinstance(node, nodes.Or) else "and"
        return f"({_expr(node.left)} {op} {_expr(node.right)})"
    if isinstance(node, nodes.CondExpr):
        return f"({_expr(node.expr1)} if … else {_expr(node.expr2) if node.expr2 else ''})"
    if isinstance(node, (nodes.Tuple, nodes.List)):
        return f"({len(node.items)} literal items)" if node.items else "()"
    if isinstance(node, nodes.Dict):
        return "{…}" if node.items else "{}"
    if isinstance(node, nodes.Const):
        return repr(node.value)
    if isinstance(node, nodes.Concat):
        return " ~ ".join(_expr(n) for n in node.nodes)
    if isinstance(node, nodes.BinExpr):
        return f"({_expr(node.left)} {node.operator} {_expr(node.right)})"
    return type(node).__name__


def _fors(ast) -> list:
    """Every `{% for %}` in a parsed template, in the parse's own walk order (the same source
    parsed by the same environment gives the same order, so a loop's position names it exactly,
    where a line would merge the several loops one line of a template often holds)."""
    return list(ast.find_all(nodes.For))


def template_loops(env, name: str) -> dict:
    """``{"<template>#<position>": key}`` for every `{% for %}` in *name*'s own source, the key
    its template and its iterable as written (`v2/x.html rows`), a repeat of the same iterable
    in the same template numbered in order (`#2`)."""
    source, _filename, _up = env.loader.get_source(env, name)
    out, seen = {}, {}
    for i, node in enumerate(_fors(env.parse(source))):
        expr = _expr(node.iter)
        seen[expr] = seen.get(expr, 0) + 1
        out[f"{name}#{i}"] = f"{name} {expr}" + (f" #{seen[expr]}" if seen[expr] > 1 else "")
    return out


def loops(env, templates) -> dict:
    """``{"<template>#<position>": key}`` for every `{% for %}` in *templates* under `v2/`."""
    out: dict = {}
    for t in sorted(templates):
        if t.startswith("v2/"):
            out.update(template_loops(env, t))
    return out


@contextlib.contextmanager
def recording_loops(env):
    """While inside, every v2 template *env* compiles marks each `{% for %}`'s body: its first
    statement calls ``environment.nmas_loop_drew("<template>#<position>")``, so the set this
    yields holds every loop whose body ran. The marks draw nothing. Templates compiled before
    are dropped from the cache on the way in, and the marked ones on the way out, so no other
    test renders a marked template."""
    drew: set = set()
    real = env._generate

    def generate(source, name, filename, defer_init=False):
        if name and name.startswith("v2/"):
            for i, node in enumerate(_fors(source)):
                mark = nodes.ExprStmt(nodes.Call(nodes.EnvironmentAttribute(LOOP_HOOK),
                                                 [nodes.Const(f"{name}#{i}")],
                                                 [], None, None))
                mark.set_lineno(node.lineno)
                mark.set_environment(env)
                node.body.insert(0, mark)
        return real(source, name, filename, defer_init)

    setattr(env, LOOP_HOOK, drew.add)
    env._generate = generate
    if env.cache is not None:
        env.cache.clear()
    try:
        yield drew
    finally:
        del env._generate
        delattr(env, LOOP_HOOK)
        if env.cache is not None:
            env.cache.clear()


def never_drew(population: dict, drew: set) -> set:
    """The keys of every loop in *population* whose body never ran (one key, one loop)."""
    return {key for at, key in population.items() if at not in drew}


# --- the measurement: real requests, every render recorded ---------------------------------

#: A fragment a page or another fragment asks for by `hx-get`, and a page a GET form opens.
_HX_GET = re.compile(r'\bhx-get="(/v2/[^"#]*)"')
_FORM = re.compile(r"<form\b([^>]*)>", re.I)
_ACTION = re.compile(r'\baction="(/v2/[^"#]*)"')
#: A bound on the fragments followed, about 2.5x the 927 measured (2026-10-15); reaching it
#: fails, naming the bound.
MAX_FRAGMENTS = 2300


class Route(NamedTuple):
    """One route's measurement: every request to it, unioned."""
    templates: frozenset     # every template a response rendered (the closure is read)
    carried: frozenset       # every key name examined
    undrawn: frozenset       # the keys no template in the same response reads
    requests: int


def given(name: str, value, injected: dict) -> bool:
    """Whether *name* is what every page receives without its route asking: a name Flask or a
    context processor injects, holding the value it injects. A route that passes its own value
    under such a name (`g=` for its payload; Flask lets the route's value win) has shadowed it,
    and that value is the route's payload, examined like any other (C2082: SDN, DHCP, Logs and
    discovery pass theirs as `g`, and the check skipped all of it by name)."""
    if name not in injected:
        return False
    other = injected[name]
    if value is other:
        return True
    try:
        return bool(value == other)
    except Exception:                       # noqa: BLE001 (a value that will not compare)
        return False


def _unquoted(body: str) -> str:
    """*body*'s text a person reads in Mercury's own words: the UTC scan's parser
    (tests/utc_drawn.py `_Seen`) with what it leaves out (scripts, styles, an svg's hover, and
    an element that declares `data-verbatim`, quoting a source's own text), entities read."""
    from tests.utc_drawn import _Seen

    class _Words(_Seen):
        def __init__(self):
            super().__init__()
            self.parts = []

        def handle_data(self, data):
            if not self._left():
                self.parts.append(data)

    parser = _Words()
    parser.feed(body)
    parser.close()
    return " ".join(parser.parts)


class _Recorder:
    """The renders of one request at a time, through Flask's `template_rendered` signal."""

    def __init__(self, app):
        self.app, self.buf, self.routes = app, [], {}
        # Board E2a: each HTML response's addresses ("@") outside a collapsed record
        # (tests/people_drawn.py), by the route and templates that drew them, and how many
        # responses were read for them (tests/test_display_names_drawn.py).
        # and how many of them kept an identity inside a collapsed record.
        self.addresses, self.bodies, self.records = {}, 0, 0
        # C3290: each HTML response's UTC times outside a hover (tests/utc_drawn.py), by the
        # route and templates that drew them (tests/test_no_utc_drawn.py), and how many
        # responses showed a time in the viewer's zone (the clock's own words).
        self.utc, self.clocked = {}, 0
        # C4234: each HTML response's register and plan codes in the text a person reads
        # (tests/test_settings_words_name_no_codes.py's CODE), by the route and templates that
        # drew them (tests/test_codes_drawn.py).
        self.codes = {}
        # C4562: each HTML response's AI model ids (`profiles.MODELS`' keys, "claude-haiku-5-5")
        # in the text a person reads, where people name the model ("Claude Haiku 5.5"); the id
        # belongs on hover (tests/test_models_drawn.py). And how many responses named a model
        # by its words at all, the scan's floor.
        from modules.ai import profiles
        self.model_ids = re.compile(r"(?<![\w-])(" + "|".join(
            re.escape(m) for m in sorted(profiles.MODELS, key=len, reverse=True)) + r")(?![\w-])")
        self.model_words = [p["words"] for p in profiles.MODELS.values()]
        self.models, self.named = {}, 0
        # C3543: headings past the title rule's 70, and how many headings were read.
        self.long, self.headings = {}, 0
        # Settings › Installation and About quote the running commit's subject, a record's own
        # words that change with every commit (and often name its rows): left out of the scan.
        import subprocess
        self.subject = subprocess.run(
            ["git", "-C", os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "log",
             "-1", "--format=%s"], capture_output=True, text=True).stdout.strip()
        # A console profile's description is shipped DATA whose sha256 an approval and every
        # recorded console survey bind to (modules/nsot/console_profiles.py): changing its
        # words asks each surveyed device to survey again, so it is quoted as the profile says
        # it and left out of the scan too.
        import glob
        import json
        self.quoted = [json.load(open(p, encoding="utf-8")).get("description", "")
                       for p in sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(  # disk walk: one product folder by its fixed path, the console profiles the product reads, never the checkout
                           os.path.abspath(__file__))), "modules", "nsot", "console_profiles",
                           "*.json")))]

    def _key(self, out) -> tuple:
        route = sorted({r for r, _n, _c in self.buf}) or [
            f"{out.request.method} {out.request.path}"]
        return (", ".join(route), ", ".join(sorted({n for _r, n, _c in self.buf})))

    def _people(self, out) -> None:
        from tests.people_drawn import scan
        from tests.utc_drawn import scan as utc_scan

        if getattr(out, "mimetype", "") != "text/html":
            return
        self.bodies += 1
        body = out.get_data(as_text=True)
        found, kept = scan(body)
        self.records += 1 if kept else 0
        if found:
            self.addresses.setdefault(self._key(out), set()).update(found)
        self.clocked += 1 if "data-clock" in body else 0
        times = utc_scan(body)
        if times:
            self.utc.setdefault(self._key(out), set()).update(times)
        from tests.test_settings_words_name_no_codes import CODE, visible
        text = visible(body)
        for quoted in [self.subject] + self.quoted:
            if quoted:
                text = text.replace(quoted, " ")
        codes = {" ".join(text[max(0, m.start() - 60):m.end() + 15].split())
                 for m in CODE.finditer(text)}
        if codes:
            self.codes.setdefault(self._key(out), set()).update(codes)
        # A quoted source's own text (`data-verbatim`: a drafted case, a log) keeps its ids
        # as written, as the UTC scan leaves it (tests/utc_drawn.py).
        said = _unquoted(body)
        for quoted in [self.subject] + self.quoted:
            if quoted:
                said = said.replace(quoted, " ")
        ids = {" ".join(said[max(0, m.start() - 50):m.end() + 15].split())
               for m in self.model_ids.finditer(said)}
        if ids:
            self.models.setdefault(self._key(out), set()).update(ids)
        self.named += 1 if any(w in text for w in self.model_words) else 0
        # C3543: each h1, h2 and h3 a person reads, its words as drawn (tags out, entities
        # read, spaces collapsed); one over `HEADING_MAX` is kept by the route and templates
        # that drew it (tests/test_headings_drawn.py), and every heading is counted.
        for _lvl, inner in _HEADING.findall(body):
            words = " ".join(unescape(_TAG.sub(" ", inner)).split())
            self.headings += 1
            if len(words) > HEADING_MAX:
                self.long.setdefault(self._key(out), set()).add(words)

    def __call__(self, sender, template, context, **_extra):
        from flask import request

        if not template.name:            # render_template_string: no template to parse
            return
        injected: dict = {}
        self.app.update_template_context(injected)
        rule = request.url_rule.rule if request.url_rule else request.path
        self.buf.append((f"{request.method} {rule}", template.name,
                         {k: v for k, v in context.items() if not given(k, v, injected)}))

    def request(self, call):
        """Run *call* (one request) and fold its renders into its route: the response's
        templates read together, since a route that sends several parts in one answer
        (an out-of-band part beside its card) draws its context across all of them."""
        self.buf.clear()
        out = call()
        self._people(out)
        env = self.app.jinja_env
        merged = Reads()
        for _route, name, _ctx in self.buf:
            merged.merge(template_reads(env, name))
        for route, name, ctx in self.buf:
            seen, undrawn = carried(ctx, merged)
            got = self.routes.get(route) or Route(frozenset(), frozenset(), frozenset(), 0)
            self.routes[route] = Route(got.templates | {name}, got.carried | seen,
                                       got.undrawn | undrawn, got.requests + 1)
        self.buf.clear()
        return out


class RecordingClient:
    """A test client whose every GET and POST is folded into the recorder."""

    def __init__(self, client, recorder):
        self.client, self.recorder = client, recorder

    def get(self, *a, **k):
        return self.recorder.request(lambda: self.client.get(*a, **k))

    def post(self, *a, **k):
        return self.recorder.request(lambda: self.client.post(*a, **k))


def follow(html: str) -> list:
    """The v2 GETs a body asks for: its `hx-get` fragments and its GET forms' actions."""
    out = [unescape(u) for u in _HX_GET.findall(html)]
    for attrs in _FORM.findall(html):
        if re.search(r'\bmethod="post"|\bhx-post=', attrs, re.I):
            continue
        out += [unescape(u) for u in _ACTION.findall(attrs)]
    return out


def walk_fragments(client, pages: dict) -> int:
    """Every fragment the pages ask for, and every fragment those ask for, once each."""
    todo, seen = [u for html in pages.values() for u in follow(html)], set(pages)
    count = 0
    while todo:
        url = todo.pop(0)
        if url in seen:
            continue
        seen.add(url)
        count += 1
        assert count <= MAX_FRAGMENTS, (
            f"{MAX_FRAGMENTS} fragments followed, the bound (2.5x the 927 measured "
            "2026-10-15): a fragment that links without end, or a bound to re-measure")
        r = client.get(url, headers={"HX-Request": "true", "Accept": "text/html"})
        # C4574: a fragment a page asks for that raises is drawn as "Couldn't load", and this
        # walk passed over it, so a name one route never imported reached the host.
        assert r.status_code != 500, f"{url} raised, see the app log"
        if r.status_code == 200 and r.mimetype == "text/html":
            todo += [u for u in follow(r.get_data(as_text=True)) if u not in seen]
    return count


_CACHE: dict = {}


def _store_aside() -> str:
    """The test store emptied for the measurement (its key files kept), its contents copied
    aside: the walk reads a store as a fresh install has it, never what an earlier test in this
    process left there. Measured 2026-10-15: in the full suite a heartbeat re-measure's record
    and an emergency access backup, left by earlier tests, added three keys the module run alone never
    carried, so the verdict depended on test order."""
    import shutil
    import tempfile

    from modules import config

    store = config.DATA_DIR
    aside = tempfile.mkdtemp(prefix="nmas-v2-context-store-")
    shutil.copytree(store, aside, dirs_exist_ok=True)
    for name in os.listdir(store):
        if name.endswith(".key"):
            continue
        path = os.path.join(store, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
    return aside


def _store_back(aside: str) -> None:
    """The store as it was before the measurement, exactly."""
    import shutil

    from modules import config

    store = config.DATA_DIR
    for name in os.listdir(store):
        path = os.path.join(store, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
    shutil.copytree(aside, store, dirs_exist_ok=True)
    shutil.rmtree(aside, ignore_errors=True)


#: Where the workers of one xdist run share the walk's answer: set by tests/conftest.py's
#: `pytest_sessionstart` in a worker to the folder its run's workers share (their basetemp's
#: parent, removed with the run). Unset (one process, or a run outside the suite's conftest),
#: each process walks for itself.
SHARED_ENV = "NMAS_TEST_SHARED_TMP"


def measure() -> dict:
    """``{"routes": {route: Route}, "pages": n, "fragments": n, "posts": n}`` for v2, built once
    per test process on test_device_v2's lab (tests/interface_pages.py's walk, from the same
    starts, with the same verified person), both undone before it returns.

    **Once per run, under xdist** (the week plan's Stage 2, C4184): four files read the walk
    (display names, UTC, page waits, the carried context), each 85 to 100 s of its worker's
    time in the 12-worker run of 2026-11-23. The first worker to ask walks, holding a lock in
    the run's shared folder (`SHARED_ENV`), and writes the answer there (pickled, 0.2 MB,
    compared equal after the round trip); the others wait on that lock and read it. A walk that
    fails writes nothing, so the next worker walks for itself."""
    if "m" in _CACHE:
        return _CACHE["m"]
    shared = os.environ.get(SHARED_ENV, "")
    run = os.environ.get("PYTEST_XDIST_TESTRUNUID", "")
    if not (shared and run and os.path.isdir(shared)):
        _CACHE["m"] = _measure_here()
        return _CACHE["m"]
    import fcntl
    import hashlib
    import pickle

    # Keyed by the checkout too: a pytest a test starts inherits the environment, and one run
    # over another tree (a planted or parent worktree) must never read this tree's walk.
    here = hashlib.sha256(os.path.realpath(__file__).encode("utf-8")).hexdigest()[:16]
    path = os.path.join(shared, f"v2-walk-{run}-{here}.pickle")
    with open(path + ".lock", "a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            if os.path.exists(path):
                with open(path, "rb") as fh:
                    _CACHE["m"] = pickle.load(fh)
                return _CACHE["m"]
            _CACHE["m"] = _measure_here()
            part = f"{path}.{os.getpid()}"
            with open(part, "wb") as fh:
                pickle.dump(_CACHE["m"], fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(part, path)
            return _CACHE["m"]
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


#: The app's log the walk's Settings › Installation draws: a real line of the app's log
#: (logs/device_manager.log, 2026-10-12), its absolute path made the checkout's.
APP_LOG_LINES = ("2026-10-12 18:33:17,677 INFO app: redact: log redaction installed on 11 "
                 "handler(s) [in app.py:352]\n",)


def _plant_app_log() -> None:
    """The walk's own app log, where the page reads it (`app_log.path()`, the store's since
    C1763): the walk drew the checkout's real log before, so what it found there decided its
    verdict; now it draws these lines, and the log card's loop draws."""
    from modules import app_log

    path = app_log.path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(APP_LOG_LINES)


def _measure_here() -> dict:
    """`measure`'s walk, in this process."""
    import contextlib
    import pathlib
    import tempfile

    import pytest
    from flask import template_rendered

    import app as A
    from tests import interface_pages as IP
    from tests.test_device_v2 import lab_setup

    recorder = _Recorder(A.app)
    mp = pytest.MonkeyPatch()
    aside = _store_aside()
    try:
        IP.as_a_verified_person(mp)
        # C3290: the walk's person reads every screen in a zone that is not UTC (nor the
        # laptop's or CI's host zone), so a UTC time on a page is one no clock drew
        # (tests/utc_drawn.py). Their kept zone as `viewer_zone` asks for it; the store itself
        # is untouched, so the first visit's send is drawn as on any first visit.
        from modules import time_zones
        from tests.utc_drawn import WALK_ZONE
        mp.setattr(time_zones, "zone_of",
                   lambda actor: time_zones.zone_info(WALK_ZONE) if actor else None)
        # C3458: the person-label key is installed at the program's start, which a test never
        # runs; the conftest plants it per test, but this walk is built once per process, often
        # from a module-scoped fixture that runs before any test's own fixtures. So the walk
        # holds the planted key itself (in memory, writing nothing), and an AI card it draws
        # (Explain's, AI troubleshooting's) draws its fields, not "no key is installed".
        from modules import display_names
        from tests.conftest import PLANTED_LABEL_KEY
        mp.setitem(display_names._LABEL_KEY, "key", PLANTED_LABEL_KEY)
        with tempfile.TemporaryDirectory(prefix="nmas-v2-context-") as tmp:
            with contextlib.contextmanager(lab_setup)(pathlib.Path(tmp), mp) as lab:
                IP.seed(lab, mp, tmp)
                _plant_app_log()
                client = RecordingClient(lab["client"], recorder)
                template_rendered.connect(recorder, A.app)
                try:
                    with recording_loops(A.app.jinja_env) as drew:
                        pages = IP._walk(client)
                        fragments = walk_fragments(client, pages)
                        upstream: dict = {}
                        for provide in PROVIDERS:
                            for route, got in (provide(client, lab, mp) or {}).items():
                                upstream.setdefault(route, []).extend(got)
                        drew = set(drew)
                finally:
                    template_rendered.disconnect(recorder, A.app)
    finally:
        mp.undo()
        _store_back(aside)
    return {"routes": recorder.routes, "pages": len(pages), "fragments": fragments,
            "providers": len(PROVIDERS), "upstream": upstream, "drew": drew,
            "addresses": recorder.addresses, "bodies": recorder.bodies,
            "records": recorder.records, "utc": recorder.utc, "clocked": recorder.clocked,
            "codes": recorder.codes, "models": recorder.models, "named": recorder.named,
            "long": recorder.long, "headings": recorder.headings}


def _golden_sha(lab) -> str:
    import subprocess

    return subprocess.run(["git", "-C", lab["repo"], "log", "-1", "--format=%H", "--",
                           "golden/r3.cfg"], capture_output=True, text=True,
                          check=True).stdout.strip()


def _reveal(client, lab, _mp):
    """A golden version revealed from the History tab's timeline (a verified person)."""
    r = client.post("/v2/device/r3/golden/reveal", data={"ref": _golden_sha(lab), "reason": "check the SNMP community before the change"})
    assert r.status_code == 200, r.status_code


def _intent_check(client, lab, _mp):
    """The intent editor's check, on r3's committed intent with one value changed."""
    text = open(os.path.join(lab["repo"], "host_vars", "r3.yml"), encoding="utf-8").read()
    edited = text.replace("hostname: r3", "hostname: r3-edited", 1)
    assert edited != text, "r3's committed intent names no hostname to edit"
    # One that drops a line Mercury may reach r3 by (its vty lines, C1430), its syslog block
    # given the heartbeat the seeded one lacks, which refuses a document before its checks.
    from modules.nsot import hostvars
    cut_off = dict(hostvars.from_yaml(text), lines=[])
    cut_off["logging"]["syslog"]["heartbeat"] = 300
    cut_off = hostvars.to_yaml(cut_off)
    for yaml in (text, edited, cut_off):
        r = client.post("/v2/device/r3/intent/check", data={"yaml": yaml})
        assert r.status_code == 200, r.status_code
    assert "This may cut Mercury off from r3" in r.get_data(as_text=True)


def _intent_deploy_offer(client, _lab, _mp):
    """The commit result's deploy offer (C2288) on r3, whose references the walk's credential
    store holds no value for: each named with Set value…, Plan a deploy… greyed."""
    r = client.get("/v2/device/r3/intent/deploy-offer")
    assert r.status_code == 200, r.status_code
    assert "Before it can be deployed" in r.get_data(as_text=True), "r3 has every value"


def _reload_effects(client, _lab, _mp):
    """The Reload card's result with board PS's part (C2274): r3's window two hours ago,
    predicting r4; the holding sources stubbed to hold one signal for it, raise one row about
    r9 begun in the window (unexpected) and one about r3 past its time (overdue). The job and
    the window are planted for this provider alone, then undone."""
    import time as _time

    import pytest

    from modules import planned_state as PS
    from modules import restarts as R
    from modules.nsot import capture_job

    mp = pytest.MonkeyPatch()
    try:
        now = _time.time()
        w = {"devices": ["r3"], "list": "Lab", "from": R._iso(now - 7200),
             "until": R._iso(now - 6600), "by": "op@example.com", "why": "planned reload",
             "via": "reload", "recorded_at": R._iso(now - 7200),
             "expected": {"unreachable": ["r4"]}}
        mp.setattr(R, "planned_rows", lambda: [w])
        mp.setattr(R, "ends", lambda: {})
        held = [{"source": "drift", "window": R.window_id(w), "devices": ["r3"],
                 "what": "Drift: r3 not read; read again once it is over", "how": "restarting",
                 "back_by": R._iso(now - 6600 + R.SETTLE_SECONDS)}]
        rows = [{"what": "r9 is not answering", "devices": ["r9"], "since": now - 7000},
                {"what": "r3 is not answering", "devices": ["r3"], "since": now - 7100}]
        src = lambda: {"source": "reachability", "label": "Reachability",  # noqa: E731
                       "state": "read", "rows": rows, "held": held}
        real = PS.expected_effects
        mp.setattr(PS, "expected_effects",
                   lambda window, list_name: real(window, list_name, sources=[src]))
        job = capture_job.start("Lab", "Reload r3", "op@example.com", lambda _j: {
            "outcome": "reloaded", "ok": True, "steps": [], "by": "op@example.com",
            "reason": "planned", "window": {"from": w["from"], "until": w["until"]}},
            kind="reload", device="r3", card="reload")
        assert capture_job.wait(job, 10)
        r = client.get(f"/v2/device/r3/reload/job/{job}?list=Lab")
        assert r.status_code == 200, r.status_code
        html = r.get_data(as_text=True)
        assert "Unexpected during this reload, raised" in html and "Overdue, past" in html, html
    finally:
        mp.undo()


def _read_account_probe_on_device(client, _lab, _mp):
    """C3539: a read-only account probe Credentials started, drawn as its device's page draws
    it, through the card's own route: running (the card that redraws through that route), then
    ended. The job is the real registry's, named for r3's ``read_account_probe`` card as
    `read_account_op.start` names it, its payload the probe's done shape
    (`read_account_op.view` of a record with a read answered and a write refused). The device
    page includes the card by its op's name (`v2/device.html`), a name this walk cannot follow,
    so the card is read where it is rendered whole."""
    import threading

    from modules.nsot import capture_job
    from modules.nsot import read_account_op as RAO

    rec = {"verdict": {"result": "PASS", "why": "every read answered; every write refused"},
           "at": "2026-12-31T00:00:00Z", "actor": "op@example.com", "device": "r3",
           "network": "Lab", "account": {"username": "mercury-ro"},
           "reads": [{"command": "show version", "result": "answered", "why": ""}],
           "refused": [{"command": "configure terminal", "result": "refused as expected",
                        "why": "the device refused it"}]}
    gate = threading.Event()

    def work(_j):
        gate.wait(10)
        return {"state": "done", "network": "Lab", "device": "r3",
                "record": "20261231T000000Z-r3.json", "rec": RAO.view(rec)}
    job = capture_job.start("Lab", "Probe r3's read-only account", "op@example.com", work,
                            kind="read-only account probe", device="r3",
                            card="read_account_probe",
                            page="/v2/credentials/profiles?list=Lab&ra_job={job}")
    url = f"/v2/device/r3/read-account-probe/job/{job}?list=Lab"
    try:
        r = client.get(url)
        assert r.status_code == 200 and "Probing r3" in r.get_data(as_text=True)
    finally:
        gate.set()
    assert capture_job.wait(job, 10)
    r = client.get(url)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "data-ra-probe-verdict" in html, html
    assert "20261231T000000Z-r3.json" in html, html


def _fleet_plan(client, _lab, _mp):
    """A layer change's plan card (board FC4, C2283) with every part drawn: a group, a device
    carrying pending lines, an unchanged device and a refused one. The plan is `plan_layer`'s
    shape, planted for this provider alone, then undone; the job is the real one."""
    import pytest

    from modules.nsot import capture_job, fleet_change

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(fleet_change, "plan_layer", lambda list_name, key, steps: {
            "ok": True, "error": "",
            "layer": {"key": key, "rank": "tag", "slug": "blind-lab", "label": "tag blind-lab",
                      "file": "layers/tag-blind-lab.yml", "before": {},
                      "after": {"ntp_servers": ["192.0.2.123"]}},
            "base": "5a1e2f0" + "0" * 33,
            "groups": [{"lines": ["ntp server 192.0.2.123"], "left": ["ntp server 192.0.2.9"],
                        "devices": ["r3"]}],
            "unchanged": [{"device": "r4", "by": "this device"}],
            "refused": [{"device": "r9", "reasons": ["no committed saved config"]}],
            "devices": [{"device": "r3", "change": ["ntp server 192.0.2.123"], "pending": 2,
                         "command_hash": "h"}],
            "headline": "1 device, 1 group", "hash": "x",
            "steps": [{"path": ["ntp_servers"], "before": {"__absent__": True},
                       "after": ["192.0.2.123"]}]})
        r = client.post("/v2/intent/change/plan", data={
            "list": "Lab", "layer": "tag-blind-lab", "path": "ntp_servers",
            "before": "(absent)", "after": "[192.0.2.123]"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200, html[:300]
        job = html.split("/v2/intent/change/job/", 1)[1].split("?", 1)[0]
        assert capture_job.wait(job, 10)
        r = client.get(f"/v2/intent/change/job/{job}?list=Lab&layer=tag-blind-lab")
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "data-fc-refused" in html and "data-fc-pending" in html, \
            html[:400]
    finally:
        mp.undo()


def _fleet_selection(client, _lab, _mp):
    """Devices' Change across the N ticked… (board FC1, phase 2 (f2)): its form for the ticked
    r3 and r4 with a layer both take, and its plan, each ticked device's own document, its steps
    and the approval carrying the selection. The layers' view and the plan are planted for this
    provider alone, then undone; the job is the real one."""
    import pytest

    from modules import intent_layers_page
    from modules.nsot import capture_job, fleet_change

    real = intent_layers_page.view
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(intent_layers_page, "view", lambda ref, chosen="": dict(
            real(ref, chosen), layers=[{"key": "tag-blind-lab", "rank": "tag",
                                        "slug": "blind-lab", "label": "tag blind-lab",
                                        "file": "layers/tag-blind-lab.yml",
                                        "devices": ["r3", "r4", "r9"], "count": 3}]))
        html = client.get("/v2/intent/change?list=Lab&device=r3&device=r4").get_data(as_text=True)
        assert "data-fc-where" in html and 'value="layer:tag-blind-lab"' in html, html[:400]
        mp.setattr(fleet_change, "plan_selection", lambda list_name, devices, steps: {
            "ok": True, "error": "", "layer": {},
            "target": {"kind": "devices", "devices": ["r3", "r4"],
                       "label": "2 devices' own intent"},
            "texts": {"r3": "hostname: r3\n"}, "base": "5a1e2f0" + "0" * 33,
            "groups": [{"lines": ["ntp server 192.0.2.123"], "left": [], "devices": ["r3"]}],
            "unchanged": [], "refused": [{"device": "r4", "reasons": ["its current intent is "
                                                                       "not what the change expects"]}],
            "devices": [{"device": "r3", "change": ["ntp server 192.0.2.123"], "pending": 0,
                         "command_hash": "h"}],
            "headline": "1 device, 1 group", "hash": "x",
            "steps": [{"path": ["ntp_servers"], "before": [], "after": ["192.0.2.123"]}]})
        r = client.post("/v2/intent/change/plan", data={
            "list": "Lab", "target": "devices", "device": ["r3", "r4"], "path": "ntp_servers",
            "before": "[]", "after": "[192.0.2.123]"})
        html = r.get_data(as_text=True)
        job = html.split("/v2/intent/change/job/", 1)[1].split("?", 1)[0]
        assert capture_job.wait(job, 10)
        html = client.get(f"/v2/intent/change/job/{job}?list=Lab").get_data(as_text=True)
        assert "data-fc-steps" in html and 'name="target" value="devices"' in html, html[:400]
    finally:
        mp.undo()


def _fleet_run(client, _lab, _mp):
    """A layer change's run card (board FC5, C2283): paused after its canary (the devices left,
    Go on), and stopped at a failed device (what landed, the failure, the unattempted). THE
    apply and the plan's programs are planted for this provider alone, then undone; the jobs
    are the real ones. Nothing reaches a device."""
    import pytest

    import routes.deploy as rd
    from modules.nsot import capture_job, fleet_change
    from modules.nsot.deploy import DEPLOYED

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(rd, "plan_devices", lambda ln, batch: [
            {"device": d, "capture_hash": f"c-{d}", "command_hash": f"h-{d}"} for d in batch])
        mp.setattr(rd, "apply_batch", lambda ln, conf, hashes, **kw: {"results": [
            {"device": d, "outcome": "failed" if d == "r4" else DEPLOYED,
             "verify": {"ok": d != "r4", "summary": "a sent line was not read back"}}
            for d in conf]})
        # The settings an ended run offers back (Plan the undo…), and a change of ticked devices,
        # whose undo names the ones that took it.
        plan = {"layer": {"label": "tag blind-lab"},
                "steps": [{"path": ["ntp_servers"], "before": ["192.0.2.9"],
                           "after": ["192.0.2.123"]}],
                "devices": [{"device": d, "command_hash": f"h-{d}"} for d in ("r3", "r4", "r9")]}
        ticked = {"target": {"devices": ["r3", "r4", "r9"], "label": "3 devices"},
                  "texts": {"r3": "x"}, "steps": plan["steps"], "devices": plan["devices"]}
        for after, plan in (("pause", plan), ("go", plan), ("go", ticked)):
            job = fleet_change.run_start("Lab", plan, "5a1e2f0" + "0" * 33,
                                         [["r3"], ["r4"], ["r9"]], after_canary=after,
                                         actor="op@example.com", actor_kind="person")
            assert capture_job.wait(job, 10)
            r = client.get(f"/v2/intent/change/run/{job}?list=Lab&layer=tag-blind-lab")
            html = r.get_data(as_text=True)
            assert r.status_code == 200 and ("data-fc-paused" if after == "pause"
                                             else "data-fc-stopped") in html, html[:400]
    finally:
        mp.undo()


def _deploy_layer_lines(client, _lab, _mp):
    """r3's Deploy… card with an inherited line a committed intent layer supplies (board FC,
    22.1 (6), C2283): the preview the card is built from is given an attribution note carrying
    a layer's group, in `preview_confirm`'s shape, planted for this provider alone, then
    undone."""
    import pytest

    from modules import device_actions

    mp = pytest.MonkeyPatch()
    real = device_actions.deploy_card

    def card(ref, host, entry, preview, *a, **kw):
        for t in preview.get("targets") or []:
            program = t.setdefault("program", {})
            # The card draws its notes beside the lines it sends; r3 sends none here.
            program["lines"] = list(program.get("lines") or []) or ["ntp server 192.0.2.123"]
            program["notes"] = list(program.get("notes") or []) + [{
                "title": "Where the added lines come from", "intent_commit": "",
                "intent_subject": "", "note": "", "from_profile": [],
                "from_layers": [{"label": "tag blind-lab", "sha": "5a1e2f0" + "0" * 33,
                                 "subject": "layer tag-blind-lab.yml",
                                 "lines": ["ntp server 192.0.2.123"]}],
                "from_this_edit": [], "pre_existing": [],
                "departures": [{"at": "2026-10-26T15:02:11Z", "source": "capture",
                                "lines": [" description uplink to edge1"]}]}]
        return real(ref, host, entry, preview, *a, **kw)
    try:
        mp.setattr(device_actions, "deploy_card", card)
        r = client.get("/v2/device/r3/deploy")
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and 'data-attribution-group="layer"' in html, html[:400]
    finally:
        mp.undo()


def _intent_layers_from(client, _lab, _mp):
    """r3's Intent tab with two committed layers it takes (board FC3, C2283): the network layer
    and a tag layer its row names, read by the real merge and provenance; the layer files, the
    row's tags and the layer commit are planted for this provider alone, then undone."""
    import pytest

    from modules.nsot import intent_layers as L
    from modules.nsot import profile

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(L, "read_layers", lambda repo, ref="HEAD": [
            ("network", "", "network", {"domain_name": "corp.example"}),
            ("tag", "blind-lab", "tag blind-lab",
             {"users": [{"name": "lab", "privilege": 15, "secret_ref": "user_lab_secret"}]})])
        mp.setattr(L, "last_change", lambda repo, rel, ref: {"sha": "5a1e2f0" + "0" * 33,
                                                             "subject": f"layer {rel}"})
        mp.setattr(profile, "_row_of", lambda list_name, host: {"hostname": host,
                                                                 "_tags": ["blind-lab"]})
        r = client.get("/v2/device/r3/intent", headers={"HX-Request": "true"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and '<tr data-from="tag blind-lab"><td>users › lab</td>' \
            in html, html[:400]
    finally:
        mp.undo()


def _intent_layers_page(client, _lab, _mp):
    """Source of Truth › Intent with three committed layers (board FC2, C2283): the network
    layer's domain, which r3's own overrides; tag blind-lab's account and its secret reference;
    and tag other disagreeing with blind-lab on the banner for r3, which carries both. The layer
    files, the rows' tags and the layer commit are planted for this provider alone, then
    undone."""
    import pytest

    from modules.nsot import intent_layers as L

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(L, "read_layers", lambda repo, ref="HEAD": [
            ("network", "", "network", {"domain_name": "corp.example"}),
            ("tag", "blind-lab", "tag blind-lab",
             {"banner_motd": "a", "users": [{"name": "lab", "privilege": 15,
                                             "secret_ref": "user_lab_secret"}]}),
            ("tag", "other", "tag other", {"banner_motd": "b"})])
        mp.setattr(L, "last_change", lambda repo, rel, ref: {"sha": "5a1e2f0" + "0" * 33,
                                                            "subject": f"layer {rel}"})
        mp.setattr("modules.nsot.restore._devices_of", lambda ln: [
            {"hostname": "r3", "_tags": ["blind-lab", "other"]}, {"hostname": "r4"}])
        for layer, drawn in (("network", "<td>domain_name</td>"),
                             ("tag-blind-lab", "<code>user_lab_secret</code>")):
            r = client.get(f"/v2/intent?list=Lab&layer={layer}")
            html = r.get_data(as_text=True)
            assert r.status_code == 200 and drawn in html and "data-layers-conflict" in html, \
                html[:400]
    finally:
        mp.undo()


def _attention_expected(client, _lab, _mp):
    """Needs attention while r3's Reload runs (board NA-R's decision 4): a source holding two
    of its effects, so the summary links them to the Reload's card. The window and the source
    are planted for this provider alone, then undone."""
    import time as _time

    import pytest

    from modules import attention
    from modules import restarts as R

    mp = pytest.MonkeyPatch()
    try:
        now = _time.time()
        w = {"devices": ["r3"], "list": "Lab", "from": R._iso(now - 120),
             "until": R._iso(now + 600), "by": "op@example.com", "why": "planned reload",
             "via": "reload", "recorded_at": R._iso(now - 120)}
        mp.setattr(R, "planned_rows", lambda: [w])
        held = [{"source": "drift", "window": R.window_id(w), "devices": ["r3"],
                 "what": f"effect {i}", "how": "restarting", "back_by": ""} for i in (1, 2)]
        mp.setattr(attention, "SOURCES", [lambda: attention.source_result(
            "drift", "Drift", read_at=now, took_ms=1, checked="read", held=held)])
        r = client.get("/v2/attention")
        assert r.status_code == 200, r.status_code
        assert "2 expected effects of r3&#39;s Reload are on its card" in \
            r.get_data(as_text=True), "the summary's link is not drawn"
    finally:
        mp.undo()


def _attention_elsewhere(client, _lab, _mp):
    """Needs attention with an item about another network (C2335): its one line, which opens
    that network's page, and this network's own list without it."""
    import pytest

    from modules import attention

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr("modules.nsot.listref._registry", lambda: {"Lab": "lab", "Branch": "branch"})
        rows = [attention.row(source="sdn_loop", kind="auto_tripped", key=n, level="danger",
                              what=f"Mercury turned SDN AUTO off on {n}", cause="a limit",
                              operands={"network": n}, action={"label": "Read what AUTO did"})
                for n in ("Lab", "Branch")]
        mp.setattr(attention, "SOURCES", [lambda: attention.source_result(
            "sdn_loop", "The SDN loop", read_at=0, took_ms=0, rows=rows, checked="read")])
        html = client.get("/v2/attention").get_data(as_text=True)
        assert 'data-elsewhere="Branch"' in html and "on Lab · " in html, "no line drawn"
        assert 'data-attention-row="sdn_loop:Branch"' not in html
    finally:
        mp.undo()


def _attention_explain(client, _lab, _mp):
    """An alert-backed Needs attention item's Explain (board NA-R part 2), as its item loads it
    when opened: a pack id no pack is built for says so and links Monitoring › Alerts."""
    r = client.get("/v2/attention/explain/ep-" + "0" * 20)
    assert r.status_code == 200, r.status_code
    assert "No evidence pack is built for this alert yet" in r.get_data(as_text=True)


def _attention_heal_analysis(client, _lab, _mp):
    """A can't-fix row's AI analysis (board H, H8), as its item loads it when opened: an
    incident with no analysis kept yet draws its state, pending; one with a checked answer kept
    (the store's read planted for this provider alone, then undone) draws its label, its
    hypothesis and its next step. Neither calls anything."""
    import pytest

    from modules.ai import heal_analysis as HA

    r = client.get("/v2/attention/heal-analysis/Lab/hi-000000000000")
    assert r.status_code == 200, r.status_code
    assert "AI analysis: pending" in r.get_data(as_text=True)
    kept = {"row": "analysis", "incident": "hi-000000000001", "state": "answered",
            "words": HA.words_of("answered"), "label": HA.beta(), "call_id": "ai-0",
            "cost_usd": 0.03, "at": "2026-11-04T02:00:00Z",
            "answer": {"rationale": "The ACL drops OSPF.", "needs_human": True,
                       "mercury_cites": [],
                       "hypotheses": [{"claim": "An inbound ACL drops OSPF on Gi2.",
                                       "cites": ["tried:7"], "next": "show ip access-lists"}]}}
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(HA, "read", lambda network: {"state": "ok", "rows": [kept], "error": ""})
        r = client.get("/v2/attention/heal-analysis/Lab/hi-000000000001")
        text = r.get_data(as_text=True)
        assert "Hypothesis:" in text and "show ip access-lists" in text, text[:400]
    finally:
        mp.undo()


def _attention_withheld(client, _lab, _mp):
    """Needs attention with a withheld-lines row (C2295): its Acknowledge… form draws the
    disposition choice. The record of AI calls planted for this provider alone, then undone."""
    import time as _time

    import pytest

    from modules import attention

    mp = pytest.MonkeyPatch()
    try:
        at = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(_time.time() - 60))
        call = {"id": "call-1", "feature": "explain", "at": at, "actor": "op@example.com",
                "subject": {"kind": "alert", "id": "ep-1", "devices": ["r2"]},
                "withheld": [{"where": "pack[9].pieces[0].text",
                              "patterns": ["ignore_instructions"]}]}
        real = attention.ai_withheld_source
        mp.setattr(attention, "ai_withheld_source", lambda rows=None, now=None: real([call]))
        mp.setattr(attention, "SOURCES", [attention.ai_withheld_source])
        r = client.get("/v2/attention")
        assert r.status_code == 200, r.status_code
        assert 'name="disposition"' in r.get_data(as_text=True), "no disposition drawn"
    finally:
        mp.undo()


def _attention_departure(client, _lab, _mp):
    """Needs attention with a guard-4 hold on r4 whose golden departs from its intent (C3581;
    provisional, operator review pending): its departing lines drawn on the row, one on each
    side, each side with its two ways out. The row is self-healing's own builder's
    (`attention._heal_held_rows`), from a decision as guard 4 records it (r4's real line, and
    one in intent), offered as Needs attention's one source for this provider alone."""
    import time as _time

    import pytest

    from modules import attention
    from modules.heal import guards

    g = guards.g4_golden({"state": "departs", "words": "departs (+1 -1)", "commit": "c0ffee",
                          "lines": ["- privilege exec level 3 show telemetry ietf",
                                    "+ logging host 192.0.2.10"], "adds": 1, "removes": 1})
    decision = {"id": "hd-0123456789ab", "outcome": "held", "device": "r4",
                "epoch": _time.time() - 60, "guard": {k: g[k] for k in
                                                       ("guard", "name", "words", "operands")}}
    rows = attention._heal_held_rows("Lab", [decision])
    assert rows and rows[0].get("departure"), rows
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(attention, "SOURCES", [lambda: attention.source_result(
            "heal", "Self-healing", read_at=_time.time(), took_ms=0, rows=rows,
            checked="list Lab: 1 hold a person resolves")])
        r = client.get("/v2/attention?list=Lab")
        assert r.status_code == 200, r.status_code
        body = r.get_data(as_text=True)
        assert "Remove it from the device…" in body and "Remove it from intent…" in body, \
            "the departure's ways out are not drawn"
    finally:
        mp.undo()


def batch_fixture(now: float = None):
    """G6's batch as Needs attention draws it: three devices held by guard 6, two whose fix
    previews (the lab's cosmetic departures: a description and a banner, the demo's own
    faults) and one that cannot (its fix would remove a unit), and one open incident with no
    fix the press starts the AI on (s5's port security). ``(decisions, incidents_doc,
    ai_items)``, each in its store's shape; `heal.batch.preview` reads them as given."""
    import time as _time

    now = _time.time() if now is None else now
    g6 = {"guard": 6, "name": "many devices at once",
          "words": "3 devices of the network departed within 120 s (r1, r3, r6), more than 2: "
                   "a fleet-wide departure is escalated, never healed",
          "operands": {"devices": 3, "heal_max_devices_drifting": 2, "within_seconds": 120}}
    beyond = {
        "r1": {"outcome": "heal", "words": "r1's description restored", "kind": "description",
               "tier": 1, "units": 1, "program_hash": "a" * 64,
               "program": ["interface GigabitEthernet2", " description to-r2"]},
        "r3": {"outcome": "heal", "words": "r3's banner restored", "kind": "banner", "tier": 1,
               "units": 1, "program_hash": "b" * 64,
               "program": ["banner motd ^CAuthorised access only^C"]},
        "r6": {"outcome": "cant_fix", "words": "the heal would remove 2 units, more than 1",
               "program": [], "program_hash": ""}}
    decisions = [{"id": f"hd-{n}0000000000{n}", "row": "decision", "outcome": "held",
                  "device": d, "incident": f"hi-{n}0000000000{n}", "epoch": now - 60,
                  "guard": g6, "beyond": beyond[d]}
                 for n, d in enumerate(("r1", "r3", "r6"), start=1)]
    doc = {"state": "ok", "incidents": [
        {"id": d["incident"], "device": d["device"], "state": "standing",
         "standing": {"decision": d["id"], "outcome": "held"}} for d in decisions]}
    ai = [{"id": "hi-50000000005", "device": "s5",
           "title": "s5 Gi0/3 err-disabled by port security", "why": "no fix Mercury can run"}]
    return decisions, doc, ai


def _attention_alike(client, _lab, _mp):
    """Needs attention with alike rows (the GUI review's item 10, C3457): three failing jobs
    are one row, Open the list on its line, each job inside it as itself. On the UX fork
    (C4452, step 5a) `nmas-*` jobs are Mercury's own, drawn by the same list on Settings ›
    System health, which is read here."""
    import pytest

    from modules import attention

    def jobs():
        rows = [attention.row(source="job_health", kind="job", key=f"nmas-job-{n}",
                              what=f"nmas-job-{n} is failing", cause="its last run failed",
                              action={"label": f"Read job {n}'s output"}, level="danger")
                for n in range(3)]
        return attention.source_result("job_health", "Job health", read_at=0, took_ms=0,
                                       rows=rows, checked="3 job-health row(s), 0 ok")

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(attention, "SOURCES", [jobs])
        r = client.get("/v2/system-health/list")
        assert r.status_code == 200, r.status_code
        html = r.get_data(as_text=True)
        assert "3 jobs are failing" in html and "Open the list" in html, "no group drawn"
    finally:
        mp.undo()


def _attention_quiet_period(client, _lab, _mp):
    """Needs attention with an adjacency-log row, a band row (C2316): its Acknowledge… form
    draws the planned quiet period's hours. The reader's value planted for this provider
    alone, then undone."""
    import time as _time

    import pytest

    from modules import attention

    mp = pytest.MonkeyPatch()
    try:
        now = _time.time()
        at = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(now - 300))
        k = "Lab|r2|OSPF|192.0.2.3"
        value = {"configured": True, "lines": 1, "devices": 1, "window_days": 7,
                 "adjacencies": {k: {"list": "Lab", "device": "r2", "protocol": "OSPF",
                                     "neighbor": "192.0.2.3", "interface": "GigabitEthernet2",
                                     "drops": [{"at": at, "epoch": now - 300,
                                                "reason": "Dead timer expired"}],
                                     "by_day": {at[:10]: 1}, "band": 1}}}
        cached = {"state": "ok", "doc": {"last_good": {"value": value, "value_at": at},
                                         "stale_after_seconds": 300}}
        real = attention.adjacency_log_source
        mp.setattr(attention, "SOURCES", [lambda: real(cached=cached, planned=[],
                                                       receipts=lambda ln, dev: [])])
        r = client.get("/v2/attention")
        assert r.status_code == 200, r.status_code
        assert 'name="hours"' in r.get_data(as_text=True), "no quiet period drawn"
    finally:
        mp.undo()


def _intent_words(client, lab, _mp):
    """Change it in words on r3's Intent tab (feature 7, 15.16): hosted AI allowed and the
    adapter answering as planted, a draft that sets the description of r3's first committed
    interface, previewed by the intent editor (its changes listed). Its patches and stores
    are undone before the next provider (the row's not-ready states are
    tests/test_ai_intent_change.py's `check_screen`)."""
    import json
    import shutil
    import tempfile

    import pytest
    import yaml

    from modules import settings_schema
    from modules.ai import anthropic_adapter, calls, gateway

    from modules.nsot import intent_edit
    from modules.nsot.repo import save_host_vars
    # r2's real capture holds a partial syslog block (`heartbeat: 0`), which the editor's check
    # refuses, so a draft on it is refused before the patch. The heartbeat typed in, as
    # tests/test_intent_editor_v2.py's person does, and committed: a document the check passes.
    text = intent_edit.open_doc("Lab", "r3")["yaml"]
    assert "heartbeat: 0" in text, "the walk's r3 holds no syslog heartbeat to set"
    with open(os.path.join(lab["repo"], "host_vars", "r3.yml"), "w", encoding="utf-8") as fh:
        fh.write(text.replace("heartbeat: 0", "heartbeat: 300", 1))
    assert save_host_vars("Lab", ["r3"], actor="t", source="extraction")["ok"]
    doc = yaml.safe_load(intent_edit.open_doc("Lab", "r3")["yaml"])
    iface = next(i["name"] for i in doc.get("interfaces") or [] if i.get("name"))
    answer = {"outcome": "answer", "question": "", "why_not": "", "patches": [
        {"hostname": "r3", "operations": [
            {"op": "set_description", "interface": iface, "description": "drafted in words",
             "vlan": 0, "vlan_name": "", "process": 0, "prefix": "", "area": ""}]}]}
    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-words-")
    try:
        allowed = {"ai_hosted": {"by": "operator@example.com", "at": "2026-10-25T05:00:00Z",
                                 "reason": "the walk's planted answer"}, "ai_cap_usd_per_day": 1.5}
        real_get = settings_schema.get_setting
        mp.setattr(settings_schema, "get_setting",
                   lambda k, d=None: allowed[k] if k in allowed else real_get(k, d))
        mp.setattr(gateway, "_api_key", lambda: "sk-planted-walk-key-0123456789")
        mp.setattr("modules.ai.controls._key_set", lambda: True)
        mp.setattr(calls, "_path", lambda: os.path.join(folder, "ai_calls.jsonl"))
        mp.setattr(anthropic_adapter, "send", lambda body, key, **kw: anthropic_adapter.Reply(
            status=200, body={"content": [{"type": "text", "text": json.dumps(answer)}],
                              "stop_reason": "end_turn",
                              "usage": {"input_tokens": 1500, "output_tokens": 120}},
            attempts=1, latency_s=0.4))
        # Part 1: the interface named in its short form, so the draft lists how it was read;
        # then a reference two uplinks match (planted neighbours), which Mercury asks about;
        # then a name r3 does not hold, said with its interfaces.
        from modules.ai import intent_names
        from modules.nsot import ifnames
        r = client.post("/v2/device/r3/intent/words",
                        data={"words": f"describe {ifnames.abbreviate(iface)} as drafted in "
                                       "words"},
                        headers={"HX-Request": "true", "Accept": "text/html"})
        html = r.get_data(as_text=True)
        import re
        assert r.status_code == 200 and "Drafted from your words" in html \
            and "How your words were read" in html, \
            re.sub(r"<svg.*?</svg>", "", html.split("</form>", 1)[-1], flags=re.S)[:600]
        ports = [i["name"] for i in doc.get("interfaces") or []
                 if str(i.get("name", "")).startswith("GigabitEthernet")][:2]
        mp.setattr(intent_names, "neighbours_of", lambda network, device: {"ports": {
            p: [{"name": f"edge{n}", "role": "router", "by": "observed (LLDP)"}]
            for n, p in enumerate(ports, 1)}, "said": []})
        for words, said in (("shut the uplink", "which one?"),
                            ("shut Gi9/9", "has no interface Gi9/9")):
            r = client.post("/v2/device/r3/intent/words", data={"words": words},
                            headers={"HX-Request": "true", "Accept": "text/html"})
            assert r.status_code == 200 and said in r.get_data(as_text=True), words
        # C1907: Mercury's own question with its controls (board F7-Q, Q2), no call.
        r = client.post("/v2/device/r3/intent/words",
                        data={"words": "add VLAN 40 or 41, whichever is free"},
                        headers={"HX-Request": "true", "Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert 'name="ask" value="alternatives"' in html and ">VLAN 41<" in html, html[-800:]
        # C1908: both ends of a link as one draft and one commit (board F7-Q, Q1): r4 committed
        # as a copy of r3 (its intent and golden renamed), their first port linked.
        import re as _re
        r4_text = intent_edit.open_doc("Lab", "r3")["yaml"].replace("hostname: r3",
                                                                    "hostname: r4", 1)
        with open(os.path.join(lab["repo"], "host_vars", "r4.yml"), "w", encoding="utf-8") as fh:
            fh.write(r4_text)
        assert save_host_vars("Lab", ["r4"], actor="t", source="extraction")["ok"]
        link = ports[0]
        mp.setattr(intent_names, "neighbours_of", lambda network, device, far=False: {
            "ports": {link: [{"name": "r4" if device == "r3" else "r3", "role": "router",
                              "by": "observed (LLDP)", "port": link}]}, "said": []})
        mp.setattr(intent_names, "_devices", lambda network: {"r3": "router", "r4": "router"})
        answer = {"outcome": "answer", "question": "", "why_not": "", "patches": [
            {"hostname": h, "operations": [
                {"op": "set_description", "interface": link, "description": "both ends",
                 "vlan": 0, "vlan_name": "", "process": 0, "prefix": "", "area": ""}]}
            for h in ("r3", "r4")]}
        r = client.post("/v2/device/r3/intent/words",
                        data={"words": f"describe both ends of {ifnames.abbreviate(link)} as "
                                       "both ends"},
                        headers={"HX-Request": "true", "Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert "One draft, both ends" in html, _re.sub(r"<svg.*?</svg>", "", html,
                                                       flags=_re.S)[-1200:]
        import html as _h
        form = html.split('class="iw-commit"', 1)[1].split("</form>", 1)[0]
        fields = {m.group(1): _h.unescape(m.group(2)) for m in _re.finditer(
            r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"', form)}
        r = client.post("/v2/device/r3/intent/words/commit",
                        data=dict(fields, summary="both ends of a link"),
                        headers={"HX-Request": "true", "Accept": "text/html"})
        assert "Committed to r3 and r4" in r.get_data(as_text=True), r.get_data(as_text=True)[-800:]
        # C1933: r4's end of the link put in OSPFv3 area 7 in committed intent, where r3's is
        # in none; a draft describing both ends again leaves it as it is, so it is drawn
        # beside the draft, which is offered.
        doc4 = yaml.safe_load(intent_edit.open_doc("Lab", "r4")["yaml"])
        end4 = next(i for i in doc4["interfaces"] if i.get("name") == link)
        end4["ospfv3"] = ["1 area 7"]
        from modules.nsot import hostvars
        with open(os.path.join(lab["repo"], "host_vars", "r4.yml"), "w", encoding="utf-8") as fh:
            fh.write(hostvars.canonical(yaml.safe_dump(doc4), "r4"))
        assert save_host_vars("Lab", ["r4"], actor="t", source="extraction")["ok"]
        for p in answer["patches"]:
            p["operations"][0]["description"] = "both ends again"
        r = client.post("/v2/device/r3/intent/words",
                        data={"words": f"describe both ends of {ifnames.abbreviate(link)} as "
                                       "both ends again"},
                        headers={"HX-Request": "true", "Accept": "text/html"})
        html = _h.unescape(r.get_data(as_text=True))
        assert "The ends already differ:</strong>" in html and "Commit both devices' intent" \
            in html, _re.sub(r"<svg.*?</svg>", "", html.split("</form>", 1)[-1],
                             flags=_re.S)[:1500]
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


def _intent_normalise(client, lab, _mp):
    """Normalise the formatting… (C1693, board H-N) on r3's committed intent, hand-formatted as
    an editor writes YAML (its `interfaces` list indented under its key, a comment above it):
    the Intent tab's offer, the editor opened on Mercury's formatting, the check's proof, and
    then the same with the credential store answering the new document's true render with
    another value (planted), so the proof stops naming the masked line, and the commit's
    refusal draws it. r3's intent is put back after."""
    import inspect

    import pytest

    from modules.nsot import hostvars, intent_edit
    from modules.nsot.repo import save_host_vars

    path = os.path.join(lab["repo"], "host_vars", "r3.yml")
    before = open(path, encoding="utf-8").read()
    hand, inside = [], False
    for line in before.splitlines():
        if line and not line.startswith((" ", "-")):
            inside = line == "interfaces:"
            hand += ["# typed in an editor that indents lists"] if inside else []
            hand.append(line)
        else:
            hand.append("  " + line if inside and line else line)
    hand_text = "\n".join(hand) + "\n"
    assert hostvars.from_yaml(hand_text) == hostvars.from_yaml(before) and hand_text != before
    mp = pytest.MonkeyPatch()
    flips = {"n": 0}

    def hydrate(hv, h, ln=""):
        value = "walk-secret-value"
        if inspect.stack()[1].function == "_masked_compared" and flips.get("on"):
            flips["n"] += 1
            value += "-moved" if flips["n"] % 2 == 0 else ""
        return {**hv, "secrets": {ref: value for ref in hv.get("secret_refs") or []}}
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(hand_text)
        assert save_host_vars("Lab", ["r3"], actor="t", source="extraction")["ok"]
        mp.setattr("modules.nsot.hostvars.hydrate_secrets", hydrate)
        mp.setattr("modules.redact.known_secret_values", lambda: {})
        r = client.get("/v2/device/r3/intent", headers={"HX-Request": "true"})
        assert r.status_code == 200 and "Normalise the formatting" in r.get_data(as_text=True)
        r = client.get("/v2/device/r3/intent/normalise", headers={"HX-Request": "true"})
        assert r.status_code == 200 and "Mercury's formatting loaded" in r.get_data(as_text=True)
        opened = intent_edit.open_doc("Lab", "r3")
        norm = hostvars.canonical(opened["yaml"])
        for planted in (False, True):
            flips["on"] = planted
            r = client.post("/v2/device/r3/intent/check", data={"yaml": norm})
            html = r.get_data(as_text=True)
            assert r.status_code == 200 and "ie-proof" in html, html[:400]
            assert ("A masked line differs by keyed hash" in html) == planted
        r = client.post("/v2/device/r3/intent/commit",
                        data={"yaml": norm, "base": opened["base"], "summary": "normalise"})
        assert r.status_code == 409 and "this is not formatting only" in r.get_data(as_text=True)
    finally:
        mp.undo()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(before)
        assert save_host_vars("Lab", ["r3"], actor="t", source="extraction")["ok"]


def _revert_intent(client, _lab, _mp):
    """Revert intent's card (C2739: its menu row opens it with no rollback behind it) on r3,
    whose intent the providers before this one committed: the newest change that can be undone
    previewed, a confirm bound to another preview refused, and the real confirm, one commit."""
    import html as _html
    import json
    import re

    page = client.get("/v2/device/r3/revert?list=Lab").get_data(as_text=True)
    shas = re.findall(r'<option value="([0-9a-f]+)"', page)
    assert shas, "r3 has no intent commit to revert"
    for sha in shas:
        card = client.get(f"/v2/device/r3/revert?list=Lab&sha={sha}").get_data(as_text=True)
        vals = re.search(r"hx-vals='([^']*\"hash\"[^']*)'", card)
        if vals:
            break
    else:
        raise AssertionError(f"none of r3's {len(shas)} intent commits can be reverted")
    confirm = json.loads(_html.unescape(vals.group(1)))
    for posted, words in ((dict(confirm, hash="0" * 64), "nothing was changed"),
                          (confirm, "is undone")):
        r = client.post("/v2/device/r3/revert/confirm", data=posted)
        assert r.status_code == 200 and words in r.get_data(as_text=True), (
            r.status_code, r.get_data(as_text=True)[:600])


def _seed_read_account(client, _lab, _mp):
    """Start intent's card where the first intent gains the read-only account its device's
    profile names (C3575): r3 as one with bootstrap intent only, an account named on the
    default profile. A preview: nothing is written, and both patches are this provider's."""
    import pytest

    from modules import credentials
    from modules.nsot import seed

    with pytest.MonkeyPatch.context() as once:
        once.setattr(seed, "intent_state", lambda repo, host: (seed.BOOTSTRAP, ""))
        once.setattr(credentials, "read_accounts", lambda: {"default": {
            "username": "mercury-ro", "password_set": True, "set_at": None, "set_by": "",
            "set_verified": ""}})
        card = client.get("/v2/device/r3/seed?list=Lab").get_data(as_text=True)
    assert 'data-read-account="added"' in card and "users gains mercury-ro" in card, card[:600]


def _attention_scheduled_ack(client, _lab, _mp):
    """Needs attention with a scheduled job's failed run acknowledged until the workflow's
    next scheduled run (the operator, 2026-11-11): the mutation workflow's captured runs
    (tests/test_scheduled_jobs.py's), acknowledged through the real route by the walk's
    person, so the page lists "Acknowledged by <name> until the next scheduled run". The
    reader's value and the acknowledgement are this provider's alone, then undone."""
    import os
    import shutil
    import tempfile
    import time as _time

    import pytest

    from modules import acknowledgements, attention, reader_job
    from modules.readers import scheduled_jobs as SJ
    from tests.test_scheduled_jobs import ROOT as REPO_ROOT, SLUG, _git, _github

    folder = tempfile.mkdtemp(prefix="nmas-walk-sj-")
    store = acknowledgements._path()
    had_store = os.path.exists(store)
    kept = open(store, encoding="utf-8").read() if had_store else None
    mp = pytest.MonkeyPatch()
    try:
        _git(folder, "init", "-q", "-b", "main")
        _git(folder, "remote", "add", "origin", f"https://github.com/{SLUG}.git")
        os.makedirs(os.path.join(folder, ".github", "workflows"))
        for name in ("mutation-nightly.yml", "coverage-nightly.yml", "ci.yml"):
            shutil.copy(os.path.join(REPO_ROOT, ".github", "workflows", name),
                        os.path.join(folder, ".github", "workflows", name))
        value = SJ.read(folder, get=_github())
        at = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())
        fresh = {"state": "ok", "doc": {"last_good": {"value": value, "value_at": at},
                                        "stale_after_seconds": 3600}}
        real = reader_job.read_cached
        mp.setattr(reader_job, "read_cached",
                   lambda name: fresh if name == SJ.NAME else real(name))
        mp.setattr(attention, "SOURCES", [attention.scheduled_jobs_source])
        got = client.post("/attention/acknowledge",
                          json={"row": "scheduled_jobs:mutation-nightly.yml",
                                "event": "41337732668", "why": "the canary is being reworked"})
        assert got.status_code == 200, got.get_json()
        # The acknowledged list is drawn under its own chip only (the operator, 2026-11-28).
        r = client.get("/v2/attention?show=ack")
        assert r.status_code == 200 and "until the next scheduled run" in r.get_data(
            as_text=True), r.status_code
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)
        if kept is None:
            if os.path.exists(store):
                os.remove(store)
        else:
            with open(store, "w", encoding="utf-8") as fh:
                fh.write(kept)


def _persist_read(client, _lab, mp):
    """Persist's preview read (C886), asked by a POST on load and drawn by its job's GET: r3
    answering with r1's real running and startup (tests/test_persist_effect.py), one logging
    line changed, so the lines startup gains and loses and the certificates kept as files are
    all carried."""
    from modules.nsot import capture_job
    from tests import test_persist_effect as PE

    pair = {k: PE._as(PE._read("r1", c), "r1", "r3")
            for k, c in (("running", "show running-config"),
                         ("startup", "show startup-config"))}
    running = pair["running"].replace("\nlogging trap notifications\n",
                                      "\nlogging trap informational\n")
    mp.setattr("modules.connection.with_temp_connection",
               lambda dev, fn: fn(PE.Device(running, pair["startup"])))
    from unittest import mock
    # The lab's r3 holds no credential, so its plan refuses and its card asks for no read
    # (C4675); for this read only, r3's credential opens, as a managed device's does.
    with mock.patch("modules.device.open_stored", lambda row: ("walk-credential", "")):
        assert "persist/read" in client.get("/v2/device/r3/persist").get_data(as_text=True)
        r = client.post("/v2/device/r3/persist/read", data={"list": "Lab"})
        assert r.status_code == 200, r.status_code
        get = unescape(re.search(r'hx-get="([^"]+)"', r.get_data(as_text=True)).group(1))
        assert capture_job.wait(get.split("?", 1)[0].rsplit("/", 1)[1], 10)
    r = client.get(get)
    assert r.status_code == 200, r.status_code


def _unlinked(client, _lab, _mp):
    """Pages and fragments a script asks for, not a link: the name chip's refresh, and the
    heartbeat page (unsigned, D3; linked from nothing yet)."""
    for url in ("/v2/who", "/v2/monitoring/heartbeat"):
        r = client.get(url, headers={"Accept": "text/html"})
        assert r.status_code == 200, (url, r.status_code)


def _deploy(client, lab, mp):
    """The deploy card with all three things D4 dropped, as tests/test_device_deploy_v2.py
    builds them on r2's REAL capture: r3's golden lacks `lldp run` and carries
    `load-interval 30` on GigabitEthernet2, its intent adds a dangerous `shutdown` on
    GigabitEthernet3. The card drawn bare, with the dangerous line's reason (the confirm
    offered), and with the residue line ticked for removal (Mode B) and its reason. Last, as
    it changes r3's golden and intent: every page above was walked on the lab as it was."""
    from modules.nsot import approval, hostvars
    from modules.nsot.parsers import get_parser
    from modules.nsot.repo import GoldenItem, save_golden, save_host_vars
    from tests.test_intent_match import R2

    # The built-in template approved, as test_profile_apply's lab approves it: an unapproved
    # template blocks the plan, and the card draws its refusal and no program.
    mp.setattr(approval, "is_approved", lambda repo, t: True)
    real = open(R2, encoding="utf-8").read()
    golden = real.replace("\nlldp run\n", "\n").replace(
        "\ninterface GigabitEthernet2\n", "\ninterface GigabitEthernet2\n load-interval 30\n")
    assert golden != real
    out = save_golden("Lab", [GoldenItem("r3", golden, "10.255.1.13", platform="cisco_iosxe")],
                      source="capture", actor="operator@example.com", baseline=False)
    assert out.get("commit"), out
    hv = get_parser("cisco_iosxe").parse(real.replace(
        "\ninterface GigabitEthernet3\n", "\ninterface GigabitEthernet3\n shutdown\n"))
    hv["hostname"] = "r3"
    # The credential store holds the intent's secrets, as tests/test_capture.py's lab does: a
    # plan with an unresolved secret is refused before it has a program (MaskedContentError).
    secrets = dict(hv.get("secrets") or {})
    mp.setattr("modules.nsot.hostvars.hydrate_secrets",
               lambda v, host, ln="": {**v, "secrets": dict(secrets)})
    mp.setattr("modules.credentials.get_template_secret",
               lambda key: secrets.get(key.rsplit(":", 1)[-1]))
    hostvars.write_committed(lab["repo"], hv)
    assert save_host_vars("Lab", ["r3"], actor="t", source="extraction")["ok"]
    # What the card is built FROM (the plan's entry and its preview), as the adapter receives
    # it: a key the adapter drops never reaches the context, D4's failure one step upstream.
    from modules import device_actions

    seen, real_card = [], device_actions.deploy_card

    def spy(ref, host, entry, preview, **kw):
        # The card it makes too (C879): a key the template reads counts as drawn only when the
        # adapter passed it into the card, so a dropped key is seen.
        card = real_card(ref, host, entry, preview, **kw)
        seen.append({"entry": entry, "preview": preview, "card": card})
        return card

    mp.setattr(device_actions, "deploy_card", spy)
    reason = "&dz::0=the+link+is+being+retired"
    bare = client.get("/v2/device/r3/deploy")
    assert bare.status_code == 200, bare.status_code
    rid = re.search(r'name="rm" value="([^"]+)"', bare.get_data(as_text=True))
    assert rid, "the deploy card offers no residue line for removal"
    for query in (reason, f"{reason}&rm={rid.group(1)}&why::{rid.group(1)}=left+from+the+old+design"):
        r = client.get(f"/v2/device/r3/deploy?back=overview{query}")
        assert r.status_code == 200, r.status_code
    return {"GET /v2/device/<name>/deploy": seen}


def _change_record(client, _lab, _mp):
    """A change record drafted in the deploy card `_deploy` leaves on r3 (PHASE8_PLAN 16.11 item
    3, board CR): Draft a change record pressed with the dangerous line's reason typed, hosted AI
    allowed and the provider's planted answer; then the card planned again carrying the draft's
    call (drawn again from it), and once with another reason (stale)."""
    import json
    import re
    import shutil
    import tempfile
    from html import unescape

    import pytest

    from modules import settings_schema
    from modules.ai import anthropic_adapter, calls, gateway

    answer = {"summary": "Enables LLDP on r3 and shuts GigabitEthernet3.",
              "risk": "Shutting GigabitEthernet3 takes its link down; verify reads it down.",
              "mentions": ["r3", "GigabitEthernet3"]}
    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-record-")
    try:
        allowed = {"ai_hosted": {"by": "operator@example.com", "at": "2026-10-25T05:00:00Z",
                                 "reason": "the walk's planted answer"}, "ai_cap_usd_per_day": 1.5}
        real_get = settings_schema.get_setting
        mp.setattr(settings_schema, "get_setting",
                   lambda k, d=None: allowed[k] if k in allowed else real_get(k, d))
        mp.setattr(gateway, "_api_key", lambda: "sk-planted-walk-key-0123456789")
        mp.setattr("modules.ai.controls._key_set", lambda: True)
        mp.setattr(calls, "_path", lambda: os.path.join(folder, "ai_calls.jsonl"))
        # A line the rollback would leave (C2763): `lldp run`'s undo planted as measured
        # harmful, so the card's Rollback plan draws its kept line.
        mp.setattr("modules.nsot.removal.rollback_refusal",
                   lambda chain, line, dialect, pre_config="": (
                       "planted: its undo was measured to do something else"
                       if line.strip() == "lldp run" else ""))
        mp.setattr(anthropic_adapter, "send", lambda body, key, **kw: anthropic_adapter.Reply(
            status=200, body={"content": [{"type": "text", "text": json.dumps(answer)}],
                              "stop_reason": "end_turn",
                              "usage": {"input_tokens": 1500, "output_tokens": 120}},
            attempts=1, latency_s=0.4))
        reason = "the link is being retired"
        card = client.get(f"/v2/device/r3/deploy?back=overview&dz::0={reason}").get_data(
            as_text=True)
        vals = re.search(r"data-op=\"change-record\"[^>]*?hx-vals='([^']*)'", card)
        assert vals, "the deploy card offers Draft a change record"
        r = client.post("/v2/device/r3/deploy/change-record",
                        data={"back": "overview", "plan": "card", "dz::0": reason,
                              "program_hash": json.loads(unescape(vals.group(1)))[
                                  "program_hash"]},
                        headers={"HX-Request": "true", "Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "DRAFT by AI" in html, html[:600]
        call = re.search(r'name="cr" value="([^"]+)"', html).group(1)
        for why in (reason, "another reason"):
            r = client.get(f"/v2/device/r3/deploy?back=overview&dz::0={why}&cr={call}")
            assert r.status_code == 200, r.status_code
        r = client.get(f"/v2/device/r3/deploy/change-record/{call}.md")
        assert r.status_code == 200, r.status_code
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


def _rekey(client, _lab, mp):
    """The re-key card (C906) for r3, whose address answers with a key other than the one
    Mercury holds, and its confirm's result. The device's key read is replaced (its own test
    reads a real SSH server: tests/test_host_keys.py); the keys are real, generated here."""
    import paramiko

    from modules import host_keys
    from modules.device import load_saved_devices
    from modules.nsot.listref import resolve

    ip = next(d["ip"] for d in load_saved_devices(resolve("Lab").csv_path)
              if d.get("hostname") == "r3")
    held, now = (paramiko.RSAKey.generate(1024) for _ in range(2))
    host_keys.check(ip, held, owner="v2-context")
    mp.setattr("modules.connection.read_host_key", lambda ip, **kw: host_keys.offered(now))
    card = client.get("/v2/device/r3/rekey?back=overview")
    assert card.status_code == 200, card.status_code
    vals = re.search(r'"hash": "([0-9a-f]+)"', card.get_data(as_text=True))
    assert vals, "the re-key card offers no confirm"
    r = client.post("/v2/device/r3/rekey/confirm",
                    data={"list": "Lab", "hash": vals.group(1), "back": "overview",
                          "reason": "the device was rebuilt from a fresh disk"})
    assert r.status_code == 200, r.status_code


def _reapply(client, _lab, mp):
    """History's Re-apply (C3166): the page drawn at once, then its preview region asked as the
    page asks it once drawn, on tests/test_reapply_v2.py's plan of a fleet snapshot (each
    device state, one held, one with a secret line masked); the plan is replaced, as that
    file's own tests replace it."""
    import json

    from tests import starting_slot
    from tests.test_reapply_v2 import PLAN, TAG

    plan = json.loads(json.dumps(PLAN))
    # The blocked device's gate drawn by its checks, as a plan names a failed one.
    blocked = next(d for d in plan["devices"] if not d["deployable"])
    blocked["checks"] = [{"name": "saved config", "state": "fail",
                          "detail": "no saved config at the fleet snapshot"}]
    mp.setattr("routes.golden.restore_plan", lambda *a, **k: json.loads(json.dumps(plan)))
    page = client.get(f"/v2/history/reapply?list=Lab&tag={TAG}")
    assert page.status_code == 200, page.status_code
    region = client.get(starting_slot.url(page.get_data(as_text=True), starting_slot.APPLY))
    assert region.status_code == 200 and "Re-apply to 2 devices" in region.get_data(
        as_text=True), region.status_code


def _onboard_kept(client, _lab, _mp):
    """An onboarding Verify's kept card (C3177): r3's Verify recorded by the real recorder,
    opened as its History row's Open the card opens it; one that onboarded, and one that
    stopped at rotate (what did not run, listed)."""
    from modules.nsot import onboard
    from modules.nsot.listref import resolve

    names = onboard.PHASE_TWO_STEPS
    for ok, steps in ((True, [{"step": s, "ok": True, "detail": ""} for s in names]),
                      (False, [{"step": s, "ok": i < 2, "detail": "" if i < 2 else "refused"
                                if i == 2 else "did not run"} for i, s in enumerate(names)])):
        rec = onboard.record_run(resolve("Lab").repo_dir, "verify", "Lab", "r3",
                                 "alex@example.com", {
                                     "ok": ok, "steps": steps, "mgmt_ip": "192.0.2.13",
                                     "promoted": ok, "reason": "" if ok else "refused",
                                     "golden": {"commit": "abc1234def5678" if ok else ""},
                                     "verify": {"state": "answered",
                                                "credential_source": "one-time"}})
        r = client.get(f"/v2/device/r3?list=Lab&result={onboard.run_id(rec['row'])}")
        assert r.status_code == 200 and "Onboarding of r3" in r.get_data(as_text=True)


def _restore_intent(client, _lab, _mp):
    """Restore intent's card (board restore-or-keep E and G, C4469's slice 3) for r3: a preview
    with a line each way, a class and a failing check, and a run's result with its steps. The
    jobs are real (`capture_job.start`), their payloads `judge`'s and `apply`'s shapes, planted
    for this provider alone: the device-facing reads are tests/test_restore_intent_v2.py's."""
    from modules.nsot import capture_job
    from modules.nsot import restore_intent as RI

    gate = {"key": "archive", "name": "Its own timer", "state": "fail",
            "detail": "r3 has no archive"}
    preview = {"ok": True, "host": "r3", "list": "Lab", "platform": "cisco_iosxe",
               "gates": [gate, {"key": "busy", "name": "No other operation holds it",
                                "state": "at_apply", "detail": "checked again"}],
               "failing": [gate], "at_intent": False,
               "difference": {"state": "differs", "adds": 1, "removes": 1, "reordered": 0,
                              "lines": ["+ ip ssh time-out 60", "- ip ssh time-out 30"],
                              "classes": [{"class": "unmodelled", "why": "intent does not "
                                           "model it", "lines": ["- ip ssh time-out 30"]}],
                              "why": "", "printed_left_out": 2, "file_lines": 12},
               "file": "hostname r3\n", "file_name": "bootflash:mercury-intent-5530ad5b72ab6bc3.cfg",
               "timed": True, "steps": RI.steps("bootflash:", "mercury-intent-5530ad5b72ab6bc3.cfg",
                                                "mercury-before-5530ad5b72ab6bc3.cfg", "192.0.2.10",
                                                timed=True),
               "fingerprint": "5530ad5b72ab6bc3", "bound": {}}
    result = {"ok": False, "host": "r3", "result": "rolled back", "words": "not at intent, put back",
              "steps": [{"at": "2026-12-06T22:00:00Z", "step": "the rollback file"}],
              "receipt": {"id": "r-1", "written": True}, "golden": {}}
    for kind, payload in (("restore intent preview", preview), (RI.KIND, result)):
        job = capture_job.start("Lab", "Restore r3", "op@example.com",
                                lambda _j, payload=payload: payload, kind=kind, device="r3",
                                card="restore_intent")
        assert capture_job.wait(job, 10)
        r = client.get(f"/v2/device/r3/restore-intent/job/{job}?list=Lab")
        assert r.status_code == 200, r.status_code


def _keep_device(client, _lab, mp):
    """Keep device's card (board restore-or-keep B, C4375) for r3, with what was kept from
    committed intent. The walk's r3 is refused by Keep's own checks (its seeded syslog block
    has no heartbeat, its saved config is r2's), and making it keepable would commit r3's
    intent, which later providers read; so `keep.preview`'s answer is planted here in its
    shape (tests/test_keep_device_v2.py draws each region from the real preview)."""
    from modules.nsot import keep
    mp.setattr(keep, "preview", lambda ln, h: {
        "status": 200, "ok": True, "changed": True, "host": h, "list": ln,
        "golden": "0123456789ab", "base": "fedcba987654",
        "yaml": f"hostname: {h}\n", "diffs": {}, "at_device": True, "deploy_sends": 0,
        "message": "", "hash": "a1b2c3d4e5f60718", "bound": {"golden": "0123456789ab"},
        "since_saved": {"changed": False, "text": "unchanged at the last run",
                        "at": "2026-11-09T14:00:00Z"},
        "kept": ["the VTY's access-class", "the banner's delimiter"]})
    r = client.get("/v2/device/r3/keep?back=overview&list=Lab")
    assert r.status_code == 200, r.status_code
    html = r.get_data(as_text=True)
    assert 'data-keep="kept"' in html, re.findall(r'data-keep="refused">([^<]*)', html)


def _drift(client, _lab, _mp):
    """The Overview's Drift row drifted and opened (C342): the REAL drift run of the lab's
    network, r3 answering with its golden (r2's real configuration) with one description
    edited, as tests/test_drift_overview.py runs it; then the Overview and what its row opens
    onto. Its patches are undone before the next provider."""
    import pytest

    from modules import drift_check
    from tests.test_intent_match import R2

    golden = open(R2, encoding="utf-8").read()
    running = golden.replace(" description P2P to s2 Gi0/2 - RIPng",
                             " description temp test link", 1)
    assert running != golden, "r2's capture moved: re-take the edit"
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr("modules.connection.get_persistent_connection",
                   lambda dev, pool, lock: dev["hostname"])
        mp.setattr("modules.commands.run_device_command",
                   lambda conn, cmd: running if conn == "r3" else "")
        mp.setattr("modules.config_read.check",
                   lambda text, hostname, previous=None, strict=True: text)
        result = drift_check.run_drift_check(triggered_by="v2-context", list_name="Lab")
        drift_check._save_state({"last_check_ts": 1.0, "last_result": result}, "Lab")
    finally:
        mp.undo()
    for url in ("/v2/device/r3/overview?list=Lab", "/v2/device/r3/drift?list=Lab"):
        r = client.get(url)
        assert r.status_code == 200, (url, r.status_code)


def _diagnose(client, _lab, _mp):
    """Diagnose… (board H, H16) on r3: the card on the fleet's real intent (each adjacency
    offered, those with no protocol not offered, the reads on both ends; then Can't reach's
    devices), the press as a job, and the diagnosis drawn by its job's card. The run is the
    route test's recorded diagnosis (tests/test_heal_diagnose_v2.py `FAKE`), whose real run its
    own tests make; its patches are undone before the next provider."""
    import pytest

    from modules.heal import diagnose as D
    from modules.nsot import capture_job
    from tests import test_heal_diagnose as T
    from tests.test_heal_diagnose_v2 import FAKE

    model, intents = T.fleet()
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(D, "_sources", lambda network, model_=None, intents_=None, held=False:
                   (model, intents))
        mp.setattr(D, "run", lambda network, runbook, target, actor: dict(FAKE))
        body = client.get("/v2/device/r3/diagnose?back=overview").get_data(as_text=True)
        fp = re.search(r'name="fingerprint" value="([0-9a-f]{16})"', body)
        assert fp, "the card offers no run"
        reach = client.get("/v2/device/r3/diagnose?back=overview&runbook=cant_reach")
        assert reach.status_code == 200, reach.status_code
        r = client.post("/v2/device/r3/diagnose/run", data={
            "list": "Lab", "back": "overview", "runbook": "adjacency_down",
            "adjacency": "link|r4|Gi4", "fingerprint": fp.group(1)})
        job = re.search(r"/diagnose/job/([0-9a-f]+)", r.get_data(as_text=True))
        assert job and capture_job.wait(job.group(1), 10), r.status_code
        done = client.get(f"/v2/device/r3/diagnose/job/{job.group(1)}?back=overview")
        assert "Diagnosis:" in done.get_data(as_text=True), done.status_code
        # H16's second part: an alert's hint naming no offered adjacency (said on the card),
        # r4 already in a diagnosis (named in place of Run; its lock in a folder of its own,
        # never the store), and Can't reach's hops drawn by its job's card.
        import tempfile

        from tests.test_heal_diagnose_v2 import TestTheHopsDrawn
        hinted = client.get("/v2/device/r3/diagnose?back=overview&interface=GigabitEthernet9")
        assert "the first is chosen" in hinted.get_data(as_text=True), hinted.status_code
        with tempfile.TemporaryDirectory(prefix="nmas-v2-context-diag-") as folder:
            mp.setattr("modules.config.LISTS_DIR", folder)
            with D.DiagnosisLock("Lab", ["r4"], "dg-held", "operator@example.com"):
                busy = client.get("/v2/device/r3/diagnose?back=overview&adjacency=link|r4|Gi4")
            assert "r4 is in diagnosis dg-held" in busy.get_data(as_text=True), busy.status_code
        job = capture_job.start("Lab", "diagnosing r3", "operator@example.com", lambda _j: dict(
            FAKE, runbook="cant_reach", hops=TestTheHopsDrawn.HOPS), kind="diagnosis")
        assert capture_job.wait(job, 10)
        hops = client.get(f"/v2/device/r3/diagnose/job/{job}?back=overview")
        assert "The path, hop by hop" in hops.get_data(as_text=True), hops.status_code
    finally:
        mp.undo()


def _declare_drill(client, _lab, _mp):
    """Declare a fault drill… (the operator's decision, 2026-11-11) on r3: the card's press
    declared and drawn in place, then the same press refused in place (one drill per device at
    a time). The declaration is removed afterwards, so no later provider's incident on r3 is a
    drill."""
    import os

    from modules import fault_drills

    form = {"list": "Lab", "device": "r3", "back": "overview", "minutes": "10",
            "kind": "missing_line", "detail": "the EEM heartbeat applet on r3",
            "reason": "a rehearsal"}
    try:
        ok = client.post("/v2/fault-drills/declared", data=form)
        assert "Declared: a drill on r3 until" in ok.get_data(as_text=True), ok.status_code
        refused = client.post("/v2/fault-drills/declared", data=form)
        assert "Couldn't declare the drill" in refused.get_data(as_text=True), refused.status_code
    finally:
        path = fault_drills.path("Lab")
        if os.path.exists(path):
            os.remove(path)


def _planned_restart(client, _lab, _mp):
    """Declare a planned restart… (C1361) on r3: the card, a reason refused at its field, the
    window declared and drawn in place, the card again leading with the window holding r3, and
    End the window now. The planned-restart records are put back as they were afterwards, so
    no later provider's r3 is restarting as planned."""
    import os

    from modules import restarts

    kept = {}
    for name in ("planned_restarts.jsonl", "planned_restart_ends.jsonl"):
        p = restarts._data(name)
        kept[p] = open(p, encoding="utf-8").read() if os.path.exists(p) else None
    form = {"list": "Lab", "device": "r3", "back": "overview", "minutes": "30"}
    try:
        card = client.get("/v2/device/r3/planned-restart?back=overview")
        assert "Declare a planned restart of r3" in card.get_data(as_text=True), card.status_code
        refused = client.post("/v2/planned-restarts/declared", data=dict(form, why=""))
        assert 'id="pr-why-err"' in refused.get_data(as_text=True), refused.status_code
        ok = client.post("/v2/planned-restarts/declared",
                         data=dict(form, why="power supply swap", new_host_keys="1"))
        assert "Declared: r3" in ok.get_data(as_text=True), ok.get_data(as_text=True)[:600]
        held = client.get("/v2/device/r3/planned-restart?back=overview").get_data(as_text=True)
        assert "A window holds r3" in held, held[:600]
        wid = re.search(r'name="window" value="([0-9a-f]+)"', held).group(1)
        ended = client.post("/v2/planned-restarts/ended",
                            data=dict(form, window=wid, why="the swap is done"))
        assert "Ended at" in ended.get_data(as_text=True), ended.status_code
    finally:
        for p, text in kept.items():
            if text is None:
                if os.path.exists(p):
                    os.remove(p)
            else:
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(text)


def _in_progress(client, _lab, mp):
    """The top bar's In progress chip (C537) while r3 is held by a deploy: the walk's pages
    ask for it with nothing running, when it draws nothing. Its list carries the running row;
    a finished row is a kept job's, drawn by tests/test_in_flight.py's rotation."""
    from modules.nsot import device_ops

    mp.setattr("modules.integration_groups.network_names", lambda: ["Lab"])
    with device_ops.hold("Lab", "r3", "deploy", "operator@example.com"):
        r = client.get("/operations/in_flight", headers={"HX-Request": "true",
                                                         "Accept": "text/html"})
    assert r.status_code == 200 and "ip-chip" in r.get_data(as_text=True), r.status_code


def _held_actions(client, _lab, _mp):
    """The Actions menu and the held-device banner while a run holds r3 (the operator,
    2026-11-11; `in_flight.held_action`): every changing row greyed with its short reason,
    the banner under the device's name naming the run; and a hold that cannot be read, said
    as held (planted for this provider alone, then undone). The walk's pages ask for both with
    nothing held."""
    import pytest

    from modules.nsot import device_ops

    with device_ops.hold("Lab", "r3", "rotate", "operator@example.com"):
        r = client.get("/v2/device/r3/actions?list=Lab", headers={"HX-Request": "true"})
        b = client.get("/v2/device/r3/held?list=Lab", headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Not offered: held by Rotate credential since" \
        in r.get_data(as_text=True), r.status_code
    assert "r3 is held:" in b.get_data(as_text=True) and "Rotate credential since" \
        in b.get_data(as_text=True), b.status_code

    def unreadable(network, host):
        raise device_ops.HoldsUnreadable("/locks/r3.lock", PermissionError(13, "denied"))
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(device_ops, "holder", unreadable)
        r = client.get("/v2/device/r3/actions?list=Lab", headers={"HX-Request": "true"})
        assert "its hold could not be read: treated as held" in r.get_data(as_text=True)
        b = client.get("/v2/device/r3/held?list=Lab", headers={"HX-Request": "true"})
        assert "it is treated as held" in b.get_data(as_text=True), b.status_code
    finally:
        mp.undo()


def _pending(client, lab, _mp):
    """A device pending onboarding (C1193's page and fragment): recorded the way Create records
    it (`manifest.upsert_device(pending=True)`), so the product's own `find_pending` finds it;
    then its page, its progress fragment, and the fragment for a device that is not pending:
    one in the inventory (promoted, so its page reloads, C1443) and one in neither (released,
    so the fragment says it is gone)."""
    from modules.nsot import manifest

    manifest.upsert_device(lab["repo"], manifest.identity_for(device_uid="ctx-pending-s9"),
                           "s9", platform="cisco_iosxe", pending=True, address_source="static",
                           mgmt_ip="192.0.2.9", role="router")
    for url in ("/v2/device/s9?list=Lab", "/v2/device/s9/pending/progress?list=Lab",
                "/v2/device/r3/pending/progress?list=Lab",
                "/v2/device/gone9/pending/progress?list=Lab"):
        r = client.get(url, headers={"Accept": "text/html"})
        assert r.status_code == 200, (url, r.status_code)


def _onboard_planned(client, _lab, _mp):
    """Add device's list of NetBox's Planned devices (C2562), as the netbox-planned reader
    stores it: two in the network's part of NetBox, one elsewhere that lacks everything the
    form needs, one a network holds already; then one chosen, one gone since, a search, a read
    that failed, and the states with nothing to list. Its patch is undone."""
    import pytest

    from modules.readers import netbox_planned

    def row(n, name, site, **kw):
        return dict({"id": n, "name": name, "site": site, "site_slug": site.lower(),
                     "role": "Access", "role_slug": "access", "kind": "switch",
                     "platform": "cisco-ios-xe", "platform_name": "Cisco IOS-XE", "tags": [],
                     "address": f"192.0.2.{n}", "mask": "255.255.255.0", "family": 4,
                     "addresses": 1, "interface": "GigabitEthernet2",
                     "mac": f"02:00:00:00:00:{n:02x}", "held_by": ""}, **kw)
    held = {"state": "ok", "at": "2026-12-19T23:00:00Z", "why": "", "devices": [
        row(31, "edge1", "Lab"), row(32, "edge2", "Lab"),
        row(33, "edge3", "HQ", role="", kind="", platform="", platform_name="", address="",
            mask="", family=None, addresses=0, interface="", mac=""),
        row(34, "edge4", "Lab", held_by="Lab")]
        + [row(n, f"more{n}", "Lab") for n in range(40, 70)]}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(netbox_planned, "held", lambda: held)
        for url in ("/v2/onboard/new?list=Lab", "/v2/onboard/new?list=Lab&netbox=31",
                    "/v2/onboard/new?list=Lab&netbox=99", "/v2/onboard/planned?list=Lab&q=edge"):
            assert client.get(url).status_code == 200, url
        for state in ({"why": "timed out"}, {"devices": []}, {"state": "never", "devices": []},
                      {"state": "unreadable", "devices": [], "why": "bad JSON"},
                      {"state": "not_configured", "devices": []}):
            mp.setattr(netbox_planned, "held", lambda state=state: dict(held, **state))
            assert client.get("/v2/onboard/planned?list=Lab").status_code == 200, state


def _netbox_source(client, lab, _mp):
    """The Inventory source card of a network sourced from NetBox (C1160): the lab's network
    read through the inventory's REAL fetch, adapt and refresh from the shared fake
    (tests/fake_netbox.py), as tests/test_network_source_v2.py's `nb_branch` reads it: a device
    with no primary address and one on a platform Mercury does not map (skipped), one whose
    role NetBox does not classify (a warning), and one deleted from NetBox between two reads
    (gone); before it, the preview of the move there. Its patches are undone and the network
    put back on its own list before the next provider."""
    import pytest

    from modules import credentials, inventory, login_carry
    from modules.device import fernet
    from modules.inventory.source_config import save
    from tests.fake_netbox import FakeNetBox

    nb = FakeNetBox()
    site = nb.seed("dcim/sites", {"name": "Lab", "slug": "lab"})
    nb.seed("extras/custom-fields", {"name": "mercury_kind"})
    nb.seed("dcim/device-roles", {"name": "Router", "slug": "router",
                                  "custom_fields": {"mercury_kind": "router"}})
    nb.seed("dcim/device-roles", {"name": "Edge", "slug": "edge", "custom_fields": {}})

    def device(name, ip, platform="cisco-ios-xe", role="router"):
        return nb.seed("dcim/devices", {
            "name": name, "primary_ip4": {"address": f"{ip}/24"} if ip else None,
            "platform": {"slug": platform}, "role": {"slug": role},
            "site": {"id": site["id"], "slug": "lab", "name": "Lab"},
            "status": {"value": "active"}})

    device("nb-r1", "192.0.2.31")
    gone = device("nb-r2", "192.0.2.32")
    device("nb-noaddr", None)
    device("nb-arista", "192.0.2.34", platform="arista-eos")
    device("nb-edge", "192.0.2.35", role="edge")
    mp = pytest.MonkeyPatch()
    folder = os.path.dirname(lab["repo"])
    try:
        mp.setattr(credentials, "_FILE", os.path.join(folder, "v2-context-creds.json"))
        credentials.save_profile("default", "admin", "pw", "en")
        mp.setattr("modules.netbox_client._nb_ready",
                   lambda: (True, "", nb, "http://netbox.example.invalid"))
        mp.setattr("modules.inventory.refresh_async", lambda name: None)
        # The lab points `get_list_data_dir` at its folder (where a save writes); a read finds
        # the file through `list_data_path`, which the lab leaves on the store.
        mp.setattr("modules.config.list_data_path", lambda name: folder)
        # The move's preview (C1879): a login of its own going with its device over an older one
        # on Credentials, a row holding none left, and one at an address NetBox does not return.
        mp.setattr(login_carry, "_rows", lambda name: [
            {"hostname": "nb-r1", "ip": "192.0.2.31", "username": "admin",
             "password": fernet.encrypt(b"its-own").decode(), "secret": ""},
            {"hostname": "nb-r2", "ip": "192.0.2.32", "username": "", "password": ""},
            {"hostname": "nb-old", "ip": "192.0.2.39", "username": "admin",
             "password": fernet.encrypt(b"its-own").decode(), "secret": ""}])
        credentials.set_device_override("192.0.2.31", "admin", "older", "")
        r = client.post("/v2/settings/network/Lab/source/preview", data={
            "source": "netbox", "filter_site": "lab", "credential_list": "",
            "refresh_interval": "300"}, headers={"HX-Request": "true"})
        assert r.status_code == 200 and "not moved" in r.get_data(as_text=True), r.status_code
        save("Lab", {"source": "netbox", "filters": {"site": "lab"}})
        inventory.invalidate()
        got = inventory.refresh_list("Lab")
        assert got["ok"], got
        nb.delete(f"http://netbox.example.invalid/api/dcim/devices/{gone['id']}/")
        got = inventory.refresh_list("Lab")
        assert got["ok"], got
        for url in ("/v2/settings/network/Lab/source", "/v2/settings/network/Lab?tab=network"):
            r = client.get(url, headers={"Accept": "text/html"})
            assert r.status_code == 200, (url, r.status_code)
        # C1055: back on its own list, the card names the NetBox filter it keeps, unread.
        save("Lab", {"source": "local"})
        inventory.invalidate()
        r = client.get("/v2/settings/network/Lab?tab=network", headers={"Accept": "text/html"})
        assert r.status_code == 200 and "is kept, unread" in r.get_data(as_text=True)
    finally:
        save("Lab", {"source": "local"})
        inventory.invalidate()
        mp.undo()


def _silenced_alert(client, _lab, _mp):
    """Needs attention with a Grafana alert firing under a silence (C1277): the real capture's
    `Critical syslog received` instance set Alerting for s4 and silenced, as
    tests/test_grafana_reader.py's `silenced_syslog` edits it, read through the REAL
    `attention.grafana_source` and drawn by GET /v2/attention. Its patch is undone before the
    next provider."""
    import pytest

    from modules import attention
    from modules.readers import grafana_alerts
    from tests import test_grafana_reader as GR

    view, am = GR.silenced_syslog()
    value = grafana_alerts.parse(GR.load("ruler"), view, am, GR.READ_AT, silences=[GR.SILENCE])
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(attention, "SOURCES",
                   (lambda: attention.grafana_source(cached=GR.cached(value)),))
        r = client.get("/v2/attention")
        assert r.status_code == 200 and "silenced in Grafana" in r.get_data(as_text=True), \
            r.status_code
    finally:
        mp.undo()


def _alert_evidence(client, _lab, _mp):
    """Monitoring › Alerts with packs (PHASE8_PLAN 15.9, P1): r3's real heartbeat instance
    firing (its device by label, r3 in the lab), the real `Critical syslog received` instance
    firing for s4 under a silence (no device of the lab's), and an earlier pack of r3's alert
    from a first firing, each built by the real trigger over the Loki and Prometheus captures
    (tests/test_evidence_pack.py's stand-ins); then the tab and each card's pack drawn. Its
    patches and stores are undone before the next provider."""
    import json
    import shutil
    import tempfile

    import pytest

    from modules import evidence_pack as EP
    from modules import history_logq as Q
    from modules import reader_job
    from modules.readers import grafana_alerts as G
    from tests import test_evidence_pack as T
    from tests import test_grafana_reader as GR

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-packs-")
    try:
        mp.setattr(EP, "_path", lambda: os.path.join(folder, "evidence_packs.jsonl"))
        mp.setattr(EP, "_alert_stores", lambda: ["grafana-alerts-walk"])
        mp.setattr(reader_job, "store_path",
                   lambda name: os.path.join(folder, "readers", f"{name}.json"))
        mp.setattr(Q, "_client", lambda *a, **k: T.DeviceLoki())
        T._prometheus(mp)
        # The observer's questions (C1896) from Walk 2's captured answers, an SNMP exporter's
        # own scrape planted (the lab's Prometheus scrapes none): every kind of its pieces.
        from tests import test_evidence_observer as OB
        OB._install(mp, edit={"figures": OB.with_self_scrape})
        # The neighbours read (C2176, schema 8): the network model's one-hop answer planted
        # (the walk's lab holds no shared link; the model's walk over the real fleet is
        # tests/test_evidence_pack_neighbours.py's), so a pack's neighbours line draws.
        mp.setattr(EP, "neighbours_of",
                   lambda capture: ([("dev:302", "r2", "a link in 10.255.3.0/24")], 1))
        os.makedirs(os.path.join(folder, "readers"))

        def store(value):
            with open(reader_job.store_path("grafana-alerts-walk"), "w", encoding="utf-8") as fh:
                json.dump({"last_good": {"value": value, "value_at": "2026-10-15T08:24:00Z"}},
                          fh)
        store(T._alerts(heartbeat=True, active="2026-10-15T08:05:00Z"))
        assert EP.after_alerts_read(clock=lambda: T.NOW)
        value = T._alerts(heartbeat=True)
        view, am = GR.silenced_syslog()
        value["instances"] += G.parse(GR.load("ruler"), view, am, GR.READ_AT,
                                      silences=[GR.SILENCE])["instances"]
        store(value)
        assert EP.after_alerts_read(clock=lambda: T.NOW)
        r = client.get("/v2/monitoring/alerts", headers={"Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "2 firing" in html, r.status_code
        for pack in EP.read()["rows"]:
            r = client.get(f"/v2/monitoring/alerts/pack/{pack['id']}",
                           headers={"HX-Request": "true", "Accept": "text/html"})
            assert r.status_code == 200 and 'data-ref="logs"' in r.get_data(as_text=True)
            # P1's Explain on each pack, hosted AI off (its default): the answer it draws,
            # with nothing sent.
            r = client.post(f"/v2/monitoring/alerts/pack/{pack['id']}/explain",
                            headers={"HX-Request": "true", "Accept": "text/html"})
            assert r.status_code == 200 and "hosted AI is off" in r.get_data(as_text=True)
        # And one answered (hosted AI allowed, the adapter answering as planted): the
        # hypotheses and their references drawn.
        from modules import settings_schema
        from modules.ai import anthropic_adapter, calls, gateway
        pack = EP.read()["rows"][-1]
        cite = next(s["ref"] for s in pack["sections"] if s["name"] == "alert")
        # Two hypotheses: the answer card's Most likely cause and its Other possibilities
        # (board AlertsExplain revised 2026-10-29), so both of the card's loops draw.
        answer = {"outcome": "answer", "rationale": "The heartbeat stopped.",
                  "hypotheses": [{"claim": "The device stopped sending heartbeats.",
                                  "evidence_refs": [cite],
                                  "confirm_with": "show logging | include HEARTBEAT"},
                                 {"claim": "The collector stopped receiving them.",
                                  "evidence_refs": [cite], "confirm_with": "show logging"}],
                  "checked": [], "needs_human": True, "why_not": ""}
        allowed = {"ai_hosted": {"by": "operator@example.com", "at": "2026-10-25T05:00:00Z",
                                 "reason": "the walk's planted answer"}, "ai_cap_usd_per_day": 1.5}
        real_get = settings_schema.get_setting
        mp.setattr(settings_schema, "get_setting",
                   lambda k, d=None: allowed[k] if k in allowed else real_get(k, d))
        mp.setattr(gateway, "_api_key", lambda: "sk-planted-walk-key-0123456789")
        mp.setattr(calls, "_path", lambda: os.path.join(folder, "ai_calls.jsonl"))
        # The answers kept with their packs (C1853), in this walk's own folder.
        from modules.ai import explain_answers
        mp.setattr(explain_answers, "_path", lambda: os.path.join(folder, "explain_answers.jsonl"))
        mp.setattr(anthropic_adapter, "send", lambda body, key, **kw: anthropic_adapter.Reply(
            status=200, body={"content": [{"type": "text", "text": json.dumps(answer)}],
                              "stop_reason": "end_turn",
                              "usage": {"input_tokens": 4000, "output_tokens": 200}},
            attempts=1, latency_s=0.5))
        r = client.post(f"/v2/monitoring/alerts/pack/{pack['id']}/explain",
                        headers={"HX-Request": "true", "Accept": "text/html"})
        assert r.status_code == 200 and "The device stopped sending heartbeats." in \
            r.get_data(as_text=True)
        # And no fault found (C1742): what was checked drawn, no hypothesis. A second answer for
        # the same pack is Explain again (C1853: a plain Explain draws the one kept).
        answer = {"outcome": "no_fault_found", "rationale": "Every figure of the alert is steady.",
                  "hypotheses": [], "checked": [cite], "needs_human": False, "why_not": ""}
        r = client.post(f"/v2/monitoring/alerts/pack/{pack['id']}/explain", data={"again": "1"},
                        headers={"HX-Request": "true", "Accept": "text/html"})
        assert r.status_code == 200 and "Every figure of the alert is steady." in \
            r.get_data(as_text=True)
        # And an answer naming the alert's device while citing nothing of it (the operator's
        # decision 7a, 2026-10-28): Mercury cites it by the alert, drawn as Mercury's.
        # r3's pack: the syslog alert's is of no one device.
        pack = next(p for p in reversed(EP.read()["rows"]) if p.get("device"))
        own = pack["device"]
        others = next(s["ref"] for s in pack["sections"] if s["name"] == "concurrent")
        answer = {"outcome": "answer", "rationale": f"The heartbeat stopped while {own} was up.",
                  "hypotheses": [{"claim": "The device stopped sending heartbeats.",
                                  "evidence_refs": [others],
                                  "confirm_with": "show logging | include HEARTBEAT"}],
                  "checked": [], "needs_human": True, "why_not": ""}
        r = client.post(f"/v2/monitoring/alerts/pack/{pack['id']}/explain", data={"again": "1"},
                        headers={"HX-Request": "true", "Accept": "text/html"})
        assert r.status_code == 200 and "cited by Mercury" in r.get_data(as_text=True)
        # And a hypothesis citing a change without saying who made it (the operator's order of
        # 2026-10-29, "WHO, guaranteed in code"): Mercury adds who, drawn as Mercury's. The
        # walk's packs are replays, so History after the alert's time is left out of them: a
        # copy of r3's pack holding a deploy's receipt, kept under its own id and hashed.
        import copy
        planted = copy.deepcopy(pack)
        planted["id"] = EP.pack_id("f" * 20)
        hist = next(s for s in planted["sections"] if s["name"] == "history")
        hist.update(state="ok", why="", pieces=[{
            "ref": "history:1", "at": planted["built_at"], "kind": "receipt",
            "what": "Interface description sent: deployed", "who": "operator@example.com",
            "outcome": "deployed", "sha": "0123456789ab", "detail": "1 line(s) sent",
            "verified": "access"}])
        planted.pop("hash")
        planted["hash"] = EP.digest(planted)
        assert EP.record(planted)["ok"]
        answer = {"outcome": "answer", "rationale": "A recorded change preceded it.",
                  "hypotheses": [{"claim": "A recorded change preceded the heartbeat's stop.",
                                  "evidence_refs": ["history:1", "alert"],
                                  "confirm_with": "show logging | include HEARTBEAT"}],
                  "checked": [], "needs_human": True, "why_not": ""}
        r = client.post(f"/v2/monitoring/alerts/pack/{planted['id']}/explain",
                        headers={"HX-Request": "true", "Accept": "text/html"})
        assert r.status_code == 200 and "who, added by Mercury" in r.get_data(as_text=True)
        # History's window on that call (15.14): the prompt as sent, the answer as received.
        newest = calls.read()["rows"][0]["id"]
        r = client.get(f"/v2/history/ai-call/{newest}", headers={"Accept": "text/html"})
        assert r.status_code == 200 and "Sent to the model" in r.get_data(as_text=True)
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


def _logs_builder_leftovers(client, _lab, _mp):
    """History › Query's logs builder (the operator's walk of 2026-10-26) with Loki answering
    as the lab's did (tests/test_history_ask_logs.py's stand-in over its captures): a kind
    chosen that the range does not hold, kept and marked "not seen in this range", and a
    mnemonic chosen while the text names another, said as filters that cannot match together
    with the click that drops the leftover. Its patches are undone before the next provider."""
    import pytest

    from modules import history_logq as Q
    from tests import test_history_ask_logs as T

    mp = pytest.MonkeyPatch()
    try:
        loki = T.FakeLoki()
        mp.setattr(Q, "_client", lambda *a, **k: loki)
        mp.setattr(Q, "_now", lambda: T.NOW)
        Q.forget()
        # C3166: the builder draws the loki-labels reader's store; the reader reads the same
        # stand-in first, as the host's does in the background, and its store is removed below.
        import json
        import os

        from modules import reader_job
        from modules.readers import loki_labels
        mp.setattr(reader_job, "read_cached_for",
                   lambda name, list_name: reader_job.read_cached(name))
        store = reader_job.store_path(loki_labels.READER_NAME)
        os.makedirs(os.path.dirname(store), exist_ok=True)
        with open(store, "w", encoding="utf-8") as fh:
            json.dump({"last_attempt": {"ok": True}, "last_good": {
                "value": loki_labels.read("Lab", clock=lambda: T.NOW),
                "value_at": Q._iso(T.NOW)}}, fh)               # noqa: SLF001
        r = client.get("/v2/history/query/ask/logs?list=Lab&job=no-such-kind"
                       "&mn=%25LINK-3-UPDOWN&has=OSPF-5-ADJCHG", headers={"Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "not seen in this range" in html \
            and "cannot match together" in html, r.status_code
        # C3525: an Ask's Lines over the captured answer, whose repeats (r2's logins) are
        # drawn one row each, ×N, opening to each line; the answer's slot followed as a
        # browser does (the page asks Loki nothing, C3204).
        import re
        from html import unescape

        page = client.get("/v2/history/query/ask/logs?list=Lab&range=1h&ask=1",
                          headers={"Accept": "text/html"}).get_data(as_text=True)
        slot = re.search(r'<div id="lq-answer" class="lq-answer" hx-get="([^"]+)"', page)
        assert slot, "an address that asks draws the answer's slot"
        region = client.get(unescape(slot.group(1)), headers={"Accept": "text/html"})
        assert region.status_code == 200 and 'class="lg-run"' in region.get_data(
            as_text=True), region.status_code
    finally:
        mp.undo()
        Q.forget()
        import os

        from modules import reader_job
        from modules.readers import loki_labels
        store = reader_job.store_path(loki_labels.READER_NAME)
        if os.path.exists(store):
            os.remove(store)


def _logs_older(client, _lab, _mp):
    """Syslog by device's part for lines older than the logs-tail reader's buffer (C3166):
    r3 opened over 7 days, Loki answering with r4's captured lines (tests/fixtures/loki/), the
    part drawn with its rows and "the next 50". Its newest line is sent twice more, a second
    and two seconds later (a minimal edit: its time), so the part draws it in one row opening
    to its lines (C3452), with the lines beside it alike but for their numbers: "×9 alike
    (numbers differ)" (C3522). Its patches are undone before the next provider."""
    import pytest

    from modules import logs_page
    from tests import test_logs_v2 as L

    mp = pytest.MonkeyPatch()
    try:
        answer = L._fx("lines_r4.json")["answer"]                  # noqa: SLF001
        values = answer["data"]["result"][0]["values"]
        newest = max(values, key=lambda v: int(v[0]))
        values += [[str(int(newest[0]) + 1_000_000_000), newest[1]],
                   [str(int(newest[0]) + 2_000_000_000), newest[1]]]

        class _Resp:
            def json(self):
                return answer
        mp.setattr("modules.integrations.loki.LokiIntegration.is_configured", lambda self: True)
        mp.setattr("modules.integrations.loki.LokiIntegration._get",
                   lambda self, path, **params: {"ok": True, "response": _Resp()})
        mp.setattr(logs_page, "_OLDER", {})
        # The lab's network as the Logs view reads it (its inventory holds no devices.csv).
        mp.setattr(logs_page, "_devices", lambda list_name: ["r3"])
        # The lab's syslog job, as tests/conftest.py's stand-in answers it for a test.
        mp.setattr("modules.device_logs.syslog_jobs",
                   lambda client=None, now=None: ["network_syslog"])
        mp.setattr("modules.device_logs.label_since", lambda now=None, ask=None: None)
        import time

        before = int(time.time() * 1e9)
        r = client.get(f"/v2/logs/older?list=Lab&d=r3&range=7d&sev=all&before={before}",
                       headers={"Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "from Loki, asked" in html, (r.status_code, html[-600:])
        # C3522: its three copies and the six delayed-batch lines beside them, alike but for
        # their counters, are one row.
        assert '<span class="lg-run-n"> ×9 alike (numbers differ)</span>' in html, \
            "the repeat is one row"
        # A device the network does not hold: the part says why in place.
        r = client.get(f"/v2/logs/older?list=Lab&d=r99&range=7d&before={before}",
                       headers={"Accept": "text/html"})
        assert "Couldn't load the older lines" in r.get_data(as_text=True), r.status_code
    finally:
        mp.undo()


def _logs_tail_minutes(client, _lab, _mp):
    """Monitoring › Logs (the UX fork's step 10c): the logs-tail reader's window held, read from
    the lab Loki's captured lines (tests/test_logs_tail.py's `_read`), so the page draws its
    minutes, each a bar, and one minute pressed. The reader's store and the buffers its read
    keeps are in a folder of the provider's own; its patches and that folder are undone before
    the next provider."""
    import json
    import shutil
    import tempfile

    import pytest

    from modules import reader_job
    from tests import test_logs_tail as LT

    mp = pytest.MonkeyPatch()
    own = tempfile.mkdtemp(prefix="nmas-ctx-logs-tail-")
    try:
        mp.setattr("modules.reader_job.store_path",
                   lambda name: os.path.join(own, f"{name}.json"))
        mp.setattr("modules.reader_job.read_cached_for",
                   lambda name, list_name: reader_job.read_cached(name))
        # The lab's syslog job, as tests/conftest.py's stand-in answers it for a test.
        mp.setattr("modules.device_logs.syslog_jobs",
                   lambda client=None, now=None: ["network_syslog"])
        value = LT._read()                                          # noqa: SLF001
        with open(reader_job.store_path("logs-tail"), "w", encoding="utf-8") as fh:
            json.dump({"last_attempt": {"at": "2026-10-11T18:20:17Z", "ok": True, "error": ""},
                       "last_good": {"value": value, "value_at": "2026-10-11T18:20:12Z"}}, fh)
        html = client.get("/v2/logs?list=Lab").get_data(as_text=True)
        bars = re.findall(r'data-lt-minute="([^"]+)"', html)
        assert len(bars) == 15, len(bars)
        html = client.get(f"/v2/logs?list=Lab&min={bars[-2]}").get_data(as_text=True)
        assert "Showing the minute from" in html, html[-600:]
        # C3526: the same held window drawn by Syslog by device's view and by a device's own
        # Logs tab, each with r4's captured lines (the lab's network holds no devices.csv, so
        # r4 is its device here, as the logs-older provider names r3; s3's fall outside the window).
        from modules import logs_page
        r4 = {"hostname": "r4", "ip": "192.0.2.14", "device_type": "cisco_ios", "username": ""}
        mp.setattr(logs_page, "_devices", lambda list_name: ["r4"])
        mp.setattr("modules.device.load_saved_devices", lambda path=None: [dict(r4)])
        # The buffer's window is measured back from its reader's clock, the captured lines'.
        from modules import logs_buffer
        held = logs_buffer.held
        mp.setattr(logs_buffer, "held",
                   lambda list_name, dev, now=None: held(list_name, dev, now=LT.NOW))
        r = client.get("/v2/logs/view?list=Lab&d=r4", headers={"Accept": "text/html"})
        assert r.status_code == 200 and "r4" in r.get_data(as_text=True), r.status_code
        r = client.get("/v2/device/r4/logs?list=Lab", headers={"Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "log-msg" in html, (r.status_code, html[-600:])
    finally:
        mp.undo()
        shutil.rmtree(own, ignore_errors=True)


def _heartbeat_measured(client, _lab, _mp):
    """C871: the heartbeat page as a measured installation has it, never left to what an
    earlier test wrote: the heartbeat-plan reader's plan held (s3 measured beside its installed
    window, s9 told to heartbeat with no rule, s7 not expected to), the re-measured rules
    written and not yet installed, and the newest re-measure's record naming who wrote it. The
    plan is the REAL `heartbeat_windows.plan` over tests/test_heartbeat_remeasure.py's lab (s3's
    captured arrivals and reboot); its folder and patches are undone before the next
    provider."""
    import json
    import shutil
    import tempfile

    import pytest

    from modules import heartbeat_windows as HW
    from tests.conftest import CAPTURED_SYSLOG_JOB

    mp = pytest.MonkeyPatch()
    own = tempfile.mkdtemp(prefix="nmas-ctx-heartbeat-")
    try:
        with open(os.path.join(ROOT, "tests", "fixtures", "heartbeat", "s3_reboot.json"),
                  encoding="utf-8") as fh:
            s3 = json.load(fh)
        H = HW._script()                                            # noqa: SLF001
        restarts = []
        for series in s3["sysUpTime"]:
            restarts.extend(H.restart_windows([tuple(v) for v in series["values"]]))
        written, installed = os.path.join(own, "written.yaml"), os.path.join(own, "etc.yaml")
        doc = H.build({"s3": {"basis": "measured", "window": 1337, "lo": 515.1, "hi": 575.5,
                              "n": 40, "rate": 0.55}}, "lokiuid1", 300,
                      f'job="{CAPTURED_SYSLOG_JOB}"')
        with open(installed, "w", encoding="utf-8") as fh:
            fh.write(H.render(doc))
        mp.setattr(H, "OUT", written)
        mp.setattr(H, "_loki_url", lambda arg: "http://loki.invalid")
        # The job measured as the captured one: the walk is built once, outside each test's
        # own planted measurement (tests/conftest.py's syslog job).
        mp.setattr(H, "syslog_job", lambda loki: f'job="{CAPTURED_SYSLOG_JOB}"')
        mp.setattr(H, "expected_devices", lambda: ({"s3", "s9"}, ["s7"]))
        mp.setattr(H, "loki_arrivals",
                   lambda url, h, hours=6, query="":
                   [] if H.CONFIG_EVENT in query or h != "s3" else list(s3["arrivals"]))
        mp.setattr(H, "prometheus_restarts", lambda hosts, hours=6: ({"s3": restarts}, ""))
        mp.setattr("modules.list_settings.default_layer",
                   lambda key, default=None: 300 if key == "syslog_heartbeat_seconds" else default)
        mp.setattr(HW, "_script", lambda: H)
        mp.setattr(HW, "INSTALLED", installed)
        plan = HW.plan(H, installed)
        with open(written, "w", encoding="utf-8") as fh:
            fh.write(plan["text"])
        mp.setattr(HW, "held", lambda: {"plan": plan, "at": "2026-12-30T17:00:00Z", "error": "",
                                        "no_store": False, "failed": "", "reading": False})
        mp.setattr(HW, "last_written", lambda: {"at": "2026-12-30T17:05:00Z",
                                                "actor": "operator@example.com",
                                                "fingerprint": plan["fingerprint"],
                                                "path": written, "changes": plan["changes"]})
        r = client.get("/v2/monitoring/heartbeat", headers={"Accept": "text/html"})
        page = r.get_data(as_text=True)
        assert r.status_code == 200 and "NOT YET INSTALLED" in page, r.status_code
        assert 'id="hb-pick-s9"' in page and "Not expected to heartbeat: s7." in page
    finally:
        mp.undo()
        shutil.rmtree(own, ignore_errors=True)


def _recently_cleared(client, _lab, _mp):
    """Recently cleared (C1319, board recently-cleared): Needs attention's record as
    tests/test_attention_cleared.py plants it, in a file of the provider's own, drawn in each
    state the page has: the range with its groups, a group opened whole over the whole record,
    a moment answered, a moment before the record, a time that cannot be read, then the record
    unreadable, then absent. Its patch and its folder are undone before the next provider."""
    import shutil
    import tempfile

    import pytest

    from datetime import datetime
    from zoneinfo import ZoneInfo

    from modules import attention_record as AR
    from tests.test_attention_cleared import plant

    # The viewer's zone is a named one, never the host's (None): the host's is UTC on CI's
    # runner, where every clock then drew "13:05 UTC" (CI #3090, tests/test_no_utc_drawn.py).
    # The moments below are written in it, as the picker would send them.
    zone = ZoneInfo("America/Denver")

    def _local(epoch):
        return datetime.fromtimestamp(epoch, zone).strftime("%Y-%m-%dT%H:%M")

    mp = pytest.MonkeyPatch()
    own = tempfile.mkdtemp(prefix="nmas-ctx-cleared-")
    kept = os.path.join(own, AR.FILE)
    try:
        mp.setattr("modules.attention_record.path", lambda: kept)
        mp.setattr("routes.v2.viewer_zone", lambda: zone)
        t0 = plant()
        for path in ("/v2/attention/cleared", "/v2/attention/cleared?range=30d&show=resolved",
                     f"/v2/attention/cleared?at={_local(t0 + 180)}",
                     f"/v2/attention/cleared/list?at={_local(t0 - 86400)}",
                     "/v2/attention/cleared?at=yesterday"):
            r = client.get(path)
            assert r.status_code == 200 and "data-cleared-row" in r.get_data(as_text=True), path
        with open(kept, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        assert "could not be read" in client.get("/v2/attention/cleared").get_data(as_text=True)
        os.remove(kept)
        assert "Nothing sighted yet" in client.get("/v2/attention/cleared").get_data(
            as_text=True)
    finally:
        mp.undo()
        AR._HELD.pop(kept, None)                                    # noqa: SLF001
        shutil.rmtree(own, ignore_errors=True)


def _alert_history(client, _lab, _mp):
    """Monitoring › Alerts › History (the alert history, 2026-10-26): the captured state
    history of 21 Oct, 01:00 to 03:00 UTC (tests/fixtures/grafana/alert_history/), backfilled
    by the real recorder; the tab with every alert shown, Build evidence pressed on one (its
    rebuilt pack drawn in place), and the tab again with that pack. Its patches and stores are
    undone before the next provider."""
    import shutil
    import tempfile

    import pytest

    from modules import alert_history as H
    from modules import evidence_pack as EP
    from tests.test_alert_history import _backfill, load

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-history-")
    try:
        mp.setattr(EP, "_path", lambda: os.path.join(folder, "evidence_packs.jsonl"))
        mp.setattr(H, "_path", lambda: os.path.join(folder, "alert_history.jsonl"))
        mp.setattr(H, "_networks", lambda: {"grafana-alerts": ["Lab"]})
        mp.setattr(H, "_firing_now", lambda: set())
        assert _backfill(load("annotations_firing"))["added"] == 93
        url = "/v2/monitoring/alerts/history?range=all&show=all"
        r = client.get(url, headers={"Accept": "text/html"})
        assert r.status_code == 200 and "Build evidence" in r.get_data(as_text=True)
        e = next(e for e in H.episodes(H.read()["rows"]) if e["outcome"] == "fired")
        r = client.post(f"/v2/monitoring/alerts/history/{e['id']}/evidence",
                        headers={"HX-Request": "true", "Accept": "text/html"})
        assert r.status_code == 200 and "rebuilt afterwards" in r.get_data(as_text=True)
        r = client.get(url, headers={"Accept": "text/html"})
        assert r.status_code == 200 and EP.read()["rows"][0]["id"] in r.get_data(as_text=True)
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


def _alert_rule_changes(client, _lab, _mp):
    """History's alert rule changes (C1886), whose records carry instants (C3290, the
    operator's test of 2026-11-13: "Saved in Grafana 2026-11-12T02:33:45Z" drawn as text):
    the captured ruler recorded once, then saved again in Grafana with a new threshold, by
    tests/test_alert_rule_changes.py's own minimal edits, on this lab's network; History drawn
    with its alert rule rows, each record in it. Its patches and store are undone after."""
    import shutil
    import tempfile

    import pytest

    from modules import alert_history
    from modules import alert_rule_changes as ARC
    from tests.test_alert_rule_changes import LATER, NOW, _threshold, load, saved

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-rules-")
    try:
        mp.setattr(ARC, "_path", lambda: os.path.join(folder, "alert_rule_changes.jsonl"))
        mp.setattr(alert_history, "_networks", lambda: {"grafana-alerts": ["Lab"]})
        mp.setattr(ARC, "_LAST_SEEN", {})
        ARC.record("grafana-alerts", ARC.from_ruler(load("ruler")), ["Lab"], now=NOW)
        ruler = load("ruler")
        _threshold(saved(ruler)).update(params=[2])
        ARC.record("grafana-alerts", ARC.from_ruler(ruler), ["Lab"], now=LATER)
        r = client.get("/v2/history?list=Lab&kind=alert_rules&since=",
                       headers={"Accept": "text/html"})
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "Saved in Grafana" in body, r.status_code
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


def _history_runs(client, _lab, _mp):
    """History's run of alike adjacent rows (C3399): two Show commands runs of `show clock` on
    r3 by one person, by the real run (`reads.run`) over tests/test_show_commands.py's fleet,
    drawn as one row "×2" opening to each. The runs' records are removed after, so no later
    page draws them."""
    from modules.nsot import reads
    from tests.test_show_commands import Fleet

    made = []
    try:
        for _ in range(2):
            got = reads.run("Lab", ["r3"], ["show clock"], "operator@example.com",
                            session=Fleet())
            made.append(got["id"])
        r = client.get("/v2/history?list=Lab&kind=show_commands&since=",
                       headers={"Accept": "text/html"})
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "tl-run-rows" in body, r.status_code
    finally:
        for run_id in made:
            try:
                os.remove(reads._path("Lab", run_id))
            except OSError:
                pass


def _history_beside(client, _lab, _mp):
    """A device's own History tab names a row's other devices in its marks, since the tab has
    no Device column (the operator's rule, 2026-11-13): one planned-restart window declared for
    r3 and r9 together (the restarts store's own row shape, as `_reload_result`'s provider plants
    it, read through `planned_rows`, so nothing is written), read on r3's tab, where the row says
    "with r9". A Show commands run cannot reach it: its rows on a device's tab keep only that
    device (`history_sources.show_commands`)."""
    import time as _time

    import pytest

    from modules import restarts as R

    mp = pytest.MonkeyPatch()
    try:
        now = _time.time()
        w = {"devices": ["r3", "r9"], "list": "Lab", "from": R._iso(now - 3600),
             "until": R._iso(now - 3000), "by": "op@example.com", "why": "planned reload",
             "via": "reload", "recorded_at": R._iso(now - 3600)}
        mp.setattr(R, "planned_rows", lambda: [w])
        r = client.get("/v2/device/r3?list=Lab&tab=history", headers={"Accept": "text/html"})
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "with r9" in body, r.status_code
    finally:
        mp.undo()


def _save_no_golden(client, _lab, _mp):
    """Devices › Save's no-golden scope (C1232) on the lab as it is: r3 holds a committed
    golden and is left out, named; r9 holds none and is planned."""
    r = client.get("/v2/devices/save?list=Lab&scope=no_golden", headers={"Accept": "text/html"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'data-keep="save-scope-left"' in html, r.status_code


def _profile_versions(client, _lab, _mp):
    """Monitoring › Profile's Propose with two versions of SNMP's shared fields (C1269): the
    lab's fleet as `profile_propose._fleet` reads it, plus r1, r2's real configuration with
    `snmp ifmib ifindex persist` removed (test_profile_apply's `_add_r1` edit), parsed by the
    real parser. The card offering each version, previewing a chosen one (the confirm carrying
    it), and naming a version no device holds. Its patch is undone before the next provider."""
    import pytest

    from modules.nsot import profile_propose as pp
    from modules.nsot.parsers import get_parser
    from tests.test_intent_match import R2

    lines = [ln for ln in open(R2, encoding="utf-8").read().splitlines()
             if not ln.startswith("snmp ifmib ifindex persist")]
    assert len(lines) < len(open(R2, encoding="utf-8").read().splitlines()), "re-take the edit"
    other = get_parser("cisco_iosxe").parse(
        "\n".join("hostname r1" if ln.startswith("hostname ") else ln for ln in lines) + "\n")
    real = pp._fleet

    def fleet(name):
        got, skipped = real(name)
        return got + [("r1", "cisco_iosxe", "", other)], skipped

    from modules import list_settings
    setting = list_settings.value

    def value(name, key, default=None):
        # SNMP's section is proposed only where Prometheus is configured (as on the host, and
        # in test_profile_apply's lab); the address is never reached.
        if key == "prometheus_url":
            return "http://prometheus.invalid:9090"
        return setting(name, key, default)

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(pp, "_fleet", fleet)
        mp.setattr(list_settings, "value", value)
        (snmp,) = [s for s in pp.propose("Lab")["sections"] if s["section"] == "snmp"]
        assert len(snmp.get("variants") or []) == 2, snmp
        vid = snmp["variants"][0]["id"]
        for url, words in (("/v2/monitoring/profile/propose", 'data-profile-choice="snmp"'),
                           (f"/v2/monitoring/profile/propose?choose=snmp:{vid}",
                            'name="choose"'),
                           ("/v2/monitoring/profile/propose?choose=snmp:0000beef",
                            "Not applied:")):
            r = client.get(url, headers={"Accept": "text/html"})
            assert r.status_code == 200 and words in r.get_data(as_text=True), (url, words)
    finally:
        mp.undo()


def _read_only_account(client, lab, _mp):
    """Credentials › Profiles' Read-only account card (board H, artboard N; H28) with two
    profiles, one carrying a read-only account set by a person and one without: its rows, the
    form open on each (Set and Replace), and What AI may send on the Network tab with device
    state on. The store is this provider's own; its patches are undone before the next."""
    import pytest

    from modules import credentials
    from modules.ai import egress_classes

    mp = pytest.MonkeyPatch()
    folder = os.path.dirname(lab["repo"])
    try:
        mp.setattr(credentials, "_FILE", os.path.join(folder, "v2-context-read-creds.json"))
        credentials.save_profile("default", "admin", "pw-ctx-1", "en")
        credentials.save_profile("role:router", "netops", "pw-ctx-2", "")
        credentials.set_read_account("default", "mercury-ro", "ReadOnly-ctx-1",
                                     actor="v2-context@example.invalid", verified="access")
        mp.setattr(egress_classes, "device_state", lambda network: {
            "state": "on", "switch": True, "why": "",
            "on_record": {"by": "v2-context@example.invalid", "at": "2026-11-06T00:00:00Z",
                          "reason": "the walk's analysis reads"}})
        # The card's own region and forms, not the whole tab: the walk's Credential profiles
        # table stays as the walk's store draws it.
        for url in ("/v2/credentials/profiles/read-account",
                    "/v2/credentials/profiles/read-account/form?name=default",
                    "/v2/credentials/profiles/read-account/form?name=role:router",
                    "/v2/settings/network/Lab?tab=network"):
            r = client.get(url, headers={"Accept": "text/html"})
            assert r.status_code == 200, (url, r.status_code)
        html = client.get("/v2/credentials/profiles/read-account").get_data(as_text=True)
        assert "mercury-ro" in html and "ReadOnly-ctx-1" not in html
        _read_account_carry(client, mp)
    finally:
        mp.undo()


def _read_account_carry(client, mp):
    """C3427: a new password waiting on the card, Carry it to the devices…'s preview (one
    device already holding it), its run done and stopped, the job states while running and
    unknown, and Drop refused then done. Each device's plan and rotation are faked at their
    seams (the walk has no device); the store and the routes are real."""
    from modules import credentials
    from modules.nsot import capture_job
    from modules.nsot import credential_rotation as cr
    from modules.nsot import read_account as RA
    from modules.nsot import read_account_replace as RR
    from modules.nsot import rotate_op

    base = "/v2/credentials/profiles/read-account"
    rows = [{"network": "Lab", "device": d, "profile": "default", "holds": True}
            for d in ("r2", "r5", "r6")]
    mp.setattr(RA, "held", lambda: {"value": {"devices": rows}, "at": "2026-12-20T20:00:00Z",
                                    "why": ""})
    # C3535: Replace decides on the coverage read now (`read_account.coverage_now`).
    mp.setattr(RA, "read_coverage", lambda previous=None: {"devices": rows})
    mp.setattr(cr, "plan", lambda network, device, account="": {
        "ok": True, "fingerprint": f"fp-{device}",
        "new_program": [f"username {account} privilege 1 algorithm-type scrypt secret <redacted>"]})
    mp.setattr(RR, "_ref_of", lambda network, device, username: "read-account:profile:default")
    fail = {"on": ""}
    mp.setattr(rotate_op, "run", lambda network, device, **kw: {
        "state": cr.REVERTED if device == fail["on"] else cr.ROTATED_PERSISTED,
        "reason": "the fresh login was refused" if device == fail["on"] else ""})
    r = client.post(base, data={"name": "default", "username": "mercury-ro",
                                "password": "ReadOnly-ctx-2"})
    assert r.status_code == 200 and "data-cr-pending-saved" in r.get_data(as_text=True)
    credentials.note_read_pending_taken("default", "Lab", "r2")
    html = client.get(base).get_data(as_text=True)
    assert "new password waiting" in html and "ReadOnly-ctx-2" not in html
    r = client.post(f"{base}/drop", data={"name": "default"})
    assert r.status_code == 400 and "data-cr-drop-refused" in r.get_data(as_text=True)

    def ended(path, data):
        got = client.post(base + path, data=data).get_data(as_text=True)
        job = got.split('data-ra-job="', 1)[1].split('"', 1)[0]
        assert capture_job.wait(job, 10)
        return job, client.get(f"{base}/carry/{'preview/' if path.endswith('preview') else ''}"
                               f"{job}")

    job, r = ended("/carry/preview", {"name": "default"})
    html = r.get_data(as_text=True)
    assert "data-ra-carry-already" in html and "Carry it to 2 devices" in html, html[:300]
    assert client.get(f"{base}/job/{job}").status_code == 200
    fp = html.split('name="hash" value="', 1)[1].split('"', 1)[0]
    _job, r = ended("/carry", {"name": "default", "hash": "0" * 16})
    assert r.status_code == 409 and "data-ra-carry-refused" in r.get_data(as_text=True)
    fail["on"] = "r6"
    _job, r = ended("/carry", {"name": "default", "hash": fp})
    assert "data-ra-carry-stopped" in r.get_data(as_text=True)
    fail["on"] = ""
    _job, r = ended("/carry/preview", {"name": "default"})
    fp = r.get_data(as_text=True).split('name="hash" value="', 1)[1].split('"', 1)[0]
    job, r = ended("/carry", {"name": "default", "hash": fp})
    assert "now in use" in r.get_data(as_text=True)
    assert client.get(f"{base}/job/{job}").status_code == 200
    real_get = capture_job.get
    mp.setattr(capture_job, "get", lambda j: {"state": "running", "payload": {
        "profile": "default"}} if j == "running-carry" else real_get(j))
    for path in ("/carry/preview/running-carry", "/carry/running-carry",
                 "/carry/no-such-job", "/carry/preview/no-such-job"):
        assert client.get(base + path).status_code == 200, path
    mp.setattr(capture_job, "get", real_get)
    credentials.set_read_account_pending("default", "ReadOnly-ctx-3", actor="op@example.com",
                                         verified="access")
    r = client.post(f"{base}/drop", data={"name": "default"})
    assert r.status_code == 200 and "data-cr-dropped" in r.get_data(as_text=True)


def _read_account_fleet(client, _lab, _mp):
    """Board R (provisional, operator review pending): Credentials › Profiles' Read-only account
    on the devices, its coverage held with a device in every state, a probe record and a network
    that could not be read; Add's form, its preview (a device taking it, one refused, one
    holding it) and its result; the rollout's form, its preview (a canary, a wave, a
    management-path carrier last, a device sending nothing, one refused), its run paused before
    the carrier and stopped at a failure, and its refusal. The coverage, the preview and THE
    apply are planted for this provider alone, then undone; the jobs are the real ones."""
    import pytest

    import routes.deploy as rd
    from modules.nsot import capture_job
    from modules.nsot import read_account as RA
    from modules.nsot.deploy import DEPLOYED
    from tests.test_read_account_fleet import through_job

    probe = {"network": "Lab", "at": "2026-11-13T19:40:00Z", "actor": "op@example.com",
             "result": "PASS", "why": "every AI read answered", "file": "r3-x.json"}
    states = ("would_change", "no_account", "pending", "not_yet", "device_only", "holds")
    devices = [{"network": "Lab", "device": f"r{n + 3}", "dialect": "cisco_iosxe",
                "platform": "IOS-XE", "profile": "" if s == "no_account" else "default",
                "account": "" if s == "no_account" else "mercury-ro",
                "intent": {"profile": "default", "level": 3} if s in ("pending", "holds")
                else None,
                "holds": {"level": 1 if s == "would_change" else 3}
                if s in ("would_change", "device_only", "holds") else None,
                "probe": probe if s == "holds" else None, "state": s, "why": f"why {s}",
                "golden": s != "not_yet",
                "other_form": [{"old": "privilege exec level 3 x",
                            "new": "privilege exec all level 3 x"}]
                if s == "pending" else []} for n, s in enumerate(states)]
    # Per network keyed by its one id (C1903), the display name in the value.
    value = {"devices": devices,
             "networks": {"lab": {"name": "Lab", "error": ""},
                          "other": {"name": "Other", "error": "RuntimeError: no repo"}},
             "level": 3, "goldens": {},
             # Accounts on the devices (C3861): an account each way one can differ from intent,
             # one on some devices with no password, a device with no saved config.
             "accounts": {"lab": {
                 "r3": {"saved": {"admin": {"level": 15, "password": True},
                                  "spare": {"level": 7, "password": False}},
                        "intent": {"admin": 15, "spare": 7}},
                 "r4": {"saved": {"admin": {"level": 1, "password": True},
                                  "left": {"level": 15, "password": True}},
                        "intent": {"admin": 15, "owed": 1}},
                 "r5": {"saved": None, "intent": {"admin": 15}}}}}
    preview = {"ok": True, "error": "", "level": 3, "ping": False,
               "judged_at": "2026-11-13T20:00:00Z", "hash": "a" * 64,
               "taking": [{"network": "Lab", "device": "r6"}],
               "groups": [{"platform": "IOS-XE", "change": ["users gains mercury-ro"],
                           "lines": [{"line": "privilege exec level 1 show",
                                      "effect": "puts show back"}], "devices": ["r6"]}],
               "refused": [{"network": "Lab", "device": "r3", "why": "its saved config holds it"}],
               "holding": [{"network": "Lab", "device": "r8"}],
               "updating": [{"network": "Lab", "device": "r9",
                             "lines": [{"old": "privilege exec level 3 x",
                                        "new": "privilege exec all level 3 x"}]}],
               "networks": {"lab": {"name": "Lab", "devices": ["r6"]}}}
    # C3583: Update the read-only account's lines, its preview and its result.
    update = {"ok": True, "error": "", "level": 3, "ping": False,
              "judged_at": "2026-11-13T20:00:00Z", "hash": "e" * 64,
              "taking": [{"network": "Lab", "device": "r9"}],
              "groups": [{"platform": "IOS-XE",
                          "changes": [{"old": "privilege exec level 3 x",
                                       "new": "privilege exec all level 3 x"}],
                          "lines": [{"line": "privilege exec all level 3 x",
                                     "effect": "levels 3 to 15 gain x"}], "devices": ["r9"]}],
              "current": [{"network": "Lab", "device": "r8"}],
              "refused": [{"network": "Lab", "device": "r3", "why": "the editor refuses it"}],
              "networks": {"lab": {"name": "Lab", "devices": ["r9"]}}}
    plan = {"ok": True, "error": "", "network": "Lab", "base": "b" * 40, "hash": "c" * 64,
            "canary": "r5", "size": 4, "carries_why": "", "carries": {"r7": ["r3", "r4"]},
            "devices": [{"device": d, "program": ["username mercury-ro privilege 3 x"],
                         "besides": 1 if d == "r6" else 0, "command_hash": f"h-{d}",
                         "probe": {"hash": f"p-{d}", "account": "mercury-ro", "reads": 12,
                                   "refused": 6, "not_measured": ["mac_lookup"]}}
                        for d in ("r5", "r6", "r7")],
            "unchanged": ["r8"], "refused": [{"device": "r3", "reasons": ["not deployable"]}],
            "batches": [["r5"], ["r6"], ["r7"]], "confirm_at": [2]}
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(RA, "held", lambda: {"value": value, "at": "2026-11-13T20:00:00Z", "why": ""})
        mp.setattr(RA, "add_preview", lambda picks, **kw: dict(preview))
        mp.setattr(RA, "update_preview", lambda picks, **kw: dict(update))
        mp.setattr(RA, "update_commit", lambda picks, confirmed, reason, actor: {
            "ok": True, "error": "", "preview": update,
            "commits": [{"network": "Lab", "devices": ["r9"], "commit": "f" * 40, "error": ""}]})
        mp.setattr(RA, "add_commit", lambda picks, confirmed, reason, actor: {
            "ok": False, "error": "Other: not committed", "preview": preview,
            "commits": [{"network": "Lab", "devices": ["r6"], "commit": "d" * 40, "error": ""},
                        {"network": "Other", "devices": ["x"], "commit": "",
                         "error": "not committed"},
                        # C3531: a further network committed, offered its own rollout.
                        {"network": "Branch", "devices": ["y"], "commit": "e" * 40,
                         "error": ""}]})
        mp.setattr(RA, "rollout_plan", lambda network, devices, canary="", size=4, named=(),
                   options=None: dict(
            plan, named=list(named), carries_why="" if named else "no Topology read",
            blocked="" if named else RA.blocked_words("no Topology read"),
            options=RA.fleet_change_options(options), account_only=["r6"] if named else []))
        fail = {"on": ""}
        mp.setattr(rd, "plan_devices", lambda ln, batch, **kw: [
            {"device": d, "capture_hash": f"c-{d}", "command_hash": f"h-{d}"} for d in batch])
        mp.setattr(rd, "apply_batch", lambda ln, conf, hashes, **kw: {"results": [
            {"device": d, "outcome": "failed" if d == fail["on"] else DEPLOYED,
             "verify": {"ok": d != fail["on"], "summary": "a sent line was not read back"},
             "probe": {"result": "FAIL" if d == fail["on"] else "PASS",
                       "why": "every AI read answered", "record": f"{d}.json"}}
            for d in conf]})
        base = "/v2/credentials/profiles/read-account"
        for url in (f"{base}/fleet?open=holds", f"{base}/fleet?q=r9", f"{base}/add?tick=not-yet",
                    f"{base}/rollout?network=Lab", "/v2/credentials/profiles/accounts",
                    "/v2/credentials/profiles/accounts?q=r3",
                    "/v2/credentials/profiles/accounts?q=nobody"):
            r = client.get(url, headers={"Accept": "text/html"})
            assert r.status_code == 200, (url, r.status_code)
        for path, form in (("/add/preview", {"device": ["Lab/r6"], "reason": "why"}),
                           ("/add", {"device": ["Lab/r6"], "reason": "why", "hash": "a" * 64}),
                           ("/add/preview", {"device": ["Lab/r9"], "reason": "why",
                                             "mode": "update"}),
                           ("/add", {"device": ["Lab/r9"], "reason": "why", "hash": "e" * 64,
                                     "mode": "update"}),
                           ("/rollout/plan", {"network": "Lab", "device": ["r5"]}),
                           ("/rollout/plan", {"network": "Lab", "device": ["r5"],
                                              "management": ["r7"]})):
            # Add's and Update's preview and commit are jobs (C3529): each is drawn as its job's
            # route draws it once it ended.
            r = (through_job(client, base + path, form) if path.startswith("/add")
                 else client.post(base + path, data=form))
            assert r.status_code in (200, 202), (path, r.status_code)
            if path == "/rollout/plan":
                job = r.get_data(as_text=True).split("/rollout/plan/", 1)[1].split("?", 1)[0]
                assert capture_job.wait(job, 10)
                named = "&management=r7" if form.get("management") else ""
                html = client.get(f"{base}/rollout/plan/{job}?network=Lab&device=r5{named}") \
                    .get_data(as_text=True)
                assert ("Last, alone" if named else "data-ra-blocked") in html, html[:300]
        for failing in ("", "r6"):
            fail["on"] = failing
            # The pause after the canary chosen: the paused card's Continue, then the rest by
            # itself (done, or stopped at r6 with the rest named and the team told).
            job = RA.rollout_start("Lab", ["r5", "r6", "r7"], "", 4, plan["hash"],
                                   actor="op@example.com", actor_kind="person", named=["r7"],
                                   options={"pause_after_canary": "1"})
            assert capture_job.wait(job, 10)
            html = client.get(f"{base}/rollout/run/{job}?network=Lab").get_data(as_text=True)
            assert "Continue the rollout" in html, html[:300]
            job = RA.rollout_go_on(capture_job.get(job)["payload"], actor="op@example.com",
                                   actor_kind="person")
            assert capture_job.wait(job, 10)
            html = client.get(f"{base}/rollout/run/{job}?network=Lab").get_data(as_text=True)
            assert ("data-ra-wave" if not failing else "data-ra-stopped") in html
            # Reopened from In progress: the page's own address draws the job's card.
            page = client.get(f"/v2/credentials/profiles/read-account/job/{job}")
            assert page.status_code == 200
        # A run under way: its card draws THE stepper (C4232), the wave it is on and each
        # device done so far, from the batch deploy's own record.
        from modules import deploy_job
        real_get = capture_job.get
        mp.setattr(capture_job, "get", lambda job: {"state": "running"}
                   if job == "running-rollout" else real_get(job))
        mp.setitem(deploy_job._progress, "running-rollout", {})
        on_device = deploy_job.track("running-rollout", "Lab", ["r5", "r6"],
                                     waves=[("the canary", ["r5"]), ("wave 2", ["r6"])])
        on_device("start", "r5", None)
        on_device("done", "r5", {"outcome": DEPLOYED})
        deploy_job.track_wave("running-rollout")(1, "running")
        html = client.get(f"{base}/rollout/run/running-rollout?network=Lab") \
            .get_data(as_text=True)
        assert "data-run-stepper" in html and 'data-row="r5"' in html, html[:300]
        assert "waiting its turn: wave 2" in html and "running wave 2" in html, html[:300]
        mp.setattr(capture_job, "get", real_get)
        r = client.post(f"{base}/rollout/go-on", data={"job": "no-such-job"})
        assert r.status_code == 409 and "data-ra-run-refused" in r.get_data(as_text=True)
        # Add's jobs (C3529): one this server has no record of, and one that failed.
        mp.setattr(capture_job, "get", lambda job: {
            "state": "failed", "error": "the intent could not be read", "payload": None,
            "kind": ""} if job == "failed-add" else real_get(job))
        for job, words in (("no-such-job", "No record of that job"),
                           ("failed-add", "the intent could not be read.")):
            for route in ("add/preview", "added"):
                html = client.get(f"{base}/{route}/{job}").get_data(as_text=True)
                assert words in html and "Tick the devices again" in html, (route, html[:300])
        mp.setattr(capture_job, "get", real_get)
        # Board R's R8: the probe's preview, its result in place and its refusal; the probe's
        # plan and its run planted, the job the real one.
        from modules.nsot import read_account_op as RAO
        rec = {"network": "Lab", "device": "r5", "actor": "op@example.com",
               "at": "2026-11-13T19:40:00Z", "account": {"username": "mercury-ro"},
               "reads": [{"op": "version", "command": "show version", "result": "PASS",
                          "why": "answered"}],
               "refused": [{"command": "enable", "result": "PASS", "why": "refused"}],
               "verdict": {"result": "INCOMPLETE", "why": "not every read measured",
                           "proposal": "privilege exec lines"}}
        mp.setattr(RAO, "preview", lambda network, device: {
            "ok": True, "refused": "", "network": network, "device": device,
            "account": {"username": "mercury-ro", "source": "profile:default"},
            "lines": ["PREVIEW: nothing connects", "  show version"], "hash": "e" * 64,
            "now": "inside the backup window"})
        assert "data-ra-probe-now" in client.get(f"{base}/probe?network=Lab&device=r5") \
            .get_data(as_text=True)
        for payload in ({"state": "done", "record": "r5-x.json", "rec": RAO.view(rec)},
                        {"state": "refused", "error": "the program moved"}):
            job = capture_job.start("Lab", "probe", "op@example.com",
                                    lambda _j, p=payload: dict(p),
                                    kind="read-only account probe",
                                    announce_keys=RAO.ANNOUNCE_KEYS, announcer=RAO.ANNOUNCER)
            assert capture_job.wait(job, 10)
            html = client.get(f"{base}/probe/job/{job}?network=Lab&device=r5") \
                .get_data(as_text=True)
            assert ("data-ra-probe-verdict" if payload["state"] == "done"
                    else "data-ra-probe-not-run") in html, html[:300]
    finally:
        mp.undo()


def _no_change_window(client, _lab, _mp):
    """Credentials › Profiles with a no-change window set (C1317; none by default, so the
    walk's lab has none): `change_windows.windows` answers one, as the installation's setting
    would, and the summary names it. Its patch is undone before the next provider."""
    import pytest

    from modules import change_windows

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(change_windows, "windows",
                   lambda: [{"start": "22:00", "end": "23:00", "reason": "a freeze"}])
        r = client.get("/v2/credentials/profiles?list=Lab", headers={"Accept": "text/html"})
        # The window by its span's instants (C3290), which tests/test_no_utc_drawn.py reads
        # drawn by the clock in the viewer's zone.
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "No run starts inside the daily no-change window " in \
            body and "T22:00:00Z" in body and " (a freeze)." in body, r.status_code
    finally:
        mp.undo()


def _rotation_policy_form(client, _lab, _mp):
    """Credentials › Profiles' Rotation policy… form (C2032 (a)): its On select draws a day
    for each of `scheduled_rotation.DAYS`, which the walk reaches only when the form is opened.
    A read: nothing is written."""
    r = client.get("/v2/credentials/profiles/policy?name=default",
                   headers={"Accept": "text/html"})
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and '<option value="6">Sundays</option>' in body, r.status_code


def _lab9_sitting_findings(client, _lab, _mp):
    """Two states the walk's lab does not hold, drawn for the Lab 9 sitting's interface
    findings (2026-11-10). **C2984:** Credentials › Profiles' form with a NetBox inventory
    loaded (the walk's lists are local, so no device is at a NetBox site): "The platform or
    site" offers the site by NetBox's name, its slug and its device count. **C2992:** the
    Retire card of a device NetBox holds while NetBox writes are off: "What Retire does" says
    what the plan does not do in NetBox's record. Both patches are undone before the next
    provider; nothing is written."""
    import pytest

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr("modules.inventory.loaded_rows", lambda name: [
            {"hostname": "of-sw1", "role": "switch", "_role_slug": "openflow-switch",
             "_platform": "arista-eos", "_platform_name": "Arista EOS",
             "_site": "lab", "_site_name": "Lab 9"}])
        form = client.get("/v2/credentials/profiles/form", headers={"Accept": "text/html"})
        assert form.status_code == 200 and "Lab 9 (lab)" in form.get_data(as_text=True)
        mp.setattr("modules.nsot.retire._netbox_facts", lambda l, h: {
            "checked": True, "exists": True, "id": 9, "tags": [], "created_by_nmas": False,
            "writes": False, "device": {"id": 9, "name": h, "local_context_data": {}}})
        card = client.get("/v2/device/r3/retire?reason=returned+to+the+provider",
                          headers={"Accept": "text/html"})
        assert card.status_code == 200 and ("NetBox device 9 is NOT set to Decommissioning"
                                            in card.get_data(as_text=True)), card.status_code
    finally:
        mp.undo()


def _display_names(client, _lab, _mp):
    """Settings › Installation › Access and identity's Display names card (board E2a) in the
    states the walk's own store does not hold: another person's row (set by them, then
    returned to its default by the viewer), the viewer's own name saved and returned, a
    refusal with what was typed kept in its row, and the store unreadable. Each through the
    real store (`modules/display_names.py`) and the card's own route; the store's file is
    removed after, so every later provider draws people by their defaults again."""
    import os as _os

    from modules import config, display_names
    from tests.conftest import TEST_PERSON

    path = _os.path.join(config.DATA_DIR, display_names.FILENAME)
    url, hx = "/v2/settings/installation/display-names", {"HX-Request": "true"}
    other = "walk-other@example.invalid"

    def card():
        return client.get(url, headers=hx).get_data(as_text=True)

    try:
        display_names.set_name(other, "Walker", by=other, actor_verified="access")
        drawn = card()
        assert "another person" in drawn and "set by Walker" in drawn, drawn[:400]
        saved = client.post(url + "/save", data={"name": "Tess"}, headers=hx)
        assert saved.status_code == 200 and "now shown as" in saved.get_data(as_text=True)
        refused = client.post(url + "/save", data={"name": "walker"}, headers=hx)
        assert refused.status_code == 409, refused.status_code
        assert "is already Walker" in refused.get_data(as_text=True)
        back = client.post(url + "/save", data={"use_default": "1"}, headers=hx)
        assert "(the default" in back.get_data(as_text=True)
        display_names.set_name(other, "", by=TEST_PERSON, actor_verified="access", admin=True)
        assert "returned to it by test-person" in card()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{")
        assert "could not be read" in card()
    finally:
        for left in (path, path + ".lock"):
            if _os.path.exists(left):
                _os.remove(left)


def _approval_rights(client, _lab, _mp):
    """Settings › Installation › Access and identity's Approval rights card (C3776) in the
    states the walk's own settings do not hold: a right the viewer and another person hold,
    drawn beside the fixes each person set Automatic, one no longer holding it. Its presses are
    tests/test_approval_rights.py's. Its patches are undone before the next provider."""
    from pytest import MonkeyPatch

    from modules import identity
    from modules.nsot import saved_plans
    from tests.conftest import TEST_PERSON

    real, left = identity._setting, "walk-left@example.invalid"
    rights = {"self_healing": [TEST_PERSON, "walk-other@example.invalid"]}
    mp = MonkeyPatch()
    try:
        mp.setattr(identity, "_setting", lambda key, default=None: (
            rights if key == "access_rights" else real(key, default)))
        mp.setattr(saved_plans, "automatic_by", lambda: {TEST_PERSON: 1, left: 2})
        html = client.get("/v2/settings/installation/approval-rights",
                          headers={"HX-Request": "true"}).get_data(as_text=True)
        assert ">Remove<" in html and "2 by walk-left (stopped)" in html, html[:400]
    finally:
        mp.undo()


def _netbox_lag(client, _lab, _mp):
    """The device page's NetBox tab with NetBox holding less than r3's committed golden
    (C1344): the reader's stored answer as tests/test_netbox_after_intent.py reads it from the
    fleet's r3 and r4 and the captured LLDP (one interface, an IPv4 and an IPv6 address, one
    cable), and NetBox configured with no record of r3. Its patches are undone before the next
    provider."""
    import pytest

    lag = {"state": "behind", "value_at": "2026-10-19T00:00:00Z", "why": "", "lldp_error": "",
           "lag": {"absent": True, "netbox_id": None, "interfaces": ["GigabitEthernet4"],
                   "addresses": ["192.0.2.14/31", "2001:db8:2:e::1/64"],
                   "cables": ["r3 Gi4 to r4 Gi4"]}}
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr("modules.readers.netbox_lag.stored_for", lambda list_name, host: lag)
        # The reader's stored read of r3's record: none in NetBox (C3166), drawn by the real
        # `device_netbox.held_view` with NetBox set up (its settings alone, no request).
        mp.setattr("modules.netbox_client._nb_ready",
                   lambda: (True, "", None, "http://netbox.invalid"))
        mp.setattr("modules.readers.netbox_lag.stored_record", lambda list_name, host: {
            "state": "absent", "value_at": "2026-10-19T00:00:00Z", "error": "", "why": ""})
        r = client.get("/v2/device/r3/netbox?list=Lab", headers={"Accept": "text/html"})
        assert r.status_code == 200 and "NetBox holds less" in r.get_data(as_text=True), \
            r.status_code
    finally:
        mp.undo()


def _netbox_record(client, _lab, _mp):
    """The device page's NetBox tab with NetBox holding r3's record (Active), so Set status…
    (C4422) draws NetBox's statuses, the record's own chosen, and Set management… (C2617) its
    two choices, as on a network read from NetBox (Lab reads its own list here). Its patches
    are undone before the next provider."""
    import pytest

    mp = pytest.MonkeyPatch()
    try:
        from modules import device_netbox
        mp.setattr("modules.readers.netbox_lag.stored_for", lambda list_name, host: None)
        # The reader's stored read of r3's record (C3166), summarised as the reader stores it
        # and drawn by the real `device_netbox.held_view`; its newest read failed, so the
        # last good record is drawn with why.
        mp.setattr("modules.netbox_client._nb_ready",
                   lambda: (True, "", None, "http://netbox.invalid"))
        rec = device_netbox.summary({"id": 7, "name": "r3", "status": {"label": "Active"},
                                     "role": {"name": "router"}, "site": {"name": "lab"},
                                     "tags": []})
        mp.setattr("modules.readers.netbox_lag.stored_record", lambda list_name, host: {
            "state": "held", "record": rec, "counts": {"interfaces": 4, "addresses": 3},
            "value_at": "2026-10-19T00:00:00Z", "why": "",
            "error": "its newest read failed: NetBox answered 503"})
        from modules.netbox_ops import MANAGEMENT
        mp.setattr("modules.netbox_ops.management_choice",
                   lambda list_name, dev: {"choices": MANAGEMENT, "now": "observe"})
        r = client.get("/v2/device/r3/netbox?list=Lab", headers={"Accept": "text/html"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and '<option value="active" selected>Active</option>' in html, \
            r.status_code
        assert '<option value="observe" selected>Observe only</option>' in html
        assert 'id="nb-held"' in html and "This is the last good read" in html
    finally:
        mp.undo()


def _neighbours_held(client, _lab, _mp):
    """The device page's Neighbours tab drawing the adjacencies reader's stored view (C3166
    slice 3): the REAL reader's one run, its store in a folder of its own, over the nine real
    fleet configs parsed as committed intent and Prometheus's real answer captured read-only
    (tests/test_neighbours.py's fixtures, through tests/test_adjacencies_reader.py's source),
    and the RIP reader's real reads of r1, r2, s1 and s2; then r3's tab (OSPF, OSPFv3, BGP),
    the walk's device, drawn. Its patches and store are undone before the next provider."""
    import shutil
    import tempfile
    from types import SimpleNamespace

    import pytest

    from modules import reader_job
    from modules.readers import adjacencies as ADJ
    from tests.test_adjacencies_reader import _source
    from tests.test_neighbours import _capture, _intents
    from tests.test_topology_graph import _rip

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-neighbours-")
    try:
        intents = _intents()
        mp.setattr(reader_job, "store_path",
                   lambda name: os.path.join(folder, f"{name}.json"))
        mp.setattr("modules.neighbours.committed_intents", lambda repo: (intents, ""))
        mp.setattr(ADJ, "lists", lambda: [
            ("Lab", SimpleNamespace(name="Lab", repo_dir="/nowhere"), sorted(intents))])
        mp.setattr("modules.integration_groups.merged",
                   lambda group, fetch, width=2: _source(_capture())())
        mp.setattr(ADJ, "_rip_answer", lambda: ({"Lab": _rip()}, ""))
        doc = reader_job.run_once(ADJ.READER, announce=None)
        assert doc["last_attempt"]["ok"], doc["last_attempt"]
        r = client.get("/v2/device/r3/neighbours?list=Lab", headers={"Accept": "text/html"})
        assert r.status_code == 200 and '<h3 class="nb-proto">OSPF</h3>' in r.get_data(
            as_text=True), r.status_code
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


def _history_remote_held(client, _lab, _mp):
    """History's remote header drawing the remote-publication reader's held answer (C3166): the
    REAL reader's one run over the walk's network with a file nothing in Mercury writes left
    uncommitted, its store in a folder of its own, then the header drawn with each uncommitted
    path and what it means. The file, the patch and the store are undone after."""
    import shutil
    import tempfile

    import pytest

    from modules import reader_job
    from modules.nsot import listref
    from modules.readers import remote_publication as RP

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-remote-")
    ref = listref.resolve("Lab")
    planted = os.path.join(ref.repo_dir, "notes-v2-context.txt")
    try:
        mp.setattr(reader_job, "store_path",
                   lambda name: os.path.join(folder, f"{name}.json"))
        # The reader finds each network under the lists' folder by its slug, as an
        # installation lays them out; the walk's network is placed by the accessor alone.
        assert os.path.basename(ref.data_dir) == ref.slug, (ref.data_dir, ref.slug)
        mp.setattr("modules.config.LISTS_DIR", os.path.dirname(ref.data_dir))
        with open(planted, "w", encoding="utf-8") as fh:
            fh.write("x\n")
        doc = reader_job.run_once(RP.READER, announce=None)
        assert doc["last_attempt"]["ok"], doc["last_attempt"]
        r = client.get("/v2/history/remote?list=Lab", headers={"Accept": "text/html"})
        assert r.status_code == 200 and "notes-v2-context.txt" in r.get_data(as_text=True), \
            r.status_code
    finally:
        mp.undo()
        if os.path.exists(planted):
            os.remove(planted)
        shutil.rmtree(folder, ignore_errors=True)


def _coverage_held(client, _lab, _mp):
    """Monitoring › Coverage drawing the coverage-fleet reader's held grid (C3166): the REAL
    reader's one run over the walk's networks, its store in a folder of its own, then the page
    and its table drawn, and each Decline… and Undo decline… card the table offers opened, as
    the walk opened them when the page computed its grid itself. The store and the patch are
    undone after."""
    import shutil
    import tempfile

    import pytest

    from modules import reader_job
    from modules.readers import coverage_fleet as CF

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-coverage-")
    try:
        mp.setattr(reader_job, "store_path",
                   lambda name: os.path.join(folder, f"{name}.json"))
        doc = reader_job.run_once(CF.READER, announce=None)
        assert doc["last_attempt"]["ok"], doc["last_attempt"]
        page = client.get("/v2/monitoring/coverage", headers={"Accept": "text/html"})
        html = page.get_data(as_text=True)
        assert page.status_code == 200 and 'id="cov-held"' in html, page.status_code
        table = client.get("/v2/monitoring/coverage/table", headers={"Accept": "text/html"})
        assert table.status_code == 200, table.status_code
        cards = sorted({unescape(u) for u in re.findall(
            r'hx-get="(/v2/monitoring/decline[^"]*)"', html)})
        assert cards, "floor: the held grid offers a Decline… card"
        for url in cards:
            assert client.get(url, headers={"Accept": "text/html"}).status_code == 200, url
        # Monitoring › Profile's Recommended configurations count from the same held grid
        # (C4554); the walk's network has no profile, so only that table is drawn here.
        for url in ("/v2/monitoring/profile", "/v2/monitoring/profile/rows"):
            got = client.get(url, headers={"Accept": "text/html"})
            assert got.status_code == 200 and "data-recommended=" in got.get_data(
                as_text=True), url
        # A device's Monitored by card draws its own row of it (C3166).
        from modules import monitoring_coverage
        from modules.nsot import listref
        hosts = [d["host"] for d in monitoring_coverage.held(listref.active().name)["devices"]]
        assert hosts, "floor: the held grid has a device"
        got = client.get(f"/v2/device/{hosts[0]}/monitored-by", headers={"Accept": "text/html"})
        assert got.status_code == 200 and 'id="mb-held"' in got.get_data(as_text=True), hosts[0]
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


def _metric_names(client, _lab, _mp):
    """A metrics question's two parts (C3166), each asked once its page has drawn: the
    interface choices, Grafana standing in with a real capture (`throughput.json`, whose
    series carry `ifName`), so the select lists the names; and Ask your own's LogQL answer.
    The patch undone after."""
    import json

    import pytest

    from modules import device_page
    from modules.nsot import listref

    with open(os.path.join(ROOT, "tests", "fixtures", "grafana", "dsquery", "throughput.json"),
              encoding="utf-8") as fh:
        answer = json.load(fh)["answer"]

    class _Grafana:
        def query(self, body, timeout=20.0):
            return {"ok": True, "body": answer}

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(device_page, "_cached", lambda name, list_name=None: (
            {"datasources": [{"uid": "prom", "type": "prometheus", "name": "Prometheus",
                              "isDefault": True}]}, "2026-10-11T09:00:00Z", ""))
        mp.setattr(device_page, "grafana_client", lambda list_name: _Grafana())
        got = client.get(f"/v2/history/query/metric/errors/names?list={listref.active().name}"
                         "&d=r3", headers={"Accept": "text/html"})
        assert got.status_code == 200 and '<option value="Gi4"' in got.get_data(as_text=True)
        # Ask your own's LogQL answer, the part its slot asks for, Loki answering with a real
        # capture of lines (`lines_r4.json`), so its table is drawn.
        from modules.integrations import loki as L
        with open(os.path.join(ROOT, "tests", "fixtures", "loki", "lines_r4.json"),
                  encoding="utf-8") as fh:
            lines = json.load(fh)["answer"]

        class _Resp:
            def json(self):
                return lines

        mp.setattr(L.LokiIntegration, "is_configured", lambda self: True)
        mp.setattr(L.LokiIntegration, "_get",
                   lambda self, path, **p: {"ok": True, "response": _Resp()})
        got = client.get("/v2/history/query/metric/ask/logql", query_string={
            "list": listref.active().name, "lang": "logql", "q": '{host="r4"} |= "LINK"',
            "range": "7d"}, headers={"Accept": "text/html"})
        assert got.status_code == 200 and 'class="table lg-lines"' in got.get_data(as_text=True)
    finally:
        mp.undo()


#: Two real commits asking for the same checked host step, `[updater]`, newest first, each
#: trailer cut to its first sentence: what the panel's checked-done row draws (C2246).
UPDATER_STEPS = (
    ("149c8f89761a9f93edd938f2f8d87c4100daf0a4",
     "C1669: a rollback in minutes\n\nHost-Step-After: [updater] re-install the updater's copy "
     "of scripts/nmas-deploy (docs/UPDATE.md, \"Re-install\"); the updater check reads done "
     "once it matches.\n"),
    ("63c0b436f99c2e85d16ebfcea5c84abb2cf8d62c",
     "The updater\n\nHost-Step-After: [updater] re-install the updater's copies of "
     "deploy/update/nmas-update and scripts/nmas-deploy (docs/UPDATE.md, \"Re-install\"); the "
     "updater check reads done once they match.\n"),
)


def _update_return(client, _lab, _mp):
    """Update's return to the release before (C2523) in the states this checkout's own record
    does not hold: the card naming the release that ran before, its preview with a commit, a
    host step and an updater file of the releases left, and the request followed. From
    `update_return.plan` over a stand-in git, its patches undone before the next provider."""
    from pytest import MonkeyPatch

    from modules import update_return
    from modules.readers import app_pushed

    old, new = "a" * 40, "b" * 40
    back = {"sha": old, "running": new, "at": "2026-12-01T10:00:00Z"}

    def git(_root, *args):
        if args[0] == "log" and "%B" in args[1]:
            return 0, f"{new}\x1fthe release left\n\nHost-Step-After: install foo on the host\x1e", ""
        if args[0] == "log":
            return 0, f"{new}\x1fthe release left\x1fwalk\x1f2026-12-01T10:00:00Z", ""
        return 0, {"diff": "deploy/update/nmas-update", "show": "SCHEMA_VERSION = 1"}.get(
            args[0], ""), ""

    real = update_return.plan
    mp = MonkeyPatch()
    try:
        mp.setattr(app_pushed, "_git", git)
        mp.setattr(update_return, "previous", lambda running, *a: back)
        mp.setattr(update_return, "plan", lambda **kw: real(running=new, back=back, **kw))
        html = client.get("/v2/update").get_data(as_text=True)
        assert "Return to aaaaaaaaaa…" in html
        html = client.get("/update/return", headers={"HX-Request": "true"}).get_data(as_text=True)
        assert "Fits: install foo on the host" in html and "the release left" in html, html[:400]
    finally:
        mp.undo()


def _update_owed(client, _lab, _mp):
    """Update with a host step the running release still owes (C795) and one the tool's own
    check reads done, asked for by two commits (C442's superseded row): `host_steps.owed` read
    from real commits' trailers, 99664f27's not-checkable `Host-Step-After` and two
    `[updater]` steps (UPDATER_STEPS), never from the checkout's history. The walk drew each
    only while the checkout's last 200 commits held one: 3db04b01 moved 99664f27 to 201 back
    (CI #994), and ebbf71ca moved 149c8f89, the last `[updater]` step, to 201 back
    (2026-11-01, C2246). And two of 8c059523's local CI runner steps (each trailer cut to its
    first clause), one said done and one declined with the operator's reason of 2026-11-11, so
    "Host steps said done" and "Host steps declined" are drawn. Its patches, and the done
    record's temporary folder, are undone before the next provider."""
    import tempfile

    import pytest

    from modules import host_steps
    from routes import health

    sha = "99664f2792d7e8eb872f8c2728364b3896f6a07c"
    body = ("C794: the host step turning Loki's own detected_level off\n\nHost-Step-After: on "
            "the NMAS host: bash scripts/host-steps/c794-loki-detected-level-off.sh (Loki's own "
            "detected_level off; severity the one level)\n")
    ci_sha = "8c05952345c88717c6ae213aa6c2dc2c23bf58fa"
    done_step = "remove what the scheduled runs left: sudo rm -r /var/lib/nmas-local-ci/scheduled"
    declined_step = "reinstall the root-owned runner from the host's checkout at this commit"
    ci_body = (f"Local CI after its first host run\n\nHost-Step-After: {declined_step}\n"
               f"Host-Step-After: {done_step}\n")
    log_text = ("".join(f"{s}\x1f{b}\x1e" for s, b in UPDATER_STEPS) + f"{sha}\x1f{body}\x1e"
                + f"{ci_sha}\x1f{ci_body}\x1e")
    real = host_steps.owed
    mp = pytest.MonkeyPatch()
    with tempfile.TemporaryDirectory() as folder:
        try:
            mp.setattr(health, "_COMMIT", sha)
            mp.setattr(host_steps, "DONE", os.path.join(folder, "host_steps_done.jsonl"))
            mp.setattr(host_steps, "owed", lambda running, **kw: real(running, log_text=log_text))
            mp.setitem(host_steps.CHECKS, "updater",
                       lambda root: {"state": "done", "detail": "the updater's copies match"})
            assert host_steps.record_done(ci_sha, done_step, "test-person@example.invalid")["ok"]
            assert host_steps.record_decline(ci_sha, declined_step, "test-person@example.invalid",
                                             "CI stays on GitHub-hosted runners", "access")["ok"]
            for path in ("/v2/update", "/v2/update/panel"):
                r = client.get(path, headers={"Accept": "text/html"})
                text = r.get_data(as_text=True)
                assert r.status_code == 200 and 'id="update-owed-steps"' in text, (
                    path, r.status_code)
                assert "the updater&#39;s copies match" in text or "the updater's copies match" \
                    in text, f"{path}: the checked-done step was not drawn"
                assert 'id="update-said-done"' in text and 'id="update-declined"' in text, path
        finally:
            mp.undo()


def _lease_release(client, _lab, _mp):
    """DHCP › Leases' Release lease… (C1403): the card from a real preview, on Kea's captured
    leases (tests/fixtures/kea) behind the page, as tests/test_dhcp_leases.py reads them, on
    Lab owning its Kea (the walk's Lab inherits Default's, and changes nothing, C1181). The
    walk's DHCP reader has never read, so no followed GET draws a lease row to release. Its
    patches are undone before the next provider."""
    import pytest

    from modules import reader_job
    from tests.test_dhcp_leases import RIG, LeaseKea
    from tests.test_dhcp_v2 import _value

    # The DHCP reader's value as test_dhcp_v2 builds it from the same captures: the page draws
    # its Leases tab only over a stored read.
    doc = {"last_attempt": {"at": "2026-10-11T01:38:20Z", "ok": True, "error": ""},
           "last_good": {"value": _value(), "value_at": "2026-10-11T01:38:20Z"}}
    real = reader_job.read_cached_for
    mp = pytest.MonkeyPatch()
    try:
        kea = LeaseKea({})
        mp.setattr("modules.integrations.kea.KeaIntegration", lambda **kw: kea)
        mp.setattr("modules.reader_job.read_cached_for",
                   lambda name, list_name: ({"state": "ok", "doc": doc, "why": ""}
                                            if name == "dhcp" else real(name, list_name)))
        # Lab setting its own Kea, as test_dhcp_v2's `web` gives it (C1181: the owner's page).
        mp.setattr("modules.list_settings.kea_owner", lambda page: (page, "set here"))
        r = client.get("/v2/dhcp/lease?list=Lab&family=IPv4&address=" + RIG["address"],
                       headers={"Accept": "text/html", "HX-Request": "true"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "Release 10.10.10.102" in html, \
            (r.status_code, re.findall(r'class="dh-refuse"[^>]*><p>([^<]*)', html),)
        assert kea.dels == [], "a preview released a lease"
    finally:
        mp.undo()


def _ip_sla_retunes(client, _lab, _mp):
    """C1491: the IP SLA page with a policy, so r3's probe (r2's real `ip sla 1`, every 10 s)
    is drawn off its 60 s in the page's frequency section. The profile is put back as it was
    before the next provider."""
    import copy

    from modules.nsot import listref
    from modules.nsot import profile as P

    repo = listref.resolve("Lab").repo_dir
    before = P.read_committed(repo)
    doc = copy.deepcopy(before) if before else {"version": P.VERSION, "sections": {}}
    doc.setdefault("sections", {})["ip_sla"] = {"policy": "upstream", "frequency": 60}
    assert P.commit_profile("Lab", doc, "v2-context", "IP SLA policy for the walk")["ok"]
    try:
        r = client.get("/v2/monitoring/ip-sla?list=Lab")
        assert r.status_code == 200, r.status_code
        assert 'id="ipsla-retunes"' in r.get_data(as_text=True), \
            "floor: r3's 10 s probe is proposed back to the policy's 60 s"
    finally:
        back = before if before else {"version": P.VERSION, "sections": {}}
        assert P.commit_profile("Lab", back, "v2-context", "the profile put back")["ok"]


def _ip_sla_unsent(client, _lab, _mp):
    """C1499: the IP SLA page with a probe committed in intent that its device does not run
    (r3's, at 60 s in intent while its golden runs it every 10 s), so the page's "Committed,
    not yet on the device" section draws its row and Retry. Planted at `ip_sla_policy.unsent`
    for this one GET, through the real route and receipts read, and put back before the next
    provider."""
    import pytest

    from modules.nsot import ip_sla_policy as P

    row = {"on": "r3", "id": "1", "target": "192.0.2.13", "want": 60,
           "has": {"target": "192.0.2.13", "frequency": 10}, "elsewhere": False}
    with pytest.MonkeyPatch.context() as m:
        m.setattr(P, "unsent", lambda intents, goldens: [row])
        r = client.get("/v2/monitoring/ip-sla?list=Lab")
        assert r.status_code == 200, r.status_code
        assert 'id="ipsla-retry-r3"' in r.get_data(as_text=True), \
            "floor: the committed probe r3 does not run is listed with its Retry"


def _console_netbox(mp):
    """A NetBox holding a Planned device `edge1` cabled to a console server's port (and a
    second port with no record), the shared fake's measured console shapes; `_nb_ready` answers
    with it. ``(fake, device, server_port, spare_port)``."""
    from tests.fake_netbox import FakeNetBox

    fake = FakeNetBox()
    dev = fake.seed("dcim/devices", {"name": "edge1", "status": "planned"})
    cs = fake.seed("dcim/devices", {"name": "cons-1", "status": "active"})
    port = fake.seed("dcim/console-ports", {"device": dev["id"], "name": "con 0"})
    sport = fake.seed("dcim/console-server-ports", {"device": cs["id"], "name": "port 5"})
    spare = fake.seed("dcim/console-server-ports", {"device": cs["id"], "name": "port 6"})
    fake.seed("dcim/cables", {
        "a_terminations": [{"object_type": "dcim.consoleport", "object_id": port["id"]}],
        "b_terminations": [{"object_type": "dcim.consoleserverport",
                            "object_id": sport["id"]}], "status": "connected", "label": ""})
    mp.setattr("modules.netbox_client._nb_ready", lambda: (True, "", fake, "http://nb.invalid"))
    return fake, dev, sport, spare


def _console_ztp(client, lab, _mp):
    """Out-of-band ZTP's card (O6b) and Add device's offer (O7), through the real routes and
    the real survey and kick-start, on a fake console server answering with s5's captured
    console text (tests/test_console_ztp.py's), at its short timings: the offer on a review,
    the survey's preview and its refusal, its run's result, the kick-start's form, preview and
    result, and a run no job explains. Its patches are undone before the next provider."""
    import pytest

    from modules.nsot import capture_job, console_servers
    from modules.nsot import console_ztp as Z
    from modules.nsot import console_survey as V
    from modules.nsot import console_profiles as P
    from tests.console_fakes import Console, RawServer
    from tests.test_console_session import PNP
    from tests.test_console_ztp import FAST, ONBOARDING, PLANNED, blank_answers, kick_answers

    mp = pytest.MonkeyPatch()
    consoles = []
    server = RawServer(lambda: Console(*consoles.pop(0)))
    try:
        _fake, dev, sport, _spare = _console_netbox(mp)
        mp.setattr(Z, "DEFAULT_TIMINGS", FAST)
        # C1592: the switch's kick-start types its out-of-band onboarding's static address.
        mp.setattr(Z, "_onboarding", lambda *a, **k: dict(ONBOARDING))
        # The lab points `get_list_data_dir` (where a run's record is written) at its folder
        # and leaves `list_data_path` (where it is read) on the store; one folder here, as on
        # an installation, where the two are the same path.
        from modules import config
        mp.setattr("modules.config.list_data_path", config.get_list_data_dir)
        assert console_servers.set_port(sport["id"], {"driver": "raw_tcp", "host": server.host,
                                                      "tcp_port": server.port},
                                        actor="v2-context")["ok"]
        # Add device's review asks for the offer as it draws: a device NetBox holds as Planned
        # with its console path, and one it holds no Planned record of. The offer is drawn from
        # what the Planned devices' reader holds (C3166): its read of this NetBox, held.
        from modules.readers import netbox_planned
        planned = netbox_planned.read()
        assert planned["configured"] and planned["devices"], planned
        mp.setattr(netbox_planned, "held", lambda: {"state": "ok", "at": "2026-12-21T06:00:00Z",
                                                    "why": "", "devices": planned["devices"]})
        r = client.get(f"/v2/onboard/console/offer?list_name=Lab&netbox_id={dev['id']}"
                       "&hostname=edge1&platform=cisco_ios&role=switch")
        assert "Kick-start through the console…" in r.get_data(as_text=True), r.status_code
        r = client.get("/v2/onboard/console/offer?list_name=Lab&hostname=edge1")
        assert 'data-console-absent="no_record"' in r.get_data(as_text=True), r.status_code
        base = f"/v2/onboard/console/{dev['id']}"
        form = {"list_name": "Lab", "step": "survey", "hostname": "edge1", "add": "1",
                "profile": "cisco_ios_switch"}
        assert client.get(f"{base}?list_name=Lab&step=survey&profile=cisco_ios_switch"
                          "&hostname=edge1&add=1").status_code == 200
        refused = client.post(f"{base}/survey/preview", data=dict(form, profile="nope"))
        assert refused.status_code == 409, refused.status_code
        pv = client.post(f"{base}/survey/preview", data=form)
        digest = re.search(r'name="hash" value="([0-9a-f]{64})"', pv.get_data(as_text=True))
        assert digest, pv.status_code
        consoles.append((PNP, blank_answers()))
        run = client.post(f"{base}/survey", data=dict(form, hash=digest.group(1)))
        html = run.get_data(as_text=True)
        run_id = re.search(r"run=([0-9]{8}T[0-9]{12}Z-[0-9a-f]{32})", html).group(1)
        job = re.search(r"job=([0-9a-f]{32})", html).group(1)
        assert capture_job.wait(job, 30)
        done = client.get(f"{base}?list_name=Lab&step=survey&run={run_id}&job={job}"
                          "&hostname=edge1&add=1")
        assert "factory-blank" in done.get_data(as_text=True), done.status_code
        # The kick-start, the device taken as in the network (Create's part is onboarding's).
        mp.setattr("routes.console_ztp_v2._onboarded", lambda l, h: "")
        kick = {"list_name": "Lab", "step": "kickstart", "hostname": "edge1",
                "param_interface": "GigabitEthernet0/1", "param_vlan": "10"}
        assert client.get(f"{base}?list_name=Lab&step=kickstart").status_code == 200
        pv = client.post(f"{base}/kickstart/preview", data=kick)
        digest = re.search(r'name="hash" value="([0-9a-f]{64})"', pv.get_data(as_text=True))
        assert digest, pv.status_code
        lines = V.render_kickstart(P.load("cisco_ios_switch"),
                                   {"hostname": "edge1", "interface": "GigabitEthernet0/1",
                                    "vlan": "10", **PLANNED})
        consoles.append((b"", kick_answers(lines)))
        run = client.post(f"{base}/kickstart", data=dict(kick, hash=digest.group(1)))
        html = run.get_data(as_text=True)
        run_id = re.search(r"run=([0-9]{8}T[0-9]{12}Z-[0-9a-f]{32})", html).group(1)
        job = re.search(r"job=([0-9a-f]{32})", html).group(1)
        assert capture_job.wait(job, 30)
        done = client.get(f"{base}?list_name=Lab&step=kickstart&run={run_id}&job={job}")
        assert "typed, verified" in done.get_data(as_text=True), done.status_code
        lost = client.get(f"{base}?list_name=Lab&run=20261022T000000000000Z-{'a' * 32}")
        assert lost.status_code == 200
    finally:
        mp.undo()
        server.close()


def _day_cap_confirm(client, _lab, _mp):
    """Settings › Installation, the AI card's two confirmations (the operator, 2026-10-27): a
    large increase of the day cap, and No cap with its words typed wrong. Neither writes, so
    nothing is undone."""
    from html import unescape

    from modules.ai import gateway

    before = gateway.day_cap()
    card = client.get("/v2/settings/installation/card/ai").get_data(as_text=True)
    loaded = unescape(re.search(r'name="loaded" value=\'([^\']*)\'', card).group(1))
    base = {"ai_cap_usd_per_day": str(float(before) * 100), "ai_cap_day_boundary": "UTC",
            "loaded": loaded}
    for data, code, words in ((base, 200, "A large increase"),
                              (dict(base, no_cap="on", no_cap_typed="yes"), 409,
                               "typed to confirm")):
        r = client.post("/v2/settings/installation/card/ai/save", data=data,
                        headers={"HX-Request": "true", "Accept": "text/html"})
        assert r.status_code == code and words in r.get_data(as_text=True), r.status_code
    assert gateway.day_cap() == before, "a confirmation writes nothing"


def _no_cap_set(client, _lab, _mp):
    """C2232: No cap set through the AI card's own confirmation (its words typed and its
    reason), so the card's notice with who, when and why, and Needs attention's uncapped row
    (`attention.ai_spend_source` alone), draw; then the day cap put back through the same Save."""
    from html import unescape

    import pytest

    from modules import attention, settings_schema
    from modules.ai import gateway

    before = gateway.day_cap()

    def save(data):
        card = client.get("/v2/settings/installation/card/ai").get_data(as_text=True)
        loaded = unescape(re.search(r'name="loaded" value=\'([^\']*)\'', card).group(1))
        return client.post("/v2/settings/installation/card/ai/save",
                           data=dict(data, ai_cap_day_boundary="UTC", loaded=loaded),
                           headers={"HX-Request": "true", "Accept": "text/html"})

    asked = re.sub(r"\s+", " ", unescape(save({"ai_cap_usd_per_day": "", "no_cap": "on"})
                                          .get_data(as_text=True)))
    form = re.search(r'class="notice notice-warn set-result set-confirm".*?</form>', asked)
    assert form, "No cap's confirmation is not drawn"
    sent = dict(re.findall(r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"',
                           form.group(0)))
    sent["loaded"] = re.search(r'name="loaded" value=\'([^\']*)\'', form.group(0)).group(1)
    r = client.post("/v2/settings/installation/card/ai/save",
                    data=dict(sent, no_cap_typed="no cap",
                              no_cap_reason="the walk's planted no-cap state"),
                    headers={"HX-Request": "true", "Accept": "text/html"})
    try:
        said = unescape(r.get_data(as_text=True))
        assert r.status_code == 200 and "→ no cap" in said, (r.status_code, said[:600])
        # The notice and the row are drawn where hosted AI is allowed, with a key: planted for
        # these reads alone, as the other AI providers plant them; the cap read as stored.
        real_get = settings_schema.get_setting
        allowed = {"ai_hosted": {"by": "operator@example.com", "at": "2026-10-25T05:00:00Z",
                                 "reason": "the walk's planted no-cap state"},
                   "ai_cap_usd_per_day": None}
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(settings_schema, "get_setting",
                       lambda k, d=None: allowed[k] if k in allowed else real_get(k, d))
            mp.setattr(gateway, "_api_key", lambda: "sk-planted-walk-key-0123456789")
            mp.setattr("modules.ai.controls._key_set", lambda: True)
            mp.setattr("modules.secrets_store.is_set", lambda key: key == "anthropic_api_key")
            card = client.get("/v2/settings/installation/card/ai").get_data(as_text=True)
            assert "No cap is set" in unescape(card), "the card's notice is not drawn"
            mp.setattr(attention, "SOURCES", [attention.ai_spend_source])
            html = unescape(client.get("/v2/attention").get_data(as_text=True))
        assert "AI spend uncapped: the installation's day cap is unset" in html, \
            "the uncapped row is not drawn"
    finally:
        r = save({"ai_cap_usd_per_day": str(before)})
        assert r.status_code == 200 and gateway.day_cap() == before, (
            r.status_code, gateway.day_cap(), before)


def _network_made_and_deleted(client, _lab, _mp):
    """C2333: a network made through New network… (its preview, then Create) and deleted
    through its Delete card (its preview, then its name typed), each answer drawn; the walk's
    networks are as they were after it."""
    from html import unescape

    from modules.nsot import listref

    name, before = "Walk Scratch", sorted(listref.names())
    hx = {"HX-Request": "true", "Accept": "text/html"}

    def fingerprint(r):
        return re.search(r'name="fingerprint" value="([0-9a-f]+)"',
                         r.get_data(as_text=True)).group(1)

    pv = client.post("/v2/settings/networks/new/preview", data={"name": name}, headers=hx)
    r = client.post("/v2/settings/networks/new", data={"name": name,
                                                       "fingerprint": fingerprint(pv)}, headers=hx)
    assert r.status_code == 200 and f"Created {name}" in unescape(r.get_data(as_text=True))
    try:
        base = f"/v2/settings/network/{name}/delete"
        pv = client.post(base + "/preview", headers=hx)
        assert pv.status_code == 200, pv.status_code
        r = client.post(base, data={"typed": name, "fingerprint": fingerprint(pv)}, headers=hx)
        assert r.status_code == 200 and f"{name} is deleted" in unescape(
            r.get_data(as_text=True)), r.status_code
    finally:
        assert sorted(listref.names()) == before, (listref.names(), before)


def _settings_last_changed(client, _lab, _mp):
    """Who last changed a card's settings (C3768, `settings_changed`): a Save's record, written
    by the writer every Save uses, then the card it was of, whose line and each setting's own
    draw from it."""
    from modules import installation_settings as I

    I._record({"kind": "card_save", "card": "ai", "actor": "dana", "actor_verified": "test",
               "fields": ["ai_cap_usd_per_day"], "changes": []})
    r = client.get("/v2/settings/installation/card/ai")
    assert r.status_code == 200 and "Last changed by dana" in r.get_data(as_text=True)


def _credential_list(client, _lab, _mp):
    """Connections › Credentials (C1496): the credential-health reader's stored value holding a
    credential to act on and one within its expiry, each built by the reader's own `_entry`, so
    the groups and their rows draw. Reads only; the reader's store is the walk's own after."""
    import time

    import pytest

    from modules import reader_job
    from modules.readers import credential_health as CH

    now = time.time()
    creds = [CH._entry("proxmox", "Proxmox's API token", kind="expiry", state="danger",  # noqa: SLF001
                       expires_at=now + 3 * 86400, renew_at="Proxmox", put_at="Connections",
                       now=now),
             CH._entry("netbox", "NetBox's API token", kind="expiry", state="ok",  # noqa: SLF001
                       expires_at=now + 200 * 86400, renew_at="NetBox",
                       put_at="Connections", now=now)]
    held = {"state": "ok", "why": "", "doc": {"last_good": {
        "value_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "value": {"credentials": creds, "errors": []}}}}
    real = reader_job.read_cached
    with pytest.MonkeyPatch.context() as on:
        on.setattr(reader_job, "read_cached",
                   lambda name: held if name == "credential-health" else real(name))
        r = client.get("/v2/settings/installation/credentials")
    assert r.status_code == 200 and 'data-key="cred-proxmox"' in r.get_data(as_text=True)


def _settings_switch_refused(client, _lab, _mp):
    """A group's switch to what it already is (C1860): a check fails, so the card offers no
    confirm and says why ("Not available: …"), and draws no lone reason box. Reads only."""
    r = client.get("/v2/settings/network/Lab/group/grafana/switch?to=inherit")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Not available:" in html and "op-confirm" not in html, html


def _settings_find(client, _lab, _mp):
    """Find a setting (Stage 5 step 2, `settings_index.find`): a search matching settings on two
    tabs of a network's Settings, and one matching a setting no screen sets, so the count by
    where, each match and the no-screen row's why draw. Reads only."""
    for q in ("retention", "no+change+windows"):
        r = client.get(f"/v2/settings/find?q={q}&at=Lab")
        assert r.status_code == 200 and "matches" in r.get_data(as_text=True), (q, r.status_code)


def _settings_ai(client, _lab, _mp):
    """Settings › Installation › AI (board AI3, C1843): a planted background feature with a
    measured frequency turned on for Lab through Turn on…'s form, its caps changed (refused
    over the installation's day cap, then saved), another network's switch stopped by its day
    cap (a planted refusal row) drawn under the list, and both turned off; the settings it
    changed put back. The lab reads settings from a dict (tests/test_device_v2.lab_setup), so
    the two keys this writes are read from the settings file it writes to."""
    import json as _json
    import time as _time
    from html import unescape

    import pytest

    from modules import config
    from modules import settings_schema as S
    from modules.ai import background as B
    from modules.ai import calls
    from modules.settings_schema import write_settings

    mp = pytest.MonkeyPatch()
    lab_reads = S.get_setting

    def reads(key, default=None):
        if key not in ("ai_hosted", "ai_background"):
            return lab_reads(key, default)
        try:
            with open(config.USER_SETTINGS_FILE, encoding="utf-8") as fh:
                return _json.load(fh).get(key, default)
        except (OSError, ValueError):
            return default
    mp.setattr(S, "get_setting", reads)
    before = {k: reads(k, {}) for k in ("ai_hosted", "ai_background")}
    try:
        mp.setitem(B.FEATURES, "fake_loop", {
            "task": "connection_check", "words": "The planted loop", "findings": ("detection",),
            "trigger_words": "a detection rule fires", "calls_per_finding": 1,
            "frequency": lambda network: {"per_day": 2.0, "basis": "2 a day, planted"}})
        at = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())
        assert write_settings({"ai_hosted": {"by": "v2-context", "at": at,
                                             "reason": "the walk's background feature"},
                               "ai_background": {"elsewhere": {"fake_loop": {
                                   "on": True, "by": "v2-context", "at": at,
                                   "day_cap_usd": 0.0001, "month_cap_usd": 1.0}}}})["ok"]
        assert calls.record({"id": calls.new_id(), "feature": "connection_check",
                             "actor": "job:walk", "model": "m", "verdict": "feature_cap",
                             "cap_kind": "day", "cost_usd": 0.0,
                             "trigger": {"kind": "background", "feature": "fake_loop",
                                         "job": "walk", "network": "elsewhere",
                                         "finding": {"kind": "detection", "id": "d"}}}
                            )["recorded"]
        base = "/v2/settings/installation/ai/background/Lab/fake_loop"
        hx = {"HX-Request": "true", "Accept": "text/html"}
        form = unescape(client.get(f"{base}/on", headers=hx).get_data(as_text=True))
        shown = re.search(r'name="shown" value="([0-9a-f]{64})"', form).group(1)
        r = client.post(f"{base}/on", headers=hx, data={"shown": shown, "day_cap_usd": "0.50",
                                                        "month_cap_usd": "5", "accept": "on"})
        assert r.status_code == 200 and 'data-result="on"' in r.get_data(as_text=True)
        html = client.get("/v2/settings/installation?tab=ai&network=Lab").get_data(as_text=True)
        assert "was stopped by its day cap" in html, "another network's stopped feature"
        assert client.get(f"{base}/caps", headers=hx).status_code == 200
        assert client.post(f"{base}/caps", headers=hx, data={"day_cap_usd": "999",
                                                             "month_cap_usd": "5"}
                           ).status_code == 409
        assert client.post(f"{base}/caps", headers=hx, data={"day_cap_usd": "0.25",
                                                             "month_cap_usd": "5"}
                           ).status_code == 200
        assert client.post(f"{base}/off", headers=hx).status_code == 200
    finally:
        assert write_settings(before)["ok"]
        mp.undo()


def _settings_ai_catch_up(client, _lab, _mp):
    """Turn on… for automatic AI troubleshooting (C3732): its list of open incidents drawn with
    two, one not listed said, and turned on with one ticked; the answer drawn with one started,
    one stopped by a cap, one off and one skipped. R1's reader and the catch-up's starter are
    stood in by planted answers in their own shapes (`auto.catch_up`, `heal_notice.
    start_catch_up`): the walk's lab holds no failed fix, and tests/test_fixit_catch_up.py
    reaches each state through the real ones. The settings it changed put back."""
    import json as _json
    import time as _time
    from html import unescape

    import pytest

    from modules import config, heal_notice
    from modules import settings_schema as S
    from modules.fixit import auto as A
    from modules.fixit import incident as F
    from modules.settings_schema import write_settings

    mp = pytest.MonkeyPatch()
    lab_reads = S.get_setting

    def reads(key, default=None):
        if key not in ("ai_hosted", "ai_background"):
            return lab_reads(key, default)
        try:
            with open(config.USER_SETTINGS_FILE, encoding="utf-8") as fh:
                return _json.load(fh).get(key, default)
        except (OSError, ValueError):
            return default
    mp.setattr(S, "get_setting", reads)
    before = {k: reads(k, {}) for k in ("ai_hosted", "ai_background")}
    at = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())
    ids = ("hi-00000000c3a1", "hi-00000000c3a2")
    items = [{"id": i, "device": d, "title": f"{d}: a planted problem", "why": why,
              "why_kind": kind, "failure": {"key": f"decision:{i}", "at": at},
              "incident": F.Incident("Lab", i, "nb:1", d, _time.time(), ()), "found": {}}
             for i, d, kind, why in ((ids[0], "edge1", "held", "held by guard 4: a planted "
                                      "hold"), (ids[1], "edge2", "failed",
                                                "Mercury's fix was rolled back"))]
    mp.setattr(A, "catch_up", lambda network, now=None, bound_s=None: {
        "state": "ok", "error": "", "items": items, "failed": ["hi-00000000c3a3: planted"]})
    mp.setattr(heal_notice, "start_catch_up", lambda network, ticked, **kw: {
        "started": [ids[0]], "capped": [ids[1]], "off": ["hi-00000000c3a4"],
        "skipped": [{"id": "hi-00000000c3a5", "why": "a planted skip"}], "failed": []})
    try:
        assert write_settings({"ai_hosted": {"by": "v2-context", "at": at,
                                             "reason": "the walk's catch-up"}})["ok"]
        base = "/v2/settings/installation/ai/background/Lab/fixit_auto"
        hx = {"HX-Request": "true", "Accept": "text/html"}
        # Gate 2 (C3769): the read-only list for audit, then the card's limits acknowledged and
        # its Automatic pressed (the strip's switch is the same route), then Manual again.
        form = unescape(client.get(f"{base}/on", headers=hx).get_data(as_text=True))
        assert "Starts on these 2 open incidents" in form and 'data-audit="read-only"' in form
        page = unescape(client.get("/v2/settings/installation?tab=ai&network=Lab")
                        .get_data(as_text=True))
        est = re.search(r'name="estimate_digest" value="([0-9a-f]{64})"', page).group(1)
        line = re.search(r'name="line_digest" value="([0-9a-f]*)"', page).group(1)
        ts = "/v2/settings/installation/ai/troubleshoot/Lab"
        r = client.post(f"{ts}/limits", headers=hx, data={
            "estimate_digest": est, "incident_cap_usd": "1.00", "day_cap_usd": "0.50",
            "month_cap_usd": "5", "accept": "on"})
        assert r.status_code == 200 and 'data-result="ts-set"' in r.get_data(as_text=True)
        r = client.post(f"{ts}/level", headers=hx, data={"level": "automatic",
                                                         "line_digest": line})
        assert r.status_code == 200 and "started on 1 open incident now" in unescape(
            r.get_data(as_text=True))
        assert client.post(f"{ts}/level", headers=hx,
                           data={"level": "manual", "line_digest": ""}).status_code == 200
    finally:
        assert write_settings(before)["ok"]
        mp.undo()


def _ai_feedback(client, _lab, _mp):
    """Was this right? and the review of answers said wrong (PHASE8_PLAN 16.11 item 1, board
    FB): a planted call with its subject, another person's Yes on it, the walk's person's No
    through the control, the review card, the No's row opened (its call, the others on it, the
    draft), Accept refused on a moved draft and then accepted, and the accepted row and the
    drafts' download; in a folder of the walk's own."""
    import json
    import tempfile

    import pytest

    from modules.ai import calls, feedback

    folder = tempfile.mkdtemp(prefix="v2ctx-feedback-")
    mp = pytest.MonkeyPatch()
    mp.setattr(calls, "_path", lambda: os.path.join(folder, "ai_calls.jsonl"))
    try:
        cid = "ai-00000000000000fb"
        assert calls.record({"id": cid, "feature": "explain", "actor": "asker@example.com",
                             "model": "claude-sonnet-5-5", "prompt": "explain.v8",
                             "subject": {"pack": "ep-walk", "alert": "walk"},
                             "request": {"messages": [{"role": "user", "content": "pack"}]},
                             "response": '{"outcome": "answer", "rationale": "walk"}',
                             "verdict": "ok", "cost_usd": 0.04})["recorded"]
        with open(feedback._path(), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"kind": "verdict", "id": "fb-other", "call_id": cid,
                                 "task": "explain", "verdict": "yes", "why": "", "words": "",
                                 "actor": "other@example.com", "at": "2026-10-28T10:00:00Z",
                                 "subject": {"pack": "ep-walk"}}) + "\n")
        hx = {"HX-Request": "true", "Accept": "text/html"}
        r = client.post(f"/v2/ai/feedback/answer/{cid}", headers=hx,
                        data={"verdict": "no", "why": "missed",
                              "words": "it missed the neighbour going down first"})
        assert r.status_code == 200 and "you said wrong" in unescape(r.get_data(as_text=True))
        assert client.get("/v2/ai/feedback/review", headers=hx).status_code == 200
        fb_id = next(v["id"] for v in feedback.read()["rows"]
                     if v.get("actor") != "other@example.com")
        page = unescape(client.get(f"/v2/ai/feedback/review/{fb_id}/open",
                                   headers=hx).get_data(as_text=True))
        shown = re.search(r'name="draft" value="([0-9a-f]{64})"', page).group(1)
        assert client.post(f"/v2/ai/feedback/review/{fb_id}", headers=hx,
                           data={"outcome": "accepted", "draft": "0" * 64}).status_code == 409
        assert client.post(f"/v2/ai/feedback/review/{fb_id}", headers=hx,
                           data={"outcome": "accepted", "draft": shown}).status_code == 200
        assert client.get("/v2/ai/feedback/review?status=accepted", headers=hx).status_code == 200
        assert client.get("/v2/ai/feedback/drafts/explain.json").status_code == 200
    finally:
        mp.undo()


def _assistant(client, _lab, mp):
    """The toolbar assistant's answer (card P7, stage 1): a question the manual does not cover,
    which is answered with no call (no passage chosen) and recorded as a gap, its record in the
    walk's own folder. The Assistant is behind its installation setting, off by default
    (a61bb071, the operator, 2026-11-16): on for this walk, as a person turns it on."""
    import html
    from modules import installation_settings
    from modules.ai import assistant
    mp.setattr(installation_settings, "assistant_on", lambda: True)
    gaps = []
    mp.setattr(assistant, "record_gap", lambda *a, **k: gaps.append((a, k)) or {})
    # The chat (2026-11-28): a press answers with its turn at once and its job draws the answer;
    # the press and the turn's read as the panel makes them (tests/assistant_ask.py).
    from tests import assistant_ask
    r = assistant_ask.ask(client, {"question": "What is the capital of France?",
                                   "screen": "Devices"})
    assert r.status_code == 200 and "The manual doesn't cover this." in html.unescape(
        r.get_data(as_text=True)), r.get_data(as_text=True)[:300]
    assert len(gaps) == 1
    # An answer Mercury's check passed, with its citations, and one the passages did not
    # cover, with the nearest they hold: planted, as the model's answers are (no provider).
    link = {"link": "/v2/help/reload#the-run", "page": "Reload a device", "heading": "The run"}
    states = {
        "answered": {"ok": True, "state": "answered", "error": "", "detail": "",
                     "answer": "Open the device page, then Actions › Reload…",
                     "cites": [link], "passages": [link], "call_id": "ai-0123456789abcdef",
                     "gap": False, "typed_masked": ""},
        "not_covered": {"ok": True, "state": "not_covered", "error": "",
                        "detail": assistant.NOT_COVERED, "passages": [link],
                        "call_id": "ai-0123456789abcdef", "gap": True, "typed_masked": ""}}
    # Stage 2 (docs/design/assistant.md): an answer resting on a passage and a read of the
    # device in view, its reads (one run, one refused), both calls, the model and the cost,
    # and a change handed to the device's Intent tab, as `assistant.answer` draws one.
    from modules.nsot import reads
    read = {"id": "read:1", "words": "r2's version", "verdict": "run", "reason": "",
            "device": "r2", "tab": "ask", "tab_words": "Ask the device", "run": reads.new_id(),
            "network": "Lab"}
    refused = dict(read, id="read:2", words="r6's version", verdict="refused", run="",
                   device="r6", reason="r6 is not a device the incident names in Lab")
    states["read"] = {
        "ok": True, "state": "answered", "error": "", "detail": "",
        "answer": "r2 runs 17.9; reload it from Actions › Reload…", "cites": [link],
        "sources": [dict(link, kind="manual"), dict(read, kind="read")],
        "reads": [read, refused], "calls": ["ai-0123456789abcdee", "ai-0123456789abcdef"],
        "call_id": "ai-0123456789abcdef", "model": "claude-haiku-5-5",
        "model_words": "Haiku 5.5", "cost_usd": 0.0031, "plan": None, "plan_dropped": "",
        "handoff": {"flow": "intent_words", "words": "shut GigabitEthernet4", "device": "r2",
                    "incident": "", "network": "Lab"},
        "handoff_dropped": "", "note": "", "passages": [link], "gap": False,
        "typed_masked": ""}
    for state, got in states.items():
        mp.setattr(assistant, "answer", lambda *a, got=got, **k: dict(got))
        r = assistant_ask.ask(client, {"question": "How do I reload?", "screen": "Devices"})
        assert r.status_code == 200 and 'href="/v2/help/reload#the-run"' in r.get_data(
            as_text=True), state
    # The chat (board assistant-chat): a stopped answer and a lost one, as the job and a turn
    # with no sign of life keep them; the conversation put aside (New conversation), so the
    # panel draws a past one; a question still being answered; the head's Looking at asked
    # again for an address the page moved to; and Stop pressed on the working one.
    import time as _time

    from modules.ai import assistant_threads
    from tests.conftest import TEST_PERSON
    for got in ({"ok": False, "state": "stopped", "error": "stopped",
                 "detail": assistant.STOPPED, "calls": ["ai-0123456789abcdef"],
                 "call_id": "ai-0123456789abcdef", "cost_usd": 0.0012, "passages": [],
                 "gap": False, "model": "claude-haiku-5-5", "model_words": "Haiku 5.5"},):
        mp.setattr(assistant, "answer", lambda *a, got=got, **k: dict(got))
        r = assistant_ask.ask(client, {"question": "Stop this one", "screen": "Devices"})
        assert "Stopped by you." in html.unescape(r.get_data(as_text=True))
    lost = assistant_threads.begin(TEST_PERSON, "Lost one", "Devices · Default", "/v2/devices",
                                   now=_time.time() - assistant_threads.LOST_S - 5)
    r = client.get(f"/v2/assistant/turn/{lost['turn']}")
    assert "No answer arrived" in r.get_data(as_text=True)
    r = client.get("/v2/assistant/panel", query_string={"path": "/v2/devices", "nav": "devices"})
    assert "Stopped by you." in html.unescape(r.get_data(as_text=True)), "the kept exchanges"
    r = client.post("/v2/assistant/new", data={"path": "/v2/devices", "nav": "devices"})
    assert r.status_code == 200 and "data-conversation=" in r.get_data(as_text=True)
    working = assistant_threads.begin(TEST_PERSON, "Still working", "Devices · Default",
                                      "/v2/devices")
    assistant_threads.step(TEST_PERSON, working["turn"], "Choosing the manual's passages")
    assistant_threads.step(TEST_PERSON, working["turn"], "Asking the model")
    r = client.get("/v2/assistant/panel", query_string={"path": "/v2/devices", "nav": "devices"})
    body = html.unescape(r.get_data(as_text=True))
    assert "Asking the model…" in body and "data-asst-stop" in body, body[-800:]
    r = client.get("/v2/assistant/place", query_string={"path": "/v2/device/r2?tab=intent",
                                                        "nav": "devices"})
    assert r.status_code == 200 and 'id="asst-place"' in r.get_data(as_text=True)
    r = client.post("/v2/assistant/stop")
    assert "Stopping: closing the model's answer" in html.unescape(r.get_data(as_text=True))
    assistant_threads.finish(TEST_PERSON, working["turn"], {"state": "stopped",
                                                            "detail": assistant.STOPPED})


def _plans(client, _lab, mp):
    """The plan card (modules/plan_engine.py, routes/plans_v2.py) in each of its states: a plan
    Mercury does not have (refused), a planted preview of two steps (as the engine's own
    preview answers), a run still going, and its result with one step done and one not run;
    and the assistant's answer naming a plan, whose preview loads in place."""
    import json as _json

    from modules import plan_engine
    from modules.ai import assistant

    r = client.get("/v2/plans/preview", query_string={"plan": "nope", "params": "{}"})
    assert r.status_code == 200 and "This plan is not offered" in r.get_data(as_text=True)
    steps = [{"n": n, "kind": "intent-description", "words": "Set an interface's description",
              "params": {}, "ok": True, "hash": "ab" * 8, "refused": "",
              "drawn": {"title": f"edge{n} Gi1", "change": "description set",
                        "not_done": ["deploys nothing"],
                        # An intent change drawn as its diff (C4411), on the second step.
                        **({"lines": [("@", "routing.ospf.1.settings"),
                                      ("+", "max-metric router-lsa"),
                                      (" ", "3 lines unchanged")]} if n == 2 else {})}}
             for n in (1, 2)]
    mp.setattr(plan_engine, "preview", lambda *a, **k: {
        "ok": True, "plan": "describe-link", "title": "Describe the link", "words": "both ends",
        "params": {}, "steps": steps, "hash": "cd" * 8, "refused": "", "code": ""})
    r = client.get("/v2/plans/preview", query_string={"plan": "describe-link", "params": "{}",
                                                      "reason": "a reason kept"})
    assert r.status_code == 200 and re.search(r"Approve the plan on [^:<]+: Describe the link",
                                              r.get_data(as_text=True))
    rec = {"state": "running", "title": "Describe the link"}
    mp.setattr(plan_engine, "record_of", lambda *a: dict(rec))
    # The job as `capture_job.start` registers it before it answers (C3651): running here. For
    # these two requests alone: the walk's later providers run real jobs.
    from modules.nsot import capture_job
    real_get = capture_job.get
    capture_job.get = lambda job: {"state": "running"} if job == "j-1" else real_get(job)
    try:
        r = client.get("/v2/plans/preview", query_string={"run": "run-1", "job": "j-1"})
        assert "Running the plan" in r.get_data(as_text=True)
        # C3651: a job this server does not know is said, never drawn running for ever.
        r = client.get("/v2/plans/preview", query_string={"run": "run-1", "job": "j-gone"})
        assert "Not known to be running:" in r.get_data(as_text=True)
    finally:
        capture_job.get = real_get
    rec.update(state="failed", outcome="stopped", why="step 2 did not pass", actor="a.person",
               at="2026-11-14T08:00:00Z", reason="a reason kept", hash="cd" * 8,
               plan_steps=[{"n": 1, "words": "one", "state": "done", "words_said": "ok"},
                           {"n": 2, "words": "two", "state": "not_run", "words_said": ""}])
    r = client.get("/v2/plans/preview", query_string={"run": "run-1"})
    # Its steps on THE stepper: step 1 done, step 2 not reached (the run stopped before it),
    # drawn plain as the incident card's stepper draws a run (93120b2f, the operator,
    # 2026-11-15: a plan's run on its incident's card, numbered).
    body = r.get_data(as_text=True)
    assert 'inc-stepper-step inc-stepper-done" data-step="s1"' in body
    assert 'inc-stepper-step inc-stepper-not_reached" data-step="s2"' in body
    # What each step does (the operator, 2026-11-16: "the exact actions"): step 1 the lines
    # its own run sent (its run record, by its receipt, in the runner's record shape), step 2,
    # which sent nothing, its parameters.
    import os as _os

    import pytest

    from modules import config
    from modules.nsot import privileged, reads
    own = pytest.MonkeyPatch()
    own.setattr("modules.config.list_data_path", config.get_list_data_dir)
    sent = {"id": reads.new_id(), "list": "Lab", "device": "r3", "key": "intent-description",
            "kind": "command_plan", "state": "done", "outcome": "done", "actor": "a.person",
            "at": "2026-11-14T08:00:00Z",
            "program": ["interface GigabitEthernet2", " description to r4"]}
    try:
        privileged.record("Lab", sent)
        rec.update(plan_steps=[
            dict(rec["plan_steps"][0], params={"device": "r3", "interface": "GigabitEthernet2"},
                 receipt={"run": sent["id"]}),
            dict(rec["plan_steps"][1], params={"device": "r4", "description": "to r3"})])
        body = client.get("/v2/plans/preview", query_string={"run": "run-1"}) \
            .get_data(as_text=True)
        assert "What each step does" in body and " description to r4" in body, body[:400]
    finally:
        own.undo()
        path = _os.path.join(config.get_list_data_dir("Lab"), "privileged", f"{sent['id']}.json")
        if _os.path.exists(path):
            _os.remove(path)
    got = {"ok": True, "state": "answered", "error": "", "detail": "", "answer": "Yes.",
           "cites": [], "passages": [], "call_id": "ai-0123456789abcdef", "gap": False,
           "typed_masked": "", "plan": {"plan": "dhcp-reservation", "title": "Reserve it",
                                        "params": {"mac": "aa:bb:cc:dd:ee:ff"}},
           "model": "claude-haiku-5-5", "model_words": "Claude Haiku 5.5",
           "confidence": {"score": 71, "basis": "the MAC is the person's, not read"}}
    mp.setattr(assistant, "answer", lambda *a, **k: dict(got))
    from tests import assistant_ask
    r = assistant_ask.ask(client, {"question": "Reserve it", "screen": ""})
    # The plan's preview loads in place at once (the operator, 2026-11-28: "present a plan for
    # approval before making any changes"), its card's own id the answer's.
    body = r.get_data(as_text=True)
    assert "data-plan-proposed" in body and 'hx-trigger="load"' in body and _json
    assert "card=plan-card-ai-0123456789abcdef" in body
    # The chat's card as it loads (board assistant-chat I, 2026-11-29): the answer's confidence
    # above Approve and Ask another model… under it, offering the models but the one that
    # answered.
    r = client.get("/v2/plans/preview", headers={"HX-Request": "true"}, query_string={
        "plan": "dhcp-reservation", "params": _json.dumps(got["plan"]["params"]),
        "answer": got["call_id"], "card": "plan-card-" + got["call_id"]})
    body = r.get_data(as_text=True)
    assert "plan-confidence" in body and 'class="plan-again"' in body, body[-1500:]


def _ai_spend(client, _lab, _mp):
    """The top bar's AI chip and its spend panel (boards AI1 and AI2, C1843) with spend to draw:
    a key, hosted AI allowed, a planted background feature on for Lab (and one for a network
    Mercury does not hold, whose Turn off is refused), today's calls by a person, an evaluation
    run and the feature; then the panel with the record unreadable, Turn off pressed in it (the
    refusal and the answer), and the settings it changed put back."""
    import json as _json
    import time as _time

    import pytest

    from modules import config, secrets_store
    from modules import settings_schema as S
    from modules.ai import background as B
    from modules.ai import calls
    from modules.nsot import listref
    from modules.settings_schema import write_settings

    mp = pytest.MonkeyPatch()
    lab_reads = S.get_setting

    def reads(key, default=None):
        if key not in ("ai_hosted", "ai_background"):
            return lab_reads(key, default)
        try:
            with open(config.USER_SETTINGS_FILE, encoding="utf-8") as fh:
                return _json.load(fh).get(key, default)
        except (OSError, ValueError):
            return default
    mp.setattr(S, "get_setting", reads)
    before = {k: reads(k, {}) for k in ("ai_hosted", "ai_background")}
    try:
        mp.setattr(secrets_store, "is_set", lambda key: key == "anthropic_api_key")
        mp.setitem(B.FEATURES, "fake_loop", {
            "task": "connection_check", "words": "The planted loop", "findings": ("detection",),
            "trigger_words": "a detection rule fires", "calls_per_finding": 1,
            "frequency": lambda network: {"per_day": 2.0, "basis": "2 a day, planted"}})
        at = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())
        lab = listref.network_id("Lab")
        on = {"on": True, "by": "v2-context", "at": at, "day_cap_usd": 0.5,
              "month_cap_usd": 5.0, "estimate": {"usd_per_day": 0.02}}
        assert write_settings({"ai_hosted": {"by": "v2-context", "at": at,
                                             "reason": "the walk's spend panel"},
                               "ai_background": {lab: {"fake_loop": on},
                                                 "elsewhere": {"fake_loop": on}}})["ok"]
        for actor, trigger, cost in (
                ("operator@example.com", {"kind": "person", "by": "operator@example.com"}, 0.2),
                ("evaluation:walk-run", {"kind": "evaluation", "run": "walk-run"}, 0.05),
                ("job:walk", {"kind": "background", "feature": "fake_loop", "job": "walk",
                              "network": lab, "finding": {"kind": "detection", "id": "d"}},
                 0.01)):
            assert calls.record({"id": calls.new_id(), "feature": "connection_check",
                                 "actor": actor, "model": "m", "verdict": "ok",
                                 "cost_usd": cost, "trigger": trigger})["recorded"]
        hx = {"HX-Request": "true", "Accept": "text/html"}
        chip = client.get("/v2/ai/chip", headers=hx).get_data(as_text=True)
        assert 'data-state="on"' in chip and "2 background on" in chip, chip
        panel = client.get("/v2/ai/spend", headers=hx).get_data(as_text=True)
        # C2123: an evaluation run is counted, never listed by name (each is in History).
        assert "The planted loop" in panel and "Evaluations, 1 run" in panel
        assert "walk-run" not in panel
        # What it cost, on History's AI calls (board AI4, C1953): read, and with the record
        # unreadable.
        cost = client.get("/v2/history/ai-spend?every=1", headers=hx).get_data(as_text=True)
        assert "The planted loop" in cost and "Evaluations" in cost, cost
        # What the answers lacked, beside it (board ai-context-gaps, C1780): a person's call
        # with a needs round, one need found, one not, one refused.
        asked = calls.new_id()
        assert calls.record({"id": asked, "feature": "explain", "actor": "operator@example.com",
                             "model": "m", "verdict": "ok", "cost_usd": 0.01,
                             "trigger": {"kind": "person",
                                         "by": "operator@example.com"}})["recorded"]
        calls.record_use(asked, "needs round", actor="operator@example.com", needs=[
            {"kind": "interface_state", "subject": "r1 Gi1", "state": "fulfilled", "why": ""},
            {"kind": "route", "subject": "r1 0.0.0.0/0", "state": "unfulfilled",
             "why": "no route table is read"},
            {"refused": "need 2: the kind 'arp' is not one Mercury looks up"}])
        lacked = client.get("/v2/history/ai-gaps?every=1", headers=hx).get_data(as_text=True)
        assert "An interface&#39;s state" in lacked and "A route" in lacked, lacked
        kept = calls.kept_all
        mp.setattr(calls, "kept_all", lambda copies=True: {"state": "unreadable", "rows": [],
                                                           "error": "planted by the walk"})
        cost = client.get("/v2/history/ai-spend", headers=hx).get_data(as_text=True)
        assert "planted by the walk" in cost and "never $0" in cost, cost
        lacked = client.get("/v2/history/ai-gaps", headers=hx).get_data(as_text=True)
        assert "planted by the walk" in lacked and "never none" in lacked, lacked
        mp.setattr(calls, "kept_all", kept)
        real = calls.rows_since
        mp.setattr(calls, "rows_since", lambda start: {"state": "unreadable", "rows": [],
                                                       "error": "planted by the walk"})
        panel = client.get("/v2/ai/spend", headers=hx).get_data(as_text=True)
        assert "planted by the walk" in panel and "The planted loop" in panel
        mp.setattr(calls, "rows_since", real)
        off = "/v2/settings/installation/ai/background/{}/fake_loop/off?answer=panel"
        r = client.post(off.format("elsewhere"), headers=hx)
        assert r.status_code == 409 and "Not changed:" in r.get_data(as_text=True)
        r = client.post(off.format("Lab"), headers=hx)
        assert r.status_code == 200 and 'data-result="off"' in r.get_data(as_text=True)
    finally:
        assert write_settings(before)["ok"]
        mp.undo()


def _console_servers(client, _lab, _mp):
    """Settings › Installation › Console servers (O8) with a port record, a NetBox port with
    none, a key, a held host key and the store's log: the tab, each card, each change and its
    answer, and a re-key's preview and confirm (C1560; the key read is replaced, the keys real,
    generated here). Its patches are undone before the next provider."""
    import paramiko
    import pytest

    from modules import host_keys
    from modules.nsot import console_keys, console_servers

    mp = pytest.MonkeyPatch()
    try:
        _fake, _dev, sport, spare = _console_netbox(mp)
        console_keys.generate("ctx-console", username="mercury",
                              wrapper_path=console_keys.WRAPPER_PATH,
                              allowlist_path=console_keys.ALLOWLIST_PATH, replace=True)
        assert console_servers.set_port(sport["id"], {
            "driver": "command_bridge", "host": "192.0.2.60", "ssh_port": 22,
            "container": "edge-a", "credential_ref": "ctx-console"}, actor="v2-context")["ok"]
        held, now = (paramiko.RSAKey.generate(1024) for _ in range(2))
        host_keys.check("192.0.2.60", held, owner="v2-context")
        mp.setattr("modules.connection.read_host_key",
                   lambda host, **kw: host_keys.offered(now))
        tab = "/v2/settings/installation/console-servers"
        for url in ("/v2/settings/installation?tab=console", tab, f"{tab}/port/form",
                    f"{tab}/port/form?port={sport['id']}",
                    f"{tab}/port/{sport['id']}/remove/form", f"{tab}/key/form"):
            assert client.get(url).status_code == 200, url
        saved = client.post(f"{tab}/port", data={"port_id": str(spare["id"]),
                                                 "driver": "raw_tcp", "host": "2001:db8::61",
                                                 "tcp_port": "5000"})
        assert saved.status_code == 200, saved.status_code
        assert client.post(f"{tab}/port", data={"port_id": str(spare["id"]),
                                                "driver": "raw_tcp"}).status_code == 409
        assert client.post(f"{tab}/key", data={
            "ref": "ctx-console-2", "username": "mercury",
            "wrapper_path": console_keys.WRAPPER_PATH,
            "allowlist_path": console_keys.ALLOWLIST_PATH}).status_code in (200, 409)
        assert client.post(f"{tab}/port/{spare['id']}/rekey/preview").status_code == 409
        pv = client.post(f"{tab}/port/{sport['id']}/rekey/preview")
        digest = re.search(r'name="hash" value="([0-9a-f]{16})"', pv.get_data(as_text=True))
        assert digest, pv.status_code
        assert client.post(f"{tab}/port/{sport['id']}/rekey",
                           data={"hash": digest.group(1)}).status_code == 200
        assert client.post(f"{tab}/port/{spare['id']}/remove").status_code == 200
    finally:
        mp.undo()


def _oob_onboard(client, _lab, _mp):
    """The one-decision out-of-band onboarding (routes/oob_onboard_v2.py), through the real
    routes and a real run on a fake console answering as tests/test_oob_onboard.py's (Create,
    its undo, the MAC's record and SSH stood in for, as there): Add device's Address from, a
    refused review and a clean one (its program drawn), the confirm's stepper, the result, the
    run's own page, a running card read from the hold, and Devices' In progress list with the
    run held. Its patches are undone before the next provider."""
    import pytest

    from modules import config
    from modules.nsot import capture_job, console_servers, device_ops
    from modules.nsot import oob_onboard as O
    from tests.console_fakes import Console, RawServer
    from tests.test_oob_onboard import answers, facts, fake_plan, seed_link
    from tests.test_oob_onboard_v2 import ADD, QUICK

    mp = pytest.MonkeyPatch()
    consoles = []
    server = RawServer(lambda: Console(*consoles.pop(0)))
    try:
        fake, dev, sport, _spare = _console_netbox(mp)
        seed_link(fake, dev)
        from tests.oob_fake_steps import install
        install(mp)                      # Phase A's console pieces stood in at the adapter
        mp.setattr("modules.nsot.ztp_relayed.intent_everywhere", facts)
        mp.setattr(O, "_plan", fake_plan)
        mp.setattr(O, "_create", lambda *a: {"ok": True, "completed": ["commit"],
                                             "commit": "c0ffee", "reason": ""})
        mp.setattr(O, "undo_created", lambda *a: {"ok": True, "undone": [], "remaining": []})
        mp.setattr(O, "_record_mac", lambda *a: "")
        mp.setattr(O, "DEFAULT_TIMINGS", QUICK)
        mp.setattr("modules.readers.reachability.probe", lambda a: (True, "port 22 accepted"))
        mp.setattr("modules.config.list_data_path", config.get_list_data_dir)
        assert console_servers.set_port(sport["id"], {"driver": "raw_tcp", "host": server.host,
                                                      "tcp_port": server.port},
                                        actor="v2-context")["ok"]
        form = dict(ADD, list_name="Lab")
        # Address from is drawn from what the Planned devices' reader holds (C3166): its read
        # of this NetBox, held.
        from modules.readers import netbox_planned
        planned = netbox_planned.read()
        assert planned["configured"] and planned["devices"], planned
        mp.setattr(netbox_planned, "held", lambda: {"state": "ok", "at": "2026-12-21T06:00:00Z",
                                                    "why": "", "devices": planned["devices"]})
        r = client.get("/v2/onboard/oob/source?list_name=Lab&hostname=edge1"
                       "&address_source=ztp_console")
        assert '<option value="ztp_console" selected>' in r.get_data(as_text=True)
        refused = client.post("/v2/onboard/preview", data=dict(form, role="router"))
        assert refused.status_code == 409, refused.status_code
        # C1634: a Planned record with no address is offered the one its link leaves free.
        addresses, fake.store["ipam/ip-addresses"] = fake.store["ipam/ip-addresses"], []
        offered = client.post("/v2/onboard/preview", data=form).get_data(as_text=True)
        assert 'id="oob-plan-address"' in offered and 'value="192.0.2.14/30"' in offered
        fake.store["ipam/ip-addresses"] = addresses
        pv = client.post("/v2/onboard/preview", data=form)
        digest = re.search(r'name="hash" value="([0-9a-f]{64})"', pv.get_data(as_text=True))
        assert digest, pv.status_code
        consoles.append((b"", answers()))
        run = client.post("/v2/onboard/oob/confirm", data=dict(
            {k: form[k] for k in O.FORM_FIELDS + O.ASKED_FIELDS}, add="1",
            hash=digest.group(1), reason="a new access switch"))
        html = run.get_data(as_text=True)
        run_id = re.search(r"run=([0-9]{8}T[0-9]{12}Z-[0-9a-f]{32})", html).group(1)
        job = re.search(r"job=([0-9a-f]{32})", html).group(1)
        assert capture_job.wait(job, 30)
        done = client.get(f"/v2/onboard/oob/card?list_name=Lab&run={run_id}&job={job}"
                          "&hostname=edge1")
        assert "ready to Verify" in done.get_data(as_text=True), done.status_code
        assert client.get("/v2/onboard/oob/run?list=Lab&device=edge1").status_code == 200
        # Devices' In progress list: the run held in Lab, and a second network whose holds
        # cannot be read (said, never drawn as nothing running).
        real = device_ops.in_flight

        def in_flight(name, now=None):
            if name == "Unreadable":
                raise device_ops.HoldsUnreadable("/holds/Unreadable", OSError("denied"))
            return real(name, now)

        mp.setattr("modules.integration_groups.network_names", lambda: ["Lab", "Unreadable"])
        mp.setattr(device_ops, "in_flight", in_flight)
        with device_ops.hold("Lab", "edge1", O.OP, "v2-context"):
            device_ops.note("onboard: answering")
            assert client.get(f"/v2/onboard/oob/card?list_name=Lab&run={run_id}"
                              "&hostname=edge1").status_code == 200
            panel = client.get("/operations/in_flight?view=panel",
                               headers={"HX-Request": "true"}).get_data(as_text=True)
            assert "Open its stepper" in panel and "Could not read what runs in" in panel
    finally:
        mp.undo()
        server.close()


def _sdn_apps(client, _lab, _mp):
    """SDN › Apps (P6, board controller-app-deploy) on Lab, through `deploy_op.Sources` faked at
    its seam (tests/test_controller_deploy_op.py's `FakeSources`, a real code repository with
    two Published versions): the tab at rest with no record, a refused preview, a first deploy
    confirmed (its running card, then its result), the controller as recorded and an app's
    page, a plan that changes nothing, drift, the receipt and its download. Its patches are
    undone before the next provider."""
    import re
    import tempfile
    from html import unescape
    from pathlib import Path

    import pytest

    from modules import controller_deploy_receipts as deploy_receipts
    from modules.apps import channel, deploy_op
    from modules.nsot import capture_job
    from tests.test_controller_deploy_op import ALL_BACK_TWO, HEADER, FakeSources
    from tests.test_sdn_apps_v2 import as_recorded, through_preview

    import shutil

    mp = pytest.MonkeyPatch()
    root = tempfile.mkdtemp(prefix="v2ctx-apps-")
    src = FakeSources(Path(root))
    mp.setattr(deploy_op, "SOURCES", src)
    try:
        mp.setattr("tests.test_sdn_apps_v2.NET", "Lab")
        assert client.get("/v2/sdn/apps?list=Lab").status_code == 200
        form = {"list": "Lab", "controller": "ctl", "set": "of_versions=1.0.0"}
        assert client.post("/v2/sdn/apps/preview", data=dict(form, set="nope")).status_code == 400
        # A preview whose app compiles its start-time config (C2760): its config and the
        # basis of each switch's tables drawn.
        from tests.test_app_compile import HP, OVS, CompiledSources

        mp.setattr(deploy_op, "SOURCES", CompiledSources(Path(root) / "compiled", [HP, OVS]))
        assert "start-time config, staged to" in through_preview(
            client, dict(form, set="quirky=1.0.0")).get_data(as_text=True)
        # A preview on a controller taken as it is (C2985, C2675): its unit binds REST to one
        # address, carries a flag of its own and loads two apps Mercury does not manage, so
        # what is kept, what is replaced and the REST bind are drawn.
        from tests.test_controller_keep import KeptSources

        kept = KeptSources(Path(root) / "kept")
        kept.line = kept.line.replace(" --observe-links ", " --observe-links --verbose ")
        mp.setattr(deploy_op, "SOURCES", kept)
        assert "not managed by Mercury" in through_preview(
            client, form).get_data(as_text=True)
        mp.setattr(deploy_op, "SOURCES", src)
        html = through_preview(client, form).get_data(as_text=True)
        fields = {m.group(1): unescape(m.group(2)) for m in re.finditer(
            r'<input type="hidden" name="([a-z]+)" value="([^"]*)"', html)}
        src.reads = [ALL_BACK_TWO]
        r = client.post("/v2/sdn/apps/confirm", data={k: fields[k] for k in (
            "list", "controller", "set", "hash", "parts")})
        job = re.search(r"/v2/sdn/apps/run/([0-9a-f]+)", r.get_data(as_text=True)).group(1)
        assert capture_job.wait(job, 60)
        assert "Deployed" in client.get(f"/v2/sdn/apps/run/{job}").get_data(as_text=True)
        as_recorded(src)
        for url in ("/v2/sdn/apps?list=Lab",
                    "/v2/sdn/apps?list=Lab&app=of_versions&controller=ctl",
                    "/v2/sdn/view?list=Lab&tab=apps&app=of_versions&controller=ctl&v=1.1.0"):
            assert client.get(url).status_code == 200
        rid = deploy_receipts.read("Lab")["rows"][0]["id"]
        assert client.get(f"/v2/sdn/apps?list=Lab&receipt={rid}").status_code == 200
        assert client.get(f"/v2/sdn/apps/receipt/{rid}.json?list=Lab").status_code == 200
        rec = deploy_receipts.record("Lab", "ctl")
        src.cat = (f"{HEADER}\n" + channel.render_dropin(rec["request"],
                                                         "/opt/ryu-venv/bin/ryu-manager"))
        assert "Nothing to deploy" in through_preview(client, form)\
            .get_data(as_text=True)
        src.controller_read = lambda n, c: {"state": "ok", "at": "2026-11-08T05:00:00Z",
                                            "show": "User=ryu\n", "cat": "", "health": {},
                                            "observed": None, "error": ""}
        assert client.get("/v2/sdn/apps?list=Lab").status_code == 200
        as_recorded(src)
        recorded = src.controller_read
        src.controller_read = lambda n, c: dict(recorded(n, c),
                                                cat=f"{HEADER}\n[Service]\nUser=ryu\n")
        assert "differs from Mercury" in client.get("/v2/sdn/apps?list=Lab")\
            .get_data(as_text=True)
        # C4514: an app answering ok that says more than ok, drawn under its /health badge.
        differs = src.controller_read
        src.controller_read = lambda n, c: dict(differs(n, c), health={"of_versions": {
            "ok": True, "state": "answered", "error": "", "path": "/of_versions/health",
            "elapsed_s": 0.01, "at": "2026-11-08T05:00:00Z",
            "says": [{"key": "cannot_match", "value": '{"1": ["ipv6_dst"]}'}]}})
        assert "What it says (1 field)" in client.get("/v2/sdn/apps?list=Lab")\
            .get_data(as_text=True)
    finally:
        mp.undo()
        shutil.rmtree(root, ignore_errors=True)


def _hosts_found(client, _lab, _mp):
    """SDN › Apps' Hosts found card (C2973) on Lab, over tests/test_hosts_op.py's NetBox and
    endpoints: not compared yet; every group drawn (new, moved, in conflict, not placed, not seen
    lately, known, left out), searched, and a comparison that failed; a preview with a host named
    twice, one kept out by its address and one sharing its port; its confirm part-done; a moved
    host's cable; a refusal. Its patches are undone before the next provider."""
    import re
    import shutil
    import tempfile

    import pytest

    from modules import config, netbox_jobs, reader_job
    from modules.nsot import hosts_op as O
    from modules.readers import hosts_found as R
    from tests import test_hosts_op as H

    mp, net = pytest.MonkeyPatch(), "Lab"
    root, data = tempfile.mkdtemp(prefix="v2ctx-hosts-"), config.DATA_DIR
    mac = "02:00:00:00:00:{:02x}".format

    def card(**q):
        r = client.get("/v2/sdn/hosts", query_string=dict(q, list=net))
        assert r.status_code == 200, r.status_code
        return re.sub(r"\s+", " ", r.get_data(as_text=True))

    def press(route, want, **form):
        r = client.post(f"/v2/sdn/hosts/{route}", data=dict(form, list=net))
        assert r.status_code == want, (route, r.status_code, r.get_data(as_text=True)[:400])
        return re.sub(r"\s+", " ", r.get_data(as_text=True))

    def job_in(html):
        return re.search(r'name="job" value="([0-9a-f]{32})"', html).group(1)
    try:
        w = H.plant(mp, root)
        mp.setattr("modules.config.DATA_DIR", data)      # Mercury's own stores stay the walk's
        mp.setattr("modules.inventory.source_config.load",
                   lambda name: {"source": "netbox", "filters": {}})
        mp.setattr(R, "home", lambda name: "sdn" if name == net else "")
        assert "not compared yet" in card()
        nb = w["nb"]
        for n in (6, 7, 8, 9):
            nb.seed("dcim/interfaces", {"id": 100 + n, "name": f"GigabitEthernet1/0/{n}",
                                        "device": {"id": 1, "name": "edge1"}})
        # Three hosts added, through the real operation: one stays, one moves, one is not seen.
        w["endpoints"] = [H.seen(mac(n), port=f"GigabitEthernet1/0/{n}", addresses=[f"192.0.2.{n}"])
                          for n in (3, 4, 5)]
        O.start_confirm(job := O.start_preview(net, "alice"), O.card(net, job)["hash"], False,
                        "alice")
        w["endpoints"] = [
            H.seen(mac(3), port="GigabitEthernet1/0/3", addresses=["192.0.2.3"]),
            H.seen(mac(4), port="GigabitEthernet1/0/6", addresses=["192.0.2.4"]),
            H.seen(mac(0x13), port="GigabitEthernet1/0/5", addresses=["192.0.2.13"]),
            H.seen(mac(0x14), port="Gi9/9", addresses=[]),
            H.seen("00:00:5e:00:01:01", port="GigabitEthernet1/0/9", addresses=[]),
            # New: one with a link-local and an address no prefix holds, two sharing a port, and
            # one whose address edge1 has.
            H.seen(mac(0x21), port="GigabitEthernet1/0/7",
                   addresses=["192.0.2.33", "198.51.100.9", "fe80::21"]),
            H.seen(mac(0x22), port="GigabitEthernet1/0/8", addresses=[]),
            H.seen(mac(0x23), port="GigabitEthernet1/0/8", addresses=[]),
            H.seen(mac(0x24), port="GigabitEthernet1/0/9", addresses=["192.0.2.99"])]
        nb.seed("ipam/ip-addresses", {
            "id": 70, "address": "192.0.2.99/24", "assigned_object_type": "dcim.interface",
            "assigned_object_id": 104, "assigned_object": {
                "id": 104, "name": "GigabitEthernet1/0/4", "device": {"name": "edge1"}}})
        assert reader_job.run_once(R.READER, announce=None)["last_attempt"]["ok"]
        held = R.stored(net)["counts"]
        assert all(held.values()), held
        page = card()
        assert "(link-local fe80::21, not written)" in page and "Update its cable…" in page, page
        # A network with no controller: the same card, every group of it, on its NetBox page.
        with pytest.MonkeyPatch.context() as once:
            once.setattr(R, "home", lambda name: "netbox" if name == net else "")
            page = client.get(f"/v2/netbox?list={net}").get_data(as_text=True)
            assert 'id="netbox-hosts"' in page and "Not seen lately (1)" in page
        card(q="192.0.2.33")
        with pytest.MonkeyPatch.context() as once:
            once.setattr(O, "read", lambda *a, **k: {"ok": False, "error": "NetBox answered 502"})
            reader_job.run_once(R.READER, announce=None)
        assert "The newest comparison failed" in card()
        job = job_in(press("preview", 202))
        page = card(job=job)
        assert "Not offered (1)" in page and "no cable:" in page, page
        macs = [mac(0x21), mac(0x22), mac(0x23)]
        assert "or this list, already has web1" in press(
            "choose", 200, job=job, mac=macs, name=["web1", "web1", "web3"], on=macs)
        press("choose", 200, job=job, mac=macs, name=["web1", "web2", "web3"], on=macs)
        nb.fail_post = lambda e, p: e == "dcim/interfaces" and nb.objects("dcim/devices")[-1][
            "name"] == "web2"
        shown = O.card(net, job)["hash"]
        assert "the page confirmed" in press("confirm", 409, job=job, hash="f" * 64)
        press("confirm", 202, job=job, hash=shown)
        assert "Added 2 of 3 hosts to NetBox" in card(job=job)
        nb.fail_post = None
        job = job_in(press("preview", 202, mac=mac(4)))
        assert "cable moves from" in card(job=job)
        press("confirm", 202, job=job, hash=O.card(net, job)["hash"])
        assert "cable moved to" in card(job=job)
        assert "Nothing was written to NetBox" in press("preview", 202, mac=mac(3))
        # The busy cards: plant() runs a job's thread in the press, so a person never waits here.
        for state in ("previewing", "importing"):
            for of in ("", mac(4)):
                job = netbox_jobs.new_id()
                netbox_jobs._write(job, {"operation": O.OPERATION, "list": net, "mac": of,
                                         "state": state})
                assert 'aria-busy="true"' in card(job=job)
        assert client.get(f"/v2/sdn/apps?list={net}").status_code == 200
        assert client.get(f"/v2/history?kind=netbox&list={net}").status_code == 200
    finally:
        mp.undo()
        shutil.rmtree(root, ignore_errors=True)


def _nsot_export_and_code_repo(client, _lab, _mp):
    """SDN › Apps' NSOT export card (C2777, board nsot-export) and Settings › Network's Code
    repository card (board code-repository) on Lab: the export none committed, its preview
    (every object added), its commit, the card at rest committed, a preview that changes
    nothing and a refused confirm; a code repository with one app and one folder that does not
    register, saved, fetched and drawn. NetBox's GETs are served by tests/test_openflow_golden's
    fake client. Its patches are undone before the next provider."""
    import copy
    import os
    import re
    import shutil
    import subprocess
    import tempfile
    from html import unescape

    import pytest

    from modules.nsot import export as X
    from tests.test_coderepo import GIT_ENV, manifest
    from tests.test_openflow_golden import _records, fake_netbox

    mp = pytest.MonkeyPatch()
    root = tempfile.mkdtemp(prefix="v2ctx-export-")
    records = copy.deepcopy(_records())
    real = X.build
    try:
        mp.setattr("modules.inventory.source_config.load",
                   lambda name: {"source": "netbox", "filters": {"role": "openflow-switch"}})
        mp.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
        mp.setattr(X, "build", lambda network, **kw: real(
            network, get=fake_netbox(records)[0], version=lambda: records["netbox_version"]))
        assert client.get("/v2/sdn/apps?list=Lab").status_code == 200
        # C2860: each press answers busy at once (the busy cards drawn) and its card is read
        # again by its job's id: the preview, the commit busy on it, the result.
        from tests.test_nsot_export_op import _answer
        r = _answer(client, "/v2/sdn/export/preview", {"list": "Lab"})
        html = r.get_data(as_text=True)
        fields = {m.group(1): unescape(m.group(2)) for m in re.finditer(
            r'<input type="hidden" name="([a-z_0-9]+)" value="([^"]*)"', html)}
        assert _answer(client, "/v2/sdn/export/confirm", {k: fields[k] for k in (
            "list", "hash", "sha256", "base_blob", "preview_job")}).status_code == 200
        assert client.get("/v2/sdn/export?list=Lab").status_code == 200
        assert "nothing to commit" in _answer(client, "/v2/sdn/export/preview",
                                              {"list": "Lab"}).get_data(as_text=True)
        assert _answer(client, "/v2/sdn/export/confirm", {
            "list": "Lab", "hash": "0" * 64, "sha256": fields["sha256"],
            "base_blob": ""}).status_code == 409
        # A code repository with one app and a folder that does not register.
        code = os.path.join(root, "code")
        os.makedirs(os.path.join(code, "apps", "of_versions"))
        os.makedirs(os.path.join(code, "apps", "loose"))
        with open(os.path.join(code, "apps", "of_versions", "manifest.yml"), "w") as fh:
            fh.write(manifest("of_versions", "1.0.0"))
        with open(os.path.join(code, "apps", "loose", "x.py"), "w") as fh:
            fh.write("x = 1\n")
        env = dict(os.environ, **GIT_ENV)
        for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("commit", "-q", "-m", "a")):
            subprocess.run(["git", "-C", code, *args], check=True, capture_output=True, env=env)
        assert client.post("/v2/settings/network/Lab/code-repository",
                           data={"location": code, "branch": "", "loaded": "\n"}
                           ).status_code == 200
        assert "Fetched commit" in client.post("/v2/settings/network/Lab/code-repository/fetch")\
            .get_data(as_text=True)
        assert client.get("/v2/settings/network/Lab?tab=network").status_code == 200
        assert client.get("/v2/sdn/apps?list=Lab").status_code == 200
        # C2854 (board app-publish): Run its tests (failing, then passing; the harness faked at
        # its seam), a refused preview, the preview, its confirm, and Who may publish.
        from modules.apps import channel, publish_op, test_run
        passing = {"ok": False}

        def fake_run(folder, python, *, tests, timeout_s, runner=None, boot=""):
            # As `test_run.run` answers: asked to start the app (*boot*, C3926), *started* says
            # whether it did; unasked, None.
            sha = channel.script().folder_hash(folder)
            return {"ok": passing["ok"], "passed": 1, "failed": 0 if passing["ok"] else 1,
                    "errors": 0, "skipped": 0, "python": python, "content_sha256": sha,
                    "output": "1 failed" if not passing["ok"] else "1 passed", "error": "",
                    "started": (passing["ok"] if boot else None),
                    "start_words": ("OfVersions" if boot and passing["ok"] else "")}
        mp.setattr(test_run, "run", fake_run)
        mp.setattr(publish_op, "_python", lambda network: ("3.5", "recorded"))
        with open(os.path.join(code, "apps", "of_versions", "manifest.yml"), "a") as fh:
            fh.write("tests:\n  - tests/test_x.py\n")
        for args in (("add", "-A"), ("commit", "-q", "-m", "b")):
            subprocess.run(["git", "-C", code, *args], check=True, capture_output=True, env=env)
        client.post("/v2/settings/network/Lab/code-repository/fetch")
        form = {"list": "Lab", "app": "of_versions", "version": "1.0.0"}
        assert client.post("/v2/sdn/apps/version/test", data=form).status_code == 409
        passing["ok"] = True
        assert client.post("/v2/sdn/apps/version/test", data=form).status_code == 200
        assert client.post("/v2/sdn/apps/version/publish/preview",
                           data=dict(form, version="9.9.9")).status_code == 409
        html = client.post("/v2/sdn/apps/version/publish/preview", data=form).get_data(
            as_text=True)
        hash_ = re.search(r'name="hash" value="([0-9a-f]{64})"', html).group(1)
        assert client.post("/v2/sdn/apps/version/publish/confirm",
                           data=dict(form, hash=hash_, reason="read it")).status_code == 200
        assert client.post("/v2/settings/network/Lab/code-review",
                           data={"review": "self_recorded", "loaded_review": "another_person"}
                           ).status_code == 200
        assert client.get("/v2/settings/network/Lab?tab=network").status_code == 200
        assert client.post("/v2/settings/network/Lab/code-review",
                           data={"review": "another_person", "loaded_review": "self_recorded"}
                           ).status_code == 200
        # The operator's decision of 2026-11-10 (board authoring-from-words F): Add an app as a
        # Draft… on a bare copy of the code repository (a push lands only where no branch is
        # checked out): at rest, the picker, a refused preview (the folder is there), the
        # preview, its confirm (added and registered), a stale confirm refused.
        from tests.test_draft_write import draft, hidden, upload
        bare = os.path.join(root, "code.git")
        subprocess.run(["git", "clone", "-q", "--bare", code, bare], check=True,
                       capture_output=True, env=env)
        assert client.post("/v2/settings/network/Lab/code-repository",
                           data={"location": bare, "branch": "main", "loaded": f"{code}\n"}
                           ).status_code == 200
        assert client.get("/v2/sdn/apps?list=Lab").status_code == 200
        assert client.get("/v2/sdn/apps/draft?list=Lab&open=form").status_code == 200
        assert client.get("/v2/sdn/apps/draft?list=Lab").status_code == 200
        mp.setattr("tests.test_draft_write.NET", "Lab")
        assert upload(client, draft("of_versions", "2.0.0"), "of_versions").status_code == 409
        f = hidden(upload(client).get_data(as_text=True))
        draft_form = {"list": "Lab", "name": "dhcp_watch", "hash": f["hash"][0],
                      "base": f["base"][0], "files_sha": f["files_sha"][0], "path": f["path"],
                      "content": f["content"]}
        assert client.post("/v2/sdn/apps/draft/confirm", data=draft_form).status_code == 200
        assert client.post("/v2/sdn/apps/draft/confirm", data=draft_form).status_code == 409
        # C2905 (board authoring-from-words G): a new version of the Draft just registered, a
        # file changed, one added and one removed: its preview and its confirm.
        from tests.test_draft_write import fixed
        f = hidden(upload(client, fixed()).get_data(as_text=True))
        assert client.post("/v2/sdn/apps/draft/confirm", data=dict(
            draft_form, hash=f["hash"][0], base=f["base"][0], files_sha=f["files_sha"][0],
            path=f["path"], content=f["content"])).status_code == 200
        assert client.post("/v2/settings/network/Lab/code-repository",
                           data={"location": "", "branch": "", "loaded": f"{bare}\nmain"}
                           ).status_code == 200
    finally:
        mp.undo()
        shutil.rmtree(root, ignore_errors=True)


def _sdn(client, _lab, _mp):
    """SDN › Controllers and Flows and Settings' SDN controllers card (PHASE8_PLAN 17.1 S11),
    on Lab with one Ryu connection answered by Ryu 4.34's captured answers through the real
    driver (tests/test_sdn_v2.py's `Captured`), its flow intent recorded as that test records
    it, and the SDN reader run: connected, then L2-only flows (the granularity note), then not
    answering; the card's Edit, Remove…, Test (answered, and not), a refused Save, and the
    removal. Its patches are undone and the connection removed before the next provider."""
    import json

    import pytest

    from modules.sdn import connections as C
    from modules.sdn import drivers
    from modules.sdn import flow_intent as F
    from tests.test_sdn_ryu import LIMIT, V6_DROP
    from tests.test_sdn_v2 import BASE, WITH_PEER, Captured, Down, T0, store_read

    mp = pytest.MonkeyPatch()
    session = {"now": Captured()}
    real = drivers.make
    try:
        mp.setattr(drivers, "make", lambda kind, connection, **kw: real(
            kind, connection, **dict(kw, session=session["now"])))
        C.save_connection("Lab", {"name": "lab-controller", "kind": "ryu", "url": BASE,
                                  "southbound": "192.0.2.10:6653"}, actor="v2-context")
        for spec in (LIMIT, V6_DROP):
            F.record_installed("Lab", connection="lab-controller", flow=dict(spec, dpid=1),
                               actor="v2-context", response={"id": "resp-1", "action": "x"},
                               at=T0)
        assert "Not read yet" in client.get("/v2/sdn?list=Lab").get_data(as_text=True)
        store_read("Lab")
        for url in ("/v2/sdn?list=Lab", "/v2/sdn/flows?list=Lab",
                    "/v2/sdn/flows?list=Lab&own=show", "/v2/sdn/flows?list=Lab&q=METER",
                    "/v2/sdn/view?list=Lab&tab=flows&q=no-such-flow"):
            assert client.get(url).status_code == 200, url
        # C3930: a declared external flow owner NetBox holds that is refused (a mask of 0) is
        # said above the switches, with why.
        from modules import protected as P
        real_external = P.external_for_network
        refused = P.external_owners([{"name": "s1", "config_context": {"mercury": {
            "external_flow_owners": [{"name": "lab9-broken", "owner": "a team's app",
                                      "cookie": "0x9a01000000000000", "mask": "0x0",
                                      "reason": "forwarding"}]}}}])
        mp.setattr(P, "external_for_network", lambda network: dict(
            refused, state="ok", source="planted", error=""))
        store_read("Lab", clock=lambda: T0 + 20)
        page = client.get("/v2/sdn/flows?list=Lab").get_data(as_text=True)
        assert "1 declared external flow owner refused" in page and "a mask of 0" in page
        mp.setattr(P, "external_for_network", real_external)
        flows = json.loads(next(e for e in WITH_PEER if e["path"] == "/stats/flow/1")["body"])
        session["now"] = Captured(flows=[f for f in flows["1"]
                                         if not set(f["match"]) - {"in_port", "dl_dst",
                                                                    "dl_src"}])
        store_read("Lab", clock=lambda: T0 + 40)
        assert "match L2 only" in client.get("/v2/sdn/flows?list=Lab").get_data(as_text=True)
        session["now"] = Down()
        store_read("Lab", clock=lambda: T0 + 70)
        assert "Not answering since" in client.get("/v2/sdn?list=Lab").get_data(as_text=True)
        assert client.post("/v2/sdn/controller/lab-controller/test?list=Lab").status_code == 200
        session["now"] = Captured()
        card = "/v2/settings/network/Lab/sdn"
        for url in ("/v2/settings/network/Lab", card, f"{card}/edit/lab-controller",
                    f"{card}/lab-controller/remove"):
            assert client.get(url).status_code == 200, url
        form = {"name": "branch-ctl", "kind": "ryu", "url": BASE, "verify_tls": "on",
                "southbound": "", "own_cookies": "0", "loaded": "{}"}
        assert "Answered" in client.post(f"{card}/test", data=form).get_data(as_text=True)
        assert client.post(f"{card}/lab-controller/test").status_code == 200
        assert client.post(f"{card}/save", data=form).status_code == 409
        # C2009: the network's stage, refused without a reason, then marked lab (which the
        # Responses tab's Turn AUTO on below needs).
        assert client.get("/v2/sdn/responses?list=Lab").status_code == 200
        assert client.post(f"{card}/stage", data={"stage": "lab", "reason": "",
                                                  "loaded": ""}).status_code == 409
        assert "Marked Lab lab" in client.post(f"{card}/stage", data={
            "stage": "lab", "reason": "the lab's own network", "loaded": ""}).get_data(as_text=True)
        session["now"] = Down()
        assert "Couldn't connect" in client.post(f"{card}/test", data=form)\
            .get_data(as_text=True)
        _sdn_operations(client, mp, session)
        assert client.post(f"{card}/lab-controller/remove").status_code == 200
    finally:
        mp.undo()


def _sdn_operations(client, mp, session):
    """SDN's operations (PHASE8_PLAN 17.1 S8 to S10, S16) on Lab's connection, over
    `tests.sdn_fakes.FakeRyu` seeded with Ryu's captured table: the editor's form, preview and
    confirm (a verified result), a refused preview, the Responses tab with a response awaiting a
    person and a log line, its preview and confirm, a dismissal, AUTO on and off, and the loop
    started and stopped (its pass replaced, so no thread reads a controller)."""
    import html
    import re

    from modules.sdn import loop as LP
    from tests.sdn_fakes import FakeRyu
    from tests.test_sdn_flow_ops import captured_table
    from tests.test_sdn_v2 import BASE

    session["now"] = FakeRyu(BASE, flows={1: captured_table()})
    mp.setattr("modules.sdn.flow_ops.COUNTER_INTERVAL", 0)
    mp.setattr(LP, "run_pass", lambda network, **kw: None)

    def fields(text):
        return {m.group(1): html.unescape(m.group(2)) for m in re.finditer(
            r'<input type="hidden" name="([a-z]+)" value="([^"]*)"', text)}

    sw = "0000000000000001"
    assert client.get(f"/v2/sdn/flow/form?list=Lab&do=add&connection=lab-controller&dpid={sw}"
                      ).status_code == 200
    preview = client.post("/v2/sdn/flow/preview", data={
        "list": "Lab", "do": "add", "connection": "lab-controller", "dpid": sw,
        "priority": "250", "hard_timeout": "60", "match": "eth_type=0x0800, ipv4_src=198.51.100.9",
        "actions": "drop"}).get_data(as_text=True)
    assert "Done, verified" in client.post("/v2/sdn/flow/confirm", data=fields(preview))\
        .get_data(as_text=True)
    assert client.post("/v2/sdn/flow/preview", data={
        "list": "Lab", "do": "add", "connection": "lab-controller", "dpid": sw,
        "priority": "250", "match": "tcp_dst=22", "actions": "drop"}).status_code == 409
    # The table-miss flow's removal, previewed: its warnings and the typed words (not sent).
    warned = client.post("/v2/sdn/flow/preview", data={
        "list": "Lab", "do": "remove", "connection": "lab-controller", "dpid": sw,
        "target": '{"table_id": 0, "priority": 0, "match": {}, "cookie": 0}'})
    assert "remove table-miss" in warned.get_data(as_text=True)
    # A write the switch does not apply: Verify fails and the rollback is drawn.
    session["now"].ignore = {"/stats/flowentry/add"}
    preview = client.post("/v2/sdn/flow/preview", data={
        "list": "Lab", "do": "add", "connection": "lab-controller", "dpid": sw,
        "priority": "251", "match": "eth_type=0x86dd, ipv6_src=2001:db8::9",
        "actions": "drop"}).get_data(as_text=True)
    assert "Rolled back" in client.post("/v2/sdn/flow/confirm", data=fields(preview))\
        .get_data(as_text=True)
    session["now"].ignore = set()
    d = {"key": "k-ctx", "rule": "scan", "title": "SDN scan", "network": "Lab",
         "connection": "lab-controller", "dpid": 1, "dpid_hex": sw, "source": "192.0.2.1",
         "targets": ["192.0.2.2"], "confidence": "high", "words": "192.0.2.1 reached 25 ports"}
    row = LP.propose("Lab", d, "drop_source", "low", why="HITL")
    # C1999: the flood an incident seen on two switches, its response proposed at the ingress
    # and the other switch seen also, so the incident's detail draws its seen-also list.
    from modules.sdn import incidents
    flood = dict(d, key="k-ctx-2", rule="flood")
    # The source drop beside its rate limit withheld (the protected set refusing it, planted
    # here as the Lab 9 hardware's management class did, 2026-11-20): the card says why.
    mp.setattr("modules.sdn.closed_loop.source_drop_refusal", lambda network, det: (
        "it meets the untouchable management class, which no response owns (planted)"))
    other = LP.propose("Lab", flood, "rate_limit_source", "low", why="HITL", incident={
        "key": incidents.group_key(flood), "rule": "flood", "source": "192.0.2.1",
        "window_s": 30, "window_setting": "sdn_flood_window_seconds",
        "window_words": "within 30 s, the flood rule's own window (sdn_flood_window_seconds)",
        "ingress_known": True, "ingress_port": 1,
        "ingress_words": f"the ingress switch is {sw}: the controller's topology lists "
                         "192.0.2.1's host on its port 1",
        "seen_also": [incidents.brief(dict(flood, key="k-ctx-3", dpid=2,
                                           dpid_hex="0000000000000002", port=3))]})
    # S-HR (C2238): a High packet rate watched, seen also on a second switch, and the flood
    # above marked as begun as one, so the watching row, its seen-also list and the flood's
    # "began as" draw.
    rate = dict(d, key="k-ctx-5", rule="high_rate", title="SDN high packet rate", port=2,
                confidence="lower", confidence_why="flows match only Ethernet fields",
                measurement={"what": "packets received a second", "value": 1240.0,
                             "unit": "pps"},
                threshold={"what": "the high packet rate threshold", "value": 100,
                           "unit": "pps", "setting": "sdn_scan_fallback_pps"})
    watch = LP.watch("Lab", rate, {
        "key": incidents.group_key(rate), "rule": "high_rate", "source": "192.0.2.1",
        "window_s": 30, "window_setting": "sdn_flood_window_seconds",
        "window_words": incidents.window("high_rate", {"sdn_flood_window_seconds": 30})["words"],
        "seen_also": [incidents.brief(dict(rate, key="k-ctx-6", dpid=2,
                                           dpid_hex="0000000000000002", port=3))]})
    LP.began("Lab", other["id"], watch)
    LP.say("Lab", "detect", "a scan from 192.0.2.1 on " + sw)
    assert "2 awaiting approval</strong> · 1 watching" in client.get(
        "/v2/sdn/responses?list=Lab").get_data(as_text=True)
    card = client.post(f"/v2/sdn/response/{row['id']}/preview",
                       data={"list": "Lab", "hard_timeout": "90"}).get_data(as_text=True)
    assert "Done, verified" in client.post("/v2/sdn/response/confirm", data=fields(card))\
        .get_data(as_text=True)
    assert client.post(f"/v2/sdn/response/{other['id']}/dismiss",
                       data={"list": "Lab", "reason": "the lab's own test"}).status_code == 200
    assert client.post(f"/v2/sdn/response/{watch['id']}/dismiss",
                       data={"list": "Lab", "reason": "the lab's own iperf"}).status_code == 200
    _sdn_reapply(client, session, d, fields)
    _sdn_picker(client, d)
    # The dry run and the rules AUTO may answer (C2012, C2013): one kept response judged and then
    # dismissed, one awaiting a person, and a rule approved.
    assert client.post("/v2/sdn/mode", data={"list": "Lab", "mode": "dry_run", "risk": "low",
                                             "reason": "a week of traffic"}).status_code == 200
    said = {"auto": True, "action": "drop_source", "at": "2026-12-01T10:00:00Z",
            "words": "Dry run: AUTO would have sent the drop source at 2026-12-01T10:00:00Z"}
    for n in ("a", "b", "c"):
        dry = LP.propose("Lab", dict(d, key=f"k-dry-{n}"), "drop_source", "low", why="HITL",
                         dry_run=said)
        if n == "a":
            LP.resolve("Lab", dry["id"], "dismissed", actor="op@example.com", why="our own test")
        elif n == "b":
            LP.resolve("Lab", dry["id"], "confirmed", actor="op@example.com",
                       action="rate_limit_source")
    page = client.get("/v2/sdn/responses?list=Lab").get_data(as_text=True)
    assert "another action in 1" in page and "dismissed in 1" in page and "End the dry run" in page
    LP.resolve("Lab", dry["id"], "dismissed", actor="op@example.com", why="our own test")
    assert client.post("/v2/sdn/mode", data={"list": "Lab", "mode": "hitl"}).status_code == 200
    # C2014: a rule is approved for AUTO only once its dry run earned it (20 answered, 95%).
    # The dry run above answered some responses otherwise (dismissed, another action), so the
    # agreeing ones are seeded to keep 95%: same >= 19 x the rest.
    from modules.sdn import modes as MD
    from tests.test_sdn_modes_loop import agreed
    n = MD.agreement("Lab")["rules"].get("scan") or {}
    agreed("Lab", ["scan"], same=max(MD.AGREEMENT_CASES,
                                     19 * (n.get("other", 0) + n.get("dismissed", 0))))
    assert not MD.agreement_refusal("Lab", "scan"), MD.agreement_refusal("Lab", "scan")
    assert client.post("/v2/sdn/declared/add", data={
        "list": "Lab", "kind": "auto", "rule": "scan", "risk": "low", "days": "7",
        "owner": "the security team", "reason": "12 of 12 in the dry run"}).status_code == 200
    # The declared hosts (C2010, C2262): one of each kind, and one that has held a detection off.
    assert client.post("/v2/sdn/declared/add", data={
        "list": "Lab", "kind": "never", "address": "192.0.2.9", "reason": "the DNS server"})\
        .status_code == 200
    assert client.post("/v2/sdn/declared/add", data={
        "list": "Lab", "kind": "expected", "address": "192.0.2.0/29", "rule": "scan", "days": "1",
        "owner": "the security team", "reason": "the weekly scan"}).status_code == 200
    from modules.sdn import declared
    LP.mitigated("Lab", d, declared.hold_of(declared.expecting("Lab")["rows"], d))
    # The response policy (objective 3.1): one refused (an action that does not answer its
    # rule), one saved and the region drawn again with it.
    page = client.get("/v2/sdn/responses?list=Lab").get_data(as_text=True)
    loaded = html.unescape(re.search(r'name="loaded" value="([^"]*)"', page).group(1))
    policy = {"list": "Lab", "loaded": loaded, "scan_default": "rate_limit_source",
              "flood_default": "rate_limit_source", "flood_allowed": "drop_source",
              "unauthorised_flow_default": "remove_flow"}
    assert client.post("/v2/sdn/policy", data=dict(policy, scan_default="remove_flow"))\
        .status_code == 409
    assert client.post("/v2/sdn/policy", data=policy).status_code == 200
    assert client.post("/v2/sdn/mode", data={"list": "Lab", "mode": "auto", "reason": "lab run",
                                             "hours": "1", "risk": "low"}).status_code == 200
    assert client.post("/v2/sdn/mode", data={"list": "Lab", "mode": "hitl"}).status_code == 200
    assert client.post("/v2/sdn/loop", data={"list": "Lab", "run": "start",
                                             "interval": "10"}).status_code == 200
    assert client.post("/v2/sdn/loop", data={"list": "Lab", "run": "stop"}).status_code == 200
    LP._jobs["Lab"]["thread"].join(10)


def _sdn_links_and_caps(client, _lab, _mp):
    """Lab 9 B3 (board F): SDN › Responses with a link-failure card (its hosts behind it, IPv4
    and IPv6, one AUTO verify kept), its Verify the reroute (the real verify over no stored
    read: pending) and its dismissal; and the capability matrix read through the real driver
    from the lab's capture (the Arista: every column not read) and the harness's recording,
    with Read again. Its patches are undone before the next provider."""
    import pytest

    from modules.sdn import capability as CAP
    from modules.sdn import closed_loop as CL
    from modules.sdn import link_failure as LF
    from tests.fixtures.sdn.ryu_recorded import HARNESS, RecordedRyu

    mp = pytest.MonkeyPatch()
    try:
        d = {"key": "lk-ctx", "rule": "link_down", "network": "Lab", "connection": "lab9-ryu",
             "dpid": 3, "dpid_hex": "0000000000000003", "port": 2, "confidence": "high",
             "at": "2026-11-06T20:00:00Z", "words": "link 0000000000000003 port 2 (eno3) to "
             "0000000000000004 port 2 (eno3) (lab9-ryu) is down",
             "link": {"key": "k", "how": "down", "since": "2026-11-06T20:00:00Z", "ends": [
                 {"dpid": 3, "dpid_hex": "0000000000000003", "port_no": 2, "name": "eno3"},
                 {"dpid": 4, "dpid_hex": "0000000000000004", "port_no": 2, "name": "eno3"}]},
             "affected": [{"address": "198.51.100.11", "mac": "02:00:00:00:00:01",
                           "dpid_hex": "0000000000000003", "port_no": 1},
                          {"address": "2001:db8:9::2", "mac": "02:00:00:00:00:02",
                           "dpid_hex": "0000000000000004", "port_no": 1}]}
        row = LF.open_down("Lab", d, mode="auto", why="AUTO until 21:00 UTC")
        LF.record_verify("Lab", row["id"], {"outcome": "rerouted", "final": True, "words": (
            "rerouted: all 2 host pairs delivered on paths that avoid the link"),
            "pairs": [{"source": "198.51.100.11", "destination": "198.51.100.12",
                       "state": "delivered", "words": "Delivered: 0000000000000003 (in 1, "
                       "out 1) → 0000000000000004 (in 1, out 3)", "dpids": []}],
            "checked": 1, "total": 2, "read_at": "2026-11-06T20:00:30Z"},
            actor="Mercury (AUTO)")
        hitl = LF.open_down("Lab", dict(d, key="lk-ctx-2", affected=[]), mode="hitl",
                            why="HITL: the default")
        recorded = {"lab9-ryu": RecordedRyu(), "harness": RecordedRyu(HARNESS)}
        mp.setattr(CL, "_connections", lambda n: {"state": "ok", "error": "", "connections": [
            {"name": name} for name in recorded]})
        mp.setattr(CL, "_driver", lambda n, name: {"ok": True,
                                                   "driver": recorded[name].driver()})
        assert CAP.read("Lab")["ok"]
        page = client.get("/v2/sdn/responses?list=Lab").get_data(as_text=True)
        assert "Link failures" in page and "What each switch can do" in page
        assert client.post(f"/v2/sdn/link/{hitl['id']}/verify",
                           data={"list": "Lab"}).status_code == 200
        assert client.post(f"/v2/sdn/link/{row['id']}/dismiss",
                           data={"list": "Lab", "reason": ""}).status_code == 409
        assert client.post(f"/v2/sdn/link/{row['id']}/dismiss",
                           data={"list": "Lab", "reason": "the cable is moved"}).status_code == 200
        assert client.post("/v2/sdn/capabilities/read", data={"list": "Lab"}).status_code == 200
        LF.close("Lab", hitl["id"], "dismissed", actor="v2-context", why="the walk's end")
    finally:
        mp.undo()


def _sdn_picker(client, d):
    """C2002: a flood on a port whose flows named no source, two hosts the controller's topology
    lists there (IPv4 and IPv6), as `detect.port_source` keeps them: the card's source picker
    drawn, limited to them, and a preview with one chosen."""
    from modules.sdn import loop as LP

    hosts = [{"mac": "00:00:00:00:00:02", "address": "192.0.2.2"},
             {"mac": "00:00:00:00:00:05", "address": "2001:db8:8::5"}]
    flood = dict(d, key="k-ctx-pick", rule="flood", title="SDN flood", source=None, sources=[],
                 port=2, subject={"kind": "port", "value": 2}, source_from={
                     "how": "topology", "state": "several", "port": 2, "hosts": hosts,
                     "read_at": "2026-10-27T09:35:49Z",
                     "words": "not named: the controller's topology lists 2 hosts on port 2 "
                              "(192.0.2.2 (00:00:00:00:00:02), 2001:db8:8::5 "
                              "(00:00:00:00:00:05))"})
    row = LP.propose("Lab", flood, "drop_source", "low", why="HITL")
    page = client.get(f"/v2/sdn/responses?list=Lab&incident={row['id']}").get_data(as_text=True)
    assert '<select name="source"' in page and ">2001:db8:8::5 (00:00:00:00:00:05)<" in page
    card = client.post(f"/v2/sdn/response/{row['id']}/preview",
                       data={"list": "Lab", "source": "2001:db8:8::5", "hard_timeout": "60"})\
        .get_data(as_text=True)
    assert "chosen from the 2 hosts" in card, card


def _sdn_reapply(client, session, d, fields):
    """A lost response put back (C2018): a drop applied for 600 s, its switch restarted (a
    fresh `tests.test_sdn_reapply.Switch` holding the capture alone), the SDN reader run, then
    Flows' Re-apply… on the switch, its preview and its confirm."""
    import re
    import time

    from modules.sdn import loop as LP
    from tests.test_sdn_flow_ops import captured_table
    from tests.test_sdn_reapply import Switch
    from tests.test_sdn_v2 import BASE, store_read

    row = LP.propose("Lab", dict(d, key="k-ctx-3", source="192.0.2.7"), "drop_source", "low",
                     why="HITL")
    card = client.post(f"/v2/sdn/response/{row['id']}/preview",
                       data={"list": "Lab", "hard_timeout": "600"}).get_data(as_text=True)
    assert "Done, verified" in client.post("/v2/sdn/response/confirm", data=fields(card))\
        .get_data(as_text=True)
    session["now"] = Switch(BASE, flows={1: captured_table()})
    store_read("Lab", clock=time.time)
    page = client.get("/v2/sdn/flows?list=Lab").get_data(as_text=True)
    lost = re.search(r'<form class="sdn-lost".*?</form>', page, re.S).group(0)
    card = client.post("/v2/sdn/reapply/preview", data=fields(lost)).get_data(as_text=True)
    assert "Re-apply: " in card, card
    assert "Done, verified" in client.post("/v2/sdn/reapply/confirm", data=fields(card))\
        .get_data(as_text=True)
    # C2077: lost again in a second restart, then the scan answered again (a newer drop of the
    # same source, confirmed by a person): Flows draws the lost one answered, naming it.
    session["now"] = Switch(BASE, flows={1: captured_table()})
    newer = LP.propose("Lab", dict(d, key="k-ctx-4", source="192.0.2.7"), "drop_source", "low",
                       why="HITL")
    card = client.post(f"/v2/sdn/response/{newer['id']}/preview",
                       data={"list": "Lab", "hard_timeout": "600"}).get_data(as_text=True)
    assert "Done, verified" in client.post("/v2/sdn/response/confirm", data=fields(card))\
        .get_data(as_text=True)
    store_read("Lab", clock=time.time)
    page = client.get("/v2/sdn/flows?list=Lab").get_data(as_text=True)
    assert 'class="small sdn-answered"' in page and newer["id"] in page, \
        "the lost drop drawn answered by the newer one"


def _sdn_no_topology(client, _lab, _mp):
    """SDN › Controllers' capabilities a driver lacks (`c.caps.lacks`): since S14 the one built
    driver, Ryu, declares every capability, so a connection's card is drawn once with Ryu's
    declaration less read_topology (its own words for why), the planted case of a built
    driver that lacks one. Patches undone, the connection removed."""
    import pytest

    from modules.sdn import connections as C
    from modules.sdn import drivers
    from modules.sdn.drivers.ryu import RyuDriver
    from tests.test_sdn_v2 import BASE, T0, Captured, store_read

    mp = pytest.MonkeyPatch()
    real = drivers.make
    try:
        mp.setattr(RyuDriver, "capabilities", RyuDriver.capabilities - {"read_topology"})
        mp.setattr(RyuDriver, "absent", {"read_topology": "planted: no topology application"})
        mp.setattr(drivers, "make", lambda kind, connection, **kw: real(
            kind, connection, **dict(kw, session=Captured())))
        C.save_connection("Lab", {"name": "lab-controller", "kind": "ryu", "url": BASE},
                          actor="v2-context")
        # After _sdn's last read (T0 + 70), so this read is the one stored.
        store_read("Lab", clock=lambda: T0 + 100)
        html = client.get("/v2/sdn?list=Lab").get_data(as_text=True)
        assert "read topology: not offered by this driver" in html
        # C2325: a network with none names the networks that have one. The walk's lab is one
        # network, so for this one request Lab is read as having none and `elsewhere` names it
        # (its link then resolves); tests/test_sdn_v2.py holds the two real networks' case.
        real_conns, real_else = C.connections, C.elsewhere
        mp.setattr(C, "connections", lambda n: dict(real_conns(n), state="none",
                                                    connections=[]))
        mp.setattr(C, "elsewhere", lambda n: ["Lab"])
        other = client.get("/v2/sdn?list=Lab").get_data(as_text=True)
        mp.setattr(C, "connections", real_conns)
        mp.setattr(C, "elsewhere", real_else)
        assert "Open Lab's SDN" in other, "the network with a controller is not named"
        assert client.post("/v2/settings/network/Lab/sdn/lab-controller/remove").status_code \
            == 200
    finally:
        mp.undo()


def _sdn_trace(client, _lab, _mp):
    """Topology › Path… on the Flow tables layer (board D, docs/boards/sdn-trace.html; C2578):
    Lab's Topology drawn from tests/test_sdn_trace_v2.py's `topology_value()` (the captured
    network with its controller layer), the SDN reader's store answering the captured fabric
    (`fresh()`): the form with its suggestions, IPv6 TCP delivered with every hop's pipeline,
    an address listed at two places (each MAC offered), an end host named from the NSOT export,
    a destination that is only an address, a From no choice answers,
    and the nine-switch flooded chain (`chain_fabric`: the folded middle, the summary and the
    groups). The Topology store it replaced is put back; patches undone."""
    import pytest

    from modules import reader_job
    from modules.sdn import trace as TR
    from tests import test_sdn_trace_v2 as V
    from tests.test_sdn_trace import _twice
    from tests.test_topology_v2 import _store

    mp = pytest.MonkeyPatch()
    path = reader_job.store_path("topology-graph")
    before = None
    if os.path.exists(path):
        with open(path, "rb") as fh:
            before = fh.read()
    try:
        _store(V.topology_value())
        box = {"store": V.fresh(), "asked": []}
        V.answering(mp, box)
        q = "/v2/topology/map?list=Lab&layer=of"
        assert "Trace the path" in client.get("/v2/topology?list=Lab&layer=of").get_data(
            as_text=True)
        html = client.get(f"{q}&src=2001:db8:8::1&dst=2001:db8:8::3&proto=tcp&dport=80")\
            .get_data(as_text=True)
        assert "delivered through 2 switches" in html
        box["store"] = V.fresh(topo_edit=_twice("192.0.2.3"))
        assert "Trace to " in client.get(f"{q}&src=192.0.2.1&dst=192.0.2.3").get_data(
            as_text=True)
        box["store"] = V.fresh()
        V.netbox_answers(mp, V._export(V.H1_EXPORT))
        assert "end hosts, in the NSOT export" in client.get(f"{q}&src=h1&dst=192.0.2.3").get_data(
            as_text=True)
        # C3013: a destination that is only an address (the notice saying what its packet
        # assumes), and a From no choice answers (kept as an option, said as such).
        assert "Followed to an address" in client.get(
            f"{q}&src=192.0.2.1&dst=192.0.2.99").get_data(as_text=True)
        assert "not a host Mercury knows" in client.get(
            f"{q}&src=192.0.2.99&dst=192.0.2.3").get_data(as_text=True)
        mp.setattr(TR, "fabric", lambda network, cached=None, now=None: V.chain_fabric(9))
        assert "Hops 3 to 7" in client.get(f"{q}&src=192.0.2.1&dst=192.0.2.3").get_data(
            as_text=True)
        # C1928 and C3010: no Prometheus and a controller connection (the controller's layer
        # drawn, the routed map said not to be), a managed device not scraped (its group).
        from tests import test_sdn_topology as ST
        _store(ST._kit_value())
        html = client.get("/v2/topology/map?list=Lab").get_data(as_text=True)
        assert "The routed map is not drawn" in html and "Not scraped (1)" in html
    finally:
        mp.undo()
        if before is None:
            if os.path.exists(path):
                os.remove(path)
        else:
            with open(path, "wb") as fh:
                fh.write(before)


def _sdn_analyse(client, _lab, _mp):
    """SDN › Flows' Analyse this network (Lab 9 B1, board I): Lab's connection over the lab's
    recorded Ryu (tests/test_sdn_analyst.py's `LabRyu`), a snapshot collected and kept, two
    planted issues, then an analysis whose answer (the gateway's, planted at its call) keeps one
    finding, drops one citing nothing, and leaves one planted issue found and one missed; the
    page and the region drawn. Its patches undone, its folder and the connection removed."""
    import json
    import shutil

    import pytest

    from modules.ai import gateway, triggers
    from modules.sdn import analyst as AN
    from modules.sdn import closed_loop as CL
    from modules.sdn import connections as C
    from tests.ai_person import pressed_by
    from tests.fixtures.sdn.ryu_recorded import BASE_URL
    from tests.test_sdn_analyst import OVS3, LabRyu

    mp = pytest.MonkeyPatch()
    try:
        assert C.save_connection("Lab", {"name": "lab-analyse", "kind": "ryu", "url": BASE_URL},
                                 actor="v2-context")["ok"]
        session = LabRyu()
        got = CL.collect_threat_data(
            "Lab", 1.0, sleep=lambda s: None, links=True,
            driver=lambda net, name: C.driver_for(net, name, session=session))
        snap = AN.build_snapshot("Lab", got, by="v2-context")
        AN.save_snapshot("Lab", snap)
        port = f"port:lab-analyse:{OVS3}:3"
        assert AN.add_planted("Lab", "OVS 3's port 3 pulled", port, actor="v2-context")["ok"]
        assert AN.add_planted("Lab", "A stale drop", f"drop:lab-analyse:{OVS3}:*",
                              why="its count is zero", actor="v2-context")["ok"]
        output = AN.NetworkAnalysis.model_validate_json(json.dumps({"findings": [
            {"severity": "high", "finding": "Port 3 on 0000000000000003 is down",
             "why": "The switch reports LINK_DOWN.", "evidence": [port, "port:made:up"]},
            {"severity": "low", "finding": "A claim citing nothing", "why": "w",
             "evidence": []}]}))
        # Lab 9 B4's trace tool on the same snapshot: pass 1 asks two reads (one the snapshot
        # holds, one it refuses), pass 2 keeps one finding and drops one citing nothing, so
        # its card draws its findings, its tool calls with their arguments, its check's note
        # and the comparison with the answer above.
        from modules.ai import sdn_analyst_tools as AT
        first = AT.NetworkAnalysisReads.model_validate_json(json.dumps({"findings": [], "reads": [
            {"op": "link_state", "args": {"dpid": OVS3, "port": 3}, "why": "is port 3 down",
             "hypothesis": "the link to the ProCurve failed"},
            {"op": "switch_flows", "args": {"dpid": "00000000000000ff"}, "why": "a stray switch",
             "hypothesis": "h"}]}))
        second = AN.NetworkAnalysis.model_validate_json(json.dumps({"findings": [
            {"severity": "high", "finding": "Port 3 on 0000000000000003 is down, read again",
             "why": "The read shows LINK_DOWN.", "evidence": [port, "read:1"]},
            {"severity": "low", "finding": "A tool claim citing nothing", "why": "w",
             "evidence": ["flow:made:up"]}]}))

        def answered(feature, prompt, schema, parts, **k):
            out = first if schema is AT.NetworkAnalysisReads else (
                second if feature == AT.FEATURE else output)
            return {"ok": True, "output": out, "call_id": f"c-v2-context-{prompt[0]}-{prompt[1]}",
                    "cost_usd": 0.0021}
        mp.setattr(gateway, "ask", answered)
        # C2493: a snapshot's flows and port rates are device state, so the two analyses are
        # asked with that class on for Lab (as an admin would turn it on), and only for them:
        # nothing else this context draws reads it.
        from modules.ai import egress_classes
        with pressed_by("v2-context@example.com"), pytest.MonkeyPatch.context() as on:
            on.setattr(egress_classes, "device_state_allowed",
                       lambda network: {"allowed": True, "why": ""})
            r = AN.analyse("Lab", snap["id"], actor="v2-context@example.com",
                           trigger=triggers.person("v2-context@example.com"))
            t = AT.analyse("Lab", snap["id"], actor="v2-context@example.com",
                           trigger=triggers.person("v2-context@example.com"))
        assert r["ok"] and r["dropped"] == 1
        assert t["ok"] and t["passes"] == 2 and t["dropped"] == 1, t
        html = client.get("/v2/sdn/flows?list=Lab").get_data(as_text=True)
        assert "Port 3 on 0000000000000003 is down" in html and "missed" in html
        assert "read:1 link_state(" in html and "Without tools (B1)" in html
        # C3001: the card names the snapshot by its id and counts the kept; its list is asked
        # as the card asks when it is opened, and draws the snapshot with its seal.
        assert f'<code class="mono">{snap["id"]}</code>' in html and "Kept snapshots (1)" in html
        kept = client.get("/v2/sdn/analyse/snapshots?list=Lab").get_data(as_text=True)
        assert snap["id"] in kept and ">holds<" in kept
        # C2913 and C2956: an issue planted after the analysis, one corrected and one removed,
        # so the sheet draws its third mark, a corrected row and Changes to the sheet.
        import time
        later = time.time() + 2
        assert AN.add_planted("Lab", "A lost link", f"link:lab-analyse:{OVS3}:*",
                              actor="v2-context", now=later)["ok"]
        typo = AN.add_planted("Lab", "A mistyped port", f"port:lab-analyse:{OVS3}:30",
                              actor="v2-context", now=later)["issue"]["id"]
        assert AN.edit_planted("Lab", typo, "A mistyped port", f"port:lab-analyse:{OVS3}:31",
                               actor="v2-context", now=later)["ok"]
        assert AN.remove_planted("Lab", typo, actor="v2-context", now=later)["ok"]
        html = client.get("/v2/sdn/flows?list=Lab").get_data(as_text=True)
        assert ">planted after this analysis</span>" in html and "Changes to the sheet (6), 1 " \
            "removed" in html, "the sheet's third mark and its history"
        region = client.post("/v2/sdn/analyse/planted", data={
            "list": "Lab", "name": "", "evidence": "nothing"}, headers={"HX-Request": "true"})
        assert region.status_code == 422 and "Couldn't add" in region.get_data(as_text=True)
        # Check this answer again (the Lab 9 sitting, 2026-11-10): each analysis's recorded
        # answer, planted in a record of AI calls of this provider's own (the gateway's ask is
        # the stub above, which records nothing), checked again through the route, so each
        # card draws the re-check under its first check (a finding kept, one dropped), the
        # sheet's label and the comparison's note; then a refusal, said in place.
        from modules.ai import calls
        mp.setattr(calls, "_path",
                   lambda: os.path.join(AN._dir("Lab"), "v2-context-ai_calls.jsonl"))
        press = {"HX-Request": "true"}
        for result, task, answer in ((r, AN.FEATURE, output), (t, AT.FEATURE, second)):
            assert calls.record({
                "id": result["call_id"], "feature": task, "actor": "v2-context@example.com",
                "model": result["model"], "prompt": "sdn_analyse.v1", "schema": "sdn_analyse.v1",
                "subject": {"kind": "sdn_snapshot", "id": snap["id"], "devices": []},
                "response": answer.model_dump_json(), "verdict": "ok",
                "cost_usd": 0.0021})["recorded"]
            again = client.post("/v2/sdn/analyse/recheck", headers=press,
                                data={"list": "Lab", "analysis": result["id"]})
            assert again.status_code == 200, again.get_data(as_text=True)[:400]
        html = again.get_data(as_text=True)
        assert html.count(", no new AI call: 1 finding<") == 2, "both cards draw their re-check"
        assert 'id="sdn-an-marks-from"' in html
        assert html.count("counted from the answer as checked again, no new AI call") == 2
        refused = client.post("/v2/sdn/analyse/recheck", headers=press,
                              data={"list": "Lab", "analysis": "an-0000000000000000"})
        assert refused.status_code == 422
        assert "Couldn't check again" in refused.get_data(as_text=True)
    finally:
        mp.undo()
        shutil.rmtree(AN._dir("Lab"), ignore_errors=True)
        client.post("/v2/settings/network/Lab/sdn/lab-analyse/remove")


def _sdn_evidence(client, _lab, _mp):
    """An SDN detection's evidence on Monitoring › Alerts (C1867): Lab's connection over Ryu
    4.34's capture (tests/test_sdn_v2.py's `Captured`), the SDN reader run, and the detection
    judged over the same capture (the unauthorised drop flow, its effect naming Mercury's meter
    flow: the meter drawn as the reader read it); the Lab 8 walk's displaced flow and port
    (tests/test_sdn_evidence_v2.py's `walk_pack`); one detection resolved, so the Earlier list
    names its switch. The tab, its list and each pack drawn. Its stores are a folder of its own
    and its patches undone, the connection removed, before the next provider."""
    import json
    import shutil
    import tempfile
    import time

    import pytest

    from modules import alert_history as H
    from modules import evidence_pack as EP
    from modules.sdn import closed_loop as CL
    from modules.sdn import connections as C
    from modules.sdn import detect as D
    from modules.sdn import drivers
    from tests.test_sdn_evidence_v2 import walk_pack
    from tests.test_sdn_v2 import BASE, T0, WITH_PEER, Captured, store_read

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-sdn-packs-")
    real = drivers.make
    session = {"now": Captured()}
    try:
        mp.setattr(EP, "_path", lambda: os.path.join(folder, "evidence_packs.jsonl"))
        mp.setattr(D, "_path", lambda: os.path.join(folder, "sdn_detect.json"))
        mp.setattr(H, "_path", lambda: os.path.join(folder, "alert_history.jsonl"))
        mp.setattr(drivers, "make", lambda kind, connection, **kw: real(
            kind, connection, **dict(kw, session=session["now"])))
        C.save_connection("Lab", {"name": "lab-controller", "kind": "ryu", "url": BASE},
                          actor="v2-context")
        # The newest read stored: _sdn_operations' reads (over FakeRyu, no meter) are stamped
        # by the wall clock, so this one is too, a minute on.
        store_read("Lab", clock=lambda: time.time() + 60)

        def judged(at, flows=None):
            if flows is not None:
                session["now"] = Captured(flows=flows)
            got = CL.collect_threat_data("Lab", 1.0, sleep=lambda s: None, now=lambda: at)
            out = D.observe("Lab", got, values=dict(D.THRESHOLDS))
            assert out["ok"], out["error"]
            return out
        assert judged(T0 + 120)["fired"]
        walk_pack("walk-unauthorised-s1", network="Lab")
        walk_pack("walk-flood-1-s1", network="Lab")
        r = client.get("/v2/monitoring/alerts", headers={"Accept": "text/html"})
        assert r.status_code == 200 and "SDN detection" in r.get_data(as_text=True)
        drawn = ""
        for row in EP.read()["rows"]:
            r = client.get(f"/v2/monitoring/alerts/pack/{row['id']}",
                           headers={"HX-Request": "true", "Accept": "text/html"})
            assert r.status_code == 200 and 'data-ref="sdn"' in r.get_data(as_text=True)
            drawn += r.get_data(as_text=True)
        assert "its drop band" in drawn, "meter 1 as the SDN reader read it"
        # The unauthorised drop flow gone: its detection resolves, its pack listed as earlier.
        flows = json.loads(next(e for e in WITH_PEER if e["path"] == "/stats/flow/1")["body"])
        judged(T0 + 140, flows=[f for f in flows["1"] if f.get("cookie") != 0x4D45524300000001])
        r = client.get("/v2/monitoring/alerts/list", headers={"HX-Request": "true"})
        assert r.status_code == 200 and "Earlier" in r.get_data(as_text=True)
        assert client.post("/v2/settings/network/Lab/sdn/lab-controller/remove").status_code \
            == 200
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


#: What no followed GET reaches, each on the lab's own state: a POST's card, a script's GET,
#: a state the lab's walk does not hold. In order: `_deploy` changes r3, so it is last.
def _heal_and_notify(client, _lab, _mp):
    """Board H's two screens (H9): Lab's Self-healing tab with a team told, a confirmed change
    in its history, each change card, a preview drawn in place, the kill switch stopped (every
    network's mode once resumed) and resumed; and Settings › Installation › Notifications with
    a team holding an address (code sent) and a webhook (verified, its last delivery failed),
    each form open in turn. The webhook's POST is a fake (no test touches a network); the
    policy is turned off and the switch resumed before the next provider."""
    import types

    import pytest

    from modules import heal_notify
    from modules.heal import policy as H
    from modules.notify import delivery, teams, webhook

    import json as _json

    from modules import config
    from modules import settings_schema as S

    hx = {"HX-Request": "true"}
    mp = pytest.MonkeyPatch()
    lab_reads = S.get_setting

    def reads(key, default=None):
        # The lab reads settings from a dict (tests/test_device_v2.lab_setup); the kill switch
        # is read from the file Stop writes, as _settings_ai reads its keys.
        if key != "heal_stopped":
            return lab_reads(key, default)
        try:
            with open(config.USER_SETTINGS_FILE, encoding="utf-8") as fh:
                return _json.load(fh).get(key, default)
        except (OSError, ValueError):
            return default
    try:
        mp.setattr(S, "get_setting", reads)
        mp.setattr(webhook, "POST", lambda url, **kw: types.SimpleNamespace(status_code=503))
        mp.setattr(delivery, "SLEEP", lambda s: None)
        team = teams.add_team("Lab on-call", by="v2-context")["team"]
        mail = teams.add_email(team, "noc@example.com", by="v2-context")["destination"]
        hook = teams.add_webhook(team, "https://hooks.example.com/x/token", "S" * 20,
                                 by="v2-context", name="on-call chat")["destination"]
        code = teams.issue_code(team, hook, by="v2-context")
        teams.confirm_code(team, hook, code, by="v2-context")
        teams.set_enabled(team, hook, True, by="v2-context")
        delivery.send_test(team, hook, by="v2-context")                  # its last: failed
        teams.issue_code(team, mail, by="v2-context")                    # a code waiting
        heal_notify.save("Lab", team, ["cant_fix", "halted"], actor="v2-context",
                         loaded=heal_notify.drawn(heal_notify.read("Lab")))
        p = H.plan("Lab", {"heal_mode": "dry_run"})
        H.apply("Lab", {"heal_mode": "dry_run"}, p["fingerprint"], reason="dry run first",
                actor="v2-context", actor_verified="access", person=True)
        base = "/v2/settings/network/Lab/heal"
        # Every change is a modal the tab draws with it (C3158): no route draws a change card.
        # The fork's step 9c (board self-healing): the panel is drawn on Incidents ›
        # Self-healing's Guards tab; Settings' Self-healing tab opens it there.
        # Stop self-healing everywhere…'s modal is drawn with the tab (C3158): no route draws
        # a stop card.
        for url in ("/v2/self-healing?tab=guards&list=Lab", base + "/tab"):
            assert client.get(url, headers=hx).status_code == 200, url
        for data in ({"part": "mode", "heal_mode": "off"},
                     {"part": "kinds", "heal_kinds_auto": "", "heal_kinds_propose": ""},
                     # Two Tier 1 kinds at once: drawn, and confirmable since round 2 (the
                     # operator, 2026-11-17: no one-kind-per-confirm refusal).
                     {"part": "kinds", "heal_kinds_auto": ["", "missing_line", "added_line"]},
                     # A kind's toggle: its modal's lists, that one kind flipped.
                     {"part": "kinds", "modal": "heal-kind-qos_policy", "heal_kinds_auto": "",
                      "heal_kinds_propose": ["", "process_reset"]}):
            assert client.post(base + "/preview", data=data, headers=hx).status_code == 200
        # The mode as it is confirmed (dry run, above): nothing to confirm, its refusal drawn
        # (`policy.plan`'s one gate that still refuses, "something to confirm").
        r = client.post(base + "/preview", data={"part": "mode", "heal_mode": "dry_run"},
                        headers=hx)
        assert r.status_code == 200 and "Not confirmable:" in r.get_data(as_text=True), \
            r.status_code
        # Auto's modal, its picker sent empty with no quick choice: was refused (Lab not marked
        # lab, no time chosen); now AUTO until turned off, on any network (cd0aa4cc, the
        # operator's change to N8, 2026-11-16), drawn.
        assert client.post(base + "/preview", data={"part": "mode", "heal_mode": "auto",
                                                    "modal": "heal-mode-auto",
                                                    "heal_mode_until_local": ""},
                           headers=hx).status_code == 200
        # The same modal with a time chosen in the picker, two days ahead (inside the
        # policy's 7-day limit in any viewer's zone): the preview draws its UTC beside the
        # picker (C3551: the operator's rule for Auto until), declared as the picker's own.
        import time as _time
        ahead = _time.strftime("%Y-%m-%dT%H:%M", _time.gmtime(_time.time() + 2 * 86400))
        r = client.post(base + "/preview", data={"part": "mode", "heal_mode": "auto",
                                                 "modal": "heal-mode-auto",
                                                 "heal_mode_until_local": ahead},
                        headers=hx)
        assert r.status_code == 200 and 'data-utc-of="heal-until-local"' in \
            r.get_data(as_text=True), (r.status_code, re.sub(r"\s+", " ", re.sub(
                r"<[^>]+>", " ", r.get_data(as_text=True)))[:400])
        # A refused confirm: the tab drawn with the toggle's modal opened again.
        assert client.post(base, data={"part": "kinds", "modal": "heal-kind-qos_policy",
                                       "heal_kinds_auto": "",
                                       "heal_kinds_propose": ["", "process_reset"],
                                       "fingerprint": "0" * 16, "reason": "a stale card"},
                           headers=hx).status_code == 409
        # Resume's preview with nothing stopped: its modal's body says why in place (C3158).
        r = client.post("/v2/settings/installation/heal/resume/preview?list_name=Lab",
                        headers=hx)
        assert r.status_code == 409 and "Couldn't load:" in r.get_data(as_text=True)
        assert client.post("/v2/settings/installation/heal/stop?list_name=Lab",
                           data={"why": "a drill"}, headers=hx).status_code == 200
        pv = client.post("/v2/settings/installation/heal/resume/preview?list_name=Lab",
                         headers=hx)
        assert pv.status_code == 200
        # A refused resume (no reason): the tab again, Resume's modal opened again holding the
        # preview, the refusal inside it.
        fp = re.search(r'name="fingerprint" value="([^"]+)"', pv.get_data(as_text=True)).group(1)
        r = client.post("/v2/settings/installation/heal/resume?list_name=Lab",
                        data={"fingerprint": fp, "reason": ""}, headers=hx)
        assert r.status_code == 409 and "Not resumed:" in r.get_data(as_text=True)
        H.resume(H.resume_plan()["fingerprint"], reason="drill over", actor="v2-context",
                 actor_verified="access", person=True)
        notify = "/v2/settings/installation/notify"
        for url in ("/v2/settings/installation?tab=notifications",
                    "/v2/settings/installation/card/relay", notify + "/relay/password/form",
                    notify + "/relay/test/form", notify + "/teams/new", notify + "/webhooks/new",
                    f"{notify}/teams/{team}/{hook}/edit",
                    f"{notify}/teams/{team}/{mail}/remove/ask"):
            assert client.get(url, headers=hx).status_code == 200, url
        assert client.post(f"{notify}/teams/{team}/{mail}/verify", data={"code": "x"},
                           headers=hx).status_code == 409
    finally:
        H.turn_off("Lab", actor="v2-context")
        if H.stopped()["stopped"]:
            H.resume(H.resume_plan()["fingerprint"], reason="provider's end",
                     actor="v2-context", actor_verified="access", person=True)
        mp.undo()


def _saved_plans(client, _lab, _mp):
    """Gate 1b's saved plans on an incident's card (board saved-plans S), in each state it
    draws: after a recovery that passed its own verify, both saves with the match and the
    parameters; a script saved (its answer), then Promote and its answer; a waiting shape and
    its Approve; a viewer lacking both rights (each refusal beside its control); and nothing to
    save. The incident's readers are stood in for this provider alone (as
    tests/test_saved_plans_v2.py does); the run, the scripts and the shape are removed after."""
    import os as _os

    import pytest

    from modules import config, identity
    from modules import problem as P
    from modules.nsot import command_policy, privileged, reads
    from modules.nsot import saved_plans as S
    from tests.test_saved_plans import BPDU

    hx = {"HX-Request": "true"}
    mp = pytest.MonkeyPatch()
    mp.setattr("modules.config.list_data_path", config.get_list_data_dir)
    rec = {"id": reads.new_id(), "list": "Lab", "device": "s1", "key": "errdisable-recover",
           "kind": "command_plan", "state": "done", "outcome": "done", "actor": "a person",
           "at": "2026-11-15T10:00:00Z", "title": "Recover s1 Gi0/2, err-disabled by bpduguard",
           "params": {"device": "s1", "interface": "GigabitEthernet0/2", "cause": "bpduguard"}}
    inc = "hi-abcdef12"
    run_path = _os.path.join(config.get_list_data_dir("Lab"), "privileged", f"{rec['id']}.json")
    shapes = _os.path.join(config.get_list_data_dir("Lab"), command_policy.STORE)
    attempts = {"attempts": [{"operation": "errdisable-recover", "passed": True,
                              "run": rec["id"]}]}
    rights = {}
    real_setting = identity._setting
    try:
        privileged.record("Lab", rec)
        mp.setattr("modules.incident_page.resolve", lambda network, iid: {
            "found": "page", "incident": {"id": iid, "device": "s1"}})
        mp.setattr("modules.fixit.section.incident_of", lambda network, found: {
            "incident": object(), "why": ""})
        mp.setattr("modules.fixit.incident.attempts", lambda i, *a, **kw: attempts)
        mp.setattr(P, "classify", lambda found: BPDU)
        mp.setattr(S, "_incidents_problems", lambda network: [(inc, BPDU)])
        mp.setattr(identity, "_setting", lambda key, default=None: (
            rights if key == "access_rights" else real_setting(key, default)))
        base = f"/v2/saved-plans/{inc}"
        # Board R5's simple card (approved 2026-11-15): the offer is Save (Automatic: saving a
        # verified fix is the approval, 6b91dc45) and Not now, Customize… holding the form
        # with its Dry run choice; saved in Dry run it is one line with Promote… (a fix keyed
        # ``fix-``, 3a659d6b).
        body = client.get(f"{base}/card?list=Lab", headers=hx).get_data(as_text=True)
        assert "Save this fix so Mercury handles it automatically?" in body, body[:400]
        drawn = re.search(r'name="drawn" value="([0-9a-f]*)"', body)
        # The line as its redraw draws it for these choices (C4050), as the browser sends it.
        # Its port role kept (C4304: a fix whose match leaves the role unset is never promoted).
        line = client.get(f"{base}/runs-on?list=Lab&keep_cause=1&keep_port_role=1&dry_run=1",
                          headers=hx).get_data(as_text=True)
        runs_on = re.search(r'name="runs_on" value="([0-9a-f]*)"', line)
        r = client.post(f"{base}/save-script?list=Lab", headers=hx,
                        data={"name": "BPDU guard recovery", "keep_cause": "1",
                              "keep_port_role": "1", "dry_run": "1",
                              "drawn": drawn.group(1) if drawn else "",
                              "runs_on": runs_on.group(1) if runs_on else ""})
        saved_card = r.get_data(as_text=True)
        assert "BPDU guard recovery</a>, Dry run." in saved_card, r.status_code
        # Promote sends the line its card drew (C4261), as its button's hx-vals carry it.
        line = re.search(r'"key": "fix-bpdu-guard-recovery", "list": "Lab", "runs_on": '
                         r'"([0-9a-f]*)"', saved_card)
        r = client.post(f"{base}/promote?list=Lab", headers=hx,
                        data={"key": "fix-bpdu-guard-recovery",
                              "runs_on": line.group(1) if line else ""})
        assert "Promoted BPDU guard recovery" in r.get_data(as_text=True), r.status_code
        assert command_policy.propose("Lab", "cisco_ios",
                                      "interface {interface} > description {description}",
                                      by="ai:fixit", why="a clumsy fix")["ok"]
        client.get(f"{base}/card?list=Lab", headers=hx)
        # The same shape on Self-healing's Fixes tab (C3777), and one waiting on another network.
        mp.setattr("modules.nsot.listref.names", lambda: ["Lab", "Branch"])
        here = command_policy.provisional("Lab")
        with_branch = command_policy.provisional
        mp.setattr(command_policy, "provisional",
                   lambda network: here if network == "Branch" else with_branch(network))
        tab = client.get("/v2/fixes?list=Lab").get_data(as_text=True)
        assert "1 command shape waits on an admin" in tab and "Branch (1)" in tab, tab[:400]
        rights.update(admin=["someone-else@example.invalid"],
                      self_healing=["someone-else@example.invalid"])
        r = client.post(f"{base}/approve-shape?list=Lab", headers=hx, data={
            "dialect": "cisco_ios", "shape": "interface {interface} > description {description}"})
        assert r.status_code == 403, r.status_code
        r = client.post("/v2/saved-plans/approve-shape?list=Lab", headers=hx, data={
            "dialect": "cisco_ios", "shape": "interface {interface} > description {description}"})
        assert r.status_code == 403, r.status_code
        rights.clear()
        r = client.post(f"{base}/approve-shape?list=Lab", headers=hx, data={
            "dialect": "cisco_ios", "shape": "interface {interface} > description {description}"})
        assert r.status_code == 200, r.status_code
        attempts["attempts"] = []
        none = client.get(f"{base}/card?list=Lab", headers=hx).get_data(as_text=True)
        assert "Nothing to save yet" in none, none[:400]
        # Board saved-plans D: a saved action on one of r2's interfaces, its list, its preview,
        # its run and a refusal, the runner's preview and run stood in at their seams.
        from modules.nsot import command_plan as CP
        from modules.nsot import command_plan_run as CR
        from tests.test_saved_plans_v2 import BOUNCE

        def add(doc):
            # An action saved on Lab before C3849, its network its run's (4816fadb).
            doc["plans"][BOUNCE["key"]] = {"key": BOUNCE["key"], "kind": "action",
                                           "name": "Bounce interface", "template": BOUNCE,
                                           "from_run": {"network": "Lab"}}
        S._update(add)
        mp.setattr("modules.nsot.hostvars.read_committed", lambda repo, host: {
            "interfaces": [{"name": "GigabitEthernet0/2"}]})
        mp.setattr(CP, "preview", lambda network, key, values, **kw: {
            "ok": True, "hash": "h-bounce", "title": "Bounce r2 GigabitEthernet0/2",
            "refusals": [], "drawn": {"program": ["interface GigabitEthernet0/2"],
                                      "preconditions": [{"name": "an access port"}],
                                      "verify": [{"name": "connected"}]}})
        mp.setattr(CR, "run", lambda network, key, values, **kw: {"id": kw["run_id"],
                                                                     "state": "done"})
        mp.setattr("modules.nsot.capture_job.start",
                   lambda lst, label, actor, work, **kw: (work("j-1"), "j-1")[1])
        dev = "/v2/saved-plans/device/r2"
        assert "Preview Bounce interface" in client.get(
            f"{dev}/actions?list=Lab", headers=hx).get_data(as_text=True)
        q = f"{dev}/actions?list=Lab&key={BOUNCE['key']}&interface=GigabitEthernet0/2"
        assert "Bound to h-bounce" in client.get(q, headers=hx).get_data(as_text=True)
        with identity.as_ai("assistant"):
            client.get(q, headers=hx)
        r = client.post(f"{dev}/run?list=Lab", headers=hx, data={
            "key": BOUNCE["key"], "interface": "GigabitEthernet0/2", "hash": "h-bounce"})
        assert r.status_code == 200, r.status_code
    finally:
        mp.undo()
        for path in (run_path, shapes, S._path()):
            if _os.path.exists(path):
                _os.remove(path)


def _fixes(client, _lab, _mp):
    """Troubleshooting › Fixes and a saved fix's page (C3849; boards fixes-list,
    fix-bpdu-guard and fix-manual-controls) in the states their loops draw: the fix saved in
    Dry run from a verified recovery on r3 (tests/test_saved_plans.py's match and fills, as
    `_saved_plans` saves it), then run once by a person (its run record, the runner's shape),
    and a second version kept (the store's own version entry, its lines a minimal edit);
    its list, its page (its record, versions and changes), Run… on the open incident it
    matches and on a chosen port, Edit…, and New fix… with a condition and a provisional
    line. s1's committed intent (tests/fixtures/committed/s1.yml, the host's file) stands in
    for r3's, so r3 has access ports; the incident's readers are stood in as `_saved_plans`
    stands them in. The runs and the store are removed after."""
    import os as _os

    import pytest
    import yaml

    from modules import config
    from modules import problem as P
    from modules.nsot import command_plan as CP
    from modules.nsot import privileged, reads
    from modules.nsot import saved_plans as S
    from tests.test_saved_plans import BPDU, FILLS, MATCH

    hx = {"HX-Request": "true"}
    mp = pytest.MonkeyPatch()
    mp.setattr("modules.config.list_data_path", config.get_list_data_dir)
    with open(_os.path.join(ROOT, "tests", "fixtures", "committed", "s1.yml"),
              encoding="utf-8") as fh:
        s1 = yaml.safe_load(fh)
    prob = P.Problem(**dict(BPDU.as_dict(), device="r3", object="Gi1/0"))
    inc = "hi-0f1e2d3c"
    rec = {"id": reads.new_id(), "list": "Lab", "device": "r3", "key": "errdisable-recover",
           "kind": "command_plan", "state": "done", "outcome": "done", "actor": "a person",
           "at": "2026-11-15T10:00:00Z", "title": "Recover r3 Gi1/0, err-disabled by bpduguard",
           "params": {"device": "r3", "interface": "GigabitEthernet1/0", "cause": "bpduguard"}}
    key = "fix-bpdu-guard-recovery"
    ran = dict(rec, id=reads.new_id(), key=key, at="2026-11-16T10:00:00Z")
    folder = _os.path.join(config.get_list_data_dir("Lab"), "privileged")
    try:
        privileged.record("Lab", rec)
        privileged.record("Lab", ran)
        S.save_script("Lab", run_id=rec["id"], name="BPDU guard recovery", match=MATCH,
                      fills=FILLS, dry_run=True, actor="person@example.invalid",
                      actor_verified="access", person=True)

        def second(doc):
            e = doc["plans"][key]
            v1 = S.versions(e)[0]
            t = dict(v1["template"], steps=[
                dict(st, commands=list(st["commands"]) + [" description recovered"])
                if st.get("mode") == "config" else st
                for st in v1["template"].get("steps") or []])
            # As `saved_plans.edit_fix` keeps a new version (its words and shape).
            e["versions"] = [v1, {"version": 2, "digest": CP.parse(t).digest,
                                  "at": "2026-11-17T10:00:00Z", "by": "person@example.invalid",
                                  "why": "commands, checks or verify changed", "template": t}]
            e["template"] = t
        S._update(second)
        mp.setattr("modules.neighbours.committed_intents_of", lambda name: ({"r3": s1}, ""))
        mp.setattr(S, "_incidents_problems", lambda network: [(inc, prob)])
        mp.setattr(S, "incident_problems", lambda network, closed=False: [
            ({"id": inc, "device": "r3", "state": "watching",
              "opened_at": "2026-11-18T10:00:00Z"}, prob)])
        mp.setattr("modules.incident_page.resolve", lambda network, iid: {
            "found": "page", "incident": {"id": iid, "device": "r3", "state": "watching"},
            "entry": {}, "decisions": []})
        mp.setattr(P, "classify", lambda found: prob)
        listed = client.get("/v2/fixes?list=Lab").get_data(as_text=True)
        assert f'data-fix="{key}"' in listed, listed[:400]
        page = client.get(f"/v2/fixes/{key}?list=Lab").get_data(as_text=True)
        assert "Versions, each kept" in page and "Open the run" in page, page[:400]
        # How it runs' sharing (C3849), pressed both ways; its page on another network.
        for to, words in (("every", "Stop sharing"), ("own", "Share with every network")):
            r = client.post(f"/v2/fixes/{key}/share?list=Lab", headers=hx, data={"to": to})
            assert r.status_code == 200 and words in r.get_data(as_text=True), to
        for q in ("", "&port=1"):
            r = client.get(f"/v2/fixes/{key}/run?list=Lab{q}", headers=hx)
            assert r.status_code == 200 and "Run this fix" in r.get_data(as_text=True), q
        r = client.get(f"/v2/fixes/{key}/edit?list=Lab", headers=hx)
        assert r.status_code == 200 and "fix-form-edit" in r.get_data(as_text=True)
        r = client.get("/v2/fixes/new", headers=hx, query_string={
            "list": "Lab", "drafted": "1", "name": "Describe the port", "condition":
            "err_disabled", "n": "1", "l0": "__other__", "o0": "description recovered"})
        assert r.status_code == 200 and "fix-form-new" in r.get_data(as_text=True)
    finally:
        mp.undo()
        for path in (_os.path.join(folder, f"{rec['id']}.json"),
                     _os.path.join(folder, f"{ran['id']}.json"), S._path()):
            if _os.path.exists(path):
                _os.remove(path)


def _resubscribe(client, _lab, _mp):
    """C2838: a lost telemetry stream's Re-subscribe card on r3, in each state it draws: the
    preview (r2's real intent standing in for r3's: its two subscriptions), one of them
    unticked (the sharing notice), none ticked, a refused plan, a
    run's result, a receiver left removed with Re-add the receiver, and a run still going. The
    operation's sources are tests/test_heal_resubscribe.py's box and reads, for this provider
    alone; its records are removed after."""
    import os as _os

    import pytest

    from modules import config
    from modules.nsot import capture_job, privileged
    from tests import test_heal_resubscribe as T

    hx = {"HX-Request": "true"}
    mp = pytest.MonkeyPatch()
    folder = _os.path.join(config.get_list_data_dir("Lab"), "privileged")
    # The lab points `get_list_data_dir` (where a run's record is written) at its folder and
    # leaves `list_data_path` (where the card reads it) on the store; one folder here, as on
    # a host.
    mp.setattr("modules.config.list_data_path", config.get_list_data_dir)
    had = set(_os.listdir(folder)) if _os.path.isdir(folder) else set()
    jobs_before = set(capture_job._jobs)

    def lab_src(**kw):
        src = T.Src(**kw)
        src.device = lambda h: dict(T.DEV, hostname="r3") if h == "r3" else {}
        src._intents["r3"] = src._intents["r2"]
        return src

    state = {"src": lab_src()}
    try:
        mp.setattr("modules.heal.resubscribe.Sources", lambda net, **kw: state["src"])
        mp.setattr("modules.commands.run_device_command",
                   lambda conn, c, read_timeout=None: conn.answer(c))
        base = "/v2/device/r3/resubscribe"

        def drawn(query):
            """The card for *query*: its text, each subscription's hash and the selection's."""
            text = client.get(f"{base}?list=Lab&{query}", headers=hx).get_data(as_text=True)
            program = re.search(r'hx-vals=\'\{"program": "([0-9a-f]{16})"\}\'', text)
            return (text, dict(re.findall(r'name="hash::(\d+)" value="([0-9a-f]{16})"', text)),
                    program.group(1) if program else "")

        body, hashes, program = drawn("subs=101,102")
        assert set(hashes) == {"101", "102"} and program, "the card offers no run"
        assert client.get(f"{base}?list=Lab&subs=999", headers=hx).status_code == 200
        # One unticked: the card drawn again for that selection, saying the one left out
        # shares its receiver; and none ticked.
        one, _h, _p = drawn("subs=101,102&picked=1&sub=101")
        assert "Subscription 102 is not ticked" in one, one[:400]
        none, _h, _p = drawn("subs=101,102&picked=1")
        assert "Nothing is ticked" in none, none[:400]
        r = client.post(f"{base}/confirm?list=Lab", headers=hx, data={
            "sub": ["101", "102"], "reason": T.REASON, "subs": "101,102", "picked": "1",
            "program": program, "previewed": "101,102",
            **{f"hash::{s}": h for s, h in hashes.items()}})
        assert r.status_code == 200, r.status_code
        run = re.search(r"run=([0-9TZ]+-[0-9a-f]{32})", r.get_data(as_text=True))
        job = re.search(r"job=([0-9a-f]{32})", r.get_data(as_text=True))
        if job:
            capture_job.wait(job.group(1), 10)
        if run:
            done = client.get(f"{base}?list=Lab&subs=101,102&run={run.group(1)}",
                              headers=hx).get_data(as_text=True)
            assert "Re-subscribed" in done, done[:400]
        # A run whose stream did not come back: its result names the step it failed at, and
        # what that step read sits under it, closed. Its record is then given the reads a
        # verify keeps once they are written to it (the shape agreed with the build that
        # writes them: one per check a round), so the closed list of reads is drawn too.
        state["src"] = lab_src(series=T.seq([T.ABSENT]))
        _body, hashes, program = drawn("subs=101")
        r = client.post(f"{base}/confirm?list=Lab", headers=hx, data={
            "sub": ["101"], "reason": T.REASON, "subs": "101", "picked": "1",
            "program": program, "previewed": "101", "hash::101": hashes["101"]})
        run = re.search(r"run=([0-9TZ]+-[0-9a-f]{32})", r.get_data(as_text=True))
        job = re.search(r"job=([0-9a-f]{32})", r.get_data(as_text=True))
        if job:
            capture_job.wait(job.group(1), 10)
        if run:
            rec = privileged.get("Lab", run.group(1))
            for s in rec["steps"]:
                if s["step"] == "verify":
                    s["reads"] = [{"at": s["at"], "check": check, "result": result,
                                   "command": f"the {check} read", "read_id": f"r-{n}",
                                   "words": (s.get("checks") or {}).get(check, {}).get(
                                       "words", "")}
                                  for n, (check, result) in enumerate(
                                      (("device", "pass"), ("stream", "fail"),
                                       ("collector", "fail")))]
            privileged.record("Lab", rec)
            failed = client.get(f"{base}?list=Lab&subs=101&run={run.group(1)}",
                                headers=hx).get_data(as_text=True)
            assert "What it read" in failed and "The 3 reads" in failed, failed[:400]
            # C3087's card half: each read the engine kept links its stored answer.
            assert 'href="/v2/show-commands/run/r-1?list=Lab"' in failed, failed[:400]
            # C3087: History's row of that run opens its verify step's newest stored read.
            # Filtered to its kind: the walk's other records share its second and fill the
            # newest page (C1280: they are all Lab's now its folder is one folder).
            hist = client.get("/v2/history?list=Lab&since=&kind=privileged").get_data(
                as_text=True)
            assert "Open the verify step's last read" in hist, hist[:400]
        # A receiver the run left removed: the danger and Re-add the receiver lead the card.
        state["src"] = lab_src(box=T.Box(readd_fails=2))
        _body, hashes, program = drawn("subs=101")
        r = client.post(f"{base}/confirm?list=Lab", headers=hx, data={
            "sub": ["101"], "reason": T.REASON, "subs": "101", "picked": "1",
            "program": program, "previewed": "101", "hash::101": hashes["101"]})
        job = re.search(r"job=([0-9a-f]{32})", r.get_data(as_text=True))
        if job:
            capture_job.wait(job.group(1), 10)
        removed = client.get(f"{base}?list=Lab&subs=101", headers=hx).get_data(as_text=True)
        assert "is removed." in removed, removed[:400]
        # A run whose record says running with no job to read: still going while a
        # re-subscribe holds r3 (another process's), and STOPPED once nothing does.
        from modules.nsot import device_ops
        rec = {"id": "20261110T000000000000Z-" + "0" * 32, "list": "Lab", "device": "r3",
               "key": "telemetry-resubscribe", "state": "running", "outcome": "running",
               "started_at": 1.0, "config_change": True}
        privileged.record("Lab", rec)
        with device_ops.hold("Lab", "r3", "telemetry re-subscribe", "operator@example.com"):
            going = client.get(f"{base}?list=Lab&subs=101&run={rec['id']}", headers=hx)
            assert "Re-subscribing on r3" in going.get_data(as_text=True)
        stopped = client.get(f"{base}?list=Lab&subs=101&run={rec['id']}", headers=hx)
        assert "This run stopped before it recorded an outcome" in stopped.get_data(as_text=True)
    finally:
        mp.undo()
        if _os.path.isdir(folder):
            for name in set(_os.listdir(folder)) - had:
                _os.remove(_os.path.join(folder, name))
        # Its jobs are forgotten with its records: a kept one would reopen its card on r3's
        # page, and list it in the In progress chip, for every provider after this one.
        for kept in set(capture_job._jobs) - jobs_before:
            capture_job._jobs.pop(kept, None)


def _collector_sessions(client, _lab, _mp):
    """A device's collector sessions on its Monitoring tab (C3720), a session standing: r2's
    real intent (tests/test_heal_diagnose.py's `fleet`, its receiver and Gi2 moved to the
    documentation range as tests/test_heal_diagnose_stream.py's `at_collector` does) standing
    in for r3's committed intent (the walk's lab has no r2), read through the REAL reader (`diagnose_stream.read_collector`) on the
    kernel tables and socket diagnostics captured on the development laptop
    (tests/fixtures/diagnose/collector/: tcp, tcp6, if_inet6, fib_trie and ss_tni_4.txt) in
    place of this host's /proc and `ss`. Its patches and its tables are undone after."""
    import pathlib
    import shutil as _shutil
    import tempfile

    import pytest

    from modules.heal import diagnose_stream as DS
    from tests import test_heal_diagnose_stream as T
    from tests.test_heal_diagnose import fleet

    _model, intents = fleet(T.at_collector())
    tmp = tempfile.mkdtemp(prefix="nmas-collector-")
    root = T.proc(pathlib.Path(tmp))
    with open(f"{T.COLLECTOR}/ss_tni_4.txt", encoding="utf-8") as fh:
        ss4 = fh.read()
    real = DS.read_collector
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr("modules.neighbours.committed_intents_of",
                   lambda name: ({"r3": intents["r2"]}, ""))
        mp.setattr(DS, "read_collector", lambda address, port, sources, proc=None, ss=None:
                   real(address, port, sources, proc=root, ss=lambda _p: (ss4, "")))
        # The collector's own log (C3836): its service as measured, and one journal line
        # through the real parser and mask in place of this host's journalctl.
        mp.setattr(DS, "collector_unit", lambda address, port: {"unit": "telegraf.service",
                                                                 "why": ""})
        journal = DS.collector_journal
        mp.setattr(DS, "collector_journal", lambda unit, since, **kw: journal(
            unit, since, run=lambda argv: (0, "1796200000.250000 telegraf[812]: I! Loaded "
                                              "inputs: cisco_telemetry_mdt\n", ""), **kw))
        r = client.get("/v2/device/r3/collector?list=Lab", headers={"HX-Request": "true"})
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "192.0.2.6 port 60235" in body, body[:400]
        assert 'data-log="read"' in body and "Loaded inputs" in body
    finally:
        mp.undo()
        _shutil.rmtree(tmp, ignore_errors=True)


def _heal_run(client, _lab, _mp):
    """A self-healing run's card on r3's page (`heal.run_card`, the operator, 2026-11-11), in
    each state its own route draws (the page's reopening of it is tests/test_run_outcomes.py's):
    running (its job held by this provider), its outcome with the steps taken (a real act's
    recorded result,
    tests/fixtures/heal_run/rolled_back.json: edge-b's heal of an added route, rolled back,
    captured from tests/test_heal_act.py's act), a job that raised, and one this server does
    not hold. Its jobs are forgotten after."""
    import json as _json
    import os as _os
    import threading

    from modules.nsot import capture_job

    with open(_os.path.join(_os.path.dirname(__file__), "fixtures", "heal_run",
                            "rolled_back.json"), encoding="utf-8") as fh:
        result = _json.load(fh)
    gate, applying = threading.Event(), threading.Event()
    before = set(capture_job._jobs)

    def start(work):
        return capture_job.start("Lab", "healing r3", "admin@example.com", work, kind="heal",
                                 device="r3", card="heal_run", actor_kind="policy")

    def waits(_job):
        # Running, it is at its Apply, holding r3 as the deploy does (C3160: the deploy's
        # stages drawn inside Apply): its recorded steps up to it, the fixture's own.
        from modules import op_progress
        from modules.heal import act
        from modules.nsot import device_ops
        op_progress.attach(act.STEPS, list(result["steps"][:6]),
                           run=result.get("decision") or "")
        with device_ops.hold("Lab", "r3", "deploy", "admin@example.com",
                             detail="heal to intent"):
            device_ops.note("pre_snapshot")
            device_ops.note("deploy")
            applying.set()
            gate.wait(10)
        return {"ok": True, "result": result}

    def raises(_job):
        raise RuntimeError("the session closed")

    try:
        job = start(waits)
        url = f"/v2/device/r3/heal/job/{job}?back=overview&list=Lab"
        assert applying.wait(10), "the run never reached its Apply"
        going = client.get(url).get_data(as_text=True)
        assert "Self-healing is running on r3" in going, going[:300]
        assert 'class="run-sub"' in going, "the deploy's stages inside Apply"
        gate.set()
        assert capture_job.wait(job, 10)
        done = client.get(url).get_data(as_text=True)
        assert 'class="run-stages"' in done and 'data-lead="apply"' in done, done[:300]
        bad = start(raises)
        assert capture_job.wait(bad, 10)
        raised = client.get(f"/v2/device/r3/heal/job/{bad}?back=overview&list=Lab")
        assert "Its job raised" in raised.get_data(as_text=True), raised.status_code
        gone = client.get(f"/v2/device/r3/heal/job/{'0' * 32}?back=overview&list=Lab")
        assert "Not known here" in gone.get_data(as_text=True), gone.status_code
    finally:
        gate.set()
        for kept in set(capture_job._jobs) - before:
            capture_job._jobs.pop(kept, None)


def _heal_proposal(client, _lab, _mp):
    """Board H, artboard E (H9): a self-healing proposal's Needs attention row and its card, in
    each state the card draws: the proposal confirmable, a refusal in place (the reason typed
    kept, an unmeasured reset's refusal beside it), approved, declined, and no longer held. The
    decision store and propose's reads and writes are planted for this provider alone (the
    store's writers are tests/test_heal_proposal_v2.py's), then undone."""
    import time as _time

    import pytest

    from modules.heal import decisions as HD
    from modules.heal import propose as P

    hx = {"HX-Request": "true"}
    net, did, host = "Lab", "hd-0123456789ab", "r3"
    d = {"id": did, "row": "decision", "outcome": "propose", "device": host,
         "epoch": _time.time() - 540, "kind": "process_reset", "tier": 2, "mode": "dry_run",
         "program_hash": "0123456789abcdef", "words": "a fix that needs a person: "
         "process_reset (Tier 2)", "units": [{"words": "a fix that takes effect only through a "
                                             "process reset (Tier 2): set 1 line(s) in router "
                                             "ospf 1"}]}
    reset = {"key": "clear-ospf-process", "label": "reset the OSPF process",
             "command": "clear ip ospf 1 process", "read": "show ip ospf neighbor",
             "affects": "every OSPF adjacency of process 1 on r3 drops and forms again",
             "not_doing": "the reset changes no configuration",
             "rollback": "a reset cannot be undone", "bound_s": 100,
             "measured": {"device": "r2", "at": "2026-11-10T00:00:00Z"},
             "refused": ""}
    view = {"network": net, "decision": did, "incident": "hi-0123456789", "device": host,
            "platform": "cisco_iosxe", "kind": "process_reset",
            "kind_words": "a fix that takes effect only through a process reset", "tier": 2,
            "units": [d["units"][0]["words"]], "program": ["router ospf 1",
                                                           " router-id 192.0.2.16"],
            "program_hash": d["program_hash"], "reset": reset,
            "lines": ["router ospf 1", " router-id 192.0.2.16", reset["command"]],
            "hash": "fedcba9876543210", "refusals": [], "confirmable": True,
            "person": "lab (vty0), 18:02", "policy": {"fingerprint": "pol-3f9c2a81",
                                                      "by": "v2-context", "reason": "dry run"},
            "triggers": ["r3 logged a configuration change from vty0 by lab"],
            "words": d["words"], "at": "2026-11-04T18:12:30Z", "steps": [w for _k, w in P.STEPS]}
    # C2817, C2823: the card's plain words, the cause facts first with a labelled hypothesis,
    # and a check Mercury does not make yet ("can't tell").
    cause = {"facts": [
        {"text": "r3's configuration was changed outside Mercury (the line names the account "
                 "lab on vty0): in router ospf 1, “router-id 192.0.2.13” was changed to "
                 "“router-id 192.0.2.14”", "at": "2026-11-04T18:02:00Z", "epoch": 1.0,
         "kind": "config_change"},
        {"text": "r3 logged a duplicate OSPF router-id 192.0.2.14", "at": "2026-11-04T18:03:00Z",
         "epoch": 2.0, "kind": "duplicate_router_id"},
        {"text": "the alert “Telemetry lost” fired on r7", "at": "2026-11-04T18:04:00Z",
         "epoch": 3.0, "kind": "telemetry"}],
        "hypothesis": {"label": "Likely cause (a hypothesis, not checked)",
                       "text": "r3's router-id is now 192.0.2.14, which r4 also uses: two "
                               "routers with one router-id cannot peer",
                       "at": "2026-11-04T18:03:00Z"}}
    d.update(cause=cause, headline="r3: in router ospf 1, “router-id 192.0.2.13” was changed "
             "to “router-id 192.0.2.14”. Mercury has a fix that restarts OSPF on r3: it needs "
             "your decision", outcome_words="Mercury proposes a fix (Tier 2)")
    reset["settle_s"] = 6
    from modules.heal import said as SAID
    view.update(headline=d["headline"], cause=SAID.drawn(cause), outcome_words=d["outcome_words"],
                fix="set “router-id 192.0.2.14” back to “router-id 192.0.2.13” in router ospf 1",
                checks=[("the lines sent are read back on r3", "checked"),
                        ("the alert “Telemetry lost” fired on r7: Mercury does not read this "
                         "again yet", "cant_tell")],
                if_not="r3 keeps the change", reason_needed=False)
    # A dry-run record attached to r3's drift row brings its Right / Wrong there (C2817).
    would = {"id": "hd-0123456789ac", "row": "decision", "outcome": "would_heal",
             "device": host, "epoch": _time.time() - 300, "kind": "missing_line", "tier": 1,
             "mode": "dry_run", "program_hash": "0123456789abcdee", "words": "would heal",
             "headline": "r3: “logging host 192.0.2.10” was removed from the global "
                         "configuration. Mercury would have put it back itself, but Lab is "
                         "watching only (dry run), so nothing was sent", "cause": cause,
             "units": []}
    # H17 (artboard E's insert): Mercury's diagnosis, run before the proposal was offered, on
    # the card; and on a can't-fix row of the same network, under "Mercury's diagnosis".
    from modules.heal import auto_diagnose as AD
    from modules.heal import steplog as SL
    diag = _adjacency_diagnosis("hi-0123456789")
    view["diagnosis"] = AD.drawn(net, "hi-0123456789", host, d=diag)
    entry = {"incident": "hi-0123456780", "device": host, "network": net, "decisions": [],
             "steps": [{"step": "decide", "result": "cant_fix", "words": "physical"}],
             "program": [], "program_hash": "", "records": {}, "outcome": "cant_fix",
             "words": "self-healing will not fix it: physical (Tier 3)", "mode": "dry_run",
             "kind": "physical", "tier": 3, "epoch": _time.time() - 120,
             "diagnosis": dict(diag, incident="hi-0123456780")}
    refused = dict(view, confirmable=False, reset=dict(reset, measured={}, bound_s=None,
                                                       refused="not measured"),
                   refusals=["`clear ip ospf 1 process` is not measured on IOS-XE"])
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(HD, "decisions", lambda n, **kw: [d, would] if n == net else [])
        mp.setattr(SL, "incidents", lambda n, device="", **kw: (
            {"state": "ok", "entries": [entry], "error": ""} if n == net else
            {"state": "absent", "entries": [], "error": ""}))
        state = {"v": view}

        def read(n, i, **_kw):
            if i != did:
                raise P.Refused(f"no heal decision {i} is held for {n}")
            return state["v"]
        mp.setattr(P, "view", read)
        r = client.get(f"/v2/attention?list={net}")
        assert r.status_code == 200 and "Review the fix" in r.get_data(as_text=True)
        assert "Mercury&#39;s diagnosis" in r.get_data(as_text=True) or \
            "Mercury's diagnosis" in r.get_data(as_text=True)
        base = f"/v2/network/{net}/heal/proposal/{did}"
        assert client.get(base, headers=hx).status_code == 200
        # C2839: a security control's proposal, its two answers and its lines (masked).
        state["v"] = dict(view, kind="security_control", reset=None, security={
            "lines": [" ip ospf authentication message-digest",
                      " ip ospf message-digest-key 1 md5 <redacted:ospf_key>"],
            "remove_words": "Remove it (back to intent): the program below, sent as you once "
                            "approved by its hash with a reason",
            "keep_words": "Keep it: add it to intent: open the intent editor"})
        secure = client.get(base, headers=hx).get_data(as_text=True)
        assert "Remove it (back to intent)" in secure and "Keep it: add it to intent" in secure
        from modules import attention as A

        def drift_source():
            return A.source_result("drift", "Drift", read_at=_time.time(), took_ms=0, rows=[
                A.row(source="drift", kind="drifted", key=f"{net}:drifted:{host}",
                      what=f"{host} has drifted from its saved config", cause="2 lines differ",
                      action={"label": "Capture it, or put it back", "open": "drift",
                              "device": host, "list": net},
                      level="danger", devices=[host])])
        mp.setattr(A, "SOURCES", [drift_source, A.heal_source])
        attached = client.get(f"/v2/attention?list={net}").get_data(as_text=True)
        assert f'id="heal-mark-{would["id"]}"' in attached
        mp.undo()
        mp.setattr(HD, "decisions", lambda n, **kw: [d, would] if n == net else [])
        mp.setattr(SL, "incidents", lambda n, device="", **kw: (
            {"state": "ok", "entries": [entry], "error": ""} if n == net else
            {"state": "absent", "entries": [], "error": ""}))
        mp.setattr(P, "view", read)
        state["v"] = refused

        def no(*_a, **_kw):
            raise P.Refused("not approved: the proposal is not the one you confirmed (confirmed "
                            "fedcba9876543210, now 0000000000000000)")
        mp.setattr(P, "approve", no)
        assert client.post(base + "/approve", data={"hash": view["hash"], "reason": "the lab's "
                           "drill now"}, headers=hx).status_code == 409
        mp.setattr(P, "approve", lambda n, i, **kw: {"ok": True, "network": n, "decision": i,
                                                     "device": host, "job": "j-1",
                                                     "hash": view["hash"]})
        assert client.post(base + "/approve", data={"hash": view["hash"], "reason": "the lab's "
                           "drill now"}, headers=hx).status_code == 200
        mp.setattr(P, "decline", lambda n, i, **kw: {
            "ok": True, "network": n, "decision": i, "device": host, "outcome": "declined",
            "words": "declined by v2-context: not during the lab", "sent": False,
            "steps": [{"step": "take", "result": "ok", "words": "taken to decline it"},
                      {"step": "record", "result": "declined", "words": "nothing was sent"}],
            "records": {"approval": "declined by v2-context (access)", "step_log": "written"}})
        assert client.post(base + "/decline", data={"reason": "not during the lab"},
                           headers=hx).status_code == 200
        gone = client.get(f"/v2/network/{net}/heal/proposal/hd-000000000000", headers=hx)
        assert gone.status_code == 404
    finally:
        mp.undo()


def _sdn_switches(client, _lab, _mp):
    """SDN › Switches (board lab9-sdn artboard A; Lab 9 Objective 2, C2902) on Lab: the lab's
    NSOT export (tests/fixtures/nsot_export/lab9_records.json, built by `export.build`) as Lab's
    committed one, the SDN reader's switch list holding one Arista, OVS's datapath 3 and one
    datapath no switch carries, a verified and a rolled-back configuration recorded, and an
    Arista capture to confirm against: the tab and its region (every group, the unknown
    datapath, a template's captures), the templates card's preview and a refused one, the
    configure preview (a switch planned, one on a draft template) and its result (one verified,
    one rolled back, each with what it was built from and each value before and after) and a
    refused confirm, the empty slot and Verify now's answer; and History's SDN rows, where the
    verified configuration's record keeps its source and its changes. The plans
    and applies are the operation's answers as recorded (`openflow_config.plan` and `apply`
    replaced: no switch is reached here; tests/test_openflow_vendor.py runs them for real)."""
    import pytest

    from modules.nsot import export as X
    from modules.sdn import openflow_config as OC
    from tests.test_openflow_golden import _records, fake_netbox
    # Configure from NetBox…'s preview and confirm are jobs (C3082): each is drawn as its
    # job's route draws it once it ended, and its waiting card first.
    from tests.test_sdn_switches_v2 import _through as _sdn_through

    mp = pytest.MonkeyPatch()
    try:
        records = _records()
        get, _calls = fake_netbox(records)
        with pytest.MonkeyPatch.context() as m:
            m.setattr("modules.inventory.source_config.load",
                      lambda name: {"source": "netbox", "filters": {"role": "openflow-switch"}})
            built = X.build("Lab", get=get, version=lambda: records["netbox_version"])
        doc = X.parse(built["bytes"])
        sha = doc["sha256"]
        mp.setattr("modules.nsot.export.read", lambda network, rev="HEAD": {
            "ok": True, "export": doc, "sha256": sha, "error": ""})
        mp.setattr("modules.nsot.export.last_commit", lambda network: {
            "commit": "a1b2c3d4e5", "at": "2026-11-10T02:00:00Z", "actor": "op@example.com"})
        mp.setattr("modules.sdn_page.stored", lambda network: {
            "state": "ok", "value_at": "2026-11-10T03:00:00Z", "failed": "",
            "value": {"controllers": [{"name": "lab-controller", "switches": [
                # The Arista's ports as the reader keeps them (C2686): one up, one whose
                # link is down, one an administrator turned off.
                {"dpid": 2214744208935, "port_desc_error": "", "port_desc": [
                    {"port_no": 18, "name": "Ethernet18", "link_up": True, "admin_up": True},
                    {"port_no": 19, "name": "Ethernet19", "link_up": False, "admin_up": True},
                    {"port_no": 20, "name": "Ethernet20", "link_up": False,
                     "admin_up": False}]},
                {"dpid": 3}, {"dpid": 999}]}]}})
        # What a plan was built from and what it changes, as `openflow_config` keeps them.
        source = {"export_sha256": sha, "export_commit": "a1b2c3d4e5" * 4, "origins": [
            {"value": "controller", "is": "192.0.2.1:6653",
             "from": "NetBox Service 'openflow' on controller (its device's primary IPv4 "
                     "address)"},
            {"value": "ports", "is": "Ethernet18, Ethernet19",
             "from": "interfaces tagged openflow"}]}
        changes = [{"value": "enabled", "before": "no", "after": "yes"}]
        rows = [{"kind": "operation", "id": "ofcfg-1", "at": "2026-11-10T02:10:00Z",
                 "actor": "op@example.com", "outcome": "verified", "export_sha256": sha,
                 "dpid_hex": "00000203a90ab627", "sent": [{"lines": 2}], "source": source,
                 "changes": changes, "verify": {"seconds": 2.1, "checks": [
                     {"name": "x", "state": "pass", "words": "reads as the program sets it"}]},
                 "response": {"kind": "openflow_config", "device": "arista-sw1"}},
                {"kind": "operation", "id": "ofcfg-2", "at": "2026-11-10T02:12:00Z",
                 "actor": "op@example.com", "outcome": "rolled_back", "export_sha256": "f" * 64,
                 "error": "Verify failed", "verify": {"checks": []},
                 "response": {"kind": "openflow_config", "device": "procurve-sw"}},
                # A configuration that held, made from an earlier export whose openflow
                # Service was at another address: NetBox changed since, and the row names
                # the value before and after (the operator, the Lab 9 sitting, 2026-11-10).
                {"kind": "operation", "id": "ofcfg-3", "at": "2026-11-10T02:14:00Z",
                 "actor": "op@example.com", "outcome": "verified", "export_sha256": "e" * 64,
                 "source": {"export_sha256": "e" * 64, "export_commit": "b2c3d4e5f6" * 4,
                            "origins": [{"value": "controller", "is": "192.0.2.9:6653",
                                         "from": "NetBox Service 'openflow' on controller"}]},
                 "verify": {"checks": []},
                 "response": {"kind": "openflow_config", "device": "arista-sw2"}}]
        mp.setattr("modules.sdn.flow_intent.operations",
                   lambda network: {"state": "ok", "rows": rows, "error": ""})
        capture = {"name": "arista-sw1/show_running-config/20261110T020000Z",
                   "device": "arista-sw1", "driver": "arista_eos", "family": "Arista EOS",
                   "command": "show running-config", "run": "20261110T020000Z",
                   "at": "2026-11-10T02:00:00Z", "sha256": "9ab0" * 16, "cut": False,
                   "archived": False, "text": "openflow\n   no shutdown\n"}
        mp.setattr("modules.discovery.captures",
                   lambda network, device="", limit=200: {"captures": [capture],
                                                          "unreadable": []})
        mp.setattr("modules.discovery.capture", lambda network, name: dict(capture))
        # Devices' own part about the same switches (C1989): the one no device carries.
        from types import SimpleNamespace
        with pytest.MonkeyPatch.context() as m:
            m.setattr("modules.nsot.listref.active",
                      lambda: SimpleNamespace(name="Lab", csv_path="", repo_dir=""))
            part = client.get("/v2/devices/reported").get_data(as_text=True)
        assert 'data-key="dpid-00000000000003e7"' in part, part[:600]
        base = "/v2/sdn/switches"
        page = client.get(f"{base}?list=Lab").get_data(as_text=True)
        assert 'data-state="differs"' in page and "00000000000003e7" in page
        assert 'data-state="netbox_changed"' in page and "192.0.2.9:6653 → " in page
        assert 'data-ports="read"' in page and ">Ethernet19</span> (OpenFlow)" in page
        assert client.get(f"{base}/view?list=Lab&q=arista").status_code == 200
        assert "Confirm arista_eos against" in client.post(f"{base}/template/preview", data={
            "list": "Lab", "template": "arista_eos", "capture": capture["name"]}).get_data(
                as_text=True)
        assert client.post(f"{base}/template/preview", data={
            "list": "Lab", "template": "nosuch", "capture": capture["name"]}).status_code == 409

        def planned(network, device, **kw):
            confirmed = device == "arista-sw1"
            return {"ok": True, "device": device, "template": "arista_eos",
                    "family": "Arista EOS", "program": ["openflow", "   no shutdown"],
                    # Each line with why it is there, and each port taken (C2780).
                    "lines": [{"text": "openflow", "why": "the switch's OpenFlow section"}],
                    "takes": [{"port": "Ethernet18", "why": "tagged openflow in NetBox"}],
                    "undo": ["no openflow"], "hash": "a" * 64,
                    "export_sha256": sha, "different": ["enabled: wanted True"],
                    "changes": changes, "source": source,
                    "unchanged": False, "defaults": ["openflow.fail_mode secure"],
                    "excluded": ["Management1 is the management interface (mgmt_only): "
                                 "excluded from OpenFlow"], "version": "4.17.0F",
                    "verify_also": ["the switch's own show openflow lists the program's bound "
                                    "interfaces"],
                    "values": {}, "status": {"status": "confirmed" if confirmed else "draft",
                                             "why": "" if confirmed else "Lab has not "
                                                                        "confirmed it"}}
        mp.setattr(OC, "plan", planned)
        preview = _sdn_through(client, f"{base}/configure/preview", data={
            "list": "Lab", "device": ["arista-sw1", "arista-sw2"]}).get_data(as_text=True)
        assert "Configure OpenFlow on 1 switch" in preview and "Not sent" in preview
        assert "the switch's OpenFlow section" in unescape(preview) and \
            "(tagged openflow in NetBox)" in preview

        def applied(network, device, h, **kw):
            ok = device == "arista-sw1"
            return {"outcome": "verified" if ok else "rolled_back", "id": f"ofcfg-{device}",
                    "error": "" if ok else "Verify failed: not in the switch list",
                    "sent": [{"lines": 2}], "saved": False, "save_words": OC.NOT_SAVED,
                    "plan": {"program": ["openflow", "   no shutdown"], "unchanged": False,
                             "changes": changes, "source": source},
                    "verify": {"seconds": 2.1, "at": "2026-11-10T02:10:00Z",
                               "dpid": "00000203a90ab627",
                               "checks": [{"name": "x", "state": "pass" if ok else "fail",
                                           "words": "the read-back"}]},
                    "rollback": {} if ok else {"ran": True, "ok": True,
                                               "words": "reads as it did before"},
                    "record": {"ok": True}}
        mp.setattr(OC, "apply", applied)
        from modules import sdn_switches_page as SP
        pairs = [("arista-sw1", "a" * 64), ("procurve-sw", "b" * 64)]
        done = _sdn_through(client, f"{base}/configure/confirm", data={
            "list": "Lab", "hash": SP.batch_hash([{"device": d, "hash": h} for d, h in pairs]),
            "plan": [f"{d}={h}" for d, h in pairs]}).get_data(as_text=True)
        assert "Configured 1 of 2" in done and "Built from" in done
        assert client.post(f"{base}/configure/confirm", data={
            "list": "Lab", "hash": "0" * 64, "plan": ["arista-sw1=" + "a" * 64]}).status_code == 409
        # History's row for the verified configuration: its source and its changes drawn. Two
        # kinds chosen, so the rows are these alone and the page's states are otherwise the
        # walk's (it filters by no single kind, and no row of its store carries a mark). All
        # time (``since=``): the planted rows are dated 2026-11-10 and the page's default
        # window is the last 7 days of the wall clock, so from 2026-11-17 they fell out of it.
        history = client.get("/v2/history?list=Lab&kind=sdn&kind=controller_deploy&since=")\
            .get_data(as_text=True)
        assert "OpenFlow configuration on arista-sw1" in history and "Built from" in history
        assert client.get(f"{base}/slot?card=template").status_code == 200
        assert client.post(f"{base}/verify", data={"list": "Lab"}).status_code == 409
    finally:
        mp.undo()


def _dhcp_steering(client, _lab, _mp):
    """SDN › Apps' DHCP steering card (C2904; board lab9-sdn B) on Lab, with tests/
    test_dhcp_steer.py's Lab 9 export (its router, Service dhcp and two end hosts) and five
    switches on a fake Ryu through one saved connection: at rest, Edit settings…, a chosen
    switch's preview and confirm, every switch's (the chosen one's flows kept), a preview with
    nothing to send, one with no protected class owned (its warning), a confirm whose last
    switch does not take its flows (rolled back, the others put back), Remove steering… with a
    flow already gone, and the refusals. Its patches are undone and the connection removed
    before the next provider."""
    import json

    import pytest
    from werkzeug.datastructures import MultiDict

    from modules.nsot import export as X
    from modules.sdn import connections as C
    from modules.sdn import drivers
    from tests.sdn_fakes import FakeRyu
    from tests.test_dhcp_steer import BASE, DPIDS, export_of, lab9_dhcp_records
    from tests.test_dhcp_steer_v2 import confirm_form

    mp = pytest.MonkeyPatch()
    saved = False
    try:
        mp.setattr("modules.inventory.source_config.load",
                   lambda name: {"source": "netbox", "filters": {}})
        held = {"doc": export_of()}
        mp.setattr(X, "read", lambda network, rev="HEAD": {
            "ok": True, "export": held["doc"], "sha256": held["doc"]["sha256"], "error": ""})
        miss = {"table_id": 0, "priority": 0, "cookie": 0, "match": {},
                "actions": [{"type": "OUTPUT", "port": "CONTROLLER"}]}
        fake = FakeRyu(BASE, flows={d: [dict(miss)] for d in DPIDS.values()},
                       dpids=sorted(DPIDS.values()))
        real = drivers.make
        mp.setattr(drivers, "make", lambda kind, connection, **kw: real(
            kind, connection, **dict({"session": fake, "sleep": lambda s: None}, **kw)))
        mp.setattr("modules.sdn.flow_ops.VERIFY_PAUSE", 0)
        C.save_connection("Lab", {"name": "dhcp-ctl", "kind": "ryu", "url": BASE},
                          actor="op@example.com")
        saved = True

        def preview(**form):
            return client.post("/v2/sdn/dhcp/preview", data=dict({"list": "Lab"}, **form))

        assert client.get("/v2/sdn/apps?list=Lab").status_code == 200
        assert client.get("/v2/sdn/dhcp/settings?list=Lab").status_code == 200
        html = preview(scope="chosen", switch="arista-sw2").get_data(as_text=True)
        assert client.post("/v2/sdn/dhcp/confirm", data=confirm_form(html)).status_code == 200
        html = preview(scope="all").get_data(as_text=True)
        assert client.post("/v2/sdn/dhcp/confirm", data=confirm_form(html)).status_code == 200
        assert client.get("/v2/sdn/dhcp/card?list=Lab").status_code == 200
        assert "nothing to send" in preview(scope="all").get_data(as_text=True)
        # Remove steering…, one flow already gone from its switch (its record closed).
        fake.table[5] = [f for f in fake.table[5] if not f.get("cookie")]
        html = client.post("/v2/sdn/dhcp/remove/preview", data={"list": "Lab"}).get_data(
            as_text=True)
        assert client.post("/v2/sdn/dhcp/remove/confirm",
                           data=confirm_form(html)).status_code == 200
        # No protected class owned by the feature: the preview's warning.
        records = lab9_dhcp_records()
        for d in records["devices"]:
            if d["name"] == "rtr":
                d["config_context"] = {}
        held["doc"] = export_of(records)
        assert "no protected class" in preview(scope="all").get_data(as_text=True)
        held["doc"] = export_of()
        # The last switch (ovs1) answers 200 and keeps nothing: rolled back, the rest put back.
        html = preview(scope="all").get_data(as_text=True)
        answer = fake._answer

        def keeps_nothing(method, path, body):
            if method == "POST" and json.loads(body).get("dpid") == 3:
                fake.writes.append((path, body))
                from tests.sdn_fakes import Response
                return Response(200, "", "text/html")
            return answer(method, path, body)

        mp.setattr(fake, "_answer", keeps_nothing)
        assert client.post("/v2/sdn/dhcp/confirm", data=confirm_form(html)).status_code == 200
        mp.setattr(fake, "_answer", answer)
        # A confirm bound to another hash, and the refusals.
        stale = MultiDict([(k, "0" * 64 if k == "hash" else v)
                           for k, v in confirm_form(html).items(multi=True)])
        assert client.post("/v2/sdn/dhcp/confirm", data=stale).status_code == 409
        records = lab9_dhcp_records()
        records["services"] = [s for s in records["services"] if s["name"] != "dhcp"]
        held["doc"] = export_of(records)
        assert client.get("/v2/sdn/apps?list=Lab").status_code == 200
        assert preview(scope="all").status_code == 409
        assert client.post("/v2/sdn/dhcp/remove/preview", data={"list": "Lab"}).status_code == 409
    finally:
        if saved:
            C.remove_connection("Lab", "dhcp-ctl", actor="op@example.com")
        mp.undo()


def _sdn_policies(client, _lab, _mp):
    """SDN › Policies (board lab9-sdn artboard E; Lab 9 Objective B2) on Lab: the Lab 9 world of
    tests/test_sdn_policy_intent.py (its NetBox export with end hosts and the protected DNS and
    DHCP Services, Ryu's captured topology, FakeRyu behind the real Ryu driver), hosted AI
    allowed and the adapter answering each draft as planted: Mercury's question (its buttons),
    an unknown host, an impossible rate limit (its offers) and its Drop instead…, the model's
    question back, a checked policy, its preview and its Send's result, a refused preview, the
    tab with the committed policy listed, then part of it lost, put back, and withdrawn. Its patches and stores are undone after."""
    import json
    import shutil
    import tempfile

    import pytest

    from modules import config, settings_schema
    from modules.ai import anthropic_adapter, calls, gateway
    from modules.nsot import export as X
    from modules.sdn import flow_intent
    from modules.sdn import policy_intent as PI
    from modules.sdn.drivers.base import Connection
    from modules.sdn.drivers.ryu import RyuDriver, host_from_ryu, link_from_ryu
    from tests.sdn_fakes import Clock
    from tests.test_openflow_golden import fake_netbox
    from tests.test_sdn_policy_intent import (BASE, CONN, Fabric, _ryu_capture, _table_miss,
                                              answer, lab9_records, rule)

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-policies-")
    store = os.path.join(config.list_data_path("Lab"), flow_intent.FILE_NAME)
    had_store = os.path.exists(store)
    try:
        records = lab9_records()
        mp.setattr("modules.inventory.source_config.load",
                   lambda name: {"source": "netbox", "filters": {"role": "openflow-switch"}})
        get, _calls = fake_netbox(records)
        built = X.build("Lab", get=get, version=lambda: records["netbox_version"])
        doc = X.parse(built["bytes"])
        mp.setattr(X, "read", lambda network, rev="HEAD": {
            "ok": True, "export": doc, "sha256": doc["sha256"], "error": ""})
        cap = _ryu_capture()
        learned = host_from_ryu({"mac": "02:00:00:00:00:40", "ipv4": ["198.51.100.40"],
                                 "ipv6": [], "port": {"dpid": "0000029625637b84",
                                                      "port_no": "00000011",
                                                      "hw_addr": "02:90:d3:08:55:b3",
                                                      "name": "Ethernet17"}})
        mp.setattr(PI, "_stored_topology", lambda network: {
            "state": "read", "why": "", "controllers": [{
                "name": CONN, "state": "read",
                "switches": [{"dpid": d} for d in cap["switches"]],
                "links": [link_from_ryu(e) for e in cap["links"]], "hosts": [learned]}]})
        fake = Fabric(BASE, flows={d: _table_miss() for d in cap["switches"]},
                      dpids=cap["switches"])
        mp.setattr("modules.sdn.flow_ops._driver", lambda network, name, driver=None: {
            "ok": True, "error": "", "connection": {"name": name, "own_cookies": [0]},
            "driver": RyuDriver(Connection(BASE), session=fake, clock=Clock(),
                                sleep=lambda s: None)})
        mp.setattr("modules.sdn.flow_ops.COUNTER_INTERVAL", 0)
        allowed = {"ai_hosted": {"by": "operator@example.com", "at": "2026-11-09T05:00:00Z",
                                 "reason": "the walk's planted answer"}, "ai_cap_usd_per_day": 1.5}
        real_get = settings_schema.get_setting
        mp.setattr(settings_schema, "get_setting",
                   lambda k, d=None: allowed[k] if k in allowed else real_get(k, d))
        mp.setattr(gateway, "_api_key", lambda: "sk-planted-walk-key-0123456789")
        mp.setattr("modules.ai.controls._key_set", lambda: True)
        mp.setattr(calls, "_path", lambda: os.path.join(folder, "ai_calls.jsonl"))
        planted = {"answer": None}
        mp.setattr(anthropic_adapter, "send", lambda body, key, **kw: anthropic_adapter.Reply(
            status=200, body={"content": [{"type": "text",
                                           "text": json.dumps(planted["answer"])}],
                              "stop_reason": "end_turn",
                              "usage": {"input_tokens": 900, "output_tokens": 120}},
            attempts=1, latency_s=0.3))
        base = "/v2/sdn/policies"

        def draft(words, **extra):
            return client.post(f"{base}/draft", data=dict({"list": "Lab", "words": words},
                                                          **extra)).get_data(as_text=True)

        def hidden(html):
            import re
            from html import unescape
            return {m.group(1): unescape(m.group(2)) for m in re.finditer(
                r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"', html)}
        assert "Describe a policy" in client.get(f"{base}?list=Lab").get_data(as_text=True)
        assert "Which db?" in draft("block h1 from the db on tcp 5432")
        assert "Unknown host" in draft("block h9 from web-1 on tcp 80")
        planted["answer"] = answer(rule("rate_limit", "h2", "web-1", rate=1000))
        impossible = draft("rate-limit h2 to web-1 to 1 Mbit/s")
        assert "Drop instead" in impossible
        assert "made a drop instead" in client.post(f"{base}/check", data=dict(
            hidden(impossible), instead_kind="block")).get_data(as_text=True)
        planted["answer"] = answer(outcome="ask", question="Which way should the traffic go?")
        assert "One question first" in draft("only h1 and web-1 on tcp 80")
        planted["answer"] = answer(rule("block", "h2", "tag:web", "tcp", 443, duration=3600))
        checked = draft("Block h2 from reaching the web servers on TCP 443 for an hour")
        card = client.post(f"{base}/preview", data=hidden(checked)).get_data(as_text=True)
        assert "Send 2 requests to" in card
        done = client.post(f"{base}/confirm", data=hidden(card)).get_data(as_text=True)
        assert "Done, verified" in done, done[:400]
        assert client.post(f"{base}/preview", data={
            "list": "Lab", "policy": json.dumps({"rules": [
                rule("block", "h1", "any", "udp")]})}).status_code == 409
        page = client.get(f"{base}?list=Lab").get_data(as_text=True)
        assert "block h2 to the hosts tagged web" in page
        assert client.get(f"{base}/view?list=Lab").status_code == 200
        # C1913: the switch lost one of its flows, as the SDN reader read it: Not in force, Put
        # back… and its Send; then Withdraw…, previewed.
        from modules import reader_job
        from modules.readers import sdn_controllers
        (pol,) = PI.committed("Lab")["policies"]
        gone = pol["flows"][0]
        fake.table[gone["dpid"]] = [f for f in fake.table[gone["dpid"]]
                                    if f.get("cookie") != gone["cookie"]]
        real_read = reader_job.read_cached_for
        lost = {"state": "read", "doc": {"last_good": {
            "value_at": "2026-12-20T00:00:00Z", "value": {"controllers": [{
                "name": CONN, "state": "read", "read_at": "2026-12-20T00:00:00Z", "switches": [{
                    "dpid": gone["dpid"], "dpid_hex": f"{gone['dpid']:016x}", "name": "",
                    "records": [{"cookie": gone["cookie"], "state": "missing",
                                 "expires_at": None, "response": gone["response"]}]}]}]}}}}
        mp.setattr(reader_job, "read_cached_for", lambda name, network: (
            lost if name == sdn_controllers.READER_NAME else real_read(name, network)))
        assert "Not in force" in client.get(f"{base}/view?list=Lab").get_data(as_text=True)
        for what, said in (("put_back", "Puts back 1 flow missing"),
                           ("withdraw", "Ends the policy: 2 flows removed")):
            card = client.post(f"{base}/committed/preview", data={
                "list": "Lab", "policy": pol["id"], "what": what}).get_data(as_text=True)
            assert said in card, card[:600]
            done = client.post(f"{base}/committed/confirm",
                               data=hidden(card)).get_data(as_text=True)
            assert "Done, verified" in done, done[:600]
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)
        if not had_store and os.path.exists(store):
            os.remove(store)


def _adjacency_diagnosis(incident: str) -> dict:
    """Mercury's diagnosis of a lost adjacency on r3, one decisive hypothesis and one check
    ruled out, attached to *incident*: what a proposal's card, a can't-fix's Needs attention
    row and the incident's own page each draw (H17; C3488)."""
    from modules.heal import auto_diagnose as AD

    return {"id": "dg-0123456789abcdef", "runbook": "adjacency_down",
            "runbook_words": "adjacency down with both ends at intent", "incident": incident,
            "actor": AD.ACTOR, "state": "done", "words": "", "steps": [],
            "hypotheses": [{"rule": "down_admin_up", "layer": "physical",
                            "strength": "decisive", "incomplete": [], "agree": 2,
                            "claim": "r3 Gi4 is down while administratively up, and r4 Gi4 is up",
                            "evidence": [{"read": "read:rr-1:r3:show interfaces "
                                                  "GigabitEthernet4", "line": "", "intent": ""}],
                            "rule_out": "", "todo": "Check the link"}],
            "more": 0, "ruled_out": [{"check": "both ends on one subnet", "rule": "subnet"}],
            "not_checked": [], "commands": 16, "cap": 70, "runs": ["rr-1"], "stopped": "",
            "devices": ["r3", "r4"], "started_at": "2026-11-04T18:12:10Z",
            "finished_at": "2026-11-04T18:12:40Z"}


def _incident_page(client, _lab, _mp):
    """One incident's own page (the incident page's board, part B) on Lab, in each state its
    one route draws, from the stores as tests/test_incident_page.py's builders left them
    (tests/fixtures/incident_page/: real captures, one edit: the device edge-b named r3, a
    device of this lab, so the page's links are live): a heal done with no human; a heal rolled
    back, its verify failed; a can't-fix that took another device's incident in, with a
    related incident and an AI analysis kept; the folded incident's redirect; an id no record
    holds; another kind of id; and a record that cannot be read. Lab's three heal stores are
    written for this provider alone, and put back as they were after."""
    import json as _json
    import os as _os

    from modules.heal import decisions as HD
    from modules.heal import incidents as HI
    from modules.heal import steplog as SL

    paths = {"incidents": HI.path("Lab"), "decisions": HD.path("Lab"), "steps": SL._path("Lab")}
    kept = {}
    for p in paths.values():
        kept[p] = open(p, "rb").read() if _os.path.exists(p) else None
    made = [d for d in {_os.path.dirname(p) for p in paths.values()} if not _os.path.isdir(d)]

    def plant(name):
        with open(_os.path.join(_os.path.dirname(__file__), "fixtures", "incident_page",
                                f"{name}.json"), encoding="utf-8") as fh:
            doc = _json.loads(fh.read().replace("edge-b", "r3"))
        for p in paths.values():
            _os.makedirs(_os.path.dirname(p), exist_ok=True)
        with open(paths["incidents"], "w", encoding="utf-8") as fh:
            _json.dump({"version": HI.VERSION, "incidents": doc["incidents"]}, fh)
        for key in ("decisions", "steps"):
            with open(paths[key], "w", encoding="utf-8") as fh:
                fh.writelines(_json.dumps(row) + "\n" for row in doc[key])
        return doc

    def get(incident, code=200):
        r = client.get(f"/v2/incident/{incident}?list=Lab")
        assert r.status_code == code, (incident, r.status_code)
        return r.get_data(as_text=True)

    try:
        assert 'data-state="fixed"' in get(plant("healed")["page"])
        doc = plant("failed")
        failed = get(doc["page"])
        assert 'data-state="needs_person"' in failed and "verify failed" in failed
        # Its hand-over's page (board recurring-fixes v2, step 8) for a version not kept: the
        # frame and its refusal, said (a kept one is tests/test_fixit_section_v2.py's).
        r = client.get(f"/v2/incident/{doc['page']}/handover/1?list=Lab")
        assert r.status_code == 404 and "No write-up 1 is kept" in r.get_data(as_text=True)
        busy = plant("busy")
        took = get(busy["page"])
        assert "Folded into this incident" in took and "AI analysis (advisory" in took
        # Mercury's diagnosis attached to that can't-fix by the step log's own writer: the
        # page draws it in full, each hypothesis (C3488), where it said "not diagnosed".
        assert 'data-diagnosis="none"' in took
        SL.record_diagnosis("Lab", _adjacency_diagnosis(busy["page"]))
        diagnosed = get(busy["page"])
        assert 'data-diagnosis="done"' in diagnosed and "Check the link" in diagnosed
        # An analysis not run, kept by the step log's own writer (the feature off: nothing was
        # sent): one closed line, never drawn as the AI's analysis (the operator, 2026-11-15).
        SL.record_advisory("Lab", busy["page"], device="r3", state="off", steps=[],
                           words="AI analysis: not run: feature_off: the background feature "
                                 "is off for the network; nothing was sent")
        assert 'data-advisory="not-run"' in get(busy["page"])
        # Known noise (C534): a trigger whose alert's lines the reader kept (a real vIOS
        # capture, its host named r3) offers Known noise… for the message they carry.
        from modules import known_noise as _KN
        line = ("Dec 18 14:16:31 r3 6087: r3: *Dec 15 14:41:39.758 UTC: %LINK-2-INTVULN: In "
                "critical region with interrupt level=0, intfc=GigabitEthernet0/2 -Process= "
                '"IP Input", ipl= 0, pid= 129')
        msg = {k: v for k, v in _KN.message_of(line, "r3").items() if k != "text"}
        noisy = [dict(i, triggers=[dict(i["triggers"][0], line_messages={
            "host": "r3", "platform": "vios_l2", "messages": [dict(msg, at="2026-09-21T13:56:30Z")],
            "error": "", "cut": False})]) if i.get("id") == busy["page"] else i
            for i in busy["incidents"]]
        with open(paths["incidents"], "w", encoding="utf-8") as fh:
            _json.dump({"version": HI.VERSION, "incidents": noisy}, fh)
        assert 'data-noise="LINK-2-INTVULN"' in get(busy["page"])
        # C4570: classified, its rate is said beside it (the reader's judgement, as
        # `incident_page.noise_rates` hands it over; tests/test_known_noise_rate.py reads it).
        from unittest import mock as _mock
        held = {("vios_l2", "LINK-2-INTVULN"): {
            "row": "known-noise:Lab:vios_l2:LINK-2-INTVULN", "event": "GigabitEthernet0/2",
            "kind": "known_noise", "at": "2026-09-21T13:00:00Z", "by": "op@example.invalid",
            "why": "a vIOS emulation message, the switch forwards normally"}}
        rate = {"device": "r3", "interface": "GigabitEthernet0/2", "today": 9, "median": 0,
                "rising": True, "after_classified": False}
        with _mock.patch("modules.known_noise.in_force",
                         lambda network, rows=None: {"state": "ok", "error": "",
                                                     "records": held}), \
                _mock.patch("modules.incident_page.noise_rates",
                            lambda network, records: ({("vios_l2", "LINK-2-INTVULN"): [rate]},
                                                      "")):
            assert "Its rate today (UTC): r3 GigabitEthernet0/2 9" in get(busy["page"])
        # C4526: an incident its alert reopened twice and a failed tail once, in the shapes
        # `incidents._reopen_firing` and `incidents.reopen` write, says so.
        gone = {"closed_at": "2026-09-21T13:50:00Z", "closed_why": "the alert resolved",
                "reopened_at": "2026-09-21T13:55:00Z", "epoch": 1758462900.0,
                "words": "BGP session down"}
        back = [dict(i, resighted=[gone], resighted_seen=2, reopened={
            "at": "2026-09-21T13:58:00Z", "epoch": 1758463080.0, "decision": "d-1",
            "closed_at": "2026-09-21T13:57:00Z", "closed_why": "healed: x (decision d-1)",
            "fixed": None}) if i.get("id") == busy["page"] else i for i in busy["incidents"]]
        with open(paths["incidents"], "w", encoding="utf-8") as fh:
            _json.dump({"version": HI.VERSION, "incidents": back}, fh)
        reopened = get(busy["page"])
        assert 'data-reopened="alert"' in reopened and 'data-reopened="tail"' in reopened
        plant("busy")
        assert 'data-state="open"' in get(busy["related"])
        get(busy["folded"], 302)
        assert "No incident hi-000000000000 is recorded" in get("hi-000000000000", 404)
        assert "comes with S4" in get("al-0123456789abcdef0123", 404)
        with open(paths["incidents"], "w", encoding="utf-8") as fh:
            fh.write("{torn")
        assert "Part of this incident" in get(busy["page"])
        assert "record couldn" in get("hi-000000000000")
    finally:
        for p, data in kept.items():
            if data is None:
                if _os.path.exists(p):
                    _os.remove(p)
            else:
                with open(p, "wb") as fh:
                    fh.write(data)
        for d in made:
            if _os.path.isdir(d) and not _os.listdir(d):
                _os.rmdir(d)


def _fixit_section(client, _lab, _mp):
    """An incident's AI troubleshooting section (board recurring-fixes v2; the fix-it plan's
    S4) on r3, in the states its loops draw: a failed attempt (a real Re-subscribe on
    tests/test_heal_resubscribe.py's box whose verify reads no data, r2's real intent standing
    in for r3's, as `_resubscribe` does) STOPPED with what it found and Retry's panel; a
    proposal of both subscriptions, a variation of that attempt's one, and the operation's card
    opened from it; a hand-over to a team whose relay refuses, its Send again and its kept
    page. The incident is opened by the incidents store's own writer from two lost-stream
    alerts; r3's identity, the teams told about Lab's can't-fix and the relay are stand-ins
    for this provider alone. Lab's incidents, its runs and its troubleshooting records are put
    back as they were after."""
    import os as _os
    import shutil as _shutil

    import pytest

    from modules import config
    from modules.fixit import incident as F
    from modules.heal import incidents as HI
    from modules.heal import resubscribe as R
    from modules.nsot import capture_job, privileged
    from tests import test_heal_resubscribe as T

    hx = {"HX-Request": "true"}
    mp = pytest.MonkeyPatch()
    folder = _os.path.join(config.get_list_data_dir("Lab"), "privileged")
    had = set(_os.listdir(folder)) if _os.path.isdir(folder) else set()
    jobs_before = set(capture_job._jobs)
    fixit_dir = _os.path.join(config.get_list_data_dir("Lab"), "fixit")
    fixit_had = _os.path.isdir(fixit_dir)
    # One folder for the runs, as on a host (`_resubscribe`'s reason), patched before the
    # incidents store's path is read, so the one written is the one put back.
    mp.setattr("modules.config.list_data_path", config.get_list_data_dir)
    inc_path = HI.path("Lab")
    kept = open(inc_path, "rb").read() if _os.path.exists(inc_path) else None

    def lab_src(**kw):
        src = T.Src(**kw)
        src.device = lambda h: dict(T.DEV, hostname="r3") if h == "r3" else {}
        src._intents["r3"] = src._intents["r2"]
        return src

    def alert(sub, epoch):
        return {"kind": "alert", "key": f"alert:tel-{sub}", "epoch": epoch, "at": "",
                "rule": f"NMAS telemetry stream lost: r3 subscription {sub}", "interface": "",
                "words": f"the alert fired on r3 (subscription {sub})", "subscription": sub,
                "detect_seconds": "150"}

    try:
        mp.setattr("modules.heal.resubscribe.Sources",
                   lambda net, **kw: lab_src(series=T.seq([T.ABSENT])))
        mp.setattr("modules.commands.run_device_command",
                   lambda conn, c, read_timeout=None: conn.answer(c))
        mp.setattr("modules.fixit.section._identity", lambda net, dev: "nb:3")
        mp.setattr("modules.fixit.handover.offered", lambda net: {
            "state": "ok", "error": "", "teams": [{"id": "t-walk", "name": "Network team"}]})
        mp.setattr("modules.notify.delivery.deliver_event", lambda event, ids: {
            "ok": False, "sent": 0, "failed": 1, "deliveries": [],
            "error": "the relay refused the message (a stand-in)"})
        t0 = 1_794_250_000.0                       # the box's clock (`T.Clock`)
        iid = HI.sight("Lab", "r3", alert("101", t0 - 3600), now=t0 - 3600)["incident"]
        HI.sight("Lab", "r3", alert("102", t0 - 3599), now=t0 - 3599)
        page = f"/v2/incident/{iid}?list=Lab"
        base = "/v2/device/r3/resubscribe"
        card = client.get(f"{base}?list=Lab&subs=101", headers=hx).get_data(as_text=True)
        program = re.search(r'hx-vals=\'\{"program": "([0-9a-f]{16})"\}\'', card).group(1)
        h101 = re.search(r'name="hash::101" value="([0-9a-f]{16})"', card).group(1)
        r = client.post(f"{base}/confirm?list=Lab", headers=hx, data={
            "sub": ["101"], "reason": T.REASON, "subs": "101", "picked": "1",
            "program": program, "previewed": "101", "hash::101": h101})
        job = re.search(r"job=([0-9a-f]{32})", r.get_data(as_text=True))
        if job:
            capture_job.wait(job.group(1), 10)
        stopped = client.get(page).get_data(as_text=True)
        # The operator's R2 (2026-11-14): the run's findings one level down in the one card,
        # and the next action the AI's (Retry with more information's panel is gone).
        assert 'data-state="stopped"' in stopped and "What attempt 1 found" in stopped, \
            stopped[:400]
        assert "Start AI troubleshooting" in stopped
        # A proposal of both subscriptions, by the record's own writer: a variation of the
        # attempt that re-subscribed 101 alone; and its card, opened from it.
        line = F.record_proposal(F.Incident("Lab", iid, "nb:3", "r3", t0 - 3600, ("101", "102")),
                                 "mercury", R.KEY, {"subs": ["101", "102"]})
        proposed = client.get(page).get_data(as_text=True)
        # R2: a proposal is drawn as its plan's steps, each with its preflight.
        assert 'class="fixit-plan"' in proposed and "preflight" in proposed, proposed[:400]
        opened = client.get(f"{base}?list=Lab&subs=101,102&fixit={iid}&proposal={line['proposal']}",
                            headers=hx).get_data(as_text=True)
        assert "A variation of attempt 1" in opened and 'name="fixit"' in opened, opened[:400]
        # An AI answer, as Troubleshoot with AI keeps it (the fix-it plan's S5): a gap, what is
        # shown of the answer (its hypotheses, each with what it cites) and its call, by the
        # record's own writer.
        F.record_proposal(F.Incident("Lab", iid, "nb:3", "r3", t0 - 3600, ("101", "102")),
                          "ai", calls=["ai-walk00000000"], prompt="fixit_troubleshoot.v1",
                          words="No Mercury operation does what the fix needs yet (a gap): close "
                                "the collector's session from r3",
                          shown={"rationale": "r3 cannot open a new session while the old one "
                                              "stands.",
                                 "hypotheses": [{"claim": "The collector holds r3's old session.",
                                                 "cites": ["attempt:1"]}],
                                 "gap": "close the collector's session from r3", "passes": 1})
        gap = client.get(page).get_data(as_text=True)
        # R2: the gap is said by the one card's status line, and drawn whole under What the AI
        # found (`x.ai_answer`, the answer that proposed no plan). Premise corrected (Part A's
        # review, 2026-11-14): the status names the kind of answer, never repeats its words;
        # and since 00c70e0f (the operator, 2026-11-16: the status line is one sentence) it
        # reads "No saved fix, and the AI found no safe plan", the gap's line under What the AI
        # found.
        assert "No saved fix, and the AI found no safe plan" in gap, gap[:400]
        assert "which no Mercury operation does yet" in gap, gap[:400]
        assert "close the collector&#39;s session from r3" in gap or \
            "close the collector's session from r3" in gap, gap[:400]
        # The R2 contract's holds and a plan's AI answer (its hypotheses, each with what it
        # cites), planted over the section's own model for one draw: a hold is the step log's
        # guard on a heal decision, which this lost-stream incident has none of.
        from modules.fixit import section as FS
        real_view = FS.view
        hold = ("Self-healing won't write to r3 until its saved config matches intent (2 lines "
                "differ). This doesn't block the fix below.")
        planted_plan = {"id": "p-walk", "hash": "a" * 64, "approvable": True, "found": "",
                        "why_refused": "", "source": "the AI", "by": "", "at": "",
                        "calls": ["ai-walk00000000"], "note": "", "prompt": "",
                        "shown": {"rationale": "r3's old session stands.",
                                  "hypotheses": [{"claim": "The collector holds r3's session.",
                                                  "cites": ["attempt:1"]}],
                                  # Each step with its why and its mark, as the troubleshoot
                                  # keeps them (`fixit_troubleshoot.shown`, 2026-11-15).
                                  "steps": [{"n": 1, "operation": R.COLLECTOR_KEY,
                                             "why": "Its session outlived attempt 1.",
                                             "cites": ["attempt:1", "history:99"],
                                             "unverified_words": (
                                                 "unverified (cites history:99, not in the "
                                                 "evidence)"),
                                             "only_unverified": False}]},
                        "steps": [{"n": 1, "operation": R.COLLECTOR_KEY,
                                   "words": "Close the collector's stale session for r3",
                                   "params": "subs: 101, 102", "hash": "b" * 64,
                                   "preflight": {"ok": True, "refused": ""}}]}
        mp.setattr(FS, "view", lambda *a, **k: dict(real_view(*a, **k), holds=[hold],
                                                    proposal=planted_plan, state="proposed"))
        held = client.get(page).get_data(as_text=True)
        assert "fixit-hold" in held and "The collector holds r3" in held, held[:400]
        assert "Its session outlived attempt 1." in held and "history:99, not in the" in held, \
            "the AI's step and its mark are drawn"
        # A plan refused at its preflight as a repeat: The record keeps what was refused, by
        # hash (the refused plan's, and its step's parameter hash with the attempt it repeats).
        refused_plan = dict(planted_plan, hash="", refused_hash="c" * 16, approvable=False,
                            why_refused="Step 1 would be refused: it already failed",
                            steps=[dict(planted_plan["steps"][0],
                                        preflight={"ok": False, "refused": "it already failed",
                                                   "code": "repeat"},
                                        repeat={"attempt": 1, "params_hash": "d" * 16})])
        mp.setattr(FS, "view", lambda *a, **k: dict(real_view(*a, **k), proposal=refused_plan,
                                                    state="proposed"))
        refused = client.get(page).get_data(as_text=True)
        assert "The refused plan" in refused and "d" * 16 in refused, refused[:400]
        # C3919: a step repeating a failed attempt passes with its risk (the person decides);
        # the record keeps the repeat's parameter hash under The plan's repeats.
        repeating = dict(planted_plan, steps=[dict(
            planted_plan["steps"][0],
            preflight={"ok": True, "refused": "",
                       "risk": "it already failed on this incident as attempt 1"},
            repeat={"attempt": 1, "params_hash": "e" * 16})])
        mp.setattr(FS, "view", lambda *a, **k: dict(real_view(*a, **k), proposal=repeating,
                                                    state="proposed"))
        again_risk = client.get(page).get_data(as_text=True)
        assert "The plan's repeats" in again_risk and "e" * 16 in again_risk, again_risk[:400]
        # C4572: the AI's shorter route beside the plan and its own steps (its Approve is
        # tests/test_confirm_buttons_drawn.py's: this planted view offers no Approve).
        route = dict(planted_plan, id="p-route", hash="f" * 64, what="close both at once",
                     saves="one step")
        mp.setattr(FS, "view", lambda *a, **k: dict(real_view(*a, **k), proposal=planted_plan,
                                                    shorter=route, state="proposed"))
        shorter = client.get(page).get_data(as_text=True)
        assert "A shorter route, saving one step" in shorter, shorter[:400]
        assert 'data-route-step="1"' in shorter and "close both at once" in shorter
        mp.setattr(FS, "view", real_view)
        # A hand-over to a team whose relay refuses: kept, Send again offered; then its page.
        r = client.post(f"/v2/incident/{iid}/fixit/handover?list=Lab", headers=hx,
                        data={"team": "t-walk", "note": "read the collector's sessions"})
        out = r.get_data(as_text=True)
        assert r.status_code == 200 and "Send again" in out, out[:400]
        again = client.get(page).get_data(as_text=True)
        assert "Hand-over 1" in again
        w = client.get(f"/v2/incident/{iid}/handover/1?list=Lab")
        assert w.status_code == 200 and "Next steps for an engineer" in w.get_data(as_text=True)
        # C3725: a person's plan with the collector step, by the record's own writer, which
        # reads the session it closes when it records the plan (the close helper's dry run at
        # its seam, as it reads Mercury's host): What its hash binds and the session beside
        # Approve drawn from that record, the page reading nothing.
        from modules import plan_engine as PE
        mp.setattr(PE, "collector_session", lambda network, device, subs: {
            "session": "192.0.2.3:57001", "local": "192.0.2.60:57500", "quiet_s": 2130,
            "dry_run": "would close one session (a stand-in)", "refused": ""})
        F.record_proposal(F.Incident("Lab", iid, "nb:3", "r3", t0 - 3600, ("101", "102")),
                          "person", steps=[{"operation": R.COLLECTOR_KEY,
                                            "params": {"subs": ["101", "102"]}}],
                          sessions=PE.read_sessions("Lab", [{
                              "operation": R.COLLECTOR_KEY,
                              "params": {"device": "r3", "subscriptions": ["101", "102"]}}]))
        mp.setattr(PE, "collector_session", lambda *a, **k: pytest.fail(
            "a page draw read the collector's session"))
        planned = client.get(page).get_data(as_text=True)
        assert "What its hash binds" in planned and "192.0.2.3:57001" in planned, planned[:400]
    finally:
        mp.undo()
        if kept is None:
            if _os.path.exists(inc_path):
                _os.remove(inc_path)
        else:
            with open(inc_path, "wb") as fh:
                fh.write(kept)
        if not fixit_had and _os.path.isdir(fixit_dir):
            _shutil.rmtree(fixit_dir)
        if _os.path.isdir(folder):
            for name in set(_os.listdir(folder)) - had:
                _os.remove(_os.path.join(folder, name))
        for k in set(capture_job._jobs) - jobs_before:
            capture_job._jobs.pop(k, None)


def _fixit_captured(client, _lab, _mp):
    """C4090 (the operator's ruling, 2026-11-23): the incident card's loops a fixed heal and an
    AI plan draw, from real records captured on the installation by `nmas-config-read
    --records` (tests/fixtures/heal_records/, its README.md the edits): a heal of r3 that closed
    fixed and verified, its tail (save, golden commit, read again) under Fixed and its proof's
    check; and two AI plans as their fix-it records kept them, drawn by the plan's own preflight
    (`fixit.plan.preflight`) on its captured proposal line: s5's err-disable recovery (its
    preconditions as the proposing job judged them, the command plan's verify) and r7's
    re-subscribe with the collector step (its two systems' steps, the host's close and the
    device's lines). Stood in for this provider alone: each device's identity (the captured
    one), each step's preview (`plan._check_one`: the command plan rendered by its own code
    from the captured parameters, the re-subscribe's units by its own plan on
    tests/test_heal_resubscribe.py's box, r2's real intent standing in for r7's, and the
    collector's session the one the proposal kept, which a page draw's preview never asks),
    and the section's state, proposed, over each closed incident for the plan's one draw.
    Lab's three heal stores are written for this provider alone, and put back as they were."""
    import calendar
    import json as _json
    import os as _os
    import time

    import pytest

    from modules.fixit import plan as PL
    from modules.fixit import section as FS
    from modules.heal import catalog
    from modules.heal import decisions as HD
    from modules.heal import incidents as HI
    from modules.heal import resubscribe as R
    from modules.heal import steplog as SL
    from modules.nsot import command_plan as CP
    from modules.nsot import ifnames
    from tests import test_heal_resubscribe as T

    def fixture(name):
        with open(_os.path.join(ROOT, "tests", "fixtures", "heal_records", f"{name}.json"),
                  encoding="utf-8") as fh:
            return _json.load(fh)

    healed = fixture("healed_tail")
    plans = {d["page"]: d for d in (fixture("plan_errdisable"), fixture("plan_collector"))}
    ids = {d["device"]["name"]: d["device"]["id"] for d in plans.values()}
    paths = {"incidents": HI.path("Lab"), "decisions": HD.path("Lab"), "steps": SL._path("Lab")}
    kept = {p: (open(p, "rb").read() if _os.path.exists(p) else None) for p in paths.values()}
    made = [d for d in {_os.path.dirname(p) for p in paths.values()} if not _os.path.isdir(d)]
    mp = pytest.MonkeyPatch()
    src = T.Src()
    src.device = lambda h: dict(T.DEV, hostname=h) if h == "r7" else {}
    src._intents["r7"] = src._intents["r2"]

    def preview(incident, operation, params, **_kw):
        line = plans[incident.id]["line"]
        if operation == R.COLLECTOR_KEY:
            op = catalog.CATALOG[operation]
            got = op.plan("Lab", params, sources=src)
            drawn = op.drawn(got)
            s = line["sessions"]["1"]
            drawn["close"] = {"remote": s["session"], "local": s["local"],
                              "quiet_s": s["quiet_s"], "dry_run": s["dry_run"]}
            return {"ok": got["ok"], "hash": got["hash"], "drawn": drawn,
                    "refused": "; ".join(got["refusals"]), "code": "", "repeat": {}}
        t = CP.template_of(operation)
        derived = dict(params, interface_short=ifnames.abbreviate(params["interface"]))
        pre = line["shown"]["preconditions_read"]["1"]
        p = {"ok": True, "derived": derived, "program": CP.program(t, derived),
             "title": CP.substitute(t.title, derived), "hash": pre["hash"],
             "dialect": "cisco_ios"}
        return {"ok": True, "hash": pre["hash"], "drawn": CP.drawn(t, p), "refused": "",
                "code": "", "repeat": {}}

    real_view = FS.view

    def view(network, found, **kw):
        out = real_view(network, found, **kw)
        d = plans.get(found.get("id") or "")
        if not d:
            return out
        plan = PL.preflight(FS.incident_of(network, found)["incident"], d["line"])
        out = dict(out, proposal=plan, state="proposed")
        out["card"] = FS.card_of(out, found)
        return out

    def get(incident):
        r = client.get(f"/v2/incident/{incident}?list=Lab")
        assert r.status_code == 200, (incident, r.status_code)
        return r.get_data(as_text=True)

    try:
        for p in paths.values():
            _os.makedirs(_os.path.dirname(p), exist_ok=True)
        with open(paths["incidents"], "w", encoding="utf-8") as fh:
            _json.dump({"version": HI.VERSION, "incidents": healed["incidents"] + [
                d["incident"] for d in plans.values()]}, fh)
        for key in ("decisions", "steps"):
            with open(paths[key], "w", encoding="utf-8") as fh:
                fh.writelines(_json.dumps(row) + "\n" for row in healed[key])
        mp.setattr(FS, "_identity", lambda net, dev: ids.get(dev, "nb:3"))
        fixed = get(healed["page"])
        assert 'data-tail="ok"' in fixed and "Saved config committed: 4e2e7da21b" in fixed, \
            fixed[:400]
        assert "Verified: at intent · show proof" in fixed and 'data-check="pass"' in fixed
        # C3107: a problem that opened on the same device while that fix is watched, by the
        # incidents store's own writer.
        at = [i for i in healed["incidents"] if i["id"] == healed["page"]][0]["closed_at"]
        now = calendar.timegm(time.strptime(at[:19], "%Y-%m-%dT%H:%M:%S")) + 60.0
        HI.sight("Lab", [i for i in healed["incidents"] if i["id"] == healed["page"]][0]["device"],
                 {"kind": "alert", "key": "after-the-fix", "words": "BGP session down",
                  "epoch": now, "at": HI._iso(now)}, now=now)
        assert 'data-after="new" data-open="1"' in get(healed["page"])
        mp.setattr(PL, "_check_one", preview)
        mp.setattr(FS, "view", view)
        recover = get("hi-0614b58f49f7")
        assert 'data-plan-checked="1"' in recover and "The cause has cleared: no new" in recover, \
            recover[:400]
        assert 'data-verify="2"' in recover and "within" in recover, recover[:400]
        collector = get("hi-22cfdc299000")
        assert 'data-plan-part="2"' in collector, collector[:400]
        assert "close TCP session 192.0.2.46:56221 -&gt; 192.0.2.110:57000" in collector
        assert 'data-step-sent="2"' in collector and "telemetry ietf subscription 101" in \
            collector, collector[:400]
    finally:
        mp.undo()
        for p, data in kept.items():
            if data is None:
                if _os.path.exists(p):
                    _os.remove(p)
            else:
                with open(p, "wb") as fh:
                    fh.write(data)
        for d in made:
            if _os.path.isdir(d) and not _os.listdir(d):
                _os.rmdir(d)


def _fixit_walk_records(client, _lab, _mp):
    """C4090's last two records, captured on the installation during the s1 walk of 2026-11-27
    (tests/fixtures/heal_records/README.md, "The s1 walk's records"): the proof of a person's
    press of a saved fix (`fixit.proof.of_run` on its run: its verify checks and the four reads
    the run made, masked as the proof module masks them), which draws `_inc_proof.html`
    `P.reads`; and the card's Fixes for this problem while two saved fixes match one open
    incident (C4301 to C4304: BPDU guard recovery for access ports, Automatic, and for any
    port, Manual only, the captured offer's keys and names, `fix_offers.json`, their matches
    and modes as the walk read them), which draws `_fixit_section.html`'s `FX.rows`, each
    row's `r.lines`, `r.checks` and `r.verify`. The open incident is the walk's own
    (hi-ebc220c86c8f, s1 Gi1/0 err-disabled by BPDU guard, standing, its decision and step-log
    rows), captured whole while both fixes were offered: a closed incident's page draws no next
    fix (`incident_page.with_item`). Stood in for this provider alone: each device's identity
    (the captured one, as `_fixit_captured` stands it in), the fixed incident's proof
    (`section._proof_of`) on the r3 heal `_fixit_captured` draws, the runner's preview's
    sources (Mercury's model of s1, tests/test_command_plan.py's `Model`: s1's committed intent
    and golden, real captures), and the two saved fixes in the saved plans' store, each the
    built-in recovery saved under the captured key and name (`saved_plans._template_doc`, as a
    save makes it); Lab's three heal stores and the saved plans' store are written for it
    alone and put back."""
    import json as _json
    import os as _os

    import pytest

    from modules import plan_engine as PE
    from modules.fixit import section as FS
    from modules.heal import decisions as HD
    from modules.heal import incidents as HI
    from modules.heal import steplog as SL
    from modules.nsot import command_plan as CP
    from modules.nsot import saved_plans as SP
    from tests.test_command_plan import Model

    def fixture(name):
        with open(_os.path.join(ROOT, "tests", "fixtures", "heal_records", f"{name}.json"),
                  encoding="utf-8") as fh:
            return _json.load(fh)

    healed, errdisable = fixture("healed_tail"), fixture("plan_errdisable")
    opened = fixture("open_bpdu")
    proof, offers = fixture("proof_reads")["P"], fixture("fix_offers")["F"]
    paths = {"incidents": HI.path("Lab"), "decisions": HD.path("Lab"), "steps": SL._path("Lab"),
             "saved": SP._path()}
    kept = {p: (open(p, "rb").read() if _os.path.exists(p) else None) for p in paths.values()}
    made = [d for d in {_os.path.dirname(p) for p in paths.values()} if not _os.path.isdir(d)]
    mp = pytest.MonkeyPatch()
    # The walk's two saved fixes, by the captured offer's keys and names.
    names = {offers["key"]: offers["label"].split(": ", 1)[1]}
    names.update({o["key"]: o["label"].split(": ", 1)[1] for o in offers["more"]})
    fills = {"device": "device", "interface": "object", "cause": {"BPDU guard": "bpduguard"}}
    plan = CP.template_of("errdisable-recover")

    def saved(key, kind, match, mode):
        e = {"key": key, "kind": kind, "network": "Lab", "shared": False, "name": names[key],
             "template": SP._template_doc(plan, key, names[key], ""), "match": match,
             "fills": fills, "saved_by": "alex@example.com", "saved_at": "2026-11-27T21:00:00Z",
             "mode": mode, "track": []}
        if mode == "auto":
            e.update(promoted_by="alex@example.com", promoted_at=e["saved_at"],
                     digest=CP.parse(e["template"]).digest)
        return e
    access, anyport = offers["key"], offers["more"][0]["key"]
    store = {"plans": {
        access: saved(access, "script", {"condition": "err_disabled", "cause": "BPDU guard",
                                         "port_role": "access"}, "auto"),
        anyport: saved(anyport, "fix", {"condition": "err_disabled", "cause": "BPDU guard"},
                       SP.MANUAL)}}
    real_preview = CP.preview

    def get(incident):
        r = client.get(f"/v2/incident/{incident}?list=Lab")
        assert r.status_code == 200, (incident, r.status_code)
        return r.get_data(as_text=True)

    try:
        for p in paths.values():
            _os.makedirs(_os.path.dirname(p), exist_ok=True)
        with open(paths["incidents"], "w", encoding="utf-8") as fh:
            _json.dump({"version": HI.VERSION,
                        "incidents": healed["incidents"] + opened["incidents"]}, fh)
        for key in ("decisions", "steps"):
            with open(paths[key], "w", encoding="utf-8") as fh:
                fh.writelines(_json.dumps(row) + "\n" for row in healed[key] + opened[key])
        mp.setattr(FS, "_identity", lambda net, dev: errdisable["device"]["id"]
                   if dev == errdisable["device"]["name"] else "nb:3")
        mp.setattr(FS, "_proof_of", lambda *a, **k: proof)
        fixed = get(healed["page"])
        assert "Verified: connected, no re-trip, config unchanged · show proof" in fixed, \
            fixed[:400]
        assert "show errdisable recovery" in fixed and "Gi1/0 not listed" in fixed, fixed[:400]
        with open(paths["saved"], "w", encoding="utf-8") as fh:
            _json.dump(store, fh)
        SP._CACHE.update(mtime=None, templates={})
        SP._READ.clear()
        mp.setattr(CP, "preview", lambda network, key, values, **kw: real_preview(
            network, key, values, **dict(kw, sources=kw.get("sources") or Model(
                network="Lab"))))
        both = get(opened["page"])
        rows = re.findall(r'<li class="fix-row" data-fix="([^"]+)"', both)
        assert rows == [access, anyport], both[both.find('data-bluf="fix"') - 3000:][:700]
        assert "Fixes for this problem" in both and names[anyport] in both, both[:400]
    finally:
        mp.undo()
        for p, data in kept.items():
            if data is None:
                if _os.path.exists(p):
                    _os.remove(p)
            else:
                with open(p, "wb") as fh:
                    fh.write(data)
        for d in made:
            if _os.path.isdir(d) and not _os.listdir(d):
                _os.rmdir(d)
        # The saved plans' store as it was, and no step kind or catalog entry left behind.
        SP._CACHE.update(mtime=None, templates={})
        SP._READ.clear()
        PE.refresh_saved_kinds()


def _incidents_list(client, _lab, _mp):
    """Troubleshooting › Incidents (board T; provisional, operator review pending) on Lab, its
    two tabs with rows, a search and a device filter, and the top bar's Self-healing chip, from the
    stores tests/fixtures/incident_page/ keeps (real captures, one edit: the device edge-b named
    r3, as `_incident_page` does): a heal done with no human, a heal rolled back, and a
    can't-fix that took another device's incident in, with a related one watching. Lab's three
    heal stores are written for this provider alone, and put back as they were after."""
    import json as _json
    import os as _os

    from modules.heal import decisions as HD
    from modules.heal import incidents as HI
    from modules.heal import steplog as SL

    paths = {"incidents": HI.path("Lab"), "decisions": HD.path("Lab"), "steps": SL._path("Lab")}
    kept = {p: (open(p, "rb").read() if _os.path.exists(p) else None) for p in paths.values()}
    made = [d for d in {_os.path.dirname(p) for p in paths.values()} if not _os.path.isdir(d)]
    docs = []
    # The rolled-back heal its store closed is the capture taken before C3870
    # (closed_unconfirmed.json): failed.json, rolled_back()'s capture now, stands (2026-11-18).
    for name in ("healed", "closed_unconfirmed", "busy"):
        with open(_os.path.join(_os.path.dirname(__file__), "fixtures", "incident_page",
                                f"{name}.json"), encoding="utf-8") as fh:
            docs.append(_json.loads(fh.read().replace("edge-b", "r3")))
    try:
        for p in paths.values():
            _os.makedirs(_os.path.dirname(p), exist_ok=True)
        with open(paths["incidents"], "w", encoding="utf-8") as fh:
            _json.dump({"version": HI.VERSION,
                        "incidents": [i for d in docs for i in d["incidents"]]}, fh)
        for key in ("decisions", "steps"):
            with open(paths[key], "w", encoding="utf-8") as fh:
                fh.writelines(_json.dumps(row) + "\n" for d in docs for row in d[key])
        # C4084 (the operator, 2026-11-18: "'Closed but not confirmed' stays open and needs a
        # person"; C3876 had put it on Closed): the rolled-back heal its capture holds closed is
        # on Open, needing a person.
        for url, words in (("/v2/incidents?list=Lab", "3 open</strong>"),
                           ("/v2/incidents?tab=closed&list=Lab", "1 closed</strong>"),
                           ("/v2/incidents?list=Lab&q=r3&device=r3", "2 of 3 match"),
                           # The top bar's Self-healing chip: nothing while no network is in
                           # Auto (the operator, 2026-11-14).
                           ("/v2/incidents/heal-auto?list=Lab", "")):
            r = client.get(url)
            assert r.status_code == 200 and words in r.get_data(as_text=True), (url, r.status_code)
    finally:
        for p, data in kept.items():
            if data is None:
                if _os.path.exists(p):
                    _os.remove(p)
            else:
                with open(p, "wb") as fh:
                    fh.write(data)
        for d in made:
            if _os.path.isdir(d) and not _os.listdir(d):
                _os.rmdir(d)


def _home_first_run(client, _lab, _mp):
    """Home's tiles on a network still being set up (the UX fork's steps 5c and 6, C4452): the
    reachability reader's ring held for two of its devices, one of which missed probes, so the
    24 h strip draws a row and its cells; and its devices step not done, so the first-run
    checklist draws its steps. Its patches are undone before the next provider."""
    import pytest

    from modules import config
    from tests.test_home_strip import NOW, _dev, _hours

    net = config.get_current_list_name()
    # C4503: the network's path ring misses a probe an hour ago, so the Shared path row is drawn.
    held = {"devices": {
        "192.0.2.31": _dev("192.0.2.31", "edge-a", _hours(h0="ok", h2="missed"), lst=net),
        "2001:db8::32": _dev("2001:db8::32", "edge-b", _hours(h0="ok", h1="ok"), lst=net)},
        "paths": {net: _hours(h0="ok", h1="missed")}}
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr("modules.device_page._cached",
                   lambda reader, list_name="": (held, "2026-12-04T03:00:00Z", ""))
        mp.setattr("modules.setup_checklist._devices",
                   lambda network: (False, "no device yet"))
        patch_product_clock(mp, now=lambda: NOW)
        r = client.get("/v2/home-tiles")
        html = r.get_data(as_text=True)
        assert r.status_code == 200, r.status_code
        assert 'data-device="edge-a"' in html and 'id="setup-checklist"' in html, html[:2000]
        assert 'data-path="shared"' in html, html[:2000]
    finally:
        mp.undo()


def _run_picked_and_search(client, _lab, _mp):
    """Run commands opened from Devices' Actions (C4461, board run-pick B): the ticked as
    names, one the network does not hold, and every row shown as Devices' search; then the top
    bar's search (C4462, board top-search) answering a device, a command and a page. Reads
    only; nothing is patched."""
    from modules import reads_page

    net = "Lab"
    first = reads_page.inventory(net)[0]["name"]
    html = client.get(f"/v2/show-commands?list={net}&device={first}&device=zz9"
                      ).get_data(as_text=True)
    assert f'<input type="hidden" name="device" value="{first}">' in html, html[:400]
    assert "zz9 is not a device of" in html, html[:400]
    html = client.get(f"/v2/show-commands?list={net}&match=1&q={first}").get_data(as_text=True)
    assert f'<input type="hidden" name="sel_q" value="{first}">' in html, html[:400]
    html = client.get(f"/v2/search?list={net}&name={first[:1]}").get_data(as_text=True)
    assert 'class="search-res on"' in html, html[:400]
    html = client.get(f"/v2/search?list={net}&name=save").get_data(as_text=True)
    assert "Save all configs…" in html, html[:400]


def _activity_days(client, _lab, _mp):
    """Activity's bars (the UX fork's step 12b, C4452): the activity-days reader's count held
    for the walk's network, an hour of today with four records, one gone wrong, and a store the
    count could not read; then Activity, which draws each bar and the store's notice. Its
    patches are undone before the next provider."""
    import time as _time

    import pytest

    from modules.nsot import listref

    net = listref.active().name          # the network Activity draws (routes/v2._history_ctx)
    hour = str(int(_time.time() // 3600 * 3600))
    held = {"lists": {listref.network_id(net): {"hours": {hour: [4, 1]}, "complete": True,
                             "errors": ["The deploy receipts could not be read"]}}}
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr("modules.device_page._cached",
                   lambda reader, list_name="": (held, "2026-12-05T03:00:00Z", "")
                   if reader == "activity-days" else (None, None, "not held in this walk"))
        r = client.get("/v2/history")
        html = r.get_data(as_text=True)
        assert r.status_code == 200, r.status_code
        drawn = html[html.find('id="act-days"'):][:3000]
        assert html.count('role="listitem" data-day=') == 14, drawn
        assert "the bars below lack it" in html, drawn
    finally:
        mp.undo()


def _at_scale(client, _lab, _mp):
    """C450: the Devices list and Coverage drawn grouped, as past `device_list.GROUP_OVER`
    rows (board devices-at-scale): the bound held at 0 so the walk's few devices group (and
    Coverage's one not-in-intent row is a part of its own, closed), the
    coverage-fleet reader run once into a folder of its own, then each page and its table
    drawn with its folds. The patch and the store are undone after."""
    import shutil
    import tempfile

    import pytest

    from modules import device_list, reader_job
    from modules.readers import coverage_fleet as CF

    mp = pytest.MonkeyPatch()
    folder = tempfile.mkdtemp(prefix="nmas-v2-context-at-scale-")
    try:
        mp.setattr(device_list, "GROUP_OVER", 0)
        mp.setattr(reader_job, "store_path",
                   lambda name: os.path.join(folder, f"{name}.json"))
        doc = reader_job.run_once(CF.READER, announce=None)
        assert doc["last_attempt"]["ok"], doc["last_attempt"]
        for url, fold in (("/v2/devices", 'class="dev-group"'),
                          ("/v2/devices/table", 'class="dev-group"'),
                          ("/v2/monitoring/coverage", 'class="dev-group cov-group"'),
                          ("/v2/monitoring/coverage/table", 'class="dev-group cov-group"')):
            got = client.get(url, headers={"Accept": "text/html"})
            assert got.status_code == 200 and fold in got.get_data(as_text=True), url
    finally:
        mp.undo()
        shutil.rmtree(folder, ignore_errors=True)


PROVIDERS: list = [_reveal, _intent_check, _intent_deploy_offer, _reload_effects,
                   _read_account_probe_on_device,
                   _home_first_run, _activity_days, _run_picked_and_search,
                   _intent_layers_from, _intent_layers_page, _deploy_layer_lines, _fleet_plan,
                   _fleet_selection, _fleet_run,
                   _attention_expected, _attention_elsewhere, _attention_explain,
                   _attention_heal_analysis,
                   _attention_withheld, _attention_alike, _attention_departure,
                   _attention_quiet_period, _attention_scheduled_ack, _collector_sessions,
                   _persist_read, _unlinked, _rekey, _reapply, _onboard_kept, _restore_intent, _keep_device, _drift, _diagnose, _declare_drill, _planned_restart,
                   _in_progress, _held_actions, _pending, _netbox_source, _netbox_lag, _netbox_record, _neighbours_held,
                   _history_remote_held, _coverage_held, _at_scale,
                   _silenced_alert,
                   _alert_evidence, _logs_builder_leftovers, _logs_older, _logs_tail_minutes,
                   _recently_cleared, _heartbeat_measured,
                   _alert_history,
                   _alert_rule_changes, _history_runs, _history_beside,
                   _save_no_golden, _profile_versions,
                   _no_change_window, _rotation_policy_form, _read_only_account, _read_account_fleet,
                   _lab9_sitting_findings,
                   _display_names, _approval_rights,
                   _update_owed, _update_return, _lease_release, _ip_sla_retunes, _ip_sla_unsent,
                   _console_ztp, _console_servers, _day_cap_confirm, _no_cap_set, _network_made_and_deleted, _settings_switch_refused, _settings_find,
                   _settings_last_changed, _credential_list, _settings_ai,
                   _settings_ai_catch_up, _ai_feedback,
                   _ai_spend, _assistant, _plans, _oob_onboard, _onboard_planned, _sdn,
                   _sdn_apps,
                   _nsot_export_and_code_repo, _hosts_found, _dhcp_steering, _heal_and_notify,
                   _heal_proposal, _resubscribe, _heal_run, _incident_page, _fixit_section,
                   _fixit_captured, _fixit_walk_records, _saved_plans,
                   _fixes, _incidents_list,
                   _sdn_no_topology, _sdn_evidence, _sdn_trace, _sdn_switches, _sdn_analyse,
                   _sdn_policies, _sdn_links_and_caps,
                   _deploy,
                   # After _deploy, on the deploy card it leaves (PHASE8_PLAN 16.11 item 3).
                   _change_record,
                   # After _deploy: r3's intent is then a real device's (r2's capture,
                   # parsed), which the editor's check passes; the walk's own r3 lacks a
                   # syslog heartbeat, so a draft on it is refused before the patch.
                   _intent_words,
                   # After _intent_words, on the r3 it leaves (its syslog heartbeat committed).
                   _intent_normalise, _revert_intent, _seed_read_account, _metric_names]
