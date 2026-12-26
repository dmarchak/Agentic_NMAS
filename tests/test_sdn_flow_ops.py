"""The flow-operation core (`modules/sdn/flow_ops.py`; PHASE8_PLAN 17.1 S8 and S16, C1912):
one path for every flow and meter Mercury adds, edits or removes.

**The data.** The switch starts with Ryu 4.34's captured flow table (tests/fixtures/sdn/ryu/
rest_with_peer.json, `/stats/flow/1`: the table-miss, L2, L4 and Mercury-range flows), read
through the real Ryu driver from `tests.sdn_fakes.FakeRyu`, which answers in Ryu's own shapes
and applies each write as the lab's Open vSwitch did (an add at an existing place replaces it,
modify-strict replaces the actions and keeps the cookie and timeouts, delete-strict by place
and cookie under the mask). Its meter features are the lab OVS's, read 2026-10-27 (max_bands 1,
DROP only; tests/fixtures/sdn/lab8/README.md).

- **The plan** reads, never writes; renders the exact requests and their undos; the hash binds
  the requests and the before-state, and moves when either does;
- **refusals before a request exists**, each naming what it compared: a match prerequisite, a
  cookie not Mercury's or already used, an add over an existing flow, a response with no hard
  timeout or one past the network's ceiling, a meter the switch's features cannot hold, a
  meter still in use, a flow not in the table, an edit of a flow not Mercury's;
- **the apply**: a moved hash sends nothing; a held switch is refused by name; a verified
  change is recorded (installed, amended, withdrawn, meter, operation); a write the switch did
  not apply fails Verify and is rolled back, read back, and nothing is recorded as installed;
  a controller's refusal mid-way rolls back what landed;
- **remove**: delete-strict with the whole cookie masked, never a wildcard; the table-miss
  flow needs its typed words; a controller-owned flow warned;
- **edit**: actions in place by modify-strict (cookie kept); a priority or timeout change is a
  delete-strict and an add in one operation, said;
- **meters**: a response's meter recorded with its expiry, removed by `expire_meters` once no
  flow points at it; the band's drop count read twice and reported.
"""
import json

import pytest

from modules.sdn import flow_intent as F
from modules.sdn import flow_ops as O
from modules.sdn.drivers.base import Connection
from modules.sdn.drivers.ryu import RyuDriver, flow_from_ryu
from tests.sdn_fakes import Clock, FakeRyu, fixture
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

BASE = "http://192.0.2.10:8080"
NET = "Default"
WITH_PEER = fixture("rest_with_peer.json")


def captured_table():
    entry = next(e for e in WITH_PEER if e["path"] == "/stats/flow/1")
    return [flow_from_ryu(1, e).as_dict() for e in json.loads(entry["body"])["1"]]


@pytest.fixture
def ctl(networks):  # noqa: F811 - the fixture
    fake = FakeRyu(BASE, flows={1: captured_table()})

    def driver(_network, name):
        return {"ok": True, "error": "", "connection": {"name": name, "own_cookies": [0]},
                "driver": RyuDriver(Connection(BASE), session=fake, clock=Clock(),
                                    sleep=lambda s: None)}

    fake.driver = driver
    return fake


def ask(*changes, response=False):
    return {"connection": "lab", "dpid": 1, "changes": list(changes), "response": response}


def drop(cookie=None, src="198.51.100.7", hard=120, priority=300):
    return {"do": "add_flow", "flow": {
        "table_id": 0, "priority": priority, "cookie": cookie or F.new_cookie(),
        "hard_timeout": hard, "match": {"eth_type": 0x0800, "ipv4_src": src}, "actions": []}}


def run(ctl, a, **kw):
    p = O.plan(NET, a, driver=ctl.driver)
    assert p["ok"], p["error"]
    return p, O.apply(NET, a, p["hash"], actor="op@example.com", actor_verified="access",
                      driver=ctl.driver, sleep=lambda s: None, **kw)


# ───────────────────────────────────────────────────────────────────────────── the plan

def test_the_plan_reads_and_writes_nothing_and_renders_each_request_and_its_undo(ctl):
    a = ask(drop())
    p = O.plan(NET, a, driver=ctl.driver)
    assert p["ok"] and ctl.writes == []
    (step,) = p["steps"]
    assert step["request"]["path"] == "/stats/flowentry/add"
    assert step["undo"]["path"] == "/stats/flowentry/delete_strict"
    body = json.loads(step["request"]["body"])
    assert body["match"] == {"eth_type": 2048, "ipv4_src": "198.51.100.7"} and body["actions"] == []
    assert json.loads(step["undo"]["body"])["cookie_mask"] == 2 ** 64 - 1
    assert O.plan(NET, a, driver=ctl.driver)["hash"] == p["hash"]


def test_the_hash_moves_when_the_flow_it_touches_moves(ctl):
    target = {"do": "remove_flow", "target": {"table_id": 0, "priority": 2, "cookie": 0,
                                              "match": {"in_port": 1, "eth_type": 2048,
                                                        "ip_proto": 6, "ipv4_src": "192.0.2.1",
                                                        "ipv4_dst": "192.0.2.2",
                                                        "tcp_dst": 22}}}
    before = O.plan(NET, ask(target), driver=ctl.driver)["hash"]
    hit = next(f for f in ctl.table[1] if f["match"].get("tcp_dst") == 22)
    hit["actions"] = [{"type": "OUTPUT", "port": 3}]
    assert O.plan(NET, ask(target), driver=ctl.driver)["hash"] != before


