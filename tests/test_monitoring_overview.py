"""Monitoring › Overview (the UX fork's step 10, slice 10a, C4452, docs/UX_FORK.md row 10;
board monitoring-overview, docs/boards/monitoring-overview.html): small charts on one range,
each from a value the background holds.

- **The fleet-charts reader** (`modules/readers/fleet_charts.py`) asks the Explore builder's own
  Start-from questions through the builder's own path, on the builder's stand-in for the lab's
  Prometheus (tests/test_history_ask_metrics.py's captures): every range held, a question
  Prometheus refuses held as its refusal beside those that answered, every question failing the
  reader's own failure, and a network with no metrics store asked nothing.
- **Availability** is the reachability ring's hourly share of the network's probed devices that
  answered every probe, IPv4 and IPv6 alike; an hour nobody probed is a gap, never 0 % or 100 %;
  the 1 h and 7 d ranges say what the 24-hour ring cannot hold.
- **The page** draws every chart from held values (Prometheus is asked nothing at page load),
  each with its age, "Open in Explore" the builder's address for the very question drawn, the
  devices job health holds as not monitored counted with Coverage linked, and the range chips
  moving every chart at once; with no metrics store, a notice and Availability alone. Monitoring
  opens on it from the sidebar; it is strict and writes nothing.
"""

import os

import pytest

from modules import history_promq as HP
from modules import monitoring_overview as MO
from modules.readers import fleet_charts as F
from modules.readers import reachability as RE
from tests.test_history_ask_metrics import NOW, FakeProm, web  # noqa: F401 (the fixture)
from tests.test_incidents_list_v2 import asked, tags

#: The current hour's start, as the ring counts it.
HOUR = int(NOW // 3600) * 3600


def _hours(**cells):
    """``h<ago>=state``: the ring with that hour's probes; an hour not named was not probed."""
    shape = {"ok": "720", "missed": "720.1.0", "down": "720.30.27"}
    tokens = ["0"] * RE.RING_HOURS
    for k, v in cells.items():
        tokens[RE.RING_HOURS - 1 - int(k[1:])] = shape[v]
    return {"hour": HOUR, "cells": " ".join(tokens)}


def _dev(ip, host, hours, lst="Lab"):
    return {"address": ip, "hostname": host, "list": lst, "answering": True, "hours": hours}


REACH = {"devices": {
    "192.0.2.1": _dev("192.0.2.1", "edge-a", _hours(h0="ok", h1="ok", h2="ok")),
    "2001:db8::2": _dev("2001:db8::2", "edge-b", _hours(h0="ok", h1="down", h2="missed")),
    "2001:db8::9": _dev("2001:db8::9", "core-z", _hours(h0="down", h1="down"), lst="Other"),
}}

HEALTH = {"jobs": [
    {"state": "not_monitored", "list": "Lab", "device": "edge-a", "missing": ["snmp"]},
    {"state": "not_monitored", "list": "Lab", "device": "edge-a", "missing": ["syslog"]},
    {"state": "not_monitored", "list": "Lab", "device": "2001:db8::2", "missing": ["snmp"]},
    {"state": "not_monitored", "list": "Other", "device": "core-z", "missing": ["snmp"]},
    {"state": "ok", "list": "Lab", "device": "edge-c"},
]}


def _capture(name):
    import json
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "prometheus")
    with open(os.path.join(here, name)) as f:
        return json.load(f)


#: The lab Prometheus's answers to the three questions over 24 h at the Overview's 2-minute
#: step, read on the host on 2026-12-04 and masked (tests/fixtures/prometheus/
#: capture_fleet_charts.py says how).
CAPTURES = {c["query"]: c for c in (_capture("fleet_cpu.json"), _capture("fleet_errors.json"),
                                     _capture("fleet_traffic.json"))}


