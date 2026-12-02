"""The toolbar assistant's network-wide reads (C4420; the operator, 2026-12-01: "it should have
access to all of mercurys resources"). On the Lab 9 rehearsal the assistant never resolved
10.255.2.10 to the device holding it, and said "s1 reaches the network only through r1's RIP
link" from s1's reads alone while s1 also reached s2 on its G0/3 (C4410). Two reads of
Mercury's own records answer both: ``holder`` (which device and interface hold an address, from
every device's committed intent, IPv4 and IPv6) and ``topology`` (the network's map as Topology
holds it, every layer's links and each layer's analysis).

No provider, device or store is reached: committed intent (in its own shapes: IPv4 as "A M", IPv6
as "A/len") and Topology's stored read are
stood in for by their readers' own shapes.
"""
import json

from modules.ai import assistant, schemas
from modules.ai import fixit_reads as FR
from modules.ai import read_loop as RL

INTENTS = {
    "r1": {"interfaces": [
        {"name": "GigabitEthernet1", "ipv4": "10.255.2.10 255.255.255.0",
         "ipv6": ["2001:db8:2::10/64"]},
        {"name": "Loopback0", "ipv4": "192.0.2.1 255.255.255.255"}]},
    "s2": {"interfaces": [
        {"name": "Vlan10", "ipv4": "10.255.2.20 255.255.255.0", "ipv6": ["2001:db8:2::20/64"]}]},
}


def _intents(monkeypatch, intents=None):
    from modules import neighbours
    monkeypatch.setattr(neighbours, "committed_intents_of",
                        lambda network: (dict(INTENTS if intents is None else intents), ""))


class TestTheHolder:
    def test_an_ipv4_address_is_resolved_to_its_device_and_interface(self, monkeypatch):
        _intents(monkeypatch)
        got = FR.holder_of("lab", "10.255.2.10")
        assert got["ok"] and got["family"] == "IPv4", got
        assert got["held_by"] == {"device": "r1", "interface": "GigabitEthernet1"}, got
        assert {(s["device"], s["interface"]) for s in got["on_subnet"]} == {
            ("r1", "GigabitEthernet1"), ("s2", "Vlan10")}, got

    def test_an_ipv6_address_is_resolved_as_its_ipv4_one_is(self, monkeypatch):
        _intents(monkeypatch)
        got = FR.holder_of("lab", "2001:DB8:2:0::20")
        assert got["ok"] and got["family"] == "IPv6" and got["address"] == "2001:db8:2::20"
        assert got["held_by"] == {"device": "s2", "interface": "Vlan10"}, got

    def test_an_address_no_device_holds_names_the_subnets_that_hold_it(self, monkeypatch):
        _intents(monkeypatch)
        got = FR.holder_of("lab", "10.255.2.99")
        assert got["ok"] and got["held_by"] is None and got["shared_by"] == []
        assert len(got["on_subnet"]) == 2 and "no device's committed intent" in got["note"]

    def test_an_address_two_devices_hold_names_both_and_neither_as_holder(self, monkeypatch):
        both = {"a": {"interfaces": [{"name": "Gi1", "ipv4": "192.0.2.5 255.255.255.0"}]},
                "b": {"interfaces": [{"name": "Gi1", "ipv4": "192.0.2.5 255.255.255.0"}]}}
        _intents(monkeypatch, both)
        got = FR.holder_of("lab", "192.0.2.5")
        assert got["held_by"] is None and got["shared_by"] == ["a", "b"], got

    def test_text_that_is_no_address_is_refused_by_name(self, monkeypatch):
        _intents(monkeypatch)
        got = FR.holder_of("lab", "10.255.2")
        assert not got["ok"] and "'10.255.2' is not an IPv4 or IPv6 address" in got["error"]

    def test_unreadable_intent_is_said_never_an_empty_answer(self, monkeypatch):
        from modules import neighbours
        monkeypatch.setattr(neighbours, "committed_intents_of",
                            lambda network: ({}, "host_vars/r1.yml did not parse"))
        got = FR.holder_of("lab", "10.255.2.10")
        assert not got["ok"] and "did not parse" in got["error"], got


