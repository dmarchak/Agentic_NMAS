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
    # Read and empty, as an empty network's NetBox inventory is: one never read is unread,
    # never "no devices yet" (C1880).
    monkeypatch.setattr("modules.inventory.read_state",
                        lambda name: {"never_loaded": False, "error": ""})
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


# ── Part 3: an OpenFlow switch NetBox marks that is not a device here (C1989) ──────────────────

#: What the inventory's NetBox adapter says of a device with no management address.
NO_ADDRESS = "no management address: neither its OOB IP nor a primary IP is set in NetBox"


@pytest.fixture
def loaded(page, monkeypatch):
    """The network's inventory has loaded from NetBox and left ovs1 (datapath 3 in NetBox's
    export) out, with its reason; every other switch of the fixture's inventory is a device
    here, and ovs2 is in no inventory row."""
    from tests.test_openflow_vendor import ROWS
    skipped = {"ovs1": NO_ADDRESS}
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [
        dict(d) for d in ROWS if d["hostname"] not in skipped])
    monkeypatch.setattr("modules.inventory.last_good", lambda name: {
        "fetched_at": 1, "devices": [d["hostname"] for d in ROWS if d["hostname"] not in skipped],
        "skipped": skipped})
    return dict(page, skipped=skipped)


def _openflow_rows(html):
    return re.findall(r'data-key="openflow-([^"]+)"', html)


def _row(html, name):
    m = re.search(rf'<tr data-key="openflow-{re.escape(name)}">(.*?)</tr>', html, re.S)
    assert m, name
    from html import unescape
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", m.group(1))).split())


def test_a_marked_switch_the_inventory_left_out_is_a_row_of_its_own(loaded):
    loaded["switches"].append(_switch(3, "ovs-bridge", [
        {"port_no": 1, "name": "eth1", "link_up": True, "admin_up": True}]))
    html = loaded["drawn"]()
    # ovs2 is marked in NetBox and in no inventory row of the fixture: it is listed too.
    assert _openflow_rows(html) == ["ovs1", "ovs2"]
    assert "2 OpenFlow switches Mercury reads through a controller only" in html
    assert "it is not in this network's device list" in _row(html, "ovs2")
    text = _row(html, "ovs1")
    assert NO_ADDRESS in text and "OpenFlow switch via ryu" in text
    assert f"{3:016x}" in text and "Connected" in text and "1 of 1" in text
    assert f"/v2/sdn/flows?q={3:016x}" in html
    assert "/v2/sdn/responses" in html and "/v2/sdn/switches?q=ovs1" in html
    # The controller's switch is a device here by its datapath ID: never also "not adopted".
    assert _rows(html) == []


def test_one_no_controller_lists_says_so_and_never_connected(loaded):
    text = _row(loaded["drawn"](), "ovs1")
    assert "Not listed by a controller" in text and "Connected" not in text
    assert "via" not in text and "not read" in text


def test_its_reason_is_the_inventory_s_own_else_said_by_what_netbox_gives(loaded, monkeypatch):
    monkeypatch.setattr("modules.inventory.last_good", lambda name: {
        "fetched_at": 1, "devices": [], "skipped": {}})
    text = _row(loaded["drawn"](), "ovs1")
    assert NO_ADDRESS not in text and "it is not in this network's device list" in text


def test_a_netbox_inventory_never_loaded_lists_none_and_says_why(page, monkeypatch):
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [])
    monkeypatch.setattr("modules.inventory.last_good", lambda name: {})
    html = page["drawn"]()
    assert _openflow_rows(html) == []
    assert ("Which of lab9's OpenFlow switches are devices here is not known yet: its device "
            "list has not loaded from NetBox yet.") in html


def test_an_empty_network_counts_them_and_never_says_it_has_no_devices(page, monkeypatch):
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [])
    monkeypatch.setattr("modules.inventory.last_good", lambda name: {
        "fetched_at": 1, "devices": [], "skipped": {}})
    page["switches"].append(_switch(0x999))
    html = page["client"].get("/v2/devices/table").get_data(as_text=True)
    assert "has no devices yet" not in html
    from modules import device_list
    got = device_list.reported(LIST)
    adopted = len(got["adopted"]["rows"])
    assert adopted >= 4, "every marked switch of the fixture is read through its controller only"
    assert (f"has no devices Mercury signs in to yet, and NetBox marks {adopted} OpenFlow "
            "switches Mercury reads through a controller only; its controllers report 1 more, "
            "listed below.") in html

