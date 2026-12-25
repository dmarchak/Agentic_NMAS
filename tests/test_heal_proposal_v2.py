"""A self-healing proposal on Needs attention (board H, artboard E; parts H5 and H9;
docs/HEAL_TO_INTENT.md sections 9 and 11), through the real app: its row
(`attention.heal_source`, kind ``heal``/``proposal``), its card (`templates/v2/_heal_proposal.html`,
read by routes/heal_proposal_v2.proposal) and its two controls, on test_heal_propose's lab (a
real proposal on edge-b made by the real decision, its sources faked). No device, no network.

- **The row** names what is wrong (a fix waits for a person on the device) and its action
  (Review the fix…, which opens the row to its card), and says how it clears.
- **The card** says what approving sends and to which device: the program as recorded, the
  measured process reset, its effects, verify and rollback, and the proposal's hash in the
  form; an unmeasured reset draws Approve disabled with why.
- **Approve, pressed** with the hash and a reason, starts the heal as the verified person and
  draws its answer in place; the row leaves. Refused with nothing taken when the proposal moved
  since the card was drawn (naming both hashes), without a reason, or for a caller who is not a
  verified person.
- **Decline, pressed** with a reason, is recorded as the person and sends nothing; the row
  leaves.
"""

import re

import pytest

from tests.test_heal_decide import lab  # noqa: F401  (the fixture, named by each test below)
from tests.test_heal_propose import (DS, R8, REASON, SL, FakeApproved, measured,  # noqa: F401
                                     proposed, unmeasured)
from tests.test_sdn_connections import networks  # noqa: F401  (the fixture `lab` builds on)

HX = {"HX-Request": "true"}


@pytest.fixture
def app_client(lab, monkeypatch):
    """The real app's client; propose reads the device through the fake sources, and a started
    heal is recorded rather than run (tests/test_heal_propose.py runs the act itself)."""
    import app as A

    started = []
    monkeypatch.setattr("modules.heal.propose.Sources", lambda net: FakeApproved(R8))
    monkeypatch.setattr("modules.heal.propose.start",
                        lambda n, taken, approval, **kw: started.append(approval) or "j-1")
    A.app.config["TESTING"] = True
    c = A.app.test_client()
    c.started = started
    return c


def _rows():
    from modules import attention

    return [r for r in attention.heal_source()["rows"] if r["kind"] == "proposal"]


def _base(d):
    return f"/v2/network/Default/heal/proposal/{d['id']}"


def _card(client, d):
    r = client.get(_base(d), headers=HX)
    return r, r.get_data(as_text=True)


def _hidden(html, name):
    m = re.search(rf'<input type="hidden" name="{name}" value="([^"]*)">', html)
    assert m, f"no hidden {name}"
    return m.group(1)


def _release(d):
    from tests.test_heal_propose import INT

    INT.release("Default", d["id"])


# ── The row ─────────────────────────────────────────────────────────────────────────────────

def test_a_proposal_is_one_row_naming_the_fix_and_how_it_clears(app_client, measured):
    from modules.attention import CLEARS, ROW_KINDS

    d = proposed()
    (r,) = _rows()
    # C2817 (mock 1): what happened and that it needs a decision, in plain words, in Critical.
    # Premise corrected (the GUI review's item 5, C3453, the approved rule "A title is a
    # summary of at most 70 characters", never a configuration line): the line leads with the
    # incident's title in plain words; the change's lines are the row's cause.
    # Premise corrected (C3543: the line ran to 110 characters, past the same rule's 70): the
    # row's heading is what happened; what Mercury would do, and that a person decides, is
    # its cause, the decision's own words.
    assert r["what"] == "edge-b: OSPF router-id changed outside Mercury"
    assert r["cause"] == d["outcome_words"]
    assert ("Mercury proposes a fix" in r["cause"] and "restart OSPF on edge-b" in r["cause"]
            and "Nothing is sent until a person approves it" in r["cause"]), r["cause"]
    assert r["action"]["open"] == "heal_proposal" and r["action"]["decision"] == d["id"]
    assert r["level"] == "danger" and r["devices"] == ["edge-b"]
    assert ("heal", "proposal") in ROW_KINDS
    assert r["clears"]["when"] == CLEARS[("heal", "proposal")][1]
    assert "approves it on its card" in r["clears"]["when"]


