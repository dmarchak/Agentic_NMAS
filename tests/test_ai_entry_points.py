"""An AI call starts only from an explicit POST tied to a person's click (C1855; CLAUDE.md, AI
cost safety rule 1; the operator's Walk 2, 2026-10-27).

- **By parsing** (tests/test_ai_controls.py's scan of app.py, routes/ and modules/, following
  references through each module's functions): every way into the code that reaches
  `gateway.ask` (a function nothing else references, or a module's own top-level code) is a
  route served by POST alone and declared in modules/route_gates.py. A planted GET route, a
  route with no methods named (GET), a POST route no gate declares, a reader registered at a
  module's top level and a socket handler reaching it are each found.
- **Through the real routes:** loading and refreshing every page that draws an AI control,
  and the fragments they redraw (Monitoring › Alerts, its list, History and its list, a pack's
  card with a kept answer, History › Query's two Ask in words pages, a device's Intent tab,
  Settings › Installation › Connections), with hosted AI allowed and a key set, calls the
  gateway zero times and sends nothing. Every registered control names its pages here.
"""
import ast
import os
from html import unescape

import pytest

from modules import route_gates
from modules.ai import anthropic_adapter as A
from modules.ai import controls, gateway
from tests import test_ai_controls as T
from tests.test_ai_explain import _answer, world  # noqa: F401 (the fixture)
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)
from tests.test_device_v2 import lab  # noqa: F401 (the fixture)
from tests.test_evidence_pack import pack_lab  # noqa: F401 (the fixture)

TOP = "<top level>"
#: The background features' jobs (PHASE8_PLAN 18.3; CLAUDE.md, "AI cost safety": a call is a
#: person's press or a background job's on a finding, and the gateway refuses a background
#: call whose feature is off for its network). Each function here starts its feature's call
#: under that feature's background trigger, so a way into the code that reaches the gateway
#: only through one is no person's click: the scan stops there. Exact (each must still reach
#: the gateway, its feature declared, and the scan find its caller without it), so it never
#: excuses more than it names. ``{(module, function): background feature}``.
BACKGROUND_JOBS = {("modules.heal_notice", "notice"): "heal_analysis",
                   # R1 (the operator, 2026-11-14): the automatic investigation of a failure
                   # of Mercury's fix, under fixit_auto's background trigger, off by default
                   # per network (`background.FEATURES`).
                   ("modules.heal_notice", "fixit_investigation"): "fixit_auto"}
#: What each job calls to make its feature's call (the attribute its body names).
JOB_CALLS = {"heal_analysis": "analyse", "fixit_auto": "troubleshoot"}
#: The ways in that only an evaluation takes (C2166: found once the scan started at
#: `gateway.ask_batch` too): an evaluation round's calls as one batch, which the gateway
#: refuses for any trigger but an evaluation's, so no route, job or person reaches them.
EVALUATION_ONLY = {
    ("modules.ai.explain", "explain_packs_batch"): "Explain's evaluation round as one batch",
    ("modules.sdn.closed_loop", "classify_packs_batch"):
        "the SDN cases' recorded round as one batch (scripts/nmas-sdn-cases)"}


def _methods(func):
    """The methods a route-decorated function names (GET when none is named)."""
    for d in func.decorator_list:
        if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                and d.func.attr == "route"):
            for k in d.keywords:
                if k.arg == "methods" and isinstance(k.value, (ast.List, ast.Tuple)):
                    return sorted(e.value for e in k.value.elts if isinstance(e, ast.Constant))
            return ["GET"]
    return None


