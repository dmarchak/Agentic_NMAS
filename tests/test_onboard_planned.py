"""C2562: Add device lists the devices NetBox holds as Planned and not yet in Mercury, and the one
chosen fills the form. One question: is anything NetBox holds still typed, and is a record ever
offered that a network has already?

The reader's whole read runs against the in-memory NetBox (tests/fake_netbox.py), the list is the
reader's stored one, and the form is the real route's; `gets` counts what the reader asked."""
import dataclasses
import html as H
import re

import pytest

from modules import planned_page as PP
from modules import reader_job
from modules.readers import netbox_planned as R
from tests.test_plan_an_address import Rendering
from tests.test_netbox_v2 import nb  # noqa: F401 (the fixture)
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")
MAC = "02:00:00:00:00:01"


class Counting(Rendering):
    """The fake, recording each GET's endpoint."""

    def __init__(self):
        super().__init__()
        self.gets = []

    def get(self, url, params=None, timeout=None):
        self.gets.append(self._parse(str(url).partition("?")[0])[0])
        return super().get(url, params=params, timeout=timeout)


@pytest.fixture
def world(nb, monkeypatch):  # noqa: F811
    """NetBox: edge1 Planned at Branch, whole; edge2 Planned at HQ with nothing but a name and a
    platform Mercury has no driver for; core1 Active. Branch is a local network."""
    import modules.netbox_client as nbc

    fake = Counting()
    monkeypatch.setattr(nbc, "_session_from_config", lambda cfg: fake)
    fake.seed("extras/custom-fields", {"name": "mercury_kind"})
    role = fake.seed("dcim/device-roles", {"name": "Access", "slug": "access",
                                           "custom_fields": {"mercury_kind": "switch"}})
    site = {"id": 1, "name": "Branch", "slug": "branch"}
    base = {"role": {"id": role["id"], "name": "Access", "slug": "access"}, "tags": []}
    edge1 = fake.seed("dcim/devices", dict(
        base, name="edge1", status={"value": "planned"}, site=site,
        platform={"id": 1, "name": "Cisco IOS-XE", "slug": "cisco-ios-xe"}))
    fake.seed("dcim/devices", {
        "name": "edge2", "status": {"value": "planned"}, "tags": [],
        "site": {"id": 2, "name": "HQ", "slug": "hq"}, "role": {},
        "platform": {"id": 2, "name": "Other OS", "slug": "other-os"}})
    fake.seed("dcim/devices", dict(base, name="core1", status={"value": "active"}, site=site,
                                   platform=None))
    port = fake.seed("dcim/interfaces", {"name": "GigabitEthernet2", "device": edge1["id"],
                                         "mac_address": MAC.upper()})
    fake.seed("ipam/ip-addresses", {
        "address": "192.0.2.31/24", "assigned_object_type": "dcim.interface",
        "assigned_object_id": port["id"], "device_id": edge1["id"]})
    fake.gets.clear()
    return {"fake": fake, "edge1": edge1, "port": port}


def _read():
    doc = reader_job.run_once(R.READER, announce=None)
    assert doc["last_attempt"]["ok"], doc["last_attempt"]
    return {d["name"]: d for d in doc["last_good"]["value"]["devices"]}


def _get(networks, url):  # noqa: F811
    r = networks["client"].get(url)
    return r, " ".join(H.unescape(r.get_data(as_text=True)).split())


def _value(html, name):
    """The form's value of field *name*: an input's, or the option chosen."""
    form = html.split('class="set-form ob-form"')[1]
    got = re.search(rf'<input[^>]*name="{name}"[^>]*value="([^"]*)"', form)
    if got:
        return got.group(1)
    part = form.split(f'name="{name}"')[1].split("</select>")[0]
    got = re.search(r'<option value="([^"]*)"[^>]* selected', part)
    return got.group(1) if got else ""


