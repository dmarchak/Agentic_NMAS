"""The sidebar's Needs attention count (the operator, 2026-10-02: "wrong until I refresh").

Measured causes, each held here:

1. The badge's `<span>` carried the listener, and the fragment that REPLACED it
   (`hx-swap="outerHTML"`) was a bare span: it updated once after the page loaded and never
   again. The fragment is now the whole badge, listener included.
2. The count was computed apart: danger and warning rows only, while the page counted every
   row. Both now take `needs_attention()["badge"]`, from the rows the page draws.
3. Its listener was a hand-kept list, short of `lab_startup` (the page had it), and neither
   heard approvals, pending onboardings, blocked changes, intent or the device's state. One
   declaration (`attention.SOURCE_KEYS`) now builds the page's listener, the count's, and the
   client's relays.
4. A row that clears by TIME (an approval's expiry, an unplanned restart's seven days) had no
   sender; the count re-reads at that moment (`next_change_at`).
5. Its colour is the worst row's level; while the live channel is down, or its oldest source
   is past its promise, it is marked "may be out of date".

The proof in a real browser: on Help > About, a row appears and clears through the real
announcement, and the count follows without a reload, equal to the page's own count.
"""

import json
import os
import re
import time

import pytest

from modules import attention, invalidation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STEP = {"id": "aaaa:0", "sha": "a" * 12, "shas": ["a" * 12], "step": "restart the renderer",
        "check": "", "check_state": "not_checkable", "check_detail": ""}


def _client():
    import app as nmas
    return nmas.app.test_client()


@pytest.fixture
def state(monkeypatch):
    """Needs attention over two controllable REAL sources: owed host steps (warning rows)
    and job health (danger rows: a failing network job, a writable updater)."""
    from routes import health
    monkeypatch.setattr(health, "_COMMIT", "f" * 40)
    st = {"steps": [], "jobs": []}
    monkeypatch.setattr(attention, "SOURCES", (
        lambda: attention.host_steps_source(owed={"ok": True, "steps": list(st["steps"])}),
        lambda: attention.job_health_source(health=lambda: {"jobs": list(st["jobs"])})))
    return st


class TestOneCount:
    def test_the_count_is_the_pages_rows_whatever_their_level(self, state):
        state["steps"] = [STEP]
        # A network job's danger row, and the updater's, which is Mercury's own and drawn on
        # Settings › System health on the UX fork (C4452, step 5a): the count is Home's rows.
        state["jobs"] = [{"unit": "updater", "state": "writable", "detail": "writable"},
                         {"unit": "monitoring:edge-a", "state": "failing", "detail": "failing"}]
        from modules import attention_store
        before = attention_store.reads()
        count = _client().get("/v2/attention-count").get_data(as_text=True)
        assert attention_store.reads() == before + 1, "the badge reads the held value once"
        page = _client().get("/v2/attention").get_data(as_text=True)
        assert "monitoring:edge-a is failing" in page and "updater" not in page
        assert re.search(r">\s*2\s*</span>", count), count
        assert "<strong>2 items</strong>" in page
        assert "count-danger" in count            # the worst row's level

    def test_an_unknown_row_is_counted_and_coloured_as_unknown(self, monkeypatch):
        rows = [attention.row(source="x", kind="unreadable", key="u", level="unknown",
                              what="X could not be read", cause="it raised",
                              action={"label": "Find why it cannot be read"})]
        b = attention.badge_of(rows, [])
        assert b["n"] == 1 and b["level"] == "unknown"

    def test_a_warning_only_list_is_amber_and_nothing_is_zero(self, state):
        from modules import attention_store
        state["steps"] = [STEP]
        before = attention_store.reads()
        assert "count-warning" in _client().get("/v2/attention-count").get_data(as_text=True)
        assert attention_store.reads() == before + 1, "the badge reads the held value once"
        state["steps"] = []
        html = _client().get("/v2/attention-count").get_data(as_text=True)
        assert attention_store.reads() == before + 2, "the badge reads the held value once"
        assert "count-zero" in html and re.search(r">\s*0\s*</span>", html)


class TestItKeepsListening:
    """C3166 (the operator's addition 3, 2026-11-12: "the badge is pushed over the page's live
    connection when its count changes, not polled"): the count is asked for once, as the page
    loads, and then drawn from what the server pushes; it re-fetches on no key."""

    def test_the_fragment_is_the_whole_badge_and_hears_only_its_own_page_s_press(self, state):
        from modules import attention_store
        before = attention_store.reads()
        html = _client().get("/v2/attention-count").get_data(as_text=True)
        assert attention_store.reads() == before + 1, "one read of the held value"
        assert 'id="attention-count"' in html and 'data-network="Default"' in html
        trigger = re.search(r'hx-trigger="([^"]*)"', html).group(1)
        assert trigger == "nmas:acknowledgements from:body", \
            "pushed after it; asked again only on this page's own acknowledgement"
        assert re.search(r'data-at="[0-9T:.Z-]+"', html), "when the drawn value was assembled"

    def test_the_sidebar_loads_it_once_and_the_list_hears_the_store(self, state):
        page = _client().get("/v2/help/about").get_data(as_text=True)
        badge = re.search(r'<span id="attention-count"[^>]*hx-trigger="([^"]*)"', page).group(1)
        assert badge == "load, nmas:acknowledgements from:body"
        attention_html = _client().get("/v2/attention").get_data(as_text=True)
        listened = re.search(r'id="attention"[^>]*hx-trigger="([^"]*)"', attention_html,
                             re.S).group(1)
        assert "nmas:attention from:body" in listened
        assert "nmas:acknowledgements from:body" in listened, "the person's own press"
        sources = {k for ks in attention.SOURCE_KEYS.values() for k in ks}
        assert not [k for k in sources if f"nmas:{k} from:body" in listened], \
            "a source's key reaches the background store, never the page"
        assert ("attention",) in [tuple(v) for v in invalidation.ANNOUNCERS.values()], \
            "the store announces what the list hears"


