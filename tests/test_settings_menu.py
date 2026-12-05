"""Settings' side menu (the UX fork's step 11a, board settings-menu, self-signed under the Phase 7
mode on the interface proposal the operator approved 2026-12-03: "Settings: one side menu, each
integration a card that says whether it works ... a side menu in two groups ("This network" and
"Mercury") with a page per item").

Beside every Settings page, built from the tables that name the pages (`settings_page.TABS`,
`installation_settings.TABS`) and board H's picker (`settings_page.scope_bar`): "This network"
with the network's pages and the picker, "Mercury" with the installation's; every page at its
own address, the one shown marked, its heading naming it; the tab rows and the scope bar gone
from the pages it replaces. Fed by the settings tests' four networks (tests/test_settings_v2.py,
`networks`).
"""

import os
import re
from html import unescape

import pytest

from modules import installation_settings as I
from modules import settings_menu as M
from modules import settings_page as S
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture)


def _files(n):
    """Every file under the test's data folder with its size and time: a read changes none."""
    out = []
    for root, _dirs, names in os.walk(n["dir"]):
        for name in names:
            p = os.path.join(root, name)
            st = os.stat(p)
            out.append((p, st.st_size, st.st_mtime_ns))
    return sorted(out)


def _get(n, path):
    r = n["client"].get(path)
    assert r.status_code == 200, (path, r.status_code)
    return unescape(r.get_data(as_text=True))


def _menu(html):
    """``(network items, mercury items, marked)``, each item ``(words, href)``."""
    m = re.search(r'<nav class="set-menu" id="settings-scope" aria-label="Settings"[^>]*>(.*?)'
                  r'\n</nav>', html, re.S)
    assert m, "no menu drawn"
    net, mer = m.group(1).split('<h3 class="set-menu-h">Mercury</h3>')
    item = r'<a class="set-menu-i( on)?" href="([^"]+)"[^>]*>([^<]+)</a>'
    marked = [w for o, _h, w in re.findall(item, m.group(1)) if o]
    return ([(w, h) for _o, h, w in re.findall(item, net)],
            [(w, h) for _o, h, w in re.findall(item, mer)], marked)


class TestHere:
    @pytest.mark.parametrize("endpoint,tab,key", [
        ("settings_v2.network", "network", "network"),
        ("settings_v2.network", "", "integrations"),
        ("settings_v2.network", "nonsense", "integrations"),
        ("settings_v2.installation", "ai", "installation:ai"),
        ("settings_v2.installation", "", "installation:connections"),
        ("v2.credentials", "profiles", "credentials"),
        ("netbox_v2.page", "", "netbox"),
        ("v2.system_health", "", "system_health"),
        ("v2.home", "", "")])
    def test_each_page_is_its_item(self, endpoint, tab, key):
        assert M.here(endpoint, tab) == key


