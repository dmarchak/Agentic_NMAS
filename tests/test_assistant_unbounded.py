"""The toolbar assistant at full capability (C4413, C4414, C4415; the operator, 2026-12-01: "I want
this assistant to run at full capability, the only limit should be no changes without human
approval. Don't limit number of reads, tokens, costs, etc"). No provider, device or network is
reached: the loop runs over a fake ask and a fake family.

- **No read bound** (C4413): the assistant's family asks any number of reads in one pass, and its
  investigation runs round after round with no read count and no time bound, until the model
  answers or a round adds no new evidence; every other family and feature keeps its bounds.
- **Any device of the network** (C4414): `grow_scope` adds a device of the network's inventory a
  round's read names, and nothing else.
- **Not cut short** (C4415): no answer is refused for its length, and a pasted configuration fits
  the question.
"""
import json

import pytest

from modules.ai import assistant
from modules.ai import read_loop as RL


def _op(name="look"):
    return RL.Operation(name, args={"device": RL.Arg(RL.Text(r"[a-z0-9]{1,10}", "a device"))},
                        sends=(f"local {name} {{device}}",), transport="local", words="w")


def _family(limit, name="assistant", grow=None):
    return RL.ReadFamily(name=name, transport="local", egress_class="device_state",
                         operations=(_op(),), run=lambda op, args, req, scope: f"{args}",
                         limit=limit, grow=grow)


def _ask(n):
    return [{"op": "look", "args": {"device": f"d{i}"}, "why": "w", "hypothesis": "h"}
            for i in range(n)]


class TestNoReadBound:
    def test_the_assistant_s_family_asks_any_number_of_reads_in_one_pass(self, monkeypatch):
        monkeypatch.setattr(RL, "_marking", lambda network: "")
        monkeypatch.setattr(RL, "class_state", lambda family, cls, network: "")
        got = RL.check(_family(None), _ask(20), network="n", scope={})
        assert [v["verdict"] for v in got] == ["allowed"] * 20, got[-1]

    def test_a_bounded_family_still_refuses_past_its_limit(self, monkeypatch):
        monkeypatch.setattr(RL, "_marking", lambda network: "")
        monkeypatch.setattr(RL, "class_state", lambda family, cls, network: "")
        got = RL.check(_family(3, name="other"), _ask(5), network="n", scope={})
        assert [v["verdict"] for v in got] == ["allowed"] * 3 + ["refused"] * 2

    def test_only_the_unbounded_may_declare_no_bound(self):
        with pytest.raises(RL.Undeclarable, match="declares no limit"):
            _family(None, name="other")
        assert assistant.FAMILY.limit is None and "assistant" in RL.UNBOUNDED

    def test_the_assistant_s_loop_is_iterative_with_no_count_and_no_time(self):
        feature = assistant.loop_feature([])
        assert feature.iterative and feature.max_reads is None and feature.wall_s is None

    def test_another_feature_still_declares_its_bounds(self):
        feature = assistant.loop_feature([])
        with pytest.raises(RL.Undeclarable, match="max_reads"):
            RL.LoopFeature(task="fixit_troubleshoot", first=feature.first, second=feature.second,
                           check=feature.check, cites=feature.cites, iterative=True,
                           again=feature.again, max_reads=None, wall_s=None)

    def test_the_investigation_goes_round_after_round_past_the_old_ceilings(self, monkeypatch):
        """Fifteen rounds of two reads (30 reads, past the old 12 in all and 3 a pass), then
        the answer: every read runs and the loop stops only on the answer."""
        monkeypatch.setattr(RL, "_marking", lambda network: "")
        monkeypatch.setattr(RL, "class_state", lambda family, cls, network: "")
        monkeypatch.setattr(RL, "_log_sending", lambda out, *a, **k: "")
        monkeypatch.setattr(RL, "_log_answered", lambda out, got: None)
        feature = assistant.loop_feature([])
        schema = feature.first[1]
        rounds, calls = 15, []

        def ask(task, prompt, schema_, parts, **kw):
            n = len(calls)
            calls.append(parts.get(RL.PASS_PART))
            reads = ([{"op": "intent", "args": {"device": f"d{n}a"}, "why": "w",
                       "hypothesis": "h"},
                      {"op": "intent", "args": {"device": f"d{n}b"}, "why": "w",
                       "hypothesis": "h"}] if n < rounds else [])
            out = schema.model_validate_json(json.dumps(
                {"answer": "a", "cites": [], "covered": True, "screens": [], "reads": reads,
                 "confidence": None}))
            return {"ok": True, "output": out, "call_id": f"c{n}", "cost_usd": 0.0}

        family = RL.ReadFamily(
            name="assistant", transport="local", egress_class="device_state",
            operations=assistant.FAMILY.operations, limit=None,
            grow=lambda names, scope: scope["devices"].update({n: {} for n in names}),
            run=lambda op, args, req, scope: f"{args['device']} read")
        got = RL.run(family, feature, ask=ask, network="n", data={"question": "q"},
                     actor="p", trigger={}, scope={"devices": {}}, reads_off="")
        assert got["state"] == "answered", got.get("words")
        assert len(got["reads"]) == 2 * rounds
        assert all(r["verdict"] == "run" for r in got["reads"]), got["reads"][-1]
        assert len(calls) == rounds + 1 and not got.get("stopped")
        assert all("bounds are reached" not in (c or "") for c in calls)


class TestAnyDeviceOfTheNetwork:
    def test_a_device_of_the_inventory_joins_the_scope_and_no_other(self, monkeypatch):
        built = []

        def scope_for(network, hosts, **kw):
            built.append(list(hosts))
            return {"devices": {h: {"interfaces": []} for h in hosts},
                    "addresses": ["192.0.2.1", "2001:db8::1"], "prefixes": ["2001:db8::/64"]}
        monkeypatch.setattr(assistant.RR, "scope_for", scope_for)
        scope = {"network": "Lab", "devices": {"r2": {}}, "inventory": ["r2", "r6"],
                 "addresses": ["192.0.2.9"], "prefixes": ["192.0.2.0/24"]}
        assistant.grow_scope(["r2", "r6", "r9"], scope)
        assert built == [["r6"]], "only the inventory's device not held yet"
        assert set(scope["devices"]) == {"r2", "r6"}, "r9 is no device of the network"
        assert set(scope["addresses"]) == {"192.0.2.9", "192.0.2.1", "2001:db8::1"}
        assert set(scope["prefixes"]) == {"192.0.2.0/24", "2001:db8::/64"}

    def test_the_check_refuses_a_device_outside_the_inventory_by_name(self):
        from modules.ai import router_reads as RR
        why = RR._device_named("r9", {"network": "Lab", "devices": {}, "inventory": ["r2"]})
        assert why.startswith("r9 is not a device of Lab's inventory"), why


class TestNotCutShort:
    def test_a_long_answer_is_never_refused_for_its_length(self):
        words = assistant.AssistantAnswerV6(answer="x " * 10_000, cites=[], covered=True,
                                            screens=[])
        assert assistant.check(words, []) == ""

    def test_a_pasted_configuration_fits_the_question(self):
        assert assistant.MAX_QUESTION == 200_000
        assert assistant.refusal("interface Gi1\n" * 10_000) == {}
        assert assistant.refusal("x" * 200_001)["error"] == "too_long"

    def test_the_question_box_takes_what_the_question_may_be(self):
        import os
        path = os.path.join(os.path.dirname(__file__), "..", "templates", "v2",
                            "_assistant_panel.html")
        with open(path, encoding="utf-8") as fh:
            assert f'maxlength="{assistant.MAX_QUESTION}"' in fh.read()
