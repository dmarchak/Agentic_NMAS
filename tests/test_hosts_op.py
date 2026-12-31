"""Adding the hosts found to NetBox (C2973, Phase 1; `modules/nsot/hosts_op.py`), over
tests/fake_netbox.py's NetBox and planted endpoints: what is read, what a person chose, what is
written, what is undone, and each refusal. No network, no NetBox; IPv4 beside IPv6."""
import copy
import threading
import time
from types import SimpleNamespace

import pytest

from modules import netbox_guard as nbg
from modules import netbox_jobs as J
from modules.netbox_ops import Refused
from modules.nsot import hosts_op as O
from modules.nsot.export import HOST_TAG
from tests.fake_netbox import FakeNetBox, FakeResponse

NET = "Default"
MAC, MAC2 = "02:00:00:00:00:09", "02:00:00:00:00:0a"


class NetBox(FakeNetBox):
    """The fake with what this operation's reads need of NetBox: an address's and an interface's
    device nested, a cable's ends by name, and `refuse` ({endpoint: status}) answered."""

    def __init__(self):
        super().__init__()
        self.refuse, self.fail_post = {}, None

    def get(self, url, params=None, timeout=None):
        endpoint = self._parse(url)[0]
        if endpoint in self.refuse:
            return FakeResponse({"detail": "planted"}, self.refuse[endpoint])
        return super().get(url, params=params, timeout=timeout)

    def post(self, url, json=None, timeout=None):
        endpoint = self._parse(url)[0]
        if self.fail_post and self.fail_post(endpoint, json or {}):
            return FakeResponse({"detail": "planted refusal"}, 400)
        return super().post(url, json=json, timeout=timeout)


def records(nb):
    """What `export.collect` reads of *nb*, in its shapes."""
    s = copy.deepcopy(nb.store)
    devices = {d["id"]: d for d in s.get("dcim/devices", [])}

    def tagged(o):
        return {t["slug"] for t in o["tags"]}
    ifaces = {i["id"]: i for i in s.get("dcim/interfaces", [])}
    for i in ifaces.values():
        ident = i["device"]["id"] if isinstance(i["device"], dict) else i["device"]
        i.update(device={"id": ident, "name": devices[ident]["name"]}, ip_addresses=[
            {"address": a["address"]} for a in s.get("ipam/ip-addresses", [])
            if a.get("assigned_object_id") == i["id"]])
        if isinstance(i.get("primary_mac_address"), int):
            i["primary_mac_address"] = next(m for m in s["dcim/mac-addresses"]
                                            if m["id"] == i["primary_mac_address"])
    for c in s.get("dcim/cables", []):
        for side in ("a_terminations", "b_terminations"):
            for t in c[side]:
                t["object"] = ifaces[t["object_id"]]
    site = nb.store["dcim/sites"][0]
    for d in devices.values():
        d["site"] = site
    return {"devices": [d for d in devices.values() if HOST_TAG not in tagged(d)],
            "hosts": [dict(d, tags=[{"slug": HOST_TAG}]) for d in devices.values()
                      if HOST_TAG in tagged(d)],
            "interfaces": list(ifaces.values()), "cables": s.get("dcim/cables", []),
            "prefixes": s.get("ipam/prefixes", []), "vlans": [], "services": []}


def seen(mac=MAC, port="GigabitEthernet1/0/3", addresses=("192.0.2.50", "2001:db8::50"), **kw):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return dict({"mac": mac, "device": "edge1", "interface": port, "since": now, "last_seen": now,
                 "addresses": list(addresses)}, **kw)


class _Inline:
    def __init__(self, target=None, **_kw):
        self.target = target

    def start(self):
        self.target()


@pytest.fixture
def world(monkeypatch, tmp_path):
    return plant(monkeypatch, tmp_path)