class FleetProm(FakeProm):
    """The builder's stand-in (its 2026-10-15 captures for discovery and counts), answering the
    Overview's three questions from their 2026-12-04 captures. The one edit: each capture's
    times move by the distance from its end to the end asked, so a capture read on another day
    answers a range that ends at the stand-in's now."""

    def _get(self, path, **params):
        cap = CAPTURES.get(params.get("query", "")) if path == "api/v1/query_range" else None
        if cap is None or self.fail or self.empty:
            return super()._get(path, **params)
        self.asked.append((path, params))
        import copy
        shift = int(params["end"]) - cap["end"]
        body = copy.deepcopy(cap["answer"])
        for s in body["data"]["result"]:
            s["values"] = [[t + shift, v] for t, v in s["values"]]
        return self._ok(body)


@pytest.fixture
def prom(tmp_path, monkeypatch):
    """The stand-in, with the network's folder in *tmp_path*: the builder's saved views are
    read from it, and resolving it creates it."""
    (tmp_path / "lab").mkdir(exist_ok=True)
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    HP.forget()
    yield FleetProm()
    HP.forget()


class TestTheReader:
    def test_every_range_is_held_and_a_refusal_is_kept_beside_an_answer(self, prom,
                                                                       monkeypatch):
        monkeypatch.setattr("modules.history_promq._now", lambda: NOW)
        v = F.read("Lab", now=NOW, client=prom)
        assert v["configured"] is True and v["read_at"] == NOW
        assert sorted(v["ranges"]) == sorted(F.RANGES)
        for rng in F.RANGES:
            assert sorted(v["ranges"][rng]) == ["cpu", "errors", "traffic"], rng
        held = v["ranges"]["24h"]
        # The captured answers (fleet_cpu.json, fleet_errors.json, fleet_traffic.json): each
        # chart holds as many series as its capture answered.
        for key, cap in (("cpu", "fleet_cpu.json"), ("errors", "fleet_errors.json"),
                         ("traffic", "fleet_traffic.json")):
            assert held[key]["state"] == "ok" and held[key]["error"] == "", key
            assert held[key]["payload"]["series"], key
            assert held[key]["series_total"] == len(_capture(cap)["answer"]["data"]["result"]), key
        assert held["traffic"]["series_total"] == 2, "two roles"
        assert held["errors"]["series_total"] == 5, "the top five interfaces"
        # Each legend is the builder's title, or, for CPU's top five (a Start-from question
        # with a choice changed, which the builder titles by the metric's name), its words.
        assert held["errors"]["title"].startswith("Input errors per interface")
        assert held["cpu"]["title"] == "CPU per device, the 5 highest at each point"

    def test_a_question_refused_is_held_as_its_refusal_beside_the_answers(self, prom,
                                                                         monkeypatch):
        monkeypatch.setattr("modules.history_promq._now", lambda: NOW)
        monkeypatch.delitem(CAPTURES, "topk(5, max by (device) (cpmCPUTotal5minRev))")
        v = F.read("Lab", now=NOW, client=prom)
        cpu, errors = v["ranges"]["24h"]["cpu"], v["ranges"]["24h"]["errors"]
        assert cpu["state"] == "error" and cpu["payload"] is None
        assert "the stand-in holds no capture" in cpu["error"], cpu
        assert errors["state"] == "ok" and errors["payload"]["series"]

    def test_every_question_failing_is_the_reader_s_failure(self, prom, monkeypatch):
        monkeypatch.setattr("modules.history_promq._now", lambda: NOW)
        prom.fail = "connection refused"
        with pytest.raises(RuntimeError, match="no chart could be asked"):
            F.read("Lab", now=NOW, client=prom)

    def test_a_network_with_no_metrics_store_is_asked_nothing(self, prom):
        prom.is_configured = lambda: False
        assert F.read("Lab", now=NOW, client=prom) == {"configured": False, "read_at": NOW,
                                                         "ranges": {}}
        assert prom.asked == []

    @pytest.mark.parametrize("chart", F.CHARTS, ids=[c[0] for c in F.CHARTS])
    @pytest.mark.parametrize("rng", F.RANGES)
    def test_each_chart_is_the_builder_s_own_start_from_question(self, chart, rng):
        spec, errors = HP.ask(F.question(chart, rng))
        assert errors == [] and spec["range"] == rng
        want = dict(next(p for k, _t, _a, p in HP.PRESETS if k == chart[2]), **chart[3])
        for key, value in want.items():
            if key != "range":
                assert spec[key] == value, (chart[0], key)

    def test_it_is_registered_one_read_per_metrics_store(self):
        from modules import reader_job
        assert "modules.readers.fleet_charts" in reader_job.DECLARED_MODULES
        assert F.READER.per_group == ("prometheus",)
        assert F.READER.invalidates == ("fleet_charts",)


