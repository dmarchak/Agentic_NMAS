"""The actions' records, rows and notices (board H's amendment, part H23; docs/HEAL_TO_INTENT.md
19.4, "Records and History" and "Record"): the port bounce, the OSPF reset through it, the BGP
session clear and the dampening proposal. No network and no device: the step log and the
notifier's store are the test's (tests/test_sdn_connections.py's networks), and each decision
and act row is written as the act writes it. The end-to-end records of each act are in its own
file's `TestTheRecords` (tests/test_heal_bounce.py, test_heal_session_clear.py,
test_heal_dampening.py).

- **The marks** (`steplog.mark`): an action is named as an action (a dry-run bounce "would
  bounce", a clear's or a dampening's end never "bounced"); a heal's marks are unchanged; a
  row written before the action's fields folds as before.
- **The change record** (`change_record.build_action`): board CR's sections in order, the
  program masked, each family's rollback, deterministic, none without a program, a failure
  said.
- **Needs attention** (`attention._heal_clear_rows`): a held clear and every end but cleared
  is one row; cleared is none; a later clear of the neighbour replaces it; each row's action
  is its notice's What to do (`heal_notice.action_todo`), as the bounce's and the dampening's.
- **The notices** (`heal_notice.run_actions`): each action end told once, on its incident's
  thread, as the event its row needs (``cant_fix``, ``halted``; a success ``action`` only when
  automatic), What to do the row's own words, the program's lines withheld; the success under
  the team's "every automatic heal".
"""

import time

import pytest

from modules import heal_notice as _NOTICE  # noqa: F401 (the module under test, at import)
from tests.test_heal_policy import T0
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture)

NET = "Default"
GI4 = "GigabitEthernet4"
PEER = "198.51.100.3"
BOUNCE = ["configure terminal revert timer 2", f"interface {GI4}", "shutdown", "no shutdown",
          "end"]


def N():
    from modules import heal_notice
    return heal_notice


def bounce_decision(did="hd-1", outcome="heal", incident="hi-1", kind="port_bounce"):
    return {"id": did, "incident": incident, "device": "r3", "mode": "auto", "kind": kind,
            "tier": 1, "outcome": outcome, "words": f"bounce now: r3 {GI4}",
            "policy": {"fingerprint": "fp-1", "by": "op@example.invalid",
                       "reason": "the bounce under test"},
            "program": list(BOUNCE), "program_hash": "a" * 16, "triggers": ["r3 Gi4 down"],
            "bounce": {"timer": 2},
            "action": {"kind": kind, "device": "r3", "interface": GI4, "peer": "",
                       "far_device": "r4", "far_interface": GI4}}


def clear_decision(did="hd-2", outcome="heal", incident="hi-2"):
    return {"id": did, "incident": incident, "device": "r4", "mode": "auto",
            "kind": "session_clear", "tier": 1, "outcome": outcome,
            "words": f"clear now: a hard clear of r4's BGP neighbour {PEER}",
            "policy": {"fingerprint": "fp-1", "by": "op@example.invalid", "reason": "r"},
            "program": [f"clear ip bgp {PEER}"], "program_hash": "b" * 16,
            "action": {"kind": "session_clear", "device": "r4", "interface": "", "peer": PEER,
                       "variant": "hard"}}


def act_result(outcome, sent=True, words="", records=None):
    return {"outcome": outcome, "words": words or f"{outcome} for the test", "sent": sent,
            "steps": [{"step": "take", "result": "ok", "words": "taken"},
                      {"step": "verify", "result": "ok" if outcome in ("bounced", "cleared")
                       else "failed", "words": "read for the test"}],
            "records": dict(records or {})}


def write(decision, result=None, now=T0):
    """The decision row, and the act row when *result* is given, as the act writes them."""
    from modules.heal import steplog
    steplog.record_decision(NET, decision, now)
    if result is not None:
        steplog.record_act(NET, decision, result, by="self-healing (policy set by op)",
                           now=now + 5)


# ── The marks ──────────────────────────────────────────────────────────────────────────────

