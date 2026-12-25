"""One incident's own page, its first slice (`modules/incident_page.py`,
`routes/incident_v2.py`, `templates/v2/incident.html`; the incident page's board, parts B, C
and F; the operator's design change of 2026-11-11: "each incident gets its own page"). Through
the real app, on the heal's lab (tests/test_heal_decide.py's: the real decision, and
tests/test_heal_act.py's and tests/test_heal_propose.py's real act over their fakes), every
incident planted by the heal modules' own writers. No device, no network.

- **The timeline, each time from its record:** detected is the first trigger's epoch, decided
  the decision's row, applied (and Fixed) the act's ``intent`` step, verified the act's
  ``record`` step with ``healed``, and TIME TO REPAIR verified minus detected in whole
  seconds. The expectations are read from the stores' own rows, never through the page's code.
- **A failed verify never reads "Fixed"** (the operator, 2026-11-11): a heal rolled back,
  partial, or with its symptom still there is "needs a person", its Fixed cell empty with its
  reason, its attempt "applied … · verify failed: …", its TIME TO REPAIR "not repaired: verify
  failed"; and a scan of the page finds no claim that it was fixed, for every outcome that is
  not a passed verify.
- **Who:** "by Mercury's self-healing · policy set by <display name>" only where the record
  shows the policy alone; a person's approval reads "… · approved by <display name>".
- **What Mercury has done** is THE stepper's five stages, the same stages its device's page
  draws for History's Open the card.
- **The five states** in their words, a fold's redirect, an unknown id, another kind of id, a
  record that cannot be read, and an incident past the ones kept.
- **The page:** no identity outside its collapsed record, the strict policy, the viewer
  through `identity.viewer()`, a read that writes nothing and reaches nothing but the
  network's own stores (the page-speed rule), and one place per incident: History's heal rows
  and Needs attention's heal rows link it.
- **The operator's test of the page, 2026-11-13:** a drill's incident says Drill (beside its
  state and beside its Needs attention link, its fd- id on hover, keyed on the record's tag); a
  fixed incident ends at its verify, never at the act's start its store kept as the close; the
  Fixing stage holds the whole apply and names the BGP hold the deploy's verify waited out (on
  r3's real captures, through the real pipeline's watch); TIME TO REPAIR and Done say one
  duration, from the same two records, in one format; a sub-mode's exit is no line.
"""
import calendar
import json
import os
import re
import time
from html import unescape

import pytest

from modules import incident_page as IP
from modules import run_stepper as RS
from tests import people_drawn
from tests.conftest import TEST_PERSON
from tests.test_bgp_hold_watch import _summary
from tests.test_bgp_hold_watch import world  # noqa: F401  (the fixture `bgp_watch` builds on)
from tests.test_heal_act import ADJ, SETTER, FakeAct, acted, acts_with
from tests.test_heal_analysis import ACL_RUNNING
from tests.test_heal_decide import GOLDEN, ROUTE4, Fake, acl_unmeasured, settle
from tests.test_heal_decide import lab  # noqa: F401  (the fixture, named by each test below)
from tests.test_heal_policy import T0, auto, iso
from tests.test_heal_propose import PERSON, R8, WHO, FakeApproved, proposed, run_approved
from tests.test_heal_propose import measured  # noqa: F401  (a fixture)
from tests.test_heal_triggers import _Lazy
from tests.test_sdn_connections import networks  # noqa: F401  (the fixture `lab` builds on)

A, DC, DS, I, P, SL = (_Lazy("act"), _Lazy("decide"), _Lazy("decisions"), _Lazy("incidents"),
                       _Lazy("propose"), _Lazy("steplog"))
NET = "Default"
EDGE = {"hostname": "edge-b", "ip": "192.0.2.6", "device_type": "cisco_xe"}
#: The configuration change that opens each planted incident: its receive time carries a
#: fraction of a second, as a log line's does, so "whole seconds" is something the page does.
DETECTED = T0 - 1000.6
CFG = {"kind": "config_change", "key": "cfg:1", "epoch": DETECTED, "at": iso(DETECTED),
       "source": "logs-tail", "attribution": {"by": "outside"},
       "person": {"user": "alice", "words": "the line names the account alice on vty0"},
       "words": "SYS-5-CONFIG_I on edge-b: from outside Mercury; the line names the account "
                "alice on vty0"}


@pytest.fixture(autouse=True)
def no_host_addresses(monkeypatch):
    monkeypatch.setattr("modules.nsot.removal.host_addresses", lambda: ["192.0.2.60"])


@pytest.fixture
def client(lab, monkeypatch):  # noqa: F811
    """The heal's lab behind the real app, edge-b on its network's pages."""
    import app as APP

    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [dict(EDGE)])
    monkeypatch.setattr("modules.integration_groups.network_names", lambda: [NET])
    APP.app.config["TESTING"] = True
    return APP.app.test_client()


# ── The planted incidents, each by the heal modules' own writers ───────────────────────────

class Ticking:
    """An act's clock while an incident is planted: each reading 7 s after the last, from
    just after the decision. The act stamps each step from the wall clock, so a test's steps
    would share one second and no check could tell the intent step's time from the record
    step's; with this, every step's time is its own. Everything else is the real `time`."""

    def __init__(self, start=T0 + 5):
        self.now = float(start)

    def time(self):
        self.now += 7.0
        return self.now

    def __getattr__(self, name):
        return getattr(time, name)


def heal(running=GOLDEN + ROUTE4, *, triggers=None, **kw):
    """One incident decided by the real decision's pass in Auto (its decision and its steps
    recorded) and acted on by the real act over its fakes: ``(incident id, the act's
    answer)``. *kw* is the act's fake (``post``, ``recheck``, ``symptom``, ``result``)."""
    auto(NET, now=T0 - 60, kinds=("added_line",))
    settle(running, triggers=triggers or [CFG], claim=False)
    # The pass starts the heal it decides at once (C3865): its job acts over the fakes.
    with acts_with(FakeAct(running, **kw), clock=Ticking()) as jobs:
        (d,) = DC.run(NET, now=T0, sources=Fake(running))["decided"]
    assert d["outcome"] == "heal", d
    got = acted(jobs[0])
    return d["incident"], got


def healed():
    iid, got = heal()
    assert got["outcome"] == "healed", got["words"]
    return iid


def rolled_back():
    """The read after the change still holds the route: what landed was undone."""
    iid, got = heal(post=GOLDEN + ROUTE4)
    assert got["outcome"] == "rolled_back", got["words"]
    return iid


def cant_fix():
    """A can't-fix in dry run: it stands on its decision, open (decided with the ACL's
    shapes not yet measured, `acl_unmeasured`, the state it was written for, C2870)."""
    settle(ACL_RUNNING, triggers=[CFG], claim=False)
    with acl_unmeasured():
        (d,) = DC.run(NET, now=T0, sources=Fake(ACL_RUNNING))["decided"]
    assert d["outcome"] == "cant_fix", d
    return d["incident"]


def acknowledged(iid: str) -> str:
    """*iid*'s can't-fix item acknowledged by a person, its own way off Needs attention (a
    can't-fix never ages out, C3620): the item's id and event are its incident's."""
    from modules import acknowledgements

    acknowledgements.record(f"heal:{iid}", iid, why="planted: the cause was found on the device",
                            by="alex@example.com", verified="person", kind="cant_fix",
                            what=f"planted acknowledgement of {iid}", devices=["edge-b"])
    return iid


def approved(src=None):
    """A Tier 2 proposal a person approved, applied as them and verified."""
    d = proposed()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("modules.heal.propose.time", Ticking())
        got, _approval, _v = run_approved(d, src or FakeApproved(R8))
    assert got["outcome"] == "healed", got["words"]
    return d["incident"]


def declined():
    """A Tier 2 proposal a person declined, with their reason."""
    d = proposed()
    P.decline(NET, d["id"], reason="not during the course lab", now=T0 + 2, **WHO)
    return d["incident"]


def declined_and_ended():
    """`declined`'s incident, ended once its cause was read gone (ruling 18: a decline leaves
    it standing while its cause stands), as the drift check's clean read ends it
    (`triggers.clean_ended`, through `decide.end_standing`)."""
    from modules.heal import decide
    iid = declined()
    assert decide.end_standing(NET, iid, "nothing to heal: the drift check read edge-b at its "
                               "golden", now=T0 + 60, by="the drift check (drift)",
                               read_words="edge-b read by the drift check: at its saved config")
    return iid


def busy():
    """A can't-fix on edge-b that took other devices in: core-a's own incident folded into
    it (edge-b is the far end of core-a's lost adjacency), dist-c attached to it and then
    moved to an incident of its own when it changed too (each names the other), and an AI
    analysis kept for it. ``(its id, the folded incident's id, the related incident's id)``."""
    far = dict(ADJ, key="adj:far", related=["edge-b"], epoch=T0 - 1100, at=iso(T0 - 1100),
               words="the OSPF adjacency core-a – edge-b is down")
    old = I.sight(NET, "core-a", far, now=T0 - 1100)["incident"]
    iid = I.sight(NET, "edge-b", CFG, now=T0 - 1000)["incident"]
    also = dict(ADJ, key="adj:also", related=["edge-b"], epoch=T0 - 900, at=iso(T0 - 900),
                words="the OSPF adjacency dist-c – edge-b is down")
    assert I.sight(NET, "dist-c", also, now=T0 - 900)["action"] == "attached"
    moved = I.sight(NET, "dist-c", dict(CFG, key="cfg:dist-c", epoch=T0 - 800, at=iso(T0 - 800)),
                    now=T0 - 800)
    assert moved["action"] == "moved", moved
    assert cant_fix() == iid
    SL.record_advisory(NET, iid, device="edge-b", state="answered", passes=1, now=T0 + 30,
                       words="AI analysis: asked for 2 reads; 2 run; answered", steps=[])
    return iid, old, moved["incident"]


def raw(incident_id):
    """The stores' own rows for one incident, read here and never through the page's code:
    ``(the incident, its step-log rows, its decision store's lines)``."""
    inc = next(i for i in I.read(NET)["incidents"] if i["id"] == incident_id)
    rows = [r for r in SL.read(NET)["rows"] if r.get("incident") == incident_id]
    with open(DS.path(NET), encoding="utf-8") as fh:
        lines = [json.loads(x) for x in fh if x.strip()]
    return inc, rows, lines


def seconds(stamp):
    return calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ"))


def tree(root):
    return sorted((os.path.join(p, f), os.path.getsize(os.path.join(p, f)),
                   os.stat(os.path.join(p, f)).st_mtime_ns)
                  for p, _d, fs in os.walk(root) for f in fs)


def stores():
    """Every file the lab's store holds, with its size and its time."""
    from modules import config

    return tree(config.DATA_DIR)


def read(client, url, code=200):
    """One GET, held to the page's first property each time it is made: it answers *code*,
    and it leaves every file of the store exactly as it was (the page is a read)."""
    before = stores()
    r = client.get(url)
    assert r.status_code == code, (url, r.status_code, r.get_data(as_text=True)[:300])
    assert stores() == before, f"reading {url} wrote to the store"
    return r


def page(client, incident_id, code=200):
    return read(client, f"/v2/incident/{incident_id}?list={NET}", code).get_data(as_text=True)


