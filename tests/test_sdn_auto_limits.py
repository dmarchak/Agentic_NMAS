"""SDN AUTO turns itself off (C2011; PHASE8_PLAN 17.7, item 2; `modes.breaker`, `modes.refusals`,
`modes.trip`, asked by `loop.run_pass`), no network, a fake clock.

- One detection more than `ACTIONS_AN_HOUR` within an hour, or a source AUTO already answered
  since it was turned on: AUTO is off, that detection is a person's, and nothing is sent.
- An action of AUTO's own that did not end verified, and `REFUSED_AN_HOUR` refused AI
  classifications within an hour: AUTO is off.
- A record of what AUTO did that cannot be read is never read as none: a person confirms.
- Only a person turns AUTO on again; the Mode card, Needs attention and History say it was
  Mercury, when and why. History draws every change of the mode.
"""
import pytest

from modules import attention as A
from modules import history_sources as H
from modules import operation_stages
from modules.sdn import closed_loop as CL
from modules.sdn import flow_intent as F
from modules.sdn import loop as LP
from modules.sdn import modes as MD
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_modes_loop import NET, T0, collected, detection, mark_lab, observed
from tests.test_sdn_snapshots import _ctx

PERSON = "admin@example.com"


def turned_on():
    """AUTO turned on at `T0` on a network marked lab, its rules approved."""
    mark_lab(NET)
    return MD.turn_on(NET, actor=PERSON, actor_verified="access", reason="lab 8 run",
                      until=T0 + 20 * 3600, allowed_risk="low", now=T0)


def did(at, source, since=None, outcome="verified", mode="auto"):
    """One operation as `flow_ops._record` keeps it."""
    F.record_operation(NET, {
        "id": f"sdnop-{int(at - T0)}", "at": LP._iso(at), "mode": mode, "outcome": outcome,
        "actor": LP.AUTO_ACTOR, "actor_verified": "system",
        "autonomous": {"since": since or LP._iso(T0)},
        "response": {"kind": "response", "action": "drop_source",
                     "detection": {"source": source}}})


def _from(source, key="k1"):
    return dict(detection(key), source=source, words=f"{source} reached 25 ports")


def a_pass(monkeypatch, at, d, outcome="verified", refused=""):
    """One pass of the loop on detection *d*, its classification passed (or *refused* by the
    check), the apply answered *outcome*. ``(what the pass answered, what was sent)``."""
    sent = []

    def respond(_network, _d, action, _params=None, *, confirm=None, **_kw):
        if confirm is None:
            return {"ok": True, "ask": {"a": 1}, "plan": {"hash": "h"}}
        sent.append(action)
        return {"id": "sdnop-now", "outcome": outcome}

    monkeypatch.setattr(CL, "respond_to_threat", respond)
    monkeypatch.setattr(LP, "classify", lambda _n, _d, _job, **_kw: {
        "action": CL.DEFAULT_ACTION[d["rule"]], "params": {},
        "risk": CL.CATALOGUE[CL.DEFAULT_ACTION[d["rule"]]]["risk"],
        "classification": {} if refused else {"threat_type": "planted"},
        "person": bool(refused), "why": "the check refused it" if refused else "",
        "refused_call": refused, "words": "planted"})
    out = LP.run_pass(NET, collect=collected, observe=observed(fired=[d["key"]], detections=[d]),
                      now=lambda: at, driver=lambda n, c: {"ok": False, "error": "unused"})
    return out, sent


def _left_to_a_person(out, sent):
    assert sent == [] and out["applied"] == []
    (row,) = LP.awaiting(NET)["rows"]
    return row["why"]


