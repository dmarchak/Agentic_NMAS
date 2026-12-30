"""C1192 (the operator, 2026-10-18): Needs attention's RECORD, each row's life from its first
sighting to how it cleared, built when each reader finishes, safe across workers. Since C3182
(2026-11-12) a sighting is the page Needs attention's background store assembled after the
reader's finish (`attention_store._sight`), never a computation of every source of its own.

- the appear-and-clear case: a row that appears at one reader's finish and is gone at the
  next, with no read of the page between, is recorded: first seen, last seen, cleared, how;
- a reader the page does not draw takes no sighting; a process that starts no store worker
  sights nothing;
- how a row cleared: resolved (its source read, the row gone), acknowledged (who and why), or
  by time (its due time passed); a row whose source could not be read stays open;
- a row that comes back starts a new life; a row folded into another is still present;
- what a row says is masked at rest; cleared lives are kept 30 days, at most KEPT_MAX;
- two processes sighting at once lose no sighting (an exclusive lock, an atomic replace);
  in one process a burst of finishes is one pass and one sighting, never a queue.
"""

import json
import os
import subprocess
import sys
import textwrap
import time

import pytest

from modules import attention as A
from modules import attention_record as AR
from modules import attention_store as S
from modules import invalidation as I
from modules import reader_job as RJ

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T0 = 1_800_000_000.0


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    yield tmp_path


@pytest.fixture
def store(data, monkeypatch):
    """Needs attention's background store in the worker's process (`attention_store.start`
    has run): its clock, its network (Lab, the installation's), and the real announcement
    path from a reader's finish to its marks. Returns the clock."""
    clock = {"now": T0}
    monkeypatch.setattr(S, "COMPUTE_ON_READ", False)
    monkeypatch.setattr(S, "_clock", lambda: clock["now"])
    monkeypatch.setattr(S, "_network", lambda: "Lab")
    monkeypatch.setattr(S, "_current", lambda: "Lab")
    monkeypatch.setattr(S, "_head", lambda name: "h1")
    monkeypatch.setattr(S, "_exists", lambda name: name == "Lab")
    monkeypatch.setattr(S, "_room_emit", lambda event, msg, room: None)
    monkeypatch.setattr(S, "_started", [True])
    monkeypatch.setattr(I, "_emitter", lambda event, msg: None)
    monkeypatch.setattr(RJ, "store_path", lambda name: str(data / f"{name}.json"))
    S.clear()
    yield clock
    S.clear()


def _finish(reader, clock):
    """A reader's finish through the real path (its store and its announcement), then the
    store's worker once its marks are due (the idle collection window, nothing viewed)."""
    RJ.run_once(reader, announce=RJ.announce_via_page, clock=lambda: clock["now"])
    clock["now"] += S.IDLE_DEBOUNCE_S
    S.step()


def _row(rid="remote:Lab", source="remote", what="1 commit(s) on Lab not pushed to origin",
         level="warning", clears_at=None, attached=()):
    return {"id": rid, "source": source, "kind": "publication", "what": what,
            "level": level, "devices": [], "clears_at": clears_at,
            "attached": list(attached)}


def _result(rows=(), unread=(), acknowledged=(), sources=("remote",)):
    return {"rows": list(rows), "acknowledged": list(acknowledged),
            "sources": [{"source": s, "state": "error" if s in unread else "read"}
                        for s in set(sources) | set(unread)]}


def _stored(data):
    with open(data / AR.FILE, encoding="utf-8") as fh:
        return json.load(fh)


def _counted(data):
    """The record with every sighting counted: a sighting that changes no life is held in the
    sighting process until `FLUSH_S` passes (C4647), so a count is read after `flush`."""
    AR.flush()
    return _stored(data)


# ---------------------------------------------------------------- the appear-and-clear case

