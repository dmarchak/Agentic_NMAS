"""C1037: the import reads a device's interfaces and addresses once, not one lookup each.

About 600 NetBox requests for 9 devices (the operator, W2, 2026-10-17): measured 2026-12-31 over
the fleet's nine real captures, `_upsert_device` asked 292 GETs on a first import, 123 of them
one lookup per interface (`interfaces?device_id&name`) and per address (`ip-addresses?
interface_id`). Now `_DeviceHeld` reads both once per device and is kept up to date with the
import's own creates, so the same writes are made with 187 GETs.

Work is counted, never timed (CLAUDE.md, performance tests): the lookups per device do not grow
with its interfaces (N against 4N), a re-import writes nothing (the cache answers as a fresh
read would), an address created in the import is found by a second ask on its interface, and
a failed one-read falls back to the lookups, writing the same. A trunk's re-import is in it
since the fake renders `tagged_vlans` as NetBox does (found measuring this).
"""

import collections
import os

import pytest

from modules import netbox_client as nc
from modules import netbox_guard
from tests.fake_netbox import FakeNetBox, FakeResponse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLEET = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")
LIST = "Lab"
AUTH = "test: declared by the test (C155)"


class Counting(FakeNetBox):
    def __init__(self, refuse_bulk=False):
        super().__init__()
        self.asked = collections.Counter()
        self.refuse_bulk = refuse_bulk

    def get(self, url, params=None, timeout=None):
        ep, oid = self._parse(url)
        how = "by id" if oid else ",".join(sorted((params or {}).keys()))
        self.asked[(ep, how)] += 1
        if self.refuse_bulk and how == "device_id" and ep == "dcim/interfaces":
            return FakeResponse({"detail": "server error"}, 500)
        return super().get(url, params=params, timeout=timeout)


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


def _box(nb):
    site = nb.seed("dcim/sites", {"name": LIST, "slug": "lab"})
    role = nb.seed("dcim/device-roles", {"name": "Router", "slug": "router"})
    return site, role


def _upsert(nb, site, role, host, config):
    with netbox_guard.for_list(LIST, authority=AUTH), nc._attributed_to(host):
        nc._upsert_device(
            nb, "http://nb.invalid", hostname=host, ip="192.0.2.10",
            facts={"manufacturer": "Cisco", "model": "C8000v", "platform": "IOS-XE",
                   "serial": "", "sw_version": "17.6"},
            interfaces=nc._parse_all_interfaces_from_config(config),
            vrfs=nc._parse_vrfs_from_config(config),
            site_id=site["id"], role_id=role["id"], ipam_stats={"skipped": []})
    return nc._drain_write_failures()


def _capture(name):
    return open(os.path.join(FLEET, name + ".cfg"), encoding="utf-8").read()


def _loopbacks(n):
    """A configuration of *n* addressed loopbacks, each with an IPv4 and an IPv6 address."""
    return "".join(f"interface Loopback{i}\n ip address 192.0.2.{i + 1} 255.255.255.255\n"
                   f" ipv6 address 2001:db8::{i + 1:x}/128\n!\n" for i in range(n))


def _per_object(nb):
    return (nb.asked[("dcim/interfaces", "device_id,name")]
            + nb.asked[("ipam/ip-addresses", "interface_id")])


class TestTheLookupsDoNotGrowWithTheInterfaces:
    @pytest.mark.parametrize("n", [3, 12])
    def test_one_read_of_each_whatever_the_count(self, n):
        nb = Counting()
        site, role = _box(nb)
        failures = _upsert(nb, site, role, "edge1", _loopbacks(n))
        assert failures == [], failures
        assert len([o for o in nb.objects("dcim/interfaces")]) == n
        assert len(nb.objects("ipam/ip-addresses")) == 2 * n, "IPv4 and IPv6 on each"
        assert _per_object(nb) == 0, nb.asked
        assert nb.asked[("dcim/interfaces", "device_id")] == 1


class TestTheCacheAnswersAsAFreshReadWould:
    @pytest.mark.parametrize("host", ["r1", "r2", "r3", "r4", "r5", "s1", "s2", "s3", "s4"])
    def test_a_second_import_of_a_real_capture_writes_nothing(self, host):
        """Every capture, the switches' trunks included (found measuring this: the fake now renders a trunk's
        `tagged_vlans` as NetBox does, so its re-import is compared as the real one is)."""
        nb = Counting()
        site, role = _box(nb)
        config = _capture(host)
        assert _upsert(nb, site, role, host, config) == []
        posts, patches = len(nb.posts), len(nb.patches)
        assert posts > 0
        assert _upsert(nb, site, role, host, config) == []
        assert (len(nb.posts), len(nb.patches)) == (posts, patches), \
            (nb.posts[posts:], nb.patches[patches:])

    def test_an_address_made_in_the_import_is_found_by_a_second_ask(self):
        nb = FakeNetBox()
        intf = nb.seed("dcim/interfaces", {"name": "Gi1", "device": {"id": 5}})
        held = nc._DeviceHeld([intf], [])
        with netbox_guard.for_list(LIST, authority=AUTH):
            first = nc._ensure_ip_address(nb, "http://nb.invalid", "2001:db8::1/64",
                                          intf["id"], vrf_id=None, held=held)
            again = nc._ensure_ip_address(nb, "http://nb.invalid", "2001:db8::1/64",
                                          intf["id"], vrf_id=None, held=held)
        assert again["id"] == first["id"]
        assert len([p for p in nb.posts if p[0] == "ipam/ip-addresses"]) == 1


class TestAFailedReadFallsBackToTheLookups:
    def test_the_same_writes_are_made_one_lookup_at_a_time(self):
        config = _capture("r2")
        whole, each = Counting(), Counting(refuse_bulk=True)
        for nb in (whole, each):
            site, role = _box(nb)
            assert _upsert(nb, site, role, "r2", config) == []
        assert _per_object(whole) == 0
        assert _per_object(each) > 0
        assert sorted(o["name"] for o in whole.objects("dcim/interfaces")) == \
            sorted(o["name"] for o in each.objects("dcim/interfaces"))
        assert sorted(o["address"] for o in whole.objects("ipam/ip-addresses")) == \
            sorted(o["address"] for o in each.objects("ipam/ip-addresses"))
