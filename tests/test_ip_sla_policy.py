"""P.9 (d4), the ADD path: IP SLA probes SUGGESTED from the monitoring
profile's policy, committed into the devices' own intent, then sent by the
batch Apply scoped to IP SLA lines (the operator, 2026-10-01: "split adding
from changing"; changing a running probe is the re-create, gated on staged
run 9).

The suggestion engine on the nine REAL fleet configs: a switch's path to a
router is placed ON THE ROUTER (one probe every 10 s cost s3 about 12% of
its CPU, C93), a path an existing probe measures from either end is not
added again, RIP's peers are named as not read, 60 s by default with the
cost stated. The routes on a lab holding r2 and s4 (both REAL, sharing
10.255.3.0/24): the policy committed as the person and bound to the profile
shown; the page draws each suggestion with where, what, why and its cost;
the commit is ONE intent commit of the ticked probes, refusing a moved plan,
an uncommitted host_vars/ and nothing ticked, and putting files back when
the commit fails; the scoped Apply then sends ONLY the IP SLA lines, and its
confirm carries the scope.
"""

import html as html_mod
import json
import os
import re

import pytest

from tests import coverage_held, deploy_core

# Coverage draws the coverage reader's held grid, read into the test's own store (C3166).
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

ROOT =os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLEET = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")
PLAT = {h: ("cisco_ios" if h.startswith("s") else "cisco_iosxe")
        for h in ("r1", "r2", "r3", "r4", "r5", "s1", "s2", "s3", "s4")}


