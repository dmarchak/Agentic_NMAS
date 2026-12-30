"""Creating and deleting a network on v2 (board I's pattern; networks live in Settings), through
the real app on a temporary store with four networks (tests/test_settings_v2's `networks`).

Create derives the network's folder from its name, as every reader derives it, and refuses a name
whose folder another network uses or that exists unregistered (C639). Delete previews what the
network holds, takes its name typed and the preview's fingerprint, and moves its folder aside,
never erasing it; Default is never deleted; a running operation refuses it.
"""

import json
import os
import re

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)


def _post(n, path, data=None):
    r = n["client"].post(path, data=data or {}, headers={"HX-Request": "true"})
    return r, re.sub(r"\s+", " ", r.get_data(as_text=True))


def _fp(html):
    return re.search(r'name="fingerprint" value="([0-9a-f]+)"', html).group(1)


def _registry(n):
    return json.loads((n["dir"] / "device_lists.json").read_text())["lists"]


def _record(n):
    p = n["dir"] / "settings_record.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


def _kept(n):
    """What drawing a network's or the installation's page, its scope bar or New network…'s
    form must leave as it was: the registry, the settings record and the store's folders
    (where a network created or deleted would appear or go)."""
    return _registry(n), _record(n), sorted(p.name for p in n["dir"].rglob("*") if p.is_dir())


class TestCreate:
    def test_the_scope_bar_offers_it(self, networks):
        kept = _kept(networks)
        html = networks["client"].get("/v2/settings/network/Branch").get_data(as_text=True)
        # From Branch's page, a network-free route carries Branch as its hint (C1081), the
        # viewer's own network being Default in this world.
        assert 'hx-get="/v2/settings/networks/new?via=Branch"' in html and "New network…" in html
        # Pressed (C2364): it opens the form whose preview the next test posts.
        r = networks["client"].get("/v2/settings/networks/new")
        form = r.get_data(as_text=True)
        assert r.status_code == 200 and "/v2/settings/networks/new/preview" in form, form
        assert 'name="name"' in form
        assert _kept(networks) == kept, "opening the form creates nothing"

    def test_preview_then_create(self, networks):
        _r, pv = _post(networks, "/v2/settings/networks/new/preview", {"name": "Site East"})
        assert "Create <strong>Site East</strong>" in pv and "lists/site_east" in pv
        assert "Site East" not in _registry(networks), "the preview writes nothing"
        r, html = _post(networks, "/v2/settings/networks/new",
                        {"name": "Site East", "fingerprint": _fp(pv)})
        assert r.status_code == 200 and "Created Site East" in html
        assert _registry(networks)["Site East"] == "site_east"
        assert os.path.isdir(networks["dir"] / "lists" / "site_east")
        rec = _record(networks)[-1]
        assert rec["kind"] == "network_create" and rec["fields"] == ["Site East"]

    @pytest.mark.parametrize("name,said", [
        ("branch", "A list named &#39;Branch&#39; already exists"),
        ("Lab 3", "would use the folder lists/lab_3, which &#39;Lab-3&#39; already uses"),
        ("Bad/Name", "can only contain letters"),
    ])
    def test_a_name_that_cannot_be_a_network_is_refused_naming_why(self, networks, name, said,
                                                                   monkeypatch):
        # C2363: refused, and no list created.
        monkeypatch.setattr("modules.device.create_device_list",
                            lambda *a, **k: pytest.fail("a refused name created a list"))
        _r, pv = _post(networks, "/v2/settings/networks/new/preview", {"name": name})
        assert said in pv and "Create " not in pv.split("<form", 1)[0]
        r, _html = _post(networks, "/v2/settings/networks/new", {"name": name, "fingerprint": "x"})
        assert r.status_code == 409

    def test_a_folder_on_disk_with_no_network_is_never_reused(self, networks):
        """C639: create used to name the new folder site_west_1, while every reader derives
        site_west, so the new network read the stray folder's data."""
        (networks["dir"] / "lists" / "site_west").mkdir()
        _r, pv = _post(networks, "/v2/settings/networks/new/preview", {"name": "Site West"})
        assert "the folder lists/site_west already exists and no network is registered" in pv
        from modules import device
        ok, msg = device.create_device_list("Site West")
        assert ok is False and "already exists" in msg and "Site West" not in _registry(networks)

    def test_a_tampered_fingerprint_is_refused(self, networks):
        r, html = _post(networks, "/v2/settings/networks/new",
                        {"name": "Site East", "fingerprint": "0000"})
        assert r.status_code == 409 and "out of date" in html
        assert "Site East" not in _registry(networks)