class TestTheMarks:
    @pytest.mark.parametrize("outcome,kind,mark", [
        ("would_heal", "port_bounce", "would bounce"),
        ("would_heal", "ospf_reset", "would bounce"),
        ("heal", "port_bounce", "bouncing"),
        ("would_heal", "session_clear", "would clear"),
        ("unverified", "port_bounce", "bounced, not verified"),
        ("unverified", "session_clear", "cleared, not verified"),
        ("unverified", "dampening_proposal", "dampened, not verified"),
        ("rolled_back", "dampening_proposal", "dampening rolled back"),
        ("propose", "dampening_proposal", "dampening proposed"),
        ("still_flapping", "port_bounce", "bounced, still flapping"),
        ("not_back", "session_clear", "cleared, session not back"),
        # A heal to intent keeps its marks.
        ("would_heal", "security_acl", "would heal"),
        ("rolled_back", "physical", "rolled back"),
        ("heal", "", "healing")])
    def test_an_action_is_named_as_an_action(self, outcome, kind, mark):
        from modules.heal import steplog
        assert steplog.mark(outcome, kind) == mark

    def test_every_family_mark_is_an_outcome_its_act_or_decision_ends_with(self):
        from modules.heal import bounce, dampening, session_clear, steplog
        ends = {"bounce": set(bounce.OUTCOMES), "clear": set(session_clear.OUTCOMES),
                "dampening": set(dampening.OUTCOMES)}
        decided = {"heal", "would_heal", "propose"}
        for fam, marks in steplog.ACTION_MARKS.items():
            assert set(marks) <= ends[fam] | decided, (fam, set(marks) - ends[fam] - decided)

    def test_rows_keep_the_action_and_a_row_from_before_folds_as_before(self, networks):
        from modules.heal import steplog
        write(bounce_decision(), act_result("bounced"))
        old = dict(bounce_decision(did="hd-9", incident="hi-9"))
        old.pop("action")
        write(old, act_result("bounced"))
        new, before = steplog.incidents(NET)["entries"]
        assert new["action"]["interface"] == GI4 and new["sent"] is True
        assert steplog.subject(new) == f"r3 {GI4}"
        assert "action" not in before and steplog.subject(before) == "r3"
        assert steplog.far_ends(before) == [], "no window, no decision's far end: none"


# ── The change record ──────────────────────────────────────────────────────────────────────

class TestTheRunsThatEnded:
    def test_only_runs_whose_act_ended_inside_the_window_are_read(self, networks):  # noqa: F811
        """C3080: In progress's Finished lists a heal from its record once its job is gone
        (`steplog.ended_since`): a run whose act ended inside the window, done or
        interrupted; never one still applying, a decision that ran nothing, or one that ended
        before the window."""
        from modules.heal import steplog

        now = time.time()
        write(bounce_decision("hd-1", incident="hi-1"), act_result("bounced"),
              now=now - 3 * 86400)
        write(bounce_decision("hd-2", incident="hi-2"), act_result("bounced"), now=now - 60)
        write(clear_decision("hd-3", incident="hi-3"), None, now=now - 60)
        steplog.record_started(NET, clear_decision("hd-4", incident="hi-4"), [], [], "",
                               by="self-healing", now=now - 30)
        stopped = clear_decision("hd-5", incident="hi-5")
        steplog.record_decision(NET, stopped, now - 40)
        steplog.record_interrupted(NET, stopped, "stopped by the halt", halted=True,
                                   by="self-healing", now=now - 20)
        got = steplog.ended_since(NET, now - 86400)
        assert got["state"] == "ok", got
        assert [(e["incident"], e["state"], e["outcome"]) for e in got["entries"]] == [
            ("hi-2", "done", "bounced"), ("hi-5", "interrupted", "interrupted")]

    def test_an_unnamed_network_is_unreadable_never_nothing(self):
        from modules.heal import steplog
        got = steplog.ended_since("", time.time() - 60)
        assert got["state"] == "unreadable" and got["error"]


