"""Every Needs attention row says how it clears; a person acknowledges an EVENT row (the
operator, 2026-10-02).

"Add 'Acknowledge…' to event rows: a required reason, recorded with who and when; the row
leaves Needs attention; the device's History keeps the restart marked unplanned +
acknowledged, by whom, why. A NEW restart is a new row… Then for EVERY row kind in the
40-kind declaration, state how it clears — the condition resolving, a person acknowledging,
or time — and show that on the row ('clears when…')."

On s3's REAL reboot (the restarts tests' capture) and a repeated authorisation shaped as
`receipts.authorisations_by_device` returns it:

- CLEARS covers every declared kind, both ways, each with known ways and words; the kinds
  acknowledged here are exactly the ones whose ways say so and need an event;
- every row carries "Clears when …", and both pages draw it;
- an acknowledgement goes through the real route as the verified person, refuses a reason
  without the shape of one, a row not on the page, a different event and a kind that clears
  by itself; the row leaves the list and is named under what was checked;
- it covers THAT event: a new restart is a new row, the same line authorised once more
  raises its row again;
- History keeps the restart unexpected, marked acknowledged, by whom and why;
- an unreadable acknowledgement record hides nothing and says so.
"""

import json
import os
import re
import time

import pytest

from tests.test_restarts import _cached, _expected_boot, _read, _series

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    return tmp_path


def _client():
    from app import app
    app.config["TESTING"] = True
    return app.test_client()


def _attention():
    """What Needs attention draws its rows from (`routes.v2._attention`: `needs_attention()`,
    masked on the way out), read in a v2 request as the page reads it. Today's JSON read of the
    same build (GET /attention) left with today's panel at 7.8 (P7-27)."""
    from app import app
    from routes.v2 import _attention as page

    with app.test_request_context("/v2/attention"):
        return page()


def _restarts_cached(monkeypatch, value):
    """The restart reader's stored value, read just now: a value dated in the past with its
    180 s promise is a stale source, which is its own row (C1271), and these tests are about
    acknowledging a restart, not about staleness."""
    from modules import reader_job
    real = reader_job.read_cached
    fresh = _cached(value)
    fresh["doc"]["last_good"]["value_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    monkeypatch.setattr(reader_job, "read_cached",
                        lambda name: fresh if name == "restarts" else real(name))


def _only(monkeypatch, *names):
    """Needs attention with only the named sources, so the test reads its own rows."""
    from modules import attention
    monkeypatch.setattr(attention, "SOURCES", [getattr(attention, n) for n in names])


def _ack(row, event, why):
    return _client().post("/attention/acknowledge", json={"row": row, "event": event, "why": why})


