"""The top bar's one search (C4462; board top-search; the UX proposal: "one search (devices,
pages and commands, opened with /)"), on tests/test_device_v2's `lab` (the real app; r3 and r9
in the network's inventory):

- the matching: a name starting with the text before one containing it; a command by its words
  or the words it is known by; a page by its sidebar label; "show " offered to Run commands;
  each group capped; nothing typed answers nothing;
- the answers fragment: the three groups as links, the first marked, `data-q` the text they
  answer; an unreadable inventory said, never drawn as no device; nothing found said;
- the endpoints (C1783): a host by its name, an IPv4 or IPv6 address or its MAC, whole or in
  part, with the port it is on, when it was last seen there and whether that is stale; a store
  never read or unreadable said, never drawn as no host;
- typed in a real browser: the answers open, ↓ moves the mark, Enter opens the marked answer;
  with nothing found Enter opens a device by the name typed, as the box always did.
"""

import html as _h
import re

import pytest

from modules import search as S
from tests.test_device_capture_v2 import live_browser  # noqa: F401  (the fixture)
from tests.test_device_v2 import lab  # noqa: F401  (the fixture)

FLEET = [{"name": n, "platform": p} for n, p in
         (("core-r30", "cisco_ios"), ("r3", "cisco_iosxe"), ("r31", "cisco_ios"),
          ("s1", "cisco_ios"))]


class TestTheMatching:
    def test_a_name_starting_with_the_text_comes_first(self):
        got = S.find("Lab", "r3", FLEET)
        assert [d["words"] for d in got["devices"]] == ["r3", "r31", "core-r30"], got
        assert got["devices"][0]["args"] == {"name": "r3"} and got["any"]

    def test_a_command_by_its_words_or_what_it_is_known_by(self):
        assert [c["words"] for c in S.find("Lab", "write memory", FLEET)["commands"]] == [
            "Save all configs…"]
        assert "Export activity…" in [c["words"] for c in S.find("Lab", "csv", [])["commands"]]

    def test_a_page_by_its_sidebar_label_and_its_destination(self):
        got = {p["words"]: p["where"] for p in S.find("Lab", "templ", [])["pages"]}
        assert got == {"Templates": "Configuration"}, got

    def test_a_read_command_is_offered_to_run_commands_filled_in(self):
        first = S.find("Lab", "show  ip route", FLEET)["commands"][0]
        assert first["words"] == "Run show ip route on devices…"
        assert (first["endpoint"], first["args"]) == ("reads_v2.show_commands",
                                                      {"command": "show ip route"})

    def test_each_group_is_capped_and_nothing_typed_answers_nothing(self):
        many = [{"name": f"r{i}", "platform": ""} for i in range(40)]
        assert len(S.find("Lab", "r", many)["devices"]) == S.LIMITS["devices"]
        empty = S.find("Lab", "   ", many)
        assert not empty["any"] and empty["q"] == "" and not empty["devices"]


def _drop(lab, typed):  # noqa: F811
    r = lab["client"].get("/v2/search", query_string={"name": typed, "list": "Lab"})
    return r, _h.unescape(r.get_data(as_text=True))


class TestTheAnswers:
    def test_three_groups_as_links_the_first_marked(self, lab):  # noqa: F811
        r, html = _drop(lab, "r")
        assert r.status_code == 200 and 'data-q="r"' in html and " hidden" not in html[:200]
        links = re.findall(r'<a class="search-res( on)?" role="option" aria-selected="(\w+)" '
                           r'href="([^"]+)"><span class="search-words[^"]*">([^<]+)</span>', html)
        assert links and links[0][0] == " on" and links[0][1] == "true", links
        assert all(not on for on, *_ in links[1:])
        assert ("/v2/device/r3" in links[0][2]) and links[0][3] == "r3", links[0]
        # Every answer opens: each link answers.
        for _on, _sel, href, words in links:
            assert lab["client"].get(href).status_code == 200, (words, href)
        # The devices offered are the inventory's, and no other.
        from modules import reads_page
        held = {d["name"] for d in reads_page.inventory("Lab")}
        assert held >= {"r3", "r9"}
        assert {w for _o, _s, h, w in links if "/v2/device/" in h} <= held

    def test_an_unreadable_inventory_is_said_never_no_device(self, lab, monkeypatch):  # noqa: F811
        asked = []

        def broken(name):
            asked.append(name)
            raise OSError("the inventory file is unreadable")
        monkeypatch.setattr("modules.reads_page.inventory", broken)
        _r, html = _drop(lab, "r3")
        assert asked == ["Lab"], asked
        assert "Lab's devices could not be read (the inventory file is unreadable)" in html
        # The commands and pages still answer.
        _r, save = _drop(lab, "save")
        assert "Save all configs…" in save and "could not be read" in save

    def test_nothing_found_is_said(self, lab):  # noqa: F811
        _r, html = _drop(lab, "zz9")
        assert 'Nothing in Lab matches "zz9"' in html and 'class="search-res' not in html
        from modules import reads_page
        assert "zz9" not in {d["name"] for d in reads_page.inventory("Lab")}
        _r, none = _drop(lab, "")
        assert re.search(r'id="search-results" data-q="" hidden', none), none