@pytest.mark.parametrize("change,words", [
    ({"do": "add_flow", "flow": {"priority": 10, "cookie": F.mercury_cookie(9), "actions": [],
                                 "match": {"eth_type": 0x0800, "tcp_dst": 22}}},
     "tcp_dst needs ip_proto 6"),
    ({"do": "add_flow", "flow": {"priority": 10, "cookie": 7, "actions": [],
                                 "match": {"in_port": 1}}},
     "carries Mercury's cookie, and 0x0000000000000007 is not one"),
    ({"do": "add_flow", "flow": {"priority": 100, "cookie": F.mercury_cookie(9), "actions": [],
                                 "match": {"eth_type": 2048, "ipv4_src": "192.0.2.0/24"}}},
     "the switch already holds a flow at table 0, priority 100 with this match"),
    ({"do": "add_flow", "flow": {"priority": 10, "cookie": F.mercury_cookie(9),
                                 "match": {"in_port": 1},
                                 "actions": [{"type": "METER", "meter_id": 7}]}},
     "the flow points at meter 7, and switch 1 holds meters"),
    ({"do": "remove_flow", "target": {"priority": 7, "match": {"in_port": 9}, "cookie": 0}},
     "no flow at table 0, priority 7, match in_port=9, cookie 0x0000000000000000"),
    ({"do": "add_meter", "meter": {"meter_id": 2, "flags": ["KBPS"],
                                   "bands": [{"type": "DSCP_REMARK", "rate": 10,
                                              "prec_level": 1}]}},
     "the switch's meter bands are ['DROP'], not DSCP_REMARK"),
    ({"do": "add_meter", "meter": {"meter_id": 2, "flags": ["KBPS"],
                                   "bands": [{"type": "DROP", "rate": 10},
                                             {"type": "DROP", "rate": 20}]}},
     "the meter has 2 bands and the switch allows 1 (max_bands)"),
    ({"do": "remove_meter", "meter_id": 1},
     "switch 1 holds meters none, not 1"),
    # The capture's flow at priority 90 points at METER:1 with no meter 1 on the switch.
    ({"do": "add_meter", "meter": {"meter_id": 1, "flags": ["KBPS"],
                                   "bands": [{"type": "DROP", "rate": 10}]}},
     "a flow already points at meter 1 on switch 1"),
])
def test_a_refusal_comes_before_any_request_naming_what_it_compared(ctl, change, words):
    p = O.plan(NET, ask(change), driver=ctl.driver)
    assert not p["ok"] and words in p["error"], p["error"]
    assert ctl.writes == []


@pytest.mark.parametrize("hard,words", [
    (0, "a response's flow carries a hard timeout from 1 to 3600 s"),
    (3601, "from 1 to 3600 s (the network's sdn_response_max_seconds), not 3601")])
def test_a_response_flow_carries_a_hard_timeout_within_the_network_s_ceiling(ctl, hard, words):
    p = O.plan(NET, ask(drop(hard=hard), response=True), driver=ctl.driver)
    assert not p["ok"] and words in p["error"]


def test_a_meter_in_use_is_not_removed(ctl):
    ctl.meter[1][1] = {"meter_id": 1, "flags": ["KBPS"], "bands": [{"type": "DROP",
                                                                   "rate": 1000}]}
    p = O.plan(NET, ask({"do": "remove_meter", "meter_id": 1}), driver=ctl.driver)
    assert not p["ok"] and "1 flow(s) still point at meter 1" in p["error"]


# ───────────────────────────────────────────────────────────────────────────── the apply

def test_a_moved_hash_sends_nothing_naming_both_hashes(ctl):
    a = ask(drop())
    p = O.plan(NET, a, driver=ctl.driver)
    out = O.apply(NET, a, "0" * 64, actor="op@example.com", actor_verified="access",
                  driver=ctl.driver)
    assert out["outcome"] == "refused" and out["at"] == "hash"
    assert "000000000000" in out["error"] and p["hash"][:12] in out["error"]
    assert ctl.writes == []


def _team_flow(priority, src, cookie=0x51):
    return {"table_id": 0, "priority": priority, "cookie": cookie, "idle_timeout": 0,
            "hard_timeout": 0, "match": {"eth_type": 0x0800, "ipv4_src": src},
            "actions": [{"type": "OUTPUT", "port": 2}]}


def test_c4175_a_flow_the_add_would_shadow_added_after_the_preview_refuses_the_confirm(ctl):
    """C4175: an add touches no flow, so its hash bound no flow, and a team's flow added
    between the preview and the Send that the add meets at or under its priority was shadowed
    for the add's life unrefused. Each flow the add meets is bound: such a flow moves the hash
    and the confirm sends nothing; one it cannot meet, or one above it, moves nothing."""
    a = ask(drop(src="198.51.100.7", priority=300))
    p = O.plan(NET, a, driver=ctl.driver)
    assert p["ok"], p["error"]
    ctl.table[1].append(_team_flow(900, "198.51.100.0/24", cookie=0x52))   # above the add
    ctl.table[1].append(_team_flow(250, "203.0.113.0/24", cookie=0x53))    # disjoint
    assert O.plan(NET, a, driver=ctl.driver)["hash"] == p["hash"]
    ctl.table[1].append(_team_flow(300, "198.51.100.0/24"))                # shadowed by it
    assert O.plan(NET, a, driver=ctl.driver)["hash"] != p["hash"]
    out = O.apply(NET, a, p["hash"], actor="op@example.com", actor_verified="access",
                  driver=ctl.driver, sleep=lambda s: None)
    assert out["outcome"] == "refused" and out["at"] == "hash", out
    assert "the switch's table or the requests moved since the preview" in out["error"]
    assert ctl.writes == []