def _cfg(host):
    with open(os.path.join(FLEET, f"{host}.cfg"), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def fleet():
    from modules.nsot.parsers import get_parser
    intents = {h: get_parser(p).parse(_cfg(h)) for h, p in PLAT.items()}
    devices = {h: {"hostname": h, "platform": p} for h, p in PLAT.items()}
    return intents, devices


def _r6():
    """r6's committed intent as read on the NMAS host, 2026-10-12 (through
    `scripts/nmas-config-read`, masked): its interfaces and static routes, the parts the
    policy reads. No routing protocol; a default only in its management VRF, whose two
    addresses are documentation ones here (the policy never reads that VRF)."""
    return {"interfaces": [
        {"name": "Loopback0", "ipv4": "10.255.1.16 255.255.255.255", "vrf": ""},
        {"name": "GigabitEthernet1", "ipv4": "192.0.2.15 255.255.255.0", "vrf": "clab-mgmt"},
        {"name": "GigabitEthernet2", "ipv4": "10.255.0.32 255.255.255.0", "vrf": ""}],
        "routing": {"bgp": None, "ospf": [], "ospfv3": [], "rip": None, "ripng": []},
        "ip_sla": [],
        "static_routes": [
            {"family": "ipv4", "spec": "vrf clab-mgmt 0.0.0.0 0.0.0.0 192.0.2.2"},
            {"family": "ipv6", "spec": "vrf clab-mgmt ::/0 2001:DB8::1"},
            {"family": "ipv4", "spec": "10.255.0.0 255.255.0.0 10.255.0.1"}]}


def _with_r6(fleet):
    intents, devices = fleet
    return (dict(intents, r6=_r6()),
            dict(devices, r6={"hostname": "r6", "platform": "cisco_iosxe"}))


def _suggest(fleet, chosen, policy="peers", **section):
    from modules.nsot import ip_sla_policy as P
    intents, devices = fleet
    return P.suggest(intents, devices, {"policy": policy, **section}, list(chosen))


class TestTheSuggestions:
    def test_a_switch_path_to_a_router_is_placed_on_the_router(self, fleet):
        out = _suggest(fleet, ["s4"])
        assert [(s["on"], s["target"], s["target_device"]) for s in out["suggestions"]] == [
            ("r2", "10.255.1.24", "s4")]
        s = out["suggestions"][0]
        # r2 already runs ip sla 1, so the next free id; at the device's default 60 s no
        # frequency line is written, as the device prints none (C713).
        assert s["op"] == {"id": "2", "settings": [
            " icmp-echo 10.255.1.24 source-interface Loopback0"]}
        assert s["schedule"] == "2 life forever start-time now"
        assert "sparing the switch" in s["why"] and "s4 is a switch" in s["why"]

    def test_a_path_already_measured_on_its_segment_is_not_added_again(self, fleet):
        out = _suggest(fleet, ["s3"])
        assert out["suggestions"] == []
        (k,) = out["skipped"]
        # s3 and r1 probe each other (r1's ip sla 2, s3's ip sla 1): the pair is measured
        # twice, and the reason names the first probe, from the end that runs it.
        assert k["device"] == "s3" and "already measured from r1 (r1's ip sla 2, to s3)" in \
            k["why"], k["why"]
        assert "one probe covers it" in k["why"]

    def test_a_segment_measured_from_the_router_is_said_from_the_router(self, fleet):
        """C717: the walk's s4 read "already measured from s4 by r2's ip sla 2", backwards:
        r2 probes s4. With r2's probe to s4 committed, s4's own suggestion names r2."""
        import copy
        intents, devices = fleet
        intents = copy.deepcopy(intents)
        intents["r2"]["ip_sla"].append({"id": "2", "settings": [
            " icmp-echo 10.255.1.24 source-interface Loopback0"]})
        from modules.nsot import ip_sla_policy as P
        out = P.suggest(intents, devices, {"policy": "peers"}, ["s4"])
        assert out["suggestions"] == []
        (k,) = out["skipped"]
        assert k["why"].startswith("10.255.3.0/24 is already measured from r2 (r2's ip sla 2, "
                                   "to s4)"), k["why"]

    def test_the_same_pair_is_measured_once_from_either_end(self, fleet):
        # r5 shares two sessions with r3 (IPv4 and IPv6): one probe, and the
        # second is named as the same pair.
        out = _suggest(fleet, ["r5"])
        assert [(s["on"], s["target_device"]) for s in out["suggestions"]] == [("r5", "r3")]
        assert any("its path to r3 is already measured by the suggested ip sla 1 on r5"
                   in k["why"] for k in out["skipped"])

    def test_rip_peers_are_routing_peers(self, fleet):
        """C711: s1 and s2 run only RIP towards r1 and r2; their peers are read from intent,
        and each path is placed on the router."""
        out = _suggest(fleet, ["s1", "s2"])
        assert [(s["on"], s["target_device"]) for s in out["suggestions"]] == [
            ("r1", "s1"), ("r2", "s2")]
        assert out["skipped"] == []

    def test_a_management_port_by_dhcp_is_no_rip_link(self, fleet):
        from modules.nsot import ip_sla_policy as P
        intents, _devices = fleet
        assert [(p["peer"], p["network"]) for p in P.rip_peers(intents, "s1")] == [
            ("r1", "10.255.2.10/31")]

    def test_the_gateway_policy_names_a_learned_default_as_no_target(self, fleet):
        out = _suggest(fleet, ["s4"], policy="gateway")
        assert out["suggestions"] == []
        assert "no static default route" in out["skipped"][0]["why"]

    def test_upstream_has_an_answer_for_each_of_s1_s4_and_r6(self, fleet):
        """C711: the gateway policy named nothing for s1, s4 and r6. Upstream: s1 by its RIP
        peer, s4 by its OSPF peer, r6 (no protocol, no global default) by its static route's
        next hop, probed at the hop's own address (C719: s3's Vlan99, 10.255.0.1, never s3's
        loopback), s3 named as its owner; r6's management VRF's default is never one."""
        intents, devices = _with_r6(fleet)
        from modules.nsot import ip_sla_policy as P
        out = P.suggest(intents, devices, {"policy": "upstream"}, ["s1", "s4", "r6"])
        assert out["skipped"] == []
        assert [(s["on"], s["target"], s["target_device"]) for s in out["suggestions"]] == [
            ("r1", "10.255.1.21", "s1"), ("r2", "10.255.1.24", "s4"),
            ("r6", "10.255.0.1", "s3")]
        assert P.router_address(intents["s3"]) != "10.255.0.1"     # the loopback it was

    def test_upstream_takes_a_static_default_first(self, fleet):
        intents, devices = _with_r6(fleet)
        intents["r6"]["static_routes"].append(
            {"family": "ipv4", "spec": "0.0.0.0 0.0.0.0 10.255.0.2"})
        from modules.nsot import ip_sla_policy as P
        assert P.targets(intents, "r6", "upstream") == ([("", "10.255.0.2", "gateway")], "")

    def test_upstream_with_nothing_to_depend_on_says_so(self, fleet):
        intents, devices = _with_r6(fleet)
        intents["r6"]["static_routes"] = [r for r in intents["r6"]["static_routes"]
                                          if r["spec"].startswith("vrf ")]
        from modules.nsot import ip_sla_policy as P
        found, why = P.targets(intents, "r6", "upstream")
        assert found == [] and "names nothing it depends on" in why

    def test_none_suggests_nothing(self, fleet):
        out = _suggest(fleet, ["s4"], policy="none")
        assert out["suggestions"] == [] and "probe nothing" in out["skipped"][0]["why"]

    def test_the_frequency_comes_from_the_policy_and_its_platform(self, fleet):
        out = _suggest(fleet, ["s4"], frequency=120, frequency_by_platform={"cisco_iosxe": 300})
        assert out["suggestions"][0]["frequency"] == 300
        assert out["suggestions"][0]["op"]["settings"][1] == "  frequency 300"

    def test_vios_writes_frequency_at_one_level(self):
        from modules.nsot import ip_sla_policy as P
        assert P.operation("cisco_ios", 3, "192.0.2.1", "Loopback0", 10)["settings"] == [
            " icmp-echo 192.0.2.1 source-interface Loopback0", " frequency 10"]

    def test_a_frequency_at_the_device_default_is_not_written_on_either_platform(self):
        """C713: the device prints no frequency at its default, so intent writes none."""
        from modules.nsot import ip_sla_policy as P
        for platform in ("cisco_ios", "cisco_iosxe"):
            assert P.operation(platform, 1, "192.0.2.1", "Loopback0", 60)["settings"] == [
                " icmp-echo 192.0.2.1 source-interface Loopback0"], platform

    def test_the_cost_is_the_measurement_scaled_and_unmeasured_says_so(self):
        from modules.nsot import ip_sla_policy as P
        assert P.cost_words("cisco_ios", 60).startswith("about 2.0% of its CPU for 1 probe(s) every 60 s")
        assert P.cost_words("cisco_ios", 10, 2).startswith("about 24.0%")
        assert P.cost_words("cisco_iosxe", 60).startswith("not measured on IOS-XE")

    def test_the_suggestions_are_deterministic(self, fleet):
        assert _suggest(fleet, ["s4", "r5"]) == _suggest(fleet, ["s4", "r5"])


class TestTheScope:
    def test_only_ip_sla_lines_are_sent_and_the_rest_is_held_back(self):
        from modules.nsot import ip_sla_policy as P
        captured = _cfg("r2")
        intended = captured.replace(
            "ip sla schedule 1 life forever start-time now",
            "ip sla schedule 1 life forever start-time now\nip sla 2\n"
            " icmp-echo 10.255.1.24 source-interface Loopback0\n  frequency 60\n"
            "ip sla schedule 2 life forever start-time now\nntp server 192.0.2.9")
        sc = P.scoped(intended, captured)
        sent = [" > ".join([c.strip() for c in r["chain"]] + [r["line"].strip()])
                for r in sc["to_send"]]
        assert sent == ["ip sla 2", "ip sla 2 > icmp-echo 10.255.1.24 source-interface Loopback0",
                        "ip sla 2 > icmp-echo 10.255.1.24 source-interface Loopback0 > frequency 60",
                        "ip sla schedule 2 life forever start-time now"]
        assert [r["line"] for r in sc["held_back"]] == ["ntp server 192.0.2.9"]
        assert "ntp server 192.0.2.9" not in sc["config"]
        assert any(r["line"].startswith("ip sla 1") for r in sc["in_place"])


# ---------------------------------------------------------------------------
# The lab: r2 and s4, REAL configs sharing 10.255.3.0/24.
# ---------------------------------------------------------------------------

@pytest.fixture
def lab(monkeypatch, tmp_path):
    from modules.nsot import approval, hostvars
    from modules.nsot import profile as _p
    from modules.nsot.parsers import get_parser
    from modules.nsot.repo import GoldenItem, save_golden, save_host_vars
    from tests.test_capture import build_capture_lab

    monkeypatch.setattr(approval, "is_approved", lambda repo, t: True)
    lab = build_capture_lab(monkeypatch, tmp_path)
    s4 = _cfg("s4")
    save_golden("Lab", [GoldenItem("s4", s4, "203.0.113.24", platform="cisco_ios")],
                source="onboarding", actor="t", allow_new=True, baseline=False)
    hostvars.write_committed(lab["repo"], get_parser("cisco_ios").parse(s4))
    assert save_host_vars("Lab", ["s4"], actor="t", source="extraction")["ok"]
    devices = [{"hostname": "r2", "ip": "203.0.113.12", "device_type": "cisco_xe",
                "platform": "cisco_iosxe"},
               {"hostname": "s4", "ip": "203.0.113.24", "device_type": "cisco_ios",
                "platform": "cisco_ios"}]
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [dict(d) for d in devices])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    assert _p.commit_profile("Lab", {"version": _p.VERSION, "sections": {}}, "t", "empty")["ok"]
    lab["running"]["s4"] = s4
    return lab


def _head(lab):
    from modules.nsot.repo import git
    return git(lab["repo"], "rev-parse", "HEAD")[1]


def _policy(lab, policy="peers", frequency=60):
    from modules.nsot import ip_sla_policy as P, listref
    view = P.policy_view(listref.resolve("Lab"))
    return lab["client"].post("/v2/monitoring/ip-sla/policy", json={
        "list": "Lab", "policy": policy, "frequency": frequency, "profile_hash": view["hash"]})


def _page(lab, devices=("s4",)):
    q = "&".join(f"device={d}" for d in devices)
    r = lab["client"].get(f"/v2/monitoring/ip-sla?list=Lab&{q}")
    return r, r.get_data(as_text=True)


def _commit_body(page_html):
    m = re.search(r"data-url=\"/v2/monitoring/ip-sla/commit\?list=Lab\" data-body='([^']*)'",
                  page_html)
    assert m, "the commit carries its body"
    return json.loads(html_mod.unescape(m.group(1)))


