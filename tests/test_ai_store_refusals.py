"""The AI's never-list held at the stores, not only at the routes (C3766; `identity.AI_NEVER`):
a change to a notification team, a template's approval or a person's display name, made as
the AI (the actor named ``ai:<feature>``, or the identity acting now inside `identity.as_ai`),
is refused by the store's own write path, naming what it would have changed and the AI's
role, before anything is written; a person's change still goes through.

The settings writers' own refusal (`settings_schema.write_settings`, `list_settings`) is
tests/test_fixit_admitted_steps.py's; the credential store's is not here yet (C3766 left).
"""

import os

import pytest

from modules import identity
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)
from tests.test_template_approval import _devices, repo  # noqa: F401 (the fixture)

AI = "ai:assistant"
PERSON = "alex@example.invalid"


def _said(exc_or_result):
    text = str(exc_or_result.get("error") if isinstance(exc_or_result, dict)
               else exc_or_result)
    assert text.startswith(f"Refused: {AI} may not change "), text
    assert "the engineer role" in text, text
    return text


def _bytes(path):
    if not os.path.exists(path):
        return None
    with open(path, "rb") as fh:
        return fh.read()


class TestNotificationTeams:
    def _store(self):
        from modules import config
        return os.path.join(config.DATA_DIR, "notify_teams.json")

    def test_each_change_as_the_ai_is_refused_with_nothing_written(self, networks):  # noqa: F811
        from modules.notify import teams
        team = teams.add_team("Default on-call", by=PERSON)["team"]
        dest = teams.add_email(team, "oncall@example.invalid", by=PERSON)["destination"]
        before = _bytes(self._store())
        tries = {
            "add_team": lambda by: teams.add_team("Another", by=by),
            "add_email": lambda by: teams.add_email(team, "x@example.invalid", by=by),
            "add_webhook": lambda by: teams.add_webhook(
                team, "https://hooks.example.invalid/a", "s" * 20, by=by),
            "edit_webhook": lambda by: teams.edit_webhook(team, dest, by=by, name="x"),
            "remove_destination": lambda by: teams.remove_destination(team, dest, by=by),
            "set_enabled": lambda by: teams.set_enabled(team, dest, False, by=by),
            "issue_code": lambda by: teams.issue_code(team, dest, by=by),
            "confirm_code": lambda by: teams.confirm_code(team, dest, "123456", by=by),
        }
        for name, change in tries.items():
            with pytest.raises(teams.Refused) as said:
                change(AI)
            assert "team" in _said(said.value), name
            # The identity acting now is the AI's, the actor named a person's: refused too.
            with identity.as_ai("assistant"), pytest.raises(teams.Refused) as said:
                change(PERSON)
            assert "may not change" in str(said.value), name
            assert _bytes(self._store()) == before, f"{name} wrote the store"

    def test_a_webhook_s_secret_never_reaches_the_credential_store(self, networks,  # noqa: F811
                                                                   monkeypatch):
        from modules import credentials
        from modules.notify import teams
        team = teams.add_team("Default on-call", by=PERSON)["team"]
        stored = []
        monkeypatch.setattr(credentials, "set_notify_secret",
                            lambda ref, value: stored.append(ref))
        with pytest.raises(teams.Refused):
            teams.add_webhook(team, "https://hooks.example.invalid/a", "s" * 20, by=AI)
        assert stored == []

    def test_a_person_s_change_goes_through(self, networks):  # noqa: F811
        from modules.notify import teams
        team = teams.add_team("Default on-call", by=PERSON)["team"]
        assert teams.add_email(team, "oncall@example.invalid", by=PERSON)["ok"]
        assert teams.read()["teams"][team]["name"] == "Default on-call"


class TestTemplateApproval:
    def test_approve_and_revoke_as_the_ai_are_refused_with_nothing_written(self, repo):  # noqa: F811
        from modules.nsot import approval
        path = os.path.join(repo, "templates", ".approvals.json")
        before = _bytes(path)
        got = approval.approve(repo, "cisco_ios/base.j2", _devices(["s1"]), actor=AI)
        assert got["ok"] is False and "cisco_ios/base.j2" in _said(got)
        with identity.as_ai("assistant"):
            got = approval.approve(repo, "cisco_ios/base.j2", _devices(["s1"]), actor=PERSON)
        assert got["ok"] is False and "may not change" in got["error"]
        got = approval.revoke(repo, "cisco_ios/base.j2", "the AI's reason", actor=AI)
        assert got["ok"] is False and "cisco_ios/base.j2" in _said(got)
        assert _bytes(path) == before

    def test_a_person_s_approval_goes_through(self, repo):  # noqa: F811
        from modules.nsot import approval
        got = approval.approve(repo, "cisco_ios/base.j2", _devices(["s1"]), actor=PERSON)
        assert got["ok"], got.get("error")
        assert approval._load(repo)["cisco_ios/base.j2"]["actor"] == PERSON


class TestDisplayNames:
    def _store(self, networks):  # noqa: F811
        return str(networks["dir"] / "display_names.json")

    def test_a_name_set_as_the_ai_is_refused_with_nothing_written(self, networks):  # noqa: F811
        from modules import display_names
        before = _bytes(self._store(networks))
        with pytest.raises(display_names.Refused) as said:
            display_names.set_name(PERSON, "Alex", by=AI, actor_verified="none", admin=True)
        assert "display name" in _said(said.value)
        with identity.as_ai("assistant"), pytest.raises(display_names.Refused) as said:
            display_names.set_name(PERSON, "Alex", by=PERSON, actor_verified="access")
        assert "may not change" in str(said.value)
        assert _bytes(self._store(networks)) == before

    def test_a_person_s_own_name_goes_through(self, networks):  # noqa: F811
        from modules import display_names
        got = display_names.set_name(PERSON, "Alex", by=PERSON, actor_verified="access")
        assert got["shown"] == "Alex" and not got["nothing"]
