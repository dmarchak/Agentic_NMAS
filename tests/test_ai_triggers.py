"""Every AI call names its trigger (C1843; PHASE8_PLAN 18.3 rules 1, 5 and 9; CLAUDE.md, "AI cost
safety"; `modules/ai/triggers.py`), on test_ai_gateway's world (hosted AI allowed, a key, a fake
`send`).

- **None named is refused before anything is read**: no trigger, a kind not one of the three,
  or one out of shape is refused (`trigger`), recorded, and neither the allowance, the key nor
  the record of spend is read, and nothing is sent.
- **A person** is a person: an evaluation's or a job's actor, or `unverified`, is refused; a
  person trigger outside a request is refused (a script or a job never spends under a
  person's name); inside one the trigger's person must be the request's verified actor; the
  row records the trigger and how the person was established.
- **An evaluation** names its run, its actor `evaluation:<run>` (rule 9: counted under it), and
  the case it asks (C1784), kept on the call's row; every evaluation script's call in a loop
  over cases names its own.
- **A background call** names a known feature, its own task, a job, a network by folder name,
  and the finding deterministic code made, of a kind its feature declares (rule 5); its actor
  is `job:<job>`.
- **By parsing:** every call of `gateway.ask` in the product passes `trigger=` (or a `**` dict
  holding it), and every feature entry the routes and evaluation scripts call takes it.
"""
import ast
import os

import pytest

from modules.ai import background, calls, connection, gateway, triggers
from tests.ai_person import pressed_by
from tests.test_ai_gateway import OK_BODY, own_record, world  # noqa: F401 (fixtures)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACTOR = "operator@example.com"
PING = ("connection_check", ("ping", 1), connection.Ping, {"word": "w"})


def _ask(world, actor=ACTOR, **kw):
    world.answer = OK_BODY
    return gateway.ask(*PING, actor=actor, send=world.send, **kw)


def _row():
    (row,) = calls.read()["rows"]
    return row


@pytest.fixture
def fake_feature(monkeypatch):
    """A background feature as S10 will add one: the connection check's task, on detections."""
    monkeypatch.setitem(background.FEATURES, "fake_loop", {
        "task": "connection_check", "words": "The fake loop", "findings": ("detection",),
        "trigger_words": "a detection rule fires", "calls_per_finding": 1,
        "frequency": lambda network: {"per_day": 4.0, "basis": "planted"}})


# ── none named ────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("trigger", [None, {}, "person", {"kind": "robot", "by": ACTOR},
                                     ["person", ACTOR]],
                         ids=["none", "empty", "a-word", "unknown-kind", "a-list"])
def test_no_trigger_is_refused_before_anything_is_read(world, monkeypatch, trigger):
    read = []
    monkeypatch.setattr(gateway, "hosted_allowed", lambda: read.append("allowance") or {})
    monkeypatch.setattr(gateway, "_api_key", lambda: read.append("key") or "k")
    monkeypatch.setattr(calls, "spent_usd", lambda day: read.append("spend") or {})
    got = _ask(world, trigger=trigger)
    assert got["ok"] is False and got.get("error") == "trigger", got
    assert got.get("detail", "") == f"the call {triggers.NONE_WORDS}"
    assert read == [] and world.sent == [], "nothing read, nothing sent"
    row = _row()
    assert row["verdict"] == "trigger" and row["trigger"] is None and row["actor"] == ACTOR


def test_a_call_naming_its_person_is_recorded_with_it(world):
    with pressed_by(ACTOR):
        got = _ask(world, trigger=triggers.person(ACTOR))
    assert got["ok"] is True and len(world.sent) == 1
    assert _row()["trigger"] == {"kind": "person", "by": ACTOR, "verified": "access"}


def test_a_person_trigger_outside_a_request_is_refused(world):
    """A script or a job never spends under a person's name (the parent's decision,
    2026-10-27): scripts name an evaluation run, jobs a background feature."""
    got = _ask(world, trigger=triggers.person(ACTOR))
    assert got.get("error") == "trigger" and world.sent == []
    assert got.get("detail", "") == (
        f"a person trigger ({ACTOR!r}) outside a request: only a request that verified its "
        "person spends under a person's name; a script names an evaluation run, a job a "
        "background feature")
    assert _row()["verdict"] == "trigger" and _row()["trigger"] is None


