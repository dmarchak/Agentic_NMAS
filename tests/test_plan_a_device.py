"""C2527, C3706: a device NetBox does not hold is planned in it from Mercury: its form drawn from
what NetBox holds, previewed, confirmed and read back, whatever its platform.

Through the real app (test_netbox_v2's `networks` and `nb`), NetBox the in-memory fake. Everything
from the routes to the fake is the real code: the job that reads the choices, the write run dry,
the confirm bound to its one-shot token, the write gate, the created record and the read-back.
"""

import html as H
import re

import pytest

from tests.test_netbox_status import _confirm, _flat, _wrote_nothing
from tests.test_netbox_v2 import _post, nb  # noqa: F401 (the fixture)
from tests.test_plan_an_address import Rendering
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

ASKED = {"operation": "device", "list": "Branch", "device": "edge9", "site": "HQ",
         "role": "Access", "manufacturer": "Arista", "model": "DCS-7050T", "platform": "EOS"}


@pytest.fixture
def world(nb, monkeypatch):  # noqa: F811
    """NetBox holds a site, a role, two manufacturers with a model each, and a platform Mercury
    has no driver for, none with the slug its name would give; no device."""
    import modules.netbox_client as nbc

    fake = Rendering()
    monkeypatch.setattr(nbc, "_session_from_config", lambda cfg: fake)
    monkeypatch.setattr(nbc, "_managed_tag_ids", {})
    held = {"site": fake.seed("dcim/sites", {"name": "HQ", "slug": "site-1"}),
            "role": fake.seed("dcim/device-roles", {"name": "Access", "slug": "role-1",
                                                    "custom_fields": {"mercury_kind": "switch"}}),
            "maker": fake.seed("dcim/manufacturers", {"name": "Arista", "slug": "maker-1"}),
            "platform": fake.seed("dcim/platforms", {"name": "EOS", "slug": "platform-1"})}
    held["model"] = fake.seed("dcim/device-types", {
        "model": "DCS-7050T", "slug": "model-1", "manufacturer": held["maker"]["id"]})
    return dict(nb, fake=fake, held=held)


def _job(networks, fields):  # noqa: F811
    """*(response, job id, its card's HTML)* of a preview."""
    r, card = _post(networks, "/v2/netbox/preview", fields)
    m = re.search(r"/v2/netbox/job/([0-9a-f]{32})", card)
    if not m:
        return r, None, card
    return r, m.group(1), networks["client"].get(
        f"/v2/netbox/job/{m.group(1)}").get_data(as_text=True)


def _options(card, name):
    part = card.split(f'name="{name}"')[1].split("</select>")[0]
    return [H.unescape(v) for v in re.findall(r'<option value="([^"]*)"', part)]


def _form(card):
    return card.split('id="nb-plan-device"')[1].split("</form>")[0]


def test_the_form_offers_what_netbox_holds_and_the_confirm_plans_the_device(  # noqa: F811
        networks, world):
    """The whole path for a platform with no driver: the form, the preview, the confirm, and
    the record Planned with its site, role, type and platform."""
    from modules import netbox_guard as guard
    fake, held = world["fake"], world["held"]
    _r, _none, card = _job(networks, {"operation": "plan_device", "list": "Branch"})
    form = _form(card)
    assert _options(form, "site") == ["HQ", "Branch"], "the network's own site is offered too"
    assert _options(form, "role")[0] == "Access" and "Access (switch)" in form
    assert "Router (a new role)" in form
    assert _options(form, "platform") == ["", "EOS"]
    assert '<option value="Arista"></option>' in form and "DCS-7050T" in form
    assert _wrote_nothing(fake)
    _r, job, card = _job(networks, ASKED)
    card = _flat(card)
    assert job and ("create dcim/devices: edge9 (Access, Arista DCS-7050T, at HQ, platform EOS, "
                    "Planned)") in card, card[:4000]
    assert "create dcim/manufacturers" not in card and "create dcim/device-types" not in card
    assert '<span class="op-idle">Plan edge9</span>' in card
    assert _wrote_nothing(fake)
    r, done = _confirm(networks, job, permit_writes="on")
    assert r.status_code == 200, done[:2000]
    (dev,) = fake.store["dcim/devices"]
    assert f"edge9 is Planned in NetBox (device {dev['id']}), read back." in done, done[:3000]
    ids = {k: (dev[k]["id"] if isinstance(dev[k], dict) else dev[k])
           for k in ("site", "role", "device_type", "platform")}
    assert ids == {"site": held["site"]["id"], "role": held["role"]["id"],
                   "device_type": held["model"]["id"], "platform": held["platform"]["id"]}
    recorded, why = guard.recorded_objects("Branch")
    assert not why and ("dcim/devices", dev["id"]) in [h[:2] for h in recorded]
    assert "Add edge9…" in done and "hostname=edge9" in done