class TestOneKeyList:
    def test_every_source_declares_what_moves_it_both_ways(self):
        names = {f.__name__ for f in attention.SOURCES}
        assert len(names) >= 20
        assert set(attention.SOURCE_KEYS) == names

    def test_every_key_is_in_the_vocabulary_and_reaches_the_store(self):
        """C3166: a key that moves a row reaches Needs attention's background store, which
        recomputes the sources it moves (and an acknowledgement re-assembles), and the client
        relays the store's own key, which the list hears."""
        from modules import attention_store
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        for key in attention.ATTENTION_KEYS:
            assert key in invalidation.VOCABULARY, key
            assert attention_store._touched([key]) - {attention_store._UNDECLARED}, key
        assert re.search(r"^\s*NMAS\.subscribe\('attention'", src, re.M)


class TestARowThatClearsByTime:
    def test_an_approval_and_a_restart_say_when_and_the_count_reads_then(self):
        from modules import approval_queue as Q
        created = 1_790_000_000
        rows = attention.approvals_source(read=lambda: ([{
            "id": "q1", "action_type": "push_config", "description": "a change",
            "created_ts": created, "device_hostname": "r2"}], ""))["rows"]
        assert rows[0]["clears_at"] == attention._iso(created + Q.EXPIRY_HOURS * 3600)
        later = dict(rows[0], clears_at=attention._iso(created + 10 * 3600 * 24))
        b = attention.badge_of([later, rows[0]], [])
        assert b["next_change_at"] == rows[0]["clears_at"]

    def test_every_kind_that_clears_by_time_has_rows_that_say_when(self):
        """Its population: the kinds whose CLEARS names time. Each source's call passes
        clears_at (read from the source, AST), so a new time-cleared kind needs it."""
        import ast
        timed = {k for k, (ways, _) in attention.CLEARS.items() if "time" in ways}
        assert timed == {("approvals", "pending"), ("restarts", "unplanned"),
                         ("adjacency_log", "flap"),     # a day after its last drop (C589)
                         # 00:00 UTC, when the day a classified message is counted ends (C4570).
                         ("known_noise_rate", "rising"),
                         # The day or month a background AI feature's spend counts ends (C1843).
                         ("ai_spend", "warning"), ("ai_spend", "stopped"),
                         # The day the installation's day cap counts ends (C2056).
                         ("ai_spend", "day_warning"), ("ai_spend", "day_reached"),
                         # The moment the provider named for its workspace limit (C2084).
                         ("ai_spend", "workspace_limit"),
                         # 24 hours after the restart that stopped an SDN loop (C2000).
                         ("sdn_loop", "restart_stopped"),
                         # 24 hours after SDN AUTO turned itself off (C2011).
                         ("sdn_loop", "auto_tripped"),
                         # A lost response's hard timeout, when it would have expired (C2018).
                         ("sdn_mitigation", "lost"),
                         # A committed policy's hard timeout, when it would have ended (C1913).
                         ("sdn_mitigation", "policy_lost"),
                         # A day after the last AI call that withheld a line (C2272).
                         ("ai_withheld", "withheld"),
                         # A dry-run heal record's marking window ends (board H, H3).
                         ("heal", "would_heal"),
                         # The day or month the can't-fix analysis's cap counts ends (H8).
                         ("heal", "analysis_capped"),
                         # A held or failed bounce, 7 days after it (CANT_FIX_DAYS; H20).
                         ("heal", "bounce"),
                         # A held or failed BGP session clear, 7 days after it (H23).
                         ("heal", "clear"),
                         # A dampening proposal, its port stable 24 h; an approved one not
                         # ended dampened, 7 days after it (H22).
                         ("heal", "dampening"),
                         # The recurrence and fight findings (106c117d, e9902af0): once the
                         # oldest of the occurrences they count leaves the window.
                         ("heal", "recurrence"), ("heal", "fight"),
                         # A span detection skipped, a day after it read again (C4309).
                         ("job_health", "unscanned")}
        tree = ast.parse(open(attention.__file__, encoding="utf-8").read())
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "row":
                kw = {k.arg: k.value for k in node.keywords}
                if all(isinstance(kw.get(n), ast.Constant) for n in ("source", "kind")) \
                        and "clears_at" in kw:
                    found.add((kw["source"].value, kw["kind"].value))
        assert timed <= found, timed - found

    def test_a_recurrence_and_a_fight_say_the_moment_they_clear(self, monkeypatch):
        """The findings (106c117d, e9902af0) clear by time: a recurrence once the oldest of the
        last ``heal_recurrence_count`` incidents it counts leaves ``heal_recurrence_hours``, a
        fight once the oldest of its last ``heal_fight_count`` undone fixes does. Each row says
        that moment (the defaults: 3 within 24 h)."""
        from modules import acknowledgements as ACK
        from modules.heal import findings
        from modules.heal import incidents as INC

        now = 1_790_000_000.0
        incs = [{"id": f"hi-{n}", "device": "edge1",
                 "triggers": [{"epoch": now - 3600 * (5 - n)}]} for n in range(4)]
        key = ("edge1", "Gi0/1", "err_disabled", "bpdu_guard")
        monkeypatch.setattr(INC, "read", lambda lst, **kw: {"state": "ok", "incidents": incs})
        monkeypatch.setattr(ACK, "read", lambda: {"state": "ok", "rows": []})
        monkeypatch.setattr(findings, "recurrences", lambda *a, **k: [
            {"key": key, "incidents": list(incs), "since": now - 5 * 3600}])
        ats = [now - 4000, now - 3000, now - 2000, now - 1000]
        monkeypatch.setattr(findings, "fights", lambda *a, **k: [
            {"device": "edge1", "object": "Gi0/1", "operation": "errdisable-recover",
             "what": "Gi0/1", "times": 4, "fixes": incs, "back": incs, "first": ats[0],
             "ats": ats}])
        rows = {r["kind"]: r for r in attention._heal_finding_rows("Lab", [], now, [], mode={})}
        day = 24 * 3600
        assert rows["recurrence"]["clears_at"] == attention._iso(
            findings.started(incs[1]) + day), rows["recurrence"]
        assert rows["fight"]["clears_at"] == attention._iso(ats[1] + day), rows["fight"]

    def test_a_recurrence_names_its_problem_as_its_incident_s_title_does(self, monkeypatch):
        """C4494 (read on the host, 2026-12-08): a recurrence row joined its problem's object
        to its condition's identifier, "r2: its OSPF neighbour s3 neighbour dropped happened
        8 times" and "s3: an alert alert unclassified". It says the problem in the table's
        words (`bluf.key_words`), its incident's title; a condition the key cannot fill (an
        err-disabled port, whose words need what it affects) keeps its object and condition."""
        from modules import acknowledgements as ACK
        from modules.heal import findings
        from modules.heal import incidents as INC

        now = 1_790_000_000.0
        incs = [{"id": f"hi-{n}", "device": "edge1",
                 "triggers": [{"epoch": now - 3600 * (5 - n)}]} for n in range(4)]
        keys = [("edge2", "its OSPF neighbour core1", "neighbour_dropped", ""),
                ("core1", "an alert", "alert_unclassified", ""),
                ("edge1", "Gi0/1", "err_disabled", "bpdu_guard")]
        monkeypatch.setattr(INC, "read", lambda lst, **kw: {"state": "ok", "incidents": incs})
        monkeypatch.setattr(ACK, "read", lambda: {"state": "ok", "rows": []})
        monkeypatch.setattr(findings, "recurrences", lambda *a, **k: [
            {"key": k, "incidents": list(incs), "since": now - 5 * 3600} for k in keys])
        monkeypatch.setattr(findings, "fights", lambda *a, **k: [])
        got = [r["what"] for r in attention._heal_finding_rows("Lab", [], now, [], mode={})
               if r["kind"] == "recurrence"]
        # The instant as recorded (C3290): the page draws it in the viewer's zone, its date
        # with it when it was not today there ("since 15:26 UTC" read a day earlier as today).
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 5 * 3600))
        assert got == [f"edge2: its OSPF neighbour core1 went down, 4 times since {at}",
                       f"core1: an alert Mercury has not classified yet, 4 times since {at}",
                       f"edge1: Gi0/1 err disabled by bpdu_guard, 4 times since {at}"], got
        from routes.v2 import times_text
        from tests.test_local_times import zone
        with zone("America/Denver"):
            drawn = times_text(got[1])
        assert "UTC" not in drawn and re.search(r"times since (\w{3} \d+ )?\d\d:\d\d M[SD]T$",
                                                drawn), drawn

    def test_a_row_s_hover_copy_of_its_words_says_their_times_as_the_line_does(self):
        """C3290 (walked on the host, 2026-12-14, after da0d60a2): a row's heading, its action's
        words and its clearing, cut short on the line, say the whole on hover. A recurrence's
        "times since <instant>" drew its line through the clock and its hover as the raw
        instant, "2026-12-13T15:26:00Z", where it had said "15:26 UTC". Each hover copy says
        its times as the line does: in the viewer's zone, the zone named, no ISO left."""
        from flask import render_template

        import app as APP
        from tests.test_local_times import zone

        at = "2026-12-13T15:26:00Z"
        row = {"id": "heal:recurrence:x", "source": "heal", "kind": "recurrence",
               "level": "warning", "devices": ["edge1"], "since": at,
               "what": f"edge1: an alert Mercury has not classified yet, 4 times since {at}",
               "cause": "", "action": {"label": f"Approve it before {at}", "known": True},
               "clears": {"when": f"none since {at}"}}
        with APP.app.test_request_context("/v2/"), zone("America/Denver"):
            html = render_template("v2/_attention.html", a={
                "ok": True, "rows": [row], "sources": [], "headline": "1", "counts": {},
                "badge": {"n": 1, "level": "warning"}})
        titles = re.findall(r'title="([^"]*(?:times since|before|none since)[^"]*)"', html)
        assert titles, html
        for t in titles:
            assert "2026-12-13T" not in t and re.search(r"Dec 13 08:26 MST", t), titles

    def test_a_fight_never_says_self_healing_stops_while_nothing_stops_it(self, monkeypatch):
        """The correctness review's G2-L5 (2026-11-18; 70e89a47): round 2 retired the fight's
        stop (`guards.g11_fight` holds nothing), yet with ``heal_fight_stop`` on the fight row
        said "this network stops fixing it while it lasts" and its notice "self-healing stops
        fixing it": a stop drawn that holds nothing. Both say what happens: Mercury keeps
        fixing it."""
        from modules import acknowledgements as ACK
        from modules.heal import findings, guards
        from modules.heal import incidents as INC

        assert guards.g11_fight({"times": 9}, True) is None, "floor: the stop holds nothing"
        now = 1_790_000_000.0
        incs = [{"id": f"hi-{n}", "device": "edge1",
                 "triggers": [{"epoch": now - 3600 * (5 - n)}]} for n in range(4)]
        monkeypatch.setattr(INC, "read", lambda lst, **kw: {"state": "ok", "incidents": incs})
        monkeypatch.setattr(ACK, "read", lambda: {"state": "ok", "rows": []})
        monkeypatch.setattr(findings, "recurrences", lambda *a, **k: [])
        ats = [now - 4000, now - 3000, now - 2000, now - 1000]
        fight = {"device": "edge1", "object": "Gi0/1", "operation": "errdisable-recover",
                 "what": "Gi0/1", "times": 4, "fixes": incs, "back": incs, "first": ats[0],
                 "ats": ats}
        monkeypatch.setattr(findings, "fights", lambda *a, **k: [fight])
        mode = {"guards": {"heal_fight_stop": {"value": True}}}
        rows = {r["kind"]: r for r in attention._heal_finding_rows("Lab", [], now, [],
                                                                   mode=mode)}
        assert "stops fixing it" not in rows["fight"]["cause"], rows["fight"]["cause"]
        assert "Mercury keeps fixing it" in rows["fight"]["cause"], rows["fight"]["cause"]
        said = findings.notice("Lab", fight, stop=True)["outcome"]
        assert "stops fixing" not in said and "keeps fixing it" in said, said