class TestEveryKindSaysHowItClears:
    def test_clears_covers_every_declared_kind_both_ways(self):
        from modules.attention import CLEAR_WAYS, CLEARS, ROW_KINDS
        assert len(ROW_KINDS) >= 40
        assert set(CLEARS) == set(ROW_KINDS)
        for kind, (ways, words) in CLEARS.items():
            assert ways and set(ways) <= set(CLEAR_WAYS), kind
            assert len(words.split()) >= 3 and not words.endswith("."), kind

    def test_every_row_that_draws_acknowledge_is_one_the_handler_accepts(self):
        """C2295's contract (the operator, 2026-11-01; C2280's class, the UI promising what its
        handler will not do): every kind a row draws Acknowledge… for (ACKNOWLEDGED_HERE, the
        row's ``acknowledge``) has its source in the handler's map, a function the handler
        can read the row from; and a kind outside it draws neither the button nor the words."""
        from modules import attention as A
        sources = {s for s, _k in A.ACKNOWLEDGED_HERE}
        assert len(sources) >= 8, sources
        missing = sorted(s for s in sources if s not in A._ACK_SOURCES)  # noqa: SLF001
        assert missing == [], f"drawn Acknowledge…, refused by the handler: {missing}"
        for s, fn in A._ACK_SOURCES.items():  # noqa: SLF001
            assert callable(getattr(A, fn, None)), (s, fn)
        page = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                 "templates", "v2", "_attention.html"), encoding="utf-8").read()
        assert "{%- if r.acknowledge %}" in page, "the button is drawn only where it may be"
        row = A.row(source="restarts", kind="unplanned", key="k", what="w", cause="c",
                    action={"label": "read it"}, level="warning", event="e")
        assert row["acknowledge"] is True

    def test_the_kinds_acknowledged_here_say_so(self):
        from modules.attention import ACKNOWLEDGED_HERE, CLEARS
        assert ACKNOWLEDGED_HERE == {("restarts", "unplanned"), ("authorisations", "repeated"),
                                     ("operations", "interrupted"),
                                     ("grafana", "series"),     # within its band (C433)
                                     # A window's new SSH host keys (C906, 2026-10-16).
                                     ("host_key_windows", "window"),
                                     # An adjacency's logged drops, within its band (C589).
                                     ("adjacency_log", "flap"),
                                     # A classified message's day well above its median
                                     # (C4570): the next day is its own event.
                                     ("known_noise_rate", "rising"),
                                     # One deploy's lines verify could not read back (C1542).
                                     ("deploys", "read_back"),
                                     # One deploy, restore or command plan that did not
                                     # finish clean, by its receipt (C4308, the operator,
                                     # 2026-11-27/28: it clears only by a later run).
                                     ("deploys", "failed"),
                                     # One span self-healing's detection skipped, by its
                                     # bounds (C4309: it clears only by time).
                                     ("job_health", "unscanned"),
                                     # What a job that ran well found, for a week (C1791).
                                     ("job_health", "finding"),
                                     # One console survey's or kick-start's run (O6a).
                                     ("console_ztp", "not_blank"), ("console_ztp", "failed"),
                                     # The newest AI call that withheld a line (C2272).
                                     ("ai_withheld", "withheld"),
                                     # A destination's last failed delivery (board H, H7).
                                     ("notify", "failed"),
                                     # One interrupted heal, by its decision (board H, H6).
                                     ("heal", "interrupted"),
                                     # One can't-fix incident, by its id (board H, H8).
                                     ("heal", "cant_fix"),
                                     # One open incident no other row names, by its id
                                     # (C3701, the operator, 2026-11-14).
                                     ("heal", "incident"),
                                     # One hold a person resolves, by its decision (H9).
                                     ("heal", "held"),
                                     # A fixed device whose tail (save, golden, read again)
                                     # failed, by its incident (e400a31f, the operator,
                                     # 2026-11-16).
                                     ("heal", "tail_flag"),
                                     # The findings that replaced the time-based limits, each
                                     # back only when its count is reached again (106c117d,
                                     # e9902af0, the operator, 2026-11-16).
                                     ("heal", "recurrence"), ("heal", "fight"),
                                     # One held or failed port bounce, by its decision (H20).
                                     ("heal", "bounce"),
                                     # One held or failed BGP session clear, by its
                                     # decision (H23).
                                     ("heal", "clear"),
                                     # One change of a network's controller Python, by its
                                     # id (the operator, 2026-11-07).
                                     ("controller_python", "changed"),
                                     # A scheduled job's failed run, by its id, until the
                                     # workflow's next scheduled run (the operator,
                                     # 2026-11-11; tests/test_scheduled_job_acknowledge.py).
                                     ("scheduled_jobs", "failed")}
        for kind in ACKNOWLEDGED_HERE:
            assert "acknowledge" in CLEARS[kind][0], kind
        # Every other kind naming acknowledge does it through its OWN control, named.
        for kind, (ways, words) in CLEARS.items():
            if "acknowledge" in ways and kind not in ACKNOWLEDGED_HERE:
                assert re.search(r"on the (Update page|Remote card)|authorises", words), kind

    #: A name from the code in a sentence a person reads: a constant, a module's attribute or a
    #: file's name, or a snake_case identifier (C3854, MERCURY_CHARTER R5).
    INTERNAL = re.compile(r"\b[A-Z]{2,}_[A-Z_]+\b|\b[a-z]+\.[a-z_]+\b|\b[a-z]+_[a-z_]+\b")

    def test_no_kind_says_how_it_clears_in_the_code_s_names(self):
        """C3854: how a row clears is drawn in its default view, so it reads in words; the
        code's names stay under its Details."""
        from modules.attention import CLEARS
        assert len(CLEARS) >= 100, "a floor: the kinds declared"
        named = {kind: self.INTERNAL.findall(words) for kind, (_ways, words) in CLEARS.items()
                 if self.INTERNAL.search(words)}
        assert not named, named
        # The pattern finds each kind of name (a control by a path apart from CLEARS).
        for planted in ("7 days pass (CANT_FIX_DAYS)", "24 hours (dampening.STABLE_HOURS)",
                        "the list's interrupted.jsonl", "its stable_hours"):
            assert self.INTERNAL.search(planted), planted

    def test_no_row_s_literal_what_or_cause_names_the_code(self):
        """C3854: a row's what and cause are drawn in its default view too. Every `row()` call
        in modules/attention.py is parsed, and the literal words of its what and cause (plain
        strings, an f-string's literal parts, a concatenation's, a conditional's) are read;
        a what or cause passed as a variable is its builder's, not read here."""
        import ast
        from pathlib import Path

        def words(node):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                return [node.value]
            if isinstance(node, ast.JoinedStr):
                return [v.value for v in node.values if isinstance(v, ast.Constant)]
            if isinstance(node, ast.BinOp):
                return words(node.left) + words(node.right)
            if isinstance(node, ast.IfExp):
                return words(node.body) + words(node.orelse)
            return []

        def named_in(src):
            calls, named = 0, {}
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "row":
                    for kw in node.keywords:
                        if kw.arg in ("what", "cause") and words(kw.value):
                            calls += 1
                            found = [m for t in words(kw.value)
                                     for m in self.INTERNAL.findall(t)]
                            if found:
                                named[(node.lineno, kw.arg)] = found
            return calls, named

        src = (Path(__file__).resolve().parents[1] / "modules" / "attention.py").read_text()
        calls, named = named_in(src)
        assert calls >= 150, f"a floor: {calls} literal whats and causes read"
        assert not named, named
        # A planted call of each shape is found (a control by a path apart from attention.py).
        planted = ('row(cause=f"it waits (waits.HEAL_BOUNDS) on {x}")\n'
                   'row(what="edit host_vars/" + h + ".yml")\n'
                   'row(cause="a" if x else "past CANT_FIX_DAYS")\n')
        assert len(named_in(planted)[1]) == 3

    def test_the_days_and_hours_said_are_the_code_s(self):
        """The words give the numbers the code holds, so a changed bound changes its words."""
        from modules import attention as A
        from modules.heal import dampening
        assert f"or {A.CANT_FIX_DAYS} days pass" in A.CLEARS[("heal", "bounce")][1]
        assert f"or {A.CANT_FIX_DAYS} days pass" in A.CLEARS[("heal", "clear")][1]
        words = A.CLEARS[("heal", "dampening")][1]
        assert f"no bounce for {dampening.STABLE_HOURS} hours" in words
        assert f"or {dampening.ENDED_DAYS} days after it" in words

    def test_a_row_carries_how_it_clears(self):
        from modules.attention import CLEARS, row
        r = row(source="drift", kind="disabled", key="x", what="w", cause="c",
                action={"label": "switch it on"}, level="warning")
        assert r["clears"] == {"ways": list(CLEARS[("drift", "disabled")][0]),
                               "when": "drift checking is switched back on"}
        assert r["acknowledge"] is False

    def test_an_event_row_without_its_event_is_refused(self):
        from modules.attention import RowRefused, row
        with pytest.raises(RowRefused, match="acknowledged per event"):
            row(source="restarts", kind="unplanned", key="k", what="w", cause="c",
                action={"label": "read its reason"}, level="warning")

    def test_both_pages_draw_it(self, store, monkeypatch):
        _restarts_cached(monkeypatch, _read(now=time.time()))
        _only(monkeypatch, "restart_source")
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        html = _client().get("/v2/attention").get_data(as_text=True)
        assert "Clears when a person acknowledges it with a reason, or 7 days after the " \
               "restart; History keeps it either way" in html
        # And WHEN the seven days end (the row's clears_at, 2026-10-02): the moment the page
        # and the sidebar's count re-read on: the one clock's, in the viewer's zone, its UTC
        # instant on the hover (`_macros.clock`, docs/UI_RULES.md "One time zone per screen").
        assert re.search(r"either way \(by <time class=\"clock\" datetime=\"[0-9TZ:-]+\" "
                         r"data-clock=\"date\" title=\"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC\">"
                         r"[A-Z][a-z]{2} \d{1,2} \d\d:\d\d( \S+)?</time>\)\.", html)
        # And the landing page, Needs attention as a person opens it (the list above is its
        # redraw). Today's panel (`static/js/nmas_attention.js`), the second page this read
        # until P7-27, left with today's index.
        landing = _client().get("/v2/").get_data(as_text=True)
        assert _wrote() == kept, 'drawing a restart row wrote the store or started a job'
        assert "Clears when a person acknowledges it with a reason, or 7 days after the " \
               "restart; History keeps it either way" in landing


