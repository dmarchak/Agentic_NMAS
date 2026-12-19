"""The AI's never-list held at the stores, not only at the routes (C3766; `identity.AI_NEVER`):
a change to a notification team, a template's approval, a person's display name or the
credential store, made as the AI (the actor named ``ai:<feature>``, or the identity acting
now inside `identity.as_ai`), is refused by the store's own write path, naming what it would
have changed and the AI's role, before anything is written; a person's change still goes
through.

The settings writers' own refusal (`settings_schema.write_settings`, `list_settings`) is
tests/test_fixit_admitted_steps.py's.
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


class TestCredentialStore:
    """`credentials._save`, the one write path every credential writer passes through (the
    irreversible tier's; its hand check in docs/TIER_HAND_CHECK.md, 2026-12-19)."""

    SECRET = "Plain-Value-7a1c"

    @pytest.fixture
    def store(self, tmp_path, monkeypatch):
        from modules import credentials
        path = tmp_path / "credential_profiles.json"
        monkeypatch.setattr(credentials, "_FILE", str(path))
        credentials.save_profile("default", "admin", self.SECRET)
        credentials.set_device_override("192.0.2.10", "admin", self.SECRET)
        return path

    def test_every_writer_as_the_ai_is_refused_with_nothing_written(self, store, caplog):
        from modules import credentials
        before = _bytes(str(store))
        tries = {
            "save_profile": (lambda: credentials.save_profile("other", "u", self.SECRET),
                             "(profiles: +other)"),
            "delete_profile": (lambda: credentials.delete_profile("default"),
                               "(profiles: -default)"),
            "set_device_override": (lambda: credentials.set_device_override(
                "192.0.2.11", "u", self.SECRET), "(device_overrides: +192.0.2.11)"),
            "clear_device_override": (lambda: credentials.clear_device_override("192.0.2.10"),
                                      "(device_overrides: -192.0.2.10)"),
            "set_template_secret": (lambda: credentials.set_template_secret(
                credentials.template_secret_key("lab", "edge1", "enable"), self.SECRET,
                list_name="lab"), "(template_secrets: +"),
            "set_notify_secret": (lambda: credentials.set_notify_secret(
                "relay", self.SECRET), "the credential store ("),
        }
        for name, (change, names) in tries.items():
            with identity.as_ai("assistant"), \
                    pytest.raises(credentials.RefusedForTheAI) as said:
                change()
            text = _said(said.value)
            assert text.startswith(f"Refused: {AI} may not change the credential store ("), name
            assert names in text, (name, text)
            assert self.SECRET not in text, name
            assert _bytes(str(store)) == before, f"{name} wrote the store"
        assert self.SECRET not in caplog.text

    def test_a_person_s_write_goes_through(self, store):
        from modules import credentials
        credentials.save_profile("other", "u", self.SECRET)
        assert "other" in {p["name"] for p in credentials.list_profiles()}
