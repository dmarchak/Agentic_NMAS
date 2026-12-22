"""The line stores kept one file per network on the records database (K31 part 2b): each network's
settings changes, onboarding runs, inventory edits and SDN flow intent (PHASE8_PLAN 17.1 S5,
`flow_intent.record_installed` / `read`), in its list folder, against a REAL
PostgreSQL shaped as host step 6a makes it (tests/pg_instance.py; skipped with its reason here, a
failure in CI).

Each table holds every network's rows by network: the network is the list folder's name,
verbatim (never re-slugged, so a folder a registry names is matched as itself), and a network's
read returns its own rows only, before and after a move. Written and read through each owner:
`list_settings._record` / `changes`, `onboard.record_run` / `read_runs`, and the inventory edits
through the seam with `inventory_edit.history` reading them (its writer needs a real inventory).
"""

import os
import types

import pytest

from modules import config, inventory_edit, list_settings, records_db
from modules import records_migrate as RM
from modules.nsot import onboard
from tests.test_records_restarts import db, pg  # noqa: F401 (the server and the settings)
from tests.test_records_ai_calls_window import fetched  # noqa: F401 (rows the server sent)

#: Two networks; "branch-2" is a folder name `list_slug` would rewrite ("branch_2").
FOLDERS = {"Default": "default", "Branch 2": "branch-2"}


def _folder(network):
    return os.path.join(config.LISTS_DIR, FOLDERS[network])


@pytest.fixture
def nets(db, monkeypatch):
    for f in FOLDERS.values():
        os.makedirs(os.path.join(config.LISTS_DIR, f, "config_repo"), exist_ok=True)
    monkeypatch.setattr("modules.config.list_data_path",
                        lambda name: _folder(name) if name in FOLDERS else
                        os.path.join(config.LISTS_DIR, config.list_slug(name)))
    monkeypatch.setattr("modules.nsot.listref.resolve",
                        lambda name: types.SimpleNamespace(name=name, data_dir=_folder(name)))
    return db


def _settings(network, n):
    entry = list_settings._record(network, {"kind": "group_switch", "group": f"g{n}",
                                            "actor": "alex@example.com",
                                            "actor_verified": "access"})
    assert entry["recorded"], entry
    return entry


def _run(network, n):
    repo = os.path.join(_folder(network), "config_repo")
    got = onboard.record_run(repo, "verify", network, f"d{n}", "alex@example.com",
                             {"ok": True, "steps": [{"step": "read", "ok": True}]})
    assert got["ok"], got


def _edit(network, n):
    path = os.path.join(_folder(network), inventory_edit.AUDIT_FILE)
    RM.store_append(inventory_edit.AUDIT_STORE, path,
                    {"at": f"2026-10-1{n}T00:00:00Z", "list": network, "device": f"d{n}",
                     "field": "role", "before": "", "after": "switch",
                     "reason": "the device is an access switch in rack two",
                     "actor": "alex@example.com", "actor_verified": "access"},
                    network=FOLDERS[network])


def _intent(network, n):
    """An SDN flow Mercury installed (PHASE8_PLAN 17.1 S5), through its owner's recorder."""
    from modules.sdn import flow_intent
    from tests.test_sdn_ryu import DROP
    flow_intent.record_installed(network, connection="ctl-1",
                                 flow=dict(DROP, dpid=1, cookie=flow_intent.mercury_cookie(n)),
                                 actor="alex@example.com", response={"id": f"r{n}"})


def _intent_rows(network):
    from modules.sdn import flow_intent
    return flow_intent.read(network)["rows"]


def _steps(network, n):
    """A self-healing decision's step log row (board H, H6), through its owner's writer."""
    from modules.heal import steplog
    steplog.record_decision(network, {"id": f"hd-{n:012x}", "incident": f"hi-{n}",
                                      "device": f"d{n}", "outcome": "would_heal",
                                      "mode": "dry_run", "words": "would heal",
                                      "steps": [{"step": "claim", "result": "ok",
                                                 "words": "taken"}], "phase": "decide"})


def _steps_rows(network):
    from modules.heal import steplog
    return steplog.read(network)["rows"]


#: Each store: its writer and its owner's read for one network, newest first or oldest first
#: as the owner answers.
CASES = {
    "flow_intent": (_intent, lambda net: _intent_rows(net)),
    "heal_steps": (_steps, lambda net: _steps_rows(net)),
    "network_settings_record": (_settings, lambda net: list_settings.changes(net)["rows"]),
    "onboarding_runs": (_run, lambda net: onboard.read_runs(
        os.path.join(_folder(net), "config_repo"))["rows"]),
    "inventory_edits": (_edit, lambda net: inventory_edit.history(net)["rows"]),
}


def _move(store):
    return RM.move(RM.plan(store=store)["fingerprint"], "alex@example.com", "access", store=store)


def test_each_is_a_store_kept_per_network():
    for store in CASES:
        assert store in records_db.STORES and RM.store_of(store).per_network


