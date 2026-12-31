"""History › Query (C667; board A, AskLibrary): the tab sits between Timeline and Baselines; it
says what the history holds from the settings and the logs reader, never a guessed date; its
six ready-made questions are the board's, in its order, and only a built one is a link."""

import re
from html import unescape

import pytest

from tests.test_logs_v2 import web  # noqa: F401 (the Logs tests' app, with the reader's value)


def _tab(web):  # noqa: F811
    return web.get("/v2/history?tab=query").get_data(as_text=True)


def _logql_part(web, asked, args):  # noqa: F811
    """Ask your own's LogQL answer as a person sees it: the page, which asks Loki nothing
    (C3166) and draws a slot, then the part that slot asks for, by the address it drew."""
    page = web.get("/v2/history/query/metric/ask", query_string=dict(args, list="Lab")) \
        .get_data(as_text=True)
    assert asked == [], f"the page asked Loki {asked}"
    slot = re.search(r'<div id="hq-logql-slot" hx-get="([^"]+)"', page)
    assert slot, "the page drew no slot for the answer"
    return web.get(unescape(slot.group(1))).get_data(as_text=True)


def test_the_tab_sits_between_timeline_and_baselines(web, grafana):  # noqa: F811
    html = _tab(web)
    assert grafana.asked == [], "the page asked Grafana as it drew"
    tabs = re.findall(r'<a class="tab[^"]*" href="/v2/history\?tab=(\w+)"', html)
    # C708: Authorisations removed; Lab 9 B5 (board lab9-sdn H): Export after Baselines, and
    # since C4459 a button in the page's head, not a tab.
    assert tabs == ["timeline", "query", "baselines"]
    assert re.search(r'<a class="btn" href="/v2/history\?tab=export" data-history-export>Export'
                     r'</a>', html), "Export is the head's button"
    assert re.search(r'<a class="tab on" href="/v2/history\?tab=query" aria-current="page">',
                     html)


@pytest.mark.parametrize("path", ["/v2/history?tab=query", "/v2/history/query/syslog",
                                  "/v2/history/query/metric/errors",
                                  "/v2/history/query/ask/logs",
                                  "/v2/history/query/ask/metrics"])
def test_query_opens_on_its_question_with_no_repo_header(web, monkeypatch, path):  # noqa: F811
    """Stage 5 step 6 (the answer within the first screen): the repository's header (what is
    uncommitted, the remote, Push now) repeated above every Query page, pushing the question
    down; Query's pages neither read the repository's state nor draw it, and the Timeline
    still does both."""
    import routes.v2 as V
    reads = []
    real = V._history_remote
    monkeypatch.setattr(V, "_history_remote", lambda ref: reads.append(ref) or real(ref))
    r = web.get(path)
    assert r.status_code == 200, path
    assert reads == [], f"{path} read the repository's state"
    html = r.get_data(as_text=True)
    assert 'id="hist-remote"' not in html and 'id="remote-setup"' not in html
    timeline = web.get("/v2/history").get_data(as_text=True)
    assert len(reads) == 1 and 'id="hist-remote"' in timeline, "the Timeline keeps its header"


def test_the_six_questions_in_the_board_s_order_and_only_the_built_one_links(web, grafana):  # noqa: F811
    html = _tab(web)
    assert grafana.asked == [], "the page asked Grafana as it drew"
    titles = re.findall(r'class="hq-q(?: hq-later)?"[^>]*><strong>([^<]+)</strong>', html)
    assert titles == ["Interface errors and discards over time", "CPU and memory trend",
                      "Routing neighbour changes", "Syslog by device", "Restarts",
                      "Telemetry rates"]
    links = re.findall(r'<a class="hq-q" href="([^"]+)"><strong>([^<]+)', html)
    assert links == [("/v2/history/query/metric/errors", "Interface errors and discards over time"),
                     ("/v2/history/query/metric/cpu", "CPU and memory trend"),
                     ("/v2/history/query/metric/neighbours", "Routing neighbour changes"),
                     ("/v2/history/query/syslog", "Syslog by device"),
                     ("/v2/history/query/metric/restarts", "Restarts"),
                     ("/v2/history/query/metric/telemetry", "Telemetry rates")]
    assert "not built yet" not in html


def test_what_the_history_holds_comes_from_the_settings_and_the_reader(web, grafana, monkeypatch):  # noqa: F811
    from modules import history_query
    real = history_query._setting
    monkeypatch.setattr(history_query, "_setting", lambda l, k, d: {
        "metrics_live_retention_days": 45, "logs_retention_days": 730,
        "grafana_history_datasource_uid": "thanos"}.get(k, real(l, k, d)))
    text = re.sub(r"<[^>]+>", "", _tab(web))
    assert "Metrics: the last 45 days at full detail, older from the long-term store" in text
    assert grafana.asked == [], "the page asked Grafana as it drew"
    assert "Logs: kept 730 days" in text
    monkeypatch.setattr(history_query, "_setting", lambda l, k, d: {
        "grafana_history_datasource_uid": ""}.get(k, d))
    text = re.sub(r"<[^>]+>", "", _tab(web))
    assert "nothing older is kept (no long-term store is set" in text, \
        "the control: without a long-term store the strip says so"
    assert "30 Aug" not in text, "no date the tool did not measure"


