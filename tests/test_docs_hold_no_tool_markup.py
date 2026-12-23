"""No tracked document holds a line of an editing tool's markup (C4236: three fidelity records
ended with `</content>` and `</invoke>`, written into them by an edit, and read by no screen and
no test's verdict, so nothing said so for a month).

One purpose: a line that is only such a tag, in any tracked file under docs/ or CLAUDE.md, is
named; the scan reads every document (a floor) and finds a planted line.
"""
import os
import re

from tests.source_index import ROOT, tracked

#: A line that is only an opening or closing tag of the editing tools' call markup.
TOOL_MARKUP = re.compile(
    r"^\s*</?(content|invoke|parameter|antml:[a-z_]+|function_calls)\b[^>]*>\s*$")


def _markup_lines(paths):
    read, found = 0, []
    for path in paths:
        read += 1
        with open(path, encoding="utf-8", errors="replace") as fh:
            found += [f"{os.path.relpath(path, ROOT)}:{i}" for i, line in enumerate(fh, 1)
                      if TOOL_MARKUP.match(line)]
    return read, found


def test_c4236_no_document_holds_tool_markup():
    read, found = _markup_lines(tracked("docs", "CLAUDE.md", suffix=(".md", ".txt")))
    assert read > 200, f"the scan read {read} documents"
    assert found == [], f"tool markup left in a document: {found}"


def test_the_scan_finds_a_planted_line(tmp_path):
    planted = tmp_path / "planted.md"
    planted.write_text("| a | b |\n</content>\n</invoke>\nprose naming `</invoke>` in a sentence\n",
                       encoding="utf-8")
    read, found = _markup_lines([str(planted)])
    assert read == 1 and [f.rsplit(":", 1)[1] for f in found] == ["2", "3"], found
