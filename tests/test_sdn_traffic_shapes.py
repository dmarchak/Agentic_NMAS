"""C2169: the traffic shapes of the blind answer key that its "Rule: No" column names
(tests/fixtures/blind_sets/sdn_classify/blind_answer_key.md), each put through the real
collection and the real rules, no AI.

Each shape is built from the captured L4 flow (tests/test_sdn_detect.py's data), only its
addresses and ports changed, one flow per address pair and destination port as the lab's
application installs them (lab/sdn/ryu/l4_switch_13.py: no source port), and again with the
source port beside it, as an application matching the whole session does.

- A server's answers to its clients are never a scan (BS6): until 2026-12-19 a server with 20
  client sessions in a minute was one, at high confidence.
- Ordinary traffic that resembles a scan or a flood stays quiet (BS2, BS5, BS7, BF6).
- Every scan of one host over the threshold still fires, its target answering or not.
- A sweep of many hosts on one port is a scan (S5 and S8, C4588), at lower confidence, since a
  monitoring server looks the same; a host that opens sessions with many servers is none.
- The attack shapes the rules miss are held as missed, so a rule that starts to see one says so
  here: a target probed by several sources (S7, C4589). A slow scan (S6) and a flood under the factor (F7) are under
  thresholds a person sets.
"""
import pytest

from modules.sdn import detect as D
from tests.test_sdn_detect import (T0, V4_L4, V6_L4, VALUES, baseline_runs, captured_flows,
                                   collect, l4_copy, observe, rx, save)
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

V4 = [f"192.0.2.{n}" for n in range(1, 61)]
V6 = [f"2001:db8::{n:x}" for n in range(1, 61)]


@pytest.fixture(autouse=True)
def lab(networks):  # noqa: F811
    save()


def flow(src, dst, port, sport=None, packets=None):
    """The captured L4 flow of the address's family, between these two."""
    six = ":" in src
    f = l4_copy(V6_L4 if six else V4_L4, port)
    a, b = ("ipv6_src", "ipv6_dst") if six else ("nw_src", "nw_dst")
    f["match"][a], f["match"][b] = src, dst
    if sport:
        f["match"]["tp_src"] = sport
    if packets is not None:
        f["packet_count"] = packets
    return f


def scans(*passes, every=10):
    """The scan detections of each collection in turn, the capture's own L4 flows left out."""
    quiet = [f for f in captured_flows() if "tp_dst" not in f["match"]]
    out = []
    for n, flows in enumerate(passes):
        got = D.observe("Default", collect(T0 + n * every, flows=quiet + flows), values=VALUES)
        assert got["ok"], got
        out += [d for d in got["detections"] if d["rule"] == "scan"]
    return out


def sessions(client, server, n, port=443, sports=False, first=40000):
    """*n* sessions from *client* to *server*, both ways."""
    ask = [flow(client, server, port, first + k if sports else None) for k in range(n)]
    return ask + [flow(server, client, first + k, port if sports else None) for k in range(n)]


class TestAServersAnswers:
    @pytest.mark.parametrize("hosts", [V4, V6], ids=["ipv4", "ipv6"])
    @pytest.mark.parametrize("sports", [False, True])
    def test_one_client_s_many_sessions_are_no_scan(self, hosts, sports):
        assert scans(sessions(hosts[0], hosts[2], 40, sports=sports)) == []

    def test_many_clients_one_session_each_are_no_scan(self):
        flows = [f for k, c in enumerate(V4[5:45])
                 for f in sessions(c, V4[2], 1, first=40000 + k)]
        assert scans(flows) == []

    def test_what_was_left_out_is_said(self):
        quiet = [f for f in captured_flows() if "tp_dst" not in f["match"]]
        got = D.observe("Default", collect(T0, flows=quiet + sessions(V4[0], V4[2], 40)),
                        values=VALUES)
        (note,) = [n for n in got["notes"] if "answers" in n]
        assert note.startswith("192.0.2.3's 40 flows on ") and "were not counted" in note


class TestAScanStillIs:
    @pytest.mark.parametrize("hosts", [V4, V6], ids=["ipv4", "ipv6"])
    @pytest.mark.parametrize("first", [1, 40000])
    def test_its_target_answering_hides_nothing(self, hosts, first):
        """The target's resets go to the scanner's own high port, so it asks nobody: a scan of
        low ports and one of high ports both fire, and only the scanner is named."""
        probes = [flow(hosts[0], hosts[2], first + k) for k in range(30)]
        (d,) = scans(probes + [flow(hosts[2], hosts[0], 51000)])
        assert d["source"] == hosts[0] and d["measurement"]["value"] == 30

    def test_a_server_that_scans_its_client_is_one(self):
        """It answers a session and probes that client's low ports: those count."""
        (d,) = scans(sessions(V4[0], V4[2], 40)
                     + [flow(V4[2], V4[0], 1 + k) for k in range(25)])
        assert d["source"] == V4[2] and d["measurement"]["value"] == 25

    def test_answers_to_one_host_excuse_nothing_sent_to_another(self):
        """The host probed asks another server, and the prober answers another client."""
        (d,) = scans(sessions(V4[0], V4[2], 1) + [flow(V4[7], V4[9], 443)]
                     + [flow(V4[2], V4[7], 40000 + k) for k in range(25)])
        assert d["source"] == V4[2] and d["targets"] == [V4[7]]


