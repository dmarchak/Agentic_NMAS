"""The device page's NetBox tab (NSOT_GUI_BRIEF 3.3; step 4), from
`modules/device_netbox`.

On NetBox's REAL records of r3 and r6, captured read-only from the host on
2026-10-01 and trimmed to the fields the tab reads
(`tests/fixtures/netbox/device_records.json`, the host's address replaced by a
documentation name). Who owns the record comes from NMAS's REAL provenance
writers (`record_created`, `record_adopted`, `record_modified`) in the test
store. The platform NetBox holds (`ios`, register A4) is said beside the
inventory's. Read-only: nothing here writes to NetBox or opens a device
session.

The tab draws the netbox-lag reader's stored read of each device's record (C3166: it asked
NetBox three times on each load), so each view here runs that REAL reader once over the fake
NetBox first, as its schedule and its after-write wake would, into the test's own store.
"""

import copy
import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAPTURE = os.path.join(ROOT, "tests", "fixtures", "netbox", "device_records.json")
BASE = "http://netbox.example.test:8000"
LIST = "Lab"


class Resp:
    def __init__(self, body, status=200):
        self._b, self.status_code = body, status

    def json(self):
        return self._b

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _many(value):
    return set(value) if isinstance(value, (list, tuple, set)) else {value}


class FakeNetBox:
    """NetBox's list endpoints as the reader asks them (a filter's value one or a list), over
    the captured records: no site for the lab's network, so each device is found by its name,
    and each record's captured interface and address counts as that many objects."""

    def __init__(self):
        self.cap = json.load(open(CAPTURE, encoding="utf-8"))
        self.asked, self.extra, self.fail = [], [], None

    def _devices(self):
        return [copy.deepcopy(c["device"]) for c in self.cap.values()
                if isinstance(c, dict) and c.get("device")] + [copy.deepcopy(d) for d in self.extra]

    def _counted(self, path, ids):
        out = []
        for c in self.cap.values():
            if not (isinstance(c, dict) and c.get("device")) or c["device"]["id"] not in ids:
                continue
            dev, n = c["device"]["id"], c["counts"][path]
            n_if = c["counts"]["dcim/interfaces"]
            for k in range(n):
                if path == "dcim/interfaces":
                    out.append({"id": dev * 1000 + k, "device": {"id": dev}, "name": f"Gi{k}"})
                else:
                    out.append({"id": dev * 1000 + 500 + k, "assigned_object_id": dev * 1000 + k % n_if})
        return out

    def get(self, url, params=None, timeout=None):
        self.asked.append((url, dict(params or {})))
        if self.fail:
            raise self.fail
        path = url[len(BASE) + len("/api/"):].rstrip("/")
        params = params or {}
        if path == "dcim/sites":
            hits = []
        elif path == "dcim/devices" and "name" in params:
            hits = [d for d in self._devices() if d["name"] in _many(params["name"])]
        elif path == "dcim/devices" and "id" in params:
            hits = [d for d in self._devices() if d["id"] in _many(params["id"])]
        elif path in ("dcim/interfaces", "ipam/ip-addresses"):
            hits = self._counted(path, _many(params.get("device_id")))
        else:
            hits = []
        return Resp({"count": len(hits), "results": hits, "next": None})


#: The inventory the reader reads: r9 is in no NetBox record.
HOSTS = ("r3", "r6", "r9")
_NB = {}


@pytest.fixture(autouse=True)
def records(tmp_path, monkeypatch, reader_stores_in_tmp):
    """Each test's own provenance records, so none inherits another's, and its own reader
    store."""
    from modules import netbox_guard
    for name in ("_CREATED_IDS_FILE", "_MODIFIED_FILE", "_ADOPTED_FILE"):
        monkeypatch.setattr(netbox_guard, name, str(tmp_path / f"{name.strip('_').lower()}.json"))