class TestAcknowledgingARestart:
    def test_through_the_real_route_the_row_leaves_and_is_named(self, store, monkeypatch):
        from modules.acknowledgements import read
        _restarts_cached(monkeypatch, _read(now=time.time()))
        _only(monkeypatch, "restart_source")
        before = _attention()
        r = before["rows"][0]
        assert r["acknowledge"] is True and r["event"]
        html = _client().get("/v2/attention").get_data(as_text=True)
        assert 'x-data="acknowledge"' in html and f'data-row="{r["id"]}"' in html
        assert 'data-op="needs-attention"' in html

        got = _ack(r["id"], r["event"], "expected: the backup stalled the host, see C289")
        assert got.status_code == 200, got.get_json()
        assert "acknowledgements" in got.headers.get("X-NMAS-Invalidates", "")
        rec = read()["rows"][0]
        assert rec["by"] == "test-person@example.invalid" and rec["verified"] == "access"
        assert rec["why"] == "expected: the backup stalled the host, see C289"
        assert rec["row"] == r["id"] and rec["event"] == r["event"] and rec["at"]

        after = _attention()
        assert after["rows"] == []
        # Board E2a: the page's model names the person by display name (the part before the
        # "@"); the acknowledgement's record, read above, keeps the identity.
        assert after["acknowledged"][0]["by"] == "test-person"
        # The list is drawn under its own filter only (the operator, 2026-11-28).
        page = _client().get("/v2/attention?show=ack").get_data(as_text=True)
        assert "Acknowledged, so not listed" in page and "see C289" in page
        everything = _client().get("/v2/attention").get_data(as_text=True)
        assert "Acknowledged, so not listed" not in everything and "see C289" not in everything
        assert 'data-show="ack"' in everything, "the chip, its one way in"

    @pytest.mark.parametrize("why", ["", "ok", "fine ok"])
    def test_a_reason_without_the_shape_of_one_is_refused(self, store, monkeypatch, why):
        from modules.acknowledgements import read
        _restarts_cached(monkeypatch, _read(now=time.time()))
        _only(monkeypatch, "restart_source")
        r = _attention()["rows"][0]
        got = _ack(r["id"], r["event"], why)
        assert got.status_code == 409 and "needs a reason" in got.get_json()["error"]
        assert read()["state"] == "absent"

    def test_a_record_that_cannot_be_written_is_refused_and_the_row_stays(self, store,
                                                                           monkeypatch):
        """K31: on the records database, an acknowledgement the database did not take is
        refused with what it answered, never answered as recorded."""
        from modules import acknowledgements

        def refused(*_a, **_k):
            raise RuntimeError("mercury@127.0.0.1:5433/mercury did not accept the connection")
        monkeypatch.setattr(acknowledgements, "record", refused)
        _restarts_cached(monkeypatch, _read(now=time.time()))
        _only(monkeypatch, "restart_source")
        r = _attention()["rows"][0]
        got = _ack(r["id"], r["event"], "a planned reload in the maintenance window")
        assert got.status_code == 409, got.get_json()
        assert "could not be recorded" in got.get_json()["error"]
        assert "did not accept the connection" in got.get_json()["error"]
        assert [x["id"] for x in _attention()["rows"]] == [r["id"]], "the row stays"

    def test_a_row_not_on_the_page_another_event_and_a_condition_are_refused(
            self, store, monkeypatch):
        _restarts_cached(monkeypatch, _read(now=time.time()))
        r = _attention()
        row = next(x for x in r["rows"] if x["source"] == "restarts")
        why = "looked at it and it was expected"
        gone = _ack("restarts:Lab|s9|2026-10-01T00:00:00Z", "2026-10-01T00:00:00Z", why)
        assert gone.status_code == 409 and "not on Needs attention now" in gone.get_json()["error"]
        later = _ack(row["id"], "2026-10-03T00:00:00Z", why)
        assert later.status_code == 409 and "a later event" in later.get_json()["error"]
        cond = _ack("drift:Default:disabled", "x", why)
        assert cond.status_code == 409 and "clears when its condition resolves" \
            in cond.get_json()["error"]

    def test_a_new_restart_is_a_new_row(self, store, monkeypatch):
        """The acknowledgement names the restart's time: the device's next restart is
        another event, never covered by it."""
        v = _read(now=time.time())
        _restarts_cached(monkeypatch, v)
        _only(monkeypatch, "restart_source")
        r = _attention()["rows"][0]
        assert _ack(r["id"], r["event"], "expected during the backup window").status_code == 200
        nxt = dict(v["recent_unplanned"][0], at="2026-10-02T09:00:00Z",
                   seen_at="2026-10-02T09:01:00Z", recorded_at="2026-10-02T09:01:30Z")
        v2 = dict(v, recent_unplanned=[nxt] + v["recent_unplanned"])
        _restarts_cached(monkeypatch, v2)
        rows = _attention()["rows"]
        assert [x["event"] for x in rows] == ["2026-10-02T09:00:00Z"]

    def test_history_keeps_it_unexpected_and_says_who_acknowledged(self, store, monkeypatch):
        from modules import device_page
        from modules.nsot import listref
        _restarts_cached(monkeypatch, _read(now=time.time()))
        _only(monkeypatch, "restart_source")
        r = _attention()["rows"][0]
        _ack(r["id"], r["event"], "expected during the backup window")
        monkeypatch.setattr("modules.nsot.repo.golden_history", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.hostvars.intent_commits", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.receipts.read",
                            lambda *a, **k: {"state": "absent", "rows": []})
        ref = listref.ListRef(name="Lab", slug="lab", data_dir=str(store), repo_dir=str(store),
                              csv_path="")
        ev = [e for e in device_page.history(ref, {"hostname": "s3"})["events"]
              if e["kind"] == "restart"][0]
        assert ev["what"] == "Restarted unexpectedly" and "acknowledged" in ev["marks"]
        assert ev["outcome"] == "crash", "acknowledging never makes it planned"
        assert ev["acknowledged"]["by"] == "test-person@example.invalid"
        assert ev["acknowledged"]["why"] == "expected during the backup window"

    def test_an_unreadable_record_hides_nothing_and_says_so(self, store, monkeypatch):
        _restarts_cached(monkeypatch, _read(now=time.time()))
        _only(monkeypatch, "restart_source")
        r = _attention()["rows"][0]
        (store / "acknowledgements.jsonl").write_text(json.dumps(
            {"row": r["id"], "event": r["event"], "by": "x", "why": "y"}) + "\n{torn")
        got = _attention()
        assert [x["id"] for x in got["rows"]] == [r["id"]]
        assert "Acknowledgements" in got["unreadable"]
        refused = _ack(r["id"], r["event"], "expected during the backup window")
        assert refused.status_code == 409 and "could not be read" in refused.get_json()["error"]


