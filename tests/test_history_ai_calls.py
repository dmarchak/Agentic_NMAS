"""History's record of AI calls (PHASE8_PLAN 15.14, the operator, 2026-10-25 and 2026-10-26),
on test_ai_explain's world (the real builder's pack, the gateway allowed, a fake `send`).

- Recorded at the source: the subject is written with the call (gateway), and what became of
  the answer is its own append-only use row, keyed by the call (Explain: shown, or refused by
  validation); a use row neither counts as a call nor costs.
- Drawn: the row says the feature, its subject and what became of it; its record holds the
  model, the tokens, the cost and the use; a device's History tab shows the calls whose subject
  names the device, and no other.
- Opened (the operator, 2026-10-26: "the exact wording of the prompt that was given and the
  exact structured response ... similar to how device configuration changes have a window"):
  `/v2/history/ai-call/<id>` draws the request part by part as it left the host (the
  instructions, each context block and each data block by its name) and the answer laid out
  for reading; a large part folds with its size; a secret planted in the data is never in the
  stored prompt or the drawn one; a call refused before it was sent says nothing was sent; a
  malformed or unknown id says so.
"""
import json

import pytest

from modules import history_sources as HS
from modules.ai import calls, explain
from tests.test_ai_explain import _answer, _explain, world  # noqa: F401 (the fixture)
from tests.test_device_v2 import lab  # noqa: F401 (the fixture)
from tests.test_evidence_pack import pack_lab  # noqa: F401 (the fixture)


def _ledger():
    """The AI call ledger's bytes (`calls._path()`): History draws it and appends nothing."""
    with open(calls._path(), "rb") as fh:
        return fh.read()


def _call(world):  # noqa: F811
    world.answer = _answer(world.pack)
    got = _explain(world)
    assert got["ok"] is True, got
    return got["call_id"]


def test_the_subject_is_written_with_the_call_and_the_use_after_it(world):  # noqa: F811
    call_id = _call(world)
    (row,) = calls.read()["rows"]
    assert row["id"] == call_id
    assert row["subject"] == {"kind": "alert", "id": world.pack["id"],
                              "rule": world.pack["rule"], "devices": [world.pack["device"]]}
    (use,) = calls.uses()[call_id]
    assert use["use"] == "shown: answer" and use["links"]["anchor"] == f"explain-{world.pack['id']}"
    assert calls.spent_usd(row["at"][:10])["calls"] == 1, "a use row is no call"


def test_an_answer_refused_by_validation_is_its_use(world):  # noqa: F811
    a = _answer(world.pack)
    a["hypotheses"][0]["evidence_refs"] = ["logs:999"]
    world.answer = a
    got = _explain(world)
    assert got["error"] == "couldnt_analyse"
    (use,) = calls.uses()[got["call_id"]]
    assert use["use"] == "refused by validation" and "logs:999" in use["detail"]


def test_the_row_says_the_feature_its_subject_and_what_became_of_it(world):  # noqa: F811
    _call(world)
    ctx = {"device": "", "limit": 50}
    (e,) = HS.ai_calls(ctx)["events"]
    # Premise corrected (C4562, C1953): the model and the feature as people name them.
    assert e["what"].startswith(f"AI call: Explain · the alert {world.pack['rule']}: shown: "
                                "answer (Claude Sonnet 5.5, $")
    record = dict(e["record"])
    assert record["About"] == f"the alert {world.pack['rule']}"
    assert record["Feature"] == "explain"
    assert record["Tokens"] == "4000 in, 300 out, cache 0 written, 0 read"
    assert record["Then"] == "shown: answer" and e["call"] and e["devices"] == ["r1"]