@pytest.fixture
def nb(monkeypatch):
    fake = FakeNetBox()
    monkeypatch.setattr("modules.netbox_client._nb_ready", lambda: (True, "", fake, BASE))
    _NB["mp"] = monkeypatch
    yield fake
    _NB.clear()


def _read(monkeypatch, ok=True):
    """The netbox-lag reader's one run over the lab's network and HOSTS, its goldens and LLDP
    stood in as empty (the record is what is read here)."""
    from modules import reader_job
    from modules.readers import netbox_lag
    from tests import coverage_held

    coverage_held.registered(monkeypatch, LIST)
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [(LIST, _ref(), list(HOSTS))])
    monkeypatch.setattr(netbox_lag, "goldens_by_device", lambda *a: ({}, {}, ""))
    monkeypatch.setattr("modules.netbox_client.stored_lldp_links", lambda name: {})
    doc = reader_job.run_once(netbox_lag.READER, announce=None)
    if ok:
        assert doc["last_attempt"]["ok"], doc["last_attempt"]
    return doc


def _ref():
    from types import SimpleNamespace
    return SimpleNamespace(name=LIST)


def _view(host, platform="cisco_iosxe", read=True):
    """The tab's view of *host*, after the reader's read when NetBox is set up (`nb`)."""
    from modules import device_netbox
    if read and _NB:
        _read(_NB["mp"])
    return device_netbox.held_view(_ref(), {"hostname": host, "platform": platform})


class TestTheRecord:
    def test_r3_as_netbox_holds_it(self, nb):
        v = _view("r3")
        r = v["record"]
        assert (r["id"], r["status"], r["role"], r["platform"], r["site"]) == \
            (7, "Active", "Router", "IOS", "Default")
        assert r["primary_ip4"] == "10.255.1.13/32" and r["tags"] == ["BGP", "CDP", "OSPF"]
        assert v["counts"] == {"interfaces": 5, "addresses": 10}
        assert v["ui_url"] == f"{BASE}/dcim/devices/7/"
        # Exact names, every device's in one request; the view itself asks NetBox nothing.
        names = [p["name"] for u, p in nb.asked if u.endswith("/dcim/devices/") and "name" in p]
        assert names == [sorted(HOSTS)]
        asked = len(nb.asked)
        _view("r3", read=False)
        assert len(nb.asked) == asked

    def test_netboxs_ios_beside_the_inventorys_iosxe_is_said(self, nb):
        """A4, drawn where people look: `ios` maps to no dialect."""
        note = _view("r3")["platform_note"]
        assert "NetBox holds the platform IOS (ios), which names no platform this tool knows" in note
        assert "the inventory says cisco_iosxe" in note
        # C4705 (premise corrected: A4 was overtaken on 2026-10-28, C1442 and C1506): the note
        # says what the import does now, never that it wrote `ios` for every device, and no
        # register id stands on the screen.
        assert note.endswith("Import into NetBox sets the platform only on a record Mercury "
                             "created that still holds its old guess, ios; on any other record "
                             "the platform is its owner's."), note
        assert "register" not in note and "every device" not in note, note

    def test_a_platform_that_agrees_says_nothing(self, nb):
        nb.cap["r3"]["device"]["platform"]["slug"] = "cisco-ios-xe"
        assert _view("r3")["platform_note"] == ""

    def test_ios_names_no_dialect_and_is_never_defaulted(self):
        from modules.nsot.platform import dialect_for_netbox_slug, platform_for_device
        assert dialect_for_netbox_slug("ios") == ""
        assert dialect_for_netbox_slug("cisco-ios-xe") == "cisco_iosxe"
        # platform_for_device still resolves through the same function.
        assert platform_for_device({"_platform": "cisco-ios-xe"}) == "cisco_iosxe"