GRAPH = {
    "nodes": {"s1": {"managed": True, "role": "switch", "polled": True, "x": 1, "y": 2},
              "s2": {"managed": True, "polled": True},
              "r1": {"managed": True, "polled": True},
              "of:01": {"managed": False, "sdn": {"dpid": 1, "netbox": "AristaSW1"}}},
    "layers": {
        "physical": [{"a": "r1", "port_a": "Gi2", "b": "s1", "port_b": "Gi0/1", "kind": "both",
                      "state": "up", "reported_by": ["r1", "s1"], "down_at": []},
                     {"a": "s1", "port_a": "Gi0/3", "b": "s2", "port_b": "Gi0/3",
                      "kind": "both", "state": "up", "reported_by": ["s1", "s2"]}],
        "rip": [{"a": "r1", "b": "s1", "state": "up"}],
        "ospf": []},
    "analysis": {"physical": {"islands": [], "spof": [{"device": "s1"}],
                              "critical": [{"device": "s1", "betweenness": 1.0}],
                              "layout_seed": 7}},
    "errors": [],
}


def _stored(monkeypatch, state="ok", graph=GRAPH):
    from modules import topology_page as P
    from modules.readers import topology_graph as T
    monkeypatch.setattr(P, "stored", lambda: {
        "state": state, "value": {"networks": {"lab": graph}} if state == "ok" else {},
        "value_at": "2026-12-01T20:00:00Z", "failed": "" if state == "ok" else "no read"})
    monkeypatch.setattr(T, "network_of", lambda value, network: (value.get("networks") or {})
                        .get(network))


class TestTheTopology:
    def test_every_layer_s_links_are_read_with_the_device_s_first(self, monkeypatch):
        _stored(monkeypatch)
        got = FR.topology_of("lab", "s2")
        assert got["ok"] and got["read_at"] == "2026-12-01T20:00:00Z"
        first = got["links"][0]
        assert (first["layer"], first["a"], first["b"], first["port_a"]) == (
            "physical", "s1", "s2", "Gi0/3"), got["links"]
        assert {l["layer"] for l in got["links"]} == {"physical", "rip"}
        assert got["analysis"]["physical"]["spof"] == [{"device": "s1"}]
        assert "layout_seed" not in got["analysis"]["physical"]

    def test_a_node_carries_its_facts_never_its_layout(self, monkeypatch):
        _stored(monkeypatch)
        nodes = FR.topology_of("lab")["nodes"]
        assert nodes["s1"] == {"managed": True, "role": "switch", "polled": True}, nodes
        assert nodes["of:01"] == {"netbox_name": "AristaSW1"}, nodes

    def test_no_stored_read_is_said(self, monkeypatch):
        _stored(monkeypatch, state="never")
        got = FR.topology_of("lab")
        assert not got["ok"] and "Topology holds no read" in got["error"], got

    def test_a_network_the_read_lacks_is_said(self, monkeypatch):
        _stored(monkeypatch)
        got = FR.topology_of("other")
        assert not got["ok"] and "holds nothing for 'other'" in got["error"], got