def test_a_join_is_drawn_as_a_join_of_its_call_and_the_call_names_who_joined(world):  # noqa: F811
    """C1854: a press sent again with its key is the joiner's own row, drawn as a join (nothing
    sent, $0, the call's outcome, opening the call's prompt and answer), never a second call;
    the call's row names who joined it, and the day's spend counts one call."""
    import app as APP
    from flask import g

    from modules.ai import presses, triggers
    from tests.ai_person import identity_of
    world.answer = _answer(world.pack)
    actor = "operator@example.com"
    for _ in range(2):
        # One request carrying the press's key and its verified person (C1843: a person
        # trigger names the request's own verified actor), as the route makes it.
        with APP.app.test_request_context("/x", method="POST",
                                          headers={presses.HEADER: "h" * 32}):
            g.nmas_identity = identity_of(actor)
            got = explain.explain(world.pack["id"], actor=actor,
                                  trigger=triggers.person(actor), send=world.send,
                                  today="2026-10-25")
    assert got["ok"] is True and len(world.sent) == 1
    by_kind = {e["record"][0][1] != got["call_id"]: e
               for e in HS.ai_calls({"device": "", "limit": 50})["events"]}
    join, call = by_kind[True], by_kind[False]
    # Premise corrected (C4562): the model as people name it, not its id.
    assert join["what"] == (f"AI call: Explain · the alert {world.pack['rule']}: joined call "
                            f"{got['call_id']}, nothing sent (Claude Sonnet 5.5, $0.00)")
    assert join["outcome"] == "ok" and join["call"] == got["call_id"]
    assert dict(join["record"])["Joined call"] == got["call_id"]
    (row,) = [r for r in calls.read()["rows"] if r.get("verdict") == "joined"]
    assert dict(call["record"])["Joined by"] == f"{row['actor']} at {row['at']}"
    assert calls.spent_usd(row["at"][:10])["calls"] == 1, "a join is no call"


def test_history_parses_the_record_once_then_only_what_was_appended(world, monkeypatch):  # noqa: F811
    """History's 13 s on the host (2026-10-29): the whole AI calls record (416 MB) parsed twice a
    load. History reads the kept rows (`calls.kept_all`): one parse of the record a process,
    later loads parsing only the lines appended since, a call recorded between loads drawn,
    and no row kept holding the request as sent (`WINDOW_WITHOUT`; an opened row reads its
    call whole)."""
    from modules import records_migrate as RM

    parses = []
    real_tail, real_all = RM._tail_rows, calls._all
    monkeypatch.setattr(RM, "_tail_rows", lambda *a, **k: parses.append(a[0]) or real_tail(*a, **k))

    def history(ctx):
        # The whole-record read refused while History reads (a feature's own call may use it).
        monkeypatch.setattr(calls, "_all", lambda: (_ for _ in ()).throw(
            AssertionError("History read the whole record")))
        try:
            return [e["call"] for e in HS.ai_calls(ctx)["events"]]
        finally:
            monkeypatch.setattr(calls, "_all", real_all)

    first = _call(world)
    ctx = {"device": "", "limit": 50}
    before = len(parses)
    assert history(ctx) == [first]
    assert len(parses) - before <= 1, parses
    parsed = len(parses)
    second = _call(world)
    assert history(ctx) == [second, first]
    assert len(parses) == parsed, "the appended lines alone were parsed, not the record again"
    assert all("request" not in r for _at, r in RM._kept[calls._path()]["rows"])
    assert calls.find(second)["row"]["request"], "an opened row still reads its call whole"


def test_history_copies_no_kept_row_and_a_spend_read_still_gets_copies(world, monkeypatch):  # noqa: F811
    """C3166 (2026-12-17): copying each of the AI calls record's 40,155 kept rows was 0.67 s of
    every History load on the host, under the lock every AI spend read waits on. History only
    reads the rows, so it takes the kept ones themselves (`kept_all(copies=False)`), the same
    rows and the same page; every other read still gets copies, so a caller changing one
    changes nothing kept. Counted as work (`records_migrate._copy`), never as time."""
    from modules import records_migrate as RM

    first, second = _call(world), _call(world)
    copied = []
    real = RM._copy
    monkeypatch.setattr(RM, "_copy", lambda row: copied.append(1) or real(row))
    ctx = {"device": "", "limit": 50}
    assert [e["call"] for e in HS.ai_calls(ctx)["events"]] == [second, first]
    assert copied == [], "History copied kept rows it only reads"
    kept = calls.kept_all()["rows"]
    assert len(copied) == len(kept) >= 4, "a spend read copies each row (two calls, their uses)"
    assert calls.kept_all(copies=False)["rows"] == kept, "the same rows, uncopied"
    kept[-1]["changed_by_a_caller"] = True
    assert all("changed_by_a_caller" not in r for r in calls.kept_all(copies=False)["rows"]), \
        "a copy a caller changed reached the kept rows"