class TestWhoOwnsIt:
    def test_a_record_nmas_did_not_create_is_a_persons(self, nb):
        v = _view("r3")
        assert v["provenance"]["state"] == "person" and "never deletes it" in v["provenance"]["words"]

    def test_tagged_and_recorded_is_nmass_own(self, nb):
        from modules import netbox_guard
        netbox_guard.record_created(LIST, "dcim/devices", 11, "r6")
        p = _view("r6")["provenance"]
        assert p["state"] == "created" and "the NetBox page's Remove from NetBox… can delete it" in p["words"]

    def test_tagged_but_not_recorded_disagrees_and_is_never_called_nmass(self, nb):
        p = _view("r6")["provenance"]
        assert p["state"] == "disagrees" and "missing from Mercury's record" in p["words"]

    def test_adopted_is_said(self, nb):
        from modules import netbox_guard
        out = netbox_guard.record_adopted(LIST, "r3", [("dcim/devices", 7, "r3")],
                                          actor="operator@example.com", reason="handed over",
                                          authority="adopt")
        assert out["ok"]
        assert _view("r3")["provenance"]["state"] == "adopted"

    def test_an_unreadable_record_is_unknown_never_a_persons(self, nb):
        from modules import netbox_guard
        os.makedirs(os.path.dirname(netbox_guard._CREATED_IDS_FILE), exist_ok=True)
        with open(netbox_guard._CREATED_IDS_FILE, "w", encoding="utf-8") as fh:
            fh.write("{ not json")
        p = _view("r3")["provenance"]
        assert p["state"] == "unknown" and "could not be read" in p["words"]

    def test_nmass_recorded_writes_are_counted(self, nb):
        from modules import netbox_guard
        netbox_guard.record_modified(LIST, "dcim/devices", 7, {"comments": {"before": "a", "after": "b"}},
                                     name="r3", actor="operator@example.com")
        m = _view("r3")["mods"]
        assert m["count"] == 1 and m["last"]["actor"] == "operator@example.com"
        assert _view("r6")["mods"]["count"] == 0


class TestWhatCannotBeRead:
    def test_absent_is_said(self, nb):
        v = _view("r9")
        assert v["absent"] is True and v["record"] is None

    def test_two_records_of_one_name_draw_neither(self, nb):
        dup = copy.deepcopy(nb.cap["r3"]["device"])
        dup["id"] = 99
        nb.extra.append(dup)
        v = _view("r3")
        assert v["record"] is None and "NetBox holds 2 devices named r3 (ids 7, 99)" in v["errors"][0]

    def test_netbox_unreachable_is_an_error_never_absent(self, nb):
        nb.fail = ConnectionError("Could not connect")
        _read(_NB["mp"], ok=False)
        v = _view("r3", read=False)
        assert v["absent"] is False and v["record"] is None
        assert "the NetBox reader's read failed" in v["reading"] and "Could not connect" in v["reading"]

    def test_after_a_failed_read_the_last_good_record_is_drawn_and_why_said(self, nb):
        _read(_NB["mp"])
        nb.fail = ConnectionError("Could not connect")
        _read(_NB["mp"], ok=False)
        v = _view("r3", read=False)
        assert v["record"]["id"] == 7
        assert "its newest read failed" in v["held"]["error"] and "Could not connect" in v["held"]["error"]

    def test_before_the_first_read_it_says_reading_never_absent(self, nb):
        v = _view("r3", read=False)
        assert v["absent"] is False and v["record"] is None and v["reading"]
        assert nb.asked == []

    def test_not_configured_is_said(self, monkeypatch):
        monkeypatch.setattr("modules.netbox_client._nb_ready",
                            lambda: (False, "NetBox URL and API token are not configured", None, ""))
        assert _view("r3")["configured"] is False


# ---------------------------------------------------------------------------
# The page, through the real route.
# ---------------------------------------------------------------------------

from tests.test_profile_apply import lab  # noqa: E402,F401 (the fixture)


