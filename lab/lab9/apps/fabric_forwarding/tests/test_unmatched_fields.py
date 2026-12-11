"""0.3.4's rule for a switch that cannot match a host's address field, over plain data (C3936,
measured 2026-11-17 in the Lab 9 hardware session: both Aristas refuse every flow matching
`ipv6_dst` with type 4 code 0, OFPET_BAD_MATCH, and take `ipv4_dst`; the app sent the refused
flow again on every reconcile and its /health failed from the moment an IPv6 host was learned).
The refusal names the flow it answers by the xid the app kept with what it carried; a
BAD_MATCH on a flow matching one address field marks that field unmatched on the switch, and
the switch is sent no flow matching it again. Python 3.5 and Mercury's alike.
"""

import fabric_logic as L

ARISTA, PROCURVE = 122194252375, 56295116374350528
V6 = (0, L.PRIORITY[L.TRANSIT], (("eth_type", L.ETH_IPV6), ("ipv6_dst", "fe80::1")))
V4 = (0, L.PRIORITY[L.TRANSIT], (("eth_type", L.ETH_IPV4), ("ipv4_dst", "192.0.2.10")))
ARP_KEY = (0, L.PRIORITY[L.ARP], (("eth_type", L.ETH_ARP),))


def test_an_own_message_keeps_what_it_carried_until_it_is_forgotten():
    own = L.OwnRequests(kept=2)
    own.sent(ARISTA, 7, V6)
    own.sent(ARISTA, 8)
    assert own.what(ARISTA, 7) == V6
    assert own.what(ARISTA, 8) is None           # sent, carrying nothing kept
    assert own.what(ARISTA, 9) is None           # another sender's
    assert own.what(PROCURVE, 7) is None         # the same xid on another switch
    own.sent(ARISTA, 9, V4)                      # 7 falls out of the newest two
    assert own.what(ARISTA, 7) is None and (ARISTA, 7) not in own.carried
    own.forget(ARISTA)
    assert own.what(ARISTA, 9) is None and own.carried == {}


def test_a_bad_match_on_a_flow_matching_one_address_field_names_that_field():
    assert L.refused_field(L.BAD_MATCH, V6) == "ipv6_dst"
    assert L.refused_field(L.BAD_MATCH, V4) == "ipv4_dst"


def test_any_other_refusal_or_message_names_none_and_stays_a_problem():
    assert L.refused_field(5, V6) is None        # OFPET_FLOW_MOD_FAILED: a refusal
    assert L.refused_field(L.BAD_MATCH, ARP_KEY) is None   # no address field in it
    assert L.refused_field(L.BAD_MATCH, None) is None      # not a flow the app kept


def test_a_switch_that_cannot_match_a_field_is_sent_no_flow_matching_it():
    flows = {V6: "transit", V4: "transit", ARP_KEY: "arp"}
    assert L.without_fields(flows, {"ipv6_dst": "words"}) == {V4: "transit", ARP_KEY: "arp"}
    assert L.without_fields(flows, {}) == flows


def test_the_words_say_where_that_traffic_goes():
    words = L.unmatched_words("ipv6_dst", 4, 0)
    assert words.startswith("it refused a match on ipv6_dst (type 4 code 0)")
    assert "goes by the controller" in words
