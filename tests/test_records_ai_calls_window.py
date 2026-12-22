"""The AI calls record moved to the records database reads its window as the file does (C1980),
against a REAL PostgreSQL shaped as host step 6a makes it (tests/pg_instance.py; skipped with
its reason here, a failure in CI).

What is held: the rows History and the spend figures read (`calls.kept_all`, `calls.rows_since`)
are the same rows before and after the move; no request leaves the server (the keys are
dropped there, not after the fetch: the record's requests were about 568 MB on the host); a
later read fetches only the rows written since; and a table that changed under the kept rows
(copied again by a move back and a second move, or a row committed late with an earlier
`seq`) is read whole, never answered with a duplicate or a gap; and a window older or newer
than the kept one answers its own rows.

Each call is written through `calls.record`, the gateway's own writer, and the move through
`records_migrate.move`, the Settings card's operation.
"""

import contextlib
import datetime

import pytest

from tests.test_records_restarts import pg  # noqa: F401 (the module's real server)
from tests.test_records_restarts import db  # noqa: F401


def _call(n, **extra):
    from modules.ai import calls

    row = {"id": f"ai-{n:016x}", "feature": "explain", "verdict": "ok", "cost_usd": 0.01 * n,
           "model": "claude-haiku-5-5", "trigger": "person",
           "request": {"messages": [{"role": "user", "content": "x" * 2000 + str(n)}]}}
    row.update(extra)
    got = calls.record(row)
    assert got["recorded"], got
    return got


def _move():
    from modules import records_migrate as RM

    out = RM.move(RM.plan(store="ai_calls")["fingerprint"], "alex@example.com", "access",
                  store="ai_calls")
    assert out["ok"], out["steps"]


def _back():
    from modules import records_migrate as RM

    out = RM.move_back(RM.plan(store="ai_calls")["fingerprint"], "alex@example.com", "access",
                       store="ai_calls")
    assert out["ok"], out["steps"]


@pytest.fixture
def fetched(monkeypatch):
    """Every row the records database hands back to a read, as fetched, for the reads made
    after the fixture is asked: what crossed from the server to Mercury."""
    from modules import records_db

    real = records_db.pooled
    seen = []

    class Rows:
        def __init__(self, cur):
            self.cur = cur

        def fetchall(self):
            rows = self.cur.fetchall()
            seen.extend(rows)
            return rows

        def fetchone(self):
            return self.cur.fetchone()

    class Watching:
        def __init__(self, conn):
            self.conn = conn

        def execute(self, sql, params=None):
            return Rows(self.conn.execute(sql, params))

    @contextlib.contextmanager
    def watching():
        with real() as conn:
            yield Watching(conn)

    def start():
        seen.clear()
        monkeypatch.setattr(records_db, "pooled", watching)
        return seen
    return start


def _forget():
    """A fresh process's view: nothing kept between reads."""
    from modules import records_migrate as RM

    RM._pg_kept.clear()


def test_the_rows_read_are_the_same_before_and_after_the_move(db):  # noqa: F811
    from modules.ai import calls

    for n in range(1, 6):
        _call(n)
    calls.record_use("ai-0000000000000001", "shown", actor="alex@example.com")
    on_file = calls.kept_all()
    assert on_file["state"] == "ok" and len(on_file["rows"]) == 6
    assert not any("request" in r for r in on_file["rows"])
    _move()
    _forget()
    moved = calls.kept_all()
    assert moved["state"] == "ok" and moved["rows"] == on_file["rows"]
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
    assert calls.rows_since(since)["rows"] == [r for r in on_file["rows"] if "use_of" not in r]


def test_no_request_leaves_the_server(db, fetched):  # noqa: F811
    from modules.ai import calls

    for n in range(1, 4):
        _call(n)
    _move()
    _forget()
    seen = fetched()
    got = calls.kept_all()
    assert len(got["rows"]) == 3
    bodies = [v for row in seen for v in row if isinstance(v, dict)]
    assert len(bodies) == 3, seen
    assert not any("request" in b for b in bodies), "a request was fetched and dropped after"


def test_a_later_read_fetches_only_what_was_written_since(db, fetched):  # noqa: F811
    from modules.ai import calls

    for n in range(1, 4):
        _call(n)
    _move()
    _forget()
    assert len(calls.kept_all()["rows"]) == 3
    _call(4), _call(5)
    seen = fetched()
    got = calls.kept_all()
    assert [r["id"] for r in got["rows"]] == [f"ai-{n:016x}" for n in range(1, 6)]
    bodies = [v for row in seen for v in row if isinstance(v, dict)]
    assert [b["id"] for b in bodies] == ["ai-0000000000000004", "ai-0000000000000005"]
    seen.clear()
    assert calls.kept_all()["rows"] == got["rows"]
    assert not [v for row in seen for v in row if isinstance(v, dict)], "nothing new, none fetched"


def test_a_table_copied_again_is_read_whole_never_doubled(db):  # noqa: F811
    from modules.ai import calls

    for n in range(1, 4):
        _call(n)
    _move()
    _forget()
    assert len(calls.kept_all()["rows"]) == 3
    _back()
    _call(4)
    _move()
    got = calls.kept_all()
    assert [r["id"] for r in got["rows"]] == [f"ai-{n:016x}" for n in range(1, 5)]
    _forget()
    assert calls.kept_all()["rows"] == got["rows"]


