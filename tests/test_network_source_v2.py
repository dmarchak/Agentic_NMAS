"""A network's inventory source on v2 (CUTOVER: the network's Settings page), through the real
app on a temporary store with four networks (tests/test_settings_v2's `networks`). NetBox's
answer is the captured device records (tests/fixtures/netbox/device_records.json, r3 and r6),
adapted by the inventory's own `adapt_devices`; only the fetch is replaced.
"""

import json
import os
import re
import time
from html import unescape as html_unescape
from pathlib import Path

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = json.load(open(os.path.join(ROOT, "tests", "fixtures", "netbox",
                                      "device_records.json"), encoding="utf-8"))


@pytest.fixture
def netbox(monkeypatch):
    asked = []

    def fetch(filters):
        asked.append(dict(filters))
        return {"ok": True, "devices": [dict(r) for r in RECORDS.values()]}
    monkeypatch.setattr("modules.inventory.netbox_source.fetch_netbox_devices", fetch)
    refreshed = []
    monkeypatch.setattr("modules.inventory.refresh_async", lambda name: refreshed.append(name))
    return {"asked": asked, "refreshed": refreshed}


def _post(n, path, data=None):
    r = n["client"].post(path, data=data or {}, headers={"HX-Request": "true"})
    return r, re.sub(r"\s+", " ", r.get_data(as_text=True))


def _card(html):
    m = re.search(r'<section class="card[^"]*" id="network-source".*?</section>', html, re.S)
    assert m, "no inventory source card"
    return re.sub(r"\s+", " ", m.group(0))


TO_NETBOX = {"source": "netbox", "filter_site": "lab", "filter_role": "", "filter_tag": "",
             "filter_status": "", "credential_list": "", "refresh_interval": "300"}


def _source_json(n, slug="branch"):
    p = n["dir"] / "lists" / slug / "source.json"
    return json.loads(p.read_text()) if p.exists() else None


class TestTheCard:
    @pytest.mark.parametrize("name", ["Default", "Branch"])
    def test_every_network_s_network_tab_draws_it(self, networks, name, netbox):
        html = networks["client"].get(f"/v2/settings/network/{name}?tab=network").get_data(as_text=True)
        # Drawing the card reads no NetBox, starts no refresh and writes no source.
        assert netbox == {"asked": [], "refreshed": []}, netbox
        assert _source_json(networks, name.lower()) is None
        card = _card(html)
        assert "Its devices are its own list on this host" in card
        assert "Preview the change" in card and "Refresh now" not in card


class TestPreview:
    def test_netbox_is_read_once_with_the_new_filters_and_nothing_written(self, networks, netbox):
        from modules.inventory.netbox_source import adapt_devices
        _r, html = _post(networks, "/v2/settings/network/Branch/source/preview", TO_NETBOX)
        card = _card(html)
        assert netbox["asked"] == [{"site": "lab", "role": "", "tag": "", "status": ""}]
        devices, skipped, _w = adapt_devices([dict(r) for r in RECORDS.values()])
        assert f"NetBox holds <strong>{len(devices)}</strong>" in card
        for d in devices:
            assert d["hostname"] in card
        assert _source_json(networks) is None, "the preview writes nothing"
        assert 'name="fingerprint"' in card and "Save the source" in card

    @pytest.mark.parametrize("change,said", [
        ({"filter_site": ""}, "needs at least one filter"),
        ({"filter_site": "lab site"}, "is not a NetBox slug"),
        ({"refresh_interval": "5"}, "it is 60 to 86400"),
        ({"credential_list": "Nowhere"}, "it is not a network with its own list here"),
        ({"source": "elsewhere"}, "is not one of: local, netbox"),
    ])
    def test_a_change_that_cannot_be_is_refused_naming_it(self, networks, netbox, change, said):
        r, html = _post(networks, "/v2/settings/network/Branch/source/preview",
                        dict(TO_NETBOX, **change))
        assert r.status_code == 409 and said in html and netbox["asked"] == []

    def test_netbox_not_answering_is_said(self, networks, monkeypatch):
        asked = []
        monkeypatch.setattr("modules.inventory.netbox_source.fetch_netbox_devices",
                            lambda f: asked.append(f) or {"ok": False, "error": "connection refused",
                                                          "devices": []})
        before = _source_json(networks)
        _r, html = _post(networks, "/v2/settings/network/Branch/source/preview", TO_NETBOX)
        assert "NetBox could not be read with these filters: connection refused" in html
        # Asked once with the filters typed; a preview saves no source.
        assert len(asked) == 1 and _source_json(networks) == before, asked