def cell(body, name):
    """One header cell's own HTML (``data-cell``); a cell holds no nested div."""
    m = re.search(rf'<div class="inc-time[^"]*" data-cell="{name}".*?</div>', body, re.S)
    assert m, f"no {name} cell is drawn"
    return m.group(0)


def timings(body):
    """The four recorded times, TIME TO REPAIR and one line per attempt: under Timings,
    collapsed below the BLUF (the operator's R2, 2026-11-14), where they were the header's."""
    return body.split('id="inc-timings"', 1)[1].split("</details>", 1)[0]


def text_of(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def times_in(html):
    return re.findall(r'<time class="clock" datetime="([^"]+)"', html)


def model(incident_id):
    found = IP.resolve(NET, incident_id)
    return found["incident"], found["entry"], found["decisions"]


# ── The timeline, each time from its record ────────────────────────────────────────────────

class TestTheTimelineFromItsRecords:
    def test_each_time_is_its_record_s_and_the_repair_is_whole_seconds(self, client):
        iid = healed()
        inc, rows, lines = raw(iid)
        (act_row,) = [r for r in rows if r["row"] == "act"]
        (decision,) = [x for x in lines if x.get("row") == "decision"]
        detected = iso(inc["triggers"][0]["epoch"])
        applied = next(s["at"] for s in act_row["steps"] if s["step"] == "intent")
        verified = next(s["at"] for s in act_row["steps"]
                        if s["step"] == "record" and s["result"] == "healed")
        ttr = seconds(verified) - int(inc["triggers"][0]["epoch"])
        assert inc["triggers"][0]["epoch"] != int(inc["triggers"][0]["epoch"]), \
            "the planted receive time carries a fraction"
        tl = IP.timeline(*model(iid))
        assert (tl["detected"]["state"], tl["detected"]["at"]) == ("at", detected)
        assert (tl["decided"]["state"], tl["decided"]["at"]) == ("at", decision["at"])
        assert (tl["fixed"]["state"], tl["fixed"]["at"]) == ("at", applied)
        assert (tl["verified"]["state"], tl["verified"]["at"]) == ("at", verified)
        assert detected < decision["at"] < applied < verified, \
            "four times, each its own: no two of these records share one"
        assert tl["ttr"]["seconds"] == ttr and tl["ttr"]["words"] == f"{ttr:,} s"
        assert isinstance(tl["ttr"]["seconds"], int)
        body = page(client, iid)
        assert times_in(cell(body, "detected")) == [detected]
        assert times_in(cell(body, "decided")) == [decision["at"]]
        assert times_in(cell(body, "fixed")) == [applied]
        assert times_in(cell(body, "verified")) == [verified]
        assert f"{ttr:,} s" in text_of(cell(body, "ttr"))
        assert 'data-state="fixed"' in body and "inc-ttr-repaired" in body

    def test_every_time_is_drawn_by_the_page_s_clock_with_utc_on_its_hover(self, client):
        body = page(client, healed())
        drawn = re.findall(r"<time [^>]*>", body.split('id="incident-live"', 1)[1])
        assert len(drawn) >= 8, len(drawn)
        for tag in drawn:
            # The header's and the timeline's own, to the second with their date; a cause's
            # and a step's, the shared macros' (`_macros.clock`): each the viewer's own time.
            assert 'class="clock"' in tag and " data-clock" in tag, tag
            assert re.search(r'title="\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC"', tag), tag
        # Premise corrected (the operator's R2, 2026-11-14): the header's recorded times are
        # under Timings now, collapsed below the BLUF.
        head = timings(body)
        mine = re.findall(r"<time [^>]*>", head)
        assert len(mine) >= 6 and all('data-clock="date-seconds"' in t for t in mine), mine
        assert " UTC<" not in re.sub(r"<time [^>]*>[^<]*</time>", "", body.split(
            'id="incident-live"', 1)[1]), "no bare UTC time is drawn beside the local ones"

    def test_the_attempt_reads_applied_then_verified(self, client):
        iid = healed()
        _inc, rows, _lines = raw(iid)
        (act_row,) = [r for r in rows if r["row"] == "act"]
        applied = next(s["at"] for s in act_row["steps"] if s["step"] == "intent")
        verified = next(s["at"] for s in act_row["steps"] if s["step"] == "record")
        (line,) = re.findall(r'<p class="inc-attempt[^"]*" data-attempt="1">.*?</p>',
                             page(client, iid), re.S)
        assert "inc-attempt-verified" in line and times_in(line) == [applied, verified]
        assert re.search(r"Attempt 1: applied .* · verified ", text_of(line))

    def test_auto_is_spelled_as_settings_spells_it_and_the_times_share_one_face(self, client):
        """C3541 (the GUI review's IN7): the done badge says "Self-healing (Auto)", as Settings
        does; Timings' last label is in its neighbours' case; every time is drawn in the
        body's face, the header's as the attempts' lines are."""
        body = page(client, healed())
        done = body.split('id="inc-done"', 1)[1].split("</summary>", 1)[0]
        assert "Self-healing (Auto): " in text_of(done) and "AUTO" not in done, text_of(done)
        assert "<dt>Time to repair " in timings(body) and "TIME TO REPAIR" not in body
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "static", "css", "nmas-v2.css"), encoding="utf-8") as fh:
            rules = re.findall(r"^\.inc-(?:time|ttr)[^{]*\{[^}]*\}", fh.read(), re.M)
        assert rules and not [r for r in rules if "--mono" in r], rules

    def test_what_mercury_has_done_is_the_one_stepper_s_five_stages(self, client):
        body = page(client, healed())
        done = body.split('id="inc-done"', 1)[1].split("</section>", 1)[0]
        assert done.count("data-run-stepper") == 1, "THE stepper's macro drew it, once"
        assert re.findall(r'data-stage="([a-z]+)"', done) == [
            "detected", "decided", "fixing", "checking", "done"]
        for key in ("x-opened", "d-claim", "d-decide", "take", "apply", "intent", "record"):
            assert f'data-step="{key}"' in done, key
        assert "run-stage-failed" not in done and "run-step-failed" not in done
        assert "Healed and verified" in text_of(done.split('data-stage="done"', 1)[1])
        record = body.split("inc-record", 1)[1]
        assert "documentation updated and tested" in record

    @pytest.mark.parametrize("plant", ["healed", "rolled_back"])
    def test_its_stages_are_the_card_its_device_s_page_draws(self, client, plant):
        """Never a second stepper or its own copy of the steps: the stages drawn here are the
        ones History's Open the card opens on the device's page (`run_card.named_heal`), byte
        for byte."""
        iid = {"healed": healed, "rolled_back": rolled_back}[plant]()
        here = re.search(r'<ol class="run-stages".*?</ol>\s*</div>',
                         page(client, iid), re.S)
        card = read(client, f"/v2/device/edge-b?list={NET}&tab=history&result={iid}")
        there = re.search(r'<ol class="run-stages".*?</ol>\s*</div>',
                          card.get_data(as_text=True), re.S)
        assert here and there, "both pages draw the heal's stages"
        assert here.group(0) == there.group(0)


# ── A failed verify never reads "Fixed" ────────────────────────────────────────────────────

def fixed_claims(body: str) -> list:
    """Every way the page claims an incident was fixed, found by where it is drawn: the
    state's mark, a title or a line saying it was put back or fixed, a repaired TIME TO
    REPAIR, a Fixed cell holding a time, an attempt drawn verified, a green outcome, and the
    word "Fixed" anywhere but as the Fixed cell's own label."""
    live = body.split('id="incident-live"', 1)[1].split('class="card tl-record-d', 1)[0]
    found = []
    if 'data-state="fixed"' in live:
        found.append("the state reads fixed")
    if "inc-ttr-repaired" in live:
        found.append("a repaired TIME TO REPAIR")
    if times_in(cell(body, "fixed")):
        found.append("the Fixed cell holds a time")
    if "inc-attempt-verified" in live:
        found.append("an attempt drawn verified")
    if 'data-outcome-level="ok"' in live:
        found.append("a green outcome")
    words = text_of(live)
    if re.search(r"put (it )?back by|Mercury put it back|fix was verified|fixed and verified",
                 words):
        found.append("words saying it was fixed")
    others = len(re.findall(r"\bFixed\b", words)) - len(re.findall(r"<dt>Fixed</dt>", live))
    if others:
        found.append(f'"Fixed" drawn {others} time(s) besides the cell\'s label')
    return found


