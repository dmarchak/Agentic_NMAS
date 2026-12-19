"""scripts/nmas-fidelity: which fidelity records are stale, and the line and hash a comparison
writes. It writes a hash only with words, only for a record whose templates changed, and to all
the records named or to none; what it writes passes tests/test_board_fidelity.py's own check."""

import importlib.machinery
import importlib.util
import os
import types

import pytest

from tests import test_board_fidelity as F

SCRIPT = os.path.join(F.ROOT, "scripts", "nmas-fidelity")
WORDS = "a row's button now reads Open; the rows region looked at, its verdict unchanged"


def _main(argv):
    loader = importlib.machinery.SourceFileLoader("nmas_fidelity", SCRIPT)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod.main(argv)


@pytest.fixture
def tool(tmp_path, monkeypatch):
    """The script over a checkout of two records, `one.md` and `two.md`, each comparing one
    template of its own and one they share."""
    v2 = tmp_path / "templates" / "v2"
    v2.mkdir(parents=True)
    (tmp_path / "docs" / "fidelity").mkdir(parents=True)
    monkeypatch.setattr(F, "ROOT", str(tmp_path))
    monkeypatch.setattr(F, "FIDELITY", str(tmp_path / "docs" / "fidelity"))
    monkeypatch.setattr(F, "RECORDS", {"one.html": "one.md"})
    monkeypatch.setattr(F, "COMPONENTS", {"two.html": "two.md"})
    for name in ("one", "two", "base"):
        (v2 / f"{name}.html").write_text(f"<p>{name}</p>", encoding="utf-8")
    for name in ("one", "two"):
        paths = [f"templates/v2/{name}.html", "templates/v2/base.html"]
        (tmp_path / "docs" / "fidelity" / f"{name}.md").write_text(
            f"# Fidelity: {name}\n\nTemplates compared: {', '.join(paths)}\n"
            f"Templates sha256: `{F.templates_hash(paths)}`\n\n| Region | Board |\n",
            encoding="utf-8")
    return types.SimpleNamespace(main=_main, root=tmp_path, v2=v2)


def _text(tool, name):
    return (tool.root / "docs" / "fidelity" / name).read_text(encoding="utf-8")


def _words(tool, text):
    path = tool.root / "words.txt"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_only_the_records_whose_templates_changed_are_listed(tool, capsys):
    assert tool.main([]) == 0
    assert "0 of 2 records stale" in capsys.readouterr().out
    (tool.v2 / "one.html").write_text("<p>one, changed</p>", encoding="utf-8")
    assert tool.main([]) == 1
    out = capsys.readouterr().out
    assert "STALE docs/fidelity/one.md" in out and "two.md" not in out
    (tool.v2 / "base.html").write_text("<p>base, changed</p>", encoding="utf-8")
    assert tool.main([]) == 1
    assert "2 of 2 records stale" in capsys.readouterr().out


def test_a_comparison_writes_its_words_and_the_hash_the_check_reads(tool):
    (tool.v2 / "one.html").write_text("<p>one, changed</p>", encoding="utf-8")
    assert tool.main(["again", "--words", _words(tool, WORDS + "\n"), "one.md"]) == 0
    r = F._record("one.md")
    assert r["digest"] == F.templates_hash(r["paths"])
    lines = r["text"].split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("Templates sha256"))
    assert lines[at - 1].startswith("Compared again 20") and lines[at - 1].endswith(f"({WORDS})")
    assert lines[-2] == "| Region | Board |", "the rest of the record is as it was"


@pytest.mark.parametrize("names, words, why", [
    (["one.md"], "updated", "under 40"),
    (["one.md", "nosuch.md"], WORDS, "no such record: nosuch.md"),
    (["one.md", "two.md"], WORDS, "as they were compared: two.md"),
])
def test_a_refusal_writes_nothing(tool, capsys, names, words, why):
    (tool.v2 / "one.html").write_text("<p>one, changed</p>", encoding="utf-8")
    before = _text(tool, "one.md"), _text(tool, "two.md")
    assert tool.main(["again", "--words", _words(tool, words), *names]) == 2
    assert why in capsys.readouterr().err
    assert (_text(tool, "one.md"), _text(tool, "two.md")) == before
