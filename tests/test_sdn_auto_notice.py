"""What SDN AUTO does with nobody pressing is told to its network's team (C1999, PHASE8_PLAN 17.7
item 6; `modules/sdn/auto_notice.py`), no network, a fake clock and a delivery that keeps what it
was handed.

- An answer is told once, under "every automatic heal": what was seen, the action and how it
  ended, in words for each outcome; a person's own response never.
- AUTO turning itself off is told once, under "halted or held", with its recorded reason.
- Only the last day's: a team named later hears of today, not of last month.
- A record that cannot be read tells nothing of it, is logged, and stops no other notice.

IPv6: a source is said as the detection holds it; each case runs with an address of each kind.
"""
import pytest

from modules import heal_notify
from modules.notify import message, once, teams
from modules.sdn import auto_notice as N
from modules.sdn import closed_loop as CL
from modules.sdn import escalation as E
from modules.sdn import flow_intent as F
from modules.sdn import loop as LP
from modules.sdn import modes as MD
from tests.test_sdn_auto_limits import did, turned_on
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_escalation import Sent
from tests.test_sdn_modes_loop import NET, T0
from tests.test_sdn_responses_attention import MIN, _propose

SOURCES = ("192.0.2.7", "2001:db8::7")


def names_team(*choices) -> str:
    made = teams.add_team("Lab on-call", by="op@example.com")["team"]
    heal_notify.save(NET, made, list(choices), actor="op@example.com",
                     loaded=heal_notify.drawn(heal_notify.read(NET)))
    return made


class TestAnAnswer:
    @pytest.mark.parametrize("source", SOURCES)
    def test_it_is_told_once_with_what_was_done_and_how_it_ended(
            self, networks, source):  # noqa: F811
        team, sent = names_team("healed"), Sent()
        did(T0, source)
        assert E.tell(NET, T0 + MIN, deliver=sent) == ["sdnop-0"]
        assert E.tell(NET, T0 + 2 * MIN, deliver=sent) == []
        ((event, to),) = sent.events
        assert to == [team] and event["event"] == N.ANSWERED
        label = CL.CATALOGUE["drop_source"]["label"]
        assert event["happened"] == (
            f"SDN detection from {source} on {NET}. AUTO answered it: {label}")
        assert event["outcome"] == ("sent to the switch and read back on it; nobody pressed it")
        body = message.text(message.check_event(event))
        assert "SDN AUTO answered by itself" in body and "remove its flow on SDN › Flows" in body

    @pytest.mark.parametrize("outcome,words", [
        *N.ENDED.items(), ("odd", "ended odd"), (None, "ended with no outcome")])
    def test_each_end_is_said(self, outcome, words):
        got = N.answered_event(NET, {"id": "o", "outcome": outcome, "response": {}})
        assert got["outcome"] == f"{words}; nobody pressed it"

    def test_a_persons_response_is_not(self, networks):  # noqa: F811
        names_team("healed")
        did(T0, "192.0.2.7", mode="hitl")
        assert E.tell(NET, T0 + MIN, deliver=Sent()) == []

    def test_its_own_choice_decides(self, networks):  # noqa: F811
        """A team told only of fixes waiting for a person hears of neither."""
        names_team("proposal")
        did(T0, "192.0.2.7")
        sent = Sent()
        assert E.tell(NET, T0 + MIN, deliver=sent) == [] and sent.events == []
        assert once.read(E._path(NET, N.FILES[N.ANSWERED])) == {}

    def test_yesterdays_is_not_told_to_a_team_named_today(self, networks):  # noqa: F811
        did(T0, "192.0.2.7")
        did(T0 + N.DAY, "192.0.2.8")
        names_team("healed")
        assert E.tell(NET, T0 + N.DAY + 1, deliver=Sent()) == [f"sdnop-{N.DAY}"]


class TestTurningItselfOff:
    def test_it_is_told_once_with_why(self, networks):  # noqa: F811
        team, sent = names_team("halted"), Sent()
        turned_on()
        assert MD.trip(NET, "its drop source ended rolled back", now=T0 + MIN)["tripped"]
        assert E.tell(NET, T0 + 2 * MIN, deliver=sent) == [LP._iso(T0 + MIN)]
        assert E.tell(NET, T0 + 3 * MIN, deliver=sent) == []
        ((event, to),) = sent.events
        message.text(message.check_event(event))
        assert to == [team] and event["event"] == N.TURNED_OFF
        assert event["happened"].endswith("because its drop source ended rolled back")
        assert "one turns AUTO on again" in event["outcome"]

    def test_a_person_turning_it_on_is_not(self, networks):  # noqa: F811
        names_team("halted")
        turned_on()
        assert E.tell(NET, T0 + MIN, deliver=Sent()) == []


def test_a_record_that_cannot_be_read_stops_no_other_notice(
        networks, monkeypatch, caplog):  # noqa: F811
    names_team("healed", "halted", "proposal")
    one, sent = _propose("k1"), Sent()
    monkeypatch.setattr(F, "operations", lambda n: {"state": "unreadable", "rows": [],
                                                    "error": "torn"})
    assert E.tell(NET, T0 + 15 * MIN, deliver=sent) == [one["id"]]
    assert "what AUTO did cannot be read (torn)" in caplog.text
    monkeypatch.undo()