class TestAFailedVerifyNeverReadsFixed:
    def test_a_rolled_back_heal_needs_a_person(self, client):
        iid = rolled_back()
        inc, entry, decisions = model(iid)
        assert entry["outcome"] == "rolled_back" and entry["sent"] is True
        assert IP.state_of(inc, entry, decisions) == "needs_person"
        tl = IP.timeline(inc, entry, decisions)
        # Premise corrected (the GUI review's item 6, C3454, the approved rule "Each fact
        # appears once on a screen": "verify failed" was drawn five times on this page): the
        # header's cells hold state words, the reason on their hover.
        assert {k: tl["fixed"][k] for k in ("state", "at", "words")} == {
            "state": "none", "at": "", "words": "not fixed"}
        assert "its verify failed" in tl["fixed"]["hover"]
        assert tl["verified"]["state"] == "failed"
        assert tl["ttr"]["seconds"] is None
        assert tl["ttr"]["words"] == "not repaired"
        body = page(client, iid)
        assert 'data-state="needs_person"' in body and "Needs a person" in body
        assert "resolved: read-only" not in body and "(was)" not in body
        assert ">Critical<" in body and "was Critical" not in body
        assert text_of(cell(body, "fixed")) == "Fixed — not fixed"
        # The record's names, without "(UTC)" since its times are the viewer's (C3290); the
        # header's cell is "Verified" for every incident, so the record is read alone.
        record = body.split('class="card tl-record-d inc-record"', 1)[1]
        assert "<dt>Verify failed</dt>" in record and "<dt>Verified</dt>" not in record, \
            "the record never calls a failed verify's time verified"
        assert "✗ failed" in text_of(cell(body, "verified"))
        assert text_of(cell(body, "ttr")).endswith("not repaired")
        (line,) = re.findall(r'<p class="inc-attempt[^"]*" data-attempt="1">.*?</p>', body,
                             re.S)
        said = text_of(line)
        assert "inc-attempt-failed" in line
        # Its state alone: why is said once, in the stage it failed in (C3454).
        assert re.search(r"Attempt 1: applied .* · verify failed · by ", said), said
        assert "so what landed was undone" not in said, said
        _inc, rows, _lines = raw(iid)
        (act_row,) = [r for r in rows if r["row"] == "act"]
        applied = next(s["at"] for s in act_row["steps"] if s["step"] == "intent")
        assert times_in(line) == [applied], "applied is the intent step's time"

    @pytest.mark.parametrize("fake, outcome", [
        ({"post": GOLDEN + ROUTE4}, "rolled_back"),
        # Partial: a symptom unreadable after the change (e400a31f: the read again off its
        # golden is a tail flag under Fixed now, never partial).
        ({"symptom": {"state": "unreadable", "words": "the symptom could not be read again"}},
         "partial"),
        ({"symptom": {"state": "present", "words": "the OSPF adjacency edge-b – core-a is "
                                                   "still down"}}, "symptom_remains"),
        ({"result": {"outcome": "failed", "stage": "verify", "commands": ["x"],
                     "reason": "verify did not pass"}}, "failed")])
    def test_no_page_of_a_failed_verify_claims_it_fixed(self, client, fake, outcome):
        """The scan, over real records: each way a heal sends and does not pass its verify."""
        triggers = [CFG, ADJ] if outcome in ("symptom_remains", "partial") else None
        iid, got = heal(triggers=triggers, **fake)
        assert got["outcome"] == outcome and got["sent"], got["words"]
        body = page(client, iid)
        assert fixed_claims(body) == [], outcome
        assert 'data-state="needs_person"' in body
        # Premise corrected (C3454, "Each fact appears once"): the cell's state words alone.
        assert text_of(cell(body, "ttr")).endswith("not repaired")
        assert "its verify failed" in unescape(cell(body, "ttr"))

    def test_the_scan_finds_a_fixed_incident_s_claims(self, client):
        """The planted case: a healed incident's page holds each claim the scan looks for."""
        found = fixed_claims(page(client, healed()))
        assert len(found) >= 6, found

    def test_no_outcome_but_a_passed_verify_is_ever_fixed(self, client):
        """Every outcome self-healing can record, put in place of the healed incident's own
        (a real record, its outcome alone changed): only the allowlist is fixed."""
        from modules.heal import bounce, run_card, session_clear

        iid = healed()
        healed_inc, entry, decisions = model(iid)
        # Premise corrected (measured 2026-11-18: since C3870 a healed act closes its incident
        # with its verify kept on it, ``fixed``, and only a healed one: `act.py`'s
        # `outcome_on_incident(..., fixed=verified_of(...) if outcome == "healed" else None)`):
        # the record as each outcome's act leaves it carries ``fixed`` only for "healed", so the
        # healed record's proof is not carried into an outcome that never makes one.
        assert healed_inc.get("fixed", {}).get("act"), "the premise: the healed record's proof"
        unproven = {k: v for k, v in healed_inc.items() if k != "fixed"}
        outcomes = (set(SL.MARKS) | set(A.OUTCOMES) | set(bounce.OUTCOMES)
                    | set(session_clear.OUTCOMES) | {"dampened", "unheard_of"})
        assert len(outcomes) >= 25 and set(SL.NOT_HEALED) <= outcomes, len(outcomes)
        fixed = set()
        for outcome in sorted(outcomes):
            inc = healed_inc if outcome == "healed" else unproven
            steps = [dict(s, result=outcome) if s.get("step") == "record" else s
                     for s in entry["steps"]]
            edited = dict(entry, outcome=outcome, steps=steps)
            state = IP.state_of(inc, edited, decisions)
            tl = IP.timeline(inc, edited, decisions)
            if state == "fixed":
                fixed.add(outcome)
                continue
            assert tl["ttr"]["seconds"] is None and tl["fixed"]["state"] != "at", outcome
            assert "put it back" not in IP.title(inc, edited, decisions), outcome
        assert fixed == set(run_card.HEALED) & outcomes == {"healed", "bounced", "cleared",
                                                            "dampened"}
        inc = unproven
        for outcome in SL.NOT_HEALED:
            steps = [dict(s, result=outcome) if s.get("step") == "record" else s
                     for s in entry["steps"]]
            edited = dict(entry, outcome=outcome, steps=steps)
            assert IP.state_of(inc, edited, decisions) == "needs_person", outcome
            # Premise corrected (C3454): the cell's state words, the reason on its hover.
            ttr = IP.timeline(inc, edited, decisions)["ttr"]
            assert ttr["words"] == "not repaired" and "its verify failed" in ttr["hover"], \
                outcome

    def test_a_heal_refused_at_its_apply_sent_nothing_and_fixed_nothing(self, client):
        iid, got = heal(read_error="timed out")
        assert got["outcome"] == "refused" and not got["sent"]
        body = page(client, iid)
        assert fixed_claims(body) == [] and 'data-state="needs_person"' in body
        # Premise corrected (C3454): each cell's state words, why on its hover.
        assert text_of(cell(body, "fixed")) == "Fixed — not fixed"
        assert 'title="Not fixed: nothing was sent."' in cell(body, "fixed")
        assert text_of(cell(body, "ttr")).endswith("not repaired")
        assert 'title="Not repaired: nothing was sent."' in cell(body, "ttr")
        assert "data-attempt=" not in body, "nothing was sent, so no attempt was made"


# ── Who took part ──────────────────────────────────────────────────────────────────────────

class TestNoHumanOnlyFromTheRecord:
    def test_the_policy_alone_reads_mercury_s_self_healing_by_the_policy_s_setter(self, client):
        """The operator, 2026-11-12: a self-heal reads "by Mercury's self-healing · policy set
        by <display name>", the words its card and History use."""
        iid = healed()
        inc, entry, decisions = model(iid)
        assert entry["by"] == "heal to intent (policy set by admin)"
        assert entry["policy_by"] == SETTER
        assert [d["taken"]["by"] for d in decisions] == ["heal to intent: the apply"]
        assert IP.who_of(entry, decisions) == {"kind": "none", "actor": SETTER}
        body = page(client, iid)
        said = "· by Mercury's self-healing · policy set by admin"
        assert said in text_of(cell(body, "ttr"))
        head = text_of(timings(body))  # R2: the times and who took part, under Timings
        assert head.count("Mercury's self-healing") == 1, "said once, beside the repair time"
        assert "No person needed" in body and "No person took part in this incident" in body
        assert text_of(body.split("<h1", 1)[1].split("</h1>", 1)[0]).endswith(
            ", and Mercury put it back")

    def test_a_person_s_approval_reads_approved_by_their_display_name(self, client, measured):  # noqa: F811
        iid = approved()
        inc, entry, decisions = model(iid)
        assert IP.who_of(entry, decisions) == {"kind": "person", "actor": PERSON}
        _inc, _rows, lines = raw(iid)
        (taken,) = [x for x in lines if x.get("row") == "taken"]
        tl = IP.timeline(inc, entry, decisions)
        assert tl["decided"]["at"] == taken["at"], "decided is the person's confirm"
        body = page(client, iid)
        assert times_in(cell(body, "decided")) == [taken["at"]]
        assert "· by Mercury's self-healing · approved by op" in text_of(cell(body, "ttr"))
        head = text_of(timings(body))  # R2: the times and who took part, under Timings
        assert head.count("approved by op") == 1, "said once, beside the repair time"
        assert "policy set by" not in head and "No person needed" not in body
        # Premise corrected (C3453, "A title is a summary of at most 70 characters"): the
        # ending ", put back by <name>", short enough to keep "outside Mercury" in the title.
        assert text_of(body.split("<h1", 1)[1].split("</h1>", 1)[0]).endswith(
            ", put back by op")

    def test_a_set_display_name_is_the_one_drawn(self, client, measured):  # noqa: F811
        from modules import display_names

        iid = approved()
        display_names.set_name(PERSON, "Orla", by=PERSON, actor_verified="access")
        body = page(client, iid)
        assert "approved by Orla" in text_of(cell(body, "ttr"))

    @pytest.mark.parametrize("what", ["dry run", "an approval recorded", "a person's take",
                                      "a person's own act"])
    def test_any_sign_of_a_person_or_no_auto_is_never_the_policy_alone(self, client, what):
        """The healed incident's own records, one piece of the evidence changed at a time."""
        inc, entry, decisions = model(healed())
        if what == "dry run":
            entry = dict(entry, mode="dry_run")
        elif what == "an approval recorded":
            entry = dict(entry, records=dict(entry["records"], approval="declined by x (access)"))
        elif what == "a person's take":
            decisions = [dict(d, taken=dict(d["taken"], by="someone: by hand"))
                         for d in decisions]
        else:
            entry = dict(entry, by=PERSON)
        assert IP.who_of(entry, decisions)["kind"] != "none", what
        assert "policy set by" not in IP.timeline(inc, entry, decisions)["ttr"]["who"], what


# ── The states, and what is not a page ─────────────────────────────────────────────────────

