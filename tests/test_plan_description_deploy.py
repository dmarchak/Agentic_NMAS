"""C4384: "change an interface's description, then deploy it" (the operator's walk of 2026-11-29,
step 2), on every model, was dropped: the plan named `intent-description` then `intent-deploy`,
and the description step did not hand the intent it would commit to the deploy step, so the
plan engine refused the plan, and the assistant drew the dropped plan as the manual's gap.

Here the walk's own plans, as the four answers on the host's call ledger named them (Sonnet
twice, Haiku and Opus: identical steps), go the whole path on the host's real committed
documents (tests/test_committed_before_p1.py's `host`: r2's GigabitEthernet3 carries the walk's
description, "P2P to s2 Gi0/2 - RIPng"): the model's words through `assistant.plan_of` and
`assistant.drawn`, the plan engine's preview, and its run once approved. THE apply is stood in at
its one seam (`routes.deploy.apply_batch`, which sends to a device), recording what it was asked
to send and what was committed when it was asked.

And for every step kind a change admits that changes a device's intent (the specialised ones
beside the general `intent-edit`), one test each: it hands its intent on to a later deploy, or
the plan is refused before anything is previewed, in plain words.
"""
import pytest

from modules import plan_engine as E
from modules.ai import assistant
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)

PERSON = "person@example.invalid"
REASON = "walk test of approval"
WALK = "P2P to s2 Gi0/2 - RIPng - walk 2026-11-29"
NOW = "P2P to s2 Gi0/2 - RIPng"
#: The walk's step 2 plan, as each of the four answers named it (data/ai_calls.jsonl on the
#: host, calls ai-e015c1facc2e4c42 Sonnet, ai-ef1fdf395dff45c5 Haiku, ai-30253dfc01a24753 Sonnet,
#: ai-4299c33317384a1d Opus, 2026-11-29 18:20 to 18:22 UTC): identical, copied once.
RECORDED = {"params": [], "plan": "change", "steps": [
    {"operation": "intent-description", "params": [
        {"name": "device", "value": "r2"}, {"name": "interface", "value": "GigabitEthernet3"},
        {"name": "description", "value": WALK}]},
    {"operation": "intent-deploy", "params": [{"name": "device", "value": "r2"}]}]}
