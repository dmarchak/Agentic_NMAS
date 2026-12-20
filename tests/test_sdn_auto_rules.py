"""Which rules AUTO may answer, and the dry run that judges them (C2013, C2012; PHASE8_PLAN 17.7,
items 4 and 3), through the loop's own pass on a fake clock. No network.

- AUTO answers a rule only while a person's approval of it holds, at the lower of the window's
  risk and the approval's; with none approved it cannot be turned on.
- A dry run sends nothing: a person still confirms each response, and beside each one stands what
  AUTO would have done, which is compared with what the person did, per rule.
"""
from html import unescape

import pytest

from modules import history_sources as H
from modules.sdn import closed_loop as CL
from modules.sdn import declared as D
from modules.sdn import loop as LP
from modules.sdn import modes as MD
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_modes_loop import NET, T0, agreed, collected, detection, mark_lab, observed
from tests.test_sdn_ops_v2 import _scan, form_fields, lab, mark_stage  # noqa: F401 - the fixture
from tests.test_sdn_snapshots import _ctx

PERSON = "admin@example.com"
WHO = {"actor": PERSON, "actor_verified": "access"}


@pytest.fixture
def net(networks, monkeypatch):  # noqa: F811
    """A network marked lab, with no rule approved and no device of its own."""
    monkeypatch.setattr("modules.device.load_saved_devices", lambda _p=None: [])
    MD.set_stage(NET, "lab", reason="the course lab's network", **WHO)
    return NET


def approve(rule="scan", risk="low", days=1, owner="the security team", earned=True, **kw):
    """Approve *rule*, its dry run first agreeing at the bar (`agreed`, C2014) unless not
    *earned*."""
    if earned:
        agreed(NET, [rule])
    return D.approve(NET, rule, **dict(WHO, **{"risk": risk, "owner": owner, "days": days,
                                               "reason": "12 of 12 in the dry run", "now": T0,
                                               **kw}))


def auto(risk="low", at=T0):
    MD.turn_on(NET, reason="lab 8 run", until=at + 3600, allowed_risk=risk, now=at, **WHO)


def fired(rule="scan", source="192.0.2.7", key="k1"):
    return dict(detection(key), rule=rule, source=source)


def decide(rule="scan", risk="low", at=T0 + 1, action="drop_source"):
    return MD.decide(NET, risk, at, detection=fired(rule), action=action)


def a_pass(monkeypatch, at, d, *, preview=True, person=""):
    """One pass on detection *d*: what it answered, and each call to the response's own path."""
    calls = []

    def respond(_network, det, action=None, _params=None, confirm=None, **kw):
        calls.append("send" if confirm else "preview")
        if confirm:
            return {"ok": True, "id": "sdnop-1", "outcome": "verified"}
        return {"ok": preview, "error": "" if preview else "the switch did not answer",
                "ask": {"action": action, "changes": []}, "plan": {"hash": "h"}}

    monkeypatch.setattr(CL, "respond_to_threat", respond)
    monkeypatch.setattr(LP, "classify", lambda *_a, **_k: {
        "action": "drop_source", "risk": "low", "params": {}, "classification": {},
        "person": bool(person), "why": person, "refused_call": "", "words": "planted"})
    out = LP.run_pass(NET, collect=collected, now=lambda: at,
                      observe=observed(fired=[d["key"]], detections=[d]),
                      driver=lambda n, c: {"ok": False, "error": "unused"})
    assert out["ok"], out["error"]
    return out, calls


class TestARuleIsApprovedForAuto:
    @pytest.mark.parametrize("edit,said", [
        ({"actor": ""}, "verified person"), ({"actor_verified": "none"}, "verified person"),
        ({"reason": " "}, "reason"), ({"owner": ""}, "owner"), ({"days": 91}, "at most 90"),
        ({"days": 0}, "at most 90"), ({"risk": "high"}, "'high'"), ({"rule": "link_down"},
                                                                  "'link_down'")])
    def test_refused_naming_what_is_missing(self, net, edit, said):
        with pytest.raises(D.DeclaredRefused) as exc:
            approve(**edit)
        assert said in str(exc.value) and D.approvals(NET, T0)["rows"] == []

    def test_one_holds_for_each_rule(self, net):
        approve()
        with pytest.raises(D.DeclaredRefused, match="already approved"):
            approve(risk="medium")
        approve("flood")
        assert len(D.approvals(NET, T0)["rows"]) == 2

    def test_with_none_auto_cannot_be_turned_on(self, net):
        with pytest.raises(MD.ModeRefused, match="none is approved"):
            auto()
        approve(days=0.01)                              # 864 s
        with pytest.raises(MD.ModeRefused, match="none is approved"):
            auto(at=T0 + 900)
        auto()
        assert MD.current(NET, T0 + 1)["mode"] == "auto"


