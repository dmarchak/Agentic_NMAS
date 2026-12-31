"""Monitoring opens on the FLEET dashboard (the operator, 2026-10-01, as
NSOT_GUI_BRIEF 14.2 agreed): a per-network setting names it by UID, the page's
selector lists every dashboard Grafana holds and changes the view, never the
default, and Coverage is a tab beside it.

The ROLE is tested with the role's real dashboard (CLAUDE.md, "Standing facts"):
this lab's fleet dashboard is `rcn-lab-overview`, its model as Grafana returned
it on 2026-10-01 (read-only; the topology image's public hostname replaced),
14 panels in six rows, four of them types this app does not draw (an alert
list, a text panel, two logs panels), each kept in its place and saying so.
`rcn-lab1-snmp`, the panel-FILTERING fixture, appears only where a test is
about filtering: a dashboard chosen here draws the panels a device page leaves
out. On test_device_v2's lab: the real app, the real dashboards reader, real
`api/ds/query` answers.
"""

import json
import re

import pytest

from modules import device

from tests.test_device_v2 import (FILTERING_FIXTURE, _fixture, _get, _get_json,  # noqa: F401
                                  _dashboard_gets, _reread_dashboards, _text, lab, own_fleet)

FLEET = "rcn-lab-overview"
NOT_DRAWN_HERE = {2: "alertlist", 20: "text", 17: "logs", 18: "logs"}


def _panels(html):
    return re.findall(r'data-panel-src="([^"]*)"', html)


def _elsewhere(html):
    return re.findall(r'<section class="panel panel-elsewhere[^>]*>\s*<div class="panel-head"><h3[^>]*>([^<]*)</h3>'
                      r'<span class="panel-type mono">([^<]*)</span>', html)


