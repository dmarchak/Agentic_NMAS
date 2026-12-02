"""The configuration egress class (C4431; `modules/ai/egress_classes.py`, `routes/ai_classes_v2.py`,
`modules/ai/read_loop.py`): the operator, 2026-12-01, "Ultimately couldn't nearly everything be
done just by editing and deploying intent and using show commands". The model could not read a
device's configuration (the golden, `show_config`) because the class was never built, so it
refused to plan what it could not see.

- **Off by default** on every network, saying why (never "not built yet"); the read loop refuses
  a configuration read naming the class;
- **Turn on** by the device state class's own path (`turn_on`, a verified person, a reason of at
  least three words, recorded); the loop then allows the read; **turn off** is one press;
- **each class its own**: device state on leaves configuration off, and the other way round;
- **the golden reaches the model** with each secret line dropped whole, never the whole golden
  withheld for one secret line (a multi-line leaf is text; `read_loop._masked_leaves`);
- **the card** draws configuration's Turn on…, its reason form, and Turn off once on.
"""

import json

import pytest

from modules.ai import egress_classes as E
from modules.ai import read_loop as RL
from tests.test_device_state_class import BASE, NET, REASON, nets  # noqa: F401 (the fixture)

PERSON = dict(actor="op@example.com", actor_verified="access", person=True)

# The read loop's check, on one planted configuration operation (read_loop's own shape).
FAMILY = RL.ReadFamily(name="planted", transport="http", egress_class="device_state",
                       operations=(RL.Operation("golden", args={}, sends=(("GET", "/g"),),
                                                egress_class="configuration"),),
                       run=lambda op, args, requests, scope: "answered")


def _loop_verdict(network):
    (got,) = RL.check(FAMILY, [{"op": "golden", "args": {}, "why": "to see its route-maps",
                                "hypothesis": "no route-map sets local preference"}],
                      network=network, scope={})
    return got


def test_off_by_default_saying_why_and_the_loop_refuses_naming_the_class(nets):
    for network in ("Default", "Branch", "Lab-3"):
        got = E.configuration_allowed(network)
        assert got["allowed"] is False
        assert "off by default, and no admin has turned it on" in got["why"]
        assert "ai_configuration_class is false" in got["why"]
    E.turn_on_device_state(NET, REASON, **PERSON)
    verdict = _loop_verdict(NET)
    assert verdict["verdict"] == "refused"
    assert verdict["reason"].startswith("the configuration class is off for Branch: off by "
                                        "default"), verdict["reason"]
    assert "not built yet" not in verdict["reason"]


def test_turn_on_by_the_shared_path_then_the_loop_allows_then_off(nets):
    E.turn_on_device_state(NET, REASON, **PERSON)
    got = E.turn_on(NET, "read route maps for planning", cls="configuration", **PERSON)
    assert got["ok"] and got["words"] == "Configuration turned on for Branch by op@example.com"
    assert got["recorded"] is True
    assert E.configuration_allowed(NET) == {"allowed": True, "why": ""}
    assert _loop_verdict(NET)["verdict"] == "allowed"
    off = E.turn_off(NET, cls="configuration", **PERSON)
    assert off["ok"] and "no configuration line leaves the host" in off["words"]
    assert E.configuration_allowed(NET)["allowed"] is False
    assert E.device_state_allowed(NET)["allowed"] is True, "device state stays its own"


def test_each_class_its_own(nets):
    E.turn_on(NET, "read route maps for planning", cls="configuration", **PERSON)
    assert E.device_state_allowed(NET)["allowed"] is False
    assert E.configuration_allowed("Default")["allowed"] is False


@pytest.mark.parametrize("kw,said", [
    (dict(reason="two words"), "the reason given has 2"),
    (dict(person=False), "turning the configuration class on is an admin's decision"),
])
def test_turn_on_is_refused_with_nothing_written(nets, kw, said):
    spec = dict(PERSON, reason="read route maps for planning")
    spec.update(kw)
    reason = spec.pop("reason")
    with pytest.raises(E.ClassRefused, match=said):
        E.turn_on(NET, reason, cls="configuration", **spec)
    assert E.configuration_allowed(NET)["allowed"] is False


def test_an_unknown_class_is_refused():
    with pytest.raises(E.ClassRefused, match="'topology' is not a class a person turns on"):
        E.turn_on(NET, "read route maps for planning", cls="topology", **PERSON)


def test_the_class_is_cardless_and_each_networks_own():
    from modules import settings_scope as S
    assert "ai_configuration" in S.CARDLESS and "ai_configuration" in S.OWN_ONLY
    assert S.scope_of(E.CONFIGURATION_SETTING) == (S.NETWORK, "ai_configuration")


# ── The golden reaches the model, each secret line dropped ──────────────────────────────────

GOLDEN = "\n".join([
    "hostname edge1",
    "enable secret 9 $9$abcdefghijk$LMNOPQRSTUVWXYZ012345",
    "route-map LP-IN permit 10",
    " set local-preference 200",
    "router bgp 65001",
    " neighbor 192.0.2.6 route-map LP-IN in",
    " neighbor 2001:db8::6 route-map LP-IN in",
])


def test_a_golden_leaf_keeps_every_line_but_the_secret():
    """A structured answer's multi-line leaf is masked as text: the secret line is dropped
    and counted, the route-map and both neighbours' lines (IPv4 and IPv6) are kept."""
    text, withheld = RL.masked({"device": "edge1", "golden": GOLDEN})
    body = json.loads(text)
    assert "$9$abcdefghijk" not in text and withheld == 1
    assert body["golden"].split("\n") == [
        "hostname edge1", "route-map LP-IN permit 10", " set local-preference 200",
        "router bgp 65001", " neighbor 192.0.2.6 route-map LP-IN in",
        " neighbor 2001:db8::6 route-map LP-IN in", "(1 line withheld: a secret's shape)"]


def test_a_one_line_leaf_with_a_secret_is_still_withheld_whole():
    text, withheld = RL.masked({"note": "key 1 md5 PlantedKeyValue9"})
    assert json.loads(text) == {"note": RL.WITHHELD_LEAF} and withheld == 1


# ── The card ────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def client(nets):  # noqa: F811 (the imported fixture)
    import app as A
    return A.app.test_client()


def _row(client):
    html = client.get("/v2/settings/network/Branch?tab=network").get_data(as_text=True)
    return html.split('data-ai-class="configuration"', 1)[1].split("</tr>", 1)[0]


def test_the_card_turns_configuration_on_then_off(client):
    row = _row(client)
    assert ">off<" in row and "Turn on…" in row and "Turn off" not in row
    form = client.get(f"{BASE}/configuration/on").get_data(as_text=True)
    assert 'name="reason"' in form and "Turn configuration on for Branch" in form
    assert "Turn device state on" not in form
    r = client.post(f"{BASE}/configuration/on", data={"reason": "read route maps here"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200, html[:300]
    assert "Configuration turned on for Branch by" in html
    assert E.configuration_allowed(NET)["allowed"] is True
    assert E.device_state_allowed(NET)["allowed"] is False
    row = _row(client)
    assert ">on<" in row and "Turn off" in row
    r = client.post(f"{BASE}/configuration/off")
    assert r.status_code == 200 and "Configuration turned off for Branch" in r.get_data(
        as_text=True)
    assert E.configuration_allowed(NET)["allowed"] is False
