"""The newest run records of a one-file-a-run store, read the one way (C1768).

Tier 2's runs, Show commands' runs and the console runs each read their newest N by count
only, three copies of one loop, so a History page's place behind more than `MAX_READ` newer
runs held none of them. `modules.run_records.newest` keeps the runs at or before a place before
it counts; each store's reader passes it through, and History's sources pass the page's place.
"""

import json
import os


def _rr():
    """The module under test, imported in each test's body (it is new with C1768)."""
    from modules import run_records
    return run_records


def _write(folder, runs):
    os.makedirs(folder, exist_ok=True)
    for i, r in enumerate(runs):
        name = (r.pop("_name", None) if isinstance(r, dict) else None) or f"bad-{i:03d}.json"
        with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
            fh.write(r if isinstance(r, str) else json.dumps(r))


def _runs(n, start=1000, step=10, **extra):
    """*n* runs, the newest last by name and by time."""
    return [dict({"_name": f"run-{i:05d}.json", "id": f"r{i}", "started_at": start + step * i},
                 **extra) for i in range(n)]


class TestNewest:
    def test_newest_first_counted_after_the_place(self, tmp_path):
        _write(tmp_path, _runs(6))
        got = _rr().newest(str(tmp_path), limit=3, until=1030)
        assert [r["id"] for r in got["runs"]] == ["r3", "r2", "r1"] and got["unreadable"] == []
        assert [r["id"] for r in _rr().newest(str(tmp_path), limit=2)["runs"]] == ["r5", "r4"]
        assert len(_rr().newest(str(tmp_path), limit=None)["runs"]) == 6

    def test_a_place_behind_more_runs_than_any_read_still_reaches(self, tmp_path):
        """The place reaches any depth: behind 4,000 newer runs, the runs at or before it."""
        _write(tmp_path, _runs(4100))
        got = _rr().newest(str(tmp_path), limit=50, until=1000 + 10 * 99)
        assert [r["id"] for r in got["runs"]] == [f"r{i}" for i in range(99, 49, -1)]

    def test_keep_filters_before_the_count(self, tmp_path):
        _write(tmp_path, _runs(6))
        got = _rr().newest(str(tmp_path), keep=lambda r: int(r["id"][1:]) % 2 == 0, limit=2)
        assert [r["id"] for r in got["runs"]] == ["r4", "r2"]

    def test_a_file_that_will_not_read_or_holds_no_record_is_named(self, tmp_path):
        _write(tmp_path, [{"_name": "a.json", "started_at": 5}, "{not json",
                          "[1, 2]", {"_name": "b.txt", "started_at": 6}])
        got = _rr().newest(str(tmp_path))
        assert [r["started_at"] for r in got["runs"]] == [5]
        assert len(got["unreadable"]) == 2 and "b.txt" not in got["unreadable"]

    def test_a_time_as_text_or_unreadable(self, tmp_path):
        _write(tmp_path, [{"_name": "1.json", "id": "text", "started_at": "2026-12-27T00:00:10Z"},
                          {"_name": "2.json", "id": "none"}])
        t = _rr().when("2026-12-27T00:00:10Z")
        assert _rr().when(12.5) == 12.5 and _rr().when(None) == 0.0 and _rr().when(True) == 0.0
        assert [r["id"] for r in _rr().newest(str(tmp_path), until=t - 1)["runs"]] == ["none"]
        assert [r["id"] for r in _rr().newest(str(tmp_path), until=t)["runs"]] == ["none", "text"]

    def test_a_missing_folder_is_no_runs_and_is_not_made(self, tmp_path):
        assert _rr().newest(str(tmp_path / "absent")) == {"runs": [], "unreadable": []}
        assert not (tmp_path / "absent").exists()


class TestEachStoreTakesThePlace:
    """Each one-file-a-run store's reader passes *until* through, with its own filter."""

    def test_tier_2_runs(self, tmp_path):
        from modules.nsot import privileged as P
        _write(tmp_path / P.DIRNAME, _runs(5, device="r3") + [
            {"_name": "run-99999.json", "id": "other", "started_at": 1001, "device": "r4"}])
        got = P.runs("Lab", device="r3", limit=2, data_dir=str(tmp_path), until=1020)
        assert [r["id"] for r in got["runs"]] == ["r2", "r1"]

    def test_show_commands_runs(self, tmp_path):
        from modules.nsot import reads
        _write(tmp_path / "reads", _runs(5, devices=["r3"]) + [
            {"_name": "run-99999.json", "id": "part", "started_at": 1001, "devices": ["r3"],
             "part_of": {"run": "x"}}])
        got = reads.runs("Lab", device="r3", limit=3, data_dir=str(tmp_path), part=False,
                         until=1020)
        assert [r["id"] for r in got["runs"]] == ["r2", "r1", "r0"]

    def test_console_runs(self, tmp_path, monkeypatch):
        from modules.nsot import console_ztp as Z
        _write(tmp_path / "console", _runs(5, device_id="d1"))
        monkeypatch.setattr(Z, "_folder", lambda name, create=False: str(tmp_path / "console"))
        got = Z.runs("Lab", device_id="d1", limit=2, until=1030)
        assert [r["id"] for r in got["runs"]] == ["r3", "r2"]


def test_historys_three_sources_pass_the_page_s_place(monkeypatch):
    """History's Tier 2, Show commands and console sources ask their store for the page's place,
    and none of the three is listed as read by count only."""
    from modules import history_sources as HS
    from modules.nsot import console_ztp as Z
    from modules.nsot import privileged as P
    from modules.nsot import reads

    seen = {}

    def spy(name):
        def f(*a, **k):
            seen[name] = k.get("until")
            return {"runs": [], "unreadable": []}
        return f

    monkeypatch.setattr(P, "runs", spy("privileged"))
    monkeypatch.setattr(reads, "runs", spy("show_commands"))
    monkeypatch.setattr(Z, "runs", spy("console_ztp"))

    class Ref:
        name, data_dir = "Lab", ""

    ctx = {"ref": Ref(), "device": "", "limit": 50, "since": None, "members": None,
           "inventory": set(), "until": 1234.0, "call": ""}
    for name in ("privileged", "show_commands", "console_ztp"):
        HS.SOURCES[name](dict(ctx))
    assert seen == {"privileged": 1234.0, "show_commands": 1234.0, "console_ztp": 1234.0}
    assert not {"privileged", "show_commands", "console_ztp", "receipts"} & set(HS.UNPAGED)
