"""The can't-fix notice and its AI analysis (board H, part H8; docs/HEAL_TO_INTENT.md sections
10 and 12; `modules/heal_notice.py`). No provider and no relay: the gateway's provider is a
fake, and so are the relay's classes (tests/test_notify.py's `env`).

- **Never delaying the notification:** the message waits for the analysis up to its bound
  (60 s in the product); back in time, it carries it after Mercury's facts and before the link;
  not back, it says "AI analysis: pending", and the analysis goes as a follow-up, the event
  ``analysis``, an email threaded under the first (``In-Reply-To``). A failure or refusal is
  said in place (off for this network), never a silent absence.
- **No configuration line in a message:** a unit's line, a program line in a step's words, and
  the same line quoted by the analysis are each withheld.
- **Which incidents:** each can't-fix told about once (taken under the store's lock), a past
  one never (after a deploy, nothing old is analysed or sent); with no team told, nothing is
  sent and the analysis is still kept for Needs attention.
"""
import threading

from tests.test_heal_analysis import ANSWER, HA, T0, cant_fix, turn_on
from tests.test_heal_analysis import ai, lab, networks  # the fixtures, named by the tests
from tests.test_notify import _mail, _relay, _team_with_email
from tests.test_notify import env  # the fixture, named by the thread's test


class _Notice:
    def __getattr__(self, attr):
        import importlib

        return getattr(importlib.import_module("modules.heal_notice"), attr)


N = _Notice()


def told(record):
    """A delivery that keeps each event it was handed."""
    def deliver(network, event):
        record.append(event)
        return {"ok": True, "sent": 1, "failed": 0, "error": ""}
    return deliver


class TestTheWait:
    def test_back_in_time_the_one_message_carries_it_after_the_facts(self, ai):
        from modules.notify import message

        turn_on()
        inc = cant_fix()
        events = []
        got = N.notice("Default", inc, send=ai.send, deliver=told(events), wait_s=30,
                       now=T0 + 1)
        (ev,) = events
        assert got["follow_up"] is None and ev["event"] == "cant_fix"
        assert ev["analysis"]["state"] == "answered"
        text = message.text(message.check_event(ev))
        facts, analysis, link = (text.index("What Mercury tried:"),
                                 text.index("AI analysis: Advisory (beta)"),
                                 text.index("Open in Mercury:"))
        # Premise corrected (the GUI review of 2026-11-13, item 9, EM1, the operator's approved
        # email rules: the can't-fix's email leads with its outcome and its link): the link,
        # then Mercury's facts, then the analysis (section 12's order of the two kept).
        assert link < facts < analysis, "the link first, then Mercury's facts, then the analysis"
        assert "Next step: show ip interface GigabitEthernet2" in text
        # C3507: it says where in Mercury the read runs, as the incident page does.
        assert ("Next step: show ip interface GigabitEthernet2, a read to run in Mercury's "
                "Show commands") in text

    def test_not_back_it_says_pending_then_follows_up(self, ai):
        turn_on()
        inc = cant_fix()
        release = threading.Event()
        real = ai.send

        def slow(body, key):
            assert release.wait(10), "the test released it"
            return real(body, key)
        events = []

        def deliver(network, event):
            events.append(event)
            if event["event"] == "cant_fix":
                release.set()              # the first message is out: the answer may come
            return {"ok": True, "sent": 1, "failed": 0, "error": ""}
        got = N.notice("Default", inc, send=slow, deliver=deliver, wait_s=0.2, follow_s=10,
                       now=T0 + 1)
        first, follow = events
        assert first["analysis"]["words"] == "AI analysis: pending"
        assert first["analysis"]["hypotheses"] == []
        assert follow["event"] == "analysis" and follow["incident"] == inc
        assert follow["analysis"]["state"] == "answered"
        assert got["first"]["state"] == "pending" and got["follow_up"]["state"] == "answered"

    def test_a_follow_up_that_never_comes_says_the_bound(self, ai):
        turn_on()
        inc = cant_fix()
        stuck = threading.Event()

        def never(body, key):
            stuck.wait(5)
            raise AssertionError("released at the test's end")
        events = []
        N.notice("Default", inc, send=never, deliver=told(events), wait_s=0.1, follow_s=0.2,
                 now=T0 + 1)
        stuck.set()
        first, follow = events
        assert first["analysis"]["words"] == "AI analysis: pending"
        assert follow["analysis"]["words"] == "AI analysis: the provider did not answer " \
                                              "within 0 s"

    def test_off_for_the_network_is_said_in_place_with_no_follow_up(self, ai):
        inc = cant_fix()
        events = []
        got = N.notice("Default", inc, send=ai.send, deliver=told(events), wait_s=30,
                       now=T0 + 1)
        (ev,) = events
        assert ev["analysis"]["words"] == "AI analysis: not run, off for this network"
        assert got["follow_up"] is None and ai.sent == []