class TestTheReader:
    def test_each_planned_record_with_its_address_interface_and_mac(self, world):
        got = _read()
        assert sorted(got) == ["edge1", "edge2"], "Planned records only"
        e = got["edge1"]
        assert (e["site"], e["kind"], e["platform"]) == ("Branch", "switch", "cisco-ios-xe")
        assert (e["address"], e["mask"], e["family"], e["interface"], e["mac"]) == (
            "192.0.2.31", "255.255.255.0", 4, "GigabitEthernet2", MAC)
        assert (got["edge2"]["address"], got["edge2"]["addresses"]) == ("", 0)

    def test_each_record_s_console_path_is_held(self, world):
        """C3166: Add device's review offers a console kick-start from what this holds, so each
        record carries its console path as `console_path` reads it."""
        fake = world["fake"]
        cs = fake.seed("dcim/devices", {"name": "cons-1", "status": {"value": "active"},
                                        "tags": []})
        port = fake.seed("dcim/console-ports", {"device": world["edge1"]["id"], "name": "con 0"})
        sport = fake.seed("dcim/console-server-ports", {"device": cs["id"], "name": "port 5"})
        fake.seed("dcim/cables", {
            "a_terminations": [{"object_type": "dcim.consoleport", "object_id": port["id"]}],
            "b_terminations": [{"object_type": "dcim.consoleserverport",
                                "object_id": sport["id"]}],
            "status": "connected", "label": ""})
        got = _read()
        e1, e2 = got["edge1"]["console"], got["edge2"]["console"]
        assert e1["state"] == "path" and [(p["console_port"]["name"], p["server"]["name"],
                                           p["server_port"]["name"]) for p in e1["paths"]] == [
            ("con 0", "cons-1", "port 5")]
        assert e2["state"] == "no_path" and "holds no console port" in e2["why"]

    def test_the_reads_do_not_grow_with_the_devices(self, world):
        _read()
        before = len(world["fake"].gets)
        for n in range(40):
            world["fake"].seed("dcim/devices", {"name": f"more{n}", "tags": [],
                                                "status": {"value": "planned"}})
        world["fake"].gets.clear()
        assert len(_read()) == 42 and len(world["fake"].gets) == before

    def test_more_records_than_one_request_names_are_all_asked_about(self, world, monkeypatch):
        self._second_address(world)
        monkeypatch.setattr(R, "CHUNK", 1)
        got = _read()
        assert {n: (got[n]["address"], got[n]["mac"]) for n in got} == {
            "edge1": ("192.0.2.31", MAC), "edge2": ("192.0.2.40", MAC)}

    @staticmethod
    def _second_address(world):
        """edge2 given an address too, on an interface recorded with edge1's MAC."""
        fake = world["fake"]
        (edge2,) = [d for d in fake.store["dcim/devices"] if d["name"] == "edge2"]
        port = fake.seed("dcim/interfaces", {"name": "Ethernet1", "device": edge2["id"],
                                             "mac_address": MAC})
        fake.seed("ipam/ip-addresses", {
            "address": "192.0.2.40/24", "assigned_object_type": "dcim.interface",
            "assigned_object_id": port["id"], "device_id": edge2["id"]})

    def test_a_mac_two_records_hold_chooses_neither(self, world):
        _read()
        assert PP.chosen(None, MAC)["row"]["name"] == "edge1"
        self._second_address(world)
        _read()
        assert PP.chosen(None, MAC) == {}

    def test_no_netbox_is_its_own_state_never_an_empty_list(self, world):
        assert PP.view("Branch")["state"] == "never"
        value = R.read(ready=lambda: (False, "not configured", None, ""))
        assert value == {"configured": False, "devices": []}
        reader_job.run_once(dataclasses.replace(R.READER, read=lambda: value), announce=None)
        assert PP.view("Branch")["state"] == R.held()["state"] == "not_configured"

    def test_a_platform_add_device_blocks_is_left_to_the_person(self, world, monkeypatch):
        from modules.nsot import onboard as OB
        from routes.onboard import platform_choices

        e = _read()["edge1"]
        assert PP.fields_of(e)["platform"] == "cisco-ios-xe"
        (dialect,) = [p["dialect"] for p in platform_choices() if p["platform"] == e["platform"]]
        monkeypatch.setattr(OB, "BLOCKED_PENDING_MEASUREMENT", {dialect: "not measured yet"})
        fields = PP.fields_of(e)
        assert "platform" not in fields
        assert PP.to_give(e, fields)[0] == {"what": "platform", "why": "not measured yet"}

    def test_with_nothing_planned_one_read_is_made(self, world):
        world["fake"].store["dcim/devices"] = []
        assert _read() == {}
        assert world["fake"].gets == ["dcim/devices"]

    def test_several_addresses_and_no_primary_choose_none(self, world):
        world["fake"].seed("ipam/ip-addresses", {
            "address": "192.0.2.32/24", "assigned_object_type": "dcim.interface",
            "assigned_object_id": world["port"]["id"], "device_id": world["edge1"]["id"]})
        e = _read()["edge1"]
        assert (e["address"], e["addresses"], e["mac"]) == ("", 2, "")

    def test_an_ipv6_address_is_kept_and_said_not_filled(self, world):
        world["fake"].store["ipam/ip-addresses"][0]["address"] = "2001:db8::31/64"
        e = _read()["edge1"]
        assert (e["address"], e["family"]) == ("2001:db8::31", 6)
        fields = PP.fields_of(e)
        assert "mgmt_ip" not in fields and fields["manager_interface"] == "GigabitEthernet2"
        assert PP.to_give(e, fields)[0] == {
            "what": "management address",
            "why": "its address 2001:db8::31 is IPv6, which Add device can't take yet"}

    def test_a_failed_read_keeps_the_last_list_and_says_why(self, world, monkeypatch):
        _read()

        def down(*a, **k):
            raise ConnectionError("refused")
        monkeypatch.setattr(world["fake"], "get", down)
        assert not reader_job.run_once(R.READER, announce=None)["last_attempt"]["ok"]
        got = R.held()
        assert (got["state"], len(got["devices"])) == ("ok", 2) and "refused" in got["why"]


