"""C1879: a network moved between its own list and NetBox takes its devices' logins with it.

Through the real app's Inventory source card, on a temporary store: the preview says how each
device would sign in, Save moves the logins, and `load_saved_devices`, which every session's
login comes from, is asked afterwards. Only NetBox's answer is not real.
"""

import json
import re
from html import unescape

import pytest

from modules import credentials, inventory
from modules.device import decrypt_field, load_saved_devices
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

PATH = "/v2/settings/network/Branch/source"
TO_NETBOX = {"source": "netbox", "filter_site": "lab", "credential_list": "",
             "refresh_interval": "300"}
TO_LIST = {"source": "local", "refresh_interval": "300"}


def _nb(name, ip, nb_id):
    family = 6 if ":" in ip else 4
    return {"id": nb_id, "name": name,
            f"primary_ip{family}": {"address": f"{ip}/{64 if family == 6 else 24}"},
            "platform": {"slug": "cisco-ios-xe"}, "role": {"slug": "router"},
            "site": {"slug": "lab", "name": "Lab"}, "status": {"value": "active"}}


def _row(name, ip, password="", secret=""):
    from modules.device import fernet

    def seal(v):
        return fernet.encrypt(v.encode()).decode()
    return {"hostname": name, "ip": ip, "device_type": "cisco_xe", "username": "admin",
            "password": seal(password), "secret": seal(secret), "role": "router"}


@pytest.fixture
def branch(networks, monkeypatch):
    """Branch, a local list of four: two with logins of their own (one IPv6), one whose row
    holds none, one NetBox does not return; NetBox also returns a device the list never had."""
    from modules.device import write_devices_csv

    monkeypatch.setattr(credentials, "_FILE", str(networks["dir"] / "creds.json"))
    credentials.save_profile("default", "admin", "shared-password", "")
    path = str(networks["dir"] / "lists" / "branch" / "devices.csv")
    write_devices_csv([_row("edge1", "192.0.2.11", "edge1-own", "edge1-enable"),
                       _row("edge2", "2001:db8::12", "edge2-own", "edge2-own"),
                       _row("edge3", "192.0.2.13"),
                       _row("edge4", "192.0.2.14", "edge4-own")], path)
    returned = [_nb("edge1", "192.0.2.11", 1), _nb("edge2", "2001:db8::12", 2),
                _nb("edge3", "192.0.2.13", 3), _nb("web1", "192.0.2.20", 9)]
    monkeypatch.setattr("modules.inventory.netbox_source.fetch_netbox_devices",
                        lambda f: {"ok": True, "devices": [dict(d) for d in returned]})
    monkeypatch.setattr("modules.inventory.refresh_async", lambda name: None)
    inventory.invalidate()
    yield dict(networks, path=path)
    inventory.invalidate()


def _carry():
    from modules import login_carry
    return login_carry


def _press(n, path, data):
    r = n["client"].post(path, data=data, headers={"HX-Request": "true"})
    return r, unescape(re.sub(r"\s+", " ", r.get_data(as_text=True)))


