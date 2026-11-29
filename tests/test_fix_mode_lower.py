"""C4385 (the operator's walk of 2026-11-29, step 8): once a fix was set Automatic, no control set
it back. "Every fix's How it runs offers all three modes whatever it is now: Automatic, Dry run,
Manual only. Lowering (Automatic → Dry run or Manual) is one press, no confirm, recorded with who
and when. Raising to Automatic keeps its stated-risk confirm."

`saved_plans.lower` (Dry run or Manual only, from any mode), its route `fixes_v2.mode`, and How
it runs drawing each mode the fix is not in. The store through tests/test_saved_plans.py's
`store` fixture (the test's own data folder).

Each test holds one purpose: Automatic to Dry run, and to Manual only, each one press recorded
with who and when; between Dry run and Manual only both ways; leaving Automatic drops its
promotion and its accepted risk, so raising again states the risk again; the mode it is in
already, Dry run with no match, another network's fix, the AI, and a person without the right
are refused, nothing changed; How it runs offers every mode the fix is not in, and its press
changes the mode and draws it in place.
"""
import pytest

from modules import identity
from modules.nsot import saved_plans as S
from tests.test_saved_plans import MATCH, NET, OTHER, PERSON, WHO, script, store  # noqa: F401

#: A match that names no port role: any port, whose Automatic carries a risk to accept (C4366).
ANY_PORT = {k: v for k, v in MATCH.items() if k != "port_role"}


def stored(key: str) -> dict:
    return S.read()["plans"][key]


class TestLowering:
    @pytest.mark.parametrize("to, how, action, words", [
        ("dry_run", "matched", "dry_run", "set Dry run from Automatic"),
        (S.MANUAL, "manual", "made_manual", "set Manual only from Automatic"),
    ])
    def test_automatic_is_lowered_by_one_press_recorded_with_who_and_when(
            self, store, to, how, action, words):
        e = script(store)
        assert S.how_of(stored(e["key"])) == "automatic", "the premise: it is Automatic"
        got = S.lower(e["key"], to=to, network=NET, **WHO)
        raw = stored(e["key"])
        assert S.how_of(raw) == how and got["how"] == how
        assert raw["lowered_by"] == PERSON and raw["lowered_at"]
        last = raw["changes"][-1]
        assert (last["action"], last["by"], last["words"]) == (action, PERSON, words), last
        assert last["at"] == raw["lowered_at"]
        assert "promoted_by" not in raw and "digest" not in raw

    def test_dry_run_and_manual_only_are_set_both_ways(self, store):
        e = script(store, dry_run=True)
        assert S.how_of(stored(e["key"])) == "matched"
        S.lower(e["key"], to=S.MANUAL, network=NET, **WHO)
        assert S.how_of(stored(e["key"])) == "manual"
        S.lower(e["key"], to="dry_run", network=NET, **WHO)
        assert S.how_of(stored(e["key"])) == "matched"
        assert [c["action"] for c in stored(e["key"])["changes"]][-2:] == [
            "made_manual", "dry_run"]

    def test_raising_again_states_the_risk_again(self, store):
        """An any-port fix made Automatic accepting its risk, lowered, is raised again only by
        a press that accepts the risk again (`promote`'s *accepted*): the acceptance does not
        survive the lowering."""
        e = script(store, match=ANY_PORT)
        key = e["key"]
        assert S.automatic_risk(stored(key)), "the premise: any port carries a risk"
        S.promote(key, network=NET, accepted=S.risk_digest(dict(stored(key), key=key)), **WHO)
        assert S.how_of(stored(key)) == "automatic" and stored(key)["risk_accepted"]
        S.lower(key, to=S.MANUAL, network=NET, **WHO)
        assert "risk_accepted" not in stored(key)
        with pytest.raises(S.Refused) as got:
            S.promote(key, network=NET, **WHO)
        assert "accepted none" in str(got.value), got.value
        S.promote(key, network=NET, accepted=S.risk_digest(dict(stored(key), key=key)), **WHO)
        assert S.how_of(stored(key)) == "automatic"


