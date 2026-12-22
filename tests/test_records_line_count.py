"""C4624: the records-check reader counts each line store's lines by reading only what was
appended since its last count.

It read every store's file whole every five minutes to count it: on the NMAS host
(2026-12-22) the AI calls record was 40,283 lines in 567.6 MB, 1.9 s and a list of every line
on each read. The count must still be `_file`'s count, whatever the file holds: blank and
whitespace-only lines left out, an unterminated last line counted, a file replaced or cut
short counted again from its start.
"""
import json
import os


def _write(path, text, mode="w"):
    with open(path, mode, encoding="utf-8", newline="") as fh:
        fh.write(text)


def test_the_count_is_the_files_whatever_it_holds(tmp_path):
    from modules import records_migrate as RM
    p = str(tmp_path / "x.jsonl")
    shapes = ['{"a": 1}\n', "\n", "   \n", '{"b": "é ü"}\n', '{"c": 3}\r\n', '{"d": 4}']
    _write(p, "")
    for piece in shapes:
        _write(p, piece, "a")
        assert RM.line_count(p) == len(RM._file(p)), piece
    assert RM.line_count(p) == 4


def test_only_what_was_appended_is_read(tmp_path):
    """A byte before the place last counted to is never read again: a line rewritten in
    place, the same length, is not seen (a line store is only appended to)."""
    from modules import records_migrate as RM
    p = str(tmp_path / "x.jsonl")
    _write(p, "".join(json.dumps({"n": i}) + "\n" for i in range(3)))
    assert RM.line_count(p) == 3
    with open(p, "r+b") as fh:                 # the first line blanked in place
        fh.write(b" " * len(json.dumps({"n": 0})))
    assert len(RM._file(p)) == 2 and RM.line_count(p) == 3
    _write(p, json.dumps({"n": 3}) + "\n", "a")
    assert RM.line_count(p) == 4


def test_an_unterminated_line_counts_once_until_it_is_finished(tmp_path):
    from modules import records_migrate as RM
    p = str(tmp_path / "x.jsonl")
    _write(p, '{"a": 1}\n{"b": ')
    assert RM.line_count(p) == 2 == len(RM._file(p))
    _write(p, '2}\n', "a")
    assert RM.line_count(p) == 2 == len(RM._file(p))
    _write(p, '{"c": 3}\n', "a")
    assert RM.line_count(p) == 3


def test_a_file_replaced_or_cut_short_is_counted_again(tmp_path):
    from modules import records_migrate as RM
    p = str(tmp_path / "x.jsonl")
    _write(p, "".join(json.dumps({"n": i}) + "\n" for i in range(5)))
    assert RM.line_count(p) == 5
    # Another inode, longer, its lines longer too: read on from the old place, it would count
    # whatever newlines lie past it.
    _write(p + ".new", "".join(json.dumps({"replaced": i}) + "\n" for i in range(9)))
    os.replace(p + ".new", p)
    assert RM.line_count(p) == 9
    with open(p, "r+", encoding="utf-8") as fh:  # the same inode, shorter
        fh.truncate(len(json.dumps({"replaced": 0})) + 1)
    assert RM.line_count(p) == 1 == len(RM._file(p))


def test_an_absent_file_is_none_and_forgotten(tmp_path):
    from modules import records_migrate as RM
    p = str(tmp_path / "x.jsonl")
    assert RM.line_count(p) == 0 and RM.line_count("") == 0
    _write(p, '{"a": 1}\n')
    assert RM.line_count(p) == 1
    os.remove(p)
    assert RM.line_count(p) == 0 and p not in RM._line_counts


def test_the_reader_counts_a_store_without_reading_it_whole(monkeypatch, tmp_path):
    from modules import records_migrate as RM
    from modules.readers import records_check
    p = str(tmp_path / "deploy_receipts.jsonl")
    _write(p, '{"id": "a"}\n{"id": "b"}\n')
    monkeypatch.setattr(RM, "file_networks", lambda name: {"Default": p}
                        if name == "receipts" else {})

    def whole(_path):
        raise AssertionError("a store's file was read whole to count it")
    monkeypatch.setattr(RM, "_file", whole)
    got = records_check.read()["stores"]["receipts"]
    assert got["files"] == {"Default": 2} and got["check"] is None
