"""A chronic alert acknowledged within its measured band (C433; the operator's decision,
2026-10-04).

s3's output discards on its manager-facing port were above the rule's 0.1 pps threshold in 64%
of 5-minute windows over 7 days, so the row was read as noise. A person may now acknowledge
such a row with a reason; the acknowledgement records the series' 7-day p95 as its band, and
the row stays away only while the value is inside it. Above it, or unread, the row is shown,
naming the band and the value.

Against the real capture (tests/fixtures/grafana/, 2026-09-28): its own "Interface output
discards" rule, PromQL `max by (instance, ifDescr) (rate(ifOutDiscards{...}[5m])) > 0.1` on
the Prometheus datasource, and its own s3 Gi1/1 instance set Alerting (the one edit). Prometheus
is a fake answering the two queries the band and the reading make.
"""

import json
import os
import re
import time
from types import SimpleNamespace

import pytest

from modules import alert_bands as B
from modules import attention as A
from modules import config
from tests.test_grafana_reader import READ_AT, cached, inventory, load, rule  # noqa: F401

PROM = {"efwpn8hr7sfeob"}       # the capture's Prometheus datasource
TITLE = "Interface output discards"


class _Prom:
    """Prometheus answering the band (a quantile) and the reading (the plain query)."""

    def __init__(self, p95=3.7, now=0.8):
        self.p95, self.now, self.asked = p95, now, []

    def is_configured(self):
        return True

    def _get(self, path, **params):
        q = params["query"]
        self.asked.append(q)
        value = self.p95 if q.startswith("quantile_over_time(0.95, (") else self.now
        series = {"instance": "10.255.1.23", "ifDescr": "GigabitEthernet1/1"}
        body = {"data": {"result": [{"metric": series, "value": [READ_AT, str(value)]},
                                    {"metric": {**series, "ifDescr": "Gi0/2"},
                                     "value": [READ_AT, "99"]}]}}
        return {"ok": True, "response": SimpleNamespace(json=lambda: body)}


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))


def _firing(active_at="2026-09-28T20:20:00Z"):
    """Edit: the capture's own discards instance on s3 Gi1/1 set Alerting."""
    from modules.readers import grafana_alerts as G

    view = load("rules_view")
    inst = rule(view, TITLE)["alerts"][0]
    inst["state"], inst["activeAt"] = "Alerting", active_at
    return G.parse(load("ruler"), view, [], READ_AT, prom_uids=PROM)


_SOURCE = A.grafana_source          # the real one, whatever a test patches


def _rows(value):
    return _SOURCE(cached=cached(value))["rows"]


class TestTheValue:
    def test_the_threshold_comes_off_and_only_a_prometheus_query_is_banded(self):
        assert B.value_expr('max by (instance, ifDescr) (rate(ifOutDiscards{job=~"x"}[5m])) '
                            '> 0.1') == ('max by (instance, ifDescr) '
                                         '(rate(ifOutDiscards{job=~"x"}[5m]))')
        assert B.value_expr("up == 0") == "up" and B.value_expr("rate(x[5m])") == ""
        rules = {r["title"]: r for r in _firing()["rules"]}
        assert rules[TITLE]["value_expr"].startswith("max by (instance, ifDescr) (rate(")
        assert all(not r["value_expr"] for t, r in rules.items()
                   if t.startswith("NMAS heartbeat")), "a Loki rule was banded"


class TestTheRow:
    def test_one_series_is_one_row_keyed_on_the_series_never_its_onset(self, inventory):
        (a,) = _rows(_firing("2026-09-28T20:20:00Z"))
        (b,) = _rows(_firing("2026-09-28T20:24:00Z"))         # re-fired: a later onset
        assert a["kind"] == "series" and a["acknowledge"] is True and a["id"] == b["id"]
        assert a["event"] == b["event"] == B.series_key(a["event"].split("|")[0],
                                                        a["operands"]["labels"])
        assert "acknowledge it within its measured band" in a["action"]["label"]