def _keys(page_html):
    """The new-probe suggestions' ticks: the page's suggestions section only, since C1491 drew
    a second form beside it (the frequency changes, `_retune_keys`)."""
    section = page_html.split('id="ipsla-suggestions"', 1)[-1]
    return re.findall(r'<input type="checkbox" name="pick" value="([^"]+)"', section)


def _retune_keys(page_html):
    if 'id="ipsla-retunes"' not in page_html:
        return []
    section = page_html.split('id="ipsla-retunes"', 1)[1].split('id="ipsla-suggestions"', 1)[0]
    return re.findall(r'<input type="checkbox" name="pick" value="([^"]+)"', section)


class TestThePolicy:
    def test_with_no_policy_the_page_says_choose_one_and_suggests_nothing(self, lab):
        before = _head(lab)
        r, page = _page(lab)
        assert r.status_code == 200
        # No policy is chosen for the person: the page commits none.
        assert _head(lab) == before, "drawing the page committed"
        assert "The profile has no IP SLA policy yet" in page
        assert "Choose a policy above" in page and not _keys(page)
        assert "Content-Security-Policy" in r.headers

    def test_setting_it_commits_the_profile_as_the_person(self, lab):
        from modules.nsot.repo import git
        r = _policy(lab)
        assert r.status_code == 200 and r.get_json()["outcome"] == "committed", r.get_json()
        msg = git(lab["repo"], "log", "-1", "--format=%B")[1]
        assert msg.startswith("profile: IP SLA policy: peers, every 60 s")
        assert "Source: profile" in msg and "Actor: " in msg
        _r, page = _page(lab)
        assert ("probe each device's routing peers, one probe per shared network, every 60 s"
                in html_mod.unescape(page))

    def test_a_profile_that_moved_is_refused_with_nothing_committed(self, lab):
        before = _head(lab)
        r = lab["client"].post("/v2/monitoring/ip-sla/policy", json={
            "list": "Lab", "policy": "peers", "frequency": 60, "profile_hash": "stale"})
        assert r.status_code == 409 and "changed since it was shown" in r.get_json()["error"]
        assert _head(lab) == before

    @pytest.mark.parametrize("freq", [5, 4000, "often"])
    def test_a_frequency_outside_ten_to_3600_is_refused(self, lab, freq):
        before = _head(lab)
        r = _policy(lab, frequency=freq)
        assert r.status_code == 400 and "nothing was committed" in r.get_json()["error"]
        assert _head(lab) == before

    def test_an_unknown_policy_is_refused(self, lab):
        from modules.nsot import ip_sla_policy as P, listref
        before = P.policy_view(listref.resolve("Lab"))
        r = _policy(lab, policy="everything")
        assert r.status_code == 409 and "one of" in r.get_json()["error"]
        assert P.policy_view(listref.resolve("Lab")) == before, "C2363: the refusal committed"


class TestTheSuggestionsPage:
    def test_each_suggestion_says_where_what_why_and_its_cost(self, lab):
        assert _policy(lab).status_code == 200
        r, page = _page(lab)
        assert r.status_code == 200
        assert _keys(page) == ["r2:2"]
        text = html_mod.unescape(page)
        assert "<strong>ip sla 2</strong> on r2 probes <code>10.255.1.24</code> every 60 s" in text
        assert "measures r2 ↔ s4" in text
        assert "the same path is measured from r2, sparing the switch's CPU" in text
        assert "On r2: expected cost not measured on IOS-XE" in text
        assert "ip sla schedule 2 life forever start-time now" in text
        assert "Nothing is sent from here" in text
        assert _commit_body(page) == {"list": "Lab", "devices": ["s4"],
                                      "fingerprint": _commit_body(page)["fingerprint"]}

    def test_a_device_with_nothing_to_suggest_says_why(self, lab):
        assert _policy(lab, policy="gateway").status_code == 200
        _r, page = _page(lab)
        assert not _keys(page)
        assert "No probe to suggest for these devices" in page
        assert "no static default route" in html_mod.unescape(page)


class TestTheCommit:
    def _commit(self, lab, page, picked=None, **over):
        body = {**_commit_body(page), "picked": _keys(page) if picked is None else picked, **over}
        return lab["client"].post("/v2/monitoring/ip-sla/commit?list=Lab", json=body)

    def test_one_intent_commit_of_the_ticked_probes_then_the_scoped_apply(self, lab):
        from modules.nsot import hostvars
        from modules.nsot.repo import git
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        r = self._commit(lab, page)
        out = r.get_json()
        assert r.status_code == 200 and out["ok"], out
        assert out["devices"] == ["r2"]
        assert "scope=ip_sla" in out["url"] and "device=r2" in out["url"]
        files = git(lab["repo"], "show", "--name-only", "--format=", "HEAD")[1].split()
        assert files == ["host_vars/r2.yml"]
        msg = git(lab["repo"], "log", "-1", "--format=%B")[1]
        assert "Source: ip-sla" in msg and "r2 -> s4 (10.255.1.24, every 60 s)" in msg
        hv = hostvars.read_committed(lab["repo"], "r2")
        assert [o["id"] for o in hv["ip_sla"]] == ["1", "2"]
        assert hv["ip_sla_schedules"][-1] == "2 life forever start-time now"

    def test_the_scoped_apply_sends_only_the_new_probe(self, lab):
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        url = self._commit(lab, page).get_json()["url"]
        from tests import starting_slot  # noqa: PLC0415 (the file collects on its parent)
        r = lab["client"].get(url)
        apply_page = r.get_data(as_text=True)
        assert r.status_code == 200, apply_page[:300]
        # C3166: the page draws at once; its preview region plans once it has drawn.
        apply_page = starting_slot.drawn(lab["client"], apply_page, starting_slot.APPLY)
        assert "<h1>Send the IP SLA probes " in apply_page
        drawn = re.search(r'<pre class="apply-program"[^>]*>(.*?)</pre>', apply_page, re.S).group(1)
        lines = html_mod.unescape(re.sub(r"<[^>]+>", "", drawn)).splitlines()
        assert lines[0] == "ip sla 2" and "ip sla schedule 2 life forever start-time now" in lines
        assert all(l.startswith(("ip sla", " ", "exit")) for l in lines), lines
        from tests.v2_confirm import confirm_body
        body = confirm_body(apply_page)
        assert body["scope"] == "ip_sla" and body["order"] == ["r2"]
        assert '<input type="hidden" name="scope" value="ip_sla">' in apply_page

    def test_a_plan_that_moved_is_refused_with_nothing_committed(self, lab):
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        before = _head(lab)
        r = self._commit(lab, page, fingerprint="moved")
        assert r.status_code == 409 and "changed since they were shown" in r.get_json()["error"]
        assert _head(lab) == before

    def test_nothing_ticked_commits_nothing(self, lab):
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        before = _head(lab)
        r = self._commit(lab, page, picked=[])
        assert r.status_code == 409 and "no suggested probe was ticked" in r.get_json()["error"]
        assert _head(lab) == before

    def test_an_uncommitted_host_vars_change_is_refused_by_name(self, lab):
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        path = os.path.join(lab["repo"], "host_vars", "s4.yml")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("# a hand edit nobody committed\n")
        before = _head(lab)
        r = self._commit(lab, page)
        assert r.status_code == 409 and "host_vars/s4.yml" in r.get_json()["error"]
        assert _head(lab) == before

    def test_a_failed_commit_puts_every_file_back(self, lab, monkeypatch):
        from modules.nsot import hostvars
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        committed, _state = hostvars.committed_at_head(lab["repo"], "r2")
        monkeypatch.setattr("modules.nsot.repo.save_host_vars",
                            lambda *a, **k: {"ok": False, "error": "disk full"})
        r = self._commit(lab, page)
        err = r.get_json()["error"]
        assert r.status_code == 409 and "disk full" in err and "put back" in err
        with open(os.path.join(lab["repo"], "host_vars", "r2.yml"), encoding="utf-8") as fh:
            assert fh.read() == committed