def _move(n, to):
    """Preview, then Save the source with the fields the preview's own form carries."""
    _r, pv = _press(n, PATH + "/preview", to)
    form = dict(re.findall(r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"', pv))
    r, html = _press(n, PATH, form)
    return r, html, pv


def _logins(n):
    return {d["hostname"]: (decrypt_field(d["password"]), decrypt_field(d["secret"]))
            for d in load_saved_devices(n["path"])}


def _store():
    with open(credentials._FILE, encoding="utf-8") as fh:
        return fh.read()


def _to_netbox(n):
    r, html, pv = _move(n, TO_NETBOX)
    assert r.status_code == 200 and "Saved:" in html, html
    assert inventory.refresh_list("Branch")["ok"]
    return pv


class TestTheMoveToNetBox:
    def test_each_device_signs_in_as_before(self, branch):
        _to_netbox(branch)
        assert _logins(branch) == {"edge1": ("edge1-own", "edge1-enable"),
                                   "edge2": ("edge2-own", ""),
                                   "edge3": ("shared-password", ""),
                                   "web1": ("shared-password", "")}

    def test_the_preview_says_how_and_writes_nothing(self, branch):
        before = _store()
        _r, pv = _press(branch, PATH + "/preview", TO_NETBOX)
        assert ("They would sign in with: <strong>the default profile</strong> (2), "
                "<strong>the login this list holds for them</strong> (2).") in pv
        assert re.search(r"the login this list holds for them</td><td>edge1, edge2</td>", pv)
        assert "1 login not moved" in pv and "its row holds no login" in pv
        assert "1 of this list's devices is not at its address" in pv and ">edge4<" in pv
        assert _store() == before
        assert "-own" not in pv and "shared-password" not in pv

    def test_a_stale_login_on_credentials_is_replaced_and_named(self, branch):
        credentials.set_device_override("192.0.2.11", "admin", "left-by-onboarding", "")
        pv = _to_netbox(branch)
        assert "1 other login on Credentials replaced by this list's" in pv
        assert _logins(branch)["edge1"][0] == "edge1-own"

    def test_an_address_another_netbox_network_uses_is_left(self, branch, monkeypatch):
        monkeypatch.setattr(inventory, "cached_rows", lambda name: [
            {"hostname": "core9", "ip": "192.0.2.11"}] if name == "Remote" else [])
        _r, pv = _press(branch, PATH + "/preview", TO_NETBOX)
        assert "Remote's core9 uses the same address" in pv
        _move(branch, TO_NETBOX)
        assert not credentials.has_device_override("192.0.2.11")
        assert credentials.has_device_override("2001:db8::12")

    def test_the_record_names_the_devices_and_no_value(self, branch):
        _to_netbox(branch)
        text = (branch["dir"] / "settings_record.jsonl").read_text()
        assert json.loads(text.splitlines()[-1])["logins_moved"] == ["edge1", "edge2", "edge4"]
        assert "-own" not in text


class TestTheMoveBack:
    def test_a_password_rotated_meanwhile_comes_back(self, branch):
        _to_netbox(branch)
        credentials.set_device_override("192.0.2.11", "admin", "rotated-since", "edge1-enable")
        r, html, pv = _move(branch, TO_LIST)
        assert r.status_code == 200 and "Saved:" in html, html
        assert "1 login changed since this list was last used, copied into it" in pv
        got = _logins(branch)
        assert got["edge1"] == ("rotated-since", "edge1-enable")
        assert got["edge2"] == ("edge2-own", "edge2-own"), "a row nothing newer is held for"
        assert got["edge4"] == ("edge4-own", "")

    def test_there_and_back_and_there_again_needs_nothing_cleared(self, branch):
        _to_netbox(branch)
        _move(branch, TO_LIST)
        from modules.device import write_devices_csv
        rows = load_saved_devices(branch["path"])
        rows[0].update(_row("edge1", "192.0.2.11", "rotated-in-the-list"))
        write_devices_csv(rows, branch["path"])
        _to_netbox(branch)
        assert _logins(branch)["edge1"][0] == "rotated-in-the-list"


class TestItIsBoundAndUndone:
    def test_a_login_that_changed_since_the_preview_refuses(self, branch):
        _r, pv = _press(branch, PATH + "/preview", TO_NETBOX)
        form = dict(re.findall(r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"', pv))
        credentials.set_device_override("192.0.2.11", "admin", "changed-meanwhile", "")
        r, html = _press(branch, PATH, form)
        assert r.status_code == 409 and "a device's login changed since the preview" in html
        assert credentials.resolve("192.0.2.11")["password"] == "changed-meanwhile"

    @pytest.mark.parametrize("to, write", [(TO_NETBOX, "modules.credentials.set_device_overrides"),
                                           (TO_LIST, "modules.device.write_devices_csv")])
    def test_logins_that_cannot_move_leave_the_source_as_it_was(self, branch, monkeypatch, to,
                                                                write):
        """The write of the place they go to does nothing: each login is missed on reading it
        back, and the source is put back."""
        from modules.inventory.source_config import get_source

        if to is TO_LIST:
            _to_netbox(branch)
            credentials.set_device_override("192.0.2.11", "admin", "rotated-since", "")
        was = get_source("Branch")
        monkeypatch.setattr(write, lambda *a, **k: {"ok": True})
        r, html, _pv = _move(branch, to)
        assert r.status_code == 409 and "the source was put back" in html and "edge1" in html
        assert get_source("Branch") == was

    def test_a_change_of_filters_alone_moves_no_login(self, branch):
        """A password changed on Credentials since the move stays, and the change is saved."""
        _to_netbox(branch)
        credentials.set_device_override("192.0.2.11", "admin", "rotated-since", "")
        before = _store()
        r, html, pv = _move(branch, dict(TO_NETBOX, refresh_interval="600"))
        assert r.status_code == 200 and "Saved:" in html, html
        assert "They would sign in with" not in pv and _store() == before
        text = (branch["dir"] / "settings_record.jsonl").read_text()
        assert json.loads(text.splitlines()[-1])["logins_moved"] == []

    def test_a_write_that_did_not_land_is_caught(self, branch, monkeypatch):
        monkeypatch.setattr(credentials, "set_device_overrides", lambda logins: {"ok": True})
        with pytest.raises(_carry().NotCarried, match="edge1, edge2, edge4"):
            _carry().apply("Branch", "netbox")