def test_a_heal_row_s_heading_from_a_stored_line_is_what_happened_in_70():
    """C3543: a decision whose line is not drawn again (its record keeps no change, as a record
    from before C3453 may) heads its row with its stored line, which ran to 167 characters;
    past 70, its first sentence, cut with an ellipsis; a line that fits is drawn whole."""
    from modules import attention

    long = ("r3: “logging host 192.0.2.10” was removed from the global configuration. Mercury "
            "would have put it back itself, but Lab is watching only (dry run), so nothing was "
            "sent")
    got = attention._heal_headline("Lab", {"outcome": "would_heal", "device": "r3",
                                           "units": [], "headline": long})
    assert len(long) > 70 and len(got) <= 70, (len(long), got)
    assert got == "r3: “logging host 192.0.2.10” was removed from the global configurati…", got
    short = "r3: a line was added. Mercury is putting it back itself"
    assert attention._heal_headline("Lab", {"outcome": "heal", "device": "r3", "units": [],
                                            "headline": short}) == short
    # The IPv6 case: a line naming a v6 host is cut the same way (no address is split on ".").
    v6 = long.replace("192.0.2.10", "2001:db8::10")
    got6 = attention._heal_headline("Lab", {"outcome": "would_heal", "device": "r3",
                                            "units": [], "headline": v6})
    assert got6.startswith("r3: “logging host 2001:db8::10” was removed") and len(got6) <= 70


@pytest.mark.parametrize("outcome", ["symptom_remains", "rolled_back"])
def test_a_can_t_fix_an_act_ended_is_headed_by_who_and_where_its_words_its_cause(monkeypatch,
                                                                                outcome):
    """C3543: an act's can't-fix (its symptom remained, or it rolled back) keeps no decision's
    line, so its row was headed "Self-healing could not fix r3 on Lab: <its words>", 85
    characters on the walk, the words its cause's too. The heading is who and where; the
    words open the cause."""
    import time

    from modules import attention
    from modules.heal import incidents as INC
    from modules.heal import steplog

    words = "the symptom remained after the fix: the port is still down (Tier 1)"
    e = {"incident": "hi-c3543", "outcome": outcome, "device": "r3", "kind": "missing_line",
         "epoch": time.time() - 60, "words": words, "steps": []}
    monkeypatch.setattr(steplog, "incidents", lambda lst, **kw: {"state": "ok", "entries": [e]})
    monkeypatch.setattr(INC, "read", lambda lst, **kw: {"incidents": []})
    (r,) = attention._heal_cant_fix_rows("Lab", [], time.time(), [])
    assert r["what"] == "Self-healing could not fix r3 on Lab", r["what"]
    assert r["cause"].startswith(words), r["cause"]


def test_c3491_a_rolled_back_can_t_fix_says_each_fact_once_in_at_most_60_words(monkeypatch):
    """C3491: a rolled-back can't-fix's cause ran to 72 words, saying "rolled back … restored"
    twice, and where it stopped after. At most 60 words, the rollback's repeat dropped, the
    advisory sentence whole at its end."""
    import time

    from modules import attention
    from modules.heal import incidents as INC
    from modules.heal import steplog

    words = ("verify failed: the port is still down on GigabitEthernet2 after the fix was "
             "applied and read back twice; the device rolled back and restored to its "
             "pre-change configuration; the rollback: restored")
    stopped = ("the after-verify check found the OSPF neighbour on GigabitEthernet2 still in "
               "INIT with its dead timer expiring every forty seconds and no hello answered "
               "from the far end at any of the three reads taken over the settle window")
    e = {"incident": "hi-c3491", "outcome": "rolled_back", "device": "edge1",
         "kind": "missing_line", "epoch": time.time() - 60, "words": words,
         "steps": [{"step": "verify", "result": "failed", "words": stopped}]}
    assert len((words + stopped).split()) > 60, "the case is over the bound"
    monkeypatch.setattr(steplog, "incidents", lambda lst, **kw: {"state": "ok", "entries": [e]})
    monkeypatch.setattr(INC, "read", lambda lst, **kw: {"incidents": []})
    (r,) = attention._heal_cant_fix_rows("Lab", [], time.time(), [])
    cause = r["cause"]
    assert len(cause.split()) <= attention.CAUSE_WORDS == 60, (len(cause.split()), cause)
    assert cause.startswith("verify failed: the port is still down"), cause
    assert "the rollback: restored" not in cause, "said once: rolled back and restored"
    assert "Where it stopped: the after-verify check" in cause and "…" in cause, cause
    assert "configuration. Where it stopped" in cause, "the dropped clause's sentence ends"
    assert cause.endswith("… The AI analysis below is advisory: a person decides."), cause


