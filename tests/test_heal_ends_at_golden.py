"""A read at a golden that departs from intent proves nothing (the correctness review's G4-D3
and D6, C3966; `modules/heal/triggers.py` `clean_ended`, `modules/heal/act.py`
`golden_not_proof`, `modules/heal/decide.py`).

Since C3909 a golden departing from its committed intent holds nothing: the decision stands
the incident on a can't-fix ("the golden departs from its committed intent ... the AI
investigates"). A drift run that then reads the device at that golden reads it at a state
that is not its intent, so it ends nothing, as Mercury's confirmation read already judges it
("a read at it proves nothing"); and a decision settled at such a golden never says the
golden matches its intent.

No device, no network, a fake clock; the decision's sources are tests/test_heal_decide.py's
`Fake`, the fold's world tests/test_heal_triggers.py's.
"""
import time

import pytest

import tests.test_heal_standing as HS

from tests.test_heal_analysis import ai  # noqa: F401 (the fixture)
from tests.test_heal_decide import DC, DS, GOLDEN, I, settle
from tests.test_heal_decide import Fake, lab  # noqa: F401 (the fixture `fold` builds on)
from tests.test_heal_policy import T0, iso
from tests.test_heal_standing import R8, change, decide, fold, golden_now, the  # noqa: F401
from tests.test_heal_standing import adj, alerted, pass_at, read_as
from tests.test_heal_triggers import T
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture `lab` builds on)


def _clean_read(at):
    return T.after_drift_record("Default", {"triggered_by": "scheduled", "drifted_devices": [],
                                            "clean_devices": [{"hostname": "core-b",
                                                               "read_at": at}]}, now=at + 1)


def test_departing_golden_cant_fix_not_ended_by_clean_read(fold, monkeypatch):  # noqa: F811
    change("core-b", T0)
    d = decide("core-b", R8, T0 + 150, state="departs")
    assert d["outcome"] == "cant_fix", d
    s = the("core-b")["standing"]
    assert (s["on"], s["guard"]) == ("departure", None) and s["departure"]
    golden_now(monkeypatch, "departs")
    got = _clean_read(T0 + 3600)
    assert got.get("ended", []) == [], got
    inc = the("core-b")
    assert inc["state"] == "standing" and inc["standing"]["decision"] == d["decision"]


def test_an_at_golden_decision_says_a_departing_golden_departs(lab):  # noqa: F811
    inc = settle(GOLDEN, how="at_golden")
    d = DC.decide_one("Default", inc, now=T0, sources=Fake(GOLDEN, state="departs"))
    # C3910, the operator's ruling 0 (2026-11-18): a departing golden is a Tier 3 can't-fix,
    # never "nothing to heal" (`test_at_a_departing_golden_with_no_symptom_...` below).
    assert d["outcome"] == "cant_fix", d
    assert "matches its intent" not in d["words"], d["words"]
    assert "differs from its intent" in d["words"], d["words"]


@pytest.mark.parametrize("state", ["departs", "unknown"])
def test_at_a_departing_golden_with_no_symptom_is_a_tier_3_cant_fix_never_closed(
        lab, state):  # noqa: F811
    """C3910 (the operator, 2026-11-17: "a device at a golden that departs from intent is a
    departure ... never 'nothing to heal'"; the operator's ruling 0, 2026-11-18: "Keep the
    interim (c)", a departing golden is a Tier 3 can't-fix and the AI investigates): an
    incident settled at its golden, that golden departing from committed intent (or its
    intent state unknown: no read at it proves the approved state, `act.golden_not_proof`),
    no symptom, is decided a can't-fix of Tier 3 naming the departure, as the departing golden
    with a departure is, and stays open on it: never closed as nothing to heal. Nothing is
    restored (the restore to intent is C4093's build)."""
    settle(GOLDEN, how="at_golden", claim=False)
    (ran,) = DC.run("Default", now=T0, sources=Fake(GOLDEN, state=state))["decided"]
    d = DS.find("Default", ran["decision"])
    assert (d["outcome"], d["tier"], d["guard"], d["program"]) == ("cant_fix", 3, None, []), d
    assert "nothing to heal" not in d["words"], d["words"]
    assert "differs from its intent" in d["words"], d["words"]
    assert "the AI investigates" in d["words"], d["words"]
    (inc,) = [i for i in I.read("Default")["incidents"] if i["id"] == d["incident"]]
    assert inc["state"] == "standing", inc
    assert inc["standing"]["outcome"] == "cant_fix", inc["standing"]


