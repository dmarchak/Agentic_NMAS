"""C1995 (the operator, 2026-10-27 and 2026-10-28): what the SDN loop can see on each switch, on
SDN › Responses (What each switch shows), as a file, and, while the loop runs where a port scan
cannot be seen, in Needs attention. One question: is a switch whose flows hide a scan ever drawn
as one that shows it? The controller's answers are the captured ones of tests/test_sdn_v2.py."""
import copy
import json

import pytest

from modules import attention as A
from modules import sdn_ops_page as P
from modules.readers import sdn_controllers as R
from tests.test_sdn_v2 import BASE, T0, get, lab, networks, store_read, value, words  # noqa: F401

L4 = {"granularity": "L4", "scan_by_ports": True, "by_granularity": {"L4": 2},
      "words": "flows match transport ports"}
L2 = {"granularity": "L2", "scan_by_ports": False, "by_granularity": {"L2": 2},
      "words": "flows match MAC addresses only"}


def switch(n, coverage=None, **kw):
    """One switch of the reader's stored row, *n* its datapath id."""
    return dict({"dpid": n, "dpid_hex": f"{n:016x}", "name": f"edge{n}", "state": "ok",
                 "error": "", "flows": [], "active_flows": 2, "drop_flows": 0,
                 "coverage": coverage, "rates": [], "rates_s": 1.0, "blind_since": "",
                 "port_desc": None}, **kw)


@pytest.fixture
def stored(monkeypatch):
    """Set what the last read of Default kept: ``stored(switches, state=…)``."""
    from modules import reader_job

    held = {"state": "ok", "doc": None}
    monkeypatch.setattr(reader_job, "read_cached_for", lambda name, network: held)
    monkeypatch.setattr(P, "switch_namer", lambda network: lambda s: s.get("name") or "")

    def put(switches, state="connected", **kw):
        held["doc"] = {"last_good": {"value": {"read_at": R._iso(T0), "controllers": [dict({
            "name": "ctl", "url": BASE, "state": state, "switches": switches,
            "last_good_at": R._iso(T0 - 90)}, **kw)]}}}
        return held
    return put


class TestTheReadKeepsIt:
    def test_the_capture_s_port_rates_and_drop_flows_are_kept(self, lab):  # noqa: F811
        store_read()
        (sw,) = value()["controllers"][0]["switches"]
        assert [p["port_no"] for p in sw["rates"]] == [1, 2, 3, "LOCAL"]
        assert sw["drop_flows"] == 1 and sw["blind_since"] == ""

    @pytest.mark.parametrize("coverage,before,after", [
        (L2, {}, "now"), (L2, {"blind_since": "then"}, "then"), (L4, {"blind_since": "then"}, ""),
        (None, {"blind_since": "then"}, "then"), (None, None, "")],
        ids=["first seen blind", "still blind", "shows ports again", "a failed read", "never"])
    def test_since_when_a_switch_hides_a_scan(self, coverage, before, after):
        assert R._blind_since({"coverage": coverage}, before, "now") == after


class TestTheCard:
    def test_a_switch_that_hides_a_scan_leads_and_is_counted(self, stored):
        stored([switch(1, L4), switch(2, L2, blind_since=R._iso(T0 - 60)),
                switch(3, None, error="timed out")])
        got = P.collection_view("Default")
        assert [r["switch"] for r in got["rows"]] == ["edge2", "edge3", "edge1"]
        assert (got["total"], got["blind"], got["unread"]) == (3, 1, 1)
        assert [r["blind"] for r in got["rows"]] == [True, False, False]

    def test_a_switch_with_no_flows_read_is_never_drawn_as_showing_a_scan(self, stored):
        stored([switch(1, None)])
        (row,) = P.collection_view("Default")["rows"]
        assert row["error"] == "its flows were not read" and not row["blind"]

    def test_the_busiest_ports_first_and_the_rest_counted(self, stored):
        rates = [{"port_no": n, "rx_pps": float(n), "tx_pps": 0.0, "rx_bytes_per_s": n * 125000.0,
                  "tx_bytes_per_s": 0.0} for n in range(1, 12)]
        stored([switch(1, L4, rates=rates, port_desc=[{"port_no": 11, "name": "eth11"}])])
        (row,) = P.collection_view("Default")["rows"]
        assert [p["port_no"] for p in row["ports"]] == [11, 10, 9, 8, 7, 6, 5, 4]
        assert row["ports_more"] == 3
        assert (row["ports"][0]["name"], row["ports"][0]["rx_mbps"]) == ("eth11", 11.0)

    def test_a_rate_nobody_measured_is_said_never_drawn_as_zero(self, stored):
        stored([switch(1, L4, rates=[{"port_no": 1}, {"port_no": 2, "note": "a reset"}])])
        (row,) = P.collection_view("Default")["rows"]
        assert {p["port_no"]: p["note"] for p in row["ports"]} == {
            1: "no time passed between the two reads", 2: "a reset"}

    def test_a_large_network_draws_twenty_and_counts_the_rest(self, stored):
        stored([switch(n, L4) for n in range(1, 60)] + [switch(60, L2)])
        got = P.collection_view("Default")
        assert (len(got["rows"]), got["more"], got["rows"][0]["switch"]) == (20, 40, "edge60")

    def test_a_controller_not_answering_dates_its_switches(self, stored):
        stored([switch(1, L4)], state="not_answering")
        assert P.collection_view("Default")["rows"][0]["stale"] == R._iso(T0 - 90)

    @pytest.mark.parametrize("held,state", [
        ({"state": "unreadable", "why": "bad JSON"}, "unreadable"), ({"state": "none"}, "none")])
    def test_no_read_and_an_unreadable_one_are_different_states(self, monkeypatch, held, state):
        from modules import reader_job
        monkeypatch.setattr(reader_job, "read_cached_for", lambda n, network: held)
        got = P.collection_view("Default")
        assert (got["state"], got["total"]) == (state, 0)
        assert got["error"] == held.get("why", "")