def test_needs_attention_draws_review_the_fix_and_the_card_it_opens(app_client, measured,
                                                                    monkeypatch):
    from modules import attention, csp

    d = proposed()
    monkeypatch.setattr(attention, "SOURCES", [attention.heal_source])
    r = app_client.get("/v2/attention")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
    # Premise corrected (C3731, the operator, 2026-11-15: "Needs attention draws it as ONE row
    # with that title and its one action"): the row leads with its incident's title, the
    # proposal said beneath it.
    assert "edge-b: OSPF router-id changed outside Mercury" in html
    assert "Mercury proposes a fix" in html
    # Review the fix… jumps to the card's slot, naming its opener (tests/test_next_steps_act.py's
    # OPENERS). Premise corrected (the operator, 2026-11-13; the GUI review's item 1, C3449:
    # opened, a row is a summary): the slot was read when the row opened; it is read when its
    # own disclosure opens, which Review the fix… does, on the line or in What to do. C3545
    # (the operator's rule of 2026-11-12): that disclosure is a modal anchored to the control,
    # its card read when it opens.
    # Premise corrected (C3492): the line's Review the fix… is `att-dup`, hidden while the row
    # is open, What to do drawing it then (one place at a time).
    opener = re.search(r'<button type="button" class="btn btn-small btn-outline att-dup" '
                       r'data-op="heal-proposal" data-next-acts="heal_proposal" '
                       r'data-modal-open="(att-prop-[^"]+)"[^>]*>Review the fix…</button>', html)
    assert opener, "Review the fix… on the row's line opens a modal"
    mid = opener.group(1)
    dialog = html.split(f'<dialog class="modal modal-wide" id="{mid}"', 1)[1].split("</dialog>")[0]
    assert (f'id="heal-prop-{d["id"]}" hx-get="{_base(d)}" '
            'hx-trigger="nmas:modal-open once from:closest dialog"') in dialog
    assert "Clears when a person approves it on its card" in html
    # Opened: the slot's own request draws the card, and reading it writes nothing.
    before = DS.read("Default")
    card = app_client.get(_base(d), headers=HX).get_data(as_text=True)
    assert f'id="heal-prop-{d["id"]}" data-holds-live="review"' in card
    assert DS.read("Default") == before, "opening the row writes nothing"


# ── The card ────────────────────────────────────────────────────────────────────────────────

def test_the_card_says_what_approving_sends_and_to_which_device(app_client, measured):
    from modules import csp
    from modules.heal import propose

    d = proposed()
    r, html = _card(app_client, d)
    assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
    v = propose.view("Default", d["id"])
    assert _hidden(html, "hash") == v["hash"]
    for line in v["program"]:
        assert line.strip() in html, line
    # C2817 (mock 1): the commands inline under Show the commands, the reset's prompt measured
    # where and when (the viewer's time, UTC on hover); what it affects with the measured
    # settle time; Approve, Decline and How does this work? (Check drift now left the card).
    cmds = html.split(">Show the commands</summary>")[1].split("</details>")[0]
    assert re.search(r'<span class="mono">clear ip ospf 1 process</span>, its prompt measured on '
                     r'edge-b at <time class="clock" datetime="2026-11-10T00:00:00Z" data-clock '
                     r'title="2026-11-10 00:00:00 UTC">\d\d:\d\d( \S+)?</time>', cmds), cmds
    assert "Every OSPF adjacency of process 1 on edge-b" in html
    assert f"back within about {v['reset']['settle_s']} s" in html
    assert "a reset cannot be undone" in html
    assert ">Approve and run on edge-b<" in html and ">Decline<" in html
    assert "Check drift now on edge-b" not in html
    assert 'data-holds-live="review"' in html
    assert f'hx-post="{_base(d)}/approve"' in html and f'hx-post="{_base(d)}/decline"' in html
    # What is confirmed is what is sent: pressed, Approve's form sends the hash drawn, and the
    # heal starts bound to exactly that hash.
    r = app_client.post(_base(d) + "/approve",
                        data={"hash": _hidden(html, "hash"), "reason": REASON}, headers=HX)
    try:
        assert r.status_code == 200
        (approval,) = app_client.started
        assert approval["hash"] == v["hash"] and approval["reset"]["command"] == \
            "clear ip ospf 1 process"
    finally:
        _release(d)


def test_in_dry_run_the_card_says_plainly_that_approving_sends(app_client, measured,
                                                              monkeypatch):
    """The operator, 2026-11-08 (decision 4): a proposal stays approvable in dry run, and its
    confirm says "this sends, although <network> is in dry run"; out of dry run it is not said."""
    from modules.heal import propose

    d = proposed()
    v = propose.view("Default", d["id"])
    assert v["dry_run"] is True and v["confirmable"]
    _r, html = _card(app_client, d)
    words = html.split("Watching only on Default (dry run):</strong>")
    assert len(words) == 2, "the dry-run warning is drawn once"
    assert words[1].split("</p>")[0] == (" Mercury sends nothing by itself. <strong>Approving "
                                         "this sends it.</strong>")
    # said before the control it is about
    assert "Approve and run on edge-b" not in words[0] and "Approve and run on edge-b" in words[1]
    monkeypatch.setattr("modules.heal.propose.Sources",
                        lambda net: FakeApproved(R8, mode=lambda got: dict(got, mode="auto")))
    _r, auto_html = _card(app_client, d)
    assert ">Approve and run on edge-b<" in auto_html and "is in dry run" not in auto_html
    monkeypatch.setattr("modules.heal.propose.Sources", lambda net: FakeApproved(R8))
    # What the warning says is what happens: pressed in dry run, Approve starts the heal.
    r = app_client.post(_base(d) + "/approve",
                        data={"hash": _hidden(html, "hash"), "reason": REASON}, headers=HX)
    try:
        assert r.status_code == 200, r.get_data(as_text=True)[:300]
        (approval,) = app_client.started
        assert approval["hash"] == v["hash"]
    finally:
        _release(d)