def test_at_a_departing_golden_a_symptom_cleared_by_itself_is_still_a_cant_fix(lab):  # noqa: F811
    """C3910's same branch: every symptom read gone leaves the device at a golden that departs
    from intent, which is a departure, so the decision is the interim's can't-fix, never
    "nothing to heal: every symptom ... has cleared by itself". At a golden AT its intent the
    same read is nothing to heal (tests/test_heal_decide.py's
    `test_a_symptom_that_cleared_by_itself_is_nothing_to_heal`)."""
    trig = [{"kind": "adjacency", "key": "adj:1", "epoch": T0 - 900, "at": iso(T0 - 900),
             "source": "adjacencies", "words": "the adjacency is down"}]
    src = Fake(GOLDEN, state="departs")
    src.symptom_now = lambda device, triggers: "gone"
    inc = settle(GOLDEN, how="at_golden", triggers=trig)
    d = DC.decide_one("Default", inc, now=T0, sources=src)
    assert (d["outcome"], d["tier"]) == ("cant_fix", 3), d
    assert "nothing to heal" not in d["words"], d["words"]
    assert "differs from its intent" in d["words"], d["words"]


@pytest.mark.parametrize("state", ["departs", "unknown"])
@pytest.mark.parametrize("symptom", [True, False], ids=("link down", "no symptom"))
def test_a_departure_that_leaves_no_unit_at_a_departing_golden_is_a_cant_fix(
        lab, state, symptom):  # noqa: F811
    """The correctness review's MEDIUM-C (review-devicewrite-fixes-2.md), as it holds on this
    code: an incident settled on a departure (not at its golden), read at the decision with no
    unit Mercury would restore, its golden departing from intent (or unknown), was "nothing to
    heal: what differs is not from the approved state" and closed, with its link still down.
    It is the interim's can't-fix (ruling 0), as the same golden with a unit is
    (tests/test_heal_decide.py's `test_4_a_golden_that_departs_from_intent_n5`)."""
    trig = ([{"kind": "adjacency", "key": "adj:1", "epoch": T0 - 900, "at": iso(T0 - 900),
              "source": "adjacencies", "interface": "Gi0/1", "words": "Interface down"}]
            if symptom else None)
    src = Fake(GOLDEN, state=state)
    src.symptom_now = lambda device, triggers: "present"
    inc = settle(GOLDEN, how="persisted", triggers=trig)
    d = DC.decide_one("Default", inc, now=T0, sources=src)
    assert (d["outcome"], d["tier"], d["program"]) == ("cant_fix", 3, []), d
    assert "saved config differs from its committed intent" in d["words"], d["words"]
    assert "nothing to heal" not in d["words"], d["words"]


def _symptom_cant_fix_at(state):
    """A symptom can't-fix decided at edge-b's golden, that golden in *state* (its symptom not
    read since the drop, so Tier 3 standing ``on: symptom``: tests/test_heal_standing.py's
    `TestW5.standing_cant_fix`, its golden's state given)."""
    settle(GOLDEN, how="at_golden", triggers=[adj(time.time() - 60)], claim=False)
    src = Fake(GOLDEN, state=state)
    src.symptom_now = lambda device, triggers: "stale"
    (d,) = DC.run("Default", now=T0, sources=src)["decided"]
    assert d["outcome"] == "cant_fix", d
    inc = I.read("Default")["incidents"][0]
    assert inc["state"] == "standing" and inc["standing"]["on"] == "symptom", inc
    return inc