class TestApply:
    def test_the_change_is_written_refreshed_and_recorded(self, networks, netbox):
        _r, pv = _post(networks, "/v2/settings/network/Branch/source/preview", TO_NETBOX)
        fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
        r, html = _post(networks, "/v2/settings/network/Branch/source",
                        dict(TO_NETBOX, fingerprint=fp))
        assert r.status_code == 200 and "Saved:" in html, html
        saved = _source_json(networks)
        assert saved["source"] == "netbox" and saved["filters"]["site"] == "lab"
        assert "Branch" in netbox["refreshed"], "the change asked for a refresh"
        rec = [json.loads(l) for l in (networks["dir"] / "settings_record.jsonl").read_text()
               .splitlines()][-1]
        assert rec["kind"] == "inventory_source" and rec["fields"] == ["Branch", "netbox"]

    def test_c1055_its_own_list_keeps_the_netbox_filter_and_says_so(self, networks, netbox):
        """C1055 (the operator, W2): with its own list chosen, the card kept the NetBox fields
        editable, still holding `planned`, as though they were read. Saved as its own list, the
        filter stays stored, unread, and the card says so; the NetBox fields are drawn only
        while NetBox is the chosen source (CSS on the select's checked option)."""
        to_local = dict(TO_NETBOX, source="local", filter_site="", filter_status="planned")
        _r, pv = _post(networks, "/v2/settings/network/Branch/source/preview", to_local)
        fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
        r, _html = _post(networks, "/v2/settings/network/Branch/source",
                         dict(to_local, fingerprint=fp))
        assert r.status_code == 200
        saved = _source_json(networks)
        assert saved["source"] == "local" and saved["filters"]["status"] == "planned"
        card = _card(networks["client"].get("/v2/settings/network/Branch?tab=network")
                     .get_data(as_text=True))
        assert ("NetBox's filter is kept, unread, for when NetBox is chosen again: status "
                '<span class="mono">planned</span>.') in card, card
        for f in ("f-src-site", "f-src-status", "f-src-cred", "f-src-every"):
            assert re.search(rf'<label class="src-nb" for="{f}">.*?</label> <div class="src-nb">',
                             card), f
        css = (Path(__file__).resolve().parents[1] / "static/css/nmas-v2.css").read_text()
        assert ('.set-form:has(#f-src option[value="local"]:checked) > .src-nb '
                '{ display: none; }') in css

    def test_a_moved_source_is_refused(self, networks, netbox):
        _r, pv = _post(networks, "/v2/settings/network/Branch/source/preview", TO_NETBOX)
        fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
        from modules.inventory.source_config import save
        save("Branch", {"source": "local", "refresh_interval": 600})
        r, html = _post(networks, "/v2/settings/network/Branch/source",
                        dict(TO_NETBOX, fingerprint=fp))
        assert r.status_code == 409 and "changed since the preview" in html
        assert _source_json(networks)["source"] == "local"


def _nb_device(nb, site, name, ip, platform="cisco-ios-xe", role="router"):
    return nb.seed("dcim/devices", {
        "name": name, "primary_ip4": {"address": f"{ip}/24"} if ip else None,
        "platform": {"slug": platform}, "role": {"slug": role},
        "site": {"id": site["id"], "slug": "lab", "name": "Lab"}, "status": {"value": "active"}})