MODELS = ("claude-sonnet-5-5", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")


def _words(plan=RECORDED):
    """The answer as schema v5 reads it, its plan the recorded one (each answer's other fields
    as the walk's: covered, no citation, nothing read)."""
    from modules.ai import schemas
    model = schemas.REGISTRY[("assistant", 5)]
    return model.model_validate({
        "answer": "Mercury will change r2's intent, then deploy it, once you approve.",
        "cites": [], "covered": True, "screens": [], "plan": plan, "handoff": None,
        "reads": [], "no_tool": None, "confidence": {"score": 90, "basis": "a description"}})


def _params(plan=RECORDED) -> dict:
    """The plan engine's parameters for the recorded plan, as the plan card asks them."""
    return {"steps": [{"operation": s["operation"],
                       "params": {p["name"]: p["value"] for p in s["params"]}}
                      for s in plan["steps"]]}


@pytest.fixture
def lab(host, monkeypatch):  # noqa: F811
    """r2 Mercury's to change, its management path not cut by the program, nothing planned
    holding it, and THE apply's stand-in recording each call."""
    from modules.nsot import hostvars

    calls = []
    real = E._deploy_entry

    def entry(*a, **k):
        got = dict(real(*a, **k))
        got["expected_effects"] = dict(got.get("expected_effects") or {},
                                       reach_lost={"state": "known", "cut": [],
                                                   "why": "measured"})
        return got
    monkeypatch.setattr(E, "_deploy_entry", entry)
    monkeypatch.setattr("modules.inventory.management.refusal_for",
                        lambda network, device, what="": "")
    monkeypatch.setattr("modules.heal.guards.g3_planned",
                        lambda network, device, now, **kw: None)

    def apply_batch(network, confirmations, command_hashes, **kw):
        committed, _s = hostvars.committed_at_head(host["repo"], "r2")
        calls.append({"confirmations": confirmations, "command_hashes": command_hashes,
                      "committed": committed, "kw": kw})
        return {"results": [{"outcome": "deployed", "verify": {"ok": True}, "device": d}
                            for d in confirmations]}
    monkeypatch.setattr("routes.deploy.apply_batch", apply_batch)
    return dict(host, calls=calls)


class TestTheWalksPlan:
    def test_the_premise_r2s_intent_holds_the_walks_description(self, lab):
        from modules.nsot import hostvars
        text, _s = hostvars.committed_at_head(lab["repo"], "r2")
        assert f"description: {NOW}\n" in text

    @pytest.mark.parametrize("model", MODELS)
    def test_each_models_answer_keeps_its_plan_never_a_gap(self, lab, model, monkeypatch):
        """The answer's plan is held to the plan engine's schema and kept: drawn as an answer
        with its plan card, never dropped, never the manual's gap."""
        from modules.ai import calls
        uses = []
        monkeypatch.setattr(calls, "record_use", lambda *a, **k: uses.append(a) or {})
        got = assistant.drawn(_words(), {"place": {}, "drawn": []}, actor=PERSON,
                              call_id="ai-0123456789abcdef", cost_usd=0.0, records=())
        assert got["state"] == "answered" and got["gap"] is False, got
        assert got["plan"]["plan"] == "change" and not got["plan_dropped"], got
        assert uses and uses[0][1] == "shown: answered", uses

    def test_its_preview_deploys_the_description_from_the_plans_intent(self, lab):
        """Step 1 is the description's own preview; step 2 THE deploy's plan computed from the
        intent step 1 would commit: the one line, merge-only; nothing is written."""
        from tests.test_intent_patch import _git
        before = _git(lab["repo"], "rev-parse", "HEAD").strip()
        got = E.preview("Lab", E.CHANGE, _params())
        assert got["ok"], got["refused"]
        one, two = got["steps"]
        assert (one["kind"], two["kind"]) == ("intent-description", "intent-deploy")
        # The description, then the two lines the host's fixture already has pending (a deploy
        # of r2 alone sends them: tests/test_plan_intent_deploy.py), said as riding along.
        assert two["drawn"]["program"] == [
            "interface GigabitEthernet3", f" description {WALK}", "exit",
            "ip ssh source-interface Loopback0", "ip tftp source-interface Loopback0"], two
        assert "they ride along" in str(two["drawn"]), two["drawn"]
        assert "from this plan's intent change" in two["drawn"]["title"], two["drawn"]
        assert "candidate" not in one, "the patched text is the deploy's, never drawn"
        assert _git(lab["repo"], "rev-parse", "HEAD").strip() == before

    def test_approved_the_description_is_committed_before_the_deploy_sends_it(self, lab):
        from modules import identity
        from routes.deploy import plan_devices
        got = E.preview("Lab", E.CHANGE, _params())
        assert got["ok"], got["refused"]
        person = identity.Identity(actor=PERSON, email=PERSON, kind="person", verified=True,
                                   outcome="ok", peer_trusted=True, verification="access")
        with identity.carried(person):
            rec = E.run("Lab", E.CHANGE, _params(), got["hash"], actor=PERSON,
                        actor_verified="access", person=True, reason=REASON)
        assert rec["outcome"] == "done", rec.get("why")
        assert [s["state"] for s in rec["plan_steps"]] == ["done", "done"]
        (call,) = lab["calls"]
        assert f"description: {WALK}\n" in call["committed"], "committed before it was sent"
        entry = plan_devices("Lab", ["r2"])[0]
        assert call["command_hashes"] == {"r2": entry["command_hash"]}
        assert call["kw"]["actor"] == PERSON and not call["kw"].get("remove")

    def test_a_second_identical_plan_after_the_first_ran_has_nothing_to_change(self, lab):
        """The walk's step 5: the other card's plan, once the first has run, is refused by its
        own preview (intent already holds it); nothing runs twice."""
        from modules import identity
        first = E.preview("Lab", E.CHANGE, _params())
        person = identity.Identity(actor=PERSON, email=PERSON, kind="person", verified=True,
                                   outcome="ok", peer_trusted=True, verification="access")
        with identity.carried(person):
            assert E.run("Lab", E.CHANGE, _params(), first["hash"], actor=PERSON,
                         actor_verified="access", person=True,
                         reason=REASON)["outcome"] == "done"
        again = E.preview("Lab", E.CHANGE, _params())
        assert not again["ok"] and "Nothing to change: r2's committed intent already holds " \
            "what the patch asks" in again["refused"], again["refused"]
        assert len(lab["calls"]) == 1


# ── every step kind that changes intent: hands it on, or is refused in plain words ──────────

#: Written by hand (the expectation's own path): the step kinds a change admits that change a
#: device's intent, and what a later deploy of that device does with each. ``hands_on``: the
#: deploy's program is computed from the intent it would commit; ``refused``: the plan is refused
#: before anything is previewed (a device ZTP creates is pending until its own Verify).
INTENT_KINDS = {"intent-edit": "hands_on", "intent-description": "hands_on",
                "ztp-create": "refused"}


def test_the_step_kinds_that_change_intent_are_the_ones_listed():
    """A new step kind that changes intent joins `INTENT_KINDS` with its own test."""
    changing = {k for k in E.CHANGE_ADMITTED if "intent" in E.STEP_KINDS[k].announces}
    assert changing == set(INTENT_KINDS), changing
    for k, how in INTENT_KINDS.items():
        assert E.STEP_KINDS[k].candidate is (how == "hands_on"), k


def test_intent_edit_hands_its_intent_to_the_deploy(lab):
    change = {"path": "interfaces.GigabitEthernet3.description", "before": NOW, "after": WALK}
    got = E.preview("Lab", E.CHANGE, {"steps": [
        {"operation": "intent-edit", "params": {"device": "r2", "changes": [change]}},
        {"operation": "intent-deploy", "params": {"device": "r2"}}]})
    assert got["ok"], got["refused"]
    assert f" description {WALK}" in got["steps"][1]["drawn"]["program"]


def test_intent_description_hands_its_intent_to_the_deploy(lab):
    got = E.preview("Lab", E.CHANGE, _params())
    assert got["ok"], got["refused"]
    assert f" description {WALK}" in got["steps"][1]["drawn"]["program"]


def test_ztp_create_then_a_deploy_of_its_device_is_refused_in_plain_words():
    with pytest.raises(E.Refused) as got:
        E._change_steps({"steps": [
            {"operation": "ztp-create", "params": {"hostname": "edge9"}},
            {"operation": "intent-deploy", "params": {"device": "edge9"}}]})
    assert got.value.code == "unseen_intent"
    assert str(got.value) == (
        "step 2 deploys edge9, but step 1 (Create a device by ZTP (Add device's Create)) does "
        "not hand the intent it writes to a later step, so the deploy would send intent "
        "without it. Deploy edge9 as its own change once step 1 is done")


def test_a_description_and_an_intent_change_of_one_device_are_one_step(lab):
    """One intent change per device in a plan, as intent-edit holds it: a second change to the
    same device's intent is refused by its own preview, naming why."""
    change = {"path": "interfaces.GigabitEthernet3.shutdown", "before": False, "after": True}
    got = E.preview("Lab", E.CHANGE, {"steps": [
        _params()["steps"][0],
        {"operation": "intent-edit", "params": {"device": "r2", "changes": [change]}}]})
    assert not got["ok"], got
    assert "an earlier step of this plan changes r2's intent already" in got["refused"]
    got = E.preview("Lab", E.CHANGE, {"steps": [
        {"operation": "intent-edit", "params": {"device": "r2", "changes": [change]}},
        _params()["steps"][0]]})
    assert not got["ok"] and "changes r2's intent already" in got["refused"], got


def test_a_dropped_plan_is_mercurys_failure_never_a_gap(monkeypatch):
    """A plan Mercury cannot build is said as Mercury's failure, its reason one level down, and
    recorded as a dropped plan: never "The manual doesn't cover this", never a gap."""
    from modules.ai import calls
    uses = []
    monkeypatch.setattr(calls, "record_use", lambda *a, **k: uses.append((a, k)) or {})
    bad = dict(RECORDED, steps=[{"operation": "reboot-the-world-now", "params": []}])
    got = assistant.drawn(_words(bad), {"place": {}, "drawn": []}, actor=PERSON,
                          call_id="ai-0123456789abcdef", cost_usd=0.0, records=())
    assert got["state"] == "plan_dropped" and got["gap"] is False, got
    assert got["detail"] == assistant.PLAN_DROPPED
    assert "its plan is refused" in got["why"], got["why"]
    assert got["confidence"] == {"score": 90, "basis": "a description"}
    ((args, _kw),) = uses
    assert args[1] == "shown: plan dropped", args
    assert "answer" not in got, "the model's words would say a change is coming"


def test_a_cited_answer_whose_plan_is_dropped_keeps_its_sources(monkeypatch):
    """The review of 2026-11-29: an answer that stands on a passage it cites is drawn as
    answered, its sources kept, the dropped plan said beside it in the same plain words."""
    from modules.ai import calls
    monkeypatch.setattr(calls, "record_use", lambda *a, **k: {})
    bad = dict(RECORDED, steps=[{"operation": "reboot-the-world-now", "params": []}])
    words = _words(bad).model_copy(update={"cites": ["/v2/help/plans#a"]})
    passage = {"link": "/v2/help/plans#a", "page": "Plans", "heading": "A plan"}
    got = assistant.drawn(words, {"place": {}, "drawn": [passage]}, actor=PERSON,
                          call_id="ai-0123456789abcdef", cost_usd=0.0, records=())
    assert got["state"] == "answered" and got["cites"] == [passage], got
    assert got["plan_dropped"].startswith(assistant.PLAN_DROPPED + ": its plan is refused")


def test_a_dropped_plan_is_drawn_in_plain_words_with_its_reason_behind_details():
    import app as APP
    from flask import render_template
    got = {"ok": True, "state": "plan_dropped", "detail": assistant.PLAN_DROPPED,
           "why": "its plan is refused: step 2 is no step", "call_id": "ai-0123456789abcdef",
           "passages": [], "gap": False, "answer": ""}
    with APP.app.test_request_context("/v2/"):
        html = render_template("v2/_assistant_answer.html", got=got)
    assert "Mercury couldn&#39;t build a plan from the model&#39;s answer" in html or \
        "Mercury couldn't build a plan from the model's answer" in html, html
    assert "not in how you asked" in html and "<summary>Details</summary>" in html
    assert "Its plan is refused: step 2 is no step." in html
    assert "doesn" not in html.replace("couldn", ""), "never the manual's gap"
    assert "recorded as a gap" not in html
