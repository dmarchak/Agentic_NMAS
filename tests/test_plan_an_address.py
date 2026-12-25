"""C1634, C3706: a Planned record with no management address gets one in Mercury, from the
out-of-band review that refuses for it, through a preview and a confirm.

Through the real app (test_netbox_v2's `networks` and `nb`), NetBox the in-memory fake holding
the relay, the Planned device and their cable (`tests/test_oob_onboard.seed_link`), the relay's
interface in committed intent. Everything from the routes to the fake is the real code: the
review's offer, the preview job, the write run dry, the confirm bound to its one-shot token, the
write gate, the created record and the read-back.
"""

import re

import pytest

from tests.fake_netbox import FakeNetBox
from tests.test_netbox_status import _confirm, _flat, _wrote_nothing
from tests.test_netbox_v2 import _post, nb  # noqa: F401 (the fixture)
from tests.test_oob_onboard import FIELDS, facts, seed_link
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

REVIEW = dict(FIELDS, list_name="Branch")


class Rendering(FakeNetBox):
    """NetBox, which takes an object's id in a write and answers its brief: a device's primary
    address, and the interface an address is on."""

    def _rendered(self, endpoint, obj):
        obj = super()._rendered(endpoint, obj)
        if endpoint == "dcim/devices":
            held = {o["id"]: o["address"] for o in self.store.get("ipam/ip-addresses", [])}
            return dict(obj, **{k: {"id": obj[k], "address": held[obj[k]]}
                                for k in ("primary_ip4", "primary_ip6")
                                if isinstance(obj.get(k), int)})
        if endpoint == "ipam/ip-addresses" and obj.get("assigned_object_id"):
            return dict(obj, assigned_object=self._port_brief(obj["assigned_object_type"],
                                                              obj["assigned_object_id"]))
        return obj


@pytest.fixture
def plan(nb, monkeypatch):  # noqa: F811
    """NetBox holds edge1, Planned, cabled to the relay, with no address anywhere."""
    import modules.netbox_client as nbc
    from modules.nsot import ztp_relayed

    fake = Rendering()
    monkeypatch.setattr(nbc, "_session_from_config", lambda cfg: fake)
    monkeypatch.setattr(nbc, "_managed_tag_ids", {})
    dev = fake.seed("dcim/devices", {"name": "edge1", "status": {"value": "planned"}})
    got = seed_link(fake, dev)
    fake.store["ipam/ip-addresses"] = []
    intent = {"facts": facts()}
    monkeypatch.setattr(ztp_relayed, "intent_everywhere", lambda: intent["facts"])
    return dict(nb, fake=fake, dev=dev, link=got, intent=intent)


def _review(networks, **over):  # noqa: F811
    _r, html = _post(networks, "/v2/onboard/oob/preview", dict(REVIEW, **over))
    return html


def _offered(html) -> dict:
    """The offer's form as it would be sent."""
    form = html.split('id="oob-plan-address"')[1].split("</form>")[0]
    return dict(re.findall(r'name="([a-z]+)" value="([^"]*)"', form))


def _card(networks, fields):  # noqa: F811
    r, card = _post(networks, "/v2/netbox/preview", fields)
    m = re.search(r"/v2/netbox/job/([0-9a-f]{32})", card)
    if not m:
        return r, None, _flat(card)
    return r, m.group(1), _flat(networks["client"].get(f"/v2/netbox/job/{m.group(1)}")
                                .get_data(as_text=True))


def _asked(address="192.0.2.14/30", interface="Vlan1", device="edge1"):
    return {"operation": "address", "list": "Branch", "device": device, "address": address,
            "interface": interface}


