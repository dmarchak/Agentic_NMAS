"""A heal closed at Fixed whose tail a restart cut short is reopened (the correctness review's
G4-D2; the operator, 2026-11-16: "A failed save/golden tail step reopens the incident";
`modules/heal/act.py` `reap_tails`, `reopen_on_tail`).

At Fixed the act closes its incident and runs the save, the full read, the golden and the
read again as its tail. When the process ends during the tail, the next pass's `reap_tails`
flags the tail as not finished. The incident must then stand again on ``tail_failed``, as a
tail that fails in the running job leaves it, so R1 sees it (`fixit.auto.failures` reads open
incidents only): a fix never saved is not shown as Fixed.

No device, no network; the decision's sources are tests/test_heal_decide.py's `Fake`.
"""
import time

from tests.test_heal_decide import DC, GOLDEN, I, ROUTE4, Fake, lab, settle  # noqa: F401
from tests.test_heal_policy import T0, auto
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture `lab` builds on)

NET = "Default"
RUNNING = GOLDEN + ROUTE4


def _healed_at_fixed():
    """edge-b's heal, decided in Auto, taken, applied healed and its incident closed at Fixed
    with its proof, and the first ``act`` row written with the tail ``running`` (as the act's
    `declare` leaves them), its tail begun past its bound."""
    from modules.heal import act, decisions, steplog

    auto(NET, now=T0 - 60, kinds=("added_line",))
    inc = settle(RUNNING, device="edge-b")
    made = DC.decide_one(NET, inc, now=T0, sources=Fake(RUNNING))
    made.pop("steps", None), made.pop("phase", None)
    d = decisions.record(NET, made, T0)
    assert d["outcome"] == "heal", d["words"]
    DC._act(NET, inc, d, T0)
    decisions.take(NET, d["id"], by="the act", now=T0)
    decisions.applied(NET, d["id"], "healed", by="the act", words="verified", now=T0)
    assert act.outcome_on_incident(NET, d, "healed", "verified",
                                   fixed=act.verified_of(d, [])) == "closed"
    tail = dict(act.tail_of("edge-b", "healed", [], [], running=True),
                began=time.time() - act.tail_bound() - 60)
    steplog.record_act(NET, d, {"outcome": "healed", "words": "verified", "steps": [],
                                "sent": True, "records": {"tail": tail}}, by="the act",
                       now=time.time())
    return inc["id"], d


def _of(inc_id):
    return next(i for i in I.read(NET)["incidents"] if i["id"] == inc_id)


def test_reaped_tail_reopens_incident(lab):  # noqa: F811
    from modules.fixit import auto as R1
    from modules.heal import act

    inc_id, d = _healed_at_fixed()
    assert _of(inc_id)["state"] == "closed" and _of(inc_id)["fixed"]["act"] == d["id"]
    assert act.reap_tails(NET) == [d["id"]]
    inc = _of(inc_id)
    assert inc["state"] == "standing", inc.get("closed_why")
    assert inc["standing"]["outcome"] == act.TAIL_FAILED and inc["standing"]["act"] is True
    assert "did not finish" in inc["standing"]["words"], inc["standing"]["words"]
    keys = [f["key"] for f in R1.failures(NET, open_ids={inc_id})["failures"]]
    assert any(k.startswith("tail:") for k in keys), keys


def test_a_tail_failure_on_a_device_in_another_open_incident_attaches_to_it(  # noqa: F811
        lab, monkeypatch):
    """Ruling 17 (the operator, 2026-11-18: "A tail failure on a device already in an open
    incident attaches to that incident"; the correctness review's G4-D7): `incidents.reopen`
    refused when the device was in another open incident (one open incident per device), and
    `reopen_on_tail` logged the refusal and returned, so the failure was only a flag: the
    closed incident stayed Fixed and R1 never saw the tail, its incident not open. It is kept
    on the open incident now, once, and R1's one reader lists it there as the tail failure it
    is."""
    from modules.fixit import auto as R1
    from modules.heal import act
    from tests.test_incident_page import CFG

    inc_id, d = _healed_at_fixed()
    other = I.sight(NET, "edge-b", dict(CFG, key="cfg:2", epoch=T0 + 30), now=T0 + 30)
    other_id = other["incident"]
    assert other_id != inc_id and _of(other_id)["state"] in R1.OPEN, _of(other_id)
    assert act.reap_tails(NET) == [d["id"]]
    assert act.reopen_on_tail(NET, d, {"state": "flagged", "flag": "again"}) == \
        f"attached to {other_id}"
    assert _of(inc_id)["state"] == "closed", "one open incident per device"
    tails = _of(other_id)["tails"]
    assert [(t["incident"], t["decision"]) for t in tails] == [(inc_id, d["id"])], tails
    assert "did not finish" in tails[0]["words"], tails
    got = R1.attached_tail_failures(_of(other_id))
    assert [(f["key"], f["kind"], f["incident"], f["outcome"]) for f in got] == [
        (R1.key_of("tail", d["id"]), "tail", other_id, act.TAIL_FAILED)], got
    # R1's one reader (`pending`), its page and troubleshooting reads stood in (this lab's
    # sighted incident has no device identity, so no troubleshooting record).
    from modules.fixit import incident as F
    monkeypatch.setattr("modules.incident_page.resolve", lambda network, iid: {
        "found": "page", "id": iid, "incident": _of(iid)})
    monkeypatch.setattr("modules.fixit.section.incident_of", lambda network, found: {
        "incident": F.Incident(NET, found["id"], "uid:edge-b", "edge-b", T0), "why": ""})
    monkeypatch.setattr(R1, "plan_failures", lambda network, inc: [])
    monkeypatch.setattr(R1, "capability_failures", lambda network, inc: [])
    pend = {i["id"]: i for i in R1.pending(NET)["incidents"]}
    assert [f["key"] for f in pend[other_id]["failures"]] == [R1.key_of("tail", d["id"])], pend