class TestTheChangeRecord:
    def test_c3153_an_actions_header_says_people_are_named_as_recorded(self):
        """C3153: an action's change record says in its header that its people are named as
        recorded, as a heal's does."""
        from modules.heal import change_record as CR
        got = CR.build_action(NET, bounce_decision(), act_result("bounced"),
                              at="2026-11-08T06:00:00Z")
        assert CR.PEOPLE in got["markdown"].split("## Summary", 1)[0], got["markdown"][:400]

    def test_board_crs_sections_in_order_the_program_masked(self):
        from modules.heal import change_record as CR
        d = dict(bounce_decision(), program=BOUNCE + [" description key secret-v4lue"])
        got = CR.build_action(NET, d, act_result("bounced", records={"window": {
            "from": "a", "until": "b", "via": "heal-bounce", "interfaces": [GI4],
            "far_ends": [{"device": "r4", "interface": GI4}]}}), at="2026-11-08T06:00:00Z")
        assert got["state"] == "made" and got["risk"] == "medium"
        heads = [x[3:] for x in got["markdown"].splitlines() if x.startswith("## ")]
        assert heads == list(CR.SECTIONS)
        assert "no AI call" in got["markdown"] and "its far end: r4 GigabitEthernet4" in \
            got["markdown"]
        assert got == CR.build_action(NET, d, act_result("bounced", records={"window": {
            "from": "a", "until": "b", "via": "heal-bounce", "interfaces": [GI4],
            "far_ends": [{"device": "r4", "interface": GI4}]}}), at="2026-11-08T06:00:00Z"), \
            "deterministic"

    @pytest.mark.parametrize("outcome,rec,said", [
        ("repaired", {"repair": {"restored": True, "steps": [
            {"step": "no shutdown", "achieved": "the port administratively up"}]}},
         "Repaired: no shutdown: the port administratively up"),
        ("failed", {"repair": {"restored": False, "steps": []}}, "NOT RESTORED: "),
        ("reverted", {}, "No confirm was sent, and the device's revert timer reverted it.")])
    def test_a_bounces_rollback_says_what_it_did(self, outcome, rec, said):
        from modules.heal import change_record as CR
        text = CR.build_action(NET, bounce_decision(), act_result(outcome, records=rec))[
            "markdown"]
        assert "The device's own revert timer (2 minute(s)" in text and said in text

    def test_nothing_sent_says_so_and_no_program_is_no_record(self):
        from modules.heal import change_record as CR
        text = CR.build_action(NET, clear_decision(), act_result(
            "refused", sent=False, words="13c: the route. Nothing was sent"))["markdown"]
        assert "NOT sent: 13c: the route. Nothing was sent" in text
        assert "Nothing was verified" not in text, "its steps are still named"
        assert CR.build_action(NET, dict(clear_decision(), program=[]), act_result("cleared"))[
            "state"] == "none"

    def test_a_record_that_cannot_be_made_is_said_never_raised(self, monkeypatch):
        from modules.heal import change_record as CR

        def broken(*a, **k):
            raise RuntimeError("the test broke it")
        monkeypatch.setattr(CR, "action_markdown", broken)
        got = CR.build_action(NET, bounce_decision(), act_result("bounced"))
        assert got["state"] == "failed" and "the test broke it" in got["words"]


# ── Needs attention: the session clear's rows ──────────────────────────────────────────────

class TestTheClearsRows:
    def row(self, outcome="heal", applied=None, guard=None, epoch=T0, did="hd-1", peer=PEER):
        d = {"id": did, "device": "r4", "outcome": outcome, "epoch": epoch,
             "action": {"kind": "session_clear", "device": "r4", "interface": "", "peer": peer,
                        "variant": "hard"},
             "guard": guard or {}}
        if applied:
            d["applied"] = {"outcome": applied, "words": f"{applied} for the test"}
        return d

    def rows(self, decisions, now=T0 + 60):
        from modules import attention
        return attention._heal_clear_rows(NET, decisions, now)

    @pytest.mark.parametrize("applied,level", [("not_back", "danger"), ("reset", "danger"),
                                               ("unverified", "warning"),
                                               ("rejected", "warning"),
                                               ("refused", "warning")])
    def test_every_end_but_cleared_is_one_row(self, applied, level):
        from modules import attention, heal_notice
        (r,) = self.rows([self.row(applied=applied)])
        assert (r["kind"], r["level"]) == ("clear", level)
        assert r["action"]["href"] == "/v2/device/r4?tab=history"
        assert r["action"]["label"] == heal_notice.action_todo("session_clear", applied, "r4",
                                                               peer=PEER)
        assert r["action"]["label"] == (
            f"Read the clear's steps on r4's History, check the BGP session to {PEER} and the "
            "neighbour's own device, then acknowledge with what you found")
        assert PEER in r["what"] and r["clears_at"] == attention._iso(T0 + 7 * 86400)
        assert "halt" not in r["cause"], "nothing halts since 2026-11-17 (C4493)"

    def test_cleared_is_no_row_and_a_later_clear_replaces_one(self):
        assert self.rows([self.row(applied="cleared")]) == []
        assert self.rows([self.row(applied="not_back"),
                          self.row(applied="cleared", epoch=T0 + 30, did="hd-2")]) == []
        assert len(self.rows([self.row(applied="not_back"),
                              self.row(applied="not_back", did="hd-3",
                                       peer="2001:db8:51:1::2")])) == 2, "one per neighbour"

    def test_a_held_clear_is_a_row_and_a_proposal_or_dry_run_is_not(self):
        (r,) = self.rows([self.row("held", guard={"guard": 3, "name": "planned work",
                                                  "words": "a window on r4"})])
        assert "not tried again by itself" in r["cause"]
        assert self.rows([self.row("would_heal")]) == []
        assert self.rows([self.row("propose")]) == [], "its own proposal row"
        assert self.rows([self.row(applied="not_back")], now=T0 + 8 * 86400) == []

    def test_the_network_source_draws_it(self, networks, monkeypatch):
        from modules import attention
        monkeypatch.setattr(attention, "_page_network", lambda: NET)
        got = attention.heal_source(got=[self.row(applied="not_back")], now=T0 + 60)
        assert [r["kind"] for r in got["rows"]] == ["clear"], got
        assert "1 BGP session clear(s) held or not ended cleared" in got["checked"]

    def test_the_bounces_and_dampenings_rows_draw_their_notices_words(self):
        from modules import attention, heal_notice
        d = {"id": "hd-1", "device": "r3", "outcome": "heal", "epoch": T0,
             "action": {"kind": "port_bounce", "device": "r3", "interface": GI4,
                        "far_device": "r4", "far_interface": GI4},
             "applied": {"outcome": "failed", "words": "x"}}
        (r,) = attention._heal_bounce_rows(NET, [d], T0 + 60)
        assert r["action"]["label"] == (
            f"Read the bounce's steps on r3's History, check {GI4} and its far end (r4 {GI4}), "
            "then acknowledge with what you found")
        assert r["action"]["label"] == heal_notice.action_todo(
            "port_bounce", "failed", "r3", interface=GI4, far_device="r4", far_interface=GI4)