class TestWhatTurnsItOff:
    def test_one_more_than_its_most_in_an_hour(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        for i in range(MD.ACTIONS_AN_HOUR):
            did(T0 + 60 * i, f"192.0.2.{10 + i}")
        why = _left_to_a_person(*a_pass(monkeypatch, T0 + 600, _from("192.0.2.99")))
        assert why.startswith("Mercury turned AUTO off: it answered 5 detections within an hour")
        assert MD.current(NET, T0 + 601)["mode"] == "hitl"

    def test_the_same_number_over_more_than_an_hour_does_not(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        for i in range(MD.ACTIONS_AN_HOUR):
            did(T0 + 60 * i, f"192.0.2.{10 + i}")
        out, sent = a_pass(monkeypatch, T0 + 3700, _from("192.0.2.99"))
        assert sent == ["drop_source"] and MD.current(NET, T0 + 3701)["mode"] == "auto", out

    def test_a_source_it_already_answered(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        did(T0 + 60, "192.0.2.7")
        why = _left_to_a_person(*a_pass(monkeypatch, T0 + 5 * 3600, _from("192.0.2.7")))
        assert "192.0.2.7 fired again after AUTO answered it once (operation sdnop-60)" in why

    @pytest.mark.parametrize("kw", [{"mode": "hitl"}, {"since": "2026-01-01T00:00:00Z"}])
    def test_a_person_s_answer_or_an_earlier_auto_s_is_not_counted(self, networks, monkeypatch, kw):  # noqa: F811
        turned_on()
        did(T0 + 60, "192.0.2.7", **kw)
        out, sent = a_pass(monkeypatch, T0 + 600, _from("192.0.2.7"))
        assert sent == ["drop_source"], out["lines"]

    @pytest.mark.parametrize("outcome", ["rolled_back", "rollback_failed"])
    def test_its_own_action_that_did_not_end_verified(self, networks, monkeypatch, outcome):  # noqa: F811
        turned_on()
        out, sent = a_pass(monkeypatch, T0 + 60, _from("192.0.2.7"), outcome=outcome)
        assert sent == ["drop_source"]
        off = MD.current(NET, T0 + 61)["tripped"]
        assert off["why"] == f"its drop source (operation sdnop-now) ended " \
                             f"{outcome.replace('_', ' ')}"
        assert [x["words"] for x in out["lines"] if x["step"] == "mode"] == [
            f"Mercury turned AUTO off: {off['why']}. A person confirms each response until a "
            "person turns AUTO on again"]

    def test_the_classifications_the_check_refused(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        for i in range(MD.REFUSED_AN_HOUR):
            assert MD.current(NET, T0 + 60 * i)["mode"] == "auto"
            a_pass(monkeypatch, T0 + 60 * (i + 1), _from(f"192.0.2.{10 + i}", f"k{i}"),
                   refused=f"aicall-{i}")
        assert MD.current(NET, T0 + 300)["tripped"]["why"].startswith(
            "the check refused 3 AI classifications within an hour")

    def test_a_record_that_cannot_be_read_is_never_none(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        monkeypatch.setattr(F, "operations", lambda n: {"state": "unreadable", "rows": [],
                                                        "error": "torn"})
        why = _left_to_a_person(*a_pass(monkeypatch, T0 + 60, _from("192.0.2.7")))
        assert "what AUTO already did cannot be read (torn)" in why
        assert MD.current(NET, T0 + 61)["mode"] == "auto", "only this one is a person's"


class TestWhichFlowItRemoves:
    """C2021: of the unauthorised flows, AUTO removes only one that diverts traffic."""

    def _flow(self, effect):
        return {**detection("k1", "unauthorised_flow"), **({"effect": effect} if effect else {})}

    @pytest.mark.parametrize("cls", [c for c in F.EFFECTS if c != "diverts"] + [None])
    def test_any_other_effect_is_a_person_s(self, networks, cls):  # noqa: F811
        turned_on()
        got = MD.decide(NET, "low", T0 + 60, action="remove_flow",
                        detection=self._flow(cls and {"class": cls, "words": "x"}))
        assert not got["auto"] and got["autonomous"] is None
        assert got["words"].endswith(
            "AUTO removes only an unauthorised flow that diverts traffic, and this one's effect "
            f"is: {MD.EFFECT_SAID[cls or 'unknown']}")

    def test_one_that_diverts_is_removed(self, networks):  # noqa: F811
        turned_on()
        assert MD.decide(NET, "low", T0 + 60, action="remove_flow",
                         detection=self._flow({"class": "diverts", "words": "x"}))["auto"]

    def test_an_effect_changes_no_other_action(self, networks):  # noqa: F811
        turned_on()
        assert MD.decide(NET, "low", T0 + 60, action="drop_source", detection=dict(
            _from("192.0.2.9"), effect={"class": "forwards"}))["auto"]

    def test_the_loop_sends_nothing_and_says_why(self, networks, monkeypatch):  # noqa: F811
        """Through the real pass: a flow that only forwards awaits a person, the reason kept."""
        turned_on()
        MD.turn_on(NET, actor=PERSON, actor_verified="access", reason="lab 8 run",
                   until=T0 + 20 * 3600, allowed_risk="medium", now=T0)
        out, sent = a_pass(monkeypatch, T0 + 60, self._flow({"class": "forwards", "words": "x"}))
        assert sent == [] and out["applied"] == []
        (row,) = LP.awaiting(NET)["rows"]
        assert row["action"] == "remove_flow"
        assert "this one's effect is: it forwards as the controller would" in row["why"]


class TestWhereItIsSaid:
    def _tripped(self):
        got = MD.trip(NET, "192.0.2.7 fired again", T0 + 60)
        assert got == {"tripped": True, "words": "Mercury turned AUTO off: 192.0.2.7 fired again"}
        return MD.current(NET, T0 + 61)["tripped"]

    def test_once_and_only_a_person_turns_it_on_again(self, networks):  # noqa: F811
        turned_on()
        self._tripped()
        assert MD.trip(NET, "again", T0 + 70)["tripped"] is False
        assert MD.current(NET, T0 + 61)["words"] == (
            f"A person confirms each response: Mercury turned AUTO off at {LP._iso(T0 + 60)}, "
            "because 192.0.2.7 fired again")
        MD.turn_on(NET, actor=PERSON, actor_verified="access", reason="looked", until=T0 + 900,
                   now=T0 + 80)
        assert MD.current(NET, T0 + 81)["mode"] == "auto"
        assert MD.current(NET, T0 + 81)["tripped"] is None

    def test_needs_attention_has_a_row_until_then_or_a_day(self, networks):  # noqa: F811
        turned_on()
        tripped = self._tripped()
        got = A.sdn_loop_source(found={NET: None}, now=T0 + 120, tripped={NET: tripped})
        (r,) = got["rows"]
        assert (r["kind"], r["level"]) == ("auto_tripped", "warning")
        assert r["what"] == "Mercury turned SDN AUTO off on Default"
        assert "because 192.0.2.7 fired again" in r["cause"]
        assert r["action"]["href"] == "/v2/sdn/responses?list=Default"
        assert r["clears"]["ways"] == ["resolves", "time"]
        assert A.sdn_loop_source(found={NET: None}, now=T0 + 60 + 86400,
                                 tripped={NET: tripped})["rows"] == []
        assert A.sdn_loop_source(found={NET: None}, now=T0 + 120, tripped={NET: None})["rows"] == []

    def test_history_draws_every_change_of_the_mode(self, networks):  # noqa: F811
        turned_on()
        self._tripped()
        MD.turn_on(NET, actor=PERSON, actor_verified="none-such", reason="looked",
                   until=T0 + 900, now=T0 + 80)
        MD.turn_off(NET, actor=PERSON, actor_verified="access", why="done", now=T0 + 90)
        rows = [r for r in H.sdn_modes(_ctx())["events"] if "approved" not in r["what"]]
        assert [(r["what"], r["detail"], r["outcome"]) for r in rows] == [
            ("AUTO turned on for SDN responses", "lab 8 run", "on"),
            ("Mercury turned AUTO off for SDN responses", "192.0.2.7 fired again", "off"),
            ("AUTO turned on for SDN responses", "looked", "on"),
            ("AUTO turned off for SDN responses", "done", "off")]
        assert dict(rows[0]["record"])["Risk allowed"] == "low" and rows[0]["who"] == PERSON
        assert H.sdn_modes(_ctx("edge1"))["events"] == [], "about no one device"
        assert operation_stages.HISTORY["sdn_v2.mode_set"] == ("sdn_modes",)
        assert "sdn_modes" in H.SOURCES

    def test_a_mode_record_that_cannot_be_read_is_said(self, networks):  # noqa: F811
        turned_on()
        with open(MD._path(NET), "a", encoding="utf-8") as fh:
            fh.write("{torn\n")
        (error,) = H.sdn_modes(_ctx())["errors"]
        assert "the SDN mode's record could not be read" in error


class TestTheOneStopSwitch:
    """C2016: Stop self-healing everywhere stops AUTO too, on every network, and the drill: the
    next pass after the press sends nothing."""

    def _stop(self):
        from modules.heal import policy

        return policy.stop(actor=PERSON, actor_verified="access", why="drill")

    def test_the_drill_a_pass_after_the_press_sends_nothing(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        assert a_pass(monkeypatch, T0 + 60, _from("192.0.2.7"))[1] == ["drop_source"]
        assert "SDN AUTO answers nothing on any network" in self._stop()["words"]
        why = _left_to_a_person(*a_pass(monkeypatch, T0 + 120, _from("192.0.2.8", "k2")))
        assert "AUTO is on and suspended, since self-healing is stopped everywhere" in why
        with pytest.raises(MD.ModeRefused, match="once a person resumes it"):
            MD.turn_on(NET, actor=PERSON, actor_verified="access", reason="r", until=T0 + 900,
                       now=T0 + 130)

    def test_a_press_between_the_preview_and_the_send_sends_nothing(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        monkeypatch.setattr(CL, "response_shape_refusal", lambda ask, action: "")
        self._stop()
        got = CL.respond_to_threat(NET, detection(), "drop_source", confirm={
            "ask": {"action": "drop_source", "detection": detection()}, "hash": "h"},
            mode="auto", autonomous={"reason": "r"}, actor=LP.AUTO_ACTOR)
        assert got["outcome"] == "refused" and "stopped everywhere" in got["error"], got
        assert F.operations(NET)["rows"] == []

    def test_a_switch_that_cannot_be_read_is_stopped(self, networks, monkeypatch):  # noqa: F811
        turned_on()
        from modules import settings_schema
        from modules.config import SettingsUnreadable

        def broken(*_a, **_kw):
            raise SettingsUnreadable("torn")

        monkeypatch.setattr(settings_schema, "get_setting", broken)
        assert "the kill switch cannot be read" in MD.stopped_words()

    def test_resuming_says_where_auto_runs_again_and_lifts_it(self, networks):  # noqa: F811
        auto = turned_on()
        from modules.heal import policy

        self._stop()
        p = policy.resume_plan(T0 + 60)
        (row,) = [r for r in p["networks"] if r["network"] == NET]
        assert row["words"].endswith(f"; SDN AUTO runs again until {auto['until']}")
        policy.resume(p["fingerprint"], actor=PERSON, actor_verified="access", person=True,
                      reason="drill over", now=T0 + 60)
        assert MD.decide(NET, "low", T0 + 61)["auto"] is True
