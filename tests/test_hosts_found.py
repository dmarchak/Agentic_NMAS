"""Hosts found (C2973, Phase 1; board "Hosts found"): `modules/nsot/hosts_found.py`, the hosts the
network shows compared with those NetBox holds, over an export's body and the endpoint layer's
rows; no network, no NetBox. Each group by a case of its own, IPv4 beside IPv6."""
import pytest

from modules.nsot import export as X
from modules.nsot import hosts_found as H

NOW = 1_800_000_000.0
FRESH, OLD = "2027-01-15T07:59:00Z", "2027-01-10T07:59:00Z"
DPID = "00000000000000a1"


def iface(i, device, name, **kw):
    return dict({"id": i, "name": name, "device": {"id": device, "name": DEVICES[device]},
                 "ip_addresses": []}, **kw)


DEVICES = {1: "edge1", 2: "sw-a", 3: "core1", 20: "web1", 21: "web2"}


def cable(i, a, b):
    end = lambda t: [{"object_type": "dcim.interface", "object_id": t["id"],        # noqa: E731
                      "object": {"name": t["name"], "device": t["device"]}}]
    return {"id": i, "a_terminations": end(a), "b_terminations": end(b)}


def records():
    """Two switches (one OpenFlow), a router behind edge1 Gi1/0/24, and two end hosts: web1 on
    edge1 Gi1/0/1, web2 recorded on edge1 Gi1/0/2."""
    site = {"id": 5, "name": "HQ", "slug": "hq"}
    gi = {n: iface(100 + n, 1, f"GigabitEthernet1/0/{n}") for n in (1, 2, 3, 4, 5, 6, 24)}
    of = {n: iface(200 + n, 2, f"Port{n}", tags=[{"slug": "openflow"}],
                   custom_fields={"openflow_port": n}) for n in (1, 2)}
    core = iface(300, 3, "GigabitEthernet0/0", mac_address="02:00:00:00:00:AA")
    web1 = iface(400, 20, "eth0", primary_mac_address={"mac_address": "02:00:00:00:00:01"},
                 ip_addresses=[{"address": "192.0.2.11/24"}, {"address": "2001:db8::11/64"}])
    web2 = iface(401, 21, "eth0", mac_address="02:00:00:00:00:02",
                 ip_addresses=[{"address": "192.0.2.12/24"}])
    tag = [{"slug": X.HOST_TAG}]
    return {"devices": [{"id": 1, "name": "edge1", "site": site},
                        {"id": 2, "name": "sw-a", "site": site,
                         "custom_fields": {"openflow_datapath_id": DPID}},
                        {"id": 3, "name": "core1", "site": site}],
            "hosts": [{"id": 20, "name": "web1", "site": site, "tags": tag},
                      {"id": 21, "name": "web2", "site": site, "tags": tag}],
            "interfaces": [*gi.values(), *of.values(), core, web1, web2],
            "cables": [cable(1, gi[1], web1), cable(2, web2, gi[2]), cable(3, gi[24], core)],
            "prefixes": [{"prefix": "192.0.2.0/24"}, {"prefix": "192.0.0.0/16"},
                         {"prefix": "2001:db8::/64"}],
            "vlans": [], "services": []}


def seen(mac, device="edge1", port="Gi1/0/3", at=FRESH, addresses=(), **kw):
    return dict({"mac": mac, "device": device, "interface": port, "since": OLD, "last_seen": at,
                 "addresses": list(addresses)}, **kw)


def run(*endpoints, recs=None):
    body = X.body_of(recs or records())
    return H.compare(body, list(endpoints), now=NOW, stale_hours=24), body


def only(found, group):
    """The one row of *group*, every other group but ``stale`` (the hosts not in the case) empty."""
    others = {g: r for g, r in found.items() if g not in (group, "stale") and r}
    assert not others and len(found[group]) == 1, found
    return found[group][0]


NEW = "02:00:00:00:00:09"


@pytest.mark.parametrize("address,written", [
    ("192.0.2.50", "192.0.2.50/24"), ("2001:db8::50", "2001:db8::50/64")])
def test_a_host_netbox_does_not_hold_is_new_with_its_prefixs_length(address, written):
    found, body = run(seen(NEW, addresses=[address, "fe80::1", "169.254.1.1"]))
    row = only(found, "new")
    assert row["name"] == "host-020000000009" and row["at"] == "edge1 GigabitEthernet1/0/3"
    assert row["link_local"] == ["169.254.1.1", "fe80::1"]
    p = H.proposal(row, body)
    assert p["addresses"] == [{"address": written, "why": ""}]
    assert (p["switch"], p["interface"], p["site"], p["cabled"]) == (
        "edge1", "GigabitEthernet1/0/3", "hq", True)


@pytest.mark.parametrize("address,length", [("198.51.100.7", "32"), ("2001:db8:9::7", "128")])
def test_an_address_no_prefix_holds_takes_its_whole_length_and_says_so(address, length):
    found, body = run(seen(NEW, addresses=[address]))
    assert H.proposal(only(found, "new"), body)["addresses"] == [
        {"address": f"{address}/{length}", "why": f"NetBox holds no prefix for {address}"}]


def test_the_name_is_the_leases_when_it_is_free_and_a_host_name():
    named = lambda text: only(run(seen(NEW, hostname=text))[0], "new")["name"]   # noqa: E731
    assert named("printer-3.example.net") == "printer-3"
    assert named("WEB1") == named("bad name!") == named("") == "host-020000000009"