# ------------------------------------------------------------------- C1783: the endpoints group

#: Four hosts as the endpoint reader holds them: one named and dual-stack on r3's port, one with
#: no name, one on a switch only its controller knows, one never located.
NOW = 1_700_000_000.0                      # 2023-11-14T22:13:20Z
HOSTS = [
    {"mac": "aa:c1:ab:99:f6:e2", "hostname": "h1", "addresses": ["192.0.2.101",
                                                                 "2001:db8:10::101"],
     "device": "r3", "interface": "GigabitEthernet2", "vlan": "10",
     "last_seen": "2023-11-14T19:13:20Z"},
    {"mac": "00:11:22:33:44:55", "hostname": "", "addresses": ["192.0.2.110"],
     "device": "r3", "interface": "GigabitEthernet3", "vlan": "",
     "last_seen": "2023-11-10T22:13:20Z"},
    {"mac": "00:00:00:00:00:01", "hostname": "h7", "addresses": ["198.51.100.7"],
     "device": "of:0000000000000001", "interface": "port 2", "vlan": "",
     "last_seen": "2023-11-14T22:13:00Z"},
    {"mac": "00:11:22:33:44:77", "hostname": "printer", "addresses": ["203.0.113.9"],
     "device": "", "interface": "", "vlan": "", "last_seen": ""}]
HELD = {"state": "read", "why": "", "endpoints": HOSTS}


def _ends(typed, held=HELD, devices=FLEET):
    return S.find("Lab", typed, devices, endpoints=held, now=NOW)


class TestTheEndpointsFound:
    """"Which port is h1 on?" from the box (the operator's ruling of 2026-10-26): a hostname, an
    address of either family, or a MAC in any common format."""

    @pytest.mark.parametrize("typed", [
        "h1", "H1", "192.0.2.101", "2001:db8:10::101", "2001:DB8:10:0::101",
        "aa:c1:ab:99:f6:e2", "AA-C1-AB-99-F6-E2", "aac1.ab99.f6e2", "aac1ab99f6e2",
        "aa:c1:ab", "ab99.f6", "2001:db8:10:"])
    def test_by_its_name_either_address_or_its_mac_whole_or_in_part(self, typed):
        got = _ends(typed)["endpoints"]
        assert [e["words"] for e in got] == ["h1 · 192.0.2.101"], got
        assert got[0]["where"] == "r3 GigabitEthernet2 · VLAN 10 · last seen 3 h ago"
        assert (got[0]["endpoint"], got[0]["args"]) == (
            "device_v2.device", {"name": "r3", "tab": "intent",
                                 "_anchor": "ifa-at-GigabitEthernet2"})

    def test_a_whole_address_comes_before_one_it_starts(self):
        """192.0.2.10 is also the start of .101: the host that has it is first."""
        host = dict(HOSTS[0], mac="02:00:00:00:00:0a", hostname="zeta", addresses=["192.0.2.10"])
        got = _ends("192.0.2.10", dict(HELD, endpoints=HOSTS + [host]))["endpoints"]
        assert [e["words"] for e in got] == ["zeta · 192.0.2.10", "h1 · 192.0.2.101"], got

    def test_a_number_or_a_word_is_no_address(self):
        """Control: "10" and "101" are in addresses and MACs, and answer with none."""
        for typed in ("10", "101", "1122", "cisco"):
            assert _ends(typed)["endpoints"] == [], typed

    def test_a_stale_place_an_unmanaged_switch_and_no_place_are_said(self):
        """Never drawn as where it is now: the age, "stale", the controller's switch (which
        opens the map, no page of a device Mercury lacks) and "not located"."""
        old, = _ends("192.0.2.110")["endpoints"]
        assert old["where"] == "r3 GigabitEthernet3 · last seen 4 days ago, stale"
        sdn, = _ends("h7")["endpoints"]
        assert (sdn["where"], sdn["endpoint"]) == ("of:…0001 port 2 · last seen just now",
                                                   "topology_v2.page")
        lost, = _ends("printer")["endpoints"]
        assert (lost["where"], lost["endpoint"]) == ("not located on a port",
                                                     "topology_v2.page")

    def test_the_group_is_capped(self):
        many = [dict(HOSTS[0], mac=f"02:00:00:00:00:{i:02x}", hostname=f"h{i}")
                for i in range(40)]
        assert len(_ends("h", dict(HELD, endpoints=many))["endpoints"]) == S.LIMITS["endpoints"]

    @pytest.mark.parametrize("typed", ["192.0.2.101", "2001:db8:10::101", "aac1.ab99.f6e2"])
    def test_endpoints_never_read_are_said_where_only_one_could_answer(self, typed):
        held = {"state": "absent", "why": "the endpoint reader has not read this network",
                "endpoints": []}
        assert _ends(typed, held)["no_endpoints"] == held["why"]
        assert _ends("r3", held)["no_endpoints"] == "", "a device's name is no address"
        assert _ends(typed)["no_endpoints"] == ""