def entry_points(sources: dict, background=None) -> dict:
    """``{(module, function or TOP): {"endpoint", "methods"}}``: every way into the code that
    reaches the gateway: a function that reaches it and that nothing scanned references, and
    a module whose top-level code (a registration) references one that does. A background
    feature's job (*background*, `BACKGROUND_JOBS` by default) is where the scan stops: what
    reaches the gateway only through one is not a way in."""
    stop = set(BACKGROUND_JOBS if background is None else background)
    facts = {T._dotted(rel): T.module_facts(rel, text) for rel, text in sources.items()}
    modules = set(facts) | {m.rsplit(".", 1)[0] for m in facts if "." in m}
    funcs, routes = {}, {}
    for mod, fx in facts.items():
        local = {f.name for f, _raw in fx["funcs"]}
        imports = T._imports(fx["imports"], modules)
        for f, raw in fx["funcs"]:
            funcs[(mod, f.name)] = T._resolve(raw, mod, imports, local, modules)
            if fx["routed"]:
                ep = T._endpoint(f, fx["bp"])
                if ep:
                    routes[(mod, f.name)] = {"endpoint": ep, "methods": _methods(f)}
        funcs[(mod, TOP)] = T._resolve(fx["rest"], mod, imports, local, modules)
    reached = T.seeds()
    grew = True
    while grew:
        grew = False
        for key, refs in funcs.items():
            if key not in reached and key not in stop and refs & reached:
                reached.add(key)
                grew = True
    referenced = set().union(*funcs.values())
    return {k: routes.get(k, {"endpoint": None, "methods": None}) for k in reached
            if k not in T.seeds() and (k[1] == TOP or k not in referenced)}


def violations(sources: dict, gates=None) -> list:
    """Each way in that is not a POST-only route its gate declares, in words."""
    gates = route_gates.GATES if gates is None else gates
    out = []
    for (mod, name), r in sorted(entry_points(sources).items()):
        if (mod, name) in EVALUATION_ONLY and r["endpoint"] is None:
            continue
        if r["endpoint"] is None:
            out.append(f"{mod}.{name} reaches the AI gateway and is no route: a background "
                       "path (a reader, a job, a socket handler, a registration)")
        elif r["methods"] != ["POST"]:
            out.append(f"{r['endpoint']} reaches the AI gateway and is served by "
                       f"{', '.join(r['methods'])}, not POST alone")
        elif r["endpoint"] not in gates:
            out.append(f"{r['endpoint']} reaches the AI gateway and no gate declares it")
    return out


def test_every_way_to_the_gateway_is_a_gated_post():
    found = entry_points(T._sources())
    assert len(found) >= 6, f"the scan's floor: the six known routes ({sorted(found)})"
    assert violations(T._sources()) == []
    import app as APP
    served = {r.endpoint: r.methods - {"HEAD", "OPTIONS"} for r in APP.app.url_map.iter_rules()}
    for key, r in found.items():
        if key in EVALUATION_ONLY:          # no route: `test_c2166_…` holds each exactly
            continue
        assert served[r["endpoint"]] == {"POST"}, r
        assert route_gates.gate_for(r["endpoint"]) is not None, r


def test_each_background_job_is_exact_and_names_its_feature():
    """`BACKGROUND_JOBS` excuses only what it names: each job reaches the gateway (without the
    stop, the scan finds the path through it), its feature is a declared background feature,
    and the job names that feature's trigger; with the stop, nothing else is excused."""
    from modules.ai import background

    src = T._sources()
    without = entry_points(src, background={})
    assert ("app", TOP) in without, "the heal runner's start reaches the gateway through it"
    assert ("app", TOP) not in entry_points(src)
    for (mod, name), feature in BACKGROUND_JOBS.items():
        assert feature in background.FEATURES, feature
        rel = mod.replace(".", os.sep) + ".py"
        tree = ast.parse(src[rel])
        func = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == name)
        attrs = {n.attr for n in ast.walk(func) if isinstance(n, ast.Attribute)}
        assert JOB_CALLS[feature] in attrs, (name, feature)
    from modules.ai import fixit_troubleshoot, heal_analysis
    assert heal_analysis.trigger_for("Default", "hi-0", "j")["feature"] == "heal_analysis"
    assert fixit_troubleshoot.background_trigger(
        "Default", "j", "decision:hi-0")["feature"] == "fixit_auto"
    # The automatic job asks under its feature's trigger, by reference (never a person's).
    rel = os.path.join("modules", "heal_notice.py")
    func = next(f for f in ast.parse(src[rel]).body
                if isinstance(f, ast.FunctionDef) and f.name == "fixit_investigation")
    assert "background_trigger" in {n.attr for n in ast.walk(func)
                                    if isinstance(n, ast.Attribute)}


