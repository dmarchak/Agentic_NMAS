"""Monitoring › Coverage draws the coverage-fleet reader's stored grid (C3166's slice 3: "local
but slow"): `monitoring_coverage.fleet` reads every device's committed saved config, about
50 ms a device on the host (measured 2026-12-17), so no page load or redraw computes it.

Counted, never timed: a page load and a redraw compute no grid; a read computes one grid per
network; before the first read the page says it is reading, never "no devices"; a network
whose newest read failed keeps its last good grid, said beside it.
"""

import pytest

from tests.test_profile_apply import lab  # noqa: F401 (the fixture)
from tests.fake_clock import patch_product_clock

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp", "lab_registered")


@pytest.fixture
def lab_registered(lab, monkeypatch):  # noqa: F811
    """The lab's network keyed and read as an installation's is (tests/coverage_held.py), for
    the whole test: these tests run the reader's own `read` and assert no page link."""
    from modules.nsot import listref
    from tests import coverage_held
    from tests.test_coverage_page import R2, R6
    # The lab's two devices, as tests/test_coverage_page.py's `_page` stands them in.
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [dict(R2), dict(R6)])
    derived = coverage_held.registered(monkeypatch, "Lab")
    real = listref.exists
    monkeypatch.setattr(listref, "exists", lambda name: name in derived or real(name))


def _client():
    import app as A
    return A.app.test_client()


def _counted(monkeypatch):
    """`monitoring_coverage.fleet` counted, by network, running as itself."""
    from modules import monitoring_coverage as MC

    calls, real = [], MC.fleet

    def fleet(ref, *a, **kw):
        calls.append(ref.name)
        return real(ref, *a, **kw)
    monkeypatch.setattr(MC, "fleet", fleet)
    return calls


def _read(monkeypatch):
    """The reader's own run (`reader_job.run_once`), over the lab's one network."""
    from modules import reader_job
    from modules.readers import coverage_fleet as CF

    monkeypatch.setattr(CF, "_lists", lambda: ["Lab"])
    return reader_job.run_once(CF.READER)


def test_a_page_load_and_a_redraw_compute_no_grid_and_draw_the_held_one(lab, monkeypatch):
    from modules.nsot import listref

    monkeypatch.setattr("modules.nsot.listref.active", lambda: listref.resolve("Lab"))
    calls = _counted(monkeypatch)
    c = _client()
    _read(monkeypatch)
    assert calls == ["Lab"], calls
    for _ in range(10):
        page = c.get("/v2/monitoring/coverage")
        table = c.get("/v2/monitoring/coverage/table")
        assert page.status_code == table.status_code == 200
    assert calls == ["Lab"], f"a page load computed the grid: {calls}"
    html = page.get_data(as_text=True)
    assert "of 2 devices fully covered" in html and 'id="cov-held"' in html
    assert "by Mercury&#39;s coverage reader" in html or "by Mercury's coverage reader" in html
    assert "nmas:coverage from:body" in table.get_data(as_text=True)


def test_before_the_first_read_it_says_reading_never_no_devices(lab, monkeypatch):
    from modules.nsot import listref

    monkeypatch.setattr("modules.nsot.listref.active", lambda: listref.resolve("Lab"))
    calls = _counted(monkeypatch)
    html = _client().get("/v2/monitoring/coverage").get_data(as_text=True)
    assert 'id="cov-reading"' in html and "has not read Lab yet" in html
    assert "has no devices" not in html and "no monitoring profile yet" not in html
    assert calls == []


def test_a_network_whose_newest_read_failed_keeps_its_last_good_grid_and_says_so(lab,
                                                                                monkeypatch):
    from modules import monitoring_coverage as MC
    from modules.nsot import listref

    monkeypatch.setattr("modules.nsot.listref.active", lambda: listref.resolve("Lab"))
    _read(monkeypatch)
    first = MC.held("Lab")
    assert first["total"] == 2 and first["held"]["error"] == ""

    def broken(ref):
        raise OSError("the repository is locked")
    monkeypatch.setattr(MC, "grid", broken)
    with pytest.raises(Exception):
        # Every network failing is the read failing: its own job-health row, the grid kept.
        from modules.readers import coverage_fleet as CF
        CF.read(population=lambda: ["Lab"])
    _read(monkeypatch)
    html = _client().get("/v2/monitoring/coverage/table").get_data(as_text=True)
    assert "This is the last good read" in html and "of 2 devices fully covered" in html
    # What the table drew is the grid the store kept, the failed read's why beside it.
    held = MC.held("Lab")
    assert held["total"] == 2 and held["devices"] == first["devices"]
    assert "the coverage reader's read failed" in held["held"]["error"]