# ── The notices ────────────────────────────────────────────────────────────────────────────

def told(record):
    def deliver(network, event):
        record.append(event)
        return {"ok": True, "sent": 1, "failed": 0, "error": ""}
    return deliver


def inline(events):
    """A starter that tells the action end at once, into *events*."""
    return lambda network, one: N().action_notice(network, one, deliver=told(events))


class TestTheNotices:
    @pytest.mark.parametrize("decision,outcome,event", [
        (bounce_decision, "still_flapping", "cant_fix"),
        (bounce_decision, "failed", "cant_fix"),
        (bounce_decision, "bounced", "action"),
        (clear_decision, "not_back", "cant_fix"),
        (clear_decision, "reset", "cant_fix"),
        (clear_decision, "cleared", "action")])
    def test_each_end_is_told_once_as_the_event_its_row_needs(self, networks, decision,
                                                              outcome, event):
        from modules.notify import message
        d = decision()
        write(d, act_result(outcome))
        events = []
        got = N().run(NET, now=T0 + 30, action_starter=inline(events),
                      starter=lambda *a, **k: pytest.fail("no can't-fix here"))
        assert got["told"] == [d["id"]]
        (ev,) = events
        assert ev["event"] == event and ev["incident"] == d["incident"]
        a = d["action"]
        assert ev["todo"] == N().action_todo(
            d["kind"], outcome, d["device"], interface=a.get("interface") or "",
            peer=a.get("peer") or "", far_device=a.get("far_device") or "",
            far_interface=a.get("far_interface") or "")
        # Premise corrected (the operator, 2026-11-12, objective 2: the email "links to the
        # incident"): the incident's address, its card on the device's page, on History.
        assert ev["link"] == f"/v2/incident/{d['incident']}?list={NET}"
        message.check_event(ev)
        assert N().actions_due(NET, now=T0 + 60) == [], "a told end is no longer due"
        assert N().run(NET, now=T0 + 60, action_starter=inline(events))["told"] == [], \
            "told once"

    def test_the_program_is_withheld_from_the_message(self, networks):
        d = bounce_decision()
        write(d, act_result("failed", words=f"NOT RESTORED: shutdown on interface {GI4}"))
        events = []
        N().run(NET, now=T0 + 30, action_starter=inline(events))
        (ev,) = events
        assert "shutdown" not in ev["outcome"] and "withheld" in ev["outcome"], ev["outcome"]
        assert ev["outcome"].startswith(f"r3 {GI4} bounced, NOT RESTORED")

    def test_c3504_the_message_leads_with_how_it_ended_its_program_withheld(self, networks):
        """C3504: an action's end takes the can't-fix's led layout (`message._led`): how it
        ended first, What to do and the link next, the outcome not said again; the lead
        withholds the program as the outcome does (data off the host)."""
        from modules.notify import message

        write(bounce_decision(), act_result("failed",
                                            words=f"NOT RESTORED: shutdown on interface {GI4}"))
        events = []
        N().run(NET, now=T0 + 30, action_starter=inline(events))
        (ev,) = events
        facts = message.check_event(ev)
        text = message.text(facts, sent_at=0)
        first, todo, link = text.splitlines()[:3]
        assert first.startswith(f"r3 {GI4} bounced, NOT RESTORED"), text
        assert todo.startswith("What to do: ") and link.startswith("Open in Mercury: "), text
        assert "Outcome:" not in text, "the outcome is the lead, said once"
        assert "shutdown" not in text and "shutdown" not in str(message.payload(facts))

    def test_the_program_is_withheld_from_the_decision_and_every_step(self, networks):
        # The irreversible tier's hand check (2026-11-08): a configuration line in the
        # decision's words or in a step's words never leaves the host either.
        d = dict(bounce_decision(), words=f"bounce now: shutdown on interface {GI4}")
        res = act_result("failed", words="failed for the test")
        res["steps"][1]["words"] = f"read back: shutdown on interface {GI4}"
        write(d, res)
        events = []
        N().run(NET, now=T0 + 30, action_starter=inline(events))
        (ev,) = events
        assert "shutdown" not in ev["detected"] and "withheld" in ev["detected"], ev["detected"]
        whats = [s["what"] for s in ev["steps"]]
        assert not [w for w in whats if "shutdown" in w], whats
        assert any("withheld" in w for w in whats), whats

    def test_an_automatic_heal_to_intent_that_healed_is_told_and_its_other_ends_are_not(
            self, networks):
        """C2443's remainder: a heal to intent's own act (its kind a fix kind, no action family)
        was never told, so a team that chose "every automatic heal" heard nothing of one. Its
        success, when automatic, is told as an action's is, under that choice, What to do
        "nothing"; a person's approved one is theirs, and its other ends stand on its incident
        (a can't-fix is told by the can't-fix runner), so none of them is told here."""
        from modules.notify import message
        heal = dict(bounce_decision(did="hd-7", incident="hi-7", kind="missing_line"),
                    action={}, program=["logging host 192.0.2.10"],
                    words="heal now: put back logging host 192.0.2.10 on r3")
        write(heal, act_result("healed"))
        write(dict(heal, id="hd-8", incident="hi-8", outcome="propose"), act_result("healed"))
        write(dict(heal, id="hd-9", incident="hi-9"), act_result("rolled_back"))
        write(dict(heal, id="hd-10", incident="hi-10"), act_result("refused", sent=False))
        due = N().actions_due(NET, now=T0 + 30)
        assert [(d["act"]["decision"], d["event"], d["family"]) for d in due] == [
            ("hd-7", "action", "heal")], due
        events = []
        got = N().run(NET, now=T0 + 30, action_starter=inline(events),
                      starter=lambda *a, **k: None)
        assert got["told"] == ["hd-7"]
        (ev,) = events
        assert ev["event"] == "action" and ev["incident"] == "hi-7"
        assert ev["todo"].startswith("nothing: read the steps on r3's History")
        # Its configuration line stays on the host, as an action's and a can't-fix's do.
        assert "logging host" not in ev["detected"] and "withheld" in ev["detected"], ev
        message.check_event(ev)

    def test_a_proposal_waiting_for_a_person_is_told_once_and_not_once_taken(self, networks):
        """C2443's remainder: a proposal (a fix that waits for a person) was never told, though
        a team can choose "a fix waiting for a person". It is told once, as the ``proposal``
        event, on its incident's thread, What to do the words its Needs attention row's action
        draws, its configuration lines withheld; its claim is its own key, so the act a
        person's approval starts is told on its own end. A proposal already taken (approved or
        declined) is not told."""
        from modules.heal import decisions as DS
        from modules.notify import message
        d = DS.record(NET, {"outcome": "propose", "device": "r3", "incident": "hi-11",
                            "kind": "missing_line", "tier": 2, "mode": "auto",
                            "words": "propose: put back logging host 192.0.2.10 on r3",
                            "program": ["logging host 192.0.2.10"],
                            "units": [{"kind": "missing_line", "words": "a missing line"}]},
                      T0)
        key = N().proposal_key(d["id"])
        due = N().actions_due(NET, now=T0 + 30)
        assert [(x["act"]["decision"], x["event"]) for x in due] == [(key, "proposal")], due
        events = []
        got = N().run(NET, now=T0 + 30, action_starter=inline(events),
                      starter=lambda *a, **k: None)
        assert got["told"] == [key]
        (ev,) = events
        assert ev["event"] == "proposal" and ev["incident"] == "hi-11"
        assert ev["todo"] == ("Review the fix for r3, then approve it (a reason optional) or "
                              "decline it with a reason")
        assert "logging host" not in ev["detected"] + ev["outcome"], ev
        message.check_event(ev)
        assert N().run(NET, now=T0 + 40, action_starter=inline(events))["told"] == [], \
            "told once"
        taken = DS.record(NET, {"outcome": "propose", "device": "r4", "incident": "hi-12",
                                "kind": "missing_line", "tier": 2, "mode": "auto",
                                "words": "propose: a line", "program": []}, T0)
        DS.take(NET, taken["id"], by="op@example.invalid", now=T0 + 10)
        assert N().actions_due(NET, now=T0 + 30) == [], "taken: a person has it"
        DS.record(NET, {"outcome": "propose", "device": "r5", "incident": "hi-13",
                        "kind": "missing_line", "tier": 2, "words": "propose: old",
                        "program": []}, T0 - N().NEW_WITHIN_S - 60)
        assert N().actions_due(NET, now=T0 + 30) == [], "a proposal of the past is not told"

    def test_a_security_proposal_says_its_two_answers(self, networks):
        from modules.heal import decisions as DS
        DS.record(NET, {"outcome": "propose", "device": "r3", "incident": "hi-14",
                        "kind": "security_acl", "tier": 2, "words": "propose: an ACL",
                        "program": [],
                        "units": [{"kind": "security_acl", "words": "an ACL", "remove": [],
                                   "add": []}]}, T0)
        (due,) = N().actions_due(NET, now=T0 + 30)
        facts = N().action_facts(NET, due)
        assert facts["todo"] == ("Review the security change on r3, then remove it (back to "
                                 "intent) with a reason, or keep it: add it to intent")

    def test_a_told_proposal_s_approved_act_is_told_on_its_own_end(self, networks):
        """The proposal's claim is its own key: once a person approves it, its act's end (a
        bounce still flapping, a person must look) is told too, never blocked by the proposal
        told before it."""
        from modules.heal import decisions as DS
        d = DS.record(NET, dict(bounce_decision(outcome="propose"), id=None), T0)
        events = []
        assert N().run(NET, now=T0 + 30, action_starter=inline(events))["told"] == [
            N().proposal_key(d["id"])]
        write(dict(bounce_decision(outcome="propose"), id=d["id"], incident=d["incident"]),
              act_result("still_flapping"), now=T0 + 40)
        got = N().run(NET, now=T0 + 60, action_starter=inline(events))
        assert got["told"] == [d["id"]], got
        assert [e["event"] for e in events] == ["proposal", "cant_fix"]

    def test_no_action_end_is_told_as_a_halt(self):
        """C4493: nothing halts since the operator's decision of 2026-11-17, so no action's
        end is sent as "self-healing halted": each end a person must look at is a can't-fix,
        the dampening's NOT RESTORED included (the bounce's and the clear's are told above)."""
        events = {fam: set(ends.values()) for fam, ends in N().ACTION_EVENTS.items()}
        assert all(e <= {"action", "cant_fix"} for e in events.values()), events
        assert N().ACTION_EVENTS["dampening"]["failed"] == "cant_fix"

    def test_a_persons_approved_success_and_the_past_are_not_told(self, networks):
        write(clear_decision(outcome="propose"), act_result("cleared"))
        write(bounce_decision(did="hd-5", incident="hi-5"), act_result("failed"),
              now=T0 - N().NEW_WITHIN_S - 60)
        assert N().actions_due(NET, now=T0 + 30) == []

    def test_a_hold_a_person_resolves_is_told_once_as_held_in_its_row_s_words(self, networks):
        """C2443's remainder, "halted or held": a device held by a guard a person resolves
        (guard 4 here, as `decide._g4` holds since C3909: a device NetBox marks observe-only)
        was a Needs attention row and never a notice. It is told once, as ``held``, on its
        incident's thread, What to do its row's own action; a later decision of the device
        replaces it, and a hold of the past is not told."""
        from modules import attention as A
        from modules.heal import decisions as DS
        from modules.notify import message
        g = {"guard": 4, "name": "the approved state",
             "operands": {"management": "observe", "role": "router"},
             "words": "heal off for this device: NetBox marks r3 observe-only"}
        d = DS.record(NET, {"outcome": "held", "device": "r3", "incident": "hi-21",
                            "kind": "", "tier": 0, "mode": "auto", "guard": g,
                            "words": "held: logging host 192.0.2.10 departs",
                            "program": ["logging host 192.0.2.10"]}, T0)
        key = N().told_key(d["id"], "held")
        due = N().actions_due(NET, now=T0 + 30)
        assert [(x["act"]["decision"], x["event"]) for x in due] == [(key, "held")], due
        events = []
        got = N().run(NET, now=T0 + 30, action_starter=inline(events),
                      starter=lambda *a, **k: None)
        assert got["told"] == [key]
        (ev,) = events
        assert ev["event"] == "held" and ev["incident"] == "hi-21" and ev["device"] == "r3"
        assert ev["todo"] == A.heal_held_action(g, "r3")[0]
        assert ev["outcome"] == "Self-healing does not change r3: NetBox marks it observe-only", \
            ev
        assert ev["todo"] == "Open r3, which Mercury only watches"
        assert "logging host" not in ev["detected"], "its configuration line is withheld"
        message.check_event(ev)
        assert N().run(NET, now=T0 + 40, action_starter=inline(events))["told"] == [], \
            "told once"
        DS.record(NET, {"outcome": "held", "device": "r4", "incident": "hi-22", "kind": "",
                        "tier": 0, "guard": dict(g), "words": "old", "program": []},
                  T0 - N().NEW_WITHIN_S - 60)
        assert N().actions_due(NET, now=T0 + 30) == [], "a hold of the past is not told"

    def test_a_hold_replaced_by_a_later_decision_and_one_with_an_until_are_not_told(
            self, networks):
        from modules.heal import decisions as DS
        g9 = {"guard": 9, "name": "rate: per device",
              "operands": {"heal_max_per_device_hour": 1, "heals_last_hour": 1}, "words": "w"}
        DS.record(NET, {"outcome": "held", "device": "r3", "incident": "hi-23", "kind": "",
                        "tier": 0, "guard": g9, "words": "held", "program": []}, T0)
        DS.record(NET, {"outcome": "held", "device": "r3", "incident": "hi-24", "kind": "",
                        "tier": 0, "guard": {"guard": 2, "name": "halted", "words": "w"},
                        "words": "held by another guard", "program": []}, T0 + 5)
        DS.record(NET, {"outcome": "held", "device": "r4", "incident": "hi-25", "kind": "",
                        "tier": 0, "guard": g9, "until": T0 + 900, "words": "held for a time",
                        "program": []}, T0)
        told = DS.record(NET, {"outcome": "held", "device": "r5", "incident": "hi-26",
                               "kind": "", "tier": 0, "guard": dict(g9), "words": "held",
                               "program": []}, T0)
        assert [x["act"]["decision"] for x in N().actions_due(NET, now=T0 + 30)] == [
            N().told_key(told["id"], "held")], \
            "r3's newest decision is not a person's hold; r4's has an until, so clears by time"

    def test_a_fleet_hold_is_told_once_for_the_network_on_its_newest_decision(self, networks):
        from modules import attention as A
        from modules.heal import decisions as DS
        g6 = {"guard": 6, "name": "many devices at once",
              "operands": {"devices": 4, "heal_max_devices_drifting": 3, "within_seconds": 120},
              "words": "w"}
        for i, host in enumerate(("r2", "r3", "r4")):
            newest = DS.record(NET, {"outcome": "held", "device": host,
                                     "incident": f"hi-3{i}", "kind": "", "tier": 0,
                                     "guard": dict(g6), "words": "held", "program": []},
                               T0 + i)
        (due,) = N().actions_due(NET, now=T0 + 30)
        assert due["event"] == "held"
        assert due["act"]["decision"] == N().told_key(newest["id"], "held")
        assert due["act"]["incident"] == "hi-32" and due["act"]["device"] == "r4"
        assert N().action_facts(NET, due)["todo"] == A.HEAL_HELD_ACTIONS[6][0]
        assert "4 devices were changed within 120 s" in due["act"]["words"]

    def test_an_incident_told_to_a_person_is_told_once_when_it_closes(self, networks):
        """C2443's remainder, "cleared": an incident whose team was told something to act on
        (a can't-fix taken for its notice here) is told once, as ``cleared``, on its thread,
        when it closes, in its close's own words; one never told (it healed, or cleared by
        itself) is not told closed."""
        from modules.ai import heal_analysis as HA
        from modules.heal import incidents
        from modules.notify import message
        told = incidents.sight(NET, "r3", {"kind": "alert", "key": "alert:t:1", "epoch": T0,
                                           "at": "2026-09-01T00:00:00Z", "source": "test",
                                           "words": "the alert t fired on r3"}, now=T0)
        quiet = incidents.sight(NET, "r4", {"kind": "alert", "key": "alert:t:2", "epoch": T0,
                                            "at": "2026-09-01T00:00:00Z", "source": "test",
                                            "words": "the alert t fired on r4"}, now=T0)
        assert HA.claim(NET, told["incident"], job="heal-notice-test", now=T0 + 5)
        incidents.close(NET, told["incident"], "the symptom is gone", now=T0 + 20)
        incidents.close(NET, quiet["incident"], "the symptom is gone", now=T0 + 20)
        key = N().told_key(told["incident"], "cleared")
        (due,) = N().actions_due(NET, now=T0 + 30)
        assert (due["act"]["decision"], due["event"]) == (key, "cleared")
        facts = N().action_facts(NET, due)
        assert facts["incident"] == told["incident"] and facts["device"] == "r3"
        assert facts["outcome"] == "The incident on r3 closed: the symptom is gone", facts
        assert facts["todo"].startswith("nothing: ")
        message.check_event(facts)
        assert N().actions_due(NET, now=T0 + 20 + N().NEW_WITHIN_S + 1) == [], \
            "a close of the past is not told"
        events = []
        assert N().run(NET, now=T0 + 30, action_starter=inline(events),
                       starter=lambda *a, **k: None)["told"] == [key]
        assert N().run(NET, now=T0 + 40, action_starter=inline(events))["told"] == []
        assert [e["event"] for e in events] == ["cleared"], "told once"

    def test_a_close_s_words_withhold_its_incident_s_configuration_lines(self, networks):
        """A close's words may name a line its incident's fix sent; the message withholds the
        incident's lines from them, as every other notice does."""
        from modules.ai import heal_analysis as HA
        from modules.heal import incidents
        told = incidents.sight(NET, "r3", {"kind": "alert", "key": "alert:t:3", "epoch": T0,
                                           "at": "2026-09-01T00:00:00Z", "source": "test",
                                           "words": "the alert t fired on r3"}, now=T0)
        write(dict(clear_decision(did="hd-41", incident=told["incident"]), device="r3",
                   program=["logging host 192.0.2.10"]))
        assert HA.claim(NET, told["incident"], job="heal-notice-test", now=T0 + 5)
        incidents.close(NET, told["incident"], "healed: put back logging host 192.0.2.10",
                        now=T0 + 20)
        events = []
        assert N().run(NET, now=T0 + 30, action_starter=inline(events),
                       starter=lambda *a, **k: None)["told"] == [
            N().told_key(told["incident"], "cleared")]
        (ev,) = events
        assert ev["outcome"].startswith("The incident on r3 closed: healed: put back ")
        assert "logging host" not in ev["outcome"], ev

    def test_an_automatic_success_goes_under_every_automatic_heal(self, networks, monkeypatch):
        from modules import heal_notify
        from modules.notify import delivery
        asked = []
        monkeypatch.setattr(heal_notify, "teams_for",
                            lambda network, event: asked.append(event) or ["team-1"])
        monkeypatch.setattr(delivery, "deliver_event",
                            lambda event, teams: {"ok": True, "sent": 1, "failed": 0,
                                                  "error": ""})
        for which in ("action", "cant_fix", "halted", "analysis"):
            N()._deliver(NET, {"event": which})
        assert asked == ["healed", "cant_fix", "halted", "cant_fix"]

    def test_a_store_that_cannot_be_read_tells_nothing(self, networks, monkeypatch):
        from modules.ai import heal_analysis as HA
        write(bounce_decision(), act_result("failed"))
        monkeypatch.setattr(HA, "read", lambda network: {"state": "unreadable", "rows": [],
                                                         "error": "the test"})
        assert N().actions_due(NET, now=T0 + 30) == []

    def test_taken_once_across_callers(self, networks):
        from modules.ai import heal_analysis as HA
        assert HA.claim_told(NET, "hd-1", incident="hi-1", event="cant_fix", now=time.time())
        assert not HA.claim_told(NET, "hd-1", incident="hi-1", event="cant_fix",
                                 now=time.time())
