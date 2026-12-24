"""C3849 (the operator, 2026-11-16: "a saved fix belongs to the network it was saved on, with
sharing to all networks as an option, off by default"): no control offered the sharing.

`saved_plans.share`, its route `fixes_v2.share`, and How it runs drawing it. The store through
tests/test_saved_plans.py's `store` fixture (the test's own data folder).

- One press shares an Automatic fix: another network's catalog then holds it, Manual only there,
  never fired or offered by itself there; the other press takes it back. Each is recorded.
- It is changed at home alone: another network's page draws no mode, Edit…, Delete… or share, and
  each of their writes refuses it there.
- Refused, nothing changed: what it is already, a deleted fix, another network's, one stored
  before fixes were one object, the AI, and a person without the admin right.
"""
import re

import pytest

from modules import fix_page, identity
from modules.nsot import saved_plans as S
from tests.test_saved_plans import FILLS, MATCH, NET, OTHER, PERSON, WHO, script, store  # noqa: F401

AWAY = "Branch"


def stored(key: str) -> dict:
    return S.read()["plans"][key]


def shared(st, **over) -> str:
    key = script(st, **over)["key"]
    S.share(key, network=NET, to=True, **WHO)
    return key


class TestSharing:
    def test_a_fix_is_its_own_networks_until_it_is_shared(self, store):  # noqa: F811
        key = script(store)["key"]
        assert key in S.actions(NET) and key not in S.actions(AWAY)
        assert fix_page.page(AWAY, key)["kind"] == "unknown"

    def test_shared_it_is_run_by_a_person_elsewhere_and_by_itself_only_at_home(
            self, store):  # noqa: F811
        key = shared(store)
        S._update(lambda d: d["plans"][key].update(track=[{"run": "r1", "ok": True}]))
        assert S.how_of(stored(key)) == "automatic", "the premise: Automatic at home"
        assert S.fixes(NET)[key]["track"], "the premise: it ran at home"
        away = S.actions(AWAY)[key]
        assert (away["how"], away["borrowed"], away["track"]) == ("manual", NET, [])
        assert key in S.scripts(NET) and key not in S.scripts(AWAY)
        assert S.fixes(NET)[key]["how"] == "automatic" and "borrowed" not in S.fixes(NET)[key]
        p = fix_page.page(AWAY, key)
        assert p["how"] == "manual" and p["runnable"] and not p["editable"]
        assert p["said"].startswith(f"shared by {NET}: here it runs only when a person presses")

    def test_kept_again_no_other_network_holds_it(self, store):  # noqa: F811
        key = shared(store)
        S.share(key, network=NET, to=False, **WHO)
        assert key not in S.actions(AWAY) and key in S.actions(NET)

    def test_each_press_is_kept_with_who_and_when(self, store):  # noqa: F811
        key = shared(store)
        S.share(key, network=NET, to=False, **WHO)
        one, two = stored(key)["changes"][-2:]
        assert [(c["action"], c["by"]) for c in (one, two)] == [("shared", PERSON),
                                                                ("kept_own", PERSON)]
        assert one["at"] and two["words"] == f"only {NET} may run it"
        assert {"shared", "kept_own"} <= set(S.CHANGE_WORDS)


class TestItIsChangedAtHomeAlone:
    def test_another_networks_page_draws_no_control_that_changes_it(self, store):  # noqa: F811
        key = shared(store, dry_run=True)
        away = fix_page.forms(AWAY, key, WHO)
        assert away["form"] is None and away["share"] == {}
        assert not away["auto"]["offer"] and away["modes"]["offer"] == []
        home = fix_page.forms(NET, key, WHO)
        assert home["form"]["action"] == "delete" and home["share"] == {"shared": True,
                                                                        "right": ""}
        assert home["auto"]["offer"] and home["modes"]["offer"]

    def test_each_write_from_another_network_refuses(self, store):  # noqa: F811
        key = shared(store)
        before = stored(key)
        for press in (lambda: S.share(key, network=AWAY, to=False, **WHO),
                      lambda: S.lower(key, network=AWAY, to=S.MANUAL, **WHO),
                      lambda: S.retire(key, network=AWAY, reason="no longer wanted here at all",
                                       restore=False, **WHO),
                      lambda: S.edit_fix(key, network=AWAY, version=1, name="x", words="",
                                         match=dict(MATCH), fills=FILLS, template=None, **WHO)):
            with pytest.raises(S.Refused, match=f"not of {AWAY}"):
                press()
        assert stored(key) == before


