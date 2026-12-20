"""History › AI calls, What it cost (board AI4, `AiSpendHistory`; C1953; CLAUDE.md, "AI spend is
shown where people work"): what AI cost over the last days by feature, by who asked and by day,
through the real route and the real record of AI calls."""
import datetime
import re
import time

import pytest

from modules import csp
from modules.ai import spend_view as V
from tests.test_ai_spend_v2 import _get, _text, spend  # noqa: F401 - the fixture, used
from tests.test_settings_ai_v2 import ai  # noqa: F401
from tests.test_settings_v2 import networks  # noqa: F401

PAGE = "/v2/history/ai-spend"
UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
PERSON = {"kind": "person", "by": "ana@example.com"}
LOOP = {"kind": "background", "feature": "sdn_classify", "network": "default"}


def call(usd, feature="nl_query", trigger=PERSON, days_ago=0, hour=6, **kw):
    at = NOW.replace(hour=hour) - datetime.timedelta(days=days_ago)
    return dict({"id": f"c{usd}{days_ago}{hour}", "at": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "feature": feature, "trigger": trigger, "cost_usd": usd, "verdict": "ok",
                 "network": "default"}, **kw)


def history(*rows, **kw):
    kw.setdefault("now", NOW)
    return V.history(rows={"state": "ok", "rows": list(rows)}, zone=UTC, **kw)


class TestWhatIsCounted:
    def test_each_call_once_by_feature_by_who_and_by_day(self):
        got = history(call(0.30), call(0.10, days_ago=1),
                      call(0.60, "sdn_classify", LOOP),
                      call(0.20, "explain", {"kind": "evaluation", "run": "r1"}),
                      call(0.20, "explain", {"kind": "evaluation", "run": "r2"}))
        assert round(got["total"]["usd"], 4) == 1.4 and got["total"]["calls"] == 5
        assert [(r["feature"], round(r["usd"], 2), r["calls"], r["bar"])
                for r in got["features"]["rows"]] == [
            ("sdn_classify", 0.6, 1, 100), ("explain", 0.4, 2, 67), ("nl_query", 0.4, 2, 67)]
        assert [(r["kind"], r["name"], r["calls"]) for r in got["who"]["rows"]] == [
            ("background", "sdn_classify", 1), ("evaluation", "", 2),
            ("person", "ana@example.com", 2)]
        assert [(d["day"], round(d["usd"], 2)) for d in got["by_day"]] == [
            ("2026-12-20", 1.3), ("2026-12-19", 0.1)]
        assert got["quiet_days"] == 28

    def test_a_use_row_and_a_joined_press_are_no_call(self):
        got = history(call(0.30), {"use_of": "c1", "at": "2026-12-20T06:00:00Z"},
                      call(0.0, joined="c0.300"))
        assert got["total"] == {"usd": 0.30, "calls": 1}

    def test_the_range_is_whole_days_of_the_viewer_s_zone(self):
        from zoneinfo import ZoneInfo
        early = call(0.5, days_ago=6, hour=3)          # 2026-12-14 03:00 UTC, the 13th in Denver
        assert history(early, days=7)["total"]["calls"] == 1
        got = V.history(rows={"state": "ok", "rows": [early]}, days=7, now=NOW,
                        zone=ZoneInfo("America/Denver"))
        assert got["total"]["calls"] == 0 and got["quiet_days"] == 7

    def test_one_network_s_calls_or_every_network_s(self):
        other = call(0.7, trigger=dict(LOOP, network="branch"), feature="sdn_classify",
                     network="branch")
        assert history(call(0.3), other, network="Default")["total"] == {"usd": 0.3, "calls": 1}
        assert history(call(0.3), other)["total"]["calls"] == 2

    def test_past_twenty_the_rest_are_counted_the_dearest_first(self):
        rows = [call(n / 100, trigger={"kind": "person", "by": f"p{n:02d}@example.com"})
                for n in range(1, 26)]
        who = history(*rows)["who"]
        assert (len(who["rows"]), who["more"]) == (V.HISTORY_ROWS, 5)
        assert who["rows"][0]["name"] == "p25@example.com"

    def test_an_unreadable_record_is_never_nothing_spent(self):
        got = V.history(rows={"state": "unreadable", "error": "disk"}, zone=UTC, now=NOW)
        assert (got["state"], got["error"]) == ("unreadable", "disk")

    @pytest.mark.parametrize("name,words", [
        ("nl_query", "Ask in words"), ("heal_analysis", "Self-healing analyses what it could not "
                                                        "fix"), ("not_one", "not_one")])
    def test_a_feature_is_said_as_its_control_or_its_setting_says_it(self, name, words):
        assert V.feature_words(name) == words


class TestInABrowser:
    def test_the_fold_reads_when_opened_and_its_choices_redraw_it(self, spend,  # noqa: F811
                                                                 monkeypatch):
        """On the AI calls view alone; nothing is read until a person opens it; Last 7 days and
        Every network each redraw it in place, the fold still open."""
        import app as A
        from modules.ai import calls
        from tests import browser

        ok, why = browser.available()
        if not ok:
            pytest.skip(f"no real browser here ({why})")
        r, html = _get(spend, PAGE)
        assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert re.search(r"No AI call on \S+ in the last 30 days\.", _text(html))
        now = datetime.datetime.now(UTC)
        for days, usd, network in ((0, 0.25, "default"), (20, 0.50, "default"),
                                   (0, 1.00, "branch")):
            at = (now - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
            assert calls.record({"id": calls.new_id(), "at": at, "feature": "nl_query",
                                 "trigger": dict(PERSON), "network": network, "model": "m",
                                 "verdict": "ok", "cost_usd": usd})["recorded"]
        box = "document.querySelector('.hist-ai-spend')"
        # A swapped-in button is pressed once htmx has settled it: before that it is inert.
        settled = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"
        asked, real = [], V.history
        monkeypatch.setattr(V, "history", lambda *a, **kw: asked.append(a) or real(*a, **kw))
        with browser.Served(A.app) as srv, browser.Browser() as b:
            try:
                for other in ("", "?kind=ai_calls&kind=commits"):
                    b.go(srv.url("/v2/history" + other))
                    assert b.js(f"return {box} === null"), other
                b.go(srv.url("/v2/history?kind=ai_calls"))
                time.sleep(1)                     # htmx's own load triggers have fired by then
                assert asked == [], "read before it was opened"
                b.click(".hist-ai-spend > summary")
                b.wait_for(f"return {box}.textContent.includes('$0.75') && {settled}", 15)
                said = b.js(f"return {box}.textContent")
                assert "Ask in words" in said and "nl_query" not in said
                b.js("[...document.querySelectorAll('#hist-ai-spend .seg-btn')]"
                     ".find(x => x.textContent === 'Last 7 days').click()")
                b.wait_for(f"return {box}.textContent.includes('$0.25 for 1 call') && "
                           f"{settled}", 15)
                b.js("[...document.querySelectorAll('#hist-ai-spend .seg-btn')]"
                     ".find(x => x.textContent === 'Every network').click()")
                b.wait_for(f"return {box}.textContent.includes('$1.25 for 2 calls')", 15)
                assert b.js(f"return {box}.open")
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
