"""A WebDriver command's error is named, never only "HTTP Error 500" (C2127).

geckodriver answers every failed command (a script's TypeError, a stale element, a script
timeout) as an HTTP error whose JSON body names it; `tests/browser.Browser._call` used to let
urllib's bare "HTTP Error 500: Internal Server Error" through, so a flaky browser test's failure
in CI could not be told from the app's own 500 and was read as one. Here a script that throws in
a real Firefox must fail with WebDriver's error kind and the script's message in the exception,
still an `urllib.error.HTTPError` whose body reads (tests/test_credentials_v2.py reads it).
"""
import json
import urllib.error

import pytest

from tests import browser


def test_a_script_error_is_named_with_webdrivers_error_and_message():
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    with browser.Browser() as b:
        try:
            b.go("about:blank")
            with pytest.raises(urllib.error.HTTPError) as caught:
                b.js("return document.querySelector('#no-such-row').querySelector('.pack');")
            said = str(caught.value)
            assert "WebDriver javascript error" in said, said
            assert "null" in said or "TypeError" in said, said
            assert "/execute/sync" in said, said
            body = json.loads(caught.value.read())
            assert body["value"]["error"] == "javascript error"
        finally:
            b.go("about:blank")


class TestAWaitDuringANavigation:
    """C3020: a poll that begins while a navigation replaces the document may land on the one
    torn down, and Firefox answers it with a script error; `wait_for(navigating=True)` reads
    that as not yet, and any other wait still fails on it at once."""

    def _browser(self, answers):
        b = browser.Browser.__new__(browser.Browser)
        b.session, b.sent = "s", []

        def js(script, *args):
            b.sent.append(script)
            got = answers.pop(0)
            if isinstance(got, Exception):
                raise got
            return got
        b.js = js
        return b

    @staticmethod
    def _script_error(kind="javascript error"):
        import io
        return urllib.error.HTTPError(
            "u", 500, f"POST /session/s/execute/sync: WebDriver {kind}: [Exception... "
            "\"Component returned failure code: 0x8007000e (NS_ERROR_OUT_OF_MEMORY)\"",
            {}, io.BytesIO(b"{}"))

    def test_a_script_error_while_navigating_is_polled_again(self):
        b = self._browser([self._script_error(), self._script_error(), None, "here"])
        assert b.wait_for("return 1", 5, navigating=True) == "here"
        assert len(b.sent) == 4

    def test_any_other_wait_fails_on_the_script_error_at_once(self):
        b = self._browser([self._script_error(), "here"])
        with pytest.raises(urllib.error.HTTPError, match="NS_ERROR_OUT_OF_MEMORY"):
            b.wait_for("return 1", 5)
        assert len(b.sent) == 1

    def test_another_webdriver_error_while_navigating_still_fails(self):
        b = self._browser([self._script_error("no such window"), "here"])
        with pytest.raises(urllib.error.HTTPError, match="no such window"):
            b.wait_for("return 1", 5, navigating=True)

    def test_c4668_an_element_answered_stale_is_polled_again(self):
        """C4668 (CI #2948): `return a && b` answers the element b; redrawn live before
        WebDriver read it back, it is answered stale. Any wait polls again, never fails."""
        stale = urllib.error.HTTPError(
            "u", 404, "POST /session/s/execute/sync: WebDriver stale element reference: The "
            "element <span class=\"ai-chip ai-neutral\"> is no longer attached to the DOM",
            {}, None)
        b = self._browser([stale, stale, "here"])
        assert b.wait_for("return 1", 5) == "here"
        assert len(b.sent) == 3
        b = self._browser([stale for _ in range(200)])
        with pytest.raises(AssertionError, match="its last script error: .*stale element"):
            b.wait_for("return 1", 0.3)

    def test_a_navigation_that_never_lands_names_its_last_script_error(self):
        b = self._browser([self._script_error() for _ in range(200)])
        with pytest.raises(AssertionError, match="its last script error: .*OUT_OF_MEMORY"):
            b.wait_for("return 1", 0.3, navigating=True)


class TestOneBrowserStartsAtATime:
    """C3380: two Firefoxes starting together made one fail at `POST /session`; a start holds
    the machine's one start lock (`browser.one_start`), sessions still side by side."""

    def test_two_starts_never_overlap(self, tmp_path):
        import threading
        import time

        lock, spans = str(tmp_path / "start.lock"), []

        def start():
            with browser.one_start(lock, wait_s=10):
                began = time.monotonic()
                time.sleep(0.2)
                spans.append((began, time.monotonic()))

        threads = [threading.Thread(target=start) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(15)
        spans.sort()
        assert len(spans) == 3, spans
        assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), spans

    def test_a_start_held_past_the_wait_refuses_naming_the_lock(self, tmp_path):
        lock = str(tmp_path / "start.lock")
        with browser.one_start(lock, wait_s=1):
            with pytest.raises(TimeoutError, match="start.lock for over 0.3 s"):
                with browser.one_start(lock, wait_s=0.3):
                    pass

    def test_the_session_is_started_holding_it(self):
        import ast
        import inspect
        import textwrap

        tree = ast.parse(textwrap.dedent(inspect.getsource(browser.Browser.__enter__)))
        held = [w for w in ast.walk(tree) if isinstance(w, ast.With)
                and any(isinstance(i.context_expr, ast.Call)
                        and getattr(i.context_expr.func, "id", "") == "one_start"
                        for i in w.items)]
        assert held, "Browser.__enter__ starts its session outside one_start"
        posts = [c for w in held for c in ast.walk(w) if isinstance(c, ast.Constant)
                 and c.value == "/session"]
        assert posts, "the POST /session is not inside one_start"

    def test_the_lock_is_outside_the_person_s_home(self):
        import os
        assert not browser.START_LOCK.startswith(os.path.expanduser("~") + os.sep)