class TestTheFrequencyPath:
    """C1491 (the operator, 2026-10-21): the policy said 60 s (the operator's decision of
    2026-10-01, shown on the page as in force) while probes that predate it ran every 10 s: s3's
    on the real fleet, the switch that stalls, where the probe is its largest process. A probe in
    intent off its device's resolved frequency is proposed back to it, committed the same way,
    and sent by the same scoped Apply."""

    def test_the_fleet_s_probes_off_the_policy_are_proposed_and_one_at_its_default_is_not(self, fleet):
        from modules.nsot import ip_sla_policy as P
        intents, devices = fleet
        got = {r["key"]: r for r in P.retunes(intents, devices, {"policy": "upstream",
                                                                   "frequency": 60})}
        assert "retune/s3/1" in got and "retune/r2/1" in got
        s3 = got["retune/s3/1"]
        assert (s3["frm"], s3["to"], s3["target"]) == (10, 60, "10.255.1.11")
        # 60 s is the device's own default, which it does not print (C713): no frequency line.
        assert s3["op"]["settings"] == [" icmp-echo 10.255.1.11 source-interface Loopback0"]
        assert not any(k.startswith("retune/s2/") for k in got), \
            "s2's probe runs at the device default, which the policy resolves to"

    def test_the_platform_s_frequency_wins_and_the_line_keeps_its_own_indentation(self, fleet):
        from modules.nsot import ip_sla_policy as P
        intents, devices = fleet
        got = {r["key"]: r for r in P.retunes(intents, devices, {
            "policy": "upstream", "frequency": 60,
            "frequency_by_platform": {"cisco_ios": 120, "cisco_iosxe": 300}})}
        assert got["retune/s3/1"]["op"]["settings"] == [
            " icmp-echo 10.255.1.11 source-interface Loopback0", " frequency 120"]
        assert got["retune/r2/1"]["op"]["settings"] == [
            " icmp-echo 10.255.1.13 source-interface Loopback0", "  frequency 300"]
        assert got["retune/s3/1"]["cost_before"].startswith(
            "about 12.0% of its CPU for 1 probe(s) every 10 s")
        assert got["retune/s3/1"]["cost_after"].startswith(
            "about 1.0% of its CPU for 1 probe(s) every 120 s")

    def test_the_page_draws_each_with_its_cost_now_and_after(self, lab):
        assert _policy(lab).status_code == 200
        r, page = _page(lab)
        assert r.status_code == 200
        assert _retune_keys(page) == ["retune/r2/1"]
        text = html_mod.unescape(page)
        assert ("<strong>ip sla 1</strong> on r2 probes <code>10.255.1.13</code> every "
                "<strong>10 s</strong>: to every <strong>60 s</strong>, the policy's.") in text
        assert "Cost now:" in text and "After:" in text
        assert "refused until the delete is measured" in text

    def test_one_intent_commit_of_the_ticked_frequency(self, lab):
        from modules.nsot import hostvars
        from modules.nsot.repo import git
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        body = {**_commit_body(page), "picked": ["retune/r2/1"]}
        r = lab["client"].post("/v2/monitoring/ip-sla/commit?list=Lab", json=body)
        out = r.get_json()
        assert r.status_code == 200 and out["ok"], out
        assert out["devices"] == ["r2"] and out["retuned"] == [
            {"on": "r2", "id": "1", "frm": 10, "to": 60}]
        assert git(lab["repo"], "show", "--name-only", "--format=", "HEAD")[1].split() == [
            "host_vars/r2.yml"]
        msg = git(lab["repo"], "log", "-1", "--format=%B")[1]
        assert "r2 ip sla 1 -> 10.255.1.13 every 10 s to every 60 s (the policy's)" in msg
        op = next(o for o in hostvars.read_committed(lab["repo"], "r2")["ip_sla"] if o["id"] == "1")
        assert op["settings"] == [" icmp-echo 10.255.1.13 source-interface Loopback0"]
        _r, again = _page(lab)
        assert _retune_keys(again) == [], "the probe now runs at the policy's frequency"

    def test_the_scoped_apply_refuses_the_re_create_until_its_delete_is_measured(self, lab,
                                                                                 monkeypatch):
        """The running operation cannot be edited in place (C290): the program deletes and
        re-creates it, and the delete is a removal shape measured per platform. Unmeasured here,
        as it was on the lab until s1's and r2's probes (2026-10-21), the Apply refuses it by
        name and sends nothing. The state is planted, never assumed of the committed record."""
        monkeypatch.setattr("modules.nsot.removal.measured", lambda: {
            "state": "ok", "unmeasured": {}, "by_dialect": {"cisco_ios": {}, "cisco_iosxe": {}}})
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        url = lab["client"].post("/v2/monitoring/ip-sla/commit?list=Lab", json={
            **_commit_body(page), "picked": ["retune/r2/1"]}).get_json()["url"]
        from tests import starting_slot  # noqa: PLC0415 (the file collects on its parent)
        r = lab["client"].get(url)
        assert r.status_code == 200
        # C3166: the page draws at once; its preview region plans once it has drawn.
        text = html_mod.unescape(starting_slot.drawn(lab["client"], r.get_data(as_text=True),
                                                     starting_slot.APPLY))
        # C3506: the shape in words, no key and no host command.
        assert "a global `ip sla` line" in text and "nmas-removal-probe" not in text, text[:3000]


