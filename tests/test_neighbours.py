"""The device page's Neighbours (register C38; NSOT_GUI_BRIEF 3.3; step 4),
from `modules/neighbours`.

Expected adjacencies come from the nine REAL fleet configs, parsed by the real
parsers as committed intent would hold them; what the devices report is
Prometheus's REAL answer for `ospfNbrState`, `ospfv3NbrState`,
`cbgpPeer2State` and `up`, captured read-only from the host on 2026-10-01
(`tests/fixtures/prometheus/neighbours.json`). Every failure state is a
minimal edit of that answer. Nothing here opens a session to a device: the
page reads Prometheus.
"""

import copy
import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLEET = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")
CAPTURE = os.path.join(ROOT, "tests", "fixtures", "prometheus", "neighbours.json")
UP = 'up{job=~"ospf|ospfv3|bgp"}'
METRICS = ("ospfNbrState", "ospfv3NbrState", "cbgpPeer2State")


def _intents():
    from modules.nsot.parsers import get_parser
    out = {}
    for f in sorted(os.listdir(FLEET)):
        host = f[:-4]
        dialect = "cisco_iosxe" if host.startswith("r") else "cisco_ios"
        out[host] = get_parser(dialect).parse(open(os.path.join(FLEET, f), encoding="utf-8").read())
    return out


def _capture():
    return json.load(open(CAPTURE, encoding="utf-8"))


def _for(cap, host):
    res = {m: [r for r in cap[m]["data"]["result"] if r["metric"].get("device") == host]
           for m in METRICS}
    up = {r["metric"]["job"]: int(r["value"][1]) for r in cap[UP]["data"]["result"]
          if r["metric"]["device"] == host}
    return res, up


def _view(host, intents=None, cap=None):
    from modules import neighbours as N
    intents = intents if intents is not None else _intents()
    res, up = _for(cap or _capture(), host)
    return N.compare(intents, host, res, up)


def _rows(view, proto):
    return next((p["rows"] for p in view["protocols"] if p["proto"] == proto), [])


class TestTheFleetAsItIs:
    def test_the_capture_is_real_and_whole(self):
        cap = _capture()
        assert len(cap["ospfNbrState"]["data"]["result"]) >= 30
        assert {r["metric"]["device"] for r in cap[UP]["data"]["result"]} >= {"r1", "r3", "s3"}

    def test_r3_expects_what_it_reports_every_adjacency_up(self):
        v = _view("r3")
        ospf = {(r["peer"], r["via"]) for r in _rows(v, "ospf")}
        # Its core segment (five peers) and the /31 to r4: r4 twice, one per link.
        assert ospf == {("r1", "GigabitEthernet3"), ("r2", "GigabitEthernet3"),
                        ("r4", "GigabitEthernet3"), ("s3", "GigabitEthernet3"),
                        ("s4", "GigabitEthernet3"), ("r4", "GigabitEthernet4")}
        assert len(_rows(v, "ospfv3")) == 4
        assert {r["address"] for r in _rows(v, "bgp")} == {"198.51.100.1", "2001:db8:51::2"}
        assert v["counts"] == {"up": 12, "down": 0, "not_seen": 0, "unexpected": 0}

    def test_s3s_passive_management_segment_is_not_expected(self):
        """C prime's property: s3 forms no adjacency on Vlan99."""
        rows = _rows(_view("s3"), "ospf")
        assert {r["via"] for r in rows} == {"Vlan100"} and len(rows) == 5
        assert all(r["state"] == "up" for r in rows)

    def test_ospf_on_s3s_management_segment_is_still_not_s3s_neighbour(self):
        """The case the fleet cannot show by itself: a device running OSPF on
        Vlan99's subnet (the shape option C would have deployed). A minimal
        edit of r1's REAL intent: its core interface readdressed onto
        10.255.0.0/24 and its network statement with it. s3's Vlan99 is
        passive, so no adjacency is expected of s3; the new device expects one
        it will never get, and says so."""
        intents = _intents()
        r6 = copy.deepcopy(intents["r1"])
        for iface in r6["interfaces"]:
            if iface["name"] == "GigabitEthernet2":
                iface["ipv4"] = "10.255.0.32 255.255.255.0"
        r6["routing"]["ospf"][0]["networks"] = ["network 10.255.0.0 0.0.0.255 area 0"]
        intents["r6"] = r6
        assert not any(r["peer"] == "r6" for r in _rows(_view("s3", intents=intents), "ospf"))
        from modules import neighbours as N
        assert [e["peer"] for e in N.expected(intents, "r6") if e["proto"] == "ospf"] == []

    def test_two_way_is_up_between_two_drothers(self):
        rows = {r["peer"]: r for r in _rows(_view("r1"), "ospf")}
        assert rows["r2"]["state"] == "up" and rows["r2"]["words"] == "2-way"
        assert rows["r3"]["words"] == "full"

    def test_a_rip_device_has_no_adjacency_rows(self):
        assert _view("s1")["protocols"] == []


