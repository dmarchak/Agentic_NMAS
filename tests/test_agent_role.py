"""C3597, the agent's role (the operator, 2026-11-14: "the agent identity may read every page of
every network but change only the Sandbox network; any write on another network is refused and
recorded, whatever it presses. Tests prove a write on Default is refused.").

Through the real app and its route gate (`route_gates.enforce`, which asks
`modules/agent_role.py`), on tests/test_settings_v2's temporary store of four networks, the
agent's network here being Branch (the role names its network by setting, never by a name in
code). The write pressed is the topology's Save positions (`topology_v2.positions_save`, in
the agent's declared set): refused, it never reaches its view; passed, its view answers with
its own refusal of the empty move, which is how the gate is seen to let it through.
"""

import json
import re

import pytest

from modules import identity
from modules import installation_settings as IS
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

AGENT = "agent@example.invalid"
PERSON = "ana@example.invalid"
WRITE = "/v2/topology/positions"


@pytest.fixture
def acting(monkeypatch):
    """Who the gate identifies: the agent unless a test says otherwise."""
    who = {"actor": AGENT}

    def identify(_request=None):
        return identity.Identity(actor=who["actor"], email=who["actor"], kind="person",
                                 verified=True, outcome="ok", peer="198.51.100.7",
                                 peer_trusted=True, header_present=True, verification="access")
    monkeypatch.setattr(identity, "identify", identify)
    return who


def _declare(network="Branch", identities=(AGENT,)):
    from modules.settings_schema import write_settings
    got = write_settings({"agent_identities": list(identities), "agent_network": network})
    assert got.get("ok", True) is not False, got


def _refused(r) -> str:
    """The agent's refusal's words, or ``""`` when the gate let the write through."""
    body = r.get_json(silent=True) or {}
    return body.get("error", "") if body.get("outcome") == "agent_refused" else ""


def _role():
    """modules/agent_role.py, imported when a test runs, so this file collects without it."""
    from modules import agent_role
    return agent_role


def _records():
    return list(IS.changes([_role().RECORD_KIND])["rows"])


def _view_never_runs(monkeypatch):
    """A refused write never reaches its view: the view's first read of what was sent
    (`topology_positions.parse`) fails the test if it is called."""
    from modules import topology_positions
    monkeypatch.setattr(topology_positions, "parse",
                        lambda *a, **k: pytest.fail("a refused write reached its view"))


class TestAWriteOnAnotherNetwork:
    def test_a_write_on_default_is_refused_naming_both_and_recorded(self, networks, acting,
                                                                     monkeypatch):
        _declare()
        _view_never_runs(monkeypatch)
        r = networks["client"].post(f"{WRITE}?list=Default", data={"moved": "r1"})
        words = _refused(r)
        assert r.status_code == 403 and words, r.get_data(as_text=True)[:300]
        assert "'Default'" in words and "changes only 'Branch'" in words, words
        assert words.endswith("Nothing was changed; the refusal is recorded."), words
        [rec] = _records()
        assert rec["actor"] == AGENT and rec["fields"] == ["topology_v2.positions_save"]
        assert rec["networks"] == ["Default"] and "changes only 'Branch'" in rec["reason"]

    def test_the_same_write_on_its_own_network_reaches_its_view(self, networks, acting):
        _declare()
        r = networks["client"].post(f"{WRITE}?list=Branch", data={"moved": "r1"})
        assert not _refused(r) and r.status_code == 400, r.get_data(as_text=True)[:300]
        assert "the move was not saved" in r.get_data(as_text=True)
        assert _records() == []

    def test_its_network_by_its_slug_is_its_own(self, networks, acting):
        _declare()
        r = networks["client"].post(f"{WRITE}?list=branch", data={"moved": "r1"})
        assert not _refused(r) and r.status_code == 400, r.get_data(as_text=True)[:300]
        assert _records() == [], "its own network by its slug is never recorded as refused"

    def test_a_read_on_default_is_allowed(self, networks, acting):
        _declare()
        r = networks["client"].get("/v2/topology?list=Default")
        assert r.status_code == 200 and _records() == []

    def test_a_request_naming_two_networks_is_refused(self, networks, acting, monkeypatch):
        _declare()
        _view_never_runs(monkeypatch)
        r = networks["client"].post(f"{WRITE}?list=Branch", data={"moved": "r1",
                                                                  "list": "Default"})
        words = _refused(r)
        assert r.status_code == 403 and "'Default'" in words, words
        [rec] = _records()
        assert rec["networks"] == ["Branch", "Default"], rec

    def test_a_request_naming_no_network_is_refused(self, networks, acting, monkeypatch):
        _declare()
        _view_never_runs(monkeypatch)
        r = networks["client"].post(WRITE, data={"moved": "r1"})
        words = _refused(r)
        assert r.status_code == 403 and "names no network" in words, words
        [rec] = _records()
        assert rec["networks"] == [] and "names no network" in rec["reason"], rec

    def test_an_endpoint_outside_its_role_is_refused_on_its_own_network(self, networks,
                                                                       acting):
        _declare()
        r = networks["client"].post("/v2/settings/network/Branch/delete",
                                    data={"fingerprint": "x"})
        words = _refused(r)
        assert r.status_code == 403 and "may not press settings_v2.network_delete" in words
        assert "Branch" in [n for rec in _records() for n in rec["networks"]]

    def test_with_no_network_declared_the_agent_changes_nothing(self, networks, acting,
                                                                monkeypatch):
        _declare(network="")
        _view_never_runs(monkeypatch)
        r = networks["client"].post(f"{WRITE}?list=Branch", data={"moved": "r1"})
        assert "no network is declared as the agent's" in _refused(r)
        [rec] = _records()
        assert rec["networks"] == ["Branch"] and "no network is declared" in rec["reason"]