class TestTheThread:
    def test_the_follow_up_is_an_email_threaded_under_the_first(self, ai, env, monkeypatch):
        from modules import config, heal_notify

        monkeypatch.setattr(config, "DATA_DIR", str(ai.dir))
        _relay(env)
        team, _dest = _team_with_email()
        monkeypatch.setattr(heal_notify, "teams_for", lambda network, event: [team])
        turn_on()
        inc = cant_fix()
        release = threading.Event()
        real = ai.send

        def slow(body, key):
            release.wait(10)
            return real(body, key)
        from modules.notify import delivery
        sent = delivery.send_to

        def send_to(*a, **kw):
            out = sent(*a, **kw)
            release.set()
            return out
        monkeypatch.setattr(delivery, "send_to", send_to)
        N.notice("Default", inc, send=slow, wait_s=0.2, follow_s=10, now=T0 + 1)
        mails = [_mail(raw) for s in env.smtp for raw in s.sent]
        first, follow = mails[-2], mails[-1]
        assert "AI analysis: pending" in first.get_content()
        assert follow["In-Reply-To"] == first["Message-ID"]
        assert "AI analysis of what could not be fixed" in follow["Subject"]
        assert "AI analysis: Advisory (beta)" in follow.get_content()


class TestNoConfigurationLine:
    def test_a_unit_s_line_and_its_quote_by_the_analysis_are_withheld(self, ai):
        from modules import evidence_pack as EP
        from modules.notify import message

        turn_on()
        ai.answer = dict(ANSWER, rationale="It added ip access-group EDGE-IN in on Gi2.")
        inc = cant_fix()
        events = []
        N.notice("Default", inc, send=ai.send, deliver=told(events), wait_s=30, now=T0 + 1)
        (ev,) = events
        text = message.text(message.check_event(ev))
        assert "EDGE-IN" not in text and EP.WITHHELD in text
        assert "EDGE-IN" not in str(message.payload(message.check_event(ev)))

    def test_a_program_line_a_step_held_is_withheld_from_the_message(self, ai, monkeypatch):
        from modules.heal import steplog
        from modules.notify import message

        inc = cant_fix()
        real = steplog.incident

        def planted(network, incident_id):
            e = real(network, incident_id)
            e["program"] = ["no ip route 192.0.2.128 255.255.255.128 192.0.2.10"]
            e["steps"].append({"step": "authorise", "result": "refused", "row": "act",
                               "words": "dangerous: NO IP ROUTE 192.0.2.128 255.255.255.128 "
                                        "192.0.2.10"})
            return e
        monkeypatch.setattr(steplog, "incident", planted)
        events = []
        N.notice("Default", inc, send=ai.send, deliver=told(events), wait_s=30, now=T0 + 1)
        (ev,) = events
        text = message.text(message.check_event(ev))
        # C2817: each step by what it does (its key is the webhook's), the line withheld.
        # Premise corrected (the operator, 2026-11-12, objective 2: "the steps taken in plain
        # words"): by the stepper's own label for the act's step, and its result in words.
        assert "192.0.2.128" not in text and \
            "Authorise removals: dangerous: (a configuration line, withheld): failed" in text

    def test_an_analysis_block_carries_only_its_fields(self):
        import pytest
        from modules.notify import message

        ev = {"incident": "hi-000000000001", "event": "cant_fix", "network": "Default"}
        with pytest.raises(ValueError, match="an analysis block carries only"):
            message.check_event(dict(ev, analysis={"words": "w", "lines": ["ip route x"]}))
        with pytest.raises(ValueError, match="a hypothesis carries only"):
            message.check_event(dict(ev, analysis={"hypotheses": [{"claim": "c",
                                                                   "config": "x"}]}))
        got = message.check_event(dict(ev, analysis={"words": "w\r\nBcc: x@example.com"}))
        assert "\n" not in got["analysis"]["words"], "one line"