@pytest.fixture
def page(lab, nb, monkeypatch):
    from modules import device_page
    from modules.nsot import listref
    monkeypatch.setattr(device_page, "find_device", lambda name, ref=None: (
        listref.resolve(LIST), {"hostname": name, "ip": "192.0.2.1", "platform": "cisco_iosxe"}))

    def no_session(*a, **k):
        raise AssertionError("the NetBox tab opened a session to a device")
    monkeypatch.setattr("modules.connection.open_ssh", no_session)

    def get(url, read=True):
        if read:
            _read(monkeypatch)
        r = lab["client"].get(url)
        return r, r.get_data(as_text=True)
    return get


class TestThePage:
    def test_r3s_record_drawn_and_strict(self, page, nb):
        from modules import csp
        r, html = page("/v2/device/r3/netbox")
        assert r.status_code == 200 and r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
        assert not re.search(r"\sstyle=|\son[a-z]+=", html)
        assert "<div><dt>Primary IPv4</dt><dd class=\"mono\">10.255.1.13/32</dd></div>" in html
        assert "A person&#39;s record" in html or "A person's record" in html
        assert "on any other record the platform is its owner" in html
        assert f'href="{BASE}/dcim/devices/7/"' in html and 'id="nb-held"' in html
        assert all(u.startswith(BASE) for u, _p in nb.asked)

    def test_the_tab_asks_netbox_nothing_and_says_reading_before_the_read(self, page, nb):
        """C3166: the tab draws the reader's stored read; before its first read it says so."""
        r, html = page("/v2/device/r3/netbox", read=False)
        assert r.status_code == 200 and 'id="nb-reading"' in html and "every 5 minutes" in html
        assert "NetBox holds no device named" not in html
        assert nb.asked == []

    def test_netbox_not_set_up_links_where_it_is_set_up(self, page, monkeypatch):
        """Stage 5 step 6: the tab named "Settings > Integrations" for NetBox, which a
        network's Settings holds no card for; NetBox is set on Settings › Installation ›
        Connections, and the tab links there."""
        monkeypatch.setattr("modules.netbox_client._nb_ready",
                            lambda: (False, "NetBox URL and API token are not configured", None, ""))
        _r, html = page("/v2/device/r3/netbox")
        link = re.search(r'<a href="([^"]+)" data-set-netbox>([^<]+)</a>', html)
        assert link and link.groups() == ("/v2/settings/installation",
                                          "Settings › Installation › Connections"), html[:1500]
        assert "Settings &gt; Integrations" not in html
        assert _view("r3")["configured"] is False

    def test_the_tab_is_a_section_with_no_box(self, page, nb):
        """Stage 5 step 6 (the survey's device NetBox line: "unbox"): the tab's section is the
        tab body's own, which the stylesheet draws with no box, as the Overview, History,
        Intent, Neighbours, Ask and Logs tabs; opening it only reads NetBox."""
        _r, html = page("/v2/device/r3?tab=netbox")
        body = html.split('<div id="tab-body" class="tab-body">', 1)[1]
        assert re.match(r'\s*(<p class="op-reopened">.*?</p>\s*)?<section class="card netbox-rec" '
                        r'id="netbox"', body, re.S), body[:300]
        with open(os.path.join(ROOT, "static", "css", "nmas-v2.css"), encoding="utf-8") as fh:
            css = fh.read()
        rule = re.search(r"#tab-body > #netbox\.card\.netbox-rec \{([^}]*)\}", css)
        assert rule and "background: none" in rule.group(1) and "border: 0" in rule.group(1)
        assert all(u.startswith(BASE) for u, _p in nb.asked), "only NetBox was read"

    def test_the_tab_is_built_and_redraws_on_netbox_writes(self, page):
        from modules import invalidation
        _r, html = page("/v2/device/r3?tab=netbox")
        assert 'hx-get="/v2/device/r3/netbox?list=Lab"' in html and 'id="netbox"' in html
        keys = re.findall(r"nmas:(\w+) from:body", re.search(r'id="netbox" hx-get="[^"]*"\s+hx-trigger="([^"]*)"', html).group(1))
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        assert keys == ["netbox"] and "netbox" in invalidation.VOCABULARY
        assert "NMAS.subscribe('netbox'" in src
