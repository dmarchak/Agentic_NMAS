"""Restore intent… and Keep device… on a configuration-drift incident's card (board
restore-or-keep I; docs/RESTORE_OR_KEEP_DESIGN.md item 4). Through the real app, on
tests/test_incident_page.py's world (the heal's lab: a can't-fix decided by the real decision
on a configuration change outside Mercury, edge-b its device).

- While the incident needs a person and its device departs from its intent (the device page's
  own Intent check, `device_page.intent_check`), the card's one action is the choice: Restore
  intent… as its one primary, Keep device… beside it, each opening its preview on the device's
  page (`op=restore_intent`, `op=keep_device`: the Overview's own card); the departure's lines,
  masked, both directions, are the card's Details' first part.
- Where the device matches its intent, or cannot be compared, the card's action is Open
  <device> as before, and no line is drawn.
- The check is read once per build of the held page, never per request.
"""

import re

import pytest

from tests.test_heal_decide import lab  # noqa: F401  (the fixture)
from tests.test_incident_page import client, cant_fix, page  # noqa: F401
from tests.test_sdn_connections import networks  # noqa: F401  (the fixture `lab` builds on)

DEPARTS = {"name": "Intent", "state": "warn",
           "text": "edge-b departs from its intent: 1 line on the device, 1 in intent",
           "on_device": ["ip ssh time-out 30"], "in_intent": ["ip ssh time-out 60"],
           "commit": "abc1234"}


@pytest.fixture
def checked(monkeypatch):
    """The device page's Intent check, answered as *state* says, each call counted."""
    from modules import device_page
    calls, answer = [], {"row": dict(DEPARTS)}

    def intent_check(ref, dev):
        calls.append(dev.get("hostname"))
        return dict(answer["row"])
    monkeypatch.setattr(device_page, "intent_check", intent_check)
    return {"calls": calls, "answer": answer}


def _todo(body):
    live = body.split('id="incident-live"', 1)[1].split("</main>", 1)[0]
    return live.split('id="inc-bluf"', 1)[1].split(
        '<details class="simple-details" id="inc-details"', 1)[0]


def _primaries(html):
    return re.findall(r'<a class="btn btn-small btn-primary"[^>]*>([^<]*)</a>', html)


class TestTheChoice:
    def test_a_drift_incident_whose_device_departs_offers_restore_and_keep(
            self, client, checked):  # noqa: F811
        body = page(client, cant_fix())
        todo = _todo(body)
        assert _primaries(todo) == ["Restore intent…"], todo
        restore = re.search(r'href="([^"]*op=restore_intent[^"]*)"', todo)
        keep = re.search(r'href="([^"]*op=keep_device[^"]*)"', todo)
        assert restore and keep and todo.index("Restore intent…") < todo.index("Keep device…")
        assert "/v2/device/edge-b" in restore.group(1) and "list=Default" in restore.group(1)
        assert ">Open edge-b</a>" not in todo
        # The departure's lines are the Details' first part, masked as the Overview draws them.
        details = body.split('id="inc-details"', 1)[1]
        lines = details.split('data-departure-lines', 1)[1].split("</div>", 1)[0]
        assert all(f"<code>ip ssh time-out {s}</code>" in lines for s in (30, 60)), lines
        assert checked["calls"] == ["edge-b"]

    @pytest.mark.parametrize("state", ["ok", "unknown"])
    def test_a_device_at_or_not_compared_with_its_intent_offers_open(
            self, client, checked, state):  # noqa: F811
        checked["answer"]["row"] = dict(DEPARTS, state=state)
        body = page(client, cant_fix())
        todo = _todo(body)
        assert _primaries(todo) == ["Open edge-b"], todo
        assert "op=restore_intent" not in body and "data-departure-lines" not in body
        assert checked["calls"] == ["edge-b"]

    @pytest.mark.parametrize("kinds,needs", [(("adjacency",), True), (("alert",), True),
                                             (("adjacency_log", "duplicate_router_id"), True),
                                             (("config_change",), False), ((), True)])
    def test_another_kind_or_no_one_needed_reads_nothing_and_offers_nothing(
            self, client, checked, kinds, needs):  # noqa: F811
        """Only a configuration-drift incident that needs a person reads its device's intent:
        another kind (an adjacency, an alert), or one nobody needs to act on, offers neither
        action and asks the device page nothing. On the page's world, where the read would
        answer (test_a_drift_incident_reads_its_device_s_intent)."""
        from modules import incident_page as IP
        incident = {"triggers": [{"kind": k} for k in kinds]}
        assert IP._departure("Default", "edge-b", incident, {"needs": needs}) == {}
        assert checked["calls"] == []

    def test_a_drift_incident_reads_its_device_s_intent(self, client, checked):  # noqa: F811
        """Both drift kinds read it: the drift check's own trigger as a configuration change."""
        from modules import incident_page as IP
        for kind in IP.DEPARTURE_KINDS:
            got = IP._departure("Default", "edge-b", {"triggers": [{"kind": kind}]},
                                {"needs": True})
            assert got["device"] == "edge-b" and got["on_device"] == DEPARTS["on_device"], got
        assert checked["calls"] == ["edge-b", "edge-b"]

    def test_the_link_opens_the_device_page_s_own_restore_card(
            self, client, checked):  # noqa: F811
        """One code path, two entry points: the incident's Restore intent… is the Overview's
        `op=restore_intent`, which draws Restore's card in place of the tab."""
        todo = _todo(page(client, cant_fix()))
        href = re.search(r'href="([^"]*op=restore_intent[^"]*)"', todo).group(1)
        card = client.get(href.replace("&amp;", "&")).get_data(as_text=True)
        assert 'id="device-op"' in card and "restore-intent" in card, card[:600]
        assert checked["calls"][0] == "edge-b"
