"""0.3.2's two rules over plain data (2026-11-17, the Lab 9 hardware session: switch_quirks
1.0.1's deploy missed its /health on errors that were not its own, and this app had the same
handler):

- another owner's flow on a key the app wants is IN PLACE when it does exactly what the app
  would install, and a CONFLICT left as it is when it does anything else, cookie 0 included:
  the app never takes a flow over;
- an OpenFlow error is the app's only when it answers a request the app sent (its xid): an
  Arista refused Mercury's own meter reads with type 1 code 2 (BAD_MULTIPART).
Python 3.5 and Mercury's alike.
"""

import fabric_logic as L

ARISTA, PROCURVE = 122194252375, 56295116374350528
ARP_KEY = (0, L.PRIORITY[L.ARP], (("eth_type", L.ETH_ARP),))
DESIRED = {ARP_KEY: ((L.CONTROLLER,), L.cookie(L.ARP))}


def test_another_owners_flow_doing_what_the_app_would_install_is_in_place():
    diff = L.difference(DESIRED, [ARP_KEY + ((L.CONTROLLER,), 0x0)])
    assert diff["add"] == [] and diff["conflicts"] == [] and diff["delete"] == []
    assert diff["in_place"] == ["table 0 priority 10 match {'eth_type': %d} is in place, held "
                                "by cookie 0x0, another owner's, with the same actions"
                                % L.ETH_ARP]


def test_a_cookie_0_flow_doing_anything_else_is_a_conflict_never_taken_over():
    diff = L.difference(DESIRED, [ARP_KEY + ((("OUTPUT", 9),), 0x0)])
    assert diff["add"] == [] and diff["in_place"] == []
    assert diff["conflicts"] == ["table 0 priority 10 match {'eth_type': %d} is held by cookie "
                                 "0x0, another owner's: not overwritten" % L.ETH_ARP]


def test_its_own_flow_as_desired_is_kept_and_a_missing_one_added():
    assert L.difference(DESIRED, [ARP_KEY + DESIRED[ARP_KEY]])["kept"] == 1
    assert L.difference(DESIRED, [])["add"] == [(ARP_KEY,) + DESIRED[ARP_KEY]]


def test_an_error_is_the_apps_only_when_it_answers_a_request_the_app_sent():
    own = L.OwnRequests(kept=3)
    own.sent(ARISTA, 41)
    assert own.ours(ARISTA, 41)
    assert not own.ours(ARISTA, 42)              # Mercury's meter read through Ryu's REST
    assert not own.ours(PROCURVE, 41)            # the same xid on another switch
    for xid in (50, 51, 52):
        own.sent(ARISTA, xid)
    assert not own.ours(ARISTA, 41)              # the newest `kept` only
    own.forget(ARISTA)
    assert not own.ours(ARISTA, 52)
    own.sent(ARISTA, None)
    assert not own.ours(ARISTA, None)
