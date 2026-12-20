"""An SDN incident nobody answered is told to its network's team (C2128,
`modules/sdn/escalation.py`): once per incident or attack, past the network's escalation time,
under the Who is told choice a fix waiting for a person has; and `modules/notify/once.py`, the
one record of what was told, which self-healing's notices share."""
import json
import time

import pytest

from modules import attention as A
from modules import heal_notify
from modules.notify import message, once, teams
from modules.sdn import escalation as E
from modules.sdn import incidents
from modules.sdn import loop as LP
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_modes_loop import NET, T0, detection
from tests.test_sdn_responses_attention import MIN, _propose, _rows


@pytest.fixture
def team(networks):  # noqa: F811
    made = teams.add_team("Lab on-call", by="op@example.com")["team"]
    heal_notify.save(NET, made, ["proposal"], actor="op@example.com",
                     loaded=heal_notify.drawn(heal_notify.read(NET)))
    return made


class Sent:
    def __init__(self, **result):
        self.events, self.result = [], dict({"sent": 1, "error": ""}, **result)

    def __call__(self, event, to):
        message.check_event(event)               # what delivery refuses, refused here too
        self.events.append((event, to))
        return self.result


def test_it_is_told_once_at_its_network_s_time_and_the_row_says_who(team):
    one, sent = _propose("k1"), Sent()
    assert E.tell(NET, T0 + 15 * MIN - 1, deliver=sent) == [] and sent.events == []
    assert E.tell(NET, T0 + 15 * MIN, deliver=sent) == [one["id"]]
    assert E.tell(NET, T0 + 99 * MIN, deliver=sent) == [] and len(sent.events) == 1
    ((event, to),) = sent.events
    assert to == [team] and event["incident"] == one["id"]
    assert "192.0.2.1 on Default" in event["happened"]
    assert event["outcome"].startswith("unanswered for 15 minutes; nothing is sent")
    assert 'preview "Drop traffic from the source"' in event["todo"], event["todo"]
    body = message.text(message.check_event(event))
    assert "an SDN incident is unanswered" in body and "What to do: Open it on SDN" in body
    (row,) = _rows(T0 + 20 * MIN)
    assert f"; Lab on-call was told at {LP._iso(T0 + 15 * MIN)}. Nothing is sent" in row["cause"]


def test_the_link_opens_the_incident_s_own_row(team):
    """The link a person presses in the message is the row's own."""
    one, sent = _propose("k1"), Sent()
    E.tell(NET, T0 + 15 * MIN, deliver=sent)
    (row,) = _rows(T0 + 15 * MIN)
    assert sent.events[0][0]["link"] == row["action"]["href"]
    assert one["id"] in row["action"]["href"]


def test_an_answered_incident_is_forgotten_and_a_new_one_told(team):
    one, sent = _propose("k1"), Sent()
    E.tell(NET, T0 + 15 * MIN, deliver=sent)
    LP.resolve(NET, one["id"], "dismissed", actor="op@example.com", why="a test")
    assert E.tell(NET, T0 + 16 * MIN, deliver=sent) == []
    assert once.read(E._path(NET)) == {}
    two = _propose("k2", at=T0 + 20 * MIN)
    assert E.tell(NET, T0 + 35 * MIN, deliver=sent) == [two["id"]]


def test_an_attack_s_incidents_are_one_message(team):
    """C2279: one target flooded from several sources is one attack, so one message."""
    ids = []
    for n in (1, 2, 3):
        d = dict(detection(f"k{n}"), source=f"192.0.2.{n}")
        rec = {"key": incidents.group_key(d), "rule": "flood", "source": d["source"],
               "seen_also": [], "ingress_known": True, "ingress_words": "the ingress switch is 1",
               "ingress_port": 1, "attack": {"key": "attack-1", "target": "2001:db8::9",
                                           "sources": ["192.0.2.1", "192.0.2.2", "192.0.2.3"]}}
        ids.append(LP.propose(NET, d, "drop_source", "low", why="HITL", now=T0,
                              classification=None, incident=rec)["id"])
    sent = Sent()
    assert len(set(ids)) == 3 and len(LP.awaiting(NET)["rows"]) == 3
    assert E.tell(NET, T0 + 15 * MIN, deliver=sent) == ["attack-1"]
    said = sent.events[0][0]["happened"]
    assert "on 2001:db8::9, from 3 source(s)" in said
    assert "192.0.2." not in said, "an attack's one source named beside its count"