HEAD = "from flask import Blueprint\nbp = Blueprint('planted', __name__)\n"
PLANTED = {
    "a GET route": (HEAD + "from modules.ai import explain\n"
                    "@bp.route('/x', methods=['GET'])\n"
                    "def planted():\n    return explain.explain('p', actor='a')\n",
                    "served by GET"),
    "a route naming no methods": (HEAD + "from modules.ai import nl_query\n"
                                  "@bp.route('/x')\n"
                                  "def planted():\n    return nl_query.metrics('L', 'q', actor='a')\n",
                                  "served by GET"),
    "a POST no gate declares": (HEAD + "from modules.ai import explain\n"
                                "@bp.route('/x', methods=['POST'])\n"
                                "def planted():\n    return explain.explain('p', actor='a')\n",
                                "no gate declares it"),
    "a reader registered at the top level": (
        "from modules import reader_job\nfrom modules.ai import explain\n"
        "READER = reader_job.register(reader_job.Reader(name='x', read=explain.explain))\n",
        "a background path"),
    "a socket handler": ("from modules.ai import explain\n"
                         "@socketio.on('explain')\n"
                         "def handler(data):\n    return explain.explain(data, actor='a')\n",
                         "a background path"),
}


@pytest.mark.parametrize("how", sorted(PLANTED))
def test_a_planted_way_in_is_found(how):
    text, words = PLANTED[how]
    sources = dict(T._sources(), **{os.path.join("routes", "planted_ai.py"): text})
    found = violations(sources)
    assert len(found) == 1 and words in found[0], found


# --------------------------------------------------------------------- through the real routes

def _pages(world):
    """Each registered AI control: the pages and fragments that draw it, as a person loads
    them (and as a live redraw asks for them again)."""
    pid = world.pack["id"]
    return {
        "explain": ["/v2/monitoring/alerts", "/v2/monitoring/alerts/list",
                    "/v2/monitoring/alerts/history?range=all&show=all",
                    "/v2/monitoring/alerts/history/list?range=all&show=all",
                    f"/v2/monitoring/alerts/pack/{pid}"],
        # The metrics builder's region, which its page's starting slot asks (C3166).
        "ask_in_words": ["/v2/history/query/ask/metrics/region?list=Lab",
                         "/v2/history/query/ask/logs?list=Lab"],
        "ai_card_test": ["/v2/settings/installation?tab=ai"],
        # The toolbar assistant's panel, as the top bar's Assistant asks for it on a page the
        # first time it opens (card P7, stage 1; routes/assistant_v2.panel).
        "assistant": ["/v2/assistant/panel?nav=attention", "/v2/assistant/panel?nav=devices"],
    }


#: Drawn only for a device with committed intent: `test_the_intent_tab_calls_no_model`'s.
INTENT_PAGES = {"intent_in_words": ["/v2/device/s1?tab=intent&list=Lab"]}
#: Drawn only in a deploy preview with a program: `test_the_deploy_preview_calls_no_model`'s.
DEPLOY_PAGES = {"change_record": ["/v2/device/r2/deploy?back=overview&list=Lab"]}
#: Drawn only on a response awaiting a person: `test_sdn_responses_call_no_model`'s.
SDN_PAGES = {"sdn_classify": ["/v2/sdn/responses?list=Default",
                              "/v2/sdn/view?tab=responses&list=Default"]}