def test_c3099_every_caller_says_how_its_actor_was_established(ctl):
    """C3099: `actor_verified` has no default on the apply or a policy's confirm, so a caller
    that leaves it unsaid fails at the call and nothing is sent. Refusing an unverified one
    waits on the kit's identity exception (C3024)."""
    import inspect

    from modules.sdn import policy_intent as PI
    for fn in (O.apply, PI.confirm):
        param = inspect.signature(fn).parameters["actor_verified"]
        assert param.kind is inspect.Parameter.KEYWORD_ONLY, fn.__name__
        assert param.default is inspect.Parameter.empty, fn.__name__
    a = ask(drop())
    p = O.plan(NET, a, driver=ctl.driver)
    with pytest.raises(TypeError, match="actor_verified"):
        O.apply(NET, a, p["hash"], actor="op@example.com", driver=ctl.driver)
    with pytest.raises(TypeError, match="actor_verified"):
        PI.confirm(NET, {}, a, p["hash"], actor="op@example.com", driver=ctl.driver)
    assert ctl.writes == []


def test_a_verified_add_is_recorded_as_installed_and_as_an_operation(ctl):
    a = ask(drop(hard=120), response=True)
    _p, out = run(ctl, a)
    assert out["outcome"] == "verified" and out["ok"]
    assert [c["state"] for c in out["verify"]["checks"]] == ["pass", "operator"]
    assert "testing traffic from the hosts is the operator's" in out["verify"]["checks"][-1]["words"]
    rows = F.read(NET)["rows"]
    assert [r["kind"] for r in rows] == ["installed", "operation"]
    assert rows[0]["hard_timeout"] == 120 and rows[1]["outcome"] == "verified"
    assert rows[1]["requests"][0]["path"] == "/stats/flowentry/add"
    assert out["counters"][0]["name"] == "drop counters"


def test_a_write_the_switch_did_not_apply_fails_verify_and_is_rolled_back(ctl):
    ctl.ignore = {"/stats/flowentry/add"}
    _p, out = run(ctl, ask(drop()))
    assert out["outcome"] == "rolled_back" and not out["ok"]
    assert "Verify failed: no flow with cookie" in out["error"]
    assert [w[0] for w in ctl.writes] == ["/stats/flowentry/add",
                                         "/stats/flowentry/delete_strict"]
    assert out["rollback"]["ok"] and out["rollback"]["read_back"][0]["state"] == "pass"
    assert [r["kind"] for r in F.read(NET)["rows"]] == ["operation"]


def test_a_refusal_mid_way_rolls_back_what_landed(ctl):
    meter = {"do": "add_meter", "meter": {"meter_id": 2, "flags": ["KBPS", "STATS"],
                                          "bands": [{"type": "DROP", "rate": 1000}]}}
    flow = drop()
    flow["flow"]["actions"] = [{"type": "METER", "meter_id": 2}, {"type": "OUTPUT", "port": 2}]
    ctl.fail = {"/stats/flowentry/add": 400}
    _p, out = run(ctl, ask(meter, flow))
    assert out["outcome"] == "rolled_back"
    assert "the controller refused request 2 of 2 (add_flow)" in out["error"]
    assert [w[0] for w in ctl.writes] == ["/stats/meterentry/add", "/stats/flowentry/add",
                                         "/stats/meterentry/delete"]
    assert ctl.meter[1] == {}


def test_a_held_switch_is_refused_by_name(ctl):
    from modules.nsot import device_ops

    a = ask(drop())
    p = O.plan(NET, a, driver=ctl.driver)
    with device_ops.hold(NET, O.hold_name("lab", 1), "sdn flows", "other@example.com"):
        import threading
        got = {}
        t = threading.Thread(target=lambda: got.update(O.apply(
            NET, a, p["hash"], actor="op@example.com", actor_verified="access",
            driver=ctl.driver)))
        t.start()
        t.join(10)
    assert got["at"] == "hold" and "other@example.com" in got["error"]
    assert ctl.writes == []


# ───────────────────────────────────────────────────────────────────────────── remove

def test_remove_is_delete_strict_by_place_and_whole_cookie(ctl):
    target = {"table_id": 0, "priority": 100, "cookie": 5567946962029772801,
              "match": {"eth_type": 2048, "ipv4_src": "192.0.2.0/255.255.255.0"}}
    p, out = run(ctl, ask({"do": "remove_flow", "target": target}))
    body = json.loads(p["steps"][0]["request"]["body"])
    assert body["cookie_mask"] == 2 ** 64 - 1 and body["priority"] == 100
    assert out["outcome"] == "verified"
    assert not any(f["cookie"] == 5567946962029772801 for f in ctl.table[1])
    assert "unauthorised flow" in p["words"][0]