class TestWhatGoesWrongIsNamed:
    def test_a_neighbour_the_device_stopped_reporting_is_not_seen(self):
        cap = _capture()
        cap["ospfNbrState"]["data"]["result"] = [
            r for r in cap["ospfNbrState"]["data"]["result"]
            if not (r["metric"]["device"] == "r3" and r["metric"]["ospfNbrIpAddr"] == "10.255.2.15")]
        v = _view("r3", cap=cap)
        gone = [r for r in _rows(v, "ospf") if r["state"] == "not_seen"]
        assert [(r["peer"], r["via"]) for r in gone] == [("r4", "GigabitEthernet4")]
        assert v["counts"]["not_seen"] == 1

    def test_a_stuck_neighbour_is_down_with_its_state(self):
        cap = _capture()
        for r in cap["ospfNbrState"]["data"]["result"]:
            if r["metric"]["device"] == "r1" and r["metric"]["ospfNbrIpAddr"] == "10.255.3.13":
                r["value"][1] = "3"
        row = next(r for r in _rows(_view("r1", cap=cap), "ospf") if r["peer"] == "r3")
        assert row["state"] == "down" and row["words"] == "init"

    def test_a_bgp_session_not_established_is_down(self):
        cap = _capture()
        for r in cap["cbgpPeer2State"]["data"]["result"]:
            if r["metric"]["cbgpPeer2RemoteAddr"] == "198.51.100.1":
                r["value"][1] = "3"
        row = next(r for r in _rows(_view("r3", cap=cap), "bgp") if r["address"] == "198.51.100.1")
        assert row["state"] == "down" and row["words"] == "active"

    def test_a_neighbour_intent_does_not_imply_is_unexpected(self):
        intents = _intents()
        del intents["s4"]                     # s4's adjacency is no longer implied
        v = _view("r1", intents=intents)
        extra = [r for r in _rows(v, "ospf") if r["state"] == "unexpected"]
        assert [r["address"] for r in extra] == ["10.255.3.24"]
        assert extra[0]["managed"] is False

    def test_a_peer_outside_management_is_said(self):
        intents = _intents()
        del intents["r5"]                     # r5 retired: not in committed intent
        rows = _rows(_view("r3", intents=intents), "bgp")
        assert rows and all(not r["managed"] and r["peer"] == "" for r in rows)
        assert all(r["state"] == "up" for r in rows)

    def test_an_unscraped_protocol_is_not_measured_never_not_seen(self):
        cap = _capture()
        cap[UP]["data"]["result"] = [r for r in cap[UP]["data"]["result"]
                                     if not (r["metric"]["device"] == "r3" and r["metric"]["job"] == "bgp")]
        cap["cbgpPeer2State"]["data"]["result"] = []
        v = _view("r3", cap=cap)
        bgp = next(p for p in v["protocols"] if p["proto"] == "bgp")
        assert bgp["measured"] is False and "does not scrape BGP from r3" in bgp["why"]
        assert {r["state"] for r in bgp["rows"]} == {"unknown"}
        assert v["counts"]["not_seen"] == 0

    def test_a_failed_scrape_is_said(self):
        cap = _capture()
        for r in cap[UP]["data"]["result"]:
            if r["metric"]["device"] == "r3" and r["metric"]["job"] == "ospf":
                r["value"][1] = "0"
        ospf = next(p for p in _view("r3", cap=cap)["protocols"] if p["proto"] == "ospf")
        assert "no `ospf` scrape of r3 has answered Prometheus in the last 5 minutes" in ospf["why"]


def test_a_failed_scrape_keeps_the_last_good_value():
    """The operator, 2026-10-12: "r1 (OSPF) not measured" on Needs attention while r1 was up.
    r1's OSPF walk times out on about 1.4% of scrapes (20 lone minutes in 24 h, measured), and
    an instant read is blank for the minute after one. Both reads ask over a 5-minute window:
    measured when any scrape in it answered, each adjacency its last good sample."""
    from modules import neighbours as N
    # Raw samples over the window (the operator's caveat, 2026-10-12): each keeps its own
    # scrape time, which `last_over_time` replaced with the query's.
    assert N.query("ospfNbrState", "r1") == 'ospfNbrState{device="r1"}[5m]'
    assert N.query("up", "r1") == 'up{device="r1",job=~"ospf|ospfv3|bgp"}[5m]'
    assert N.query("up") == 'up{job=~"ospf|ospfv3|bgp"}[5m]'
    assert N.query("cbgpPeer2State") == "cbgpPeer2State{}[5m]"
    import inspect
    from modules.readers import adjacencies
    for src in (inspect.getsource(adjacencies.prometheus_all), inspect.getsource(N.for_device)):
        assert "rows_of(metric," in src


WINDOW = os.path.join(os.path.dirname(__file__), "fixtures", "prometheus",
                      "neighbours_window_r1.json")


def _window():
    with open(WINDOW, encoding="utf-8") as fh:
        return json.load(fh)["answers"]


