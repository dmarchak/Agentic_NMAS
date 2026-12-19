"""Every name a v2 template reads is one something makes (C4579).

Jinja draws a name or a key nothing supplies as an empty string, so a renamed or dropped field
leaves a blank where a figure, a reason or a hover was, and every test that looks for other
words on the page still passes. Found 2026-12-19 by this scan's first run: the automatic
troubleshooting switch's estimate had drawn an empty hover since its figures left the page
draw, and four branches asked for a name no route had passed for weeks.

By parsing: each name, attribute and constant key a template under templates/v2 READS is looked
for among what the product's Python makes (a keyword, a parameter, an attribute, a definition,
any word of a short string) and what a template itself sets (a `set`, a macro and its
arguments, a `with`, a loop variable, an import, a dict's key). Coarse on purpose: it asks only
whether the word is made ANYWHERE, so it never refuses a key built from parts it can see, and
it does not say the right page was handed it.
"""

import ast
import functools
import os
import re

from jinja2 import Environment, nodes

from tests import source_index

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Made by a pattern no word search sees, each with the code that makes it.
BUILT = {"added_more": "modules/nsot/export_op.py, f\"{part}_more\"",
         "removed_more": "modules/nsot/export_op.py, f\"{part}_more\"",
         "changed_more": "modules/nsot/export_op.py, f\"{part}_more\""}
#: What Jinja and Flask's request hand every template.
GIVEN = {"loop", "caller", "varargs", "kwargs", "namespace", "cycler", "joiner", "range", "dict",
         "index", "index0", "revindex", "first", "last", "length", "cycle", "changed",
         "previtem", "nextitem", "request", "config", "session", "g", "url_for",
         "url_root", "full_path"}
GIVEN |= set(dir(str)) | set(dir(dict)) | set(dir(list))


def made_by_python(text: str) -> set:
    """The words *text*, a Python file, makes."""
    out = set()
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            if len(n.value) < 400:                       # a key, never a page of prose
                out |= set(re.findall(r"[A-Za-z_]\w*", n.value))
        elif isinstance(n, ast.keyword) and n.arg:
            out.add(n.arg)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, ast.Attribute):
            out.add(n.attr)
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            out.add(n.target.id)
    return out


def of_template(text: str) -> tuple:
    """``(reads, sets)`` of a template: *reads* ``[(line, word)]``, *sets* the words it makes."""
    tree = Environment(extensions=["jinja2.ext.do", "jinja2.ext.loopcontrols"]).parse(text)
    reads, sets = [], set()
    for n in tree.find_all(nodes.Node):
        if isinstance(n, nodes.Name):
            if n.ctx == "load":
                reads.append((n.lineno, n.name))
            else:
                sets.add(n.name)
        elif isinstance(n, nodes.Getattr):
            reads.append((n.lineno, n.attr))
        elif isinstance(n, nodes.Getitem) and isinstance(n.arg, nodes.Const) \
                and isinstance(n.arg.value, str) and n.arg.value.isidentifier():
            reads.append((n.lineno, n.arg.value))
        elif isinstance(n, nodes.Macro):
            sets.add(n.name)
        elif isinstance(n, nodes.NSRef):
            sets.add(n.attr)
        elif isinstance(n, nodes.Keyword):
            sets.add(n.key)
        elif isinstance(n, nodes.Pair) and isinstance(n.key, nodes.Const):
            sets.add(str(n.key.value))
        elif isinstance(n, nodes.Import):
            sets.add(n.target)
        elif isinstance(n, nodes.FromImport):
            sets |= {x[1] if isinstance(x, tuple) else x for x in n.names}
    return reads, sets


@functools.lru_cache(maxsize=1)
def _scan() -> tuple:
    """``(templates, reads, unmade)`` of the product, *unmade* ``["file:line word"]``."""
    made = set(GIVEN) | set(BUILT)
    for path in source_index.tracked("app.py", "modules", "routes", suffix=".py"):
        with open(path, encoding="utf-8") as fh:
            made |= made_by_python(fh.read())
    read = {}
    for path in source_index.tracked("templates/v2", suffix=".html"):
        with open(path, encoding="utf-8") as fh:
            read[os.path.relpath(path, ROOT)], sets = of_template(fh.read())
        made |= sets
    return (len(read), sum(map(len, read.values())),
            sorted({f"{f}:{line} {w}" for f, rows in read.items() for line, w in rows
                    if w not in made}))


def test_every_name_a_template_reads_is_made_somewhere():
    templates, reads, unmade = _scan()
    assert templates > 300 and reads > 50_000, "the scan read too little to mean anything"
    assert unmade == [], ("nothing makes these names, so each draws as an empty string: "
                          + ", ".join(unmade))


def test_a_name_built_from_parts_is_built_where_it_says():
    for word, where in BUILT.items():
        path, _, pattern = where.partition(", ")
        with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
            assert pattern in fh.read(), f"{word}: {path} no longer builds it"


def test_the_scan_finds_a_planted_name_key_and_attribute():
    """A name, an attribute and a constant key no one makes are each found, and one a template
    sets itself or Python makes is not."""
    reads, sets = of_template(
        "{% set mine = 1 %}{{ mine }}{{ gone }}{{ row.lost }}{{ row['missing'] }}{{ row.kept }}")
    made = sets | made_by_python("def page(row):\n    return {'kept': 1}\n")
    assert [w for _line, w in reads if w not in made] == ["gone", "lost", "missing"]