class TestWhichIncidents:
    def test_each_can_t_fix_is_told_once_and_a_past_one_never(self, ai):
        inc = cant_fix(now=T0)
        assert N.due("Default", now=T0 + N.NEW_WITHIN_S + 60) == [], \
            "not yet taken, and past: never told"
        assert [e["incident"] for e in N.due("Default", now=T0 + 30)] == [inc]
        started = []
        got = N.run("Default", now=T0 + 30, starter=lambda n, i, job, **kw: started.append(i))
        assert got["started"] == [inc] == started
        assert N.run("Default", now=T0 + 60, starter=lambda *a, **k: started.append(a))[
            "started"] == [], "taken once"
        assert N.due("Default", now=T0 + N.NEW_WITHIN_S + 1) == [], "the past is never told"

    def test_the_heal_loop_never_parses_the_step_log_whole(self, ai, monkeypatch):
        """C4627: the notify and reap steps parsed the network's whole step log at every pass
        of the heal loop (about 40 of 510 active samples at rest, on the host). Each reads its
        kept rows, audited to read and copy only, so a pass parses what was appended."""
        from modules import records_migrate as RM
        from modules.heal import act, steplog
        inc = cant_fix(now=T0)
        real, whole = RM.store_rows, []

        def counted(store, *a, **k):
            if store == steplog.STORE:
                whole.append(store)
            return real(store, *a, **k)
        monkeypatch.setattr(RM, "store_rows", counted)
        assert [e["incident"] for e in N.due("Default", now=T0 + 30)] == [inc]
        assert N.missed("Default", inc, now=T0 + 30) is False
        N.actions_due("Default", now=T0 + 30)
        entry = steplog.incidents("Default", kept=True)["entries"][-1]
        assert entry["incident"] == inc
        N.steps_said("Default", entry["device"], entry, [])
        act.reap_tails("Default", now=T0 + 30)
        act.tail_holds("Default", entry["device"], T0, now=T0 + 30)
        assert whole == []

    def test_the_heal_loop_never_parses_the_decisions_whole(self, ai, monkeypatch):
        """C4636: the notices' proposals and holds and the fight notices parsed the network's
        whole heal decisions at every pass of the heal loop (about 22 of 339 active samples
        at rest, on the host). Each reads the kept decisions, audited to read only."""
        import json as _json
        from types import SimpleNamespace

        from modules.heal import decisions as HD
        from modules.heal import findings
        cant_fix(now=T0)
        HD.record("Default", {"outcome": "propose", "device": "edge-b", "incident": "hi-p",
                              "kind": "k", "action": {"kind": "k", "port": "Gi0/1"}},
                  now=T0 + 10)
        assert HD.decisions("Default", kept=True), "the kept rows read once, before"
        parsed = []
        monkeypatch.setattr(HD, "json", SimpleNamespace(
            loads=lambda text: parsed.append(text) or _json.loads(text), dumps=_json.dumps))
        due = N.actions_due("Default", now=T0 + 30)
        findings.notify_fights("Default", now=T0 + 30, deliver=lambda event, teams: {})
        assert parsed == [], "the decisions were parsed whole"
        (p,) = [d for d in due if d["event"] == "proposal"]
        p["act"]["action"]["planted"] = True
        assert "planted" not in HD.decisions("Default", kept=True)[-1]["action"]

    def test_a_can_t_fix_the_notifier_passed_by_is_missed_and_one_taken_never(self, ai):
        """C2490: one never taken and past the window will never be told, and says so; within
        the window it is still due, and once taken it was told (or tried), never missed."""
        inc = cant_fix(now=T0)
        assert N.missed("Default", inc, now=T0 + 30) is False, "still due"
        assert N.missed("Default", inc, now=T0 + N.NEW_WITHIN_S) is False, "the window's edge"
        assert N.missed("Default", inc, now=T0 + N.NEW_WITHIN_S + 1) is True
        assert N.missed("Default", "hi-000000000abc", now=T0 + 3600) is False, "no such can't-fix"
        assert N.run("Default", now=T0 + 30, starter=lambda *a, **k: None)["started"] == [inc]
        assert N.missed("Default", inc, now=T0 + N.NEW_WITHIN_S + 1) is False, "taken: told"

    def test_a_store_that_cannot_be_read_says_nothing_missed(self, ai):
        inc = cant_fix(now=T0)
        import os
        os.makedirs(os.path.dirname(HA.path("Default")), exist_ok=True)
        with open(HA.path("Default"), "w") as fh:
            fh.write("{not json\n")
        assert HA.read("Default")["state"] == "unreadable"
        assert N.missed("Default", inc, now=T0 + 3600) is False, \
            "its analysis says the store is unreadable; nothing is guessed"

    def test_the_analysis_says_a_missed_can_t_fix_was_never_told_where_it_said_pending(self, ai):
        from app import app

        inc = cant_fix(now=T0)
        before = HA.read("Default")["rows"]
        page = app.test_client().get(f"/v2/attention/heal-analysis/Default/{inc}")
        text = page.get_data(as_text=True).replace("&#39;", "'")
        assert page.status_code == 200 and "AI analysis: pending" not in text
        assert N.MISSED_WORDS + "." in text and 'class="small warn-text"' in text
        assert HA.read("Default")["rows"] == before, "drawing it writes nothing"
        assert HA.claim("Default", inc, job="heal-notice-test", now=T0 + 30)
        text = app.test_client().get(f"/v2/attention/heal-analysis/Default/{inc}").get_data(
            as_text=True)
        assert "AI analysis: pending" in text and "Not told" not in text, "taken: pending"

    def test_with_no_team_nothing_is_sent_and_the_analysis_is_kept(self, ai):
        turn_on()
        inc = cant_fix()
        got = N.notice("Default", inc, send=ai.send, wait_s=30, now=T0 + 1)
        assert got["first"].get("nobody") is True and got["first"]["sent"] == 0
        assert HA.latest("Default", inc)["state"] == "answered"
        rows = [r for r in HA.read("Default")["rows"] if r["row"] == "notice"]
        assert rows and rows[-1]["analysis_state"] == "answered"

    def test_the_runner_s_notify_step_runs_on_every_network(self, monkeypatch):
        from modules import heal_notice
        from modules.heal import detect

        seen = []
        monkeypatch.setattr("modules.integration_groups.network_names",
                            lambda: ["Default", "Branch"])
        monkeypatch.setattr(heal_notice, "run", lambda name: seen.append(name))
        detect._notify_step()
        assert seen == ["Default", "Branch"]

    def test_the_wait_is_the_operator_s_sixty_seconds(self):
        assert N.WAIT_S == 60.0
        from modules.ai import gateway
        assert N.follow_up_wait_s() == gateway.reservation_ttl_s()


