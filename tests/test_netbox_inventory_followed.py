"""What a NetBox network's inventory changes, kept where Mercury reads it.

A password rotated on a device of a NetBox network is recorded in the credential store, which
is where that network's logins are resolved (C1876: the devices.csv write was refused after the
device had taken the password, and the staged file was left its only copy). A device renamed in
NetBox is found by its NetBox id whatever its manifest key (C1878), and what the inventory
changed in the manifest is committed there and then, once (C1468), so an operation that needs a
clean repository is not refused.

The store, the inventory, the manifest and the commits are the real ones; NetBox's answer and
the device are not.
"""

import json

import pytest

from modules import credentials, inventory
from modules.device import decrypt_field, load_saved_devices
from modules.inventory import netbox_source
from modules.inventory.source_config import SOURCE_NETBOX
from modules.nsot import credential_rotation as cr
from modules.nsot import manifest as M
from modules.nsot import repo as R

NET = "NetBoxList"
NEW = "New-Value-For-Edge1-77"


def _raw(name, ip="192.0.2.12", nb_id=42, platform="cisco-ios-xe", family=4):
    return {"id": nb_id, "name": name,
            f"primary_ip{family}": {"address": f"{ip}/{24 if family == 4 else 64}"},
            "platform": {"slug": platform}, "role": {"slug": "router"},
            "site": {"slug": "lab", "name": "Lab"}, "status": {"value": "active"}}


@pytest.fixture
def net(tmp_path, monkeypatch, intent_matches):
    """A NetBox network with one device saved, and what NetBox answers (``net["rows"]``)."""
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
    monkeypatch.setattr("modules.device.LISTS_DIR", str(tmp_path), raising=False)
    monkeypatch.setattr(credentials, "_FILE", str(tmp_path / "creds.json"))
    credentials.save_profile("default", "admin", "profile-password", "profile-enable")
    folder = tmp_path / "netboxlist"
    folder.mkdir()
    (folder / "source.json").write_text(json.dumps({"source": SOURCE_NETBOX}), encoding="utf-8")
    monkeypatch.setattr("modules.device._load_device_lists_config",
                        lambda: {"current_list": NET, "lists": {NET: "netboxlist"}})
    monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
    state = {"rows": [_raw("edge1")], "csv": str(folder / "devices.csv"),
             "repo": str(folder / "config_repo"), "asked": []}
    monkeypatch.setattr(netbox_source, "fetch_netbox_devices", lambda f: (
        state["asked"].append(1) or {"ok": True, "devices": list(state["rows"])}))
    inventory.invalidate()
    yield state
    # C4732: a read here starts a background refresh (`inventory.refresh_async`) that outlived
    # its test: still running after the next test pointed LISTS_DIR at its own folder, it made
    # this network's folder there (`config.get_list_data_dir` creates it), and that test's
    # mkdir above failed (CI #3115, test g, FileExistsError). Each test's refreshes end with it.
    # A refresh here asks a stub and writes two small files (milliseconds); 5 s bounds it.
    import threading
    for t in threading.enumerate():
        if t.name == f"inventory-refresh-{NET}":
            t.join(5)
            assert not t.is_alive(), f"{t.name} still running 5 s after its test ended"
    inventory.invalidate()


def _saved(net, name="edge1", nb_id=42, identity="", ip="192.0.2.12"):
    """*name* saved in the repository, its manifest keyed *identity* (else its NetBox id)."""
    got = R.save_golden(NET, [R.GoldenItem(
        name, f"hostname {name}\n", ip, netbox_id=nb_id, platform="cisco_iosxe",
        identity=identity)] if identity else [R.GoldenItem(
            name, f"hostname {name}\n", ip, netbox_id=nb_id, platform="cisco_iosxe")],
        allow_new=True)
    assert got["ok"], got
    return got


def _rekey(net, old, new):
    """The entry *old* recorded under *new*, committed, as a device onboarded before its
    network moved to NetBox is."""
    with M.lock(net["repo"]):
        data = M.load_for_write(net["repo"])
        data["devices"][new] = data["devices"].pop(old)
        M.save(net["repo"], data)
    assert R.save_manifest(NET, "rekeyed", actor="t", source="test")["commit"]