@pytest.mark.parametrize("state", ["departs", "unknown"])
def test_the_detect_pass_ends_no_symptom_cant_fix_at_a_departing_golden(  # noqa: F811
        lab, monkeypatch, state):
    """C4109 (ruling 0, the operator, 2026-11-18: "Keep the interim (c)"; C3910's class on the
    detect pass): a symptom can't-fix at a golden departing from intent (or unknown) whose
    symptom then reads gone leaves the device at that golden, which is a departure, so the
    incident stays the interim's Tier 3 can't-fix. `detect._standing` closed it "nothing to
    heal: every symptom ... cleared by itself ... is at its golden", never asking
    `act.golden_not_proof` as `triggers.clean_ended` does. At a golden at its intent it ends
    as before (tests/test_heal_standing.py's `TestW5`)."""
    inc = _symptom_cant_fix_at(state)
    golden_now(monkeypatch, state)
    got = pass_at(T0 + 62, read_as("clean"), symptom=lambda d, tr: "gone")
    assert got["cleared"] == [], got["cleared"]
    now = I.read("Default")["incidents"][0]
    assert now["state"] == "standing" and now["standing"]["decision"] == \
        inc["standing"]["decision"], now
    golden_now(monkeypatch, "at_intent")
    got = pass_at(T0 + 63, read_as("clean"), symptom=lambda d, tr: "gone")
    assert [c["incident"] for c in got["cleared"]] == [inc["id"]], got["cleared"]


@pytest.mark.parametrize("state", ["departs", "unknown"])
def test_the_notice_ends_no_symptom_cant_fix_at_a_departing_golden(  # noqa: F811
        ai, monkeypatch, state):
    """C4109's second close: the can't-fix notice's, when Mercury's diagnosis reads the symptom
    gone and it stays quiet (`heal_notice._cleared`): at a golden departing from intent (or
    unknown) it ends nothing, and the can't-fix is told as any standing one is."""
    from modules import heal_notice
    from modules.ai import heal_analysis as HA

    inc = _symptom_cant_fix_at(state)
    golden_now(monkeypatch, state)
    monkeypatch.setattr(HA, "analyse", lambda *a, **k: {})
    events = []
    got = heal_notice.notice(
        "Default", inc["id"], deliver=lambda n, e: events.append(e) or {"ok": True},
        wait_s=5, now=T0 + 1, diagnose=HS.TestW5().diagnosis(monkeypatch), diagnosis_wait_s=5,
        quiet_wait=lambda s: None, symptom=lambda device, triggers: "gone")
    assert not got.get("cleared"), got.get("cleared")
    assert I.read("Default")["incidents"][0]["state"] == "standing"
    assert [e["event"] for e in events] == ["cant_fix"], events


def _spy_scripts(monkeypatch):
    """`saved_plans.fire_matching` stood in: the ids of the incidents it was asked to fire on."""
    from modules.nsot import saved_plans
    fired = []
    monkeypatch.setattr(saved_plans, "fire_matching", lambda network, found, **kw: fired.append(
        (found.get("incident") or {}).get("id") or found.get("id")) or [])
    return fired


@pytest.mark.parametrize("state", ["departs", "unknown"])
def test_the_interim_only_stands_and_gives_r1_its_start(lab, monkeypatch, state):  # noqa: F811
    """C4207 (the operator's ruling of 2026-11-23: "the interim's can't-fix only stands and
    gives R1 its start"): the decision job fires no saved script on it, no Alert notice is due
    for it (so no diagnosis action, team message or analysis call), and R1's own start on it
    fires none either; R1 still lists it. The review's 0-A probe: at ed71eb35 `fire_matching`
    was called on all three new interim cases."""
    from modules import heal_notice, incident_page
    from modules.fixit import auto as R1

    fired = _spy_scripts(monkeypatch)
    settle(GOLDEN, how="at_golden", claim=False)
    (ran,) = DC.run("Default", now=T0, sources=Fake(GOLDEN, state=state))["decided"]
    assert ran["outcome"] == "cant_fix", ran
    assert fired == [], fired
    assert [e["incident"] for e in heal_notice.due("Default", now=T0 + 1)] == []
    key = R1.key_of("decision", ran["incident"])
    assert key in [f["key"] for f in R1.failures("Default")["failures"]]
    assert R1.fires_no_scripts(incident_page.resolve("Default", ran["incident"]), key)


