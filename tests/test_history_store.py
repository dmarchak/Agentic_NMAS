"""History past the live store's retention (C406; NSOT_STAGE7_PLAN 14.2).

From about 2026-11-28 the tool could not show a metric older than 90 days, though Thanos held
it: every panel read Grafana's live Prometheus datasource, and a range past 90 days was
refused. Measured 2026-10-04 (read-only, via LAN): Thanos Query answers the tool's own reads
the same as Prometheus (the targets, coverage's two queries, adjacencies, restarts, 30- and
60-day ranges exactly; one rate to 2.13e-16 relative, summation order), adding only its
external labels (`monitor`, `replica`) to raw selectors.

Now a panel range longer than `metrics_live_retention_days` reads the datasource named by
`grafana_history_datasource_uid` (empty by default, so nothing changes until it is set): the
same expression on the store that keeps it, said in the panel's foot line; the range control
says both stores; a setting naming a datasource Grafana does not hold, or a non-PromQL one, is
refused naming it. The datasource list is the host's shape (uid, type, name), the UIDs
replaced.
"""

import pytest

from modules import panels
from tests.test_telemetry_fold import _Grafana, stored  # noqa: F401 (the fixture)

DATASOURCES = [{"uid": "grafana", "type": "datasource", "name": "-- Grafana --", "is_default": False},
               {"uid": "thanos-lake", "type": "prometheus", "name": "Thanos (lake)",
                "is_default": False},
               {"uid": "loki", "type": "loki", "name": "loki", "is_default": False},
               {"uid": "prom", "type": "prometheus", "name": "prometheus", "is_default": True}]
DAY = 86400


@pytest.fixture
def settings(monkeypatch):
    values = {}
    monkeypatch.setattr("modules.settings_schema.get_setting",
                        lambda key, default=None: values.get(key, default))
    return values


class TestTheHistoryStore:
    def test_unset_is_none_and_says_nothing(self, settings):
        assert panels.history_store(DATASOURCES, "Default") == (None, "")

    def test_set_names_grafanas_promql_datasource(self, settings):
        settings["grafana_history_datasource_uid"] = "thanos-lake"
        assert panels.history_store(DATASOURCES, "Default") == (
            {"uid": "thanos-lake", "type": "prometheus", "name": "Thanos (lake)"}, "")

    @pytest.mark.parametrize("uid,why", [("gone", "is not one Grafana holds"),
                                         ("loki", "is a loki datasource, not PromQL")])
    def test_a_wrong_setting_is_said(self, settings, uid, why):
        settings["grafana_history_datasource_uid"] = uid
        ds, said = panels.history_store(DATASOURCES, "Default")
        assert ds is None and why in said


class TestTheRangeIsServedNeverTrimmed:
    def test_within_the_live_store_needs_no_history(self, settings):
        """90 days is inside the live store's retention: served (no refusal) with no history
        store set."""
        assert panels.check_range(90 * DAY, "prometheus",
                                  panels.stores(DATASOURCES, "Default")) is None

    def test_past_it_with_no_history_is_refused_naming_the_setting(self, settings):
        with pytest.raises(panels.RangeRefused, match=r"the live store keeps 90 days, and no "
                                                      r"history store is set"):
            panels.check_range(91 * DAY, "prometheus", panels.stores(DATASOURCES, "Default"))

    def test_past_it_with_a_wrong_setting_is_refused_naming_why(self, settings):
        settings["grafana_history_datasource_uid"] = "gone"
        st = panels.stores(DATASOURCES, "Default")
        with pytest.raises(panels.RangeRefused, match="gone .* is not one Grafana holds"):
            panels.check_range(91 * DAY, "prometheus", st)

    def test_past_it_with_history_is_served(self, settings):
        """Past the live store, a history store Grafana holds serves the range: no refusal."""
        settings["grafana_history_datasource_uid"] = "thanos-lake"
        assert panels.check_range(400 * DAY, "prometheus",
                                  panels.stores(DATASOURCES, "Default")) is None

    def test_the_live_retention_is_the_setting(self, settings):
        settings["metrics_live_retention_days"] = 30
        with pytest.raises(panels.RangeRefused, match="the live store keeps 30 days"):
            panels.check_range(31 * DAY, "prometheus", panels.stores(DATASOURCES, "Default"))

    def test_c829_prometheus_s_own_retention_once_read_is_the_live_retention(self, settings):
        """C829: one owner of the live store's retention. Once Prometheus's flags are read
        (`history_promq.limits`, the metrics builder's read), the live store keeps what its
        `storage.tsdb.retention.time` says, for the range check and History's coverage line
        alike; the setting answers only while nothing has read them. Nothing is asked to
        answer it (`kept_seconds` reads what is held)."""
        import copy

        from modules import history_promq as P
        from modules import history_query as HQ
        from tests.test_history_ask_metrics import FLAGS

        flags = copy.deepcopy(FLAGS)
        flags["data"]["storage.tsdb.retention.time"] = "15d"
        settings["metrics_live_retention_days"] = 30
        assert P.kept_seconds("Default") is None and panels.live_seconds("Default") == 30 * DAY
        P.limits("Default", _Prometheus(flags), 1.0)
        assert panels.live_seconds("Default") == 15 * DAY
        assert HQ.coverage("Default")["metrics_live_days"] == 15
        with pytest.raises(panels.RangeRefused, match="the live store keeps 15 days"):
            panels.check_range(16 * DAY, "prometheus", panels.stores(DATASOURCES, "Default"))

    def test_loki_keeps_its_own_limit(self, settings):
        settings["grafana_history_datasource_uid"] = "thanos-lake"
        with pytest.raises(panels.RangeRefused, match="Loki serves at most 30 days"):
            panels.check_range(31 * DAY, "loki", panels.stores(DATASOURCES, "Default"))


