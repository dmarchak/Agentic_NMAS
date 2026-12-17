"""A record's time (`records_migrate._at`) read without `strptime` (C1980).

Measured on the NMAS host, 2026-12-17: the first read of the AI calls record in a process
(`calls.kept_all`, 40,159 rows) took 15.4 s profiled, 3.9 s of it in `strptime`, two stamps a
row: the start's warm-up (modules/warmup.py) pays it before `/health` says ready.

- `_at` answers exactly what ``strptime(at, "%Y-%m-%dT%H:%M:%SZ")`` answered, for Mercury's own
  stamps, out-of-range values (None either way), the forms `strptime` also takes (a one-digit
  month), and what is no stamp at all;
- reading a record of Mercury's stamps calls `strptime` for none of them (work counted, never
  timed: docs/TESTING.md, performance tests assert on work).
"""
import datetime
import json
import random

import pytest

from modules import records_migrate as R


def _by_strptime(value):
    """The parse `_at` replaced, as it was."""
    try:
        return datetime.datetime.strptime(value or "", "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return None


def _stamps(n=2000, seed=3166):
    rnd = random.Random(seed)
    lo = datetime.datetime(1970, 1, 1).timestamp()
    hi = datetime.datetime(2100, 1, 1).timestamp()
    return [datetime.datetime.fromtimestamp(rnd.uniform(lo, hi), datetime.timezone.utc)
            .strftime("%Y-%m-%dT%H:%M:%SZ") for _ in range(n)]


EDGES = ["2026-12-17T23:59:60Z", "2026-12-17T23:59:61Z", "0000-01-01T00:00:00Z",
         "2026-00-01T00:00:00Z", "2026-13-01T00:00:00Z", "2026-02-29T00:00:00Z",
         "2024-02-29T00:00:00Z", "2026-12-32T00:00:00Z", "2026-12-17T24:00:00Z",
         "2026-12-17T23:60:00Z", "9999-12-31T23:59:59Z",
         # Forms strptime takes that are not Mercury's stamp: they take its path.
         "2026-1-01T00:00:00Z", "2026-01-1T0:0:0Z", "２０２６-12-17T00:00:00Z",
         # Not a stamp.
         "", "2026-12-17T00:00:00", "2026-12-17 00:00:00Z", " 2026-12-17T00:00:00Z",
         "2026-12-17T00:00:00Z ", "2026-12-17T00:00:00.5Z", "2026-12-17T00:00:00+00:00",
         "yesterday"]


class TestTheSameAnswer:
    @pytest.mark.parametrize("value", EDGES + [None, 0, 1765929600, [], {}])
    def test_each_edge_is_answered_as_strptime_answered_it(self, value):
        assert R._at({"at": value}) == _by_strptime(value), value

    def test_mercury_s_own_stamps_are_answered_as_strptime_answered_them(self):
        stamps = _stamps()
        got = [R._at({"at": s}) for s in stamps]
        assert got == [_by_strptime(s) for s in stamps]
        assert all(g is not None and g.tzinfo is datetime.timezone.utc for g in got)

    def test_a_row_with_no_at_has_none(self):
        assert R._at({}) is None and R._at({"kind": "x"}) is None


class TestTheWork:
    def test_a_record_of_mercury_s_stamps_reads_without_strptime(self, tmp_path,
                                                                 monkeypatch):
        import _strptime

        called = []
        real = _strptime._strptime_datetime

        def counted(*a, **k):
            called.append(a[1] if len(a) > 1 else "")
            return real(*a, **k)
        monkeypatch.setattr(_strptime, "_strptime_datetime", counted)
        stamps = sorted(_stamps(500))
        path = tmp_path / "record.jsonl"
        path.write_text("".join(json.dumps({"at": s, "n": i}) + "\n"
                                for i, s in enumerate(stamps)), encoding="utf-8")
        floor = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
        rows = R._tail_rows(str(path), floor, skip_unparsable=False)
        assert [r["n"] for r in rows] == list(range(500))
        assert called == [], f"strptime read {len(called)} of Mercury's stamps"
        # The path it replaced still answers a stamp that is not Mercury's form.
        assert R._at({"at": "2026-1-01T00:00:00Z"}) is not None and len(called) == 1