@pytest.fixture
def nb_branch(networks, monkeypatch):
    """Branch sourced from NetBox, read through the inventory's REAL fetch, adapt and refresh
    from the shared fake (tests/fake_netbox.py), as tests/test_netbox_inventory.py's lab
    reads it: five devices, one with no primary address and one on a platform Mercury does not
    map (both skipped), one whose role NetBox does not classify (loaded with a warning); then
    one is deleted from NetBox and the network read again, so it is gone from NetBox."""
    from modules import credentials, inventory
    from modules.inventory.source_config import save
    from tests.fake_netbox import FakeNetBox

    monkeypatch.setattr(credentials, "_FILE", str(networks["dir"] / "creds.json"))
    credentials.save_profile("default", "admin", "pw", "en")
    nb = FakeNetBox()
    site = nb.seed("dcim/sites", {"name": "Lab", "slug": "lab"})
    nb.seed("extras/custom-fields", {"name": "mercury_kind"})
    nb.seed("dcim/device-roles", {"name": "Router", "slug": "router",
                                  "custom_fields": {"mercury_kind": "router"}})
    nb.seed("dcim/device-roles", {"name": "Edge", "slug": "edge", "custom_fields": {}})
    _nb_device(nb, site, "br-r1", "192.0.2.11")
    gone = _nb_device(nb, site, "br-r2", "192.0.2.12")
    _nb_device(nb, site, "br-noaddr", None)
    _nb_device(nb, site, "br-arista", "192.0.2.14", platform="arista-eos")
    _nb_device(nb, site, "br-edge", "192.0.2.15", role="edge")
    monkeypatch.setattr("modules.netbox_client._nb_ready",
                        lambda: (True, "", nb, "http://netbox.example.invalid"))
    monkeypatch.setattr("modules.inventory.refresh_async", lambda name: None)
    save("Branch", {"source": "netbox", "filters": {"site": "lab"}})
    inventory.invalidate()
    assert inventory.refresh_list("Branch")["ok"]
    nb.delete(f"http://netbox.example.invalid/api/dcim/devices/{gone['id']}/")
    assert inventory.refresh_list("Branch")["ok"]
    yield dict(networks, nb=nb, site=site, reads=_netbox_reads(nb, monkeypatch))
    inventory.invalidate()


def _source_card(n):
    r = n["client"].get("/v2/settings/network/Branch/source", headers={"HX-Request": "true"})
    assert r.status_code == 200, r.status_code
    return r.get_data(as_text=True)


def _netbox_reads(nb, monkeypatch):
    """Every read of the fake NetBox from here on: the card draws from the inventory's stored
    status and reads NetBox nothing as it draws."""
    reads = []
    real = nb.get

    def get(url, params=None, timeout=None):
        reads.append(str(url))
        return real(url, params=params, timeout=timeout)
    monkeypatch.setattr(nb, "get", get)
    return reads


def _closed(html):
    """The card with every closed <details> taken out: what is drawn before anything opens."""
    return re.sub(r"<details(?![^>]*\bopen\b)[^>]*>.*?</details>", "", html, flags=re.S)