class TestAutoAnswersOnlyThose:
    def test_only_the_rule_approved(self, net):
        approve("scan")
        auto()
        assert decide("scan")["auto"]
        got = decide("flood")
        assert not got["auto"] and "no one has approved its rule" in got["words"], got

    @pytest.mark.parametrize("window,approved,runs", [
        ("medium", "medium", True), ("medium", "low", False), ("low", "medium", False)])
    def test_at_the_lower_of_the_two_risks(self, net, window, approved, runs):
        approve(risk=approved)
        auto(window)
        assert decide(risk="medium")["auto"] is runs
        assert decide(risk="low")["auto"]

    @pytest.mark.parametrize("how", ["ended", "expired", "unreadable"])
    def test_no_longer_once_it_stops_holding(self, net, how):
        row = approve(days=0.01)
        auto()
        assert decide()["auto"]
        if how == "ended":
            D.end(NET, row["id"], now=T0 + 5, **WHO)
        elif how == "unreadable":
            with open(D._path(NET), "a", encoding="utf-8") as fh:
                fh.write("not json\n")
        # An action on no source, so the list of hosts never targeted (the same store) is not
        # what refuses it.
        got = decide(at=T0 + (900 if how == "expired" else 10), action="remove_flow")
        assert not got["auto"], got
        assert ("which rules AUTO may answer cannot be read" if how == "unreadable" else
                "no one has approved its rule") in got["words"], got


class TestADryRunSendsNothing:
    def test_it_records_what_auto_would_have_done(self, net, monkeypatch):
        approve()                                       # so only the mode keeps it from sending
        MD.start_dry_run(NET, reason="a week of traffic", now=T0, **WHO)
        out, calls = a_pass(monkeypatch, T0 + 10, fired())
        assert calls == ["preview"] and out["applied"] == []
        (row,) = LP.awaiting(NET)["rows"]
        assert row["dry_run"]["auto"] is True and row["dry_run"]["action"] == "drop_source"
        assert f"AUTO would have sent the drop source at {LP._iso(T0 + 10)}" in \
            " ".join(x["words"] for x in out["lines"])

    @pytest.mark.parametrize("how,said", [
        ("never", "never targeted"), ("person", "the model asked for a person"),
        ("preview", "could not preview drop source: the switch did not answer")])
    def test_or_why_it_would_have_left_it_to_a_person(self, net, monkeypatch, how, said):
        MD.start_dry_run(NET, reason="a week of traffic", now=T0, **WHO)
        if how == "never":
            D.declare(NET, "never", "192.0.2.7", reason="the DNS server", now=T0, **WHO)
        a_pass(monkeypatch, T0 + 10, fired(), preview=how != "preview",
               person="the model asked for a person" if how == "person" else "")
        (row,) = LP.awaiting(NET)["rows"]
        assert row["dry_run"]["auto"] is False and said in row["dry_run"]["words"], row["dry_run"]

    def test_outside_one_nothing_is_recorded_or_previewed(self, net, monkeypatch):
        _out, calls = a_pass(monkeypatch, T0 + 10, fired())
        (row,) = LP.awaiting(NET)["rows"]
        assert calls == [] and "dry_run" not in row

    def test_it_needs_a_verified_person_and_a_reason_and_auto_off(self, net):
        for edit, said in (({"actor_verified": "none"}, "verified"), ({"reason": " "}, "reason"),
                           ({"allowed_risk": "high"}, "'high'")):
            with pytest.raises(MD.ModeRefused, match=said):
                MD.start_dry_run(NET, **dict(WHO, reason="r", now=T0, **{}) | edit)
        approve()
        auto()
        with pytest.raises(MD.ModeRefused, match="turn it off first"):
            MD.start_dry_run(NET, reason="r", now=T0 + 1, **WHO)

    def test_a_network_of_any_stage_may_run_one_and_end_it(self, net):
        MD.set_stage(NET, "production", reason="it carries traffic", **WHO)
        MD.start_dry_run(NET, reason="before AUTO", now=T0, **WHO)
        assert MD.current(NET, T0 + 99 * 86400)["mode"] == "dry_run", "it has no expiry"
        MD.turn_off(NET, now=T0 + 5, **WHO)
        assert MD.current(NET, T0 + 6)["mode"] == "hitl"
        with pytest.raises(MD.ModeRefused, match="nor a dry run"):
            MD.turn_off(NET, now=T0 + 7, **WHO)


