"""C1529: Retire deletes the cables Mercury made on the retired record, so their far ports take
the new device's cable, and names each cable it leaves.

Read 2026-10-22 ~01:1x UTC (Lab 8's run, h3): NetBox's cable 12 still joined r4 Gi5 to
``r6-retired-22`` Gi2 after the retirement, and Lab 8's import made no r4 Gi5 to r6 Gi2 cable
for the new r6: the import makes a cable only where neither end holds one. Retire's NetBox step
now, with writes on: deletes each cable on the record's ports that Mercury made (its delete
rule: tagged ``nmas-managed`` AND in its created-object record), through the write gate, and
reads back that none is left; a cable Mercury did not make is named in what Retire does not do,
kept. A console cable is the console step's (C1553), never this step's.

Driven through the same fake NetBox and r5's real config as the address tests
(tests/test_retire_frees_addresses.py), the fake answering ``dcim/cables/?device_id=`` as NetBox
does (a cable with a termination on any of the device's ports).
"""

import pytest

import modules.nsot.retire as RT
from tests.test_retire_gaps import _pending, _retire, nb  # noqa: F401  (the fixture)
from tests.test_retire import world  # noqa: F401  (the fixture nb needs)

MANAGED = [{"id": 900, "slug": "nmas-managed", "name": "nmas-managed"}]


@pytest.fixture
def cabled(nb, tmp_path, monkeypatch):  # noqa: F811
    """Device 9 (r5) cabled to r4 twice: Gi2 to r4's Gi5 by a cable Mercury made (tagged and
    recorded, labelled L6), Gi3 to r4's Gi6 by one a person made (neither); and its console
    port cabled to a console server's port. The created-object and modification records are
    this test's own."""
    from modules import netbox_guard
    monkeypatch.setattr(netbox_guard, "_CREATED_IDS_FILE", str(tmp_path / "created.json"))
    monkeypatch.setattr(netbox_guard, "_MODIFIED_FILE", str(tmp_path / "modified.json"))
    fake = nb["fake"]
    far = fake.seed("dcim/devices", {"name": "r4", "status": {"value": "active"}})
    cons = fake.seed("dcim/devices", {"name": "cs1", "status": {"value": "active"}})

    def port(dev, name, endpoint="dcim/interfaces"):
        return fake.seed(endpoint, {"name": name, "device": {"id": dev}})

    def cable(a, b, a_type="dcim.interface", b_type="dcim.interface", **kw):
        return fake.seed("dcim/cables", dict(
            {"a_terminations": [{"object_type": a_type, "object_id": a["id"]}],
             "b_terminations": [{"object_type": b_type, "object_id": b["id"]}],
             "status": "connected"}, **kw))

    mine = cable(port(9, "GigabitEthernet2"), port(far["id"], "GigabitEthernet5"),
                 label="L6", tags=MANAGED)
    theirs = cable(port(9, "GigabitEthernet3"), port(far["id"], "GigabitEthernet6"))
    console = cable(port(9, "con0", "dcim/console-ports"),
                    port(cons["id"], "line 1", "dcim/console-server-ports"),
                    a_type="dcim.consoleport", b_type="dcim.consoleserverport")
    netbox_guard.record_created("Lab", "dcim/cables", mine["id"], "L6")
    return dict(nb, mine=mine, theirs=theirs, console=console, far=far)


def _step(p):
    return next(s["what"] for s in p["steps"] if s["key"] == "netbox_record")


