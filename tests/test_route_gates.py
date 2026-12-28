"""P.3 step 1: every mutating endpoint is declared, and the gate runs first.

Register B12: of the routes that change a device, one checked identity, and
CLAUDE.md said they all did. The gate is now a table
(`modules/route_gates.py`) enforced by one `before_request` hook. These tests
are what make "a route cannot be added without declaring what it is" true:

- the population in BOTH directions, each with a floor, so an empty scan
  cannot pass and a removed route cannot leave a ghost;
- the table agrees with every gate a route still applies to itself;
- refused before input: no identity means 403 before the route's own 400;
- a person passes, a service does not;
- the terminal's socket events, which never reach `before_request`;
- the audit records the VERIFIED actor, never one the request body named.
"""

import ast
import inspect
import json
import os
import subprocess
import sys
import textwrap

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MUTATING_FLOOR = 110     # 131 measured; steps 2-3 cut ten; B16 +1; D12 removed /disconnect; P.4 cut six Jenkins routes; C102 removed Add, Discover, discovered-Add and Delete; C104 removed the manual commit; Auto-Create became a capture scope


def _app():
    import app as A
    return A.app


def _mutating(app) -> set:
    from modules.route_gates import SAFE_METHODS
    return {r.endpoint for r in app.url_map.iter_rules()
            if set(r.methods or ()) - SAFE_METHODS}


def _unclassified(app) -> set:
    from modules.route_gates import GATES
    return _mutating(app) - set(GATES)


def _socket_events() -> set:
    import app as A
    return {ev for evs in A.socketio.server.handlers.values() for ev in evs
            if ev not in ("connect", "disconnect")}


# ---------------------------------------------------------------------------
# The population
# ---------------------------------------------------------------------------

class TestEveryMutatingEndpointIsDeclared:
    def test_the_scan_finds_the_population(self):
        found = _mutating(_app())
        assert len(found) >= MUTATING_FLOOR, (
            f"{len(found)} mutating endpoints found; the floor is "
            f"{MUTATING_FLOOR}. Either routes were removed (lower the floor in "
            "the same commit) or the scan stopped seeing them.")

    def test_every_mutating_endpoint_is_in_the_table(self):
        missing = _unclassified(_app())
        assert not missing, (
            "mutating endpoints with no declared gate (add each to "
            f"modules/route_gates.py GATES with a kind and a reason): "
            f"{sorted(missing)}")

    def test_the_table_names_no_endpoint_that_does_not_exist(self):
        from modules.route_gates import GATES
        ghosts = set(GATES) - _mutating(_app())
        assert not ghosts, (
            "entries for endpoints that are not mutating routes (removed, "
            f"renamed, or GET-only); remove them with the route: {sorted(ghosts)}")

    def test_the_check_names_an_undeclared_route(self):
        """Control: the set difference can say no."""
        from flask import Flask
        from modules import route_gates

        probe = Flask("probe")

        @probe.route("/probe/push", methods=["POST"])
        def probe_push():
            return ""

        assert _unclassified(probe) == {"probe_push"}

    def test_every_kind_is_a_gate_or_not_device_and_every_entry_says_why(self):
        from modules.identity import GATED_ACTIONS
        from modules.route_gates import GATES, NOT_DEVICE, SOCKET_GATES
        for name, gate in {**GATES, **SOCKET_GATES}.items():
            assert gate.kind in set(GATED_ACTIONS) | {NOT_DEVICE}, (name, gate.kind)
            assert gate.reason.strip(), f"{name} has no reason"

    @pytest.mark.parametrize("endpoint,kind", [
        ("device_v2.deploy_confirm", "confirm"),    # today's deploy.apply until 7.8 (P7-25)
        ("device_v2.restore_confirm", "confirm"),   # today's golden.restore_apply until 7.8
        ("device_v2.capture_confirm", "approve"),   # today's golden.capture_apply until 7.8 (P7-27)
        ("settings_v2.install_save", "configure"),     # today's /settings save until 7.8
        ("settings_v2.install_ratify", "configure"),   # today's ratify until 7.8
        ("reads_v2.ask_run", "reveal"),
        ("reads_v2.show_commands_run", "reveal"),   # today's /bulk_execute's home (7.8)
        ("remote.push", "publish_remote"),
        ("onboard_v2.preview", "not_device"),       # today's deploy.plan until 7.8 (P7-25)
    ])
    def test_anchors(self, endpoint, kind):
        """Named expectations, including the one that failed on 2026-09-26."""
        from modules.route_gates import GATES
        assert GATES[endpoint].kind == kind

    def test_every_socket_event_is_declared(self):
        """Every event the app's Socket.IO server handles is in SOCKET_GATES. Since the
        break-glass terminal left (R39, 2026-10-05) there are none, so the population's
        floor is a planted event the scan must see."""
        from modules.route_gates import SOCKET_GATES
        events = _socket_events()
        assert events == set(SOCKET_GATES), (events, set(SOCKET_GATES))
        assert not {"connect_terminal", "terminal_input", "disconnect_terminal"} & events

    def test_the_socket_scan_sees_a_planted_event(self):
        import app as A
        handlers = A.socketio.server.handlers.setdefault("/", {})
        handlers["planted_event"] = lambda *a: None
        try:
            assert "planted_event" in _socket_events()
        finally:
            handlers.pop("planted_event", None)

    def test_the_hook_is_installed_on_the_real_app(self):
        from modules import route_gates
        assert route_gates.enforce in _app().before_request_funcs.get(None, [])


