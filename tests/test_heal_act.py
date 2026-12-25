"""Heal to intent's act and verify (`modules/heal/act.py`, and the heal's arguments to
`routes.deploy.plan_devices` and `apply_batch`; board H, part H4, docs/HEAL_TO_INTENT.md
section 4 steps 3 to 5, sections 8 and 11, N9, N12, N13, C2402), no network, no device.

- **The stops again at apply:** dry run sends nothing; a policy that moved, a kind no longer
  allowed, a halt, planned work, a network not marked lab, and no confirming person each
  refuse with nothing sent, naming both operands.
- **Plan against the heal's own read:** the program recomputed from a fresh read and refused
  unless its hash is the decision's, naming what moved; THE plan, with that read as its
  capture source, refused unless its program is the heal's byte for byte.
- **C2402:** every removal carries the policy's words as its stated reason, in the hash and the
  receipt; any dangerous line refuses the heal.
- **Apply as the policy:** the setter the actor, ``policy`` its kind, the device held by name;
  stage 4 compares the device with the heal's read, and a device changed again is refused.
- **Verify:** each healed unit at intent or what landed is undone; a removed feature's symptom
  (N13) still there rolls back; any other is kept, amber; unreadable is partial; the golden
  read again.
- **Record:** the outcome recorded, the incident closed; a rollback or a send neither verified
  nor rolled back halts the network.
- **Through the real plan and apply** (the transport spied, stage 4 real against a fake
  session): what was decided is what reaches the wire, IPv4 and IPv6 alike, and the receipt
  names the heal, its policy and the removal's stated reason.
"""
import contextlib
import os
import time

import pytest

from tests.test_heal_decide import (Fake, GOLDEN, PLATFORM, ROUTE4, ROUTE6, changed,
                                    settle)
from tests.test_heal_decide import lab  # the fixture, named by each test below
from tests.test_heal_policy import T0, auto, confirm, iso
from tests.test_sdn_connections import networks  # the fixture `lab` builds on
from tests.test_heal_triggers import _Lazy
from tests import test_duplicate_router_id as DUP  # R8's real log lines, read by the reader
from tests import test_grafana_reader as GR  # the real Grafana capture, its loader and edits

A, DC, DS, I, K = (_Lazy("act"), _Lazy("decide"), _Lazy("decisions"), _Lazy("incidents"),
                   _Lazy("kinds"))
TR = _Lazy("triggers")
SETTER = "admin@example.com"
LOAD = " ip ospf cost 10\n"
ADJ = {"kind": "adjacency", "key": "adj:1", "epoch": T0 - 900, "at": iso(T0 - 900),
       "source": "adjacencies", "protocol": "OSPF", "related": ["core-a"],
       "words": "the OSPF adjacency edge-b – core-a is down"}
CFG = {"kind": "config_change", "key": "cfg:1", "epoch": T0 - 1000, "at": iso(T0 - 1000),
       "attribution": {"by": "outside"},
       "person": {"user": "alice", "words": "the line names the account alice on vty0"},
       "words": "CONFIG_I"}


@pytest.fixture(autouse=True)
def no_host_addresses(monkeypatch):
    monkeypatch.setattr("modules.nsot.removal.host_addresses", lambda: ["192.0.2.60"])


class FakeAct:
    """The act's sources: the decision's fake for the device, THE plan as the program's own
    computation (`routes.deploy._program`) and an apply that runs the check after verify on
    *post* (the read after the change, the healed configuration unless given)."""

    def __init__(self, running, *, post=None, recheck="clean", symptom=None, plan=None,
                 result=None, mode=None, planned=None, golden=GOLDEN, intended=GOLDEN,
                 read_error="", commit="c" * 40, saved=None, at=T0 + 5):
        self.d = Fake(running, golden=golden, intended=intended, read_error=read_error)
        # The act's clock (e400a31f): its stops are judged again at `clock()` once the device
        # is held, and the hold's wait counts by it. The test's time, never the wall clock, so
        # an AUTO confirmed for an hour around T0 is in force; `sleep` moves it. *at*: the
        # time the test acts at.
        self.t = float(at)
        self.running, self.post, self.recheck = running, post, recheck
        self._symptom, self._plan, self._result = symptom, plan, result
        self._mode, self._planned, self.commit, self.saved = mode, planned, commit, saved
        self.plan_kw = self.apply_kw = None
        self.symptoms, self.symptoms_in_apply, self.in_apply = 0, 0, False

    def __getattr__(self, name):
        return getattr(self.d, name)

    def clock(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds

    def mode(self, now):
        from modules.heal import policy

        got = policy.current("Default", now)
        return self._mode(got) if self._mode else got

    def planned(self, device, now):
        return self._planned

    def plan(self, device, **kw):
        from modules.nsot import authorisation
        from modules.nsot.deploy import command_fingerprint
        from routes.deploy import _capture_hash, _program

        self.plan_kw = kw
        src = kw["capture"][device]
        full = _program(src["intended"], src["text"], kw["remove"][device], {"ip": "192.0.2.6"},
                        PLATFORM)
        auth = kw["authorise"][device]
        entry = {"device": device, "deployable": True, "commands": full["commands"],
                 "capture_hash": _capture_hash(src["text"]),
                 "command_hash": command_fingerprint(full["commands"], auth, full["ids"], ()),
                 "authorisation_ok": not authorisation.problems(full["commands"], auth,
                                                                 full["keys"]),
                 "expected_effects": {"reach_lost": None}}
        return self._plan(entry) if self._plan else entry

    def apply(self, device, **kw):
        self.apply_kw = kw
        post = self.post if self.post is not None else K._stored(GOLDEN)
        r = {"device": device, "outcome": "deployed", "commands": ["x"], "stage": "",
             "golden_pending": [{"config_text": post}], "heal": dict(kw["heal"][device]),
             "saved_startup": self.saved or {"ok": True}}
        if self._result:
            r.update(self._result)
        elif r["outcome"] == "deployed":
            self.in_apply = True
            verdict = kw["after_verify"](device, r, None)
            self.in_apply = False
            r["heal"].update(verdict.get("record") or {})
            if verdict.get("rollback"):
                r.update(outcome="failed", stage="after_verify", reason=verdict["rollback"],
                         rolled_back=True, rollback_outcome={"state": "restored"})
        return {"results": [r], "golden": {"commit": self.commit} if r["outcome"] == "deployed"
                else {}}

    def symptom(self, device, triggers, since):
        self.symptoms += 1
        self.symptoms_in_apply += int(self.in_apply)
        return self._symptom or {"state": "none", "words": "no symptom named"}

    def intent_state(self, device, text, platform):
        return {"state": "match", "words": "matches"}

    def golden_recheck(self, device, by):
        return {"state": self.recheck}


def decided(running, *, triggers=None, kinds=("added_line",)):
    """A heal decision on edge-b, made in AUTO by the real decision, recorded: its id."""
    auto("Default", now=T0 - 60, kinds=kinds)
    inc = settle(running, triggers=triggers)
    d = DC.decide_one("Default", inc, now=T0, sources=Fake(running))
    assert d["outcome"] == "heal", d["words"]
    return DS.record("Default", d, T0)


def act(running, decision=None, **kw):
    src = FakeAct(running, **kw)
    d = decision or decided(running)
    return A.act_one("Default", d["id"], now=T0 + 5, sources=src), src, d


class _ClockOf:
    """The act module's `time` while a decided heal's job runs: ``time()`` is *src*'s clock
    (`FakeAct.clock`), everything else the real `time`."""

    def __init__(self, src):
        self.src = src

    def time(self):
        return self.src.clock()

    def __getattr__(self, name):
        return getattr(time, name)


@contextlib.contextmanager
def acts_with(src, *, clock=None, wait_s=60.0):
    """The decision's pass starts each heal it decides at once, as its own job (item 4, the
    operator, 2026-11-16; C3865: `decide.run` calls `act.start_decided`, which holds the
    decision's mark, takes it and starts `act.start`): inside this, that job is the real
    `act.start` over *src*, the test's sources, with the act's clock the test's (*clock*,
    else *src*'s), and the pass waits for it (*wait_s*, None: not waited), so what the act did
    is recorded when the pass returns. Yields the started jobs' ids, in order (`acted` reads
    each one's answer). Without it the pass's job would read the real device sources."""
    from modules.heal import act
    from modules.nsot import capture_job

    real, jobs = act.start, []

    def start(network, decision, sources=None):
        job = real(network, decision, sources=src)
        jobs.append(job)
        if wait_s is not None:
            assert capture_job.wait(job, wait_s), (
                f"the heal of {decision.get('device')} was still running after {wait_s} s")
        return job
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(act, "start", start)
        mp.setattr(act, "time", clock if clock is not None else _ClockOf(src))
        yield jobs


def acted(job):
    """The act's answer (`act.apply_decision`'s, as `act_one` returns it) from its job."""
    from modules.nsot import capture_job

    got = capture_job.get(job) or {}
    assert got.get("state") == "done", f"the heal's job {job}: {got.get('state')} " \
                                       f"{got.get('error')}"
    return got["payload"]["result"]


def applied(decision_id):
    return DS.find("Default", decision_id).get("applied") or {}


# ── A heal through the plan and the apply ───────────────────────────────────────────────────

class TestTheHeal:
    @pytest.mark.parametrize("route, line", [
        (ROUTE4, "no ip route 192.0.2.128 255.255.255.128 192.0.2.10"),
        (ROUTE6, "no ipv6 route 2001:db8:9::/48 2001:db8:0:7::2")])
    def test_an_added_route_is_removed_as_the_policy(self, lab, route, line):
        got, src, d = act(GOLDEN + route)
        assert got["outcome"] == "healed", got["words"]
        kw = src.apply_kw
        assert (kw["actor"], kw["actor_kind"]) == (SETTER, "policy")
        # Board E2a: the words name the policy's setter by display name (the part of their
        # identity before the "@"); the identity itself is the actor, and each row's own field.
        assert "heal to intent (policy set by admin)" == kw["hold_detail"]
        entry = src.plan("edge-b", **src.plan_kw)
        assert entry["commands"] == [line] == d["program"]
        assert kw["command_hashes"] == {"edge-b": entry["command_hash"]}
        assert kw["confirmations"] == {"edge-b": entry["capture_hash"]}
        assert kw["capture"]["edge-b"]["text"] == K._stored(GOLDEN + route), \
            "planned against the heal's own read, never the stored capture"
        assert kw["heal"]["edge-b"]["policy"]["by"] == SETTER
        assert kw["heal"]["edge-b"]["person"]["user"] == "alice", "N12: the person named"
        assert applied(d["id"])["outcome"] == "healed"
        (inc,) = I.read("Default")["incidents"]
        assert inc["state"] == "closed" and d["id"] in inc["closed_why"]

    def test_its_rows_name_the_setter_by_display_name_and_keep_the_identity_beside(self, lab):
        """Board E2a: a heal's words name the policy's setter by display name (the part of
        their identity before the "@"); the identity is each row's own `policy_by`, and each
        step's that names them, so no screen needs to read it out of the words. The apply
        still acts as the identity."""
        from modules.heal import steplog
        got, src, _d = act(GOLDEN + ROUTE4)
        assert got["outcome"] == "healed", got["words"]
        assert src.apply_kw["actor"] == SETTER
        rows = {r["row"]: r for r in steplog.read("Default")["rows"]
                if r["row"] in ("started", "act")}
        for name in ("started", "act"):
            assert rows[name]["by"] == "heal to intent (policy set by admin)", name
            assert rows[name].get("policy_by") == SETTER, name
            assert rows[name]["policy"]["by"] == SETTER, "the policy the row stands on, as before"
        named = [s for s in got["steps"] if "policy set by" in s["words"]]
        assert [s["step"] for s in named] == ["take", "apply"]
        assert [s["words"] for s in named] == [
            "taken by heal to intent (policy set by admin)",
            # C3178: the apply begun with these words ends in place, its outcome after them.
            "as the policy set by admin, holding edge-b; deployed: 1 line(s) sent"]
        assert all(s.get("policy_by") == SETTER for s in named)
        assert SETTER not in " ".join(s["words"] for s in got["steps"])

    def test_a_missing_line_is_re_applied_from_the_golden(self, lab):
        running = changed(("logging host 192.0.2.50\n", ""))
        auto("Default", now=T0 - 60, kinds=("missing_line",))
        inc = settle(running)
        d = DS.record("Default", DC.decide_one("Default", inc, now=T0,
                                               sources=Fake(running)), T0)
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=FakeAct(running))
        assert got["outcome"] == "healed" and d["program"] == ["logging host 192.0.2.50"]

    def test_the_steps_are_the_modules_own(self, lab):
        got, _src, _d = act(GOLDEN + ROUTE4)
        names = [s["step"] for s in got["steps"]]
        assert set(names) <= {n for n, _w in A.STEPS}, names
        assert names[:6] == ["take", "stops", "read", "plan", "authorise", "apply"]
        assert names[-3:] == ["golden", "symptom", "record"], names
        assert {"intent", "saved"} <= set(names)

    def test_c3171_every_step_has_its_time_the_take_step_too(self, lab):
        """C3171: the act's first step, Take decision, records its time as every later step
        does, so its line under Fixing is drawn with one."""
        got, _src, _d = act(GOLDEN + ROUTE4)
        untimed = [s["step"] for s in got["steps"] if not s.get("at")]
        assert got["steps"][0]["step"] == "take" and untimed == [], untimed

    def test_the_golden_step_says_the_documentation_was_updated_and_tested(self, lab):
        """Lab 10 (3): the step a person reads names what was updated (the golden, by its
        commit) and how it was tested (the config check before the commit, the configuration
        repository's CI on its push, and the device read again). Since the tail (e400a31f,
        decision (b): the golden's commit and the read again are their own steps under Fixed),
        the commit step says the config check passed and the golden step the read again."""
        got, _src, _d = act(GOLDEN + ROUTE4)
        (g,) = [s for s in got["steps"] if s["step"] == "golden"]
        (c,) = [s for s in got["steps"] if s["step"] == "commit"]
        assert (g["result"], c["result"]) == ("ok", "ok")
        assert g["words"].startswith("At its golden: documentation updated and tested, saved config ")
        assert "config check passed" in c["words"] and "read again matches it" in g["words"]

    def test_a_decision_is_taken_once(self, lab):
        d = decided(GOLDEN + ROUTE4)
        A.act_one("Default", d["id"], now=T0 + 5, sources=FakeAct(GOLDEN + ROUTE4))
        again = A.act_one("Default", d["id"], now=T0 + 6, sources=FakeAct(GOLDEN + ROUTE4))
        assert again["sent"] is False and "was taken by" in again["words"]


