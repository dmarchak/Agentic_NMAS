"""A host on a port that is down is not drawn on Topology (the operator, 2026-12-01, Lab 9:
10.200.0.64 was unplugged from SDNGroup1AristaSW2's Ethernet19 and Topology still drew it, since
Ryu keeps a host it learned until it restarts, C2026). By the SDN loop's kept port states
(`link_failure.kept_ports`, C4402's), only when they are as recent as the topology read;
otherwise every host is drawn as the controller lists it. IPv4 and IPv6.

**The data.** A controller entry in `topology.stored`'s shape, its hosts and switch as Ryu's
topology lists them, and the kept port states in `link_failure._ports_kept`'s shape, the port
named as the Arista names it; the two link_failure reads stood in, nothing else.
"""
import pytest

from modules.sdn import link_failure as LF
from modules.sdn import topology as T

DPID = 0x1C73585257
READ_AT = "2026-12-01T19:30:00Z"


def _entry(gone_addr, kept_addr):
    return {"name": "lab9-ryu", "read_at": READ_AT, "names": {DPID: "SDNGroup1AristaSW2"},
            "switches": [{"dpid": DPID}],
            "hosts": [{"mac": "5c:26:0a:24:8e:c9", "dpid": DPID, "port_no": 19,
                       "ipv4" if "." in gone_addr else "ipv6": [gone_addr]},
                      {"mac": "5c:26:0a:24:8f:5a", "dpid": DPID, "port_no": 18,
                       "ipv4" if "." in kept_addr else "ipv6": [kept_addr]}]}


def _ports(link19):
    return {"at": READ_AT, "switches": [{"dpid": DPID, "port_desc_error": "", "port_desc": [
        {"port_no": 19, "name": "Ethernet19", "link_up": link19, "admin_up": True},
        {"port_no": 18, "name": "Ethernet18", "link_up": True, "admin_up": True}]}]}


@pytest.mark.parametrize("gone,kept", [("10.200.0.64", "10.200.0.56"),
                                       ("2001:db8::64", "2001:db8::56")], ids=["ipv4", "ipv6"])
def test_a_host_on_a_port_the_loop_read_down_is_said_and_never_drawn(monkeypatch, gone, kept):
    monkeypatch.setattr(LF, "kept_ports", lambda network, connection: _ports(False))
    c = _entry(gone, kept)
    c["down_hosts"] = T.down_hosts("lab9", c)
    hosts, orphans = T.placed(c)
    assert [h["port_no"] for h in hosts] == [18] and orphans == 0
    words = T.down_words(c)
    assert words.startswith(f"1 host on a port that is down, not drawn: {gone} on "
                            "SDNGroup1AristaSW2 port 19"), words
    assert "reports its link down" in words and READ_AT in words
    (said,) = T.said([dict(c, state="read")])
    assert said["hosts"] == 1 and said["down_words"] == words


@pytest.mark.parametrize("ports", [None, "old"], ids=["none-kept", "older-than-the-read"])
def test_without_current_port_states_every_host_is_drawn(monkeypatch, ports):
    kept = None if ports is None else dict(_ports(False), at="2026-12-01T19:00:00Z")
    monkeypatch.setattr(LF, "kept_ports", lambda network, connection: kept)
    c = _entry("10.200.0.64", "2001:db8::56")
    c["down_hosts"] = T.down_hosts("lab9", c)
    assert c["down_hosts"] == {} and len(T.placed(c)[0]) == 2 and T.down_words(c) == ""
