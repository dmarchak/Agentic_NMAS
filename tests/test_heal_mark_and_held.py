"""Board H, part H9's rest (docs/HEAL_TO_INTENT.md sections 7 and 9; C2399, C2401, C2441), through
the real app on test_heal_decide's lab: no device, no network.

- **Right / Wrong on a dry-run record** (artboard C's "Was this the right fix?"): a dry-run
  incident's History row carries its decision and its mark (`history_sources.heal`); the page
  draws Right and Wrong… under it, each busy on itself; Right pressed records the mark as the
  verified person and answers in place; Wrong needs why (refused with the reason kept, then
  recorded with it); the dry-run counter counts it and the record's Needs attention item
  leaves; a mark of a decision that is not a dry-run record, a value that is not yes or no, or
  a caller who is not a verified person is refused, nothing recorded; decisions that cannot be
  read are said on the row, never "unmarked". Declared in its tables.
- **The held row** (`heal`/`held`): a device whose newest decision is held by a guard a person
  resolves (4, its golden departs; 9, healed past its rate) is one row naming the guard and both
  operands, with the action that guard needs; guard 6 is one row for the network, naming its
  devices; a hold self-healing checks again itself (an *until*) is no row; a later decision of
  the device replaces it; it is acknowledged here, by its decision.
- **An interrupted heal that halted** names Lift the halt on its own item, and the halted row
  carries it.
"""
import json
import os
import re

import pytest

from tests.test_heal_decide import GOLDEN, ROUTE4, T0, Fake, settle  # noqa: F401
from tests.test_heal_decide import lab  # noqa: F401  (the fixture, named by each test below)
from tests.test_heal_proposal_v2 import app_client  # noqa: F401  (the fixture)
from tests.test_heal_records import _left, _taken
from tests.test_heal_triggers import _Lazy
from tests.test_sdn_connections import networks  # noqa: F401  (the fixture `lab` builds on)

DC, DS, SL, INT = _Lazy("decide"), _Lazy("decisions"), _Lazy("steplog"), _Lazy("interrupted")
HX = {"HX-Request": "true"}
WHY = "the route was a planned change"


def dry_run():
    """A real dry-run decision on edge-b (the lab is in dry run), recorded with its step log."""
    inc = settle(GOLDEN + ROUTE4)
    made = DC.decide_one("Default", inc, now=T0, sources=Fake(GOLDEN + ROUTE4))
    assert made["outcome"] == "would_heal", made["words"]
    steps, phase = made.pop("steps", []), made.pop("phase", "decide")
    d = DS.record("Default", made, T0)
    SL.record_decision("Default", dict(d, steps=steps, phase=phase), T0)
    return d


def _ctx(device=""):
    import types
    return {"ref": types.SimpleNamespace(name="Default"), "device": device, "limit": 50,
            "since": None, "until": None, "members": None, "inventory": set()}


def _event():
    from modules import history_sources as HS
    (e,) = HS.heal(_ctx())["events"]
    return e


def _mark_url(d):
    return f"/v2/network/Default/heal/decision/{d['id']}/mark"


def _rows(kind):
    from modules import attention
    return [r for r in attention.heal_source(now=T0 + 60)["rows"] if r["kind"] == kind]


def _timeline(event, viewer=None):
    """The History row as _timeline.html's `timeline_rows` draws it, for one event; drawn to
    *viewer* (a verified person's actor) where one is named, else to the request's own."""
    import dataclasses
    from flask import render_template_string
    import app as A
    from modules import identity
    with pytest.MonkeyPatch.context() as mp:
        if viewer is not None:
            who = dataclasses.replace(identity.Identity(), actor=viewer, kind="person",
                                      verified=True, peer_trusted=True)
            mp.setattr(identity, "viewer", lambda request=None: who)
        with A.app.test_request_context("/v2/history"):
            e = dict(event, id="tl-1", devices_words="edge-b", who_short="", pending=False)
            return render_template_string(
                '{% from "v2/_timeline.html" import timeline_rows with context %}'
                "{{ timeline_rows(h) }}", h={"events": [e], "errors": [], "unreached": [],
                                             "limit": 50})