class TestThePage:
    def test_the_card_says_what_the_read_kept_of_the_capture_s_switch(self, lab):  # noqa: F811
        store_read()
        _r, html = get(lab, "/v2/sdn/responses?list=Default")
        said = words(html)
        (row,) = P.collection_view("Default")["rows"]
        assert not row["blind"]
        assert "What each switch shows" in said and row["switch"] in said
        assert "Every switch whose flows were read shows a scan's ports." in said
        assert "transport ports" in said and "(1 drop)" in said

    def test_a_switch_that_hides_a_scan_says_so_and_what_to_press(
            self, lab, monkeypatch):  # noqa: F811
        store_read()
        seen = copy.deepcopy(P._collected("Default"))
        seen["switches"][0].update(coverage=L2, blind_since=R._iso(T0 - 60))
        monkeypatch.setattr(P, "_collected", lambda network: seen)
        said = words(get(lab, "/v2/sdn/responses?list=Default")[1])
        assert P.collection_view("Default")["blind"] == 1
        assert "1 of 1 switch cannot show a scan's ports:" in said
        assert "packet rate only" in said and "Watch its ports…" in said

    def test_the_file_is_what_the_read_kept_and_before_one_there_is_none(
            self, lab):  # noqa: F811
        url = "/v2/sdn/collection/download?list=Default"
        r, text = get(lab, url)
        assert (r.status_code, text) == (404, "Nothing to download: Default's SDN controllers "
                                              "have not been read yet.\n")
        store_read()
        (kept,) = value()["controllers"][0]["switches"]
        r, text = get(lab, url)
        assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
        (sw,) = json.loads(text)["switches"]
        assert (kept["active_flows"], len(kept["flows"]), len(kept["rates"])) == (9, 9, 4)
        assert all(sw[k] == kept[k] for k in ("active_flows", "flows", "rates", "coverage"))
        assert BASE not in text and "url" not in sw


class TestNeedsAttention:
    def rows(self, held, now=T0, running=True):
        return A.sdn_controllers_source(found={"Default": held}, now=now,
                                        running=lambda n: running)["rows"]

    def test_a_running_loop_that_cannot_see_a_scan_is_one_row(self, stored):
        held = stored([switch(1, L4), switch(2, L2, blind_since=R._iso(T0 - 700)),
                       switch(3, L2, blind_since=R._iso(T0 - 900))])
        (r,) = self.rows(held)
        assert (r["kind"], r["level"], r["since"]) == ("scan_blind", "warning",
                                                       R._iso(T0 - 900))
        assert r["what"] == ("The SDN loop on Default cannot see a port scan on 2 of 3 "
                             "switches")
        assert "edge3, edge2" in r["cause"] and "edge1" not in r["cause"]
        assert r["action"]["href"] == "/v2/sdn/responses?list=Default"

    def test_a_moment_s_blindness_is_no_row(self, stored):
        held = stored([switch(2, L2, blind_since=R._iso(T0 - A.SCAN_BLIND_SECONDS + 1))])
        assert self.rows(held) == []
        assert len(self.rows(held, now=T0 + 1)) == 1

    def test_a_stopped_loop_is_no_row(self, stored):
        held = stored([switch(2, L2, blind_since=R._iso(T0 - 900))])
        assert self.rows(held, running=False) == []

    def test_a_controller_not_answering_is_its_own_row_alone(self, stored):
        held = stored([switch(2, L2, blind_since=R._iso(T0 - 900))], state="not_answering",
                      error="could not connect", kind="ryu")
        assert [r["kind"] for r in self.rows(held)] == ["not_answering"]