def _head(net, fmt="%H"):
    return R.git(net["repo"], "log", "-1", f"--format={fmt}")[1].strip()


def _clean(net):
    return R.git(net["repo"], "status", "--porcelain")[1].strip() == ""


def _entry(net):
    (entry,) = M.load(net["repo"])["devices"].values()
    return entry


def _login(net):
    (row,) = load_saved_devices(net["csv"])
    return row["username"], decrypt_field(row["password"]), decrypt_field(row["secret"])


class TestARotatedPasswordIsKept:
    @pytest.mark.parametrize("family, ip", [(4, "192.0.2.12"), (6, "2001:db8::12")])
    def test_it_is_the_devices_login_at_once(self, net, family, ip):
        net["rows"] = [_raw("edge1", ip=ip, family=family)]
        inventory.refresh_list(NET)
        _saved(net, ip=ip)
        (device,) = load_saved_devices(net["csv"])
        assert _login(net)[1] == "profile-password"
        asked = len(net["asked"])
        got = cr._commit(NET, net["repo"], "edge1", device, "admin", 15, NEW, "", "", "t")
        assert got["ok"], got
        assert _login(net)[:2] == ("admin", NEW)
        assert len(net["asked"]) == asked, "the next read waited for NetBox to be asked again"
        assert credentials.resolve(ip)["source"] == "device-override"
        assert NEW not in json.dumps(got)

    def test_recover_records_a_staged_password_the_device_holds(self, net, monkeypatch):
        inventory.refresh_list(NET)
        _saved(net)
        monkeypatch.setattr(cr, "record_outcome", lambda *a, **k: None)
        cr.stage_plaintext(net["repo"], "edge1", NEW)
        out = cr.recover_staged(NET, "edge1", actor="op", via="test", verify=lambda *a, **k: {
            "ok": True, "attempted": True, "config": "username admin privilege 15 secret 9 $9$a"})
        assert out["state"] == cr.ROTATED_PENDING_PERSIST, out
        assert _login(net)[1] == NEW
        assert not cr.staged_plaintext(net["repo"], "edge1")

    def test_an_enable_secret_of_its_own_is_kept(self, net):
        inventory.refresh_list(NET)
        _saved(net)
        (device,) = load_saved_devices(net["csv"])
        cr._commit(NET, net["repo"], "edge1", device, "admin", 15, NEW, "", "", "t")
        assert _login(net)[2] == "profile-enable"

    def test_a_copy_of_the_old_password_is_not(self, net):
        credentials.save_profile("default", "admin", "profile-password", "profile-password")
        inventory.refresh_list(NET)
        _saved(net)
        (device,) = load_saved_devices(net["csv"])
        cr._commit(NET, net["repo"], "edge1", device, "admin", 15, NEW, "", "", "t")
        assert _login(net)[2] == ""

    def test_the_preview_says_where_it_is_kept(self, net):
        assert cr.consumer_report("edge1", "192.0.2.12", NET)[0]["where"] == (
            "this device's own login on Credentials")
        assert "devices.csv" in cr.consumer_report("edge1", "192.0.2.12")[0]["where"]

    def test_a_profile_edited_by_another_process_is_the_next_reads(self, net):
        """The edit reaches this process as a changed file and nothing else."""
        inventory.refresh_list(NET)
        asked = len(net["asked"])
        credentials.save_profile("default", "admin", "edited-elsewhere", "")
        assert _login(net)[1] == "edited-elsewhere"
        assert len(net["asked"]) == asked

    def test_an_unchanged_store_resolves_nothing_again(self, net, monkeypatch):
        inventory.refresh_list(NET)
        monkeypatch.setattr(credentials, "resolve", lambda *a, **k: pytest.fail("resolved again"))
        assert _login(net)[1] == "profile-password"


