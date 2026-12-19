"""docs/handoff/latest.md is what the next session reads first, so it stays short (one of the
operator's five speed-ups, 2026-12-18): each session had added its part above the last one's, and
it reached 21,931 words. A session rewrites it and keeps the previous one as
docs/handoff/<yyyy-mm-dd>.md (docs/handoff/START.md, "The 02:30 handover")."""

import os
import re

HANDOFF = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "handoff")
#: About five minutes' reading. The session of 2026-12-18's own part alone was 1,360 words.
MAX_WORDS = 1500


def offences(text: str, files) -> list:
    """What is wrong with a handoff: its length, more than one session's part, or an archive it
    names that is not in *files*."""
    out = []
    words = len(text.split())
    if words > MAX_WORDS:
        out.append(f"{words} words, over {MAX_WORDS}: keep this session's part and move the rest "
                   "to docs/handoff/<yyyy-mm-dd>.md")
    sessions = re.findall(r"^## The session.*$", text, re.M)
    if len(sessions) != 1:
        out.append(f"{len(sessions)} session parts, not one")
    named = set(re.findall(r"docs/handoff/(\d{4}-\d\d-\d\d\.md)", text))
    if not named:
        out.append("it names no earlier handoff")
    out += [f"it names docs/handoff/{n}, which is not there" for n in sorted(named - set(files))]
    return out


def test_the_handoff_is_one_short_session_and_names_the_one_before():
    with open(os.path.join(HANDOFF, "latest.md"), encoding="utf-8") as fh:
        assert offences(fh.read(), os.listdir(HANDOFF)) == []


def test_each_way_it_grows_is_found():
    good = "## The session of today\n\nThe one before: docs/handoff/2026-01-01.md.\n"
    files = ["2026-01-01.md"]
    assert offences(good, files) == []
    assert "over 1500" in offences(good + "word " * MAX_WORDS, files)[0]
    assert offences(good + "## The session of yesterday\n", files) == [
        "2 session parts, not one"]
    assert offences(good, []) == ["it names docs/handoff/2026-01-01.md, which is not there"]
    assert offences("## The session of today\n", files) == ["it names no earlier handoff"]