# ── a person ──────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("by", ["evaluation:run-1", "job:j1", "unverified", "", "  ", None, 7])
def test_a_person_trigger_that_names_no_person_is_refused(world, by):
    got = _ask(world, actor=by if isinstance(by, str) else ACTOR,
               trigger={"kind": "person", "by": by})
    assert got.get("error") == "trigger" and world.sent == []
    assert f"a person trigger names a verified person; {by!r} is not one" in got.get("detail", "")


def test_an_actor_that_is_not_the_triggers_is_refused(world):
    with pressed_by(ACTOR):
        got = _ask(world, actor="alex@example.com", trigger=triggers.person(ACTOR))
    assert got.get("error") == "trigger" and world.sent == []
    assert got.get("detail", "") == ("the call's actor 'alex@example.com' is not its person "
                                     f"trigger's ({ACTOR!r})")


def test_inside_a_request_the_person_is_the_requests_verified_actor(world):
    with pressed_by("alex@example.com"):
        got = _ask(world, trigger=triggers.person(ACTOR))
    assert got.get("error") == "trigger" and world.sent == []
    assert got.get("detail", "") == (f"the person trigger names {ACTOR!r}, and this request's "
                                     "verified actor is 'alex@example.com'")
    with pressed_by(ACTOR):
        got = _ask(world, trigger=triggers.person(ACTOR))
    assert got["ok"] is True and len(world.sent) == 1
    assert calls.read()["rows"][0]["trigger"] == {"kind": "person", "by": ACTOR,
                                                  "verified": "access"}


# ── an evaluation ─────────────────────────────────────────────────────────────────────────────

def test_an_evaluation_names_its_run_and_is_recorded_under_it(world):
    got = _ask(world, actor="evaluation:nl-cases-20261027T0900Z",
               trigger=triggers.evaluation("evaluation:nl-cases-20261027T0900Z"))
    assert got["ok"] is True
    assert _row()["trigger"] == {"kind": "evaluation", "run": "nl-cases-20261027T0900Z"}


@pytest.mark.parametrize("actor", [ACTOR, "evaluation:", "evaluation:has space"])
def test_an_evaluation_without_a_run_is_refused(world, actor):
    got = _ask(world, actor=actor, trigger=triggers.evaluation(actor))
    assert got.get("error") == "trigger" and world.sent == []
    assert "an evaluation trigger names its run" in got.get("detail", "")


@pytest.mark.parametrize("case,kept", [(7, "7"), ("dhcp-disjoint-ipv6", "dhcp-disjoint-ipv6"),
                                       (0, "0")], ids=["number", "key", "zero"])
def test_an_evaluation_s_call_names_its_case_on_the_record(world, case, kept):
    """C1784: a call is traced to the case it asked from its own row, never from an output
    file only some runs keep."""
    got = _ask(world, actor="evaluation:r1", trigger=triggers.evaluation("evaluation:r1", case))
    assert got["ok"] is True
    assert _row()["trigger"] == {"kind": "evaluation", "run": "r1", "case": kept}
    assert triggers.evaluation_case_of(_row()) == kept


@pytest.mark.parametrize("case", ["has space", "a/path", "x" * 81, ["1"], 7],
                         ids=["a sentence", "a path", "too long", "a list", "a number"])
def test_a_case_that_is_not_an_id_is_refused_before_anything_is_sent(world, case):
    trig = dict(triggers.evaluation("evaluation:r1"), case=case)
    got = _ask(world, actor="evaluation:r1", trigger=trig)
    assert got.get("error") == "trigger" and world.sent == []
    assert "names its case by an id" in got.get("detail", "") and repr(case) in got["detail"]


def test_one_run_s_trigger_serves_each_case_and_is_left_as_it_was():
    run = triggers.evaluation("evaluation:r1")
    assert [triggers.for_case(run, c)["case"] for c in (1, 2)] == ["1", "2"]
    assert run == {"kind": "evaluation", "run": "r1"}
    assert triggers.for_case(run, None) == triggers.for_case(run, "") == run


def test_only_an_evaluation_s_row_has_a_case():
    assert triggers.evaluation_case_of({"trigger": {"kind": "person", "case": "3"}}) == ""
    assert triggers.evaluation_case_of({"actor": "evaluation:r6"}) == ""      # before triggers
    assert triggers.evaluation_case_of({"trigger": "not a dict"}) == ""