#: A background feature with no control drawn (board H, H8): what it kept is drawn by a
#: can't-fix row's block when the item opens: `test_a_cant_fix_s_analysis_calls_no_model`'s.
HEAL_PAGES = {"heal_analysis": ["/v2/attention/heal-analysis/Lab/hi-000000000000"]}
#: Run inside the AI card's Test, whose mark (`ai_card_test`) is the one drawn there (the
#: operator, 2026-11-15: the Test checks each troubleshooting schema compiles).
INSIDE_THE_TEST_PAGES = {"ai_card_compile_check": ["/v2/settings/installation?tab=ai"]}
#: Drawn on an SDN detection's pack card (the replan's item 4: its own task, Haiku):
#: `test_an_sdn_pack_s_card_calls_no_model`'s, on tests/test_ai_sdn_explain.py's pack.
SDN_EXPLAIN_PAGES = {"sdn_explain": ["/v2/monitoring/alerts/pack/ep-" + "5d" * 10]}
#: Drawn on SDN › Flows (Lab 9 B1, board I): `test_sdn_flows_analyse_calls_no_model`'s.
SDN_ANALYSE_PAGES = {"sdn_analyse": ["/v2/sdn/flows?list=Default",
                                     "/v2/sdn/view?tab=flows&list=Default"],
                     # Lab 9 B4: its alternative, Analyse with the trace tool, on the same region.
                     "sdn_analyse_tools": ["/v2/sdn/flows?list=Default",
                                           "/v2/sdn/view?tab=flows&list=Default"]}
#: Drawn on SDN › Policies (Lab 9 B2): tests/test_sdn_policies_v2.py's
#: `test_the_tab_calls_no_model`, on its Lab 9 world (the NSOT export and the controller).
SDN_POLICY_PAGES = {"sdn_policy": ["/v2/sdn/policies?list=Default",
                                   "/v2/sdn/policies/view?list=Default"]}
#: Drawn on an incident's own page, its AI troubleshooting section (the fix-it plan's S5):
#: tests/test_fixit_troubleshoot.py's `test_the_incident_page_calls_no_model_and_draws_the_
#: control`, on the incident it plants (``{incident}``, its id).
FIXIT_PAGES = {"fixit_troubleshoot": ["/v2/incident/{incident}?list=Default"]}


def _count_ai(monkeypatch) -> dict:
    """The gateway's calls and the provider's requests, counted from here on."""
    seen = {"asked": [], "sends": []}
    real = gateway.ask

    def counted(*a, **k):
        seen["asked"].append(a[0] if a else k.get("feature"))
        return real(*a, **k)
    monkeypatch.setattr(gateway, "ask", counted)

    def send(body, key, **_kw):
        seen["sends"].append(body)
        pytest.fail("a page load reached the provider")
    monkeypatch.setattr(A, "send", send)
    return seen


def _load_each(client, pages) -> set:
    """Each page loaded, redrawn as a fragment and refreshed: the controls they drew."""
    drawn = set()
    for name, urls in pages.items():
        for url in urls:
            for headers in ({}, {"HX-Request": "true"}, {}):        # load, redraw, refresh
                r = client.get(url, headers=headers)
                assert r.status_code == 200, (url, r.status_code)
                if f'data-ai-control="{name}"' in unescape(r.get_data(as_text=True)):
                    drawn.add(name)
    return drawn


def test_loading_and_refreshing_every_page_with_an_ai_control_calls_no_model(world,
                                                                              monkeypatch):
    world.answer = _answer(world.pack)
    c = world.lab["client"]
    # The Assistant drawn, its switch on (a61bb071, the operator 2026-11-16: off by default,
    # its panel refused while off): its control is one of the pages' too.
    from modules import installation_settings as I
    world.settings[I.ASSISTANT_KEY] = True
    # The metrics builder asks Prometheus for its limits and series, which the pack's captures
    # do not hold: the builder is drawn as for a network with no Prometheus (its Ask in words
    # row drawn as ever; no AI is near it).
    class NoPrometheus:
        def is_configured(self):
            return False
    monkeypatch.setattr("modules.history_promq._client", lambda *a, **k: NoPrometheus())
    # A kept answer, so the pack's card draws one (C1853): made before counting starts.
    assert c.post(f"/v2/monitoring/alerts/pack/{world.pack['id']}/explain",
                  headers={"HX-Request": "true"}).status_code == 200
    assert len(world.sent) == 1
    seen = _count_ai(monkeypatch)
    pages = _pages(world)
    assert set(pages) | set(INTENT_PAGES) | set(SDN_PAGES) | set(DEPLOY_PAGES) | set(
        HEAL_PAGES) | set(SDN_EXPLAIN_PAGES) | set(SDN_ANALYSE_PAGES) | set(
        SDN_POLICY_PAGES) | set(FIXIT_PAGES) | set(INSIDE_THE_TEST_PAGES) == set(
        controls.CONTROLS), \
        "every registered control names its pages"
    drawn = _load_each(c, pages)
    assert drawn == set(pages), f"pages that drew no control: {set(pages) - drawn}"
    assert seen == {"asked": [], "sends": []}