class TestTheDoubtMark:
    def _doubt(self, live, stale, now):
        import dukpy
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        return dukpy.evaljs("var window = {};\n" + src
                            + f"\nwindow.NMAS_V2.badgeDoubt({json.dumps(live)}, "
                              f"{json.dumps(stale)}, {now});")

    def test_current_says_nothing(self):
        assert self._doubt("connected", 2000, 1000) == ""

    def test_a_dead_channel_says_it_may_be_out_of_date(self):
        got = self._doubt("disconnected", None, 1000)
        assert got.startswith("May be out of date") and "reconnect" in got

    def test_past_the_oldest_promise_says_so(self):
        assert "within its promise" in self._doubt("connected", 1000, 2000)

    def test_past_it_names_the_source_when_the_badge_carries_one(self):
        """C2329: the hover named no source, so nobody could tell which reader was late."""
        import dukpy
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        got = dukpy.evaljs("var window = {};\n" + src
                           + '\nwindow.NMAS_V2.badgeDoubt("connected", 1000, 2000, "Grafana");')
        assert got.startswith("May be out of date: Grafana") and "within its promise" in got
        assert self._doubt("connected", 2000, 1000) == "", "floor: current names nothing"

    def test_the_badge_names_the_source_whose_promise_passes_first(self):
        early = {"label": "Grafana", "value_at": "2026-12-17T06:00:00Z",
                 "stale_after_seconds": 60, "state": "read"}
        late = {"label": "NetBox", "value_at": "2026-12-17T06:00:00Z",
                "stale_after_seconds": 3600, "state": "read"}
        b = attention.badge_of([], [late, early])
        assert b["stale_source"] == "Grafana" and b["stale_at"].startswith("2026-12-17T06:01")
        assert attention.badge_of([], [])["stale_source"] == ""


