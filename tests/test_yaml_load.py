"""C2330: Mercury's code reads YAML one way, `modules/yaml_load.safe_load`, libyaml's safe loader
where libyaml is installed (about 8 times PyYAML's pure-Python loader on the repository's own
YAML, 2026-11-03).

The shape: no call to `yaml.safe_load`, `yaml.load` or their `_all` forms in `modules/`,
`routes/` or `app.py` outside `modules/yaml_load.py`, but the one named below with why. Found by
parsing, never by a substring; the population has a floor, and a planted call is found.
"""

import ast
import os

import pytest
import yaml

from tests import source_index
from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOADS = {"safe_load", "load", "safe_load_all", "load_all", "full_load", "unsafe_load"}

#: (file, the Loader it names) -> why it is not `yaml_load.safe_load`.
KEPT = {
    ("modules/apps/manifest.py", "_UniqueKeys"): "a SafeLoader subclass that refuses a "
    "duplicate key, which a manifest must not carry; the check is the loader's own",
}


def _sources():
    return {os.path.relpath(p, ROOT): p
            for p in tracked("app.py", "modules", "routes", suffix=".py")}


def direct_loads(sources: dict) -> list:
    """[(file, line, the Loader it names or "")] for each direct call of a yaml load."""
    found = []
    for rel, src in sorted(sources.items()):
        if rel == "modules/yaml_load.py":
            continue
        # A path is the process's one parse of it (tests/source_index.py, C3594); a planted
        # source's text is parsed here.
        for node in ast.walk(ast.parse(src) if "\n" in src else source_index.tree(src)):
            f = getattr(node, "func", None)
            if (isinstance(node, ast.Call) and isinstance(f, ast.Attribute)
                    and f.attr in LOADS and isinstance(f.value, ast.Name)
                    and f.value.id == "yaml"):
                named = next((ast.unparse(k.value) for k in node.keywords if k.arg == "Loader"),
                             "")
                found.append((rel, node.lineno, named))
    return found


def callers(sources: dict) -> int:
    """How many calls of `yaml_load.safe_load` the sources make."""
    n = 0
    for rel, src in sources.items():
        for node in ast.walk(source_index.tree(src)):
            f = getattr(node, "func", None)
            if (isinstance(node, ast.Call) and isinstance(f, ast.Attribute)
                    and f.attr == "safe_load" and isinstance(f.value, ast.Name)
                    and f.value.id == "yaml_load"):
                n += 1
    return n


def test_every_yaml_read_goes_through_the_one_loader():
    left = [x for x in direct_loads(_sources()) if (x[0], x[2]) not in KEPT]
    assert left == [], (
        "read YAML with modules.yaml_load.safe_load (libyaml's safe loader where installed, "
        "C2330), or name the call in KEPT with why")


def test_the_population_has_its_floor_and_each_kept_call_exists():
    assert callers(_sources()) >= 38
    assert set(KEPT) <= {(f, n) for f, _l, n in direct_loads(_sources())}


def test_a_planted_call_is_found():
    planted = {"modules/planted.py": "import yaml\n\ndef f(t):\n    return yaml.safe_load(t)\n",
               "routes/planted.py": "import yaml\nx = yaml.load('a: 1', Loader=yaml.Loader)\n"}
    assert direct_loads(planted) == [("modules/planted.py", 4, ""),
                                     ("routes/planted.py", 2, "yaml.Loader")]


class TestTheLoader:
    def test_it_is_libyaml_s_where_present_and_a_safe_one_always(self):
        from modules import yaml_load
        got = yaml_load.loader()
        assert got is getattr(yaml, "CSafeLoader", None) or got is yaml.SafeLoader
        if getattr(yaml, "__with_libyaml__", False):
            assert got is yaml.CSafeLoader

    def test_it_reads_a_string_and_an_open_file_as_safe_load_does(self, tmp_path):
        from modules import yaml_load
        text = "a: 1\nb: [x, 'y', 2026-12-07]\nc: {d: null}\n"
        p = tmp_path / "x.yml"
        p.write_text(text)
        assert yaml_load.safe_load(text) == yaml.safe_load(text)
        with open(p, encoding="utf-8") as fh:
            assert yaml_load.safe_load(fh) == yaml.safe_load(text)
        assert yaml_load.safe_load("") is None and yaml_load.safe_load("- 1\n") == [1]

    def test_it_refuses_what_a_safe_loader_refuses(self):
        from modules import yaml_load
        with pytest.raises(yaml.YAMLError):
            yaml_load.safe_load("a: !!python/object/apply:os.system ['true']\n")
