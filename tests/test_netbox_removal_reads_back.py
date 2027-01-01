"""C150: after a NetBox removal, NetBox is read again, so what went is a reading, not an answer.

The removal's result said of itself "nothing re-reads NetBox after the removal": R2b's preview
named 3 objects NetBox would take by cascade, the result counted 8 deletes accepted, and nothing
checked that the cascade took what it said. Now the confirmed preview's cascade (`taken`) is
carried to the apply, and after the deletes each object deleted and each one named is read by
id: gone, still there, or not read (C130's three states). The record keeps it and the result
draws it: never green with an object still there, and the limit (a cascade beyond the measured
relationships is not seen by a read by id) stated.

Driven through the real `remove_list_from_netbox` against `FakeNetBox`, which does not cascade:
an address named as taken with its interface stays, which is exactly a cascade that did not
happen. Through `netbox_ops.remove` for the carried cascade, and `netbox_removal_result` for
what is drawn.
"""

import pytest

from tests.fake_netbox import FakeNetBox, FakeResponse

LIST = "probe-c150"


class _NetBox(FakeNetBox):
    """Answers 204 to a delete of an id in `sticky` and keeps the object (a delete NetBox
    accepted that did not land), and 500 to a read of an id in `broken`."""

    def __init__(self):
        super().__init__()
        self.sticky, self.broken = set(), set()

    def delete(self, url, timeout=None):
        endpoint, obj_id = self._parse(url)
        if (endpoint, obj_id) in self.sticky:
            self.deletes.append((endpoint, obj_id))
            return FakeResponse({}, 204)
        return super().delete(url, timeout=timeout)

    def get(self, url, params=None, timeout=None):
        endpoint, obj_id = self._parse(url)
        if (endpoint, obj_id) in self.broken:
            return FakeResponse({"detail": "server error"}, 500)
        return super().get(url, params=params, timeout=timeout)


@pytest.fixture
def world(monkeypatch):
    from modules import netbox_guard as guard
    import modules.netbox_client as nbc

    nb = _NetBox()
    monkeypatch.setattr(nbc, "get_netbox_config", lambda: {"url": "http://127.0.0.1:9",
                                                           "token": "t"})
    monkeypatch.setattr(nbc, "_session_from_config", lambda cfg: nb)
    monkeypatch.setattr(nbc, "_managed_tag_ids", {})
    monkeypatch.setattr(guard, "writes_allowed", lambda: True)
    monkeypatch.setattr(guard, "assert_writes_allowed", lambda *a: None)
    tag = [{"slug": guard.MANAGED_TAG_SLUG, "name": guard.MANAGED_TAG}]
    dev = nb.seed("dcim/devices", {"name": "edge1", "tags": tag})
    intf = nb.seed("dcim/interfaces", {"name": "Gi1", "device": {"id": dev["id"]}, "tags": tag})
    addr = nb.seed("ipam/ip-addresses", {"address": "192.0.2.1/24", "tags": [],
                                         "assigned_object_type": "dcim.interface",
                                         "assigned_object_id": intf["id"]})
    v6 = nb.seed("ipam/ip-addresses", {"address": "2001:db8::1/64", "tags": [],
                                       "assigned_object_type": "dcim.interface",
                                       "assigned_object_id": intf["id"]})
    guard.record_created(LIST, "dcim/devices", dev["id"], "edge1")
    guard.record_created(LIST, "dcim/interfaces", intf["id"], "Gi1")
    yield nb, dev, intf, addr, v6
    guard.forget_created(LIST)


def _taken(*objs):
    return [{"endpoint": "ipam/ip-addresses", "id": o["id"], "name": o["address"],
             "via": "dcim/interfaces"} for o in objs]


class TestTheRemovalReadsBack:
    def test_what_it_deleted_is_read_and_gone(self, world):
        from modules.netbox_client import remove_list_from_netbox

        nb, dev, intf, _addr, _v6 = world
        out = remove_list_from_netbox(LIST)
        back = out["read_back"]
        assert {(o["endpoint"], o["id"]) for o in out["deleted"]} == {
            ("dcim/devices", dev["id"]), ("dcim/interfaces", intf["id"])}
        assert back["read"] == 2 and back["gone"] == 2, back
        assert back["still_there"] == [] and back["unreadable"] == []

    def test_a_cascade_that_did_not_happen_is_still_there_both_families(self, world):
        from modules.netbox_client import remove_list_from_netbox

        nb, _dev, _intf, addr, v6 = world
        out = remove_list_from_netbox(LIST, taken=_taken(addr, v6))
        back = out["read_back"]
        assert back["taken"] == 2 and back["read"] == 4, back
        assert {(o["id"], o["as"]) for o in back["still_there"]} == {
            (addr["id"], "taken"), (v6["id"], "taken")}

    def test_a_delete_accepted_that_did_not_land_is_named(self, world):
        from modules.netbox_client import remove_list_from_netbox

        nb, _dev, intf, _addr, _v6 = world
        nb.sticky.add(("dcim/interfaces", intf["id"]))
        out = remove_list_from_netbox(LIST)
        assert [(o["id"], o["as"]) for o in out["read_back"]["still_there"]] == [
            (intf["id"], "deleted")]

    def test_a_failed_read_is_not_gone(self, world):
        from modules.netbox_client import remove_list_from_netbox

        nb, _dev, _intf, addr, _v6 = world
        nb.broken.add(("ipam/ip-addresses", addr["id"]))
        back = remove_list_from_netbox(LIST, taken=_taken(addr))["read_back"]
        assert [o["id"] for o in back["unreadable"]] == [addr["id"]]
        assert "HTTP 500" in back["unreadable"][0]["reason"]
        assert back["gone"] == 2

    def test_a_preview_reads_nothing_back(self, world):
        from modules.netbox_client import remove_list_from_netbox

        assert remove_list_from_netbox(LIST, dry_run=True)["read_back"] is None


