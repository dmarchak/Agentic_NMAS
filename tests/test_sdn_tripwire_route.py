"""Watch its ports… on a watched High packet rate (Lab 9 A; routes/sdn_v2.py `watch_tripwire`,
`sdn_ops_page._tripwire_offer`), end to end through the routes.

**The data.** The route tests' controller (tests/test_sdn_ops_v2.py's ``lab``: FakeRyu behind the
real Ryu driver), its switch 1 the team's pipeline (table 0 misses to table 2); the NSOT export
built by the real `export.build` from tests/test_sdn_policy_intent.py's Lab 9 records; the
watching row the loop's own pass opens for the walk's High packet rate walk-fp-6 (a rate on s1
port 2), its source edited to the Lab 9 records' h1 and its connection to the route tests' (the
two minimal edits).

- the row draws Watch its ports…; pressed, the card previews sixteen requests and says what the
  tripwire is; nothing is sent; confirmed by hash through the flow editor's confirm, the sixteen
  flows land with a tripwire's cookie and are verified;
- a row naming no source draws the control disabled with why; a large-packet stream (the flood
  rule's) draws none; a row no longer open is refused naming it.
"""
import json
from html import unescape

import pytest

from modules.nsot import export as X
from modules.sdn import closed_loop as CL
from modules.sdn import flow_intent as F
from modules.sdn import loop as LP
from tests.test_openflow_golden import fake_netbox
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_high_rate import walk
from tests.test_sdn_incidents import calls  # noqa: F401 - the fixture
from tests.test_sdn_ops_v2 import form_fields, lab  # noqa: F401 - the fixture
from tests.test_sdn_policy_intent import lab9_records
from tests.test_sdn_watch_propose import watched

NET = "Default"
H1 = "198.51.100.11"
TEAM = 0x9A00000000000001


@pytest.fixture
def world(lab, monkeypatch):  # noqa: F811 - the fixture
    records = lab9_records()
    monkeypatch.setattr("modules.inventory.source_config.load",
                        lambda name: {"source": "netbox", "filters": {"role": "openflow-switch"}})
    get, _calls = fake_netbox(records)
    built = X.build(NET, get=get, version=lambda: records["netbox_version"])
    assert built["ok"], built["error"]
    doc = X.parse(built["bytes"])
    monkeypatch.setattr(X, "read", lambda network, rev="HEAD": {
        "ok": True, "export": doc, "sha256": doc["sha256"], "error": ""})
    lab["fake"].table[1] = [
        {"dpid": 1, "table_id": 0, "priority": 0, "cookie": TEAM, "match": {},
         "actions": [{"type": "GOTO_TABLE", "table_id": 2}], "idle_timeout": 0,
         "hard_timeout": 0},
        {"dpid": 1, "table_id": 2, "priority": 1000, "cookie": TEAM + 1,
         "match": {"eth_dst": "02:00:00:00:00:05"}, "actions": [{"type": "OUTPUT", "port": 7}],
         "idle_timeout": 0, "hard_timeout": 0}]
    return lab


def rate(source=H1):
    d = walk("walk-fp-6")
    assert (d["rule"], d["basis"], d["dpid"]) == ("high_rate", "rate", 1), "premise"
    return dict(d, source=source, connection="lab-controller")


def page(lab) -> str:  # noqa: F811
    return unescape(lab["client"].get(f"/v2/sdn/responses?list={NET}").get_data(as_text=True))