class TestAvailability:
    def test_each_hour_is_the_share_answering_ipv4_and_ipv6_and_other_networks_apart(self):
        a = MO.availability("Lab", "24h", NOW, REACH)
        (series,) = a["payload"]["series"]
        assert len(series["times"]) == RE.RING_HOURS and series["times"][-1] == HOUR
        assert series["values"][-1] == 100.0, "both answered every probe this hour"
        assert series["values"][-2] == 50.0, "edge-b was down an hour ago; core-z is Other's"
        assert series["values"][-3] == 50.0, "a missed probe is not answering every probe"
        assert series["values"][:-3] == [None] * (RE.RING_HOURS - 3), "nobody probed: a gap"
        assert a["subset"] == ""
        assert a["words"].startswith("Devices answering each hour: 100% now · lowest 50%")

    def test_one_hour_draws_this_hour_and_seven_days_says_what_it_holds(self):
        one = MO.availability("Lab", "1h", NOW, REACH)
        # One hour is one value, drawn as a figure (a stat), never a line of one point.
        assert one["payload"]["type"] == "stat" and one["payload"]["value"] == 100.0
        assert "series" not in one["payload"] and one["payload"]["unit"] == "percent"
        assert "draws this hour" in one["subset"]
        week = MO.availability("Lab", "7d", NOW, REACH)
        assert len(week["payload"]["series"][0]["values"]) == RE.RING_HOURS
        assert "last 24 h" in week["subset"]

    def test_no_device_probed_says_so(self):
        a = MO.availability("Empty", "24h", NOW, REACH)
        assert a["words"] == "No device was probed in this range."
        assert a["payload"]["series"][0]["values"] == [None] * RE.RING_HOURS

    def test_not_monitored_counts_the_network_s_devices_once(self):
        assert MO.not_monitored("Lab", HEALTH) == ["2001:db8::2", "edge-a"]
        assert MO.not_monitored("Lab", {}) == []


@pytest.fixture
def held(web, monkeypatch, prom):  # noqa: F811 (the fixture)
    """The page's three readers as held values; Prometheus is the stand-in, asked only by the
    reader here, never by the page."""
    monkeypatch.setattr("modules.history_promq._now", lambda: NOW)
    monkeypatch.setattr("modules.monitoring_overview._clock", lambda: NOW)
    charts = F.read("Lab", now=NOW, client=prom)
    state = {"fleet-charts": charts, "reachability": REACH, "job-health": HEALTH}

    def cached(reader, list_name=""):
        got = state.get(reader)
        if got is None:
            return None, None, "the reader has not stored a value yet"
        return got, "2026-10-15T12:00:00Z", ""
    monkeypatch.setattr("modules.device_page._cached", cached)
    web.held = state
    del web.asked[:]
    return web


def _get(client, path):
    r = client.get(path)
    return r, r.get_data(as_text=True)


def _charts(html):
    return {a["data-mo-chart"]: a for _t, a in tags(html, "data-mo-chart")}