class TestASweepOfHosts:
    @pytest.mark.parametrize("hosts", [V4, V6], ids=["ipv4", "ipv6"])
    def test_one_port_tried_on_many_is_a_scan_of_lower_confidence(self, hosts):
        (d,) = scans([flow(hosts[0], h, 23) for h in hosts[1:51]])
        assert (d["source"], d["basis"], d["confidence"]) == (hosts[0], "hosts", "lower")
        assert d["measurement"]["value"] == 50 and len(d["targets"]) == 50
        assert "tried tcp/23 on 50 hosts" in d["words"] and "a sweep of hosts" in d["words"]
        assert "monitoring server" in d["confidence_why"] and len(d["evidence"]) == 50

    def test_four_web_ports_across_every_host_names_the_four(self):
        (d,) = scans([flow(V4[0], h, p) for h in V4[1:31] for p in (80, 443, 8080, 8443)])
        assert d["measurement"]["ports"] == ["tcp/80", "tcp/443", "tcp/8080", "tcp/8443"]
        assert d["measurement"]["value"] == 30

    def test_it_is_counted_over_the_window_and_ends_with_it(self):
        """Ten hosts at 0 s and ten at 10 s, then one other session: it fires from the second collection
        to the one at 60 s, the last that still holds the first ten."""
        tens = [[flow(V4[0], h, 23) for h in V4[1 + 10 * n:11 + 10 * n]] for n in range(2)]
        got = scans(*tens, *[[flow(V4[40], V4[41], 22)]] * 8)
        assert [d["measurement"]["value"] for d in got] == [20] * 6
        assert [d["measurement"]["in_this_collection"] for d in got] == [10] + [0] * 5

    def test_the_threshold_is_the_scans_own(self):
        assert scans([flow(V4[0], h, 23) for h in V4[1:20]]) == []
        assert len(scans([flow(V4[0], h, 23) for h in V4[1:21]])) == 1

    def test_sessions_with_many_servers_are_none(self):
        """A browser or a proxy opens sessions with as many hosts, each carrying packets."""
        assert scans([flow(V4[0], h, 443, packets=5) for h in V4[1:51]]) == []

    def test_a_probe_that_becomes_a_session_is_no_longer_one(self):
        first = [flow(V4[0], h, 443, packets=1) for h in V4[1:16]]
        then = [flow(V4[0], h, 443, packets=9) for h in V4[1:16]]
        more = [flow(V4[0], h, 443, packets=1) for h in V4[16:31]]
        assert scans(first, then + more) == []

    def test_a_resolver_asking_many_servers_is_none(self):
        flows = []
        for h in V4[1:51]:
            f = flow(V4[0], h, 53)
            f["match"]["nw_proto"] = 17
            flows.append(f)
        assert scans(flows) == []

    def test_auto_leaves_it_to_a_person(self):
        from modules.sdn import modes as MD
        from tests.test_sdn_auto_limits import turned_on
        d, ports = sorted(scans([flow(V4[0], h, 23) for h in V4[1:51]]
                                + [flow(V4[4], V4[2], 1 + k) for k in range(30)]),
                          key=lambda x: x["basis"])
        turned_on()
        got = MD.decide("Default", "low", T0 + 60, detection=d, action="drop_source")
        assert not got["auto"] and "which a monitoring server does too" in got["words"]
        assert MD.decide("Default", "low", T0 + 60, detection=ports,
                         action="drop_source")["auto"]


class TestOrdinaryTrafficIsQuiet:
    @pytest.mark.parametrize("flows", [
        pytest.param([flow(V4[0], h, p) for h in V4[1:4]
                      for p in (22, 25, 53, 80, 110, 143, 443, 3306)], id="BS2 monitoring"),
        pytest.param([flow(V4[0], h, 80) for h in V4[1:4]], id="BS5 health checks"),
        pytest.param([flow(V4[0], "239.255.255.250", 1900),
                      flow(V4[0], "224.0.0.251", 5353)], id="BS7 discovery")])
    def test_no_scan(self, flows):
        assert scans(*[flows] * 6) == []

    def test_a_five_second_burst_is_no_flood(self):
        """BF6: one collection over the threshold, the next under it."""
        baseline_runs(5)
        burst = observe(T0 + 50, second=rx(10000))
        after = observe(T0 + 60, second=rx(500))
        assert burst["pending"] and after["pending"] == []
        assert not [d for o in (burst, after) for d in o["detections"] if d["rule"] == "flood"]


class TestWhatTheRulesMiss:
    """Held as missed, so the day a rule sees one this says so."""

    def test_a_target_probed_by_three_sources_fifteen_ports_each(self):
        flows = [flow(s, V4[2], 100 + 15 * n + k)
                 for n, s in enumerate((V4[0], V4[1], V4[3])) for k in range(15)]
        assert scans(flows) == [], "C4589"

    def test_one_port_every_ten_seconds_is_under_the_threshold(self):
        assert scans(*[[flow(V4[0], V4[2], 100 + k)] for k in range(30)]) == []

    def test_four_times_the_baseline_is_under_the_factor(self):
        baseline_runs(5)
        outs = [observe(T0 + 50 + 10 * n, second=rx(2000)) for n in range(5)]
        assert not [d for o in outs for d in o["detections"] if d["rule"] == "flood"]