def plant(monkeypatch, tmp_path):
    """NetBox with edge1 (ports 3, 4 and 5) and two prefixes, writes on, and one host seen."""
    nb = NetBox()
    site = nb.seed("dcim/sites", {"id": 5, "name": "HQ", "slug": "hq"})
    nb.seed("dcim/devices", {"id": 1, "name": "edge1", "site": site})
    for n in (3, 4, 5):
        nb.seed("dcim/interfaces", {"id": 100 + n, "name": f"GigabitEthernet1/0/{n}",
                                    "device": {"id": 1, "name": "edge1"}})
    for n, p in enumerate(("192.0.2.0/24", "2001:db8::/64")):
        nb.seed("ipam/prefixes", {"id": 50 + n, "prefix": p})
    nb._next_id = 1000
    w = {"nb": nb, "endpoints": [seen()], "version": "4.6.9", "writes": True}
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.netbox_client._managed_tag_ids", {})
    monkeypatch.setattr("modules.nsot.hosts_op.threading", SimpleNamespace(Thread=_Inline))
    monkeypatch.setattr(J, "_announce", lambda: w.setdefault("announced", []).append(1))
    monkeypatch.setattr("modules.endpoints.stored", lambda n: {
        "state": "read", "why": "", "read_at": "2026-12-20T02:00:00Z", "devices": {},
        "endpoints": copy.deepcopy(w["endpoints"])})
    monkeypatch.setattr("modules.endpoints.stale_after_hours", lambda n: 24)
    monkeypatch.setattr("modules.nsot.export.collect", lambda n, **kw: {
        "ok": True, "error": "", "netbox_version": w["version"], "records": records(nb)})
    monkeypatch.setattr("modules.netbox_client._nb_ready", lambda: (True, "", nb, "http://nb"))
    monkeypatch.setattr("modules.netbox_client.get_netbox_config",
                        lambda: {"url": "http://nb", "token": "planted"})
    monkeypatch.setattr("modules.netbox_client._session_from_config", lambda cfg: nb)
    monkeypatch.setattr(nbg, "writes_allowed", lambda: w["writes"])
    return w


def preview(mac=""):
    job = O.start_preview(NET, "alice", mac)
    return job, O.card(NET, job)


def confirm(job, card=None, permit=False):
    O.start_confirm(job, (card or O.card(NET, job))["hash"], permit, "alice")
    return O.card(NET, job)


def made(nb, endpoint):
    return [p for e, p in nb.posts if e.strip("/") == endpoint]


class TestWhatIsWritten:
    def test_the_preview_writes_nothing_and_the_confirm_writes_what_it_drew(self, world):
        nb = world["nb"]
        job, c = preview()
        assert not nb.posts and not nb.patches
        assert (c["state_card"], c["chosen"], [h["name"] for h in c["hosts"]]) == (
            "previewed", 1, ["host-020000000009"])
        assert c["counts"] == ["1 device", "1 interface", "1 MAC address", "2 addresses",
                               "1 cable"]
        done = confirm(job)
        assert done["state_card"] == "imported" and done["rows"][0]["ok"], done
        device = made(nb, "dcim/devices")[0]
        held = {o["id"]: o for o in nb.objects("extras/tags")}
        assert (device["name"], device["site"], device["status"]) == ("host-020000000009", 5,
                                                                      "active")
        assert {held[t]["slug"] for t in device["tags"]} == {HOST_TAG, "nmas-managed"}
        assert "platform" not in device and not any("primary_ip4" in p or "primary_ip6" in p
                                                    for _e, _i, p in nb.patches)
        assert [a["address"] for a in made(nb, "ipam/ip-addresses")] == [
            "192.0.2.50/24", "2001:db8::50/64"]
        mac = made(nb, "dcim/mac-addresses")[0]
        assert (mac["mac_address"], mac["assigned_object_type"]) == (MAC.upper(), "dcim.interface")
        assert [p for e, _i, p in nb.patches if "primary_mac_address" in p] == [
            {"primary_mac_address": nb.objects("dcim/mac-addresses")[0]["id"]}]
        cable = made(nb, "dcim/cables")[0]
        assert cable["a_terminations"][0]["object_id"] == 103

    def test_read_again_the_host_is_known(self, world):
        confirm(preview()[0])
        found = O.read(NET)["found"]
        assert [r["name"] for r in found["known"]] == ["host-020000000009"]
        assert not found["new"] and not found["conflicts"]

    def test_before_4_2_the_mac_is_the_interfaces_own_field(self, world):
        world["version"] = "4.1.11"
        confirm(preview()[0])
        nb = world["nb"]
        assert made(nb, "dcim/interfaces")[0]["mac_address"] == MAC.upper()
        assert not made(nb, "dcim/mac-addresses")

    def test_every_object_is_recorded_under_its_own_authority(self, world):
        confirm(preview()[0])
        created = nbg.get_created(NET)
        row = created["dcim/devices"][0]
        assert row["name"] == "host-020000000009"
        assert row["authority"] == "hosts found, confirmed by alice"
        assert {"dcim/interfaces", "dcim/mac-addresses", "ipam/ip-addresses",
                "dcim/cables"} <= set(created)

    @pytest.mark.parametrize("address", ["192.0.2.50/25", "2001:db8::50/64"])
    def test_an_address_netbox_holds_unassigned_is_given_never_made_twice(self, world, address):
        world["nb"].seed("ipam/ip-addresses", {"id": 70, "address": address,
                                               "assigned_object_type": None,
                                               "assigned_object_id": None})
        job, c = preview()
        assert "1 address NetBox holds, given to its host" in c["counts"]
        confirm(job)
        nb = world["nb"]
        assert address not in [a["address"] for a in made(nb, "ipam/ip-addresses")]
        assert [i for e, i, _p in nb.patches if e.strip("/") == "ipam/ip-addresses"] == [70]