def test_an_attached_tail_keeps_its_step_its_time_and_where_it_went(lab):  # noqa: F811
    """C4112's M3c, M3d, M3e, M3j, M3k and M3l (the independent review of the close rulings,
    2026-11-18): ruling 17's attach is read on three records, and each field it writes is
    read by someone. The open incident's ``tails`` entry keeps the step that failed (R1's
    failure names it in words, `TAIL_STEP_WORDS`) and its time, and the open incident's
    ``updated_at`` moves with it (its list orders by it); the closed incident's
    ``tail_attached`` names where its failure went. R1's failure carries the open incident's
    device and the tail's own time, so the row is dated by when the tail failed. A save that
    failed, so its step is named, unlike a reaped tail's (it did not finish)."""
    from modules.fixit import auto as R1
    from modules.heal import act
    from tests.test_incident_page import CFG

    inc_id, d = _healed_at_fixed()
    other_id = I.sight(NET, "edge-b", dict(CFG, key="cfg:2", epoch=T0 + 30),
                       now=T0 + 30)["incident"]
    before = _of(other_id)["updated_at"]
    tail = {"state": "flagged", "flag": "the save failed",
            "steps": [{"step": "saved", "result": "failed"}]}
    assert act.reopen_on_tail(NET, d, tail) == f"attached to {other_id}"
    (kept,) = _of(other_id)["tails"]
    assert (kept["step"], kept["decision"]) == ("saved", d["id"]), kept
    assert kept["epoch"] > T0 and kept["at"], kept
    assert _of(other_id)["updated_at"] == kept["at"] != before, _of(other_id)
    moved = _of(inc_id)["tail_attached"]
    assert (moved["to"], moved["decision"]) == (other_id, d["id"]) and moved["at"], moved
    (got,) = R1.attached_tail_failures(_of(other_id))
    assert (got["step"], got["device"], got["epoch"], got["at"]) == (
        R1.TAIL_STEP_WORDS["saved"], "edge-b", kept["epoch"], kept["at"]), got
    # C4108: the open incident's own page says it, among what happened, as R1 reads it.
    from modules import incident_page
    said = [e["words"] for e in incident_page._events(_of(other_id), {}, [], [], "edge-b")]
    assert "edge-b: the save to startup failed after its heal, attached here (the save " \
           "failed)" in said, said


def test_c4115_an_open_incident_keeps_its_newest_tails_and_counts_them_all(lab):  # noqa: F811
    """C4115: the tails an open incident keeps attached are bounded (`TAILS_KEPT`), the newest
    kept and the count of every one beside them (``tails_seen``)."""
    from modules.heal import act
    from tests.test_incident_page import CFG

    inc_id, d = _healed_at_fixed()
    other_id = I.sight(NET, "edge-b", dict(CFG, key="cfg:2", epoch=T0 + 30),
                       now=T0 + 30)["incident"]
    old = [{"incident": f"hi-old{n}", "decision": f"d-old{n}", "device": "edge-b",
            "words": "a save failed", "step": "saved", "at": "", "epoch": T0 + n}
           for n in range(I.TAILS_KEPT)]

    def plant(doc):
        next(i for i in doc["incidents"] if i["id"] == other_id)["tails"] = list(old)
    I._mutate(NET, plant)
    tail = {"state": "flagged", "flag": "the save failed",
            "steps": [{"step": "saved", "result": "failed"}]}
    assert act.reopen_on_tail(NET, d, tail) == f"attached to {other_id}"
    got = _of(other_id)
    assert len(got["tails"]) == I.TAILS_KEPT, len(got["tails"])
    assert got["tails"][0]["decision"] == "d-old1" and got["tails"][-1]["decision"] == d["id"]
    assert got["tails_seen"] == I.TAILS_KEPT + 1
    # C4108: the page says the kept ones, and counts the one no longer kept.
    from modules import incident_page
    said = [e["words"] for e in incident_page._events(got, {}, [], [], "edge-b")]
    assert sum("failed after its heal, attached here" in w for w in said) == I.TAILS_KEPT
    assert f"1 earlier tail failure(s) attached; the newest {I.TAILS_KEPT} are kept" in said