#: A viewer who is not the person who marked: the mark is drawn by their display name.
SOMEONE_ELSE = "someone-else@example.com"


# ── Right / Wrong ────────────────────────────────────────────────────────────────────────────

class TestRightWrong:
    def test_a_dry_run_row_carries_its_decision_and_no_mark(self, lab):
        d = dry_run()
        e = _event()
        assert e["outcome"] == "would_heal"
        assert e["heal_mark"] == {"list": "Default", "decision": d["id"], "unreadable": "",
                                  "mark": None}

    def test_a_dry_run_row_names_mercury_as_who_decided_under_the_policy(self, lab):
        """C2808 (the operator, W1, 2026-11-08): the decision is Mercury's under the policy a
        person confirmed, never drawn "By <the confirmer>" as if they made it."""
        d = dry_run()
        e = _event()
        by = (d.get("policy") or {}).get("by")
        assert by, "the test's policy names who confirmed it"
        # Premise corrected (the operator, 2026-11-12: "3. One attribution for one heal: the
        # receipt, self-healing and measured rows all read "Mercury's self-healing · policy
        # set by <the operator's display name>"", C3174): a decision's row reads the one attribution too.
        assert e["who"] == f"Mercury's self-healing · policy set by {by}"
        from html import unescape
        # Board E2a: the row's By names the confirmer by display name (the part before the
        # "@"); the identity is under it, in the closed "The identity as recorded".
        drawn = unescape(_timeline(e))
        assert f"By Mercury's self-healing · policy set by {by.split('@')[0]}</p>" in drawn
        assert ("<summary>The identity as recorded</summary>Mercury's self-healing · policy "
                f"set by {by}</details>") in drawn

    def test_history_draws_right_and_wrong_each_busy_on_itself(self, app_client):
        d = dry_run()
        html = _timeline(_event())
        card = html.split(f'id="heal-mark-{d["id"]}"')[1]
        assert "Was this the right fix?" in card
        right, wrong = re.findall(r'<button type="button"[^>]*hx-post[^>]*>', card)[:2]
        for b, value in ((right, "yes"), (wrong, "no")):
            assert f'hx-post="{_mark_url(d)}"' in b and f'"right": "{value}"' in b
            assert 'hx-disabled-elt="this"' in b and 'data-op="heal"' in b
        assert f'hx-include="#heal-mark-{d["id"]}-why"' in wrong
        assert ">Right<" in card and ">Wrong…</button>" in card and "Mark it wrong" in card
        # C3545: Wrong… opens its reason in a modal anchored to it; Mark it wrong is inside.
        assert f'data-modal-open="heal-mark-{d["id"]}-wrong"' in card
        modal = card.split(f'<dialog class="modal" id="heal-mark-{d["id"]}-wrong"')[1]
        assert wrong in modal.split("</dialog>")[0] and "data-modal-reopen" not in \
            modal.split(">")[0]
        assert "Marking…" in card and "<form" not in card
        assert 'data-manual="heal#mark"' in card

    def test_right_pressed_is_recorded_as_the_person_and_the_item_leaves(self, app_client):
        from tests.conftest import TEST_PERSON
        d = dry_run()
        assert len(_rows("would_heal")) == 1
        r = app_client.post(_mark_url(d), data={"right": "yes"}, headers=HX)
        out = r.get_data(as_text=True)
        assert r.status_code == 200 and "Marked right by you</strong>" in out
        mark = DS.find("Default", d["id"])["mark"]
        assert mark["right"] is True and mark["by"] == TEST_PERSON
        assert DS.dry_run_counts("Default")["added_line"]["right"] == 1
        assert _rows("would_heal") == [], "the record's item leaves"
        assert _event()["heal_mark"]["mark"]["right"] is True
        # Board E2a: who marked it, by display name (the part before the "@"), to anyone but
        # its author (premise corrected, C2851: drawn to its author it says "you").
        drawn = _timeline(_event(), viewer=SOMEONE_ELSE)
        assert f"Marked right by {TEST_PERSON.split('@')[0]} at <time" in drawn
        assert TEST_PERSON not in drawn

    def test_the_viewer_s_own_mark_is_drawn_by_you_however_it_is_drawn(self, app_client):
        """C2851's mark half: the press's answer said "by you" and History's own redraw of the
        same mark "by" the person's name, so the redraw a mark announces took the press's
        words in the pressing tab. The record drawn to its author says "you" (`is_viewer`);
        drawn to anyone else, it names them."""
        from tests.conftest import TEST_PERSON
        d = dry_run()
        assert app_client.post(_mark_url(d), data={"right": "yes"}, headers=HX).status_code == 200
        assert "Marked right by you at <time" in _timeline(_event(), viewer=TEST_PERSON)
        drawn = _timeline(_event(), viewer=SOMEONE_ELSE)
        assert f"Marked right by {TEST_PERSON.split('@')[0]} at <time" in drawn
        assert "by you" not in drawn

    def test_wrong_needs_why_and_keeps_what_was_typed(self, app_client):
        d = dry_run()
        r = app_client.post(_mark_url(d), data={"right": "no", "why": "  "}, headers=HX)
        out = r.get_data(as_text=True)
        assert r.status_code == 409
        assert "Not marked:</strong> Wrong is recorded with why it was wrong" in out
        assert "mark" not in DS.find("Default", d["id"])
        r = app_client.post(_mark_url(d), data={"right": "no", "why": WHY}, headers=HX)
        assert r.status_code == 200 and "Marked wrong by you</strong>" in r.get_data(as_text=True)
        assert DS.find("Default", d["id"])["mark"]["why"] == WHY
        assert DS.dry_run_counts("Default")["added_line"]["false_positive"] == 1.0
        assert f"“{WHY}”" in _timeline(_event())

    def test_a_refusal_keeps_the_reason_typed_and_wrong_open(self, app_client):
        d = dry_run()
        r = app_client.post(_mark_url(d), data={"right": "maybe", "why": WHY}, headers=HX)
        out = r.get_data(as_text=True)
        assert r.status_code == 409
        assert "a mark is right=yes or right=no, and &#39;maybe&#39;" in out
        assert f'value="{WHY}"' in out
        # C3545: Wrong…'s modal drawn to open again, the refusal inside it with the reason.
        modal = out.split(f'<dialog class="modal" id="heal-mark-{d["id"]}-wrong"')[1]
        assert modal.split(">")[0].endswith("data-modal-reopen"), modal[:200]
        inside = modal.split("</dialog>")[0]
        assert "a mark is right=yes or right=no" in inside and f'value="{WHY}"' in inside
        # The refusal's effect: nothing was marked.
        assert DS.find("Default", d["id"]).get("mark") is None

    def test_only_a_dry_run_record_is_marked(self, app_client):
        d = DS.record("Default", {"outcome": "propose", "device": "edge-b", "kind": "x"}, T0)
        r = app_client.post(_mark_url(d), data={"right": "yes"})
        assert r.status_code == 409 and r.get_json()["error"] == (
            f"{d['id']} is propose, not a dry-run record: only what self-healing would have "
            "done is marked right or wrong")
        r = app_client.post("/v2/network/Default/heal/decision/hd-nothing/mark",
                            data={"right": "yes"})
        assert r.status_code == 409 and "no heal decision hd-nothing" in r.get_json()["error"]

    @pytest.mark.real_identity
    def test_a_caller_who_is_not_a_verified_person_is_refused(self, app_client):
        d = dry_run()
        r = app_client.post(_mark_url(d), data={"right": "yes"}, headers=HX)
        assert r.status_code in (401, 403), r.status_code
        assert "mark" not in DS.find("Default", d["id"])

    def test_the_store_refuses_a_request_that_is_not_a_persons(self, lab):
        d = dry_run()
        with pytest.raises(DS.NotAPerson, match="actor svc, verified token"):
            DS.mark("Default", d["id"], True, by="svc", actor_verified="token", person=False)

    def test_a_dry_run_a_later_verified_fix_closed_is_no_longer_asked(self, lab, monkeypatch):
        """C3855: History asks "Was that right?" only where Needs attention still does: a dry
        run whose problem a later verified fix closed (`findings.later_fix`) is not offered."""
        from modules.heal import findings
        d = dry_run()
        seen = []

        def later(decision, incidents, fixes=None, decisions=None):
            seen.append(decision.get("id"))
            return (T0 + 60, "edge-b", "heal", {"id": "hi-later"}) \
                if decision.get("id") == d["id"] else ()
        monkeypatch.setattr(findings, "later_fix", later)
        e = _event()
        assert e["outcome"] == "would_heal" and "heal_mark" not in e, e
        assert seen == [d["id"]]
        assert not [r for r in _rows("would_heal") if r["operands"]["decision"] == d["id"]]

    def test_with_the_incidents_unread_a_dry_run_keeps_its_question(self, lab, monkeypatch):
        from modules.heal import findings
        d = dry_run()
        monkeypatch.setattr(findings, "verified_fixes_of", lambda network, decisions: {
            "incidents": None, "fixes": [], "error": "the store is torn"})
        assert _event()["heal_mark"]["decision"] == d["id"]

    def test_decisions_that_cannot_be_read_are_said_never_unmarked(self, lab, monkeypatch):
        dry_run()

        def torn(network, **kw):
            raise RuntimeError("the store is torn")
        monkeypatch.setattr("modules.heal.decisions.decisions", torn)
        e = _event()
        assert e["heal_mark"]["unreadable"] == ("Default's heal decisions could not be read "
                                                "(the store is torn)")
        html = _timeline(e)
        assert "Whether this record is marked cannot be read" in html
        assert "Not the same as unmarked" in html

    def test_history_reads_the_decisions_kept_for_its_titles_and_marks(self, lab, monkeypatch):
        """C4615: a dry-run record's History row (its title and its mark, each from the heal
        decisions) parses no line of that store again on the next load, and a mark made since
        is drawn from the one line appended."""
        from types import SimpleNamespace

        from modules import records_migrate
        from modules.heal import decisions as HD

        d = dry_run()
        first = _event()
        lines = set(open(HD.path("Default"), encoding="utf-8").read().splitlines())
        parsed = []
        counting = SimpleNamespace(loads=lambda t: parsed.append(t) or json.loads(t),
                                   dumps=json.dumps)
        monkeypatch.setattr(records_migrate, "json", counting)
        monkeypatch.setattr(HD, "json", counting)
        assert _event() == first
        assert lines and not [t for t in parsed if t.strip() in lines], "parsed again"
        HD.mark("Default", d["id"], True, by="admin@example.com", actor_verified="access",
                person=True)
        parsed.clear()
        assert _event()["heal_mark"]["mark"]["right"] is True
        assert len([t for t in parsed if t.strip() not in lines]) == 1

    def test_it_is_declared_in_its_tables(self):
        from modules.invalidation import DECLARED
        from modules.operation_stages import HISTORY
        from modules.route_gates import GATES
        assert GATES["heal_proposal_v2.mark"].kind == "configure"
        assert DECLARED["heal_proposal_v2.mark"] == ("drift", "heal_decisions")
        assert HISTORY["heal_proposal_v2.mark"].startswith("n/a: a mark is kept")