# ── The stops, again at apply ───────────────────────────────────────────────────────────────

class TestTheStops:
    def test_dry_run_sends_nothing(self, lab):
        d = decided(GOLDEN + ROUTE4)
        confirm("Default", now=T0, heal_mode="dry_run")
        got, src, _d = act(GOLDEN + ROUTE4, decision=d)
        assert got["outcome"] == "refused" and src.apply_kw is None
        assert "only AUTO sends a heal" in got["words"]

    def test_a_policy_that_moved_since_the_decision(self, lab):
        """The policy's fingerprint is judged again at act time (the operator's ruling 4,
        2026-11-18, C4043: "Bring back: ... the act-time 'policy moved' check", which 70e89a47
        had removed): a policy confirmed again since the decision refuses the act, naming the
        fingerprint decided under and the one now, and nothing is sent."""
        from modules.heal import policy
        d = decided(GOLDEN + ROUTE4)
        auto("Default", now=T0, kinds=("added_line", "missing_line"))
        now = policy.current("Default", T0 + 5)["fingerprint"]
        assert now != d["policy"]["fingerprint"]
        got, src, _d = act(GOLDEN + ROUTE4, decision=d)
        assert got["outcome"] == "refused" and src.apply_kw is None, got["words"]
        assert "the policy moved since the decision (decided under" in got["words"]
        assert d["policy"]["fingerprint"] in got["words"] and now in got["words"], got["words"]

    def test_a_kind_no_longer_allowed(self, lab):
        d = decided(GOLDEN + ROUTE4)
        got, src, _d = act(GOLDEN + ROUTE4, decision=d, mode=lambda m: dict(
            m, kinds_auto=["missing_line"]))
        assert "added_line is no longer allowed AUTO" in got["words"] and src.apply_kw is None

    def test_a_network_not_marked_lab(self, lab):
        """The lab-stage gate at apply is removed (70e89a47, round 2): a network marked
        production heals in Auto as a lab one does."""
        d = decided(GOLDEN + ROUTE4)
        got, src, _d = act(GOLDEN + ROUTE4, decision=d, mode=lambda m: dict(
            m, stage={"stage": "production"}))
        assert got["outcome"] == "healed" and src.apply_kw is not None, got["words"]
        assert "not lab" not in got["words"]

    def test_a_halt_in_force(self, lab):
        """A halt stops nothing (70e89a47, round 2: every halt removed from the heal path;
        Off and Stop everywhere are the stops): with a halt recorded the act heals."""
        d = decided(GOLDEN + ROUTE4)
        DS.halt("Default", guard=10, name="rate", words="six an hour", operands={}, now=T0)
        got, src, _d = act(GOLDEN + ROUTE4, decision=d)
        assert got["outcome"] == "healed" and src.apply_kw is not None, got["words"]
        assert "halted by guard 10" not in got["words"]

    def test_planned_work(self, lab, monkeypatch):
        """A planned window a person declared still stops the act (70e89a47 keeps "a PERSON's
        planned windows"), read through guard 3's seam (`restarts.explained_by_person`), never
        the sources' own planned read; nothing is sent."""
        d = decided(GOLDEN + ROUTE4)
        monkeypatch.setattr("modules.restarts.explained_by_person", lambda dev, n, now, **kw: {
            "end": T0 + 300, "words": "edge-b is restarting"})
        got, src, _d = act(GOLDEN + ROUTE4, decision=d)
        assert "guard 3, planned work: edge-b is restarting" in got["words"]
        assert got["outcome"] == "refused" and src.apply_kw is None

    def test_no_confirming_person(self, lab):
        """A heal applies only under a policy with an accountable person (the operator's ruling
        4, 2026-11-18, C4043: "Bring back: ... an accountable person on the policy", which
        70e89a47 had removed): a decision whose policy names no confirming person is refused at
        the act, naming the policy and the missing person, and nothing is sent."""
        d = decided(GOLDEN + ROUTE4)
        nobody = dict(d, policy=dict(d["policy"], by=None))
        src = FakeAct(GOLDEN + ROUTE4)
        got = A.apply_decision("Default", nobody, now=T0 + 5, sources=src)
        assert got["outcome"] == "refused" and src.apply_kw is None, got["words"]
        assert "nobody is accountable" in got["words"], got["words"]
        assert d["policy"]["fingerprint"] in got["words"], got["words"]

    def test_a_failed_read(self, lab):
        got, src, _d = act(GOLDEN + ROUTE4, read_error="timed out")
        assert got["outcome"] == "refused" and "timed out" in got["words"]
        assert src.apply_kw is None

    def test_a_switch_its_controller_manages_is_refused_by_the_authority_rule(self, lab):
        """C4047: the restore asks the SDN authority as the command-plan runner does (C4005),
        naming the controller, and sends nothing."""
        d = decided(GOLDEN + ROUTE4)

        class Managed(FakeAct):
            def device(self, device):
                return dict(self.d.device(device), platform="openflow via lab-controller")
        src = Managed(GOLDEN + ROUTE4)
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=src)
        assert got["outcome"] == "refused" and src.apply_kw is None, got["words"]
        assert "is managed by its controller, lab-controller" in got["words"], got["words"]
        assert got["words"].endswith("Nothing was sent")


# ── The program, against the heal's own read ────────────────────────────────────────────────

class TestTheProgram:
    def test_a_device_moved_since_the_decision_is_refused_naming_what(self, lab):
        d = decided(GOLDEN + ROUTE4)
        got, src, _d = act(GOLDEN + ROUTE6, decision=d)
        assert got["outcome"] == "refused" and src.apply_kw is None
        assert f"(decided {d['program_hash']}, now " in got["words"]
        assert "the departure (decided" in got["words"] and "the units (decided 1" in got[
            "words"]

    def test_a_program_moved_since_the_decision_waits_for_the_next_read(self, lab):
        """C4116, decided 2026-12-11 (STANDING_APPROVAL_LOG): the heal's own moved program is
        a guard that waits, never a failure R1 starts on, unlike the batch's (ruling 17): no
        person confirmed the heal's program, and its next read decides again from the
        device as it is."""
        d = decided(GOLDEN + ROUTE4)
        got, _src, _d = act(GOLDEN + ROUTE6, decision=d)
        assert got["outcome"] == "refused" and "a later read starts over" in got["words"]
        assert A.refusal_waits(got), got.get("steps")

    def test_the_plan_not_deployable(self, lab):
        got, src, _d = act(GOLDEN + ROUTE4, plan=lambda e: dict(
            e, deployable=False, blocking_reasons=["template 'x' is not approved"]))
        assert "template 'x' is not approved" in got["words"] and src.apply_kw is None

    def test_a_plan_whose_program_is_not_the_heals(self, lab):
        got, src, _d = act(GOLDEN + ROUTE4, plan=lambda e: dict(e, commands=e["commands"] + [
            "logging host 192.0.2.51"]))
        assert "is not the heal's program" in got["words"] and src.apply_kw is None

    def test_a_plan_that_cuts_mercurys_path(self, lab):
        got, src, _d = act(GOLDEN + ROUTE4, plan=lambda e: dict(e, expected_effects={
            "reach_lost": {"state": "known", "cut": ["leaf-c"]}}))
        assert "would cut Mercury's path (leaf-c)" in got["words"] and src.apply_kw is None