def test_with_no_team_nothing_is_recorded_so_one_named_later_is_told(networks):  # noqa: F811
    one, sent = _propose("k1"), Sent()
    assert E.tell(NET, T0 + 15 * MIN, deliver=sent) == [] and sent.events == []
    made = teams.add_team("Lab on-call", by="op@example.com")["team"]
    # A team told only about a can't-fix is not told of this one either.
    heal_notify.save(NET, made, ["cant_fix"], actor="op@example.com",
                     loaded=heal_notify.drawn(heal_notify.read(NET)))
    assert E.tell(NET, T0 + 15 * MIN, deliver=sent) == [] and sent.events == []
    heal_notify.save(NET, made, ["proposal"], actor="op@example.com",
                     loaded=heal_notify.drawn(heal_notify.read(NET)))
    (row,) = _rows(T0 + 15 * MIN)
    assert "its team is told after the next read of the controller" in row["cause"]
    assert E.tell(NET, T0 + 16 * MIN, deliver=sent) == [one["id"]]


def test_a_notice_nothing_took_is_said_and_not_sent_again_every_read(team):
    """Delivery has its own retries and its own row; a read every 30 s is not a retry."""
    _propose("k1")
    sent = Sent(sent=0, error="the relay refused it")
    E.tell(NET, T0 + 15 * MIN, deliver=sent)
    assert E.tell(NET, T0 + 16 * MIN, deliver=sent) == [] and len(sent.events) == 1
    (row,) = _rows(T0 + 16 * MIN)
    assert ("Lab on-call could not be told (the relay refused it), so this row is the only "
            "notice") in row["cause"]


def test_a_threshold_not_known_tells_rather_than_waits(team, monkeypatch):
    one, sent = _propose("k1"), Sent()
    monkeypatch.setattr(E, "threshold", lambda network: (None, "unreadable"))
    assert E.tell(NET, T0 + MIN, deliver=sent) == [one["id"]]


def test_the_reader_tells_after_its_read_and_is_never_held_up(networks, monkeypatch):  # noqa: F811
    """The step returns while a relay is still being asked; the next read starts no second
    pass beside it."""
    import threading

    from modules.readers import sdn_controllers as SDN
    asked, go = [], threading.Event()

    def slow(network, *a, **kw):
        asked.append(network)
        go.wait(10)
        return []

    monkeypatch.setattr(E, "tell", slow)
    monkeypatch.setattr("modules.nsot.listref.names", lambda: [NET])
    began = time.monotonic()
    SDN.READER.after_store()
    SDN.READER.after_store()
    assert time.monotonic() - began < 5 and not go.is_set()
    deadline = time.monotonic() + 5
    while not asked and time.monotonic() < deadline:
        time.sleep(0.01)
    assert asked == [NET]
    go.set()
    for t in [t for t in threading.enumerate() if t.name == "sdn-escalation"]:
        t.join(5)
    assert asked == [NET]


class TestToldOnce:
    def test_a_key_is_told_once_while_it_stands_and_again_after_it_went(self, tmp_path):
        path, sent = str(tmp_path / "d" / "told.json"), []
        send = lambda key, x: (sent.append((key, x)), {"sent": 1})[1]  # noqa: E731
        assert once.tell(path, {}, send) == [] and not (tmp_path / "d").exists()
        assert once.tell(path, {"a": 1, "b": 2}, send, now=T0) == ["a", "b"]
        assert once.tell(path, {"a": 1, "b": 2}, send) == []
        assert once.read(path)["a"] == {"sent": 1, "at": LP._iso(T0)}
        assert once.tell(path, {"b": 2}, send) == [] and set(once.read(path)) == {"b"}
        assert once.tell(path, {"a": 1, "b": 2}, send) == ["a"]
        assert sent == [("a", 1), ("b", 2), ("a", 1)]

    def test_one_not_sent_is_asked_again_and_an_unreadable_record_is_none(self, tmp_path,
                                                                          caplog):
        path = str(tmp_path / "told.json")
        assert once.tell(path, {"a": 1}, lambda k, x: None) == []
        assert once.tell(path, {"a": 1}, lambda k, x: {"sent": 1}) == ["a"]
        (tmp_path / "told.json").write_text("[broken")
        assert once.read(path) == {} and "cannot be read" in caplog.text
        (tmp_path / "told.json").write_text(json.dumps({"told": []}))
        assert once.read(path) == {}


def test_attention_reads_what_was_told_and_sends_nothing(team, monkeypatch):
    """Drawing the row is a read: it tells nobody."""
    _propose("k1")
    monkeypatch.setattr("modules.notify.delivery.deliver_event",
                        lambda *a, **k: pytest.fail("a read sent a notice"))
    A.sdn_responses_source(found={NET: LP.awaiting(NET)}, now=T0 + 30 * MIN)
    assert once.read(E._path(NET)) == {}