# ── The held row ─────────────────────────────────────────────────────────────────────────────

def _held(guard, device="edge-b", until=None, epoch=T0, operands=None):
    from modules.heal.guards import hit
    g = hit(guard, "held", f"planted words for guard {guard}", operands or {"planted": 1})
    return DS.record("Default", {"outcome": "held", "device": device, "until": until,
                                 "guard": {k: g[k] for k in ("guard", "name", "words",
                                                             "operands")},
                                 "words": f"guard {guard}"}, epoch)


class TestHeld:
    @pytest.mark.parametrize("guard,href,said", [
        (4, "/v2/device/edge-b?tab=intent", "Adopt the change into edge-b's intent"),
        (9, "/v2/device/edge-b?tab=history", "Open edge-b's History to find what keeps")])
    def test_a_hold_a_person_resolves_is_one_row_naming_its_guard(self, lab, guard, href,
                                                                  said):
        # Premise corrected (C2820's survey, item 4; the charter's rule 3, the operator,
        # 2026-11-08): the guard's number and name were the cause's first words. The row names
        # its guard in its record (under Details), and says what happened in words.
        from modules.attention import CLEARS, ROW_KINDS
        d = _held(guard, operands={"golden_commit": "c0ffee", "intent_match": "departs"})
        (r,) = _rows("held")
        assert r["level"] == "warning" and r["devices"] == ["edge-b"] and r["event"] == d["id"]
        from modules.heal.policy import GUARDS
        name = next(n for num, n, _k in GUARDS if num == guard)
        assert r["operands"]["guard"] == guard and r["operands"]["guard_name"] == name
        mine = (r["what"] + r["cause"]).replace(f"planted words for guard {guard}", "")
        assert not re.search(r"\b[Gg]uard \d", mine), (r["what"], r["cause"])
        if guard == 4:
            # Premise corrected (C3543, "a title is a summary of at most 70 characters": the
            # line ran to 81 here): the cause says it in full.
            assert r["what"] == "Self-healing is paused on edge-b: its saved config differs from intent"
            assert len(r["what"]) <= 70 and "differs from its intent" in r["cause"]
            assert "Mercury has nothing approved to put back" in r["cause"]
        else:      # operands that are not guard 9's: the guard's own words, its name first
            assert r["what"] == f"Self-healing holds edge-b on Default: {name}"
            assert r["cause"].startswith(f"{name.capitalize()}: planted words for guard 9")
        assert r["action"]["href"] == href and r["action"]["label"].startswith(said)
        # Premise corrected (rule 2): the golden's bare commit is not drawn; the record keeps
        # the other operands, and the decision's incident (its link).
        assert "golden_commit" not in r["operands"] and r["operands"]["intent_match"] == "departs"
        assert "incident" in r["operands"]
        assert ("heal", "held") in ROW_KINDS and r["acknowledge"] is True
        assert r["clears"]["when"] == CLEARS[("heal", "held")][1]

    @pytest.mark.parametrize("management,role,what,label", [
        ("observe", "router", "Self-healing does not change edge-b: NetBox marks it "
         "observe-only", "Open edge-b, which Mercury only watches"),
        ("", "host", "Self-healing does not change edge-b: it is a host, not a network device",
         "Open edge-b, which Mercury only watches")])
    def test_guard_4_s_hold_today_says_mercury_does_not_change_the_device(
            self, lab, management, role, what, label):
        """C3969: since C3909 guard 4 holds only a device Mercury does not change, an
        observe-only device or a host (`decide._g4`'s operands, `management` and `role`); its
        row said "its saved configuration differs from its intent" and offered to adopt the
        change into intent, the retired hold's words and action. A recorded hold of the
        retired kind keeps its words (the test above)."""
        _held(4, operands={"management": management, "role": role})
        (r,) = _rows("held")
        assert r["what"] == what, r["what"]
        assert "differs from its intent" not in r["what"] + r["cause"]
        assert "intent" not in r["action"]["label"] + r["action"]["href"]
        assert (r["action"]["label"], r["action"]["href"]) == (label, "/v2/device/edge-b")
        assert ("observe-only" in r["cause"]) == (management == "observe"), r["cause"]
        assert ("Linux host" in r["cause"]) == (role == "host"), r["cause"]

    def test_a_rate_hold_says_how_often_and_who_changed_it(self, lab):
        # Guard 9's operands and the decision's person as the installation recorded them
        # (tests/fixtures/heal_records/held_decisions.jsonl's guard 9 record).
        from modules.heal.guards import hit
        g = hit(9, "held", "r4 was healed 1 time(s) in the last hour, the most a device is (1)",
                {"heal_max_per_device_hour": 1, "heals_last_hour": 1})
        DS.record("Default", {"outcome": "held", "device": "edge-b", "until": None,
                              "guard": {k: g[k] for k in ("guard", "name", "words", "operands")},
                              "person": {"words": "the line names the account lab on vty0 from "
                                                  "192.0.2.20"}, "words": "guard 9"}, T0)
        (r,) = _rows("held")
        assert r["what"] == ("Self-healing stopped fixing edge-b: it was fixed as often in an "
                             "hour as it may be")
        assert r["cause"] == (
            "Self-healing fixed edge-b 1 time(s) in the last hour, the most it may (1), so it "
            "stopped fixing edge-b to avoid a loop; the latest change was made outside Mercury "
            "(the line names the account lab on vty0 from 192.0.2.20). It sends nothing more "
            "to edge-b for this until a person finds what keeps changing it")
        assert r["operands"]["guard"] == 9 and r["operands"]["heals_last_hour"] == 1

    def test_many_devices_at_once_is_one_row_for_the_network(self, lab):
        for n, host in enumerate(("edge-a", "edge-b", "edge-c", "edge-d")):
            _held(6, device=host, epoch=T0 + n)
        (r,) = _rows("held")
        assert r["devices"] == ["edge-a", "edge-b", "edge-c", "edge-d"]
        assert r["what"] == "Self-healing holds 4 device(s) on Default: many devices at once"
        assert r["action"]["href"] == "/v2/history?kind=heal"
        mine = r["cause"].replace("planted words for guard 6", "")
        assert not re.search(r"\b[Gg]uard \d", mine) and r["operands"]["guard"] == 6, r["cause"]

    def test_many_devices_at_once_says_its_measurement_in_words(self, lab):
        # Guard 6's operands as the installation recorded them (the fixture's guard 6 record).
        for n, host in enumerate(("edge-a", "edge-b", "edge-c", "edge-d")):
            _held(6, device=host, epoch=T0 + n, operands={
                "devices": 4, "heal_max_devices_drifting": 3, "within_seconds": 120})
        (r,) = _rows("held")
        assert r["cause"].startswith(
            "4 devices were changed within 120 s of each other, more than 3: that is a "
            "rollout, a template or an event across the network, not one device's fault, so "
            "Mercury fixes none of them by itself"), r["cause"]

    @pytest.mark.parametrize("guard", [3, 5, 7, 8, 4, 9])
    def test_a_hold_self_healing_checks_again_is_no_row(self, lab, guard):
        _held(guard, until=T0 + 600)
        assert _rows("held") == []

    def test_a_later_decision_of_the_device_replaces_it(self, lab):
        _held(4)
        assert len(_rows("held")) == 1
        DS.record("Default", {"outcome": "nothing", "device": "edge-b"}, T0 + 30)
        assert _rows("held") == []

    def test_a_guard_outside_the_table_is_no_row(self, lab):
        _held(12)
        assert _rows("held") == []