def test_the_table_miss_flow_needs_its_typed_words(ctl):
    target = {"table_id": 0, "priority": 0, "cookie": 0, "match": {}}
    a = ask({"do": "remove_flow", "target": target})
    p = O.plan(NET, a, driver=ctl.driver)
    assert p["needs_typed"] == "remove table-miss"
    assert any("table-miss flow" in w for w in p["warnings"])
    assert any("reactive application may install it again" in w for w in p["warnings"])
    out = O.apply(NET, a, p["hash"], actor="op@example.com", actor_verified="access",
                  driver=ctl.driver, typed="yes")
    assert out["outcome"] == "refused" and ctl.writes == []
    out = O.apply(NET, a, p["hash"], actor="op@example.com", actor_verified="access",
                  driver=ctl.driver,
                  typed="remove table-miss", sleep=lambda s: None)
    assert out["outcome"] == "verified"


def test_removing_mercury_s_flow_withdraws_its_record(ctl):
    add = drop()
    run(ctl, ask(add))
    target = {k: add["flow"][k] for k in ("table_id", "priority", "match", "cookie")}
    _p, out = run(ctl, ask({"do": "remove_flow", "target": target}))
    assert out["outcome"] == "verified"
    assert F.intent(NET, "lab")["flows"] == []
    assert [r["kind"] for r in F.read(NET)["rows"]] == ["installed", "operation", "withdrawn",
                                                       "operation"]


# ───────────────────────────────────────────────────────────────────────────── edit

def test_an_edit_of_actions_is_modify_strict_keeping_the_cookie(ctl):
    add = drop()
    run(ctl, ask(add))
    target = {k: add["flow"][k] for k in ("table_id", "priority", "match", "cookie")}
    new = dict(add["flow"], actions=[{"type": "OUTPUT", "port": 2}], cookie=F.new_cookie())
    p, out = run(ctl, ask({"do": "edit_flow", "target": target, "flow": new}))
    assert [s["request"]["path"] for s in p["steps"]] == ["/stats/flowentry/modify_strict"]
    assert json.loads(p["steps"][0]["request"]["body"])["cookie"] == add["flow"]["cookie"]
    assert out["outcome"] == "verified"
    (rec,) = F.intent(NET, "lab")["flows"]
    assert rec["actions"] == [{"type": "OUTPUT", "port": 2}]


@pytest.mark.parametrize("field,value,why", [
    ("priority", 310, "a change of its priority"),
    ("hard_timeout", 60, "a change of its hard_timeout (OpenFlow 1.3 keeps a flow's timeouts "
                         "on a modify)")])
def test_a_place_or_timeout_change_is_a_remove_and_an_add_said(ctl, field, value, why):
    add = drop()
    run(ctl, ask(add))
    target = {k: add["flow"][k] for k in ("table_id", "priority", "match", "cookie")}
    new = dict(add["flow"], cookie=F.new_cookie(), **{field: value})
    p, out = run(ctl, ask({"do": "edit_flow", "target": target, "flow": new}))
    assert [s["request"]["path"] for s in p["steps"]] == ["/stats/flowentry/delete_strict",
                                                         "/stats/flowentry/add"]
    assert any(w.startswith(why[0].upper() + why[1:]) and "remove and an add as one action"
               in w for w in p["words"])
    assert out["outcome"] == "verified"
    (rec,) = F.intent(NET, "lab")["flows"]
    assert rec["cookie"] == new["cookie"] and rec[field] == value


def test_edit_is_for_mercury_s_own_flows(ctl):
    target = {"table_id": 0, "priority": 1, "cookie": 0,
              "match": {"in_port": 1, "eth_dst": "00:00:00:00:00:02",
                        "eth_src": "00:00:00:00:00:01"}}
    p = O.plan(NET, ask({"do": "edit_flow", "target": target,
                         "flow": {"priority": 1, "cookie": F.new_cookie(), "actions": [],
                                  "match": target["match"]}}), driver=ctl.driver)
    assert not p["ok"] and "edit is for Mercury's own recorded flows" in p["error"]


# ───────────────────────────────────────────────────────────────────────────── meters

def test_a_rate_limit_s_meter_counts_and_expires(ctl):
    meter = {"do": "add_meter", "meter": {"meter_id": 2, "flags": ["KBPS", "STATS", "BURST"],
                                          "bands": [{"type": "DROP", "rate": 1000,
                                                     "burst_size": 100}]}}
    flow = drop(hard=60)
    flow["flow"]["actions"] = [{"type": "METER", "meter_id": 2}, {"type": "OUTPUT", "port": 2}]
    reads = {"n": 0}

    def count(fake):
        reads["n"] += 1
        m = fake.meter[1].get(2)
        if m is not None:
            m["packet_in"] = m.get("packet_in", 0) + 400
            m["dropped"] = m.get("dropped", 0) + 150

    ctl.count = count
    switch_time = [1000.0]
    ctl.clock = lambda: switch_time[0]            # the switch ages the flow (C2073)
    _p, out = run(ctl, ask(meter, flow, response=True), now=lambda: 1000.0)
    assert out["outcome"] == "verified"
    (said,) = [c for c in out["counters"] if c["name"] == "meter counters"]
    assert said["dropped"] > 0 and said["words"].startswith("limiting: meter 2 dropped")
    (m,) = F.meters(NET)["meters"]
    assert m["expires_at"] == 1060.0
    # Not yet expired: kept. Past it, while the flow is still installed: kept, said why.
    assert O.expire_meters(NET, driver=ctl.driver, now=lambda: 1001.0)["removed"] == []
    kept = O.expire_meters(NET, driver=ctl.driver, now=lambda: 2000.0)
    assert kept["removed"] == [] and "still point at meter 2" in kept["kept"][0]["why"]
    # The flow expired at its hard timeout (the switch removed it, 60 s after its add, by its
    # own clock): the meter goes.
    switch_time[0] = 1060.0
    gone = O.expire_meters(NET, driver=ctl.driver, now=lambda: 2000.0)
    assert flow["flow"]["cookie"] not in {f["cookie"] for f in ctl.table[1]}, \
        "the switch removed it at its hard timeout"
    assert gone["removed"] == [2] and ctl.meter[1] == {}, gone
    assert F.meters(NET)["meters"] == []