class TestACommittedProbeNotOnItsDeviceStaysListed:
    """C1499 (the operator, 2026-10-21, step 6): the batch committed six probes to 60 s, sent
    four, and failed on s3 before anything was sent; s3's intent then matched the policy, so
    the page no longer listed it and offered no retry. A probe committed in intent that the
    device's golden does not run as committed stays listed, with Retry <device>."""

    def test_what_each_device_runs_is_read_from_its_golden(self):
        from modules.nsot import ip_sla_policy as P
        assert P.running_operations(_cfg("s3")) == {
            "1": {"target": "10.255.1.11", "frequency": 10}}
        # IOS-XE prints the frequency under icmp-echo; the device default is never printed.
        assert P.running_operations(_cfg("r2"))["1"] == {"target": "10.255.1.13", "frequency": 10}
        assert P.running_operations("ip sla 4\n icmp-echo 192.0.2.4\n") == {
            "4": {"target": "192.0.2.4", "frequency": P.DEVICE_DEFAULT_FREQUENCY}}

    def test_a_retuned_probe_the_device_still_runs_at_its_old_frequency_is_unsent(self, fleet):
        from modules.nsot import ip_sla_policy as P
        intents, devices = fleet
        tuned = {r["on"]: r for r in P.retunes(intents, devices, {"policy": "upstream",
                                                                   "frequency": 60})}
        committed = {"s3": dict(intents["s3"], ip_sla=[tuned["s3"]["op"]])}
        assert P.unsent(committed, {"s3": _cfg("s3")}) == [
            {"on": "s3", "id": "1", "target": "10.255.1.11", "want": 60,
             "has": {"target": "10.255.1.11", "frequency": 10}, "elsewhere": False}]
        # The device running what intent commits: nothing listed.
        assert P.unsent({"s3": intents["s3"]}, {"s3": _cfg("s3")}) == []
        # No golden: not judged. A golden without the operation: listed as absent.
        assert P.unsent(committed, {}) == []
        assert P.unsent(committed, {"s3": "hostname s3\n"})[0]["has"] is None

    @pytest.mark.parametrize("intent_target, printed, listed", [
        ("192.0.2.9", "192.0.2.9", False), ("192.0.2.9", "192.0.2.10", True),
        ("2001:db8::9", "2001:DB8::9", False), ("2001:db8::9", "2001:DB8::10", True)])
    def test_a_target_compares_as_an_address(self, intent_target, printed, listed):
        from modules.nsot import ip_sla_policy as P
        intent = {"x": {"ip_sla": [{"id": "5", "settings": [
            f" icmp-echo {intent_target} source-interface Loopback0"]}]}}
        golden = f"ip sla 5\n icmp-echo {printed} source-interface Loopback0\n"
        got = P.unsent(intent, {"x": golden})
        assert bool(got) is listed, got
        if listed:
            assert got[0]["elsewhere"] is True

    def test_the_page_lists_it_with_retry_after_its_commit(self, lab):
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        assert 'id="ipsla-unsent"' not in page, "r2 runs what its intent commits"
        assert lab["client"].post("/v2/monitoring/ip-sla/commit?list=Lab", json={
            **_commit_body(page), "picked": ["retune/r2/1"]}).get_json()["ok"]
        _r, again = _page(lab)
        assert _retune_keys(again) == [], "intent now matches the policy"
        assert 'id="ipsla-unsent"' in again, "and the device still runs the old frequency"
        text = html_mod.unescape(again.split('id="ipsla-unsent"', 1)[1].split("</section>")[0])
        assert ("<strong>r2</strong>: ip sla 1 probes <code>10.255.1.13</code> every 60 s in "
                "intent; the device's runs every 10 s.") in text, text
        href = re.search(r'id="ipsla-retry-r2"[^>]* href="([^"]+)">Retry r2</a>', text)
        assert href, text
        from urllib.parse import parse_qs, urlsplit
        url = urlsplit(href.group(1))
        assert url.path == "/v2/monitoring/apply" and parse_qs(url.query) == {
            "list": ["Lab"], "scope": ["ip_sla"], "device": ["r2"]}

    def test_its_last_failed_send_is_named(self, lab, monkeypatch):
        from modules.nsot import receipts
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        assert lab["client"].post("/v2/monitoring/ip-sla/commit?list=Lab", json={
            **_commit_body(page), "picked": ["retune/r2/1"]}).get_json()["ok"]
        monkeypatch.setattr(receipts, "read", lambda name, device="", limit=50: {
            "state": "ok", "rows": [
                {"device": "r2", "scope": "ip_sla", "outcome": "failed",
                 "at": "2026-10-21T06:35:30Z",
                 "reason": "Pre-snapshot failed for 1 device(s) — aborting before deploy:\n"
                           "r2 (192.0.2.12): _Silent (no message)"},
                {"device": "r2", "scope": "ip_sla", "outcome": "deployed",
                 "at": "2026-10-20T01:00:00Z"}]})
        _r, again = _page(lab)
        text = html_mod.unescape(again)
        # C3290: when, by the one clock (the viewer's zone, its UTC on the hover).
        assert re.search(r'Its last send failed at <time class="clock" '
                         r'datetime="2026-10-21T06:35:30Z" data-clock="date-seconds" title="2026-10-21 06:35:30 UTC">[^<]+</time>'
                         + re.escape(": Pre-snapshot failed for 1 device(s) — aborting before "
                                     "deploy: r2 (192.0.2.12): _Silent (no message)."), text), \
            text[text.find("ipsla-unsent"):][:1500]


class TestTheScopeIsCarried:
    def test_an_unknown_scope_is_refused_never_read_as_the_profile(self, lab, monkeypatch):
        # C2363: refused, and no batch started.
        monkeypatch.setattr("modules.deploy_job.start",
                            lambda *a, **k: pytest.fail("an unknown scope started a batch"))
        r = lab["client"].get("/v2/monitoring/apply?list=Lab&device=r2&scope=<b>x</b>")
        assert r.status_code == 400
        assert "unknown scope" in r.get_data(as_text=True) and "<b>" not in r.get_data(as_text=True)
        from tests.v2_confirm import post_confirm
        r = post_confirm(lab["client"], "/v2/monitoring/apply/confirm", {
            "list": "Lab", "scope": "everything", "order": ["r2"],
            "confirmations": {"r2": "x"}, "command_hashes": {"r2": "y"}})
        assert r.status_code == 400 and "unknown scope" in r.get_data(as_text=True)
        assert "<b>" not in r.get_data(as_text=True)

    def test_the_confirm_hands_its_scope_to_the_job(self, lab, monkeypatch):
        from tests.v2_confirm import post_confirm
        seen = {}
        monkeypatch.setattr("modules.deploy_job.start",
                            lambda *a, **k: seen.update(k) or "job1")
        r = post_confirm(lab["client"], "/v2/monitoring/apply/confirm", {
            "list": "Lab", "scope": "ip_sla", "order": ["r2"],
            "confirmations": {"r2": "x"}, "command_hashes": {"r2": "y"}})
        assert r.status_code == 202 and seen["scope"] == "ip_sla"


#: C713, s2's real pair (the NMAS host, 2026-10-12): the program Mercury sent, from the
#: deploy's receipt (batch-2a531f), and the block s2's running configuration printed after
#: it, from the golden committed at 1485dfa (read through `scripts/nmas-config-read`,
#: masked; nothing in these lines is masked).
S2_SENT = ["ip sla 1", " icmp-echo 10.255.1.21 source-interface Loopback0", " frequency 60",
           "exit", "ip sla schedule 1 life forever start-time now"]
S2_PRINTED = ["ip sla 1", " icmp-echo 10.255.1.21 source-interface Loopback0",
              "ip sla schedule 1 life forever start-time now"]


def _as_printed(program):
    """The device's text after *program*, modelled on s2's measured pair: every line sent,
    less those s2 was sent and did not print. Taken from the capture, never from the code
    under test, so a fix that guessed the device wrongly still fails here."""
    dropped = ({l.strip() for l in S2_SENT} - {l.strip() for l in S2_PRINTED}) - {"exit"}
    return "\n".join(l for l in program if l.strip() != "exit" and l.strip() not in dropped)


