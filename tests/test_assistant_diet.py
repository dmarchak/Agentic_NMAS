"""The toolbar assistant's diet, each part on its own (the operator's cost diet, 2026-11-29,
C4388; docs/design/ai-cost-diet.md section 2, item 3; tests/test_ai_cost_targets.py holds the
whole request against its targets).

- **A read returns the part asked:** ``intent`` with an interface returns that interface's
  stanza and the hostname, never the whole document; an interface intent does not hold is
  refused naming those it holds. AI troubleshooting's family keeps its committed ``intent``.
- **Passages only for a how-to question:** none for a change, none for a question about a
  device whose reads may be asked, at most `assistant.MOST_PASSAGES` otherwise.
- **The fixed prefix cached:** an assistant press carries the cache mark (C2261 amended for the
  assistant alone); another task's press still does not.
- **Shorter answers:** an assistant call's max_tokens is its pin's 2,000, whichever model.
- **One round trip:** the interface a question names, of a device in view, is read before the
  first call (`assistant.pregather_of`), judged and logged by the read loop.
"""
import json

import pytest

from modules.ai import assistant
from modules.ai import fixit_reads as FR
from modules.ai import read_loop as RL
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)

NOW = "P2P to s2 Gi0/2 - RIPng"


def _scope():
    return {"network": "Lab", "devices": {"r2": {}, "s1": {}}}


class TestAReadReturnsThePartAsked:
    def test_intent_with_an_interface_is_its_stanza_and_the_hostname(self, host):  # noqa: F811
        got = FR.run("intent", {"device": "r2", "interface": "Gi3"}, ["local intent r2"],
                     _scope())
        assert set(got) == {"device", "hostname", "interface"}, got
        assert (got["hostname"], got["interface"]["name"], got["interface"]["description"]) == (
            "r2", "GigabitEthernet3", NOW)
        text = json.dumps(got)
        for other in ("Containerlab management interface", "s4 Gi1/0", "ntp_servers"):
            assert other not in text, other

    def test_an_interface_intent_does_not_hold_is_refused_naming_those_it_holds(
            self, host, monkeypatch):  # noqa: F811
        from modules.ai import egress_classes
        monkeypatch.setattr(egress_classes, "device_state_allowed",
                            lambda network: {"allowed": True, "why": ""})
        monkeypatch.setattr(egress_classes, "classification_marking", lambda network: "")
        verdicts = RL.check(assistant.FAMILY, [{
            "op": "intent", "args": {"device": "r2", "interface": "GigabitEthernet9"},
            "why": "its stanza", "hypothesis": "described"}], network="lab", scope=_scope())
        (row,) = RL.run_reads(assistant.FAMILY, verdicts, _scope())
        assert row["verdict"] == "failed", row
        assert ("GigabitEthernet9 is not an interface r2's committed intent holds (it holds "
                "Loopback0, GigabitEthernet1, GigabitEthernet2 and GigabitEthernet3)"
                in row["reason"]), row["reason"]

    def test_without_an_interface_it_is_the_whole_intent_as_before(
            self, host, monkeypatch):  # noqa: F811
        monkeypatch.setattr("modules.evidence_pack.intent_section", lambda ref, dev: {"ok": 1})
        got = FR.run("intent", {"device": "r2"}, ["local intent r2"], _scope())
        assert got["intent"]["hostname"] == "r2" and len(got["intent"]["interfaces"]) == 4

    def test_ai_troubleshooting_keeps_its_committed_intent_read(self):
        fixit = FR.FAMILY.operation("intent")
        assert list(fixit.args) == ["device"], "its committed schema (fixit_troubleshoot v18)"
        mine = assistant.FAMILY.operation("intent")
        assert list(mine.args) == ["device", "interface"] and not mine.args["interface"].required
        assert assistant.FAMILY_V5.operation("intent") is fixit, "schema v5 reads as it did"


