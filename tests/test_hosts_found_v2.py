"""SDN › Apps' Hosts found card (C2973; board "Hosts found"; routes/sdn_hosts_v2.py, templates/v2/
_sdn_hosts.html, modules/readers/hosts_found.py) through the real routes, on
tests/test_hosts_op.py's NetBox and endpoints.

- the card at rest draws the reader's stored comparison and never asks NetBox;
- the preview, a rename, an untick and the confirm each act on the one job, and NetBox holds
  exactly what the card drew; History lists the run;
- each refusal is drawn in the card's place, and nothing is written;
- a network the reader does not cover draws no card;
- in a real browser: rename, untick, confirm, and the result in place."""
import re
from html import unescape

import pytest

from modules import reader_job
from modules.nsot import hosts_op as O
from modules.readers import hosts_found as R
from modules.sdn import connections as C
from tests.test_hosts_op import MAC, MAC2, made, seen, world  # noqa: F401 - the fixture
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

NET = "Default"


@pytest.fixture
def ui(networks, world, monkeypatch):  # noqa: F811 - the fixtures
    monkeypatch.setattr("modules.inventory.source_config.load",
                        lambda name: {"source": "netbox", "filters": {"role": "switch"}})
    C.save_connection(NET, {"name": "lab-controller", "kind": "ryu",
                            "url": "http://192.0.2.40:8080"}, actor="op@example.com")
    import app as A
    world["client"] = A.app.test_client()
    return world


def text(r):
    return unescape(re.sub(r"\s+", " ", r.get_data(as_text=True)))


def at_rest(ui, q=""):
    return text(ui["client"].get("/v2/sdn/hosts", query_string={"list": NET, "q": q}))


def compare(ui):
    doc = reader_job.run_once(R.READER, announce=None)
    assert doc["last_attempt"]["ok"], doc["last_attempt"]


def job_of(html):
    return re.search(r'(?:job=|name="job" value=")([0-9a-f]{32})', html).group(1)


def preview(ui, mac=""):
    """Add hosts…, its job's card once it has landed."""
    r = ui["client"].post("/v2/sdn/hosts/preview", data={"list": NET, "mac": mac})
    html = text(r)
    return html if r.status_code != 202 else text(
        ui["client"].get(f"/v2/sdn/hosts?list={NET}&job={job_of(html)}"))


def confirm(ui, html):
    """The preview's confirm pressed: its answer, and the job's card once it has landed."""
    job = job_of(html)
    r = ui["client"].post("/v2/sdn/hosts/confirm", data={"list": NET, "job": job, "hash": re.search(
        r'name="hash" value="([0-9a-f]{64})"', html).group(1)})
    return r, text(ui["client"].get(f"/v2/sdn/hosts?list={NET}&job={job}"))