class TestARepeatedAuthorisation:
    def _counts(self, monkeypatch, count, last_at):
        monkeypatch.setattr("modules.nsot.receipts.authorisations_by_device", lambda lst: {
            "state": "ok", "devices": {"r2": {"shutdown": {
                "count": count, "first_at": "2026-10-01T10:00:00Z", "last_at": last_at,
                "last_actor": "a@example.com", "last_reason": "the lab link is down"}}}})

    def test_acknowledged_it_leaves_and_one_more_authorisation_raises_it(self, store, monkeypatch):
        _only(monkeypatch, "authorisation_source")
        self._counts(monkeypatch, 3, "2026-10-02T08:00:00Z")
        r = _attention()["rows"][0]
        assert r["kind"] == "repeated" and r["acknowledge"]
        assert "Clears when" not in r["what"] and r["clears"]["ways"] == ["acknowledge"]
        assert _ack(r["id"], r["event"], "the lab link flaps, tracked in C289").status_code == 200
        assert _attention()["rows"] == []
        self._counts(monkeypatch, 4, "2026-10-02T11:00:00Z")
        again = _attention()["rows"]
        assert len(again) == 1 and again[0]["event"].startswith("4 authorisations")


def test_the_series_reaches_the_case():
    """The capture holds a reboot, so the restart rows above are real ones."""
    assert _expected_boot()[0] > _series()[0][0]


