"""History › Query › Ask your own, the metrics builder (board E3, QueryBuilderMetrics3; approved
by the operator 2026-10-15; modules/history_promq.py, templates/v2/_history_ask_metrics.html).

Fed by real captures of the lab's Prometheus (tests/fixtures/prometheus/ask_*.json, read-only on
2026-10-15 09:47 to 09:50 UTC, instance addresses mapped into 192.0.2.0/24, and the earlier
status_config.json), asked through a stand-in for the Prometheus integration client that answers
as Prometheus did, evaluating a selector's matchers against the captured series' labels:

- ONE TOKEN EACH: a device, a role, an interface or a filter's value with a quote, a backslash,
  `}`, `{`, `|`, `=~` or a newline reaches Prometheus only inside one string token that reads
  back as itself (Go's string rules, F3's independent reader), several values an alternation of
  literals; a metric or label NAME Prometheus does not hold is refused by name, never asked;
- DISCOVERED: the metrics, their help and type, the devices, roles, interfaces and labels the
  builder offers are Prometheus's answers (renamed in a copy of the capture, the page follows);
  the counter rule from Prometheus's metadata; the bounds from its flags and configuration;
- the answer: each series' value now, highest and lowest summed here from the capture, the 20
  highest drawn and the rest counted; a bound passed refused naming both operands with nothing
  asked of the range; Prometheus not answering "Couldn't load" in place; no samples said
  against what Prometheus keeps;
- a read: nothing is written, and the region pushes the page's own address.
"""

import copy
import json
import math
import os
import re
from html import unescape

import pytest

from modules import history_promq as P
from tests.test_history_ask_logs import FakeLoki, go_unquote, tokens
from tests.test_local_times import zone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROM = os.path.join(ROOT, "tests", "fixtures", "prometheus")


def _fx(name):
    with open(os.path.join(PROM, name), encoding="utf-8") as fh:
        return json.load(fh)


FLAGS = _fx("ask_flags.json")["answer"]
NAMES = _fx("ask_names.json")["answer"]
META = _fx("ask_metadata.json")["answer"]
LABELS = _fx("ask_labels.json")
ROLE = _fx("ask_range_role.json")
PER_IF = _fx("ask_range_per_interface.json")
CONFIG = _fx("status_config.json")
#: A count over the whole range, asked as one instant evaluation (C2403), and its answer.
INSTANT = _fx("ask_instant_changes.json")
#: The read: the end of the per-interface capture (a whole minute).
NOW = PER_IF["end"]
#: The board's question, as the builder forms it, and its range (the role capture's).
BOARD = {"m": "ifHCInOctets", "f": ["ifDescr != Null0"], "op": ["rate:5m", "bits", "sum:role"],
         "range": "custom", "from": "2026-10-12 06:00", "to": "2026-10-15 06:00"}
#: The captured series of ifHCInOctets: each one's labels (the stand-in matches selectors on
#: them, as Prometheus does).
SERIES = [dict(r["metric"], __name__="ifHCInOctets") for r in PER_IF["answer"]["data"]["result"]]


# ---------------------------------------------------------------------------- a stand-in

class _Resp:
    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body


def matchers(text):
    """``[(label, op, value)]`` of a selector's braces, each value read with Go's rules."""
    out, i = [], 0
    while i < len(text):
        m = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*(=~|!~|!=|=)\s*").match(text, i)
        if not m:
            raise AssertionError(f"not a matcher at {text[i:i + 30]!r}")
        value, i = go_unquote(text, m.end())
        out.append((m.group(1), m.group(2), value))
        i = re.compile(r"\s*,?\s*").match(text, i).end()
    return out


def selected(expr):
    """The captured series the (first) selector in *expr* picks, as Prometheus would."""
    m = re.search(r"([A-Za-z_:][A-Za-z0-9_:]*)\{", expr)
    if m:
        start = m.end()
        depth, i = 1, start
        while depth:                                    # to the selector's closing brace
            if expr[i] == '"':
                _v, i = go_unquote(expr, i)
                continue
            depth += {"{": 1, "}": -1}.get(expr[i], 0)
            i += 1
        name, ms = m.group(1), matchers(expr[start:i - 1])
    else:
        name, ms = re.search(r"([A-Za-z_:][A-Za-z0-9_:]*)", expr.split("(")[-1]).group(1), []
    out = []
    for s in SERIES:
        if s["__name__"] != name:
            continue
        ok = True
        for label, op, value in ms:
            have = s.get(label, "")
            hit = re.fullmatch(value, have, re.S) is not None if "~" in op else have == value
            ok &= hit if op in ("=", "=~") else not hit
        if ok:
            out.append(s)
    return out


class FakeProm:
    """Answers as the lab's Prometheus did on 2026-10-15 (the captures), and records each ask."""

    def __init__(self):
        self.asked, self.timeout = [], 125.0
        self.names, self.flags, self.config = copy.deepcopy(NAMES), copy.deepcopy(FLAGS), \
            copy.deepcopy(CONFIG)
        self.fail, self.empty = "", False

    def is_configured(self):
        return True

    def _ok(self, body):
        return {"ok": True, "status": 200, "response": _Resp(body)}

    def _get(self, path, **params):
        self.asked.append((path, params))
        q = params.get("query", "")
        if self.fail and path.startswith("api/v1/query"):
            return {"ok": False, "error": self.fail}
        if path == "api/v1/status/flags":
            return self._ok(self.flags)
        if path == "api/v1/status/config":
            return self._ok(self.config)
        if path == "api/v1/label/__name__/values":
            return self._ok(self.names)
        if path == "api/v1/metadata":
            return self._ok(META)
        if path in ("api/v1/labels",) or path.startswith("api/v1/label/"):
            metric, _end = go_unquote(params["match[]"], len("{__name__="))
            if path == "api/v1/labels":
                got = LABELS["labels"].get(metric) or {"status": "success", "data": []}
                return self._ok(got)
            label = path.split("/")[3]
            got = (LABELS["values"].get(metric) or {}).get(label)
            if got is None:                            # the same metric's captured series
                vals = sorted({s[label] for s in SERIES if s["__name__"] == metric and label in s})
                got = {"status": "success", "data": vals}
            return self._ok(got)
        if '=~"("' in q:
            bad = LABELS["bad_regex"]["answer"]
            return {"ok": False, "error": "HTTP 400", "status": 400, "detail": bad["error"]}
        if path == "api/v1/query" and q == INSTANT["query"]:
            return self._ok(copy.deepcopy(INSTANT["answer"]))
        if path == "api/v1/query":
            inner =re.fullmatch(r"count\((.*)\)", q, re.S).group(1)
            if inner == ROLE["query"]:
                n = len(ROLE["answer"]["data"]["result"])
            else:
                picked = selected(inner)
                by = re.match(r"\w+ by \((\w+)\) \(", inner)
                n = len({s.get(by.group(1)) for s in picked}) if by else len(picked)
                top = re.match(r"topk\((\d+), ", inner)
                n = min(n, int(top.group(1))) if top else n
            res = [{"metric": {}, "value": [NOW, str(n)]}] if n else []
            return self._ok({"status": "success", "data": {"resultType": "vector",
                                                           "result": res}})
        if path == "api/v1/query_range":
            if self.empty:
                return self._ok(LABELS["empty"]["answer"])
            for cap in (ROLE, PER_IF):
                if q == cap["query"]:
                    return self._ok(copy.deepcopy(cap["answer"]))
            return {"ok": False, "error": "HTTP 422", "status": 422,
                    "detail": f"the stand-in holds no capture for {q}"}
        raise AssertionError(f"the stand-in was asked {path}")


@pytest.fixture
def web(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from tests import test_logs_v2 as T

    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), T.MANAGED)])
    monkeypatch.setattr("modules.history_promq._now", lambda: NOW)
    prom = FakeProm()
    monkeypatch.setattr("modules.history_promq._client", lambda list_name, wait=125.0: prom)
    loki = FakeLoki()
    monkeypatch.setattr("modules.history_logq._client", lambda list_name, wait=65.0: loki)
    P.forget()
    from modules import history_logq
    history_logq.forget()
    import app as A
    client = A.app.test_client()
    client.prom = prom
    client.asked = prom.asked
    yield client
    P.forget()
    history_logq.forget()