class TestAnAnnouncementDuringAFetchIsNotLost:
    """Measured in a real browser (2026-10-02): an announcement relayed 18 ms after the
    count began loading was dropped, and the count stayed wrong. A fragment that settles
    after one of its keys was relayed during its request reads again."""

    def _missed(self, trigger, relayed, asked):
        import dukpy
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        return dukpy.evaljs("var window = {};\n" + src
                            + f"\nwindow.NMAS_V2.missedKeys({json.dumps(trigger)}, "
                              f"{json.dumps(relayed)}, {asked});")

    def test_a_key_relayed_after_the_request_began_is_missed(self):
        trig = "nmas:app_version from:body, nmas:job_health from:body"
        assert self._missed(trig, {"app_version": 1005}, 1000) == ["app_version"]

    def test_one_before_it_or_in_its_own_millisecond_is_not(self):
        trig = "nmas:app_version from:body"
        assert self._missed(trig, {"app_version": 1000}, 1000) == []
        assert self._missed(trig, {"app_version": 900}, 1000) == []

    def test_a_key_it_does_not_listen_for_is_not(self):
        assert self._missed("nmas:drift from:body", {"app_version": 2000}, 1000) == []


class TestThePushedBadge:
    """C3166: the count the server pushes (`attention_store.PUSH_EVENT`), drawn in place by the
    shipped script: the same class, text and title the fragment draws, and never an older value
    over a newer one."""

    def _js(self, call):
        import dukpy
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        return dukpy.evaljs("var window = {};\n" + src + f"\nwindow.NMAS_V2.{call};")

    def test_its_parts_are_the_fragments_own(self, state):
        state["steps"] = [STEP]
        html = _client().get("/v2/attention-count").get_data(as_text=True)
        got = self._js('badgeParts({"n": 1, "level": "warning"})')
        assert f'class="{got["className"]}"' in html and f'title="{got["title"]}"' in html
        assert re.search(r">\s*1\s*</span>", html) and got["text"] == "1"
        state["steps"] = []
        html = _client().get("/v2/attention-count").get_data(as_text=True)
        got = self._js('badgeParts({"n": 0, "level": ""})')
        assert f'class="{got["className"]}"' in html and f'title="{got["title"]}"' in html
        got = self._js('badgeParts({"n": 0, "level": "", "stale_source": "Grafana"})')
        assert got["staleSource"] == "Grafana", got

    def test_an_older_push_is_older_and_an_unknown_time_never_is(self):
        assert self._js('pushIsOlder("2026-11-12T04:00:00Z", "2026-11-12T04:00:05Z")') is True
        assert self._js('pushIsOlder("2026-11-12T04:00:05Z", "2026-11-12T04:00:00Z")') is False
        assert self._js('pushIsOlder("2026-11-12T04:00:00Z", "2026-11-12T04:00:00Z")') is False
        assert self._js('pushIsOlder("", "2026-11-12T04:00:00Z")') is False
        assert self._js('pushIsOlder("2026-11-12T04:00:00Z", null)') is False

    @pytest.mark.parametrize("drawn_at,drawn_text,push_at,n,again", [
        ("2026-12-23T13:25:34Z", "0", "2026-12-23T13:25:34Z", 1, True),    # CI #2882's tie
        ("2026-12-23T13:25:34Z", "1", "2026-12-23T13:25:34Z", 1, False),   # the same count
        ("2026-12-23T13:25:33Z", "0", "2026-12-23T13:25:34Z", 1, True),    # the push newer
        ("2026-12-23T13:25:35Z", "0", "2026-12-23T13:25:34Z", 1, False),   # the load newer
        ("", "0", "2026-12-23T13:25:34Z", 1, True),                        # "Reading"
    ])
    def test_a_push_tied_to_the_second_with_another_count_is_drawn_again(
            self, drawn_at, drawn_text, push_at, n, again):
        """C4648: times are to the second, so a tie is no order; the push wins it when the
        counts differ (the store pushes each change in order, so a newer load's own push
        follows), and nothing is drawn again when they agree."""
        import json
        push = json.dumps({"network": "Lab", "at": push_at, "badge": {"n": n, "level": "warning"}})
        assert self._js(f"pushRedrawsOver({json.dumps(drawn_at)}, {json.dumps(drawn_text)}, "
                        f"{push})") is again