class TestALastGoodValueSaysWhen:
    """The operator, 2026-10-12 (C690's caveat): when a neighbour's value is the last good one
    rather than the current scrape, Neighbours and Needs attention say "as of <time>". Over
    Prometheus's real answer for r1's window (5 OSPF neighbours, 5 samples each)."""

    def _fold(self, answers=None):
        from modules import neighbours as N
        answers = answers or _window()
        res = {m: N.rows_of(m, answers[m]["data"]["result"]) for m in METRICS}
        up = {r["metric"]["job"]: int(r["value"][1])
              for r in N.rows_of("up", answers["up"]["data"]["result"])}
        return res, up

    def test_each_series_keeps_its_newest_sample_and_its_own_time(self):
        res, up = self._fold()
        raw = _window()["ospfNbrState"]["data"]["result"]
        assert len(raw) == 5 and all(len(r["values"]) == 5 for r in raw)
        assert [r["value"] for r in res["ospfNbrState"]] == [r["values"][-1] for r in raw]
        assert up == {"ospf": 1, "ospfv3": 1}

    def test_a_failed_newest_scrape_still_counts_as_measured(self):
        # One edit: r1's newest OSPF scrape failed (up 0); an earlier one in the window answered.
        answers = copy.deepcopy(_window())
        for r in answers["up"]["data"]["result"]:
            if r["metric"]["job"] == "ospf":
                r["values"][-1][1] = "0"
        _res, up = self._fold(answers)
        assert up["ospf"] == 1

    def test_current_samples_carry_no_as_of_and_old_ones_do(self):
        from modules import neighbours as N
        res, up = self._fold()
        newest = max(float(r["value"][0]) for r in res["ospfNbrState"])
        fresh = N.compare(_intents(), "r1", res, up, now=newest + 30)
        ospf = next(p for p in fresh["protocols"] if p["proto"] == "ospf")
        assert "as_of" not in ospf and not any(r.get("as_of") for r in ospf["rows"])
        # Four minutes later with no newer sample: the last good report, said as of its time.
        old = N.compare(_intents(), "r1", res, up, now=newest + 240)
        ospf = next(p for p in old["protocols"] if p["proto"] == "ospf")
        assert ospf["as_of"] == N._iso(newest)
        reported = [r for r in ospf["rows"] if r.get("at")]
        assert reported and all(r["as_of"] == r["at_iso"] for r in reported)
        assert all(r.get("as_of") for r in ospf["rows"] if r["state"] == "not_seen")

    def test_needs_attention_says_as_of_on_a_side(self):
        from modules import attention
        side = {"device": "r1", "via": "Gi2", "address": "10.255.3.12", "state": "down",
                "words": "INIT", "as_of": "2026-10-12T03:36:59Z"}
        value = {"configured": True, "unmeasured": [], "errors": [],
                 "adjacencies": {"k": {"list": "Lab", "protocol": "OSPF", "devices": ["r1", "r2"],
                                       "managed": True, "network": "10.255.3.0/24", "reads": 5,
                                       "since": "2026-10-12T03:30:00Z", "sides": [side]}}}
        got = attention.adjacency_source(cached={"state": "ok", "doc": {"last_good": {
            "value": value, "value_at": "2026-10-12T03:40:00Z"}, "stale_after_seconds": 300}})
        cause = got["rows"][0]["cause"]
        # Its instant, which the screen draws in its viewer's zone (C3290).
        assert "r1 Gi2 reports it INIT (as of 2026-10-12T03:36:59Z, its last good scrape)" in cause


class TestRipFromTheReader:
    """C12 (the operator's Phase 7 list): RIP and RIPng on Neighbours, from the RIP reader's
    answer for r1, r2, s1 and s2 parsed from their real show output (tests/fixtures/topology/
    rip/), through Topology's own adjacency code."""

    def _protos(self, host, rip=None, error=""):
        from modules import neighbours as N
        from tests.test_topology_graph import _intents as topo_intents, _rip
        got = N.rip_protocols(topo_intents(), host, _rip() if rip is None else rip, error)
        return {p["proto"]: p for p in got}

    def test_each_end_hears_the_other_as_measured(self):
        p = self._protos("r1")
        assert [(r["peer"], r["address"], r["via"], r["state"]) for r in p["rip"]["rows"]] == [
            ("s1", "10.255.2.11", "GigabitEthernet3", "up")]
        assert [(r["peer"], r["state"]) for r in p["ripng"]["rows"]] == [("s1", "up")]
        s1 = self._protos("s1")
        assert [(r["peer"], r["via"]) for r in s1["ripng"]["rows"]] == [
            ("r1", "GigabitEthernet0/2"), ("s2", "Vlan10"), ("s2", "Vlan20"), ("s2", "Vlan30")]
        assert all(r["at_iso"] == "2026-10-11T06:40:00Z" for r in s1["rip"]["rows"])

    def test_a_device_that_runs_no_rip_draws_none(self):
        assert self._protos("r3") == {}

    def test_a_neighbour_no_longer_heard_is_not_seen_and_says_who_still_hears(self):
        from tests.test_topology_graph import _rip
        rip = _rip()
        rip["s1"] = dict(rip["s1"], rip=[])
        row = self._protos("s1", rip)["rip"]["rows"][0]
        assert (row["peer"], row["state"], row["words"]) == ("r1", "not_seen",
                                                             "not heard; r1 hears s1")

    def test_an_unread_device_is_not_measured_with_its_reason(self):
        from tests.test_topology_graph import _rip
        rip = _rip()
        rip["s1"] = {"rip": None, "ripng": None, "error": "could not ask: TimeoutError"}
        p = self._protos("s1", rip)["rip"]
        assert p["measured"] is False and "could not ask: TimeoutError" in p["why"]
        assert [r["state"] for r in p["rows"]] == ["unknown"]

    def test_c891_a_held_device_not_asked_says_the_hold_never_a_failed_read(self):
        from tests.test_topology_graph import _rip
        rip = _rip()
        rip["s1"] = {"rip": None, "ripng": None, "error": "", "read_at": "",
                     "held": "s1 is being deployed by someone@example.com"}
        p = self._protos("s1", rip)["rip"]
        assert p["measured"] is False
        assert p["why"] == ("not measured: the RIP reader did not ask s1 while it is held "
                            "(s1 is being deployed by someone@example.com)")

    def test_a_stale_answer_is_not_measured_naming_when(self):
        p = self._protos("r1", rip={}, error="RIP: last read at 2026-10-11T06:40:00Z, more "
                                             "than 750 s ago; drawn as not read")["rip"]
        assert p["measured"] is False and "drawn as not read" in p["why"]

    def test_a_source_intent_does_not_explain_is_unexpected(self):
        """s1's RIP on its management port (C673): a speaker there, at an address no intent
        holds, is heard and said, never dropped."""
        from tests.test_topology_graph import _rip
        rip = _rip()
        rip["s1"] = dict(rip["s1"], rip=list(rip["s1"]["rip"]) + [
            {"gateway": "192.0.2.77", "last_update": "00:00:05"}])
        rows = self._protos("s1", rip)["rip"]["rows"]
        odd = [r for r in rows if r["state"] == "unexpected"]
        assert [(r["peer"], r["address"], r["managed"]) for r in odd] == [
            ("", "192.0.2.77", False)]
        assert "not implied by intent" in odd[0]["words"]