def test_the_coverage_reads_nothing_per_device(web, monkeypatch):  # noqa: F811
    """A read of settings and one stored value: no device is asked."""
    from modules import connection

    opened = []

    def refuse(*a, **k):
        opened.append(a)
        raise AssertionError("the Query tab opened a device session")
    monkeypatch.setattr(connection, "open_ssh", refuse)
    assert "What the history holds" in _tab(web)
    assert opened == []


# ---------------------------------------------------------------------------
# Board B (AskMetric): a metrics question, its PromQL the question's, asked of the network's
# Grafana by the Monitoring panel's path, drawn by the same chart.
# ---------------------------------------------------------------------------

import json  # noqa: E402
import os  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANSWER = json.load(open(os.path.join(ROOT, "tests", "fixtures", "grafana", "dsquery",
                                     "throughput.json"), encoding="utf-8"))["answer"]


class _Grafana:
    """A Grafana that records each body asked and answers with a real capture."""

    def __init__(self):
        self.asked = []

    def query(self, body, timeout=20.0):
        self.asked.append(body)
        return {"ok": True, "body": ANSWER}


@pytest.fixture
def grafana(monkeypatch):
    from modules import device_page
    g = _Grafana()
    monkeypatch.setattr(device_page, "_cached", lambda name, list_name=None: (
        {"datasources": [{"uid": "prom", "type": "prometheus", "name": "Prometheus",
                          "isDefault": True}]}, "2026-10-11T09:00:00Z", ""))
    monkeypatch.setattr(device_page, "grafana_client", lambda list_name: g)
    return g


class TestTheMetricQuestion:
    def test_the_expression_carries_only_the_checked_names(self):
        from modules import history_query as H
        assert H.metric_expr("errors", {"d": "", "i": "", "range": "30d"}).startswith(
            "sum by (device) (rate(ifInDiscards")
        e = H.metric_expr("errors", {"d": "s3", "i": "Gi1/1", "range": "30d"})
        assert 'ifInDiscards{device="s3",ifName="Gi1/1"}' in e and "sum by (ifName)" in e

    @pytest.mark.parametrize("values, words", [
        ({"d": 's3"}) or vector(1'}, "is not a device name"),
        ({"d": "s3", "i": "Gi1 1"}, "is not an interface name"),
        ({"i": "Gi1"}, "choose the device first"),
        ({"range": "2y"}, "is not one of the ranges"),
    ])
    def test_a_value_it_cannot_carry_is_refused_by_name(self, values, words):
        from modules import history_query as H
        with pytest.raises(H.AskRefused) as err:
            H.metric_ask(values)
        assert words in str(err.value)

    def test_the_data_route_asks_grafana_the_question_s_query(self, web, grafana):  # noqa: F811
        r = web.get("/v2/history/query/metric/errors/data?d=s3&range=24h")
        assert r.status_code == 200, r.get_json()
        body = grafana.asked[-1]
        assert [q["expr"] for q in body["queries"]][0].startswith(
            'sum by (ifName) (rate(ifInDiscards{device="s3"}')
        assert body["from"] == "now-86400s"
        assert r.get_json()["series"], "the capture's series are drawn"

    def test_a_range_past_the_live_store_with_no_long_term_store_is_refused(self, web,  # noqa: F811
                                                                           grafana):
        r = web.get("/v2/history/query/metric/errors/data?range=1y")
        assert r.status_code == 400 and grafana.asked == []

    def test_the_page_draws_the_question_and_the_chart_island(self, web, grafana):  # noqa: F811
        html = web.get("/v2/history/query/metric/errors?d=s3&range=7d").get_data(as_text=True)
        assert grafana.asked == [], "the page asked Grafana before its chart did"
        assert ">Query</a> › Interface errors and discards over time" in html
        assert 'data-panel-src="/v2/history/query/metric/errors/data?' in html
        assert "d=s3" in html.split('data-panel-src="')[1].split('"')[0]
        assert 'sum by (ifName) (rate(ifInDiscards{device=&#34;s3&#34;}' in html
        assert re.findall(r'class="seg-btn[^"]*"[^>]*>([^<]+)</a>', html) == \
            ["24 h", "7 d", "30 d", "180 d", "1 y"]

    def test_an_unknown_question_is_not_found(self, web, grafana):  # noqa: F811
        assert web.get("/v2/history/query/metric/nope").status_code == 404
        assert web.get("/v2/history/query/metric/nope/names?d=s3").status_code == 404
        assert web.get("/v2/history/query/metric/nope/logql").status_code == 404
        assert grafana.asked == [], "an unknown question asked Grafana"

    def test_the_page_asks_grafana_nothing_and_its_part_lists_the_interfaces(self, web,  # noqa: F811
                                                                            grafana):
        """C3166: with a device chosen, the page draws the interface select at once (the chosen
        one kept, "listing its interfaces…") and asks Grafana nothing; the part its slot asks
        for asks Grafana once, for the names the question's own series carries."""
        html = web.get("/v2/history/query/metric/errors?list=Lab&d=s3&i=Gi4&range=7d").get_data(
            as_text=True)
        assert grafana.asked == [], "the page asked Grafana"
        slot = re.search(r'<span id="hq-if" class="hq-if" hx-get="([^"]+)"', html)
        assert slot and "listing its interfaces…" in html
        assert '<option value="Gi4" selected>Gi4</option>' in html, "the chosen one is kept"
        part = web.get(unescape(slot.group(1))).get_data(as_text=True)
        assert [q["expr"] for q in grafana.asked[0]["queries"]] == \
            ['count by (ifName) (ifInDiscards{device="s3"})'] and len(grafana.asked) == 1
        names = re.findall(r'<option value="([^"]+)"', part)
        assert {"Gi2", "Gi3", "Gi4", "Lo0"} <= set(names), names
        assert '<option value="Gi4" selected>' in part and "hx-get" not in part
        assert "listing its interfaces" not in part

    def test_the_interface_part_says_why_when_grafana_is_not_read(self, web,  # noqa: F811
                                                                 monkeypatch):
        from modules import device_page
        asked = []
        monkeypatch.setattr(device_page, "_cached", lambda name, list_name=None: (
            None, None, "the reader has not run"))
        monkeypatch.setattr(device_page, "grafana_client", lambda list_name: asked.append(
            list_name))
        part = web.get("/v2/history/query/metric/errors/names?list=Lab&d=s3").get_data(
            as_text=True)
        assert asked == [], "Grafana was asked with its data sources unread"
        assert ("its interfaces could not be listed: Grafana's data sources are not read yet: "
                "the reader has not run") in unescape(part)