class TestTheTableAgreesWithEveryInRouteGate:
    """A route that still calls `identity.require()` itself must name the same
    kind and operation as the table, or the hook and the route disagree about
    what the act is."""

    def _in_route_calls(self):
        from modules.route_gates import GATES
        app = _app()
        found = []
        for endpoint, view in app.view_functions.items():
            try:
                src = textwrap.dedent(inspect.getsource(view))
            except (OSError, TypeError):
                continue
            for node in ast.walk(ast.parse(src)):
                if not (isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "require"):
                    continue
                args = [a.value for a in node.args[1:2]
                        if isinstance(a, ast.Constant)]
                kw = {k.arg: k.value for k in node.keywords}
                action = args[0] if args else (
                    kw["action"].value if isinstance(kw.get("action"), ast.Constant)
                    else "reveal")
                op = kw.get("operation")
                operation = op.value if isinstance(op, ast.Constant) else None
                found.append((endpoint, action, operation, endpoint in GATES))
        return found

    def test_the_scan_finds_the_in_route_gates(self):
        # 10 measured: remote x5, onboard x4, ratify (freshness left in Phase 3). A grep finds
        # 13 lines: one is a docstring naming require(), and one is the golden
        # reveal helper, which GET views call and which is not a view itself. 7 measured
        # 2026-10-17: today's onboarding routes' four left at 7.8 (P7-25); v2's Create, Verify
        # and Abandon (onboard_v2) carry theirs.
        assert len(self._in_route_calls()) >= 7

    def test_kinds_and_operations_agree(self):
        from modules.route_gates import GATES
        disagree = []
        for endpoint, action, operation, declared in self._in_route_calls():
            if not declared:
                continue            # a GET that reveals conditionally
            gate = GATES[endpoint]
            if gate.kind != action:
                disagree.append((endpoint, "kind", gate.kind, action))
            if operation is not None and gate.operation != operation:
                disagree.append((endpoint, "operation", gate.operation, operation))
        assert not disagree, disagree


# ---------------------------------------------------------------------------
# Behaviour
# ---------------------------------------------------------------------------

REFUSED_WITHOUT_IDENTITY = [
    "/v2/device/s1/deploy/confirm",  # today's /deploy/apply until 7.8 (2026-10-17, P7-25)
    "/v2/history/reapply/confirm",   # today's /golden/restore/apply until 7.8 (2026-10-17)
    "/v2/device/r2/capture/confirm",  # today's /golden/capture/apply until 7.8 (P7-27)
    "/v2/show-commands/run",        # many devices' reads: today's /bulk_execute left at 7.8
    "/v2/settings/installation/card/netbox/save",   # today's /settings until 7.8
    "/v2/intent/change/approve",   # the change across the ticked (board FC), its approval
]


@pytest.mark.real_identity
class TestRefusedBeforeInput:
    @pytest.mark.parametrize("path", REFUSED_WITHOUT_IDENTITY)
    def test_no_identity_is_403_before_validation(self, path):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        resp = _app().test_client().post(path, json={})
        body = resp.get_json(silent=True) or {}
        assert resp.status_code == 403, (path, resp.status_code, body)
        assert _wrote() == kept, 'a refused or validating press wrote the store or started a job'
        assert body.get("requires_identity") is True, (path, body)

    def test_a_not_device_route_is_not_refused_by_the_gate(self):
        # Add device's review (today's /deploy/plan was the example until 7.8, P7-25).
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        resp = _app().test_client().post("/v2/onboard/preview", data={})
        assert _wrote() == kept, 'a refused or validating press wrote the store or started a job'
        assert resp.status_code != 403, resp.get_data(as_text=True)[:300]

    def test_an_undeclared_route_is_refused_at_run_time(self):
        from flask import Flask
        from modules import route_gates

        probe = Flask("probe")
        route_gates.install(probe)

        @probe.route("/probe/push", methods=["POST"])
        def probe_push():
            return "pushed"

        resp = probe.test_client().post("/probe/push")
        assert resp.status_code == 403
        assert resp.get_json()["outcome"] == "unclassified"


