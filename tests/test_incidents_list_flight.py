"""The incidents list computed once at a time per network (the redesign brief §6, 2026-11-18;
`incidents_list.held`): a request that finds the list stale while it is being computed waits for
that computation and takes it. Every open Incidents page asks at once after an announcement;
counted by computations, never by wall-clock."""

import threading

import pytest

from modules import incidents_list


@pytest.fixture
def computed(monkeypatch):
    got = []
    monkeypatch.setattr("modules.attention_store.COMPUTE_ON_READ", False)
    monkeypatch.setattr("modules.invalidation._generation", [3])
    monkeypatch.setattr(incidents_list, "_held", {})
    monkeypatch.setattr(incidents_list, "_flights", {}, raising=False)
    return got


def test_concurrent_requests_for_a_stale_list_cost_one_computation(computed, monkeypatch):
    started, release = threading.Event(), threading.Event()

    def rows(network):
        computed.append(network)
        started.set()
        release.wait(5)
        return {"rows": [{"id": "hi-000000000001"}], "folded": [], "unreadable": []}

    monkeypatch.setattr(incidents_list, "rows", rows)
    answers = []
    first = threading.Thread(target=lambda: answers.append(incidents_list.held("Lab")))
    first.start()
    assert started.wait(5)
    second = threading.Thread(target=lambda: answers.append(incidents_list.held("Lab")))
    second.start()
    release.set()
    first.join(5)
    second.join(5)
    assert computed == ["Lab"] and len(answers) == 2
    assert answers[0]["rows"] == answers[1]["rows"]


def _value():
    return {"rows": [{"id": "hi-000000000001", "ack_ids": ["heal:hi-000000000001"],
                      "bluf": {"what": "edge1: an interface down"}}],
            "folded": 0, "unreadable": []}


def test_a_handed_list_is_held_without_a_copy(computed, monkeypatch):
    """C4639: the background's list is held as computed, never deep-copied at the hold (its
    one caller and every reader of its answer only read it); `held` still answers it."""
    import copy

    copies = []
    real = copy.deepcopy
    monkeypatch.setattr(copy, "deepcopy", lambda v, *a: copies.append(v) or real(v, *a))
    value = _value()
    incidents_list.hold("Lab", value, 3)
    assert copies == []
    got = incidents_list.held("Lab")
    assert {k: v for k, v in got.items() if k != "held_at"} == _value()


def test_each_caller_of_held_gets_its_own_copy(computed):
    """What `held` answers is the caller's own: a change to it, however deep, reaches neither
    the held list nor the next caller's answer."""
    value = _value()
    incidents_list.hold("Lab", value, 3)
    first = incidents_list.held("Lab")
    first["rows"][0]["ack_ids"].append("changed")
    first["rows"][0]["bluf"]["what"] = "changed"
    first["rows"].append({"id": "extra"})
    assert value == _value()
    second = incidents_list.held("Lab")
    assert {k: v for k, v in second.items() if k != "held_at"} == _value()


def test_each_network_computes_its_own(computed, monkeypatch):
    monkeypatch.setattr(incidents_list, "rows", lambda network: computed.append(network) or {
        "rows": [], "folded": [], "unreadable": []})
    incidents_list.held("Lab")
    incidents_list.held("Other")
    incidents_list.held("Lab")
    assert computed == ["Lab", "Other"]
