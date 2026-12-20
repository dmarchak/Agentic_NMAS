"""A start reads the AI calls record's kept rows from the copy the last start wrote, not the
record from its first byte (C1980).

Measured on the NMAS host, 2026-12-20: the record is 568 MB (40,226 rows), 500 MB of it the
requests no kept row holds. Parsing it took 10.8 s in a quiet process and 66 s of the app's
start, which nothing answers before; its rows as they are kept are 68 MB, read back in 1.1 s.

On the record's own writers (`calls.record`), a "start" here being this process with nothing
kept:

- a second start parses no line the first had read, only those appended since, and every read
  of the record (`kept_all`, a day's spend, a call found whole) is what a whole read answers;
- each start brings the copy up to date by its new rows alone;
- the copy is refused, and the record read whole and the copy written again, when the record
  was replaced, cut short or rewritten in place, when the copy was cut short, holds a row fewer
  or a torn row, or left out other keys;
- the copy holds no request, and is its owner's alone.
"""
import json
import os
import stat

import pytest

from modules import records_migrate as RM
from modules.ai import calls


@pytest.fixture
def record(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr(RM, "_kept", {})
    for n in range(5):
        _call(n)
    return tmp_path


def _call(n, **more):
    calls.record(dict({"id": f"ai-{n:016x}", "feature": "explain", "verdict": "ok",
                       "cost_usd": 0.25, "request": {"system": f"the request of call {n}"},
                       "response": f"answer {n} \\u2028 \ud83d\ude00"}, **more))


def _start(monkeypatch):
    """A start: nothing kept, then the warm-up. The bytes it parsed as whole rows of the
    record (`_tail_rows`), and how many rows it took from the copy."""
    monkeypatch.setattr(RM, "_kept", {})
    whole, real, took, seed = [], RM._tail_rows, [], RM.kept_seed

    def counted(path, *a, **kw):
        whole.append(os.path.basename(path))
        return real(path, *a, **kw)

    def seeded(*a, **kw):
        took.append(seed(*a, **kw))
        return took[-1]
    with monkeypatch.context() as m:
        m.setattr(RM, "_tail_rows", counted)
        m.setattr(RM, "kept_seed", seeded)
        calls.warm()
    return {"whole": whole, "took": took[0]}


def _whole():
    """Every row of the record less its request, read from its first byte."""
    with open(calls._path(), encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    return [{k: v for k, v in r.items() if k not in calls.WINDOW_WITHOUT} for r in rows]


def _copy():
    with open(calls._kept_path(), "rb") as fh:
        return fh.read()


class TestASecondStart:
    def test_it_parses_only_what_was_appended_since_and_reads_the_same(self, record,
                                                                       monkeypatch):
        first = _start(monkeypatch)
        assert first == {"whole": ["ai_calls.jsonl"], "took": 0}
        _call(5, cost_usd=0.5)
        second = _start(monkeypatch)
        assert second == {"whole": [], "took": 5}
        _call(6)
        assert calls.kept_all()["rows"] == _whole()
        assert len(calls.kept_all()["rows"]) == 7
        spent = calls.spent_usd(calls.today())
        assert (spent["state"], spent["usd"], spent["calls"]) == ("ok", 2.0, 7)
        found = calls.find("ai-" + "0" * 15 + "1")
        assert found["row"]["request"] == {"system": "the request of call 1"}, "the call, whole"

    def test_each_start_adds_its_new_rows_alone(self, record, monkeypatch):
        _start(monkeypatch)
        before = _copy()
        _start(monkeypatch)
        assert _copy() == before, "nothing appended, nothing written"
        _call(5)
        _start(monkeypatch)
        after = _copy()
        assert after.startswith(before) and after.count(b"answer 5") == 1
        assert after.count(b"answer 1 ") == 1
        assert _start(monkeypatch)["took"] == 6

    def test_the_copy_holds_no_request_and_is_the_owners_alone(self, record, monkeypatch):
        _start(monkeypatch)
        assert b"the request of call" not in _copy() and b"answer 4" in _copy()
        assert stat.S_IMODE(os.stat(calls._kept_path()).st_mode) == 0o600


def _replaced(path):
    with open(path, "rb") as fh:
        data = fh.read()
    with open(path + ".x", "wb") as fh:
        fh.write(data)
    os.replace(path + ".x", path)


def _cut(path):
    with open(path, "rb") as fh:
        lines = fh.read().splitlines(keepends=True)
    with open(path, "r+b") as fh:
        fh.truncate(sum(map(len, lines[:-1])))


def _rewritten(path):
    with open(path, "r+b") as fh:
        data = fh.read()
        at = data.rindex(b'"ok"')
        fh.seek(at)
        fh.write(b'"no"')


def _torn_row(path):
    with open(path, "r+b") as fh:
        fh.write(b"[")


def _row_gone(path):
    with open(path, "rb") as fh:
        lines = fh.read().splitlines(keepends=True)
    with open(path, "r+b") as fh:
        fh.write(b"".join(lines[1:]))
        fh.truncate()


class TestACopyThatIsNotTheRecords:
    @pytest.mark.parametrize("which, harm", [
        ("record", _replaced), ("record", _cut), ("record", _rewritten),
        ("copy", _cut), ("copy", _torn_row), ("copy", _row_gone)],
        ids=["the record replaced", "the record cut", "the record rewritten",
             "the copy cut", "a torn row", "a row gone"])
    def test_it_is_refused_and_written_again(self, record, monkeypatch, which, harm):
        _start(monkeypatch)
        harm(calls._path() if which == "record" else calls._kept_path())
        assert _start(monkeypatch) == {"whole": ["ai_calls.jsonl"], "took": 0}
        rows = calls.kept_all()["rows"]
        assert rows == _whole() and len(rows) in (4, 5)
        assert _start(monkeypatch) == {"whole": [], "took": len(rows)}, "written again"

    def test_one_that_left_out_other_keys_is_refused(self, record, monkeypatch):
        _start(monkeypatch)
        monkeypatch.setattr(calls, "WINDOW_WITHOUT", ("request", "response"))
        assert _start(monkeypatch)["took"] == 0
        assert all("response" not in r for r in calls.kept_all()["rows"])

    def test_one_that_cannot_be_written_leaves_the_start_as_it_was(self, record, monkeypatch,
                                                                   caplog):
        os.mkdir(calls._kept_path())
        calls.warm()
        assert "could not be written for the next start" in caplog.text
        assert calls.kept_all()["rows"] == _whole()