@pytest.fixture
def held_hosts():
    """The endpoint reader's stored value for Lab written by the call, removed after."""
    from tests.test_device_v2 import _store, _unstore
    yield lambda hosts: _store("endpoints", {"lists": {"lab": {
        "endpoints": hosts, "devices": {}, "read_at": "2023-11-14T22:13:20Z"}}})
    _unstore("endpoints")


class TestTheEndpointsDrawn:
    def test_an_address_answers_with_the_port_it_is_on_linked(self, lab,  # noqa: F811
                                                              held_hosts, monkeypatch):
        from modules import endpoints
        held_hosts(HOSTS)
        asked, real = [], endpoints.stored
        monkeypatch.setattr(endpoints, "stored", lambda n: asked.append(n) or real(n))
        _r, html = _drop(lab, "192.0.2.101")
        assert asked == ["Lab"], "the store of the network the page shows, once"
        link = re.search(r'<a class="search-res on"[^>]* href="([^"]+)"><span class="[^"]*">'
                         r'([^<]+)</span><span class="search-where">([^<]+)<', html)
        assert link, html
        assert link.group(2) == "h1 · 192.0.2.101"
        assert link.group(3).startswith("r3 GigabitEthernet2 · VLAN 10 · last seen ")
        href, _hash, anchor = link.group(1).partition("#")
        assert "/v2/device/r3" in href and "tab=intent" in href
        assert anchor == "ifa-at-GigabitEthernet2"
        assert lab["client"].get(href).status_code == 200
        assert '<div class="search-grp" role="presentation">Endpoints</div>' in html

    def test_endpoints_never_read_or_unreadable_are_said(self, lab, monkeypatch):  # noqa: F811
        _r, html = _drop(lab, "2001:db8:10::101")
        assert "Lab's endpoints are not held (" in html and "so none is offered" in html
        _r, name = _drop(lab, "r3")
        assert "endpoints are not held" not in name

        asked = []

        def broken(network):
            asked.append(network)
            raise OSError("the stored value is unreadable")
        monkeypatch.setattr("modules.endpoints.stored", broken)
        _r, html = _drop(lab, "192.0.2.101")
        assert asked == ["Lab"], asked
        assert "Lab's endpoints are not held (the stored value is unreadable)" in html

    def test_where_it_was_before_is_drawn_and_opens_its_moves(self, lab, held_hosts,  # noqa: F811
                                                              monkeypatch):
        """C1793: from the endpoint history, its times in the viewer's zone (a <time>), the
        link History's own moves; a record that cannot be read is said."""
        from modules import endpoint_history
        was = {"device": "r3", "interface": "GigabitEthernet3", "vlan": "20", "port_name": "",
               "since": "2023-11-01T08:00:00Z", "last_seen": "2023-11-09T08:00:00Z"}
        row = dict(HOSTS[0], kind="change", event="moved", key="k1",
                   at="2023-11-14T19:13:20Z", was=was)
        held_hosts(HOSTS)
        asked = []
        monkeypatch.setattr(endpoint_history, "read", lambda n: asked.append(n) or {
            "state": "ok", "rows": [row], "error": ""})
        _r, html = _drop(lab, "h1")
        assert asked == ["Lab"], asked
        group = html.split("Where it was before</div>", 1)[1]
        link = re.search(r'href="([^"]+)"', group).group(1)
        assert "r3 GigabitEthernet3 · VLAN 20 · " in group
        assert 'datetime="2023-11-01T08:00:00Z"' in group
        page = lab["client"].get(_h.unescape(link))
        assert page.status_code == 200 and "kind=endpoints" in link and "device=r3" in link
        monkeypatch.setattr(endpoint_history, "read", lambda n: {
            "state": "unreadable", "rows": [], "error": "the file is not JSON lines"})
        _r, html = _drop(lab, "h1")
        assert "Where h1 was before could not be read (the file is not JSON lines)" in html