class TestWhichAreOffered:
    def test_this_network_s_own_and_the_others_apart(self, world):
        _read()
        got = PP.view("Branch")
        assert [r["name"] for r in got["here"]["rows"]] == ["edge1"]
        assert [r["name"] for r in got["elsewhere"]["rows"]] == ["edge2"]
        assert [t["what"] for t in got["here"]["rows"][0]["to_give"]] == ["domain"]
        assert [t["what"] for t in got["elsewhere"]["rows"][0]["to_give"]] == [
            "platform", "role", "management address", "domain"]

    def test_a_network_on_netbox_offers_what_its_filters_select(self, world):
        from modules.inventory import source_config

        source_config.save("Branch", {"source": "netbox", "filters": {"site": "hq"}})
        _read()
        got = PP.view("Branch")
        assert [r["name"] for r in got["here"]["rows"]] == ["edge2"]
        source_config.save("Branch", {"source": "netbox", "filters": {
            "site": "branch", "role": "access", "tag": "lab"}})
        assert PP.view("Branch")["here"]["total"] == 0, "it has no such tag"

    @pytest.mark.parametrize("by", ["id", "name"])
    def test_one_a_network_has_already_is_counted_never_offered(self, world, by):
        from modules.nsot import listref, manifest

        _read()
        nid = world["edge1"]["id"] if by == "id" else None
        manifest.upsert_device(listref.resolve("Branch").repo_dir, manifest.identity_for(
            nid, "uid-1"), "EDGE1" if by == "name" else "renamed", netbox_id=nid)
        got = PP.view("Branch")
        assert (got["here"]["total"], got["total"], got["held"]) == (0, 1, 1)
        if by == "id":                       # and no other network is offered it either
            assert _read()["edge1"]["held_by"] == "Branch"
            assert PP.view("Default")["held"] == 1
            assert PP.chosen(nid) == {}

    def test_a_large_list_draws_25_and_a_search_finds_the_rest(self, world):
        for n in range(60):
            world["fake"].seed("dcim/devices", {
                "name": f"more{n}", "status": {"value": "planned"}, "tags": [],
                "site": {"id": 1, "name": "Branch", "slug": "branch"}})
        _read()
        got = PP.view("Branch")["here"]
        assert (len(got["rows"]), got["total"], got["more"]) == (25, 61, 36)
        assert [r["name"] for r in PP.view("Branch", "MORE59")["here"]["rows"]] == ["more59"]


class TestTheForm:
    def test_choosing_one_fills_the_form_and_asks_netbox_nothing(self, networks, world):  # noqa: F811
        row = _read()["edge1"]
        world["fake"].gets.clear()
        _r, html = _get(networks, "/v2/onboard/new?list=Branch")
        assert _value(html, "hostname") == ""
        link = re.search(r'hx-get="([^"]*)"[^>]*>Use edge1<', html).group(1)
        _r, html = _get(networks, link)
        want = {"hostname": "edge1", "platform": "cisco-ios-xe", "role": "switch",
                "mgmt_ip": row["address"], "mgmt_mask": row["mask"], "mgmt_mac": MAC,
                "manager_interface": row["interface"], "address_source": "static"}
        assert {k: _value(html, k) for k in want} == want
        assert "Filled from NetBox's Planned record <strong>edge1</strong> at Branch" in html
        assert "Still to give: domain (NetBox keeps no domain for a device)." in html
        assert world["fake"].gets == [], "the page asked NetBox"

    def test_a_device_discovered_by_the_mac_netbox_holds_is_that_record(
            self, networks, world):  # noqa: F811
        _read()
        _r, html = _get(networks, f"/v2/onboard/new?list=Branch&mac={MAC}")
        assert (_value(html, "hostname"), _value(html, "address_source")) == ("edge1", "ztp")
        _r, html = _get(networks, "/v2/onboard/new?list=Branch&mac=02:00:00:00:00:99")
        assert (_value(html, "hostname"), _value(html, "mgmt_mac")) == ("", "02:00:00:00:00:99")
        assert PP.chosen(None, "") == {}

    def test_one_gone_since_is_said_and_the_form_stays_empty(self, networks, world):  # noqa: F811
        _read()
        world["fake"].store["dcim/devices"] = []
        assert _read() == {}
        _r, html = _get(networks, f"/v2/onboard/new?list=Branch&netbox={world['edge1']['id']}")
        assert "no longer among NetBox's Planned devices" in html
        assert _value(html, "hostname") == ""
        assert "NetBox holds no Planned device that isn't in Mercury already" in html
        kept = PP.chosen(world["edge1"]["id"])
        assert kept == {}

    def test_the_list_alone_is_redrawn_when_netbox_s_facts_move(self, networks, world):  # noqa: F811
        _read()
        r, html = _get(networks, "/v2/onboard/planned?list=Branch&q=edge1")
        assert r.status_code == 200 and "<form class=\"set-form" not in html
        assert 'hx-trigger="nmas:netbox from:body"' in html and "q=edge1" in html
        assert "Use edge1" in html and "Use edge2" not in html
        assert "netbox" in R.READER.invalidates