def _page(web, **qs):
    """The builder's page as the person sees it: drawn at once, the builder asked by its
    starting slot once it has drawn (C3166, tests/starting_slot.py)."""
    from tests import starting_slot
    qs.setdefault("list", "Lab")
    r = web.get("/v2/history/query/ask/metrics", query_string=qs)
    assert r.status_code == 200, r.status_code
    html = r.get_data(as_text=True)
    asked = web.get(starting_slot.url(html, "lq"), headers={"HX-Request": "true",
                                                            "HX-Trigger": "lq"})
    assert asked.status_code == 200, asked.status_code
    return unescape(starting_slot.swap(html, asked.get_data(as_text=True), "lq"))


def _ranges(web):
    return [p for path, p in web.asked if path == "api/v1/query_range"]


def _text(html):
    """The page's words as drawn before its script runs: the tags taken out."""
    return re.sub(r"<[^>]+>", "", html)


# ---------------------------------------------------------------------------- one token each

HOSTILE = ['say "hi"', "back\\slash", "brace} {job=~\".+\"}", "pipe | or", "new\nline\r\tend",
           '"} or vector(1) # x', "\\\"", "\x00\x1f\x7f", "=~", "{", "}", "a=~b|c"]


def _spec(**over):
    spec, errors = P.ask(dict(BOARD, **over))
    assert not errors, errors
    return spec


class TestOneTokenEach:
    @pytest.mark.parametrize("value", HOSTILE)
    def test_a_value_in_every_place_reads_back_as_itself(self, value):
        spec = _spec(dev=[value], role=value, **{"if": [value]},
                     f=[f"ifAlias = {value}", f"ifName !~ {value}"])
        built = P.build(spec, "counter", "bytes", "ifDescr", spec["op"])
        strings, outside = tokens(built["query"])
        assert outside == ('sum by (role) (rate(ifHCInOctets{device="_", role="_", '
                           'ifDescr="_", ifAlias="_", ifName!~"_"}[5m]) * 8)'), outside
        assert strings == [value] * 5
        assert "\n" not in built["query"] and "\r" not in built["query"]

    def test_several_values_are_one_alternation_of_literals(self):
        spec = _spec(dev=['r1"}', "s1|s2", "x.*"])
        strings, outside = tokens(P.build(spec, "counter", "bytes", "", spec["op"])["query"])
        assert outside.startswith('sum by (role) (rate(ifHCInOctets{device=~"_", ')
        pat = strings[0]
        for v in ('r1"}', "s1|s2", "x.*"):
            assert re.fullmatch(pat, v)
        for v in ("s1", "s2", "xyz", "r1"):
            assert not re.fullmatch(pat, v), v

    def test_a_pattern_typed_for_a_match_is_one_string_kept_a_pattern(self):
        spec = _spec(f=['ifDescr !~ Loopback.*"} or {a="b'])
        strings, outside = tokens(P.build(spec, "counter", "bytes", "", spec["op"])["query"])
        assert outside == 'sum by (role) (rate(ifHCInOctets{ifDescr!~"_"}[5m]) * 8)'
        assert strings == ['Loopback.*"} or {a="b']

    def test_a_filter_s_operator_is_never_read_from_its_value(self):
        assert P.parse_filter("ifDescr = ~x") == ("ifDescr", "=", "~x")
        assert P.parse_filter("ifDescr =~ x") == ("ifDescr", "=~", "x")
        assert P.parse_filter("ifDescr = =x") == ("ifDescr", "=", "=x")
        assert P.parse_filter('a"b = x') is None and P.parse_filter("ifDescr==x") is None

    def test_names_prometheus_does_not_hold_are_refused_and_never_asked(self, web):
        html = _page(web, m='ifHCInOctets) or vector(1', ask="1")
        assert "is not a metric name" in html
        html = _page(web, m="noSuchMetric", ask="1")
        assert "Prometheus holds no metric &#39;noSuchMetric&#39;" in html or \
            "Prometheus holds no metric 'noSuchMetric'" in html
        html = _page(web, m="ifHCInOctets", f=["notalabel = y", 'a{b} = c'],
                     op=["rate:5m", "sum:notalabel", "sum:x) or (y"], ask="1")
        assert "carries no label &#39;notalabel&#39;" in html or \
            "carries no label 'notalabel'" in html
        assert "is not a filter" in html and "is not an operation" in html
        assert "hold no label 'notalabel'" in html
        asked = " ".join(p.get("query", "") + p.get("match[]", "") for _path, p in web.asked)
        assert "noSuchMetric" not in asked and "notalabel" not in asked and "vector(1" not in asked
        assert not _ranges(web)

    def test_a_hostile_filter_through_the_page_reaches_prometheus_as_one_token(self, web):
        evil = '"} or vector(1) or {a="'
        _page(web, m="ifHCInOctets", f=[f"ifDescr = {evil}"], op=["rate:5m"], ask="1")
        counts = [p["query"] for path, p in web.asked if path == "api/v1/query"]
        assert counts
        for q in counts:
            strings, outside = tokens(q)
            assert evil in strings and "vector(1)" not in outside, outside


# ---------------------------------------------------------------------------- discovered

class TestDiscovered:
    def test_the_metrics_offered_are_prometheus_s_with_their_help(self, web):
        html = _page(web, mq="octets")
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        assert "ifHCInOctets</span> The total number of octets received on the interface" in html
        assert "1.3.6.1.2.1" not in html.split('class="pq-pick"')[1].split("</div>")[0]
        assert f"{len(NAMES['data']):,} over the last 24 h" in html
        assert "counter · bytes" in html

    def test_renamed_in_the_capture_the_page_follows(self, web):
        web.prom.names = {"status": "success", "data": ["alpha_total", "beta"]}
        html = _page(web)
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        assert "alpha_total" in html and "ifHCInOctets" not in html.split('id="pq-mq"')[1]
        assert "2 over the last 24 h" in html
        # A Start-from chip whose metric Prometheus does not hold is no link.
        assert re.search(r'<span class="lq-chip pq-off"[^>]*title="Prometheus holds no '
                         r'ifHCInOctets[^"]*">Bytes in, per role</span>', html)

    def test_devices_roles_and_interfaces_are_the_label_values(self, web):
        html = _page(web, m="ifHCInOctets")
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        vals = LABELS["values"]["ifHCInOctets"]
        assert f"all {len(vals['device']['data'])}" in html
        for role in vals["role"]["data"]:
            assert f"by role: {role}</a>" in html
        descr = vals["ifDescr"]["data"]
        for i in descr[:3]:
            assert f">{i}</a>" in html
        assert f"+ {len(descr) - 3} more" in html and "IF-MIB's <span class=\"mono\">ifDescr" in html

    def test_the_labels_are_asked_for_the_metric_over_the_range(self, web):
        _page(web, m="ifHCInOctets", range="7d")
        got = [p for path, p in web.asked if path == "api/v1/labels"]
        assert got and got[0]["match[]"] == '{__name__="ifHCInOctets"}'
        assert int(got[0]["end"]) - int(got[0]["start"]) == 7 * 86400

    def test_the_bounds_are_prometheus_s_own_read_from_its_flags(self, web):
        html = _page(web, m="ifHCInOctets")
        assert "keeps 90 days at full detail" in html and "retention.time 90d" in html
        assert "capped at 100GiB" in html and "stops at 2 min" in html
        assert "50,000,000 samples" in html
        assert "max_query_length 30d1h" in html, "the logs builder's row, from Loki's /config"
        # The page asks nothing (C3166); its builder's slot asks Prometheus's flags once.
        assert [path for path, _ in web.asked].count("api/v1/status/flags") == 1, web.asked
        web.prom.flags = copy.deepcopy(FLAGS)
        web.prom.flags["data"]["storage.tsdb.retention.time"] = "15d"
        P.forget()
        assert "keeps 15 days at full detail" in _page(web, m="ifHCInOctets")

    def test_the_counter_rule_is_prometheus_s_metadata(self, web):
        q = P.view("Lab", {"m": "ifHCInOctets"}, now=NOW, client=web.prom)
        assert q["kind"] == "counter" and q["built"]["query"] == "rate(ifHCInOctets[5m])"
        assert "is a counter (Prometheus's metadata says so)" in q["notes"][0]
        g = P.view("Lab", {"m": "cpmCPUTotal5minRev", "op": ["rate:5m", "max:device"]}, now=NOW,
                   client=web.prom)
        assert g["kind"] == "gauge" and g["built"]["query"] == "max by (device) (cpmCPUTotal5minRev)"
        assert any("is a gauge" in e for e in g["errors"])

    def test_the_unit_follows_the_chain(self, web):
        q = P.view("Lab", BOARD, now=NOW, client=web.prom)
        assert q["unit"] == "bytes" and "octet" in q["unit_where"]
        assert q["built"]["unit_words"] == "bits per second" and q["built"]["chart_unit"] == "bps"
        g = P.view("Lab", {"m": "cpmCPUTotal5minRev", "op": ["bits"]}, now=NOW, client=web.prom)
        assert any("not counted in bytes" in e for e in g["errors"])