class TestEachPushHeardIsRecorded:
    """C4648: a count that never drew a push says which stage lost it. Each push the page hears
    is a line of the live client's record (`NMAS.record`): its count and time, and why it was
    not drawn when it was not (an older push than the count drawn, another network's)."""

    def _heard(self, attrs, *pushes):
        """The shipped `drawPushedBadge` given *pushes* on a page whose count carries *attrs*:
        ``[the record's lines, the count's text after]``."""
        import json

        import dukpy
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        page = (
            "var rec = [], attrs = " + json.dumps(attrs) + ";\n"
            "var el = {textContent: '0', className: 'count count-zero',\n"
            "  getAttribute: function (k) { return attrs.hasOwnProperty(k) ? attrs[k] : null; },\n"
            "  setAttribute: function (k, v) { attrs[k] = String(v); },\n"
            "  removeAttribute: function (k) { delete attrs[k]; },\n"
            "  hasAttribute: function (k) { return attrs.hasOwnProperty(k); },\n"
            "  classList: {add: function () {}, remove: function () {},\n"
            "              contains: function () { return false; }}};\n"
            "window.document = {getElementById: function (id) {\n"
            "  return id === 'attention-count' ? el : null; }};\n"
            "window.NMAS = {record: function (e) { rec.push(e); },\n"
            "               live: function () { return {state: 'connected'}; }};\n")
        calls = "".join(p if isinstance(p, str) else
                        f"window.NMAS_V2.drawPushedBadge({json.dumps(p)});\n" for p in pushes)
        return dukpy.evaljs("var window = {};\n" + src + "\n" + page + calls
                            + "[rec, el.textContent];")

    def test_a_push_drawn_is_recorded_with_its_count_and_time(self):
        rec, text = self._heard({"data-network": "Lab", "data-at": "2026-12-23T05:59:20Z"},
                                {"network": "Lab", "at": "2026-12-23T05:59:22Z",
                                 "badge": {"n": 1, "level": "warning"}})
        assert text == "1"
        assert [(r["event"], r["n"], r["pushed_at"], r.get("dropped")) for r in rec] == [
            ("badge", 1, "2026-12-23T05:59:22Z", None)], rec

    def test_a_push_older_than_the_count_drawn_is_recorded_as_dropped_and_why(self):
        rec, text = self._heard({"data-network": "Lab", "data-at": "2026-12-23T05:59:25Z"},
                                {"network": "Lab", "at": "2026-12-23T05:59:22Z",
                                 "badge": {"n": 1, "level": "warning"}})
        assert text == "0"
        assert [r.get("dropped") for r in rec] == [
            "older than the count drawn, 2026-12-23T05:59:25Z"], rec

    def test_the_counts_load_landing_after_a_push_in_its_second_is_drawn_over(self):
        """CI #2882 (C4648): the push, 1, heard at 0.65 s; then the count's one load landed
        with the value assembled before it, 0, stamped the same second; the swap settled and
        the page kept 0 for good. The push is drawn again, and recorded as drawn again."""
        load = ("el.textContent = '0'; el.className = 'count count-zero';\n"
                "attrs['data-at'] = '2026-12-23T13:25:34Z';\n"
                "window.NMAS_V2.redrawPushedOver();\n")
        rec, text = self._heard({"data-network": "Lab"},
                                {"network": "Lab", "at": "2026-12-23T13:25:34Z",
                                 "badge": {"n": 1, "level": "warning"}}, load)
        assert text == "1"
        assert [(r["n"], r.get("again"), r.get("dropped")) for r in rec] == [
            (1, None, None), (1, True, None)], rec

    def test_another_networks_push_is_recorded_as_dropped(self):
        rec, text = self._heard({"data-network": "Lab"},
                                {"network": "Branch", "at": "2026-12-23T05:59:22Z",
                                 "badge": {"n": 2, "level": "danger"}})
        assert text == "0"
        assert [(r["n"], r.get("dropped")) for r in rec] == [(2, "another network's")], rec