class TestPassagesOnlyForAHowTo:
    PLACE = {"network": "Lab", "device": "r2", "devices": ["r2"]}

    @pytest.mark.parametrize("question,reads_off,want", [
        ("Change the description of r2 GigabitEthernet3 to X and deploy it", "", False),
        ("Change the description of r2 GigabitEthernet3 to X and deploy it", "off", False),
        ("Why is GigabitEthernet3 down?", "", False),
        ("Is r2 healthy?", "", False),
        ("Is this router healthy?", "", False),
        ("Why is GigabitEthernet3 down?", "reads are off", True),
        ("How do I reload a device?", "", True),
        ("What does the Drift row mean?", "", True),
        ("Where are the goldens kept?", "", True),
    ])
    def test_which_questions_are_sent_passages(self, question, reads_off, want):
        assert assistant.wants_passages(question, self.PLACE, reads_off) is want

    def test_at_most_six_are_sent(self):
        from modules.ai import manual_index
        question = "How do I deploy a device's intent, restore its golden and reload it?"
        assert len(manual_index.select(question, screen="Devices")) > assistant.MOST_PASSAGES, \
            "the premise: the retriever keeps more than six for this question"
        prep = assistant.prepare(question, screen="Devices", place={})
        assert len(prep["chosen"]) == assistant.MOST_PASSAGES == 6
        assert prep["chosen"] == manual_index.select(question, screen="Devices")[:6], \
            "the retriever's best first"


class TestTheCacheMarkAndTheAnswersSize:
    def test_an_assistant_press_is_marked_another_tasks_is_not(self):
        from modules.ai import gateway, triggers
        got = gateway.request_body("assistant", assistant.PROMPT, assistant.AssistantAnswerV6,
                                   {"question": "q"}, context={"screens": ["Devices"]},
                                   kind=triggers.PERSON)
        assert got["body"]["system"][-1]["cache_control"] == {"type": "ephemeral"}
        from modules.ai import connection
        other = gateway.request_body("connection_check", ("ping", 1), connection.Ping,
                                     {"word": "w"}, context={"c": "x"}, kind=triggers.PERSON)
        assert "cache_control" not in other["body"]["system"][-1], "C2261 holds for the rest"

    @pytest.mark.parametrize("model", ["claude-haiku-5-5", "claude-sonnet-5-5",
                                       "claude-opus-5-5"])
    def test_an_assistant_call_asks_the_models_maximum_whichever_model(self, model):
        """The operator, 2026-12-01: "Remove token caps, I need it to work as well as possible"
        (Opus's thinking had cut a 2,000 answer off with nothing written): every model's
        maximum, never a pin's size or a measured bound, thinking or not."""
        from modules.ai import gateway, profiles
        bound = {"tokens": 1500, "basis": "a measured bound", "fixed": False}
        tokens, kind, _by = gateway.asked_tokens(model, 12_000, bound, feature="assistant")
        assert (tokens, kind) == (profiles.max_output(model), "model")
        assert gateway.asked_tokens(model, 12_000, bound, feature="explain")[0] == 1500, \
            "another task's thinking call keeps its measured bound"


class TestOneRoundTrip:
    def test_the_interface_named_is_read_before_the_first_call(self, host):  # noqa: F811
        place = {"network": "Lab", "device": "r2", "devices": ["r2"]}
        (asked,) = assistant.pregather_of("shut Gi3 please", place, "")
        assert asked == {"op": "intent", "args": {"device": "r2", "interface":
                                                  "GigabitEthernet3"},
                         "why": assistant.STANZA_WHY, "hypothesis": assistant.STANZA_HYPOTHESIS}
        assert assistant.pregather_of("shut Gi3 please", place, "reads are off") == []
        assert assistant.pregather_of("Is r2 healthy?", place, "") == [], "no interface named"
        assert assistant.pregather_of("shut Gi9", place, "") == [], "one intent does not hold"