# ── C2402: a stated reason for every removal; no dangerous line ─────────────────────────────

class TestTheReason:
    def test_every_removal_carries_the_policys_words_in_the_hash(self, lab):
        from modules.nsot import authorisation

        got, src, d = act(GOLDEN + ROUTE4)
        (auth,) = src.plan_kw["authorise"]["edge-b"]
        assert auth["line"] == "no ip route 192.0.2.128 255.255.255.128 192.0.2.10"
        assert auth["reason"] == A.policy_reason("Default", d["policy"])
        assert SETTER in auth["reason"] and d["policy"]["fingerprint"] in auth["reason"]
        assert authorisation.reason_problem(auth) == "", "the reason has the shape of one"
        entry = src.plan("edge-b", **src.plan_kw)
        assert entry["command_hash"] != d["program_hash"], "the reason is in the hash"

    def test_a_dangerous_line_is_refused(self, lab, monkeypatch):
        """A shut interface the golden and intent hold, missing on the device: re-applying it
        is a missing line the decision heals, and `shutdown` is a line the CI gate counts
        dangerous, which no person gave a reason for. (Its reach is known to cut nothing.)"""
        monkeypatch.setattr("modules.nsot.expected_effects.for_device",
                            lambda *a, **k: {"reach_lost": {"state": "known", "cut": []}})
        golden = changed((" description to leaf\n", " description to leaf\n shutdown\n"))
        running = GOLDEN
        auto("Default", now=T0 - 60, kinds=("missing_line",))
        inc = settle(running, golden=golden)
        d = DS.record("Default", DC.decide_one("Default", inc, now=T0, sources=Fake(
            running, golden=golden, intended=golden)), T0)
        assert d["outcome"] == "heal" and " shutdown" in d["program"], d["words"]
        src = FakeAct(running, golden=golden, intended=golden)
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=src)
        assert got["outcome"] == "refused" and src.apply_kw is None
        # The reason in words, no register code (C4234).
        assert "counts dangerous (shutdown)" in got["words"] and (
            "only a removal carries the policy's words as its stated reason. Nothing was "
            "sent") in got["words"], got["words"]


# ── What the apply did ──────────────────────────────────────────────────────────────────────

class TestTheOutcome:
    def test_the_device_changed_during_the_heal(self, lab):
        got, _src, d = act(GOLDEN + ROUTE4, result={
            "outcome": "skipped_drifted", "stage": "pre_snapshot", "commands": [],
            "reason": "the device is not the capture this program was computed against"})
        assert got["outcome"] == "refused" and got["sent"] is False
        assert "the device changed during the heal" in got["words"]
        assert DS.halted("Default") == {}

    def test_a_rollback_halts_the_network(self, lab):
        """Named for the halt guard 14 wrote; since C3965 (the operator's decision 5,
        2026-11-18) a rollback is recorded and halts nothing. The name is kept: a test renamed
        and edited counts as deleted."""
        got, _src, d = act(GOLDEN + ROUTE4, result={
            "outcome": "failed", "stage": "verify", "commands": ["x"], "rolled_back": True,
            "reason": "an OSPF adjacency dropped", "rollback_outcome": {"state": "restored"}})
        assert got["outcome"] == "rolled_back"
        assert DS.halted("Default") == {}, "a rollback halts nothing (C3965, decision 5)"

    def test_c4046_a_rollback_after_the_declare_is_recorded_as_itself(self, lab):
        """C4046 (invariant 4): the outcome declared at Fixed never replaces a rollback that
        comes after it. A planted rollback after the check that declared healed is recorded as
        rolled back, and the incident closed at Fixed is reopened on it."""
        declared = []

        class DeclaredThenRolled(FakeAct):
            def apply(self, device, **kw):
                self.apply_kw = kw
                r = {"device": device, "outcome": "deployed", "commands": ["x"], "stage": "",
                     "golden_pending": [{"config_text": K._stored(GOLDEN)}],
                     "heal": dict(kw["heal"][device]), "verify": {"ok": True},
                     "saved_startup": {"ok": True}}
                kw["after_verify"](device, r, None)
                (inc,) = I.read("Default")["incidents"]
                declared.append(inc["state"])
                r.update(outcome="failed", stage="tail", commands=["x"], rolled_back=True,
                         reason="planted: a raise after the declare",
                         rollback_outcome={"state": "restored"})
                return {"results": [r], "golden": {}}

        running = GOLDEN + ROUTE4
        d = decided(running)
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=DeclaredThenRolled(running))
        assert declared == ["closed"], "the check declared healed at Fixed first"
        assert got["outcome"] == "rolled_back", got["words"]
        assert DS.find("Default", d["id"])["applied"]["outcome"] == "rolled_back"
        (inc,) = I.read("Default")["incidents"]
        assert inc["state"] != "closed", "reopened on the rollback after Fixed"

    def test_a_send_neither_verified_nor_rolled_back_halts(self, lab):
        """The act's halt write is removed (70e89a47, the operator, 2026-11-17, round 2:
        "guard 14 and every halt write (act, ...)"): a send neither verified nor rolled back is
        a failure, recorded as failed, R1's to see; it halts nothing."""
        got, _src, d = act(GOLDEN + ROUTE4, result={
            "outcome": "failed", "stage": "deploy", "commands": ["x"], "rolled_back": False,
            "reason": "the session closed mid-push"})
        assert got["outcome"] == "failed" and applied(d["id"])["outcome"] == "failed"
        assert DS.halted("Default") == {}

    def test_refused_by_the_apply_sends_nothing(self, lab):
        got, _src, _d = act(GOLDEN + ROUTE4, result={
            "outcome": "refused", "commands": [], "reason": "s3 is held by a deploy"})
        assert got["outcome"] == "refused" and "held by a deploy" in got["words"]

    # Fixed rests on verify (e400a31f, the operator's decisions (a) and (b), 2026-11-16): the
    # save, the golden's commit and the read again are the tail under Fixed; a tail failure
    # flags the incident and reopens it (C3870), never changes the outcome from healed.

    def test_not_at_its_golden_when_read_again_is_partial(self, lab):
        got, _src, _d = act(GOLDEN + ROUTE4, recheck="drifted")
        tail = got["records"]["tail"]
        assert got["outcome"] == "healed" and tail["state"] == "flagged", got["words"]
        assert tail["flag"].startswith("edge-b fixed, but the device read again is not at its "
                                       "golden"), tail["flag"]
        assert [(s["step"], s["result"]) for s in tail["steps"]][-1] == ("golden", "failed")
        (inc,) = I.read("Default")["incidents"]
        assert inc["state"] != "closed", "a flagged tail reopens the incident"

    def test_no_golden_commit_is_partial(self, lab):
        got, _src, _d = act(GOLDEN + ROUTE4, commit="")
        tail = got["records"]["tail"]
        assert got["outcome"] == "healed" and tail["state"] == "flagged", got["words"]
        assert tail["flag"] == "edge-b fixed, but its saved config was not committed: no commit"
        (inc,) = I.read("Default")["incidents"]
        assert inc["state"] != "closed", "a flagged tail reopens the incident"

    def test_not_saved_to_startup_is_partial(self, lab):
        got, _src, _d = act(GOLDEN + ROUTE4, saved={"ok": False, "error": "write failed"})
        tail = got["records"]["tail"]
        assert got["outcome"] == "healed" and tail["state"] == "flagged", got["words"]
        assert tail["flag"] == "edge-b fixed, but its save to startup failed: write failed"
        (saved,) = [s for s in tail["steps"] if s["step"] == "saved"]
        assert saved["result"] == "failed" and "NOT saved to startup" in saved["words"]
        (inc,) = I.read("Default")["incidents"]
        assert inc["state"] != "closed", "a flagged tail reopens the incident"


# ── Verify: intent, then the symptom ────────────────────────────────────────────────────────

class TestVerify:
    def test_a_unit_not_at_intent_after_the_change_rolls_back(self, lab):
        got, _src, _d = act(GOLDEN + ROUTE4, post=K._stored(GOLDEN + ROUTE4))
        assert got["outcome"] == "rolled_back" and "not at intent" in got["words"]
        assert DS.halted("Default") == {}, "a rollback halts nothing (C3965, decision 5)"

    def feature(self):
        return changed((LOAD, LOAD + " load-interval 30\n"))

    def test_n13_a_removed_features_symptom_still_there_rolls_it_back(self, lab):
        running = self.feature()
        d = decided(running, triggers=[CFG, ADJ])
        got, src, _d = act(running, decision=d, symptom={
            "state": "present", "words": "the symptom is still there after 150 s"})
        # In words, no register code (C4234).
        assert got["outcome"] == "rolled_back" and (
            "so its lines were put back; the rollback: restored") in got["words"], got["words"]
        assert src.symptoms_in_apply == 1, "read while the device is held, before its save"

    def test_n13_a_removed_features_symptom_gone_is_healed(self, lab):
        running = self.feature()
        d = decided(running, triggers=[CFG, ADJ])
        got, src, _d = act(running, decision=d, symptom={"state": "gone", "words": "gone"})
        assert got["outcome"] == "healed" and src.symptoms == 1

    def test_any_other_symptom_still_there_is_kept_amber(self, lab):
        running = changed(("logging host 192.0.2.50\n", ""))
        d = decided(running, triggers=[CFG, ADJ], kinds=("missing_line",))
        got, src, _d = act(running, decision=d, symptom={
            "state": "present", "words": "the symptom is still there after 150 s"})
        assert got["outcome"] == "symptom_remains", got["words"]
        assert "configuration was not the whole cause" in got["words"]
        assert src.symptoms_in_apply == 0, "read after the save, the device released"
        assert DS.halted("Default") == {}, "kept, never rolled back"

    def test_the_symptoms_reads_are_under_its_step_in_the_heals_one_record(self, lab):
        """One heal, one record: each read of its verify is an entry under the ``symptom``
        step of its act row, and none is a Show commands run on History or anywhere a
        person's runs are listed."""
        from modules import history_sources as HS
        from modules import reads_page
        from modules.heal import steplog
        from modules.nsot import listref, reads
        polls = [reads.read_entry("the adjacencies reader's stored value", result, words,
                                  at=iso(T0 + 30 * n))
                 for n, (result, words) in enumerate([("fail", "still there")] * 4
                                                     + [("pass", "gone")])]
        running = changed(("logging host 192.0.2.50\n", ""))
        d = decided(running, triggers=[CFG, ADJ], kinds=("missing_line",))
        got, _src, _d = act(running, decision=d, symptom={
            "state": "gone", "words": "the symptom is gone (1 read again)", "reads": polls})
        assert got["outcome"] == "healed", got["words"]
        (row,) = [r for r in steplog.read("Default")["rows"] if r["row"] == "act"]
        (step,) = [s for s in row["steps"] if s["step"] == "symptom"]
        assert step["reads"] == polls and len(step["reads"]) == 5
        assert reads.reads_words(step).startswith(
            "5 reads of `the adjacencies reader's stored value`, about 30 s apart: 1 pass, "
            "4 fail")
        ctx = {"ref": listref.resolve("Default"), "device": "", "limit": 50, "since": None,
               "members": None}
        assert HS.show_commands(ctx)["events"] == []
        assert reads_page.recent_runs("Default")["rows"] == []
        # Only the step that read keeps reads: no other step carries an empty list.
        assert all("reads" not in s for s in row["steps"] if s["step"] != "symptom")

    def test_a_symptom_that_cannot_be_read_is_partial(self, lab):
        running = changed(("logging host 192.0.2.50\n", ""))
        d = decided(running, triggers=[CFG, ADJ], kinds=("missing_line",))
        got, _src, _d = act(running, decision=d, symptom={
            "state": "unreadable", "words": "the symptom could not be read again"})
        assert got["outcome"] == "partial"