# ── a background job, on a finding ────────────────────────────────────────────────────────────

def _bg(**over):
    t = triggers.background("fake_loop", "j1", "Lab", "detection", "scan-192.0.2.7")
    t.update(over)
    return t


def test_a_background_trigger_names_a_feature_mercury_knows(world):
    got = _ask(world, actor="job:j1", trigger=_bg())
    assert got.get("error") == "trigger" and world.sent == []
    # The SDN loop's classify (PHASE8_PLAN 17.1 S7) and the can't-fix analysis (board H, H8)
    # are the features Mercury declares, and R1's automatic troubleshooting (2026-11-14).
    assert got.get("detail", "") == ("'fake_loop' is not a background feature Mercury knows; "
                                     "known: fixit_auto, heal_analysis, sdn_classify")


@pytest.mark.parametrize("over,said", [
    ({"finding": None}, "calls the model only on a finding deterministic code made"),
    ({"finding": {"kind": "detection", "id": ""}}, "calls the model only on a finding"),
    ({"finding": {"kind": "a hunch", "id": "x"}}, "(detection, with its id)"),
    ({"job": ""}, "a background trigger names its job's id; '' is not one"),
    ({"network": "Lab"}, "names its network by its folder name; 'Lab' is not one"),
    ({"network": ""}, "names its network by its folder name; '' is not one"),
], ids=["no-finding", "finding-without-id", "finding-of-another-kind", "no-job",
        "network-by-display-name", "no-network"])
def test_a_background_trigger_out_of_shape_is_refused(world, fake_feature, over, said):
    got = _ask(world, actor="job:j1", trigger=_bg(**over))
    assert got.get("error") == "trigger" and world.sent == [] and said in got.get("detail", ""), got


def test_a_background_feature_calls_only_its_own_task(world, fake_feature, monkeypatch):
    monkeypatch.setitem(background.FEATURES["fake_loop"], "task", "explain")
    got = _ask(world, actor="job:j1", trigger=_bg())
    assert got.get("detail", "") == "the background feature fake_loop calls the task explain, not " \
                            "connection_check"


def test_a_background_calls_actor_is_its_job(world, fake_feature):
    got = _ask(world, actor=ACTOR, trigger=_bg())
    assert got.get("error") == "trigger"
    assert got.get("detail", "") == f"the call's actor {ACTOR!r} is not its background trigger's ('job:j1')"


def test_a_background_trigger_is_recorded_whole(world, fake_feature, monkeypatch):
    monkeypatch.setattr(background, "admit", lambda t: "off, planted")
    got = _ask(world, actor="job:j1", trigger=_bg())
    assert got.get("error") == "feature_off"
    assert _row()["trigger"] == {"kind": "background", "feature": "fake_loop", "job": "j1",
                                 "network": "lab", "finding": {"kind": "detection",
                                                               "id": "scan-192.0.2.7"}}


# ── by parsing: every caller passes it ────────────────────────────────────────────────────────

def _product_files():
    from tests.source_index import tracked
    paths = tracked("app.py") + tracked("routes", suffix=".py", recursive=False)
    paths += tracked("modules", suffix=".py")
    paths += [os.path.join(ROOT, "scripts", n) for n in ("nmas-nl-cases", "nmas-intent-cases",
                                                         "nmas-pack-replay")]
    return paths


def _passes_trigger(call, func) -> bool:
    if any(k.arg == "trigger" for k in call.keywords):
        return True
    # `**kw`, where kw is a dict literal in the same function holding "trigger".
    for k in call.keywords:
        if k.arg is None and isinstance(k.value, ast.Name):
            for node in ast.walk(func):
                if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
                        and any(isinstance(t, ast.Name) and t.id == k.value.id
                                for t in node.targets)
                        and any(isinstance(key, ast.Constant) and key.value == "trigger"
                                for key in node.value.keys)):
                    return True
    return False


#: What the routes and scripts call, each a way into the gateway that must carry the trigger:
#: each module with ITS entries (C2491: a name on any module matched before, so `explain.check`,
#: the answer's citation check that calls no gateway, read as one).
ENTRY_POINTS = {"gateway": {"ask"}, "connection": {"check"},
                "explain": {"explain", "explain_pack"}, "explain_answers": {"press"},
                "intent_words": {"change"}, "nl_query": {"metrics", "logs"}}