class TestRefused:
    def _refused(self, key, match, network=NET, to=True, **who):
        before = stored(key)
        with pytest.raises(S.Refused, match=match):
            S.share(key, network=network, to=to, **dict(WHO, **who))
        assert stored(key) == before

    def test_what_it_is_already(self, store):  # noqa: F811
        key = script(store)["key"]
        self._refused(key, f"{NET}'s only already", to=False)
        S.share(key, network=NET, to=True, **WHO)
        self._refused(key, "shared with every network already")

    def test_a_deleted_fix(self, store):  # noqa: F811
        key = script(store)["key"]
        S.retire(key, network=NET, reason="no longer wanted here at all", restore=False, **WHO)
        self._refused(key, "it is deleted")
        assert fix_page.forms(NET, key, WHO)["share"] == {}

    def test_one_stored_before_fixes_were_one_object(self, store):  # noqa: F811
        key = script(store)["key"]
        S._update(lambda d: d["plans"][key].update(kind="script"))
        self._refused(key, "saved before a fix could be shared")
        assert fix_page.forms(NET, key, WHO)["share"] == {}

    def test_a_person_without_the_admin_right(self, store):  # noqa: F811
        key = script(store)["key"]
        store["rights"].update(admin=[OTHER])
        self._refused(key, "admin")
        assert "admin" in fix_page.forms(NET, key, WHO)["share"]["right"]

    def test_nobody_but_a_person(self, store):  # noqa: F811
        key = script(store)["key"]
        self._refused(key, "approved by a verified person", actor="mercury", actor_verified="", person=False)
        with identity.as_ai("assistant"):
            assert "may not share a fix" in fix_page.forms(NET, key, WHO)["share"]["right"]


class TestItsPress:
    def _press(self, monkeypatch, key, to):
        import app as A
        from routes import fixes_v2
        monkeypatch.setattr(identity, "pressing", lambda: dict(WHO))
        with A.app.test_request_context(f"/v2/fixes/{key}/share?list={NET}", method="POST",
                                        data={"to": to}):
            r = getattr(fixes_v2.share, "__wrapped__", fixes_v2.share)(key)
        return r.status_code, r.get_data(as_text=True)

    def test_it_shares_and_draws_the_way_back_in_place(self, store, monkeypatch):  # noqa: F811
        key = script(store)["key"]
        code, html = self._press(monkeypatch, key, "every")
        assert code == 200 and stored(key)["shared"] is True
        assert "Stop sharing" in html and 'data-share="every"' in html
        assert f"by itself it runs on {NET} alone" in html
        code, html = self._press(monkeypatch, key, "own")
        assert code == 200 and stored(key)["shared"] is False
        assert "Share with every network" in html and 'data-share="own"' in html

    @pytest.mark.parametrize("to", ["", "Branch"])
    def test_a_press_naming_neither_changes_nothing(self, store, monkeypatch, to):  # noqa: F811
        key = script(store)["key"]
        before = stored(key)
        code, html = self._press(monkeypatch, key, to)
        assert code == 409 and "notice-danger" in html and stored(key) == before
        assert "is neither every network nor its own only" in html
        # The refusal opens the fold (and its result), never Delete…'s confirm beside it.
        assert re.search(r'<details[^>]*id="fix-delete"[^>]*>', html).group().count(" open") == 0


NOT_LISTED = "names an operation of the catalog"


def test_c4055_the_ai_s_step_checks_ask_the_incident_s_network(store):  # noqa: F811
    """C4055: an AI plan's step checks (`plan_engine._fix_steps_refusal`, `fix_proposal.held`,
    `step_held` and `_attempt_form`) ask the catalog as the incident's network: another
    network's unshared fix is not one of its operations, where at home it is."""
    from modules import plan_engine as PE
    from modules.ai import fix_proposal
    from modules.heal import catalog

    key = script(store)["key"]
    step = {"operation": key, "params": {}}
    assert NOT_LISTED not in PE._fix_steps_refusal([step], NET)
    assert NOT_LISTED in PE._fix_steps_refusal([step], AWAY)
    assert NOT_LISTED not in fix_proposal.held(step, NET)
    assert NOT_LISTED in fix_proposal.held(step, AWAY)
    assert NOT_LISTED in fix_proposal.step_held(step, AWAY)
    with pytest.raises(catalog.Refused, match=NOT_LISTED):
        fix_proposal._attempt_form(step, AWAY)


def test_c4056_a_name_another_network_holds_is_taken_never_named_as_its_fix(
        store):  # noqa: F811
    """Fix keys are one namespace: a name another network's own fix holds is refused as taken,
    never "a plan fix-... is saved already" (which names that network's fix and says it
    exists). Shared, the fix is every network's, and the refusal says it is saved."""
    from tests.test_fix_manual_controls import with_pair_check

    key = script(store)["key"]                   # saved first, then read
    template = with_pair_check(stored(key)["template"])
    mine = S.new_fix(NET, name="BPDU guard by hand", words="", match=dict(MATCH),
                     fills=FILLS, template=template, **WHO)
    with pytest.raises(S.Refused) as got:
        S.new_fix(AWAY, name="BPDU guard by hand", words="", match=dict(MATCH), fills=FILLS,
                  template=template, **WHO)
    assert str(got.value) == "the name BPDU guard by hand is taken; choose another name"
    S.share(mine["key"], network=NET, to=True, **WHO)
    with pytest.raises(S.Refused, match=f"a plan {mine['key']} is saved already"):
        S.new_fix(AWAY, name="BPDU guard by hand", words="", match=dict(MATCH), fills=FILLS,
                  template=template, **WHO)