def _s1_heard_at(stamp, timer=None):
    """The real answer, s1's one RIP source (r1, 10.255.2.10) last heard at *stamp*, and s1's
    own invalid timer *timer* as the reader read it (absent when None)."""
    from tests.test_topology_graph import _rip
    rip = _rip()
    (src,) = rip["s1"]["rip"]
    rip["s1"] = dict(rip["s1"], rip=[dict(src, last_update=stamp)])
    if timer is not None:
        rip["s1"]["rip_invalid_s"] = timer
    return rip


class TestRipAging:
    """C3404 (the operator, 2026-11-13): RIP's and RIPng's State says just "up", the rest on
    hover (RIPng's link-local next hop, RIP's last update); a RIP neighbour whose last update
    is past half its timeout (more than 90 s of IOS's 180) reads "up · last heard <age>" in the
    warning colour. The timeout is the device's own invalid timer where the RIP reader read it,
    else IOS's default, and the hover names which."""

    def _row(self, rip, layer="rip", host="s1"):
        (row,) = [r for r in TestRipFromTheReader()._protos(host, rip)[layer]["rows"]
                  if r["peer"] == "r1"]
        return row

    @pytest.mark.parametrize("stamp,seconds", [
        ("00:01:31", 91), ("00:00:21", 21), ("01:01:48", 3708), ("4d06h", 367200),
        ("1w1d", 691200), ("never", None), ("", None), ("12x", None)])
    def test_a_last_update_in_the_devices_notation(self, stamp, seconds):
        from modules import neighbours as N
        assert N.rip_age_seconds(stamp) == seconds

    def test_89_s_is_up_and_91_s_is_aging_against_ios_s_default(self):
        young = self._row(_s1_heard_at("00:01:29"))
        assert young["state"] == "up" and not young.get("aging"), young
        assert "its last update 00:01:29 before the read" in young["words"]
        assert "RIP's timeout 180 s, IOS's default (s1's own invalid timer was not read)" in \
            young["words"]
        old = self._row(_s1_heard_at("00:01:31"))
        assert old["state"] == "up" and old["aging"] is True and old["age_words"] == "91 s"

    def test_the_devices_own_timer_is_the_one_judged_and_named(self):
        own = self._row(_s1_heard_at("00:01:31", timer=240))
        assert not own.get("aging"), "91 s is under half of 240 s"
        assert "RIP's timeout 240 s, s1's own invalid timer" in own["words"]
        assert self._row(_s1_heard_at("00:02:01", timer=240))["age_words"] == "2 min"

    def test_ripng_says_its_link_local_hop_and_never_ages(self):
        row = self._row(_s1_heard_at("00:01:31"), layer="ripng")
        assert row["state"] == "up" and not row.get("aging")
        assert row["words"].startswith("hears r1 at FE80::") and "GigabitEthernet0/2" in \
            row["words"]

    def test_the_reader_reads_the_timer_from_rips_own_section(self):
        """Each capture holds "Invalid after 0 seconds" in the application pseudo-protocol's
        section first and RIP's 180 after it (the real captures, tests/fixtures/topology/rip/)."""
        from modules.readers import rip as R
        from tests.test_topology_graph import RIP
        for h in ("r1", "r2", "s1", "s2"):
            with open(os.path.join(RIP, f"{h}__show_ip_protocols.txt"), encoding="utf-8") as fh:
                text = fh.read()
            assert "Invalid after 0 seconds" in text
            assert R.invalid_seconds(text) == 180, h
            assert R.invalid_seconds(text.replace("Invalid after 180", "Invalid after 240")) == \
                240
        assert R.invalid_seconds("Routing Protocol is \"ospf 1\"\n") is None
        assert R.invalid_seconds('Routing Protocol is "rip"\n  Redistributing: rip\n') is None


