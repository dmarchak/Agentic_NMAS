"""C7: scripts/nmas-settings-diff classes each stored value against DEFAULTS' own git history.

The 2026-09-23 reseed wrote every default into the settings file, so a default that has
moved since never arrives and its frozen value reads as somebody's choice. The tool reads
the schema at each commit of its history (parsed, never run) and says of a value: current,
an old default (frozen there or chosen equal to it, which history cannot tell apart), or
chosen. On a throwaway git repository holding three revisions of a schema.
"""
import importlib.util
import os
import subprocess
from importlib.machinery import SourceFileLoader

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _tool():
    path = os.path.join(ROOT, "scripts", "nmas-settings-diff")
    spec = importlib.util.spec_from_file_location("sdiff_c7", path,
                                                  loader=SourceFileLoader("sdiff_c7", path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


REVISIONS = [
    ("2026-09-20", 'SCHEMA_VERSION = 3\nDEFAULTS: dict = {\n    "settings_schema_version": '
                   'SCHEMA_VERSION,\n    "poll_seconds": 60,\n    "label": "old",\n}\n'),
    ("2026-09-25", 'DEFAULTS: dict = {\n    "poll_seconds": 90,\n    "label": "old",\n}\n'),
    ("2026-10-02", 'DEFAULTS: dict = {\n    "poll_seconds": 120,\n    "label": "new",\n'
                   '    "added": True,\n}\n'),
]


@pytest.fixture
def history(tmp_path):
    repo = tmp_path / "repo"
    (repo / "modules").mkdir(parents=True)
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    for day, source in REVISIONS:
        (repo / "modules" / "settings_schema.py").write_text(source, encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
        stamp = f"{day}T12:00:00+00:00"
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", day], check=True,
                       env=dict(env, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp))
    return str(repo)


def test_each_key_s_past_defaults_with_their_dates(history):
    past = _tool().past_defaults(history)
    assert past["poll_seconds"] == [(60, "2026-09-20", "2026-09-20"),
                                    (90, "2026-09-25", "2026-09-25"),
                                    (120, "2026-10-02", "2026-10-02")]
    assert past["label"] == [("old", "2026-09-20", "2026-09-25"),
                             ("new", "2026-10-02", "2026-10-02")]
    assert past["added"] == [(True, "2026-10-02", "2026-10-02")]
    assert "settings_schema_version" not in past, "a name is not a literal: left out"


def test_a_value_is_current_an_old_default_or_chosen(history):
    tool = _tool()
    past = tool.past_defaults(history)
    assert tool.classify(120, 120, past["poll_seconds"]) == "current"
    said = tool.classify(90, 120, past["poll_seconds"])
    assert said.startswith("an old default (2026-09-25 to 2026-09-25)"), said
    assert "frozen at it, or chosen equal to it" in said
    assert tool.classify("old", "new", past["label"]).startswith(
        "an old default (2026-09-20 to 2026-09-25)")
    assert tool.classify(45, 120, past["poll_seconds"]) == "chosen"
    assert tool.classify(1, 2, None) == "chosen", "a key with no history"


def test_no_history_classes_nothing(tmp_path):
    """A copy without git history (or no git at all) gives no past defaults, and the tool
    says it cannot tell a frozen value from a chosen one rather than calling each chosen."""
    tool = _tool()
    assert tool.past_defaults(str(tmp_path)) == {}
    src = open(os.path.join(ROOT, "scripts", "nmas-settings-diff"), encoding="utf-8").read()
    assert "the schema's git history could not be read here" in src


def test_the_schema_is_parsed_never_run(history, tmp_path):
    """A revision whose module would do something when run is only parsed."""
    marker = tmp_path / "ran"
    source = (f"open({str(marker)!r}, 'w').write('x')\n"
              'DEFAULTS = {"poll_seconds": 5}\n')
    assert _tool()._literal_defaults(source) == {"poll_seconds": 5}
    assert not marker.exists()