def test_what_netbox_lacks_is_drawn_in_the_preview_and_made_with_the_record(  # noqa: F811
        networks, world):
    fake = world["fake"]
    sent = dict(ASKED, site="Branch", role="Router", manufacturer="HPE", model="2530-24G",
                platform="")
    _r, job, card = _job(networks, sent)
    card = _flat(card)
    for line in ("create dcim/sites: Branch", "create dcim/manufacturers: HPE",
                 "create dcim/device-types: 2530-24G", "create dcim/device-roles: Router"):
        assert line in card, card[:5000]
    assert "platform not known" in card and _wrote_nothing(fake)
    _r, done = _confirm(networks, job, permit_writes="on")
    (dev,) = fake.store["dcim/devices"]
    assert "read back." in done and dev["name"] == "edge9" and not dev.get("platform")
    assert "HPE" in {m["name"] for m in fake.store["dcim/manufacturers"]}
    assert "created dcim/manufacturers #" in done and "created dcim/devices #" in done


@pytest.mark.parametrize("over, words", [
    ({"device": ""}, "is not a valid hostname"),
    ({"device": "edge 9; reload"}, "is not a valid hostname"),
    ({"model": ""}, "edge9&#39;s model is not given"),
    ({"role": "Spine"}, "NetBox holds no role named"),
    ({"site": "Elsewhere"}, "NetBox holds no site named"),
    ({"platform": "junos"}, "NetBox holds no platform named"),
])
def test_what_cannot_be_planned_is_refused_naming_it(networks, world, over, words):  # noqa: F811
    _r, job, card = _job(networks, dict(ASKED, **over))
    assert words in _flat(card).replace("'", "&#39;"), _flat(card)[:2500]
    assert 'op-idle">Plan edge9<' not in card and _wrote_nothing(world["fake"])


@pytest.mark.parametrize("status", ["active", "planned"])
def test_a_name_netbox_holds_is_refused_whatever_its_status(networks, world,  # noqa: F811
                                                            status):
    dev = world["fake"].seed("dcim/devices", {"name": "edge9", "status": {"value": status}})
    _r, _job_id, card = _job(networks, ASKED)
    assert f"NetBox holds a device named edge9 already (device {dev['id']}" in _flat(card)
    assert len(world["fake"].store["dcim/devices"]) == 1 and _wrote_nothing(world["fake"])


def test_a_record_made_after_the_preview_is_refused_at_the_confirm(networks,  # noqa: F811
                                                                   world):
    _r, job, _c = _job(networks, ASKED)
    world["fake"].seed("dcim/devices", {"name": "edge9", "status": {"value": "active"}})
    r, html = _confirm(networks, job, permit_writes="on")
    assert r.status_code == 409 and "NetBox holds a device named edge9 already" in html, html[:2000]
    assert len(world["fake"].store["dcim/devices"]) == 1 and _wrote_nothing(world["fake"])