def test_an_ipv6_source_drop_renders_eth_type_86dd(ctl):
    a = ask({"do": "add_flow", "flow": {"priority": 300, "cookie": F.new_cookie(),
                                        "hard_timeout": 60, "actions": [],
                                        "match": {"eth_type": "0x86dd",
                                                  "ipv6_src": "2001:db8::7"}}})
    p, out = run(ctl, a)
    assert json.loads(p["steps"][0]["request"]["body"])["match"] == {
        "eth_type": 34525, "ipv6_src": "2001:db8::7"}
    assert out["outcome"] == "verified"


def _metered(ctl, response):
    """Meter 2 and its flow (hard timeout 60) applied at 1000 s: ``(flow change, outcome)``."""
    meter = {"do": "add_meter", "meter": {"meter_id": 2, "flags": ["KBPS", "STATS"],
                                          "bands": [{"type": "DROP", "rate": 5000}]}}
    flow = drop(hard=60)
    flow["flow"]["actions"] = [{"type": "METER", "meter_id": 2},
                               {"type": "GOTO_TABLE", "table_id": 2}]
    _p, out = run(ctl, ask(meter, flow, response=response), now=lambda: 1000.0)
    assert out["outcome"] == "verified", out["error"]
    return flow, out


def test_the_meter_keeper_removes_a_policy_s_expired_meter_with_no_sdn_loop(ctl, monkeypatch):
    """C4150 (the Lab 9 hardware, 2026-11-20): a policy's meter outlived its flows, since the
    one cleanup ran only inside the SDN loop, and a policy needs no loop. The keeper runs it
    on every network: kept while a flow points at it, removed once the flows expired."""
    from modules import invalidation
    said = []
    monkeypatch.setattr(invalidation, "announce", lambda keys, who: said.append((keys, who)))
    flow, _out = _metered(ctl, response=False)
    kept = O.keep_meters_once([NET], driver=ctl.driver, now=lambda: 2000.0)
    assert kept[NET]["removed"] == [] and "still point at meter 2" in kept[NET]["kept"][0]["why"]
    assert said == []
    ctl.table[1] = [f for f in ctl.table[1] if f["cookie"] != flow["flow"]["cookie"]]
    gone = O.keep_meters_once([NET], driver=ctl.driver, now=lambda: 2000.0)
    assert gone[NET]["removed"] == [2] and ctl.meter[1] == {}, gone
    assert F.meters(NET)["meters"] == []
    assert said == [(["sdn"], "job:meter-keeper")]


def test_the_meter_keeper_says_a_network_that_raised_and_goes_on(ctl, monkeypatch):
    def boom(network, **kw):
        if network == "Broken":
            raise OSError("the store is locked")
        return {"ok": True, "removed": [], "kept": [], "errors": []}
    monkeypatch.setattr(O, "expire_meters", boom)
    got = O.keep_meters_once(["Broken", NET])
    assert got["Broken"]["errors"] == ["OSError: the store is locked"]
    assert got[NET]["ok"] is True


def test_the_meter_keeper_starts_with_the_app_and_not_on_import():
    import ast
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = open(os.path.join(root, "app.py"), encoding="utf-8").read()
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef) and n.name == "_start_background_daemons")
    assert "start_meter_keeper" in ast.unparse(fn)
    assert O._meter_keeper["thread"] is None             # importing app started nothing


def test_a_mercury_meter_no_flow_uses_is_removed_from_its_form(ctl):
    """C4150: SDN › Flows' Remove… on Mercury's meter no flow uses: the form's ask, previewed,
    confirmed, verified gone, and its record closed; one a flow still uses is refused."""
    from modules.sdn import flow_form
    flow, _out = _metered(ctl, response=False)
    form = {"do": "remove_meter", "connection": "lab", "dpid": "0000000000000001",
            "meter_id": "2"}
    a = flow_form.ask_from_form(form)
    assert a["changes"] == [{"do": "remove_meter", "meter_id": 2}]
    p = O.plan(NET, a, driver=ctl.driver)
    assert not p["ok"] and "still point at meter 2" in p["error"]
    ctl.table[1] = [f for f in ctl.table[1] if f["cookie"] != flow["flow"]["cookie"]]
    p, out = run(ctl, flow_form.ask_from_form(form))
    assert out["outcome"] == "verified", out["error"]
    assert ctl.meter[1] == {} and F.meters(NET)["meters"] == []
    assert "meter 2 read back gone" in " ".join(p["checks"])
    with pytest.raises(flow_form.FormRefused, match="names no meter"):
        flow_form.ask_from_form(dict(form, meter_id="two"))