class TestItIsComparedWithThePerson:
    def test_by_rule_and_by_what_they_did(self, net):
        def kept(n, rule="scan", would=True):
            return LP.propose(NET, fired(rule, key=f"k{n}"), "drop_source", "low", why="x",
                              now=T0 + n, dry_run={"auto": would, "action": "drop_source",
                                                   "words": "planted"})["id"]

        def did(rid, how, **kw):
            LP.resolve(NET, rid, how, actor=PERSON, now=T0 + 50, **kw)

        did(kept(1), "confirmed", action="drop_source")
        did(kept(2), "confirmed", action="rate_limit_source")
        did(kept(3), "dismissed", why="a test of ours")
        LP.closed_by(NET, kept(4), "cleared", why="no switch shows it")
        kept(5)
        did(kept(6, would=False), "confirmed", action="drop_source")
        did(kept(7, "flood"), "confirmed", action="drop_source")
        assert MD.agreement(NET)["rules"] == {
            "scan": {"would": 4, "same": 1, "other": 1, "dismissed": 1, "waiting": 1},
            "flood": {"would": 1, "same": 1, "other": 0, "dismissed": 0, "waiting": 0}}


class TestARuleEarnsAutoByItsDryRun:
    """C2014: a rule is approved for AUTO, and AUTO answers it, only while its dry run agreed
    with the people who answered it at 15.12's bar (95%) over at least 20 answered."""

    @pytest.mark.parametrize("same,other,said", [
        (19, 0, "its dry run has 19 response(s) a person answered, and AUTO needs at least 20, "
                "of which 95% agree"),
        (18, 2, "people sent what its dry run would have in 18 of 20 (90%), and AUTO needs 95%"),
    ])
    def test_short_of_the_bar_it_is_refused_naming_both(self, net, same, other, said):
        agreed(NET, ["scan"], same=same, other=other)
        with pytest.raises(D.DeclaredRefused) as got:
            approve(earned=False)
        assert str(got.value) == f"scan cannot be approved for AUTO yet: {said}"
        assert D.approvals(NET, T0)["rows"] == []

    def test_at_the_bar_it_is_approved_and_another_rule_s_record_does_not_count(self, net):
        agreed(NET, ["flood"])
        with pytest.raises(D.DeclaredRefused, match="has 0 response"):
            approve(earned=False)
        agreed(NET, ["scan"], same=19, other=1)
        assert approve(earned=False)["rules"] == ["scan"]

    def test_an_approval_whose_dry_run_falls_under_the_bar_stops_auto(self, net):
        approve()
        auto()
        assert decide()["auto"] is True
        agreed(NET, ["scan"], same=0, other=2)                 # 20 of 22
        got = decide()
        assert got["auto"] is False and got["autonomous"] is None
        assert got["words"] == (f"{MD.THIS_ONE_WORDS}: people sent what its dry run would have "
                                "in 20 of 22 (90%), and AUTO needs 95%")

    def test_an_unreadable_record_is_never_read_as_earned(self, net, monkeypatch):
        monkeypatch.setattr(MD, "agreement", lambda _n: {"state": "unreadable", "rules": {},
                                                          "error": "line 3 is not JSON"})
        assert MD.agreement_refusal(NET, "scan") == (
            "what people did with its dry run cannot be read (line 3 is not JSON)")


