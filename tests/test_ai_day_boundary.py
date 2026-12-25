"""The AI day cap's day, stated (the operator, 2026-10-26: "make it explicit in the product";
modules/ai/calls.py `today`, `resets_at`, `reset_info`; setting `ai_cap_day_boundary`, UTC by
default).

- The day and its reset: UTC by default; a zone's midnight when stated, its daylight-saving
  change followed (America/Denver leaves DST on 1 Nov 2026). Across every hour from 30 Oct to
  3 Nov the reset is the first instant of the next day, the one the counter turns over at.
- The counter (`spent_usd`) and the gateway's refusal count the stated day.
- The AI card states the boundary beside the cap, saves a zone and refuses a name the zone
  database lacks, and says "resets" with the same instant the counter uses; an AI control's
  day-cap reason says it too.
- In Firefox, its zone America/Denver: "resets 18:00 MDT" on 26 Oct, "17:00 MST" on 1 Nov,
  each with its UTC (00:00) on the hover.
"""
import datetime
import json
import re

import pytest

from modules.ai import triggers
from tests.ai_person import pressed_by
from modules.ai import anthropic_adapter as A
from modules.ai import calls, connection, gateway

UTC = datetime.timezone.utc


def _at(text):
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


# ── the day and its reset ────────────────────────────────────────────────────

@pytest.mark.parametrize("now,zone,day,reset", [
    ("2026-10-26T13:00:00Z", "UTC", "2026-10-26", "2026-10-27T00:00:00Z"),
    ("2026-10-26T23:59:59Z", "UTC", "2026-10-26", "2026-10-27T00:00:00Z"),
    ("2026-10-27T03:00:00Z", "America/Denver", "2026-10-26", "2026-10-27T06:00:00Z"),
    # Denver's last MDT day, and its first MST one: midnight is 06:00 UTC, then 07:00.
    ("2026-10-31T12:00:00Z", "America/Denver", "2026-10-31", "2026-11-01T06:00:00Z"),
    ("2026-11-01T12:00:00Z", "America/Denver", "2026-11-01", "2026-11-02T07:00:00Z"),
], ids=["utc", "utc-last-second", "denver-evening", "denver-before-dst-ends",
        "denver-after-dst-ends"])
def test_the_day_and_its_reset(now, zone, day, reset):
    assert calls.today(_at(now), zone) == day
    assert calls.resets_at(_at(now), zone).strftime("%Y-%m-%dT%H:%M:%SZ") == reset


@pytest.mark.parametrize("zone", ["UTC", "America/Denver"])
def test_the_reset_is_where_the_counter_turns_over_across_a_dst_change(zone):
    start = _at("2026-10-30T00:00:00Z")
    for hour in range(0, 24 * 5):
        now = start + datetime.timedelta(hours=hour)
        reset = calls.resets_at(now, zone)
        before = calls.day_of(reset - datetime.timedelta(seconds=1), zone)
        assert before == calls.today(now, zone), (now, reset)
        nxt = (datetime.date.fromisoformat(before) + datetime.timedelta(days=1)).isoformat()
        assert calls.day_of(reset, zone) == nxt, (now, reset)
        info = calls.reset_info(now, zone)
        assert info["at"] == reset.strftime("%Y-%m-%dT%H:%M:%SZ") and calls.today(now, zone) == before
        if zone == "America/Denver":
            assert info["zone_hm"] == "00:00" and info["utc"] in ("06:00", "07:00")


def test_a_days_start_is_said_in_utc_whatever_the_hosts_zone():
    # `day_start` answers an aware UTC datetime (its docstring), so a caller that writes it
    # with a "Z", as the reset's is written, says the instant; never the host's local time.
    import os
    import time
    was = os.environ.get("TZ")
    os.environ["TZ"] = "Asia/Tokyo"
    time.tzset()
    try:
        start = calls.day_start("2026-10-26", "America/Denver")
    finally:
        if was is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = was
        time.tzset()
    assert start.utcoffset() == datetime.timedelta(0)
    assert start.strftime("%Y-%m-%dT%H:%M:%SZ") == "2026-10-26T06:00:00Z"