def test_an_sdn_pack_s_card_calls_no_model(world, monkeypatch):
    """An SDN detection's pack card draws its own Explain control (sdn_explain), loaded and
    refreshed, and asks no model."""
    from tests.test_ai_sdn_explain import sdn_pack

    p = sdn_pack(world.pack)
    assert SDN_EXPLAIN_PAGES["sdn_explain"] == [f"/v2/monitoring/alerts/pack/{p['id']}"]
    seen = _count_ai(monkeypatch)
    assert _load_each(world.lab["client"], SDN_EXPLAIN_PAGES) == set(SDN_EXPLAIN_PAGES)
    assert seen == {"asked": [], "sends": []}


def test_a_cant_fix_s_analysis_calls_no_model(world, monkeypatch):
    """A can't-fix row's AI analysis block (board H, H8), loaded, redrawn and refreshed: it
    reads what the analysis kept and never asks the gateway."""
    seen = _count_ai(monkeypatch)
    c = world.lab["client"]
    for url in HEAL_PAGES["heal_analysis"]:
        for headers in ({}, {"HX-Request": "true"}, {}):
            r = c.get(url, headers=headers)
            assert r.status_code == 200 and "AI analysis: pending" in r.get_data(as_text=True)
    assert seen == {"asked": [], "sends": []}


def test_the_intent_tab_calls_no_model(host, monkeypatch, tmp_path):  # noqa: F811
    """A device's Intent tab, drawn for s1's committed intent (tests/test_committed_before_p1's
    list), hosted AI allowed and a key set."""
    from modules import settings_schema
    from modules.ai import calls
    hosts = settings_schema.get_setting
    extra = {"ai_hosted": {"by": "operator@example.com", "at": "2026-10-25T05:00:00Z",
                           "reason": "the lab's proof of concept"}}
    monkeypatch.setattr(settings_schema, "get_setting",
                        lambda k, d=None: extra[k] if k in extra else hosts(k, d))
    monkeypatch.setattr(gateway, "_api_key", lambda: "sk-planted-entry-points-0123456789")
    monkeypatch.setattr("modules.ai.controls._key_set", lambda: True)
    monkeypatch.setattr(calls, "_path", lambda: str(tmp_path / "ai_calls.jsonl"))
    seen = _count_ai(monkeypatch)
    assert _load_each(host["client"], INTENT_PAGES) == set(INTENT_PAGES)
    assert seen == {"asked": [], "sends": []}


def test_the_deploy_preview_calls_no_model(monkeypatch, tmp_path):
    """A device's Deploy preview with a program to send (tests/test_device_deploy_v2's lab:
    r2's real capture, `lldp run` and a dangerous `shutdown` to send), hosted AI allowed and a
    key set: drawing Draft a change record asks no model (PHASE8_PLAN 16.11 item 3)."""
    from tests.test_ai_change_record import deploy_world

    lab = deploy_world(monkeypatch, tmp_path)
    seen = _count_ai(monkeypatch)
    assert _load_each(lab["client"], DEPLOY_PAGES) == set(DEPLOY_PAGES)
    assert seen == {"asked": [], "sends": []}