ONWARD_PAIRS = {4: {"eth_type": 0x0800, "ipv4_src": "192.0.2.62", "ipv4_dst": "192.0.2.61"},
                6: {"eth_type": 0x86DD, "ipv6_src": "2001:db8::62", "ipv6_dst": "2001:db8::61"}}


def _f(priority, match, actions, cookie=0x9A00000000000001, hard=0, table=0):
    return {"table_id": table, "priority": priority, "cookie": cookie, "match": match,
            "actions": actions, "hard_timeout": hard}


@pytest.mark.parametrize("family", [4, 6], ids=["ipv4", "ipv6"])
def test_onward_takes_the_network_s_forwarding_never_a_mercury_flow_that_ends(family):
    """C4153 and the independent review of ce2318df: `onward` follows the flows that stay. A
    response's or a policy's flow (Mercury's, with a hard timeout) ends, so it is skipped; a
    person's permanent flow from SDN › Flows' editor (Mercury's cookie, hard timeout 0) is the
    network's forwarding as it stands and decides; an other-family flow meets nothing."""
    pair = ONWARD_PAIRS[family]
    miss = _f(0, {}, [{"type": "GOTO_TABLE", "table_id": 1}])
    other = _f(50, ({"eth_type": 0x86DD} if family == 4 else {"eth_type": 0x0800}),
               [{"type": "OUTPUT", "port": 9}])
    # A Mercury flow that ends and forwards (a policy's allow) is skipped; one that ends and
    # drops is a live drop, and counts (the review of bcea1999: below).
    ending = _f(20, {"eth_type": pair["eth_type"]}, [{"type": "OUTPUT", "port": 5}],
                cookie=F.new_cookie(), hard=600)
    got = O.onward([miss, other, ending], 0, 300, pair)
    assert got["ok"] and got["actions"] == [{"type": "GOTO_TABLE", "table_id": 1}], got
    editor = _f(10, {"eth_type": pair["eth_type"]}, [{"type": "OUTPUT", "port": 3}],
                cookie=F.new_cookie(), hard=0)
    got = O.onward([miss, other, ending, editor], 0, 300, pair)
    assert got["ok"] and got["actions"] == [{"type": "OUTPUT", "port": 3}], \
        "the person's permanent flow is the forwarding the pair's traffic takes"


@pytest.mark.parametrize("family", [4, 6], ids=["ipv4", "ipv6"])
def test_onward_follows_the_source_s_port_where_table_0_splits_by_in_port(family):
    """The review of ce2318df, then C4159 (the review of f7441016): a table 0 that hands each
    ingress port to the forwarding table by its own flow splits the pair's traffic by port.
    Where every flow that may take it goes to the same table as the miss, the pair goes on
    there; where they go to different places (a port's goto beside a miss to the controller),
    the pair's packets from another port (spoofed ones) would be sent where the network does
    not send them, so it is refused (``split_tables``), whatever the source's own port."""
    pair = ONWARD_PAIRS[family]
    same = [_f(100, {"in_port": 10}, [{"type": "GOTO_TABLE", "table_id": 2}]),
            _f(100, {"in_port": 3}, [{"type": "GOTO_TABLE", "table_id": 2}]),
            _f(0, {}, [{"type": "GOTO_TABLE", "table_id": 2}])]
    got = O.onward(same, 0, 300, pair, {"in_port": 10, "in_phy_port": 10})
    assert got["ok"] and got["actions"] == [{"type": "GOTO_TABLE", "table_id": 2}], got
    assert O.onward(same, 0, 300, pair)["ok"], "the same with no hint at all"
    apart = same[:2] + [_f(0, {}, [{"type": "OUTPUT", "port": "CONTROLLER"}])]
    refused = O.onward(apart, 0, 300, pair, {"in_port": 10, "in_phy_port": 10})
    assert not refused["ok"] and refused["reason"] == "split_tables", refused
    assert "sends some of it on to a later table" in refused["error"]


@pytest.mark.parametrize("family", [4, 6], ids=["ipv4", "ipv6"])
def test_onward_says_a_pair_the_flows_below_drop_in_part_or_by_the_table_s_default(family):
    """The review of 3bb37445: where the pair cannot be followed as one flow and a flow below
    that meets it drops (or meters) what it takes, part of the pair's traffic is dropped there
    already (``may_drop``), so sending the pair on would undo it; and a pair no flow takes, in
    a table with no miss entry, is dropped by the table's default (``drops``)."""
    pair = ONWARD_PAIRS[family]
    v = "ipv4" if family == 4 else "ipv6"
    proto = {"eth_type": pair["eth_type"], f"{v}_src": pair[f"{v}_src"], "ip_proto": 6,
             "tcp_dst": 22}
    whole = _f(100, {"eth_type": pair["eth_type"], f"{v}_src": pair[f"{v}_src"]}, [],
               cookie=F.new_cookie(), hard=0)
    part = _f(150, proto, [], cookie=F.new_cookie(), hard=0)
    got = O.onward([part, whole, _f(0, {}, [{"type": "GOTO_TABLE", "table_id": 2}])], 0, 300,
                   pair)
    assert not got["ok"] and got["reason"] == "may_drop", got
    assert "the flow at priority 150" in got["taker"] and "drops what it matches" in got["error"]
    alone = O.onward([part], 0, 300, pair)
    assert alone["reason"] == "may_drop", "a partial drop alone is still a drop of part of it"
    nothing = O.onward([_f(10, {"eth_type": 0x0806}, [{"type": "OUTPUT", "port": 1}])], 0, 300,
                       pair)
    assert nothing["reason"] == "drops" and "table 0's default" in nothing["taker"], nothing