def _gated_requests(app):
    """(method, url, endpoint, kind) for EVERY gated rule and mutating method,
    URL arguments filled with placeholders."""
    from modules.route_gates import GATES, SAFE_METHODS
    from werkzeug.routing import IntegerConverter, PathConverter
    out = []
    for rule in app.url_map.iter_rules():
        gate = GATES.get(rule.endpoint)
        if gate is None or gate.kind == "not_device":
            continue
        values = {}
        for arg in rule.arguments:
            conv = rule._converters.get(arg)
            # A converter with a shape of its own names a well-formed example (C785's run id).
            values[arg] = (getattr(conv, "example", None)
                           or (1 if isinstance(conv, IntegerConverter)
                               else "p/q" if isinstance(conv, PathConverter) else "x"))
        url = app.url_map.bind("localhost").build(rule.endpoint, values,
                                                  append_unknown=False)
        for method in sorted(set(rule.methods or ()) - SAFE_METHODS):
            out.append((method, url, rule.endpoint, gate.kind))
    return out


@pytest.mark.real_identity
class TestEveryGatedEndpointRefusesWithoutIdentity:
    """P.3 step 9: the statement CLAUDE.md makes, measured over the whole
    table rather than a sample. Every view is replaced by a sentinel first,
    so a gate that failed to refuse would reach a sentinel, never a real
    route, and the failure names it."""

    def test_the_sweep_finds_the_population(self):
        reqs = _gated_requests(_app())
        # 87 measured 2026-09-26: 121 mutating endpoints, 34 of them not_device
        assert len({e for _, _, e, _ in reqs}) >= 76, len(reqs)  # C102 removed three gated routes; C104 the manual commit; Auto-Create; approve-all hands off (C105)
        assert any(e == "device_v2.deploy_confirm" for _, u, e, _ in reqs)

    def test_every_one_is_403_and_no_view_runs(self, monkeypatch):
        app = _app()
        reached = []
        for endpoint in list(app.view_functions):
            monkeypatch.setitem(app.view_functions, endpoint,
                                (lambda ep: (lambda *a, **k: (reached.append(ep) or ("", 599))))(endpoint))
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        client = app.test_client()
        wrong = []
        for method, url, endpoint, kind in _gated_requests(app):
            resp = client.open(url, method=method, json={})
            body = resp.get_json(silent=True) or {}
            if resp.status_code != 403 or body.get("requires_identity") is not True:
                wrong.append((method, url, kind, resp.status_code))
        assert not wrong, wrong
        assert not reached, reached
        assert _wrote() == kept, 'a refused request wrote the store or started a job'


class TestAPersonPasses:
    def test_deploy_confirm_reaches_its_own_validation(self):
        """The default harness identity is a verified person: the gate lets
        the request through, and the route's own input check answers (the device page's
        Deploy confirm; today's /deploy/apply until 7.8, P7-25)."""
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        resp = _app().test_client().post("/v2/device/s1/deploy/confirm", data={})
        assert _wrote() == kept, 'a refused or validating press wrote the store or started a job'
        assert resp.status_code != 403, resp.get_data(as_text=True)[:300]


class TestAServiceIsNotAPerson:
    @pytest.mark.parametrize("path", ["/v2/device/s1/deploy/confirm",
                                      "/v2/settings/installation/card/netbox/save",
                                      "/v2/intent/change/approve"])
    def test_a_service_is_refused(self, monkeypatch, path):
        from modules import identity
        svc = identity.Identity(actor="service:abc.access", kind="service",
                                service_id="abc.access", verified=True,
                                outcome="ok", peer="198.51.100.7",
                                peer_trusted=True, header_present=True, verification="access")
        monkeypatch.setattr(identity, "identify", lambda _r: svc)
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        resp = _app().test_client().post(path, json={})
        body = resp.get_json(silent=True) or {}
        assert resp.status_code == 403, (path, body)
        assert _wrote() == kept, 'a refused or validating press wrote the store or started a job'
        assert body.get("requires_person") is True, body


# ---------------------------------------------------------------------------
# The actor
# ---------------------------------------------------------------------------

def _reads_actor_from_request(src: str) -> list:
    """Line numbers of calls that take an actor from the request or a literal."""
    return [line for _fn, line in _actor_sites(src)]