class TestWhatNetBoxLeftOut:
    """C1160: the card at rest names each device NetBox holds that is not in the inventory, with
    the inventory's own reason; each loaded with a warning; and each NetBox no longer returns,
    since when. Counts first; every group collapsed (CLAUDE.md "Built for large fleets")."""

    def test_the_counts_lead(self, nb_branch):
        card = _card(_source_card(nb_branch))
        assert nb_branch["reads"] == [], "the card read NetBox as it drew"
        assert "2 devices" in card, card
        assert "2 skipped" in card and "1 with a warning" in card, card
        assert "1 no longer in NetBox" in card, card

    def test_each_skipped_device_is_named_with_its_reason(self, nb_branch):
        from modules.inventory import get_status

        html = _source_card(nb_branch)
        skipped = get_status("Branch")["skipped"]
        assert {s["name"] for s in skipped} == {"br-noaddr", "br-arista"}, skipped
        for s in skipped:
            row = re.search(rf"<tr>\s*<td>{s['name']}</td>\s*<td>(.*?)</td>", html, re.S)
            assert row, f"{s['name']} is not drawn as a row"
            assert html_unescape(row.group(1)).strip() == s["reason"], row.group(1)
        # C2564: no address of any kind (OOB IP, primary IPv4 or IPv6) is the skip's cause.
        assert ("no management address (no OOB IP and no primary IP, IPv4 or IPv6)" in html
                and "set the device&#39;s OOB IP or a primary IP in NetBox" in html), html
        assert "a platform Mercury does not map" in html

    def test_each_warning_is_named_with_its_reason(self, nb_branch):
        from modules.inventory import get_status

        html = _source_card(nb_branch)
        (w,) = get_status("Branch")["warnings"]
        assert w["name"] == "br-edge" and w["field"] == "role", w
        row = re.search(r"<tr>\s*<td>br-edge</td>\s*<td>(.*?)</td>", html, re.S)
        assert row and html_unescape(row.group(1)).strip() == w["reason"], html

    def test_each_device_gone_from_netbox_is_named_with_since_when(self, nb_branch):
        from modules.inventory import get_stale_devices

        html = _source_card(nb_branch)
        (ip, e), = get_stale_devices("Branch").items()
        assert e["hostname"] == "br-r2", e
        row = re.search(r"<tr>\s*<td>br-r2</td>\s*<td[^>]*>(.*?)</td>\s*<td>(.*?)</td>", html,
                        re.S)
        assert row and row.group(1) == ip, html
        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(e["last_seen"]))
        assert f'datetime="{since}"' in row.group(2), row.group(2)
        assert "drift checks, rotation and restore refuse them by name" in html

    def test_every_group_is_collapsed(self, nb_branch):
        """Nothing is named before a group is opened: the names are one level down."""
        card = _card(_source_card(nb_branch))
        assert nb_branch["reads"] == [], "the card read NetBox as it drew"
        rest = _closed(card)
        for name in ("br-noaddr", "br-arista", "br-edge", "br-r2"):
            assert name in card, f"{name} is not drawn"
            assert name not in rest, f"{name} is drawn outside a closed group"

    def test_the_network_tab_draws_the_same(self, nb_branch):
        html = nb_branch["client"].get("/v2/settings/network/Branch?tab=network").get_data(
            as_text=True)
        assert nb_branch["reads"] == [], "the network tab read NetBox as it drew"
        card = _card(html)
        for name in ("br-noaddr", "br-arista", "br-edge", "br-r2"):
            assert name in card, name

    def test_a_large_fleet_is_never_one_long_list(self, nb_branch):
        """Sixty skipped devices: the counts lead, and no device name is drawn outside a
        closed group (tests/test_large_fleets.py's measure, on the card)."""
        from modules import inventory
        from tests.test_large_fleets import expanded_devices

        nb, site = nb_branch["nb"], nb_branch["site"]
        for i in range(60):
            _nb_device(nb, site, f"acc{i:04d}", None)
        assert inventory.refresh_list("Branch")["ok"]
        del nb_branch["reads"][:]
        card = _card(_source_card(nb_branch))
        assert nb_branch["reads"] == [], "the card read NetBox as it drew"
        assert "62 skipped" in card, card
        assert expanded_devices("<body>" + card) == set()
        assert "acc0042" in card, "the group does not hold the devices"

    def test_the_control_a_whole_list_draws_no_group(self, networks, monkeypatch):
        """A NetBox network whose every device loaded draws its counts and no group, and a
        network on its own list draws none of this."""
        from modules import credentials, inventory
        from modules.inventory.source_config import save
        from tests.fake_netbox import FakeNetBox

        monkeypatch.setattr(credentials, "_FILE", str(networks["dir"] / "creds.json"))
        credentials.save_profile("default", "admin", "pw", "en")
        nb = FakeNetBox()
        site = nb.seed("dcim/sites", {"name": "Lab", "slug": "lab"})
        nb.seed("extras/custom-fields", {"name": "mercury_kind"})
        nb.seed("dcim/device-roles", {"name": "Router", "slug": "router",
                                      "custom_fields": {"mercury_kind": "router"}})
        _nb_device(nb, site, "br-r1", "192.0.2.11")
        monkeypatch.setattr("modules.netbox_client._nb_ready",
                            lambda: (True, "", nb, "http://netbox.example.invalid"))
        monkeypatch.setattr("modules.inventory.refresh_async", lambda name: None)
        save("Branch", {"source": "netbox", "filters": {"site": "lab"}})
        inventory.invalidate()
        try:
            assert inventory.refresh_list("Branch")["ok"]
            reads = _netbox_reads(nb, monkeypatch)
            card = _card(_source_card(networks))
            assert reads == [], "the card read NetBox as it drew"
        finally:
            inventory.invalidate()
        assert "1 device, 0 skipped" in card and "<details" not in card, card
        assert "no longer in NetBox" not in card and "with a warning" not in card
        local = _card(networks["client"].get("/v2/settings/network/Default?tab=network")
                      .get_data(as_text=True))
        assert "skipped" not in local and "<details" not in local


class TestRefresh:
    def test_a_local_network_is_refused(self, networks, monkeypatch):
        read = []
        monkeypatch.setattr("modules.inventory.netbox_source.fetch_netbox_devices",
                            lambda filters: read.append(filters) or {"ok": True, "devices": []})
        r, html = _post(networks, "/v2/settings/network/Branch/source/refresh")
        assert r.status_code == 409 and "is not a NetBox-sourced list" in html
        assert read == [], "a local network is never read from NetBox"

    def test_a_netbox_network_is_read_now(self, networks, monkeypatch):
        from modules.inventory.source_config import save
        save("Branch", {"source": "netbox", "filters": {"site": "lab"}})
        read = []
        # The card drawn after the press finds no inventory held (refresh_list is a stand-in
        # here) and asks a background refresh; that one is not the press's read.
        monkeypatch.setattr("modules.inventory.refresh_async", lambda name: None)
        monkeypatch.setattr("modules.inventory.refresh_list", lambda name: read.append(name) or {
            "ok": True, "device_count": 2, "skipped": [{"name": "r9"}], "warnings": []})
        r, html = _post(networks, "/v2/settings/network/Branch/source/refresh")
        assert r.status_code == 200 and "Read from NetBox now:</strong> 2 devices, 1 skipped" in html
        assert read == ["Branch"], "the press read another network, or none"