class TestTheAssistantAsksThem:
    def test_the_family_holds_both_and_v6_s_keeps_its_committed_operations(self):
        names = [op.name for op in assistant.FAMILY.operations]
        assert "holder" in names and "topology" in names
        assert not {"holder", "topology"} & {op.name for op in assistant.FAMILY_V6.operations}
        assert not {"holder", "topology"} & {op.name for op in FR.FAMILY.operations}, \
            "AI troubleshooting's family is its committed schema's"

    def test_the_press_asks_schema_v7(self):
        assert assistant.loop_feature([]).first == (assistant.PROMPT,
                                                    schemas.REGISTRY[("assistant", 7)])

    def test_a_holder_read_naming_no_device_is_allowed_and_runs(self, monkeypatch):
        monkeypatch.setattr(RL, "_marking", lambda network: "")
        monkeypatch.setattr(RL, "class_state", lambda family, cls, network: "")
        _intents(monkeypatch)
        asks = [{"op": "holder", "args": {"address": "10.255.2.10"}, "why": "w",
                 "hypothesis": "h"},
                {"op": "topology", "args": {}, "why": "w", "hypothesis": "h"}]
        got = RL.check(assistant.FAMILY, asks, network="lab", scope={"network": "lab"})
        assert [v["verdict"] for v in got] == ["allowed", "allowed"], got
        assert RL.device_of(assistant.FAMILY, got[0]) is None, "reaches no device"
        answer = FR.run("holder", got[0]["args"], got[0]["requests"], {"network": "lab"})
        assert answer["held_by"]["device"] == "r1", answer

    def test_the_map_goes_under_the_topology_class_and_stops_when_it_is_off(self, monkeypatch):
        """The independent review of 2026-12-02 (C4445): `topology` went out under device
        state's class alone, so an admin turning the topology class off did not stop it. Now
        it goes under device state (off by default, never the topology class alone, which is on
        by default) AND only while topology is on; `holder` (committed intent, as the `intent`
        read) is unaffected (the control)."""
        from modules.ai import egress_classes as E

        monkeypatch.setattr(RL, "_marking", lambda network: "")
        monkeypatch.setattr(E, "device_state_allowed", lambda n: {"allowed": True, "why": ""})
        monkeypatch.setattr(E, "topology_allowed",
                            lambda n: {"allowed": False, "why": "an admin turned it off"})
        op = next(o for o in assistant.FAMILY.operations if o.name == "topology")
        assert assistant.FAMILY.class_of(op) == "device_state"
        asks = [{"op": "topology", "args": {}, "why": "w", "hypothesis": "h"},
                {"op": "holder", "args": {"address": "192.0.2.6"}, "why": "w",
                 "hypothesis": "h"}]
        got = RL.check(assistant.FAMILY, asks, network="lab", scope={"network": "lab"})
        assert got[0]["verdict"] == "refused" and "topology" in got[0]["reason"], got[0]
        assert got[1]["verdict"] == "allowed", got[1]

    def test_the_read_set_offers_both_to_the_model(self):
        text = assistant.read_set()
        assert "- holder:" in text and "- topology:" in text
        assert "holder takes an address and no device" in text

    def test_a_person_reads_the_step_in_words(self):
        assert FR.step_words("holder", {"address": "10.255.2.10"}) == \
            "Finding which device holds 10.255.2.10…"
        assert FR.checked_words([{"op": "topology", "args": {}},
                                 {"op": "intent", "args": {"device": "s1"}}]) == \
            "s1's committed intent and the network's map (Topology)"


class TestTheConversationReachesTheModel:
    """C4430 (the operator, 2026-12-01: "The assistant isnt keeping chat history, the second
    message referenced the first"): the panel kept and drew the conversation, and the model
    was never sent it. A press now sends its earlier exchanges, oldest first."""

    ROWS = [{"at": "2026-12-01T23:30:00Z", "question": "Shape traffic to 8.8.8.8 via r4",
             "got": {"state": "answered", "answer": "The plan adds PBR on r2.",
                     "plan": {"plan": "change", "steps": [
                         {"operation": "intent-edit", "params": {"device": "r2"}}]}}},
            {"at": "2026-12-01T23:31:00Z", "question": "why?",
             "got": {"state": "refused", "detail": "Couldn't answer: failed"}}]

    def test_the_earlier_exchanges_are_the_call_s_data(self):
        earlier = assistant.earlier_of(self.ROWS)
        assert earlier[0] == {"asked": "Shape traffic to 8.8.8.8 via r4",
                              "at": "2026-12-01T23:30:00Z",
                              "answer": "The plan adds PBR on r2.", "state": "answered",
                              "plan": {"name": "change", "steps": [
                                  {"operation": "intent-edit", "params": {"device": "r2"}}]}}
        assert earlier[1]["answer"] == "Couldn't answer: failed"
        data = assistant.parts("now do IPv6 too", "Devices", [], {"earlier": earlier})
        assert json.loads(data["conversation"])["exchanges"] == earlier
        assert "conversation" not in assistant.parts("first question", "Devices", [], {})

    def test_a_press_sends_the_conversation_so_far(self, monkeypatch):
        from modules.ai import assistant_threads, assistant_turns
        seen = {}
        monkeypatch.setattr(assistant_threads, "read",
                            lambda actor: {"state": "ok", "error": "", "rows": self.ROWS})
        monkeypatch.setattr(assistant_threads, "finish", lambda *a, **k: {})
        monkeypatch.setattr(assistant_threads, "step", lambda *a, **k: None)
        monkeypatch.setattr(assistant_turns, "record_outcome", lambda *a, **k: None)

        def answer(question, **kw):
            seen["place"] = kw["place"]
            return {"ok": True, "state": "answered", "answer": "x", "gap": False}
        monkeypatch.setattr(assistant, "answer", answer)
        assistant_turns.work("person:a@example.com", "t1", "and for IPv6?", "Devices",
                             {"network": "Default", "label": "Devices"})
        assert [e["asked"] for e in seen["place"]["earlier"]] == [
            "Shape traffic to 8.8.8.8 via r4", "why?"]