class TestTheStates:
    def test_open_while_mercury_is_watching(self, client):
        got = I.sight(NET, "edge-b", CFG, now=T0 - 1000)
        body = page(client, got["incident"])
        assert 'data-state="open"' in body and ">Open<" in body
        for name in ("decided", "fixed", "verified"):
            assert text_of(cell(body, name)).endswith("— not yet"), name
        assert times_in(cell(body, "detected")) == [iso(DETECTED)]
        assert text_of(cell(body, "ttr")).endswith("not repaired")
        assert "Nothing has run in this incident." in body
        assert "Mercury is still reading edge-b" in body
        assert "resolved: read-only" not in body

    def test_an_impact_not_known_says_whose_under_the_title(self, client):
        """Stage 5 step 4 (C's sentence under the title): with no impact in Mercury's table,
        the line under the title said "Not known: Mercury's table holds no impact ...", a
        sentence with no subject; it says the incident's impact is not known, and why."""
        iid = cant_fix()
        body = page(client, iid)
        line = re.search(r'<p class="simple-impact" data-bluf="impact">(.*?)</p>', body, re.S)
        assert line, "the impact line is drawn"
        assert ("Its impact is not known: Mercury's table holds none for this kind of "
                "incident.") in unescape(line.group(1))
        assert "Not known: Mercury" not in body
        assert not IP.page(NET, iid)["fixit"]["bluf"].get("impact"), \
            "the incident's model holds no impact"

    def test_a_cant_fix_standing_needs_a_person(self, client):
        iid = cant_fix()
        body = page(client, iid)
        assert 'data-state="needs_person"' in body and "Critical" in body
        assert text_of(cell(body, "decided")).endswith("— not yet"), \
            "no fix was chosen: a can't-fix decides none"
        # Premise corrected (measured 2026-11-18: since c4948c2c, "every 'waits for a person'
        # says why", the line is "It needs a person: <its reason>." and never the reasonless
        # "It needs a person."): the line says it needs a person, and why.
        assert "Mercury cannot fix this yet" in body
        assert re.search(r"It needs a person: [^<]*cannot fix this yet", body), \
            "it needs a person, and the line says why"
        # Stage 5 step 4: its reason continues the sentence with the product's name as it is
        # ("mercury cannot fix this yet" was drawn from a first letter lowered by hand).
        assert "It needs a person: Mercury cannot fix this yet" in body
        assert "mercury cannot" not in body
        # Premise corrected (C3454, the approved rule "The stepper never says "failed" for a
        # decision that worked"): its decision is drawn as needing a person, never failed.
        assert 'data-step="d-decide"' in body and "run-step-needs" in body
        assert "run-step-failed" not in body and "run-stage-failed" not in body
        assert fixed_claims(body) == []

    def test_cleared_when_it_closed_with_no_fix_recorded(self, client):
        got = I.sight(NET, "edge-b", CFG, now=T0 - 1000)
        assert I.close_watching(NET, "self-healing was turned off", now=T0) == [got["incident"]]
        body = page(client, got["incident"])
        assert 'data-state="cleared"' in body and ">Cleared<" in body
        assert "cleared, no repair recorded" in text_of(cell(body, "ttr"))
        for name in ("decided", "fixed", "verified"):
            assert text_of(cell(body, name)).endswith("— not needed"), name
        assert "resolved: read-only" in body and fixed_claims(body) == []
        assert text_of(body.split("<h1", 1)[1].split("</h1>", 1)[0]).endswith(
            ", and it cleared")

    def test_c4526_a_reopened_incident_says_how_often_and_which_close_it_undid(self, client):
        """C4526: an incident its alert reopened after each close read as one steady incident;
        its page says how many times, and the newest close it undid, with that close's why."""
        iid = I.sight(NET, "edge-b", CFG, now=T0 - 1000)["incident"]
        never = page(client, iid)
        assert "inc-reopened" not in never, "the control: a never-reopened incident says none"
        for n in (1, 2):
            I.close(NET, iid, f"its session is back, round {n}", T0 - 900 + n * 100)
            back = I.sight(NET, "edge-b", {
                "kind": "alert", "key": f"again{n}", "words": "BGP session down",
                "epoch": T0 - 850 + n * 100, "at": iso(T0 - 850 + n * 100), "reopens": iid},
                now=T0 - 850 + n * 100)
            assert back["action"] == "reopened", back
        body = page(client, iid)
        m = re.search(r'<div class="notice[^"]*inc-reopened"[^>]*data-reopened="alert".*?'
                      r'</div></div>', body, re.S)
        assert m, "no reopen is said on the page"
        said = text_of(m.group(0))
        assert "Reopened 2 times: its alert still fired after it closed." in said, said
        assert "its session is back, round 2" in said and "round 1" not in said, said

    def test_c4526_a_tail_s_reopen_and_none_are_said_as_the_record_holds(self):
        """The builder, on the record's two shapes (`incidents.reopen`'s ``reopened``)."""
        assert IP.reopens_of({}) == [] and IP.reopens_of(None) == []
        got = IP.reopens_of({"reopened": {"at": "2026-12-25T10:00:00Z", "epoch": 1,
                                          "closed_at": "2026-12-25T09:00:00Z",
                                          "closed_why": "healed: x (decision d1)"}})
        assert got == [{"kind": "tail", "n": 1, "at": "2026-12-25T10:00:00Z",
                        "closed_at": "2026-12-25T09:00:00Z",
                        "closed_why": "healed: x (decision d1)"}]

    def test_cancelled_when_a_person_declined_the_fix(self, client):
        # Premise corrected (ruling 18, the operator, 2026-11-18: "Decline does not close an
        # incident whose cause still stands"): Cancelled once its cause ended after the decline.
        body = page(client, declined_and_ended())
        assert 'data-state="cancelled"' in body and ">Cancelled<" in body
        assert "declined by op" in text_of(cell(body, "decided"))
        # C3542: Events does not say the decline Decided names, each fact once; its other
        # events stay.
        events = body.split('class="card inc-events', 1)[1].split("</details>", 1)[0]
        assert "declined" not in text_of(events) and "self-healing decided" in text_of(events)
        # Premise corrected (C3454): the decline is said once, in Decided; TIME TO REPAIR
        # holds its state words, the reason on its hover.
        assert text_of(cell(body, "ttr")).endswith("not repaired")
        assert 'title="Not repaired: the fix was declined."' in cell(body, "ttr")
        # Premise corrected (ruling 18; measured 2026-11-18): its newest decision is the clean
        # read's "nothing to heal", drawn green as every nothing-to-heal is
        # (`run_card.DECISION_GOOD`): the one green, never a fix claimed.
        live = body.split('id="incident-live"', 1)[1]
        assert fixed_claims(body) == ["a green outcome"] and "data-attempt=" not in body
        assert ": nothing to heal" in text_of(live.split(
            'data-outcome-level="ok"', 1)[1].split("</span>", 2)[0] + "</span>")

    def test_a_declined_fix_whose_cause_stands_needs_a_person(self, client):
        """Ruling 18 (the operator, 2026-11-18): a decline with the departure still on the
        device closes nothing; the page says a person is needed, never Cancelled."""
        body = page(client, declined())
        assert 'data-state="needs_person"' in body and ">Needs a person<" in body, \
            re.findall(r'data-state="[a-z_]+"', body)[:3]
        assert ">Cancelled<" not in body and fixed_claims(body) == []

    def test_a_declined_fix_ends_when_its_cause_ended(self, client):
        """Ruling 18: its end is its close, once its cause was read gone, never the decline's
        time while it stood."""
        from modules.heal import incidents as HI
        iid = declined_and_ended()
        inc = next(i for i in HI.read(NET)["incidents"] if i["id"] == iid)
        found = IP.resolve(NET, iid)
        tl = IP.timeline(found["incident"], found["entry"], found["decisions"], NET)
        assert inc["closed_at"] == "2026-09-21T14:14:20Z" and tl["ended"] == inc["closed_at"], (
            tl["ended"], inc["closed_at"], tl["decided"])

    def test_a_proposal_waiting_needs_a_person(self, client):
        d = proposed()
        inc, entry, decisions = model(d["incident"])
        assert inc["state"] == "claimed" and decisions[-1]["outcome"] == "propose"
        assert IP.state_of(inc, entry, decisions) == "needs_person"

    def test_the_five_states_are_the_only_ones(self):
        assert IP.STATES == ("open", "needs_person", "fixed", "cleared", "cancelled")
        assert set(IP.STATE_WORDS) == set(IP.STATES)