# ── a real browser ─────────────────────────────────────────────────────────────

def _browser_or_skip():
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    return browser


@pytest.fixture(scope="module")
def live_browser():
    browser = _browser_or_skip()
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        yield browser, srv, b


def _quiet():
    """tests/test_invalidation_map.py's `_wrote_in_a_browser`, less what the store's
    background worker keeps of each recompute by design (the fixture runs it, as production
    does, C3166): its held value under `attention_store.HELD_DIR`."""
    from modules import attention_store
    from tests.test_invalidation_map import _wrote_in_a_browser
    files, jobs = _wrote_in_a_browser()
    held = attention_store.HELD_DIR + "/"
    return {k: v for k, v in files.items() if not k.startswith(held)}, jobs


@pytest.fixture
def served(state, live_browser, monkeypatch):
    """The served app with Needs attention's store as in production (C3166): nothing computed
    on a request, its background worker running, the count pushed over the live connection."""
    import threading

    from modules import attention_store
    browser, srv, b = live_browser
    monkeypatch.setattr(attention_store, "COMPUTE_ON_READ", False)
    stop = threading.Event()
    worker = threading.Thread(target=attention_store.run, args=(stop,), daemon=True)
    worker.start()
    try:
        yield {"b": b, "srv": srv, "state": state}
    finally:
        stop.set()
        attention_store._wake.set()
        worker.join(10)
        try:
            b.go("about:blank")
        finally:
            browser.close_socketio_sessions()


COUNT = "document.getElementById('attention-count')"


def _wait(b, script, timeout=10):
    """`b.wait_for`, and on failure the live client's own record (NMAS.log()): whether the
    announcement ARRIVED and which panels it refreshed, so a miss names its stage."""
    try:
        return b.wait_for(script, timeout)
    except AssertionError as exc:
        trail = b.js("return JSON.stringify(window.NMAS ? NMAS.log().slice(-12) : null)")
        raise AssertionError(f"{exc}\nthe live client's record: {trail}") from None