def test_watch_its_ports_previews_sixteen_tripwires_and_the_flow_confirm_sends_them(world):
    w = watched(rate())
    html = page(world)
    assert f'hx-post="/v2/sdn/watch/{w["id"]}/tripwire' in html
    assert 'Watch its ports…' in html and f'id="sdn-tw-{w["id"]}"' in html
    card = world["client"].post(f"/v2/sdn/watch/{w['id']}/tripwire", data={"list": NET})
    text = unescape(card.get_data(as_text=True))
    assert card.status_code == 200, text
    assert f"Preview: {len(CL.TRIPWIRE_PORTS)} requests on" in text
    assert "16 tripwires on switch 0000000000000001 (" in text and f"for {H1}: TCP 21" in text
    assert "198.51.100.0/24, the subnet NetBox records it in" in text
    assert world["fake"].writes == [], "the preview sends nothing"
    fields = form_fields(card.get_data(as_text=True))
    ask = json.loads(fields["ask"])
    assert len(ask["changes"]) == 16
    done = world["client"].post("/v2/sdn/flow/confirm", data=fields)
    words = unescape(done.get_data(as_text=True))
    assert "Done, verified" in words, words
    added = [f for f in world["fake"].table[1] if F.is_tripwire(f.get("cookie"))]
    assert sorted(f["match"]["tcp_dst"] for f in added) == sorted(CL.TRIPWIRE_PORTS)
    assert all(f["hard_timeout"] == 120 for f in added)
    assert all(f["actions"] == [{"type": "GOTO_TABLE", "table_id": 2}] for f in added)
    # Recorded in the flow intent, so a response to the source leaves them out of what it must
    # climb above and is placed over them (closed_loop.build_response's tripwire guard).
    recorded = {r.get("cookie") for r in F.intent(NET, "lab-controller")["flows"]}
    assert {f["cookie"] for f in added} <= recorded


#: A protected class the watched source's tripwires meet (tests/test_protected.py's shape):
#: every IPv4 packet from the subnet NetBox records H1 in.
WATCHED = {"name": "monitored hosts", "invariant": "untouchable", "owners": [],
           "source": "NetBox: w", "reason": "r",
           "match": [{"eth_type": 0x0800, "ipv4_src": "198.51.100.0/24"}]}


@pytest.mark.real_identity
class TestWhoIsRecorded:
    """Watch its ports… is a recording route like a flow's preview (`routes/sdn_v2.py`,
    `_refusal_kept`; C3046): a press the protected set refuses is a verified person's record
    and the one write it makes, held by tests/test_sdn_refusals.py's own helpers; one it lets
    through writes nothing."""

    def press(self, w):
        return lambda c: c.post(f"/v2/sdn/watch/{w['id']}/tripwire", data={"list": NET})

    def test_a_refused_press_is_a_verified_person_s_record_and_nothing_else(self, world,
                                                                             monkeypatch):
        from modules import protected as PR
        from tests.test_protected import _pset
        from tests.test_sdn_refusals import _unverified_then_verified

        w = watched(rate())
        monkeypatch.setattr(PR, "for_network", lambda network: _pset([WATCHED]))
        row = _unverified_then_verified(self.press(w), NET, monkeypatch, what="flow",
                                        stage="preview")
        assert row["refused_by"][0]["name"] == "monitored hosts"
        assert world["fake"].writes == []

    def test_a_passing_press_writes_nothing(self, world, monkeypatch):
        from tests.test_sdn_refusals import _passes_and_writes_nothing

        w = watched(rate())
        card = _passes_and_writes_nothing(self.press(w), monkeypatch)
        assert "16 tripwires on switch 0000000000000001 (" in card
        assert world["fake"].writes == []


def test_a_row_naming_no_source_draws_it_disabled_saying_why(world):
    w = watched(rate(source=None))
    html = page(world)
    i = html.index(f'/v2/sdn/watch/{w["id"]}/tripwire')
    assert ('data-refused="Not available: the row names no one source address to watch"'
            in html[i:i + 1500])
    # Pressed anyway (a stale page), the route refuses it the same way and sends nothing.
    r = world["client"].post(f"/v2/sdn/watch/{w['id']}/tripwire", data={"list": NET})
    assert r.status_code == 409
    assert "names no one source address" in unescape(r.get_data(as_text=True))
    assert world["fake"].writes == []


def test_a_row_no_longer_open_is_refused_naming_it(world):
    r = world["client"].post("/v2/sdn/watch/watch-gone/tripwire", data={"list": NET})
    assert r.status_code == 409
    words = unescape(r.get_data(as_text=True))
    assert "no watched row or flood incident watch-gone is open" in words
    assert world["fake"].writes == []