class TestTheFleetIsReadInFixedCalls:
    def test_two_git_calls_whatever_the_size(self, tmp_path, monkeypatch):
        """The scale rule: the whole fleet's intent in one ls-tree and one
        cat-file, never a read per device."""
        import subprocess
        import yaml
        from modules import neighbours as N
        repo = str(tmp_path)
        subprocess.run(["git", "init", "-q", repo], check=True)
        os.makedirs(os.path.join(repo, "host_vars"))
        intents = _intents()
        for host, hv in intents.items():
            with open(os.path.join(repo, "host_vars", f"{host}.yml"), "w", encoding="utf-8") as fh:
                yaml.safe_dump(dict(hv, hostname=host), fh)
        subprocess.run(["git", "-C", repo, "add", "host_vars"], check=True)
        subprocess.run(["git", "-C", repo, "-c", "user.email=t@example.com", "-c", "user.name=t",
                        "commit", "-q", "-m", "intent"], check=True)
        calls, real_run = [], subprocess.run

        def counting(argv, *a, **k):
            if argv[:2] == ["git", "-C"]:
                calls.append(argv[3])
            return real_run(argv, *a, **k)
        monkeypatch.setattr(subprocess, "run", counting)
        docs, err = N.committed_intents(repo)
        assert err == "" and set(docs) == set(intents) and len(docs) == 9
        assert docs["r3"]["routing"]["ospf"] == intents["r3"]["routing"]["ospf"]
        assert calls == ["ls-tree", "cat-file"]

    @staticmethod
    def _commit(repo, docs, first=False):
        import subprocess
        if first:
            subprocess.run(["git", "init", "-q", repo], check=True)
            os.makedirs(os.path.join(repo, "host_vars"))
        for host, text in docs.items():
            with open(os.path.join(repo, "host_vars", f"{host}.yml"), "w", encoding="utf-8") as fh:
                fh.write(text)
        subprocess.run(["git", "-C", repo, "add", "host_vars"], check=True)
        subprocess.run(["git", "-C", repo, "-c", "user.email=t@example.com", "-c", "user.name=t",
                        "commit", "-q", "-m", "intent"], check=True)

    @pytest.fixture
    def parses(self, monkeypatch):
        """Every intent document `committed_intents` parses, by its hostname line."""
        from modules.nsot import hostvars
        seen, real = [], hostvars.from_yaml

        def counting(text):
            seen.append(text.splitlines()[0])
            return real(text)
        monkeypatch.setattr(hostvars, "from_yaml", counting)
        return seen

    def test_a_document_committed_unchanged_is_not_parsed_again(self, tmp_path, parses):
        """C4620: every Needs attention pass read the whole fleet's intent, parsing every
        document again though nothing was committed."""
        from modules import neighbours as N
        repo = str(tmp_path)
        self._commit(repo, {"edge1": "hostname: edge1\nrouter_id: 192.0.2.1\n",
                            "edge2": "hostname: edge2\nrouter_id: 2001:db8::2\n"}, first=True)
        first = N.committed_intents(repo)
        assert sorted(parses) == ["hostname: edge1", "hostname: edge2"]
        parses.clear()
        assert N.committed_intents(repo) == first
        assert parses == [], "an unchanged document was parsed again"
        assert first[0]["edge2"]["router_id"] == "2001:db8::2"

    def test_a_document_committed_changed_is_read_at_once_and_only_it_parsed(
            self, tmp_path, parses):
        from modules import neighbours as N
        repo = str(tmp_path)
        self._commit(repo, {"edge1": "hostname: edge1\nrouter_id: 192.0.2.1\n",
                            "edge2": "hostname: edge2\nrouter_id: 192.0.2.2\n"}, first=True)
        N.committed_intents(repo)
        parses.clear()
        self._commit(repo, {"edge2": "hostname: edge2\nrouter_id: 2001:db8::2\n"})
        docs, err = N.committed_intents(repo)
        assert err == "" and docs["edge2"]["router_id"] == "2001:db8::2"
        assert docs["edge1"]["router_id"] == "192.0.2.1"
        assert parses == ["hostname: edge2"]
        parses.clear()
        assert N.committed_intents(repo) == (docs, "")
        assert parses == [], "the newly committed document was parsed again"

    def test_a_document_a_reader_changes_is_its_own_copy(self, tmp_path, parses):
        from modules import neighbours as N
        repo = str(tmp_path)
        self._commit(repo, {"edge1": "hostname: edge1\ninterfaces:\n- name: Gi1\n"}, first=True)
        docs, _ = N.committed_intents(repo)
        docs["edge1"]["interfaces"].append({"name": "changed by a reader"})
        docs["edge1"]["hostname"] = "changed"
        again, _ = N.committed_intents(repo)
        assert again["edge1"] == {"hostname": "edge1", "interfaces": [{"name": "Gi1"}]}

    def test_a_document_that_does_not_parse_is_named_on_every_read(self, tmp_path, parses):
        from modules import neighbours as N
        repo = str(tmp_path)
        self._commit(repo, {"edge1": "hostname: edge1\n",
                            "edge2": "hostname: edge2\n  bad: [unclosed\n"}, first=True)
        for _ in range(2):
            docs, err = N.committed_intents(repo)
            assert set(docs) == {"edge1"} and "edge2" in err

    def test_no_intent_committed_is_empty_not_an_error(self, tmp_path):
        import subprocess
        from modules import neighbours as N
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        assert N.committed_intents(str(tmp_path)) == ({}, "")


# ---------------------------------------------------------------------------
# The page, through the real route.
# ---------------------------------------------------------------------------

from tests.test_profile_apply import lab  # noqa: E402,F401 (the fixture)


