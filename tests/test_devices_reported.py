"""C1989: Devices names the switches this network's controllers report that no device here is.

Through the real app and templates, the network a real temporary one, the SDN reader's stored value
the one fixture (the shape `sdn_page.stored` answers); the committed NSOT export and the
configuration records are `tests/test_sdn_switches_v2.py`'s own.
"""

import re

import pytest

from tests.test_openflow_vendor import DPIDS, LIST, net, netmiko_fake  # noqa: F401 (the fixtures)
from tests.test_sdn_switches_v2 import _record, tab  # noqa: F401 (the fixture)


@pytest.fixture
def page(tab, monkeypatch, tmp_path):  # noqa: F811
    """The active network is the fixture's, and what its controller lists is the test's."""
    from types import SimpleNamespace
    ref = SimpleNamespace(name=LIST, csv_path="", repo_dir=str(tmp_path / "no-repository"))
    monkeypatch.setattr("modules.nsot.listref.active", lambda: ref)
    switches = []
    monkeypatch.setattr("modules.sdn_page.stored", lambda network: {
        "state": "ok", "value_at": "2026-12-19T03:00:00Z", "failed": "",
        "value": {"controllers": [{"name": "ryu", "switches": switches}]}})

    def drawn():
        return tab["client"].get("/v2/devices/reported").get_data(as_text=True)
    return dict(tab, switches=switches, drawn=drawn)


def _switch(dpid, name="", ports=None):
    return {"dpid": dpid, "dpid_hex": f"{dpid:016x}", "name": name,
            **({"port_desc": ports} if ports is not None else {})}


def _rows(html):
    return re.findall(r'data-key="dpid-([0-9a-f]{16})"', html)


def test_only_the_switches_no_device_carries_are_listed(page):
    page["switches"] += [_switch(3), _switch(0x999, "leaf-9", [
        {"port_no": 1, "name": "eth1", "link_up": True, "admin_up": True},
        {"port_no": 2, "name": "eth2", "link_up": False, "admin_up": True}])]
    html = page["drawn"]()
    assert _rows(html) == [f"{0x999:016x}"], "NetBox's export gives datapath 3 to ovs1"
    assert "1 switch reported by a controller, not a device here" in html
    assert "leaf-9" in html and "1 of 2" in html and ">ryu<" in html
    assert "/v2/netbox?plan=leaf-9" in html and f"q={0x999:016x}" in html


def test_a_switch_mercury_configured_is_a_device_here(page):
    """Its datapath ID is known from its own configuration's record, with none in NetBox."""
    dpid = DPIDS["arista-sw1"]
    page["switches"] += [_switch(dpid), _switch(0x999)]
    assert _rows(page["drawn"]()) == [f"{0x999:016x}", f"{dpid:016x}"]
    _record("arista-sw1", "verified", page["sha"], dpid_hex=f"{dpid:016x}")
    assert _rows(page["drawn"]()) == [f"{0x999:016x}"]


def test_a_port_read_not_held_is_said_and_never_drawn_as_none_up(page):
    page["switches"].append(_switch(0x999))
    html = page["drawn"]()
    assert "not read" in html and "0 of" not in html and "no name reported" in html


def test_a_large_fabric_is_one_folded_line(page):
    page["switches"] += [_switch(0x1000 + n) for n in range(400)]
    html = page["drawn"]()
    assert "400 switches reported by a controller, not devices here" in html
    assert len(_rows(html)) == 400 and '<details class="dev-reported" data-keep' in html
    assert "<details open" not in html and not re.search(r"<details[^>]* open", html)


def test_an_empty_network_says_how_many_its_controllers_report(page, monkeypatch):
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [])
    page["switches"] += [_switch(0x998), _switch(0x999)]
    html = page["client"].get("/v2/devices/table").get_data(as_text=True)
    assert "has no devices yet, and its controllers report 2 switches, listed below." in html
    from modules import device_list
    listed = [r["dpid"] for r in device_list.reported(LIST)["rows"]]
    assert listed == _rows(page["drawn"]()) and len(listed) == 2, "what the sentence counts"
    del page["switches"][:]
    html = page["client"].get("/v2/devices/table").get_data(as_text=True)
    assert "has no devices yet." in html and "controllers report" not in html


def test_an_export_that_cannot_be_read_is_said(page, monkeypatch):
    page["switches"].append(_switch(0x999))
    monkeypatch.setattr("modules.nsot.export.read", lambda network: {
        "ok": False, "absent": False, "error": "the export's bytes are not its hash's"})
    html = page["drawn"]()
    assert "could not be read (the export" in html and _rows(html) == [f"{0x999:016x}"]


def test_a_retired_device_s_record_does_not_hide_its_switch(page):
    """A configuration's record outlives its device: the switch is listed again."""
    page["switches"].append(_switch(0x999))
    _record("leaf-gone", "verified", page["sha"], dpid_hex=f"{0x999:016x}")
    assert _rows(page["drawn"]()) == [f"{0x999:016x}"]


def test_records_that_cannot_be_read_are_said(page, monkeypatch):
    page["switches"].append(_switch(0x999))
    monkeypatch.setattr("modules.sdn.flow_intent.operations", lambda network: {
        "state": "unreadable", "rows": [], "error": "line 3 is not JSON"})
    html = page["drawn"]()
    assert "could not be read (" in html and "line 3 is not JSON" in html
    assert _rows(html) == [f"{0x999:016x}"]


def test_a_read_that_fails_outright_is_said_and_never_drawn_as_none(page, monkeypatch):
    def broken(network):
        raise OSError("the stored read is gone")
    monkeypatch.setattr("modules.sdn_page.stored", broken)
    html = page["drawn"]()
    assert "could not be read (OSError: the stored read is gone)" in html


def test_a_network_no_controller_serves_reads_nothing_more(page, monkeypatch):
    """One stored read answers it: the export and the records are not opened."""
    monkeypatch.setattr("modules.nsot.export.read",
                        lambda network: pytest.fail("the export was read for no switch"))
    html = page["drawn"]()
    assert _rows(html) == [] and "<details" not in html and 'id="dev-reported"' in html