def test_the_review_offers_the_one_free_address_and_the_confirm_plans_it(networks,  # noqa: F811
                                                                         plan):
    """The whole path: refused for no address, offered the link's other host, previewed,
    confirmed, and the review read again has its address and offers nothing."""
    from modules import netbox_guard as guard
    fake, dev = plan["fake"], plan["dev"]
    html = _review(networks)
    assert "NetBox assigns no address to edge1" in _flat(html), _flat(html)[:3000]
    assert ("192.0.2.14/30 is the one address free on 192.0.2.12/30, the prefix of cable "
            in _flat(html)), _flat(html)[:4000]
    sent = _offered(html)
    assert sent == _asked()
    _r, job, card = _card(networks, sent)
    assert job and "Plan 192.0.2.14/30 on edge1 Vlan1 as its management address" in card
    assert "create ipam/ip-addresses: 192.0.2.14/30 on edge1 Vlan1, active" in card, card[:4000]
    assert (f"update dcim/devices #{dev['id']} edge1: primary IPv4 address none -&gt; "
            "192.0.2.14/30") in card
    assert "create dcim/interfaces" not in card, "edge1 has its Vlan1 already"
    assert '<span class="op-idle">Plan this address</span>' in card
    assert _wrote_nothing(fake)
    r, done = _confirm(networks, job, permit_writes="on")
    assert r.status_code == 200, done[:2000]
    assert "192.0.2.14/30 is edge1's management address" in done, done[:3000]
    (ip,) = fake.store["ipam/ip-addresses"]
    assert (ip["address"], ip["assigned_object_id"]) == ("192.0.2.14/30",
                                                         plan["link"]["vlan1"]["id"])
    assert dev["primary_ip4"]["id"] == ip["id"]
    assert f"created ipam/ip-addresses #{ip['id']}: 192.0.2.14/30 on edge1 Vlan1" in done
    held, why = guard.recorded_objects("Branch")
    assert not why and ("ipam/ip-addresses", ip["id"]) in [h[:2] for h in held]
    again = _review(networks)
    assert 'id="oob-plan-address"' not in again
    assert "192.0.2.14 255.255.255.252" in _flat(again), _flat(again)[:4000]


def test_the_interface_is_made_where_the_record_has_none(networks, plan):  # noqa: F811
    fake = plan["fake"]
    _r, job, card = _card(networks, _asked(interface="Vlan20"))
    assert "create dcim/interfaces: Vlan20 on edge1" in card, card[:3000]
    _confirm(networks, job, permit_writes="on")
    made = [i for i in fake.store["dcim/interfaces"] if i["name"] == "Vlan20"]
    assert len(made) == 1 and fake.store["ipam/ip-addresses"][0]["assigned_object_id"] == \
        made[0]["id"]


def test_an_ipv6_address_is_planned_as_the_ipv6_primary(networks, plan):  # noqa: F811
    _r, job, card = _card(networks, _asked("2001:db8::e/64"))
    assert "primary IPv6 address none -&gt; 2001:db8::e/64" in card, card[:3000]
    _confirm(networks, job, permit_writes="on")
    assert plan["dev"]["primary_ip6"]["id"] == plan["fake"].store["ipam/ip-addresses"][0]["id"]
    assert not plan["dev"].get("primary_ip4")


def test_an_unassigned_address_is_used_and_never_made_twice(networks, plan):  # noqa: F811
    fake = plan["fake"]
    free = fake.seed("ipam/ip-addresses", {"address": "192.0.2.14/30"})
    assert _offered(_review(networks))["address"] == "192.0.2.14/30"
    _r, job, card = _card(networks, _asked())
    assert f"update ipam/ip-addresses #{free['id']} 192.0.2.14/30: assigned to edge1 Vlan1" in card
    _confirm(networks, job, permit_writes="on")
    assert len(fake.store["ipam/ip-addresses"]) == 1
    assert free["assigned_object_id"] == plan["link"]["vlan1"]["id"]


def test_an_address_another_device_holds_is_refused_and_not_offered(networks, plan):  # noqa: F811
    fake, far = plan["fake"], plan["link"]["far"]
    fake.seed("ipam/ip-addresses", {"address": "192.0.2.14/30", "assigned_object_id": far["id"],
                                    "assigned_object_type": "dcim.interface"})
    html = _review(networks)
    assert "no address is free on 192.0.2.12/30" in _flat(html), _flat(html)[:4000]
    assert _offered(html)["address"] == ""
    _r, _job, card = _card(networks, _asked())
    assert "192.0.2.14/30 is held by relay1 GigabitEthernet3 in NetBox" in card, card[:3000]
    assert not (fake.posts or fake.patches)


