"""Phase 8's 8.0b (2026-10-25; PHASE8_PLAN 13.1, 15.8, 15.12): Settings › Installation's
AI (hosted) card, through the real routes as a verified person, the adapter replaced so no
test reaches a network.

- The card draws on the Connections tab, hosted AI off by default, the key not set, the caps,
  today's spend.
- Replace… stores the key as a secret, records the field's name and never its value, never
  draws it back; its Test is refused while hosted AI is off, and nothing is sent.
- Allow needs a stored key, the cost terms accepted and a reason of 10 to 300 characters
  (board AI5, C1953: each one missing is named and nothing is written); it writes who, when
  and the reason and records them with what was accepted; Turn off empties it and records it;
  off again writes nothing.
- Test, allowed and keyed, is one call through the gateway as the person who pressed it, its
  word echoed, recorded, and announces `ai_calls`.
- The day cap saves as a number; a word is refused, and there is no maximum (a large increase
  asks first: tests/test_ai_day_cap.py).
"""
import json
import re
from html import unescape

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

KEY = "sk-ant-planted-card-key-0123456789"


def _get(n, path):
    r = n["client"].get(path)
    return r, r.get_data(as_text=True)


def _post(n, path, data=None):
    r = n["client"].post(path, data=data or {}, headers={"HX-Request": "true"})
    return r, r.get_data(as_text=True)


def _card(html):
    m = re.search(r'<section class="card set-card[^"]*" id="card-ai".*?</section>', html, re.S)
    assert m, "no AI card"
    return re.sub(r"\s+", " ", m.group(0))


def _page(n):
    return _get(n, "/v2/settings/installation?tab=ai")[1]


def _loaded(n):
    m = re.search(r'id="form-ai".*?name="loaded" value=\'([^\']*)\'', _page(n), re.S)
    assert m, "the AI card draws no loaded field"
    return unescape(m.group(1))


def _record(n):
    p = n["dir"] / "settings_record.jsonl"
    return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []


@pytest.fixture
def no_send(monkeypatch):
    from modules.ai import anthropic_adapter

    def refuse(*a, **k):
        raise AssertionError("a call was sent")
    monkeypatch.setattr(anthropic_adapter, "send", refuse)


def test_the_card_draws_off_by_default(networks, no_send):
    card = _card(_page(networks))
    assert "AI (hosted)" in card and "Hosted AI" in card
    assert ">off<" in card and "every call is refused until a person allows hosted AI" in card
    assert "API key" in card and ">not set<" in card
    assert 'name="ai_cap_usd_per_call"' not in card, "a call's cap is its task's (retiring)"
    assert 'name="ai_cap_usd_per_day"' in card and 'value="1.50"' in card
    assert '<span class="in-usd"><input id="f-ai-ai_cap_usd_per_day"' in card, "the $ is the field's"
    assert "Spent today" in card and "$0.00" in card and "in 0 calls today" in card
    # C2363: off is what the card does, not only what it says: its Test is pressed, nothing is
    # sent (`no_send`), the card says the test was not sent, and it reads off after it.
    r, html = _post(networks, "/v2/settings/installation/card/ai/test")
    assert r.status_code == 200 and "Test not sent" in _card(html)
    assert ">off<" in _card(_page(networks))


def test_the_card_draws_each_task_s_pinned_model_and_prices_read_only(networks, no_send):
    """The operator, 2026-10-25: task → model (its exact id) → input and output price per
    million tokens → the page and the date; each task's cap from its pin."""
    from modules.ai import profiles
    from modules.money import usd
    from tests.test_explain_beta import _files
    kept = _files(networks["dir"])
    html = _page(networks)
    assert _files(networks["dir"]) == kept, "drawing the AI card wrote to the store"
    card = unescape(_card(html))
    for name, t in profiles.TASKS.items():
        p = profiles.MODELS[t["model"]]["price"]
        row = re.search(r'<tr data-task="' + name + r'"><td>' + re.escape(t["words"])
                        + r"</td>(.*?)</tr>", card)
        assert row, name
        cells = row.group(1)
        assert t["model"] in cells and f"{usd(p['input'], True)} / {usd(p['output'], True)}" in cells, cells
        assert usd(profiles.cap_per_call(name), True) in cells, cells
    assert profiles.PRICES_SOURCE in card and f"read {profiles.PRICES_AS_OF}" in card
    assert "older than" not in card, "fresh prices say no staleness"
    assert '<input' not in card.split('class="set-prices"')[1].split("</div>")[0], "read-only"