class TestTheFindNarrowsWhatIsLeftOut:
    """C1282 (CLAUDE.md, "Built for large fleets": filter and search): the card's Find, sent as
    its form sends it (GET, `find`), narrows the skipped, warned and gone devices on the server;
    the found view says it is a subset (shown of the whole), opens each group it keeps, drops a
    group with no match, and offers the whole lists back."""

    @staticmethod
    def _found(n, q, page=False):
        if page:
            html = n["client"].get("/v2/settings/network/Branch",
                                   query_string={"tab": "network", "find": q}).get_data(
                as_text=True)
        else:
            r = n["client"].get("/v2/settings/network/Branch/source", query_string={"find": q},
                                headers={"HX-Request": "true"})
            assert r.status_code == 200, r.status_code
            html = r.get_data(as_text=True)
        return _card(html)

    @staticmethod
    def _held(q=""):
        """The inventory's own skipped, warned and gone devices (its store, read apart from the
        card) whose name, or a gone device's address, holds *q*, case ignored."""
        from modules.inventory import get_stale_devices, get_status

        st = get_status("Branch")
        q = q.lower()
        named = [e["name"] for e in (st.get("skipped") or []) + (st.get("warnings") or [])
                 if q in e["name"].lower()]
        gone = [e["hostname"] for ip, e in get_stale_devices("Branch").items()
                if q in e["hostname"].lower() or q in ip.lower()]
        return sorted(named + gone)

    @staticmethod
    def _drawn(card):
        return sorted(re.findall(r"<tr><td>(br-[^<]+)</td>", card))

    def test_c1282_the_find_box_is_drawn_and_sends_find(self, nb_branch):
        card = _card(_source_card(nb_branch))
        assert self._drawn(card) == self._held() and len(self._held()) == 4, "the whole lists"
        form = re.search(r'<form class="set-find"[^>]*>.*?</form>', card, re.S)
        assert form, card
        assert 'hx-get="/v2/settings/network/Branch/source"' in form.group(0)
        assert re.search(r'<input id="src-find-q" type="search" name="find" value=""',
                         form.group(0)), form.group(0)
        assert "Showing" not in card, "the whole lists draw no subset line"

    def test_c1282_a_name_finds_its_device_alone_its_group_open(self, nb_branch):
        card = self._found(nb_branch, "ARISTA")
        assert self._drawn(card) == self._held("ARISTA") == ["br-arista"], card
        assert re.search(r"Showing 1 of 4 skipped, warned or gone devices, those matching "
                         r"<q>ARISTA</q>", card), card
        assert "br-arista" in _closed(card), "its group is drawn open"
        for other in ("br-noaddr", "br-edge", "br-r2"):
            assert f"<td>{other}</td>" not in card, other
        assert re.search(r"<summary>1 of 1 skipped", card), card
        assert "loaded with a warning" not in card and "no longer in NetBox:" not in card
        assert 'value="ARISTA"' in card, "the box keeps what was typed"
        assert re.search(r'<a href="/v2/settings/network/Branch\?tab=network"[^>]*>Show them '
                         r'all</a>', card), card

    def test_c1282_an_address_finds_a_gone_device_and_no_match_says_none(self, nb_branch):
        card = self._found(nb_branch, "192.0.2.12")
        assert self._drawn(card) == self._held("192.0.2.12") == ["br-r2"], card
        assert "Showing 1 of 4" in card and "<td>br-r2</td>" in card, card
        assert re.search(r"<summary>1 of 1 no longer in NetBox", card), card
        none = self._found(nb_branch, "no-such-device")
        assert "Showing 0 of 4" in none, none
        assert not re.search(r"<td>br-", none), none
        page = self._found(nb_branch, "edge", page=True)
        assert "Showing 1 of 4" in page and "<td>br-edge</td>" in page, page
