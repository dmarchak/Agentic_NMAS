"""The toolbar assistant's cost targets (the operator's cost diet, 2026-11-29, C4388;
docs/design/ai-cost-diet.md section 3, "checked on every release").

The walk's description change cost $0.38 and 24 s on Opus: 59 manual passages sent to a change
request, a fixed prefix of about 11,000 tokens sent twice uncached, r2's whole intent read for one
interface, and a second round trip. Here the assistant's REAL request is built for two fixed
cases, by its own press path (`assistant.answer`, the read loop and the gateway's one body
builder, `gateway.request_body`), with the model never called: `gateway.ask` is stood in at its
seam, building the body the gateway would send and answering as the model would. Each body's
input is estimated at the measured 0.40 tokens a character (section 1's ledger: 11,788 tokens for
about 29,600 characters), every input token priced at the default model's cache-write rate (the
dearer of input and cache write, as the gateway's hold prices it) and every call's whole
``max_tokens`` at its output rate, by the default model's row (`profiles`).

- **A simple change** ("Change the description of r2 GigabitEthernet3 to X and deploy it", r2 in
  view): one call, no passages, the interface's stanza in the first pass's data and not r2's
  whole intent, the cache mark on the fixed prefix, ``max_tokens`` the pin's 2,000; under $0.01.
- **A diagnosis** ("Why is r2's GigabitEthernet2 dropping packets?", r2 in view): two calls (the
  stanza before the first, one show read between), under $0.05.

The fixtures are the host's committed documents (tests/test_committed_before_p1.py's `host`).
"""
import json
import os

import pytest

from modules.ai import assistant
from modules.ai import router_reads as RR
from tests.ai_person import PERSON, pressed_by
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#: The measured tokens a character (docs/design/ai-cost-diet.md section 1).
TOKENS_A_CHAR = 0.40
#: The targets, dollars (docs/design/ai-cost-diet.md section 3).
CHANGE_USD = 0.01
DIAGNOSIS_USD = 0.05
CHANGE = "Change the description of r2 GigabitEthernet3 to X and deploy it"
DIAGNOSIS = "Why is r2's GigabitEthernet2 dropping packets?"
#: r2's GigabitEthernet3 in its committed intent, and two other interfaces' descriptions: the
#: stanza is sent, the rest of the document is not.
STANZA = "P2P to s2 Gi0/2 - RIPng"
NOT_SENT = ("Containerlab management interface", "s4 Gi1/0 - VLAN 100 CORE", "mgmt identity")
SHOW = os.path.join(ROOT, "tests", "fixtures", "diagnose",
                    "r2__show_interfaces_GigabitEthernet2.txt")


@pytest.fixture(autouse=True)
def as_person():
    with pressed_by(PERSON):
        yield


@pytest.fixture
def press(host, monkeypatch):  # noqa: F811
    """r2 in view on Lab, its reads allowed (the device state class on), its read scope as
    `router_reads.scope_for` builds it for its golden's interfaces, the reads engine answering
    with the host's capture, and the model's seam (`gateway.ask`) building the real body and
    answering from a queue."""
    from modules.ai import calls, egress_classes, gateway
    from modules.nsot import listref, reads

    monkeypatch.setattr(listref, "network_id", lambda n: "lab")
    monkeypatch.setattr(egress_classes, "device_state_allowed",
                        lambda network: {"allowed": True, "why": ""})
    monkeypatch.setattr(egress_classes, "classification_marking", lambda network: "")
    monkeypatch.setattr(calls, "record_use", lambda *a, **k: {})

    def scope_for(network, hosts, **kw):
        return {"network": network, "addresses": [], "prefixes": [], "reads_as": "mercury",
                "ping_traceroute": False, "actor": "the assistant",
                "devices": {h: {"interfaces": ["GigabitEthernet1", "GigabitEthernet2",
                                               "GigabitEthernet3", "Loopback0"], "peers": [],
                                "dialect": "cisco_iosxe", "subscriptions": [],
                                "vlan_database": False, "vlan_database_words": "",
                                "read_account": True, "read_account_why": ""} for h in hosts}}
    monkeypatch.setattr(RR, "scope_for", scope_for)
    with open(SHOW, encoding="utf-8") as fh:
        shown = fh.read()

    def fake_run(list_name, hosts, commands, actor, *, by="person", purpose="", **kw):
        return {"id": reads.new_id(), "results": {hosts[0]: {
            "answers": [{"state": "answered", "command": c, "answer": shown} for c in commands],
            "signed_in_as": {"username": "mercury-ro", "source": "the read-only account"}}}}
    monkeypatch.setattr(reads, "run", fake_run)
    queue, bodies = [], []

    def ask(feature, prompt, schema_model, parts, *, trigger, context=None, model=None, **_k):
        built = gateway.request_body(feature, prompt, schema_model, parts, context=context,
                                     kind=trigger["kind"], model=model)
        assert "body" in built, built.get("refused")
        bodies.append(built["body"])
        n = len(bodies)
        return {"ok": True, "call_id": f"ai-{n:016x}", "cost_usd": 0.0,
                "output": schema_model.model_validate_json(json.dumps(queue.pop(0)))}
    monkeypatch.setattr(gateway, "ask", ask)

    def run(question, *answers, direct=False):
        from modules.ai import triggers
        if not direct:
            # What the model is sent when the request is worded so that Mercury's own form
            # does not answer it (`assistant.direct_answer`; its own case, below, costs
            # nothing): the targets are the model's request.
            monkeypatch.setattr(assistant, "direct_answer", lambda question, place: {})
        queue.extend(answers)
        place = {"screen": "Devices", "network": "Lab", "device": "r2", "incident": "",
                 "devices": []}
        got = assistant.answer(question, screen="Devices", place=place, actor=PERSON,
                               trigger=triggers.person(PERSON))
        return got, list(bodies)
    return run