class TestWhatAPersonChooses:
    def test_a_rename_and_an_untick_are_the_plan_and_its_hash(self, world):
        world["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
        job, first = preview()
        assert first["chosen"] == 2
        O.choose(job, {MAC: {"name": "web1", "on": True}, MAC2: {"name": "x", "on": False}})
        second = O.card(NET, job)
        assert second["chosen"] == 1 and second["hash"] != first["hash"]
        with pytest.raises(Refused) as old:
            O.start_confirm(job, first["hash"], False, "alice")
        assert first["hash"][:8] in old.value.payload["error"]
        assert second["hash"][:8] in old.value.payload["error"]
        assert [r["name"] for r in confirm(job)["rows"]] == ["web1"]

    @pytest.mark.parametrize("name,why", [
        ("edge1", "NetBox, or this list, already has edge1"), ("", "it has no name"),
        ("a b", "'a b' is not a host's name")])
    def test_a_name_that_cannot_be_is_said_and_gets_no_confirm(self, world, name, why):
        job, _ = preview()
        O.choose(job, {MAC: {"name": name, "on": True}})
        c = O.card(NET, job)
        assert c["hosts"][0]["refused"].startswith(why) and not c["hash"]
        with pytest.raises(Refused) as e:
            O.start_confirm(job, "", False, "alice")
        assert e.value.payload["error"].startswith(why)
        assert not world["nb"].posts

    def test_more_than_one_confirm_takes_are_ticked_to_the_most(self, world, monkeypatch):
        monkeypatch.setattr(O, "MOST", 1)
        world["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
        job, c = preview()
        assert [h["on"] for h in c["hosts"]] == [True, False] and c["hash"]
        O.choose(job, {m: {"name": f"h{i}", "on": True} for i, m in enumerate((MAC, MAC2))})
        c = O.card(NET, job)
        assert c["too_many"].startswith("2 hosts are chosen") and not c["hash"]


class TestThePlansHash:
    def test_every_field_a_host_is_written_from_moves_it(self, world):
        """What the confirm binds: change any one value the write uses and the hash differs."""
        from modules.netbox_authz import compute_plan_hash

        _job, _ = preview()
        kept = O.gather(NET)
        picks = {MAC: {"name": "web1", "on": True}}
        base = O.planned(NET, kept, picks)
        want = compute_plan_hash(O.bound(base))
        for field, other in (("mac", MAC2), ("interface_id", 104), ("site_id", 6),
                             ("cabled", False), ("name", "web2"), ("addresses", [])):
            changed = dict(base, hosts=[dict(base["hosts"][0], **{field: other})])
            assert compute_plan_hash(O.bound(changed)) != want, field
        assert compute_plan_hash(O.bound(dict(base, mac_objects=False))) != want
        assert compute_plan_hash(O.bound(copy.deepcopy(base))) == want

    def test_a_plan_the_hash_cannot_read_is_refused_never_hashed_as_nothing(self):
        from modules.netbox_authz import compute_plan_hash

        with pytest.raises(ValueError, match="names none of creates, updates, deletes"):
            compute_plan_hash({"hosts": [{"name": "web1"}]})
        assert compute_plan_hash({"creates": []}) == compute_plan_hash({})


class TestRefusals:
    def test_a_host_that_moved_since_is_refused_naming_both_ports(self, world):
        job, _ = preview()
        world["endpoints"] = [seen(port="GigabitEthernet1/0/5")]
        done = confirm(job)
        assert done["state_card"] == "failed" and done["refused"] and not world["nb"].posts
        assert done["error"] == (
            "Not added: host-020000000009 is now seen on edge1 GigabitEthernet1/0/5, not edge1 "
            "GigabitEthernet1/0/3. Preview again")

    def test_another_host_found_since_does_not_stop_the_confirm(self, world):
        job, _ = preview()
        world["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
        assert [r["name"] for r in confirm(job)["rows"]] == ["host-020000000009"]

    def test_writes_off_is_refused_until_the_person_permits_them(self, world, monkeypatch):
        world["writes"] = False
        turned = []
        monkeypatch.setattr("modules.netbox_ops.turn_writes_on", lambda a, o: (
            turned.append(a), world.update(writes=True), "")[-1])
        done = confirm(preview()[0])
        assert "NetBox writes are off" in done["error"] and not world["nb"].posts
        assert confirm(preview()[0], permit=True)["state_card"] == "imported" and turned == ["alice"]

    def test_a_token_netbox_gives_no_macs_is_said_before_a_preview_is_offered(self, world):
        world["nb"].refuse["dcim/mac-addresses"] = 403
        _job, c = preview()
        assert c["state_card"] == "refused"
        assert "403" in c["error"] and "view and add on MAC address" in c["error"]

    @pytest.mark.parametrize("address", ["192.0.2.50", "2001:db8::50"])
    def test_an_address_another_device_holds_keeps_the_host_out(self, world, address):
        nb = world["nb"]
        nb.seed("ipam/ip-addresses", {
            "id": 71, "address": f"{address}/64" if ":" in address else f"{address}/24",
            "assigned_object_type": "dcim.interface", "assigned_object_id": 105,
            "assigned_object": {"id": 105, "name": "GigabitEthernet1/0/5",
                                "device": {"id": 1, "name": "edge1"}}})
        _job, c = preview()
        assert not c["hosts"] and not c["hash"]
        assert f"NetBox has {address}/" in c["kept_out"][0]["why"]
        assert c["kept_out"][0]["why"].endswith("on edge1 GigabitEthernet1/0/5")

    def test_one_writer_at_a_time_names_the_other(self, world):
        job, _ = preview()
        held, go = threading.Event(), threading.Event()

        def other():
            with nbg.list_writer(NET, "an import", "bob"):
                held.set()
                go.wait(5)
        threading.Thread(target=other, daemon=True).start()
        assert held.wait(5)
        try:
            done = confirm(job)
        finally:
            go.set()
        assert "an import by bob" in done["error"] and not world["nb"].posts


class TestAFailureLeavesNoHalfHost:
    def test_the_failed_host_is_removed_and_the_next_still_added(self, world):
        world["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
        nb = world["nb"]
        nb.fail_post = lambda e, p: e == "dcim/cables" and "host-020000000009" in p["label"]
        done = confirm(preview()[0])
        assert done["state_card"] == "failed" and done["done"] == 1
        bad, good = done["rows"]
        assert "its cable to edge1 GigabitEthernet1/0/3 was not made" in bad["error"]
        assert "planted refusal" in bad["error"] and bad["left"] == "" and good["ok"]
        assert [d["name"] for d in nb.objects("dcim/devices")] == ["edge1", "host-02000000000a"]
        assert len(nbg.get_created(NET)["dcim/mac-addresses"]) == 1

    def test_a_port_cabled_by_someone_else_meanwhile_fails_the_host(self, world):
        """NetBox gives back the cable a port already has: one made there after the confirm's
        own check is not this host's, so the host is not called added."""
        nb = world["nb"]

        def cabled_now(endpoint, _payload):
            if endpoint == "dcim/mac-addresses":
                nb.seed("dcim/cables", {"id": 90, "a_terminations": [
                    {"object_type": "dcim.interface", "object_id": 103}], "b_terminations": [
                    {"object_type": "dcim.interface", "object_id": 105}]})
            return False
        nb.fail_post = cabled_now
        row = confirm(preview()[0])["rows"][0]
        assert not row["ok"] and row["left"] == ""
        assert ("edge1 GigabitEthernet1/0/3 is already cabled to edge1 GigabitEthernet1/0/5 "
                "(cable #90), so no cable is made") in row["error"], row["error"]
        assert [d["name"] for d in nb.objects("dcim/devices")] == ["edge1"]
        assert [c["id"] for c in nb.objects("dcim/cables")] == [90]

    def test_what_could_not_be_removed_is_named(self, world, monkeypatch):
        nb = world["nb"]
        nb.fail_post = lambda e, p: e == "dcim/cables"
        monkeypatch.setattr("modules.netbox_client._nb_delete", lambda *a: False)
        row = confirm(preview()[0])["rows"][0]
        assert row["left"].startswith("part of host-020000000009 is still in NetBox (device ")


class TestAMovedHost:
    def test_its_cable_moves_and_its_record_before_is_kept(self, world):
        confirm(preview()[0])
        world["endpoints"] = [seen(port="GigabitEthernet1/0/5")]
        job, c = preview(MAC)
        assert (c["move"]["was"], c["move"]["at"]) == ("edge1 GigabitEthernet1/0/3",
                                                       "edge1 GigabitEthernet1/0/5")
        nb = world["nb"]
        posts = len(nb.posts)
        assert confirm(job)["state_card"] == "imported"
        assert len(nb.posts) == posts
        assert nb.objects("dcim/cables")[0]["a_terminations"] == [
            {"object_type": "dcim.interface", "object_id": 105}]
        assert [r["name"] for r in O.read(NET)["found"]["known"]] == ["host-020000000009"]

    def test_one_back_where_netbox_has_it_is_refused(self, world):
        confirm(preview()[0])
        _job, c = preview(MAC)
        assert c["state_card"] == "refused"
        assert c["error"] == f"{MAC} is not on another port than NetBox has"