# ── The symptom's reads ─────────────────────────────────────────────────────────────────────

def _adj_doc(at, *entries):
    return {"last_good": {"read_started": at, "value": {"adjacencies": {
        f"k{n}": e for n, e in enumerate(entries)}}}}


class TestTheSymptom:
    DOWN4 = {"list": "Default", "protocol": "OSPF", "devices": ["core-a", "edge-b"]}
    DOWN6 = {"list": "Default", "protocol": "OSPFv3", "devices": ["core-a", "edge-b"]}

    @pytest.mark.parametrize("entry, protocol", [(DOWN4, "OSPF"), (DOWN6, "OSPFv3")])
    def test_an_adjacency_down_is_present_and_the_other_family_is_not(self, entry, protocol):
        value = {"adjacencies": {"k": entry}}
        assert A.adjacency_down(value, "Default", ["edge-b", "core-a"], protocol)
        other = "OSPFv3" if protocol == "OSPF" else "OSPF"
        assert not A.adjacency_down(value, "Default", ["edge-b", "core-a"], other)
        assert not A.adjacency_down(value, "Branch", ["edge-b", "core-a"], protocol)

    def test_an_alert_is_matched_by_rule_device_and_interface(self):
        value = {"instances": [{"kind": "condition", "rule": "Interface down",
                                "device": "edge-b", "labels": {"ifName": "Gi4"}}]}
        assert A.alert_firing(value, "edge-b", "Interface down", "Gi4")
        assert not A.alert_firing(value, "edge-b", "Interface down", "Gi2")
        assert not A.alert_firing({"instances": [dict(value["instances"][0],
                                                      kind="no_data")]},
                                  "edge-b", "Interface down")

    def test_read_until_gone_and_stale_before_the_change(self):
        clock = {"t": 1000.0}
        docs = [_adj_doc(900, self.DOWN4), _adj_doc(1010, self.DOWN4), _adj_doc(1040)]
        got = A.read_symptom("Default", "edge-b", [ADJ], since=1000,
                             clock=lambda: clock["t"],
                             sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                             read=lambda store: {"state": "ok", "doc": docs.pop(0)},
                             request=lambda store: True)
        assert got["state"] == "gone" and docs == []

    def test_each_read_of_the_symptom_is_kept_in_order_for_the_heals_record(self):
        """The heal's verify reads go in its own record (the operator, 2026-11-11): when,
        the store asked, and gone, still there or not read since the change."""
        clock = {"t": 1000.0}

        def doc(now):
            # The reader's reads land at 1010 and 1040; until then the store holds the one
            # before the change (C3881: looked at every 2 s, kept once per read).
            return (_adj_doc(900, self.DOWN4) if now < 1010 else
                    _adj_doc(1010, self.DOWN4) if now < 1040 else _adj_doc(1040))

        got = A.read_symptom("Default", "edge-b", [ADJ], since=1000,
                             clock=lambda: clock["t"],
                             sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                             read=lambda store: {"state": "ok", "doc": doc(clock["t"])},
                             request=lambda store: True)
        assert [e["result"] for e in got["reads"]] == ["unreadable", "fail", "pass"]
        assert [e["at"] for e in got["reads"]] == [iso(1000), iso(1010), iso(1040)]
        store = A._store_for(ADJ)
        assert {e["command"] for e in got["reads"]} == {f"the {store} reader's stored value"}
        assert [e["words"].rsplit(": ", 1)[1] for e in got["reads"]] == [
            "not read since the change", "still there", "gone"]
        assert all(e["read_id"] == "" for e in got["reads"]), "a store, never a device read"
        from modules.nsot import reads
        assert "3 reads of" in reads.reads_words(got) and "about 20 s apart" in \
            reads.reads_words(got), reads.reads_words(got)

    def test_each_read_is_listed_under_the_running_step_as_it_is_made(self, monkeypatch):
        """C3086: while the act's symptom step runs (`live_steps`' `begin`), each read is
        listed under it at once and the card told, so the stepper draws the reads so far, not
        only once the step ends; the step's end keeps them all, and a read outside a running
        step goes nowhere but its answer."""
        told = []
        monkeypatch.setattr("modules.op_progress.attach", lambda *a, **k: False)
        monkeypatch.setattr("modules.op_progress.moved", lambda op_id=None: told.append(
            [r["result"] for r in (steps[-1].get("reads") or [])]))
        steps = []
        step, begin = A.live_steps(steps, A.STEPS, "run-1", A.STEP_LABELS, "edge-b")
        clock = {"t": 1000.0}
        docs = [_adj_doc(900, self.DOWN4), _adj_doc(1010, self.DOWN4), _adj_doc(1040)]
        begin("symptom", "reading the symptom again", wait_s=150, bound=True)
        got = A.read_symptom("Default", "edge-b", [ADJ], since=1000,
                             clock=lambda: clock["t"],
                             sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                             read=lambda store: {"state": "ok", "doc": docs.pop(0)},
                             request=lambda store: True)
        assert told == [[], ["unreadable"], ["unreadable", "fail"],
                        ["unreadable", "fail", "pass"]], "told at begin and at every read"
        step("symptom", got["state"], got["words"], reads=list(got["reads"]))
        assert [r["result"] for r in steps[-1]["reads"]] == ["unreadable", "fail", "pass"]
        assert A._running_step() is None, "no step runs once it ended"
        docs[:] = [_adj_doc(1040)]
        again = A.read_symptom("Default", "edge-b", [ADJ], since=1000, clock=lambda: 2000.0,
                               read=lambda store: {"state": "ok", "doc": docs.pop(0)},
                               request=lambda store: True)
        assert again["state"] == "gone" and len(steps[-1]["reads"]) == 3

    def test_c3178_a_begun_step_ends_in_place_whatever_ran_after_it(self, monkeypatch):
        """C3178: the apply was written running and never ended. Begun, it is ended where it
        stands by its outcome, keeping when it began and what it carried, though the verify
        and the save were recorded while it ran; a step never begun is appended as before."""
        monkeypatch.setattr("modules.op_progress.attach", lambda *a, **k: False)
        monkeypatch.setattr("modules.op_progress.moved", lambda op_id=None: None)
        steps = []
        step, begin = A.live_steps(steps, A.STEPS, "run-1", A.STEP_LABELS, "edge-b")
        step("read", "ok", "read")
        begin("apply", "as the policy, holding edge-b", lines=3)
        step("verify", "ok", "verified")
        step("saved", "ok", "Saved")
        step("apply", "ok", "deployed: 3 line(s) sent")
        assert [(s["step"], s["result"]) for s in steps] == [
            ("read", "ok"), ("apply", "ok"), ("verify", "ok"), ("saved", "ok")]
        apply = steps[1]
        assert apply["lines"] == 3 and apply["began"]
        # Who acts and what it holds, then its outcome; ended when the step after it began.
        assert apply["words"] == "as the policy, holding edge-b; deployed: 3 line(s) sent"
        assert apply["at"] == steps[2]["at"], (apply, steps[2])
        step("apply", "refused", "a later one, never begun")
        assert [s["step"] for s in steps].count("apply") == 2, "never begun: appended"
        # One that failed says its reason first, so a stage's cut line keeps the reason, and
        # who acted in brackets after it.
        begin("apply", "as the policy, holding edge-b", lines=3)
        step("apply", "failed", "the verify did not pass")
        assert steps[-1]["words"] == "the verify did not pass (as the policy, holding edge-b)"
        assert steps[-1]["lines"] == 3

    def test_still_down_at_the_bound_is_present(self):
        clock = {"t": 1000.0}
        got = A.read_symptom("Default", "edge-b", [ADJ], since=1000,
                             clock=lambda: clock["t"],
                             sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                             read=lambda store: {"state": "ok",
                                                 "doc": _adj_doc(clock["t"], self.DOWN4)},
                             request=lambda store: True)
        assert got["state"] == "present" and "after 150 s" in got["words"]

    def test_c3881_the_wait_ends_within_a_poll_of_the_read_that_shows_it_gone(self):
        """C3881: the store is looked at every POLL_SECONDS (2 s, a local read), so a read
        landing at 1047 ends the wait by 1049, never at the next 30 s look; the looks finding
        the same stored read before it are kept as one read, not one each."""
        clock = {"t": 1000.0}

        def doc(now):
            return _adj_doc(1001, self.DOWN4) if now < 1047 else _adj_doc(1047)

        looked = []
        got = A.read_symptom("Default", "edge-b", [ADJ], since=1000,
                             clock=lambda: clock["t"],
                             sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                             read=lambda store: looked.append(clock["t"]) or {
                                 "state": "ok", "doc": doc(clock["t"])},
                             request=lambda store: True)
        assert got["state"] == "gone", got["words"]
        assert 1047 <= clock["t"] <= 1047 + 2, clock["t"]
        assert len(looked) > 2, "looked at more often than it kept"
        assert [r["result"] for r in got["reads"]] == ["fail", "pass"], got["reads"]

    def test_never_read_since_the_change_is_unreadable(self):
        clock = {"t": 1000.0}
        got = A.read_symptom("Default", "edge-b", [ADJ], since=1000,
                             clock=lambda: clock["t"],
                             sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                             read=lambda store: {"state": "ok", "doc": _adj_doc(900)},
                             request=lambda store: False)
        assert got["state"] == "unreadable" and "no reader for it runs here" in got["words"]

    def test_a_configuration_change_alone_names_no_symptom(self):
        got = A.read_symptom("Default", "edge-b", [CFG], since=0, read=lambda s: {})
        assert got["state"] == "none"

    def test_a_logged_drop_is_read_from_the_adjacencies_store(self):
        assert A._store_for({"kind": "adjacency_log", "source": "adjacency-log"}) == \
            "adjacencies"
        assert A._store_for({"kind": "adjacency_log", "source": "adjacency-log@g2"}) == \
            "adjacencies@g2"