class TestThePreviewNamesEachCable:
    def test_mercurys_is_deleted_and_the_other_named_as_kept(self, cabled):
        p = RT.plan("Lab", "r5", "left management")
        assert p["ok"], p["refusals"]
        what = _step(p)
        assert "delete the cable(s) Mercury made on it (cable L6 (" in what, what
        assert "GigabitEthernet5" in what and "GigabitEthernet2" in what
        assert "GigabitEthernet6" not in what, "a cable Mercury did not make is not deleted"
        kept = [n for n in p["not_doing"] if "stay on NetBox device 9" in n]
        assert len(kept) == 1 and f"cable #{cabled['theirs']['id']}" in kept[0], p["not_doing"]
        assert "GigabitEthernet6" in kept[0] and "removed in NetBox" in kept[0]
        assert "netbox_record" in _pending(p)

    def test_a_console_cable_is_left_to_the_console_step(self, cabled):
        got = RT._netbox_cable_facts("Lab", 9)
        ids = [c["id"] for c in got["delete"] + got["keep"]]
        assert ids == [cabled["mine"]["id"], cabled["theirs"]["id"]], got

    def test_a_cable_that_appears_after_the_preview_moves_the_hash(self, cabled):
        before = RT.plan("Lab", "r5", "left management")["hash"]
        fake = cabled["fake"]
        a = fake.seed("dcim/interfaces", {"name": "GigabitEthernet4", "device": {"id": 9}})
        b = fake.seed("dcim/interfaces", {"name": "GigabitEthernet7",
                                          "device": {"id": cabled["far"]["id"]}})
        fake.seed("dcim/cables", {
            "a_terminations": [{"object_type": "dcim.interface", "object_id": a["id"]}],
            "b_terminations": [{"object_type": "dcim.interface", "object_id": b["id"]}],
            "status": "connected"})
        assert RT.plan("Lab", "r5", "left management")["hash"] != before

    def test_unreadable_cables_refuse_never_none(self, cabled, monkeypatch):
        def broken(list_name, nb_id):
            raise RuntimeError("HTTP 500")
        monkeypatch.setattr(RT, "_netbox_cable_facts", broken)
        p = RT.plan("Lab", "r5", "left management")
        assert p["ok"] is False and "HTTP 500" in p["refused_by"]["netbox_record"]
        assert "cables could not be read" in p["refused_by"]["netbox_record"]


class TestTheApply:
    def test_mercurys_is_deleted_and_the_far_port_freed(self, cabled):
        from modules import netbox_guard
        from modules.netbox_client import _nb_get
        fake = cabled["fake"]
        out = _retire(RT.plan("Lab", "r5", "left management"))
        assert out["ok"], out
        assert ("dcim/cables", cabled["mine"]["id"]) in fake.deletes
        assert ("dcim/cables", cabled["theirs"]["id"]) not in fake.deletes
        left = _nb_get(fake, "http://127.0.0.1:9", "dcim/cables/", device_id=9)
        assert sorted(c["id"] for c in left) == sorted(
            [cabled["theirs"]["id"], cabled["console"]["id"]]), left
        far = _nb_get(fake, "http://127.0.0.1:9", "dcim/cables/",
                      device_id=cabled["far"]["id"])
        assert [c["id"] for c in far] == [cabled["theirs"]["id"]], "r4's Gi5 is free"
        assert not netbox_guard.was_created_by_nmas("Lab", "dcim/cables",
                                                    cabled["mine"]["id"])

    def test_a_delete_netbox_refused_stops_naming_the_cable(self, cabled):
        fake = cabled["fake"]
        fake.refuse_delete.add(("dcim/cables", cabled["mine"]["id"]))
        out = _retire(RT.plan("Lab", "r5", "left management"))
        assert out["ok"] is False and out["failed_at"] == "netbox_record", out
        assert "cable L6" in out["error"] and "was not deleted" in out["error"], out["error"]

    def test_a_device_with_no_cable_deletes_none(self, nb):  # noqa: F811
        """The control: no cable on the record, and no cable delete is sent."""
        out = _retire(RT.plan("Lab", "r5", "left management"))
        assert out["ok"], out
        assert not [d for d in nb["fake"].deletes if d[0] == "dcim/cables"]