@pytest.mark.parametrize("state", ["departs", "unknown"])
def test_a_symptom_cant_fix_still_fires_and_is_told(lab, monkeypatch, state):  # noqa: F811
    """The control for the interim's test above: a symptom can't-fix (not the interim) fires its
    saved scripts, is due an Alert notice, and R1's start on it fires them, as before."""
    from modules import heal_notice, incident_page
    from modules.fixit import auto as R1

    fired = _spy_scripts(monkeypatch)
    inc = _symptom_cant_fix_at(state)
    assert fired == [inc["id"]], fired
    assert [e["incident"] for e in heal_notice.due("Default", now=T0 + 1)] == [inc["id"]]
    assert not R1.fires_no_scripts(incident_page.resolve("Default", inc["id"]),
                                   R1.key_of("decision", inc["id"]))


@pytest.mark.parametrize("kind", ["decision", "retry", "act", "held", "run"])
def test_no_failure_of_an_interim_incident_fires_a_script(lab, kind):  # noqa: F811
    """C4207's review, H1 and M1: R1's start on ANY failure of an incident standing on the
    interim's can't-fix fires no saved script (a ``retry:`` key fired them: a script's save
    re-decided the interim, its retry failed, and R1's start on the retry fired the script)."""
    from modules import incident_page
    from modules.fixit import auto as R1

    settle(GOLDEN, how="at_golden", claim=False)
    (ran,) = DC.run("Default", now=T0, sources=Fake(GOLDEN, state="departs"))["decided"]
    found = incident_page.resolve("Default", ran["incident"])
    assert R1.fires_no_scripts(found, R1.key_of(kind, "x-1")), kind


def test_an_unreadable_step_log_reads_the_interim_from_the_decisions(lab):  # noqa: F811
    """C4207's reviews, L1, N1 and N2: the newest decision in the decision store (written
    first) says whether the incident stands on the interim, over a step-log entry a failed row
    write left stale; the entry answers only where the store holds none; and where neither
    store could be read, it answers yes, so nothing fires on what could not be read."""
    from modules.heal import decide

    assert decide.is_interim({"entry": {}, "decisions": [{"outcome": "cant_fix"},
                                                         {"outcome": "cant_fix", "interim": True}]})
    assert not decide.is_interim({"entry": {}, "decisions": [
        {"outcome": "cant_fix", "interim": True}, {"outcome": "cant_fix"}]})
    # N1: the entry's row for the interim failed to write; the store's newest decision governs.
    assert decide.is_interim({"entry": {"interim": False},
                              "decisions": [{"outcome": "cant_fix", "interim": True}]})
    assert decide.is_interim({"entry": {"interim": True}, "decisions": []})
    # N2: neither store answered.
    assert decide.is_interim({"entry": {}, "decisions": [], "unreadable": ["the step log"]})
    assert not decide.is_interim({"entry": {}, "decisions": [], "unreadable": []})


@pytest.mark.parametrize("state", ["departs", "unknown"])
def test_a_scripts_save_neither_counts_nor_sends_back_the_interim(lab, state):  # noqa: F811
    """C4207's review, M2: Save's "runs on" line and the script-saved retry read one selection
    (`retry._selected`); an incident standing on the interim's can't-fix is in neither, since no
    saved script runs on it. Its problem's own match is asked, so only the interim mark keeps
    it out."""
    from modules import incident_page
    from modules import problem as P
    from modules.heal import retry

    settle(GOLDEN, how="at_golden", claim=False)
    (ran,) = DC.run("Default", now=T0, sources=Fake(GOLDEN, state=state))["decided"]
    found = incident_page.resolve("Default", ran["incident"])
    prob = P.classify(found)
    assert prob.condition, prob
    got = retry.would_run("Default", {"condition": prob.condition}, now=T0 + 1)
    assert got["error"] == "" and got["incidents"] == [], got