def test_a_row_committed_late_with_an_earlier_seq_is_read(db, pg):  # noqa: F811
    import json

    from modules import records_migrate as RM
    from modules.ai import calls

    for n in range(1, 4):
        _call(n)
    _move()
    _forget()
    assert len(calls.kept_all()["rows"]) == 3
    st = RM.store_of("ai_calls")
    late = {"id": "ai-00000000000000ff", "at": "2026-12-21T23:00:00Z", "feature": "explain",
            "verdict": "ok", "cost_usd": 0.5}
    with pg.connect() as c:
        (first,) = c.execute(f"select min(seq) from {st.qualified}").fetchone()
        c.execute(f"insert into {st.qualified} (seq, network, kind, id, at, body, line_sha256)"
                  " values (%s, '', 'row', %s, %s, %s::jsonb, %s)",
                  (first - 1, late["id"], late["at"], json.dumps(late),
                   RM.sha(json.dumps(late))))
    ids = [r["id"] for r in calls.kept_all()["rows"]]
    assert "ai-00000000000000ff" in ids and len(ids) == 4


def test_a_row_copied_after_the_kept_read_is_placed_where_the_table_orders_it(db):  # noqa: F811
    # A move's second copy (lines written to the file between its copy and its switch) lands
    # after rows already written to the table, yet the table orders copied lines first.
    import json

    from modules import records_db
    from modules import records_migrate as RM
    from modules.ai import calls

    for n in range(1, 4):
        _call(n)
    _move()
    _call(4)
    _forget()
    assert len(calls.kept_all()["rows"]) == 4
    st = RM.store_of("ai_calls")
    copied = {"id": "ai-00000000000000cc", "at": "2026-12-21T23:00:00Z", "feature": "explain",
              "verdict": "ok", "cost_usd": 0.5}
    with records_db.pooled() as c:
        RM._insert(c, st, "", json.dumps(copied), source_line=99)
    ids = [r["id"] for r in calls.kept_all()["rows"]]
    assert ids == [f"ai-{n:016x}" for n in range(1, 4)] + ["ai-00000000000000cc",
                                                           "ai-0000000000000004"]


def test_a_table_made_again_with_the_same_seqs_is_read_whole(db):  # noqa: F811
    import json

    from modules import records_db
    from modules import records_migrate as RM
    from modules.ai import calls

    for n in range(1, 4):
        _call(n)
    _move()
    _forget()
    assert len(calls.kept_all()["rows"]) == 3
    st = RM.store_of("ai_calls")
    with records_db.pooled() as c:
        c.execute(f"drop table {st.qualified}")
        RM.ensure_schema(c, "ai_calls")
        for n in range(7, 10):
            row = {"id": f"ai-{n:016x}", "at": "2026-12-21T23:00:00Z", "feature": "explain",
                   "verdict": "ok", "cost_usd": 0.1}
            RM._insert(c, st, "", json.dumps(row), source_line=n)
    ids = [r["id"] for r in calls.kept_all()["rows"]]
    assert ids == [f"ai-{n:016x}" for n in range(7, 10)]


def test_an_older_window_after_a_newer_one_is_read_whole(db):  # noqa: F811
    from modules.ai import calls

    _call(1, at="2026-12-01T10:00:00Z")
    _call(2, at="2026-12-20T10:00:00Z")
    _move()
    _forget()
    recent = calls.rows_since(datetime.datetime(2026, 12, 19, tzinfo=datetime.timezone.utc))
    assert [r["id"] for r in recent["rows"]] == ["ai-0000000000000002"]
    every = calls.kept_all()
    assert [r["id"] for r in every["rows"]] == ["ai-0000000000000001", "ai-0000000000000002"]


def test_a_newer_window_after_an_older_one_leaves_out_the_older_rows(db):  # noqa: F811
    from modules.ai import calls

    _call(1, at="2026-12-01T10:00:00Z")
    _call(2, at="2026-12-20T10:00:00Z")
    _move()
    _forget()
    every = calls.kept_all()
    assert [r["id"] for r in every["rows"]] == ["ai-0000000000000001", "ai-0000000000000002"]
    recent = calls.rows_since(datetime.datetime(2026, 12, 19, tzinfo=datetime.timezone.utc))
    assert [r["id"] for r in recent["rows"]] == ["ai-0000000000000002"]


def test_a_row_committed_between_count_and_fetch_is_read_once(db, pg, monkeypatch):  # noqa: F811
    # Another writer's row committed after the read counted the table and before it fetched:
    # the read keeps only the rows it counted, so the next read fetches that row once.
    import json

    from modules import records_db
    from modules import records_migrate as RM
    from modules.ai import calls

    for n in range(1, 4):
        _call(n)
    _move()
    _forget()
    st = RM.store_of("ai_calls")
    late = {"id": "ai-00000000000000dd", "at": "2026-12-21T23:00:00Z", "feature": "explain",
            "verdict": "ok", "cost_usd": 0.5}
    real = records_db.pooled
    written = []

    class Between:
        def __init__(self, conn):
            self.conn = conn

        def execute(self, sql, params=None):
            out = self.conn.execute(sql, params)
            if "coalesce(max(seq), 0)" in sql and not written:
                with pg.connect() as other:
                    other.execute(f"insert into {st.qualified} (network, kind, id, at, body,"
                                  " line_sha256) values ('', 'row', %s, %s, %s::jsonb, %s)",
                                  (late["id"], late["at"], json.dumps(late),
                                   RM.sha(json.dumps(late))))
                written.append(late["id"])
            return out

    @contextlib.contextmanager
    def between():
        with real() as conn:
            yield Between(conn)

    monkeypatch.setattr(records_db, "pooled", between)
    first = [r["id"] for r in calls.kept_all()["rows"]]
    assert written and first == [f"ai-{n:016x}" for n in range(1, 4)], (written, first)
    ids = [r["id"] for r in calls.kept_all()["rows"]]
    assert ids == [f"ai-{n:016x}" for n in range(1, 4)] + ["ai-00000000000000dd"], ids