class TestARowSeenOnlyBetweenTwoPageReadsIsRecorded:
    """Through the real path: a reader the page draws finishes (`reader_job.run_once`), its
    announcement marks the sources it feeds, the background store computes them and assembles
    the page, and that page's rows are sighted (C3182). No read of the page."""

    @pytest.fixture
    def world(self, store, monkeypatch):
        state = {"pushed": False}

        def remote_source():
            rows = [] if state["pushed"] else [A.row(
                source="remote", kind="publication", key="Lab", level="warning",
                what="1 commit(s) on Lab not pushed to origin",
                cause="Lab: 1 commit not pushed",
                action={"label": "Push it from History's Remote set-up"})]
            return A.source_result("remote", "Publication to the remote", read_at=time.time(),
                                   took_ms=0, rows=rows, checked="Lab's remote")

        monkeypatch.setattr(A, "SOURCES", (remote_source,))
        reader = RJ.Reader(name="test-remote-publication", what="a test's remote reader",
                           endpoints=("git ls-remote",), interval_seconds=120,
                           interval_basis="a test", read=lambda: {"pushed": state["pushed"]},
                           invalidates=("remote",))
        return state, reader

    def test_a_row_that_appears_and_clears_between_two_reads_is_recorded(self, world, data,
                                                                          store):
        state, reader = world
        state["pushed"] = True
        S.step()                                            # the first value: no row
        assert _stored(data)["open"] == {}
        state["pushed"] = False
        _finish(reader, store)
        doc = _stored(data)
        assert list(doc["open"]) == ["remote:Lab"], "floor: the first finish sighted the row"
        state["pushed"] = True
        _finish(reader, store)
        doc = _stored(data)
        assert doc["open"] == {}
        (life,) = doc["cleared"]
        assert life["id"] == "remote:Lab" and life["how"] == "resolved"
        assert life["what"] == "1 commit(s) on Lab not pushed to origin"
        assert life["first_seen"] and life["last_seen"] and life["cleared_at"]
        assert life["first_seen"] <= life["last_seen"] <= life["cleared_at"]
        assert life["seen"] == 1 and doc["observed"]["count"] == 3

    def test_a_reader_the_page_does_not_draw_takes_no_sighting(self, world, data, store):
        state, reader = world
        import dataclasses
        state["pushed"] = True                  # no row: the source is not read fast
        S.step()                                            # the first value, sighted
        assert _stored(data)["observed"]["count"] == 1
        _finish(dataclasses.replace(reader, name="test-logs", invalidates=("logs",)), store)
        assert _stored(data)["observed"]["count"] == 1

    def test_a_reader_that_announces_only_on_change_is_sighted_only_on_change(self, world,
                                                                               data, store):
        """The 5 s reachability probe's shape: `announce_if` says whether the page's value
        moved, and an unchanged finish takes no sighting."""
        import dataclasses
        state, reader = world
        fast = dataclasses.replace(reader, announce_if=lambda before, now: before != now,
                                   announce_at_least_every=300)
        state["pushed"] = True                  # no row: the source is not read fast
        S.step()                                            # the first value, sighted
        _finish(fast, store)                                # first value: moved
        assert _counted(data)["observed"]["count"] == 2
        _finish(fast, store)                                # the same value: no sighting
        assert _counted(data)["observed"]["count"] == 2
        state["pushed"] = False
        _finish(fast, store)                                # moved: sighted, and it opened
        doc = _counted(data)
        assert doc["observed"]["count"] == 3 and list(doc["open"]) == ["remote:Lab"]

    def test_nothing_is_sighted_unless_installed(self, world, data, store, monkeypatch):
        """Installed means the store's worker started in this process (`attention_store.
        start`): a process that started none sights nothing."""
        _state, reader = world
        monkeypatch.setattr(S, "_started", [False])
        S.step()
        _finish(reader, store)
        assert not (data / AR.FILE).exists()

    def test_which_readers_the_page_draws_is_attention_keys(self):
        """A reader the page draws is one whose keys meet `attention.ATTENTION_KEYS`: its
        finish marks a source in the store, and a reader of other keys marks none."""
        drawn = [r for r in RJ.readers() if set(r.invalidates) & set(A.ATTENTION_KEYS)]
        assert len(drawn) >= 10, "floor: most readers feed Needs attention"
        assert all(S._touched(r.invalidates) - {S._UNDECLARED} for r in drawn)
        assert S._touched(("logs",)) == set()


class TestTheReadersInstallIt:
    def test_start_installs_the_sighting(self, monkeypatch, store, data):
        """The store's start installs it (C3182); the readers' start installs no step of the
        record's, so no reader's finish computes the page again."""
        def remote_source():
            return A.source_result("remote", "Publication to the remote", read_at=time.time(),
                                   took_ms=0, checked="Lab's remote")

        monkeypatch.setattr(A, "SOURCES", (remote_source,))
        monkeypatch.setattr(RJ, "readers", lambda: [])
        monkeypatch.setattr(RJ, "_AFTER_ANY_STORE", [])
        monkeypatch.setattr(S, "_started", [False])
        RJ.start()
        assert not [s for s in RJ._AFTER_ANY_STORE if s.__module__ == AR.__name__]
        S.step()
        assert not (data / AR.FILE).exists(), "no worker started: nothing sighted"
        S.start(spawn=lambda target: None)
        store["now"] += S.SLOW_S
        S.step()
        assert _stored(data)["observed"]["count"] == 1


