"""The AI features a person presses, one switch each (`modules/ai/pressed.py`; PHASE8_PLAN 18.3
rule 3, board AI3's decision 4; C1953 part 2), through the real settings file, record of AI
calls, gateway and card, with a fake provider: nothing reaches a network.

- Off, a press is refused before the key is read, recorded, and nothing is sent; another
  feature's press still goes; on again, it goes.
- A count of a press's prompt sends nothing either.
- A background call is its own switch's alone.
- Every pinned task is either switched here or named with the control that holds it.
- The control is drawn disabled with the reason and a link to the card.
"""
import pytest

from modules.ai import anthropic_adapter as A
from modules.ai import calls, connection, controls, gateway, pressed, profiles, triggers
from tests.ai_person import pressed_by
from tests.test_ai_background import ADMIN, _call, _on, bg  # noqa: F401 (the fixture)
from tests.test_ai_gateway import KEY, own_record  # noqa: F401 (the fixture)
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture)

PERSON = "person@example.com"


def _press(w, task, send=None):
    with pressed_by(PERSON):
        return gateway.ask(task, ("ping", 1), connection.Ping, {"word": "w"}, actor=PERSON,
                           trigger=triggers.person(PERSON), send=send or w.send)


def _set(**values):
    from modules.settings_schema import write_settings
    out = write_settings(values)
    assert out["ok"], out


@pytest.fixture
def typed(monkeypatch):
    """The tasks pressed here declare the ping's one part as typed."""
    for task in pressed.SWITCH_OF:
        monkeypatch.setitem(gateway.TYPED_PARTS, task, ("word",))


def test_off_a_press_is_refused_before_the_key_and_recorded_and_on_it_goes(bg, typed,  # noqa: F811
                                                                           monkeypatch):
    _set(ai_press_change_record=False)
    keys = []
    monkeypatch.setattr(gateway, "_api_key", lambda: keys.append(1) or KEY)
    got = _press(bg, "change_record")
    assert (got["ok"], got["error"]) == (False, "feature_off") and bg.sent == [] and keys == []
    assert got["detail"] == ("“Draft a change record” is turned off for this installation "
                             "(Settings › Installation › AI, Features a person presses)")
    (row,) = calls.read()["rows"]
    assert (row["verdict"], row["feature"], row["trigger"]["kind"]) == (
        "feature_off", "change_record", "person")
    assert _press(bg, "nl_query").get("error") != "feature_off", "another feature's is its own"
    _set(ai_press_change_record=True)
    assert _press(bg, "change_record").get("error") != "feature_off"
    assert len(bg.sent) == 2


@pytest.mark.parametrize("task", sorted(pressed.SWITCH_OF))
def test_each_task_is_held_by_its_own_switch(bg, typed, task):  # noqa: F811
    """Every other switch off leaves this task's press; its own off refuses it."""
    key = pressed.SWITCH_OF[task][0]
    others = {k: False for k, _w in pressed.SWITCH_OF.values() if k != key}
    _set(**others)
    assert pressed.refusal(task) == "" and _press(bg, task).get("error") != "feature_off"
    _set(**dict({k: True for k in others}, **{key: False}))
    assert _press(bg, task)["error"] == "feature_off"


def test_a_feature_turned_off_has_no_prompt_counted(bg):  # noqa: F811
    """The provider's count is a request too: a switched-off feature's makes none."""
    _set(ai_press_ask_in_words=False)
    with pressed_by(PERSON):
        c = gateway.counter("nl_query", ("ping", 1), actor=PERSON,
                            trigger=triggers.person(PERSON),
                            count=lambda body, key: pytest.fail("counted"))
    assert c.allowed is False and "“Ask in words” is turned off" in c.why_not


def test_a_background_call_is_its_own_switch_s_alone(bg, monkeypatch):  # noqa: F811
    """A person's Classify turned off leaves the SDN loop's; the loop's being on does not let
    a person's through."""
    monkeypatch.setitem(pressed.SWITCH_OF, "connection_check", ("ai_press_sdn_classify", "X"))
    _set(ai_press_sdn_classify=False)
    _on("Lab")
    assert _call(bg, "Lab")["ok"] is True and len(bg.sent) == 1
    assert _press(bg, "connection_check")["error"] == "feature_off" and len(bg.sent) == 1