#: Patched on the module itself: `HA` is a proxy importing it lazily, so a patch on the proxy
#: never reaches `claim` (C2844).
_PROCESS_ID = "modules.ai.heal_analysis.process_id"


#: A claimer that runs no longer: this test's own pid started at another time (C2844).
def _gone_proc():
    import os
    return f"{os.getpid()}:1"


class TestARestartWhileANoticeWaits:
    """C2844: a can't-fix is taken for its notice (`heal_analysis.claim`) before its thread
    waits (the diagnosis, the flap window, the analysis); the app restarting in that wait left
    it taken and never told. Each claim now names its process; the next pass takes one whose
    process runs no longer and whose incident is still open, with no message sent, once, and
    tells it without asking its analysis again."""

    def test_a_claim_names_its_process_and_only_a_stopped_one_is_gone(self, ai):
        import os
        inc = cant_fix(now=T0)
        assert HA.claim("Default", inc, job="heal-notice-test", now=T0 + 30)
        (row,) = [r for r in HA.read("Default")["rows"] if r["row"] == "asked"]
        assert row["proc"] == HA.process_id() and row["proc"].startswith(f"{os.getpid()}:")
        assert HA.claimer_alive(row["proc"]) is True, "this process runs"
        assert HA.claimer_alive(_gone_proc()) is False, "its pid, started at another time"
        assert HA.claimer_alive("4194304999:7") is False, "a pid that runs no longer"
        assert HA.claimer_alive("") is True, "a claim from before C2844 is never taken again"
        assert HA.claimer_alive("not-a-pid") is True

    def test_a_notice_whose_taker_stopped_is_taken_again_once_and_told(self, ai, monkeypatch):
        inc = cant_fix(now=T0)
        assert N.interrupted("Default", now=T0 + 30) == [], "never taken: `due`'s, not this"
        with monkeypatch.context() as m:
            m.setattr(_PROCESS_ID, _gone_proc)                   # the taker, before a restart
            assert HA.claim("Default", inc, job=f"{N.JOB_PREFIX}-{inc}", now=T0 + 30)
        assert [e["incident"] for e in N.interrupted("Default", now=T0 + 90)] == [inc]
        started = []
        got = N.run("Default", now=T0 + 90,
                    starter=lambda n, i, job, **kw: started.append((i, job, kw)))
        assert got["started"] == [] and got["retaken"] == [inc]
        assert started == [(inc, f"{N.JOB_PREFIX}-{inc}", {"retaken": True})]
        asked = [r for r in HA.read("Default")["rows"] if r["row"] == "asked"]
        assert [r.get("retake", False) for r in asked] == [False, True]
        assert asked[-1]["proc"] == HA.process_id() and asked[-1]["was"] == _gone_proc()
        assert N.interrupted("Default", now=T0 + 120) == [], "its new taker runs"
        assert N.run("Default", now=T0 + 120, starter=lambda *a, **k: started.append(a))[
            "retaken"] == [] and len(started) == 1, "taken again once"
        assert not HA.retake("Default", inc, job="j", now=T0 + 130), "under the lock too"

    def test_one_told_one_closed_or_one_past_the_hour_is_not_taken_again(self, ai, monkeypatch):
        from modules.heal import incidents
        inc = cant_fix(now=T0)
        with monkeypatch.context() as m:
            m.setattr(_PROCESS_ID, _gone_proc)
            assert HA.claim("Default", inc, job="heal-notice-test", now=T0 + 30)
        assert N.interrupted("Default", now=T0 + 30 + N.RETAKE_WITHIN_S + 1) == [], \
            "past the hour: left untold"
        assert [e["incident"] for e in N.interrupted("Default", now=T0 + 60)] == [inc]
        real = incidents.read

        def closed(network, **kw):
            doc = real(network)
            for i in doc.get("incidents") or []:
                i["state"] = "closed"
            return doc
        with monkeypatch.context() as m:
            m.setattr(incidents, "read", closed)
            assert N.interrupted("Default", now=T0 + 60) == [], \
                "its incident closed: nothing to tell"
        HA.record_notice("Default", inc, event=N.EVENT, analysis_state="pending",
                         delivery={"ok": True, "sent": 1})
        assert N.interrupted("Default", now=T0 + 60) == [], "a message of it was sent"
        assert not HA.retake("Default", inc, job="j", now=T0 + 60)

    def test_a_retaken_notice_asks_no_analysis_and_says_why(self, ai):
        turn_on()
        inc = cant_fix()
        events = []
        got = N.notice("Default", inc, send=ai.send, deliver=told(events), wait_s=30,
                       now=T0 + 1, retaken=True)
        (ev,) = events
        assert ai.sent == [], "the analysis is not asked again"
        assert ev["analysis"]["state"] == "couldnt_analyse"
        assert ev["analysis"]["words"] == HA.words_of("couldnt_analyse", N.RETAKEN_WORDS)
        assert got["follow_up"] is None
        assert HA.latest("Default", inc)["words"] == ev["analysis"]["words"], \
            "kept, so its row says what the message said"

    def test_a_retaken_notice_carries_the_analysis_kept_before_the_restart(self, ai):
        turn_on()
        inc = cant_fix()
        assert HA.analyse("Default", inc, job="heal-notice-test", send=ai.send,
                          now=T0 + 1)["state"] == "answered"
        asked = len(ai.sent)
        events = []
        N.notice("Default", inc, send=ai.send, deliver=told(events), wait_s=30, now=T0 + 2,
                 retaken=True)
        (ev,) = events
        assert len(ai.sent) == asked, "nothing asked again"
        assert ev["analysis"]["state"] == "answered"