def test_a_write_that_stops_part_way_says_what_it_made_and_the_next_finishes(  # noqa: F811
        networks, world, monkeypatch):
    import modules.netbox_client as nbc
    fake, real, broken = world["fake"], nbc._nb_post, {"on": True}

    def post(session, base, path, payload):
        from modules import netbox_guard
        if broken["on"] and "dcim/devices" in path and not netbox_guard.is_dry_run():
            raise RuntimeError("POST dcim/devices failed (500)")
        return real(session, base, path, payload)
    monkeypatch.setattr(nbc, "_nb_post", post)
    sent = dict(ASKED, manufacturer="HPE", model="2530-24G")
    _r, job, _c = _job(networks, sent)
    _r, html = _confirm(networks, job, permit_writes="on")
    assert ("edge9 is not in NetBox yet, and part of it was written" in html
            and "Preview it again to finish it." in html), html[:3000]
    assert "created dcim/manufacturers #" in html and "Add edge9…" not in html
    assert not fake.store.get("dcim/devices")
    broken["on"] = False
    _r, job, card = _job(networks, sent)
    assert "create dcim/manufacturers" not in _flat(card), "it is there from the run before"
    _r, html = _confirm(networks, job)
    assert "edge9 is Planned in NetBox" in html and len(fake.store["dcim/devices"]) == 1
    assert "created dcim/manufacturers #" not in html, "only what this run wrote is said"


@pytest.mark.usefixtures("reader_stores_in_tmp")
def test_add_device_sends_a_name_netbox_lacks_to_the_form(networks, world):  # noqa: F811
    """Add device's out-of-band source names the missing record (from the Planned devices the
    reader holds, C3166) and links Mercury's own NetBox page, whose Plan a device then starts
    with that name; pressed, it plans it."""
    from tests.test_oob_onboard import _held
    assert _held()["last_attempt"]["ok"]
    part = networks["client"].get("/v2/onboard/oob/source?list_name=Branch&hostname=edge9"
                                  ).get_data(as_text=True)
    assert "NetBox&#39;s Planned devices, as last read, include none named edge9" in part
    href = H.unescape(re.search(r'<a href="([^"]*)"[^>]*>Plan edge9 in NetBox</a>', part)[1])
    page = networks["client"].get(href).get_data(as_text=True)
    row = next(f for f in page.split("<form")[1:]
               if 'value="plan_device"' in f and 'value="Branch"' in f).split("</form>")[0]
    sent = dict(re.findall(r'name="([a-z]+)" value="([^"]*)"', row))
    assert sent == {"operation": "plan_device", "list": "Branch", "device": "edge9"}
    _r, job, card = _job(networks, sent)
    assert 'name="device" value="edge9"' in _form(card)
    _r, job, _c = _job(networks, ASKED)
    _confirm(networks, job, permit_writes="on")
    assert [d["name"] for d in world["fake"].store["dcim/devices"]] == ["edge9"]


def test_netbox_unread_offers_no_form(networks, world, monkeypatch):  # noqa: F811
    import modules.netbox_client as nbc

    def down(*a, **k):
        raise RuntimeError("HTTP 503")
    monkeypatch.setattr(nbc, "_nb_get", down)
    _r, _job_id, card = _job(networks, {"operation": "plan_device", "list": "Branch"})
    assert "NetBox's sites, roles and types could not be read" in _flat(card).replace(
        "&#39;", "'"), _flat(card)[:2000]
    assert "nb-plan-device" not in card


WITH = dict(ASKED, address="192.0.2.40/24", interface="Management1")


def test_its_address_is_planned_with_it(networks, world):  # noqa: F811
    """One confirm makes the record, its interface, the address on it and its primary."""
    fake = world["fake"]
    _r, job, card = _job(networks, WITH)
    card = _flat(card)
    for line in ("create dcim/interfaces: Management1 on edge9",
                 "create ipam/ip-addresses: 192.0.2.40/24 on edge9 Management1, active",
                 "update dcim/devices edge9: primary IPv4 address none -&gt; 192.0.2.40/24"):
        assert line in card, card[:5000]
    assert _wrote_nothing(fake)
    _r, done = _confirm(networks, job, permit_writes="on")
    (dev,), (port,), (ip,) = (fake.store[k] for k in ("dcim/devices", "dcim/interfaces",
                                                      "ipam/ip-addresses"))
    assert "edge9 is Planned in NetBox" in done and "read back." in done, done[:3000]
    assert (port["name"], ip["address"]) == ("Management1", "192.0.2.40/24")
    assert ip["assigned_object_id"] == port["id"] and dev["primary_ip4"]["id"] == ip["id"]


