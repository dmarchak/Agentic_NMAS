"""0.1.2's two rules over plain data (2026-11-17, the Lab 9 hardware session: switch_quirks
1.0.1's deploy missed its /health on errors that were not its own, and this app had the same
handler; and 0.1.1 read only its own cookie, so its ADD would have replaced another owner's
flow on the same key):

- another owner's flow on a key the app wants is IN PLACE when it does exactly what the app
  would install, and a CONFLICT left as it is when it does anything else, cookie 0 included:
  the app never sends an ADD over it;
- an OpenFlow error is the app's only when it answers a request the app sent (its xid).
Python 3.5 and Mercury's alike.
"""

import blacklist_logic as L

ARISTA, PROCURVE = 122194252375, 56295116374350528
WANT = L.desired_flows(0, [1])
KEY = sorted(WANT)[0]


def test_another_owners_flow_doing_what_the_app_would_install_is_in_place_and_not_sent():
    diff = L.difference(WANT, {}, {KEY: ((L.CONTROLLER,), 0x0)})
    assert KEY not in [a[0] for a in diff["add"]] and diff["conflicts"] == []
    assert diff["in_place"] == ["table %d priority %d %s is in place, held by another owner "
                                "(cookie 0x0) with the same actions" % (KEY[0], KEY[1],
                                                                       dict(KEY[2]))]
    assert len(diff["add"]) == len(WANT) - 1     # the app's other keys still go


def test_a_cookie_0_flow_doing_anything_else_is_a_conflict_and_no_add_replaces_it():
    diff = L.difference(WANT, {}, {KEY: ((("OTHER", "OFPActionOutput"),), 0x0)})
    assert KEY not in [a[0] for a in diff["add"]] and diff["in_place"] == []
    assert diff["conflicts"] == ["table %d priority %d %s is held by another owner (cookie "
                                 "0x0): left as it is" % (KEY[0], KEY[1], dict(KEY[2]))]


def test_without_other_owners_the_answer_keeps_its_shape():
    assert L.difference(WANT, dict(WANT)) == {"add": [], "delete": []}
    assert L.difference(WANT, dict(WANT), {}) == {"add": [], "delete": [], "conflicts": [],
                                                  "in_place": []}


def test_an_error_is_the_apps_only_when_it_answers_a_request_the_app_sent():
    own = L.OwnRequests(kept=3)
    own.sent(ARISTA, 41)
    assert own.ours(ARISTA, 41)
    assert not own.ours(ARISTA, 42)              # Mercury's meter read through Ryu's REST
    assert not own.ours(PROCURVE, 41)
    for xid in (50, 51, 52):
        own.sent(ARISTA, xid)
    assert not own.ours(ARISTA, 41)
    own.forget(ARISTA)
    assert not own.ours(ARISTA, 52)
    own.sent(ARISTA, None)
    assert not own.ours(ARISTA, None)