class TestNoCantFixOffersCapture:
    """C2876 with C2824's rule: a can't-fix is a change something went wrong beside, so what
    it says to do never offers Capture (recording the change as the approved state); the
    default names C2824's two answers. Every to-do, the default and each outcome's, by the
    property, never a list of the kinds."""

    def test_no_to_do_names_capture(self):
        todos = dict(N.TODO, default=N.TODO_DEFAULT, **{f"outcome:{k}": v
                                                         for k, v in N.TODO_OUTCOME.items()})
        assert len(todos) >= 8, "the population: every kind's to-do, the default, the outcomes"
        assert [k for k, v in todos.items() if "capture" in v.lower()] == []

    def test_the_default_names_both_answers(self):
        assert "put it back to intent" in N.TODO_DEFAULT
        assert "adding it to intent" in N.TODO_DEFAULT


def test_c3795_the_held_outcomes_are_one_table():
    """C3795: a held, halted or off decision is drawn held on every surface from one table,
    the stepper's, so an outcome added there is held on the notice and the incident page too."""
    from modules import heal_notice, incident_page
    from modules.heal import run_card
    assert heal_notice.HOLD_RESULTS is run_card.DECISION_HELD
    assert incident_page.HOLD_OUTCOMES is run_card.DECISION_HELD
    assert set(run_card.DECISION_HELD) >= {"held", "halted", "off"}
