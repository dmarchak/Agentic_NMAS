"""A device page's Overview draws what the device-overview reader holds (C3166's slice 3:
"device_v2.overview: git log and intent's render"; modules/readers/device_overview.py).

Measured read-only on the NMAS host, 2026-12-17: the Overview's records (ten git reads a
device) and its Intent row (a render of intent compared with the saved config) took 0.7 s a
device, 8.2 to 9.0 s for Default's 12, on every page load and every redraw.

On tests/test_overview_intent.py's world (test_profile_apply's lab: r2's real configuration
and its committed intent, r6 in its real shape):

- the tab draws the held records and Intent row and computes none of them on its load or a
  redraw (the repository's reads refused while it draws);
- before the first read the tab says its records are not read yet, never "none committed",
  and its Intent row is not known, saying why;
- a device whose newest read failed keeps its last parts, the failure said beside them; a
  network whose inventory cannot be read keeps its last devices; every network failing is the
  read failing;
- it announces when a device's parts move, never for a read's time alone; a commit of a saved
  config, intent or the template library, a drift run, the inventory or settings wake it; the
  tab redraws on its key (asserted with the held draw).
"""
import pytest

from tests.overview_held import hold
from tests.test_overview_intent import _dev, _give_r6, _page, _ref
from tests.test_profile_apply import lab  # noqa: F401  (the fixture)

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

HOSTS = ("r2", "r6")


def _held(monkeypatch, hosts=HOSTS):
    """Run the device-overview reader once, as its schedule would, over the lab's devices (its
    inventory held in memory, as `_page` finds them), and return its document."""
    return hold(monkeypatch, _ref(), [_dev(h) for h in hosts])


def _refuse_reads(monkeypatch):
    """The repository's reads the reader makes, refused, and counted, while a page draws."""
    from modules import device_page
    asked = []

    def refuse(name):
        def fn(*a, **k):
            asked.append(name)
            raise AssertionError(f"the tab computed {name} on its load")
        return fn
    for name in ("overview_parts", "records", "_intent_check", "capture_taken_in"):
        monkeypatch.setattr(device_page, name, refuse(name))
    return asked


class TestTheTabDrawsWhatIsHeld:
    def test_a_load_and_a_redraw_compute_nothing_and_draw_the_held_parts(self, lab, monkeypatch):  # noqa: F811
        _give_r6(lab, "cdp run\n")
        doc = _held(monkeypatch)
        assert doc["last_attempt"]["ok"], doc["last_attempt"]
        asked = _refuse_reads(monkeypatch)
        html = _page(lab, monkeypatch, "r6", held=False)
        assert asked == [], asked
        assert "on the device, not in intent:" in html and "<code>cdp run</code>" in html
        assert "its records read" in html, "the held read's age is drawn"
        assert "not read yet: the device-overview" not in html
        assert "nmas:device_overview from:body" in html, "it redraws when the reader moves"

    def test_before_the_first_read_the_records_are_not_read_yet_never_none_committed(
            self, lab, monkeypatch):  # noqa: F811
        _held(monkeypatch, hosts=("r2",))           # the network read, r6 not yet
        asked = _refuse_reads(monkeypatch)
        html = _page(lab, monkeypatch, "r6", held=False)
        assert asked == []
        assert "none committed" not in html and "never <span" not in html, html[:2000]
        assert html.count("not read yet: the device-overview reader has not read r6 yet") >= 3
        assert "not compared yet: the device-overview reader has not read r6 yet" in html
        assert 'data-overview-unread' in html

    def test_the_held_parts_are_the_parts_computed_now(self, lab, monkeypatch):  # noqa: F811
        """One code path: what the reader holds is `overview_parts`' own answer, so the tab
        draws exactly what computing it on the request drew."""
        import json

        from modules import device_page
        _give_r6(lab, "cdp run\n")
        _held(monkeypatch)
        held = device_page.held_overview(_ref(), _dev("r6"))
        now = device_page.overview_parts(_ref(), _dev("r6"))
        assert json.loads(json.dumps(now, default=str)) == held["parts"]
        assert held["parts"]["intent_row"]["state"] == "warn"


class TestAFailureKeepsTheLastParts:
    def test_a_device_whose_read_failed_keeps_its_parts_and_says_why(self, lab, monkeypatch):  # noqa: F811
        from modules import device_page
        from modules.readers import device_overview as DO
        _held(monkeypatch)
        real = device_page.overview_parts

        def broken(ref, dev):
            if dev["hostname"] == "r6":
                raise RuntimeError("git log failed: planted")
            return real(ref, dev)
        monkeypatch.setattr(device_page, "overview_parts", broken)
        doc = _held(monkeypatch)
        assert doc["last_attempt"]["ok"], "one device failing is that device's, not the read's"
        net = next(iter(doc["last_good"]["value"]["networks"].values()))
        r6 = net["devices"][DO.key("r6")]
        monkeypatch.setattr(device_page, "overview_parts", real)
        html = _page(lab, monkeypatch, "r6", held=False)
        assert "(the last good read: git log failed: planted)" in html
        assert r6["parts"] and r6["error"] == "git log failed: planted"
        held = device_page.held_overview(_ref(), _dev("r6"))
        assert held["parts"] and held["why"] == "git log failed: planted"

    def test_an_unreadable_inventory_keeps_the_last_devices_and_every_failure_raises(
            self, lab, monkeypatch):  # noqa: F811
        from modules.readers import device_overview as DO
        _held(monkeypatch)
        before = DO.read()
        assert next(iter(before["networks"].values()))["devices"]

        def gone(ref):
            raise OSError("devices.csv unreadable: planted")
        with pytest.raises(RuntimeError, match="no network's devices could be read"):
            DO.read(previous=before, devices=gone, population=lambda: ["Lab"])
        monkeypatch.setattr(DO, "_lists", lambda: ["Lab", "Default"])
        got = DO.read(previous=before, population=lambda: ["Lab", "Default"],
                      devices=lambda ref: (gone(ref) if ref.name == "Lab" else []))
        lab_entry = next(e for n, e in got["networks"].items() if e.get("error"))
        assert lab_entry["devices"] == next(iter(before["networks"].values()))["devices"]
        assert lab_entry["error"] == "devices.csv unreadable: planted"


class TestItsAnnouncement:
    def test_it_announces_a_moved_part_never_a_read_s_time(self):
        from modules.readers import device_overview as DO
        one = {"networks": {"n1": {"at": "2026-12-17T00:00:00Z", "error": "", "devices": {
            "r6": {"parts": {"intent_row": {"state": "ok"}}, "at": "2026-12-17T00:00:00Z",
                   "error": ""}}}}}
        later = {"networks": {"n1": dict(one["networks"]["n1"], at="2026-12-17T00:10:00Z",
                                         devices={"r6": dict(one["networks"]["n1"]["devices"]
                                                             ["r6"], at="2026-12-17T00:10:00Z")})}}
        assert not DO._moved(one, later)
        moved = {"networks": {"n1": dict(later["networks"]["n1"], devices={"r6": dict(
            later["networks"]["n1"]["devices"]["r6"], parts={"intent_row": {"state": "warn"}})})}}
        assert DO._moved(later, moved)

    def test_commits_drift_runs_the_inventory_and_settings_wake_it(self):
        from modules import reader_wakes
        assert reader_wakes.WOKEN_BY["device-overview"] == (
            "goldens", "intent", "templates", "drift", "inventory", "settings")