# ── C4289: a decision taken while the device could not be read ──────────────────────────────

#: The standing record the outage of 2026-11-25 left on each of the twelve devices, as read on
#: the host (2026-11-27, s1's hi-08fa12d33834): decided can't-fix by the grace (guard 8) while
#: the device could not be read, so it recorded no departure.
UNREADABLE_STANDING = {"decision": "hd-4399b7aa42cc", "outcome": "cant_fix", "departure": "",
                       "guard": 8, "mode": "dry_run", "on": "departure",
                       "words": "At 03:27 UTC, the alert NMAS heartbeat missing: s1 fired on s1"}


def _unreadable_cant_fix(fold, at):  # noqa: F811
    """core-b's alert incident standing on the host's record (`UNREADABLE_STANDING`), decided
    at *at*."""
    assert alerted("core-b", T0)["incidents"][0]["action"] == "opened"
    iid = the("core-b")["id"]

    def stand(doc):
        inc = next(i for i in doc["incidents"] if i["id"] == iid)
        inc.update(state="standing", standing=dict(UNREADABLE_STANDING, at=iso(at), epoch=at))
    I._mutate("Default", stand)
    return iid


def test_the_grace_writes_the_unreadable_record(lab):  # noqa: F811
    """The record's shape comes from the decision itself: an incident the grace settled
    ``unreadable`` is decided can't-fix by guard 8 and stands ``on: departure`` with no
    departure, the shape the host held on all twelve (`incidents.unreadable_stand`)."""
    from modules.heal import incidents as INC
    settle(GOLDEN, how="unreadable", claim=False)
    (d,) = DC.run("Default", now=T0, sources=Fake(GOLDEN))["decided"]
    assert d["outcome"] == "cant_fix", d
    s = I.read("Default")["incidents"][0]["standing"]
    assert (s["on"], s["departure"], s["guard"]) == ("departure", "", 8), s
    assert INC.unreadable_stand(s) and not INC.ends_at_golden(s)


def test_an_unreadable_devices_cant_fix_ends_once_read_and_its_symptoms_gone(  # noqa: F811
        fold, monkeypatch):
    """C4289: a can't-fix the grace decided because the device could not be read stood
    forever (a clean read ended only a standing incident with a departure, and the symptom step
    only one ``on: symptom``). The drift run's read of it at its golden now stands it on its
    symptoms, and the detect pass ends it once every symptom reads gone."""
    iid = _unreadable_cant_fix(fold, T0 + 100)
    golden_now(monkeypatch, "at_intent")
    got = _clean_read(T0 + 3600)
    assert (got.get("ended") or []) == [], "the clean read alone ends nothing"
    inc = the("core-b")
    assert inc["state"] == "standing" and inc["standing"]["on"] == "symptom", inc["standing"]
    assert inc["standing"]["decision"] == UNREADABLE_STANDING["decision"]
    got = pass_at(T0 + 3660, read_as("clean"), symptom=lambda d, tr: "gone")
    assert [c["incident"] for c in got["cleared"]] == [iid], got["cleared"]


def test_an_unreadable_devices_cant_fix_with_a_symptom_still_there_stands(  # noqa: F811
        fold, monkeypatch):
    """The independent review's case: the device read again at its golden while its symptom
    (an adjacency, say) is still there: the incident stands, on its symptom, never closed."""
    iid = _unreadable_cant_fix(fold, T0 + 100)
    golden_now(monkeypatch, "at_intent")
    _clean_read(T0 + 3600)
    got = pass_at(T0 + 3660, read_as("clean"), symptom=lambda d, tr: "present")
    assert got["cleared"] == [], got["cleared"]
    inc = the("core-b")
    assert inc["id"] == iid and inc["state"] == "standing" and \
        inc["standing"]["on"] == "symptom", inc