def test_a_read_only_window_makes_no_object_for_any_kept_row(tmp_path):
    """C3166 (2026-12-22): a window read with *copies* False is a slice of the kept rows, its
    ``(at, row)`` pairs the kept pairs themselves, so a read makes nothing per row (a new pair
    each set off the collector's walks of the kept record: on the host 61 to 106 ms a read of
    40,279 rows, 13 ms with the collector off); the same rows, cut where the copying read cuts, with a row of no
    time kept and a row older than the floor stopping the read back from the end."""
    import datetime
    import json as J

    from modules import records_migrate as RM

    def at(minute):
        return f"2026-12-22T04:{minute:02d}:00Z"

    path = tmp_path / "rows.jsonl"
    rows = [{"at": at(1), "n": 1}, {"at": at(2), "n": 2}, {"n": 3}, {"at": at(4), "n": 4},
            {"at": at(5), "n": 5}]
    path.write_text("".join(J.dumps(r) + "\n" for r in rows), encoding="utf-8")
    every = RM._EVERY
    copied = RM._tail_rows_kept(str(path), every, False)
    shared = RM._tail_rows_kept(str(path), every, False, copies=False)
    assert [r for _a, r in shared] == [r for _a, r in copied] == rows
    kept = RM._kept[str(path)]["rows"]
    assert all(a is b for a, b in zip(shared, kept)), "the kept pairs, none made anew"
    assert shared is not kept, "a slice: a caller's list is never the kept one"
    floor = datetime.datetime(2026, 12, 22, 4, 3, tzinfo=datetime.timezone.utc)
    assert RM._window(kept, floor, copies=False) == RM._window(kept, floor) == kept[2:], \
        "cut at the newest row older than the floor; a row of no time is kept"
    assert RM._window(kept, datetime.datetime(2027, 1, 1, tzinfo=datetime.timezone.utc),
                      copies=False) == []


def test_a_device_s_tab_shows_only_the_calls_about_it(world):  # noqa: F811
    _call(world)
    assert len(HS.ai_calls({"device": "r1", "limit": 50})["events"]) == 1
    assert HS.ai_calls({"device": "r2", "limit": 50})["events"] == []


def test_an_older_row_with_no_subject_reads_as_the_installation():
    assert HS.subject_words({}) == "the installation"
    assert HS.subject_words({"kind": "query", "id": "Lab"}) == "a question on Lab"


def test_c3042_every_subject_a_call_names_reads_in_words_never_its_key():
    """C3042: SDN › Policies' draft, the SDN analyst's snapshot and the fix-it path's incident
    are drawn in words on History's AI-call row and in the calls file's `about` column."""
    assert HS.subject_words({"kind": "sdn_policy", "id": "Lab", "devices": []}) == \
        "an SDN policy drafted from words on Lab"
    assert HS.subject_words({"kind": "sdn_snapshot", "id": "2026-12-23T10:00:00Z"}) == \
        "the SDN analyst's snapshot 2026-12-23T10:00:00Z"
    assert HS.subject_words({"kind": "heal_incident", "id": "x", "devices": ["edge1"]}) == \
        "the incident on edge1"
    for kind in ("sdn_policy", "sdn_snapshot", "heal_incident"):
        assert kind not in HS.subject_words({"kind": kind, "id": "", "devices": []}), kind


def test_the_opened_row_draws_the_prompt_as_sent_and_the_answer_as_received(world):  # noqa: F811
    from html import unescape
    call_id = _call(world)
    sent = world.sent[-1]["body"]
    r = world.lab["client"].get(f"/v2/history/ai-call/{call_id}")
    html = unescape(r.get_data(as_text=True))
    assert r.status_code == 200
    assert "Sent to the model" in html and "Received" in html
    names = [p["name"] for p in HS.ai_call(call_id)["sent"]]
    assert names[0] == f"the instructions (explain.v{explain.PROMPT[1]})"
    assert "context: pack_format" in names and "data: pack" in names
    assert names[-1] == "data: the_alert"
    # The instructions exactly as they were sent.
    assert sent["system"][0]["text"].strip()[:120] in html
    # The answer, laid out for reading.
    assert json.dumps(world.answer["hypotheses"][0]["claim"])[1:-1] in html
    assert '"outcome": "answer"' in html
    assert "Laid out for reading" in html