def test_ask_your_own_fits_half_a_screen_in_a_browser(web, grafana):  # noqa: F811
    """C720 (the operator, with a shot of a half-screen window: Run not displayed, the help
    past the right edge, the query box too small): at 960 px, Run and the help sit inside the
    query card, and the box takes most of the card's width."""
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    with browser.Served(A.app) as srv, browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 960, "height": 1000})
        b.go(srv.url("/v2/history/query/metric/ask?list=Lab&lang=logql&range=30d&q="
                     "%7Bjob%3D~%22.%2B%22%7D+%7C%3D+%22%25SYS-5-CONFIG_I%22"))
        got = b.wait_for(
            "var f = document.querySelector('form.hq-ask-own'); if (!f) return null;"
            "var c = f.getBoundingClientRect();"
            "var run = f.querySelector('button[type=submit]').getBoundingClientRect();"
            "var p = f.querySelector('p').getBoundingClientRect();"
            "var t = f.querySelector('textarea').getBoundingClientRect();"
            "return [c.left, c.right, run.left, run.right, p.right, t.width / c.width,"
            " document.documentElement.scrollWidth <= window.innerWidth]", 15)
    left, right, run_l, run_r, p_r, share, no_side_scroll = got
    assert grafana.asked == [], "a LogQL question asked Grafana"
    assert left <= run_l and run_r <= right, ("Run off the card", got)
    assert p_r <= right + 1, ("the help runs past the card", got)
    assert share >= 0.8, ("the query box is too small", got)
    assert no_side_scroll, ("the page scrolls sideways", got)


def test_hovering_the_chart_reads_out_each_series_in_a_browser(web, grafana):  # noqa: F811
    """C707 (the operator, with a shot of this question's chart: "shows nothing when mousing
    over"): in a real browser at 1440, the pointer over the chart's middle draws the readout,
    the time and each series' value there, as Grafana's tooltip does; off the chart it goes."""
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    def move(b, origin, x=0, y=0):
        b._call("POST", f"/session/{b.session}/actions", {"actions": [{
            "type": "pointer", "id": "mouse", "parameters": {"pointerType": "mouse"},
            "actions": [{"type": "pointerMove", "origin": origin, "x": x, "y": y}]}]})

    with browser.Served(A.app) as srv, browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
        b.go(srv.url("/v2/history/query/metric/errors?range=7d&list=Lab"))
        b.wait_for("return document.querySelector('.chart .u-over')", 15)
        over = b._call("POST", f"/session/{b.session}/element",
                       {"using": "css selector", "value": ".chart .u-over"})
        move(b, over)
        b.wait_for("var t = document.querySelector('.chart-tip'); return t && !t.hidden", 10)
        got = b.js("var t = document.querySelector('.chart-tip'); return ["
                   "t.querySelector('.chart-tip-time').textContent,"
                   "t.querySelectorAll('.chart-tip-row').length,"
                   "t.querySelector('.chart-tip-value').textContent]")
        move(b, "viewport", 5, 5)
        b.wait_for("return document.querySelector('.chart-tip').hidden", 10)
        b._call("DELETE", f"/session/{b.session}/actions")
        b.go("about:blank")
    time_text, rows, first_value = got
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d", time_text), got
    assert rows >= 1 and first_value.strip() and first_value != "-", got