def test_the_card_says_when_the_prices_are_older_than_90_days(networks, no_send, monkeypatch):
    from modules.ai import profiles
    import datetime
    real = profiles.table
    later = (datetime.date.fromisoformat(profiles.PRICES_AS_OF)
             + datetime.timedelta(days=99)).isoformat()
    monkeypatch.setattr(profiles, "table", lambda today=None: real(today=later))
    card = unescape(_card(_page(networks)))
    assert "99 days ago, older than 90; read the page again and update the table" in card
    # C2363: the words are the table's own judgement, which the card draws.
    got = profiles.table()
    assert (got["age_days"], got["stale"], got["stale_days"]) == (99, True, 90)


def test_replace_stores_the_key_never_draws_it_and_its_test_is_refused_while_off(networks,
                                                                                 no_send):
    r, html = _post(networks, "/v2/settings/installation/card/ai/replace",
                    {"anthropic_api_key": KEY})
    card = _card(html)
    assert r.status_code == 200 and "API key replaced" in card and KEY not in html
    # C1678: the installation's own setting refused it, so it reads as information, muted,
    # naming why; red is only for a call that failed.
    said = card.split('data-tested="off"', 1)
    assert len(said) == 2 and "notice-muted" in said[0].rsplit("<div", 1)[1], card
    assert "Test not sent" in said[1] and "Not sent: hosted AI is off until allowed" in said[1]
    assert "Test failed" not in card and "notice-danger set-result" not in card
    from modules.secrets_store import SECRET_KEYS, get_secret
    assert get_secret("anthropic_api_key") == KEY
    # Sealed at rest, never in clear in the settings file (the operator, 2026-10-25: a test
    # fails if anthropic_api_key leaves SECRET_KEYS).
    from modules.config import USER_SETTINGS_FILE
    assert "anthropic_api_key" in SECRET_KEYS
    with open(USER_SETTINGS_FILE, encoding="utf-8") as fh:
        stored = json.load(fh)["anthropic_api_key"]
    assert KEY not in stored and stored.startswith("enc:v1:"), "the key is sealed at rest"
    (row,) = [x for x in _record(networks) if x["kind"] == "card_replace"]
    assert row["card"] == "ai" and row["fields"] == ["anthropic_api_key"]
    assert KEY not in json.dumps(_record(networks))
    _r, form = _get(networks, "/v2/settings/installation/card/ai/replace")
    assert "makes one small, recorded call to the model" in form


def test_the_card_s_test_is_an_ai_control_and_save_replace_allow_stay_usable(networks, no_send,
                                                                            monkeypatch):
    """PHASE8_PLAN 15.13, through the Installation page's real route: the AI card's Test
    carries the AI mark with its task, model and cap; while hosted AI cannot answer it is
    disabled with the reason in place (the card's link for a person who may configure), and
    Save, Replace… and Allow beside it need no AI and are never disabled for it."""
    from tests import ai_controls_check as AIC

    def get():
        return _page(networks)

    def parity(html):
        card = re.search(r'<section class="card set-card[^"]*" id="card-ai".*?</section>', html,
                         re.S).group(0)
        save = re.findall(r'<button type="submit" class="btn btn-primary btn-small"[^>]*>', card)
        allow = re.findall(r'<form class="set-form" id="form-ai-allow".*?<button[^>]*>', card,
                           re.S)
        assert len(save) == 1 and len(allow) == 1, (save, allow)
        assert "data-ai-off" not in save[0] and "data-ai-off" not in allow[0]
        assert "/installation/card/ai/replace" in card, "Replace… is drawn"
    AIC.check_screen(monkeypatch, get, "ai_card_test", parity)


@pytest.mark.parametrize("reason", ["", "too short", "x" * 301])
def test_allow_needs_a_reason_of_its_bounds(networks, no_send, reason):
    _key()
    r, html = _post(networks, "/v2/settings/installation/ai/allow",
                    {"reason": reason, "terms": "on"})
    assert r.status_code == 409 and "a reason of 10 to 300 characters is required" in html
    assert "the cost terms are not accepted" not in html and "no API key is stored" not in html
    from modules.settings_schema import get_setting
    assert get_setting("ai_hosted", {}) == {} and _record(networks) == []


def _key():
    from modules.secrets_store import set_secret
    set_secret("anthropic_api_key", KEY)