class TestAnApprovalIsTheRulesReview:
    """C2015: what the rule did is put before the person approving it, and kept with that."""

    @staticmethod
    def did(n, how="", rule="scan", at=T0, **kw):
        rid = LP.propose(NET, fired(rule, key=f"k{rule}{n}"), "drop_source", "low", why="x",
                         now=at + n, refused_call=kw.pop("refused_call", ""))["id"]
        if how:
            LP.resolve(NET, rid, how, actor=PERSON, now=at + n, **kw)

    @staticmethod
    def sent(monkeypatch, *rows, state="ok"):
        monkeypatch.setattr("modules.sdn.flow_intent.operations", lambda _n: {
            "state": state, "error": "the flow record: bad line" if state != "ok" else "",
            "rows": [{"kind": "operation", "at": LP._iso(T0 + i), "mode": mode, "outcome": outcome,
                      "response": {"kind": kind, "detection": {"rule": rule}}}
                     for i, (mode, outcome, kind, rule) in enumerate(rows)]})

    def test_what_people_did_what_auto_did_and_what_failed(self, net, monkeypatch):
        self.did(1, "confirmed")
        for n in (2, 3):
            self.did(n, "dismissed", why="our own backup")
        self.did(4, "dismissed", why="a test")
        self.did(5, refused_call="call-1")
        self.did(1, "confirmed", rule="flood")
        self.sent(monkeypatch, ("auto", "verified", "response", "scan"),
                  ("auto", "rolled_back", "response", "scan"),
                  ("hitl", "rollback_failed", "response", "scan"),
                  ("auto", "rolled_back", "reapply", "scan"))
        got = MD.rule_records(NET, T0 + 100)["rules"]
        assert got["scan"] == {"proposed": 5, "confirmed": 1, "dismissed": 3, "refused": 1,
                               "answered": 2, "failed": 2,
                               "reasons": [["our own backup", 2], ["a test", 1]]}
        assert (got["flood"]["proposed"], got["flood"]["answered"]) == (1, 0)

    def test_only_the_last_ninety_days(self, net):
        self.did(1, "dismissed", why="long ago")
        self.did(2, "confirmed", at=T0 + 80 * 86400)
        got = MD.rule_records(NET, T0 + 91 * 86400)["rules"]["scan"]
        assert (got["proposed"], got["dismissed"], got["reasons"]) == (1, 0, []), got

    def test_the_approval_keeps_it_and_history_says_it(self, net):
        import time
        now = time.time()
        self.did(1, "dismissed", why="our own backup", at=now - 100)
        row = approve(now=now)
        assert "1 put to a person (0 confirmed, 1 dismissed)" in row["record"], row
        assert "our own backup (1)" in row["record"]
        assert approve("flood", now=now)["record"] == "nothing in the last 90 days"
        drawn = [e for e in H.sdn_modes(_ctx())["events"] if "approved" in e["what"]]
        assert row["record"] in str(drawn[0]["record"]), drawn

    def test_one_that_cannot_be_read_approves_nothing(self, net, monkeypatch):
        self.sent(monkeypatch, state="unreadable")
        with pytest.raises(D.DeclaredRefused, match="the flow record: bad line"):
            approve()
        assert D.approvals(NET, T0)["rows"] == []

    def test_more_reasons_than_are_said_are_counted(self):
        words = MD.record_words({"proposed": 9, "confirmed": 0, "dismissed": 9, "refused": 0,
                                 "answered": 0, "failed": 0,
                                 "reasons": [["a", 4], ["b", 2], ["c", 1], ["d", 1], ["e", 1]]})
        assert words.endswith("dismissed as: a (4); b (2); c (1); and 2 more"), words


