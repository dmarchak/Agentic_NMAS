"""C2617: Set management… marks a device observe-only, or managed, from its page's NetBox tab.

The mark (`mercury.management`, `modules/inventory/management.py`) decides whether Mercury may
change a device at all, and setting it was typing in NetBox's own page. Through the real app,
NetBox the in-memory fake, rendering a config context as NetBox does: only when asked
(`include=config_context`), the contexts it assigns merged under the device's own local data.
Branch reads its devices from that NetBox, so the mark in force is the one its inventory holds.
"""

import copy
import re

import pytest

from modules.inventory import management
from tests.fake_netbox import FakeNetBox, FakeResponse
from tests.test_netbox_status import _confirm, _flat, _read_netbox, _wrote_nothing
from tests.test_netbox_v2 import _post, nb  # noqa: F401 (the fixture)
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)


def _merged(under, over):
    out = copy.deepcopy(under)
    for k, v in (over or {}).items():
        out[k] = _merged(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class Rendering(FakeNetBox):
    """NetBox with config contexts: *assigned* is what its contexts give every device."""
    assigned: dict = {}

    def get(self, url, params=None, timeout=None):
        got = super().get(url, params, timeout)
        if "/dcim/devices/" in url and (params or {}).get("include") == "config_context":
            body = got.json()
            for d in body.get("results") or []:
                d["config_context"] = _merged(self.assigned, d.get("local_context_data"))
            return FakeResponse(body, got.status_code)
        return got


@pytest.fixture
def rec(nb, monkeypatch):  # noqa: F811
    import modules.netbox_client as nbc
    from modules import inventory
    from modules.inventory import source_config

    fake = Rendering()
    monkeypatch.setattr(nbc, "_session_from_config", lambda cfg: fake)
    monkeypatch.setattr(nbc, "_managed_tag_ids", {})
    edge = fake.seed("dcim/devices", {
        "name": "edge1", "status": {"value": "active", "label": "Active"},
        "local_context_data": {"mercury": {"note": "kept"}, "ntp": ["192.0.2.5"]},
        "primary_ip4": {"address": "192.0.2.9/24"},
        "platform": {"slug": "cisco-ios", "name": "Cisco IOS"}})
    source_config.save("Branch", {"source": "netbox"})
    assert inventory.refresh_list("Branch")["ok"]
    yield dict(nb, fake=fake, edge=edge)
    inventory.invalidate("Branch")


def _card(networks, mode="observe", device="edge1"):  # noqa: F811
    r, card = _post(networks, "/v2/netbox/preview", {
        "operation": "management", "list": "Branch", "device": device, "mode": mode})
    m = re.search(r'/v2/netbox/job/([0-9a-f]{32})', card)
    if not m:
        return r, None, _flat(card)
    return r, m.group(1), _flat(networks["client"].get(f"/v2/netbox/job/{m.group(1)}")
                                .get_data(as_text=True))


def _refused_a_deploy():
    return management.refusal_for("Branch", "edge1", "a deploy")


def test_the_netbox_tab_offers_it_with_the_mark_now_chosen(networks, rec,  # noqa: F811
                                                           reader_stores_in_tmp):
    def form():
        _read_netbox()
        html = _flat(networks["client"].get("/v2/device/edge1/netbox?list=Branch")
                     .get_data(as_text=True))
        return html.split('name="operation" value="management"')[1].split("</form>")[0]

    drawn = form()
    assert '<option value="manage" selected>Managed</option>' in drawn, drawn
    assert '<option value="observe">Observe only</option>' in drawn
    assert '<span class="op-idle">Set management…</span>' in drawn
    # Pressed and confirmed, the tab draws the new mark as the one chosen.
    _r, job, _c = _card(networks)
    confirmed, _html = _confirm(networks, job, permit_writes="on")
    assert confirmed.status_code == 200
    assert '<option value="observe" selected>Observe only</option>' in form()


def test_the_preview_names_the_write_what_follows_and_what_is_kept(networks, rec):  # noqa: F811
    _r, job, card = _card(networks)
    rid = rec["edge"]["id"]
    assert job and f"Set edge1 from Managed to Observe only in NetBox (device {rid})." in card
    assert "mercury.management manage -&gt; observe" in card, card[:3000]
    assert "refuses every change to it: a deploy, a restore, self-healing, a reload" in card
    assert "what else that holds (mercury.note, ntp) is sent back as it is" in card
    assert '<span class="op-idle">Set management</span>' in card
    assert _wrote_nothing(rec["fake"]) and _refused_a_deploy() == ""


def test_the_confirm_writes_the_mark_alone_and_it_is_in_force_at_once(networks, rec):  # noqa: F811
    _r, job, _c = _card(networks)
    r, html = _confirm(networks, job, permit_writes="on")
    assert r.status_code == 200
    assert "edge1 is Observe only (was Managed), read back from NetBox and in force" in html
    assert rec["fake"].patches == [("dcim/devices", rec["edge"]["id"], {"local_context_data": {
        "mercury": {"note": "kept", "management": "observe"}, "ntp": ["192.0.2.5"]}})]
    assert "REFUSED: a deploy on edge1" in _refused_a_deploy(), "Mercury's own guard holds it"
    _r, job, card = _card(networks, mode="manage")
    assert "Set edge1 from Observe only to Managed" in card, card[:3000]
    _confirm(networks, job, permit_writes="on")
    assert _refused_a_deploy() == ""


def test_a_mark_a_context_assigns_is_overridden_and_the_preview_says_so(networks, rec):  # noqa: F811
    from modules import inventory

    rec["fake"].assigned = {"mercury": {"management": "observe"}}
    inventory.refresh_list("Branch")
    _r, job, card = _card(networks, mode="manage")
    assert "The device's own mark wins over it, for this device alone." in card, card[:3000]
    _confirm(networks, job, permit_writes="on")
    assert _refused_a_deploy() == ""


def test_local_data_changed_since_the_preview_is_refused(networks, rec):  # noqa: F811
    """Not the mark: another key, which the confirm would otherwise have written back as it
    was when previewed."""
    _r, job, _c = _card(networks)
    rec["edge"]["local_context_data"]["ntp"] = ["192.0.2.6"]
    r, html = _confirm(networks, job, permit_writes="on")
    assert r.status_code == 409 and "edge1's NetBox record changed since the preview" in html
    assert _wrote_nothing(rec["fake"])


def test_an_inventory_that_cannot_be_read_again_is_never_a_success(networks, rec,  # noqa: F811
                                                                   monkeypatch):
    from modules import inventory

    _r, job, _c = _card(networks)
    monkeypatch.setattr(inventory, "refresh_list",
                        lambda name: {"ok": False, "error": "NetBox stopped answering"})
    _r, html = _confirm(networks, job, permit_writes="on")
    assert ("edge1 was set to Observe only in NetBox, but Mercury's inventory of Branch could "
            "not be read again (NetBox stopped answering): the mark is not in force here until "
            "the inventory is next read.") in html, html[:3000]
    assert "in force in Mercury." not in html


@pytest.mark.parametrize("change, mode, words", [
    (lambda e: None, "manage", "edge1 is Managed already"),
    (lambda e: None, "watch", "Set management needs a device and one of manage, observe"),
    (lambda e: e.update(local_context_data={"mercury": "x"}), "observe",
     "something other than a mapping where mercury.management goes"),
])
def test_what_cannot_be_set_is_refused_naming_it(networks, rec, change, mode, words):  # noqa: F811
    change(rec["edge"])
    _r, _job, card = _card(networks, mode=mode)
    assert words in card, card[:3000]
    assert _wrote_nothing(rec["fake"])


def test_a_network_with_its_own_list_is_refused_and_offered_nothing(networks, rec,  # noqa: F811
                                                                    monkeypatch):
    from modules.inventory import source_config
    from modules.netbox_ops import Refused, management_facts

    monkeypatch.setattr(source_config, "is_netbox_sourced", lambda name: False)
    with pytest.raises(Refused) as exc:
        management_facts("Branch", "r9", "observe")
    assert "reads its devices from its own list" in exc.value.payload["error"]