@pytest.fixture
def page(lab, monkeypatch, reader_stores_in_tmp):
    from modules import device_page
    from modules import neighbours as N
    from modules.integrations.prometheus import PrometheusIntegration
    from modules.nsot import listref

    intents = _intents()
    monkeypatch.setattr(N, "committed_intents", lambda repo: (intents, ""))
    rows = {h: {"hostname": h, "ip": "192.0.2.1", "platform": "cisco_iosxe"} for h in intents}
    monkeypatch.setattr(device_page, "find_device",
                        lambda name, ref=None: (listref.resolve("Lab"), dict(rows[name])))
    cap = _capture()
    asked = []

    class Resp:
        def __init__(self, body):
            self._b = body

        def json(self):
            return self._b

    def fake_get(self, path, **params):
        q = params["query"]
        asked.append(q)
        dev = re.search(r'device="([^"]+)"', q)
        name = re.match(r"(?:max_over_time|last_over_time)\((\w+)\{", q)
        metric = name.group(1) if name else q.split("{")[0]
        key = UP if metric == "up" else metric
        body = copy.deepcopy(cap[key])
        if dev:
            body["data"]["result"] = [r for r in body["data"]["result"]
                                      if r["metric"].get("device") == dev.group(1)]
        return {"ok": True, "response": Resp(body)}

    monkeypatch.setattr(PrometheusIntegration, "is_configured", lambda self: True)
    monkeypatch.setattr(PrometheusIntegration, "_get", fake_get)
    # C3166: the tab draws what the adjacencies reader stored (`neighbours.held_view`). The
    # real reader reads this lab's fleet through the same fake Prometheus, and stores its value
    # in the lab's own store, before each page is drawn.
    from modules import reader_job
    from modules.readers import adjacencies as ADJ
    monkeypatch.setattr(ADJ, "lists",
                        lambda: [("Lab", listref.resolve("Lab"), sorted(intents))])

    def no_session(*a, **k):
        raise AssertionError("the Neighbours tab opened a session to a device")
    monkeypatch.setattr("modules.connection.open_ssh", no_session)

    def read():
        reader_job.run_once(ADJ.READER, announce=lambda *a, **k: None)

    def get(url, read_first=True):
        if read_first:
            read()
        before = len(asked)
        r = lab["client"].get(url)
        get.page_asked = asked[before:]
        return r, r.get_data(as_text=True)
    get.asked = asked
    get.read = read
    return get


def test_the_protocols_columns_line_up_in_a_browser(page):
    """C706 (the operator's shot of r4): each protocol's table sized its own columns, so BGP's
    Address, Via and State sat right of OSPF's. Measured in a real browser at 1440: every
    table's five column headers start at the same x as the first table's."""
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    page.read()                  # the adjacencies reader's value the tab draws (C3166)
    from tests.test_invalidation_map import _wrote_in_a_browser
    kept = _wrote_in_a_browser()
    with browser.Served(A.app) as srv, browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
        b.go(srv.url("/v2/device/r3?tab=neighbours"))
        b.wait_for("return document.querySelectorAll('table.nb-table').length >= 3", 15)
        lefts = b.js("return Array.from(document.querySelectorAll('table.nb-table')).map("
                     "t => Array.from(t.querySelectorAll('thead th')).map("
                     "th => Math.round(th.getBoundingClientRect().left)))")
        b.go("about:blank")
    assert len(lefts) == 3 and all(len(cols) == 5 for cols in lefts), lefts
    assert all(cols == lefts[0] for cols in lefts), lefts
    assert _wrote_in_a_browser() == kept, 'drawing it in a browser wrote the store or started a job'