def test_a_large_part_folds_and_says_its_size(world, monkeypatch):  # noqa: F811
    monkeypatch.setattr(HS, "AI_BLOCK_FOLD", 50)
    call_id = _call(world)
    view = HS.ai_call(call_id)
    big = [p for p in view["sent"] if p["fold"]]
    assert big and all(p["size"] > 50 for p in big)
    sent, kept = len(world.sent), _ledger()
    html = world.lab["client"].get(f"/v2/history/ai-call/{call_id}").get_data(as_text=True)
    assert len(world.sent) == sent and _ledger() == kept, "opening the call asked or recorded"
    assert f"({big[0]['size']} characters, folded)" in html


def test_a_planted_secret_is_never_in_the_stored_prompt_or_the_drawn_one(world,  # noqa: F811
                                                                           monkeypatch):
    """The pack carries a stored secret's value it kept (test_ai_explain's planted
    description); the egress mask takes it out before it leaves, so the record and the window
    hold only its mask."""
    from modules import redact
    from tests.test_evidence_pack import _section
    alias = _section(world.pack, "alert")["pieces"][0]["labels"]["ifAlias"]
    stored = alias.split()[2]
    monkeypatch.setattr(redact, "known_secret_values", lambda: {stored: "Lab:enable"})
    call_id = _call(world)
    (row,) = calls.read()["rows"]
    assert stored not in json.dumps(row)
    from tests.test_explain_beta import _done
    kept = _ledger(), _done(world)
    html = world.lab["client"].get(f"/v2/history/ai-call/{call_id}").get_data(as_text=True)
    assert (_ledger(), _done(world)) == kept, "drawing the call sent, recorded or kept one"
    assert stored not in html


def test_a_call_refused_before_it_was_sent_says_nothing_was_sent(world):  # noqa: F811
    world.settings.pop("ai_hosted")
    got = _explain(world)
    assert got["error"] == "ai_off"
    kept = _ledger()
    html = world.lab["client"].get(f"/v2/history/ai-call/{got['call_id']}").get_data(
        as_text=True)
    assert world.sent == [], "a refused call sent a request"
    assert _ledger() == kept, "opening the refused call recorded something"
    assert "Nothing was sent: the call was refused (ai off) before its request was built" in html


def test_the_window_adds_only_what_the_record_lacks(world):  # noqa: F811
    """The row's record already says the model, prompt, schema, tokens, cost and verdict; the
    window adds the request's bound, its thinking and why the answer ended (the shot of
    2026-10-26 drew each twice)."""
    call_id = _call(world)
    meta = dict(HS.ai_call(call_id)["meta"])
    assert set(meta) == {"Most tokens out", "Thinking", "Stopped"}
    assert meta["Most tokens out"] == world.sent[-1]["body"]["max_tokens"]
    assert meta["Stopped"] == "the model finished its answer"


def test_an_answer_cut_at_max_tokens_says_so_and_is_drawn_failed(world, monkeypatch):  # noqa: F811
    """C1754's case: an answer stopped at the bound is incomplete, said in the window and drawn
    in danger on the row, whatever its kind's colour. Premise corrected (7b0bb884, the operator
    2026-11-17: Mercury sets no AI size limit of its own): a thinking call cut at max_tokens is
    asked once more, both calls recorded; here the second is cut too, so each says so."""
    import re
    world.answer = _answer(world.pack)
    send = world.send

    def cut(body, key):
        reply = send(body, key)
        reply.body["stop_reason"] = "max_tokens"
        return reply
    world.send = cut
    got = _explain(world)
    assert got["error"] == "couldnt_analyse" or got.get("ok") is False, got
    rows = calls.read()["rows"]
    assert [r["verdict"] for r in rows] == ["max_tokens", "max_tokens"], rows
    for row in rows:
        assert dict(HS.ai_call(row["id"])["meta"])["Stopped"].startswith("cut off at the most")
    html = world.lab["client"].get("/v2/history?kind=ai_calls&since=").get_data(as_text=True)
    assert len(world.sent) == 2, "the call and its one retry sent, and drawing History none"
    assert re.search(r'badge-danger[^>]*>[^<]*AI call', html), "a cut-off answer is danger"


