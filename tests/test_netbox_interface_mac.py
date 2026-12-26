"""C469: the import's interface update never sends a MAC NetBox will drop.

On NetBox 4.2 and later an interface's `mac_address` is read-only (the MAC is an object of its
own, `primary_mac_address`; C2565 read it in NetBox 4.6.9's serializer), so a PATCH of it is
dropped without an error, the held value stays null, and the update sent it again on every sync.
The update now judges the model from the record NetBox returned: an interface carrying
`primary_mac_address` gets no `mac_address` in its update; one without it (the older model,
where the field is writable) still does.
"""

import pytest

from tests.fake_netbox import FakeNetBox

BASE = "http://netbox.example.invalid"
MAC = "52:54:00:12:34:56"


@pytest.fixture(autouse=True)
def _writes_open(monkeypatch):
    """The write gate opened for the fake, so an update REACHES it: with the gate shut every
    case writes nothing and the first would pass for the wrong reason."""
    from modules import netbox_guard
    monkeypatch.setattr(netbox_guard, "assert_writes_allowed", lambda *a, **k: None)
    monkeypatch.setattr(netbox_guard, "record_modified", lambda *a, **k: None)


def _sync(nb, held: dict):
    from modules import netbox_client as nc
    nb.seed("dcim/devices", {"id": 1, "name": "edge1"})
    nb.seed("dcim/interfaces", dict({"name": "GigabitEthernet2", "device": {"id": 1},
                                     "mgmt_only": False, "enabled": True, "description": "",
                                     "type": {"value": "1000base-t"}}, **held))
    return nc._ensure_interface(nb, BASE, device_id=1, name="GigabitEthernet2",
                                description="", mac=MAC, mtu=None, enabled=True,
                                speed_mbps=None)


def test_an_interface_of_the_mac_object_model_is_not_patched_for_its_mac():
    """NetBox 4.2's shape: `mac_address` null (read-only, derived) beside
    `primary_mac_address`; nothing else differs, so the sync sends nothing at all."""
    nb = FakeNetBox()
    _sync(nb, {"mac_address": None, "primary_mac_address": None})
    assert nb.patches == [], nb.patches


def test_an_interface_of_the_older_model_still_gets_its_mac():
    """The control: where `mac_address` is the interface's own field, a different MAC is
    still written."""
    nb = FakeNetBox()
    _sync(nb, {"mac_address": None})
    assert [p[2].get("mac_address") for p in nb.patches] == [MAC.upper()], nb.patches


def test_a_second_sync_of_an_unchanged_interface_sends_nothing():
    """What the row named: every sync PATCHed every interface's MAC. Two syncs of the same
    4.2-model interface send no update between them."""
    nb = FakeNetBox()
    _sync(nb, {"mac_address": None, "primary_mac_address": None})
    from modules import netbox_client as nc
    nc._ensure_interface(nb, BASE, device_id=1, name="GigabitEthernet2", description="",
                         mac=MAC, mtu=None, enabled=True, speed_mbps=None)
    assert nb.patches == [], nb.patches