class TestThePlannedWindowAPI:
    """The operator, 2026-10-02: the redeploy script declares its planned-restart window
    "through the product's API, after the typed confirmation and before it touches the
    lab". POST /restarts/planned: the one writer (`record_planned`), the VERIFIED caller as
    who, and the late-window rule."""

    def _post(self, **body):
        return _client().post("/restarts/planned", json=body)

    def test_a_window_is_recorded_as_the_verified_person(self, store):
        from modules.restarts import _data, _read_jsonl
        got = self._post(list="Default", devices=["*"], minutes=45, why="lab redeploy",
                         by="somebody-else@example.com")
        assert got.status_code == 200, got.get_json()
        assert "restarts" in got.headers.get("X-NMAS-Invalidates", "")
        row = _read_jsonl(_data("planned_restarts.jsonl"))["rows"][0]
        assert row["by"] == "test-person@example.invalid", "never a name from the body"
        assert row["via"] == "api" and row["devices"] == ["*"] and row["list"] == "Default"

    def test_a_late_window_is_refused_and_a_correction_accepted(self, store):
        _read(now=time.time(), network="Default")
        boot, _seen = _expected_boot()
        start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(boot - 600))
        late = self._post(list="Default", devices=["s3"], minutes=11, why="the redeploy",
                          **{"from": start})
        assert late.status_code == 409 and "already seen (s3 at" in late.get_json()["error"]
        ok = self._post(list="Default", devices=["s3"], minutes=11, why="the redeploy",
                        correction="planned before the tool could record it", **{"from": start})
        assert ok.status_code == 200 and ok.get_json()["covered"] == 1

    @pytest.mark.parametrize("body,words", [
        ({"list": "Nope", "devices": ["*"], "minutes": 5, "why": "x y z"}, "no device list"),
        ({"list": "Default", "devices": [], "minutes": 5, "why": "x y z"}, "devices is a list"),
        ({"list": "Default", "devices": ["*"], "minutes": 0, "why": "x y z"}, "minutes is"),
        ({"list": "Default", "devices": ["*"], "minutes": 5, "why": "x y z", "from": "soon"},
         "is not a UTC time"),
    ])
    def test_malformed_requests_are_refused_by_name(self, store, body, words):
        got = self._post(**body)
        assert got.status_code == 400 and words in got.get_json()["error"]

    def test_a_service_needs_the_operation_granted(self):
        from modules.route_gates import GATES
        g = GATES["restarts.planned"]
        assert g.kind == "configure" and g.operation == "planned_restart"