def test_a_flood_incident_of_one_source_offers_its_tripwire(world, calls):  # noqa: F811
    """A scan over 50 packets a second meets the flood rule after its 30 s hold, so its
    watching row has joined the flood by the time a person opens it: the flood incident's card
    offers Watch its ports… too, previewed the same way, nothing sent."""
    from tests.test_sdn_incidents import a_pass, det
    f = dict(det(1, H1, "flood", conn="lab-controller"), basis="rate")
    a_pass([f])
    (row,) = LP.awaiting(NET)["rows"]
    html = page(world)
    assert f'hx-post="/v2/sdn/watch/{row["id"]}/tripwire' in html
    card = world["client"].post(f"/v2/sdn/watch/{row['id']}/tripwire", data={"list": NET})
    text = unescape(card.get_data(as_text=True))
    assert card.status_code == 200, text
    assert "16 tripwires on switch 0000000000000001 (" in text and f"for {H1}: TCP 21" in text
    assert world["fake"].writes == []


def test_an_incident_a_watch_joined_keeps_the_watch_s_tripwire(world, calls):  # noqa: F811
    """The Lab 9 demo rehearsal (2026-12-01): a High packet rate watch joined a flood incident
    after its 30 s window, and Watch its ports… went with it, so the tripwire path needed a
    press inside 30 s. The flood here names no source (a transit switch's), so its own offer
    would be refused; the incident the watch began as keeps the watch's, drawn enabled, and
    pressed it previews the watch's source's tripwires, nothing sent."""
    from tests.test_sdn_incidents import a_pass, det
    w = watched(rate())
    f = dict(det(1, None, "flood", conn="lab-controller"), basis="rate", port=w["detection"]["port"])
    a_pass([f])
    (row,) = LP.awaiting(NET)["rows"]
    assert row["began_as"]["watch"] == w["id"], "premise: the watch joined this incident"
    html = page(world)
    i = html.index(f'hx-post="/v2/sdn/watch/{row["id"]}/tripwire')
    assert "data-refused" not in html[i:i + 1200], html[i:i + 1200]
    card = world["client"].post(f"/v2/sdn/watch/{row['id']}/tripwire", data={"list": NET})
    text = unescape(card.get_data(as_text=True))
    assert card.status_code == 200, text
    assert f"for {H1}: TCP 21" in text
    assert world["fake"].writes == []


@pytest.mark.parametrize("others", [["198.51.100.12"], ["2001:db8::12"]], ids=["ipv4", "ipv6"])
def test_a_flood_of_several_sources_a_watch_joined_offers_no_one_host(world, calls, others):  # noqa: F811
    """The review of the rehearsal's fixes (1): a flood naming several sources on the port is
    the person's to pick a host from, as its drop and rate limit forms make them; the watch
    that joined it by the port is never taken as its source. The control stays disabled saying
    why, and pressed, the route refuses it the same way, nothing sent."""
    from tests.test_sdn_incidents import a_pass, det
    w = watched(rate())
    f = dict(det(1, None, "flood", conn="lab-controller"), basis="rate",
             port=w["detection"]["port"], sources=[H1] + others)
    a_pass([f])
    (row,) = LP.awaiting(NET)["rows"]
    assert row["began_as"]["watch"] == w["id"], "premise: the watch joined this incident"
    html = page(world)
    i = html.index(f'hx-post="/v2/sdn/watch/{row["id"]}/tripwire')
    assert 'data-refused="Not available: the row names no one source address to watch"' \
        in html[i:i + 1500]
    r = world["client"].post(f"/v2/sdn/watch/{row['id']}/tripwire", data={"list": NET})
    assert r.status_code == 409 and "names no one source address" in unescape(
        r.get_data(as_text=True))
    assert world["fake"].writes == []


def test_a_large_packet_stream_draws_no_tripwire(world):
    from tests.test_sdn_watch_propose import stream
    w = watched(stream())
    assert f'/v2/sdn/watch/{w["id"]}/tripwire' not in page(world)
    assert LP.watching(NET)["rows"]