def test_an_unknown_zone_is_refused_and_a_stored_one_this_host_lacks_is_utc(monkeypatch):
    from modules import settings_schema
    assert calls.valid_boundary("America/Denver") and calls.valid_boundary("UTC")
    assert not calls.valid_boundary("Mars/Olympus")
    monkeypatch.setattr(settings_schema, "get_setting",
                        lambda k, d=None: "Mars/Olympus" if k == "ai_cap_day_boundary" else d)
    assert calls.boundary() == "UTC"


# ── the counter and the gateway count the stated day ───────────────────────────

@pytest.fixture
def record(tmp_path, monkeypatch):
    monkeypatch.setattr(calls, "_path", lambda: str(tmp_path / "ai_calls.jsonl"))
    # A call at 17:00 MDT on 26 Oct (23:00 UTC): yesterday in UTC at 03:00 UTC on 27 Oct,
    # today in Denver.
    calls.record({"id": "ai-0000000000000001", "feature": "connection_check", "verdict": "ok",
                  "cost_usd": 1.50, "at": "2026-10-26T23:00:00Z"})
    monkeypatch.setattr(calls, "_now", lambda: _at("2026-10-27T03:00:00Z"))


def test_the_counter_counts_the_stated_day(record):
    assert calls.spent_usd("2026-10-27", "UTC")["usd"] == 0
    assert calls.spent_usd("2026-10-26", "America/Denver")["usd"] == pytest.approx(1.50)


@pytest.mark.parametrize("zone,refused", [("UTC", False), ("America/Denver", True)])
def test_the_gateway_refuses_by_the_stated_day(record, monkeypatch, zone, refused):
    from modules import settings_schema
    settings = {"ai_hosted": {"by": "operator@example.com", "at": "2026-10-25T05:00:00Z",
                              "reason": "the lab's proof of concept"},
                "ai_cap_usd_per_day": 1.50, "ai_cap_day_boundary": zone}
    monkeypatch.setattr(settings_schema, "get_setting", lambda k, d=None: settings.get(k, d))
    monkeypatch.setattr(gateway, "_api_key", lambda: "sk-planted-test-key-0123456789")
    sent = []

    def send(body, key, **_kw):
        sent.append(body)
        return A.Reply(status=200, body={"content": [{"type": "text", "text": json.dumps(
            {"word": "w"})}], "stop_reason": "end_turn",
            "usage": {"input_tokens": 120, "output_tokens": 8}}, attempts=1, latency_s=0.2)
    with pressed_by("operator@example.com"):
        got = gateway.ask("connection_check", ("ping", 1), connection.Ping, {"word": "w"},
                          actor="operator@example.com",
                          trigger=triggers.person("operator@example.com"), send=send)
    assert (got.get("error") == "over_cap") is refused, got
    assert bool(sent) is not refused


# ── the screens say it ─────────────────────────────────────────────────────────

def _card(networks):
    html = networks["client"].get("/v2/settings/installation?tab=ai").get_data(
        as_text=True)
    m = re.search(r'<section class="card set-card[^"]*" id="card-ai".*?</section>', html, re.S)
    assert m, "no AI card"
    return re.sub(r"\s+", " ", m.group(0))


from tests.test_settings_v2 import networks  # noqa: E402,F401 (the fixture: a temporary store)