def test_the_record_says_the_decision_once(app_client, measured):
    """C2666's shot, 2026-12-18: For the record's The decision drew the decision's words, then
    the same proposal sentence again in brackets. `decide.said_of` builds the words as the
    cause followed by `outcome_words`, so a card that adds `outcome_words` wherever the two
    differ says it twice; it is added only when the words do not already hold it."""
    from modules.heal import propose

    d = proposed()
    v = propose.view("Default", d["id"])
    # The shape that repeated: the outcome is inside the words, which say more (the cause).
    assert v["outcome_words"] and v["outcome_words"] in v["words"] != v["outcome_words"]
    _r, html = _card(app_client, d)
    said = html.split("<dt>The decision</dt><dd>")[1].split("</dd>")[0]
    assert said.count(v["outcome_words"][:30]) == 1, said
    assert app_client.started == [] and [x["id"] for x in DS.proposals("Default")] == [d["id"]]


def test_an_unmeasured_reset_draws_approve_disabled_saying_why(app_client, unmeasured):
    d = proposed()
    _r, html = _card(app_client, d)
    assert "Not confirmable:</strong>" in html and "is not measured on IOS-XE" in html
    approve = html.split("Approve and run on edge-b")[0].rsplit("<button", 1)[1]
    assert " disabled " in approve and "is not measured" in approve
    assert "<span class=\"mono\">clear ip ospf 1 process</span>, not measured." in html
    # Sent anyway (as a script could), it is refused with nothing taken.
    r = app_client.post(_base(d) + "/approve",
                        data={"hash": _hidden(html, "hash"), "reason": REASON}, headers=HX)
    assert r.status_code == 409 and "is not measured" in r.get_data(as_text=True)
    assert app_client.started == [] and [x["id"] for x in DS.proposals("Default")] == [d["id"]]


def test_while_a_run_holds_its_device_the_cards_approve_is_disabled_naming_it(
        app_client, measured, monkeypatch):
    """C3093: the card read on its own drew Approve offered while another run held edge-b (the
    row's line showed the run, and the server refused at apply); it now reads the same held
    mark (`in_flight.mark_held`) and draws Approve disabled, the run named."""
    import time as _t
    from modules.nsot import device_ops
    d = proposed()
    monkeypatch.setattr(device_ops, "held", lambda network: [
        {"device": "edge-b", "operation": "deploy", "started": _t.time() - 60,
         "actor": "someone@example.com"}])
    _r, html = _card(app_client, d)
    approve = html.split("Approve and run on edge-b")[0].rsplit("<button", 1)[1]
    assert " disabled " in approve and "held by " in approve
    assert 'data-held="edge-b"' in html and "Approve is offered again when the run ends" in html
    monkeypatch.setattr(device_ops, "held", lambda network: [])
    _r, html = _card(app_client, d)
    approve = html.split("Approve and run on edge-b")[0].rsplit("<button", 1)[1]
    assert " disabled " not in approve and 'data-held="edge-b"' not in html, "free: offered"
    # Free, the Approve it offers again is pressed and starts the heal.
    r = app_client.post(_base(d) + "/approve",
                        data={"hash": _hidden(html, "hash"), "reason": REASON}, headers=HX)
    assert r.status_code == 200 and len(app_client.started) == 1


def test_a_proposal_no_longer_held_says_so_in_place(app_client):
    d = proposed()
    r = app_client.post(_base(d) + "/decline", data={"reason": "not during the lab"},
                        headers=HX)
    assert r.status_code == 200 and DS.proposals("Default") == []
    # Declined in another tab: Approve pressed on the card left open is refused, and the card
    # drawn again says who took it, its Approve not pressable.
    again = app_client.post(_base(d) + "/approve", data={"hash": "x", "reason": REASON},
                            headers=HX)
    html = again.get_data(as_text=True)
    assert again.status_code == 409 and "was taken by" in html and "is declined" in html
    approve = html.split("Approve and run on edge-b")[0].rsplit("<button", 1)[1]
    assert " disabled " in approve
    gone = app_client.get("/v2/network/Default/heal/proposal/hd-000000000000", headers=HX)
    assert gone.status_code == 404 and "Couldn't load the proposal:" in gone.get_data(
        as_text=True)
    assert app_client.started == []


# ── Approve ─────────────────────────────────────────────────────────────────────────────────