# ── The judge: one trigger's symptom on its store's document ────────────────────────────────

def _alerts_doc(at, view=None, am=()):
    """The Grafana alerts reader's document read at *at*: the REAL capture
    (tests/fixtures/grafana/, sixteen rules, a quiet fleet) parsed by the real reader
    (tests/test_grafana_reader.py's loader), *view* the rules view with a test's one edit and
    *am* the Alertmanager's entries."""
    return {"last_good": {"read_started": at, "value": GR.parse(view, list(am))}}


def _alert_trigger(inst):
    """An alert's trigger as `triggers.from_alerts` makes it from the reader's instance: the
    rule's name, the interface its labels name (none: ""), and, for an instance naming no
    device, the polled address it was placed by (3d3a8297, C3811: such an instance is judged
    the device's again only at that address, `act.alert_firing`)."""
    from modules.heal.attribution import address_of

    labels = inst.get("labels") or {}
    placed = ({"address": address_of(inst["address"]) or str(inst["address"])}
              if not inst.get("device") and inst.get("address") else {})
    return {"kind": "alert", "key": "alert:1", "epoch": T0 - 60, "at": iso(T0 - 60),
            "source": "grafana-alerts", "rule": inst.get("rule") or "",
            "interface": next((labels[k] for k in TR.INTERFACE_LABELS if labels.get(k)), ""),
            "related": [], "words": f"the alert {inst.get('rule') or '?'} fired", **placed}


class TestTheJudge:
    """`judge`: one trigger on its store's document is ``gone``, ``present`` or ``stale``
    (cannot be told). A verify that says "gone" passes a heal and one that says "present"
    rolls a removed feature back, so each case names the verdict and its wrong neighbour
    (mutation run 75's 42 survivors: no test had asked `judge` about an alert, another
    network, another neighbour, a trigger naming less, or the instant of the change)."""

    DOWN4, DOWN6 = TestTheSymptom.DOWN4, TestTheSymptom.DOWN6
    #: R8's real duplicate lines, read by the real reader 60 s after r6's, and its trigger.
    DUP_SINCE = DUP.R4_AT - 30

    def _logged(self):
        return DUP._cached(DUP._read(DUP.BOTH), DUP.R6_AT + 60)["doc"]

    # The read's time against the change's.

    def test_a_store_never_read_is_stale_even_since_time_zero(self):
        """No read's time is no read: never "gone" on a document nobody read, never "present"
        on a value nobody dated."""
        assert A.judge(ADJ, {}, "Default", "edge-b", since=0) == "stale"
        assert A.judge(ADJ, None, "Default", "edge-b", since=0) == "stale"
        undated = {"last_good": {"value": {"adjacencies": {"k": self.DOWN4}}}}
        assert A.judge(ADJ, undated, "Default", "edge-b", since=0) == "stale"

    def test_a_read_begun_at_the_instant_of_the_change_is_not_after_it(self):
        """Only a read begun AFTER the change says anything of it: one begun at its very
        instant is neither "gone" (nothing down in it) nor "present" (the adjacency in it)."""
        assert A.judge(ADJ, _adj_doc(1000), "Default", "edge-b", since=1000) == "stale"
        assert A.judge(ADJ, _adj_doc(1000, self.DOWN4), "Default", "edge-b",
                       since=1000) == "stale"
        assert A.judge(ADJ, _adj_doc(1000.5), "Default", "edge-b", since=1000) == "gone"
        assert A.judge(ADJ, _adj_doc(1000.5, self.DOWN4), "Default", "edge-b",
                       since=1000) == "present"

    # An adjacency down (the adjacencies reader's value).

    def test_an_adjacency_down_on_another_network_is_not_this_ones(self):
        down = _adj_doc(1010, self.DOWN4)
        assert A.judge(ADJ, down, "Default", "edge-b", since=1000) == "present"
        assert A.judge(ADJ, down, "Branch", "edge-b", since=1000) == "gone"

    @pytest.mark.parametrize("protocol, mine, other", [("OSPF", DOWN4, DOWN6),
                                                       ("OSPFv3", DOWN6, DOWN4)])
    def test_the_other_familys_adjacency_is_not_the_triggers(self, protocol, mine, other):
        """OSPF and OSPFv3 are different protocols: with IPv4's adjacency back and IPv6's
        still down, IPv4's symptom is gone and IPv6's is not (and the other way round)."""
        t = dict(ADJ, protocol=protocol)
        assert A.judge(t, _adj_doc(1010, other), "Default", "edge-b", since=1000) == "gone"
        assert A.judge(t, _adj_doc(1010, mine), "Default", "edge-b", since=1000) == "present"

    def test_an_adjacency_down_to_a_neighbour_the_trigger_does_not_name(self):
        """The trigger is edge-b's adjacency to core-a (its ``related``): edge-b's adjacency
        to another neighbour still down is another symptom, not this one still there."""
        other = dict(self.DOWN4, devices=["edge-b", "leaf-c"])
        assert A.judge(ADJ, _adj_doc(1010, other), "Default", "edge-b", since=1000) == "gone"
        assert A.judge(ADJ, _adj_doc(1010, other, self.DOWN4), "Default", "edge-b",
                       since=1000) == "present"

    @pytest.mark.parametrize("entry", [DOWN4, DOWN6])
    def test_an_adjacency_trigger_naming_no_protocol_is_either_familys(self, entry):
        """`triggers.from_adjacencies` gives "" for an entry the reader named no protocol
        for: any family's adjacency between the two is then the symptom."""
        unnamed = {k: v for k, v in ADJ.items() if k != "protocol"}
        for t in (unnamed, dict(ADJ, protocol="")):
            assert A.judge(t, _adj_doc(1010, entry), "Default", "edge-b",
                           since=1000) == "present"
            assert A.judge(t, _adj_doc(1010), "Default", "edge-b", since=1000) == "gone"

    # A firing alert (the Grafana alerts reader's value).

    def _syslog_on_s4(self):
        """Edit (tests/test_grafana_reader.py's `silenced_syslog`): the real `Critical syslog
        received` instance set Alerting for s4; no Alertmanager entry, so nothing silenced."""
        view, _am = GR.silenced_syslog()
        doc = _alerts_doc(1010, view)
        (inst,) = doc["last_good"]["value"]["instances"]
        assert (inst["kind"], inst["device"]) == ("condition", "s4")
        return doc, _alert_trigger(inst)

    def test_an_alert_still_firing_on_its_device_is_present_and_resolved_is_gone(self):
        doc, t = self._syslog_on_s4()
        assert (t["rule"], t["interface"]) == ("Critical syslog received", "")
        assert A.judge(t, doc, "Lab", "s4", since=1000) == "present"
        quiet = _alerts_doc(1010)
        assert quiet["last_good"]["value"]["instances"] == [], "the capture as it is"
        assert A.judge(t, quiet, "Lab", "s4", since=1000) == "gone"

    def test_the_same_rule_firing_on_another_device_is_not_this_devices(self):
        """s3's own episode of the rule has ended while s4's still fires: s3's is gone."""
        doc, t = self._syslog_on_s4()
        assert A.judge(t, doc, "Lab", "s3", since=1000) == "gone"

    def test_with_no_device_named_the_rule_firing_is_the_symptom(self):
        """`alert_firing` compares the device only when one is named."""
        doc, t = self._syslog_on_s4()
        assert A.judge(t, doc, "Lab", "", since=1000) == "present"

    def test_an_alert_on_an_interface_is_that_interfaces(self):
        """Edit: one real `Interface error rate elevated` instance (a polled address and its
        ``ifDescr``) set Alerting. Its own trigger is present; the trigger of the same rule
        on another of the capture's interfaces is gone."""
        view = GR.load("rules_view")
        alerts = GR.rule(view, "Interface error rate elevated")["alerts"]
        mine = alerts[0]["labels"]["ifDescr"]
        elsewhere = next(a["labels"]["ifDescr"] for a in alerts
                         if a["labels"]["ifDescr"] != mine)
        alerts[0]["state"] = "Alerting"
        doc = _alerts_doc(1010, view)
        (inst,) = doc["last_good"]["value"]["instances"]
        t = _alert_trigger(inst)
        assert t["interface"] == mine and elsewhere not in ("", mine)
        assert A.judge(t, doc, "Lab", "s1", since=1000) == "present"
        assert A.judge(dict(t, interface=elsewhere), doc, "Lab", "s1", since=1000) == "gone"

    def test_a_far_ends_trigger_is_judged_on_the_device_the_alert_fired_on(self):
        """C3130: a far end's trigger carries the near end's rule and interface. Judged on the
        far end, it read "gone" while the alert still fired, so a far end promoted to its
        incident's device could be verified healed. It is judged on the device the alert fired
        on (``alerted``; a trigger kept before the field, by its key and its one related
        device): present while the alert fires, gone once it resolves, and the near end's own
        trigger as before."""
        view = GR.load("rules_view")
        alerts = GR.rule(view, "Interface error rate elevated")["alerts"]
        alerts[0]["state"] = "Alerting"
        doc = _alerts_doc(1010, view)
        (inst,) = doc["last_good"]["value"]["instances"]
        near = _alert_trigger(inst)
        far = dict(near, key="alert:1:edge9", related=["s1"], alerted="s1",
                   words="the alert fired on s1; edge9 is the far end committed intent names")
        kept_before = {k: v for k, v in far.items() if k != "alerted"}
        quiet = _alerts_doc(1010)
        for t in (far, kept_before):
            assert A.judge(t, doc, "Lab", "edge9", since=1000) == "present", t
            assert A.judge(t, quiet, "Lab", "edge9", since=1000) == "gone", t
        assert A.judge(dict(near, related=["edge9"], alerted="s1"), doc, "Lab", "s1",
                       since=1000) == "present"
        assert A.alerted_on(dict(near, related=["edge9"]), "s1") == "s1", \
            "a near end's own trigger relating its far end is judged on itself"

    def test_an_alert_the_alertmanager_names_no_rule_for_is_its_own_triggers(self):
        """Edit: an Alertmanager entry carrying a real `Device unreachable (SNMP)` instance's
        labels with its ``alertname`` taken out, so the reader keeps it under no rule (its
        ``rule`` is ""), and so does its trigger. Still held, it is present, where a rule
        firing under a name is not its symptom."""
        labels = {k: v for k, v in GR.rule(GR.load("rules_view"), "Device unreachable (SNMP)")[
            "alerts"][0]["labels"].items() if k != "alertname"}
        am = [{"fingerprint": "f1", "startsAt": "2026-09-28T20:22:00Z", "labels": labels,
               "status": {"state": "active", "silencedBy": []}}]
        doc = _alerts_doc(1010, am=am)
        (inst,) = doc["last_good"]["value"]["instances"]
        t = _alert_trigger(inst)
        assert (inst["rule"], inst["kind"], t["rule"]) == ("", "condition", "")
        assert A.judge(t, doc, "Lab", "s1", since=1000) == "present"
        named, _t = self._syslog_on_s4()
        assert A.judge(t, named, "Lab", "s4", since=1000) == "gone"

    # A duplicate router-id logged (the adjacency-log reader's value, R8's real lines).

    def test_a_duplicate_logged_for_the_other_family_is_not_the_triggers(self):
        """The real lines are OSPF's: OSPFv3's trigger for the same id is gone on them."""
        trigger = DUP.TestR8Verify.TRIGGER
        doc = self._logged()
        assert A.judge(trigger, doc, "Lab", "r6", since=self.DUP_SINCE) == "present"
        assert A.judge(dict(trigger, protocol="OSPFv3"), doc, "Lab", "r6",
                       since=self.DUP_SINCE) == "gone"

    def test_a_duplicate_trigger_naming_no_protocol_is_either_familys(self):
        unnamed = {k: v for k, v in DUP.TestR8Verify.TRIGGER.items() if k != "protocol"}
        for t in (unnamed, dict(unnamed, protocol="")):
            assert A.judge(t, self._logged(), "Lab", "r6", since=self.DUP_SINCE) == "present"

    def test_a_duplicate_trigger_naming_no_router_id_cannot_be_told(self):
        """A trigger that names no id names nothing to look for in the log: never "gone" (a
        pass on a comparison nobody made), while the real lines still log a duplicate."""
        unnamed = {k: v for k, v in DUP.TestR8Verify.TRIGGER.items() if k != "router_id"}
        for t in (unnamed, dict(unnamed, router_id="")):
            assert A.judge(t, self._logged(), "Lab", "r6", since=self.DUP_SINCE) == "stale"