def test_an_answer_refused_by_validation_is_drawn_failed(world):  # noqa: F811
    import re
    a = _answer(world.pack)
    a["hypotheses"][0]["evidence_refs"] = ["logs:999"]
    world.answer = a
    assert _explain(world)["error"] == "couldnt_analyse"
    (e,) = HS.ai_calls({"device": "", "limit": 50})["events"]
    assert e["outcome"] == "refused_by_validation"
    html = world.lab["client"].get("/v2/history?kind=ai_calls&since=").get_data(as_text=True)
    assert re.search(r'badge-danger[^>]*>[^<]*AI call', html)
    assert len(world.sent) == 1, "drawing History sent a request"


def test_an_answer_shown_is_drawn_in_its_kind_s_colour(world):  # noqa: F811
    import re
    _call(world)
    kept = _ledger()
    html = world.lab["client"].get("/v2/history?kind=ai_calls&since=").get_data(as_text=True)
    assert len(world.sent) == 1 and _ledger() == kept, "drawing History asked or recorded"
    assert re.search(r'badge-muted[^>]*>[^<]*AI call', html), "the control: a shown answer"
    assert "ai_call<" not in html, "the kind in words, not its code name"


def test_a_malformed_or_unknown_id_says_so(world):  # noqa: F811
    c = world.lab["client"]
    assert "is not an AI call&#39;s id" in c.get("/v2/history/ai-call/nope").get_data(
        as_text=True)
    import os
    assert world.sent == [] and not os.path.exists(calls._path()), \
        "an id that is no call's asked the provider or started a ledger"
    assert "no AI call ai-0000000000000000 is recorded" in c.get(
        "/v2/history/ai-call/ai-0000000000000000").get_data(as_text=True)