def _answer(text="Mercury will change it, then deploy it, once you approve.", **over):
    return dict({"answer": text, "cites": [], "covered": True, "screens": [], "plan": None,
                 "handoff": None, "reads": [], "no_tool": None,
                 "confidence": {"score": 80, "basis": "the interface's intent read"}}, **over)


CHANGE_PLAN = {"plan": "change", "params": [], "steps": [
    {"operation": "intent-edit", "params": [
        {"name": "device", "value": "r2"},
        {"name": "changes", "value": json.dumps([{
            "path": "interfaces.GigabitEthernet3.description", "before": STANZA,
            "after": "X"}])}]},
    {"operation": "intent-deploy", "params": [{"name": "device", "value": "r2"}]}]}


def cost(body: dict) -> dict:
    """*body*'s estimated cost on the default model: its characters at `TOKENS_A_CHAR`, every
    input token at the cache-write rate, and its whole ``max_tokens`` of output."""
    from modules.ai import profiles

    model = profiles.task(assistant.FEATURE)["model"]
    chars = len(json.dumps(body, ensure_ascii=False))
    tokens = int(chars * TOKENS_A_CHAR) + 1
    rates = profiles.prices_for(model, tokens)
    usd = (tokens * rates["cache_write"] + int(body["max_tokens"]) * rates["output"]) / 1e6
    return {"chars": chars, "tokens": tokens, "max_tokens": int(body["max_tokens"]),
            "usd": usd, "model": model}


def _content(body: dict) -> str:
    return body["messages"][0]["content"]


class TestASimpleChange:
    def test_one_call_under_a_cent_with_the_stanza_not_the_intent_and_no_passages(self, press):
        got, bodies = press(CHANGE, _answer(plan=CHANGE_PLAN))
        print(f"\nsimple change: {[cost(b) for b in bodies]}")
        assert got["state"] == "answered" and got["plan"]["plan"] == "change", got
        (body,) = bodies
        sized = cost(body)
        assert sized["usd"] < CHANGE_USD, sized
        content = _content(body)
        assert '<data name="passages">\n[]\n</data>' in content, "no passage for a change"
        assert STANZA in content, "the interface's stanza in the first pass's data"
        for other in NOT_SENT:
            assert other not in json.dumps(body), f"{other!r}: r2's whole intent was sent"
        assert "read:1" in content and "mercury_reads" in content

    def test_its_fixed_prefix_carries_the_cache_mark(self, press):
        _got, (body,) = press(CHANGE, _answer(plan=CHANGE_PLAN))
        assert body["system"][-1].get("cache_control") == {"type": "ephemeral"}, body["system"]

    def test_its_answer_is_never_capped_below_the_models_maximum(self, press):
        """The operator, 2026-12-01: "Remove token caps" (the diet's 2,000 cut Opus off). The
        body this fixture captures is built before the send sizes it (the pin's figure stands
        in), so the press's own sizing is asked as the send asks it (`gateway.asked_tokens`):
        the model's maximum, a measured bound ignored."""
        from modules.ai import gateway, profiles
        _got, (body,) = press(CHANGE, _answer(plan=CHANGE_PLAN))
        bound = {"tokens": 1500, "basis": "measured", "fixed": False}
        for visible in (True, False):
            tokens, kind, _by = gateway.asked_tokens(body["model"], 5000, bound,
                                                     visible=visible, feature=assistant.FEATURE)
            assert (tokens, kind) == (profiles.max_output(body["model"]), "model")


    def test_worded_as_one_of_mercurys_own_actions_it_costs_nothing(self, press):
        """The same change, worded as one of the interface actions Mercury does without AI
        (docs/design/ai-cost-diet.md 3, the direct action's row: $0, no call): its form, no
        request built."""
        got, bodies = press(CHANGE, direct=True)
        assert got["state"] == "direct" and bodies == [], (got, bodies)
        assert got["cost_usd"] == 0.0 and got["calls"] == []


class TestADiagnosis:
    def test_two_calls_under_five_cents(self, press):
        wanted = {"op": "show", "args": {"device": "r2", "words": "interfaces GigabitEthernet2"},
                  "why": "its error counters", "hypothesis": "input errors on the link"}
        got, bodies = press(DIAGNOSIS,
                            _answer("Reading r2's GigabitEthernet2 first.", covered=False,
                                    reads=[wanted]),
                            _answer("GigabitEthernet2 shows no input errors.",
                                    cites=["read:2"]))
        sized = [cost(b) for b in bodies]
        total = sum(s["usd"] for s in sized)
        print(f"\ndiagnosis: {sized}, total ${total:.6f}")
        assert got["state"] == "answered", got
        assert len(bodies) == 2, "the stanza before the first call, one read between"
        assert total < DIAGNOSIS_USD, sized
        content = _content(bodies[1])
        assert '"id":"read:1"' in content and '"id":"read:2"' in content, \
            "the last pass carries the stanza read first and the read asked for"
        assert '<data name="passages">\n[]\n</data>' in _content(bodies[0]), \
            "no passage for a question about the device in view"
        assert "s4 Gi1/0 - VLAN 100 CORE" in _content(bodies[0]), "Gi2's stanza, read first"
        assert "Containerlab management interface" not in json.dumps(bodies[0])