def test_two_new_hosts_never_share_a_name():
    found, _ = run(seen(NEW, hostname="cam"), seen("02:00:00:00:00:0a", port="Gi1/0/4",
                                                   hostname="cam"))
    assert sorted(r["name"] for r in found["new"]) == ["cam", "host-02000000000a"]


def test_a_controllers_host_is_placed_by_its_datapath_and_port_number():
    found, _ = run(seen(NEW, device=f"of:{DPID}", port="port 2"))
    assert only(found, "new")["at"] == "sw-a Port2"


@pytest.mark.parametrize("device,port,why", [
    ("of:00000000000000ff", "port 2",
     "it is on switch 00000000000000ff port 2, and no NetBox device records that datapath id"),
    (f"of:{DPID}", "port 9", "it is on sw-a port 9, and no NetBox interface of sw-a has "
                             "OpenFlow port 9"),
    ("edge9", "Gi1/0/1", "it is on edge9, and NetBox holds no device of that name here"),
    ("edge1", "Te9/9", "it is on edge1 Te9/9, and NetBox holds no such interface")])
def test_a_place_netbox_does_not_record_is_unplaced_naming_what_is_missing(device, port, why):
    found, _ = run(seen(NEW, device=device, port=port))
    assert only(found, "unplaced")["why"] == why


def test_a_host_where_netbox_has_it_is_known_and_elsewhere_is_moved():
    found, _ = run(seen("02:00:00:00:00:01", port="Gi1/0/1"),
                   seen("02:00:00:00:00:02", port="Gi1/0/5"))
    assert [r["name"] for r in found["known"]] == ["web1"]
    moved = found["moved"][0]
    assert (moved["name"], moved["netbox_at"], moved["at"]) == (
        "web2", "edge1 GigabitEthernet1/0/2", "edge1 GigabitEthernet1/0/5")
    assert not found["new"] and not found["stale"]


def test_a_devices_own_mac_a_gateways_and_an_uplink_are_left_out_saying_why():
    found, _ = run(seen("02:00:00:00:00:aa"), seen("00:00:5e:00:01:0a"),
                   seen("00:00:5e:00:02:0a", port="Gi1/0/4"), seen(NEW, port="Gi1/0/24"))
    assert not found["new"]
    assert {r["kind"]: r["why"] for r in found["left_out"]} == {
        "device": "02:00:00:00:00:aa is core1 GigabitEthernet0/0's own in NetBox",
        "virtual": "00:00:5e:00:02:0a is a gateway address routers share, not a host's",
        "link": "1 MAC on edge1 GigabitEthernet1/0/24: NetBox cables that port to core1 "
                "GigabitEthernet0/0"}
    assert len(found["left_out"]) == 4


def test_two_or_three_on_a_port_are_proposed_with_no_cable_and_four_are_one_row():
    macs = [f"02:00:00:00:01:0{n}" for n in range(4)]
    found, body = run(*[seen(m) for m in macs[:3]])
    assert [r["cabled"] for r in found["new"]] == [False] * 3
    found, _ = run(*[seen(m) for m in macs])
    row = only(found, "left_out")
    assert row["kind"] == "crowded" and row["macs"] == 4 and "a switch or an access" in row["why"]


def test_a_new_host_behind_one_netbox_has_on_the_port_is_proposed_with_no_cable():
    """A PC behind a phone: the port's one cable is the phone's."""
    found, _ = run(seen("02:00:00:00:00:01", port="Gi1/0/1"), seen(NEW, port="Gi1/0/1"))
    assert [r["cabled"] for r in found["new"]] == [False] and len(found["known"]) == 1


@pytest.mark.parametrize("address,interface", [("192.0.2.11", "eth0"), ("2001:db8::11", "eth0")])
def test_an_address_another_host_holds_is_a_conflict_naming_both_macs(address, interface):
    found, _ = run(seen(NEW, addresses=[address]))
    assert only(found, "conflicts")["why"] == (
        f"NetBox has {address} on web1 {interface} with MAC 02:00:00:00:00:01; it is seen with "
        f"{NEW} on edge1 GigabitEthernet1/0/3")


def test_a_port_cabled_to_another_host_is_a_conflict():
    found, _ = run(seen(NEW, port="Gi1/0/2"))
    assert only(found, "conflicts")["why"] == (
        f"NetBox has edge1 GigabitEthernet1/0/2 cabled to web2 eth0; {NEW} is seen there")


def test_one_not_seen_lately_is_stale_and_changes_nothing():
    found, _ = run(seen(NEW, at=OLD), seen("02:00:00:00:00:02", port="Gi1/0/5", at=OLD))
    assert {r["name"]: r["held"] for r in found["stale"]} == {
        "host-020000000009": False, "web2": True, "web1": True}
    assert not found["new"] and not found["moved"]


def test_a_mac_no_port_has_shown_is_left_out_unless_netbox_holds_it():
    found, _ = run(seen(NEW, device="", port=""), seen("02:00:00:00:00:01", device="", port=""))
    assert only(found, "left_out")["kind"] == "nowhere"
    assert sorted(r["name"] for r in found["stale"]) == ["web1", "web2"]


def test_a_host_with_no_mac_in_netbox_cannot_be_matched_and_says_so():
    recs = records()
    recs["interfaces"][-1].pop("mac_address")
    found, _ = run(recs=recs)
    assert only(found, "unplaced")["why"] == (
        "NetBox records no MAC for it, so no read can be matched to it")