def test_approve_pressed_starts_the_heal_as_the_person_and_the_row_clears(app_client,
                                                                         measured):
    from tests.conftest import TEST_PERSON

    d = proposed()
    _r, html = _card(app_client, d)
    r = app_client.post(_base(d) + "/approve",
                        data={"hash": _hidden(html, "hash"), "reason": REASON}, headers=HX)
    out = r.get_data(as_text=True)
    try:
        assert r.status_code == 200, out
        # C2817 (rule 4): Mercury applies it, recorded as approved by the person; the job and
        # the hash are the record's, under "For the record" (C3856: no second disclosure).
        assert "<strong>You approved it.</strong> Mercury is applying it on edge-b now, " \
               "recorded as approved by you" in out
        assert "<details class=\"heal-record\"" not in out, "the record is no second disclosure"
        rec = out.split("<h3>For the record</h3>")[1]
        assert "j-1" in rec and "Approve and run" not in out
        # C4564: on the card approved, the fix's key is on hover of its words, never text
        # beside them.
        card_rec = html.split("<h3>For the record</h3>")[1]
        assert f'<dt>Fix</dt><dd><span title="{d["kind"]}">' in card_rec, card_rec[:1500]
        assert f'<span class="mono">{d["kind"]}</span>' not in card_rec
        assert "drift" in r.headers["X-NMAS-Invalidates"]
        (approval,) = app_client.started
        assert approval["by"] == TEST_PERSON and approval["reason"] == REASON
        assert DS.find("Default", d["id"])["taken"]["by"] == f"{TEST_PERSON}: approved"
        assert _rows() == [], "the row leaves once approved"
    finally:
        _release(d)