def _actor_sites(src: str) -> list:
    """(enclosing function, line) for each actor not taken from the gate."""
    tree = ast.parse(src)
    owner = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(fn):
                owner.setdefault(id(node), fn.name)
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if (isinstance(node.func, ast.Attribute) and node.func.attr == "get"
                and node.args and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == "actor"):
            hits.append((owner.get(id(node), ""), node.lineno))
        # A literal names nobody either: Save All recorded `actor="user"`.
        for kw in node.keywords:
            if (kw.arg == "actor" and isinstance(kw.value, ast.Constant)
                    and isinstance(kw.value.value, str)):
                hits.append((owner.get(id(node), ""), node.lineno))
    return hits


#: Named, with the reason, and capped. Growing this list is the scan being
#: switched off one site at a time.
ACTOR_EXEMPTIONS = {
    # Its one entry, today's library listing (routes/templates.py `list_templates`, which
    # seeded the shipped library on a READ as 'nmas'), left with the route at 7.8 (2026-10-17,
    # P7-23): v2's Seed the library… seeds as the verified person.
}


class TestTheActorIsTheVerifiedOne:
    FILES = ["app.py"] + [os.path.join("routes", f)
                          for f in sorted(os.listdir(os.path.join(ROOT, "routes")))
                          if f.endswith(".py")]

    def test_no_route_takes_its_actor_from_the_request(self):
        offenders, exempted = {}, set()
        for rel in self.FILES:
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                for fn, line in _actor_sites(fh.read()):
                    if (rel, fn) in ACTOR_EXEMPTIONS:
                        exempted.add((rel, fn))
                    else:
                        offenders.setdefault(rel, []).append((fn, line))
        assert not offenders, offenders
        assert exempted == set(ACTOR_EXEMPTIONS), (
            "an exemption that matches nothing is a ghost; remove it",
            set(ACTOR_EXEMPTIONS) - exempted)
        assert len(ACTOR_EXEMPTIONS) <= 0   # 2 -> 0 2026-10-17: its one entry left (P7-23)

    def test_the_scan_can_see_one(self):
        """Control, on the exact shape that was there."""
        assert _reads_actor_from_request(
            'x = f(actor=data.get("actor", "user"))') == [1]
        assert _reads_actor_from_request('save(actor="user")') == [1]

    def test_the_verified_actor_is_used(self):
        n = sum(open(os.path.join(ROOT, rel), encoding="utf-8").read()
                .count("request_actor()") for rel in self.FILES)
        assert n >= 16, n       # 14 replaced, the deploy commit, Save All

    def test_request_actor_is_the_gates_identity(self):
        from flask import g
        from modules import identity
        person = identity.Identity(actor="p@example.invalid", kind="person",
                                   verified=True, outcome="ok",
                                   peer_trusted=True, verification="access")
        with _app().test_request_context("/"):
            # No gate ran: the request's own verification (B2), the harness's person.
            from tests.conftest import TEST_PERSON
            assert identity.request_actor() == TEST_PERSON
        with _app().test_request_context("/"):
            g.nmas_identity = identity.Identity()          # the gate's: not verified
            assert identity.request_actor() == identity.UNVERIFIED
            g.nmas_identity = person
            assert identity.request_actor() == "p@example.invalid"
        assert identity.request_actor() == identity.UNVERIFIED

    def test_a_gated_request_puts_the_person_on_g(self, monkeypatch):
        from flask import g
        from modules import identity
        seen = {}
        from flask import jsonify

        def spy(**_kw):
            seen["actor"] = identity.request_actor()
            return jsonify({"ok": False}), 400
        monkeypatch.setitem(_app().view_functions, "device_v2.deploy_confirm", spy)
        _app().test_client().post("/v2/device/s1/deploy/confirm", data={})
        from tests.conftest import TEST_PERSON
        assert seen["actor"] == TEST_PERSON


class TestTheBulkIntentCliRunsInProcess:
    def test_it_runs_without_the_app_and_refuses_an_unknown_list(self, tmp_path):
        """It used to POST to the app, which P.3 refuses from the host. It now
        imports the route helpers; a wrong list name is refused by them."""
        change = tmp_path / "c.json"
        change.write_text(json.dumps({"summary": "x", "steps": [
            {"path": "logging.hosts", "before": [], "after": []}]}))
        out = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts", "nmas-bulk-intent"),
             "--list", "no-such-list-p3", "--devices", "r1",
             "--change", str(change)],
            capture_output=True, text=True, timeout=120, cwd=str(tmp_path),
            env={**os.environ, "NMAS_HEADLESS": "1"})
        assert out.returncode == 1, (out.stdout, out.stderr)
        assert "no device list named 'no-such-list-p3'" in out.stdout, out.stdout