class TestThePage:
    def test_r3s_neighbours_drawn_linked_and_strict(self, page):
        from modules import csp
        r, html = page("/v2/device/r3/neighbours")
        assert r.status_code == 200 and r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
        assert not re.search(r"\sstyle=|\son[a-z]+=", html)
        assert re.search(r"Every adjacency intent implies for r3 that is measured is up: [1-9][0-9]* adjacenc(y|ies)\.", html)
        for proto in ("OSPF", "OSPFv3", "BGP"):
            assert f'<h3 class="nb-proto">{proto}</h3>' in html
        assert '<a href="/v2/device/r4?list=Lab">r4</a>' in html
        assert "Opening this tab opens no session to the device" in html
        # C3166: the page asked Prometheus nothing; the reader asked its four fleet queries.
        assert page.page_asked == []
        assert len(page.asked) == 4 and not any("device=" in q for q in page.asked)
        assert "by Mercury's adjacencies reader, every 60 s" in html

    def test_how_they_are_read_is_one_level_down_closed(self, page):
        """Stage 5 step 6 (the survey's Neighbours line: "Shorten the method paragraph"): when
        the adjacencies were read stays in view, as the as-of line; how each protocol is read is
        under a closed "How these are read"; and the page still asked Prometheus nothing."""
        _r, html = page("/v2/device/r3/neighbours")
        asof = re.search(r'<p class="doc-asof nb-limits">(.*?)</p>', html, re.S)
        assert asof and "by Mercury's adjacencies reader, every 60 s." in asof.group(1), asof
        assert "Expected from committed intent" not in asof.group(1)
        how = re.search(r'<details class="small nb-how"([^>]*)><summary>How these are read'
                        r'</summary>(.*?)</details>', html, re.S)
        assert how and " open" not in how.group(1), "closed by default"
        assert "Expected from committed intent" in how.group(2)
        assert "Opening this tab opens no session to the device" in how.group(2)
        assert page.page_asked == []

    def test_a_last_good_report_says_as_of_and_a_current_one_does_not(self, page, monkeypatch):
        """C690's caveat on the tab: the capture's samples are hours old, so r3's OSPF is its
        last good report, said as of its time; read 30 s after its newest sample, it is not."""
        import time as T
        _r, html = page("/v2/device/r3/neighbours")
        newest = max(float(r["value"][0]) for r in _capture()["ospfNbrState"]["data"]["result"]
                     if r["metric"].get("device") == "r3")
        # As of the last good report's time, by the one clock: its UTC instant on the hover.
        utc = T.strftime("%Y-%m-%d %H:%M:%S", T.gmtime(newest))
        assert re.search(r'As of <time class="clock" datetime="[0-9T:-]+Z" data-clock title="'
                         + re.escape(utc) + r' UTC">\d\d:\d\d( \S+)?</time>: r3\'s OSPF scrapes '
                         r'since then have failed', html), html[html.find("As of"):][:300]
        assert 'class="nb-asof-cell">as of <time' in html
        monkeypatch.setattr(T, "time", lambda: newest + 30)
        _r, html = page("/v2/device/r3/neighbours")
        assert "nb-asof" not in html

    def test_c4704_the_as_of_line_s_words_are_one_run_beside_its_mark(self, page):
        """C4704 (C1302's shot `tab-neighbours-page-1280`): `.nb-asof` lays its children out
        as a flex row with a gap, so words beside the time as bare text became three flex
        items, drawn "As of 04:12 MDT : r3's …". The line holds its mark and one run of words,
        and the run holds the whole sentence."""
        _r, html = page("/v2/device/r3/neighbours")
        lines = re.findall(r'<p class="nb-asof">(.*?)</p>', html, re.S)
        assert lines, "the capture's samples are hours old, so r3 draws a last-good line"
        for line in lines:
            rest = re.sub(r"^\s*<svg\b.*?</svg>\s*", "", line, flags=re.S)
            assert rest != line, f"the line leads with its mark: {line[:200]}"
            run = re.fullmatch(r"<span>(As of <time\b.*?</time>: r3's .*? not what it holds "
                               r"now\.)</span>", rest.strip(), re.S)
            assert run, f"the words are not one run beside the mark: {rest[:300]}"

    def test_the_tab_is_built(self, page):
        _r, html = page("/v2/device/r3?tab=neighbours")
        assert 'hx-get="/v2/device/r3/neighbours?list=Lab"' in html and 'id="neighbours"' in html

    def test_a_rip_device_draws_rip_and_ripng_from_the_reader(self, page, monkeypatch):
        """C12: s1's RIP and RIPng tables, from the RIP reader's stored answer (the real
        captures), through the real route; the tab itself opens no session (the fixture's
        `open_ssh` raises)."""
        from modules.readers import topology_graph
        from tests.test_topology_graph import _rip
        monkeypatch.setattr(topology_graph, "rip_answer", lambda clock=None: ({"Lab": _rip()}, ""))
        _r, html = page("/v2/device/s1/neighbours")
        assert '<h3 class="nb-proto">RIP</h3>' in html and '<h3 class="nb-proto">RIPng</h3>' in html
        assert "hears r1 at 10.255.2.10" in html and "hears s2 at FE80::" in html
        assert "keeps no neighbour table this page reads" not in html

    @pytest.mark.parametrize("stamp,aging", [("00:01:29", False), ("00:01:31", True)])
    def test_rip_and_ripng_say_just_up_the_rest_on_hover(self, page, monkeypatch, stamp, aging):
        """C3404 on the tab: the State cell is the badge alone, its words its hover (no muted
        text beside it), for RIP and RIPng; at 91 s RIP's badge reads "up · last heard 91 s
        before the read" in the warning colour, at 89 s "up"."""
        from modules.readers import topology_graph
        monkeypatch.setattr(topology_graph, "rip_answer",
                            lambda clock=None: ({"Lab": _s1_heard_at(stamp)}, ""))
        _r, html = page("/v2/device/s1/neighbours")
        rip = html.split('<h3 class="nb-proto">RIP</h3>')[1].split('<h3 class="nb-proto">')[0]
        ripng = html.split('<h3 class="nb-proto">RIPng</h3>')[1]
        for table in (rip, ripng):
            assert '<span class="muted">hears' not in table, "no words beside the state"
        (cell,) = re.findall(r'<span class="badge badge-(\w+)" title="([^"]*)">([^<]*)</span>',
                             rip)
        hover = f"hears r1 at 10.255.2.10, its last update {stamp} before the read; RIP&#39;s " \
                "timeout 180 s, IOS&#39;s default (s1&#39;s own invalid timer was not read)"
        assert cell == (("warn", hover, "up · last heard 91 s before the read") if aging
                        else ("ok", hover, "up")), cell
        hops = re.findall(r'<span class="badge badge-ok" title="(hears [^"]*)">up</span>', ripng)
        assert hops and all(re.search(r" at FE80::\S+ on ", h) for h in hops), hops

    def test_rip_unread_is_not_measured_never_none(self, page):
        """No stored RIP answer (the reader has not run here): s1's RIP is not measured, its
        expected neighbour unknown, never "no neighbours"."""
        _r, html = page("/v2/device/s1/neighbours")
        assert "not measured: the RIP reader has not read s1 yet" in html

    def test_prometheus_not_configured_is_said(self, page, monkeypatch):
        from modules.integrations.prometheus import PrometheusIntegration
        monkeypatch.setattr(PrometheusIntegration, "is_configured", lambda self: False)
        _r, html = page("/v2/device/r3/neighbours")
        assert "Prometheus is not configured" in html and "nb-table" not in html

    def test_prometheus_not_configured_links_the_networks_integrations(self, page,
                                                                        monkeypatch):
        """Stage 5 step 6: the line said "(Settings > Integrations)" in plain text; it links
        the network's own Integrations tab, where its Prometheus card is."""
        from modules.integrations.prometheus import PrometheusIntegration
        monkeypatch.setattr(PrometheusIntegration, "is_configured", lambda self: False)
        _r, html = page("/v2/device/r3/neighbours")
        link = re.search(r'<a href="([^"]+)" data-set-integration>([^<]+)</a>', html)
        assert link and link.group(1) == "/v2/settings/network/Lab?tab=integrations", html[-800:]
        assert link.group(2) == "Settings › Lab › Integrations"
        assert "Settings &gt; Integrations" not in html
        assert PrometheusIntegration().is_configured() is False

    def test_prometheus_unreachable_is_said_never_none(self, page, monkeypatch):
        from modules.integrations.prometheus import PrometheusIntegration
        monkeypatch.setattr(PrometheusIntegration, "_get",
                            lambda self, path, **p: {"ok": False, "error": "Could not connect"})
        _r, html = page("/v2/device/r3/neighbours")
        assert "Prometheus could not be asked for ospfNbrState: Could not connect" in html
        assert "reports none" not in html