class TestTheMenu:
    @pytest.mark.parametrize("path,marked", [
        ("/v2/settings/network/Branch?tab=integrations", "Integrations"),
        ("/v2/settings/network/Branch?tab=network", "Network"),
        ("/v2/settings/installation", "Connections"),
        ("/v2/settings/installation?tab=ai", "AI"),
        ("/v2/credentials?list=Branch", "Credentials"),
        ("/v2/netbox?list=Branch", "NetBox"),
        ("/v2/system-health", "System health")])
    def test_every_settings_page_draws_it_with_its_item_marked(self, networks, path, marked):
        before = _files(networks)
        _net, _mer, on = _menu(_get(networks, path))
        assert on == [marked]
        assert _files(networks) == before

    def test_its_groups_hold_every_page_in_order(self, networks):
        before = _files(networks)
        net, mer, _on = _menu(_get(networks, "/v2/settings/network/Branch"))
        assert [w for w, _h in net] == [w for t, w in S.TABS if t not in S.OWN_TABS] + [
            "Credentials", "NetBox"]
        assert [w for w, _h in mer] == [w for _t, w in I.TABS] + ["System health"]
        assert _files(networks) == before

    def test_this_network_s_items_open_that_network_s_pages(self, networks):
        before = _files(networks)
        net, _mer, _on = _menu(_get(networks, "/v2/settings/installation?tab=access"))
        net_b, _m, _o = _menu(_get(networks, "/v2/credentials?list=Branch"))
        assert ("Network", "/v2/settings/network/Branch?tab=network") in net_b
        assert ("Credentials", "/v2/credentials?list=Branch") in net_b
        # Mercury's own pages name no network; the network items there are the viewer's.
        assert all("Branch" not in h for _w, h in net)
        assert _files(networks) == before

    def test_the_picker_offers_default_and_every_network(self, networks):
        before = _files(networks)
        html = _get(networks, "/v2/settings/network/Branch")
        menu = html[html.index('<nav class="set-menu"'):]
        menu = menu[:menu.index("\n</nav>")]
        rows = re.findall(r'<a class="scope-row" href="/v2/settings/network/([^"]+)"', menu)
        assert set(rows) == {"Default", "Branch", "Lab-3", "Remote"}, rows
        assert "New network…" in menu and "<b>Branch</b>" in menu
        assert _files(networks) == before

    def test_the_tab_rows_and_the_scope_bar_are_gone(self, networks):
        before = _files(networks)
        for path in ("/v2/settings/network/Branch", "/v2/settings/installation"):
            html = _get(networks, path)
            assert 'aria-label="Settings scope"' not in html, path
            assert "Branch's settings\"" not in html and "The installation's settings" not in html
        assert _files(networks) == before

    @pytest.mark.parametrize("path,heading", [
        ("/v2/settings/network/Branch?tab=network", "Branch · Network"),
        ("/v2/settings/network/Default", "Default · Integrations"),
        ("/v2/settings/installation?tab=platforms", "Mercury · Platforms and roles")])
    def test_the_heading_names_the_page_s_item(self, networks, path, heading):
        before = _files(networks)
        assert re.search(rf"<h1[^>]*>{re.escape(heading)}\b", _get(networks, path)), heading
        assert _files(networks) == before

    def test_it_is_redrawn_alone_when_the_networks_change(self, networks):
        before = _files(networks)
        r = networks["client"].get("/v2/settings/scope?at=Branch&on=network",
                                   headers={"HX-Request": "true"})
        html = unescape(r.get_data(as_text=True))
        _net, _mer, on = _menu(html)
        assert on == ["Network"] and 'hx-trigger="nmas:lists from:body"' in html
        assert "<html" not in html
        assert _files(networks) == before

    @pytest.mark.parametrize("name,said", [("Gone", "not a network"),
                                           ("Branch", "deleted: it has left every page")])
    def test_a_network_that_is_none_offers_no_pages_of_its_own(self, networks, name, said):
        """A name that never was a network, or one deleted, is said beside its name, and the
        menu offers none of its pages (each would refuse it); Mercury's stay, naming none."""
        if name == "Branch":
            r = networks["client"].post("/v2/settings/network/Branch/delete/preview",
                                        headers={"HX-Request": "true"})
            fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"',
                           r.get_data(as_text=True)).group(1)
            r = networks["client"].post("/v2/settings/network/Branch/delete",
                                        data={"typed": "Branch", "fingerprint": fp},
                                        headers={"HX-Request": "true"})
            assert r.status_code == 200
        before = _files(networks)
        html = _get(networks, f"/v2/settings/scope?at={name}&on=integrations")
        net, mer, _on = _menu(html)
        assert f"<b>{name}</b><small>{said}</small>" in html
        assert net == [], net
        assert [w for w, _h in mer] == [w for _t, w in I.TABS] + ["System health"]
        assert all(name not in h for _w, h in mer), mer
        assert _files(networks) == before

    def test_a_page_outside_settings_draws_no_menu(self, networks):
        before = _files(networks)
        assert 'class="set-menu"' not in _get(networks, "/v2/monitoring/coverage")
        assert _files(networks) == before