def test_the_card_states_the_boundary_and_its_reset_is_the_counter_s(networks, monkeypatch):
    from modules.ai import anthropic_adapter
    monkeypatch.setattr(anthropic_adapter, "send", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("a call was sent")))
    monkeypatch.setattr(calls, "_now", lambda: _at("2026-10-26T13:00:00Z"))
    card = _card(networks)
    assert 'name="ai_cap_day_boundary"' in card and 'value="UTC"' in card
    assert "The day begins at" in card
    # Premise corrected (C3465, each fact once): the reset is said once, beside The day begins
    # at's picker ("midnight in UTC: next <the counter's instant>"); Spent today no longer
    # repeats it.
    assert ('midnight in UTC: next <time class="clock" datetime="2026-10-27T00:00:00Z" '
            'data-clock' in card), card[card.find("The day begins at"):][:600]
    assert "resets" not in card[card.find("Spent today"):card.find("set-foot")], card
    # The UTC instant on the reset's hover, with what it is.
    assert ('title="2026-10-27 00:00:00 UTC · when the day cap&#39;s count starts again"'
            in card or "title=\"2026-10-27 00:00:00 UTC · when the day cap's count" in card), \
        card[card.find("The day begins at"):][:600]
    loaded = re.search(r"name=\"loaded\" value='([^']*)'", card).group(1)
    from html import unescape
    form = {"ai_cap_usd_per_day": "1.5", "loaded": unescape(loaded)}
    r = networks["client"].post("/v2/settings/installation/card/ai/save",
                                data=dict(form, ai_cap_day_boundary="Mars/Olympus"),
                                headers={"HX-Request": "true"})
    assert r.status_code == 409 and "is not UTC, or a time zone" in r.get_data(as_text=True)
    r = networks["client"].post("/v2/settings/installation/card/ai/save",
                                data=dict(form, ai_cap_day_boundary="America/Denver"),
                                headers={"HX-Request": "true"})
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    card = _card(networks)
    # 13:00 UTC is 07:00 MDT on 26 Oct: the day ends at Denver's midnight, 06:00 UTC on 27 Oct.
    assert 'datetime="2026-10-27T06:00:00Z"' in card
    # Premise corrected (C3465): the zone and its midnight are said by the picker's line, the
    # one statement of the reset (Spent today's hover said it before).
    assert ('midnight in America/Denver: next <time class="clock" '
            'datetime="2026-10-27T06:00:00Z"' in card), card[card.find("The day begins"):][:600]


PICKER = re.compile(r'<input id="(?P<id>[^"]+)" name="(?P<name>[^"]+)" type="text" '
                    r'class="zone-pick" list="(?P<list>[^"]+)" value="(?P<value>[^"]*)"[^>]*>'
                    r'\s*<datalist id="(?P<names>[^"]+)">(?P<options>.*?)</datalist>', re.S)


def _picker(html, name):
    """The zone picker for the field *name*: its value and the zones it offers, in order."""
    m = next((m for m in PICKER.finditer(html) if m.group("name") == name), None)
    assert m, f"no zone picker is drawn for {name}"
    assert m.group("list") == m.group("names") == m.group("id") + "-names"
    return m.group("value"), re.findall(r'<option value="([^"]*)"></option>', m.group("options"))


def _day_begins(card):
    """The line beside the picker saying when the day next begins, as drawn."""
    m = re.search(r'<span class="set-origin set-day-begins">(.*?)</span>', card)
    assert m, "no line beside The day begins at says when the day next begins"
    return m.group(1)


def test_the_day_begins_at_is_the_zone_picker_and_says_its_next_instant(networks, monkeypatch):
    """The operator, 2026-11-13: "The day begins at" as a time-zone picker. The field is the
    one picker the Time zone card draws: the viewer's own kept zone offered first, then UTC,
    then every zone the host holds; beside it the instant the day next begins, in the viewer's
    zone with its UTC on the hover. What it stores stays the zone's name."""
    from modules.settings_schema import get_setting
    from tests.test_local_times import kept_zone

    monkeypatch.setattr(calls, "_now", lambda: _at("2026-10-26T13:00:00Z"))
    with kept_zone("Asia/Kolkata"):
        card = _card(networks)
        value, offered = _picker(card, "ai_cap_day_boundary")
        assert value == "UTC" and offered[:2] == ["Asia/Kolkata", "UTC"], offered[:4]
        # Every zone once, the host's database behind them (598 names on 2026-11-13).
        assert len(offered) == len(set(offered)) and len(offered) > 300, len(offered)
        assert {"America/Denver", "Europe/London", "Pacific/Auckland"} <= set(offered)
        # The day next begins at midnight UTC, 05:30 on 27 Oct for this viewer.
        said = _day_begins(card)
        assert said.startswith('midnight in UTC: next <time class="clock" '
                               'datetime="2026-10-27T00:00:00Z" data-clock="date" '
                               'title="2026-10-27 00:00:00 UTC'), said
        assert re.sub(r"<[^>]+>", "", said) == "midnight in UTC: next Oct 27 05:30 IST", said
        # The Time zone card draws the same picker, the same choices in the same order.
        tz = networks["client"].get("/v2/settings/installation/time-zone").get_data(as_text=True)
        assert _picker(tz, "zone") == ("Asia/Kolkata", offered)
        # A zone chosen from it is stored as its name, and the instant follows it.
        loaded = re.search(r"name=\"loaded\" value='([^']*)'", card).group(1)
        from html import unescape
        r = networks["client"].post(
            "/v2/settings/installation/card/ai/save", headers={"HX-Request": "true"},
            data={"ai_cap_usd_per_day": "1.50", "ai_cap_day_boundary": offered[0],
                  "loaded": unescape(loaded)})
        assert r.status_code == 200, r.get_data(as_text=True)[:400]
        assert get_setting("ai_cap_day_boundary", "") == "Asia/Kolkata"
        card = _card(networks)
        assert _picker(card, "ai_cap_day_boundary")[0] == "Asia/Kolkata"
        said = _day_begins(card)
        # 13:00 UTC is 18:30 on 26 Oct in Kolkata: its next midnight is 18:30 UTC.
        assert 'datetime="2026-10-26T18:30:00Z"' in said
        assert re.sub(r"<[^>]+>", "", said) == "midnight in Asia/Kolkata: next Oct 27 00:00 IST"
    # A viewer with no kept zone is offered UTC first, and no zone twice.
    value, offered = _picker(_card(networks), "ai_cap_day_boundary")
    assert offered[0] == "UTC" and len(offered) == len(set(offered))