class TestTheDeviceAProbeMeasures:
    """C2816: the device a committed operation probes, by committed intent, on the real fleet:
    r1's operation 1 probes r4's loopback and operation 2 s3's; an IPv6 target is found too
    (r1's operation 1 edited to r4's IPv6 loopback); an operation intent does not hold, or one
    whose target no device holds, probes no device."""

    @pytest.mark.parametrize("prober,op,want", [("r1", "1", "r4"), ("r1", "2", "s3"),
                                                 ("r4", "1", "r1"), ("r1", "7", "")])
    def test_its_target_s_owner_in_the_fleet(self, fleet, prober, op, want):
        from modules.nsot import ip_sla_policy as P
        assert P.probe_target(fleet[0], prober, op) == want

    def test_an_ipv6_target_and_an_address_no_device_holds(self, fleet):
        from modules.nsot import ip_sla_policy as P
        intents = fleet[0]

        def aimed(to):
            ops = [dict(o, settings=[re.sub(r"(icmp-echo )\S+", rf"\g<1>{to}", s)
                                     for s in o["settings"]]) for o in intents["r1"]["ip_sla"]]
            return dict(intents, r1=dict(intents["r1"], ip_sla=ops))
        assert P.probe_target(aimed("2001:DB8:1::14"), "r1", "1") == "r4"
        assert P.probe_target(aimed("192.0.2.200"), "r1", "1") == ""


class TestTheProbeIsWhatTheDevicePrints:
    """C713: the probe Coverage's "Suggest IP SLA probes" leads to is committed, sent and
    captured as one text, and a scoped deploy whose device does not then equal its rendered
    intent fails verify."""

    def test_s2_as_sent_and_as_printed_are_equal_the_default_unprinted(self):
        """C14: s2's real pair differ only by ` frequency 60`, the default s2 does not print:
        equal (C713 read it as missing, and failed a deploy that had landed)."""
        from modules.nsot import ip_sla_policy as P
        got = P.compare("\n".join(S2_SENT), "\n".join(S2_PRINTED))
        assert got == {"missing": [], "extra": []}

    def test_the_suggestion_for_s2_is_what_s2_prints(self):
        from modules.nsot import ip_sla_policy as P
        op = P.operation("cisco_ios", 1, "10.255.1.21", "Loopback0", 60)
        block = ["ip sla 1", *op["settings"], f"ip sla schedule 1 {P.SCHEDULE}"]
        assert P.compare("\n".join(block), "\n".join(S2_PRINTED)) == {"missing": [],
                                                                       "extra": []}

    def _apply_context(self, lab, monkeypatch):
        """The flow end to end up to the push: the policy, the suggestion for s4 (r2 probes
        it), its intent commit, the scoped plan and the apply, the pipeline's context caught
        where it would run."""
        import routes.deploy as rd
        assert _policy(lab).status_code == 200
        _r, page = _page(lab)
        assert TestTheCommit._commit(None, lab, page).get_json()["ok"]
        plan = deploy_core.post_plan(json={"devices": ["r2"], "scope": "ip_sla",
                                                         "list_name": "Lab"}).get_json()
        (d,) = plan["devices"]
        caught = []

        class Runner:
            def __init__(self, ctx):
                caught.append(ctx)

            def run(self):
                raise RuntimeError("stopped here: the test reads the context only")
        monkeypatch.setattr("modules.pipeline.PipelineRunner", Runner)
        monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
        monkeypatch.setattr(rd, "_write_receipts", lambda *a, **k: {})
        deploy_core.post_apply(json={
            "confirmations": {"r2": d["capture_hash"]}, "command_hashes": {"r2": d["command_hash"]},
            "list_name": "Lab", "scope": "ip_sla"})
        assert caught, "the apply reached the pipeline"
        ctx = caught[-1]
        (ip,) = ctx.confirmed_commands
        return ctx, ip

    def test_suggested_and_sent_the_device_equals_its_rendered_intent(self, lab, monkeypatch):
        from modules.nsot import ip_sla_policy as P
        ctx, ip = self._apply_context(lab, monkeypatch)
        program = ctx.confirmed_commands[ip]
        assert "ip sla 2" in program
        after = _cfg("r2") + "\n" + _as_printed(program)
        assert P.compare(ctx.expect_ip_sla[ip], after) == {"missing": [], "extra": []}

    def test_a_suggestion_the_device_prints_otherwise_is_caught(self, lab, monkeypatch):
        """The control: a frequency the device prints otherwise (the suggestion at 30 s, and
        the device, modelled on s2's measured pair, dropping that line). The comparison verify
        runs names the line; only the default's own line is excused (C14), never this."""
        from modules.nsot import ip_sla_policy as P

        def thirty(platform, op_id, target, source, frequency):
            echo = f" icmp-echo {target}" + (f" source-interface {source}" if source else "")
            return {"id": str(op_id), "settings": [echo, "  frequency 30"]}
        monkeypatch.setattr(P, "operation", thirty)
        ctx, ip = self._apply_context(lab, monkeypatch)
        program = [l for l in ctx.confirmed_commands[ip] if "frequency 30" not in l]
        after = _cfg("r2") + "\n" + _as_printed(program)
        got = P.compare(ctx.expect_ip_sla[ip], after)
        assert got["missing"] == [
            "ip sla 2 > icmp-echo 10.255.1.24 source-interface Loopback0 > frequency 30"], got

    def test_the_old_form_at_the_default_now_converges(self, lab, monkeypatch):
        """C14: the suggestion's old form (` frequency 60` written out) compares equal to what
        the device prints, as it should: the device holds exactly its default."""
        from modules.nsot import ip_sla_policy as P

        def old_form(platform, op_id, target, source, frequency):
            echo = f" icmp-echo {target}" + (f" source-interface {source}" if source else "")
            return {"id": str(op_id), "settings": [echo, "  frequency 60"]}
        monkeypatch.setattr(P, "operation", old_form)
        ctx, ip = self._apply_context(lab, monkeypatch)
        after = _cfg("r2") + "\n" + _as_printed(ctx.confirmed_commands[ip])
        assert P.compare(ctx.expect_ip_sla[ip], after) == {"missing": [], "extra": []}


class TestCoverageLinksHere:
    def test_a_device_with_no_probe_is_linked_to_the_ip_sla_page(self, lab, monkeypatch):
        from modules.nsot import listref
        assert _policy(lab).status_code == 200
        # Coverage reads the inventory itself (test_coverage_page's way in).
        monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
        monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [
            {"hostname": "r2", "ip": "203.0.113.12", "platform": "cisco_iosxe"},
            {"hostname": "s4", "ip": "203.0.113.24", "platform": "cisco_ios"}])
        coverage_held.read(monkeypatch, "Lab")
        r = lab["client"].get("/v2/monitoring/coverage/table")
        page = html_mod.unescape(r.get_data(as_text=True))
        assert "1 device(s) run no probe (s4)" in page
        assert "/v2/monitoring/ip-sla?list=Lab&device=s4" in page
        assert "review the suggested probes on the IP SLA page" in page

    def test_a_device_measured_from_the_other_end_is_covered(self, lab, monkeypatch):
        """C717 (the operator's walk): s1 and s4 read "no probe" while the IP SLA page said
        r1's ip sla 3 and r2's ip sla 2 measure them. r2's golden runs a probe to s4's
        loopback: s4's cell is covered, says from where, and s4 is not listed as running none."""
        from modules.nsot import listref
        from modules.nsot.repo import GoldenItem, save_golden
        r2 = _cfg("r2").replace(
            "ip sla schedule 1 life forever start-time now",
            "ip sla schedule 1 life forever start-time now\nip sla 2\n"
            " icmp-echo 10.255.1.24 source-interface Loopback0\n"
            "ip sla schedule 2 life forever start-time now")
        assert save_golden("Lab", [GoldenItem("r2", r2, "203.0.113.12", platform="cisco_iosxe")],
                           source="capture", actor="t", allow_new=True, baseline=False)["ok"]
        assert _policy(lab).status_code == 200
        monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
        monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [
            {"hostname": "r2", "ip": "203.0.113.12", "platform": "cisco_iosxe"},
            {"hostname": "s4", "ip": "203.0.113.24", "platform": "cisco_ios"}])
        coverage_held.read(monkeypatch, "Lab")
        page = html_mod.unescape(lab["client"].get("/v2/monitoring/coverage/table")
                                 .get_data(as_text=True))
        assert 'data-measured-from="r2"' in page
        assert "s4 · IP SLA: measured from r2 (ip sla 2)" in page
        assert "run no probe (s4)" not in page