def test_one_network_failing_keeps_its_own_grid_and_reads_the_others(lab, monkeypatch):
    from modules import monitoring_coverage as MC
    from modules.readers import coverage_fleet as CF

    real = MC.grid
    got = CF.read(population=lambda: ["Lab"], grid=real)
    calls = []

    def grid(ref):
        calls.append(ref.name)
        raise OSError("refused")
    again = CF.read(previous=got, population=lambda: ["Lab", "Lab"], grid=grid)
    (entry,) = again["networks"].values()
    assert calls == ["Lab", "Lab"]
    assert entry["error"] == "refused" and entry["grid"] == next(iter(got["networks"].values()))["grid"]


def test_a_configured_cell_is_judged_by_what_the_reporting_reader_holds_when_drawn(
        lab, monkeypatch):
    """The grid is held for a minute and the not-reporting reader keeps its own pace, and a
    reader's announcement wakes no other reader: so a configured cell is judged when the page
    draws, by the reporting reader's value then, never the one the grid was read with. A device
    that stops reporting after the coverage read is drawn not reporting at once."""
    from modules import monitoring_coverage as MC
    from modules.nsot import listref
    from tests.test_coverage_reporting import _capture, _down, WINDOWS
    from modules.readers import coverage_reporting as CR

    monkeypatch.setattr("modules.nsot.listref.active", lambda: listref.resolve("Lab"))
    monkeypatch.setattr(CR, "windows", lambda: {h: {"window": w, "basis": "measured"}
                                                for h, w in WINDOWS.items()})
    from tests.test_coverage_reporting import _Client
    cap = _capture()
    fine = CR.read(now=cap["captured_at"], prom=_Client(cap, "Prometheus"),
                   loki=_Client(cap, "Loki"))
    down_cap = _down(_capture(), "r2", jobs=("cisco_8000v", "lldp", "ospf", "ospfv3"))
    down = CR.read(now=down_cap["captured_at"], prom=_Client(down_cap, "Prometheus"),
                   loki=_Client(down_cap, "Loki"))
    held = {"value": fine}
    monkeypatch.setattr("modules.device_page._cached", lambda name, *_l: (held["value"], "", ""))
    patch_product_clock(monkeypatch, now=lambda: cap["captured_at"])
    _read(monkeypatch)
    before = MC.held("Lab")
    was = next(d for d in before["devices"] if d["host"] == "r2")["cells"]["snmp"]
    assert was["state"] == "ok", was
    held["value"] = down                     # the reporting reader's newer value; no grid read
    calls = _counted(monkeypatch)
    now = MC.held("Lab")
    r2 = next(d for d in now["devices"] if d["host"] == "r2")
    assert calls == [], "the grid was computed again"
    assert r2["cells"]["snmp"]["state"] == "not_reporting", r2["cells"]["snmp"]
    assert now["not_reporting"] > before["not_reporting"]
    html = _client().get("/v2/monitoring/coverage/table").get_data(as_text=True)
    assert 'data-state="not_reporting"' in html
    # What the reader holds judges no arrival, so a new arrival alone moves nothing it holds
    # and announces nothing: Coverage is not redrawn for every viewer each read.
    from modules.readers import coverage_fleet as CF
    first = CF.read(population=lambda: ["Lab"])
    held["value"] = fine
    again = CF.read(previous=first, population=lambda: ["Lab"])
    assert not CF._moved(first, again)                                     # noqa: SLF001


def test_it_is_woken_by_every_commit_that_moves_a_cell():
    from modules import reader_wakes

    assert set(reader_wakes.WOKEN_BY["coverage-fleet"]) >= {"goldens", "intent", "templates",
                                                          "inventory", "settings"}