class _Prometheus:
    """Prometheus's flags (*flags*, tests/test_history_ask_metrics.py's capture) through the
    integration client's one GET, and an empty configuration."""

    def __init__(self, flags):
        self.flags = flags

    def _get(self, path, **params):
        body = self.flags if path == "api/v1/status/flags" else {"status": "success",
                                                                 "data": {"yaml": ""}}

        class _R:
            @staticmethod
            def json():
                return body
        return {"ok": True, "response": _R()}


def _traffic(stored):  # noqa: F811
    return next(p for p in stored["panels"] if p.get("title") == "Traffic in")


class TestThePanelReadsTheStoreThatKeepsTheRange:
    def test_a_long_range_asks_the_history_store_the_same_expression(self, settings, stored):  # noqa: F811
        settings["grafana_history_datasource_uid"] = "thanos-lake"
        st = panels.stores(DATASOURCES, "Default")
        prom = panels.default_datasource(DATASOURCES, "prometheus")
        short = panels.build_request(_traffic(stored), stored, {"device": "s1"}, 7 * DAY, prom,
                                     st)
        long = panels.build_request(_traffic(stored), stored, {"device": "s1"}, 180 * DAY, prom,
                                    st)
        assert {q["datasource"]["uid"] for q in short["queries"]} == {"prom"}
        assert {q["datasource"]["uid"] for q in long["queries"]} == {"thanos-lake"}
        assert [q["expr"] for q in short["queries"]] == [q["expr"] for q in long["queries"]]
        assert long["queries"][0]["intervalMs"] >= 15 * 60 * 1000, "a long range, a wide step"

    def test_the_panel_says_which_store_answered(self, settings, stored):  # noqa: F811
        settings["grafana_history_datasource_uid"] = "thanos-lake"
        st = panels.stores(DATASOURCES, "Default")
        prom = panels.default_datasource(DATASOURCES, "prometheus")
        assert panels.store_words(7 * DAY, _traffic(stored), stored, {"device": "s1"}, prom,
                                  st) == ""
        assert panels.store_words(180 * DAY, _traffic(stored), stored, {"device": "s1"}, prom,
                                  st) == ("from the history store Thanos (lake): the live "
                                               "store keeps 90 days")

    def test_the_range_control_says_both_stores(self, settings):
        assert panels.limit_words(panels.stores(DATASOURCES, "Default")) == "The live store keeps 90 days"
        settings["grafana_history_datasource_uid"] = "thanos-lake"
        assert panels.limit_words(panels.stores(DATASOURCES, "Default")) == ("The live store keeps 90 days; a longer range "
                                                   "reads the history store Thanos (lake)")

    def test_through_the_device_panel_request(self, settings, stored, monkeypatch):  # noqa: F811
        from modules import device_page
        value = {"dashboards": {"nmas-device": stored}, "datasources": DATASOURCES}
        monkeypatch.setattr(device_page, "_cached", lambda reader, *_l: (value, "2026-10-04T00:00:00Z", ""))
        settings["grafana_history_datasource_uid"] = "thanos-lake"
        asked = []

        class G(_Grafana):
            def query(self, body):
                asked.append(body)
                return super().query(body)

        payload, status = device_page.panel_data({"hostname": "s1"}, "Default", "nmas-device",
                                                 _traffic(stored)["id"], "180d", client=G())
        assert status == 200, payload
        assert {q["datasource"]["uid"] for q in asked[0]["queries"]} == {"thanos-lake"}
        assert payload["store"].startswith("from the history store Thanos (lake)")
        payload, status = device_page.panel_data({"hostname": "s1"}, "Default", "nmas-device",
                                                 _traffic(stored)["id"], "7d", client=G())
        assert status == 200 and payload["store"] == ""


def test_the_foot_line_draws_the_store():
    import json
    import os

    import dukpy
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = open(os.path.join(root, "static", "js", "nmas_panels.js"), encoding="utf-8").read()
    got = json.loads(dukpy.evaljs("var window = {};\n" + src + "\nJSON.stringify("
                                  "window.NMAS_PANELS.footWords({range: '180 days', step: 21600, "
                                  "store: 'from the history store Thanos (lake): the live store "
                                  "keeps 90 days'}));"))
    assert got == ("180 days, step 21600 s · from the history store Thanos (lake): the live "
                   "store keeps 90 days")
