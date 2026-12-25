"""Link failure on an SDN fabric (Lab 9 B3; board F; `modules/sdn/link_failure.py`): the
link-down rule, and its response, which verifies the reroute.

**The rule** runs on the lab's REAL controller answers (tests/fixtures/lab9_captures/2026-11-06/
ryu-rest.txt: Ryu 4.34's links and each switch's port descriptions, read by Mercury's real Ryu
driver through `closed_loop.collect_threat_data(links=True)`). The capture's ten link entries
are five links, every end up (OVS and the ProCurve set LIVE, the Aristas report 0, C2602). Each
later collection is the capture with one minimal edit, made where it is used: the link between
the two Open vSwitch hosts (DPIDs 3 and 4, each eno3, port 2) taken out of the controller's
links, and port 2 of DPID 3 given the state and speed the SAME capture shows for that host's
own down port, eno4 (state 1, LINK_DOWN; current speed 0).
- a link the topology held whose end reports LINK_DOWN fires at once, confidence high, as one
  detection naming both ends (never one per side), its alert and evidence pack kept;
- a link the controller stops listing while both ports report up fires only after
  `GONE_READS` collections, confidence lower;
- the affected hosts are named by address, IPv4 and IPv6 alike;
- a switch whose port descriptions could not be read leaves its links unjudged (a firing one
  keeps firing), and a link listed and up again resolves; links that could not be read judge
  nothing, said; a collection that did not ask for link status judges nothing.

**The verify** runs on the Lab 8 controller's REAL tables and topology (tests/test_sdn_trace.py's
captures: s1 and s2 joined by port 3), the failed link s1:3 to s2:3, each case a minimal edit:
- **not rerouted:** the link gone from the topology and the tables unchanged (still out port
  3): the pair is not delivered, said with where it ended; nothing is sent;
- **rerouted:** a second link (port 4 on each) and the four host flows moved to it, as a
  forwarding app rewrites its next hops: every pair is delivered avoiding the failed link, IPv4
  and IPv6 alike;
- **pending:** a stored read from before the failure, or one still listing the link, is never
  judged.
- **only countable pairs** (C4402, the operator's Lab 9 rehearsal, 2026-12-01): a host behind a
  port the loop's pass read down or gone, and a pair not delivered before the failure (the
  card's ``before``: the newest read the loop kept that still listed the link), are excluded,
  named with why, never failures; nothing countable, or a card with no ``before``, cannot tell,
  saying why; a pair delivered before and broken after is still not rerouted; IPv4 and IPv6.
  Each verify above is given its ``before`` from the loop's pass over the captures as read
  before the failure (the link listed, the tables sending by it).
- **a person's press** (the operator's report from the Lab 9 hardware, 2026-11-20): on a stored
  read older than the failure it has the SDN reader read again (its own run, stored) and answers
  from that read, naming it; on a newer one it reads nothing again; a read again that fails is
  said in place ("Couldn't read the flow tables now: …"), the older read labelled as older than
  the failure; one that does not answer in its bound names the bound and the run.

**The modes:** in HITL the loop keeps a card awaiting a person and verifies nothing; in AUTO
(on a network marked lab) it verifies at each pass until rerouted, records each outcome as
Mercury's, and after `VERIFY_WINDOW_S` leaves a reroute it never saw to a person; a link
listed and up again closes its card; no AI call is made for a link down.
"""
import calendar
import copy
import time

import pytest

from modules.sdn import closed_loop as CL
from modules.sdn import detect as D
from modules.sdn import link_failure as LF
from modules.sdn import loop as LP
from modules.sdn import modes as MD
from tests.fixtures.sdn.ryu_recorded import RecordedRyu
from tests.sdn_fakes import with_flows
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_trace import NOW, READ_AT, S1, S2, cached, without_bad0

NET = "Default"
CONN = "lab9-ryu"
OVS3, OVS4 = "0000000000000003", "0000000000000004"
LINK = f"{OVS3}:2-{OVS4}:2"


# ───────────────────────────────────────────────────────────────────────────── the rule

def _collect(monkeypatch, edit=None, at=1_790_000_000.0, links=True):
    """`collect_threat_data` over the recorded controller, *edit* applied to its answers."""
    rec = RecordedRyu()
    if edit:
        edit(rec._answers)
    monkeypatch.setattr(CL, "_connections", lambda network: {
        "state": "ok", "error": "", "connections": [{"name": CONN, "kind": "ryu"}]})
    return CL.collect_threat_data(NET, 1.0, sleep=lambda s: None, now=lambda: at,
                                  driver=lambda n, c: {"ok": True, "driver": rec.driver()},
                                  links=links)


def _down(answers):
    """The OVS-to-OVS link out of the controller's links, and port 2 of DPID 3 given the state
    and speed the capture shows for that host's own down port, eno4."""
    answers["/v1.0/topology/links"] = [
        l for l in answers["/v1.0/topology/links"]
        if {(l["src"]["dpid"], l["src"]["port_no"]), (l["dst"]["dpid"], l["dst"]["port_no"])}
        != {(OVS3, "00000002"), (OVS4, "00000002")}]
    ports = answers["/stats/portdesc/3"]["3"]
    (eno4,) = [p for p in ports if p["name"] == "eno4"]
    assert eno4["state"] == 1, "the capture's own down port"
    for p in ports:
        if p["port_no"] == 2:
            p.update(state=eno4["state"], curr_speed=eno4["curr_speed"])


def _gone(answers):
    """The OVS-to-OVS link out of the controller's links, both its ports left as captured."""
    _down(answers)
    for p in answers["/stats/portdesc/3"]["3"]:
        if p["port_no"] == 2:
            p.update(state=4, curr_speed=1000000)


def test_the_capture_holds_five_links_every_end_up(monkeypatch):
    got = LF.rule(_collect(monkeypatch), {})
    assert got["detections"] == [] and len(got["held"][CONN]) == 5
    assert LINK in got["held"][CONN] and len(got["judged"]) == 5


def test_a_held_link_whose_end_reports_link_down_fires_once_naming_both_ends(monkeypatch):
    first = LF.rule(_collect(monkeypatch), {})
    got = LF.rule(_collect(monkeypatch, _down, at=1_790_000_010.0), first["held"])
    (d,) = got["detections"]
    assert d["rule"] == "link_down" and d["subject"] == {"kind": "link", "value": LINK}
    assert d["confidence"] == "high" and d["dpid_hex"] == OVS3 and d["port"] == 2
    assert [(e["dpid_hex"], e["port_no"], e["state"]) for e in d["link"]["ends"]] == [
        (OVS3, 2, "link_down"), (OVS4, 2, "up")]
    assert d["words"] == (
        f"link {OVS3} port 2 (eno3) to {OVS4} port 2 (eno3) ({CONN}) is down: {OVS3} port 2 "
        "(eno3) reports its link down (LINK_DOWN); the controller no longer lists the link "
        "(1 read)")
    assert d["evidence"] == [f"port:{CONN}:{OVS3}:2", f"port:{CONN}:{OVS4}:2"]