class TestUnitsLeft:
    def test_a_unit_still_departed_is_named_and_one_at_intent_is_not(self):
        c = K.classify(GOLDEN, GOLDEN + ROUTE6, GOLDEN, platform=PLATFORM,
                       mgmt_ip="192.0.2.6")
        assert A.units_left(c["units"], GOLDEN + ROUTE6) == [K.unit_words(c["units"][0])]
        assert A.units_left(c["units"], GOLDEN) == []


# ── The runner's step ───────────────────────────────────────────────────────────────────────

class TestTheRunner:
    def test_each_heal_is_taken_once_and_started_as_its_own_job(self, lab):
        d = decided(GOLDEN + ROUTE4)
        started = []
        got = A.run("Default", now=T0 + 1, starter=lambda n, t: started.append(t) or "job-1")
        assert got["started"] == [{"decision": d["id"], "job": "job-1"}]
        assert started[0]["taken"]["by"].startswith("heal to intent")
        assert A.run("Default", now=T0 + 2, starter=lambda n, t: "job-2")["started"] == []

    def test_a_heal_runs_as_its_own_job_announcing_what_a_heal_changes(self, lab, monkeypatch):
        from modules import invalidation
        from modules.nsot import capture_job

        monkeypatch.setattr(capture_job, "_announce", lambda job_id, ok: None)
        monkeypatch.setattr("modules.heal.act.apply_decision", lambda n, d, sources=None: {
            "outcome": "healed", "decision": d["id"]})
        job = A.start("Default", {"id": "hd-1", "device": "edge-b",
                                  "policy": {"by": SETTER}})
        assert capture_job.wait(job, 10)
        got = capture_job.get(job)
        assert got["kind"] == "heal" and got["payload"]["result"]["outcome"] == "healed"
        assert tuple(invalidation.ANNOUNCERS[A.ANNOUNCER]) == A.DONE_KEYS

    def test_a_job_that_cannot_start_is_recorded_and_its_incident_closed(self, lab):
        """Recorded refused, nothing sent. Since C3870 (7d54cf24, the operator, 2026-11-16:
        "only healed closes an incident") its incident stands open on the refusal, stating
        it, for R1 and the retry policy, never closed."""
        d = decided(GOLDEN + ROUTE4)

        def broken(n, t):
            raise RuntimeError("no thread")

        got = A.run("Default", now=T0 + 1, starter=broken)
        assert "no thread" in got["failed"][0]
        assert applied(d["id"])["outcome"] == "refused"
        assert I.read("Default")["incidents"][0]["state"] == "standing"

    def test_c4107_a_job_that_cannot_start_is_an_act_row_in_the_step_log(self, lab):
        """C4107: the refusal is the step log's act row, its one step "start" refused and
        nothing sent, so History holds it and R1's failures read it."""
        from modules.heal import steplog
        d = decided(GOLDEN + ROUTE4)

        def broken(n, t):
            raise RuntimeError("no thread")

        A.run("Default", now=T0 + 1, starter=broken)
        (row,) = [r for r in steplog.read("Default")["rows"]
                  if r["row"] == "act" and r.get("decision") == d["id"]]
        assert row["outcome"] == "refused" and row["sent"] is False, row
        assert [(s["step"], s["result"]) for s in row["steps"]] == [("start", "refused")]
        assert "could not start" in row["words"] and "Nothing was sent" in row["words"]


class TestOneApplyPath:
    def test_the_act_reaches_a_device_only_through_the_plan_and_the_apply(self):
        """One home per action: H4 builds no second apply path. Its only device-changing call
        is THE apply (`apply_batch`), after THE plan (`plan_devices`); it opens no session and
        runs no pipeline of its own."""
        import ast
        import inspect

        from modules.heal import act

        names = {n.attr if isinstance(n, ast.Attribute) else n.id
                 for n in ast.walk(ast.parse(inspect.getsource(act)))
                 if isinstance(n, (ast.Attribute, ast.Name))}
        sent = {"send_config_set", "send_command", "run_device_command", "PipelineRunner",
                "open_ssh", "ConnectHandler", "_deploy_one", "run_batch", "with_temp_connection",
                "get_persistent_connection", "_push_config"}
        assert not names & sent, names & sent
        assert {"apply_batch", "plan_devices"} <= names


# ── The apply's heal arguments, alone ───────────────────────────────────────────────────────

class TestTheApplysArguments:
    def test_a_capture_source_is_never_combined_with_a_scope_or_a_pair(self):
        from routes import deploy as RD

        cap = {"s1": {"text": "hostname s1\n", "intended": ""}}
        with pytest.raises(ValueError, match="never combined"):
            RD.plan_devices("Lab", ["s1"], capture=cap, scope="profile")
        with pytest.raises(ValueError, match="never combined"):
            RD.apply_batch("Lab", {}, {}, actor="a", actor_kind="policy", capture=cap,
                           scope="profile")
        with pytest.raises(ValueError, match="never combined"):
            RD.apply_batch("Lab", {}, {}, actor="a", actor_kind="policy",
                           after_verify=lambda *a: {}, pair={"device": "s1"})
        with pytest.raises(ValueError, match="no read"):
            RD.plan_devices("Lab", ["s1"], capture={"s1": {"text": "", "intended": ""}})

    def _report(self):
        class Ctx:
            selected_devices = [{"ip": "192.0.2.6"}]
            warnings = []
            connections_pool = {}
            pool_lock = None
        return {"results": [{"device": "edge-b", "outcome": "deployed"},
                            {"device": "leaf-c", "outcome": "failed"}]}, {"edge-b": Ctx(),
                                                                         "leaf-c": Ctx()}

    def test_a_check_after_verify_that_raises_rolls_back_never_passes(self, monkeypatch):
        from routes import deploy as RD

        rolled, saved = [], []
        monkeypatch.setattr("modules.nsot.paired_deploy.roll_back_end",
                            lambda ln, host, r, ctx, reason, stage: rolled.append(
                                (host, stage, reason)) or r.update(outcome="failed"))
        monkeypatch.setattr("modules.pipeline.save_held", lambda ctx: saved.append(ctx) or {})

        def broken(host, result, ctx):
            raise RuntimeError("the reader store is locked")

        report, contexts = self._report()
        RD._settle_after_verify(report, contexts, broken, "Lab")
        ((host, stage, reason),) = rolled
        assert (host, stage) == ("edge-b", "after_verify") and "is locked" in reason
        assert saved == [] and report["by_outcome"] == {"failed": ["edge-b", "leaf-c"]}

    def test_a_check_that_passes_saves_and_rides_on_the_receipt(self, monkeypatch):
        from routes import deploy as RD

        monkeypatch.setattr("modules.pipeline.save_held",
                            lambda ctx: {"192.0.2.6": {"ok": True}})
        report, contexts = self._report()
        report["results"][0]["heal"] = {"decision": "hd-1"}
        RD._settle_after_verify(report, contexts, lambda h, r, c: {
            "rollback": "", "record": {"intent": {"left": []}}}, "Lab")
        r = report["results"][0]
        assert r["saved_startup"] == {"ok": True}
        assert r["heal"] == {"decision": "hd-1", "intent": {"left": []}}

    def test_the_receipts_heal_facts_are_masked(self):
        from modules.nsot import receipts

        secret = "S3cretKey"
        (row,) = receipts.rows_for({"results": [{
            "device": "edge-b", "outcome": "deployed", "commands": [],
            "heal": {"decision": "hd-1", "intent": {"left": [
                f"ip ospf message-digest-key 1 md5 {secret}"]}}}]}, list_name="Default",
            action="deploy", actor=SETTER, actor_kind="policy")
        assert row["heal"]["decision"] == "hd-1" and secret not in str(row["heal"])
        (plain,) = receipts.rows_for({"results": [{"device": "edge-b", "outcome": "deployed",
                                                   "commands": []}]}, list_name="Default",
                                     action="deploy", actor=SETTER, actor_kind="person")
        assert "heal" not in plain, "only a heal's rows carry it"


# ── Through the real plan and apply ─────────────────────────────────────────────────────────

class _Session:
    def __init__(self, running):
        self.running = running