def _scope(html):
    """Settings' side menu (the UX fork's step 11a), which holds the scope bar's picker and
    reads again on `lists` as the bar did."""
    m = re.search(r'<nav class="set-menu"[^>]*>.*?\n</nav>', html, re.S)
    assert m, "no settings menu"
    return re.sub(r"\s+", " ", m.group(0))


def _networks_offered(menu):
    """The networks the menu's picker offers, Default among them."""
    return re.findall(r'<a class="scope-row" href="/v2/settings/network/([^"]+)"', menu)


class TestTheScopeBarHearsIt:
    """P7-05: create and delete announce `lists`, and Settings' side menu (its picker is the set
    of networks; the scope bar's, which it replaced in the UX fork's step 11a) reads itself
    again on it, through `settings_v2.scope`."""

    def test_the_bar_listens_on_each_scope_naming_where_it_is(self, networks):
        # The installation's own page names the viewer's network, Default in this world.
        kept = _kept(networks)
        # The scope route is network-free: from Branch's page it carries Branch as its hint
        # (C1081), so its redraw draws Branch's bar; where the page is the viewer's own
        # network nothing is added.
        for path, at, on, via in (
                ("/v2/settings/network/Branch", "Branch", "integrations", "&amp;via=Branch"),
                ("/v2/settings/network/Default", "Default", "integrations", ""),
                ("/v2/settings/installation", "Default", "installation:connections", "")):
            head = re.search(r'<nav class="set-menu"[^>]*>',
                             networks["client"].get(path).get_data(as_text=True)).group(0)
            assert 'hx-trigger="nmas:lists from:body"' in head, path
            assert f'hx-get="/v2/settings/scope?at={at}&amp;on={on}{via}"' in head, (path, head)
            assert 'hx-disinherit="*"' in head, "its New network… link keeps its own target"
        assert _kept(networks) == kept, "drawing the pages creates or records nothing"

    def test_the_bar_alone_is_the_bar_the_page_draws(self, networks):
        from modules import csp
        kept = _kept(networks)
        for path in ("/v2/settings/network/Branch", "/v2/settings/network/Default",
                     "/v2/settings/installation"):
            page = _scope(networks["client"].get(path).get_data(as_text=True))
            again = re.search(r'hx-get="([^"]+)"', page).group(1).replace("&amp;", "&")
            r = networks["client"].get(again)
            assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
            assert _scope(r.get_data(as_text=True)) == page, path
        assert _kept(networks) == kept, "drawing the bar creates or records nothing"

    def test_create_announces_lists_and_the_bar_read_again_counts_it(self, networks):
        from modules import invalidation as I
        before = _scope(networks["client"].get("/v2/settings/scope?at=Branch").get_data(as_text=True))
        assert len(_networks_offered(before)) == 4 and "Site East" not in before
        _r, pv = _post(networks, "/v2/settings/networks/new/preview", {"name": "Site East"})
        r, _html = _post(networks, "/v2/settings/networks/new",
                         {"name": "Site East", "fingerprint": _fp(pv)})
        assert "lists" in r.headers[I.HEADER].split(",")
        after = _scope(networks["client"].get("/v2/settings/scope?at=Branch").get_data(as_text=True))
        assert len(_networks_offered(after)) == 5 and "<span>Site East</span>" in after

    def test_delete_announces_lists_and_the_bar_says_its_network_is_gone(self, networks):
        from modules import invalidation as I
        _r, pv = _post(networks, "/v2/settings/network/Branch/delete/preview")
        r, _html = _post(networks, "/v2/settings/network/Branch/delete",
                         {"typed": "Branch", "fingerprint": _fp(pv)})
        assert {"lists", "active_list"} <= set(r.headers[I.HEADER].split(","))
        after = _scope(networks["client"].get("/v2/settings/scope?at=Branch").get_data(as_text=True))
        assert len(_networks_offered(after)) == 3 and "<span>Branch</span>" not in after
        assert "<b>Branch</b><small>deleted: it has left every page</small>" in after
        assert not (networks["dir"] / "lists" / "branch").exists(), "the read made no folder"