@pytest.mark.parametrize("store", sorted(CASES))
class TestEachStore:
    def test_the_preview_counts_each_network_s_file(self, nets, store):
        write, _read = CASES[store]
        write("Default", 1), write("Branch 2", 2), write("Branch 2", 3)
        rows = {r["network"]: r["lines"] for r in RM.plan(store=store)["networks"]}
        assert rows == {"default": 1, "branch-2": 2}, rows

    def test_the_move_keeps_each_network_s_rows_apart(self, nets, store):
        write, read = CASES[store]
        write("Default", 1), write("Branch 2", 2)
        before = {n: read(n) for n in FOLDERS}
        out = _move(store)
        assert out["ok"], out["steps"]
        assert {n: read(n) for n in FOLDERS} == before
        write("Branch 2", 3)
        assert len(read("Branch 2")) == 2 and len(read("Default")) == 1
        assert RM.check(store=store)["ok"]

    def test_the_move_back_returns_each_line_to_its_own_folder(self, nets, store):
        write, read = CASES[store]
        write("Default", 1)
        assert _move(store)["ok"]
        write("Branch 2", 2)
        moved = {n: read(n) for n in FOLDERS}
        back = RM.move_back(RM.plan(store=store)["fingerprint"], "alex@example.com", "access",
                            store=store)
        assert back["ok"], back["steps"]
        assert {n: read(n) for n in FOLDERS} == moved
        assert os.path.exists(os.path.join(_folder("Branch 2"),
                                           os.path.basename(RM.store_of(store).path_for(
                                               "branch-2"))))

    def test_a_database_that_does_not_answer_is_unreadable_never_none(self, nets, store):
        _write, read = CASES[store]
        nets["values"][f"records_store_{store}"] = "postgres"
        nets["values"]["records_db_port"] = 1
        assert read("Default") == []
        path = RM.store_of(store).path_for("default")
        got = RM.store_rows(store, path, network="default")
        assert got["state"] == "unreadable" and "the records database" in got["error"]


class TestEachOwnerSaysAFailedRecord:
    @pytest.fixture
    def down(self, nets):
        for store in CASES:
            nets["values"][f"records_store_{store}"] = "postgres"
        nets["values"]["records_db_port"] = 1
        return nets

    def test_a_settings_switch_says_its_record_was_not_kept(self, down):
        entry = list_settings._record("Default", {"kind": "group_switch", "actor": "a",
                                                  "actor_verified": "access"})
        assert entry["recorded"] is False and "did not accept" in entry["record_error"]
        assert list_settings.changes("Default")["state"] == "unreadable"

    def test_an_onboarding_run_says_its_record_was_not_written(self, down):
        repo = os.path.join(_folder("Default"), "config_repo")
        got = onboard.record_run(repo, "verify", "Default", "d1", "a", {"ok": True})
        assert got["ok"] is False and got["error"]
        assert onboard.read_runs(repo)["state"] == "unreadable"

    def test_inventory_history_says_unreadable(self, down):
        assert inventory_edit.history("Default")["state"] == "unreadable"


class TestAMovedStoreReadWholeIsKeptBetweenReads:
    """C3047: on the records database `store_rows_kept` (the flow intent's read) keeps the
    table's rows between reads as it keeps a file's, so a read fetches only the rows written
    since, and every row is its answer, those with no time among them."""

    def test_a_later_read_fetches_only_the_rows_written_since(self, nets, fetched):
        write, read = CASES["flow_intent"]
        write("Default", 1), write("Default", 2)
        assert _move("flow_intent")["ok"]
        RM._pg_kept.clear()
        before = read("Default")
        assert len(before) == 2
        write("Default", 3)
        seen = fetched()
        rows = read("Default")
        assert rows[:2] == before and len(rows) == 3, rows
        bodies = [v for row in seen for v in row if isinstance(v, dict)]
        assert len(bodies) == 1, bodies

    def test_a_row_with_no_time_is_read(self, nets):
        import json

        write, _read = CASES["flow_intent"]
        write("Default", 1)
        assert _move("flow_intent")["ok"]
        RM._pg_kept.clear()
        st = RM.store_of("flow_intent")
        with records_db.pooled() as c:
            RM._insert(c, st, "default", json.dumps({"id": "no-time", "kind": "note"}))
        path = st.path_for("default")
        ids = [r.get("id") for r in RM.store_rows_kept("flow_intent", path,
                                                        network="default")["rows"]]
        assert "no-time" in ids and len(ids) == 2, ids

    def test_a_row_changed_by_its_reader_is_not_changed_for_the_next(self, nets):
        write, _read = CASES["flow_intent"]
        write("Default", 1)
        assert _move("flow_intent")["ok"]
        RM._pg_kept.clear()
        path = RM.store_of("flow_intent").path_for("default")
        first = RM.store_rows_kept("flow_intent", path, network="default")["rows"]
        kept = dict(first[0])
        first[0]["cookie"] = "changed by a reader"
        again = RM.store_rows_kept("flow_intent", path, network="default")["rows"]
        assert again == [kept], again

    def test_every_row_after_a_window_is_read_whole(self, nets):
        import datetime
        import json

        write, _read = CASES["flow_intent"]
        write("Default", 1)
        assert _move("flow_intent")["ok"]
        st = RM.store_of("flow_intent")
        with records_db.pooled() as c:
            for ident, at in (("old", "2026-12-01T10:00:00Z"), ("new", "2026-12-20T10:00:00Z")):
                RM._insert(c, st, "default", json.dumps({"id": ident, "at": at}))
        RM._pg_kept.clear()
        path = st.path_for("default")
        since = datetime.datetime(2026, 12, 19, tzinfo=datetime.timezone.utc)
        window = RM.store_rows_since("flow_intent", path, since, 0, network="default")["rows"]
        assert "old" not in [r.get("id") for r in window] and "new" in [r.get("id") for r in window]
        every = [r.get("id") for r in RM.store_rows_kept("flow_intent", path,
                                                          network="default")["rows"]]
        assert "old" in every and "new" in every and len(every) == 3, every