class TestTheFleetPage:
    def test_with_no_fleet_dashboard_set_it_says_so_and_offers_every_dashboard(self, lab):
        lab["fake"].gets.clear()
        r, html = _get(lab, "/v2/monitoring")
        # The offer is the dashboards reader's list: the page asks Grafana for none (C3166).
        assert _dashboard_gets(lab) == [], _dashboard_gets(lab)
        assert r.status_code == 200
        text = _text(html)
        assert "No fleet dashboard is set for Lab." in text
        assert "Fleet dashboard UID" in text and _panels(html) == []
        assert re.search(r"Every dashboard Grafana holds: \d+\.", text)
        assert f'href="/v2/monitoring?list=Lab&amp;dashboard={FLEET}&amp;range=1h"' in html

    def test_the_labs_fleet_dashboard_draws_every_panel_in_its_place(self, lab):
        own_fleet(lab, FLEET)
        _r, html = _get(lab, "/v2/monitoring")
        model = _fixture("dashboards", f"{FLEET}.json")
        native = [p["id"] for p in model["panels"] if p["type"] not in ("row", *NOT_DRAWN_HERE.values())]
        sourced = [int(re.search(r"/(\d+)\?", s).group(1)) for s in _panels(html)]
        assert len(native) == 10 and sorted(sourced) == sorted(native)
        assert all(re.fullmatch(rf"/v2/monitoring/panel/{FLEET}/\d+\?list=Lab&amp;range=1h", s) for s in _panels(html))
        assert sorted(t for _title, t in _elsewhere(html)) == sorted(NOT_DRAWN_HERE.values())
        assert html.count("Grafana draws it, this page does not.") == 4
        for row in ("Health and alerts", "Reachability and latency", "Traps and syslog"):
            assert re.search(rf'<h2 class="panel-row">{row}', html), row
        assert re.search(r'<span class="grow">[^<]*</span><span class="mono muted">rcn-lab-overview</span>'
                         r' <span class="badge badge-info">default</span>', html)

    def test_c870_a_panel_s_own_description_is_on_its_title_s_hover(self, lab):
        """C870: Mercury carried each Grafana panel's description and drew it nowhere."""
        import html as H
        own_fleet(lab, FLEET)
        _get(lab, "/v2/monitoring")
        lab["fake"].gets.clear()
        _r, html = _get(lab, "/v2/monitoring")
        # Drawn from the dashboards the background holds: the page asks Grafana for none.
        assert _dashboard_gets(lab) == [], _dashboard_gets(lab)
        heads = dict((H.unescape(t), H.unescape(h)) for h, t in re.findall(
            r'<h3 title="([^"]*)">([^<]*)</h3>', html))
        assert heads.get("Devices online", "").startswith("SNMP-reachable devices out of 9."), \
            heads
        # The hover is the panel's own description, as the dashboards reader reads the model.
        from modules.readers import grafana_dashboards as G
        own = {p["title"]: p.get("description") for p in G._panels(
            _fixture("dashboards", f"{FLEET}.json")) if p.get("type") != "row"}  # noqa: SLF001
        assert heads.get("Devices online") == own["Devices online"], (heads, own)

    @pytest.mark.parametrize("ids, said", [
        (["organize", "reduce"], "1 transformation not applied"),
        (["reduce", "merge", "filterByValue"], "3 transformations not applied"),
        (["organize"], None), ([], None)],
        ids=["organize-and-one", "three-unapplied", "organize-alone", "none"])
    def test_c870_a_panel_says_how_many_of_its_transformations_are_not_applied(
            self, lab, ids, said):
        """C870: a panel whose Grafana transformations Mercury does not apply (all but
        `organize`) could differ from Grafana's, unsaid. Read by the reader, drawn by the head."""
        import app as A
        from flask import render_template_string
        from modules.readers import grafana_dashboards as GD
        (p,) = GD._panels({"panels": [{"id": 1, "type": "timeseries", "title": "T",
                                       "transformations": [{"id": i, "options": {}}
                                                           for i in ids]}]})
        with A.app.test_request_context("/"):
            head = render_template_string(
                '{% from "v2/_macros.html" import panel_head %}{{ panel_head(p) }}', p=p)
        got = re.findall(r'class="panel-unapplied[^"]*"[^>]*>([^<]*)<', head)
        assert got == ([said] if said else []), head
        assert '<h3>T</h3>' in head, "no description, no hover"

    def test_a_panel_grafana_draws_links_to_it_where_grafanas_address_is_known(self, lab):
        own_fleet(lab, FLEET)
        lab["settings"].update(grafana_url="http://grafana.example.invalid:3000")
        lab["fake"].gets.clear()
        asked = len(lab["fake"].queries)
        _r, html = _get(lab, "/v2/monitoring")
        for pid in NOT_DRAWN_HERE:
            assert f'href="http://grafana.example.invalid:3000/d/{FLEET}?viewPanel={pid}"' in html
        assert "(reachable from the LAN only)" in html
        lab["settings"]["grafana_url"] = ""
        _r, html = _get(lab, "/v2/monitoring")
        assert "viewPanel" not in html and html.count("Grafana draws it, this page does not.") == 4
        # A link to Grafana's own panel, never a read of it by the page (C3166).
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_a_filtering_dashboard_chosen_here_draws_what_a_device_page_leaves_out(self, lab):
        """FILTERING, named as such: the fixture's 8 panels, 4 selecting a device."""
        lab["fake"].gets.clear()
        asked = len(lab["fake"].queries)
        _r, html = _get(lab, f"/v2/monitoring?dashboard={FILTERING_FIXTURE}")
        _r, dev = _get(lab, "/v2/device/r3/monitoring")
        assert len(_panels(html)) + len(_elsewhere(html)) == 8 and len(_panels(dev)) == 4
        assert "4 panels left out" in _text(dev) and "left out" not in _text(html)
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_choosing_a_dashboard_changes_the_view_never_the_setting(self, lab):
        own_fleet(lab, FLEET)
        _r, html = _get(lab, f"/v2/monitoring?dashboard={FILTERING_FIXTURE}")
        assert f"/v2/monitoring/panel/{FILTERING_FIXTURE}/" in html and f"/panel/{FLEET}/" not in html
        from modules import list_settings as L
        assert L.resolve("Lab", "grafana_fleet_dashboard_uid") == (FLEET, L.SET_HERE)

    def test_a_uid_grafana_says_is_gone_is_said_as_its_answer(self, lab):
        own_fleet(lab, "no-such-dashboard")
        del lab["fake"].gets[:]
        _r, html = _get(lab, "/v2/monitoring")
        text = _text(html)
        # Until the dashboards reader has asked, the page says so and asks nothing (C3166).
        assert "is not in the stored list, and Grafana has not been asked about it" in text
        assert _panels(html) == [] and _dashboard_gets(lab) == []
        _reread_dashboards(lab)
        _r, html = _get(lab, "/v2/monitoring")
        text = _text(html)
        assert "Grafana holds no dashboard with UID no-such-dashboard" in text
        assert "by Mercury's dashboards reader" in text and _panels(html) == []

    def test_a_panel_is_the_dashboards_own_query(self, lab):
        own_fleet(lab, FLEET)
        _r, html = _get(lab, "/v2/monitoring")
        src = _panels(html)[0]
        code, body = _get_json(lab, src)
        assert code == 200 and "read_at" in body
        assert lab["fake"].queries, "nothing reached Grafana"
        code, body = _get_json(lab, f"/v2/monitoring/panel/{FLEET}/99999?range=1h")
        assert code == 404 and body["error"] == f"{FLEET} holds no panel 99999"
        pid = src.split("/")[-1].split("?")[0]
        code, body = _get_json(lab, f"/v2/monitoring/panel/{FLEET}/{pid}?range=400d")
        assert code == 400

    def test_a_panel_grafana_draws_is_never_queried_here(self, lab):
        before = len(lab["fake"].queries)
        for pid, kind in NOT_DRAWN_HERE.items():
            code, body = _get_json(lab, f"/v2/monitoring/panel/{FLEET}/{pid}?range=1h")
            assert code == 400 and body["error"] == f"panel {pid} is a {kind} panel: Grafana draws it, this page does not"
        assert len(lab["fake"].queries) == before

    def test_the_fragment_redraws_on_the_dashboards_key(self, lab):
        lab["fake"].gets.clear()
        _r, html = _get(lab, "/v2/monitoring/dashboard")
        assert _dashboard_gets(lab) == [], "the page read a dashboard from Grafana as it drew"
        assert html.lstrip().startswith('<div class="monitoring" id="fleet"')
        assert 'hx-trigger="nmas:dashboards from:body"' in html



