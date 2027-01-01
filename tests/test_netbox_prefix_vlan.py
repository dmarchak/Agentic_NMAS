"""C1518: a prefix the import makes from an SVI or a subinterface carries that interface's VLAN.

The import knew an SVI's VLAN (``Vlan10``) and a subinterface's (``dot1Q 10``) and never set
``prefix.vlan``, so NetBox's Prefixes list had an empty VLAN column (the operator, 2026-10-21).
The VLAN is resolved as the interface's own is: an SVI's as an access port's (`_ensure_vlan` at
the network's site), a subinterface's from its device's site's VLAN group (`_site_vlan`, C1492).
It is set on a prefix Mercury creates, and filled on one it already holds only where Mercury may
edit it and none is set; a person's prefix, or one with a VLAN, is never moved.

On s1's REAL capture (tests/fixtures/configs/fleet/s1.cfg: Vlan10 and Vlan20, each with an IPv4
and an IPv6 address) and on r2's with a subinterface added (tests/test_netbox_subinterface.py's
shape), against `FakeNetBox`, which renders a prefix's VLAN as NetBox's brief object.
"""

import os

import pytest

from modules import netbox_client as nc
from modules import netbox_guard
from tests import test_netbox_subinterface as SUB
from tests.fake_netbox import FakeNetBox

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S1 = open(os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", "s1.cfg"),
          encoding="utf-8").read()
LIST = "Lab"
AUTH = "test: declared by the test (C155)"
MANAGED = [{"id": 900, "slug": "nmas-managed", "name": "nmas-managed"}]


@pytest.fixture(autouse=True)
def writes_on(tmp_path, monkeypatch):
    monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: True)
    monkeypatch.setattr(netbox_guard, "_MODIFIED_FILE", str(tmp_path / "netbox_modified.json"))
    monkeypatch.setattr(netbox_guard, "_CREATED_IDS_FILE",
                        str(tmp_path / "netbox_created_ids.json"))
    monkeypatch.setattr(nc, "_managed_tag_ids", {})
    monkeypatch.setattr(nc, "excluded_vrfs", lambda *_net: {"clab-mgmt"})
    nc._drain_write_failures()
    yield
    nc._drain_write_failures()


def _box():
    nb = FakeNetBox()
    site = nb.seed("dcim/sites", {"name": LIST, "slug": "lab"})
    role = nb.seed("dcim/device-roles", {"name": "Switch", "slug": "switch"})
    v10 = nb.seed("ipam/vlans", {"vid": 10, "name": "USERS", "site": site["id"]})
    return nb, site, role, v10


def _upsert(nb, site, role, config=S1, host="s1"):
    with netbox_guard.for_list(LIST, authority=AUTH), nc._attributed_to(host):
        nc._upsert_device(
            nb, "http://nb.invalid", hostname=host, ip="203.0.113.21",
            facts={"manufacturer": "Cisco", "model": "vIOS-L2", "platform": "IOS",
                   "serial": "", "sw_version": "15.2"},
            interfaces=nc._parse_all_interfaces_from_config(config),
            vrfs=nc._parse_vrfs_from_config(config),
            site_id=site["id"], role_id=role["id"], ipam_stats={"skipped": []})
    return nc._drain_write_failures()


def _prefix(nb, prefix):
    hits = [p for p in nb.objects("ipam/prefixes") if p["prefix"] == prefix]
    assert len(hits) == 1, (prefix, [p["prefix"] for p in nb.objects("ipam/prefixes")])
    got = nb.get(f"http://nb.invalid/api/ipam/prefixes/{hits[0]['id']}/").json()
    return got


def _vlan_of(prefix_obj):
    v = prefix_obj.get("vlan")
    return v.get("id") if isinstance(v, dict) else v