class TestARenameInNetBoxIsFollowed:
    def test_it_is_committed_as_mercury_and_only_once(self, net):
        _saved(net)
        net["rows"] = [_raw("edge1-core")]
        inventory.refresh_list(NET)
        assert _entry(net)["pending_rename"]["to"] == "edge1-core"
        assert _clean(net)
        assert _head(net, "%s") == "inventory: edge1 renamed to edge1-core"
        assert {"Actor: Mercury", "Source: inventory"} <= set(_head(net, "%B").splitlines())
        head = _head(net)
        inventory.refresh_list(NET)
        assert _head(net) == head and _clean(net)

    def test_a_device_keyed_by_its_uid_is_found_by_its_netbox_id(self, net):
        _saved(net)
        _rekey(net, "nb:42", "uid:kept")
        net["rows"] = [_raw("edge1-core")]
        inventory.refresh_list(NET)
        assert _entry(net)["pending_rename"]["to"] == "edge1-core"

    def test_a_name_put_back_withdraws_the_rename(self, net):
        """Left pending, the next save moved the golden to a name no device has."""
        _saved(net)
        net["rows"] = [_raw("edge1-core")]
        inventory.refresh_list(NET)
        net["rows"] = [_raw("edge1")]
        inventory.refresh_list(NET)
        assert not _entry(net)["pending_rename"] and _clean(net)
        R.save_golden(NET, [R.GoldenItem("edge1", "hostname edge1\nip routing\n", "192.0.2.12",
                                         netbox_id=42, platform="cisco_iosxe")])
        assert _entry(net)["golden"].endswith("edge1.cfg")

    def test_two_entries_recording_one_id_answer_none(self, net, caplog):
        _saved(net)
        devices = {"uid:a": {"name": "edge1", "netbox_id": 42},
                   "uid:b": {"name": "edge2", "netbox_id": 42}}
        assert M.find_by_netbox_id(net["repo"], 42, devices) == (None, None)
        assert "2 entries record NetBox device 42" in caplog.text
        devices["uid:b"]["netbox_id"] = 7
        assert M.find_by_netbox_id(net["repo"], 42, devices)[0] == "uid:a"

    def test_a_save_after_the_name_and_address_both_changed_finds_the_device(self, net):
        _saved(net)
        _rekey(net, "nb:42", "uid:kept")
        item = R.GoldenItem("edge1-core", "x", "192.0.2.99", netbox_id=42)
        assert R.resolve_identity(net["repo"], item) == "uid:kept"


class TestAnotherRunsChangeIsNotCommitted:
    def test_its_own_commit_carries_both(self, net):
        _saved(net)
        with M.lock(net["repo"]):
            data = M.load_for_write(net["repo"])
            data["devices"]["uid:other"] = {"name": "web1", "netbox_id": 9}
            M.save(net["repo"], data)
        head = _head(net)
        net["rows"] = [_raw("edge1-core")]
        inventory.refresh_list(NET)
        assert _head(net) == head
        assert M.load(net["repo"])["devices"]["nb:42"]["pending_rename"]["to"] == "edge1-core"

    def test_a_commit_that_fails_is_said_and_costs_no_refresh(self, net, monkeypatch, caplog):
        _saved(net)
        monkeypatch.setattr(R, "_commit_paths", lambda *a, **k: {"ok": False, "error": "planted"})
        net["rows"] = [_raw("edge1-core")]
        assert inventory.refresh_list(NET)["ok"]
        assert "NOT committed: planted" in caplog.text


class TestAPlatformCorrectedInALocalList:
    def test_it_is_committed_with_the_inventory(self, net, tmp_path):
        """The local counterpart: a row removed is when a local list's manifest follows it."""
        from modules.device import delete_device, write_devices_csv

        (tmp_path / "netboxlist" / "source.json").unlink()
        _saved(net)
        row = {"hostname": "edge1", "ip": "192.0.2.12", "device_type": "cisco_ios",
               "platform": "cisco_ios"}
        write_devices_csv([row, dict(row, hostname="web1", ip="192.0.2.13"),
                           dict(row, hostname="web2", ip="192.0.2.14")], net["csv"])
        delete_device("192.0.2.13", net["csv"])
        assert _entry(net)["platform"] == "cisco_ios"
        assert _clean(net) and _head(net, "%s") == "inventory: edge1 is cisco_ios"
        head = _head(net)
        delete_device("192.0.2.14", net["csv"])
        assert _head(net) == head