class TestEvaluationCallsAreTheirOwnFilter:
    """C1784 (the operator's design, 2026-10-26): an evaluation run's AI calls are never drawn
    as a person's and are hidden from the default Timeline, with their own filter, "AI
    evaluation calls". A call is an evaluation run's by its trigger's kind, or, recorded before
    triggers were kept, by its actor `evaluation:<run>`; drawn as the AI call it is."""

    @staticmethod
    def _plant():
        import time
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        base = {"feature": "explain", "model": "", "prompt": "explain.v1", "verdict": "ok",
                "cost_usd": 0.0, "subject": {"kind": "alert", "id": "a1", "devices": []},
                "at": now}
        calls.record(dict(base, id="person-1", actor="alex@example.invalid",
                          trigger={"kind": "person", "by": "alex@example.invalid"}))
        calls.record(dict(base, id="eval-1", actor="evaluation:run-7",
                          trigger={"kind": "evaluation", "run": "run-7", "case": "12"}))
        calls.record(dict(base, id="eval-0", actor="evaluation:run-6"))   # before triggers

    @pytest.fixture(autouse=True)
    def _ai_calls_alone(self, monkeypatch):
        # The Timeline's reader over the AI calls' source alone: this world plants no
        # repository, and the reader's filtering, counting and people are what is held here.
        monkeypatch.setattr(HS, "SOURCES", {"ai_calls": HS.ai_calls})

    @staticmethod
    def _ids(**kw):
        import types
        ref = types.SimpleNamespace(name="Lab", repo_dir=None)
        got = HS.timeline(ref, members=[], **kw)
        assert got["errors"] == [], got["errors"]
        return [e["call"] for e in got["events"] if e["kind"] == "ai_call"], got

    def test_the_since_filter_keeps_only_the_window_s_calls(self, world):  # noqa: F811
        """C4631: a call older than the window is no row of it, and is one of a wider window."""
        import time
        base = {"feature": "explain", "model": "", "prompt": "explain.v1", "verdict": "ok",
                "cost_usd": 0.0, "subject": {"kind": "alert", "id": "a1", "devices": []},
                "actor": "alex@example.invalid",
                "trigger": {"kind": "person", "by": "alex@example.invalid"}}
        old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 20 * 86400))
        calls.record(dict(base, id="old-1", at=old))
        self._plant()
        assert self._ids(since_days="14")[0] == ["person-1"]
        assert sorted(self._ids(since_days="30")[0]) == ["old-1", "person-1"]

    def test_a_page_s_place_is_read_before_the_newest_cut(self, world):  # noqa: F811
        """C4631: Load more's page holds the newest calls at or before its place, each source's
        newest *limit* read from there, so newer calls never crowd the older page out."""
        import time
        base = {"feature": "explain", "model": "", "prompt": "explain.v1", "verdict": "ok",
                "cost_usd": 0.0, "subject": {"kind": "alert", "id": "a1", "devices": []},
                "actor": "alex@example.invalid",
                "trigger": {"kind": "person", "by": "alex@example.invalid"}}
        now = time.time()
        for i, hours in enumerate((3, 2, 1)):
            calls.record(dict(base, id=f"c-{i}", at=time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - hours * 3600))))
        assert self._ids(since_days="14", limit=1)[0] == ["c-2"]
        assert self._ids(since_days="14", limit=1,
                         before=(now - 2.5 * 3600, ""))[0] == ["c-0"]
        # The source itself, asked once for its newest at or before the place: the timeline
        # reads a short source again with more, so only the source's own answer shows it.
        import types
        ctx = {"ref": types.SimpleNamespace(name="Lab", repo_dir=None), "device": "",
               "limit": 1, "since": now - 14 * 86400, "until": now - 2.5 * 3600, "call": "",
               "members": None, "inventory": set(), "commit": ""}
        assert [e["call"] for e in HS.ai_calls(ctx)["events"]] == ["c-0"]
        assert [e["call"] for e in HS.ai_calls(dict(ctx, until=None))["events"]] == ["c-2"]

    def test_the_default_timeline_leaves_an_evaluation_run_s_calls_out(self, world):  # noqa: F811
        self._plant()
        ids, got = self._ids()
        assert ids == ["person-1"], ids
        # Counted under their own kind for the filter's choices, never as a person's call.
        assert got["counts"].get(HS.EVALUATION_KIND) == 2 and got["counts"]["ai_call"] == 1
        assert not [p for p in got["people"] if "evaluation" in p], got["people"]

    def test_the_evaluations_filter_shows_them_and_only_them(self, world):  # noqa: F811
        self._plant()
        ids, got = self._ids(kinds=["ai_evaluations"])
        assert sorted(ids) == ["eval-0", "eval-1"], ids
        runs = {e["call"]: dict(e["record"]).get("Evaluation run") for e in got["events"]}
        assert runs == {"eval-1": "run-7", "eval-0": "run-6"}
        cases = {e["call"]: dict(e["record"]).get("Evaluation case") for e in got["events"]}
        assert cases == {"eval-1": "12", "eval-0": None}, "a call from before has no case"
        assert [p for p in got["people"] if "evaluation" in p] == ["evaluation:run-6",
                                                                   "evaluation:run-7"]
        ids, _ = self._ids(kinds=["ai_calls"])
        assert ids == ["person-1"], ids

    def test_a_call_s_own_link_finds_an_evaluation_call(self, world):  # noqa: F811
        self._plant()
        ids, _ = self._ids(call="eval-1")
        assert ids == ["eval-1"], ids
        assert HS.kind_filter(["ai_evaluations"]) == (["ai_evaluations"], "")