class TestAnSvisPrefixCarriesItsVlan:
    def test_the_capture_holds_the_svis_the_parser_reads(self):
        got = {i["name"]: i for i in nc._parse_all_interfaces_from_config(S1)}
        assert got["Vlan10"]["prefix"] == "10.10.10.0/24"
        assert got["Vlan10"]["ipv6_addresses"] == ["2001:db8:10::2/64"]

    def test_both_families_carry_the_vlan_it_is_the_svi_of(self):
        nb, site, role, v10 = _box()
        failures = _upsert(nb, site, role)
        for prefix in ("10.10.10.0/24", "2001:db8:10::/64"):
            assert _vlan_of(_prefix(nb, prefix)) == v10["id"], prefix
        v20 = [v for v in nb.objects("ipam/vlans") if v["vid"] == 20]
        assert len(v20) == 1, "Vlan20's VLAN, resolved as an access port's is"
        assert _vlan_of(_prefix(nb, "10.10.20.0/24")) == v20[0]["id"]
        assert failures == [], failures

    def test_a_prefix_of_no_vlan_interface_carries_none(self):
        nb, site, role, _v10 = _box()
        _upsert(nb, site, role)
        # Each prefix names the interface it was seen on ("Seen on s1 Vlan30 (IPv6)"); every
        # SVI of the capture (Vlan10, Vlan20, Vlan30) and any subinterface carries its VLAN.
        names = {p["prefix"]: p["description"].split()[3] for p in nb.objects("ipam/prefixes")}
        others = [p for p in nb.objects("ipam/prefixes")
                  if not names[p["prefix"]].startswith("Vlan") and "." not in names[p["prefix"]]]
        assert others and all(_vlan_of(p) is None for p in others), others
        svis = [p for p in nb.objects("ipam/prefixes") if names[p["prefix"]].startswith("Vlan")]
        # Vlan10 and Vlan20 each IPv4 and IPv6, Vlan30 IPv6 only
        assert len(svis) == 5 and all(_vlan_of(p) is not None for p in svis), svis


class TestAHeldPrefix:
    def _held(self, nb, *, tagged, vlan=None, prefix="10.10.10.0/24"):
        obj = {"prefix": prefix, "vrf": None, "description": "",
               "tags": MANAGED if tagged else []}
        if vlan is not None:
            obj["vlan"] = vlan
        return nb.seed("ipam/prefixes", obj)

    @pytest.mark.parametrize("prefix", ["10.10.10.0/24", "2001:db8:10::/64"])
    def test_mercurys_prefix_with_no_vlan_is_given_it_with_its_before(self, prefix):
        """Found, not made again, in either family (C1353's IPv6 match), and filled."""
        nb, site, role, v10 = _box()
        held = self._held(nb, tagged=True, prefix=prefix)
        _upsert(nb, site, role)
        assert _prefix(nb, prefix)["id"] == held["id"]
        assert _vlan_of(_prefix(nb, prefix)) == v10["id"]
        data, reason = netbox_guard.read_modified()
        assert reason is None, reason
        entry = [e for per in data.values() for e in per.get("ipam/prefixes", [])
                 if e["id"] == held["id"]]
        assert entry and "vlan" in entry[0]["fields"], data

    def test_a_person_s_prefix_is_left_alone(self):
        nb, site, role, _v10 = _box()
        held = self._held(nb, tagged=False)
        _upsert(nb, site, role)
        assert _vlan_of(_prefix(nb, "10.10.10.0/24")) is None
        assert not [p for e, i, p in nb.patches
                    if e == "ipam/prefixes" and i == held["id"] and "vlan" in p]

    def test_a_vlan_already_set_is_never_moved(self):
        nb, site, role, _v10 = _box()
        other = nb.seed("ipam/vlans", {"vid": 110, "name": "ELSEWHERE", "site": site["id"]})
        held = self._held(nb, tagged=True, vlan=other["id"])
        _upsert(nb, site, role)
        assert _vlan_of(_prefix(nb, "10.10.10.0/24")) == other["id"]
        assert not [p for e, i, p in nb.patches
                    if e == "ipam/prefixes" and i == held["id"] and "vlan" in p]


class TestASubinterfacesPrefixCarriesItsSitesVlan:
    def test_both_families_carry_the_sites_vlan_never_the_cores(self):
        nb, site, _core, role, vlans = SUB._box()
        _out, failures = SUB._upsert(nb, site, role)
        for prefix in ("192.0.2.0/24", "2001:db8:10::/64"):
            assert _vlan_of(_prefix(nb, prefix)) == vlans["mine"]["id"], prefix
        assert not [f for f in failures if SUB.SUB in str(f)], failures

    def test_a_vlan_refused_by_name_leaves_the_prefix_with_none(self):
        nb, site, _core, role, _v = SUB._box(site_holds_vlan=False)
        _out, failures = SUB._upsert(nb, site, role)
        assert _vlan_of(_prefix(nb, "192.0.2.0/24")) is None
        assert [f for f in failures if f["write"].startswith("VLAN 10 on")], failures