class TestThePageCarriesItsNetwork:
    """P.8 step 8, board A: the address carries the network, the title names it, and every
    read is that network's. Lab's dashboards drawn under Branch's name is the wrong thing that
    looks right."""

    @pytest.fixture
    def branch(self, lab, tmp_path, monkeypatch):
        from modules import config, device_page
        from modules import list_settings as L

        monkeypatch.setattr(config, "LISTS_DIR", str(tmp_path / "lists"))
        reg = json.loads(open(device.DEVICE_LISTS_CONFIG, encoding="utf-8").read())
        reg["lists"]["Branch"] = "branch"
        with open(device.DEVICE_LISTS_CONFIG, "w", encoding="utf-8") as fh:
            json.dump(reg, fh)
        assert L.write("Branch", {"grafana_url": "http://192.0.2.60:3000"})["ok"]
        asked = []
        real = device_page.grafana_client

        def client(list_name):
            asked.append(list_name)
            return real(list_name) if list_name != "Branch" else _Unreachable()

        monkeypatch.setattr(device_page, "grafana_client", client)
        return asked

    def test_the_title_and_every_link_name_the_network(self, lab):
        own_fleet(lab, FLEET)
        lab["fake"].gets.clear()
        _r, html = _get(lab, "/v2/monitoring")
        assert _dashboard_gets(lab) == [], "the page read a dashboard from Grafana as it drew"
        assert len(_panels(html)) == 10, "the panels' own requests are among the links"
        assert "<h1>Monitoring · Lab" in html
        fleet = html.split('id="fleet"', 1)[1]
        links = re.findall(r'(?:href|hx-get|hx-push-url|data-panel-src)="(/v2/monitoring[^"]*)"', fleet)
        menu = re.findall(r'data-what="the \w+ network"[^>]*\s+href="([^"]+)"', fleet)
        # The range form's request names the network, and so does its hidden field (a GET
        # form's fields are its whole query).
        form = ["/v2/monitoring/dashboard?list=Lab"]
        assert re.search(r'<input type="hidden" name="list" value="Lab">', fleet)
        # Stage 5 step 6: no Network menu of the page's own (the top bar's chooses).
        assert links.count(form[0]) == 1 and menu == []
        rest = [u for u in links if u not in form + menu]
        assert len(rest) > 10 and all("list=Lab" in u for u in rest), \
            [u for u in rest if "list=Lab" not in u]

    def test_another_network_is_its_own_grafana(self, lab, branch):
        from modules import list_settings as L

        own_fleet(lab, FLEET)
        # Branch names the same UID as its own (it never inherits one, C2324): only Lab's
        # Grafana holds it.
        assert L.write("Branch", {"grafana_fleet_dashboard_uid": FLEET})["ok"]
        _r, html = _get(lab, "/v2/monitoring?list=Branch")
        text = re.sub(r"\s+", " ", _text(html)).replace("( ", "(").replace(" )", ")")
        assert "Monitoring · Branch" in text and branch == ["Branch"], branch
        assert "from Branch's Grafana (http://192.0.2.60:3000)." in text, text
        assert "Branch's Grafana's dashboards have not been read yet." in text
        assert re.findall(r'data-what="the [^"]* dashboard"', html) == [] and \
            _panels(html) == [], "Lab's dashboards drawn under Branch's name"
        code, body = _get_json(lab, f"/v2/monitoring/panel/{FLEET}/3?list=Branch&range=1h")
        assert code == 503 and branch[-1] == "Branch", (code, body, branch)
        # The control: the same page for Lab offers Lab's Grafana's dashboards.
        _r, html = _get(lab, "/v2/monitoring?list=Lab")
        assert len(re.findall(r'data-what="the [^"]* dashboard"', html)) > 1

    def test_the_top_bar_names_the_network_shown_and_the_page_has_no_menu_of_its_own(
            self, lab, branch):
        """Premise corrected (Stage 5 step 6, the survey's Monitoring line: "Drop the page's
        own Network picker (the top bar has one)"): the page drew a Network menu of its own
        beside the top bar's. Now the top bar's label names the network the page shows, the
        address's when it names one, and its picker chooses another (network_v2.choose opens
        the same page for it); the page draws no network menu."""
        _r, html = _get(lab, "/v2/monitoring?list=Branch")
        label = html.split('class="net net-pick', 1)[1].split("</summary>", 1)[0]
        assert "Branch" in label and "Lab" not in label, label
        assert "shown=Branch" in label, "the picker is told the network the page shows"
        assert re.findall(r'data-what="the \w+ network"', html) == []
        assert "Monitoring · Branch" in html
        # Showing Branch by its address chooses nothing: the active network stays Lab.
        from modules.nsot import listref
        assert listref.active().name == "Lab", listref.active().name
        # The control: with no network in the address, the label names the active one.
        _r, html = _get(lab, "/v2/monitoring")
        label = html.split('class="net net-pick', 1)[1].split("</summary>", 1)[0]
        assert "Lab" in label and "<h1>Monitoring · Lab" in html

    def test_a_network_nobody_has_is_refused_naming_it(self, lab):
        lab["fake"].gets.clear()
        asked = len(lab["fake"].queries)
        r, _html = _get(lab, "/v2/monitoring?list=Nowhere")
        assert r.status_code == 404 and b"Nowhere" in r.data
        # Refused before any source is asked.
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"