def _types_it(networks, plan, sent, address):  # noqa: F811
    """None is offered, so the person types it: the form as drawn, the address filled in, is
    confirmed and NetBox holds it."""
    assert sent == _asked(address=""), "the switch's Vlan1 is filled in, no address is"
    _r, job, _c = _card(networks, dict(sent, address=address))
    _confirm(networks, job, permit_writes="on")
    (ip,) = plan["fake"].store["ipam/ip-addresses"]
    assert ip["address"] == address and plan["dev"]["primary_ip4"]["id"] == ip["id"]


def test_a_larger_prefix_offers_none_and_says_why(networks, plan):  # noqa: F811
    plan["intent"]["facts"] = facts(prefix="192.0.2.0/24", address="192.0.2.13")
    html = _review(networks)
    assert "more than one address is free on 192.0.2.0/24" in _flat(html)
    _types_it(networks, plan, _offered(html), "192.0.2.40/24")


def test_a_record_with_no_cable_offers_none_and_says_why(networks, plan):  # noqa: F811
    plan["fake"].store["dcim/cables"] = []
    html = _review(networks)
    assert "NetBox shows no cable from edge1 to an interface with an address" in _flat(html)
    _types_it(networks, plan, _offered(html), "192.0.2.14/30")


@pytest.mark.parametrize("over,words", [
    ({"address": "192.0.2.14"}, "is not an address with its prefix length"),
    ({"address": "192.0.2.12/30"}, "192.0.2.12 is 192.0.2.12/30's own network address"),
    ({"address": "192.0.2.15/30"}, "own broadcast address"),
    ({"interface": "Vlan1; reload"}, "is not a valid interface"),
    ({"device": "edge9"}, "NetBox holds no device named edge9"),
])
def test_what_cannot_be_planned_is_refused_naming_it(networks, plan, over, words):  # noqa: F811
    _r, _job, card = _card(networks, _asked(**over))
    assert words in card, card[:3000]
    assert _wrote_nothing(plan["fake"])


def test_a_working_device_s_address_is_never_planned(networks, plan):  # noqa: F811
    plan["dev"]["status"] = {"value": "active"}
    _r, _job, card = _card(networks, _asked())
    assert "is Active, not Planned: a working device's address is its own" in card, card[:3000]


def test_a_primary_already_set_is_never_moved(networks, plan):  # noqa: F811
    plan["dev"]["primary_ip4"] = {"id": 99, "address": "192.0.2.50/24"}
    _r, _job, card = _card(networks, _asked())
    assert "has 192.0.2.50/24 as its primary IPv4 address already" in card, card[:3000]


def test_an_address_taken_after_the_preview_is_refused_at_the_confirm(networks,  # noqa: F811
                                                                      plan):
    fake = plan["fake"]
    _r, job, _c = _card(networks, _asked())
    fake.seed("ipam/ip-addresses", {"address": "192.0.2.14/30",
                                    "assigned_object_id": plan["link"]["far"]["id"],
                                    "assigned_object_type": "dcim.interface"})
    r, html = _confirm(networks, job, permit_writes="on")
    assert r.status_code == 409 and "is held by relay1" in html, html[:2000]
    assert _wrote_nothing(fake)


def test_an_interface_made_after_the_preview_moves_the_plan(networks, plan):  # noqa: F811
    fake = plan["fake"]
    _r, job, _c = _card(networks, _asked(interface="Vlan20"))
    fake.seed("dcim/interfaces", {"name": "Vlan20", "device": {"id": plan["dev"]["id"]}})
    r, html = _confirm(networks, job, permit_writes="on")
    assert r.status_code == 409 and "changed since the preview" in html, html[:2000]
    assert "with 1 object(s) to create and 1 to update" in html
    assert _wrote_nothing(fake)


