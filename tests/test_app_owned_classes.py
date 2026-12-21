"""B for an app deploy (C2784): each protected class an app's manifest says it owns
(`owns_flows.classes`) is checked against the network's protected set, whose class must name the
app (``app:<name>``) among its owners, at the deploy's preview (`deploy_op.build`) and again at
the send, holding the controller (`transport.send`), through one function
(`transport.owned_classes_refusal`, asking `protected.app_classes_refusal`). The manifest is the
repository's real dns-blacklist fixture, which claims the class ``dns``.
"""

import pathlib

import pytest

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "apps" / "dns-blacklist" / "manifest.yml"
NETWORK = "Lab"


def _manifest():
    from modules.apps.manifest import parse_manifest
    return parse_manifest(FIXTURE.read_text(encoding="utf-8"))


def _pset(owners, name="dns", state="ok"):
    return {"state": state, "source": "NetBox: the committed NSOT export", "error": "",
            "classes": [{"name": name, "invariant": "must_reach dns", "owners": list(owners),
                         "source": "NetBox config context mercury.protected_flows"}]}


def _claim():
    m = _manifest()
    return {m.name: m}


class TestTheGuard:
    def test_the_fixture_claims_dns(self):
        assert tuple(_manifest().owns_flows.classes) == ("dns",)

    def test_a_class_naming_the_app_among_its_owners_passes(self):
        from modules import protected
        m = _claim()
        owner = protected.app_owner(next(iter(m)))
        assert protected.app_classes_refusal(_pset([owner, "response"]), m) == ""

    def test_a_class_whose_owners_do_not_name_the_app_is_refused_naming_them(self):
        from modules import protected
        m = _claim()
        name = next(iter(m))
        why = protected.app_classes_refusal(_pset(["response"]), m)
        assert f"{name}'s manifest says it owns the protected class dns" in why
        assert "the class's owners are response, not " + protected.app_owner(name) in why
        assert "nothing is sent" in why

    def test_a_class_the_set_does_not_hold_is_refused_naming_the_classes_it_holds(self):
        from modules import protected
        m = _claim()
        why = protected.app_classes_refusal(_pset(["x"], name="management"), m)
        assert "holds no class of that name (its classes: management" in why
        assert protected.app_owner(next(iter(m))) in why

    def test_an_unreadable_set_refuses_a_claim(self):
        from modules import protected
        pset = dict(_pset([]), state="unreadable", error="the export does not verify")
        why = protected.app_classes_refusal(pset, _claim())
        assert "could not be read (the export does not verify)" in why

    def test_an_app_that_claims_nothing_is_never_asked_about(self):
        from modules import protected
        from modules.apps import transport
        m = _manifest()
        bare = {m.name: m.model_copy(update={"owns_flows": None})}
        assert protected.app_classes_refusal({"state": "unreadable", "error": "x"}, bare) == ""
        # The send's check reads no protected set for it either.
        assert transport.owned_classes_refusal({"network": NETWORK, "manifests": bare}) == ""


class _Conn:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def call(*a, **k):
            self.calls.append(name)
            raise AssertionError(f"the session was used: {name}")
        return call


class TestTheSend:
    @pytest.fixture
    def held(self, monkeypatch):
        from modules.nsot import device_ops
        monkeypatch.setattr(device_ops, "may_write", lambda ip: True)

    def _plan(self):
        return {"network": NETWORK, "manifests": _claim(), "request": {"kind": "deploy"}}

    def test_a_claim_the_owners_refuse_sends_nothing_and_stages_nothing(self, held,
                                                                         monkeypatch):
        from modules import protected
        from modules.apps import transport
        asked = []
        monkeypatch.setattr(protected, "for_network",
                            lambda n: asked.append(n) or _pset(["response"]))
        conn = _Conn()
        got = transport.send(conn, self._plan(), ip="192.0.2.10")
        assert asked == [NETWORK]
        assert got["ok"] is False and got["error"].startswith("REFUSED: ")
        assert "the class's owners are response" in got["error"]
        assert got["staged"] == [] and got["command_sent"] is False
        assert got["request_written"] is False and conn.calls == []

    def test_a_claim_the_owners_allow_goes_on_to_staging(self, held, monkeypatch):
        from modules import protected
        from modules.apps import transport
        monkeypatch.setattr(protected, "for_network",
                            lambda n: _pset([protected.app_owner(next(iter(_claim())))]))
        got = transport.send(_Conn(), self._plan(), ip="192.0.2.10")
        # Past B: the next step is the plan's own files, which this plan does not carry.
        assert "owns the protected class" not in got["error"]

    def test_a_rollback_s_put_back_carries_no_manifests_and_is_not_asked(self, held,
                                                                         monkeypatch):
        from modules import protected
        from modules.apps import transport
        monkeypatch.setattr(protected, "for_network",
                            lambda n: (_ for _ in ()).throw(AssertionError("asked")))
        assert transport.owned_classes_refusal({"ok": True, "request": {"apps": []}}) == ""

    def test_a_claim_with_no_network_is_refused(self):
        from modules.apps import transport
        why = transport.owned_classes_refusal({"manifests": _claim()})
        assert "names no network" in why


class TestThePreview:
    def test_the_plan_is_refused_before_anything_is_compiled(self, monkeypatch, tmp_path):
        from modules import controller_deploy_receipts as receipts
        from modules import protected
        from modules.apps import app_config, deploy_op

        m = _manifest()

        class Src(deploy_op.Sources):
            def controllers(self, network):
                return {"state": "ok", "error": "", "controllers": [
                    {"name": "ctl", "unit": "ryu.service", "dev": {"ip": "192.0.2.10"},
                     "listen": {}}]}

            def registered(self, network):
                return {"state": "ok", "apps": [], "error": ""}

            def host_reads(self, network, controller):
                return {"state": "ok", "show": "", "ls": "", "cat": "", "at": "", "error": ""}

            def expected(self, network, controller):
                return {"state": "ok", "switches": [], "links": [], "error": ""}

        monkeypatch.setattr(receipts, "record", lambda n, c: {
            "state": "none", "request": None, "receipt": None, "words": ""})
        monkeypatch.setattr(deploy_op, "stage_set", lambda reg, chosen, root: (
            [{"manifest": m, "version": None, "staged": None}], []))
        monkeypatch.setattr(protected, "for_network", lambda n: _pset(["response"]))
        compiled = []
        monkeypatch.setattr(app_config, "compile_set",
                            lambda *a, **k: compiled.append(1) or ([], []))
        got = deploy_op.build(NETWORK, "ctl", {m.name: m.version}, root=str(tmp_path), src=Src())
        assert got["ok"] is False and compiled == []
        assert len(got["refusals"]) == 1
        assert f"{m.name}'s manifest says it owns the protected class dns" in got["refusals"][0]