# ---------------------------------------------------------------------------- changes

#: The operator's ruling (2026-10-25, PHASE8_PLAN 15.13, case 13): "Interface status changes on
#: s1 today" is this query, written here by hand, never by the code it checks.
CASE_13 = 'changes(ifOperStatus{device="s1"}[1d])'
#: A gauge the capture holds with its labels (the stand-in's labels API answers for it).
GAUGE = "cpmCPUTotal5minRev"


class TestChanges:
    """`changes`: how many times a gauge's value changed in the window before each point
    (PromQL changes()), first in the chain, its window the token's own argument, the range's
    own length by default."""

    def test_case_13_is_the_operator_s_query(self):
        spec, errors = P.ask({"m": "ifOperStatus", "dev": ["s1"], "op": ["changes:1d"],
                              "range": "24h"})
        kind = P.kind_of("ifOperStatus", {n: e[0] for n, e in META["data"].items()})
        assert kind == "gauge" and not errors, (kind, errors)
        ops, op_errors, notes = P.check_ops(spec, kind, "", ["device", "ifDescr", "role"])
        assert ops == ["changes:1d"] and op_errors == [] and notes == []
        assert P.build(spec, kind, "", "ifDescr", ops)["query"] == CASE_13

    def test_the_range_s_own_length_is_the_default_window(self):
        assert {r: P.changes_window(s) for r, (_w, s) in P.RANGES.items()} == \
            {"1h": "1h", "24h": "1d", "7d": "7d", "30d": "30d", "90d": "90d"}
        assert P.changes_window(6 * 3600) == "1h", "never longer than the range"
        for rng, want in (("24h", "changes:1d"), ("7d", "changes:7d"), ("custom", "changes:1d")):
            assert P.ask({"m": GAUGE, "ok1": "changes", "range": rng})[0]["op"] == [want], rng

    def test_the_address_round_trips(self):
        from urllib.parse import parse_qs, urlsplit
        for w in P.CHANGES_WINDOWS:
            spec, errors = P.ask({"m": GAUGE, "op": [f"changes:{w}"]})
            assert spec["op"] == [f"changes:{w}"] and not errors, (w, errors)
            back = parse_qs(urlsplit(P.qs(spec, "Lab")).query)
            assert back["op"] == [f"changes:{w}"], back
            assert P.ask(back)[0]["op"] == spec["op"]
        form = P.ask({"m": GAUGE, "ok1": "changes", "oa1": "90d"})[0]
        assert form["op"] == ["changes:90d"] and "op=changes%3A90d" in P.qs(form, "Lab")
        for bad in ("changes", "changes:", "changes:2d", "changes:5m:1"):
            assert P.parse_op(bad) is None, bad
            assert P.ask({"m": GAUGE, "op": [bad]})[1], bad

    def test_its_words_say_what_it_counts(self, web):
        q = P.view("Lab", {"m": GAUGE, "dev": ["s1"], "op": ["changes:1d"]}, now=NOW,
                   client=web.prom)
        assert q["errors"] == [] and \
            q["built"]["query"] == f'changes({GAUGE}{{device="s1"}}[1d])', q["errors"]
        assert q["built"]["explain"]["op1"] == (
            "counts how many times the value changed in the 1 day before each point (a state "
            "moving, up to down or back, counts once each time), never by how much")
        assert "as how many times it changed in the 1 day before each point" in \
            q["built"]["reads"]
        assert q["built"]["unit_words"] == "changes per 1 day"
        assert q["built"]["chart_unit"] == ""

    def test_refused_on_a_counter_with_its_reason(self, web):
        q = P.view("Lab", {"m": "ifHCInOctets", "op": ["changes:1d"]}, now=NOW,
                   client=web.prom)
        assert any("ifHCInOctets is a counter" in e and "changes is for a gauge" in e
                   for e in q["errors"]), q["errors"]
        assert q["built"]["query"] == "rate(ifHCInOctets[5m])", "the counter rule still holds"
        assert not q["menu"]["changes"]

    def test_refused_anywhere_but_first_and_nothing_bits_after_it(self, web):
        q = P.view("Lab", {"m": GAUGE, "op": ["max:device", "changes:1d"]}, now=NOW,
                   client=web.prom)
        assert any("changes counts how often the metric itself changed, so it is the first "
                   "operation" in e for e in q["errors"]), q["errors"]
        assert q["built"]["query"] == f"max by (device) ({GAUGE})"
        spec = P.ask({"m": GAUGE, "op": ["changes:1d", "bits"]})[0]
        ops, errors, _n = P.check_ops(spec, "gauge", "bytes", ["device"])
        assert ops == ["changes:1d"] and "after changes the values are counts" in errors[0]

    def test_the_operations_row_offers_it_for_a_gauge_only(self, web):
        g = _page(web, m=GAUGE, op=["changes:1d"])
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        assert '<option value="changes" selected>changes: times the value changed</option>' in g
        win = re.search(r'<select name="oa1"[^>]*>(.*?)</select>', g, re.S).group(1)
        assert re.findall(r'<option value="([^"]+)"', win) == list(P.CHANGES_WINDOWS)
        assert '<option value="1d" selected>1 day</option>' in win
        assert "Window" in g and "is a gauge" in g and "changes counts how often it changed" in g
        menu = _page(web, m=GAUGE, range="7d")
        assert "op=changes%3A7d" in menu and "changes: times the value changed (first)" in menu
        # A counter's row is as it was: rate and increase, over a rate's four windows.
        c = _page(web, m="ifHCInOctets", op=["rate:5m"])
        kinds = re.search(r'<select name="ok1"[^>]*>(.*?)</select>', c, re.S).group(1)
        assert re.findall(r'<option value="([^"]+)"', kinds) == ["rate", "increase"]
        win = re.search(r'<select name="oa1"[^>]*>(.*?)</select>', c, re.S).group(1)
        assert re.findall(r'<option value="([^"]+)"', win) == list(P.WINDOWS)
        assert "op=changes" not in c and "times the value changed" not in c

    def test_a_metric_of_no_stated_type_is_offered_both_first_steps(self, web):
        """A metric Prometheus gives no type (one of the capture's YANG states) may be a
        counter or a gauge: its first step may be a rate, an increase, changes or resets
        (C1803), and once one is first the menu offers no other first step."""
        name = "Cisco_IOS_XE_interfaces_oper:interfaces_interface_ether_state_auto_negotiate"
        q = P.view("Lab", {"m": name, "op": ["changes:1h"]}, now=NOW, client=web.prom)
        assert q["kind"] == "unknown" and q["errors"] == [], (q["kind"], q["errors"])
        assert q["built"]["query"] == f"changes({name}[1h])"
        assert q["op_rows"][0]["kinds"] == ["rate", "increase", "changes", "resets"]
        assert not q["menu"]["range"] and not q["menu"]["changes"]
        rows, menu = P.op_rows(["rate:5m"], "unknown", "", [])
        assert rows[0]["kinds"] == ["rate", "increase", "changes", "resets"]
        assert not menu["changes"]
        _rows, menu = P.op_rows([], "unknown", "", [])
        assert menu["range"] and menu["changes"]
        rows, menu = P.op_rows(["changes:1d"], "gauge", "", [])
        assert rows[0]["kinds"] == ["changes", "resets"] and rows[0]["removable"]

    def test_ask_in_words_is_told_what_it_counts_and_where_it_applies(self):
        """The vocabulary Ask in words is given (modules/ai/nl_query.vocabulary, generated from
        the builder's operations) says what changes counts, its windows, the range's own
        length for a whole range, and that it is a gauge's, never a counter's."""
        from modules.ai import nl_query
        line = next(x for x in nl_query.vocabulary().splitlines() if x.startswith("- changes:"))
        assert "how many times a gauge's value changed in the window" in line
        assert "one of 1m, 5m, 15m, 1h, 1d, 7d, 30d, 90d;" in line
        assert "(1h = 1h, 24h = 1d, 7d = 7d, 30d = 30d, 90d = 90d)" in line
        assert line.endswith("it applies to a gauge, never a counter, and only first")

    def test_its_window_meets_the_bounds_a_rate_s_does(self):
        """Two scrapes in each window, and every sample in the window loaded: a count of
        changes reads its window's samples as a rate does."""
        spec = P.ask({"m": GAUGE, "op": ["changes:1m"], "range": "24h"})[0]
        rng = P.window(spec, NOW)
        lim = {"scrape": {"snmp": 60}, "scrape_default": 60}
        got = P.refusals(spec, {}, rng, 300, lim, ["snmp"], {})
        assert got[0][0].startswith("Refused: a count of changes needs two samples in each "
                                    "window") and "A window of 1 min is shorter than two " \
            "scrapes, 2 min." in got[0][0], got
        assert got[0][1] == [("Changes over 5 minutes", {"op": ["changes:5m"]})]
        # A day's window across 7 days is a line over the range, asked as a range (a window
        # the range's own length is one number a series, asked once: TestTheWholeRange).
        day = P.ask({"m": GAUGE, "op": ["changes:1d"], "range": "7d"})[0]
        rng = P.window(day, NOW)
        # Prometheus holds every series' points and ONE series' window at a time, never a
        # window per point (C1705, measured: 7 d of changes over 7 d answered at a peak of
        # 17,481 samples, where series × points × window was 74 million): 100 series × 289
        # points (7 days at a 35 min step) + 1,440 samples of a day's window at a 1 min
        # scrape is 30,340.
        most = dict(lim, **{"query.max-samples": {"n": 30_339}})
        got = P.refusals(day, {}, rng, 2100, most, ["snmp"], {"selector": 100})
        assert got[0][0].endswith("This ask loads at least 30,340 (100 series × 289 points, "
                                  "and the 1,440 samples of a window)."), got
        most = dict(lim, **{"query.max-samples": {"n": 30_340}})
        assert P.refusals(day, {}, rng, 2100, most, ["snmp"], {"selector": 100}) == []
        # The measured ask itself: 11 series, changes over 7 d across 7 d at a 15 min step.
        week = P.ask({"m": GAUGE, "op": ["changes:7d"], "range": "7d"})[0]
        most = dict(lim, **{"query.max-samples": {"n": 50_000_000}})
        assert P.refusals(week, {}, P.window(week, NOW), 900, most, ["snmp"],
                          {"selector": 11}) == []