def test_c4113_an_attached_tail_names_its_own_device(lab):  # noqa: F811
    """C4113: the tail's entry keeps its own device, so where its device is an attached
    member of an incident about another device, R1's failure names the tail's device, never
    the incident's main one."""
    from modules.fixit import auto as R1
    from modules.heal import act
    from tests.test_incident_page import CFG

    inc_id, d = _healed_at_fixed()
    other_id = I.sight(NET, "edge-b", dict(CFG, key="cfg:2", epoch=T0 + 30),
                       now=T0 + 30)["incident"]
    assert act.reopen_on_tail(NET, d, {"state": "flagged", "flag": "again"}) == \
        f"attached to {other_id}"
    (kept,) = _of(other_id)["tails"]
    assert kept["device"] == "edge-b", kept
    # The same entry on an incident whose main device is another (edge-b its member).
    (got,) = R1.attached_tail_failures(dict(_of(other_id), device="edge-a"))
    assert got["device"] == "edge-b", got


def _attached(monkeypatch):
    """`_healed_at_fixed`'s tail reaped while a second incident stands open on edge-b, so the
    failure is attached to it; its page and troubleshooting record stood in (this lab's
    sighted incident has no device identity). ``(closed id, decision, open id, record)``."""
    from modules.fixit import incident as F
    from modules.heal import act
    from tests.test_incident_page import CFG

    inc_id, d = _healed_at_fixed()
    other_id = I.sight(NET, "edge-b", dict(CFG, key="cfg:2", epoch=T0 + 30),
                       now=T0 + 30)["incident"]
    assert act.reap_tails(NET) == [d["id"]]
    assert _of(inc_id)["tail_attached"]["to"] == other_id, _of(inc_id)
    rec = F.Incident(NET, other_id, "uid:edge-b", "edge-b", T0)
    monkeypatch.setattr("modules.incident_page.resolve", lambda network, iid: {
        "found": "page", "id": iid, "incident": _of(iid)})
    monkeypatch.setattr("modules.fixit.section.incident_of", lambda network, found: {
        "incident": rec, "why": ""})
    return inc_id, d, other_id, rec


def test_r1_asks_the_ai_on_a_tail_failure_attached_to_an_open_incident(  # noqa: F811
        lab, monkeypatch):
    """Ruling 17 end to end (the device-write review of 67a1ce29, 3-A; C4110): R1's start on
    the attached ``tail:<decision>`` key is investigated on the open incident. Confirm-first
    (`act.confirm_before_ai`) resolved the decision's OWN incident, closed and healed, and said
    ``closed_already``: `_investigation` wrote a ``closed`` start line on the OPEN incident
    with the other incident's "healed" words, never asked the AI, spent the key, and so hid
    the open incident's Start. The AI is asked now, and no ``closed`` line is written."""
    from modules import heal_notice
    from modules.fixit import auto as R1
    from modules.fixit import incident as F

    inc_id, d, other_id, rec = _attached(monkeypatch)
    key = R1.key_of("tail", d["id"])
    asked = []

    def ask(found, inc):
        asked.append(found["id"])
        return {"state": "answered"}
    got = heal_notice._investigation(NET, other_id, key, ask, deliver=None, trigger="auto",
                                     scripts=False)
    assert asked == [other_id] and got == {"state": "answered"}, got
    closed = [ln for ln in F.read(rec)["lines"] if ln.get("state") == "closed"]
    assert closed == [], closed
    assert _of(inc_id)["state"] == "closed" and _of(other_id)["state"] in R1.OPEN


def test_r1_start_on_an_attached_tail_fires_no_saved_script(lab, monkeypatch):  # noqa: F811
    """C4208 (the operator's ruling of 2026-11-23: "no; an attached tail's R1 start fires no
    scripts first"): the automatic start (`scripts` True, `fixit_investigation`'s) on the
    attached ``tail:<decision>`` key asks the AI without firing the open incident's saved
    scripts; the review's 3-E probe had `fire_matching` called on the watching incident. The
    open incident's own failure still fires them first, as before."""
    from modules import heal_notice
    from modules.fixit import auto as R1

    inc_id, d, other_id, rec = _attached(monkeypatch)
    fired = []
    monkeypatch.setattr("modules.nsot.saved_plans.fire_matching",
                        lambda network, found, **kw: fired.append(found["id"]) or [])
    asked = []

    def ask(found, inc):
        asked.append(found["id"])
        return {"state": "answered"}
    got = heal_notice._investigation(NET, other_id, R1.key_of("tail", d["id"]), ask,
                                     deliver=None, trigger="auto")
    assert (fired, asked, got) == ([], [other_id], {"state": "answered"}), (fired, got)
    heal_notice._investigation(NET, other_id, R1.key_of("decision", other_id), ask,
                               deliver=None, trigger="auto")
    assert fired == [other_id], fired