class TestTheShippedClient:
    def _call(self, expr):
        import dukpy
        with open(os.path.join(ROOT, "static", "js", "nmas_apply.js"), encoding="utf-8") as fh:
            js = fh.read()
        return dukpy.evaljs("var window = {};\n" + js + "\n" + expr)

    def test_the_body_carries_the_ticked_keys_and_the_policy_fields(self):
        base = json.dumps({"list": "Lab", "devices": ["s4"], "fingerprint": "f"})
        got = json.loads(self._call(
            f"window.NMAS_APPLY.ipslaBody({json.dumps(base)}, '', '', ['r2:2'])"))
        assert got == {"list": "Lab", "devices": ["s4"], "fingerprint": "f", "picked": ["r2:2"]}
        got = json.loads(self._call(
            "window.NMAS_APPLY.ipslaBody('{\"list\": \"Lab\"}', 'peers', '60', null)"))
        assert got == {"list": "Lab", "policy": "peers", "frequency": "60"}

    def test_nothing_ticked_is_sent_as_an_empty_list_not_omitted(self):
        got = json.loads(self._call("window.NMAS_APPLY.ipslaBody('{}', '', '', [])"))
        assert got == {"picked": []}

    def test_a_commit_goes_to_the_scoped_apply_and_a_policy_redraws(self):
        assert self._call("window.NMAS_APPLY.ipslaOutcome(200, {ok: true, url: '/v2/x'})") == {
            "go": "/v2/x", "reload": False, "error": ""}
        assert self._call("window.NMAS_APPLY.ipslaOutcome(200, {ok: true})") == {
            "go": "", "reload": True, "error": ""}

    def test_a_refusal_is_said_in_the_servers_words(self):
        assert self._call("window.NMAS_APPLY.ipslaOutcome(409, {ok: false, error: 'moved'})") == {
            "go": "", "reload": False, "error": "moved"}
        assert self._call("window.NMAS_APPLY.ipslaOutcome(500, null)")["error"] == \
            "refused (HTTP 500)"


# ---------------------------------------------------------------------------
# The operator on 1d97de3 (2026-10-01): no way in to the IP SLA page, and
# disabled checkboxes that looked usable.
# ---------------------------------------------------------------------------

def _coverage_inventory(monkeypatch):
    from modules.nsot import listref
    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [
        {"hostname": "r2", "ip": "203.0.113.12", "platform": "cisco_iosxe"},
        {"hostname": "s4", "ip": "203.0.113.24", "platform": "cisco_ios"}])


def _nav(page):
    """Monitoring's tab bar, as drawn."""
    return page.split('aria-label="Monitoring">', 1)[1].split("</nav>", 1)[0]


class TestTheWayIn:
    def test_the_page_is_drawn_under_coverage_and_is_no_tab(self, lab):
        """The operator, 2026-10-02: IP SLA was a tab nobody signed off. It is
        reached from Coverage's cells until it folds into the profile."""
        before = _head(lab)
        _r, page = _page(lab)
        assert _head(lab) == before, "drawing the page committed"
        assert re.search(r'<a class="tab on" href="/v2/monitoring/coverage\?list=Lab" '
                         r'aria-current="page">Coverage</a>', page), (
            "drawn under Coverage, where it is reached")
        assert "IP SLA" not in _nav(page)

    def test_no_monitoring_page_carries_an_ip_sla_tab(self, lab, monkeypatch):
        _coverage_inventory(monkeypatch)
        coverage_held.read(monkeypatch, "Lab")
        before = _head(lab)
        for path in ("/v2/monitoring/coverage", "/v2/monitoring"):
            page = lab["client"].get(path).get_data(as_text=True)
            assert "Coverage" in _nav(page) and "IP SLA" not in _nav(page), path
            assert _head(lab) == before, f"drawing {path} committed"

    def test_opened_from_the_tab_it_shows_every_device_without_a_probe(self, lab):
        assert _policy(lab).status_code == 200
        page = html_mod.unescape(lab["client"].get("/v2/monitoring/ip-sla?list=Lab")
                                 .get_data(as_text=True))
        # r2's intent runs ip sla 1; s4's runs none.
        assert "the 1 device(s) whose intent has no IP SLA probe (s4)" in page
        assert _keys(page) == ["r2:2"]

    def test_with_every_device_probing_it_says_so(self, lab, monkeypatch):
        asked = []
        monkeypatch.setattr("modules.nsot.ip_sla_policy.without_probes",
                            lambda ref: asked.append(ref.name) or ([], ""))
        before = _head(lab)
        page = lab["client"].get("/v2/monitoring/ip-sla?list=Lab").get_data(as_text=True)
        assert "already has an IP SLA probe in its intent: nothing to suggest" in page
        # Asked once, of Lab, and nothing committed for a fleet with nothing to suggest.
        assert asked == ["Lab"] and _head(lab) == before, (asked, before, _head(lab))

    def test_coverage_s_ip_sla_cell_is_itself_the_link(self, lab, monkeypatch):
        _coverage_inventory(monkeypatch)
        assert _policy(lab).status_code == 200
        coverage_held.read(monkeypatch, "Lab")
        page = lab["client"].get("/v2/monitoring/coverage/table").get_data(as_text=True)
        cells = [c for c in re.findall(r'<td class="gc" data-state="unused">.*?</td>', page, re.S)
                 if "probes" in c]
        assert len(cells) == 1, "s4's IP SLA cell (r2 runs a probe)"
        # The redrawn grid (artboard A): the not-configured ring is the link, its words on hover.
        assert '<a class="nr-link" href="/v2/monitoring/ip-sla?list=Lab&amp;device=s4"' in cells[0]
        assert 'title="s4 · IP SLA: not configured: no probes yet' in cells[0]