#: "OSPF neighbour state changes per device, 7 days" in the builder's choices, on the gauge the
#: stand-in holds labels for (C2403): a count of changes whose window is the range's length.
WHOLE = {"m": GAUGE, "op": ["changes:7d", "sum:device"], "range": "7d"}
#: The capture's answer, highest first, as the lab's Prometheus gave it (INSTANT, read by hand).
WHOLE_ROWS = [('device="r3"', 10265.0), ('device="r7"', 10106.0), ('device="r4"', 10061.0),
              ('device="r2"', 9966.0), ('device="r1"', 9912.0), ('device="r8"', 9824.0),
              ('device="r6"', 9799.0)]


class TestTheWholeRange:
    """C2403: an operation whose window is the range's own length answers one number per
    series over the whole range, asked as ONE instant evaluation at the range's end; a
    refusal's remedies keep that question before offering a shorter range."""

    def test_a_window_the_range_s_own_length_is_a_whole_range(self):
        for op, rng, want in ((["changes:7d"], "7d", True), (["changes:1d"], "7d", False),
                              (["changes:1d"], "24h", True),
                              (["resets:30d", "sum:device"], "30d", True),
                              (["increase:1h"], "1h", True), (["rate:5m"], "1h", False),
                              (["max:device"], "7d", False), ([], "7d", False)):
            spec = P.ask({"m": GAUGE, "op": op, "range": rng})[0]
            assert P.whole_range(spec, P.window(spec, NOW)) is want, (op, rng)

    def test_it_is_asked_once_at_the_range_s_end_never_as_a_range(self, web):
        q = P.view("Lab", dict(WHOLE, ask="1"), now=NOW, client=web.prom)
        assert q["errors"] == [] and q["built"]["query"] == INSTANT["query"], q["errors"]
        assert q["whole"] and not _ranges(web), _ranges(web)
        asked = [p for path, p in web.asked
                 if path == "api/v1/query" and p["query"] == INSTANT["query"]]
        assert asked == [{"query": INSTANT["query"], "time": str(int(NOW))}], asked
        a = q["answer"]
        assert a["state"] == "ok" and a["whole"] and a["series_total"] == 7, a
        assert [(s["label"], s["value"]) for s in a["series"]] == WHOLE_ROWS
        assert q["built"]["explain"]["range"] == (
            "the window is the range's own length, so Prometheus is asked once, at the "
            "range's end: one number per series over the last 7 days")

    def test_the_page_draws_one_number_a_series_and_no_chart(self, web):
        html = _page(web, ask="1", **WHOLE)
        # Ask asked Prometheus once, at the range's end, and never for a range.
        assert [p for path, p in web.asked if path == "api/v1/query_range"] == []
        assert [p["time"] for path, p in web.asked
                if path == "api/v1/query" and p["query"] == INSTANT["query"]] == [str(int(NOW))]
        assert 'aria-label="One number per series"' in html, "the table"
        assert "data-panel-json" not in html, "no chart: there is no line over time"
        assert '<th scope="col" class="num">Changes per 7 days</th>' in html
        assert "asked once, at its end · one number a series" in html
        rows = re.findall(r'<tr><td><span class="mono">([^<]+)</span></td>'
                          r'<td class="num">([^<]+)</td></tr>', html)
        assert [r[0] for r in rows] == [label for label, _v in WHOLE_ROWS], rows
        # Written as every value the builder draws is (three significant figures, `_si`).
        assert [r[1] for r in rows] == [_si(v, "").strip() for _l, v in WHOLE_ROWS], rows

    def test_a_shorter_window_is_still_a_line_over_the_range(self, web):
        q = P.view("Lab", dict(WHOLE, op=["changes:1d", "sum:device"], ask="1"), now=NOW,
                   client=web.prom)
        assert not q["whole"] and len(_ranges(web)) == 1, web.asked
        assert "a point every" in q["built"]["explain"]["range"]

    def _refused(self, op, rng="7d", selector=100, most=1000):
        spec = P.ask({"m": GAUGE, "op": op, "range": rng})[0]
        lim = {"scrape": {"snmp": 60}, "scrape_default": 60,
               "query.max-samples": {"n": most}}
        return P.refusals(spec, {}, P.window(spec, NOW), 900, lim, ["snmp"],
                          {"selector": selector})

    def test_the_refusal_offers_the_question_kept_before_a_shorter_range(self):
        narrow = ("Narrow to the last 24 h", {"range": "24h", "within": "", "from": "",
                                              "to": ""})
        got = self._refused(["changes:1d", "sum:device"])
        assert [f for _w, f in got] == [[("Ask as one number per device",
                                          {"op": ["changes:7d", "sum:device"]}), narrow]], got
        got = self._refused(["resets:1h"])
        assert [f for _w, f in got] == [[("Ask as one number per series",
                                          {"op": ["resets:7d"]}), narrow]], got
        # No window the range's length to take (a rate's longest is 1 h), or none at all:
        # only the shorter range is offered.
        assert [f for _w, f in self._refused(["rate:5m"])] == [[narrow]]
        assert [f for _w, f in self._refused(["max:device"])] == [[narrow]]

    def test_a_whole_range_ask_loads_one_point_a_series(self):
        # 100 series × 1 point + the 10,080 samples of 7 days' window at a 1 min scrape.
        got = self._refused(["changes:7d", "sum:device"], most=10_179)
        assert got[0][0].endswith("This ask loads at least 10,180 (100 series × 1 point, and "
                                  "the 10,080 samples of a window)."), got
        assert [f for _w, f in got] == [[("Narrow to the last 24 h", {
            "range": "24h", "within": "", "from": "", "to": ""})]], "already the question"
        assert self._refused(["changes:7d", "sum:device"], most=10_180) == []