class TestThroughTheRealApply:
    """THE plan and THE apply, real: `plan_devices`, `apply_batch`, `plan_batch`, `run_batch`,
    `_deploy_one`, `PipelineRunner` with stage 4 real against a fake session; only the
    transport, the reads after the change and the commit are replaced (tests/
    test_deploy_contract.py's seam)."""

    DEVICE = "s1"
    IP = "203.0.113.21"

    @pytest.fixture
    def wired(self, tmp_path, monkeypatch):
        from modules import pipeline as P
        from modules.nsot import hostvars, manifest, templates_repo
        from modules.nsot.parsers import get_parser
        from tests.intent_fixture import commit_intent, commit_paths
        from tests.test_deploy_contract import _config
        import routes.deploy as RD

        list_dir = tmp_path / "lab"
        repo = str(list_dir / "config_repo")
        os.makedirs(os.path.join(repo, "golden"), exist_ok=True)
        os.makedirs(os.path.join(repo, "host_vars"), exist_ok=True)
        templates_repo.seed_templates(repo)
        manifest.upsert_device(repo, f"uid:{self.DEVICE}", self.DEVICE, self.IP,
                               platform="cisco_ios")
        captured = _config(self.DEVICE)
        with open(os.path.join(repo, "golden", f"{self.DEVICE}.cfg"), "w",
                  encoding="utf-8") as fh:
            fh.write(captured)
        commit_paths(repo, ("golden", ".nsot"), "fixture: saved config", source="capture")
        intent = get_parser("cisco_ios").parse(captured)
        secrets = dict(intent.get("secrets") or {})
        hostvars.write_committed(repo, intent)
        commit_intent(repo)
        row = {"hostname": self.DEVICE, "ip": self.IP, "device_type": "cisco_ios",
               "username": "u", "password": "p", "secret": "s", "device_uid": self.DEVICE}
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
        # The step log's folder (H6): the list's own, as every per-network store resolves it.
        monkeypatch.setattr("modules.config.list_data_path", lambda name: str(list_dir))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
        monkeypatch.setattr("modules.device.get_current_device_list",
                            lambda: ("Lab", str(list_dir / "devices.csv")))
        monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [row])
        monkeypatch.setattr("modules.nsot.approval.is_approved", lambda *a, **k: True)
        monkeypatch.setattr("modules.nsot.hostvars.hydrate_secrets",
                            lambda hv, host, ln="": {**hv, "secrets": dict(secrets)})
        monkeypatch.setattr("modules.heal.incidents._dir", lambda n: str(list_dir / "heal"))
        commits = []
        monkeypatch.setattr(RD, "_commit_batch_golden",
                            lambda *a, **k: commits.append(k) or {
                                "ok": True, "commit": "c" * 40, "devices": [self.DEVICE]})
        state = {"device": None, "post": None, "rolled": [], "seen": [], "commits": commits}

        def push(dev, cmds, pool, lock):
            state["seen"].append(list(cmds))
            return "spy: accepted"

        def save_golden(ctx):
            ctx.golden_pending = [{"hostname": self.DEVICE, "config_text": state["post"],
                                   "mgmt_ip": self.IP, "netbox_id": None,
                                   "device_uid": self.DEVICE}]

        def roll_back_after(ctx, reason, stage="pair"):
            state["rolled"].append((reason, stage))
            ctx.rollback_performed = True
            ctx.rollback_outcome = {self.IP: {"state": "restored", "remaining": [],
                                              "detail": "the removed line is back"}}
            return ctx

        monkeypatch.setattr(P, "_push_config", push)
        monkeypatch.setattr(P, "_capture_operational_snapshot", lambda *a, **k: {})
        monkeypatch.setattr("modules.connection.get_persistent_connection",
                            lambda dev, pool, lock: _Session(state["device"]))
        monkeypatch.setattr("modules.commands.run_device_command",
                            lambda conn, cmd, **k: conn.running)
        for stage in ("_stage_netbox_query", "_stage_ci_gate", "_stage_config_diff",
                      "_stage_post_snapshot", "_stage_verify", "_stage_save_startup"):
            monkeypatch.setattr(P, stage, lambda ctx: None)
        monkeypatch.setattr(P, "_stage_save_golden", save_golden)
        monkeypatch.setattr(P, "roll_back_after", roll_back_after)
        return {"repo": repo, "captured": captured, "state": state}

    def run(self, wired, read, *, device=None, post=None, symptom=None):
        """A heal of s1 decided on *read* and applied, the device answering *device* at
        stage 4 (the read, unless given) and *post* after the change."""
        from modules.drift_check import departure, drift_diff
        from modules.heal import decide

        golden = wired["captured"]
        c = K.classify(golden, read, golden, platform="cisco_ios", mgmt_ip=self.IP)
        prog = decide.program(golden, read, c["units"], c["removal_ids"], mgmt_ip=self.IP,
                              platform="cisco_ios")
        inc = I.sight("Lab", self.DEVICE, dict(CFG), now=T0 - 1000, radius_of=lambda d: [])
        policy = {"fingerprint": "fp-1", "by": SETTER, "reason": "Lab 10's AUTO"}
        d = DS.record("Lab", {"outcome": "heal", "device": self.DEVICE,
                              "incident": inc["incident"], "mode": "auto", "kind": c["kind"],
                              "units": [K.masked_unit(u) for u in c["units"]],
                              "program": prog["commands"], "program_hash": prog["hash"],
                              "removal_ids": c["removal_ids"], "policy": policy,
                              "departure": departure(drift_diff(golden, read, self.DEVICE)),
                              "person": {}}, T0)
        taken = DS.take("Lab", d["id"], by="test", now=T0)
        wired["state"].update(device=device or read, post=post or golden)

        class Real(A.Sources):
            def device(s, name):
                return {"hostname": name, "ip": self.IP, "platform": "cisco_ios"}

            def golden(s, name, dev):
                return {"text": golden, "commit": "c0", "state": "at_intent", "words": ""}

            def intended(s, name, platform):
                return {"text": golden, "platform": platform, "why": ""}

            def platform(s, name, dev):
                return "cisco_ios"

            def read(s, dev):
                return read, ""

            def intents(s):
                return {}

            def mode(s, now):
                return {"mode": "auto", "stage": {"stage": "lab"}, "fingerprint": "fp-1",
                        "kinds_auto": ["added_line", "missing_line"], "stopped": {}}

            def planned(s, name, now):
                return None

            def intent_state(s, name, text, platform):
                return {"state": "match", "words": "matches"}

            def golden_recheck(s, name, by):
                return {"state": "clean"}

            def symptom(s, name, triggers, since):
                return symptom or {"state": "none", "words": "no symptom named"}

        got = A.apply_decision("Lab", taken, now=T0 + 5, sources=Real("Lab"))
        return got, prog, d

    def _with(self, captured, line):
        head, _sep, tail = captured.rpartition("\nend")
        return head + "\n" + line.rstrip("\n") + "\nend" + tail

    @pytest.mark.parametrize("route", [ROUTE4, ROUTE6])
    def test_what_was_decided_is_what_reaches_the_wire(self, wired, route):
        from modules.nsot import receipts

        read = self._with(wired["captured"], route)
        got, prog, d = self.run(wired, read)
        assert got["outcome"] == "healed", (got["words"], got["steps"])
        assert wired["state"]["seen"] == [prog["commands"]], wired["state"]["seen"]
        assert prog["commands"] == ["no " + route.strip()]
        (row,) = receipts.read("Lab", self.DEVICE)["rows"]
        assert (row["actor"], row["actor_kind"]) == (SETTER, "policy")
        assert row["heal"]["decision"] == d["id"] and row["heal"]["policy"]["by"] == SETTER
        (auth,) = row["authorised"]
        assert auth["reason"].startswith("heal to intent on Lab: the line was added outside")
        assert row["heal"]["intent"]["left"] == []
        # H6: the golden commit names its workflow, its actor the policy's setter.
        (commit,) = wired["state"]["commits"]
        assert (commit["source"], commit["actor"]) == ("heal_to_intent", SETTER)

    def test_a_missing_line_is_merged_and_held_merge_only_to_intent(self, wired):
        line = "logging host 10.255.1.10"
        read = wired["captured"].replace(line + "\n", "")
        got, prog, _d = self.run(wired, read)
        assert got["outcome"] == "healed", (got["words"], got["steps"])
        assert wired["state"]["seen"] == [[line]] == [prog["commands"]]

    def test_a_device_changed_during_the_heal_is_refused_with_nothing_sent(self, wired):
        read = self._with(wired["captured"], ROUTE4)
        moved = self._with(read, "ntp server 192.0.2.77")
        got, _prog, _d = self.run(wired, read, device=moved)
        assert wired["state"]["seen"] == [], "nothing reached the transport"
        assert got["outcome"] == "refused" and "changed during the heal" in got["words"]
        assert "ntp server 192.0.2.77" in got["words"], "both operands named"

    def test_a_unit_not_at_intent_after_verify_is_rolled_back_by_the_pipeline(self, wired):
        read = self._with(wired["captured"], ROUTE6)
        got, _prog, _d = self.run(wired, read, post=read)
        assert wired["state"]["rolled"] and wired["state"]["rolled"][0][1] == "after_verify"
        assert got["outcome"] == "rolled_back"
        assert DS.halted("Lab") == {}, "a rollback halts nothing (C3965, decision 5)"


# ── A cosmetic heal: verified by its read-back, its symptom never waited on (R3) ────────────