def test_an_unreadable_devices_cant_fix_with_no_symptom_ends_at_the_clean_read(  # noqa: F811
        fold, monkeypatch):
    """C4290 (the second review of C4289's fix): an unreadable device's can't-fix holding no
    symptom to read (here a configuration change from outside Mercury, which names none, and no
    classified port) is ended by the drift run's read at its golden, its words saying what it
    stood on; stood on its symptoms instead, `detect._standing` would read "none" and keep it
    for ever."""
    change("core-b", T0)
    iid = the("core-b")["id"]

    def stand(doc):
        inc = next(i for i in doc["incidents"] if i["id"] == iid)
        inc.update(state="standing", standing=dict(UNREADABLE_STANDING, at=iso(T0 + 100),
                                                   epoch=T0 + 100))
    I._mutate("Default", stand)
    golden_now(monkeypatch, "at_intent")
    got = _clean_read(T0 + 3600)
    assert len(got.get("ended") or []) == 1, got
    inc = next(i for i in I.read("Default")["incidents"] if i["id"] == iid)
    assert inc["state"] == "closed", inc["state"]
    assert "that the device could not be read, no longer stands" in inc["closed_why"], \
        inc["closed_why"]


def test_an_unreadable_devices_unclassified_err_disable_is_never_ended_by_a_clean_read(  # noqa: F811
        fold, monkeypatch):
    """The third independent review's finding (bdff0c89): an err-disable line that arrived
    while the device could not be read, not classified yet, names a port whose state a clean
    configuration read says nothing about: the read stands it on its symptoms (where the port
    is judged on its device read once classified), never closes it."""
    got = I.sight("Default", "core-b", {
        "kind": "errdisable", "key": "errdisable:core-b:Gi0/1", "epoch": T0, "at": iso(T0),
        "source": "logs-tail", "interface": "GigabitEthernet0/1",
        "words": "%PM-4-ERR_DISABLE: bpduguard error detected on Gi0/1"}, now=T0)
    assert got["action"] == "opened", got
    iid = got["incident"]

    def stand(doc):
        inc = next(i for i in doc["incidents"] if i["id"] == iid)
        inc.update(state="standing", standing=dict(UNREADABLE_STANDING, at=iso(T0 + 100),
                                                   epoch=T0 + 100))
    I._mutate("Default", stand)
    golden_now(monkeypatch, "at_intent")
    assert (_clean_read(T0 + 3600).get("ended") or []) == [], "a port's state is not read"
    inc = the("core-b")
    assert inc["id"] == iid and inc["state"] == "standing" and \
        inc["standing"]["on"] == "symptom", inc["standing"]


def test_a_re_stand_leaves_a_record_decided_again_since_the_read(fold):  # noqa: F811
    """C4291: the re-stand compares, inside the store's lock, the decision the read was judged
    against: a record decided again since keeps its own standing."""
    from modules.heal import incidents as INC
    iid = _unreadable_cant_fix(fold, T0 + 100)
    assert INC.stand_on_symptoms("Default", iid, "a read", now=T0 + 200,
                                 decision="hd-not-this-one") == {}
    assert the("core-b")["standing"]["on"] == "departure"
    got = INC.stand_on_symptoms("Default", iid, "a read", now=T0 + 200,
                                decision=UNREADABLE_STANDING["decision"])
    assert got["standing"]["on"] == "symptom", got