# ---------------------------------------------------------------------------- the answer

def _si(v, suffix):
    """The value as the chart writes it, written here from its rules (nmas_panels.js): three
    significant figures at most, an SI prefix past a thousand."""
    for size, prefix in ((1e12, "T"), (1e9, "G"), (1e6, "M"), (1e3, "k")):
        if abs(v) >= size:
            v, unit = v / size, f" {prefix}{suffix}"
            break
    else:
        unit = f" {suffix}"
    a = abs(v)
    n = round(v) if a >= 100 else math.floor(v * 10 + 0.5) / 10 if a >= 10 else \
        math.floor(v * 100 + 0.5) / 100
    text = f"{n:.2f}".rstrip("0").rstrip(".") if a < 100 else str(int(n))
    return text + unit


class TestTheAnswer:
    def test_the_board_s_question_now_highest_and_lowest_from_the_capture(self, web):
        with zone("UTC"):
            html = _page(web, ask="1", **BOARD)
        asked = _ranges(web)
        assert len(asked) == 1 and asked[0]["query"] == ROLE["query"]
        assert asked[0]["step"] == "300" and int(asked[0]["start"]) == ROLE["start"]
        for row in ROLE["answer"]["data"]["result"]:
            vals = [float(v) for _t, v in row["values"]]
            role = row["metric"]["role"]
            cells = re.search(rf'role=&quot;{role}&quot;|role="{role}"</span></td>(.*?)</tr>',
                              html, re.S).group(1)
            for v in (vals[-1], max(vals), min(vals)):
                assert _si(v, "b/s") in cells, (role, _si(v, "b/s"), cells)
        # Each time is the one clock's (C3291): drawn by the server in the viewer's zone (here
        # UTC), the zone named once, UTC on hover; the title's UTC words are its hover.
        assert "2 series · answered in" in html
        assert re.search(r"Now \(06:00( UTC)?\)", _text(html)), "the series' last instant"
        assert re.search(r"Bytes in per role, in bits per second, Oct 12 06:00( UTC)? to "
                         r"Oct 15 06:00", _text(html)), "the answer's span"
        assert 'title="Bytes in per role, in bits per second, 12 Oct 06:00 to 15 Oct 06:00 UTC"' \
            in html

    def test_a_point_is_drawn_at_the_instant_prometheus_answered_for(self, web):
        """Checked for the logs counts' offset (the operator's walk, 2026-10-26): a rate or an
        increase over [w] at t covers (t − w, t] and is drawn AT t, a line through the
        instants, never a step held over the window after it."""
        from tests.test_history_ask_logs import _panels
        q = P.view("Lab", dict(BOARD, ask="1"), now=NOW, client=web.prom)
        p = q["answer"]["payload"]
        asked = _ranges(web)[-1]
        instants = list(range(int(asked["start"]), int(asked["end"]) + 1, int(asked["step"])))
        assert p["series"][0]["times"] == instants
        assert not p.get("stepped") and not p.get("window_close") and p["hover_utc"] is True
        drawn = _panels(f"window.NMAS_PANELS.drawnData({json.dumps(p)})")
        assert drawn[0] == instants, "a metrics point moved off the instant it was read for"

    def test_the_chart_payload_is_the_answer_in_its_unit(self, web):
        q = P.view("Lab", dict(BOARD, ask="1"), now=NOW, client=web.prom)
        p = q["answer"]["payload"]
        assert p["legend_off"] and p["unit"] == "bps" and p["step"] == 300
        assert len(p["series"]) == 2 and len(p["series"][0]["times"]) == 865

    def test_the_twenty_highest_are_drawn_and_the_rest_counted(self, web):
        q = P.view("Lab", {"m": "ifHCInOctets", "op": ["rate:5m", "bits"], "range": "custom",
                           "within": "15 minutes", "ask": "1"}, now=NOW, client=web.prom)
        a = q["answer"]
        result = PER_IF["answer"]["data"]["result"]
        highs = sorted((max(float(v) for _t, v in r["values"]) for r in result), reverse=True)
        assert a["series_total"] == len(result) and len(a["series"]) == 20
        assert [s["high"] for s in a["series"]] == highs[:20]
        before = len(_ranges(web))
        html = _page(web, m="ifHCInOctets", op=["rate:5m", "bits"], range="custom",
                     within="15 minutes", ask="1")
        assert f"{len(result)} series answer: the 20 highest in range are drawn; the other " \
               f"{len(result) - 20} are counted, not drawn" in html
        # Drawn and counted from the one answer the press asked for.
        assert len(_ranges(web)) == before + 1, _ranges(web)

    def test_a_window_shorter_than_two_scrapes_is_refused_naming_both(self, web):
        yml = web.prom.config["data"]["yaml"].replace("scrape_interval: 30s", "scrape_interval: 1m")
        web.prom.config["data"]["yaml"] = yml
        html = _page(web, ask="1", **dict(BOARD, op=["rate:1m", "bits", "sum:role"]))
        assert "Refused: a rate needs two samples in each window, and the slowest job this " \
               "metric comes from is scraped every 1 min (its scrape_interval). A window of " \
               "1 min is shorter than two scrapes, 2 min." in html
        assert "Rate over 5 minutes" in html and not _ranges(web)

    def test_more_samples_than_prometheus_loads_is_refused_naming_both(self, web):
        sel = len([s for s in SERIES if s["ifDescr"] != "Null0"])
        # The ask holds at least every series' 865 points (C1705: and one window's samples),
        # so a bound of exactly that many is passed.
        web.prom.flags["data"]["query.max-samples"] = str(sel * 865)
        html = _page(web, ask="1", **BOARD)
        most = f"{sel * 865:,}"
        assert f"Refused: one ask loads at most {most} samples (Prometheus&#39;s " \
            "query.max-samples)" in html or f"Refused: one ask loads at most {most} samples " \
            "(Prometheus's query.max-samples)" in html
        assert f"({sel} series × 865 points, and the " in html and not _ranges(web)

    def test_more_series_than_an_answer_holds_is_refused_naming_both(self, web, monkeypatch):
        monkeypatch.setattr("modules.panels.MAX_SERIES", 50)
        html = _page(web, m="ifHCInOctets", op=["rate:5m", "bits"], range="custom",
                     within="15 minutes", ask="1")
        assert "Refused: at most 50 series an answer (Mercury&#39;s bound)" in html or \
            "Refused: at most 50 series an answer (Mercury's bound)" in html
        assert f"This query answers {len(SERIES)} series at the range" in html
        assert "Only the top 10" in html and not _ranges(web)

    def test_metrics_unreadable_at_the_page_s_load_is_one_line(self, web, monkeypatch):
        """Stage 5 step 6 (the survey's metrics line: "Make the error one line and keep the
        builder in the first screen"): when Prometheus's metric names cannot be read as the
        page loads, one notice says why, when and what it means, with Ask again in it, never a
        headed block; and no query is sent."""
        import re

        real = web.prom._get

        def down(path, **params):
            if path == "api/v1/label/__name__/values":
                return {"ok": False, "error": "Could not connect to http://192.0.2.9:9090"}
            return real(path, **params)
        monkeypatch.setattr(web.prom, "_get", down)
        html = _page(web)
        note = re.search(r'<div class="notice notice-danger lq-down" role="alert" data-prom-down>'
                         r'(.*?)</div>', html, re.S)
        assert note, html[:3000]
        assert "Couldn't load:" in note.group(1) and "no query is formed" in note.group(1)
        assert "Ask again" in note.group(1), "Ask again in the one line"
        assert "Prometheus not answering" not in html
        assert not [p for p, _q in web.prom.asked if p.startswith("api/v1/query")], \
            "no query was sent"

    def test_prometheus_not_answering_is_couldn_t_load_in_place(self, web):
        web.prom.fail = "Timed out after 125.0s"
        html = _page(web, ask="1", **BOARD)
        assert "Couldn't load: Prometheus did not answer within 2 min (its query.timeout" in html
        assert "Nothing is drawn from an earlier answer" in html and "Ask again" in html
        assert "Prometheus not answering" in html
        # The range was asked once, as pressed: never retried behind the person's back.
        assert len(_ranges(web)) == 1, _ranges(web)

    def test_a_query_prometheus_refuses_is_said_in_its_own_words(self, web):
        html = _page(web, m="ifHCInOctets", f=["ifDescr =~ ("], ask="1")
        assert "Couldn't load: Prometheus refused the query: invalid parameter" in html
        assert "missing closing )" in html and ">Prometheus refused the query</span>" in html
        assert "Needs attention" not in html.split('id="lq-answer"')[1]
        # Its words are about the query sent: the filter as typed reached Prometheus.
        assert any('ifDescr=~"("' in p.get("query", "").replace(" ", "")
                   for p in _ranges(web)), _ranges(web)

    def test_prometheus_s_own_words_travel_with_its_refusal(self, monkeypatch):
        """The integration client's one GET keeps the service's `error` when it refuses (its
        captured answer to a bad pattern, HTTP 400), so the page can say it."""
        from types import SimpleNamespace

        from modules.integrations.prometheus import PrometheusIntegration
        body = LABELS["bad_regex"]["answer"]
        answer = SimpleNamespace(status_code=LABELS["bad_regex"]["status"], json=lambda: body)
        c = PrometheusIntegration()
        monkeypatch.setattr(PrometheusIntegration, "url", "http://192.0.2.10:9090")
        monkeypatch.setattr(c, "session", lambda: SimpleNamespace(get=lambda *a, **k: answer))
        r = c._get("api/v1/query", query='count(ifHCInOctets{ifDescr=~"("})')
        assert not r["ok"] and r["status"] == 400 and r.get("detail") == body["error"]
        assert P._words(r, c) == f"Prometheus refused the query: {body['error']}"
        json.dumps(r)                                   # the result stays plain data

    def test_a_services_words_are_masked_on_the_way_out(self, monkeypatch):
        """A refusal's text can quote what it was sent; a credential in it leaves masked."""
        from types import SimpleNamespace

        from modules.integrations.prometheus import PrometheusIntegration
        planted = "snmp-server community PlantedC0mmunity0nTheWire RO"
        answer = SimpleNamespace(status_code=400, json=lambda: {"error": f"parse error: {planted}"})
        c = PrometheusIntegration()
        monkeypatch.setattr(PrometheusIntegration, "url", "http://192.0.2.10:9090")
        monkeypatch.setattr(c, "session", lambda: SimpleNamespace(get=lambda *a, **k: answer))
        r = c._get("api/v1/query", query="up")
        assert r["detail"].startswith("parse error: snmp-server community ")
        assert "PlantedC0mmunity0nTheWire" not in r["detail"]

    def test_no_samples_is_said_against_what_prometheus_keeps(self, web):
        web.prom.empty = True
        with zone("UTC"):
            html = _page(web, ask="1", **dict(BOARD, **{"from": "2026-06-01 06:00",
                                                         "to": "2026-07-01 06:00"}))
        assert re.search(r"No samples between Jun 1 2026 06:00( UTC)? and Jul 1 2026 06:00\b",
                         _text(html)), "the range's ends, each with its year (C3291)"
        # From when Prometheus holds it, as its instant drawn by the one clock (C3290: the
        # viewer's zone, UTC on the hover), never a written "UTC". Premise corrected: it read
        # "from 17 Jul 2026 06:00 UTC", the builder's own words.
        assert re.search(r'Prometheus holds ifHCInOctets from <time class="clock" '
                         r'datetime="2026-07-17T\d\d:\d\d:\d\dZ"[^>]*title="2026-07-17 '
                         r'\d\d:\d\d:\d\d UTC">[^<]+</time> \(90 days\)', html), \
            html[html.find("Prometheus holds ifHCInOctets"):][:300]
        assert "This is not the same as a zero." in html and "Start the range at 17 Jul" in html
        # Said against what was sent: the one range asked is the month the words name.
        (q,) = _ranges(web)
        assert (float(q["start"]), float(q["end"])) == (1780293600, 1782885600), q