# ---------------------------------------------------------------- how a row cleared

class TestHowARowCleared:
    def test_resolved_when_its_source_was_read_and_it_is_gone(self, data):
        AR.observe(_result([_row()]), now=T0)
        AR.observe(_result([]), now=T0 + 60)
        (life,) = _stored(data)["cleared"]
        assert life["how"] == "resolved"
        assert (life["first_seen"], life["cleared_at"]) == (AR._iso(T0), AR._iso(T0 + 60))

    def test_acknowledged_names_who_and_why(self, data):
        AR.observe(_result([_row()]), now=T0)
        AR.observe(_result([], acknowledged=[{"id": "remote:Lab", "by": "a@example.invalid",
                                              "why": "a planned push freeze"}]), now=T0 + 60)
        (life,) = _stored(data)["cleared"]
        assert (life["how"], life["by"], life["why"]) == (
            "acknowledged", "a@example.invalid", "a planned push freeze")

    def test_by_time_when_its_due_time_passed(self, data):
        AR.observe(_result([_row(clears_at=AR._iso(T0 + 30))]), now=T0)
        AR.observe(_result([]), now=T0 + 60)
        assert _stored(data)["cleared"][0]["how"] == "time"

    def test_gone_before_its_due_time_is_resolved(self, data):
        AR.observe(_result([_row(clears_at=AR._iso(T0 + 600))]), now=T0)
        AR.observe(_result([]), now=T0 + 60)
        assert _stored(data)["cleared"][0]["how"] == "resolved"

    def test_a_row_whose_source_was_not_read_stays_open(self, data):
        AR.observe(_result([_row()]), now=T0)
        AR.observe(_result([], unread=("remote",)), now=T0 + 60)
        doc = _stored(data)
        assert list(doc["open"]) == ["remote:Lab"] and doc["cleared"] == []
        assert doc["open"]["remote:Lab"]["last_seen"] == AR._iso(T0)

    def test_a_row_that_comes_back_starts_a_new_life(self, data):
        for i, rows in enumerate(([_row()], [], [_row()], [])):
            AR.observe(_result(rows), now=T0 + 60 * i)
        lives = _stored(data)["cleared"]
        assert [l["first_seen"] for l in lives] == [AR._iso(T0), AR._iso(T0 + 120)]

    def test_a_row_folded_into_another_is_still_present(self, data):
        child = {"id": "job_health:nmas-updater", "kind": "job", "source": "job_health",
                 "what": "the updater differs", "since": "", "devices": []}
        AR.observe(_result([_row(attached=[child])], sources=("remote", "job_health")),
                   now=T0)
        assert set(_stored(data)["open"]) == {"remote:Lab", "job_health:nmas-updater"}
        AR.observe(_result([_row()], sources=("remote", "job_health")), now=T0 + 60)
        (life,) = _stored(data)["cleared"]
        assert life["id"] == "job_health:nmas-updater" and life["how"] == "resolved"

    def test_attach_keeps_the_folded_rows_id(self):
        target = {"id": "host_steps:updater", "attached": [], "action": {"label": "x"}}
        other = {"id": "j:2", "kind": "job", "source": "job_health", "what": "w", "since": "",
                 "devices": [], "attach_to": target["id"], "action": {"label": "x"}}
        kept = A._attach([target, other])
        assert kept == [target] and target["attached"][0]["id"] == "j:2"


# ---------------------------------------------------------------- what is kept