def test_a_link_gone_while_its_ports_report_up_fires_only_after_two_reads(monkeypatch):
    held = LF.rule(_collect(monkeypatch), {})["held"]
    once = LF.rule(_collect(monkeypatch, _gone, at=1_790_000_010.0), held)
    assert once["detections"] == [] and once["held"][CONN][LINK]["gone"] == 1
    twice = LF.rule(_collect(monkeypatch, _gone, at=1_790_000_020.0), once["held"])
    (d,) = twice["detections"]
    assert d["confidence"] == "lower" and d["link"]["how"] == "gone"
    assert d["words"].endswith("the controller no longer lists the link (2 reads), though both "
                               "its ports report up")


def test_the_affected_hosts_are_named_by_address_ipv4_and_ipv6_alike(monkeypatch):
    topo = {"state": "read", "controllers": [{"name": CONN, "hosts": [
        {"mac": "02:00:00:00:00:01", "ipv4": ["198.51.100.11"], "ipv6": [], "dpid": 3,
         "port_no": 1},
        {"mac": "02:00:00:00:00:02", "ipv4": [], "ipv6": ["fe80::2", "2001:db8:9::2"],
         "dpid": 4, "port_no": 1},
        {"mac": "02:00:00:00:00:03", "ipv4": ["198.51.100.13"], "ipv6": [], "dpid": 2214744208935,
         "port_no": 18}]}]}
    held = LF.rule(_collect(monkeypatch), {})["held"]
    (d,) = LF.rule(_collect(monkeypatch, _down, at=1_790_000_010.0), held,
                   topo=topo)["detections"]
    assert [(h["address"], h["dpid_hex"]) for h in d["affected"]] == [
        ("198.51.100.11", OVS3), ("2001:db8:9::2", OVS4)]


def test_unread_port_descriptions_leave_a_link_unjudged_and_links_unread_judge_none(
        monkeypatch):
    held = LF.rule(_collect(monkeypatch), {})["held"]

    def unread(answers):
        _down(answers)
        del answers["/stats/portdesc/3"]
    got = LF.rule(_collect(monkeypatch, unread, at=1_790_000_010.0), held)
    assert got["detections"] == [] and LF.scope(CONN, LINK) not in got["judged"]

    def no_links(answers):
        del answers["/v1.0/topology/links"]
    got = LF.rule(_collect(monkeypatch, no_links, at=1_790_000_010.0), held)
    assert got["detections"] == [] and got["judged"] == set()
    assert got["notes"][0].startswith(f"{CONN}'s links could not be read")
    plain = LF.rule(_collect(monkeypatch, _down, at=1_790_000_010.0, links=False), held)
    assert plain == {"detections": [], "judged": set(), "held": held, "notes": []}


def test_observe_fires_it_as_an_alert_keeps_it_firing_unread_and_resolves_it_restored(
        networks, monkeypatch):  # noqa: F811
    kw = {"values": dict(D.THRESHOLDS), "intent": {"state": "ok", "flows": []},
          "topo": {"state": "read", "controllers": []}}
    assert D.observe(NET, _collect(monkeypatch), **kw)["ok"]
    got = D.observe(NET, _collect(monkeypatch, _down, at=1_790_000_010.0), **kw)
    (key,) = [k for k in got["fired"]
              if next(d for d in got["detections"] if d["key"] == k)["rule"] == "link_down"]
    (piece,) = [p for p in CL._sdn_section(got["kept"][key])["pieces"]
                if p["kind"] == "detection"]
    assert piece["link"]["key"] == LINK and piece["rule"] == "link_down"

    def unread(answers):
        _down(answers)
        del answers["/stats/portdesc/3"]
    later = D.observe(NET, _collect(monkeypatch, unread, at=1_790_000_020.0), **kw)
    assert key not in later["resolved"] and key in [u["key"] for u in later["unjudged"]]
    back = D.observe(NET, _collect(monkeypatch, at=1_790_000_030.0), **kw)
    assert key in back["resolved"]


# ───────────────────────────────────────────────────────────────────────────── the verify

H1, H2, H3, H4 = (f"00:00:00:00:00:0{n}" for n in (1, 2, 3, 4))
FAILED = {"key": "s1-s2", "how": "down", "ends": [
    {"dpid": 1, "dpid_hex": "0000000000000001", "port_no": 3, "name": "s1-eth3"},
    {"dpid": 2, "dpid_hex": "0000000000000002", "port_no": 3, "name": "s2-eth3"}]}
#: A read of the SDN reader from before the failure (detected at 09:35:00), 60 s before the
#: captures' own READ_AT, which is after it.
PRE_AT = "2026-10-27T09:34:49Z"