def test_sdn_flows_analyse_calls_no_model(tmp_path, monkeypatch):
    """SDN › Flows with a collected snapshot (Lab 9 B1, board I), hosted AI allowed and a key
    set: drawing Analyse this network, loaded, redrawn and refreshed, asks no model."""
    import app as APP
    from modules.ai import calls
    from modules.settings_schema import write_settings
    from tests.test_sdn_analyst import NET, collect
    from tests.test_sdn_connections import make_networks
    from modules.sdn import analyst
    from modules.sdn import connections as SC
    from tests.fixtures.sdn.ryu_recorded import BASE_URL

    make_networks(tmp_path, monkeypatch)
    assert write_settings({"ai_hosted": {"by": "operator@example.com",
                                         "at": "2026-11-09T00:00:00Z",
                                         "reason": "the lab's proof of concept"}})["ok"]
    assert SC.save_connection(NET, {"name": "ctl-1", "kind": "ryu", "url": BASE_URL},
                              actor="op@example.com")["ok"]
    monkeypatch.setattr(gateway, "_api_key", lambda: "sk-planted-entry-points-0123456789")
    monkeypatch.setattr("modules.ai.controls._key_set", lambda: True)
    monkeypatch.setattr(calls, "_path", lambda: str(tmp_path / "ai_calls.jsonl"))
    got, _session = collect(links=True)
    analyst.save_snapshot(NET, analyst.build_snapshot(NET, got, by="operator@example.com"))
    seen = _count_ai(monkeypatch)
    assert _load_each(APP.app.test_client(), SDN_ANALYSE_PAGES) == set(SDN_ANALYSE_PAGES)
    assert seen == {"asked": [], "sends": []}


def test_sdn_responses_call_no_model(tmp_path, monkeypatch):
    """SDN › Responses with a scan awaiting a person (PHASE8_PLAN 17.1 S7), hosted AI allowed
    and a key set: drawing Classify asks no model."""
    import app as APP
    from modules.ai import calls
    from modules.sdn import loop
    from modules.settings_schema import write_settings
    from tests.test_sdn_connections import make_networks

    make_networks(tmp_path, monkeypatch)
    assert write_settings({"ai_hosted": {"by": "operator@example.com",
                                         "at": "2026-10-27T00:00:00Z",
                                         "reason": "the lab's proof of concept"}})["ok"]
    monkeypatch.setattr(gateway, "_api_key", lambda: "sk-planted-entry-points-0123456789")
    monkeypatch.setattr("modules.ai.controls._key_set", lambda: True)
    monkeypatch.setattr(calls, "_path", lambda: str(tmp_path / "ai_calls.jsonl"))
    loop.propose("Default", {"key": "k1", "rule": "scan", "title": "SDN scan",
                             "dpid_hex": "0000000000000001", "source": "192.0.2.1",
                             "words": "192.0.2.1 reached 25 ports"}, "drop_source", "low",
                 why="HITL")
    seen = _count_ai(monkeypatch)
    assert _load_each(APP.app.test_client(), SDN_PAGES) == set(SDN_PAGES)
    assert seen == {"asked": [], "sends": []}


def test_c2166_each_evaluation_only_way_in_is_exact():
    """`EVALUATION_ONLY` excuses only what it names: each is found by the scan (started at
    both doors), is no route, and reaches the model only through the batch door, never
    `gateway.ask`; nothing else is excused."""
    found = entry_points(T._sources())
    for key in EVALUATION_ONLY:
        assert key in found and found[key]["endpoint"] is None, key
    facts = {T._dotted(rel): T.module_facts(rel, text) for rel, text in T._sources().items()}
    modules = set(facts) | {m.rsplit(".", 1)[0] for m in facts if "." in m}
    for mod, name in EVALUATION_ONLY:
        fx = facts[mod]
        local = {f.name for f, _raw in fx["funcs"]}
        (raw,) = [raw for f, raw in fx["funcs"] if f.name == name]
        refs = T._resolve(raw, mod, T._imports(fx["imports"], modules), local, modules)
        assert T.BATCH in refs and T.SEED not in refs, (mod, name)