class _ReadOnce(FakeAct):
    """The act's sources with the REAL symptom read (`read_symptom`) over a store answering
    *doc*, its sleeps and its asks to run counted: what a cosmetic heal waits for is seen."""

    def __init__(self, running, doc, **kw):
        super().__init__(running, **kw)
        self.doc, self.slept, self.asked, self.onces = doc, [], [], []
        self.t = T0 + 7

    def clock(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s

    def symptom(self, device, triggers, since, once=""):
        self.symptoms += 1
        self.onces.append(once)
        return A.read_symptom("Default", device, triggers, since, once=once,
                              clock=self.clock, sleep=self.sleep,
                              read=lambda store: {"state": "ok", "doc": self.doc},
                              request=lambda store: self.asked.append(store) or True)


class TestACosmeticHeal:
    """R3 (the operator, 2026-11-14): "Cosmetic changes (description, banner, snmp
    location/contact, alias) are a read-back only. Anything unclassified gets the current full
    wait (safe by default). The run record shows why it took the time it took"."""

    DOWN = {"list": "Default", "protocol": "OSPF", "devices": ["core-a", "edge-b"]}

    def described(self):
        return changed((" description to leaf\n", " description to leaf X\n"))

    def test_a_description_heal_reads_its_symptom_once_and_never_waits(self, lab):
        running = self.described()
        d = decided(running, triggers=[CFG, ADJ], kinds=("changed_line",))
        assert d["program"] == ["interface GigabitEthernet2", " description to leaf", "exit"], \
            d["program"]
        # The adjacencies store's last read, made BEFORE the heal began: the adjacency up.
        src = _ReadOnce(running, _adj_doc(T0 - 600))
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=src)
        assert got["outcome"] == "healed", got["words"]
        assert src.slept == [] and src.asked == [], "no poll, no reader asked to run"
        assert src.onces == ["descriptions only: read back, 2 s"]
        (step,) = [s for s in got["steps"] if s["step"] == "symptom"]
        assert step["words"].startswith("descriptions only: read back, 2 s; the symptom is gone "
                                        "in its store's last read (not waited on")
        assert "wait_s" not in step, "no wait declared: none is made"

    def test_a_symptom_still_there_is_said_never_green(self, lab):
        running = self.described()
        d = decided(running, triggers=[CFG, ADJ], kinds=("changed_line",))
        src = _ReadOnce(running, _adj_doc(T0 - 600, self.DOWN))
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=src)
        assert got["outcome"] == "symptom_remains", got["words"]
        assert "still there in its store's last read" in got["words"]
        assert src.slept == []

    def test_a_read_from_before_the_symptom_began_is_never_gone(self, lab):
        """The adjacency dropped at T0 - 900 and its reader has failed since, keeping its last
        good value from T0 - 1200, which shows nothing down: that read knows nothing of the
        drop, so the heal is partial, never healed, and the incident is not closed green."""
        running = self.described()
        d = decided(running, triggers=[CFG, ADJ], kinds=("changed_line",))
        src = _ReadOnce(running, _adj_doc(ADJ["epoch"] - 300))
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=src)
        assert got["outcome"] == "partial", got["words"]
        assert "could not be read in its store" in got["words"] and "stale" in got["words"]
        assert src.slept == []

    def test_a_store_never_read_is_unreadable_partial(self, lab):
        running = self.described()
        d = decided(running, triggers=[CFG, ADJ], kinds=("changed_line",))
        src = _ReadOnce(running, {})
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=src)
        assert got["outcome"] == "partial" and "could not be read in its store" in got["words"]
        assert src.slept == []

    def test_any_other_line_keeps_the_symptoms_wait(self, lab):
        """Unclassified is the full wait: the same heal for a logging host (a management
        line, not cosmetic: it can clear a log's symptom) reads its symptom as before."""
        running = changed(("logging host 192.0.2.50\n", ""))
        d = decided(running, triggers=[CFG, ADJ], kinds=("missing_line",))
        src = _ReadOnce(running, _adj_doc(T0 - 600))
        got = A.act_one("Default", d["id"], now=T0 + 5, sources=src)
        assert src.onces == [""], "no read-back-only words: the full wait"
        assert got["outcome"] == "partial", got["words"]   # the store not read since the change
        assert src.slept and set(src.slept) == {A.POLL_SECONDS}

    @pytest.mark.parametrize("lines, words", [
        ([(("interface GigabitEthernet2",), " description to leaf")], "descriptions only"),
        ([(("interface GigabitEthernet2",), " no description")], "descriptions only"),
        ([((), "snmp-server location rack 4"), ((), "alias exec sib show ip bgp summary")],
         "SNMP location and aliases only"),
        ([((), "banner motd ^Cauthorised use only^C"), ((), "logging buffered 64000")],
         "banners and the logging buffer only"),
        ([(("interface GigabitEthernet2",), " description to leaf"),
          (("interface GigabitEthernet2",), " ip ospf cost 10")], ""),
        ([(("interface GigabitEthernet2",), " ipv6 address 2001:db8::9/64")], ""),
        ([((), "interface Loopback9")], ""),
        # A missing interface departs as one stanza unit, its header its own line: never
        # cosmetic, though its only other line is a description.
        ([((), "interface Loopback9"), (("interface Loopback9",), " description x")], ""),
        ([((), "logging host 192.0.2.50")], ""),
        ([(("router bgp 65001",), " neighbor 192.0.2.9 description x")], ""),
        ([], ""),
    ])
    def test_which_units_are_read_back_only(self, lines, words):
        units = [{"op": "change", "add": lines, "remove": []}]
        assert A.readback_only(units) == words


class TestTheConfirmationTakesNoNetworkLock:
    """C3864 (the operator's rehearsal, 2026-11-16: r6's act, its golden step's read refused by
    another act's list-wide drift check, "DriftRunning: A drift check is already running for
    this list", ended "partial" and read as needing a person). A heal's confirmation reads its
    own device and judges it against its golden under no network lock (`Sources.read_at_golden`):
    with the drift check's own one-run lock held, as a running check holds it, it reads clean."""

    def test_a_running_drift_check_never_refuses_the_confirmation(self, lab, monkeypatch):
        from modules import drift_check
        from modules.heal import act
        monkeypatch.setattr("modules.goldens._golden_record",
                            lambda ip, network: {"text": GOLDEN})
        src = act.Sources("Lab")
        monkeypatch.setattr(src, "read", lambda dev: (GOLDEN, ""))
        with drift_check._OneRun(drift_check._run_lock_path("Lab"), "another act's check"):
            with pytest.raises(drift_check.DriftRunning):
                with drift_check._OneRun(drift_check._run_lock_path("Lab"), "a second check"):
                    pass
            got = src.read_at_golden("r2", {"hostname": "r2", "ip": "192.0.2.12"})
        assert got["state"] == "clean", got


class TestAConfirmationKeepsItsSeconds:
    """C3888: `CONFIRM_BOUND_S` is reasoned until a real confirmation's time is read, and the
    record replaced its claim whole, so when it was taken was lost. A confirmation taken by
    `claim_confirm` keeps its start and its seconds beside its end; one with no claim keeps
    neither (no guessed start)."""

    @pytest.mark.parametrize("field", ["confirmed_closed", "confirm_wanted"])
    def test_a_taken_confirmation_keeps_when_it_was_taken_and_its_seconds(self, lab, field):
        from tests.test_heal_decide import I, settle
        inc = settle(GOLDEN + ROUTE4, device="edge-b")
        taken = I.claim_confirm("Default", inc["id"], 1000.0, field=field,
                                due=lambda i, t: True)
        assert taken[field]["state"] == "reading"
        I.record_confirm("Default", inc["id"], {"state": "fixed", "by": "mercury"},
                         now=1312.25, field=field)
        rec = next(i for i in I.read("Default")["incidents"] if i["id"] == inc["id"])[field]
        assert rec["state"] == "fixed" and rec["epoch"] == 1312.25
        assert rec["started_epoch"] == 1000.0 and rec["took_s"] == 312.2, rec
        assert rec["started_at"] == I._iso(1000.0)

    def test_one_recorded_with_no_claim_keeps_no_start(self, lab):
        from tests.test_heal_decide import I, settle
        inc = settle(GOLDEN + ROUTE4, device="edge-b")
        I.record_confirm("Default", inc["id"], {"state": "unread"}, now=500.0)
        rec = next(i for i in I.read("Default")["incidents"]
                   if i["id"] == inc["id"])["confirmed_closed"]
        assert rec["state"] == "unread"
        assert not {"started_at", "started_epoch", "took_s"} & set(rec), rec


class TestARepeatedConfirmWritesNoCopy:
    """C3887: each confirmation that finds no proof appended a copied act row, up to 24 a day
    per standing incident, each moving the step log's epoch. A result the act's newest row
    already ends with (its own confirm step, the same result) writes none; a new result, or a
    first confirmation, writes one as before."""

    def _confirm(self, monkeypatch, last, read_state="fail"):
        from modules.heal import act, decisions, steplog
        written = []
        monkeypatch.setattr(decisions, "find", lambda network, did: {
            "id": did, "incident": "hi-1", "device": "edge-b"})
        monkeypatch.setattr(act, "_incident", lambda network, iid: {
            "id": "hi-1", "state": "standing", "standing": {"act": True, "words": "x"}})
        monkeypatch.setattr(act, "_tail_step_of", lambda *a: None)
        monkeypatch.setattr(act, "_confirm_device", lambda *a, **kw: {
            "fixed": False, "read": {"state": read_state, "words": "edge-b differs", "at": ""},
            "symptom": {"state": "not read"}, "sym": {"words": "not read"}, "last": last})
        monkeypatch.setattr(steplog, "record_act", lambda network, d, row, **kw:
                            written.append(row))
        got = act.confirm_before_ai("Default", "act:hd-1")
        assert got["state"] == "not_fixed", got
        return written

    def test_a_first_confirmation_writes_its_copy(self, monkeypatch):
        last = {"outcome": "failed", "steps": [{"step": "verify", "result": "failed"}]}
        (row,) = self._confirm(monkeypatch, last)
        assert row["steps"][-1]["step"] == "confirm" and row["steps"][-1]["result"] == "failed"

    def test_the_same_result_again_writes_none(self, monkeypatch):
        from modules.heal import act
        last = {"outcome": "failed", "steps": [{"step": act.CONFIRM_STEP, "result": "failed"}]}
        assert self._confirm(monkeypatch, last) == []

    def test_a_new_result_writes_its_copy(self, monkeypatch):
        from modules.heal import act
        last = {"outcome": "failed", "steps": [{"step": act.CONFIRM_STEP, "result": "failed"}]}
        (row,) = self._confirm(monkeypatch, last, read_state="unread")
        assert row["steps"][-1]["result"] == "unreadable"


class TestConfirmFirstsCopyKeepsItsWait:
    """C3882 (the second review of C3870, finding 1): confirm-first's not-fixed path writes a
    newer copy of the act's row; a heal refused by a guard that waits (planned work, a busy
    hold) must stay no failure in that copy too, or R1 starts the AI on a guard working as
    designed (`act.refusal_waits`, `fixit.auto.failures`)."""

    def _row(self, steps):
        return {"outcome": "refused", "words": "refused", "sent": False, "records": {},
                "steps": steps, "by": "auto"}

    def test_a_waiting_refusal_stays_waiting_in_the_copy(self):
        from modules.heal import act
        last = self._row([{"step": "stops", "result": "refused", "words": "planned work",
                           "waits": True}])
        assert act.refusal_waits(last)
        copy = act.confirm_copy(last, "failed", "no proof it is fixed", 1_700_000_000)
        assert act.refusal_waits(copy), copy
        assert copy["steps"][-1]["step"] == act.CONFIRM_STEP
        assert copy["steps"][-1]["words"] == "no proof it is fixed"

    def test_a_refusal_that_does_not_wait_is_still_a_failure_in_the_copy(self):
        from modules.heal import act
        last = self._row([{"step": "guards", "result": "refused", "words": "a guard refused"}])
        copy = act.confirm_copy(last, "failed", "no proof it is fixed", 1_700_000_000)
        assert not act.refusal_waits(copy)
        assert [s["step"] for s in copy["steps"]] == [act.CONFIRM_STEP]