class TestWhatIsKept:
    def test_what_a_row_says_is_masked_at_rest(self, data):
        said = "snmp-server community Str0ngC0mmunityValue RO is on r1"
        AR.observe(_result([_row(what=said)]), now=T0)
        text = (data / AR.FILE).read_text(encoding="utf-8")
        assert "Str0ngC0mmunityValue" not in text and "snmp-server community" in text

    def test_cleared_lives_older_than_kept_days_are_dropped_and_counted(self, data):
        AR.observe(_result([_row()]), now=T0)
        AR.observe(_result([]), now=T0 + 60)
        AR.observe(_result([]), now=T0 + 60 + AR.KEPT_DAYS * 86400 + 1)
        doc = _stored(data)
        assert doc["cleared"] == [] and doc["dropped"] == 1

    def test_at_most_kept_max_the_oldest_dropped(self, data, monkeypatch):
        monkeypatch.setattr(AR, "KEPT_MAX", 3)
        for i in range(5):
            AR.observe(_result([_row(rid=f"remote:L{i}")]), now=T0 + 10 * i)
            AR.observe(_result([]), now=T0 + 10 * i + 5)
        doc = _stored(data)
        assert [l["id"] for l in doc["cleared"]] == ["remote:L2", "remote:L3", "remote:L4"]
        assert doc["dropped"] == 2

    def test_an_unreadable_record_is_preserved_and_never_overwritten(self, data):
        (data / AR.FILE).write_text("{not json", encoding="utf-8")
        got = AR.observe(_result([_row()]), now=T0)
        assert got["ok"] is False and "could not be read" in got["error"]
        assert (data / AR.FILE).read_text(encoding="utf-8") == "{not json"
        assert any(p.name.startswith(AR.FILE + ".corrupt-") for p in data.iterdir())

    def test_c4647_only_a_life_that_moves_is_written_at_once(self, data):
        """C4647: the record was replaced whole at every sighting to move its open rows'
        last-seen times (over half the host's 13 GB a day at rest). A sighting that opens,
        clears or changes a life is written at once; one that only moves last-seen times and
        counts is held and written when the last write is `FLUSH_S` old, the counts kept."""
        assert AR.observe(_result([_row()]), now=T0)["written"] is True, "a life opened"
        quiet = AR.observe(_result([_row()]), now=T0 + 60)
        assert quiet["ok"] and quiet["written"] is False
        life = _stored(data)["open"]["remote:Lab"]
        assert (life["last_seen"], life["seen"]) == (AR._iso(T0), 1), "held, not written"
        assert AR.observe(_result([_row()]), now=T0 + AR.FLUSH_S)["written"] is True
        life = _stored(data)["open"]["remote:Lab"]
        assert (life["last_seen"], life["seen"]) == (AR._iso(T0 + AR.FLUSH_S), 3), \
            "the held sighting's count kept"
        said = AR.observe(_result([_row(what="2 commit(s) on Lab not pushed to origin")]),
                          now=T0 + AR.FLUSH_S + 10)
        assert said["written"] is True, "what a row says is written at once"
        # A file another process replaced is read again, never overwritten from the copy.
        doc = _stored(data)
        doc["open"]["remote:Other"] = dict(doc["open"]["remote:Lab"], id="remote:Other")
        (data / AR.FILE).write_text(AR.encode(doc), encoding="utf-8")
        AR.observe(_result([_row()]), now=T0 + AR.FLUSH_S + 20)
        assert "remote:Other" not in _stored(data)["open"], "read again, then cleared"
        assert [c["id"] for c in _stored(data)["cleared"]] == ["remote:Other"]

    def test_read_says_absent_read_or_unreadable(self, data):
        assert AR.read()["state"] == "absent"
        AR.observe(_result([_row()]), now=T0)
        assert AR.read()["state"] == "read"
        (data / AR.FILE).write_text("{", encoding="utf-8")
        assert AR.read()["state"] == "unreadable"


# ---------------------------------------------------------------- across workers

SIGHTER = textwrap.dedent("""
    import sys
    sys.path.insert(0, sys.argv[1])
    from modules import attention_record as AR
    me, other, n = sys.argv[2], sys.argv[3], int(sys.argv[4])
    result = {"rows": [{"id": me + ":row", "source": me, "kind": "k", "what": me,
                        "level": "warning", "devices": [], "attached": []}],
              "acknowledged": [],
              "sources": [{"source": me, "state": "read"},
                          {"source": other, "state": "error"}]}
    for _ in range(n):
        assert AR.observe(result)["ok"]
""")