def test_settings_that_cannot_be_read_leave_it_off_and_say_so(monkeypatch):
    def broken():
        raise OSError("planted")
    monkeypatch.setattr(pressed, "_stored", broken)
    words = pressed.refusal("explain")
    assert "could not be read (OSError)" in words and "treated as off" in words
    assert pressed.refusal("assistant") == "", "a task with its own control is not asked here"


@pytest.mark.parametrize("value", [None, "on", 1])
def test_only_a_stored_true_is_on(monkeypatch, value):
    monkeypatch.setattr(pressed, "_stored", lambda: {"ai_press_explain": value})
    assert "is turned off" in pressed.refusal("sdn_explain")


def test_every_pinned_task_is_switched_or_says_what_holds_it():
    """A task added later is given its switch or its reason: neither is a silence."""
    from modules.installation_settings import CARDS
    from modules.settings_schema import DEFAULTS

    assert len(profiles.TASKS) >= 14, "the scan's floor"
    assert set(pressed.SWITCH_OF) | set(pressed.ELSEWHERE) == set(profiles.TASKS)
    assert not set(pressed.SWITCH_OF) & set(pressed.ELSEWHERE)
    keys = {k for k, _w in pressed.SWITCH_OF.values()}
    assert {f["key"] for f in CARDS["pressed"]["fields"]} == keys == set(pressed._stored())
    assert {f["key"]: f["label"] for f in CARDS["pressed"]["fields"]} == dict(
        pressed.SWITCH_OF.values()), "the card names each as its refusal does"
    assert all(DEFAULTS[k] is True for k in keys), "on by default, as the release before"


def test_the_control_says_it_in_the_gateway_s_order_and_links_the_card(bg, monkeypatch):  # noqa: F811
    from flask import Flask

    _set(ai_press_explain=False)
    monkeypatch.setattr(controls, "_key_set", lambda: False)
    got = controls.readiness("explain")
    assert (got["ready"], got["kind"]) == (False, "feature_off"), "before the key"
    assert "“Explain an alert” is turned off" in got["reason"]
    assert controls.readiness("intent_patch")["kind"] == "no_key"
    app = Flask(__name__)
    app.add_url_rule("/v2/settings/installation", "settings_v2.installation", lambda: "")
    with app.test_request_context("/"):
        assert controls.control("explain")["settings_url"].endswith("tab=ai#card-pressed")
        assert controls.control("intent_in_words")["settings_url"].endswith("tab=ai#card-ai")


def test_the_card_s_save_turns_one_off_and_its_page_says_so(networks, monkeypatch):  # noqa: F811
    """The card's Save as its page sends it: an unticked switch is off, recorded with who, and
    History › Query's Ask in words is drawn disabled with the reason; ticked again, usable."""
    from modules import installation_settings as I
    from modules.settings_schema import get_setting
    from tests.test_installation_settings import _card_save, _get

    monkeypatch.setattr(controls, "_hosted", lambda: {"allowed": True})
    page = "/v2/history/query/ask/metrics/region"     # the region its page's slot asks (C3166)
    every = {k: "on" for k, _w in pressed.SWITCH_OF.values()}
    r, html = _card_save(networks, "pressed", {k: v for k, v in every.items()
                                               if k != "ai_press_ask_in_words"})
    assert r.status_code == 200 and "Ask in words on → off" in html
    assert get_setting("ai_press_ask_in_words") is False
    assert get_setting("ai_press_explain") is True, "only the one unticked moved"
    (row,) = I.changes(kinds=("card_save",))["rows"]
    assert (row["card"], row["fields"]) == ("pressed", ["ai_press_ask_in_words"])
    _r, html = _get(networks, page)
    assert 'data-ai-off="feature_off"' in html and "#card-pressed" in html
    _card_save(networks, "pressed", every)
    assert get_setting("ai_press_ask_in_words") is True
    assert 'data-ai-off="feature_off"' not in _get(networks, page)[1]