class TestTheWindowReadsBackOnlyToItsStart:
    """History's AI calls read the record from the newest back only to the window's start, less
    the record's order slack (`HS._newest_within`): every build read all 40,155 calls ever made
    to keep a fortnight's (the NMAS host, 2026-12-22)."""

    SLACK = calls.ORDER_SLACK_S

    @staticmethod
    def _at(t):
        import time as _t
        return _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime(t))

    def _rows(self, n=400, step=97.0, t0=1_790_000_000.0):
        """Newest first, each row's time up to half the slack out of order with its neighbour,
        as rows stamped before a writer waits for the lock are."""
        rows = [{"id": f"c{i}", "at": self._at(t0 - i * step + (self.SLACK / 2 if i % 3 == 1
                                                                    else 0))}
                for i in range(n)]
        return rows

    def test_it_keeps_what_the_whole_read_keeps(self):
        rows = self._rows()
        t0 = HS.epoch(rows[0]["at"])
        for since in (None, t0 - 5_000, t0 - 20_000, t0 - 39_000, t0 - 90_000, t0 + 10,
                      HS.epoch(rows[50]["at"]), HS.epoch(rows[51]["at"])):
            for until in (None, t0 - 2_000, t0 - 30_000):
                ctx = {"since": since, "until": until}
                assert HS._newest_within(ctx, rows, self.SLACK) == [
                    r for r in rows if HS._recent(ctx, r.get("at"))], (since, until)

    def test_nothing_older_than_the_slack_before_the_start_is_read(self):
        class Unread(dict):
            def get(self, *a):
                raise AssertionError(f"{self['id']} was read")

        rows = self._rows(n=60)
        since = HS.epoch(rows[20]["at"])
        floor = since - self.SLACK
        cut = next(i for i, r in enumerate(rows) if HS.epoch(r["at"]) < floor - self.SLACK)
        rows = rows[:cut + 1] + [Unread(r) for r in rows[cut + 1:]]
        got = HS._newest_within({"since": since, "until": None}, rows, self.SLACK)
        assert got and all(HS.epoch(r["at"]) >= since for r in got)
        assert len(rows) - cut - 1 >= 20, "the planted rows past the floor are most of them"

    def test_a_row_whose_time_does_not_read_never_stops_the_read(self):
        rows = self._rows(n=40)
        since = HS.epoch(rows[-1]["at"])
        broken = [dict(r) for r in rows]
        broken[5]["at"], broken[9]["at"] = "not a time", None
        got = HS._newest_within({"since": since, "until": None}, broken, self.SLACK)
        assert got[-1]["id"] == rows[-1]["id"]
        assert [r["id"] for r in got] == [r["id"] for r in rows if r["id"] not in ("c5", "c9")]


def test_c1780_a_needs_round_s_two_calls_name_each_other_and_the_round_s_cost(monkeypatch):
    """C1780: a needs round's follow-up (`needs.run` writes its subject's ``parent``) was drawn
    as an unrelated call; each of the two now names the other, and the round's cost is the two
    calls' together. A parent no longer in the record is said."""
    first = {"id": "ai-00000000000000a1", "at": "2026-12-24T10:00:00Z", "feature": "nl_metrics",
             "subject": {"kind": "question", "devices": []}, "verdict": "ok",
             "cost_usd": 0.0125, "model": "claude-sonnet-5-5"}
    follow = {"id": "ai-00000000000000a2", "at": "2026-12-24T10:00:05Z",
              "feature": "nl_metrics", "verdict": "ok", "cost_usd": 0.0025,
              "subject": {"kind": "question", "devices": [], "parent": first["id"]},
              "model": "claude-sonnet-5-5"}
    alone = dict(follow, id="ai-00000000000000a3", at="2026-12-24T10:01:00Z",
                 subject={"kind": "question", "devices": [], "parent": "ai-00000000000000ff"})
    monkeypatch.setattr(calls, "kept_all", lambda copies=True: {
        "state": "read", "rows": [first, follow, alone]})
    events = {e["call"]: dict(e["record"]) for e in
              HS.ai_calls({"device": "", "limit": 50})["events"]}
    assert events[first["id"]]["Its follow-up"] == follow["id"], events[first["id"]]
    assert events[follow["id"]]["Follow-up of"] == first["id"]
    assert events[first["id"]]["The round's cost"] == events[follow["id"]]["The round's cost"]
    assert events[first["id"]]["The round's cost"].endswith(", 2 calls")
    assert "0.015" in events[first["id"]]["The round's cost"], events[first["id"]]
    assert events[alone["id"]]["Follow-up of"] == \
        "ai-00000000000000ff (no longer in the record)"
    assert "The round's cost" not in events[alone["id"]]