WHY = "the lab's proof of concept, capped"


@pytest.mark.parametrize("key,sent,missing", [
    (False, {"reason": WHY, "terms": "on"}, "no API key is stored (Replace… on this card)"),
    (True, {"reason": WHY}, "the cost terms are not accepted"),
    (True, {"reason": WHY, "terms": "yes"}, "the cost terms are not accepted"),
    (True, {"reason": WHY, "provider_limit": "on"}, "the cost terms are not accepted"),
])
def test_a_step_not_done_keeps_hosted_ai_off_and_is_named(networks, no_send, key, sent, missing):
    """PHASE8_PLAN 18.3 rule 7 (C1953): AI stays off until a key is stored and the cost terms
    are accepted, whatever a browser sends; the refusal names that step alone."""
    from modules.ai import gateway
    if key:
        _key()
    r, html = _post(networks, "/v2/settings/installation/ai/allow", sent)
    assert r.status_code == 409
    assert f"{missing}: hosted AI stays off" in unescape(html)
    assert not gateway.hosted_allowed()["allowed"] and _record(networks) == []


def test_every_step_missing_is_named_at_once(networks, no_send):
    _r, html = _post(networks, "/v2/settings/installation/ai/allow", {})
    words = unescape(html)
    at = [words.index(w) for w in ("no API key is stored", "the cost terms are not accepted",
                                   "a reason of 10 to 300 characters is required")]
    assert at == sorted(at) and _record(networks) == []


def test_the_steps_lead_the_card_while_ai_is_off_and_leave_once_it_is_on(networks, no_send):
    """The steps are drawn from what is stored: Allow is disabled naming the key until one is
    stored, and an installation already allowed (before the terms were asked) sees none of
    it and is not stopped."""
    from modules import installation_settings as I
    from modules.ai import gateway
    from modules.settings_schema import write_settings

    def allow(html):
        return re.search(r'<form class="set-form" id="form-ai-allow".*?</form>',
                         _card(html), re.S)
    first = allow(_page(networks))
    assert first and "Four steps turn hosted AI on" in first.group(0)
    assert 'disabled title="No API key is stored: step 1"' in first.group(0)
    _key()
    assert "No API key is stored" not in allow(_page(networks)).group(0)
    assert I.card("ai")["cap_words"] in first.group(0)
    write_settings({"ai_hosted": {"by": "t", "at": "2026-10-27T00:00:00Z",
                                  "reason": "allowed before the terms were asked"}}, actor="t")
    assert gateway.hosted_allowed()["allowed"] and allow(_page(networks)) is None


@pytest.mark.parametrize("limit,said", [({"provider_limit": "on"}, "said to be set"),
                                        ({}, "not said")])
def test_the_record_says_what_was_accepted_and_the_stored_allowance_does_not(networks, no_send,
                                                                             limit, said):
    """The acceptance is in the record alone: a key the release before does not know, in the
    stored allowance, would refuse the whole settings file after a rollback."""
    from modules import history_sources, installation_settings as I
    from modules.ai import profiles
    from modules.settings_schema import get_setting
    _key()
    _post(networks, "/v2/settings/installation/ai/allow",
          dict({"reason": WHY, "terms": "on"}, **limit))
    assert set(get_setting("ai_hosted", {})) == {"by", "at", "reason"}
    (row,) = [x for x in _record(networks) if x["kind"] == "ai_hosted_allow"]
    words = [I.change_words(c) for c in row["changes"]]
    assert words == [f"Cost terms not accepted → accepted, at the prices read "
                     f"{profiles.PRICES_AS_OF}",
                     f"The provider's own limit not said → {said}"]
    got = history_sources.installation_settings({"device": "", "since": 0, "until": None})
    (event,) = [e for e in got["events"] if "hosted AI allowed" in e["what"]]
    assert "; ".join(words) in json.dumps(event, ensure_ascii=False)