# ------------------------------------------------ typed in a real browser, where Firefox runs

SETTLED = "document.readyState === 'complete' && !!window.NMAS"


@pytest.fixture
def served(lab, live_browser):  # noqa: F811
    browser, srv, b = live_browser
    yield {"b": b, "srv": srv}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()


def _type(b, text):
    b.js("var i = document.querySelector('form.jump input[name=name]'); i.focus();"
         f" i.value = {text!r}; i.dispatchEvent(new Event('input', {{bubbles: true}}));")


class TestTypedInARealBrowser:
    def test_the_answers_open_the_mark_moves_and_enter_opens_it(self, served):
        b, srv = served["b"], served["srv"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/"))
        b.wait_for(f"return {SETTLED}", 15)
        _type(b, "r")
        b.wait_for("var d = document.getElementById('search-results');"
                   " return d && !d.hidden && d.getAttribute('data-q') === 'r'"
                   " && d.querySelectorAll('.search-res').length > 1", 10)
        b.js("document.querySelector('form.jump input[name=name]').dispatchEvent("
             "new KeyboardEvent('keydown', {key: 'ArrowDown', bubbles: true}))")
        second = b.js("var l = document.querySelectorAll('#search-results .search-res');"
                      " return l[1].classList.contains('on') && !l[0].classList.contains('on')"
                      " ? l[1].getAttribute('href') : ''")
        assert second, "ArrowDown did not move the mark to the second answer"
        b.js("document.querySelector('form.jump').requestSubmit()")
        b.wait_for(f"return location.pathname + location.search === {second!r} || "
                   f"location.href.endsWith({second!r})", 10)

    def test_with_nothing_found_enter_opens_a_device_by_name(self, served):
        b, srv = served["b"], served["srv"]
        b.go(srv.url("/v2/"))
        b.wait_for(f"return {SETTLED}", 15)
        _type(b, "r9")
        b.wait_for("var d = document.getElementById('search-results');"
                   " return d && d.getAttribute('data-q') === 'r9'", 10)
        _type(b, "zz9")
        b.wait_for("var d = document.getElementById('search-results');"
                   " return d && d.getAttribute('data-q') === 'zz9'"
                   " && !d.querySelector('.search-res')", 10)
        b.js("document.querySelector('form.jump').requestSubmit()")
        b.wait_for("return location.pathname === '/v2/device/zz9'", 10)
        # Esc closes the answers.
        b.go(srv.url("/v2/"))
        b.wait_for(f"return {SETTLED}", 15)
        _type(b, "r")
        b.wait_for("return !document.getElementById('search-results').hidden", 10)
        b.js("document.querySelector('form.jump input[name=name]').dispatchEvent("
             "new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
        assert b.js("return document.getElementById('search-results').hidden") is True

    def test_an_endpoint_s_answer_opens_at_its_port_in_a_folded_card(self, served, held_hosts,
                                                                     tmp_path):
        """C1783: Enter on h1 opens r3's Configuration at h1's port, shown though the card folds
        a device's interfaces past twelve."""
        import subprocess

        import yaml
        repo = tmp_path / "lab" / "config_repo"
        (repo / "host_vars").mkdir(exist_ok=True)
        (repo / "host_vars" / "r3.yml").write_text(yaml.safe_dump({"hostname": "r3", "interfaces": [
            {"name": f"GigabitEthernet{n}", "ipv4": f"198.51.100.{n} 255.255.255.255"}
            for n in range(1, 31)]}), encoding="utf-8")
        git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run([*git, "add", "host_vars/r3.yml"], check=True)
        subprocess.run([*git, "commit", "-qm", "r3's intent"], check=True)
        held_hosts([dict(HOSTS[0], interface="GigabitEthernet28")])
        b, srv = served["b"], served["srv"]
        b.go(srv.url("/v2/"))
        b.wait_for(f"return {SETTLED}", 15)
        _type(b, "2001:db8:10::101")
        b.wait_for("var d = document.getElementById('search-results');"
                   " return d && d.getAttribute('data-q') === '2001:db8:10::101'"
                   " && !!d.querySelector('.search-res')", 10)
        b.js("document.querySelector('form.jump').requestSubmit()")
        b.wait_for("return location.hash === '#ifa-at-GigabitEthernet28'", 10)
        b.wait_for("var r = document.getElementById('ifa-at-GigabitEthernet28');"
                   " if (!r) return false; var q = r.getBoundingClientRect();"
                   " return q.height > 0 && q.top >= 0 && q.bottom <= window.innerHeight", 10)


# ── settings and incidents (C3589) ─────────────────────────────────────────────

HELD_INCIDENTS = {"rows": [
    {"id": "inc-0001", "title": "Gi0/1 err-disabled on s1", "device": "s1",
     "state_words": "fixed", "resolved": True, "href": "/v2/incident/inc-0001"},
    {"id": "inc-0002", "title": "OSPF neighbour lost on r3", "device": "r3",
     "state_words": "needs a person", "resolved": False, "href": "/v2/incident/inc-0002"},
    {"id": "inc-0003", "title": "Gi0/2 err-disabled on s1", "device": "s1",
     "state_words": "Mercury is fixing it now", "resolved": False,
     "href": "/v2/incident/inc-0003"}], "unreadable": []}


class TestSettingsAndIncidentsAreFound:
    """C3589: the top bar's one search found devices, commands and pages, never a setting's
    card or an incident."""

    @staticmethod
    def _settings(q):
        from modules import settings_index
        return settings_index.find(q, "Lab")

    def test_a_setting_by_its_words_opens_its_card(self, lab):  # noqa: F811
        from modules import settings_index
        with lab["client"].application.test_request_context():
            want = [m for m in settings_index.find("drift", "Lab")["matches"] if m.get("href")]
            assert want, "floor: a setting about drift is declared and set on a card"
            got = S.find("Lab", "drift", [], settings=self._settings)["settings"]
        assert got and got[0] == {"words": want[0]["label"], "href": want[0]["href"],
                                  "where": want[0]["where"]}, got
        assert len(got) <= S.LIMITS["settings"]

    def test_a_setting_no_screen_sets_is_not_offered(self):
        planted = {"matches": [
            {"label": "Hidden", "href": "", "where": "set by no screen"},
            {"label": "Shown", "href": "/v2/settings/network/Lab#card-x", "where": "Lab › X"}]}
        got = S.find("Lab", "x", [], settings=lambda q: planted)["settings"]
        assert [g["words"] for g in got] == ["Shown"], got

    def test_an_incident_by_title_device_or_id_the_open_ones_first(self):
        got = S.find("Lab", "err-disabled", [], incidents=HELD_INCIDENTS)["incidents"]
        assert [g["href"] for g in got] == ["/v2/incident/inc-0003", "/v2/incident/inc-0001"]
        assert got[0]["where"] == "s1 · Mercury is fixing it now", got
        by_device = S.find("Lab", "r3", [], incidents=HELD_INCIDENTS)["incidents"]
        assert [g["words"] for g in by_device] == ["OSPF neighbour lost on r3"]
        by_id = S.find("Lab", "inc-0001", [], incidents=HELD_INCIDENTS)["incidents"]
        assert [g["href"] for g in by_id] == ["/v2/incident/inc-0001"]
        assert S.find("Lab", "zz9", [], incidents=HELD_INCIDENTS)["incidents"] == []

    def test_unreadable_incidents_are_said(self):
        got = S.find("Lab", "r3", [], incidents={"rows": [], "unreadable": [
            "Lab's heal step log cannot be read: denied"]})
        assert got["no_incidents"] == "Lab's heal step log cannot be read: denied"

    def test_both_groups_are_drawn_as_links_that_open(self, lab, monkeypatch):  # noqa: F811
        monkeypatch.setattr("modules.incidents_list.held_shared",
                            lambda network: dict(HELD_INCIDENTS, held_at=0))
        _r, html = _drop(lab, "drift")
        assert '<div class="search-grp" role="presentation">Settings</div>' in html, html[:900]
        with lab["client"].application.test_request_context():
            settings = [m["href"] for m in self._settings("drift")["matches"]
                        if m.get("href")][:S.LIMITS["settings"]]
        assert settings, "floor: a setting about drift is set on a card"
        for href in settings:
            assert 'href="%s"' % href in html, (href, html[:900])   # the drop is unescaped
            assert lab["client"].get(href).status_code == 200, href
        _r, html = _drop(lab, "err-disabled")
        assert '<div class="search-grp" role="presentation">Incidents</div>' in html
        assert 'href="/v2/incident/inc-0003?list=Lab"' in html     # opened in its network
        monkeypatch.setattr("modules.incidents_list.held_shared", lambda network: {
            "rows": [], "unreadable": ["the incidents store cannot be read: denied"]})
        _r, html = _drop(lab, "r3")
        assert ("Lab's incidents could not all be read (the incidents store cannot be read: "
                "denied)") in html
