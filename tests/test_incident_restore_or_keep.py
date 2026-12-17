"""Restore intent… and Keep device… on a configuration-drift incident's card (board
restore-or-keep I; docs/RESTORE_OR_KEEP_DESIGN.md item 4). Through the real app, on
tests/test_incident_page.py's world (the heal's lab: a can't-fix decided by the real decision
on a configuration change outside Mercury, edge-b its device).

- While the incident needs a person and its device departs from its intent (the device page's
  own Intent row as the device-overview reader holds it, `device_page.held_overview`; C3166:
  the page's build compares nothing), the card's one action is the choice: Restore
  intent… as its one primary, Keep device… beside it, each opening its preview on the device's
  page (`op=restore_intent`, `op=keep_device`: the Overview's own card); the departure's lines,
  masked, both directions, are the card's Details' first part.
- Where the device matches its intent, cannot be compared or is not read yet, the card's
  action is Open <device> as before, and no line is drawn.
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
    """The device page's Intent row as the device-overview reader holds it, answered as *row*
    says (None: nothing held yet, with *why*), each read counted."""
    from modules import device_page
    calls, answer = [], {"row": dict(DEPARTS), "why": ""}
    real_unread = device_page.unread_parts

    def held_overview(ref, dev):
        calls.append(dev.get("hostname"))
        row = answer["row"]
        if row is None:
            return {"parts": None, "at": "", "why": answer["why"]}
        # The whole parts' shape (the device page draws them too), its Intent row this one.
        parts = dict(real_unread(dev, "not read in this test"), intent_row=dict(row))
        return {"parts": parts, "at": "", "why": ""}
    monkeypatch.setattr(device_page, "held_overview", held_overview)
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

    def test_a_device_not_read_yet_offers_open(self, client, checked, caplog):  # noqa: F811
        """Nothing held for the device yet: no choice is drawn on a departure nobody has
        compared; its Open edge-b, whose Overview says not read yet and why."""
        checked["answer"].update(row=None, why="the device-overview reader has not read edge-b")
        body = page(client, cant_fix())
        todo = _todo(body)
        assert _primaries(todo) == ["Open edge-b"], todo
        assert "op=restore_intent" not in body and "op=keep_device" not in body
        assert checked["calls"] == ["edge-b"]
        assert "Intent check on" not in caplog.text, "said as not read, never as a failure"

    def test_the_build_compares_nothing(self, client, checked, monkeypatch):  # noqa: F811
        """C3166: the page draws the held row; intent is neither rendered nor compared on its
        build (the device page's own comparisons refused while it builds)."""
        from modules import device_page
        asked = []

        def refuse(name):
            def fn(*a, **k):
                asked.append(name)
                raise AssertionError(f"the incident page computed {name} on its build")
            return fn
        for name in ("intent_check", "_intent_check", "overview_parts"):
            monkeypatch.setattr(device_page, name, refuse(name))
        todo = _todo(page(client, cant_fix()))
        assert asked == [], asked
        assert _primaries(todo) == ["Restore intent…"], todo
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