class TestTheConfirmCarriesThePreviewsCascade:
    def test_the_apply_is_given_the_recomputed_previews_taken(self, monkeypatch):
        from modules import netbox_ops

        calls = []
        taken = [{"endpoint": "ipam/ip-addresses", "id": 22, "name": "192.0.2.1/24"}]

        def fake_remove(list_name, **kw):
            calls.append(kw)
            if kw.get("dry_run"):
                return {"ok": True, "deleted": [], "cascade": {"taken": taken}}
            return {"ok": True, "deleted": []}

        def fake_authorize(data, operation, list_name, actor=None, recompute=None, **kw):
            recompute()

        monkeypatch.setattr("modules.netbox_client.remove_list_from_netbox", fake_remove)
        monkeypatch.setattr(netbox_ops, "authorize", fake_authorize)
        netbox_ops.remove(LIST, {"token": "x"}, "operator@example.invalid")
        applied = [c for c in calls if not c.get("dry_run")]
        assert len(applied) == 1 and applied[0]["taken"] == taken, calls


class TestTheResultDrawsIt:
    def _row(self, **extra):
        row = {"list": LIST, "ok": True, "actor": "operator@example.invalid", "at": "t",
               "deleted": [{"endpoint": "dcim/devices", "id": 1, "name": "edge1"}],
               "skipped": [], "failed": []}
        row.update(extra)
        return row

    def _back(self, still=(), unread=()):
        return {"read": 3, "deleted": 1, "taken": 2, "gone": 3 - len(still) - len(unread),
                "still_there": list(still), "unreadable": list(unread)}

    def test_all_gone_is_green_and_says_what_was_read(self):
        from modules.preview_confirm import netbox_removal_result

        got = netbox_removal_result(self._row(read_back=self._back()))
        assert got["level"] == "success"
        text = str(got)
        assert "Read back after the removal: 3 objects (1 deleted, 2 the preview said would go " \
               "with them); 3 gone, 0 still there, 0 not read" in text
        assert "nothing re-reads NetBox" not in text

    def test_one_still_there_is_never_green_and_is_named(self):
        from modules.preview_confirm import netbox_removal_result

        still = [{"endpoint": "ipam/ip-addresses", "id": 22, "name": "2001:db8::1/64",
                  "as": "taken"}]
        got = netbox_removal_result(self._row(read_back=self._back(still=still)))
        assert got["level"] == "partial"
        assert "still there" in got["happened"]["summary"]
        assert "ipam/ip-addresses #22 2001:db8::1/64 (taken)" in str(got)

    def test_one_not_read_is_never_green(self):
        from modules.preview_confirm import netbox_removal_result

        unread = [{"endpoint": "ipam/ip-addresses", "id": 22, "name": "192.0.2.1/24",
                   "as": "taken", "reason": "the read failed: HTTP 500"}]
        got = netbox_removal_result(self._row(read_back=self._back(unread=unread)))
        assert got["level"] == "partial"
        assert "not known" in got["happened"]["summary"]

    def test_a_row_recorded_before_the_read_back_is_drawn_as_it_was(self):
        from modules.preview_confirm import netbox_removal_result

        got = netbox_removal_result(self._row())
        assert got["level"] == "success"
        assert "nothing re-reads NetBox after the removal" in str(got)

    def test_the_record_keeps_it(self, monkeypatch):
        from modules import netbox_guard as guard

        back = self._back()
        status = guard.record_removal(LIST, "operator@example.invalid",
                                      {"ok": True, "deleted": [], "read_back": back})
        assert status["row"]["read_back"] == back
        assert "read_back" not in guard.record_removal(
            LIST, "operator@example.invalid", {"ok": True, "deleted": []})["row"]


class TestTheDeviceRemovalReadsBackToo:
    """The per-device removal (Hosts found's undo of a failed host write) reads back what it
    deleted, and one still there makes it incomplete, named by the undo."""

    def test_a_delete_that_did_not_land_is_not_complete(self, world):
        from modules.netbox_client import remove_device_from_netbox

        nb, dev, intf, _addr, _v6 = world
        nb.sticky.add(("dcim/interfaces", intf["id"]))
        out = remove_device_from_netbox(LIST, "edge1", netbox_id=dev["id"])
        assert out["failed"] == [] and out["complete"] is False
        assert [(o["id"], o["as"]) for o in out["read_back"]["still_there"]] == [
            (intf["id"], "deleted")]

    def test_all_gone_is_complete(self, world):
        from modules.netbox_client import remove_device_from_netbox

        _nb, dev, _intf, _addr, _v6 = world
        out = remove_device_from_netbox(LIST, "edge1", netbox_id=dev["id"])
        assert out["complete"] is True and out["read_back"]["gone"] == 2

    def test_the_undo_names_what_is_still_there(self, monkeypatch):
        from modules.nsot import hosts_op

        still = {"endpoint": "dcim/interfaces", "id": 7, "name": "eth0", "as": "deleted"}
        monkeypatch.setattr("modules.netbox_client.remove_device_from_netbox",
                            lambda *a, **k: {"ok": True, "complete": False, "failed": [],
                                             "read_back": {"still_there": [still],
                                                           "unreadable": []}})
        left = hosts_op._undo(LIST, "host1", [5], "operator@example.invalid", "test")
        assert "dcim/interfaces #7 eth0" in left and "device 5" in left