# ── An interrupted heal's halt (C2441) ───────────────────────────────────────────────────────

def test_an_interrupted_heal_that_halted_names_lift_the_halt_and_its_item_carries_it(lab):
    """An interrupted heal that had started its program used to halt the network and name Lift
    the halt; since 70e89a47 (the operator, 2026-11-17, round 2: "guard 14 and every halt
    write (..., interrupted)" removed) it halts nothing: its row's one action is to read and
    acknowledge, no Lift the halt, and no halted row."""
    d = _taken()
    SL.record_started("Default", d, [{"step": "apply", "result": "running",
                                      "words": "applying"}], d["program"],
                      d["program_hash"], by="test", now=T0 + 2)
    _left(d)
    INT.reap("Default", now=T0 + 9)
    assert DS.halted("Default") == {}
    (r,) = _rows("interrupted")
    assert r["action"]["label"].endswith("then acknowledge with what you found")
    assert "Lift the halt" not in json.dumps(r) and _rows("halted") == []


def test_an_interrupted_heal_that_did_not_halt_names_no_lift(lab):
    d = _taken()
    SL.record_raised("Default", d, "RuntimeError: the session pool is closed")
    INT.reap("Default", now=T0 + 9)
    (r,) = _rows("interrupted")
    assert r["action"]["label"].endswith("then acknowledge with what you found")
    assert "Lift the halt" not in json.dumps(r)


def test_the_heal_manual_page_names_the_mark_and_the_hold():
    from modules import manual
    for section in ("mark", "held"):
        assert manual.section("heal", section)
    assert os.path.exists(os.path.join(manual.MANUAL_DIR, "how-it-works", "heal.md"))