class TestInARealBrowser:
    def test_the_count_follows_a_row_appearing_and_clearing_without_a_reload(self, served):
        b, st = served["b"], served["state"]
        kept = _quiet()
        b.go(served["srv"].url("/v2/help/about"))            # NOT the Needs attention page
        b.wait_for(f"return {COUNT} && {COUNT}.textContent.trim() === '0'")
        b.wait_for("return window.NMAS && NMAS.live().state === 'connected'")
        b.js("window.__notReloaded = 1; return 1")
        st["steps"] = [STEP]                                 # a row appears ...
        invalidation.announce(["app_version"], "test", True)  # ... and its reader announces
        _wait(b, f"return {COUNT}.textContent.trim() === '1'")
        assert "count-warning" in b.js(f"return {COUNT}.className")
        # A network job's danger row (the updater's is Mercury's own on the UX fork, C4452).
        st["jobs"] = [{"unit": "monitoring:edge-a", "state": "failing", "detail": "failing"}]
        invalidation.announce(["job_health"], "test", True)
        _wait(b, f"return {COUNT}.textContent.trim() === '2' "
                   f"&& {COUNT}.className.indexOf('count-danger') >= 0")
        st["steps"], st["jobs"] = [], []                     # both clear
        invalidation.announce(["app_version", "job_health"], "test", True)
        _wait(b, f"return {COUNT}.textContent.trim() === '0'")
        assert b.js("return window.__notReloaded") == 1      # no reload happened
        assert _quiet() == kept, 'the badge in a browser wrote the store or started a job'

    def test_each_push_the_page_hears_is_a_line_of_its_live_record(self, served):
        """C4648: the push that moved the count is in the live client's own record (the
        page's two scripts joined by `NMAS.record`), so a count that missed one says so."""
        import json

        b, st = served["b"], served["state"]
        b.go(served["srv"].url("/v2/help/about"))
        b.wait_for(f"return {COUNT} && {COUNT}.textContent.trim() === '0'")
        b.wait_for("return window.NMAS && NMAS.live().state === 'connected'")
        st["steps"] = [STEP]
        invalidation.announce(["app_version"], "test", True)
        _wait(b, f"return {COUNT}.textContent.trim() === '1'")
        heard = json.loads(b.js("return JSON.stringify(NMAS.log().filter("
                                "function (e) { return e.event === 'badge'; }))"))
        from modules import attention_store
        assert attention_store.badge()["n"] == 1             # the store's held count ...
        assert [h for h in heard if h["n"] == 1 and not h.get("dropped")], heard  # ... heard

    def test_a_row_that_clears_by_time_leaves_the_count_with_nothing_announced(
            self, served, monkeypatch):
        """Nothing announces the moment an approval expires: the background store reads its
        source again at the row's `clears_at` and pushes the count (C3166); the page asks
        for nothing."""
        import threading

        b = served["b"]
        # The approval expires LIFE s after the store's first read AFTER the clear below
        # (C4365, C4377): CI #2386 and #2392 drew the count's first push about 5.3 s after the
        # page connected, then a second 0.8 s later, and the page never read 1. A worker pass
        # already running when the test cleared the store could read this source first and
        # start the clock before the page loaded; so the clock starts only once armed, and
        # LIFE is about 2 x CI's measured 5.3 s.
        LIFE = 10
        armed, until, asked = threading.Event(), [None], []

        def approvals_source():
            now = time.time()
            asked.append(now)
            if armed.is_set() and until[0] is None:
                until[0] = now + LIFE
            rows = [attention.row(source="approvals", kind="pending", key="q1",
                                  level="warning", what="An approval is waiting",
                                  cause="a test's approval, expiring", clears_at=until[0],
                                  action={"label": "Review the approval"})] \
                if until[0] and now < until[0] else []
            return attention.source_result("approvals", "Approvals", read_at=time.time(),
                                           took_ms=0, rows=rows, checked="a test's queue")
        monkeypatch.setattr(attention, "SOURCES", (approvals_source,))
        # The worker already holds a value from the fixture's sources (it started with them):
        # dropped, so this test's one source is the value the page loads (measured: kept, the
        # count stayed at the fixture's 0 for its 20 s cadence, past this test's wait).
        from modules import attention_store
        # C4648: each badge message the store made (its pushes to the room and the one sent on
        # a page's connect), so a failure says what the server sent beside what the page heard
        # (the live client's record): a diagnosis only, nothing asserted on it.
        made, real_message, loaded = [], attention_store._badge_message, [time.time()]

        def badge_message(network, badge, at):
            made.append((round(time.time() - loaded[0], 2), (badge or {}).get("n"), at))
            return real_message(network, badge, at)
        monkeypatch.setattr(attention_store, "_badge_message", badge_message)
        attention_store.clear()
        armed.set()
        t0 = loaded[0] = time.time()
        b.go(served["srv"].url("/v2/help/about"))
        try:
            _wait(b, f"return {COUNT} && {COUNT}.textContent.trim() === '1'", 15)
        except AssertionError as exc:
            # Each read of the source, relative to the page's load, and when the clock started:
            # what the next failure needs to say which stage was late.
            raise AssertionError(f"{exc}\nthe source's reads, s from the page's load: "
                                 f"{[round(t - t0, 2) for t in asked]}; the clock started at "
                                 f"{round(until[0] - LIFE - t0, 2) if until[0] else None}; "
                                 f"the store's badge messages (s, count, assembled at): "
                                 f"{made}") from None
        b.js("window.__notReloaded = 1; return 1")
        _wait(b, f"return {COUNT}.textContent.trim() === '0'", LIFE + 15)
        assert b.js("return window.__notReloaded") == 1
        assert [t for t in asked if t >= until[0]], "its source was read again at its clear time"

    def test_it_says_it_may_be_out_of_date_and_catches_up(self, served):
        """A value past its promise, and a live channel that dropped, each mark the count
        (a quiet mark, its title saying why); the channel coming back clears it."""
        from tests import browser
        b = served["b"]
        kept = _quiet()
        b.go(served["srv"].url("/v2/help/about"))
        b.wait_for(f"return {COUNT} && {COUNT}.textContent.trim() === '0'")
        b.wait_for("return window.NMAS && NMAS.live().state === 'connected'")
        # Planted again at each poll (C4670, CI #2976): a push from the background store
        # (`drawPushedBadge`) owns these attributes and can land between a plant and the
        # one-second tick, putting the real promise back before the mark is drawn.
        stale = f"{COUNT}.setAttribute('data-stale-at', '2020-01-01T00:00:00Z'); "
        b.wait_for(f"{stale}return {COUNT}.className.indexOf('count-maybe') >= 0", 5)
        assert "within its promise" in b.js(f"return {COUNT}.title")
        # C2329: the hover names the late source the fragment carries.
        source = f"{COUNT}.setAttribute('data-stale-source', 'Grafana'); "
        b.wait_for(f"{stale}{source}return {COUNT}.title.indexOf('Grafana') >= 0", 5)
        b.js(f"{COUNT}.removeAttribute('data-stale-source'); return 1")
        b.js(f"{COUNT}.removeAttribute('data-stale-at'); return 1")
        b.wait_for(f"return {COUNT}.className.indexOf('count-maybe') < 0", 5)
        # The channel drops: the page's own socket, closed from the page (a server-side
        # close is reconnected within a tick, measured: the mark was sometimes never seen).
        b.js("window.__nmasSocket.disconnect(); return 1")
        _wait(b, f"return {COUNT}.className.indexOf('count-maybe') >= 0", 5)
        assert b.js(f"return {COUNT}.title").startswith("May be out of date")
        b.js("window.__nmasSocket.connect(); return 1")           # and comes back
        _wait(b, "return NMAS.live().state === 'connected'", 15)
        _wait(b, f"return {COUNT}.className.indexOf('count-maybe') < 0", 5)
        assert _quiet() == kept, 'the badge in a browser wrote the store or started a job'

    def test_a_push_while_the_count_is_loading_is_not_lost(self, served, monkeypatch):
        """The race, forced (C3166): the count's one load is held open with the value held
        BEFORE a row appears; the row appears, the store pushes the new count while the load
        is in flight, and the old answer settles after the push: the count ends at the push."""
        import threading

        from modules import attention_store
        b, st = served["b"], served["state"]
        b.go(served["srv"].url("/v2/help/about"))
        _wait(b, f"return {COUNT} && {COUNT}.textContent.trim() === '0'")
        entered, real = threading.Event(), attention_store.badge

        def slow(network=None):
            got = real(network)           # read BEFORE the row appears: an old answer
            entered.set()
            time.sleep(attention_store.DEBOUNCE_S + 3)
            return got
        monkeypatch.setattr(attention_store, "badge", slow)
        b.go(served["srv"].url("/v2/help/about"))            # its load begins
        assert entered.wait(10)
        st["steps"] = [STEP]
        invalidation.announce(["app_version"], "test", True)             # during it
        _wait(b, f"return {COUNT}.textContent.trim() === '1'", 15)
        _wait(b, f"return !{COUNT}.classList.contains('htmx-request') "
                 f"&& {COUNT}.textContent.trim() === '1'", 15)

    def test_the_count_equals_the_pages_own_count(self, served):
        b, st = served["b"], served["state"]
        kept = _quiet()
        st["steps"] = [STEP]
        # A network job's danger row (the updater's is Mercury's own on the UX fork, C4452).
        st["jobs"] = [{"unit": "monitoring:edge-a", "state": "failing", "detail": "failing"}]
        # As their readers would: the store (its worker already running, C3166) reads the
        # sources the announcement moves, and the open page fills itself from what it holds.
        invalidation.announce(["app_version", "job_health"], "test", True)
        b.go(served["srv"].url("/v2/"))
        b.wait_for(f"return {COUNT} && {COUNT}.textContent.trim() !== '…'")
        strong = "document.querySelector('#attention .att-summary strong')"
        _wait(b, f"return {strong} && {strong}.textContent.indexOf('items') > 0")
        page = b.js(f"return {strong}.textContent")
        assert page == f"{b.js(f'return {COUNT}.textContent.trim()')} items"
        assert _quiet() == kept, 'the badge in a browser wrote the store or started a job'