def missing_triggers(texts: dict) -> list:
    """``["<file>:<line> <call>"]``: each call of a gateway entry (`ENTRY_POINTS`, a module and
    one of its own entries) that passes no trigger."""
    out = []
    for rel, text in texts.items():
        tree = ast.parse(text)
        # Each function with what it holds, so a `**kw` built in an enclosing function (a
        # nested follow-up's) is found where it was built.
        scopes = [(n, set(ast.walk(n))) for n in ast.walk(tree)
                  if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for node in ast.walk(tree):
            f = getattr(node, "func", None)
            if not (isinstance(node, ast.Call) and isinstance(f, ast.Attribute)
                    and isinstance(f.value, ast.Name)
                    and f.attr in ENTRY_POINTS.get(f.value.id, ())):
                continue
            around = [func for func, held in scopes if node in held] or [tree]
            if not any(_passes_trigger(node, func) for func in around):
                out.append(f"{rel}:{node.lineno} {f.value.id}.{f.attr}")
    return sorted(out)


def test_every_caller_of_the_gateway_and_its_features_passes_a_trigger():
    texts = {}
    for p in _product_files():
        with open(p, encoding="utf-8") as fh:
            texts[os.path.relpath(p, ROOT)] = fh.read()
    assert len(texts) > 100, "the scan's floor: the product's files"
    calls_seen = sum(1 for t in texts.values() for _ in
                     __import__("re").finditer(r"\bgateway\.ask\(", t))
    assert calls_seen >= 8, "the scan's floor: the gateway's callers"
    assert missing_triggers(texts) == []


def test_the_scan_finds_a_planted_call_without_one():
    planted = {"planted.py": ("from modules.ai import gateway, nl_query\n"
                              "def a():\n    return gateway.ask('t', p, s, {}, actor='x')\n"
                              "def b():\n    kw = {'actor': 'x'}\n"
                              "    return nl_query.metrics('L', 'q', **kw)\n"
                              "def c():\n    kw = {'actor': 'x', 'trigger': t}\n"
                              "    return nl_query.logs('L', 'q', **kw)\n"
                              # C2491: another module's entry name is no entry here.
                              "def d():\n    return explain.check(answer, pack)\n"
                              "def e():\n    return explain.explain(pack, actor='x')\n")}
    assert missing_triggers(planted) == ["planted.py:13 explain.explain",
                                         "planted.py:3 gateway.ask",
                                         "planted.py:6 nl_query.metrics"]


# ── the tier hand check's survivors (C1843) ──────────────────────────────────────────────────

def test_a_trigger_taken_says_no_why_and_names_itself(world, fake_feature):
    # `check`'s answer is its docstring's shape, {"ok", "why", "trigger"}, with an empty why when
    # the trigger is taken, for each kind.
    run = "evaluation:nl-cases-20261027T0900Z"
    assert triggers.check(triggers.evaluation(run), run, "connection_check") == {
        "ok": True, "why": "", "trigger": {"kind": "evaluation", "run": "nl-cases-20261027T0900Z"}}
    t = _bg()
    assert triggers.check(t, "job:j1", "connection_check") == {"ok": True, "why": "", "trigger": t}
    with pressed_by(ACTOR):
        assert triggers.check(triggers.person(ACTOR), ACTOR, "connection_check") == {
            "ok": True, "why": "", "trigger": {"kind": "person", "by": ACTOR,
                                               "verified": "access"}}


def test_a_person_trigger_naming_an_evaluation_says_each_kind_names_its_own(world):
    got = _ask(world, actor="job:j1", trigger={"kind": "person", "by": "job:j1"})
    assert got.get("detail", "") == ("a person trigger names a verified person; 'job:j1' is not "
                                     "one (an evaluation or a job names its own kind)")


@pytest.mark.parametrize("over,said", [
    ({"feature": ["fake_loop"]}, "['fake_loop'] is not a background feature Mercury knows"),
    ({"network": 7}, "names its network by its folder name; 7 is not one"),
], ids=["feature-not-a-name", "network-not-a-name"])
def test_a_background_trigger_whose_names_are_not_text_is_refused_not_raised(world, fake_feature,
                                                                             over, said):
    got = _ask(world, actor="job:j1", trigger=_bg(**over))
    assert got.get("error") == "trigger" and world.sent == [] and said in got.get("detail", ""), got


def test_the_refusals_list_every_feature_and_finding_kind(world, fake_feature, monkeypatch):
    monkeypatch.setitem(background.FEATURES, "fake_digest", dict(background.FEATURES["fake_loop"]))
    got = _ask(world, actor="job:j1", trigger=_bg(feature="a_dream"))
    assert got.get("detail", "").endswith("known: fake_digest, fake_loop, fixit_auto, "
                                          "heal_analysis, sdn_classify")
    monkeypatch.setitem(background.FEATURES["fake_loop"], "findings", ("detection", "digest"))
    got = _ask(world, actor="job:j1", trigger=_bg(finding={"kind": "a hunch", "id": "x"}))
    assert "(detection or digest, with its id)" in got.get("detail", "")


@pytest.mark.parametrize("row, run", [
    ({"actor": "evaluation:run-7", "trigger": {"kind": "evaluation", "run": "run-7"}}, "run-7"),
    ({"actor": "evaluation:run-6"}, "run-6"),                    # recorded before triggers
    ({"actor": "evaluation:", "trigger": {"kind": "evaluation"}}, "?"),
    ({"actor": "alex@example.invalid", "trigger": {"kind": "person",
                                                   "by": "alex@example.invalid"}}, ""),
    ({"actor": "job:j1", "trigger": {"kind": "background", "job": "j1"}}, ""),
    ({"actor": "", "trigger": "not a dict"}, ""),
], ids=["trigger", "actor before triggers", "no run named", "person", "job", "malformed"])
def test_a_recorded_call_s_evaluation_run_is_read_one_way(row, run):
    """The one test of whether a recorded call is an evaluation run's (C1784, C2295): its
    trigger's run, else its actor's `evaluation:<run>`; "" for a person's or a job's."""
    assert triggers.evaluation_run_of(row) == run


#: The evaluation triggers made without a case, by file and function: each why none is named.
NO_CASE = {
    ("modules/sdn/b4_eval.py", "main"): "the run's; `run` names each case from it",
    ("scripts/nmas-assistant-cases", "score_cases"): "a batch: custom_id names the case",
    ("scripts/nmas-assistant-cases", "press_cases"): "the run's; the loop names each case",
    ("scripts/nmas-fixit-cases", "record"): "the run's; the loop names each case",
    ("scripts/nmas-sdn-cases", "record_batch"): "a batch: custom_id names the case",
    ("scripts/nmas-sdn-cases", "record_policies"): "a batch: custom_id names the case",
    ("scripts/nmas-sdn-classify-normal", "classify_normal"): "one collection, no cases",
    ("scripts/nmas-sdn-classify-normal", "score_cases"): "a batch: custom_id names the case",
}


def without_a_case(sources: dict) -> dict:
    """{(file, function): how many} of `triggers.evaluation(...)` calls naming no case."""
    out = {}
    for path, text in sources.items():
        for fn in ast.parse(text).body:
            if not isinstance(fn, ast.FunctionDef):
                continue
            for n in ast.walk(fn):
                if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                        and n.func.attr == "evaluation" and isinstance(n.func.value, ast.Name)
                        and n.func.value.id == "triggers"
                        and len(n.args) + len(n.keywords) < 2):
                    out[(path, fn.name)] = out.get((path, fn.name), 0) + 1
    return out


def _evaluation_sources() -> dict:
    out = {"modules/sdn/b4_eval.py": None}
    for name in os.listdir(os.path.join(ROOT, "scripts")):
        out["scripts/" + name] = None
    for path in list(out):
        full = os.path.join(ROOT, path)
        text = ""
        if os.path.isfile(full):
            with open(full, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        if "triggers.evaluation(" in text:
            out[path] = text
        else:
            out.pop(path)
    return out


def test_every_evaluation_script_names_the_case_it_asks():
    sources = _evaluation_sources()
    assert len(sources) >= 9, sorted(sources)
    assert set(without_a_case(sources)) == set(NO_CASE)


def test_the_case_scan_finds_a_planted_call_without_one():
    planted = {"p.py": ("def a(cases):\n    for c in cases:\n"
                        "        ask(trigger=triggers.evaluation(actor))\n"
                        "def b(cases):\n    for c in cases:\n"
                        "        ask(trigger=triggers.evaluation(actor, c['n']))\n")}
    assert without_a_case(planted) == {("p.py", "a"): 1}