def test_approve_after_the_proposal_moved_is_refused_naming_both(app_client, measured,
                                                                 monkeypatch):
    from modules.heal import propose

    d = proposed()
    _r, html = _card(app_client, d)
    drawn = _hidden(html, "hash")
    # The proposal moves after the card was drawn: its hash is now another.
    monkeypatch.setattr(propose, "proposal_hash", lambda *a, **k: "0" * 16)
    r = app_client.post(_base(d) + "/approve", data={"hash": drawn, "reason": REASON},
                        headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 409
    assert f"confirmed {drawn}, now {'0' * 16}" in out and "nothing was taken or sent" in out
    assert f'value="{REASON}"' in out, "the reason typed is kept"
    assert _hidden(out, "hash") == "0" * 16, "the card is drawn again with the hash now"
    assert app_client.started == [] and len(_rows()) == 1, "nothing taken; the row stays"


def test_approve_without_a_reason_is_refused_with_nothing_taken(app_client, measured):
    d = proposed()
    _r, html = _card(app_client, d)
    r = app_client.post(_base(d) + "/approve", data={"hash": _hidden(html, "hash"),
                                                     "reason": "ok"}, headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 409 and "needs a reason of 3 words or more" in out
    assert app_client.started == [] and len(_rows()) == 1


@pytest.mark.real_identity
def test_a_caller_who_is_not_a_verified_person_is_refused_before_anything(app_client,
                                                                          measured):
    d = proposed()
    for path, data in (("/approve", {"hash": "x", "reason": REASON}),
                       ("/decline", {"reason": REASON})):
        r = app_client.post(_base(d) + path, data=data, headers=HX)
        assert r.status_code in (401, 403), (path, r.status_code)
    assert app_client.started == [] and len(_rows()) == 1


# ── Decline ─────────────────────────────────────────────────────────────────────────────────

def test_decline_pressed_is_recorded_as_the_person_and_the_row_clears(app_client):
    from tests.conftest import TEST_PERSON

    d = proposed()
    r = app_client.post(_base(d) + "/decline", data={"reason": "not during the lab"},
                        headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 200, out
    assert f"Declined:</strong> declined by {TEST_PERSON}: not during the lab" in out
    assert "Nothing was sent to edge-b" in out and "drift" in r.headers["X-NMAS-Invalidates"]
    (act,) = [x for x in SL.read("Default")["rows"] if x.get("row") == "act"]
    assert act["by"] == TEST_PERSON and act["outcome"] == "declined"
    assert DS.proposals("Default") == [] and _rows() == [] and app_client.started == []


def test_decline_says_its_incident_stays_open_while_its_cause_stands(app_client):
    """Ruling 18 (the operator, 2026-11-18: "Decline does not close an incident whose cause
    still stands"): the result and the button's hover said the decline closes the incident ("its
    incident is closed and a later check may propose again"; "Records your reason and closes the
    incident"), though it now stands, needing a person, until its cause is read gone."""
    d = proposed()
    card = app_client.get(_base(d), headers=HX).get_data(as_text=True)
    assert "closes the incident" not in card and "keeps the incident open" in card
    r = app_client.post(_base(d) + "/decline", data={"reason": "not during the lab"},
                        headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 200, out
    assert "its incident is closed" not in out and "a later check may propose again" not in out
    assert ("its incident stays open, needing a person, until what it would have fixed is "
            "gone") in out, out
    # The effect it says: the incident stands on the decline.
    from modules.heal import incidents as HI
    inc = next(i for i in HI.read("Default")["incidents"] if i["id"] == d["incident"])
    assert (inc["state"], inc["standing"]["outcome"]) == ("standing", "declined"), inc


def test_decline_without_a_reason_is_refused_in_place(app_client):
    d = proposed()
    r = app_client.post(_base(d) + "/decline", data={"reason": ""}, headers=HX)
    assert r.status_code == 409 and "needs a reason" in r.get_data(as_text=True)
    assert len(_rows()) == 1


# ── Enter in the reason field (C2472) ───────────────────────────────────────────────────────

def test_enter_in_the_reason_field_approves_nothing_and_approve_pressed_does(
        app_client, measured, monkeypatch):
    """C2472, in a real browser: on a confirmable card, a person types a reason and presses
    Enter (perhaps meaning to decline). Nothing is approved and the card keeps what was typed;
    pressing Approve then approves, once."""

    import time

    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A
    from modules import attention

    monkeypatch.setattr(attention, "SOURCES", [attention.heal_source])
    d = proposed()
    field = f"#heal-prop-{d['id']}-why"
    try:
        with browser.Served(A.app) as served, browser.Browser() as b:
            b.go(served.url("/v2/"))
            # Review the fix… on the row's line (C3545: its card in a modal, read as it opens).
            opener = "button[data-next-acts=heal_proposal][data-modal-open]"
            b.wait_for(f"return !!document.querySelector('{opener}')", 15)
            b.click(opener)
            b.wait_for(f"return !!document.querySelector('{field}')", 15)
            assert b.js(f"return !!document.querySelector('{field}').closest('dialog[open]')"), \
                "the card is drawn in the open modal"
            # Placed again once its card settled: inside the window.
            b.wait_for("var r = document.querySelector('dialog[open]').getBoundingClientRect();"
                       " return r.top >= 0 && r.bottom <= innerHeight", 10)
            approve =f"#heal-prop-{d['id']} button.btn-primary[data-op=heal-proposal]"
            assert b.js(f"return !document.querySelector('{approve}').disabled"), \
                "floor: the card is confirmable, so Approve is enabled"
            # Every request the page issues, and a mark a native submission (a navigation)
            # would wipe.
            b.js("window.__sent = []; window.__same_page = 1; document.body.addEventListener("
                 "'htmx:beforeRequest', function (e) { window.__sent.push("
                 "e.detail.requestConfig.verb + ' ' + e.detail.requestConfig.path); }); "
                 "return 1")
            b.type(field, REASON + "\ue007")                 # WebDriver's Enter key
            # Bounded: Enter's submission, if any, is issued at once; 3 s is far past it.
            until = time.monotonic() + 3
            while time.monotonic() < until and b.js(
                    "return window.__same_page === 1 && window.__sent.length === 0"):
                time.sleep(0.1)
            assert b.js("return window.__same_page === 1 ? window.__sent : 'navigated'") == [], \
                "Enter in the reason field submitted something"
            assert app_client.started == [], "Enter in the reason field approved"
            assert b.js(f"return document.querySelector('{field}').value") == REASON, \
                "the card keeps what was typed"
            b.click(approve)
            b.wait_for(f"return /You approved it/.test(document.querySelector("
                       f"'#heal-prop-{d['id']}').textContent)", 15)
            posts = [s for s in b.js("return window.__sent") if s.startswith("post ")]
            assert posts == [f"post {_base(d)}/approve"], posts    # then the panels re-fetch
        (approval,) = app_client.started
        assert approval["reason"] == REASON
    finally:
        _release(d)


# ── Withdrawn (C2470) ───────────────────────────────────────────────────────────────────────

def test_a_withdrawn_proposal_s_card_says_why_and_approve_is_refused(app_client, measured):
    from tests.test_heal_propose import R8_AGAIN, _Check, _dep, _pass

    d = proposed()
    _r, html = _card(app_client, d)
    drawn = _hidden(html, "hash")
    assert "If edge-b changes before you approve, the proposal is withdrawn and made again" in html
    _pass(d["epoch"] + 121, _Check(R8_AGAIN))
    r, html = _card(app_client, d)
    assert r.status_code == 200
    assert "Withdrawn, no longer waiting:</strong> edge-b changed since it was proposed" in html
    assert d["departure"] in html and _dep(R8_AGAIN) in html, "both departures named"
    assert "Approve and run" not in html and _rows() == []
    r = app_client.post(_base(d) + "/approve", data={"hash": drawn, "reason": REASON},
                        headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 409 and "Not done:</strong> not approved: the proposal you " \
        f"confirmed ({drawn}" in out and "is no longer waiting" in out
    assert app_client.started == []


# ── The halted row and Lift the halt (C2471) ────────────────────────────────────────────────

def _halt(guard=14, device="edge-b"):
    return DS.halt("Default", guard=guard, name="a rolled-back heal",
                   words=f"the heal of {device} (hd-1) was rolled back: verify failed",
                   operands={"decision": "hd-1", "device": device})


def _halted_rows():
    from modules import attention

    return [r for r in attention.heal_source()["rows"] if r["kind"] == "halted"]


def _lift_url(h):
    return f"/v2/network/Default/heal/halt/{h['id']}/lift"


def test_a_halt_is_one_critical_row_naming_its_guard_and_how_it_clears(app_client):
    from modules.attention import CLEARS, ROW_KINDS

    assert _halted_rows() == [], "no halt, no row"
    h = _halt()
    (r,) = _halted_rows()
    assert r["level"] == "danger" and r["devices"] == ["edge-b"]
    assert r["what"] == "Self-healing halted on Default: a rolled-back heal"
    assert "Guard 14, a rolled-back heal: the heal of edge-b (hd-1) was rolled back" in r["cause"]
    assert r["action"]["open"] == "heal_halt" and r["action"]["halt"] == h["id"]
    assert ("heal", "halted") in ROW_KINDS
    assert r["clears"]["when"] == CLEARS[("heal", "halted")][1]


def test_needs_attention_draws_lift_the_halt_with_its_reason_outside_any_form(app_client,
                                                                             monkeypatch):
    from modules import attention, csp

    h = _halt()
    monkeypatch.setattr(attention, "SOURCES", [attention.heal_source])
    r = app_client.get("/v2/attention")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
    assert "Self-healing halted on Default: a rolled-back heal" in html
    # C3545 (the operator's rule of 2026-11-12): Lift the halt… opens its card in a modal
    # anchored to it.
    opener = re.search(r'data-next-acts="heal_halt" data-modal-open="([^"]+)"[^>]*>'
                       r'Lift the halt…</button>', html)
    assert opener, "Lift the halt… on the row's line opens a modal"
    dialog = html.split(f'id="{opener.group(1)}"', 1)[1].split("</dialog>", 1)[0]
    assert f'<div class="heal-halt" id="heal-halt-{h["id"]}"' in dialog
    card = html.split(f'<div class="heal-halt" id="heal-halt-{h["id"]}"')[1].split(
        "</div>\n</div>")[0]
    assert "data-holds-live" not in card, "drawn by the list, it holds no redraw"
    assert f'<input id="heal-halt-{h["id"]}-why" name="reason" type="text"' in card
    # C2472: no form owns the reason, so Enter in it submits nothing; the button sends it.
    assert "<form" not in card
    assert (f'hx-post="{_lift_url(h)}" hx-include="#heal-halt-{h["id"]}-why"' in card)
    assert ">Lift the halt<" in card and "Lifting…" in card and 'hx-disabled-elt="this"' in card
    # C3489: the second link says what it opens (a halt has no incident page).
    assert "Edit edge-b's intent…" in card and "Open edge-b's History</a>" in card
    assert "Open the incident" not in card
    assert "Clears when a person lifts the halt on this item with a reason" in html
    # Pressed as drawn: the button posts its own URL with the included field, and it lifts.
    url = re.search(r'hx-post="([^"]+)" hx-include="#heal-halt-', card).group(1)
    r = app_client.post(url, data={"reason": "the statement is now in intent"}, headers=HX)
    assert r.status_code == 200 and "Lifted by you:" in r.get_data(as_text=True)
    assert DS.halted("Default") == {}


def test_a_rolled_back_heal_draws_no_lift_the_halt_row(app_client):
    """C3965 (the operator's decision 5, 2026-11-18): since 70e89a47 nothing halts, so a heal
    rolled back writes no halt and Needs attention draws no danger "Lift the halt" row for it;
    the rollback stays in the heal's record."""
    rec = DS.record("Default", {"outcome": "heal", "device": "edge-b"}, 1000.0)
    DS.applied("Default", rec["id"], "rolled_back", by="the apply", words="verify failed",
               now=1100.0)
    assert DS.halted("Default") == {}
    assert _halted_rows() == []
    assert DS.find("Default", rec["id"])["applied"]["outcome"] == "rolled_back"


def test_lift_pressed_is_recorded_as_the_person_and_the_row_clears(app_client):
    from tests.conftest import TEST_PERSON

    h = _halt()
    r = app_client.post(_lift_url(h), data={"reason": "the statement is now in intent"},
                        headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 200, out
    assert "Lifted by you:</strong> self-healing on Default runs again" in out
    assert "the statement is now in intent" in out and 'data-holds-live="review"' in out
    assert "drift" in r.headers["X-NMAS-Invalidates"]
    assert DS.halted("Default") == {} and _halted_rows() == []
    assert DS.halt_row("Default", h["id"])["lifted"]["by"] == TEST_PERSON


def test_c2498_the_halt_and_its_lift_are_rows_on_history(app_client):
    """C2498: a halt and its lift are readable later on History's Timeline, under their own
    kind filter: the guard that halted and why, the person who lifted it and their reason; a
    device's History draws none."""
    from html import unescape
    from types import SimpleNamespace

    from modules import history_sources as HS

    h = _halt()
    r = app_client.post(_lift_url(h), data={"reason": "the statement is now in intent"},
                        headers=HX)
    assert r.status_code == 200
    ctx = {"ref": SimpleNamespace(name="Default"), "device": "", "limit": 50, "since": None,
           "until": None}
    got = HS.heal_halts(ctx)
    assert [e["kind"] for e in got["events"]] == ["heal_halt", "heal_halt"], got
    lifted, halted = got["events"]
    assert halted["what"].startswith(f"Self-healing halted by guard {h['guard']}"), halted
    assert lifted["what"].startswith(f"Self-healing's halt lifted (guard {h['guard']}"), lifted
    assert lifted["detail"] == "the statement is now in intent" and lifted["who"]
    assert HS.heal_halts(dict(ctx, device="edge-b"))["events"] == []
    page = app_client.get("/v2/history?list=Default&since=all&kind=heal_halts")
    html = unescape(page.get_data(as_text=True))
    assert page.status_code == 200
    assert "Self-healing's halt lifted" in html and "the statement is now in intent" in html


def test_lift_without_a_reason_is_refused_in_place_keeping_what_was_typed(app_client):
    h = _halt()
    r = app_client.post(_lift_url(h), data={"reason": "ok then"}, headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 409
    assert "Not lifted:</strong> a halt is lifted with a reason of 3 words or more" in out
    assert 'value="ok then"' in out and "Guard 14, a rolled-back heal" in out
    assert DS.halted("Default")["id"] == h["id"] and len(_halted_rows()) == 1


def test_lift_of_a_halt_not_in_force_names_both_and_who_lifted_it(app_client):
    from tests.conftest import TEST_PERSON

    h = _halt()
    app_client.post(_lift_url(h), data={"reason": "the statement is now in intent"},
                    headers=HX)
    r = app_client.post(_lift_url(h), data={"reason": "lifting it again now"}, headers=HX)
    out = r.get_data(as_text=True)
    assert r.status_code == 409
    assert f"the halt in force is none, not {h['id']} (lifted by {TEST_PERSON}" in out
    r = app_client.post("/v2/network/Default/heal/halt/hh-000000000000/lift",
                        data={"reason": "the wrong one entirely"})
    assert r.status_code == 409 and r.get_json()["error"].startswith(
        "the halt in force is none, not hh-000000000000")


@pytest.mark.real_identity
def test_a_caller_who_is_not_a_verified_person_cannot_lift(app_client):
    h = _halt()
    r = app_client.post(_lift_url(h), data={"reason": "the statement is now in intent"},
                        headers=HX)
    assert r.status_code in (401, 403), r.status_code
    assert DS.halted("Default")["id"] == h["id"]


def test_lift_refuses_a_request_that_is_not_a_person_s(lab):
    h = _halt()
    with pytest.raises(DS.NotAPerson, match="actor svc, verified token"):
        DS.lift("Default", h["id"], by="svc", actor_verified="token", person=False,
                reason="the statement is now in intent")
    assert DS.halted("Default")["id"] == h["id"]


def test_the_kill_switch_is_a_halted_row_whose_way_out_is_resume(app_client, monkeypatch):
    from modules.heal import policy

    monkeypatch.setattr(policy, "stopped", lambda: {
        "stopped": True, "state": "ok", "by": "op@example.com", "at": "2026-11-04T00:00:00Z",
        "why": "", "words": "self-healing is stopped everywhere by op@example.com"})
    (r,) = _halted_rows()
    assert r["what"] == ("Self-healing is stopped everywhere: the installation's kill switch, "
                         "by op@example.com")
    assert r["action"]["href"] == "/v2/settings/network/Default?tab=heal"
    assert "Resume self-healing…" in r["action"]["label"] and "open" not in r["action"]


# ── Registered ──────────────────────────────────────────────────────────────────────────────

def test_the_routes_are_the_apps_and_gated_as_declared():
    import app as A

    from modules.route_gates import GATES

    rules = {r.endpoint: r for r in A.app.url_map.iter_rules()
             if r.endpoint.startswith("heal_proposal_v2.")}
    assert set(rules) == {"heal_proposal_v2.proposal", "heal_proposal_v2.approve",
                          "heal_proposal_v2.decline", "heal_proposal_v2.lift",
                          "heal_proposal_v2.mark", "heal_proposal_v2.change_record_md"}
    # C2773: the change record's download is a read, GET only, and so in no gate's table.
    assert rules["heal_proposal_v2.change_record_md"].methods - {"HEAD", "OPTIONS"} == {"GET"}
    assert "heal_proposal_v2.change_record_md" not in GATES
    assert GATES["heal_proposal_v2.approve"].kind == "confirm"
    assert GATES["heal_proposal_v2.decline"].kind == "configure"
    assert GATES["heal_proposal_v2.lift"].kind == "configure"