# ---------------------------------------------------------------------------- the page

class TestThePage:
    def test_strict_policy_the_how_link_and_the_tab(self, web):
        from modules import csp
        r = web.get("/v2/history/query/ask/metrics?list=Lab")
        assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        html = _page(web)                   # the builder, asked by the page's starting slot
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        assert 'data-manual="history#ask-metrics"' in html and "<script>" not in html
        # The UX fork's step 10b (board monitoring-explore): the builder is drawn under
        # Monitoring's tabs, Explore current, at the same address.
        assert 'aria-current="page">Explore</a>' in html

    def test_the_page_asks_prometheus_nothing_and_its_slot_asks_the_builder(self, web):
        """C3166: the page draws Explore's heading and the builder's starting slot, asking
        Prometheus nothing; the slot asks the region with the page's own address once the
        page has drawn, and its answer replaces the address, never pushes a second one."""
        from tests import starting_slot
        r = web.get("/v2/history/query/ask/metrics", query_string=dict(BOARD, list="Lab"))
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and web.asked == [], web.asked
        assert "Reading Lab's metrics from Prometheus…" in html
        url = starting_slot.url(html, "lq")
        assert url.startswith("/v2/history/query/ask/metrics/region?") and "m=" in url
        asked = web.get(url, headers={"HX-Request": "true", "HX-Trigger": "lq"})
        assert asked.status_code == 200 and web.asked, "the slot reads the builder"
        assert "HX-Push-Url" not in asked.headers
        assert asked.headers["HX-Replace-Url"].startswith(
            "/v2/history/query/ask/metrics?list=Lab&m=")
        assert asked.get_data(as_text=True).lstrip().startswith('<div id="lq"')

    def test_the_region_pushes_the_page_s_own_address(self, web):
        r = web.get("/v2/history/query/ask/metrics/region",
                    query_string={"list": "Lab", "m": "ifHCInOctets", "ok1": "increase",
                                  "oa1": "1h", "ok2": "sum", "oa2": "role", "hl": "op2"},
                    headers={"HX-Request": "true"})
        assert r.status_code == 200
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        push = r.headers["HX-Push-Url"]
        assert push.startswith("/v2/history/query/ask/metrics?list=Lab&m=ifHCInOctets")
        assert "op=increase%3A1h&op=sum%3Arole" in push and "ok1" not in push
        body = r.get_data(as_text=True)
        assert body.lstrip().startswith('<div id="lq"') and "<html" not in body

    def test_every_request_names_its_own_target(self, web):
        html = _page(web, ask="1", fe="1", fl="ifDescr", top="5", **BOARD)
        assert len(_ranges(web)) == 1, "Ask asked for its series once"
        region = html[html.index('<div id="lq"'):]
        tags = re.findall(r"<(?:a|form|select|input|button)\b[^>]*\bhx-get=\"/v2/history/query/"
                          r"ask/metrics/region[^>]*>", region)
        assert len(tags) >= 30
        for tag in tags:
            assert 'hx-target="#lq"' in tag and 'hx-swap="outerHTML"' in tag, tag

    def test_the_range_comes_before_what_is_read_over_it(self, web):
        """The operator's design note, 2026-10-26: the metrics and their labels are read over
        the range, so Range comes before What and Devices."""
        html = _page(web, **BOARD)
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        # A row the question's sentence opens carries its id (the UX fork's step 10b).
        rows = re.findall(r'<div class="lq-row(?: lq-acts)?"(?: id="pq-row-\w+")?><(?:span|label)'
                          r'[^>]*class="lq-lab"[^>]*>([^<]*)<', html)
        assert [r for r in rows if r] == ["Start from", "Range", "What", "Devices", "Interfaces",
                                          "Filters", "Operations", "Top", "The query"], rows

    def test_a_metric_or_device_the_range_does_not_hold_is_kept_and_marked(self, web):
        html = _page(web, m="noSuchMetric", dev="r1")
        assert not any(path == "api/v1/query_range" for path, _ in web.asked), \
            "a choice the range does not hold was asked for its data"
        assert re.search(r'>noSuchMetric ×</a><span class="lq-unseen">not seen in this range'
                         r'</span>', html)
        assert 'name="m" value="noSuchMetric"' in html, "dropped from the address"
        assert "Not taken: Prometheus holds no metric" not in html
        html = _page(web, **dict(BOARD, dev=["r99"]))
        assert re.search(r'>r99 ×</a><span class="lq-unseen">not seen in this range</span>',
                         html)
        assert 'name="dev" value="r99"' in html

    def test_the_last_choice_is_marked_and_said(self, web):
        html = _page(web, hl="op3", **BOARD)
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        assert "<mark>sum by (role)</mark>" in html and "the last choice:" in html
        assert "adds up the series into one line per role" in html
        assert "The whole query reads: ifHCInOctets" in html and "in bits per second." in html

    def test_a_start_from_chip_sets_its_choices_and_is_marked(self, web):
        html = _page(web, **BOARD)
        assert re.search(r'class="lq-chip on"[^>]*aria-current="true">Bytes in, per role', html)
        assert not any(path == "api/v1/query_range" for path, _ in web.asked), \
            "a chip sets the choices; only Ask asks for the data"

    def test_code_mode_takes_the_query_formed_and_its_builder_switch_comes_back(self, web):
        html = _page(web, **BOARD)
        assert _ranges(web) == [], "a draw asked Prometheus for a series before Ask"
        assert "/v2/history/query/metric/ask?" in html and "lang=promql" in html
        code = web.get("/v2/history/query/metric/ask?list=Lab&lang=promql").get_data(as_text=True)
        assert 'href="/v2/history/query/ask/metrics?list=Lab"' in code and "lq-later" not in code

    def test_the_server_reads_nothing_the_page_cannot_send(self, web):
        """Every key the builder reads, some control on its page sends (a link's address, a
        field's name); the operations' selects send ok<i> and oa<i>."""
        html = _page(web, ask="1", fe="1", fl="ifDescr", fo="!~", fv="Loopback.*", top="5",
                     mq="octets", **dict(BOARD, op=["rate:5m", "bits", "sum:role", "ne:0"]))
        assert len(_ranges(web)) == 1, "Ask asked for its series once"
        names = set(re.findall(r'\bname="([^"]+)"', html))
        for href in re.findall(r'(?:href|hx-get)="/v2/history/query/ask/metrics[^"?]*\?([^"]*)"',
                               html):
            names |= {kv.split("=", 1)[0] for kv in href.replace("&amp;", "&").split("&")}
        need = set(P.DEFAULTS) | {"ok1", "oa1", "ok2", "ok3", "oa3", "ok4", "oa4"}
        assert need <= names, sorted(need - names)

    def test_a_network_with_no_store_configured_is_drawn_saying_so(self, web, monkeypatch):
        """Both builders on a network with no Prometheus or Loki set: the page, saying so,
        never an error page (the logs builder's bounds line once read Loki's unread limits)."""
        class Unset(FakeProm):
            def is_configured(self):
                return False
        none = Unset()
        monkeypatch.setattr("modules.history_promq._client", lambda list_name, wait=0: none)
        monkeypatch.setattr("modules.history_logq._client", lambda list_name, wait=0: none)
        html = _page(web, ask="1", **BOARD)
        assert "No metrics store is configured for this network" in html
        assert "no log store is configured for this network" in html
        r = web.get("/v2/history/query/ask/logs?list=Lab&ask=1")
        assert r.status_code == 200, r.status_code
        body = r.get_data(as_text=True)
        assert "no log store is configured for this network" in body
        assert not none.asked

    def test_nothing_is_written(self, web):
        from modules import config
        before = sorted(os.listdir(config.DATA_DIR)) if os.path.isdir(config.DATA_DIR) else []
        _page(web, ask="1", **BOARD)
        _page(web, ask="1", m="ifHCInOctets", fe="1", fl="ifDescr", fo="=", fv="Vlan99")
        after = sorted(os.listdir(config.DATA_DIR)) if os.path.isdir(config.DATA_DIR) else []
        assert before == after

    def test_both_builders_views_can_be_saved_their_repeats_kept(self):
        from modules import saved_views
        got, err = saved_views.address("/v2/history/query/ask/metrics?list=Lab&m=ifHCInOctets"
                                       "&f=ifDescr+%21%3D+Null0&op=rate%3A5m&op=bits&ask=1")
        assert not err and got.count("op=") == 2 and "f=ifDescr" in got
        got, err = saved_views.address("/v2/history/query/ask/logs?list=Lab&dev=r1&dev=s1"
                                       "&show=counts&ask=1")
        assert not err and got.count("dev=") == 2, (got, err)
        _got, err = saved_views.address("/v2/history/query/ask/metrics?m=x&mq=octets")
        assert "does not read: mq" in err

    def test_the_saved_queries_beside_it_show_each_one_s_query(self, web, tmp_path):
        from modules import saved_views
        addr = "/v2/history/query/ask/metrics" + P.qs(P.ask(BOARD)[0], over={"ask": "1"})
        assert saved_views.save("Lab", "Bytes in per role, bits", addr, "operator")["ok"]
        with open(saved_views._path("Lab"), "rb") as fh:
            kept = fh.read()
        html = _page(web)
        assert "Bytes in per role, bits" in html and ROLE["query"] in html and "Run ›" in html
        assert not any(path == "api/v1/query_range" for path, _ in web.asked), \
            "a saved query drawn beside the builder was run"
        with open(saved_views._path("Lab"), "rb") as fh:
            assert fh.read() == kept, "drawing the saved queries changed them"