@pytest.mark.parametrize("family", [4, 6], ids=["ipv4", "ipv6"])
def test_a_hint_never_hides_a_drop_the_pair_s_own_match_meets(family):
    """The review of 69e36e6c (1): the hint (the source's port, the destination's MAC) narrowed
    the packet step, so a person's anti-spoofing drop on another ingress port was passed over
    and the pair's flow, which takes every port's packets, would have undone it. A drop that
    the pair's own match meets is found before any hint is used."""
    pair = ONWARD_PAIRS[family]
    v = "ipv4" if family == 4 else "ipv6"
    spoof = _f(150, {"in_port": 3, "eth_type": pair["eth_type"], f"{v}_src": pair[f"{v}_src"]},
               [], cookie=F.new_cookie(), hard=0)
    miss = _f(0, {}, [{"type": "GOTO_TABLE", "table_id": 2}])
    got = O.onward([spoof, miss], 0, 300, pair, {"in_port": 1, "in_phy_port": 1,
                                                 "eth_dst": "02:00:00:00:00:61"})
    assert not got["ok"] and got["reason"] == "may_drop", got
    assert "the flow at priority 150" in got["taker"]
    by_mac = _f(150, {"eth_dst": "02:00:00:00:00:77"}, [])
    assert O.onward([by_mac, miss], 0, 300, pair,
                    {"eth_dst": "02:00:00:00:00:61"})["reason"] == "may_drop"


@pytest.mark.parametrize("family", [4, 6], ids=["ipv4", "ipv6"])
@pytest.mark.parametrize("actions,whole,part", [
    ([], "drops", "may_drop"),
    ([{"type": "CLEAR_ACTIONS"}], "drops", "may_drop"),
    ([{"type": "WRITE_ACTIONS", "actions": []}], "drops", "may_drop"),
    ([{"type": "METER", "meter_id": 7}, {"type": "GOTO_TABLE", "table_id": 2}], "meters",
     "may_meter"),
    ([{"type": "GROUP", "group_id": 1}], "cannot_follow", "cannot_follow"),
], ids=["no-actions", "clear-actions", "empty-write", "meter", "group"])
def test_what_a_flow_below_does_is_read_by_its_actions_never_by_an_empty_list(family, actions,
                                                                             whole, part):
    """The review of 69e36e6c (2, 4): a flow whose instructions only clear its action set, or
    write an empty one, drops what it takes; one through a meter meters it; one to a group goes
    where Mercury cannot follow. Covering the pair, or taking part of it, each is said, and the
    pair is never sent on past it."""
    pair = ONWARD_PAIRS[family]
    v = "ipv4" if family == 4 else "ipv6"
    covering = _f(100, {"eth_type": pair["eth_type"], f"{v}_src": pair[f"{v}_src"]}, actions,
                  cookie=F.new_cookie(), hard=0)
    assert O.onward([covering], 0, 300, pair)["reason"] == whole
    partial = _f(100, {"eth_type": pair["eth_type"], f"{v}_src": pair[f"{v}_src"],
                       "ip_proto": 6, "tcp_dst": 22}, actions, cookie=F.new_cookie(), hard=0)
    got = O.onward([partial, _f(0, {}, [{"type": "GOTO_TABLE", "table_id": 2}])], 0, 300, pair)
    assert got["reason"] == part and not got["ok"], got


@pytest.mark.parametrize("family", [4, 6], ids=["ipv4", "ipv6"])
def test_the_review_of_bcea1999_s_cases(family):
    """The review of bcea1999: (1) a table with no table-miss drops what no flow takes, which
    a hint on a port allow-list must not hide; (2) Mercury's own live drop of the source (a
    response with a hard timeout) holds until it ends, so a rate limit above it may not send
    its traffic on; (4) a flow shadowed by a covering flow above it takes none of the pair."""
    pair = ONWARD_PAIRS[family]
    v = "ipv4" if family == 4 else "ipv6"
    allow = _f(10, {"in_port": 1}, [{"type": "GOTO_TABLE", "table_id": 2}])
    got = O.onward([allow], 0, 300, pair, {"in_port": 1, "in_phy_port": 1})
    assert not got["ok"] and got["reason"] == "may_drop", got
    assert "table 0's default" in got["taker"]
    miss = _f(0, {}, [{"type": "GOTO_TABLE", "table_id": 2}])
    live = _f(100, {"eth_type": pair["eth_type"], f"{v}_src": pair[f"{v}_src"]}, [],
              cookie=F.new_cookie(), hard=600)
    assert O.onward([live, miss], 0, 300, pair)["reason"] == "drops", "the live drop holds"
    partial = _f(150, {"eth_dst": "02:00:00:00:00:77"}, [{"type": "OUTPUT", "port": 4}])
    covering = _f(100, {"eth_type": pair["eth_type"]}, [{"type": "GOTO_TABLE", "table_id": 2}])
    shadowed = _f(50, {"eth_type": pair["eth_type"]}, [])
    got = O.onward([partial, covering, shadowed, miss], 0, 300, pair)
    assert got["reason"] not in ("may_drop", "drops"), "the flow at 50 takes none of it"