class TestTheCardAtRest:
    def test_before_the_first_comparison_it_says_so_and_offers_nothing(self, ui):
        html = text(ui["client"].get(f"/v2/sdn/apps?list={NET}"))
        assert 'id="hosts-found"' in html and "not compared yet" in html
        assert "to NetBox…" not in html
        assert reader_job.read_cached(R.NAME)["state"] == "absent", "a page read runs no reader"

    def test_it_leads_with_the_count_and_never_asks_netbox(self, ui, monkeypatch):
        ui["endpoints"] += [seen(MAC2, port="Gi9/9", addresses=[]),
                            seen("00:00:5e:00:01:01", port="GigabitEthernet1/0/4")]
        compare(ui)
        monkeypatch.setattr("modules.nsot.export.collect",
                            lambda *a, **k: pytest.fail("the page asked NetBox"))
        html = at_rest(ui)
        assert "<strong>1 host on Default is not in NetBox.</strong>" in html
        assert "Add 1 host to NetBox…" in html and "1 was left out" in html
        assert re.search(r'the switches and controllers were read <time[^>]*'
                         r'datetime="2026-12-20T02:00:00Z"', html), html[:900]
        assert "host-020000000009" in html and "192.0.2.50, 2001:db8::50" in html
        assert "it is on edge1 Gi9/9, and NetBox holds no such interface" in html
        assert R.stored(NET)["counts"]["new"] == 1

    def test_a_hosts_maker_names_it_is_drawn_and_finds_it(self, ui):
        dell = "f4:8e:38:00:00:03"
        ui["endpoints"].append(seen(dell, port="GigabitEthernet1/0/4", addresses=[]))
        compare(ui)
        html = at_rest(ui, "dell inc")
        assert "dell-f48e38000003" in html and "Dell Inc.</span>" in html
        assert "host-020000000009" not in html, "a made-up MAC has no maker to be found by"
        O.start_confirm(job := O.start_preview(NET, "alice"), O.card(NET, job)["hash"], False,
                        "alice")
        assert "dell-f48e38000003" in [d["name"] for d in made(ui["nb"], "dcim/devices")]

    def test_a_search_narrows_every_group(self, ui):
        ui["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
        compare(ui)
        assert R.stored(NET)["counts"]["new"] == 2
        html = at_rest(ui, "2001:db8::50")
        assert "host-020000000009" in html and "host-02000000000a" not in html
        assert "No host matches “web9”." in at_rest(ui, "web9")
        assert R.stored(NET)["counts"]["new"] == 2, "a search narrows the page, not the store"

    def test_every_host_known_offers_no_button(self, ui):
        O.start_confirm(job := O.start_preview(NET, "alice"), O.card(NET, job)["hash"], False,
                        "alice")
        compare(ui)
        html = at_rest(ui)
        assert "Every host on Default is in NetBox." in html and "to NetBox…" not in html
        assert R.stored(NET)["counts"]["known"] == 1

    def test_a_failed_comparison_is_said_and_the_one_before_kept(self, ui, monkeypatch):
        compare(ui)
        monkeypatch.setattr("modules.nsot.export.collect", lambda n, **kw: {
            "ok": False, "error": "NetBox answered 502", "records": {}, "netbox_version": ""})
        assert reader_job.run_once(R.READER, announce=None)["last_attempt"]["ok"] is False
        html = at_rest(ui)
        assert "The newest comparison failed" in html and "NetBox answered 502" in html
        assert "host-020000000009" in html
        assert R.stored(NET)["counts"]["new"] == 1

    @pytest.mark.parametrize("why", ["no controller", "its own list"])
    def test_a_network_not_covered_draws_no_card(self, ui, monkeypatch, why):
        if why == "no controller":
            monkeypatch.setattr(C, "connections", lambda n: {"state": "none", "connections": []})
        else:
            monkeypatch.setattr("modules.inventory.source_config.load",
                                lambda n: {"source": "local", "filters": {}})
        assert 'id="hosts-found"' not in text(ui["client"].get(f"/v2/sdn/apps?list={NET}"))
        # With no controller the hosts are still compared: the card is the NetBox page's.
        assert (NET in R.population()) is (why == "no controller")


@pytest.fixture
def no_controller(ui, monkeypatch):
    """The same network with no controller connected: a traditional one, its devices NetBox's."""
    monkeypatch.setattr(C, "connections", lambda n: {"state": "none", "connections": []})
    return ui


def netbox_page(ui):
    return text(ui["client"].get(f"/v2/netbox?list={NET}"))


class TestOnTheNetBoxPage:
    """C2973, the board's Phase 2: a network with no controller draws the card on Source of
    truth › NetBox, the one operation behind it, with nothing said of what it has none of."""

    def test_its_hosts_are_compared_and_drawn_there(self, no_controller):
        assert "not compared yet" in netbox_page(no_controller)
        compare(no_controller)
        html = netbox_page(no_controller)
        assert "<strong>1 host on Default is not in NetBox.</strong>" in html
        assert "host-020000000009" in html and "Add 1 host to NetBox…" in html
        assert "; the switches were read <time" in html
        assert R.home(NET) == "netbox" and R.stored(NET)["counts"]["new"] == 1

    @pytest.mark.parametrize("why", ["a controller", "its own list"])
    def test_a_network_whose_card_is_elsewhere_or_nowhere_draws_none(self, ui, monkeypatch, why):
        if why == "its own list":
            monkeypatch.setattr("modules.inventory.source_config.load",
                                lambda n: {"source": "local", "filters": {}})
        html = netbox_page(ui)
        assert 'id="netbox-networks"' in html and 'id="hosts-found"' not in html
        assert R.home(NET) == ("" if why == "its own list" else "sdn")

    def test_the_hosts_are_written_and_every_way_back_is_this_page(self, no_controller):
        html = preview(no_controller)
        assert "NSOT export" not in html and "a controller" not in html
        assert 'href="/v2/netbox?list=Default"' in html and "/v2/sdn/apps" not in html
        r, done = confirm(no_controller, html)
        assert r.status_code == 202 and "Added 1 host to NetBox" in done
        assert "Export from NetBox next" not in done and "/v2/sdn/apps" not in done
        assert [d["name"] for d in made(no_controller["nb"], "dcim/devices")] == [
            "host-020000000009"]

    def test_a_refusal_goes_back_there_too(self, no_controller):
        html = text(no_controller["client"].post("/v2/sdn/hosts/preview",
                                                 data={"list": NET, "mac": "zz"}))
        assert "is not a MAC address" in html and 'href="/v2/netbox?list=Default"' in html
        assert not no_controller["nb"].posts


class TestTheOperation:
    def test_a_rename_an_untick_and_the_confirm_write_what_the_card_drew(self, ui):
        ui["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
        html = preview(ui)
        assert "Add 2 hosts to NetBox" in html and not ui["nb"].posts
        r = ui["client"].post("/v2/sdn/hosts/choose", data={
            "list": NET, "job": job_of(html), "mac": [MAC, MAC2], "name": ["web1", "web2"],
            "on": [MAC]})
        html = text(r)
        assert "Add 1 host to NetBox" in html and 'value="web1"' in html
        r, html = confirm(ui, html)
        assert r.status_code == 202
        assert "Added 1 host to NetBox" in html and "web1 added" in html
        assert [d["name"] for d in made(ui["nb"], "dcim/devices")] == ["web1"]
        page = text(ui["client"].get(f"/v2/history?kind=netbox&list={NET}"))
        assert "1 host added to NetBox: web1" in page

    def test_the_confirm_names_the_person_and_needs_one(self, ui):
        from modules import netbox_jobs as J
        from modules.route_gates import GATES

        drawn = preview(ui)
        _r, html = confirm(ui, drawn)
        assert J.read(job_of(drawn))["actor"] == "test-person@example.invalid"
        assert GATES["sdn_hosts_v2.confirm"].kind == GATES["netbox_v2.confirm"].kind == "approve"

    def test_a_confirm_of_another_hash_writes_nothing_and_keeps_the_preview(self, ui):
        html = preview(ui)
        r = ui["client"].post("/v2/sdn/hosts/confirm", data={
            "list": NET, "job": job_of(html), "hash": "f" * 64})
        assert r.status_code == 409 and "the page confirmed ffffffff" in text(r)
        assert not ui["nb"].posts and confirm(ui, html)[0].status_code == 202

    def test_a_job_nobody_started_is_refused(self, ui):
        r = ui["client"].post("/v2/sdn/hosts/confirm", data={"list": NET, "job": "0" * 32,
                                                             "hash": "f" * 64})
        assert r.status_code == 409 and "preview again" in text(r) and not ui["nb"].posts

    def test_writes_off_draws_the_box_that_turns_them_on(self, ui):
        ui["writes"] = False
        html = preview(ui)
        assert 'name="permit_writes"' in html
        _r, html = confirm(ui, html)
        assert "Nothing was written to NetBox" in html and "NetBox writes are off" in html
        assert "Hosts to NetBox: nothing was written: " in text(
            ui["client"].get(f"/v2/history?kind=netbox&list={NET}"))
        assert not ui["nb"].posts

    def test_a_partial_result_is_never_green(self, ui):
        ui["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
        ui["nb"].fail_post = lambda e, p: e == "dcim/cables" and "host-020000000009" in p["label"]
        _r, html = confirm(ui, preview(ui))
        assert "Added 1 of 2 hosts to NetBox" in html and "badge-ok" not in html
        assert "host-020000000009 failed:</strong>" in html and "planted refusal" in html
        page = text(ui["client"].get(f"/v2/history?kind=netbox&list={NET}"))
        assert "1 of 2 hosts added to NetBox: host-02000000000a" in page
        assert "host-020000000009: " in page and "partly done" in page
        assert "What was made for it was removed again." in html
        assert [d["name"] for d in ui["nb"].objects("dcim/devices")] == ["edge1",
                                                                        "host-02000000000a"]

    def test_a_moved_hosts_cable_is_previewed_from_its_row_and_moved(self, ui):
        confirm(ui, preview(ui))
        ui["endpoints"] = [seen(port="GigabitEthernet1/0/5")]
        compare(ui)
        assert "Update its cable…" in at_rest(ui)
        html = preview(ui, MAC)
        assert ("cable moves from edge1 GigabitEthernet1/0/3 to <strong>edge1 "
                "GigabitEthernet1/0/5</strong>") in html
        _r, html = confirm(ui, html)
        assert "cable moved to edge1 GigabitEthernet1/0/5" in html
        page = text(ui["client"].get(f"/v2/history?kind=netbox&list={NET}"))
        assert ("host-020000000009's cable moved from edge1 GigabitEthernet1/0/3 to edge1 "
                "GigabitEthernet1/0/5") in page
        assert ui["nb"].objects("dcim/cables")[0]["a_terminations"][0]["object_id"] == 105

    def test_a_mac_that_is_none_is_refused(self, ui):
        r = ui["client"].post("/v2/sdn/hosts/preview", data={"list": NET, "mac": "zz"})
        assert r.status_code == 400 and "'zz' is not a MAC address" in text(r)
        assert not ui["nb"].posts


def test_in_a_browser_the_netbox_pages_card_holds_a_preview_and_adds_the_host(no_controller):
    """The page redraws the card as a comparison lands; one that lands while a person reads the
    preview must not take it away (C2001), and after Cancel the card is the new comparison."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    ui = no_controller
    compare(ui)
    lands = "document.body.dispatchEvent(new CustomEvent('nmas:sdn', {bubbles: true}))"
    # The card's heading may be absent for a moment while Close swaps the card back (CI #2973):
    # read as not yet, so a wait polls it again; an absent heading never equals a title.
    heading = "return document.querySelector('#netbox-hosts h2')?.textContent === "
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url(f"/v2/netbox?list={NET}"))
            b.wait_for("return !!document.querySelector('#netbox-hosts form.apps-act button')", 20)
            b.click("#netbox-hosts form.apps-act button")
            b.wait_for("return !!document.querySelector('#netbox-hosts input[name=hash]')", 30)
            ui["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
            compare(ui)
            b.js(lands)
            b.wait_for("return document.querySelector('#netbox-hosts').textContent"
                       ".includes('Paused while you review this')", 20)
            assert b.js(heading + "'Add 1 host to NetBox'"), "the redraw took the preview away"
            b.click("#netbox-hosts button[type=submit].btn-primary")
            b.wait_for(heading + "'Added 1 host to NetBox'", 30)
            # The write's announcement wakes the hosts-found reader (`reader_wakes`), whose
            # read after the write may land before Close or not (CI #2997: it did, and the
            # card said 1 host where this waited for the 2 read before it). The read the wake
            # makes is made here, so Close draws the comparison after the write either way:
            # the host added is in NetBox, and the one seen since is not.
            compare(ui)
            b.js("Array.from(document.querySelectorAll('#hosts-found .apps-acts a'))"
                 ".find(a => a.textContent === 'Close').click()")
            b.wait_for(heading + "'Hosts found' && document.querySelector('#netbox-hosts')"
                                 ".textContent.includes('1 host on Default is not in NetBox')", 20)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert len(made(ui["nb"], "dcim/devices")) == 1


def test_in_a_browser_a_rename_redraws_the_preview_and_the_confirm_adds_it(ui):
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    ui["endpoints"].append(seen(MAC2, port="GigabitEthernet1/0/4", addresses=[]))
    compare(ui)
    # The choices' form is in the page before htmx binds its change trigger (htmx 2 processes
    # swapped content in its settle task, after the swap): an event sent in between posts
    # nothing, and the card never redraws (CI #2818, 8968a1cb: "Add 1 host" not drawn in 20 s).
    # Each event waits for the form htmx has bound (its `initHash`).
    bound = ("var f = document.querySelector('#hosts-found form[hx-trigger=change]');"
             "return !!(f && f['htmx-internal-data'] && f['htmx-internal-data'].initHash)")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url(f"/v2/sdn/apps?list={NET}"))
            b.wait_for("return !!document.querySelector('#hosts-found button')", 20)
            b.click("#hosts-found form.apps-act button")
            b.wait_for("return !!document.querySelector('#hosts-found input[name=job]')", 30)
            b.wait_for(bound, 20)
            b.js("var n = document.querySelector('#hosts-found input[type=text]');"
                 "n.value = 'web1'; n.dispatchEvent(new Event('change', {bubbles: true}));")
            b.wait_for("var h = document.querySelector('#hosts-found input[name=hash]');"
                       "return !!h && document.querySelector('#hosts-found input[type=text]')"
                       ".defaultValue === 'web1'", 20)
            b.wait_for(bound, 20)
            b.js("document.querySelectorAll('#hosts-found input[type=checkbox]')[1].click()")
            b.wait_for("return document.querySelector('#hosts-found h2').textContent === "
                       "'Add 1 host to NetBox'", 20)
            b.click("#hosts-found button[type=submit].btn-primary")
            b.wait_for("return document.querySelector('#hosts-found h2').textContent === "
                       "'Added 1 host to NetBox'", 30)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert [d["name"] for d in made(ui["nb"], "dcim/devices")] == ["web1"]