class TestTheTabDrawsTheReadersValue:
    """C3166's slice 3 (the operator's plan, 2026-11-12: "Neighbours: from the `adjacencies`
    reader"): the tab draws the reader's stored view with its age, asks Prometheus nothing on a
    page load, says "Reading" before the reader's first value, and keeps the last good view
    with the failure said when a newer read fails."""

    def test_the_page_asks_prometheus_nothing_and_draws_the_readers_view(self, page):
        _r, html = page("/v2/device/r3/neighbours")
        assert page.page_asked == [] and len(page.asked) == 4
        assert re.search(r"Every adjacency intent implies for r3 that is measured is up: [1-9][0-9]* adjacenc(y|ies)\.", html)
        assert 'data-age="' in html[html.index("nb-limits"):]

    def test_before_the_readers_first_value_it_says_reading_and_asks_nothing(self, page):
        _r, html = page("/v2/device/r3/neighbours", read_first=False)
        assert page.asked == []
        # Premise corrected (Stage 5 step 6): said as every page says a read not done yet.
        # The device's name is never capitalised (`words.capital` leaves it as it is).
        assert "r3&#39;s neighbours have not been read yet. Mercury reads them every " in html
        assert "nb-table" not in html and "reports none" not in html

    def test_the_control_a_device_the_reader_has_not_read_says_reading(self, page):
        """r3 read, s9 not in the reader's population (just onboarded): s9 says Reading."""
        page.read()
        from modules import neighbours as N
        from modules.nsot import listref
        view = N.held_view(listref.resolve("Lab"), {"hostname": "s9"})
        assert view["held"]["state"] == "reading"
        assert "s9's neighbours have not been read yet" in view["held"]["why"]

    def test_a_failed_refresh_keeps_the_last_good_view_and_says_so(self, page, monkeypatch):
        from modules.integrations.prometheus import PrometheusIntegration
        page.read()
        monkeypatch.setattr(PrometheusIntegration, "_get",
                            lambda self, path, **p: {"ok": False, "error": "Could not connect"})
        _r, html = page("/v2/device/r3/neighbours")
        assert re.search(r"Every adjacency intent implies for r3 that is measured is up: [1-9][0-9]* adjacenc(y|ies)\.", html)
        assert "The last refresh failed (" in html and "Could not connect" in html
        assert "this is what the adjacencies reader held when it last read Prometheus" in html


class TestTheInterfacesIntentGivesANeighbourOn:
    """`link_interfaces`: what a read of "who is cabled here" (CDP, LLDP) is asked of (the
    operator, 2026-11-13: the read-only account probe asked them of Loopback0, which the
    device refuses for every account). On the nine real fleet configs."""

    def test_a_routers_are_its_data_links_never_its_loopback_or_its_vrf_interface(self):
        from modules import neighbours as N
        intents = _intents()
        for host in ("r1", "r2", "r3", "r4", "r5"):
            names = [i["name"] for i in intents[host]["interfaces"]]
            assert names[0] == "Loopback0", "the first interface intent holds is the loopback"
            got = N.link_interfaces(intents, host)
            assert got and got[0] == "GigabitEthernet2", (host, got)
            assert not [n for n in got if n.lower().startswith("loopback")], got
            vrf = [i["name"] for i in intents[host]["interfaces"] if i.get("vrf")]
            assert vrf == ["GigabitEthernet1"] and "GigabitEthernet1" not in got, (vrf, got)

    def test_each_is_an_adjacencys_local_interface_or_shares_a_network(self):
        from modules import neighbours as N
        intents = _intents()
        via = {a["via"] for a in N.expected(intents, "r3") if a["proto"] in ("ospf", "ospfv3")}
        got = N.link_interfaces(intents, "r3")
        assert via and via <= set(got), (via, got)
        for name in got:
            assert name in via or N.far_ends(intents, "r3", name), name

    def test_a_device_alone_in_intent_has_none(self):
        from modules import neighbours as N
        intents = _intents()
        assert N.link_interfaces({"r3": intents["r3"]}, "r3") == []
        assert N.link_interfaces(intents, "nobody") == []

    def test_an_ipv6_only_link_is_a_link(self):
        from modules import neighbours as N
        intents = {"a": {"interfaces": [{"name": "GigabitEthernet2",
                                         "ipv6": ["2001:db8:12::1/64"]},
                                        {"name": "Loopback0", "ipv6": ["2001:db8:ff::1/64"]}]},
                   "b": {"interfaces": [{"name": "GigabitEthernet3",
                                         "ipv6": ["2001:db8:12::2/64"]},
                                        {"name": "Loopback0", "ipv6": ["2001:db8:ff::2/64"]}]}}
        assert N.link_interfaces(intents, "a") == ["GigabitEthernet2"]
        assert N.link_interfaces(intents, "b") == ["GigabitEthernet3"]