def test_an_ipv6_address_is_planned_with_it(networks, world):  # noqa: F811
    _r, job, card = _job(networks, dict(WITH, address="2001:db8::40/64"))
    assert "primary IPv6 address none -&gt; 2001:db8::40/64" in _flat(card), _flat(card)[:4000]
    _r, done = _confirm(networks, job, permit_writes="on")
    (dev,), (ip,) = (world["fake"].store[k] for k in ("dcim/devices", "ipam/ip-addresses"))
    assert "read back." in done and dev["primary_ip6"]["id"] == ip["id"] and not dev.get("primary_ip4")


def test_an_address_another_device_holds_is_refused(networks, world):  # noqa: F811
    fake = world["fake"]
    other = fake.seed("dcim/devices", {"name": "edge1", "status": {"value": "active"}})
    port = fake.seed("dcim/interfaces", {"name": "Vlan1", "device": {"id": other["id"],
                                                                     "name": "edge1"}})
    fake.seed("ipam/ip-addresses", {"address": "192.0.2.40/24",
                                    "assigned_object_type": "dcim.interface",
                                    "assigned_object_id": port["id"]})
    _r, _job_id, card = _job(networks, WITH)
    assert "192.0.2.40/24 is held by edge1 Vlan1 in NetBox" in _flat(card), _flat(card)[:3000]
    assert _wrote_nothing(fake) and len(fake.store["dcim/devices"]) == 1


def test_an_address_that_does_not_land_is_partial_and_offered_again(networks,  # noqa: F811
                                                                    world, monkeypatch):
    """The record is there without its address: the card says so and offers Plan its address…,
    which finishes it."""
    import modules.netbox_client as nbc
    from modules import netbox_guard
    fake, real, broken = world["fake"], nbc._nb_patch, {"on": True}

    def patch(session, base, path, payload):
        if broken["on"] and "dcim/devices" in path and not netbox_guard.is_dry_run():
            raise RuntimeError("PATCH dcim/devices failed (500)")
        return real(session, base, path, payload)
    monkeypatch.setattr(nbc, "_nb_patch", patch)
    _r, job, _c = _job(networks, WITH)
    _r, html = _confirm(networks, job, permit_writes="on")
    assert "and 192.0.2.40/24 is not its address yet, and part of it was written" in html
    assert "Plan its address… finishes it." in html, html[:4000]
    broken["on"] = False
    r = networks["client"].get(f"/v2/netbox/job/{job}").get_data(as_text=True)
    row = next(f for f in r.split("<form")[1:] if "Plan its address…" in f).split("</form>")[0]
    sent = dict(re.findall(r'name="([a-z]+)" value="([^"]*)"', row))
    assert sent == {"operation": "address", "list": "Branch", "device": "edge9",
                    "address": "192.0.2.40/24", "interface": "Management1"}
    _r, job, _c = _job(networks, sent)
    _r, html = _confirm(networks, job)
    (dev,), (ip,) = (fake.store[k] for k in ("dcim/devices", "ipam/ip-addresses"))
    assert "read back." in html and dev["primary_ip4"]["id"] == ip["id"], html[:3000]


@pytest.mark.parametrize("kept, words", [
    (True, "inventory, read again from NetBox, holds it."),
    (False, "inventory, read again from NetBox, does not hold it")])
def test_a_network_whose_inventory_is_netbox_reads_it_again(networks, world,  # noqa: F811
                                                            monkeypatch, kept, words):
    from modules import inventory
    from modules.inventory import management, source_config
    read = []
    monkeypatch.setattr(source_config, "is_netbox_sourced", lambda n: True)
    monkeypatch.setattr(inventory, "refresh_list", lambda n: read.append(n) or {"ok": True})
    monkeypatch.setattr(management, "row_of", lambda n, d: {"hostname": d} if kept else {})
    _r, job, _c = _job(networks, WITH)
    _r, html = _confirm(networks, job, permit_writes="on")
    assert read == ["Branch"] and f"Branch's {words}" in html, html[:4000]
    assert world["fake"].store["dcim/devices"][0]["name"] == "edge9"