class TestTwoProcessesAtOnce:
    def test_no_sighting_is_lost(self, data):
        n = 25
        env = dict(os.environ, NMAS_DATA_DIR=str(data), PYTHONDONTWRITEBYTECODE="1")
        procs = [subprocess.Popen([sys.executable, "-c", SIGHTER, ROOT, me, other, str(n)],
                                  env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                 for me, other in (("sa", "sb"), ("sb", "sa"))]
        for p in procs:
            _out, err = p.communicate(timeout=120)
            assert p.returncode == 0, err.decode()[-800:]
        doc = _stored(data)
        assert doc["observed"]["count"] == 2 * n
        assert {k: v["seen"] for k, v in doc["open"].items()} == {"sa:row": n, "sb:row": n}


class TestSightingsCoalesceInOneProcess:
    @pytest.fixture
    def reader(self, store, monkeypatch):
        def remote_source():
            return A.source_result("remote", "Publication to the remote", read_at=time.time(),
                                   took_ms=0, checked="Lab's remote")

        monkeypatch.setattr(A, "SOURCES", (remote_source,))
        return RJ.Reader(name="test-remote-publication", what="a test's remote reader",
                         endpoints=("git ls-remote",), interval_seconds=120,
                         interval_basis="a test", read=lambda: {"at": time.time()},
                         invalidates=("remote",))

    def test_a_finish_during_a_sighting_asks_for_one_more_never_a_queue(self, reader, store,
                                                                        monkeypatch):
        """Five finishes within one collection window: one pass, one sighting (C3182)."""
        runs = []
        observe = AR.observe
        monkeypatch.setattr(AR, "observe", lambda *a, **kw: runs.append(1) or observe(*a, **kw))
        S.step()                                            # the first value
        assert len(runs) == 1
        for _ in range(5):
            RJ.run_once(reader, announce=RJ.announce_via_page, clock=lambda: store["now"])
            store["now"] += 1
        store["now"] += S.IDLE_DEBOUNCE_S
        S.step()
        assert len(runs) == 2, runs

    def test_a_failing_sighting_is_logged_and_never_raises(self, reader, store, monkeypatch,
                                                           caplog):
        def boom(result=None, now=None):
            raise RuntimeError("the record could not be written")

        monkeypatch.setattr(AR, "observe", boom)
        S.step()
        assert S.read("Lab")["store"]["state"] == "read", "the page is still held"
        assert any("the record could not be written" in r.getMessage()
                   for r in caplog.records)


class TestASightingTimesEachRecordOnce:
    """C4641: `_epoch` keeps each text's answer, the answer `strptime` gives, so a sighting
    does not time every kept cleared row again."""

    TEXTS = ("2026-11-11T18:05:12Z", "2026-11-11T18:05:12.5Z", "2026-11-11", "", None,
             "not a time", "2026-13-40T99:99:99Z", 1700000000.0)

    @staticmethod
    def _whole(iso):
        import calendar
        try:
            return calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ"))
        except (TypeError, ValueError):
            return None

    def test_each_answer_is_strptime_s_and_a_second_ask_parses_nothing(self, monkeypatch):
        AR._EPOCHS.clear()
        assert [AR._epoch(t) for t in self.TEXTS] == [self._whole(t) for t in self.TEXTS]
        real, parsed = time.strptime, []
        monkeypatch.setattr(time, "strptime", lambda *a: parsed.append(1) or real(*a))
        again = [AR._epoch(t) for t in self.TEXTS]
        n = len(parsed)
        assert again == [self._whole(t) for t in self.TEXTS]
        texts = sum(type(t) is str for t in self.TEXTS)
        assert n == len(self.TEXTS) - texts, "a kept text was parsed again"

    def test_what_is_kept_is_cleared_whole_past_its_bound(self):
        AR._EPOCHS.clear()
        AR._EPOCHS.update({f"filler {i}": None for i in range(AR._EPOCHS_KEPT)})
        try:
            assert AR._epoch("2026-11-11T18:05:04Z") == self._whole("2026-11-11T18:05:04Z")
            assert len(AR._EPOCHS) == 1
        finally:
            AR._EPOCHS.clear()


class TestTheRecordIsWrittenCompact:
    """C4646: every sighting (about every 7.5 s at rest on the NMAS host) wrote the record with
    `indent=1`, which CPython encodes in pure Python: 29 ms and 669,532 bytes on the host's
    record, against 8.2 ms and 548,187 bytes compact by the C encoder."""

    def test_a_sighting_never_takes_the_pure_python_encoder(self, data, monkeypatch):
        import json.encoder as E

        def slow(*a, **k):
            raise AssertionError("the record was encoded in pure Python")
        monkeypatch.setattr(E, "_make_iterencode", slow)
        AR.observe(_result([_row()]), now=T0)
        AR.observe(_result([]), now=T0 + 60)
        assert _stored(data)["cleared"][0]["how"] == "resolved"

    def test_what_is_written_is_one_compact_line_read_back_whole(self, data):
        AR.observe(_result([_row()]), now=T0)
        with open(data / AR.FILE, encoding="utf-8") as fh:
            text = fh.read()
        assert "\n" not in text
        doc = json.loads(text)
        assert text == AR.encode(doc)
        assert list(doc["open"]) == ["remote:Lab"]

    def test_a_record_written_indented_before_is_read_and_carried_on(self, data):
        AR.observe(_result([_row()]), now=T0)
        indented = json.dumps(_stored(data), indent=1, sort_keys=True)
        with open(data / AR.FILE, "w", encoding="utf-8") as fh:
            fh.write(indented)
        AR.observe(_result([]), now=T0 + 60)
        (life,) = _stored(data)["cleared"]
        assert (life["first_seen"], life["cleared_at"]) == (AR._iso(T0), AR._iso(T0 + 60))


# ---------------------------------------------------------------- what was open at a moment

class TestWhatWasOpenAtAMoment:
    """C2703 (the operator, 2026-11-07): during a trial the page counted 14 rows, then 13, and
    which rows made the 14 could not be answered afterwards. The record keeps each life's
    level changes, and `at` answers which rows were open at a moment and at what level."""

    def test_c2703_the_rows_open_at_a_moment_with_their_level_then(self, data):
        AR.observe(_result([_row(rid="remote:A"), _row(rid="remote:B")]), now=T0)
        AR.observe(_result([_row(rid="remote:A", level="danger"), _row(rid="remote:B")]),
                   now=T0 + 60)
        AR.observe(_result([_row(rid="remote:A", level="danger")]), now=T0 + 120)
        AR.observe(_result([_row(rid="remote:A")]), now=T0 + 180)
        doc = _counted(data)
        assert doc["open"]["remote:A"]["levels"] == [
            {"at": AR._iso(T0 + 60), "from": "warning", "to": "danger"},
            {"at": AR._iso(T0 + 180), "from": "danger", "to": "warning"}]

        def said(when):
            return [(r["id"], r["level"], r["level_kept"]) for r in AR.at(doc, when)]
        assert said(T0 - 1) == []
        assert said(T0 + 30) == [("remote:A", "warning", True), ("remote:B", "warning", True)]
        assert said(T0 + 90) == [("remote:A", "danger", True), ("remote:B", "warning", True)]
        assert said(T0 + 150) == [("remote:A", "danger", True)], "B cleared at T0+120"
        assert [r[0] for r in said(T0 + 119)] == ["remote:A", "remote:B"]
        assert [r[0] for r in said(T0 + 120)] == ["remote:A"], \
            "a row gone at the sighting asked is not open at it (its first sighting is)"
        assert said(T0 + 200) == [("remote:A", "warning", True)]
        (b,) = doc["cleared"]
        assert [r["cleared_at"] for r in AR.at(doc, T0 + 90) if r["id"] == "remote:B"] == [
            b["cleared_at"]]

    def test_c2703_a_life_kept_before_its_changes_were_says_its_level_is_not_known(self, data):
        AR.observe(_result([_row()]), now=T0)
        doc = _stored(data)
        life = doc["open"]["remote:Lab"]
        del life["levels"], life["levels_since"]                # as a record written before
        with open(data / AR.FILE, "w", encoding="utf-8") as fh:
            fh.write(AR.encode(doc))
        AR.observe(_result([_row(level="danger")]), now=T0 + 60)
        doc = _stored(data)
        assert doc["open"]["remote:Lab"]["levels_since"] == AR._iso(T0 + 60)
        assert [(r["level"], r["level_kept"]) for r in AR.at(doc, T0 + 30)] == [
            ("warning", False)]
        assert [(r["level"], r["level_kept"]) for r in AR.at(doc, T0 + 90)] == [
            ("danger", True)]

    def test_c2703_a_flapping_row_keeps_its_newest_changes_and_counts_the_rest(
            self, data, monkeypatch):
        monkeypatch.setattr(AR, "LEVELS_KEPT", 2)
        for i, level in enumerate(("warning", "danger", "warning", "danger")):
            AR.observe(_result([_row(level=level)]), now=T0 + 60 * i)
        doc = _stored(data)
        life = doc["open"]["remote:Lab"]
        assert [c["to"] for c in life["levels"]] == ["warning", "danger"]
        assert life["levels_dropped"] == 1
        assert [(r["level"], r["level_kept"]) for r in AR.at(doc, T0 + 30)] == [
            ("danger", False)], "before the oldest change kept, the level is not known"
        assert [(r["level"], r["level_kept"]) for r in AR.at(doc, T0 + 150)] == [
            ("warning", True)]
