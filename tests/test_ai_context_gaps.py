"""History › AI calls, What the answers lacked (board ai-context-gaps; C1780, PHASE8_PLAN 15.15
item 3): the needs rounds of the calls What it cost counts, by need kind (asked, found, not
found), the needs refused, and the newest rounds each opening its call; through the real route
and the real record of AI calls."""
import datetime
import re

from modules import csp
from modules.ai import needs, spend_view as V
from tests.test_ai_spend_v2 import _get, _text, spend  # noqa: F401 - the fixture, used
from tests.test_settings_ai_v2 import ai  # noqa: F401
from tests.test_settings_v2 import networks  # noqa: F401

PAGE = "/v2/history/ai-gaps"
UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


def call(cid, days_ago=0, hour=6, feature="explain", **kw):
    at = NOW.replace(hour=hour) - datetime.timedelta(days=days_ago)
    return dict({"id": cid, "at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "feature": feature,
                 "trigger": {"kind": "person", "by": "ana@example.com"}, "cost_usd": 0.01,
                 "verdict": "ok", "network": "default"}, **kw)


def round_of(cid, *found, refused=0):
    """The use row `needs.run` writes for *cid*: each of *found* a ``(kind, state)``."""
    return {"use_of": cid, "use": "needs round", "actor": "ana@example.com",
            "needs": [{"kind": k, "subject": "r1 Gi1", "state": s, "why": ""}
                      for k, s in found] + [{"refused": "need 9: the kind 'x' is not one "
                                                        "Mercury looks up"}] * refused}


def gaps(*rows, **kw):
    kw.setdefault("now", NOW)
    return V.gaps(rows={"state": "ok", "rows": list(rows)}, zone=UTC, **kw)


FOUND, MISSED = "fulfilled", "unfulfilled"


class TestWhatIsCounted:
    def test_each_need_by_kind_found_or_not_and_the_refused_apart(self):
        got = gaps(call("a"), round_of("a", ("interface_state", FOUND),
                                       ("interface_state", FOUND), ("route", MISSED)),
                   call("b", hour=7), round_of("b", ("neighbour", FOUND),
                                               ("neighbour", MISSED), refused=1),
                   call("c", hour=8))                       # a call with no round
        assert got["rounds"] == 2 and got["refused"] == 1
        assert [(k["kind"], k["words"], k["asked"], k["found"], k["not_found"])
                for k in got["kinds"]] == [
            ("interface_state", "An interface's state", 2, 2, 0),
            ("neighbour", "A device's neighbours", 2, 1, 1),
            ("route", "A route", 1, 0, 1)]

    def test_the_newest_rounds_first_each_naming_its_call_and_what_it_lacked(self):
        rows = []
        for n in range(V.NEWEST_ROUNDS + 2):
            rows += [call(f"c{n}", hour=n), round_of(f"c{n}", ("interface_state", FOUND),
                                                     ("interface_state", FOUND),
                                                     ("neighbour", MISSED))]
        got = gaps(*rows)
        assert [r["call"] for r in got["newest"]] == [f"c{n}" for n in range(6, 1, -1)]
        assert got["more"] == 2
        assert got["newest"][0]["lacked"] == "an interface's state ×2, a device's neighbours"
        assert got["newest"][0]["feature"] == "explain"

    def test_a_round_counts_in_the_range_and_network_of_its_call(self):
        """The use row carries no time or network of its own: its call's are the ones the
        cost history counts, so a round on an old call, another network's call or a join is
        left out, as that call is."""
        got = gaps(call("old", days_ago=40), round_of("old", ("route", MISSED)),
                   call("away", network="branch"), round_of("away", ("route", MISSED)),
                   call("now"), round_of("now", ("neighbour", FOUND)),
                   network="Default")
        assert got["rounds"] == 1 and [k["kind"] for k in got["kinds"]] == ["neighbour"]
        assert gaps(call("away", network="branch"), round_of("away", ("route", MISSED)))[
            "rounds"] == 1
        assert gaps(call("old", days_ago=10), round_of("old", ("route", MISSED)),
                    days=7)["rounds"] == 0

    def test_another_use_of_a_call_is_no_round(self):
        got = gaps(call("a"), {"use_of": "a", "use": "shown", "needs": [{"kind": "route"}]})
        assert (got["rounds"], got["kinds"], got["newest"]) == (0, [], [])

    def test_an_unreadable_record_is_never_nothing_lacked(self):
        got = V.gaps(rows={"state": "unreadable", "error": "disk"}, zone=UTC, now=NOW)
        assert (got["state"], got["error"], got["rounds"]) == ("unreadable", "disk", 0)

    def test_every_kind_has_its_words_and_one_not_known_is_said_as_recorded(self):
        assert set(needs.KIND_WORDS) == set(needs.NeedKind)
        assert needs.kind_words("endpoint_location") == "Where an endpoint is"
        assert needs.kind_words("mystery") == "mystery"


class TestTheFold:
    def test_the_route_draws_the_counts_and_each_round_opens_its_call(self, spend):  # noqa: F811
        """Through the real route and the real record (`calls.record`, `calls.record_use` as
        `needs.run` writes it)."""
        from modules.ai import calls

        r, html = _get(spend, PAGE)
        assert r.status_code == 200
        assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert re.search(r"No answer on \S+ asked for more context in the last 30 days\.",
                         _text(html)), _text(html)
        at = datetime.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        cid = calls.new_id()
        assert calls.record({"id": cid, "at": at, "feature": "explain",
                             "trigger": {"kind": "person", "by": "ana@example.com"},
                             "network": "default", "model": "m", "verdict": "ok",
                             "cost_usd": 0.02})["recorded"]
        calls.record_use(cid, "needs round", actor="ana@example.com",
                         needs=round_of(cid, ("interface_state", FOUND),
                                        ("route", MISSED), refused=1)["needs"])
        r, html = _get(spend, PAGE)
        said = _text(html)
        assert "1 answer asked for more context in the last 30 days" in said, said
        assert "An interface's state 1 1 0" in said and "A route 1 0 1" in said, said
        assert "1 need was refused: a kind Mercury does not look up." in said, said
        assert re.search(rf'<a href="/v2/history\?call={cid}(&[^"]*)?">', html), html
        _r, week = _get(spend, PAGE + "?days=7")
        assert "in the last 7 days" in _text(week)

    def test_the_fold_is_on_the_ai_calls_view_alone_and_reads_only_when_opened(
            self, spend, monkeypatch):  # noqa: F811
        """The page reads no gaps; the request its fold sends when opened reads them once and
        draws them; any other view has no fold."""
        asked, real = [], V.gaps
        monkeypatch.setattr(V, "gaps", lambda *a, **kw: asked.append(a) or real(*a, **kw))
        _r, html = _get(spend, "/v2/history?kind=ai_calls")
        assert asked == [], "read before it was opened"
        fold = re.search(r'<details class="card hist-ai-gaps"[^>]*><summary>([^<]+)</summary>'
                         r'\s*<div hx-get="([^"]+)" hx-trigger="([^"]+)"', html)
        assert fold, html
        assert (fold.group(1), fold.group(3)) == ("What the answers lacked, by kind",
                                                  "toggle once from:closest details")
        _r, opened = _get(spend, fold.group(2))
        assert len(asked) == 1
        assert re.search(r"No answer on \S+ asked for more context", _text(opened)), opened
        for other in ("/v2/history", "/v2/history?kind=ai_calls&kind=commits"):
            _r, html = _get(spend, other)
            assert "hist-ai-gaps" not in html, other
        assert len(asked) == 1