def test_c4539_the_chart_draws_in_the_viewer_s_kept_zone_not_the_browser_s(web, grafana,  # noqa: F811
                                                                           monkeypatch):
    """C4539: Firefox started with TZ=America/Denver. A first visit keeps the browser's zone
    and the page then carries it for its charts. A viewer whose kept zone is not their
    browser's reads one zone on the screen: the chart's axis ticks fall on whole hours of the
    kept zone (Asia/Kathmandu, UTC+5:45, whose hours no whole-hour zone shares), and its
    hover's time, zone and offset are the kept zone's, as the server draws the page's own
    times."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from tests import browser
    from tests.test_local_times import first_visit, kept_zone
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    t = 1792627200                       # 2026-10-23 00:00 UTC
    read = ("var P = window.NMAS_PANELS, c = null, all = document.querySelectorAll('section, div');"
            " for (var i = 0; i < all.length && !c; i++) if (all[i].__nmasChart) c = all[i].__nmasChart;"
            " if (!c || !c.axes[0]._splits) return null;"
            f" return {{kept: P.keptZone(), splits: c.axes[0]._splits,"
            f" labels: c.axes[0]._values, off: P.viewerOffset({t}),"
            f" zone: P.viewerZone({t}), tip: P.tipTime({t}),"
            f" browser: -new Date({t} * 1000).getTimezoneOffset()}};")
    page = "/v2/history/query/metric/errors?range=7d&list=Lab"
    monkeypatch.setenv("TZ", "America/Denver")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
            b.go(srv.url(page))
            with first_visit() as first:
                carried = b.wait_for("return document.body.getAttribute('data-tz-kept')", 10)
            with kept_zone("Asia/Kathmandu"):
                b.go(srv.url(page))
                got = b.wait_for(read, 15)
        finally:
            b.go("about:blank")
    assert first == carried == "America/Denver", (first, carried)
    assert got["browser"] == -360, f"the browser does not read America/Denver: {got}"
    assert got["kept"] == "Asia/Kathmandu", got
    assert (got["off"], got["zone"]) == (345, "GMT+5:45"), got
    assert got["tip"] == datetime.fromtimestamp(t, ZoneInfo("Asia/Kathmandu")).strftime(
        "%Y-%m-%d %H:%M"), got
    # Each tick's label is the kept zone's clock at its instant: Kathmandu's minutes are 45
    # past any whole-hour zone's, so a label in the browser's zone differs.
    zone, checked = ZoneInfo("Asia/Kathmandu"), 0
    for at, label in zip(got["splits"], got["labels"]):
        m = re.search(r"(\d{1,2}):(\d\d)", label or "")
        if at is None or not m:
            continue
        there = datetime.fromtimestamp(at, zone)
        assert (int(m.group(1)) % 12, int(m.group(2))) == (there.hour % 12, there.minute), (
            f"the tick at {at} reads {label!r}, not {there:%H:%M} in the kept zone: {got}")
        checked += 1
    assert checked, f"no tick label with a time was drawn: {got}"


class TestTheCpuQuestion:
    """Board A's "CPU and memory trend" in board B's layout: per device, two series (CPU from
    either object a device answers, memory from its Processor pool), no interface, and what
    it covers said (the switches carry no memory pool, measured on the host 2026-10-11)."""

    def test_two_series_per_device_each_with_its_legend(self):
        from modules import history_query as H
        every = H.metric_exprs("cpu", {"d": "", "i": "", "range": "30d"})
        assert [l for _e, l in every] == ["{{device}} CPU", "{{device}} memory"]
        assert every[0][0] == "max by (device) (cpmCPUTotal5minRev or cpuAvgBusy5)"
        one = H.metric_exprs("cpu", {"d": "s3", "i": "", "range": "30d"})
        assert one[0][0] == 'max(cpmCPUTotal5minRev{device="s3"} or cpuAvgBusy5{device="s3"})'
        assert 'ciscoMemoryPoolUsed{device="s3",ciscoMemoryPoolName="Processor"}' in one[1][0]
        panel = H.metric_panel("cpu", {"d": "s3", "i": "", "range": "30d"})
        assert [t["refId"] for t in panel["targets"]] == ["A", "B"]

    def test_an_interface_is_refused(self):
        from modules import history_query as H
        with pytest.raises(H.AskRefused) as err:
            H.metric_ask({"d": "r1", "i": "Gi1"}, "cpu")
        assert "asked per device, not per interface" in str(err.value)

    def test_the_page_offers_no_interface_and_says_what_it_covers(self, web, grafana):  # noqa: F811
        html = web.get("/v2/history/query/metric/cpu?d=r1&range=7d").get_data(as_text=True)
        assert ">Query</a> › CPU and memory trend" in html
        assert 'name="i"' not in html and "choose a device to ask by interface" not in html
        assert "<strong>Covers:</strong> CPU on every device" in html
        assert "r1: percent busy and percent of memory used</h3>" in html
        assert grafana.asked == [], "the CPU question's page asked Grafana"

    def test_the_data_route_asks_both_series(self, web, grafana):  # noqa: F811
        r = web.get("/v2/history/query/metric/cpu/data?d=r1&range=24h")
        assert r.status_code == 200, r.get_json()
        exprs = [q["expr"] for q in grafana.asked[-1]["queries"]]
        assert len(exprs) == 2 and exprs[0].startswith("max(cpmCPUTotal5minRev")


class TestTheLastThreeQuestions:
    """Board A's routing neighbour changes, restarts and telemetry rates, each in board B's
    layout per device, their expressions from what the host's Prometheus holds (measured
    2026-10-11: ospfNbrState on 6 devices, ospfv3NbrState on 4, cbgpPeer2State on 2; sysUpTime
    on 9; 957 Cisco_IOS_XE_ telemetry series, each with a device label)."""

    def test_neighbours_count_the_established_adjacencies_per_protocol(self):
        from modules import history_query as H
        every = H.metric_exprs("neighbours", {"d": "", "i": "", "range": "7d"})
        assert every == [("count by (device) (ospfNbrState == 8)", "{{device}} OSPF"),
                         ("count by (device) (ospfv3NbrState == 8)", "{{device}} OSPFv3"),
                         ("count by (device) (cbgpPeer2State == 6)", "{{device}} BGP")]
        one = H.metric_exprs("neighbours", {"d": "r3", "i": "", "range": "7d"})
        assert one[2] == ('count(cbgpPeer2State{device="r3"} == 6)', "BGP")

    def test_restarts_count_the_uptime_counter_falling_in_each_step(self):
        """`$__interval` (the step), never `$__rate_interval`: windows wider than the step
        would count one fall in several points."""
        from modules import history_query as H
        (e, legend), = H.metric_exprs("restarts", {"d": "r6", "i": "", "range": "30d"})
        assert e == 'sum(resets(sysUpTime{device="r6"}[$__interval]))' and legend == "restarts"

    def test_telemetry_counts_series_by_the_yang_model_never_a_job_name(self):
        from modules import history_query as H
        (every, _l), = H.metric_exprs("telemetry", {"d": "", "i": "", "range": "7d"})
        assert every == 'count by (device) ({__name__=~"Cisco_IOS_XE_.+", device!=""})'
        assert "job" not in every, "an installation's scrape job name is not the product's"
        (one, legend), = H.metric_exprs("telemetry", {"d": "r1", "i": "", "range": "7d"})
        assert 'device="r1"' in one and '"Cisco_IOS_XE_([^:]+):.*"' in one
        assert legend == "{{model}}"

    @pytest.mark.parametrize("key", ["neighbours", "restarts", "telemetry"])
    def test_each_is_asked_per_device_and_drawn(self, web, grafana, key):  # noqa: F811
        from modules import history_query as H
        r = web.get(f"/v2/history/query/metric/{key}/data?d=r3&range=24h")
        assert r.status_code == 200, r.get_json()
        exprs = [e for e, _l in H.metric_exprs(key, {"d": "r3", "i": "", "range": "24h"})]
        assert r.get_json()["asked"] == exprs
        # What it says it asked is what reached Grafana, each expression once.
        import json as _json
        sent = _json.dumps(grafana.asked)
        assert all(_json.dumps(e)[1:-1] in sent for e in exprs), (exprs, grafana.asked)
        html = web.get(f"/v2/history/query/metric/{key}?d=r3").get_data(as_text=True)
        assert f">Query</a> › {H.METRICS[key]['title']}" in html and 'name="i"' not in html
        assert "<strong>Covers:</strong>" in html


#: Rows shaped as the host's record holds them (its keys read 2026-10-11).
ROWS = [{"at": "2026-10-02T08:45:01Z", "crash_file": "", "device": "r3",
         "found_by": "sysUpTime reset", "last_seen": "2026-10-02T08:40:01Z", "list": "Default",
         "planned": False, "planned_by": "", "planned_why": "", "reason": "Reload Command",
         "reason_error": "", "seen_at": "2026-10-02T08:50:01Z"},
        {"at": "2026-09-01T17:05:01Z", "crash_file": "", "device": "r3",
         "found_by": "sysUpTime reset", "last_seen": "", "list": "Default", "planned": False,
         "planned_by": "", "planned_why": "", "reason": "", "reason_error": "timed out",
         "seen_at": "2026-09-01T17:10:01Z"}]
NOW = 1791720000.0   # 2026-10-11T12:00:00Z


class TestTheRestartRecord:
    @pytest.fixture
    def record(self, monkeypatch):
        from modules import restarts
        state = {"rows": ROWS, "state": "ok", "planned": []}
        monkeypatch.setattr(restarts, "events", lambda device="", list_name="": {
            "state": state["state"], "rows": [r for r in state["rows"]
                                              if not device or r["device"] == device]})
        monkeypatch.setattr(restarts, "planned_rows", lambda: state["planned"])
        return state

    def test_the_range_cuts_the_record_and_says_where_it_begins(self, record):
        from modules import history_query as H
        got = H.restart_record("Default", "", 30 * 86400, now=NOW)
        assert [r["at"] for r in got["rows"]] == ["2026-10-02T08:45:01Z"]
        assert got["since"] == "2026-09-01T17:05:01Z"
        # The instant, written for the screen's one clock to say (C3290), never "08:45 UTC".
        assert got["rows"][0]["words"].startswith(
            "r3 restarted unexpectedly at 2026-10-02T08:45:01Z"), got["rows"][0]["words"]

    def test_a_window_recorded_before_it_makes_it_planned(self, record):
        from modules import history_query as H
        record["planned"] = [{"devices": ["r3"], "list": "Default",
                              "from": "2026-10-02T08:30:00Z", "until": "2026-10-02T08:50:00Z",
                              "by": "operator", "why": "image upgrade",
                              "recorded_at": "2026-10-02T08:29:00Z"}]
        row = H.restart_record("Default", "r3", 30 * 86400, now=NOW)["rows"][0]
        assert row["planned"] is True and row["planned_by"] == "operator"

    def test_an_unreadable_record_says_so_and_judges_nothing(self, record):
        from modules import history_query as H
        record["state"] = "unreadable"
        got = H.restart_record("Default", "", 30 * 86400, now=NOW)
        assert got["state"] == "unreadable" and got["rows"] == []

    def test_the_page_draws_the_record_beside_the_chart(self, web, grafana, record,  # noqa: F811
                                                        monkeypatch):
        import time as _t
        monkeypatch.setattr(_t, "time", lambda: NOW)
        html = web.get("/v2/history/query/metric/restarts?range=30d").get_data(as_text=True)
        assert "Mercury&#39;s restart record, 30 d</h3>" in html or \
            "Mercury's restart record, 30 d</h3>" in html
        # The restart's instant by the one clock (C3290): the viewer's day and time, its UTC on
        # the hover, never a written "UTC".
        assert re.search(r'unplanned</span> r3 restarted unexpectedly at <time class="clock" '
                         r'datetime="2026-10-02T08:45:01Z" data-clock="date" '
                         r'title="2026-10-02 08:45:01 UTC">[A-Z][a-z]{2} \d{1,2} '
                         r'\d{2}:\d{2}( [A-Z+0-9-]+)?</time>', html), \
            html[html.find("r3 restarted"):][:300]
        assert "08:45 UTC on 02 Oct" not in html
        # The record's first day by the one clock: the viewer's day, its UTC on the hover.
        assert re.search(r'The record begins <time class="clock" datetime="2026-09-01T[0-9:]+Z" '
                         r'data-clock="day" title="2026-09-01 [0-9:]+ UTC">[A-Z][a-z]{2} \d{1,2} '
                         r'2026</time>', html), html[html.find("The record begins"):][:300]
        assert "a fall the chart shows with no row here is one Mercury did not record" in html
        # The record is drawn from Mercury's own store; the chart beside it asks Grafana later.
        assert grafana.asked == [], "the restart question's page asked Grafana"


class TestYourOwnQuery:
    """Board B's "The query (PromQL), editable" and board A's "Ask your own (PromQL or LogQL)":
    a read of the network's Grafana or Loki, carried in the address, marked as yours."""

    def test_an_edited_query_is_asked_and_marked_as_yours(self, web, grafana):  # noqa: F811
        mine = "sum by (device) (rate(ifInErrors[$__rate_interval]))"
        r = web.get("/v2/history/query/metric/errors/data", query_string={"q": mine})
        assert r.status_code == 200 and r.get_json()["asked"] == [mine]
        # Grafana was asked the edited query itself, and the page then asks it nothing.
        import json as _json
        assert [mine in _json.dumps(b) for b in grafana.asked] == [True], grafana.asked
        html = web.get("/v2/history/query/metric/errors", query_string={"q": mine}) \
            .get_data(as_text=True)
        assert len(grafana.asked) == 1, "drawing the page asked Grafana"
        assert '<span class="chip">edited</span>' in html
        assert "The chart draws your query, not the question's." in html
        assert "Back to the question's own query" in html
        assert "The question's own: <span class=\"mono\">sum by (device) (rate(ifInDiscards" \
            in html, "the question's own query stays readable beside yours"
        src = html.split('data-panel-src="')[1].split('"')[0]
        assert "q=sum" in src, "the chart reads your query from the address"

    def test_an_unedited_question_offers_its_own_query_to_edit(self, web, grafana):  # noqa: F811
        html = web.get("/v2/history/query/metric/errors?d=s3").get_data(as_text=True)
        assert grafana.asked == [], "the page asked Grafana before its chart did"
        assert "<strong>The query (PromQL), editable</strong>" in html
        assert re.search(r'<textarea name="q"[^>]*>sum by \(ifName\) \(rate\(ifInDiscards', html)
        assert "edited</span>" not in html

    @pytest.mark.parametrize("text, words", [
        ("x" * 2001, "at most 2000 are asked"),
        ("up\nup\nup\nup\nup", "holds 5 expressions; at most 4"),
        ("up\u200b", "only printable ASCII; it holds U+200B"),
    ], ids=["too-long", "five-expressions", "not-ascii"])
    def test_a_query_it_cannot_take_is_refused_by_name(self, web, grafana, text, words):  # noqa: F811
        r = web.get("/v2/history/query/metric/errors/data", query_string={"q": text})
        assert r.status_code == 400 and words in r.get_json()["error"]
        assert grafana.asked == [], "nothing is asked"

    def test_ask_your_own_opens_the_metrics_builder_and_code_is_board_b(self, web,  # noqa: F811
                                                                         grafana):
        """E3 (the operator, 2026-10-15): the card opens the METRICS BUILDER, the boards'
        default; Code mode, board B's layout with no question, is one click away on its Mode
        switch."""
        html = _tab(web)
        assert grafana.asked == [], "the page asked Grafana as it drew"
        m = re.search(r'<a class="hq-q hq-own" href="(/v2/history/query/ask/metrics[^"]*)">'
                      r'<strong>Ask your own \(PromQL or LogQL\)…</strong>', html)
        assert m, "the card does not open the metrics builder"
        assert "/v2/history/query/metric/ask" not in m.group(0)
        page = web.get("/v2/history/query/metric/ask").get_data(as_text=True)
        assert ">Query</a> › Ask your own" in page and 'name="d"' not in page
        assert "Write a PromQL or LogQL query above and run it." in page
        assert "data-panel-src" not in page, "nothing is asked until a query is written"
        r = web.get("/v2/history/query/metric/ask/data?q=up")
        assert r.status_code == 200 and r.get_json()["asked"] == ["up"]

    def test_ask_your_own_takes_no_device(self):
        from modules import history_query as H
        with pytest.raises(H.AskRefused) as err:
            H.metric_ask({"d": "r1", "q": "up"}, "ask")
        assert "takes no device or interface" in str(err.value)

    def test_logql_lines_are_drawn_masked_newest_first(self, web, monkeypatch):  # noqa: F811
        from modules.integrations import loki as L
        answer = json.load(open(os.path.join(ROOT, "tests", "fixtures", "loki",
                                             "lines_r4.json"), encoding="utf-8"))["answer"]
        first = answer["data"]["result"][0]
        ns = first["values"][0][0]
        first["values"].insert(0, [str(int(ns) + 1), "r4: username admin password 0 Sup3rSecret"])
        asked = []

        class _Resp:
            def json(self):
                return answer

        monkeypatch.setattr(L.LokiIntegration, "is_configured", lambda self: True)
        monkeypatch.setattr(L.LokiIntegration, "_get", lambda self, path, **p: (
            asked.append(p) or {"ok": True, "response": _Resp()}))
        html = _logql_part(web, asked, {"lang": "logql", "q": '{host="r4"} |= "LINK"',
                                        "range": "7d"})
        assert asked and asked[0]["query"] == '{host="r4"} |= "LINK"'
        assert asked[0]["limit"] == 200 and asked[0]["direction"] == "backward"
        assert int(asked[0]["end"]) - int(asked[0]["start"]) == 7 * 86400 * 10 ** 9
        assert "Your LogQL query's lines" in html and "Sup3rSecret" not in html
        # Each line's time by the one clock, its UTC instant on the hover: newest first.
        times = re.findall(r'<tr><td class="mono"><time class="clock" [^>]*title="([0-9: -]+) UTC">',
                           html)
        assert times and times == sorted(times, reverse=True)

    def test_a_logql_metric_query_with_no_series_says_so(self, web, monkeypatch):  # noqa: F811
        """C819: a metric query is drawn as series (tests/test_history_code_mode.py); one that
        Loki answers with no series is said, never drawn as an empty chart."""
        from modules.integrations import loki as L

        class _Resp:
            def json(self):
                return {"status": "success", "data": {"resultType": "matrix", "result": []}}

        asked = []
        monkeypatch.setattr(L.LokiIntegration, "is_configured", lambda self: True)
        monkeypatch.setattr(L.LokiIntegration, "_get", lambda self, path, **p: (
            asked.append(p) or {"ok": True, "response": _Resp()}))
        html = _logql_part(web, asked, {"lang": "logql", "q": 'rate({host="r4"}[5m])'})
        assert "No series in this range" in html and "data-panel-json" not in html

    def test_the_page_asks_loki_nothing_and_the_part_draws_a_refusal_in_place(self, web,  # noqa: F811
                                                                             monkeypatch):
        """C3166: the page draws a slot and asks no source; the part, asked with a query it
        cannot take, says why in place and asks Loki nothing."""
        from modules.integrations import loki as L
        asked = []
        monkeypatch.setattr(L.LokiIntegration, "is_configured", lambda self: True)
        monkeypatch.setattr(L.LokiIntegration, "_get", lambda self, path, **p: asked.append(p))
        html = web.get("/v2/history/query/metric/ask/logql", query_string={
            "list": "Lab", "lang": "logql", "q": '{a="b"}', "range": "180d"}).get_data(
            as_text=True)
        text = re.sub(r"<[^>]+>", "", unescape(html)).strip()
        assert text.startswith("Couldn't load: ") and "a LogQL query spans at most 30 days" \
            in text and "this range is 180 days" in text, text
        assert asked == []

    def test_logql_past_thirty_days_is_refused_naming_both(self):
        from modules import history_query as H
        with pytest.raises(H.AskRefused) as err:
            H.metric_ask({"lang": "logql", "q": "{a=\"b\"}", "range": "180d"}, "ask")
        assert "a LogQL query spans at most 30 days" in str(err.value)
        assert "this range is 180 days" in str(err.value)