class _Unreachable:
    """Branch's Grafana in these tests: never answers, and must not be Lab's."""

    url = "http://192.0.2.60:3000"

    def _get(self, *a, **k):
        return {"ok": False, "error": "not reachable in a test"}

    def query(self, *a, **k):
        return {"ok": False, "error": "not reachable in a test"}


class TestTheTabsAndTheSidebar:
    def test_monitoring_opens_on_dashboards_with_coverage_beside_it(self, lab):
        lab["fake"].gets.clear()
        _r, html = _get(lab, "/v2/monitoring")
        assert _dashboard_gets(lab) == [], "the page read a dashboard from Grafana as it drew"
        assert re.search(r'<a class="tab on" href="/v2/monitoring\?list=Lab" aria-current="page">Dashboards</a>', html)
        assert '<a class="tab" href="/v2/monitoring/coverage?list=Lab">Coverage</a>' in html
        # The sidebar's first Monitoring page opens the Overview (the fork's step 10a), current
        # on every Monitoring tab.
        assert re.search(r'<a class="nav-item nav-sub active" href="/v2/monitoring/overview\?list=Lab" aria-current="page">', html)

    def test_coverage_is_the_other_tab_and_keeps_monitoring_active(self, lab, monkeypatch):
        from modules import monitoring_coverage
        monkeypatch.setattr(monitoring_coverage, "fleet", lambda ref: {
            "list": "Lab", "columns": [], "profile": {"committed": False, "error": "",
                                                      "sections": []},
            "devices": [], "covered": 0, "total": 0})
        lab["fake"].gets.clear()
        _r, html = _get(lab, "/v2/monitoring/coverage")
        assert _dashboard_gets(lab) == [], "the page read a dashboard from Grafana as it drew"
        assert re.search(r'<a class="tab on" href="/v2/monitoring/coverage\?list=Lab" aria-current="page">Coverage</a>', html)
        assert re.search(r'<a class="nav-item nav-sub active" href="/v2/monitoring/overview\?list=Lab" aria-current="page">', html)

    def test_no_note_sits_under_the_controls(self, lab):
        """The operator, 2026-10-02: the retention and step note under the range controls
        crowded the dashboard selector. They are on the controls' hover and behind the (i)."""
        own_fleet(lab, FLEET)
        lab["fake"].gets.clear()
        _r, html = _get(lab, "/v2/monitoring")
        assert _dashboard_gets(lab) == [], "the page read a dashboard from Grafana as it drew"
        assert '<p class="limits">' not in html and "Prometheus serves up to" not in html
        assert re.search(r'<div class="seg" role="group" aria-label="Time range" '
                         r'title="The live store keeps 90 days\. Step 15 s for 1 hour: the step '
                         r'widens with the range\.">', html)
        assert 'data-manual="monitoring#time-range"' in html
        assert re.search(r"class=\"btn btn-select\"[^>]*title=\"Grafana's dashboard list, read ", html)

    def test_a_range_past_the_limit_is_refused_at_the_control(self, lab):
        own_fleet(lab, FLEET)
        before = len(lab["fake"].queries)
        _r, html = _get(lab, "/v2/monitoring?range=last+120d")
        form = re.search(r'<form class="range-custom".*?</form>', html, re.S).group(0)
        assert 'value="last 120d" aria-invalid="true"' in form
        assert ("Refused: the live store keeps 90 days, and no history store is set "
                "(grafana_history_datasource_uid); this range is 120 days.") in _text(form)
        assert _panels(html) == [] and "notice-warn" not in html
        # A refused range asks Grafana for nothing.
        assert len(lab["fake"].queries) == before

    def test_monitoring_has_exactly_the_signed_off_tabs(self, lab):
        """The operator, 2026-10-02: a new screen needs a mockup and a sign-off
        BEFORE it is built. IP SLA and Heartbeat were tabs that had neither;
        Monitoring holds the tabs that were signed off (Profile: C566 board A, signed off
        2026-10-07; Alerts, P1's evidence pack: built ahead of its board under the operator's
        ruling of 2026-10-25, PHASE8_PLAN 15.12, boards batched into Saturday, recorded in
        tests/signed_off_screens.py; the UX fork's step 10a, board monitoring-overview,
        self-signed under the Phase 7 mode on the proposal the operator approved 2026-12-03:
        Overview first, Explore and Logs beside Dashboards; Heartbeat, C1528's board
        heartbeat-tab, self-signed under the Phase 7 mode 2026-12-31); another is a change
        to this test, made with the operator's sign-off."""
        want = ["Overview", "Dashboards", "Explore", "Logs", "Alerts", "Coverage", "Heartbeat",
                "Profile"]
        tabs = "templates/v2/_monitoring_tabs.html"
        labels = re.findall(r'class="tab[^"]*"[^>]*>([^<]+)</a>', open(tabs, encoding="utf-8").read())
        assert labels == want
        lab["fake"].gets.clear()
        _r, html = _get(lab, "/v2/monitoring")
        assert _dashboard_gets(lab) == [], "the page read a dashboard from Grafana as it drew"
        nav = html.split('aria-label="Monitoring">', 1)[1].split("</nav>", 1)[0]
        assert re.findall(r">([^<]+)</a>", nav) == want

    def test_every_monitoring_url_carries_the_strict_policy(self, lab):
        from modules import csp
        for url in ("/v2/monitoring", "/v2/monitoring/dashboard", "/v2/monitoring/profile",
                    "/v2/monitoring/profile/table", "/v2/monitoring/profile/rows",
                    "/v2/monitoring/profile/propose", "/v2/monitoring/profile?propose=1"):
            lab["fake"].gets.clear()
            r, html = _get(lab, url)
            assert _dashboard_gets(lab) == [], f"{url} read a dashboard from Grafana as it drew"
            assert r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY, url
            assert not re.search(r"\sstyle=|\son[a-z]+=", html), url
