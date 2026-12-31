"""scripts/nmas-publish-scan (C451): a file about to be published by link (a design canvas's
board) is scanned by the repository's own publication check before it leaves, and the scan
never prints a denylist term; with no denylist it cannot pass."""

import os
from importlib.machinery import SourceFileLoader

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#: Values built from parts, so this file holds none of the shapes it plants.
TERM = "9ZZ" + "PLANTED" + "001"
MAIL = "someone" + "@" + "corp-mail" + ".io"


def _tool():
    """The script, loaded in each test's own body: absent, the test itself fails."""
    return SourceFileLoader("nmas_publish_scan",
                            os.path.join(ROOT, "scripts", "nmas-publish-scan")).load_module()


@pytest.fixture
def denylist(tmp_path):
    p = tmp_path / "denylist.txt"
    p.write_text("# a comment\nother-term\n" + TERM + "\n", encoding="utf-8")
    return str(p)


def _board(tmp_path, text, name="board.html"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_a_board_holding_a_denylisted_term_is_refused_without_printing_it(tmp_path,
                                                                          denylist, capsys):
    S = _tool()
    board = _board(tmp_path, f"<p>serial</p>\n<p>the shared serial {TERM} is refused</p>\n")
    assert S.main(["--denylist", denylist, board]) == 1
    out = capsys.readouterr().out
    assert f"{board}:2: local denylist: term 2 of the denylist" in out
    assert TERM not in out, "the scan printed the term it found"
    assert "1 file(s), 1 finding(s)" in out


def test_every_rule_of_the_repository_s_check_applies(tmp_path, denylist, capsys):
    S = _tool()
    home = "/" + "home" + "/someone/x"
    board = _board(tmp_path, f"<p>{MAIL}</p>\n<p>{home}</p>\n")
    assert S.main(["--denylist", denylist, board]) == 1
    out = capsys.readouterr().out
    assert f"{board}:1: email: {MAIL}" in out and f"{board}:2: home directory:" in out


def test_a_board_drawn_from_placeholders_passes(tmp_path, denylist, capsys):
    S = _tool()
    clean = _board(tmp_path, "<p>9EXAMPLE001 at 192.0.2.10, <operator></p>\n")
    other = _board(tmp_path, "<p>nothing here</p>\n", "other.html")
    assert S.main(["--denylist", denylist, clean, other]) == 0
    assert "2 file(s), 0 finding(s)" in capsys.readouterr().out


def test_with_no_denylist_nothing_is_said_to_pass(tmp_path, capsys):
    S = _tool()
    board = _board(tmp_path, "<p>nothing here</p>\n")
    assert S.main(["--denylist", str(tmp_path / "absent.txt"), board]) == 78
    assert "cannot be scanned whole" in capsys.readouterr().err


def test_no_file_and_an_unreadable_file_are_said(tmp_path, denylist, capsys):
    S = _tool()
    assert S.main([]) == 2
    binary = tmp_path / "shot.png"
    binary.write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe")
    assert S.main(["--denylist", denylist, str(binary)]) == 66
    assert "cannot be read as text" in capsys.readouterr().err