# ─────────────────────────────────────────────────── C2601: the table the switch has for it

def _pipeline():
    """The recorded Open vSwitch's three tables with the ProCurve's measured shape (C2601):
    table 0 holds only its goto, table 1 takes IP matches and no MAC field, table 253 any."""
    from tests.fixtures.sdn import ryu_recorded as R

    tables = R.RecordedRyu(R.HARNESS).get("/stats/tablefeatures/3")["3"][:3]
    for prop in tables[0]["properties"]:
        if prop["type"] == "INSTRUCTIONS":
            prop["instruction_ids"] = [i for i in prop["instruction_ids"] if i["type"] == 1]
        if prop["type"] == "MATCH":
            prop["oxm_ids"] = []
    for prop in tables[1]["properties"]:
        if prop["type"] == "MATCH":
            prop["oxm_ids"] = [o for o in prop["oxm_ids"] if not o["type"].startswith("eth_")
                               or o["type"] == "eth_type"]
    return tables


def _forward(table_id, match, port=2):
    return {"do": "add_flow", "flow": {"table_id": table_id, "priority": 300,
                                       "cookie": F.new_cookie(), "match": match,
                                       "actions": [{"type": "OUTPUT", "port": port}]}}


IP4 = {"eth_type": 0x0800, "ipv4_src": "198.51.100.7"}
IP6 = {"eth_type": 0x86DD, "ipv6_src": "2001:db8::7"}
MAC = dict(IP4, eth_src="02:00:00:00:00:07")


@pytest.mark.parametrize("match,takes", [(IP4, 1), (IP6, 1), (MAC, 253)],
                         ids=("ipv4", "ipv6", "mac"))
def test_a_flow_its_table_cannot_hold_is_refused_naming_the_table_that_can(ctl, match, takes):
    ctl.tables = _pipeline()
    p = O.plan(NET, ask(_forward(0, match)), driver=ctl.driver)
    assert not p["ok"] and p["steps"] == [] and ctl.writes == []
    assert p["error"] == ("switch 1 cannot hold this flow where it is asked for: table 0 takes "
                          f"no APPLY_ACTIONS instruction. Table {takes} takes it")
    p = O.plan(NET, ask(_forward(takes, match)), driver=ctl.driver)
    assert p["ok"], p["error"]


def test_the_other_refusals_name_what_they_compared(ctl):
    ctl.tables = _pipeline()[:2]
    p = O.plan(NET, ask(_forward(1, MAC)), driver=ctl.driver)
    assert p["error"].endswith("table 1 matches no eth_src. No table of the switch takes it")
    p = O.plan(NET, ask(_forward(7, IP4)), driver=ctl.driver)
    assert p["error"].endswith("the switch lists no table 7. Table 1 takes it")


def test_an_edit_in_place_is_held_to_its_table_too(ctl):
    change = _forward(1, IP4)
    _p, out = run(ctl, ask(change))
    assert out["ok"], out["error"]
    ctl.tables = _pipeline()
    for prop in ctl.tables[1]["properties"]:
        if prop["type"] == "APPLY_SETFIELD":
            prop["oxm_ids"] = [o for o in prop["oxm_ids"] if o["type"] != "eth_dst"]
    flow = dict(change["flow"], cookie=F.new_cookie(), actions=[
        {"type": "SET_FIELD", "field": "eth_dst", "value": "02:00:00:00:00:09"},
        {"type": "OUTPUT", "port": 2}])
    target = {k: change["flow"][k] for k in ("table_id", "priority", "match", "cookie")}
    p = O.plan(NET, ask({"do": "edit_flow", "target": target, "flow": flow}), driver=ctl.driver)
    assert not p["ok"] and "table 1 sets no eth_dst field. Table 253 takes it" in p["error"]


def test_a_switch_that_says_nothing_of_its_tables_refuses_nothing(ctl):
    """No such call (404), an answer naming no table, and a table that leaves its properties
    out: each is planned as before, and Verify reads the flow back."""
    bare = [{"table_id": 0, "name": "", "properties": []}]
    for tables in (None, [], bare):
        ctl.tables = tables
        p = O.plan(NET, ask(_forward(0, MAC)), driver=ctl.driver)
        assert p["ok"], (tables, p["error"])


def test_a_removal_asks_nothing_of_the_tables(ctl):
    _p, out = run(ctl, ask(drop()))
    assert out["ok"]
    ctl.sent.clear()
    (flow,) = [f for f in ctl.table[1] if F.is_mercury(f["cookie"]) and f["priority"] == 300]
    target = {k: flow.get(k) for k in ("table_id", "priority", "match", "cookie")}
    assert O.plan(NET, ask({"do": "remove_flow", "target": target}), driver=ctl.driver)["ok"]
    assert not [r for r in ctl.sent if "tablefeatures" in r["url"]]