class TestThePage:
    def test_every_chart_is_drawn_from_held_values_with_its_age(self, held):
        r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        assert r.status_code == 200
        assert held.asked == [], "the page asked Prometheus"
        assert sorted(_charts(html)) == ["availability", "cpu", "errors", "traffic"]
        import json
        drawn = [json.loads(a["data-panel-json"]) for _t, a in tags(html, "data-panel-json")]
        charts = held.held["fleet-charts"]["ranges"]["24h"]
        assert drawn == [MO.availability("Lab", "24h", NOW, REACH)["payload"]] + [
            charts[c[0]]["payload"] for c in F.CHARTS], "each held answer, in the board's order"
        assert html.count('datetime="2026-10-15T12:00:00Z"') == 4, "each chart's age"

    def test_the_lowest_hour_is_said_in_the_viewer_s_zone(self, held):
        # C3290: the availability legend's lowest hour is drawn by the one clock (its UTC on
        # the hover) and said in plain zone words in the chart's label, never "HH:MM UTC".
        import re
        import time
        from tests.test_local_times import zone
        lowest = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(HOUR - 2 * 3600))
        # A viewer outside UTC (the host's zone, none kept), so its words and "UTC" differ.
        with zone("America/Denver"):
            _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        legend = html.split('<p class="mo-legend">', 1)[1].split("</p>", 1)[0]
        # The builder writes the hour's instant, never its own "HH:MM UTC", and the legend's
        # clock is that instant.
        words = MO.availability("Lab", "24h", NOW, REACH)["words"]
        assert words.endswith(f"({lowest})") and f'datetime="{words[-21:-1]}"' in legend, words
        assert re.search(rf'lowest 50% \(<time class="clock" datetime="{lowest}"', legend), legend
        label = html.split('data-mo-chart="availability"', 1)[1].split("<section", 1)[1]
        label = re.search(r'aria-label="([^"]*)"', label).group(1)
        assert re.match(r"Devices answering each hour: 100% now · lowest 50% \("
                        r"(?:[A-Z][a-z]{2} \d+ )?\d\d?:\d\d M[SD]T\)", label), label

    def test_a_refusal_is_drawn_in_its_chart_s_place(self, held, monkeypatch):
        # The reader reads again with no answer for the CPU question: the store refuses it.
        monkeypatch.delitem(CAPTURES, "topk(5, max by (device) (cpmCPUTotal5minRev))")
        held.held["fleet-charts"] = F.read("Lab", now=NOW, client=FleetProm())
        refused = held.held["fleet-charts"]["ranges"]["24h"]["cpu"]
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        cpu = html.split('data-mo-chart="cpu"', 1)[1].split("</section>", 1)[0]
        from markupsafe import escape
        assert f"Couldn't load: {escape(refused['error'])}" in cpu
        assert refused["state"] == "error" and "the stand-in holds no capture" in refused["error"]
        assert held.asked == [], "the page asked Prometheus"
        assert "data-panel-json" not in cpu

    def test_open_in_explore_is_the_builder_s_address_for_the_question_drawn(self, held):
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'7d'}")
        links = [a["href"] for _t, a in tags(html, "href") if "/v2/history/query" in a["href"]
                 and "ask=1" in a["href"]]
        want = []
        for chart in F.CHARTS:
            spec, _e = HP.ask(F.question(chart, "7d"))
            want.append("/v2/history/query/ask/metrics" + HP.qs(spec, "Lab"))
        assert [h.replace("&amp;", "&") for h in links] == want

    def test_pressing_a_range_moves_every_chart(self, held):
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        chips = {a.get("aria-pressed"): a for _t, a in tags(html, "aria-pressed")}
        assert chips["true"]["href"].endswith("range=24h")
        one = [a["href"].replace("&amp;", "&") for _t, a in tags(html, "aria-pressed")
               if a["href"].endswith("range=1h")]
        assert one and asked(one[0]) == ("/v2/monitoring/overview",
                                         {"list": "Lab", "range": "1h"})
        _r, after = _get(held, one[0])
        pressed = [a["href"] for _t, a in tags(after, "aria-pressed") if a["aria-pressed"] == "true"]
        assert [h.split("range=")[1] for h in pressed] == ["1h"]
        assert "the 1 h range draws this hour" in after
        import json
        drawn = [json.loads(a["data-panel-json"]) for _t, a in tags(after, "data-panel-json")]
        one_h = held.held["fleet-charts"]["ranges"]["1h"]
        assert drawn[1:] == [one_h[c[0]]["payload"] for c in F.CHARTS], "the 1 h answers"
        assert one_h["cpu"]["payload"] != held.held["fleet-charts"]["ranges"]["24h"]["cpu"][
            "payload"], "a different answer: the press moved the chart"

    def test_the_gap_line_counts_the_devices_not_monitored_and_opens_coverage(self, held):
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        assert "2 devices not monitored" in html
        gap = html.split("data-mo-gaps", 1)[1].split("</span>", 1)[0]
        assert [asked(a["href"]) for _t, a in tags(gap, "href")] == [
            ("/v2/monitoring/coverage", {"list": "Lab"})]
        held.held["job-health"] = {"jobs": []}
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        assert "Every device is monitored" in html and "not monitored</b>" not in html

    def test_no_metrics_store_draws_a_notice_and_availability_alone(self, held):
        held.held["fleet-charts"] = {"configured": False, "read_at": NOW, "ranges": {}}
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        assert sorted(_charts(html)) == ["availability"]
        assert "No metrics store is set up for Lab" in html and "data-set-integration" in html

    def test_a_reader_not_read_yet_says_so_in_its_chart(self, held):
        stored = {k: held.held.pop(k) for k in ("fleet-charts", "reachability")}
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        assert html.count("data-not-read") == 4 and "data-panel-json" not in html
        # The two readers store their values: the same address draws every chart.
        held.held.update(stored)
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        assert "data-not-read" not in html and html.count("data-panel-json") == 4
        assert held.asked == [], "neither read asked Prometheus"

    def test_it_redraws_itself_when_a_reader_it_draws_stores_a_value(self, held):
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'7d'}")
        (body,) = [a for _t, a in tags(html, "id") if a["id"] == "mo-body"]
        assert asked(body["hx-get"].replace("&amp;", "&")) == (
            "/v2/monitoring/overview", {"list": "Lab", "range": "7d"})
        assert body["hx-select"] == "#mo-body"
        keys = {k.split()[0].split(":")[1] for k in body["hx-trigger"].split(",")}
        assert keys == {"fleet_charts", "reachability", "job_health"}
        from modules.invalidation import VOCABULARY
        assert keys <= set(VOCABULARY)

    def test_monitoring_opens_on_it_and_its_tabs_lead_with_it(self, held):
        _r, html = _get(held, f"/v2/monitoring/overview?list=Lab&range={'24h'}")
        navs = [a["href"] for _t, a in tags(html, "class") if "nav-item" in a["class"].split()
                and "href" in a]
        assert "/v2/monitoring/overview" in [asked(h)[0] for h in navs]
        tabs = [a for _t, a in tags(html, "class") if a["class"].split()[:1] == ["tab"]]
        assert [a["href"].split("?")[0] for a in tabs][:2] == ["/v2/monitoring/overview",
                                                                 "/v2/monitoring"]
        assert [a.get("aria-current") for a in tabs][0] == "page"

    def test_it_is_strict_and_reading_it_writes_nothing(self, held, tmp_path):
        from modules import csp

        def files():
            out = {}
            for root, _dirs, names in os.walk(tmp_path):
                for name in names:
                    p = os.path.join(root, name)
                    out[p] = os.stat(p).st_mtime_ns
            return out

        before = files()
        for rng in F.RANGES:
            r = held.get(f"/v2/monitoring/overview?list=Lab&range={rng}")
            assert r.status_code == 200 and r.headers["Content-Security-Policy"] == \
                csp.STRICT_POLICY, rng
        assert files() == before
