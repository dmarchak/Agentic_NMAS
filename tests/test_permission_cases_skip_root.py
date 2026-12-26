"""C2479: a test whose case is a permission refusal skips as root.

A test builds an unreadable or unwritable file or folder by taking the owner's read or write
bit away (`chmod` to a mode without 0o600); root reads and writes it whatever its mode, so run
as root (the local CI's act jobs, docs/LOCAL_CI.md section 10) the refusal never happens and
the test fails where GitHub's `runner` user passes it (measured 2026-12-26: both unguarded
tests failed under `unshare -r`). Every such `chmod` with a constant mode sits under a skip on
``os.geteuid() == 0``: its module's ``pytestmark``, a ``pytest.mark.skipif`` on its test or
class, or the ``marks`` of the ``pytest.param`` it is built in.
"""

import ast
import os

from tests import source_index

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = "geteuid() == 0"


def _src(source: str, node) -> str:
    return ast.get_source_segment(source, node) or ""


def unguarded(source: str, name: str = "<planted>") -> tuple:
    """``(found, unguarded)``: every constant-mode ``chmod`` in *source* that takes the
    owner's read or write bit away, as ``name:line``, and those of them under no root skip."""
    tree = ast.parse(source)
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    module_guarded = any(
        isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark"
                                          for t in n.targets) and GUARD in _src(source, n)
        for n in tree.body)
    found, bare = [], []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "chmod" and node.args):
            continue
        mode = node.args[-1]
        if not (isinstance(mode, ast.Constant) and isinstance(mode.value, int)
                and mode.value & 0o600 != 0o600):
            continue
        where = f"{name}:{node.lineno}"
        found.append(where)
        guarded, up = module_guarded, parents.get(node)
        while up is not None and not guarded:
            if (isinstance(up, ast.Call) and _src(source, up.func) == "pytest.param"
                    and any(k.arg == "marks" and GUARD in _src(source, k.value)
                            for k in up.keywords)):
                guarded = True
            elif isinstance(up, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                guarded = any(_src(source, d).startswith("pytest.mark.skipif")
                              and GUARD in _src(source, d) for d in up.decorator_list)
            up = parents.get(up)
        if not guarded:
            bare.append(where)

    def line(w):
        return int(w.rsplit(":", 1)[1])
    return sorted(found, key=line), sorted(bare, key=line)


def test_every_permission_refusal_case_skips_as_root():
    found, bare = [], []
    for path in source_index.tracked("tests", suffix=".py", recursive=False):
        with open(path, encoding="utf-8") as fh:
            got = unguarded(fh.read(), os.path.relpath(path, ROOT))
        found += got[0]
        bare += got[1]
    # The floor: the cases there were when the scan was written (13, 2026-12-26).
    assert len(found) >= 13, found
    assert not bare, (f"{len(bare)} permission-refusal case(s) with no skip as root, which "
                      f"fail run as root (C2479): {bare}")


def test_the_scan_finds_a_planted_case_and_takes_each_kind_of_guard():
    bare = "import os\n\ndef test_x(tmp_path):\n    os.chmod(tmp_path, 0)\n"
    assert unguarded(bare) == (["<planted>:4"], ["<planted>:4"])
    readable = "def test_x(p):\n    p.chmod(0o640)\n"
    assert unguarded(readable) == ([], [])
    marked = ("import os, pytest\n\n"
              "@pytest.mark.skipif(os.geteuid() == 0, reason='root')\n"
              "def test_x(p):\n    p.chmod(0o444)\n")
    assert unguarded(marked) == (["<planted>:5"], [])
    module = ("import os, pytest\npytestmark = pytest.mark.skipif(os.geteuid() == 0, "
              "reason='root')\n\nclass TestX:\n    def test_x(self, p):\n        p.chmod(0)\n")
    assert unguarded(module) == (["<planted>:6"], [])
    param = ("import os, pytest\n\n"
             "@pytest.mark.parametrize('plant', [\n"
             "    lambda p: p.unlink(),\n"
             "    pytest.param(lambda p: os.chmod(p, 0o500), marks=pytest.mark.skipif(\n"
             "        os.geteuid() == 0, reason='root')),\n"
             "    lambda p: os.chmod(p, 0o400),\n"
             "    pytest.param(lambda p: os.chmod(p, 0), marks=pytest.mark.xfail),\n"
             "])\ndef test_x(plant):\n    pass\n")
    # A param's other marks are no skip as root; nor is a decorator other than skipif.
    assert unguarded(param) == (["<planted>:5", "<planted>:7", "<planted>:8"],
                                ["<planted>:7", "<planted>:8"])
    other = ("import os, pytest\n\n"
             "@pytest.mark.xfail(os.geteuid() == 0, reason='root')\n"
             "def test_x(p):\n    p.chmod(0)\n")
    assert unguarded(other) == (["<planted>:5"], ["<planted>:5"])