class TestAcknowledgingWithinTheBand:
    def _acknowledge(self, monkeypatch, value, prom):
        monkeypatch.setattr("modules.integrations.prometheus.PrometheusIntegration",
                            lambda: prom)
        rows = _rows(value)
        monkeypatch.setattr(A, "grafana_source", lambda cached=None: {"rows": rows})
        (r,) = rows
        return A.acknowledge(r["id"], r["event"], "chronic on the manager port, cause C93",
                             by="operator@example.invalid", verified="test"), r

    def test_the_band_and_the_value_are_measured_and_recorded(self, store, inventory,
                                                              monkeypatch):
        prom = _Prom(p95=3.7, now=0.8)
        out, r = self._acknowledge(monkeypatch, _firing(), prom)
        assert out["ok"] is True, out
        assert out["acknowledged"]["band"] == 3.7 and out["acknowledged"]["value"] == 0.8
        assert prom.asked[0].startswith("quantile_over_time(0.95, (max by (instance, ifDescr)")
        assert prom.asked[0].endswith(")[7d:5m])")

    def test_inside_its_band_the_row_leaves_and_says_why(self, store, inventory, monkeypatch):
        value = _firing()
        self._acknowledge(monkeypatch, value, _Prom(p95=3.7, now=0.8))
        rows, gone, _p = A._without_acknowledged(_rows(value))
        assert rows == [] and gone[0]["band"] == "within its band: 0.8 at or under 3.7"

    def test_outside_its_band_the_row_comes_back_naming_both(self, store, inventory,
                                                             monkeypatch):
        from modules.readers import grafana_alerts as G

        value = _firing()
        self._acknowledge(monkeypatch, value, _Prom(p95=3.7, now=0.8))
        value["bands"] = G.band_readings(value, prom=_Prom(now=5.0))   # the reader's next run
        (r,), gone, _p = A._without_acknowledged(_rows(value))
        assert gone == []
        # C3416: the instants as recorded (ISO UTC), which the row's `times` filter draws in
        # the viewer's zone; never "HH:MM UTC" written by Python.
        iso = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
        assert re.search(rf"Acknowledged by operator@example\.invalid at {iso} within a "
                         r"band of 3\.7 \(its 7-day 95th percentile when acknowledged\), the "
                         rf"band that governs; its value is 5 \(read by the reader at {iso}"
                         r"\), above it, so it is shown", r["cause"]), r["cause"]


    def test_a_firing_that_began_after_it_is_shown_naming_both_times(self, store, inventory,
                                                                      monkeypatch):
        """C2316: an acknowledgement covers the firing under way when it was given. The series
        stopped and fired again after it, inside its band: shown."""
        self._acknowledge(monkeypatch, _firing(), _Prom(p95=3.7, now=0.8))
        again = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600))
        (r,), gone, _p = A._without_acknowledged(_rows(_firing(again)))
        assert gone == [] and r["operands"]["events"][0] > time.time()
        assert ", and this came after, at " in r["cause"], r["cause"]


class TestTheBandAndTheRowsItAnswersFor:
    """C3103: two tests that sat indented inside a module-level function, so they were
    collected by nothing; they run here, beside the acknowledgement they test, unchanged."""

    _acknowledge = TestAcknowledgingWithinTheBand._acknowledge

    def test_a_band_that_cannot_be_measured_is_refused(self, store, inventory, monkeypatch):
        class Down(_Prom):
            def _get(self, path, **params):
                return {"ok": False, "error": "connection refused"}

        out, _r = self._acknowledge(monkeypatch, _firing(), Down())
        assert out["ok"] is False and "connection refused" in out["error"]
        from modules import acknowledgements as ACK
        assert ACK.read()["rows"] == []

    def test_an_incident_row_is_still_not_acknowledged_here(self, store, monkeypatch):
        monkeypatch.setattr(A, "grafana_source", lambda cached=None: {"rows": [
            {"id": "grafana:incident:x", "acknowledge": False}]})
        out = A.acknowledge("grafana:incident:x", "", "a reason with words", by="a", verified="t")
        assert out["ok"] is False and "clears when its condition resolves" in out["error"]