def test_an_ai_control_s_day_cap_reason_says_when_it_resets(monkeypatch):
    from flask import render_template_string
    import app as APP
    from modules.ai import controls
    monkeypatch.setattr(calls, "_now", lambda: _at("2026-10-26T13:00:00Z"))
    monkeypatch.setattr(controls, "_hosted", lambda: {"allowed": True})
    monkeypatch.setattr(controls, "_key_set", lambda: True)
    got = controls.readiness("connection_check", spent=lambda day: {"state": "ok", "usd": 9.99})
    assert got["kind"] == "day_cap" and got["resets"] == calls.reset_info()
    with APP.app.test_request_context("/"):
        html = render_template_string(
            '{% import "v2/_ai.html" as ai %}{{ ai.reason(c) }}',
            c=dict(got, name="ai_card_test", ready=False, may_configure=False))
    assert ('datetime="2026-10-27T00:00:00Z" data-clock' in html
            and 'title="2026-10-27 00:00:00 UTC · 00:00 UTC:' in html), html


@pytest.mark.parametrize("now,said", [
    ("2026-10-26T13:00:00Z", "18:00 MDT"),
    ("2026-11-01T13:00:00Z", "17:00 MST"),
], ids=["mdt", "mst"])
def test_in_a_browser_in_denver_the_reset_is_its_local_time(networks, monkeypatch, now, said):
    """Firefox started with TZ=America/Denver: the card's reset reads the viewer's own time
    of the counter's instant (the server's, in the zone the first visit kept), its UTC on the
    hover, on both sides of the DST change."""
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as APP
    monkeypatch.setenv("TZ", "America/Denver")
    monkeypatch.setattr(calls, "_now", lambda: _at(now))
    with browser.Served(APP.app) as srv, browser.Browser() as b:
        try:
            from tests.test_local_times import first_visit
            b.go(srv.url("/v2/settings/installation?tab=ai"))
            with first_visit() as kept_zone:
                assert kept_zone == "America/Denver"
                b.go(srv.url("/v2/settings/installation?tab=ai"))
                # C3465: the day's start is said once, beside The day begins at's picker.
                b.wait_for("var t = document.querySelector('#card-ai .set-day-begins > time[data-clock]');"
                           " return t && t.textContent", 15)
                words, hover = b.js("var t = document.querySelector('#card-ai .set-day-begins > time[data-clock]');"
                                    " return [t.parentNode.textContent, t.title]")
                spent = b.js("return [...document.querySelectorAll('#card-ai .set-origin')]"
                             ".filter(s => s.textContent.includes('against the day cap'))"
                             ".map(s => s.textContent).join('|')")
        finally:
            b.go("about:blank")
    hm, zone_name = said.split()
    assert re.search(rf"midnight in UTC: next \w+ \d+ {hm}( {zone_name})?\b",
                     " ".join(words.split())), words
    assert " 00:00:00 UTC" in hover, hover
    assert spent and "resets" not in spent, "said once (C3465): " + spent