def test_allow_writes_who_when_and_why_and_turn_off_empties_it(networks, no_send):
    why = "the lab's proof of concept, workspace capped at its monthly limit"
    _key()
    r, html = _post(networks, "/v2/settings/installation/ai/allow",
                    {"reason": why, "terms": "on"})
    card = _card(html)
    assert r.status_code == 200 and "Hosted AI allowed" in card and why in unescape(card)
    from modules.settings_schema import get_setting
    got = get_setting("ai_hosted", {})
    assert got["reason"] == why and got["by"] and got["at"]
    allow = [x for x in _record(networks) if x["kind"] == "ai_hosted_allow"]
    assert len(allow) == 1 and allow[0]["reason"] == why
    r, html = _post(networks, "/v2/settings/installation/ai/off")
    assert r.status_code == 200 and "Hosted AI turned off" in _card(html)
    assert get_setting("ai_hosted", {}) == {}
    assert [x["kind"] for x in _record(networks)][-1] == "ai_hosted_off"
    r, html = _post(networks, "/v2/settings/installation/ai/off")
    assert "Already off" in _card(html)
    assert [x["kind"] for x in _record(networks)].count("ai_hosted_off") == 1


def test_a_test_allowed_and_keyed_is_one_recorded_call_as_the_person(networks, monkeypatch):
    from modules.ai import anthropic_adapter, calls, connection
    from modules.secrets_store import set_secret

    set_secret("anthropic_api_key", KEY)
    _post(networks, "/v2/settings/installation/ai/allow",
          {"reason": WHY, "terms": "on"})
    sent = []

    def echo(body, key, **_kw):          # the adapter's keywords (progress, 7b0bb884)
        sent.append(json.dumps(body))
        if "echo" not in json.dumps(body["output_config"]):
            # Premise corrected (the operator, 2026-11-15): the Test also sends each AI
            # troubleshooting schema once (`connection.compile_check`); its call stops at
            # max_tokens, as a compiled schema's does.
            return anthropic_adapter.Reply(
                status=200, body={"content": [{"type": "text", "text": "{"}],
                                  "stop_reason": "max_tokens",
                                  "usage": {"input_tokens": 90, "output_tokens": 64}})
        word = body["messages"][0]["content"].split("\n")[1]
        return anthropic_adapter.Reply(
            status=200, body={"content": [{"type": "text", "text": json.dumps({"echo": word})}],
                              "stop_reason": "end_turn",
                              "usage": {"input_tokens": 90, "output_tokens": 9}})
    monkeypatch.setattr(anthropic_adapter, "send", echo)
    r, html = _post(networks, "/v2/settings/installation/card/ai/test")
    card = _card(html)
    assert r.status_code == 200 and "Test passed" in card and "answered" in card
    # The ping, then one call per troubleshooting schema; none carries the key.
    assert len(sent) == 1 + len(connection.compiled_schemas())
    assert all(KEY not in s for s in sent)
    rows = calls.read()["rows"]
    (row,) = [r for r in rows if r.get("prompt") == "ping.v1"]
    compiled = [r for r in rows if r is not row]
    assert row["verdict"] == "ok" and row["feature"] == "connection_check" and row["actor"]
    assert [c["verdict"] for c in compiled] == ["max_tokens"] * len(compiled)
    # On troubleshooting's own model, the compile check's task (the operator, 2026-11-15).
    assert [c["feature"] for c in compiled] == ["compile_check"] * len(compiled)
    assert all(c["actor"] == row["actor"] for c in compiled)
    assert "ai_calls" in r.headers.get("X-NMAS-Invalidates", "")


def test_the_day_cap_saves_as_a_number_and_refuses_a_word(networks, no_send):
    """A word is refused. A program maximum is not (the operator, 2026-10-27: limits are the
    customer's): $99 from $0.75 is a large increase, so the card asks first and writes nothing
    until its Save (tests/test_ai_day_cap.py holds the rest)."""
    from modules.settings_schema import get_setting
    r, html = _post(networks, "/v2/settings/installation/card/ai/save",
                    {"ai_cap_usd_per_day": "0.75", "ai_cap_day_boundary": "UTC",
                     "loaded": _loaded(networks)})
    assert r.status_code == 200 and "Saved</strong>" in _card(html)
    assert get_setting("ai_cap_usd_per_day") == 0.75
    r, html = _post(networks, "/v2/settings/installation/card/ai/save",
                    {"ai_cap_usd_per_day": "lots", "ai_cap_day_boundary": "UTC",
                     "loaded": _loaded(networks)})
    assert r.status_code == 409 and "is not a positive amount in US dollars" in html
    r, html = _post(networks, "/v2/settings/installation/card/ai/save",
                    {"ai_cap_usd_per_day": "99", "ai_cap_day_boundary": "UTC",
                     "loaded": _loaded(networks)})
    assert r.status_code == 200 and "A large increase" in _card(html)
    assert get_setting("ai_cap_usd_per_day") == 0.75