class TestTheStuckAcknowledgeC533:
    """C533 (the operator, 2026-10-06, s3's discards): the row re-raised above its band; three
    acknowledgements were RECORDED (bands 3.717, values 4.44, 5.92, 4.75, read on the host), each
    above its band, so the row stayed; the button stayed "Acknowledging…" and said nothing. The
    row named the newest acknowledgement's band while the reader still judged by the day
    before's (3.235)."""

    def _ack(self, monkeypatch, value, prom):
        return TestAcknowledgingWithinTheBand._acknowledge(None, monkeypatch, value, prom)

    def test_an_acknowledgement_that_cannot_hide_its_row_says_so_with_both_numbers(
            self, store, inventory, monkeypatch):
        out, _r = self._ack(monkeypatch, _firing(), _Prom(p95=3.717, now=4.44))
        assert out["ok"] is True and out["hides_now"] is False
        assert "Recorded." in out["words"] and "3.72" in out["words"] and "4.44" in out["words"]
        assert "above it" in out["words"] and "the band that governs" in out["words"]

    def test_its_note_says_its_times_in_the_viewers_zone(self, monkeypatch):
        """C3416: the note a script draws as text says each instant in the viewer's zone,
        naming it (no hover in plain text), never the recorded ISO or "HH:MM UTC"."""
        from zoneinfo import ZoneInfo
        import app as appmod
        from routes import v2
        monkeypatch.setattr(v2, "viewer_zone", lambda: ZoneInfo("America/Denver"))
        with appmod.app.test_request_context("/attention/acknowledge"):
            said = v2.times_text("Recorded. Acknowledged by a at 2026-11-14T18:03:07Z within "
                                 "a band of 3.7")
        assert "11:03" in said and "MST" in said, said
        assert "2026-11-14T18:03:07Z" not in said and "UTC" not in said, said

    def test_one_that_hides_its_row_says_nothing_more(self, store, inventory, monkeypatch):
        out, _r = self._ack(monkeypatch, _firing(), _Prom(p95=3.7, now=0.8))
        assert out["hides_now"] is True and out["words"] == ""

    def test_the_newest_acknowledgements_band_governs_never_the_readers_stale_one(
            self, store, inventory, monkeypatch):
        """The reader ran before the second acknowledgement and still carries the first one's
        band (3.235, value 3.6 above it); the second recorded 3.717. Its band governs: 3.6 is
        within it, so the row is hidden, and the words never name a band that did not decide."""
        from modules import acknowledgements as ACK

        value = _firing()
        self._ack(monkeypatch, value, _Prom(p95=3.717, now=3.6))
        key = next(iter(_rows(value)))["event"]
        value["bands"] = {key: {"band": 3.235, "value": 3.6, "in_band": False,
                                "at": "2099-01-01T00:00:00Z"}}
        rows, gone, _p = A._without_acknowledged(_rows(value))
        assert rows == [] and gone[0]["band"] == "within its band: 3.6 at or under 3.72"
        a = ACK.read()["rows"][-1]
        judged = ACK.within_band(a, value["bands"][key])
        assert judged["band"] == pytest.approx(3.717) and judged["value_from"] == "the reader"

    def test_the_newest_value_is_judged(self):
        from modules import acknowledgements as ACK
        a = {"band": 3.7, "value": 4.4, "at": "2026-10-06T18:28:54Z"}
        older = {"value": 3.6, "at": "2026-10-06T18:20:00Z"}
        newer = {"value": 3.6, "at": "2026-10-06T18:30:39Z"}
        assert ACK.within_band(a, older)["in_band"] is False, "the acknowledgement's is newer"
        assert ACK.within_band(a, newer)["in_band"] is True
        assert ACK.within_band({"band": 3.7, "value": None}, {})["in_band"] is None


def test_the_reasons_box_takes_the_focus_once_it_is_drawn_never_before():
    """C3092: the Acknowledge form's box was asked to take the focus in a timer that raced the
    timer Alpine shows the form in; measured with a real browser (2026-11-11), in 4 of 16 opens
    the focus was asked of a box not yet shown, which takes none (the browser test of the form
    failed those runs, and a person had to click the box). `focusWhenShown` asks only a box
    that is shown, asks again one deferred call at a time while it is not, and gives up after
    its bound. Driven here with a box and a queue of the test's own, so the order is exact."""
    from tests.test_device_v2 import _eval

    def run(script):
        return json.loads(_eval("nmas_v2.js", "NMAS_V2", "focusWhenShown ? (function () {"
                                " var q = [], log = [], F = window.NMAS_V2.focusWhenShown,"
                                " box = {offsetParent: null, focus: function () {"
                                " log.push('focus, shown ' + !!box.offsetParent); }};"
                                " function later(f) { q.push(f); }"
                                " function step() { q.shift()(); }"
                                + script + " return log; })() : 0"))

    # Asked before the form is shown: no focus is asked of the hidden box; it is asked again
    # after each deferred call, and takes the focus on the first one that finds it shown.
    assert run("F(box, 5, later); log.push('waiting ' + q.length);"
               " step(); log.push('waiting ' + q.length);"
               " box.offsetParent = {}; step(); log.push('waiting ' + q.length);") == [
        "waiting 1", "waiting 1", "focus, shown true", "waiting 0"]
    # Already shown: the focus at once, nothing deferred.
    assert run("box.offsetParent = {}; F(box, 5, later); log.push('waiting ' + q.length);") == [
        "focus, shown true", "waiting 0"]
    # Never shown: asked its bound of times and no more, and no focus is asked of a hidden box.
    assert run("F(box, 2, later); step(); step(); log.push('waiting ' + q.length);") == [
        "waiting 0"]
    # No box, or one that cannot take a focus: nothing happens, nothing is deferred.
    assert run("F(null, 5, later); F({offsetParent: {}}, 5, later);"
               " log.push('waiting ' + q.length);") == ["waiting 0"]
    # The bound is a small whole number the page hands it, and the form's open uses it.
    tries = json.loads(_eval("nmas_v2.js", "NMAS_V2", "FOCUS_TRIES"))
    assert isinstance(tries, int) and 2 <= tries <= 50, tries
    from tests.test_device_v2 import _js
    script = _js("nmas_v2.js")
    opened = script[script.index("A.data('acknowledge'"):]
    opened = opened[opened.index("open: function () {"):opened.index("cancel: function ()")]
    assert "focusWhenShown(box, FOCUS_TRIES);" in opened and "setTimeout" not in opened, opened