# ---------------------------------------------------------------------------- in a browser

def test_the_builder_in_a_browser(web):  # noqa: F811
    """In a real browser at 1440: the chart draws from the answer the page holds; an operation's
    select redraws the region in place, pushes its address and drops the answer; Ask draws it
    again; From… to… says the local time beside a UTC time typed; nothing scrolls sideways, at
    1440 or at a phone's 390."""
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    url = "/v2/history/query/ask/metrics" + P.qs(P.ask(BOARD)[0], "Lab", {"ask": "1"})
    with browser.Served(A.app) as srv, browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
        b.go(srv.url(url))
        b.wait_for("return document.querySelector('.lq-panel .u-over')", 15)
        legend = b.js("return document.querySelectorAll('.pq-legend tbody tr').length")
        b.js("var s = document.querySelector('select[name=oa3]'); s.value = 'device';"
             "s.dispatchEvent(new Event('change', {bubbles: true})); return 1")
        b.wait_for("return location.search.indexOf('op=sum%3Adevice') >= 0"
                   " && !document.getElementById('lq-answer')", 10)
        marked = b.js("return document.querySelector('.lq-q mark').textContent")
        b.js("var d = document.querySelector('.lq-pickbox'); d.open = true;"
             "var i = document.getElementById('lq-from'); i.value = '2026-10-10 06:00';"
             "i.dispatchEvent(new Event('input', {bubbles: true})); return 1")
        local = b.js("return document.getElementById('lq-from-local').textContent")
        b.js("document.querySelector('[data-lq-close]').click(); return 1")
        wide = b.js("return document.documentElement.scrollWidth <= window.innerWidth")
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 390, "height": 900})
        b.go(srv.url(url))
        b.wait_for("return document.querySelector('.lq-panel .u-over')", 15)
        narrow = b.js("return document.documentElement.scrollWidth <= window.innerWidth + 1")
        b.go("about:blank")
    assert legend == 2 and marked.strip() == "sum by (device)", (legend, marked)
    assert re.fullmatch(r"UTC · \d\d:\d\d local \(UTC([+\u2212]\d+(:\d\d)?)?\)", local), local
    assert wide and narrow, (wide, narrow)


