"""C4618: `get_setting` holds the settings file as last parsed, by the file's identity.

On the NMAS host at rest (2026-12-22, py-spy, 60 s at 50 Hz), reading and parsing the settings
file on every `get_setting` was 34 of 643 active samples. The held answer must be the file's
answer: a write in any process replaces the file (a new inode), so it is seen at once; a value
a caller changes is a copy; an unreadable file raises as before; a loader that is not the
file's own (a test's) is asked every time.
"""
import json
import os

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)


@pytest.fixture
def parsed(networks, monkeypatch):  # noqa: F811
    """Every parse of the settings file `config.load_user_settings` makes, counted."""
    from types import SimpleNamespace

    from modules import config

    seen = []
    monkeypatch.setattr(config, "json", SimpleNamespace(
        load=lambda fh: seen.append(1) or json.load(fh), loads=json.loads, dumps=json.dumps,
        dump=json.dump, JSONDecodeError=json.JSONDecodeError))
    return seen


class TestTheHeldRead:
    def test_a_second_read_parses_nothing_and_answers_the_same(self, parsed):
        from modules.settings_schema import get_setting

        first = get_setting("grafana_url")
        parsed.clear()
        assert get_setting("grafana_url") == first == "http://192.0.2.10:3000"
        assert get_setting("loki_url") == "http://192.0.2.10:3100"
        assert parsed == [], "the unchanged file was parsed again"

    def test_a_write_is_read_at_once(self, parsed):
        from modules.settings_schema import get_setting, write_settings

        assert get_setting("loki_url") == "http://192.0.2.10:3100"
        assert write_settings({"loki_url": "http://[2001:db8::10]:3100"},
                              actor="admin@example.com")["ok"]
        assert get_setting("loki_url") == "http://[2001:db8::10]:3100"

    def test_a_file_put_in_its_place_by_another_process_is_read_at_once(self, parsed):
        from modules import config
        from modules.settings_schema import get_setting

        assert get_setting("loki_url") == "http://192.0.2.10:3100"
        with open(config.USER_SETTINGS_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        data["loki_url"] = "http://192.0.2.11:3100"
        other = config.USER_SETTINGS_FILE + ".other"
        with open(other, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        # The same size and modification time as the file it replaces: only the inode moved.
        was = os.stat(config.USER_SETTINGS_FILE)
        assert os.stat(other).st_size == was.st_size
        os.utime(other, ns=(was.st_atime_ns, was.st_mtime_ns))
        os.replace(other, config.USER_SETTINGS_FILE)
        assert get_setting("loki_url") == "http://192.0.2.11:3100"

    def test_a_value_a_caller_changes_is_its_own_copy(self, parsed):
        from modules.settings_schema import get_setting, write_settings

        assert write_settings({"heal_kinds_auto": ["admin_down"]}, actor="admin@example.com")["ok"]
        got = get_setting("heal_kinds_auto")
        got.append("changed by a caller")
        assert get_setting("heal_kinds_auto") == ["admin_down"]

    def test_an_unreadable_file_raises_as_before_and_is_never_held(self, parsed):
        from modules import config
        from modules.config import SettingsUnreadable
        from modules.settings_schema import get_setting

        assert get_setting("loki_url") == "http://192.0.2.10:3100"
        with open(config.USER_SETTINGS_FILE + ".torn", "w", encoding="utf-8") as fh:
            fh.write('{"loki_url": ')
        os.replace(config.USER_SETTINGS_FILE + ".torn", config.USER_SETTINGS_FILE)
        for _ in range(2):
            with pytest.raises(SettingsUnreadable):
                get_setting("loki_url")

    def test_a_loader_that_is_not_the_files_own_is_asked_every_time(self, networks,  # noqa: F811
                                                                     monkeypatch):
        from modules import settings_schema as ss

        data = {"loki_url": "http://192.0.2.20:3100"}
        monkeypatch.setattr(ss, "load_user_settings", lambda: dict(data))
        assert ss.get_setting("loki_url") == "http://192.0.2.20:3100"
        data["loki_url"] = "http://192.0.2.21:3100"
        assert ss.get_setting("loki_url") == "http://192.0.2.21:3100"