class TestTheImportNamesAPortCabledElsewhere:
    """The import's half (C1529): `_ensure_cable` looked a link's cable up by either end and
    took any cable it found as the link's, so a port still cabled to a retired record read as
    cabled to the new device, and nothing said why no cable joined them. A cable found is the
    link's only when it joins both ports; one going elsewhere is named, never counted."""

    BASE = "http://127.0.0.1:9"

    def _world(self):
        from tests.fake_netbox import FakeNetBox
        fake = FakeNetBox()
        edge = fake.seed("dcim/devices", {"name": "edge1", "status": {"value": "active"}})
        new = fake.seed("dcim/devices", {"name": "r6", "status": {"value": "active"}})
        old = fake.seed("dcim/devices", {"name": "r6-retired-22",
                                         "status": {"value": "decommissioning"}})
        gi3 = fake.seed("dcim/interfaces", {"name": "GigabitEthernet3",
                                            "device": {"id": edge["id"]}})
        new_gi2 = fake.seed("dcim/interfaces", {"name": "GigabitEthernet2",
                                                "device": {"id": new["id"]}})
        old_gi2 = fake.seed("dcim/interfaces", {"name": "GigabitEthernet2",
                                                "device": {"id": old["id"]}})
        kept = fake.seed("dcim/cables", {
            "a_terminations": [{"object_type": "dcim.interface", "object_id": gi3["id"]}],
            "b_terminations": [{"object_type": "dcim.interface", "object_id": old_gi2["id"]}],
            "status": "connected", "label": "L6"})
        return fake, dict(edge=edge, new=new, old=old, gi3=gi3, new_gi2=new_gi2, kept=kept)

    def test_a_port_cabled_to_a_retired_record_is_named_and_no_cable_made(self):
        from modules import netbox_client as NC
        fake, w = self._world()
        with pytest.raises(NC.CabledElsewhere) as got:
            NC._ensure_cable(fake, self.BASE, "interface", w["gi3"]["id"], "interface",
                             w["new_gi2"]["id"])
        words = str(got.value)
        assert words.startswith("edge1 GigabitEthernet3 is already cabled to r6-retired-22 "
                                "GigabitEthernet2 (cable L6)"), words
        assert f"r6-retired-22 (NetBox device {w['old']['id']}) is Decommissioning" in words
        assert fake.posts == [], "no cable is made"

    def test_a_retired_record_s_cable_mercury_made_names_remove(self, tmp_path, monkeypatch):
        """Retired before Retire deleted cables, Mercury's cable is one the NetBox page's
        Remove from NetBox… takes away; the words say so, not that Mercury did not make it."""
        from modules import netbox_client as NC
        from modules import netbox_guard
        monkeypatch.setattr(netbox_guard, "_CREATED_IDS_FILE", str(tmp_path / "created.json"))
        fake, w = self._world()
        fake.store["dcim/cables"][0]["tags"] = MANAGED
        netbox_guard.record_created("Lab", "dcim/cables", w["kept"]["id"], "L6")
        with netbox_guard.for_list("Lab"), pytest.raises(NC.CabledElsewhere) as got:
            NC._ensure_cable(fake, self.BASE, "interface", w["gi3"]["id"], "interface",
                             w["new_gi2"]["id"])
        assert "Remove from NetBox… on the NetBox page" in str(got.value), got.value
        assert "not Mercury's to delete" not in str(got.value)

    def test_the_link_s_own_cable_is_still_found_from_either_end(self):
        from modules import netbox_client as NC
        fake, w = self._world()
        fake.store["dcim/cables"][0]["b_terminations"] = [
            {"object_type": "dcim.interface", "object_id": w["new_gi2"]["id"]}]
        for a, b in ((w["gi3"], w["new_gi2"]), (w["new_gi2"], w["gi3"])):
            got = NC._ensure_cable(fake, self.BASE, "interface", a["id"], "interface", b["id"])
            assert got["id"] == w["kept"]["id"], got
        assert fake.posts == []

    def test_the_lldp_pass_lists_it_as_not_made_with_why(self, monkeypatch):
        from modules import netbox_client as NC
        fake, w = self._world()
        link = {"a": "edge1", "port_a": "Gi3", "b": "r6", "port_b": "Gi2"}
        monkeypatch.setattr(NC, "stored_lldp_links", lambda name: {
            "value_at": 1, "error": "", "links": [link], "managed": {}})
        monkeypatch.setattr(NC, "lldp_cable_plan", lambda links, managed, reg: ([link], []))
        monkeypatch.setattr(NC, "_committed_manifest", lambda name: (
            {"devices": {"uid:r6": {"name": "r6", "netbox_id": w["new"]["id"]}}}, ""))
        registry = {"edge1": {"nb_iface_map": {"Gi3": w["gi3"]["id"]}}}
        stats = {}
        NC._drain_write_failures()
        out = NC._lldp_cable_pass(fake, self.BASE, "probe", None, registry, stats)
        assert out["cabled"] == [] and stats.get("cables_synced", 0) == 0, (out, stats)
        (missed,) = out["not_made"]
        assert "r6-retired-22" in missed["why"] and "Decommissioning" in missed["why"], missed
        # Recorded as the CDP pass records it, so the sync is partial for edge1, saying why.
        (failed,) = NC._drain_write_failures()
        assert (failed["device"], failed["error"]) == ("edge1", missed["why"][:300]), failed