class TestOnTheScreen:
    @staticmethod
    def card(html):
        html = unescape(html)
        return html[html.index('class="card sdn-mode"'):html.index('class="card sdn-declared"')]

    def test_auto_is_offered_once_a_rule_is_approved_there(self, lab):  # noqa: F811
        c = lab["client"]
        mark_stage(c, "lab")
        html = self.card(c.get(f"/v2/sdn/responses?list={NET}").get_data(as_text=True))
        assert "no rule is approved for AUTO" in html and html.count("a person confirms it") == 3
        r = c.post("/v2/sdn/mode", data={"list": NET, "mode": "auto", "reason": "r", "hours": "1",
                                         "risk": "low"})
        assert r.status_code == 409 and "approve a rule first" in r.get_data(as_text=True)
        add = {"list": NET, "kind": "auto", "rule": "scan", "risk": "low", "owner": "the team",
               "reason": "20 of 20", "days": "7"}
        # C2014: refused in place, naming the dry run's figures and the bar, until it earns it.
        said = unescape(c.post("/v2/sdn/declared/add", data=add).get_data(as_text=True))
        assert ("scan cannot be approved for AUTO yet: its dry run has 0 response(s) a person "
                "answered, and AUTO needs at least 20, of which 95% agree") in said
        assert D.approvals(NET)["rows"] == []
        agreed(NET, ["scan"])
        r = c.post("/v2/sdn/declared/add", data=add)
        html = self.card(r.get_data(as_text=True))
        assert "owner the team" in html and "no rule is approved for AUTO" not in html
        assert html.count("a person confirms it") == 2
        assert c.post("/v2/sdn/mode", data={"list": NET, "mode": "auto", "reason": "r",
                                            "hours": "1", "risk": "low"}).status_code == 200
        (row,) = D.approvals(NET)["rows"]
        assert row["by"] == "test-person@example.invalid"
        r = c.post(f"/v2/sdn/declared/{row['id']}/end", data={"list": NET})
        assert r.status_code == 200 and D.approvals(NET)["rows"] == []

    def test_a_dry_run_from_its_start_to_what_a_person_did(self, lab):  # noqa: F811
        c = lab["client"]
        r = c.post("/v2/sdn/mode", data={"list": NET, "mode": "dry_run", "reason": "",
                                         "risk": "low"})
        assert r.status_code == 409 and "recorded reason" in r.get_data(as_text=True)
        r = c.post("/v2/sdn/mode", data={"list": NET, "mode": "dry_run", "risk": "low",
                                         "reason": "a week of traffic"})
        html = self.card(r.get_data(as_text=True))
        assert "Dry run since" in html and "End the dry run" in html
        row = LP.propose(NET, _scan("192.0.2.1"), "drop_source", "low", why="HITL", dry_run={
            "auto": True, "action": "drop_source", "words": "Dry run: AUTO would have sent it"})
        html = c.get(f"/v2/sdn/responses?list={NET}").get_data(as_text=True)
        assert "Dry run: AUTO would have sent it" in html and "1 awaiting you" in self.card(html)
        fields = form_fields(c.post(f"/v2/sdn/response/{row['id']}/preview",
                                    data={"list": NET}).get_data(as_text=True))
        assert "Done, verified" in c.post("/v2/sdn/response/confirm",
                                          data=fields).get_data(as_text=True)
        html = self.card(c.post("/v2/sdn/mode", data={"list": NET, "mode": "hitl"})
                         .get_data(as_text=True))
        assert "1 put to a person (1 confirmed, 0 dismissed), 0 answered by AUTO, 0 not " \
               "verified" in html, "C2015"
        assert "the same in 1 of 1" in html and "Start a dry run…" in html

    def test_history_has_the_dry_run_and_the_approval(self, net):
        import time
        MD.start_dry_run(NET, reason="a week of traffic", **WHO)
        row = approve(now=time.time())
        D.end(NET, row["id"], **WHO)
        assert [(r["what"], r["detail"]) for r in H.sdn_modes(_ctx())["events"]
                if "lab" not in r["what"]] == [
            ("Dry run started for SDN responses", "a week of traffic"),
            ("Rule approved for AUTO SDN responses", "scan: 12 of 12 in the dry run"),
            ("Rule approved for AUTO SDN responses: ended", "scan")]


def test_the_lab_s_own_set_up_approves_every_rule(networks):  # noqa: F811
    """The floor for every other test that turns AUTO on through `mark_lab`."""
    mark_lab(NET)
    assert {r["rules"][0] for r in D.approvals(NET, T0)["rows"]} == set(CL.RULES)