class TestDelete:
    def test_default_s_page_has_no_delete_and_a_network_s_does(self, networks):
        kept = _kept(networks)
        html = networks["client"].get("/v2/settings/network/Default?tab=network").get_data(as_text=True)
        assert 'id="network-delete"' not in html
        html = networks["client"].get("/v2/settings/network/Branch?tab=network").get_data(as_text=True)
        assert _kept(networks) == kept, "drawing Delete this network… deletes nothing"
        assert 'id="network-delete"' in html and "Delete this network…" in html

    def test_default_is_never_deleted(self, networks, monkeypatch):
        _r, html = _post(networks, "/v2/settings/network/Default/delete/preview")
        assert "it is never deleted" in html and 'name="typed"' not in html
        # Pressed anyway, its name typed and the preview's own (empty) fingerprint: refused,
        # nothing moved and nothing recorded.
        from modules import device
        moved = []
        monkeypatch.setattr(device, "delete_device_list",
                            lambda name: moved.append(name) or (True, ""))
        r, html = _post(networks, "/v2/settings/network/Default/delete",
                        {"typed": "Default", "fingerprint": ""})
        assert r.status_code == 409 and "it is never deleted" in html, (r.status_code, html)
        assert moved == [] and _record(networks) == []

    def test_preview_counts_and_says_the_data_survives(self, networks):
        from modules import device
        device.write_devices_csv([{"hostname": "b1", "ip": "192.0.2.41"},
                                  {"hostname": "b2", "ip": "192.0.2.42"}],
                                 str(networks["dir"] / "lists" / "branch" / "devices.csv"))
        _r, html = _post(networks, "/v2/settings/network/Branch/delete/preview")
        assert "It holds 2 devices, 0 committed saved configs and 0 commits" in html
        assert "Its data survives" in html and "lists_removed/branch-" in html
        # A preview deletes nothing: still registered, its folder and devices where they were.
        assert "Branch" in _registry(networks) and _record(networks) == []
        assert (networks["dir"] / "lists" / "branch" / "devices.csv").exists()

    def test_networks_taking_their_logins_from_it_are_named(self, networks):
        """C645: a NetBox network inheriting this one's credential list loses its devices'
        logins with it; the preview names it, and a change to that set moves the fingerprint."""
        _r, before = _post(networks, "/v2/settings/network/Branch/delete/preview")
        assert "take" not in before.split("Its data survives")[0].split("It holds")[1]
        (networks["dir"] / "lists" / "lab_3" / "source.json").write_text(json.dumps(
            {"source": "netbox", "credential_list": "Branch"}))
        _r, html = _post(networks, "/v2/settings/network/Branch/delete/preview")
        assert "1 other network takes its devices' logins from Branch:</strong> Lab-3" in html
        assert _fp(html) != _fp(before), "the confirm is bound to who depends on it"

    def test_the_wrong_name_typed_deletes_nothing(self, networks):
        _r, pv = _post(networks, "/v2/settings/network/Branch/delete/preview")
        r, html = _post(networks, "/v2/settings/network/Branch/delete",
                        {"typed": "branch", "fingerprint": _fp(pv)})
        assert r.status_code == 409 and "type &#39;Branch&#39; exactly" in html
        assert "Branch" in _registry(networks)

    def test_delete_moves_the_folder_aside_and_unregisters(self, networks):
        marker = networks["dir"] / "lists" / "branch" / "keep.txt"
        marker.write_text("history")
        _r, pv = _post(networks, "/v2/settings/network/Branch/delete/preview")
        r, html = _post(networks, "/v2/settings/network/Branch/delete",
                        {"typed": "Branch", "fingerprint": _fp(pv)})
        assert r.status_code == 200 and "Branch is deleted:" in html, html
        assert "Branch" not in _registry(networks)
        assert not (networks["dir"] / "lists" / "branch").exists()
        moved = list((networks["dir"] / "lists_removed").glob("branch-*/keep.txt"))
        assert [m.read_text() for m in moved] == ["history"], "nothing was erased"
        assert "survives at lists_removed/branch-" in html
        assert _record(networks)[-1]["kind"] == "network_delete"

    def test_c4065_delete_forgets_its_needs_attention_page(self, networks, monkeypatch):
        """C4065: the delete forgets the network's kept Needs attention page, so a new network
        of the same name never draws the deleted one's rows."""
        from modules import attention_store
        forgot = []
        monkeypatch.setattr(attention_store, "forget", forgot.append)
        _r, pv = _post(networks, "/v2/settings/network/Branch/delete/preview")
        r, html = _post(networks, "/v2/settings/network/Branch/delete",
                        {"typed": "Branch", "fingerprint": _fp(pv)})
        assert r.status_code == 200 and "Branch is deleted:" in html, html
        assert forgot == ["Branch"], forgot

    def test_a_running_operation_refuses_it(self, networks, monkeypatch):
        from modules import device
        monkeypatch.setattr(device, "_list_busy", lambda name: (
            f"List '{name}' was not deleted: r1 is held by a deploy"))
        _r, pv = _post(networks, "/v2/settings/network/Branch/delete/preview")
        assert "r1 is held by a deploy" in pv and 'name="typed"' not in pv
        r, _html = _post(networks, "/v2/settings/network/Branch/delete",
                         {"typed": "Branch", "fingerprint": "x"})
        assert r.status_code == 409 and "Branch" in _registry(networks)
