"""1.0.2's two rules over plain data (2026-11-17, the Lab 9 hardware session: 1.0.1's deploy
missed its /health and was rolled back):

- another owner's flow on a key the app wants is IN PLACE when it does exactly what the app
  would install (the ProCurve's own Standard Match miss, table 100 priority 0 goto 200 under
  cookie 0, read from Ryu's REST), and a CONFLICT left as it is when it does anything else,
  cookie 0 included: the app never takes a flow over;
- an OpenFlow error is the app's only when it answers a request the app sent (its xid): an
  Arista refused Mercury's meter reads with type 1 code 2 (BAD_MULTIPART) ten times each, and
  1.0.1 booked them as its own refusals; its own flow read refused falls back to its compiled
  tables, healthy where they need no flow.
Python 3.5 and Mercury's alike.
"""

import quirks_logic as L

PROCURVE, ARISTA = 56295116374350528, 122194252375
PROCURVE_TABLES = {"forward_table": 100, "punt_table": 200, "meter_table": 100}
ZERO = {"forward_table": 0, "punt_table": 0, "meter_table": 0}
LLDP_MATCH = (("eth_type", L.ETH_LLDP),)


def _procurve_flows(miss_actions, miss_cookie):
    """The ProCurve's flows as Ryu read them on 2026-11-17 (its own table-0 and table-200
    defaults left out: the app wants no key there), with table 100's miss as given."""
    return [(100, 0, (), miss_actions, miss_cookie),
            (200, L.LLDP_PRIORITY, LLDP_MATCH, (L.CONTROLLER,), L.cookie(L.LLDP))]


def test_the_switchs_own_miss_doing_what_the_app_would_install_is_in_place():
    desired, problems = L.desired_flows(PROCURVE_TABLES, 0x04)
    assert problems == []
    diff = L.difference(desired, _procurve_flows((("GOTO", 200),), 0x0))
    assert diff["add"] == [] and diff["delete"] == [] and diff["conflicts"] == []
    assert diff["in_place"] == ["table 100 priority 0 {} is in place, held by another owner "
                                "(cookie 0x0) with the same actions"]


def test_a_cookie_0_flow_doing_anything_else_is_a_conflict_never_taken_over():
    desired, _ = L.desired_flows(PROCURVE_TABLES, 0x04)
    diff = L.difference(desired, _procurve_flows((L.CONTROLLER,), 0x0))
    assert diff["add"] == [] and diff["in_place"] == []
    assert diff["conflicts"] == ["table 100 priority 0 {} is held by another owner (cookie "
                                 "0x0): left as it is"]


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
    own.sent(ARISTA, None)                       # a message never sent has no xid
    assert not own.ours(ARISTA, None)


def test_its_own_flow_read_refused_falls_back_to_its_compiled_tables():
    assert L.read_refused(ZERO, 0x04, "type 1 code 2") == []
    assert L.read_refused(PROCURVE_TABLES, 0x04, "type 1 code 2") == [
        "its flows could not be read (it refused the read: type 1 code 2), so none of its 2 "
        "pipeline flows was installed"]
    assert L.read_refused(None, 0x04, "type 1 code 2") == []


def test_health_says_another_senders_errors_and_flows_in_place_and_stays_ok():
    config = L.parse_config({"switches": {str(ARISTA): ZERO, str(PROCURVE): PROCURVE_TABLES}})[0]
    got = L.health(config, "", [ARISTA, PROCURVE], {ARISTA, PROCURVE}, {}, {},
                   {ARISTA: 10, PROCURVE: 0}, {PROCURVE: ["table 100 priority 0 {} is in place"]})
    assert got["ok"] is True and got["problems"] == []
    assert got["foreign_errors"] == {str(ARISTA): 10}
    assert got["in_place"] == {str(PROCURVE): ["table 100 priority 0 {} is in place"]}
    own = L.health(config, "", [ARISTA], {ARISTA}, {}, {ARISTA: ["type 5 code 0"]})
    assert own["ok"] is False and own["problems"] == ["switch %d refused: type 5 code 0" % ARISTA]
