"""C2512: one switch, `ask_github`, stops every reader that asks GitHub.

On a network where an attempt to reach a public host is itself an incident, four readers asked
GitHub every few minutes with nothing to stop them. The switch is on by default, as every
release before it. Off: no such reader is run, its last answer is never drawn as today's, and
every place that draws it says it is turned off and where to turn it on.
"""

import importlib
import json
import time

import pytest

from modules import attention as A
from modules import reader_job as R
from modules.settings_schema import DEFAULTS, get_setting, write_settings
from tests.test_installation_settings import _card_save, _get, _kcard
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

#: The readers that ask GitHub, by the property (`optional_outside`), from the product.
OUTSIDE = [r for r in (getattr(importlib.import_module(m), "READER", None)
                       for m in R.DECLARED_MODULES)
           if isinstance(r, R.Reader) and r.optional_outside]


def _reader(read, optional=True):
    return R.Reader(name="t-outside", what="a test reader", endpoints=("api/test",),
                    interval_seconds=60, interval_basis="the test's own choice", read=read,
                    invalidates=("logs",), remedy="check it", optional_outside=optional)


@pytest.fixture
def switch(networks):  # noqa: F811
    yield lambda on: write_settings({R.OUTSIDE_SETTING: on}, actor="test")
    R.unregister("t-outside")


def test_it_is_on_by_default(networks):  # noqa: F811
    assert DEFAULTS[R.OUTSIDE_SETTING] is True and len(OUTSIDE) >= 4
    assert [R.outside_off(r.name) for r in OUTSIDE] == [""] * len(OUTSIDE)


class TestOff:
    def test_nothing_is_asked_and_the_last_answer_is_kept(self, switch):
        asked = []
        r = R.register(_reader(lambda: asked.append(1) or {"n": len(asked)}))
        R.run_once(r)
        switch(False)
        doc = R.run_once(r)
        assert asked == [1], "its read was not called"
        assert doc["last_good"]["value"] == {"n": 1}, "what it last stored stands"
        assert doc["last_attempt"]["ok"] is False
        assert "turned off in Settings" in doc["last_attempt"]["error"]
        got = R.read_cached(r.name)
        assert got["state"] == "absent" and got["doc"] is None and got["why"] == R.OUTSIDE_OFF
        switch(True)
        assert R.read_cached(r.name)["doc"]["last_good"]["value"] == {"n": 1}
        R.run_once(r)
        assert asked == [1, 1]

    def test_a_reader_of_anything_else_still_reads(self, switch):
        r = R.register(_reader(lambda: {"n": 1}, optional=False))
        switch(False)
        assert R.run_once(r)["last_attempt"]["ok"] is True
        assert R.read_cached(r.name)["state"] == "ok"

    def test_job_health_says_it_is_turned_off_never_stopped(self, switch):
        """Its last read is two days old: still turned off, not a reader that has stopped."""
        r = R.register(_reader(lambda: {"n": 1}))
        R.run_once(r, clock=lambda: time.time() - 2 * 86400)
        (before,) = R.health_rows(population=[r])
        switch(False)
        (job,) = R.health_rows(population=[r])
        assert before["state"] == "stale", "the planted case: on, it has stopped"
        assert job["state"] == "not_asked" and "turned off in Settings" in job["headline"]
        assert "last answered 20" in job["headline"]
        assert A.job_health_source(health=lambda: {"jobs": [job]})["rows"] == []

    def test_each_source_that_draws_one_is_marked_and_raises_no_row(self, switch):
        assert sorted(A.OUTSIDE_SOURCES.values()) == sorted(r.name for r in OUTSIDE)
        for r in OUTSIDE:
            R.register(r) if r not in R.readers() else None
        switch(False)
        for read in (A.ci_source, A.pushed_source, A.ci_agreement_source,
                     A.scheduled_jobs_source):
            got = read()
            assert got["marked"] == R.OUTSIDE_MARK and got["rows"] == [], read.__name__
            assert got["checked"] == R.OUTSIDE_OFF

    def test_a_settings_file_that_cannot_be_read_holds_it(self, switch, monkeypatch):
        from modules import settings_schema

        r = R.register(_reader(lambda: {"n": 1}))

        def unreadable(*_a, **_k):
            raise OSError("unreadable")
        monkeypatch.setattr(settings_schema, "get_setting", unreadable)
        assert "could not be read from the settings (OSError)" in R.outside_off(r.name)


class TestTheScreens:
    def test_the_card_turns_it_off_records_it_and_tells_the_readers(self, networks,  # noqa: F811
                                                                    monkeypatch):
        told = []
        monkeypatch.setattr(R, "ask_outside_again", lambda by: told.append(by))
        _r, page = _get(networks, "/v2/settings/installation")
        assert 'name="ask_github"' in _kcard(page, "outside")
        _r, html = _card_save(networks, "outside", {})
        assert get_setting("ask_github") is False and len(told) == 1
        assert "Ask GitHub on → off" in _kcard(html, "outside")
        _card_save(networks, "outside", {})
        assert len(told) == 1, "nothing changed, so nothing is told"
        _card_save(networks, "outside", {"ask_github": "on"})
        assert get_setting("ask_github") is True and len(told) == 2

    def test_update_says_so_in_place_of_check_again_and_refuses_the_press(self, networks):  # noqa: F811
        write_settings({"ask_github": False}, actor="test")
        _r, page = _get(networks, "/v2/update")
        assert "data-outside-off" in page and "Check again</button>" not in page
        assert "/v2/settings/installation#card-outside" in page
        r = networks["client"].post("/update/check")
        assert r.status_code == 409 and json.loads(r.data)["error"] == R.OUTSIDE_OFF

    def test_run_the_check_again_refuses_naming_it(self, networks):  # noqa: F811
        from modules import recheck

        write_settings({"ask_github": False}, actor="test")
        got = recheck.ask("ci-verdict", "someone")
        assert got["refused"] == "turned_off" and got["reason"] == R.OUTSIDE_OFF


def test_the_readers_run_once_each_when_the_switch_is_saved(switch, monkeypatch):
    """Only the ones that ask outside, and only where the readers run."""
    ran = []
    R.register(_reader(lambda: {}))
    monkeypatch.setattr(R, "running", lambda name: name == "t-outside")
    monkeypatch.setattr(R, "request_run", lambda r, by, announce=None: ran.append((r.name, by)))
    assert R.ask_outside_again("someone") == ["t-outside"] and ran == [("t-outside", "someone")]