class TestRefused:
    def test_the_mode_it_is_in_already(self, store):
        e = script(store, dry_run=True)
        before = stored(e["key"])
        with pytest.raises(S.Refused) as got:
            S.lower(e["key"], to="dry_run", network=NET, **WHO)
        assert "is in Dry run already" in str(got.value)
        assert stored(e["key"]) == before

    def test_dry_run_for_a_fix_with_no_match(self, store):
        e = script(store)
        doc = S.read()
        S._update(lambda d: d["plans"][e["key"]].update(match={}, mode=None))
        assert doc  # the store was read before the change
        with pytest.raises(S.Refused) as got:
            S.lower(e["key"], to="dry_run", network=NET, **WHO)
        assert "matches no problem" in str(got.value)

    def test_another_networks_fix(self, store):
        e = script(store)
        with pytest.raises(S.Refused) as got:
            S.lower(e["key"], to=S.MANUAL, network="Other", **WHO)
        assert "not of Other" in str(got.value)
        assert S.how_of(stored(e["key"])) == "automatic"

    def test_automatic_is_never_set_by_it(self, store):
        e = script(store, dry_run=True)
        with pytest.raises(S.Refused) as got:
            S.lower(e["key"], to="auto", network=NET, **WHO)
        assert "Set Automatic…'s" in str(got.value)
        assert S.how_of(stored(e["key"])) == "matched"

    def test_a_person_without_the_self_healing_right(self, store):
        e = script(store)
        store["rights"].update(self_healing=[OTHER])
        with pytest.raises(S.Refused):
            S.lower(e["key"], to=S.MANUAL, network=NET, **WHO)
        assert S.how_of(stored(e["key"])) == "automatic"

    def test_nobody_but_a_person(self, store):
        e = script(store)
        with pytest.raises(S.Refused) as got:
            S.lower(e["key"], to=S.MANUAL, network=NET, actor="mercury",
                    actor_verified="", person=False)
        assert S.how_of(stored(e["key"])) == "automatic", got.value


class TestHowItRuns:
    def test_it_offers_every_mode_the_fix_is_not_in(self, store):
        from modules import fix_page
        e = script(store)
        got = fix_page.mode_form(NET, e["key"], WHO)
        assert [m["to"] for m in got["offer"]] == ["dry_run", S.MANUAL] and got["right"] == ""
        S.lower(e["key"], to=S.MANUAL, network=NET, **WHO)
        assert [m["to"] for m in fix_page.mode_form(NET, e["key"], WHO)["offer"]] == ["dry_run"]
        with identity.as_ai("assistant"):
            assert fix_page.mode_form(NET, e["key"], WHO)["right"]

    def test_its_press_lowers_it_and_draws_it_in_place(self, store, monkeypatch):
        """The fold's one-press button posts the mode; the answer is the fold drawn again, the
        mode marked "(this fix)" and the other two offered."""
        import app as APP
        from modules import fix_page
        e = script(store)
        monkeypatch.setattr(identity, "pressing", lambda: dict(WHO))
        with APP.app.test_request_context(f"/v2/fixes/{e['key']}/mode?list={NET}",
                                          method="POST", data={"to": "manual"}):
            from routes import fixes_v2
            resp = fixes_v2.mode.__wrapped__(e["key"]) if hasattr(fixes_v2.mode, "__wrapped__") \
                else fixes_v2.mode(e["key"])
        html = resp.get_data(as_text=True)
        assert resp.status_code == 200, html
        assert "Set Manual only:" in html
        assert "Manual only (this fix)" in html
        assert 'data-mode-to="dry_run"' in html and 'data-mode-to="manual"' not in html
        assert S.how_of(stored(e["key"])) == "manual"
        assert fix_page.page(NET, e["key"])["how"] == "manual"