@pytest.mark.parametrize("dirty,want", [(1, "1 path is not committed:"),
                                        (2, "2 paths are not committed:")])
def test_the_header_counts_uncommitted_paths_in_words(web, dirty, want):  # noqa: F811
    """Stage 5 step 6 (plain words): History's header says "1 path is not committed" or "2 paths
    are not committed", never the code-shaped "1 path(s) are not committed"."""
    import app as A
    from flask import render_template
    paths = ["templates/", "host_vars/"][:dirty]
    remote = {"d": {"state": "uncommitted", "level": "warning"}, "dirty": dirty,
              "dirty_paths": paths, "no_repository": False, "unreadable": ""}
    with A.app.test_request_context("/v2/history"):
        html = render_template("v2/_history_remote.html", remote=remote)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
    assert want in text, text
    assert "path(s)" not in text
    assert remote["dirty"] == dirty and remote["dirty_paths"] == paths, "drawing changed nothing"


class TestCodeModesBuilderSwitch:
    """C828: Code mode's Builder opens the builder on the query's choices when the builder
    forms that query again (board E3's round trip), and otherwise opens it afresh, the box
    saying "The builder can't read this back" and why. The page asks nothing to say so."""

    def _page(self, web, q):  # noqa: F811
        return web.get("/v2/history/query/metric/ask", query_string={
            "list": "Lab", "lang": "promql", "range": "7d", "q": q}).get_data(as_text=True)

    def test_a_builder_query_opens_the_builder_on_its_choices(self, web, grafana):  # noqa: F811
        html = self._page(web, 'topk(5, rate(ifInErrors{device="r1"}[5m]))')
        m = re.search(r'<a class="seg-btn" aria-pressed="false" href="([^"]+)" title="Opens '
                      r'the builder with this query\'s choices" data-builder-reads-back>Builder',
                      html)
        assert m, "the Builder switch does not carry the query's choices"
        href = unescape(m.group(1))
        assert href.startswith("/v2/history/query/ask/metrics?list=Lab&"), href
        for part in ("m=ifInErrors", "dev=r1", "op=rate%3A5m", "top=5", "range=7d", "ask=1"):
            assert part in href, (part, href)
        assert "data-builder-cannot-read" not in html
        assert grafana.asked == [], "the page asked Grafana to read the query back"

    def test_any_other_query_opens_it_afresh_and_says_why(self, web, grafana):  # noqa: F811
        html = self._page(web, "sum by (device) (rate(ifInErrors[$__rate_interval]))")
        assert 'title="Opens the builder afresh: it does not read this query back"' in html
        assert "data-builder-reads-back" not in html
        m = re.search(r"<p class=\"muted small\" data-builder-cannot-read>.*?</p>", html, re.S)
        assert m, "the box does not say the builder can't read it back"
        text = unescape(re.sub(r"<[^>]+>", "", m.group(0)))
        assert "The builder can't read this back: 'rate:$__rate_interval' is not an operation" \
            in text and text.strip().endswith("Its Builder opens afresh.")
        assert grafana.asked == [], "the page asked Grafana to say why"

    def test_a_logql_query_is_not_read_back(self, web, grafana):  # noqa: F811
        html = web.get("/v2/history/query/metric/ask", query_string={
            "list": "Lab", "lang": "logql", "range": "7d", "q": '{job="syslog"}'}) \
            .get_data(as_text=True)
        assert "data-builder-cannot-read" not in html and "data-builder-reads-back" not in html
        assert grafana.asked == [], "the page asked Grafana about a LogQL query's builder"