class TestEveryoneElse:
    def test_a_person_not_declared_writes_on_default_as_before(self, networks, acting):
        _declare()
        acting["actor"] = PERSON
        r = networks["client"].post(f"{WRITE}?list=Default", data={"moved": "r1"})
        assert not _refused(r) and r.status_code == 400 and _records() == []

    def test_with_nobody_declared_nobody_is_the_agent(self, networks, acting):
        r = networks["client"].post(f"{WRITE}?list=Default", data={"moved": "r1"})
        assert not _refused(r) and _records() == []

    def test_a_service_token_is_named_by_its_id(self, networks):
        ident = identity.Identity(actor="service:abc.access", kind="service",
                                  service_id="abc.access", verified=True, outcome="ok")
        assert _role().is_agent(ident) is False
        _declare(identities=("ABC.access",))
        assert _role().is_agent(ident) is True


class TestTheDeclaredSet:
    def test_every_member_is_a_gated_write(self):
        from modules import route_gates as RG
        for ep in _role().AGENT_MAY:
            gate = RG.GATES.get(ep)
            assert gate is not None and gate.kind != RG.NOT_DEVICE, ep

    def test_no_reveal_credential_ai_or_installation_write_is_in_it(self):
        """The kinds the role keeps from the agent on every network (the module's docstring),
        read from the gate table and the routes' own paths, never from the set's words."""
        import app as nmas
        from modules import route_gates as RG
        paths = {}
        for rule in nmas.app.url_map.iter_rules():
            paths.setdefault(rule.endpoint, []).append(rule.rule)
        for ep in _role().AGENT_MAY:
            assert RG.GATES[ep].kind != "reveal", ep
            for p in paths[ep]:
                assert not re.search(r"/installation/|/credential|/rotate|/rekey|/ai[-/]|/heal",
                                     p), (ep, p)


class TestTheScreen:
    def test_the_access_tab_draws_who_and_where(self, networks, acting):
        _declare()
        acting["actor"] = PERSON
        html = networks["client"].get("/v2/settings/installation?tab=access") \
            .get_data(as_text=True)
        card = html.split('id="card-agent"', 1)[1].split("</section>", 1)[0]
        assert "1 identity" in card and '<span class="mono">Branch</span> only' in card
        assert f"through {len(_role().AGENT_MAY)} declared actions" in card
        assert AGENT not in card, "an identity is counted, never listed"
        # The agent cannot record a decision about its own role: Record this decision is an
        # installation write, outside its set on every network.
        acting["actor"] = AGENT
        r = networks["client"].post("/v2/settings/installation/access/record?list=Branch",
                                    data={"keys": ["require_identity_for_reveal"]})
        assert "may not press settings_v2.install_ratify" in _refused(r)
        assert IS.changes(kinds=("ratify",))["rows"] == []
        assert [rec["fields"] for rec in _records()] == [["settings_v2.install_ratify"]]

    def test_unset_it_says_nobody_and_no_network_and_records_that(self, networks, acting):
        from modules.settings_schema import origin_of
        acting["actor"] = PERSON
        html = networks["client"].get("/v2/settings/installation?tab=access") \
            .get_data(as_text=True)
        card = html.split('id="card-agent"', 1)[1].split("</section>", 1)[0]
        assert "nobody" in card and "no network: every write the agent makes is refused" in card
        # Its Record this decision writes the value in force, nobody and no network.
        assert 'value="agent_identities"' in card and 'value="agent_network"' in card
        networks["client"].post("/v2/settings/installation/access/record",
                                data={"keys": ["agent_identities", "agent_network"]},
                                headers={"HX-Request": "true"})
        assert origin_of("agent_identities") == "file" and origin_of("agent_network") == "file"
        rec = IS.changes(kinds=("ratify",))["rows"][0]
        assert rec["fields"] == ["agent_identities", "agent_network"] and rec["actor"] == PERSON
        assert _role().identities() == [] and _role().network() == ""

    def test_history_words_its_record(self):
        from modules.history_sources import SETTING_WORDS
        assert SETTING_WORDS[_role().RECORD_KIND].startswith("a write by the agent refused")


def test_the_scope_of_the_agent_is_never_a_person_s(networks, acting):
    _declare()
    app = networks["client"].application
    with app.test_request_context("/v2/x?list=Branch", method="POST"):
        agent = identity.access_scope()
    acting["actor"] = PERSON
    with app.test_request_context("/v2/x?list=Branch", method="POST"):
        person = identity.access_scope()
    assert agent != person and agent.endswith("the agent, changing only Branch"), (agent, person)


def test_the_settings_are_declared_and_default_to_nobody():
    from modules.settings_schema import DEFAULTS
    assert DEFAULTS["agent_identities"] == [] and DEFAULTS["agent_network"] == ""
    assert json.dumps(DEFAULTS["agent_identities"]) == "[]"