class TestCoverageSaysWhereTheMissingGoes:
    def test_nothing_deployable_names_what_is_missing_and_where_it_goes(self, lab, monkeypatch):
        """The host's shape (2026-10-03): nothing the profile can send, IP SLA missing; the
        sentence beside the grid says so, naming the devices and the page."""
        _coverage_inventory(monkeypatch)
        assert _policy(lab).status_code == 200
        coverage_held.read(monkeypatch, "Lab")
        page = lab["client"].get("/v2/monitoring/coverage/table").get_data(as_text=True)
        note = re.search(r'<div class="notice notice-muted cov-nothing" id="cov-nothing">(.*?)</div>',
                         page, re.S)
        assert note, "the sentence beside the grid"
        text = " ".join(re.sub(r"<[^>]+>", " ", note.group(1)).split())
        assert text.startswith("Nothing can be deployed from here:")
        # A probe's target is chosen per device (the IP SLA page); once committed, the
        # combined deploy takes it (artboard A2).
        assert ("IP SLA on s4 has no probe chosen yet: choose one on the IP SLA page, from the "
                "device's IP SLA ring; once committed, it is deployed from here") in text
        assert page.index('id="cov-nothing"') < page.index('<div class="table-wrap">')


class TestADisabledBoxLooksDisabled:
    CSS = os.path.join(ROOT, "static", "css", "nmas-v2.css")

    def test_the_stylesheet_fades_a_disabled_box_and_refuses_the_pointer(self):
        with open(self.CSS, encoding="utf-8") as fh:
            css = fh.read()
        m = re.search(r'input\[type="checkbox"\]:disabled[^{]*\{([^}]*)\}', css)
        assert m, "a rule for a disabled checkbox"
        opacity = float(re.search(r"opacity:\s*([\d.]+)", m.group(1)).group(1))
        assert opacity <= 0.5 and "cursor: not-allowed" in m.group(1)

    def test_coverage_draws_no_box_it_cannot_tick_and_says_why(self, lab, monkeypatch):
        _coverage_inventory(monkeypatch)
        coverage_held.read(monkeypatch, "Lab")
        before = _head(lab)
        page = lab["client"].get("/v2/monitoring/coverage/table").get_data(as_text=True)
        assert _head(lab) == before, "drawing the grid committed"
        # C377: no box is drawn where nothing can be deployed (nine faded boxes on the host
        # looked usable, as C298's did); each such row says why on hover instead.
        # C1101: a checkbox carrying `disabled` in any attribute order.
        assert not re.search(r'<input\b(?=[^>]*\stype="checkbox")[^>]*\sdisabled(?=[\s>=/])',
                             page)
        whys = re.findall(r'<td class="gcheck" title="([^"]*)">', page)
        assert len(whys) >= 2, "the lab offers neither device (the floor)"
        assert all(w.startswith("Nothing to deploy: ") for w in whys), whys

    def test_a_real_browser_draws_it_faded(self, lab, monkeypatch):
        from tests import browser
        ok, why = browser.available()
        if not ok:
            pytest.skip(f"no real browser here ({why}); the stylesheet rule above still runs")
        import app as A
        _coverage_inventory(monkeypatch)
        coverage_held.read(monkeypatch, "Lab")
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        with browser.Served(A.app) as srv, browser.Browser() as b:
            try:
                b.go(srv.url("/v2/monitoring/coverage"))
                # Coverage draws no disabled box any more (C377); the rule is the stylesheet's
                # for every disabled box, so one is planted in the real page and measured.
                b.wait_for("return document.querySelector('#coverage')")
                style = b.js("var x=document.createElement('input');x.type='checkbox';"
                             "x.disabled=true;document.querySelector('#coverage').appendChild(x);"
                             "var s=getComputedStyle(x);return [s.opacity, s.cursor]")
                assert float(style[0]) <= 0.5 and style[1] == "not-allowed", style
                assert _wrote_in_a_browser() == kept, 'drawing it in a browser wrote the store or started a job'
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()


def test_a_network_mercury_does_not_hold_is_said_once_in_words(lab, monkeypatch):
    """Stage 5 step 6 (the survey's IP SLA line: two boxes each saying "no list named 'Lab'"):
    for an active network Mercury holds no list of, the page says so once, in words, under its
    tabs, and draws neither section, so no box and no code words; nothing is written by drawing
    it. (A network named in the address that does not exist is refused before the page, by
    routes/list_param's guard; the page meets this only through the active network, the shape
    the survey's world drew.)"""
    from modules.nsot import listref
    name = listref.active().name
    monkeypatch.setattr("modules.nsot.listref.exists", lambda n: False)
    before = _head(lab)
    r = lab["client"].get("/v2/monitoring/ip-sla")
    page = r.get_data(as_text=True)
    assert r.status_code == 200, page[:300]
    said = re.findall(r'<p class="doc-summary" data-missing>(.*?)</p>', page, re.S)
    assert [html_mod.unescape(s) for s in said] == [
        f"IP SLA probes can't be shown for {name}: Mercury holds no network by that name, so "
        "it has no policy or probe to read."], said
    assert "no list named" not in page
    assert 'id="ipsla-policy"' not in page and 'id="ipsla-suggestions"' not in page
    assert _head(lab) == before, "drawing it wrote nothing"


def test_a_declined_device_s_time_is_in_the_viewer_s_zone_and_its_decliner_by_name(lab):
    """C3290 and C4541: Not suggested's line for a device a person declined IP SLA on said the
    decline's UTC date and the decliner's recorded email, visibly; it says the instant through
    the one clock, in the viewer's zone, and the person by display name, as the record holds
    them."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from modules import display_names
    from modules.nsot import decline, hostvars
    from tests.conftest import TEST_PERSON
    from tests.test_local_times import zone

    assert _policy(lab).status_code == 200
    why = "s4's uplink carries the management path"
    e = decline.entry("Lab", "s4", "ip_sla", reason=why, actor=TEST_PERSON,
                      at="2026-10-13T14:05:00Z")
    assert decline.apply("Lab", "s4", "ip_sla", e["hash"], actor=TEST_PERSON, reason=why,
                         at=e["at"])["outcome"] == "declined"
    with zone("America/Denver"):
        _r, page = _page(lab, devices=("s4",))
    line = re.search(r'id="ipsla-skipped">.*?<li><strong>s4</strong>:(.*?)</li>', page, re.S)
    assert line, page[:600]
    words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html_mod.unescape(line.group(1))))
    got = re.search(r"declined by (.*?), (\w{3} \d+ \d\d:\d\d)", words)
    assert got, words
    kept = decline.declines(hostvars.read_committed(lab["repo"], "s4"))["ip_sla"]
    when = datetime.fromisoformat(kept["at"].replace("Z", "+00:00")).astimezone(
        ZoneInfo("America/Denver"))
    assert (got.group(1), got.group(2)) == (display_names.shown(kept["by"]),
                                            when.strftime("%b %-d %H:%M")), words
    assert "UTC" not in words and TEST_PERSON not in words, words


def test_its_parts_are_sections_with_no_box(lab):
    """Stage 5 step 6 (the same layout pattern as Monitoring › Profile and Coverage beside it):
    the page's parts are sections of its tab body, which the stylesheet draws with no box;
    drawing it writes nothing."""
    before = _head(lab)
    page = lab["client"].get("/v2/monitoring/ip-sla").get_data(as_text=True)
    body = page.split('<div class="tab-body">', 1)[1]
    assert re.search(r'<section class="card ipsla" id="ipsla-policy"', body), body[:600]
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "static", "css", "nmas-v2.css"), encoding="utf-8") as fh:
        css = fh.read()
    rule = re.search(r"\.tab-body > section\.card\.ipsla \{([^}]*)\}", css)
    assert rule and "background: none" in rule.group(1) and "border: 0" in rule.group(1)
    assert _head(lab) == before, "drawing it wrote nothing"