def test_a_write_that_stops_half_way_is_partial_and_finished_by_the_next(  # noqa: F811
        networks, plan, monkeypatch):
    import modules.netbox_client as nbc
    fake, real, broken = plan["fake"], nbc._nb_patch, {"on": True}

    def patch(session, base, path, payload):
        from modules import netbox_guard
        if broken["on"] and "dcim/devices" in path and not netbox_guard.is_dry_run():
            raise RuntimeError("PATCH dcim/devices failed (500)")
        return real(session, base, path, payload)
    monkeypatch.setattr(nbc, "_nb_patch", patch)
    _r, job, _c = _card(networks, _asked())
    _r, html = _confirm(networks, job, permit_writes="on")
    assert "part of it was written" in html and "Preview it again to finish it" in html, html[:3000]
    assert "created ipam/ip-addresses #" in html and "updated dcim/devices" not in html
    broken["on"] = False
    _r, job, card = _card(networks, _asked())
    assert "create ipam/ip-addresses" not in card and "on edge1 already" in card, card[:3000]
    _r, html = _confirm(networks, job)
    assert "read back." in html and len(fake.store["ipam/ip-addresses"]) == 1, html[:2000]
    assert "created ipam/ip-addresses" not in html, "only what this run wrote is said"


class TestAsAPlanStep:
    """C3706: a plan's step `netbox-address`, the assistant's path to an address NetBox lacks:
    its preview and write are the tab's own (`netbox_ops.address_facts`, `write_address`)."""

    def test_its_preview_writes_nothing_and_its_apply_plans_it_and_reads_back(  # noqa: F811
            self, networks, plan):
        from modules import plan_engine as E
        kind, fake = E.STEP_KINDS["netbox-address"], plan["fake"]
        assert "netbox-address" in E.CHANGE_ADMITTED and kind.names_plan
        p = {"device": "edge1", "address": "192.0.2.14/30", "interface": "Vlan1"}
        assert kind.preview("Branch", p)["refused"].startswith("NetBox writes are off")
        plan["switch"]["on"] = True
        pv = kind.preview("Branch", p)
        assert pv["ok"] and pv["drawn"]["title"] == "edge1 in NetBox: 192.0.2.14/30 on Vlan1", pv
        assert "primary IPv4 address, 192.0.2.14/30 on Vlan1" in pv["drawn"]["change"]
        assert _wrote_nothing(fake)
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="r",
                         plan=E.plan_step({"id": "run-2"}, 1))
        assert got["ok"] and got["receipt"]["read_back"] == "192.0.2.14/30", got
        (ip,) = fake.store["ipam/ip-addresses"]
        assert plan["dev"]["primary_ip4"]["id"] == ip["id"] and ip["address"] == "192.0.2.14/30"

    def test_an_ipv6_address_is_its_ipv6_primary(self, networks, plan):  # noqa: F811
        from modules import plan_engine as E
        kind = E.STEP_KINDS["netbox-address"]
        plan["switch"]["on"] = True
        p = {"device": "edge1", "address": "2001:db8::e/64", "interface": "Vlan1"}
        got = kind.apply("Branch", p, kind.preview("Branch", p)["hash"],
                         actor="person:a@example.com", reason="r")
        assert got["ok"], got
        assert plan["dev"]["primary_ip6"]["id"] == plan["fake"].store["ipam/ip-addresses"][0]["id"]

    @pytest.mark.parametrize("address", ["192.0.2.14", "2001:db8::e", "not an address", 5,
                                         "192.0.2.300/24", "2001:db8::e/129", "edge1/Vlan1"])
    def test_an_address_without_its_prefix_length_is_refused_by_its_schema(self, address):
        from modules import plan_engine as E
        (param,) = [q for q in E.STEP_KINDS["netbox-address"].params if q.name == "address"]
        assert param.refusal(address)

    def test_an_address_taken_after_approval_is_not_written(self, networks, plan):  # noqa: F811
        from modules import plan_engine as E
        kind, fake = E.STEP_KINDS["netbox-address"], plan["fake"]
        plan["switch"]["on"] = True
        p = {"device": "edge1", "address": "192.0.2.14/30", "interface": "Vlan1"}
        pv = kind.preview("Branch", p)
        other = fake.seed("dcim/devices", {"name": "x9", "status": {"value": "active"}})
        port = fake.seed("dcim/interfaces", {"name": "Vlan1", "device": other["id"]})
        fake.seed("ipam/ip-addresses", {"address": "192.0.2.14/30",
                                        "assigned_object_type": "dcim.interface",
                                        "assigned_object_id": port["id"]})
        before = (list(fake.posts), list(fake.patches))
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="r")
        assert not got["ok"] and got["outcome"] == "moved" and "nothing was written" in got["words"]
        assert (fake.posts, fake.patches) == before
