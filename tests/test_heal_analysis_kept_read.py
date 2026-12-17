"""The heal analysis record read kept per process (C4558).

Measured on the NMAS host, 2026-12-17: the record is 11.6 MB (1,393 rows), `heal_analysis.read`
parsed it whole on every call (0.23 s), and Needs attention's heal source and the notifier's
two passes call it over and over: 161 of a py-spy record's 966 active samples at rest. It is now
read through `records_migrate._tail_rows_kept`, as the AI calls record is.

On tests/test_heal_decide.py's lab (Default, a real network), the record written by the module's
own writers (`claim`, `claim_told`):

- a second and third read parse no line already read: the whole read runs once, and a row
  written between reads is in the next one;
- a caller changing a row it was handed changes nothing the next read hands out;
- a record replaced by another file is read whole again;
- a line that will not parse, written after a kept read, makes the read unreadable, and once
  that line is mended in place (the same size) every row is read once, none twice
  (`_tail_rows_kept` keeps a batch only once all of it parsed).
"""
import os

import pytest

from modules import records_migrate as RM
from modules.ai import heal_analysis as HA
from tests.test_heal_decide import lab  # noqa: F401 (the fixture)
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture `lab` builds on)

JOB = "heal-kept-read-test"


@pytest.fixture
def whole_reads(monkeypatch):
    """Every whole read of a file `_tail_rows_kept` makes (`_tail_rows`), by path."""
    seen = []
    real = RM._tail_rows

    def counted(path, *a, **kw):
        seen.append(path)
        return real(path, *a, **kw)
    monkeypatch.setattr(RM, "_tail_rows", counted)
    return seen


def _ids(got):
    return [r.get("decision") or r.get("incident") for r in got["rows"]]


class TestKept:
    def test_a_read_parses_only_what_was_appended_since_the_last(self, lab, whole_reads):  # noqa: F811
        assert HA.claim("Default", "hi-000000000001", job=JOB)
        first = HA.read("Default")
        assert first["state"] == "ok" and _ids(first) == ["hi-000000000001"]
        assert HA.claim_told("Default", "hd-000000000002", incident="hi-000000000001",
                             event="healed")
        second = HA.read("Default")
        assert _ids(second) == ["hi-000000000001", "hd-000000000002"]
        assert HA.read("Default")["rows"] == second["rows"]
        assert whole_reads.count(HA.path("Default")) == 1, whole_reads

    def test_a_row_a_caller_changes_is_not_what_the_next_read_hands_out(self, lab):  # noqa: F811
        assert HA.claim("Default", "hi-000000000001", job=JOB)
        handed = HA.read("Default")["rows"][0]
        handed["incident"] = "changed by a caller"
        assert _ids(HA.read("Default")) == ["hi-000000000001"]

    def test_a_record_replaced_by_another_file_is_read_whole(self, lab, whole_reads):  # noqa: F811
        assert HA.claim("Default", "hi-000000000001", job=JOB)
        assert HA.claim("Default", "hi-000000000002", job=JOB)
        assert len(HA.read("Default")["rows"]) == 2
        p = HA.path("Default")
        with open(p, encoding="utf-8") as fh:
            kept_line = fh.readline()
        with open(p + ".new", "w", encoding="utf-8") as fh:
            fh.write(kept_line)
        os.replace(p + ".new", p)
        assert _ids(HA.read("Default")) == ["hi-000000000001"]
        assert whole_reads.count(p) == 2


class TestATornLine:
    def test_it_is_unreadable_and_once_mended_no_row_is_kept_twice(self, lab):  # noqa: F811
        assert HA.claim("Default", "hi-000000000001", job=JOB)
        assert HA.read("Default")["state"] == "ok"
        p = HA.path("Default")
        with open(p, encoding="utf-8") as fh:
            good = fh.readline().replace("hi-000000000001", "hi-000000000002")
        torn = "{" + "x" * (len(good) - 2) + "\n"          # as long as a real line
        with open(p, "a", encoding="utf-8") as fh:
            start = fh.tell()
            fh.write(good + torn)
        assert HA.read("Default")["state"] == "unreadable"
        assert HA.read("Default")["state"] == "unreadable"
        with open(p, "r+", encoding="utf-8") as fh:        # mended in place, the same size
            fh.seek(start + len(good))
            fh.write(good.replace("hi-000000000002", "hi-000000000003"))
        assert _ids(HA.read("Default")) == ["hi-000000000001", "hi-000000000002",
                                            "hi-000000000003"]