class TestWhatIsNotAPage:
    def test_a_folded_incident_redirects_to_the_one_it_was_folded_into(self, client):
        far = dict(ADJ, key="adj:far", related=["edge-b"],
                   words="the OSPF adjacency core-a – edge-b is down")
        old = I.sight(NET, "core-a", far, now=T0 - 1100)["incident"]
        new = I.sight(NET, "edge-b", CFG, now=T0 - 1000)["incident"]
        folded = next(i for i in I.read(NET)["incidents"] if i["id"] == old)
        assert folded["state"] == "closed" and folded["folded_into"] == new
        r = read(client, f"/v2/incident/{old}?list={NET}", 302)
        assert r.headers["Location"] == f"/v2/incident/{new}?list={NET}"
        body = page(client, new)
        line = text_of(re.search(r'<div class="notice notice-muted inc-folded".*?</div></div>',
                                 body, re.S).group(0))
        assert line.startswith("Folded into this incident at ")
        assert f"core-a's incident ({old}) was taken in because edge-b is the far end" in line
        assert "and 1 device attached" in body

    def test_what_an_incident_took_in_and_what_it_is_related_to_are_said(self, client):
        iid, old, other = busy()
        body = page(client, iid)
        said = text_of(body)
        assert f"core-a's incident ({old}) was taken in because" in said
        assert f'<a href="/v2/incident/{other}?list={NET}">dist-c\'s incident</a>' in \
            unescape(body)
        assert "both changed: a cause spanning devices" in said
        assert "and 1 device attached" in said
        evidence = body.split("inc-evidence", 1)[1].split("</details>", 1)[0]
        assert ">core-a</a>" in evidence and "is the far end of its link" in evidence
        assert "AI analysis (advisory; self-healing never reads it)" in said
        assert read(client, f"/v2/incident/{old}?list={NET}", 302).headers["Location"] == \
            f"/v2/incident/{iid}?list={NET}"

    def test_an_unknown_id_is_a_404_saying_so(self, client):
        healed()
        body = text_of(page(client, "hi-000000000000", 404))
        assert "No incident hi-000000000000 is recorded." in body
        assert f"It was looked for in {NET}" in body and "newest 200 closed" in body

    def test_an_id_out_of_shape_is_unknown_and_reads_no_store(self, client, monkeypatch):
        import modules.heal.incidents as INC

        monkeypatch.setattr(INC, "read", lambda network, **kw: pytest.fail("a store was read"))
        body = text_of(page(client, "hi-not-an-id", 404))
        assert "No incident hi-not-an-id is recorded." in body

    @pytest.mark.parametrize("other", ["al-0123456789abcdef0123", "resp-0123456789", "x"])
    def test_another_kind_of_id_is_a_404_naming_its_slice(self, client, other):
        body = text_of(page(client, other, 404))
        assert "This kind of incident's page comes with S4." in body
        assert "No incident" not in body

    def test_a_record_that_cannot_be_read_is_a_200_saying_so(self, client):
        iid = healed()
        os.makedirs(os.path.dirname(I.path(NET)), exist_ok=True)
        with open(I.path(NET), "w", encoding="utf-8") as fh:
            fh.write("{torn")
        body = text_of(page(client, iid, 200))
        assert "Part of this incident's record couldn't be read:" in body
        assert "Default's heal incidents cannot be read (JSONDecodeError)" in body
        assert f"Whether {iid} is open is not known" in body
        assert "healed and verified" in body, "what could be read is drawn"
        # An id nothing readable holds: absent is not known, so never a 404.
        other = text_of(page(client, "hi-000000000000", 200))
        assert "This incident's record couldn't be read:" in other
        assert "No incident hi-000000000000 is recorded" not in other

    def test_an_incident_past_the_ones_kept_is_drawn_from_its_step_log(self, client,
                                                                        monkeypatch):
        import modules.heal.incidents as INC

        iid = healed()
        monkeypatch.setattr(INC, "CLOSED_KEPT", 0)
        I.sight(NET, "core-a", dict(ADJ, key="adj:later"), now=T0 + 100)
        assert iid not in [i["id"] for i in I.read(NET)["incidents"]], "pruned by its writer"
        # Pruned before pruning left tombstones (C4524): the store holds none for it.
        with open(INC.path(NET), encoding="utf-8") as fh:
            doc = json.load(fh)
        doc.pop("pruned", None)
        with open(INC.path(NET), "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        body = page(client, iid)
        said = text_of(body)
        assert "this page is drawn from its step log alone" in said
        assert 'data-state="fixed"' in body
        assert text_of(cell(body, "detected")).startswith("Detected — not recorded:")
        assert "not recorded: its detected time is not kept" in text_of(cell(body, "ttr"))
        assert "inc-ttr-repaired" not in body, "no repair time without both of its records"

    def test_an_incident_pruned_with_its_tombstone_is_drawn_from_what_its_record_kept(
            self, client, monkeypatch):
        """C4524: pruning leaves the record's tombstone (when it opened and closed, and how),
        read as its record, and the page says what it is drawn from."""
        import modules.heal.incidents as INC

        iid = healed()
        kept = next(i for i in I.read(NET)["incidents"] if i["id"] == iid)
        monkeypatch.setattr(INC, "CLOSED_KEPT", 0)
        I.sight(NET, "core-a", dict(ADJ, key="adj:later"), now=T0 + 100)
        got = I.read(NET)
        assert iid not in [i["id"] for i in got["incidents"]], "pruned by its writer"
        (tomb,) = [t for t in got["pruned"] if t["id"] == iid]
        assert (tomb["opened_at"], tomb["closed_at"]) == (kept["opened_at"], kept["closed_at"])
        body = page(client, iid)
        said = text_of(body)
        assert ("this page is drawn from its step log and what its record kept when it was "
                "pruned (when it opened and closed, and how it closed)") in said, said
        assert "drawn from its step log alone" not in said
        assert 'data-state="fixed"' in body
        # Detected is its first trigger's time, which no tombstone keeps.
        assert text_of(cell(body, "detected")).startswith("Detected — not recorded:")


# ── The page ───────────────────────────────────────────────────────────────────────────────

class TestThePage:
    @pytest.mark.parametrize("plant, said", [
        (approved, "taken on {}'s approval"), (declined, "declined by {}: not during")])
    def test_no_identity_is_drawn_outside_its_collapsed_record(self, client, measured,  # noqa: F811
                                                               plant, said):
        """A person's approval and a person's decline are recorded with their identity, in
        the steps' words and the act's: each is drawn by display name, and the identity as
        recorded is only in The record."""
        body = page(client, plant())
        drawn, kept = people_drawn.scan(body)
        assert drawn == [], drawn
        assert PERSON in {i for i, _w, _a in kept}, "The record keeps the identity"
        shown, record = unescape(body).split('class="card tl-record-d', 1)
        assert said.format("op") in shown, "the recorded words, by display name"
        assert said.format(PERSON) in record, "the record, as recorded"

    def test_an_identity_in_a_trigger_s_own_words_is_drawn_by_name(self, client):
        """A device's log line may name the account that changed it by an identity: no
        identity is drawn outside The record, which keeps the words as recorded. Premise
        corrected (the GUI review's item 5, C3453, the approved rule "A title is a summary of
        at most 70 characters"; a configuration line, a mnemonic or an id is never the h1):
        the title, built before any decision, says what happened in plain words, and never
        the log line it came from, its mnemonic or the account it names."""
        who = "ops@example.invalid"
        got = I.sight(NET, "edge-b", dict(
            CFG, words=f"SYS-5-CONFIG_I on edge-b: configured from vty0 by {who}"),
            now=T0 - 1000)
        body = page(client, got["incident"])
        drawn, kept = people_drawn.scan(body)
        assert drawn == [], drawn
        assert who in {i for i, _w, _a in kept}, "The record keeps the words as recorded"
        h1 = text_of(body.split("<h1", 1)[1].split(">", 1)[1].split("</h1>", 1)[0])
        # Premise corrected (C3727, the operator's R4 of 2026-11-14: the incident is titled by
        # its problem, `bluf.what_of`, the one string its list, heading and BLUF say): the
        # problem's words for a change from outside Mercury.
        assert h1.startswith("edge-b: its configuration was changed outside Mercury"), h1
        assert "CONFIG_I" not in h1 and "vty0" not in h1 and "ops" not in h1, h1

    def test_a_secret_in_a_record_is_masked_on_the_way_out(self, client):
        """The incidents store keeps a trigger's words as they arrived; the page masks every
        text again, and leaves the store as written. Premise corrected (C3453: the title holds
        no configuration line): the words are drawn, masked, in The record, and never in the
        title."""
        line = "snmp-server community S3cretRO RO"
        got = I.sight(NET, "edge-b", dict(CFG, words=f"SYS-5-CONFIG_I on edge-b: {line}"),
                      now=T0 - 1000)
        body = page(client, got["incident"])
        assert "S3cretRO" not in body, "a secret's value reached the page"
        record = body.split('class="card tl-record-d inc-record"', 1)[1]
        assert "snmp-server community" in record, "its words are drawn, masked"
        assert "snmp-server" not in body.split("<h1", 1)[1].split("</h1>", 1)[0]
        with open(I.path(NET), encoding="utf-8") as fh:
            assert "S3cretRO" in fh.read(), "masked on the way out only"

    def test_a_policy_s_setter_is_named_and_never_their_identity(self, client):
        body = page(client, healed())
        drawn, kept = people_drawn.scan(body)
        assert drawn == [] and SETTER in {i for i, _w, _a in kept}
        assert "admin confirmed" in body, "the no-human hover names the policy's confirmer"

    def test_it_carries_the_strict_policy_whatever_it_answers(self, client):
        from modules import csp

        iid = healed()
        for url, code in ((iid, 200), ("hi-000000000000", 404), ("al-1", 404)):
            r = read(client, f"/v2/incident/{url}?list={NET}", code)
            assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY, url

    def test_the_viewer_is_drawn_through_identity_viewer(self, client, monkeypatch):
        from modules import identity

        body = page(client, healed())
        assert 'data-identified="yes"' in body and TEST_PERSON.split("@")[0] in body
        other = identity.Identity(actor="second@example.invalid", email="second@example.invalid",
                                  kind="person", verified=True, outcome="ok",
                                  peer="198.51.100.7", peer_trusted=True, header_present=True, verification="access")
        monkeypatch.setattr(identity, "viewer", lambda: other)
        again = page(client, "hi-000000000000", 404)
        assert ">second<" in again and "second@example.invalid" not in again

    def test_a_read_writes_nothing_and_creates_no_network(self, client, lab):  # noqa: F811
        iid = healed()
        open_one = I.sight(NET, "core-a", dict(ADJ, key="adj:open"), now=T0 + 50)["incident"]
        before = tree(lab)
        for url, code in ((iid, 200), (open_one, 200), ("hi-000000000000", 404), ("al-1", 404)):
            page(client, url, code)
        assert client.get(f"/v2/incident/{iid}?list=Nowhere").status_code == 404
        assert tree(lab) == before, "a read wrote something"
        assert not os.path.exists(os.path.join(lab, "lists", "nowhere"))

    def test_it_draws_from_what_the_background_holds_and_opens_no_connection(self, client,
                                                                             monkeypatch):
        """The page-speed rule (CLAUDE.md, "No page load or badge poll waits on…"): the page
        reads the network's own heal stores and this server's jobs; it opens no connection,
        loopback included, so it waits on no device, Grafana, Loki or NetBox."""
        import socket

        iid = healed()
        watching = I.sight(NET, "core-a", dict(ADJ, key="adj:open"), now=T0 + 50)["incident"]
        opened = []

        def refuse(*args, **_kw):
            opened.append(args[1:2] or args[:1])
            raise OSError("the incident page opened a connection")

        monkeypatch.setattr(socket.socket, "connect", refuse)
        monkeypatch.setattr(socket.socket, "connect_ex", refuse)
        monkeypatch.setattr(socket, "create_connection", refuse)
        for url, code in ((iid, 200), (watching, 200), ("hi-000000000000", 404)):
            body = page(client, url, code)
            assert "couldn't be read" not in body, url
        assert opened == [], opened

    def test_it_starts_nothing_links_only(self, client):
        """(Its name is its first slice's: kept, so the check stays one test.)
        The page's own markup posts nothing and holds no form: what it offers is one action
        under What to do, the incident's Needs attention item's (the GUI review's item 2,
        C3450; held in full by tests/test_incident_state.py). Until then What to do was three
        links, the first of them back to Needs attention: the page had no action of its own.
        This can't-fix's item has left Needs attention, so its one action opens its device.
        Premise corrected (C3620, 2026-11-14: "an incident that still needs a person ... stays
        on Needs attention until it is resolved or acknowledged, with no age-out"): it left by
        a person's acknowledgement, where it had left by the lab's age (decided in 2026-09)."""
        body = page(client, acknowledged(cant_fix()))
        live = body.split('id="incident-live"', 1)[1].split("</main>", 1)[0]
        assert "<form" not in live and "<button" not in live and "hx-post" not in live
        # Premise corrected (the operator's R2, 2026-11-14): What to do became the BLUF's third
        # line, its one action alone; the History link it drew beside it is under What Mercury
        # has done, once.
        # And R5 (board R5, approved 2026-11-15): that line is the incident card's default view,
        # up to its Details.
        todo = live.split('id="inc-bluf"', 1)[1].split(
            '<details class="simple-details" id="inc-details"', 1)[0]
        assert todo.count("<a ") == 1 and "Open Needs attention" not in todo
        assert todo.count("btn-primary") == 1 and ">Open edge-b</a>" in todo
        assert ">Open edge-b&#39;s History</a>" not in todo

    def test_it_is_drawn_again_when_self_healing_announces_and_never_polls(self, client):
        iid = healed()
        body = page(client, iid)
        tag = re.search(r'<div id="incident-live"[^>]*>', body).group(0)
        assert 'hx-trigger="nmas:drift from:body, nmas:privileged from:body"' in tag
        assert 'hx-select="#incident-live"' in tag
        assert 'hx-disinherit="*"' in tag and "every " not in tag
        assert f'hx-get="/v2/incident/{iid}?list={NET}"' in unescape(tag)

    def test_a_long_reason_stops_at_its_stated_length(self, client):
        long = "the verify did not pass because " + "the route was still there and " * 20
        iid, got = heal(result={"outcome": "failed", "stage": "verify", "commands": ["x"],
                                "reason": long})
        assert got["outcome"] == "failed" and len(got["words"]) > 2 * IP.REASON_CHARS
        body = page(client, iid)
        # Premise corrected (the GUI review's item 6, C3454: the attempt line says its state
        # alone, and a stage's sentence is at most `run_stepper.STAGE_SAID_WORDS` words): the
        # reason stops in the stage it failed in, cut with an ellipsis.
        (line,) = re.findall(r'<p class="inc-attempt[^"]*" data-attempt="1">.*?</p>', body,
                             re.S)
        assert "the route was still there" not in text_of(line)
        said = [text_of(s) for s in re.findall(r'class="run-stage-said"[^>]*>(.*?)</span>',
                                                body, re.S) if "route was still" in s]
        assert said and all(RS.said_words(s) <= RS.STAGE_SAID_WORDS and s.endswith("…")
                            for s in said), said
        assert long.strip() in text_of(body.split("inc-record", 1)[1]), \
            "the whole of it is in The record"

    def test_the_ai_frame_says_it_is_not_built_and_keeps_today_s_advisory(self, client):
        iid = cant_fix()
        body = page(client, iid)
        ai = body.split('id="inc-ai"', 1)[1].split("</section>", 1)[0]
        # The section is built (the fix-it plan's S4): edge-b is in no inventory row that gives
        # it an identity, so the section says why it is not offered, and keeps the advisory.
        assert "AI troubleshooting is not offered here: edge-b&#39;s identity is not known" in ai
        assert "advisory" not in ai
        SL.record_advisory(NET, iid, device="edge-b", state="answered", passes=1,
                           words="AI analysis: asked for 2 reads; 2 run; answered", steps=[])
        ai = page(client, iid).split('id="inc-ai"', 1)[1].split("</section>", 1)[0]
        assert "AI analysis (advisory; self-healing never reads it)" in ai
        assert "asked for 2 reads; 2 run; answered" in ai

    def test_a_fixed_incident_with_no_ai_call_says_none_was_needed(self, client):
        ai = page(client, healed()).split('id="inc-ai"', 1)[1].split("</section>", 1)[0]
        assert "Not needed: Mercury fixed it without AI." in ai


class TestInARealBrowser:
    """In Firefox (where one runs; skipped naming why elsewhere): the one clock draws each
    recorded time in the viewer's zone, kept on their first visit and drawn by the server
    (`_macros.clock`, routes/v2.clock_words), with its date and to the second (the form this
    page adds), the zone named once on the page (one time zone per screen, docs/UI_RULES.md),
    and nothing on the page scrolls inside a card."""

    FORM = r"[A-Z][a-z]{2} \d{1,2} \d\d:\d\d:\d\d( \S+)?"

    def test_each_time_is_the_viewer_s_own_to_the_second_and_no_card_scrolls(self, client):
        from tests import browser

        ok, why = browser.available()
        if not ok:
            pytest.skip(f"no real browser here ({why}); the page's own checks above still run")
        import app as APP

        iid = healed()
        inc, _rows, _lines = raw(iid)
        detected = iso(inc["triggers"][0]["epoch"])
        kept = (I.read(NET), SL.read(NET), DS.read(NET))
        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                from tests.test_local_times import first_visit
                # The first visit keeps the browser's zone; the page opened again is drawn by
                # the server in it ("Sep 21 07:56:39", the zone beside the first time only).
                b.go(srv.url(f"/v2/incident/{iid}?list={NET}"))
                with first_visit():
                    b.go(srv.url(f"/v2/incident/{iid}?list={NET}"))
                    first = b.wait_for(
                        "var t = document.querySelector('[data-cell=detected] time');"
                        "return t && t.textContent")
                    drawn = b.js("return Array.prototype.map.call(document.querySelectorAll("
                                 "'#inc-timings time'), function (t) { return t.textContent; })")
                    # Premise corrected (R2, 2026-11-14): the header's recorded times are
                    # under Timings now, collapsed below the BLUF (`timings`, above).
                    # Every clock on the page, as [its text, its hover].
                    clocks = b.js("return Array.prototype.map.call(document.querySelectorAll("
                                  "'time[data-clock]'), function (t) { return [t.textContent, "
                                  "t.title]; })")
                zone = b.js("return new Date(Date.parse(arguments[0])).getSeconds()", detected)
                scrolls = b.js(
                    "return Array.prototype.filter.call(document.querySelectorAll("
                    "'#incident-live *'), function (e) { var o = getComputedStyle(e);"
                    "return (o.overflowY === 'auto' || o.overflowY === 'scroll') && "
                    "e.scrollHeight > e.clientHeight + 1; }).length")
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        assert len(drawn) >= 6 and all(re.fullmatch(self.FORM, t) for t in drawn), drawn
        # One zone in the fixture's times: named beside one time on the page and no other.
        named = [t for t, _h in clocks if re.search(r"\d [A-Z][A-Za-z+0-9:-]+$", t)]
        assert len(named) == 1, ("the zone is named once on the page", clocks)
        assert all(re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC", h) for _t, h in clocks), \
            "each time's hover is its UTC instant"
        assert first.split()[2].endswith(f":{zone:02d}") and zone == int(detected[17:19]), \
            "the second drawn is the record's"
        assert scrolls == 0, "something scrolls inside the page"
        assert (I.read(NET), SL.read(NET), DS.read(NET)) == kept, \
            "the page, opened in a real browser, left the heal's stores as they were"


class TestTheWalksFixtures:
    """tests/fixtures/incident_page/ holds the stores as these builders left them, for the
    interface walk's provider (tests/v2_context.py `_incident_page`): each is still what its
    builder leaves, record for record and field for field (the ids and the times aside)."""

    @staticmethod
    def shape(incidents, decisions, steps):
        return (sorted((i["state"], i["device"], tuple(sorted(i))) for i in incidents),
                sorted((d.get("row"), d.get("outcome") or "", tuple(sorted(d)))
                       for d in decisions),
                sorted((r["row"], r.get("outcome") or "", tuple(sorted(r)),
                        tuple((x.get("step"), x.get("result")) for x in r.get("steps") or []))
                       for r in steps))

    @pytest.mark.parametrize("name, plant", [("healed", healed), ("failed", rolled_back),
                                             ("busy", busy)])
    def test_each_is_what_its_builder_leaves(self, client, name, plant):
        with open(os.path.join(os.path.dirname(__file__), "fixtures", "incident_page",
                               f"{name}.json"), encoding="utf-8") as fh:
            kept = json.load(fh)
        plant()
        with open(DS.path(NET), encoding="utf-8") as fh:
            lines = [json.loads(x) for x in fh if x.strip()]
        assert self.shape(kept["incidents"], kept["decisions"], kept["steps"]) == self.shape(
            I.read(NET)["incidents"], lines, SL.read(NET)["rows"])
        assert len(kept["steps"]) >= 2 and kept["page"].startswith("hi-")


def incident_links(body: str) -> list:
    """Every link to an incident's own page on a page, as ``(href, its words)``."""
    return re.findall(r'<a href="(/v2/incident/[^"]+)" data-incident="[^"]+"[^>]*>([^<]+)</a>',
                      unescape(body))


class TestOnePlacePerIncident:
    """Needs attention's rows for a heal incident and History's heal rows link to the one
    page per incident (the operator's item 5: "so the email and Needs attention link to one
    place per incident")."""

    def test_a_heal_row_on_history_opens_the_incident_beside_its_card(self, client):
        iid = healed()
        r = read(client, f"/v2/history?list={NET}&since=")     # every record, whatever its age
        body = r.get_data(as_text=True)
        assert incident_links(body) == [(f"/v2/incident/{iid}?list={NET}", "Open the incident")]
        line = re.search(r'<p class="small tl-links tl-card">.*?</p>', body, re.S).group(0)
        assert ">Open the card</a>" in line and "Open the incident" in line, \
            "the card's link stays, the incident's beside it"
        assert page(client, iid).count("<h1") == 1

    def test_a_decision_alone_has_no_card_and_still_opens_its_incident(self, client):
        iid = cant_fix()
        body = read(client, f"/v2/history?list={NET}&since=").get_data(as_text=True)
        assert incident_links(body) == [(f"/v2/incident/{iid}?list={NET}", "Open the incident")]
        assert ">Open the card</a>" not in body, "a decision alone ran nothing"

    def test_a_heal_row_on_needs_attention_opens_its_incident(self, client, monkeypatch):
        from modules import attention

        iid = cant_fix()
        monkeypatch.setattr(attention, "SOURCES", [attention.heal_source])
        # The heal's lab decides at T0, in 2026-09: the row's window is widened to reach it.
        monkeypatch.setattr(attention, "CANT_FIX_DAYS", 10 ** 5)
        body = read(client, f"/v2/attention?list={NET}").get_data(as_text=True)
        assert incident_links(body) == [(f"/v2/incident/{iid}?list={NET}", "Open the incident")]
        row = body.split(f'data-incident="{iid}"', 1)[0].rsplit('data-attention-row="', 1)[1]
        assert row.startswith("heal:"), "the link is on the incident's own row"

    def test_a_row_about_no_one_incident_links_none(self):
        from modules import attention

        rows = [{"operands": {"list": NET}}, {"operands": {"incident": "hd-0123456789ab"}},
                {"operands": {"incident": "hi-0123456789ab"}}]
        attention._link_incident_pages(NET, rows)
        assert [r.get("incident_page") for r in rows] == [
            None, None, {"id": "hi-0123456789ab", "list": NET}]

    def test_only_an_id_the_page_takes_is_linked(self):
        """A notification's row also names an incident: its value stays words."""
        from modules import history_sources as H

        row = H._event("2026-11-11T00:00:00Z", "notification", "a notice", ["edge-b"],
                       record=[("Incident", "hi-0123456789ab")])
        assert "incident_page" not in row


# ── The operator's test of the page, 2026-11-13: "structure PASSES. Fixes, as one slice" ──

#: The fault each planted drill expects, in its declaration's words.
EXPECTS = "an IPv4 route added on edge-b"


def declare(at=DETECTED - 30):
    """A fault drill on edge-b declared BEFORE its fault (the declaration's one writer,
    `fault_drills.record_declared`), covering the planted incidents' sight at T0 - 1000: its
    record."""
    from modules import fault_drills

    got = fault_drills.record_declared(
        NET, "edge-b", minutes=10, expects=EXPECTS, by="op@example.com",
        actor_verified="access", via="test", now=at,
        inventory=lambda _n, d: {"hostname": d, "_netbox_id": 41})
    assert got["ok"], got
    return got["record"]


def stage(body, key):
    """One of the heal's five stages as drawn: ``(its sentence, its time)``, in words."""
    m = re.search(rf'<li class="run-stage[^"]*" data-stage="{key}".*?<summary>(.*?)</summary>',
                  body, re.S)
    assert m, f"no {key} stage is drawn"
    said = re.search(r'<span class="run-stage-said"[^>]*>(.*?)</span>\s*<span class="run-stage-'
                     r'time">', m.group(1), re.S)
    when = re.search(r'<span class="run-stage-time">(.*)</span>', m.group(1), re.S)
    return text_of(said.group(1)), text_of(when.group(1))


def act_steps(iid):
    _inc, rows, _lines = raw(iid)
    (act_row,) = [r for r in rows if r["row"] == "act"]
    return act_row["steps"]


def heal_with(src, running, kinds=("added_line",)):
    """One incident decided in Auto and acted on by the real act over *src* (an act's fake
    sources), its steps 7 s apart (`Ticking`): its id, healed."""
    auto(NET, now=T0 - 60, kinds=kinds)
    settle(running, triggers=[CFG], claim=False)
    with acts_with(src, clock=Ticking()) as jobs:
        (d,) = DC.run(NET, now=T0, sources=Fake(running))["decided"]
    assert d["outcome"] == "heal", d
    got = acted(jobs[0])
    assert got["outcome"] == "healed", got["words"]
    return d["incident"]


class HeldBGP(FakeAct):
    """The act's sources, whose apply's deploy verify waited out BGP's hold first: *watch* is
    the pipeline's own record of that wait (`pipeline._watch_bgp_hold`, on r3's real
    captures), and the act's clock moves by the seconds it watched, as the deploy's sleep
    moves the wall clock."""

    def __init__(self, running, watch, ospf=None, **kw):
        super().__init__(running, **kw)
        self.watches = {"bgp_watch": watch, "ospf_watch": ospf}
        self.watches = {k: w for k, w in self.watches.items() if w}

    def apply(self, device, **kw):
        inner = kw["after_verify"]

        def after_verify(host, r, ctx):
            from modules.heal import act

            act.time.now += max(w["watched_s"] for w in self.watches.values())
            return inner(host, dict(r, verify=self.watches), ctx)

        return super().apply(device, **dict(kw, after_verify=after_verify))


@pytest.fixture
def bgp_watch(world):
    """The pipeline's verify watching r3's real BGP sessions to their hold time (IOS's 180 s)
    and finding them held: its ``bgp_watch``, as the deploy's row carries it."""
    from modules import pipeline

    ctx, _clock = world(_summary())
    pipeline._stage_verify(ctx)
    watch = ctx.verify_result["x"]["bgp_watch"]
    assert (watch["state"], watch["hold_s"], watch["watched_s"]) == ("converged", 180, 180)
    return watch


class TestADrillSaysSo:
    """1. "A drill's incident says so": a Drill tag beside the state (its fd- id on hover) and
    beside its link on Needs attention, keyed on the tag the incident took at its creation
    (`fault_drills.tag_of`), never on a name; a real incident has none."""

    def test_a_drill_s_incident_carries_the_tag_and_its_drill_s_id(self, client):
        drill = declare()
        iid = healed()
        inc, _rows, _lines = raw(iid)
        assert inc["fault_drill"]["id"] == drill["id"], "the premise: tagged at creation"
        body = page(client, iid)
        # Premise corrected (R5, board R5): the header's facts are a line under the incident
        # card's Details (and its Drill tag also on the card's visible impact line).
        head = body.split('class="inc-head', 1)[1].split("</p>", 1)[0]
        (tag,) = re.findall(r'<span class="inc-drill" data-drill="([^"]+)">(.*?)</span></span>',
                            head, re.S)
        assert tag[0] == drill["id"] and tag[0].startswith("fd-")
        assert text_of(tag[1]) == "Drill"
        hover = unescape(re.search(r'title="([^"]+)"', tag[1]).group(1))
        assert hover.startswith(f"Fault drill {drill['id']}, declared by op before its fault")
        assert EXPECTS in hover and "op@example.com" not in hover
        record = unescape(body.split("inc-record", 1)[1])
        assert f"{drill['id']}, declared by op@example.com: {EXPECTS}" in record

    def test_a_real_incident_never_carries_it(self, client):
        body = page(client, healed())
        assert "inc-drill" not in body and "data-drill" not in body
        assert "Fault drill" not in body

    def test_the_tag_is_the_record_s_never_a_word(self):
        """A drill's id in the words alone tags nothing; the tag on any of the incident's own
        records does."""
        tag = {"id": "fd-0123456789", "declared_by": "op@example.com", "expects": EXPECTS,
               "until": "2026-09-21T14:00:00Z"}
        words = {"incident": {"id": "hi-0123456789ab", "closed_why": "fd-0123456789 drill"},
                 "entry": {"words": "Fault drill fd-0123456789"}, "decisions": []}
        assert IP.drill_tag(words) is None
        for where in ("incident", "entry"):
            assert IP.drill_tag(dict(words, **{where: {"fault_drill": tag}}))["id"] == tag["id"]
        assert IP.drill_tag(dict(words, decisions=[{"fault_drill": tag}]))["id"] == tag["id"]

    def test_needs_attention_s_row_for_a_drill_says_drill_beside_its_link(self, client,
                                                                         monkeypatch):
        from modules import attention

        drill = declare()
        iid = cant_fix()
        monkeypatch.setattr(attention, "SOURCES", [attention.heal_source])
        monkeypatch.setattr(attention, "CANT_FIX_DAYS", 10 ** 5)
        body = read(client, f"/v2/attention?list={NET}").get_data(as_text=True)
        assert incident_links(body) == [(f"/v2/incident/{iid}?list={NET}", "Open the incident")]
        line = re.search(r'<p class="small att-incident">.*?</p>', body, re.S).group(0)
        assert f'data-drill="{drill["id"]}"' in line and text_of(line) == \
            "Open the incident Drill"


class TestItEndsWhenItsFixIsVerified:
    """2. "The incident ends when its fix is verified ... not at 20:42:07": the act stamps its
    store's close with the time its job started, so the header's span and the timeline's
    close are its act's record step, the verify that passed."""

    def test_the_span_and_the_close_are_the_verify_never_the_act_s_start(self, client):
        iid = healed()
        inc, _rows, lines = raw(iid)
        verified = next(s["at"] for s in act_steps(iid)
                        if s["step"] == "record" and s["result"] == "healed")
        taken = next(x["at"] for x in lines if x.get("row") == "taken")
        # Premise corrected (measured 2026-11-18: since C3870 the act closes its incident when
        # it puts its outcome on it, `act.outcome_on_incident`, after the record step: closed
        # 14:15:38 against the verify's 14:15:17 and the take's 14:13:32 on the Ticking clock;
        # the host's record of the time stamped the close at the take): the store's close is
        # still not the verify, so the page drawing the verify is still the page's own choice.
        assert inc["closed_at"] != verified and inc["closed_at"] != taken < verified, \
            "the premise: the store's close is neither the verify nor the act's start"
        body = page(client, iid)
        span = re.search(r'<span class="inc-span">(.*?)</span> <span class="inc-ro">', body,
                         re.S).group(1)
        assert times_in(span) == [iso(inc["triggers"][0]["epoch"]), verified]
        events = re.findall(r"<li>(<time [^>]*>[^<]*</time>): (.*?)</li>",
                            body.split('class="inc-event-list"', 1)[1].split("</ol>", 1)[0])
        closed = [times_in(t) for t, words in events if words == "the incident closed"]
        assert closed == [[verified]], events
        tl = IP.timeline(*model(iid))
        assert (tl["closed"], tl["ended"]) == (verified, verified)
        record = unescape(body.split("inc-record", 1)[1])
        # Kept as recorded: the store's instant (drawn by the clock, the viewer's, the instant
        # itself its datetime; C3290) and its words.
        assert re.search(rf'<time class="clock" datetime="{re.escape(inc["closed_at"])}"[^>]*>'
                         rf'[^<]+</time>: {re.escape(inc["closed_why"])}', record), \
            "kept as recorded"
        assert "<dt>Closed, by its act's record step</dt>" in record

    def test_a_close_no_act_made_is_its_store_s(self, client):
        """A decision that closed its incident (a cleared one) stamped its own time."""
        iid = cant_fix()
        I.close(NET, iid, "nothing: it went back by itself (decision hd-000000000000)", T0 + 9)
        tl = IP.timeline(*model(iid))
        assert tl["closed"] == iso(T0 + 9)


class TestFixingShowsItsWholeDuration:
    """3. "Fixing shows its whole duration, including waits: e.g. "applied 3 lines (11 s),
    then waited out r3's BGP hold (180 s)", from the recorded step times."""

    def test_the_apply_ends_where_the_next_step_began(self, client):
        from modules.run_stepper import duration_words

        iid = healed()
        steps = act_steps(iid)
        (apply,) = [s for s in steps if s["step"] == "apply"]
        intent = next(s for s in steps if s["step"] == "intent")
        first = min(seconds(s["at"]) for s in steps if s.get("at"))
        # Premise corrected (C3178): the act ends its apply in place, where the step after it
        # (the intent read) began; before it wrote no end, and the page read the same instant.
        assert apply["result"] == "ok" and apply["at"] == intent["at"], (apply, intent)
        said, when = stage(page(client, iid), "fixing")
        assert said == "Applied 1 line to edge-b"
        assert when.endswith(" · " + duration_words(seconds(intent["at"]) - first)), when

    def test_a_wait_the_deploy_s_verify_made_is_said_inside_it(self, client, bgp_watch):
        from modules.run_stepper import duration_words

        iid = heal_with(HeldBGP(GOLDEN + ROUTE4, bgp_watch), GOLDEN + ROUTE4)
        steps = act_steps(iid)
        intent = next(s for s in steps if s["step"] == "intent")
        assert intent["bgp_hold"] == {"hold_s": 180, "watched_s": 180}
        whole = seconds(intent["at"]) - min(seconds(s["at"]) for s in steps if s.get("at"))
        said, when = stage(page(client, iid), "fixing")
        assert said == (f"Applied 1 line to edge-b ({duration_words(whole - 180)}), then "
                        "waited out edge-b's BGP hold (3 min)"), said
        assert when.endswith(" · " + duration_words(whole)) and whole > 180, when


    @pytest.mark.parametrize("dead,said", [(40, "BGP hold (3 min)"),
                                           (240, "OSPF timer (4 min)")])
    def test_the_longer_of_bgp_s_and_ospf_s_waits_is_the_one_said(self, client, bgp_watch, dead,
                                                                  said):
        """Both count from the push, so the longer holds the shorter (C1958)."""
        iid = heal_with(HeldBGP(GOLDEN + ROUTE4, bgp_watch, ospf={
            "state": "converged", "dead_s": dead, "watched_s": dead}), GOLDEN + ROUTE4)
        text, _when = stage(page(client, iid), "fixing")
        assert text.endswith(f", then waited out edge-b's {said}"), text

    def test_ospf_s_wait_alone_is_said(self, client):
        iid = heal_with(HeldBGP(GOLDEN + ROUTE4, None, ospf={
            "state": "converged", "dead_s": 40, "watched_s": 40}), GOLDEN + ROUTE4)
        text, _when = stage(page(client, iid), "fixing")
        assert text.endswith(", then waited out edge-b's OSPF timer (40 s)"), text


class TestOneDuration:
    """4. "One duration everywhere": TIME TO REPAIR and Done from the same two recorded times
    (the first trigger's receive time, the act's record step), by one function, in one
    format."""

    def test_time_to_repair_and_done_say_one_duration(self, client):
        from modules.run_stepper import duration_words

        iid = healed()
        inc, _rows, _lines = raw(iid)
        verified = next(s["at"] for s in act_steps(iid) if s["step"] == "record")
        ttr = seconds(verified) - int(inc["triggers"][0]["epoch"])
        assert int(inc["opened_epoch"]) != int(inc["triggers"][0]["epoch"]), \
            "the premise: Mercury's sight and the trigger's receive time differ"
        body = page(client, iid)
        assert text_of(cell(body, "ttr")).split(" · ")[0].endswith(
            f"{ttr:,} s ({duration_words(ttr)})")
        said, _when = stage(body, "done")
        assert said == f"Healed and verified in {duration_words(ttr)}", said

    def test_no_time_is_worded_in_python(self, client):
        body = page(client, healed())
        hover = unescape(re.search(r'data-cell="ttr" title="([^"]+)"', body).group(1))
        assert hover.startswith("From Detected, when ") and "to Verified, when" in hover
        assert "UTC" not in hover and not re.search(r"\d\d:\d\d", hover), hover

    def test_the_one_format_reaches_days(self):
        from modules.run_stepper import duration_words

        assert [duration_words(s) for s in (45, 399, 3780, 330612, 86400)] == [
            "45 s", "6 min 39 s", "1 h 3 min", "3 d 19 h 50 min", "1 d"]


class TestLinesAsAPersonCountsThem:
    """5. "3 lines, not 4": a sub-mode's exit is not a line re-applied; one count
    (`deploy.config_line_count`) wherever the count is drawn."""

    APPLET = ("event manager applet HB\n event timer watchdog time 60\n"
              " action 1 syslog msg heartbeat\n")

    def test_a_stanza_put_back_is_its_three_lines(self, client):
        running = GOLDEN.replace(self.APPLET, "")
        iid = heal_with(FakeAct(running), running, kinds=("missing_line",))
        _inc, entry, _d = model(iid)
        assert entry["program"][-1] == "exit" and len(entry["program"]) == 4, \
            "the premise: the program sends the applet's three lines and the exit"
        body = page(client, iid)
        said, _when = stage(body, "fixing")
        assert said == "Applied 3 lines to edge-b", said
        record = unescape(body.split("inc-record", 1)[1])
        assert re.search(r"<dt>Program</dt><dd>3 line\(s\), hash ", record)
        decided = next(s for s in entry["steps"] if s["step"] == "classify")
        plan = next(s for s in act_steps(iid) if s["step"] == "plan")
        assert "the fix 3 line(s)" in decided["words"] and ": 3 line(s)," in plan["words"]

    def test_the_count_leaves_out_every_sub_mode_exit(self):
        from modules.nsot import receipts
        from modules.nsot.deploy import config_line_count

        program = ["router bgp 65001", " address-family ipv4", "  neighbor 192.0.2.1 activate",
                   " exit-address-family", "exit", "!", "", "ipv6 route 2001:db8:9::/48 Null0"]
        assert config_line_count(program) == 4
        assert receipts.config_lines({"program": program}) == 4, "the receipt's count is it"


class TestTheTagAndTheEndInARealBrowser:
    """In Firefox (where one runs; skipped naming why elsewhere): a drill's page shows its Drill
    tag beside the state, its drill's id on hover, and the header's span and the timeline's
    close end at the verify that passed; once the drill is ended, the page drawn again when
    self-healing announces keeps the tag (the incident's, from its creation) and the end."""

    #: What the page draws of the tag and the end, read in the browser.
    READ = ("var t = document.querySelector('.inc-head .inc-line .inc-drill .badge');"
            "var s = document.querySelectorAll('.inc-span time');"
            "var c = Array.prototype.filter.call(document.querySelectorAll('.inc-event-list li'),"
            " function (l) { return /: the incident closed$/.test(l.textContent); });"
            "return t && [t.textContent, t.title, t.getBoundingClientRect().width > 0,"
            " t.closest('.inc-drill').previousElementSibling.dataset.state,"
            " s.length && s[s.length - 1].getAttribute('datetime'),"
            " c.map(function (l) { return l.querySelector('time').getAttribute('datetime'); })]")

    def test_the_drill_tag_and_the_end_are_drawn_and_kept(self, client):
        from modules import fault_drills
        from tests import browser

        ok, why = browser.available()
        if not ok:
            pytest.skip(f"no real browser here ({why}); the page's own checks above still run")
        import app as APP

        drill = declare()
        iid = healed()
        verified = next(s["at"] for s in act_steps(iid) if s["step"] == "record")
        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                b.go(srv.url(f"/v2/incident/{iid}?list={NET}"))
                first = b.wait_for(self.READ)
                ended = fault_drills.record_ended(NET, drill["id"], by="op@example.com",
                                                  actor_verified="access", via="test",
                                                  now=T0 - 900)
                assert ended["ok"], ended
                # Self-healing's announcement, as the page's relay fires it; the region's own
                # request answered and settled is the redraw.
                b.js("window.__incDrawn = 0; document.body.addEventListener('htmx:afterSettle',"
                     " function (e) { var d = e.detail || {}; var p = (d.pathInfo || {})"
                     ".requestPath || (d.requestConfig || {}).path || '';"
                     " if (p.indexOf('/v2/incident/') === 0) window.__incDrawn++; });"
                     "document.body.dispatchEvent(new CustomEvent('nmas:drift')); return 1")
                again = b.wait_for("return window.__incDrawn > 0 && (function () {"
                                   + self.READ + "})()", 15)
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        assert first[0] == "Drill" and first[2], first
        assert first[1].startswith(f"Fault drill {drill['id']}, declared by op"), first
        assert first[3] == "fixed", "the tag sits beside the state"
        assert first[4:] == [verified, [verified]], "the span and the close end at the verify"
        assert again == first, "ending the drill changes no incident already tagged"


def test_the_timings_line_says_the_one_duration_never_seconds(client):  # noqa: F811
    """Timings is a section of its own after the story (Stage 5 step 4, slice 3), its line in
    view: it says the time to repair in the stepper's one duration, as the story's Next does
    (C4034), never the count of seconds (C4267)."""
    iid = healed()
    body = page(client, iid)
    m = re.search(r"<summary>Timings · repaired in ([^<]+)</summary>", body)
    model = IP.page(NET, iid, attention={})
    assert model["ttr"]["seconds"] >= 60, model["ttr"]
    assert m and m.group(1) == RS.duration_words(model["ttr"]["seconds"]), m and m.group(1)
    assert not re.fullmatch(r"[\d,]+ s", m.group(1))


# ── The progress rail under the title (the UX fork's step 9a, board incident-rail) ──────────

def rail_of(body):
    """The rail's stages as drawn: ``[(name, state)]``, under the title and before the action."""
    m = re.search(r'<ol class="inc-progress" aria-label="Progress" data-rail>(.*?)</ol>', body,
                  re.S)
    assert m, "the rail is drawn"
    head = body.index('id="inc-title"')
    assert head < m.start() < body.index('data-bluf="fix"'), "under the title, before the action"
    return re.findall(r'data-stage="([^"]+)" data-state="([a-z]+)"', m.group(1))


class TestTheProgressRail:
    def _lifecycle(self, iid):
        """The stages the story computes for *iid*, read from the model's own builder."""
        return [(n["name"], n["state"]) for n in IP.page(NET, iid)["story"]["lifecycle"]
                if n["state"] != "skip"]

    def test_a_healed_incident_draws_every_stage_it_needed_done(self, client):
        iid = healed()
        drawn = rail_of(page(client, iid))
        assert drawn == self._lifecycle(iid)
        assert drawn[0] == ("Detected", "done") and drawn[-1] == ("Healed", "done"), drawn
        assert all(s == "done" for _n, s in drawn), "nothing left to do on a healed incident"

    def test_a_rolled_back_fix_draws_its_stage_failed(self, client):
        iid = rolled_back()
        drawn = rail_of(page(client, iid))
        assert drawn == self._lifecycle(iid)
        assert "failed" in [s for _n, s in drawn], drawn
        assert ("Healed", "done") not in drawn, "a failed verify never reads healed"

    def test_an_incident_mercury_is_still_reading_draws_detected_alone_done(self, client):
        """While Mercury still reads the device (`status`: watching), nothing after Detected
        has started: the rail draws no stage as now, as its Timeline does."""
        got = I.sight(NET, "edge-b", CFG, now=T0 - 1000)
        drawn = rail_of(page(client, got["incident"]))
        assert drawn == self._lifecycle(got["incident"])
        assert drawn[0] == ("Detected", "done")
        assert all(s == "todo" for _n, s in drawn[1:]), drawn


def needs(iid: str, key: str) -> str:
    """*iid*'s can't-fix decision given the guard self-healing's 13f records when the device
    lacks *key* (`bounce`'s guard record: its words and ``needs``), in the decision store."""
    p = DS.path(NET)
    with open(p, encoding="utf-8") as fh:
        rows = [json.loads(x) for x in fh if x.strip()]
    for r in rows:
        if r.get("incident") == iid and r.get("outcome") == "cant_fix":
            r["guard"] = {"guard": "13f", "name": "a device-side repair route", "needs": key,
                          "words": "Not bounced: edge-b has no configuration archive in its "
                                   "intent"}
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("".join(json.dumps(r) + "\n" for r in rows))
    return iid


class TestThePrerequisiteOffer:
    """C4470 (board prerequisite-offer): a can't-fix whose guard names a configuration the
    device lacks offers Configure it… and Cancel under What to do; any other draws none."""

    def test_guard_13f_s_archive_offers_configure_it_and_cancel(self, client):
        body = page(client, needs(cant_fix(), "archive"))
        slot = re.search(r'<div id="prereq-archive-edge-b" class="prereq-offer" '
                         r'data-prereq-state="offer">.*?</div>', body, re.S)
        assert slot, "the offer is drawn under What to do"
        html = unescape(slot.group(0))
        assert "<strong>edge-b has no configuration archive.</strong>" in html
        assert (f'hx-get="/v2/device/edge-b/prerequisite/archive?list={NET}"') in html
        assert f"/v2/device/edge-b/prerequisite/archive?list={NET}&close=1" in html
        assert ">Configure it…<" in html and ">Cancel<" in html
        at = body.index('id="prereq-archive-edge-b"')
        act = body.rfind('class="inc-act"', 0, at)
        assert act > -1 and body.find("</div>", act, at) == -1, \
            "the card's one action (board A), never folded under Details"
        assert body.rfind('id="inc-details"', 0, at) == -1 and ">Open edge-b</a>" not in \
            body[act:at + 2000], "in place of Open edge-b, before the card's Details"

    def test_a_can_t_fix_naming_no_prerequisite_offers_none(self, client):
        body = page(client, cant_fix())
        assert "prereq-offer" not in body


class TestARecordTimeIsParsedOnce:
    """C4635: `_epoch` keeps each text's answer, the same answer `strptime` gives."""

    TEXTS = ("2026-11-11T18:05:12Z", "2026-11-11T18:05:12.123456+00:00", "2026-1-5T3:4:5",
             "", None, "not a time", "2026-13-40T99:99:99", 1700000000.0, "2026-11-11")

    @staticmethod
    def _whole(iso):
        try:
            return calendar.timegm(time.strptime(str(iso or "")[:19], "%Y-%m-%dT%H:%M:%S"))
        except (ValueError, OverflowError):
            return None

    def test_each_answer_is_strptime_s_and_a_second_ask_parses_nothing(self, monkeypatch):
        IP._EPOCHS.clear()
        assert [IP._epoch(t) for t in self.TEXTS] == [self._whole(t) for t in self.TEXTS]
        real, parsed = time.strptime, []
        monkeypatch.setattr(time, "strptime",
                            lambda *a: parsed.append(a[0]) or real(*a))
        assert [IP._epoch(t) for t in self.TEXTS] == [self._whole(t) for t in self.TEXTS]
        assert len(parsed) == len(self.TEXTS), "the kept answers were parsed again"

    def test_what_is_kept_is_cleared_whole_past_its_bound(self, monkeypatch):
        IP._EPOCHS.clear()
        monkeypatch.setattr(IP, "_EPOCHS_KEPT", 3)
        for s in range(5):
            IP._epoch(f"2026-11-11T18:05:0{s}Z")
        assert len(IP._EPOCHS) <= 3
        assert IP._epoch("2026-11-11T18:05:04Z") == self._whole("2026-11-11T18:05:04Z")


class TestThePastIndex:
    """C4637: `with_past_kept` and `pruned_record` answer from one index of the store's
    answer as they answer scanning it."""

    @staticmethod
    def _got(closed=3):
        held = ([{"id": f"hi-{i:012x}", "state": "closed"} for i in range(closed)]
                + [{"id": "hi-00000000aaaa", "state": "watching"}])
        pruned = [{"id": "hi-00000000bbbb", "state": "closed", "n": 1},
                  {"id": "hi-00000000bbbb", "state": "closed", "n": 2},
                  {"id": "hi-00000000cccc", "state": "closed", "folded_into": "hi-x"}]
        return {"state": "ok", "incidents": held, "pruned": pruned}

    IDS = ("hi-000000000000", "hi-00000000aaaa", "hi-00000000bbbb", "hi-00000000cccc",
           "hi-00000000dddd", "", None)

    @staticmethod
    def _scanned(entry, got, iid, cap):
        """The rule as the scans read it before the index (C4519, C4524), written here."""
        held, pruned = got["incidents"], got["pruned"]
        if any(i.get("id") == iid for i in held) or any(t.get("id") == iid for t in pruned):
            return entry
        if sum(1 for i in held if i.get("state") == "closed") < cap:
            return entry
        return dict(entry, **{IP.PAST_KEPT: True})

    def test_each_answer_is_the_scan_s(self, monkeypatch):
        from modules.heal import incidents
        for closed, cap in ((3, 3), (3, 4), (0, 1)):
            monkeypatch.setattr(incidents, "CLOSED_KEPT", cap)
            got = self._got(closed)
            ix = IP.past_index(got)
            for iid in self.IDS:
                entry = {"incident": iid, "device": "edge-b"}
                want = self._scanned(entry, got, iid, cap)
                assert IP.with_past_kept(entry, got, iid, ix) == want, (closed, cap, iid)
                assert IP.with_past_kept(entry, got, iid) == want, (closed, cap, iid)
                assert IP.pruned_record(got, iid, ix) == IP.pruned_record(got, iid), iid
        assert IP.pruned_record(self._got(), "hi-00000000bbbb", IP.past_index(
            self._got()))["n"] == 1, "the first tombstone of an id, as the scan finds it"

    def test_a_store_past_its_cap_marks_an_entry_it_holds_no_record_of(self, monkeypatch):
        from modules.heal import incidents
        monkeypatch.setattr(incidents, "CLOSED_KEPT", 3)
        got = self._got(3)
        entry = {"incident": "hi-00000000dddd"}
        assert IP.with_past_kept(entry, got, "hi-00000000dddd",
                                 IP.past_index(got))[IP.PAST_KEPT] is True
        assert IP.PAST_KEPT not in IP.with_past_kept(entry, got, "hi-00000000aaaa",
                                                     IP.past_index(got))