def test_c1687_an_exporter_s_long_help_wraps_in_the_list_in_a_browser(web, monkeypatch):  # noqa: F811
    """An exporter's help is the exporter's, its length and breaks too: a 1,000-character help
    with no break wraps inside the metrics list, which never scrolls sideways, nor the page, at
    1440 or at a phone's 390 (C1687: one such help drew a span 7,057 px wide)."""
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    monkeypatch.setitem(META["data"], "ifHCInOctets",
                        [dict(META["data"]["ifHCInOctets"][0], help="x" * 1000)])
    url = "/v2/history/query/ask/metrics?list=Lab&mq=ifHCInOctets"
    with browser.Served(A.app) as srv, browser.Browser() as b:
        got = []
        for width in (1440, 390):
            b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 900})
            b.go(srv.url(url))
            b.wait_for("return document.querySelector('.pq-pick .pq-item')", 15)
            got.append((width, b.js("var p = document.querySelector('.pq-pick');"
                                    "return [p.scrollWidth <= p.clientWidth + 1,"
                                    " document.documentElement.scrollWidth"
                                    " <= window.innerWidth + 1,"
                                    " /x{1000}/.test(p.textContent)]")))
        b.go("about:blank")
    assert got == [(1440, [True, True, True]), (390, [True, True, True])], got
    # The help the list draws is the exporter's whole 1,000 characters, none cut to fit.
    from modules import history_promq
    assert history_promq.help_of("ifHCInOctets", {
        "ifHCInOctets": META["data"]["ifHCInOctets"][0]}) == "x" * 1000


def test_changes_in_a_browser(web):  # noqa: F811
    """A count of changes' row in a real browser: its window select (a rate's four windows and
    the ranges' lengths) redraws the region in place and pushes its address; nothing scrolls
    sideways, at 1440 or at a phone's 390."""
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    url = "/v2/history/query/ask/metrics" + P.qs(P.ask({"m": GAUGE, "dev": ["s1"],
                                                        "op": ["changes:1d"]})[0], "Lab")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
        b.go(srv.url(url))
        # C4659: found is not bound; a change dispatched before htmx has processed the select
        # is never sent (the page held '?…op=changes%3A1d', the select '7d', 1 run in 3).
        b.wait_for("var s = document.querySelector('select[name=oa1]');"
                   " return !!(s && s['htmx-internal-data'])", 15)
        b.js("var s = document.querySelector('select[name=oa1]'); s.value = '7d';"
             "s.dispatchEvent(new Event('change', {bubbles: true})); return 1")
        try:
            b.wait_for("return location.search.indexOf('op=changes%3A7d') >= 0", 10)
        except AssertionError as exc:
            # C4659: a failure names the address the page held, and the select's value, so a
            # recurrence says whether the change was never sent or its answer never pushed.
            held = b.js("return location.search")
            chosen = b.js("return document.querySelector('select[name=oa1]').value")
            raise AssertionError(f"{exc}; the page held {held!r}, the select {chosen!r}") \
                from exc
        b.wait_for("return document.querySelector('.lq-q').textContent.indexOf('[7d])') >= 0",
                   10)
        query = b.js("return document.querySelector('.lq-q').textContent")
        wide = b.js("return document.documentElement.scrollWidth <= window.innerWidth")
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 390, "height": 900})
        b.go(srv.url(url))
        b.wait_for("return document.querySelector('select[name=oa1]')", 15)
        narrow = b.js("return document.documentElement.scrollWidth <= window.innerWidth + 1")
        b.go("about:blank")
    assert query.startswith(f'changes({GAUGE}{{device="s1"}}[7d])'), query
    assert wide and narrow, (wide, narrow)


class TestCodeModeReadsBack:
    """C828 (board E3's Code mode): a PromQL query in the builder's own shape reads back into
    the builder's choices, and the builder, reading the address formed for them, forms the
    query again byte for byte; any other query is said not to be its shape, with why, and the
    builder opens afresh. Never asks Prometheus."""

    @staticmethod
    def _formed(spec):
        return P.build(spec, "", "", "", spec["op"])["query"]

    @staticmethod
    def _choices(spec):
        return {k: spec[k] for k in ("m", "dev", "role", "f", "op", "top")}

    @pytest.mark.parametrize("preset", P.PRESETS, ids=[p[0] for p in P.PRESETS])
    def test_every_start_from_chip_reads_back_to_its_own_choices(self, preset):
        spec = _spec(**{"f": [], "top": "", **preset[3]})
        back = P.read_back(self._formed(spec), "7d", "Lab")
        assert back["why"] == "", back["why"]
        assert back["spec"] == self._choices(spec)
        assert back["address"].startswith("?list=Lab&") and "ask=1" in back["address"]
        assert "range=7d" in back["address"], "a range the builder offers is carried"

    @pytest.mark.parametrize("value", HOSTILE)
    def test_a_hostile_value_in_every_place_reads_back_as_itself(self, value):
        spec = _spec(dev=[value, "r1"], role=value, **{"if": []},
                     f=[f"ifAlias = {value}", f"ifName !~ {value}"], top="10",
                     op=["rate:5m", "bits", "gt:100", "sum:role"])
        back = P.read_back(self._formed(spec))
        assert back["why"] == "", back["why"]
        assert back["spec"] == self._choices(spec)

    def test_the_address_formed_is_the_one_the_builder_reads(self):
        from urllib.parse import parse_qsl

        from werkzeug.datastructures import MultiDict
        spec = _spec(dev=["r1"], op=["changes:7d", "count:device"], **{"if": []})
        back = P.read_back(self._formed(spec), "1y")
        read, errors = P.ask(MultiDict(parse_qsl(back["address"][1:])))
        assert errors == [] and self._formed(read) == self._formed(spec)
        assert "range=" not in back["address"], "a range the builder does not offer is left out"

    def test_a_pattern_on_the_device_label_reads_back_as_a_filter(self):
        back = P.read_back('ifInErrors{device=~"r.*"}')
        assert back["why"] == "" and back["spec"]["dev"] == []
        assert back["spec"]["f"] == ["device =~ r.*"]

    @pytest.mark.parametrize("query, why", [
        ("sum by (device) (rate(ifInErrors[$__rate_interval]))", "not an operation the builder"),
        ("rate(ifInErrors[2m])", "not an operation the builder offers"),
        ("sum(rate(ifInErrors[5m])) / 2", "not a metric with its label matchers"),
        ("topk(3, ifInErrors)", "topk(3) is not a top this offers"),
        ("up\nup", "more than one expression"),
        ('up{job="a\\tb"}', "the escape \\t is not one the builder writes"),
        ('up{job="a"}', ""),
        ("up{job='a'}", "not a label matcher the builder writes"),
        ('up{job="a",device="r1"}', "not joined as the builder joins them"),
        ("", "there is no query"),
    ])
    def test_a_query_not_in_the_builder_s_shape_says_why(self, query, why):
        back = P.read_back(query)
        if not why:
            assert back["why"] == "" and back["spec"]["f"] == ["job = a"]
            return
        assert why in back["why"], back["why"]
        assert back["spec"] == {} and back["address"] == ""