def test_the_button_is_never_left_busy_with_nothing_said():
    """The Acknowledge form's answer (`ackAnswer`, run in the shipped script): a refusal frees
    it and says why; recorded-and-hidden frees it AT ONCE, closed, saying "Acknowledged." and
    offering neither Acknowledge… nor Cancel again (`done`); recorded-and-NOT-hidden frees it
    and says why the row stays; and no answer within the bound frees it, saying that whether
    it was recorded is not known.

    The premise corrected (C1388, the operator, 2026-10-19): this test once held
    recorded-and-hidden BUSY "for the redraw that removes the row". On the host four rows sat
    on "Acknowledging…" for minutes after the server had answered 200 within milliseconds (its
    app log, 20:36:40 to 20:37:01): the redraw was held (C459) because the sent reason was
    still shown, so it never came. Waiting on a redraw is waiting on something the form cannot
    see; the answer is drawn in place, and the wait for it is bounded."""
    from tests.test_device_v2 import _eval

    def answer(status, body):
        return json.loads(_eval("nmas_v2.js", "NMAS_V2", f"ackAnswer({status}, {json.dumps(body)})"))

    hidden = answer(200, {"ok": True, "hides_now": True})
    assert hidden == {"busy": False, "isOpen": False, "said": "", "note": "Acknowledged.",
                      "done": True}, hidden
    # The wait is bounded: a number of seconds, about 2.5x the measured 2 s (the script says
    # its measurement), and past it the button is freed, the form closed (so its reason holds
    # no redraw) and the words say the outcome is not known and where it will be shown.
    bound = json.loads(_eval("nmas_v2.js", "NMAS_V2", "ACK_BOUND_MS"))
    assert isinstance(bound, int) and 2000 < bound <= 10000, bound
    late = json.loads(_eval("nmas_v2.js", "NMAS_V2", f"ackNoAnswer({bound})"))
    assert late["busy"] is False and late["isOpen"] is False and not late.get("done"), late
    assert late["said"].startswith(f"No answer within {bound // 1000} s"), late
    assert "whether it was recorded is not known" in late["said"], late
    assert "next redraw" in late["said"], late
    # C1394: a send that failed before any answer may still have been recorded: the same
    # not-known words with the failure's message, never "Not acknowledged".
    failed = json.loads(_eval("nmas_v2.js", "NMAS_V2", "ackSendFailed('NetworkError')"))
    assert failed["busy"] is False and failed["isOpen"] is False, failed
    assert failed["said"].startswith("The send failed (NetworkError), so whether it was "
                                     "recorded is not known"), failed
    assert "Not acknowledged" not in failed["said"] and "next redraw" in failed["said"], failed
    js = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js",
                           "nmas_v2.js"), encoding="utf-8").read()
    assert re.search(r"ACK_BOUND_MS\)\s*:\s*ackSendFailed\(e && e\.message\)\)", js), \
        "the send's rejection (not its abort) is drawn by ackSendFailed"
    stays = answer(200, {"ok": True, "hides_now": False, "words": "Recorded. above it"})
    assert stays == {"busy": False, "isOpen": False, "said": "", "note": "Recorded. above it"}
    refused = answer(409, {"ok": False, "error": "a reason"})
    assert refused["busy"] is False and refused["said"] == "Not acknowledged: a reason"