def test_an_address_netbox_did_not_keep_is_never_success(networks, world,  # noqa: F811
                                                         monkeypatch):
    """A PATCH NetBox answers and does not keep: the read-back lacks it, so this is partial."""
    import modules.netbox_client as nbc
    from modules import netbox_guard
    real = nbc._nb_patch
    monkeypatch.setattr(nbc, "_nb_patch", lambda s, base, path, payload: (
        {"id": 0} if "dcim/devices" in path and not netbox_guard.is_dry_run()
        else real(s, base, path, payload)))
    _r, job, _c = _job(networks, WITH)
    _r, html = _confirm(networks, job, permit_writes="on")
    assert not world["fake"].store["dcim/devices"][0].get("primary_ip4")
    assert "and 192.0.2.40/24 is not its address yet" in html, html[:4000]
    assert "planned without 192.0.2.40/24" in html


class TestAsAPlanStep:
    """C3706: a plan's step `netbox-device`, the assistant's path to a device NetBox lacks: its
    preview and write are the NetBox page's own (`netbox_ops.device_facts`, `write_device`)."""

    STEP = {k: v for k, v in ASKED.items() if k not in ("operation", "list")}

    def test_its_preview_writes_nothing_and_its_apply_plans_it_and_reads_back(  # noqa: F811
            self, networks, world):
        from modules import plan_engine as E
        kind, fake = E.STEP_KINDS["netbox-device"], world["fake"]
        assert "netbox-device" in E.CHANGE_ADMITTED and kind.names_plan
        p = dict(self.STEP, address="", interface="")
        assert kind.preview("Branch", p)["refused"].startswith("NetBox writes are off")
        world["switch"]["on"] = True
        pv = kind.preview("Branch", p)
        assert pv["ok"] and pv["drawn"]["title"] == "edge9 in NetBox: a Planned record", pv
        assert pv["drawn"]["change"].startswith(
            "a NetBox device edge9, Planned, at HQ, role Access, Arista DCS-7050T, platform EOS")
        assert _wrote_nothing(fake)
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="r")
        assert got["ok"] and got["receipt"]["read_back"] == "planned", got
        (dev,) = fake.store["dcim/devices"]
        assert dev["name"] == "edge9"

    def test_its_address_is_planned_with_it(self, networks, world):  # noqa: F811
        from modules import plan_engine as E
        kind, fake = E.STEP_KINDS["netbox-device"], world["fake"]
        world["switch"]["on"] = True
        p = dict(self.STEP, address="192.0.2.40/24", interface="Management1")
        pv = kind.preview("Branch", p)
        assert "192.0.2.40/24 on Management1" in pv["drawn"]["change"], pv
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="r")
        assert got["ok"], got
        (dev,), (ip,) = fake.store["dcim/devices"], fake.store["ipam/ip-addresses"]
        assert dev["primary_ip4"]["id"] == ip["id"] and ip["address"] == "192.0.2.40/24"

    def test_its_optional_fields_may_be_left_out(self):
        from modules import plan_engine as E
        held = E._held(dict(self.STEP), E.STEP_KINDS["netbox-device"].params, "netbox-device",
                       E.STEP_KINDS["netbox-device"].optional)
        assert (held["address"], held["interface"]) == ("", "")

    def test_a_name_netbox_takes_after_approval_is_not_written(self, networks,  # noqa: F811
                                                               world):
        from modules import plan_engine as E
        kind, fake = E.STEP_KINDS["netbox-device"], world["fake"]
        world["switch"]["on"] = True
        p = dict(self.STEP, address="", interface="")
        pv = kind.preview("Branch", p)
        fake.seed("dcim/devices", {"name": "edge9", "status": {"value": "active"}})
        posts = list(fake.posts)
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="r")
        assert not got["ok"] and got["outcome"] == "moved", got
        assert "NetBox holds a device named edge9 already" in got["words"]
        assert fake.posts == posts