def _epoch(iso):
    return float(calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")))


def _detection(at="2026-10-27T09:35:00Z", before=None):
    """The detection as a card stores it; *before* its ``before`` (`link_failure.before_for`),
    absent as a card an older release opened stores it."""
    out = {"key": "lk1", "rule": "link_down", "network": "Lab", "connection": "lab",
           "dpid": 1, "dpid_hex": "0000000000000001", "port": 3, "at": at, "link": FAILED,
           "words": "link 0000000000000001 port 3 to 0000000000000002 port 3 is down"}
    if before is not None:
        out["before"] = before
    return out


def _only_h1_h3(topo, ipv6_only=False, macs=(H1, H3)):
    """The hosts the capture's tables carry a pair for (h1 and h3; Ryu's two stale hosts and
    h2 and h4, whose pair s2 holds no flow for, taken out); *ipv6_only* drops their IPv4;
    *macs* the hosts kept."""
    topo["hosts"] = [dict(h, ipv4=[] if ipv6_only else h["ipv4"]) for h in topo["hosts"]
                     if h["mac"] in macs]


def _link_gone(topo, ipv6_only=False, macs=(H1, H3)):
    topo["links"] = [l for l in topo["links"] if l["src"]["port_no"] != 3]
    _only_h1_h3(topo, ipv6_only, macs)


def _rerouted(topo, ipv6_only=False, macs=(H1, H3)):
    """The failed link gone and a second link, port 4 on each switch, listed."""
    _link_gone(topo, ipv6_only, macs)
    for sw in topo["switches"]:
        sw["ports"].append(dict(sw["ports"][-1], port_no=4, name=f"s{sw['dpid']}-eth4"))
    topo["links"] += [
        {"src": dict(topo["switches"][0]["ports"][-1]), "dst": dict(topo["switches"][1]["ports"][-1])},
        {"src": dict(topo["switches"][1]["ports"][-1]), "dst": dict(topo["switches"][0]["ports"][-1])}]


def _moved(flows):
    """The host flows' next hop moved from port 3 to port 4, as a forwarding app rewrites it."""
    out = []
    for f in flows:
        f = copy.deepcopy(f)
        if f["match"].get("in_port") == 3:
            f["match"]["in_port"] = 4
        f["actions"] = ["OUTPUT:4" if a == "OUTPUT:3" else a for a in f["actions"]]
        out.append(f)
    return out


def _store(topo_edit, moved=False):
    s1 = with_flows(S1, 1, _moved) if moved else S1
    s2 = with_flows(with_flows(S2, 2, without_bad0), 2, _moved) if moved else \
        with_flows(S2, 2, without_bad0)
    return cached(s1=s1, s2=s2, topo_edit=topo_edit)


def _at(store, read_at):
    """*store* (`cached`'s) as read at *read_at*: its value's time and its topology's."""
    store = copy.deepcopy(store)
    store["doc"]["last_good"]["value_at"] = read_at
    for c in store["doc"]["last_good"]["value"]["controllers"]:
        c["topology"]["read_at"] = read_at
    return store


def _pre(ipv6_only=False, macs=(H1, H3), s2=None):
    """The read from before the failure: the captures as read, the s1-s2 link listed on port 3
    and the tables sending by it (s2 without its unauthorised flow unless *s2* is given)."""
    return _at(cached(s1=S1, s2=s2 or with_flows(S2, 2, without_bad0),
                      topo_edit=lambda t: _only_h1_h3(t, ipv6_only, macs)), PRE_AT)


def _pass_ports(at=PRE_AT, down=(), gone=(), ports=(1, 2, 3, 4)):
    """A loop pass's collection of the two switches' port descriptions (link status asked):
    each port the Lab 9 capture's own up port (eno2, ryu-rest.txt) through the real Ryu
    driver's reading, its number and name edited; a ``(dpid, port)`` in *down* the same
    capture's own down port (eno4: state 1, LINK_DOWN) instead; one in *gone* not listed."""
    from modules.sdn.drivers.ryu import port_desc_from_ryu

    cap = {p["name"]: p for p in RecordedRyu()._answers["/stats/portdesc/3"]["3"]}
    assert cap["eno4"]["state"] == 1 and cap["eno2"]["state"] == 4, "the capture's own ports"
    switches = [{"dpid": dpid, "port_desc_error": "", "port_desc": [
        port_desc_from_ryu(dpid, dict(cap["eno4" if (dpid, n) in down else "eno2"], port_no=n,
                                      name=f"s{dpid}-eth{n}")).as_dict()
        for n in ports if (dpid, n) not in gone]} for dpid in (1, 2)]
    return {"collected_at": at, "controllers": [{"connection": "lab", "links": [],
                                                 "switches": switches}]}


def _before(pre=None, collected=None, network="Lab", d=None):
    """The card's ``before`` as the loop records it: its pass over *pre* (the read from before
    the failure) and *collected* (`keep_pass`), then `before_for` at the detection."""
    pre = pre or _pre()
    LF.keep_pass(network, collected, cached=pre,
                 now=_epoch(pre["doc"]["last_good"]["value_at"]) + 5)
    return LF.before_for(network, d or _detection())


def _ports_at(at=READ_AT, **kw):
    """The hosts' port states as the loop's pass at *at* read them (`_pass_ports`), in the
    shape `kept_ports` answers: current for a verify of the captures' own read."""
    return LF._ports_kept(_pass_ports(at, **kw)["controllers"][0], at)


def test_not_rerouted_when_the_tables_still_send_by_the_failed_link(networks):  # noqa: F811
    got = LF.verify("Lab", _detection(before=_before()), cached=_store(_link_gone), now=NOW,
                    ports=_ports_at())
    assert got["outcome"] == "not_rerouted" and got["checked"] == 2 and not got["final"]
    assert got["words"].startswith("not rerouted: 2 of 2 host pairs not delivered; 192.0.2.1 to "
                                   "192.0.2.3: Not delivered: it leaves the fabric by "
                                   "0000000000000001 port 3")


def test_c4128_the_pairs_whose_path_crossed_the_link_are_traced_first(
        networks, monkeypatch):  # noqa: F811
    """C4128: the read from before the failure keeps each pair's path, the card's ``before``
    names the pairs whose path left by an end of the failed link (and keeps no path itself),
    and a verify that can trace only some of the countable pairs traces those first, never
    the first in name order, saying so."""
    before = _before()
    assert sorted(map(tuple, before["crossed"])) == [(H1, H3), (H3, H1)]
    assert all("via" not in p for p in before["pairs"])
    monkeypatch.setattr(LF, "MAX_PAIRS", 1)
    for crossed, src in ([[H3, H1]], "192.0.2.3"), ([[H1, H3]], "192.0.2.1"):
        got = LF.verify("Lab", _detection(before=dict(before, crossed=crossed)),
                        cached=_store(_link_gone), now=NOW, ports=_ports_at())
        assert [p["source"] for p in got["pairs"]] == [src], got["pairs"]
        assert all("via" not in p for p in got["pairs"])
        assert ("(1 of 2 countable pairs checked, the 1 whose path crossed the link first, "
                "the rest not traced)") in got["words"], got["words"]


@pytest.mark.parametrize("ipv6_only,src", [(False, "192.0.2.1"), (True, "2001:db8:8::1")])
def test_rerouted_when_every_pair_is_delivered_avoiding_the_failed_link(
        networks, ipv6_only, src):  # noqa: F811
    before = _before(_pre(ipv6_only))
    got = LF.verify("Lab", _detection(before=before), now=NOW, cached=_store(
        lambda t: _rerouted(t, ipv6_only), moved=True))
    assert got["outcome"] == "rerouted" and got["final"], got["words"]
    assert [p["source"] for p in got["pairs"]][0] == src
    assert all(p["state"] == "delivered" for p in got["pairs"])
    assert got["words"].startswith("rerouted: all 2 host pairs delivered on paths that avoid "
                                   "0000000000000001 port 3 (s1-eth3) to 0000000000000002 port 3")


def test_a_pair_still_leaving_by_an_end_of_the_failed_link_is_not_rerouted(
        networks):  # noqa: F811
    """A table that still sends by port 3 while the topology lists another link: delivered
    only if the walk follows a link; the failed link is gone, so it leaves the fabric."""
    got = LF.verify("Lab", _detection(before=_before()), cached=_store(_rerouted), now=NOW,
                    ports=_ports_at())
    assert got["outcome"] == "not_rerouted"


def test_a_read_from_before_the_failure_or_still_listing_the_link_is_pending():
    early = LF.verify("Lab", _detection(at="2026-10-27T09:40:00Z"),
                      cached=_store(_link_gone), now=NOW)
    assert early["outcome"] == "pending" and early["words"].startswith(
        f"not yet: the stored read ({READ_AT}) is from before the failure")
    listed = LF.verify("Lab", _detection(), cached=_store(_only_h1_h3), now=NOW)
    assert listed["outcome"] == "pending" and "still lists the link" in listed["words"]


# ─────────────────── only pairs that could be delivered are counted (C4402, the Lab 9 rehearsal)
#
# The operator's demo rehearsal, 2026-12-01 ~02:11 UTC: "not rerouted: 4 of 12 host pairs not
# delivered" for a reroute that worked, the failing pairs' hosts behind a port that was down
# (Ryu keeps a host it learned until it restarts, C2026). The capture's h2 and h4 are such
# hosts: listed by the controller, no flow carrying them.

ALL4 = (H1, H2, H3, H4)


@pytest.mark.parametrize("ipv6_only,how,h2,h4", [
    (False, "link_down", "192.0.2.2", "192.0.2.4"),
    (True, "port_gone", "2001:db8:8::2", "2001:db8:8::4")])
def test_a_host_whose_own_port_is_down_or_gone_is_excluded_never_a_failure(
        networks, ipv6_only, how, h2, h4):  # noqa: F811
    """The rehearsal's shape: four hosts listed, two of them behind a port the loop's pass read
    down (or no longer listed); the reroute of the two that can talk worked."""
    ports = {"down": {(1, 2), (2, 2)}} if how == "link_down" else {"gone": {(1, 2), (2, 2)}}
    before = _before(_pre(ipv6_only, ALL4), _pass_ports(**ports))
    after = _store(lambda t: _rerouted(t, ipv6_only, ALL4), moved=True)
    got = LF.verify("Lab", _detection(before=before), cached=after, now=NOW)
    assert got["outcome"] == "rerouted" and got["final"], got["words"]
    assert (got["total"], got["counted"], got["checked"], got["excluded"]) == (12, 2, 2, 10)
    out = [p for p in got["pairs"] if p["state"] == "excluded"]
    assert len(out) == 10 and all(h2 in (p["source"], p["destination"]) or
                                  h4 in (p["source"], p["destination"]) for p in out)
    said = LF.DOWN_STATES[how]
    first = next(p for p in out if p["source"] == h2)
    assert first["words"] == (f"{h2}'s port 0000000000000001 port 2 (s1-eth2) {said}, as the "
                              f"loop read it at {PRE_AT}"), first
    assert "10 pairs excluded, not counted: " in got["words"]
    assert f"{h2}'s port 0000000000000001 port 2 (s1-eth2) {said}" in got["words"]


def test_a_pair_not_delivered_before_the_failure_is_excluded_never_a_failure(
        networks):  # noqa: F811
    """The capture's own unauthorised flow on s2 sends h1's IPv4 to h3 out by h4's port before
    the failure, and still does after it (its in port moved with the reroute): that pair was
    never delivered, so it says nothing about the reroute; h3 to h1 was, and is."""
    before = _before(_pre(s2=S2))
    assert [(p["source"], p["state"]) for p in before["pairs"]] == [
        ("192.0.2.1", "not_delivered"), ("192.0.2.3", "delivered")]
    after = cached(s1=with_flows(S1, 1, _moved), s2=with_flows(S2, 2, _moved),
                   topo_edit=_rerouted)
    got = LF.verify("Lab", _detection(before=before), cached=after, now=NOW)
    assert got["outcome"] == "rerouted" and got["counted"] == 1, got["words"]
    (out,) = [p for p in got["pairs"] if p["state"] == "excluded"]
    assert (out["source"], out["destination"]) == ("192.0.2.1", "192.0.2.3")
    assert out["words"] == ("not delivered before the failure: not delivered over the flow "
                            f"tables read at {PRE_AT}")
    assert got["words"].endswith(f"; 1 pair excluded, not counted: {out['words']} (1 pair)")


def test_nothing_countable_reads_cannot_tell_saying_why(networks):  # noqa: F811
    """Every pair excluded, a card an older release opened (no ``before``: it still reads),
    and a card whose loop kept no read from before the failure: cannot tell, never rerouted
    and never not rerouted, each saying why nothing was counted."""
    after = _store(_rerouted, moved=True)
    every = LF.verify("Lab", _detection(before=_before(collected=_pass_ports(down={(1, 1)}))),
                      cached=after, now=NOW)
    assert every["outcome"] == "cannot_tell" and not every["final"], every["words"]
    assert every["words"].startswith(
        "cannot tell: no host pair could be counted: 2 pairs excluded, not counted: 192.0.2.1's "
        "port 0000000000000001 port 1 (s1-eth1) reports its link down (LINK_DOWN)")
    assert [p["state"] for p in every["pairs"]] == ["excluded", "excluded"]
    older = LF.verify("Lab", _detection(), cached=after, now=NOW)
    assert older["outcome"] == "cannot_tell"
    assert older["words"] == f"cannot tell: no host pair could be counted: {LF.NO_BEFORE_WHY}"
    none = LF.before_for(NET, _detection())
    assert none["state"] == "none"
    got = LF.verify("Lab", _detection(before=none), cached=after, now=NOW)
    assert got["outcome"] == "cannot_tell" and got["words"] == (
        "cannot tell: no host pair could be counted: the loop kept no read of lab's flow "
        "tables before the failure was detected at 2026-10-27T09:35:00Z: it keeps the SDN "
        "reader's reads only while it runs")


@pytest.mark.parametrize("ipv6_only,src,dst", [(False, "192.0.2.1", "192.0.2.3"),
                                               (True, "2001:db8:8::1", "2001:db8:8::3")])
def test_a_pair_delivered_before_and_broken_after_is_still_not_rerouted(
        networks, ipv6_only, src, dst):  # noqa: F811
    before = _before(_pre(ipv6_only))
    assert {p["state"] for p in before["pairs"]} == {"delivered"} and before["traced"] == 2
    got = LF.verify("Lab", _detection(before=before), now=NOW, ports=_ports_at(),
                    cached=_store(lambda t: _link_gone(t, ipv6_only)))
    assert got["outcome"] == "not_rerouted" and (got["counted"], got["excluded"]) == (2, 0)
    assert got["words"].startswith(f"not rerouted: 2 of 2 host pairs not delivered; {src} to "
                                   f"{dst}: Not delivered: it leaves the fabric by "
                                   "0000000000000001 port 3"), got["words"]


def test_the_loop_keeps_each_read_and_a_card_records_the_one_from_before_the_failure(
        networks):  # noqa: F811
    """The survey's choice (C4402): the loop's pass keeps each new read of the SDN reader with
    the pairs it delivered; the card opened at the detection records the newest kept read that
    still lists the link, never the read after the failure (which the detection, two
    collections later for a link gone, always follows). At most `KEEP_READS` are kept."""
    said, line = _lines()
    LF.step(NET, [], [], now=_epoch(PRE_AT) + 5, line=line, cached=_pre(),
            collected=_pass_ports())
    after = _store(_rerouted, moved=True)
    d = dict(_detection(at="2026-10-27T09:36:00Z"), network=NET)
    LF.step(NET, [d], [], now=_epoch(READ_AT) + 15, line=line, cached=after,
            collected=_pass_ports(READ_AT))
    (row,) = LF.open_rows(NET)["rows"]
    kept = LF._kept(NET)["connections"]["lab"]
    assert [r["read_at"] for r in kept["reads"]] == [PRE_AT, READ_AT]
    assert LF.kept_ports(NET, "lab")["at"] == READ_AT
    before = row["detection"]["before"]
    assert (before["state"], before["read_at"], before["traced"]) == ("recorded", PRE_AT, 2)
    later = _at(after, "2026-10-27T09:36:19Z")                 # the reader's next read
    got = LF.verify(NET, row["detection"], cached=later, now=_epoch("2026-10-27T09:36:29Z"))
    assert got["outcome"] == "rerouted" and got["before_at"] == PRE_AT, got["words"]
    for n in range(1, LF.KEEP_READS + 2):
        at = _epoch(READ_AT) + 30 * n
        LF.step(NET, [], [], now=at + 5, line=line, cached=_at(after, _iso(at)))
    reads = LF._kept(NET)["connections"]["lab"]["reads"]
    assert len(reads) == LF.KEEP_READS and reads[-1]["read_at"] == _iso(at)
    assert LF.open_rows(NET)["rows"][0]["detection"]["before"]["read_at"] == PRE_AT


# ──────────────────────────── the independent review of e538e0990 (C4402), each finding a test

STALE = "00:00:00:00:00:11"


def _stale(topo, ipv6_only=False):
    """A stale entry Ryu keeps until it restarts (C2026): h1's addresses under another MAC, on
    h2's port (s1 port 2), as the capture's own h2 entry places a host there."""
    h1 = next(h for h in topo["hosts"] if h["mac"] == H1)
    h2 = next(h for h in TOPO_HOSTS if h["mac"] == H2)
    topo["hosts"].append(dict(h1, mac=STALE, port_no=h2["port_no"], port_name=h2["port_name"],
                              port_hw_addr=h2["port_hw_addr"]))


def _topo_hosts():
    got = []
    cached(topo_edit=lambda t: got.extend(copy.deepcopy(t["hosts"])))
    return got


TOPO_HOSTS = _topo_hosts()


@pytest.mark.parametrize("pre_v6,after_v6,src", [(True, False, "192.0.2.1"),
                                                 (False, True, "2001:db8:8::1")])
def test_a_pair_is_known_by_its_macs_when_the_controller_learns_another_address(
        networks, pre_v6, after_v6, src):  # noqa: F811
    """Review 1: h1 and h3 known by one family's addresses before the failure, by the other's
    after it (Ryu learns an IPv4 by ARP after the IPv6): the same pairs, counted."""
    before = _before(_pre(pre_v6))
    got = LF.verify("Lab", _detection(before=before), now=NOW, ports=_ports_at(),
                    cached=_store(lambda t: _rerouted(t, after_v6), moved=True))
    assert got["outcome"] == "rerouted" and got["counted"] == 2, got["words"]
    assert got["pairs"][0]["source"] == src and got["excluded"] == 0


@pytest.mark.parametrize("ipv6_only,addr", [(False, "192.0.2.1"), (True, "2001:db8:8::1")])
def test_a_stale_entry_sharing_a_live_hosts_address_never_excludes_it(
        networks, ipv6_only, addr):  # noqa: F811
    """Review 1: a stale entry with h1's address behind a port that is down excludes its own
    pairs only; h1's are counted, each traced by MAC (an address listed twice is ambiguous)."""
    def edit(topo):
        _only_h1_h3(topo, ipv6_only)
        _stale(topo)
    pre = _at(cached(s1=S1, s2=with_flows(S2, 2, without_bad0), topo_edit=edit), PRE_AT)
    before = _before(pre, _pass_ports(down={(1, 2)}))
    assert before["traced"] == 2, before

    def after_edit(topo):
        _rerouted(topo, ipv6_only)
        _stale(topo)
    got = LF.verify("Lab", _detection(before=before), now=NOW,
                    ports=_ports_at(down={(1, 2)}),
                    cached=_store(after_edit, moved=True))
    assert got["outcome"] == "rerouted" and got["counted"] == 2, got["words"]
    out = [p for p in got["pairs"] if p["state"] == "excluded"]
    assert len(out) == 4 and all(p["words"].startswith(
        f"{addr}'s port 0000000000000001 port 2 (s1-eth2) reports its link down") for p in out)


@pytest.mark.parametrize("how", ["unknown", "old"])
def test_a_pair_that_fails_with_its_hosts_ports_unknown_or_old_is_never_a_failure(
        networks, how):  # noqa: F811
    """Review 2: the loop stopped (its port states never kept, or older than the flow tables
    by more than `PORTS_SLACK_S`): a pair that fails may be a host unplugged since, so the
    answer is cannot tell, saying the ports were not read, never not rerouted."""
    before = _before()
    ports = None if how == "unknown" else _ports_at(PRE_AT)
    got = LF.verify("Lab", _detection(before=before), now=NOW, ports=ports,
                    cached=_store(_link_gone))
    assert got["outcome"] == "cannot_tell" and not got["final"], got["words"]
    said = ("the hosts' port states are not known: the loop has kept none for lab" if
            how == "unknown" else f"the hosts' port states are old: the loop last read them at "
            f"{PRE_AT}, 60 s before the flow tables read at {READ_AT}")
    assert all(f"; not counted as a failure: {said}" in p["words"] for p in got["pairs"])
    assert got["words"].startswith("cannot tell: 2 of 2 host pairs could not be followed; "
                                   "192.0.2.1 to 192.0.2.3: Not delivered:")
    assert said in got["words"]


def test_an_unreadable_kept_reads_file_is_kept_aside_once_and_rebuilt(networks, caplog):  # noqa: F811
    """Review 3: the kept reads are a single-writer cache: an unreadable file is kept aside
    once, said once, and rebuilt by the pass, never refused at every pass."""
    import glob
    import logging
    import os

    path = LF._reads_path(NET)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"connections": {"lab": ')                  # a write cut short
    caplog.set_level(logging.WARNING, logger=LF.log.name)
    outs = [LF.keep_pass(NET, _pass_ports(_iso(_epoch(PRE_AT) + n)), cached=_pre(),
                         now=_epoch(PRE_AT) + 5 + n) for n in (0, 10, 20)]
    assert [bool(o["rebuilt"]) for o in outs] == [True, False, False]
    assert len(glob.glob(path + ".corrupt-*")) == 1
    assert [r["read_at"] for r in LF._kept(NET)["connections"]["lab"]["reads"]] == [PRE_AT]
    assert len([r for r in caplog.records if "kept aside and rebuilt" in r.getMessage()]) == 1


def test_a_pass_that_reads_nothing_new_writes_nothing_and_builds_no_fabric(
        networks, monkeypatch):  # noqa: F811
    """Review 4: the file is replaced only when a kept read or a port state changes; a pass
    that read the same port states only stamps the file's time, which `kept_ports` reads; the
    fabric is built only for a new read."""
    from modules import filestore
    from modules.sdn import trace

    writes, fabrics = [], []
    real_write, real_fabric = filestore.write_atomic, trace.fabric
    monkeypatch.setattr(filestore, "write_atomic",
                        lambda *a, **k: (writes.append(1), real_write(*a, **k))[1])
    monkeypatch.setattr(trace, "fabric", lambda *a, **k: (fabrics.append(1),
                                                          real_fabric(*a, **k))[1])
    pre, t0 = _pre(), _epoch(PRE_AT)

    def keep(n, **ports):
        writes.clear(), fabrics.clear()
        LF.keep_pass(NET, _pass_ports(_iso(t0 + n), **ports), cached=pre, now=t0 + 5 + n)
        return len(writes), len(fabrics), LF.kept_ports(NET, "lab")
    assert keep(0)[:2] == (1, 1)
    same = keep(10)
    assert same[:2] == (0, 0) and same[2]["at"] == _iso(t0 + 10)
    down = keep(20, down={(1, 2)})
    assert down[:2] == (1, 0) and down[2]["at"] == _iso(t0 + 20)
    assert LF._port_state(down[2], {"dpid": 1, "port_no": 2})[0] == "link_down"


def test_an_auto_card_with_no_before_is_final_at_once_and_never_called_not_rerouted(
        networks, monkeypatch):  # noqa: F811
    """Review 5: no read from before the failure is final at its first verify, its words saying
    why; AUTO stops verifying it, and its deadline never calls it not rerouted. Any other answer
    that is not a reroute is, past the deadline, "not verified as rerouted"."""
    from tests.test_sdn_modes_loop import mark_lab
    mark_lab(NET)
    MD.turn_on(NET, actor="admin@example.com", actor_verified="access", reason="lab 9 run",
               until=time.time() + 600, allowed_risk="low")
    said, line = _lines()
    t0 = time.time()
    after = _at(_store(_rerouted, moved=True), _iso(t0 - 5))
    d = dict(_detection(at=_iso(t0 - 10)), network=NET)
    LF.step(NET, [d], [], now=t0, line=line, cached=after)
    LF.step(NET, [], [], now=t0 + LF.VERIFY_WINDOW_S + 1, line=line, cached=after)
    (row,) = LF.open_rows(NET)["rows"]
    v = row["verify"]
    assert (row["mode"], row["verifies"], v["outcome"], v["final"]) == (
        "auto", 1, "cannot_tell", True), v
    assert v["words"].startswith("cannot tell: no host pair could be counted: none of the 1 "
                                 "read(s) of lab's flow tables the loop kept") \
        and "not rerouted" not in v["words"], v["words"]
    LF.close(NET, row["id"], "dismissed", actor="op@example.com", why="next case")
    monkeypatch.setattr(LF, "verify", _verdicts(["cannot_tell"] * 2))
    LF.step(NET, [dict(d, key="lk2")], [], now=t0, line=line)
    LF.step(NET, [], [], now=t0 + LF.VERIFY_WINDOW_S + 1, line=line)
    (row,) = LF.open_rows(NET)["rows"]
    assert row["verify"]["final"] and row["verify"]["words"].endswith(
        f"; not verified as rerouted within {LF.VERIFY_WINDOW_S} s of the failure: a person "
        "decides (nothing was sent, so nothing is rolled back)")


def test_a_pair_the_read_before_could_not_trace_names_why(networks):  # noqa: F811
    """Review 6: a pair not traced before the failure names the true reason: its host was not
    listed then, or its port was down then; never "traced 2 of its 2 countable pairs"."""
    before = _before(_pre(macs=(H1, H2, H3)), _pass_ports(down={(1, 2)}))
    got = LF.verify("Lab", _detection(before=before), now=NOW, ports=_ports_at(),
                    cached=_store(lambda t: _rerouted(t, macs=ALL4), moved=True))
    words = {(p["source"], p["destination"]): p["words"] for p in got["pairs"]
             if p["state"] == "excluded"}
    assert words[("192.0.2.4", "192.0.2.1")] == (
        "not traced before the failure: the controller did not list 192.0.2.4 "
        f"(00:00:00:00:00:04) with an address in the read at {PRE_AT}")
    assert words[("192.0.2.2", "192.0.2.1")] == (
        "not traced before the failure: then 192.0.2.2's port 0000000000000001 port 2 (s1-eth2) "
        f"reports its link down (LINK_DOWN), as the loop read it at {PRE_AT}")
    assert not any("countable pairs" in w for w in words.values())


@pytest.mark.usefixtures("reader_stores_in_tmp")
def test_a_press_on_a_card_with_no_before_reads_nothing_again(networks):  # noqa: F811
    """Review 7: a stored read older than the failure, on a card with no read from before it:
    the answer can only be cannot tell, so the flow tables are not read again for it."""
    now = time.time()
    _stored(_value_at(_store(_rerouted, moved=True), _iso(now - 20)))
    d = dict(_detection(at=_iso(now - 10)), network=NET)
    got = LF.verify_now(NET, d, read_again=lambda *a: pytest.fail("read again"))
    assert (got["outcome"], got["final"]) == ("cannot_tell", True)
    assert got["words"] == f"cannot tell: no host pair could be counted: {LF.NO_BEFORE_WHY}"


def test_the_kept_reads_hold_only_the_networks_connections(networks):  # noqa: F811
    """Review 8: a connection the network no longer has is dropped at the next pass, and a
    controller whose read is not current makes no entry."""
    two = _pass_ports()
    two["controllers"].append(dict(two["controllers"][0], connection="gone-ctl"))
    LF.keep_pass(NET, two, cached=_pre(), now=_epoch(PRE_AT) + 5)
    assert set(LF._kept(NET)["connections"]) == {"lab", "gone-ctl"}
    LF.keep_pass(NET, _pass_ports(), cached=_pre(), now=_epoch(PRE_AT) + 15)
    assert set(LF._kept(NET)["connections"]) == {"lab"}
    LF.keep_pass("Branch", None, cached=_pre(), now=_epoch(PRE_AT) + 3600)    # read late
    assert LF._kept("Branch")["connections"] == {}


# ───────────────────────────────────────────────────────────────────────────── the modes

def _lines():
    said = []
    return said, (lambda step, words, **kw: said.append((step, words)))


def _verdicts(outcomes):
    seq = iter(outcomes)

    def verify(network, d, *, cached=None, now=None):
        o = next(seq)
        return {"outcome": o, "words": f"planted {o}", "pairs": [], "checked": 1, "total": 1,
                "read_at": "", "final": o in LF.FINAL}
    return verify


def test_hitl_keeps_a_card_for_a_person_and_verifies_nothing(networks, monkeypatch):  # noqa: F811
    monkeypatch.setattr(LF, "verify", lambda *a, **k: pytest.fail("HITL verified"))
    said, line = _lines()
    got = LF.step(NET, [dict(_detection(), network=NET)], [], now=1_790_000_000.0, line=line)
    (row,) = LF.open_rows(NET)["rows"]
    assert got["opened"] == [row["id"]] and row["mode"] == "hitl" and row["verify"] is None
    assert said[0][1].endswith(f"Awaiting a person's confirm ({row['id']}): {row['why']}")
    LF.step(NET, [], [], now=1_790_000_010.0, line=line)
    assert LF.open_rows(NET)["rows"][0]["verifies"] == 0


def test_auto_verifies_until_rerouted_then_stops_and_restored_closes_it(networks,  # noqa: F811
                                                                         monkeypatch):
    from tests.test_sdn_modes_loop import mark_lab
    import time
    mark_lab(NET)
    MD.turn_on(NET, actor="admin@example.com", actor_verified="access", reason="lab 9 run",
               until=time.time() + 600, allowed_risk="low")
    monkeypatch.setattr(LF, "verify", _verdicts(["pending", "rerouted"]))
    said, line = _lines()
    t0 = time.time()
    LF.step(NET, [dict(_detection(), network=NET)], [], now=t0, line=line)
    LF.step(NET, [], [], now=t0 + 10, line=line)
    LF.step(NET, [], [], now=t0 + 20, line=line)
    (row,) = LF.open_rows(NET)["rows"]
    assert row["mode"] == "auto" and row["verifies"] == 2
    assert (row["verify"]["outcome"], row["verify"]["actor"]) == ("rerouted", "Mercury (AUTO)")
    assert [w for s, w in said if "AUTO verify" in w][-1].endswith("planted rerouted")
    LF.step(NET, [], ["lk1"], now=t0 + 30, line=line)
    assert LF.open_rows(NET)["rows"] == []
    assert said[-1][1].endswith(f"restored: its card {row['id']} is closed")


def test_auto_leaves_a_reroute_it_never_saw_to_a_person_after_its_deadline(
        networks, monkeypatch):  # noqa: F811
    from tests.test_sdn_modes_loop import mark_lab
    import time
    mark_lab(NET)
    MD.turn_on(NET, actor="admin@example.com", actor_verified="access", reason="lab 9 run",
               until=time.time() + 600, allowed_risk="low")
    monkeypatch.setattr(LF, "verify", _verdicts(["not_rerouted"] * 3))
    said, line = _lines()
    t0 = time.time()
    LF.step(NET, [dict(_detection(), network=NET)], [], now=t0, line=line)
    LF.step(NET, [], [], now=t0 + 10, line=line)
    LF.step(NET, [], [], now=t0 + LF.VERIFY_WINDOW_S + 1, line=line)
    (row,) = LF.open_rows(NET)["rows"]
    assert row["verify"]["final"] and row["verify"]["outcome"] == "not_rerouted"
    assert row["verify"]["words"].endswith(
        f"not rerouted within {LF.VERIFY_WINDOW_S} s of the failure: a person decides "
        "(nothing was sent, so nothing is rolled back)")
    LF.step(NET, [], [], now=t0 + LF.VERIFY_WINDOW_S + 20, line=line)
    assert LF.open_rows(NET)["rows"][0]["verifies"] == 2


def test_the_loop_answers_a_link_down_with_its_card_and_no_ai_call(networks,  # noqa: F811
                                                                    monkeypatch):
    monkeypatch.setattr(LP, "classify", lambda *a, **k: pytest.fail("a link down classified"))
    d = dict(_detection(), network=NET, key="lk1", title="SDN link down", targets=[],
             source=None)
    out = LP.run_pass(NET, collect=lambda: {"network": NET, "summary": {"switches": 2},
                                            "state": "ok"},
                      observe=lambda n, c: {"ok": True, "fired": ["lk1"], "resolved": [],
                                            "detections": [d]},
                      now=lambda: 1_790_000_000.0, driver=lambda n, c: {"ok": False})
    assert out["ok"] and out["proposed"] == [] and len(out["links"]["opened"]) == 1
    assert LP.awaiting(NET)["rows"] == []
    assert [l["step"] for l in out["lines"]] == ["read", "detect", "respond"]


@pytest.fixture
def client(networks, monkeypatch):  # noqa: F811
    import app as A
    return A.app.test_client()


def test_responses_draws_the_card_and_its_verify_and_dismiss_act(client, monkeypatch):
    """SDN › Responses (board F): the card drawn with its hosts and mode; Verify the reroute
    pressed runs the verify and keeps its outcome as the person's, drawn on the card; Dismiss
    without a reason is refused, with one the card is gone."""
    from html import unescape

    d = dict(_detection(), network=NET, affected=[
        {"address": "198.51.100.11", "mac": "02:00:00:00:00:01", "dpid_hex": OVS3,
         "port_no": 1},
        {"address": "2001:db8:9::2", "mac": "02:00:00:00:00:02", "dpid_hex": OVS4,
         "port_no": 1}])
    row = LF.open_down(NET, d, mode="hitl", why="HITL: the default")
    page = unescape(client.get(f"/v2/sdn/responses?list={NET}").get_data(as_text=True))
    # Premise corrected (C3543, "a title is a summary of at most 70 characters": with both
    # port names the heading ran to 75 on the walk): the heading names each end's switch and
    # port number; the detection's words are drawn under it (the detector's own words name
    # the ports, `link_words`).
    assert ('>Link down: 0000000000000001 port 3 to 0000000000000002 port 3</h3>' in page)
    assert "link 0000000000000001 port 3 to 0000000000000002 port 3 is down" in page
    assert "198.51.100.11" in page and "2001:db8:9::2" in page and "awaiting a person" in page
    # C3010: each switch said by NetBox's name where it holds its datapath id, the id on hover;
    # one NetBox does not hold is said by its id.
    assert f'on <span title="{OVS3}">{OVS3}</span> port 1' in page
    from modules.sdn import known
    monkeypatch.setattr(known, "names_for", lambda network: {1: "edge-1", 3: "edge-3"})
    page = unescape(client.get(f"/v2/sdn/responses?list={NET}").get_data(as_text=True))
    assert ('title="0000000000000001 port 3 to 0000000000000002 port 3">Link down: edge-1 port 3 '
            'to 0000000000000002 port 3</h3>') in page
    assert f'on <span title="{OVS3}">edge-3</span> port 1' in page
    assert f'on <span title="{OVS4}">{OVS4}</span> port 1' in page
    monkeypatch.setattr(LF, "verify", lambda network, det, **kw: {
        "outcome": "rerouted", "final": True, "words": "rerouted: all 2 host pairs delivered",
        "pairs": [{"source": "198.51.100.11", "destination": "198.51.100.12",
                   "state": "delivered", "words": "Delivered: x"}], "checked": 1, "total": 2,
        "read_at": ""})
    r = client.post(f"/v2/sdn/link/{row['id']}/verify", data={"list": NET})
    assert r.status_code == 200
    (kept,) = LF.open_rows(NET)["rows"]
    assert kept["verify"]["outcome"] == "rerouted" and kept["verify"]["actor"]
    drawn = unescape(r.get_data(as_text=True))
    assert "rerouted: all 2 host pairs delivered" in drawn and "Each host pair traced (1 of 2)" \
        in drawn and "rerouted, verified" in drawn
    assert client.post(f"/v2/sdn/link/{row['id']}/dismiss",
                       data={"list": NET, "reason": " "}).status_code == 409
    r = client.post(f"/v2/sdn/link/{row['id']}/dismiss",
                    data={"list": NET, "reason": "the cable is moved"})
    assert r.status_code == 200 and LF.open_rows(NET)["rows"] == []
    assert "Link failures" not in r.get_data(as_text=True)


# ───────────────────────────── a press on a stored read older than the failure (2026-11-20)
#
# The operator's report from the Lab 9 hardware, 2026-11-20: a card's Verify the reroute sat on
# "verifying" until it was pressed a second time, because the SDN reader's stored read (every
# 30 s) predated the failure. These run the press through the real route and the reader's own
# run (`reader_job.request_run`, its store written under the temporary data folder); only the
# reader's `read` is a test's, answering the captures above with the read's time moved.

def _value_at(store, read_at):
    """The reader's value in *store* (`cached`'s) as read at *read_at* (its topology's time,
    the controller's read time the trace judges by)."""
    value = copy.deepcopy(store["doc"]["last_good"]["value"])
    for c in value["controllers"]:
        c["topology"]["read_at"] = read_at
    return value


def _reads(monkeypatch, answer):
    """The SDN reader with *answer* as its read (a value, or an exception it raises), each call
    counted. The reader's own run stores it, as its schedule would."""
    import dataclasses

    from modules.readers import sdn_controllers as R
    calls = []

    def read():
        calls.append(time.time())
        if isinstance(answer, Exception):
            raise answer
        return copy.deepcopy(answer)
    monkeypatch.setattr(R, "READER", dataclasses.replace(R.READER, read=read,
                                                         read_for=lambda _l: read()))
    return calls


def _stored(value):
    """The reader's store holding *value*, by the reader's own run."""
    import dataclasses

    from modules import reader_job
    from modules.readers import sdn_controllers as R
    reader_job.run_once(dataclasses.replace(R.READER, read=lambda: copy.deepcopy(value),
                                            per_group=(), read_for=None))


def _iso(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _drawn_words(words: str, drawn: str) -> bool:
    """Whether *drawn* holds the builder's *words* as the screen draws them: every instant in
    them through the one clock (`routes/v2.times`, e08ddfe2, C3290: "every time a person sees
    ... goes through the viewer's zone"), its ISO instant the ``<time>``'s ``datetime``, the
    words between exactly as written."""
    import re

    from routes.v2 import INSTANT_IN_WORDS

    parts, at = [], 0
    for m in INSTANT_IN_WORDS.finditer(words):
        parts.append(re.escape(words[at:m.start()]))
        parts.append(f'<time class="clock" datetime="{re.escape(m.group(0))}"[^>]*>[^<]+</time>')
        at = m.end()
    parts.append(re.escape(words[at:]))
    return re.search("".join(parts), drawn) is not None


def _pressed(client, at):
    from html import unescape

    d = _detection(at=_iso(at))
    before = _before(_at(_store(_only_h1_h3), _iso(at - 50)), network=NET, d=d)
    row = LF.open_down(NET, dict(d, network=NET, before=before), mode="hitl",
                       why="HITL: the default")
    r = client.post(f"/v2/sdn/link/{row['id']}/verify", data={"list": NET})
    (kept,) = LF.open_rows(NET)["rows"]
    return r, unescape(r.get_data(as_text=True)), kept["verify"]


@pytest.mark.usefixtures("reader_stores_in_tmp")
def test_a_press_on_a_stored_read_older_than_the_failure_reads_again_and_answers_from_it(
        client, monkeypatch):
    now = time.time()
    rerouted = _store(_rerouted, moved=True)
    _stored(_value_at(rerouted, _iso(now - 20)))
    calls = _reads(monkeypatch, _value_at(rerouted, _iso(now)))
    r, drawn, kept = _pressed(client, now - 10)
    assert r.status_code == 200 and len(calls) == 1, calls
    assert kept["outcome"] == "rerouted" and kept["read_at"] == _iso(now), kept
    assert kept["judged_on"].startswith(
        f"judged on the flow tables read again on this press at {_iso(now)}"), kept
    assert "rerouted, verified" in drawn and _drawn_words(kept["judged_on"], drawn)


@pytest.mark.usefixtures("reader_stores_in_tmp")
def test_a_press_on_a_stored_read_newer_than_the_failure_reads_nothing_again(
        client, monkeypatch):
    now = time.time()
    rerouted = _store(_rerouted, moved=True)
    _stored(_value_at(rerouted, _iso(now - 5)))
    calls = _reads(monkeypatch, AssertionError("read again on a read newer than the failure"))
    r, drawn, kept = _pressed(client, now - 10)
    assert r.status_code == 200 and calls == []
    assert kept["outcome"] == "rerouted" and kept["read_at"] == _iso(now - 5)
    assert kept.get("judged_on", "").startswith(
        f"judged on the SDN reader's stored read at {_iso(now - 5)} ("), kept
    assert f"after the failure detected at {_iso(now - 10)}" in kept["judged_on"]
    assert _drawn_words(kept["judged_on"], drawn) and not kept.get("read_error")


@pytest.mark.usefixtures("reader_stores_in_tmp")
def test_a_fresh_read_that_fails_is_said_in_place_and_the_older_read_labelled(
        client, monkeypatch):
    now = time.time()
    rerouted = _store(_rerouted, moved=True)
    _stored(_value_at(rerouted, _iso(now - 20)))
    calls = _reads(monkeypatch, ConnectionError("the controller did not answer on :8080"))
    r, drawn, kept = _pressed(client, now - 10)
    assert r.status_code == 200 and len(calls) == 1, calls
    assert kept["outcome"] == "pending" and kept["read_at"] == _iso(now - 20)
    assert kept.get("read_error", "").startswith("Couldn't read the flow tables now: ") and \
        "the controller did not answer on :8080" in kept["read_error"], kept
    assert kept["judged_on"].startswith(f"the SDN reader's stored read at {_iso(now - 20)} ("), \
        kept
    assert f"older than the failure detected at {_iso(now - 10)}" in kept["judged_on"]
    assert kept["read_error"] in drawn and _drawn_words(kept["judged_on"], drawn)
    assert "couldn't read now" in drawn and ">verifying<" not in drawn


def test_a_fresh_read_that_does_not_answer_within_its_bound_names_the_bound(
        networks, monkeypatch):  # noqa: F811
    from modules import reader_job
    calls = []
    monkeypatch.setattr(reader_job, "request_run", lambda reader, by, **kw: (
        calls.append(reader.name), {"run": "r1", "started": True})[1])
    monkeypatch.setattr(reader_job, "request_in_flight", lambda name: {"run": "r1"})
    monkeypatch.setattr(reader_job, "answer_bound", lambda name: {
        "seconds": 4, "basis": "2.5x the slowest of its last 3 run(s), 1.5 s"})
    clock = iter([0.0, 1.0, 5.0])
    got = LF.read_flows_again(NET, "op@example.com", sleep=lambda s: None,
                              clock=lambda: next(clock))
    assert calls == ["sdn-controllers"] and not got["ok"]
    assert got["why"] == ("the SDN reader's read of Default's controllers (run r1) did not "
                          "answer within 4 s (2.5x the slowest of its last 3 run(s), 1.5 s); "
                          "it is stored when it lands"), got


def test_a_card_is_dismissed_only_with_a_reason(networks):  # noqa: F811
    row = LF.open_down(NET, dict(_detection(), network=NET), mode="hitl", why="HITL")
    with pytest.raises(ValueError, match="names its reason"):
        LF.close(NET, row["id"], "dismissed", actor="op@example.com")
    LF.close(NET, row["id"], "dismissed", actor="op@example.com", why="the cable is moved")
    assert LF.open_rows(NET)["rows"] == []