def test_an_unreadable_devices_cant_fix_is_not_moved_by_a_read_before_it(fold, monkeypatch):  # noqa: F811
    """The same record, read clean BEFORE its decision: nothing moves (`clean_ended` keeps a
    read only when it came after the decision)."""
    _unreadable_cant_fix(fold, T0 + 5000)
    golden_now(monkeypatch, "at_intent")
    assert (_clean_read(T0 + 3600).get("ended") or []) == []
    inc = the("core-b")
    assert inc["state"] == "standing" and inc["standing"]["on"] == "departure"


def _unreadable_no_symptom(**extra):
    """core-b's configuration-change incident (no symptom to read) standing on the host's
    record (`UNREADABLE_STANDING`, with *extra*), decided at T0 + 100."""
    change("core-b", T0)
    iid = the("core-b")["id"]

    def stand(doc):
        inc = next(i for i in doc["incidents"] if i["id"] == iid)
        inc.update(state="standing", standing=dict(UNREADABLE_STANDING, at=iso(T0 + 100),
                                                   epoch=T0 + 100, **extra))
    I._mutate("Default", stand)
    return iid


def test_c4293_taking_a_standing_compares_its_decision_under_the_lock(fold):  # noqa: F811
    """C4293: `take_standing` compares the decision the read was judged against, inside the
    store's lock, as the re-stand does (C4291): a record decided again since is refused."""
    from modules.heal import incidents as INC
    iid = _unreadable_cant_fix(fold, T0 + 100)
    with pytest.raises(INC.Refused, match="decided again"):
        INC.take_standing("Default", iid, by="a read", now=T0 + 200, decision="hd-not-this-one")
    assert the("core-b")["state"] == "standing"
    got = INC.take_standing("Default", iid, by="a read", now=T0 + 200,
                            decision=UNREADABLE_STANDING["decision"])
    assert got["state"] == "claimed", got


def test_c4293_a_record_decided_again_during_the_read_is_not_ended(fold, monkeypatch):  # noqa: F811
    """The review's window: a re-decision landing while `golden_ends_nothing` reads the
    golden live. The clean read was judged against the old decision, so it ends nothing and
    the new decision stands."""
    from modules.heal import decide
    iid = _unreadable_no_symptom()
    golden_now(monkeypatch, "at_intent")
    real = decide.golden_ends_nothing

    def decided_again(network, device, sources=None):
        def redecide(doc):
            inc = next(i for i in doc["incidents"] if i["id"] == iid)
            inc["standing"] = dict(inc["standing"], decision="hd-decided-again")
        I._mutate("Default", redecide)
        return real(network, device, sources)
    monkeypatch.setattr("modules.heal.decide.golden_ends_nothing", decided_again)
    assert (_clean_read(T0 + 3600).get("ended") or []) == []
    inc = the("core-b")
    assert inc["state"] == "standing" and inc["standing"]["decision"] == "hd-decided-again", inc


def test_c4293_an_unreadable_record_whose_heal_was_unconfirmed_asks_for_proof(  # noqa: F811
        fold, monkeypatch):
    """`needs_proof` on the no-symptom branch: an unreadable record standing where a heal
    could not be confirmed asks for Mercury's confirmation read, never closes at the read."""
    asked = []
    monkeypatch.setattr("modules.heal.act.request_confirm",
                        lambda network, incident_id, why: asked.append(incident_id) or True)
    iid = _unreadable_no_symptom(unconfirmed=True)
    golden_now(monkeypatch, "at_intent")
    assert (_clean_read(T0 + 3600).get("ended") or []) == []
    assert asked == [iid]
    assert the("core-b")["state"] == "standing"


def test_c4293_an_unreadable_record_read_at_a_departing_golden_is_not_ended(  # noqa: F811
        fold, monkeypatch):
    """`golden_ends_nothing` on the no-symptom branch: a read at a golden departing from intent
    proves nothing, so the unreadable record stands."""
    _unreadable_no_symptom()
    golden_now(monkeypatch, "departs")
    assert (_clean_read(T0 + 3600).get("ended") or []) == []
    inc = the("core-b")
    assert inc["state"] == "standing" and inc["standing"]["on"] == "departure", inc
