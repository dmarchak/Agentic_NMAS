"""A REAL browser for the tests that must click what ships (not a test
module). Headless Firefox driven through geckodriver's WebDriver HTTP API,
with no client library: a POST per command over loopback.

Why it exists (the operator, 2026-09-30): the Update button's first real run
did nothing. Its component read its attributes through `$el`, the button,
and disabled itself. Every test had built the pieces without clicking the
shipped button, and duktape cannot run Alpine. Where a browser is available
(the laptop), a test serves the real app on loopback, loads the real page,
and clicks. Where none is, the test SKIPS and says why, and the static wiring
rule in tests/test_update_button.py still runs. CI's runner HAS one (Firefox,
and a geckodriver outside any snap), so they run there: run #241's thread dump
showed this module's live server in a worker (2026-10-01). This file said CI
skipped them until then. The confined runner on the laptop skips them, since
snap Firefox cannot start in its namespace.

geckodriver is launched from its own binary, never through /snap/bin: a
snap-confined process cannot be stopped by the test that started it.
"""

import contextlib
import fcntl
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

from tests import home_guard

GECKODRIVER_CANDIDATES = ("/snap/firefox/current/usr/lib/firefox/geckodriver",)

#: `Browser.settled_place` (C3397): the place is settled when two reads this far apart agree.
PLACE_STEP_S = 0.1
#: Measured 2026-11-12 on the laptop's Firefox, /v2/update after tests/test_live_merge.py's own
#: steps (a fractional `scrollIntoView`): the place moved once, 1683 to 1682, 0.060 to 0.091 s
#: after the scroll over 16 runs with four browsers at once (0.062 to 0.079 s over three runs
#: alone), so the helper's confirming read lands by about 0.2 s; the bound is about 2.5x that.
PLACE_SETTLE_BOUND_S = 0.5
#: The session's watcher (C775): it leads the browser's process group and stops it when the
#: test process that started it ends, however it ends.
WATCHER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser_watch.py")
#: One Firefox starts at a time on this machine (C3380): two runs' browsers, or several
#: workers' in one run, starting together made one Firefox fail at `POST /session` ("Process
#: ... unexpectedly closed", once status 11, its own SIGSEGV), and the file passed alone. The
#: lock is held for the start only; sessions still run side by side. In the temporary folder,
#: never the person's home (tests/test_home_untouched.py).
START_LOCK = os.path.join(tempfile.gettempdir(), "nmas-browser-start.lock")
#: How long a start waits for another's: about 2.5 times one start's own bound
#: (`Browser.START_TIMEOUT_S`, 60 s), so a holder stuck at its own bound is waited out once.
START_WAIT_S = 150
#: One WebDriver BiDi command's answer (`Browser._bidi`: the connection, the command, its
#: answer). Measured 2027-01-02 on the laptop's Firefox 156, `browsingContext.setViewport`
#: on a new session: 0.017 to 0.229 s alone over three runs, 0.025 to 0.059 s with four
#: sessions at once; about 2.5 times the longest, rounded up.
BIDI_TIMEOUT_S = 0.6


@contextlib.contextmanager
def one_start(path: str = None, wait_s: float = None):
    """Hold the machine's one browser start (`START_LOCK`) for the block; a wait past
    *wait_s* raises, naming the lock and the wait, never starting beside another."""
    path = path or START_LOCK
    wait_s = START_WAIT_S if wait_s is None else wait_s
    with open(path, "a+", encoding="utf-8") as fh:
        deadline = time.monotonic() + wait_s
        while True:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise TimeoutError(
                        f"another browser's start held {path} for over {wait_s:g} s, so this "
                        "one did not start beside it (C3380)") from None
                time.sleep(0.1)
        yield                                     # closing the file releases the lock


def _geckodriver():
    for path in GECKODRIVER_CANDIDATES:
        if os.access(path, os.X_OK):
            return path
    found = shutil.which("geckodriver")
    if found and not found.startswith("/snap/bin/"):
        return found
    return ""


def _snap_firefox() -> bool:
    """Whether the `firefox` on PATH is the snap's (itself, or the shell wrapper that runs it)."""
    found = shutil.which("firefox") or ""
    real = os.path.realpath(found) if found else ""
    if real.startswith("/snap/"):
        return True
    try:
        with open(real, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return False
    return not head.startswith(b"\x7fELF") and b"/snap/bin/firefox" in head


def _profile_parent() -> str:
    """Where a session's own folder goes: the system's temporary directory, except for snap
    Firefox, whose private /tmp cannot see it (so the snap's common directory, in the home).
    C392: it was the home's whenever that directory EXISTED, whichever Firefox ran."""
    snap = os.path.expanduser("~/snap/firefox/common")
    return snap if _snap_firefox() and os.path.isdir(snap) else tempfile.gettempdir()


#: Folders a session could not remove (C392): the session-end guard names them.
LEFT_BEHIND = []


def remove_folder(path: str) -> bool:
    """Remove *path*, and say whether it is gone: an `ignore_errors` removal said nothing."""
    shutil.rmtree(path, ignore_errors=True)
    return not os.path.exists(path)


_PROBED = []


def required() -> bool:
    """Whether a browser that cannot start is a FAILURE here, never a skip:
    `NMAS_REQUIRE_BROWSER=1`, set on CI's browser shards and the gate's (C2412,
    C1169), as `NMAS_REQUIRE_PG=1` is for PostgreSQL. A runner whose Firefox
    stopped starting turned 80 browser tests into skips and stayed green (#1295)."""
    return os.environ.get("NMAS_REQUIRE_BROWSER") == "1"


def available() -> tuple:
    """``(True, "")`` or ``(False, why)``; where a browser is `required`, no
    browser fails the test asking, naming why, instead of returning False, so
    every caller's skip becomes a failure in one place."""
    ok, why = _probe()
    if not ok and required():
        import pytest
        pytest.fail(f"NMAS_REQUIRE_BROWSER=1 and no real browser starts here: {why}",
                    pytrace=False)
    return ok, why


def _probe() -> tuple:
    """``(True, "")`` or ``(False, why)``, measured once per run by STARTING a
    session: a browser that is installed and cannot start here is not
    available. Measured 2026-09-30: inside `scripts/nmas-test`'s loopback-only
    namespace, snap Firefox exits with status 1, so there these tests skip
    saying so, and run under plain `pytest` on the laptop."""
    if not _geckodriver():
        return False, "no geckodriver outside a snap wrapper on this machine"
    if not shutil.which("firefox"):
        return False, "no firefox on this machine"
    if not _PROBED:
        try:
            with Browser():
                pass
            _PROBED.append((True, ""))
        except Exception as exc:                        # noqa: BLE001
            detail = exc.read().decode(errors="replace")[:300] if hasattr(exc, "read") else str(exc)
            _PROBED.append((False, f"Firefox could not start in this runner: {detail}"))
    return _PROBED[0]


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class _WebSocket:
    """The least of RFC 6455 one WebDriver BiDi command needs (C4741): the client's handshake,
    masked text frames out, the server's unmasked frames in, a ping answered. The test
    interpreter has no websocket library, and BiDi is the only way to a viewport narrower than
    the window Firefox allows (`Browser(viewport=...)`)."""

    def __init__(self, url: str, timeout: float):
        import base64
        import urllib.parse

        u = urllib.parse.urlsplit(url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET {u.path or '/'} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\n"
                           "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
                          .encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise OSError(f"BiDi at {url} closed during its handshake")
            head += chunk
        status, self.buf = head.split(b"\r\n", 1)[0], head.split(b"\r\n\r\n", 1)[1]
        if status.split(b" ")[1:2] != [b"101"]:
            raise OSError(f"BiDi at {url} refused the handshake: {status.decode(errors='replace')}")

    def _frame(self, opcode: int, data: bytes) -> None:
        import struct

        n = len(data)
        head = bytes([0x80 | opcode])
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack("!H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack("!Q", n)
        mask = os.urandom(4)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def send(self, text: str) -> None:
        self._frame(0x1, text.encode())

    def _read(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise OSError("BiDi closed the connection")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self) -> str:
        """The next text message (a ping is answered and skipped; a close raises)."""
        import struct

        while True:
            b0, b1 = self._read(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._read(8))[0]
            mask = self._read(4) if b1 & 0x80 else b""
            data = self._read(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            opcode = b0 & 0x0F
            if opcode == 0x9:
                self._frame(0xA, data)
            elif opcode == 0x8:
                raise OSError("BiDi closed the connection")
            elif opcode == 0x1:
                return data.decode()

    def close(self) -> None:
        self.sock.close()


#: Every server this module serves now, so a test's teardown can wait for each one's requests.
_LIVE: list = []


class Served:
    """The Flask app served on loopback on a thread, for the browser.

    **It knows which requests it is handling** (CI #850): a server is shared by a module's
    tests, and a request the page sent before the test ended (a fetch the page makes on load)
    was still running when the test's patches were undone. It resolved the network's folder
    through the real `get_list_data_dir` and committed into the SHARED store, which the next
    test's store guard reported as its own. :func:`wait_for_requests` waits for them."""

    def __init__(self, app):
        from werkzeug.serving import make_server

        self.port = free_port()
        self._lock = threading.Lock()
        self._in_flight: dict = {}          # a request -> "METHOD /path"
        self._threads: dict = {}            # a request -> the thread handling it
        self._changed = time.monotonic()    # when a request last began or ended
        self.server = make_server("127.0.0.1", self.port, app, threaded=True,
                                  request_handler=self._handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def _handler(self):
        """werkzeug's request handler, recording each request for as long as werkzeug runs
        it (`run_wsgi`: the view, its body written, and however it ends). Not the body's
        `close()`: werkzeug 3.0.1 skips it when the client has gone (its drain of the socket
        raises first, `serving.py`), and a page left at once had gone."""
        from werkzeug.serving import WSGIRequestHandler

        served = self

        class Handler(WSGIRequestHandler):
            def run_wsgi(self):
                key = object()
                with served._lock:
                    served._in_flight[key] = f"{self.command} {self.path.split('?', 1)[0]}"
                    served._threads[key] = threading.get_ident()
                    served._changed = time.monotonic()
                try:
                    super().run_wsgi()
                finally:
                    with served._lock:
                        served._in_flight.pop(key, None)
                        served._threads.pop(key, None)
                        served._changed = time.monotonic()
        return Handler

    def in_flight(self) -> list:
        """The requests this server is handling now, as "METHOD /path"."""
        with self._lock:
            return sorted(self._in_flight.values())

    def wait_idle(self, deadline: float) -> None:
        """Return once no request has been in flight for :data:`QUIET_SECONDS`; raise,
        naming each one, if any is still running at *deadline* (`time.monotonic()`)."""
        import traceback

        while True:
            with self._lock:
                running = sorted(self._in_flight.values())
                where = [(self._in_flight[k], t) for k, t in self._threads.items()]
                quiet = time.monotonic() - self._changed
            if not running and quiet >= QUIET_SECONDS:
                return
            if time.monotonic() >= deadline:
                frames = sys._current_frames()
                stacks = "".join(f"\n--- {what}, where it is now ---\n"
                                 + "".join(traceback.format_stack(frames[t])[-12:])
                                 for what, t in where if t in frames)
                raise AssertionError(
                    f"the served app was still handling {running} {REQUESTS_SECONDS} s after "
                    "the test's page was left: its work would outlive the test's patches and "
                    "write where they no longer point (CI #850)" + stacks)
            time.sleep(0.02)

    def __enter__(self):
        count_socketio_handlers()
        self.thread.start()
        _LIVE.append(self)
        return self

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def __exit__(self, *exc):
        """Down for certain, and bounded (the operator, 2026-10-01: run #241
        timed out with this server's long-poll threads alive in a worker).
        The page's socket.io sessions are closed server-side first, so no
        request thread stays blocked in a long poll; then the server stops,
        its socket closes, and its thread is joined with a limit."""
        try:
            close_socketio_sessions()
        finally:
            if self in _LIVE:
                _LIVE.remove(self)
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=SHUTDOWN_SECONDS)


#: The teardown's bound: a server that does not stop within it is a leak the
#: session-end guard names.
SHUTDOWN_SECONDS = 5

#: How long a test's teardown waits for the requests its page left running: 2.5x the slowest
#: request any browser test's page made, 4.7 s (`GET /v2/monitoring/apply`, measured
#: 2026-10-16 over the four shards at once on the laptop, 8,530 requests), rounded up.
REQUESTS_SECONDS = 12
#: No request may begin within this long of the last one ending before the server counts as
#: idle: a request the page sent before it was left reaches the app one read and one parse
#: after its bytes arrive, far inside it.
QUIET_SECONDS = 0.2


#: The Socket.IO event handlers running now, each ``key -> (event, thread id)`` (C952): with
#: `async_handlers` each runs on a thread of its own, after the request that carried it has
#: ended, so the request wait alone does not cover it.
_HANDLERS: dict = {}
_HANDLERS_LOCK = threading.Lock()


def count_socketio_handlers(server=None) -> None:
    """Know each Socket.IO event handler while it runs: wrap the server's dispatch,
    `_handle_event_internal` (what `async_handlers` starts on a thread), once. *server*:
    default the app's (`app.socketio.server`) once the app is imported; a served app that is
    not it starts no handler of its."""
    if server is None:
        A = sys.modules.get("app")
        server = getattr(getattr(A, "socketio", None), "server", None)
    if server is None or getattr(server, "_nmas_handlers_counted", False):
        return
    inner = server._handle_event_internal

    def counted(srv, sid, eio_sid, data, namespace, id):   # noqa: A002 (socketio's name)
        key = object()
        with _HANDLERS_LOCK:
            _HANDLERS[key] = (str(data[0]) if data else "?", threading.get_ident())
        try:
            return inner(srv, sid, eio_sid, data, namespace, id)
        finally:
            with _HANDLERS_LOCK:
                _HANDLERS.pop(key, None)

    server._handle_event_internal = counted
    server._nmas_handlers_counted = True


def wait_for_handlers(deadline: float) -> None:
    """Return once no Socket.IO event handler is running; raise, naming each event and where
    its thread is, if any still runs at *deadline* (`time.monotonic()`) (C952)."""
    import traceback

    while True:
        with _HANDLERS_LOCK:
            running = list(_HANDLERS.values())
        if not running:
            return
        if time.monotonic() >= deadline:
            frames = sys._current_frames()
            stacks = "".join(f"\n--- the {event!r} handler, where it is now ---\n"
                             + "".join(traceback.format_stack(frames[t])[-12:])
                             for event, t in running if t in frames)
            raise AssertionError(
                f"Socket.IO event handler(s) {sorted(e for e, _t in running)} still running "
                f"{REQUESTS_SECONDS} s after the test's page was left: their work would "
                "outlive the test's patches (C952)" + stacks)
        time.sleep(0.02)


def wait_for_requests() -> None:
    """Wait until every served app has finished each request in flight (CI #850), and every
    Socket.IO event handler its pages started (C952). Called from
    :func:`close_socketio_sessions`, which every served page's teardown runs once the page
    is left, so the work a request or a handler does ends while the test's patches still
    hold."""
    deadline = time.monotonic() + REQUESTS_SECONDS
    for srv in list(_LIVE):
        srv.wait_idle(deadline)
    wait_for_handlers(deadline)


def close_socketio_sessions() -> int:
    """Disconnect every engine.io session the app's socket.io server holds,
    each long poll answered and ended, then wait for every request the served
    apps are still handling (:func:`wait_for_requests`). Returns how many
    sessions were closed."""
    closed = _close_socketio_sessions()
    wait_for_requests()
    return closed


def _close_socketio_sessions() -> int:
    try:
        import app as A
        eio = A.socketio.server.eio
    except Exception:                                   # noqa: BLE001
        return 0
    # NOT `eio.disconnect(sid)`: it waits for a client to drain the session's
    # queue, and once the page is gone there is none, so it blocks for ever
    # (measured 2026-10-01 building this teardown: the hang in miniature).
    # Closed without waiting, aborted: the long poll's request thread is woken
    # by the close's sentinel and returns. `wait`/`abort` exist in the host's
    # pinned 4.3.4 and in later releases alike.
    sockets = getattr(eio, "sockets", {}) or {}
    sids = list(sockets)
    for sid in sids:
        try:
            sockets[sid].close(wait=False, abort=True)
        except Exception:                               # noqa: BLE001
            pass
        sockets.pop(sid, None)
    return len(sids)


def stop_group(pgid: int, wait_s: float = 5.0) -> bool:
    """Stop every process left in the process group *pgid* (a session's geckodriver's, made
    for it with `start_new_session`): TERM, then KILL after *wait_s*. True when none is left.
    By the group this module made, never by a name (CLAUDE.md: identity, not pattern)."""
    import signal

    for sig, wait in ((signal.SIGTERM, wait_s), (signal.SIGKILL, wait_s)):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            return True
        deadline = time.time() + wait
        while time.time() < deadline:
            try:
                os.killpg(pgid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.05)
    return False


def phone(width: int, height: int = 1000):
    """The viewport a walk at *width* opens its `Browser` with: ``(width, height)`` below 480 px,
    a phone's, which Firefox's narrowest window (500 CSS px) cannot hold, so the page LOADS at
    the phone's width (C4741, C4743); None at a desktop's width, the window as the walk sizes
    it. Holding a 500 px page to a phone's width after it loaded measures whatever the page
    placed on load as placed for 500."""
    return (width, height) if width < 480 else None


class Browser:
    """One headless Firefox session; stopped on exit, geckodriver with it."""

    #: The new-session call's bound, the 60 s every call had (not re-measured here); a session
    #: not started in it is one that will not start, and its Firefox is stopped with its group
    #: (C521). A test lowers it to plant a session that never answers.
    START_TIMEOUT_S = 60
    #: Calls to any session's driver in this process: the test tiers (tests/conftest.py) call a
    #: test that made one a browser test, by what it did rather than by what its file imports
    #: (a module's browser is often started before its first test).
    calls = 0

    def __init__(self, prefs: dict = None, page_load: str = "normal", viewport: tuple = None):
        #: WebDriver's pageLoadStrategy: "none" returns from a navigation at once, so a test can
        #: act on a page before its deferred scripts have run (C399), as a person can.
        self.page_load = page_load
        """*prefs* are Firefox preferences for the session (a phone's pixel density is
        `{"layout.css.devPixelsPerPx": "2.0"}`). *viewport*, ``(width, height)`` in CSS
        pixels, is the page's viewport from the session's start, through WebDriver BiDi's
        `browsingContext.setViewport` (C4741): Firefox will not make a WINDOW narrower than
        500 px (measured 2027-01-02: asked for 390, the window and `innerWidth` were 500), so a
        phone's 390 px page is a viewport, never a window; it stands across navigations and
        window resizes."""
        self.viewport = tuple(viewport) if viewport else None
        #: The session's own BiDi port: geckodriver's default, 9222, is one port for every
        #: session on the machine, and two at once answered each other's handshakes (refused,
        #: or 404 for the other's session; measured 2027-01-02 with six at once).
        self.bidi_port = free_port() if self.viewport else None
        self.bidi_url = ""
        self.port = free_port()
        # The profile geckodriver writes must be readable by Firefox: snap
        # Firefox has a PRIVATE /tmp, so a profile in the host's /tmp is
        # invisible to it and it exits with status 1 (measured 2026-09-30).
        # The snap's own common directory is readable by both.
        self.tmp = tempfile.mkdtemp(prefix=home_guard.session_prefix("browser"),
                                    dir=_profile_parent())
        # C391: a download lands in this session's own folder, never the person's Downloads
        # (the export tests had saved 45 test records there). Not overridable by *prefs*.
        self.downloads = os.path.join(self.tmp, "downloads")
        os.mkdir(self.downloads)
        self.prefs = dict(prefs or {}, **{"browser.download.folderList": 2,
                                          "browser.download.dir": self.downloads,
                                          "browser.download.useDownloadDir": True})
        env = dict(os.environ, TMPDIR=self.tmp)
        if not _snap_firefox():
            # And nothing else of Firefox's in the person's home (its caches, its default
            # Downloads); the snap's own wrapper decides its HOME, so it is left alone.
            env.update(HOME=self.tmp, XDG_DOWNLOAD_DIR=self.downloads)
        # The browser on the REAL clock: under libfaketime (C353's survey, the suite with the
        # clock moved forward) Firefox does not start with the preload, and the survey asks
        # what the SERVER's code does at a later date. Nothing here otherwise.
        for key in [k for k in env if k == "LD_PRELOAD" or k.startswith("FAKETIME")]:
            env.pop(key)
        # Its own process group (C521): the Firefox it starts is in it, so stopping the group
        # stops that Firefox too, by identity. Terminating geckodriver alone orphaned a Firefox
        # whose session never answered (CI #473), and it kept writing into the folder.
        # The group's leader is tests/browser_watch.py (C775), which starts geckodriver and
        # stops the group when THIS process ends however it ends: a test process ended by a
        # SIGTERM, a SIGKILL or a lost xdist worker never ran __exit__, and its browser ran on
        # for days. `self.proc` is the watcher; the group is its pid.
        bidi = ["--websocket-port", str(self.bidi_port)] if self.bidi_port else []
        self.proc = subprocess.Popen(
            [sys.executable, WATCHER, str(os.getpid()), self.tmp, _geckodriver(), "--port",
             str(self.port)] + bidi, env=env, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True)
        self.session = ""

    def _call(self, method, path, body=None, timeout=60):
        Browser.calls += 1
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())["value"]
        except urllib.error.HTTPError as exc:
            # WebDriver answers every command error (a script's TypeError, a stale element, a
            # script timeout) as an HTTP error whose JSON names it; urllib's own message drops
            # that JSON, so a failure read only "HTTP Error 500" (C2127, wrongly taken as the
            # app's 500). The same type is raised, its body still readable, with the error named.
            body = exc.read()
            try:
                value = json.loads(body).get("value") or {}
            except ValueError:
                value = {}
            said = (f"{method} {path}: WebDriver {value.get('error') or 'error'}: "
                    f"{(value.get('message') or body[:300].decode(errors='replace')).strip()}")
            raise urllib.error.HTTPError(exc.url, exc.code, said, exc.headers,
                                         io.BytesIO(body)) from exc

    def __enter__(self):
        # C392: a session that cannot start (snap Firefox inside the confined suite, where
        # `available()` probes once per process) never reaches __exit__, so it stops its own
        # geckodriver and removes its folder here. It had not: 442 geckodriver processes
        # (2.9 GB) and 442 folders were left, one per confined test process since 2026-09-30.
        try:
            deadline = time.time() + 20
            while True:
                try:
                    self._call("GET", "/status", timeout=2)
                    break
                except OSError:
                    if time.time() > deadline:
                        raise
                    time.sleep(0.2)
            match = {"pageLoadStrategy": self.page_load,
                     "moz:firefoxOptions": {"args": ["-headless"], "prefs": self.prefs}}
            if self.viewport:
                match["webSocketUrl"] = True
            with one_start():
                got = self._call("POST", "/session", {"capabilities": {"alwaysMatch": match}},
                                 timeout=self.START_TIMEOUT_S)
            self.session = got["sessionId"]
            if self.viewport:
                self.bidi_url = (got.get("capabilities") or {}).get("webSocketUrl") or ""
                width, height = self.viewport
                self._bidi("browsingContext.setViewport", {
                    "context": self._call("GET", f"/session/{self.session}/window"),
                    "viewport": {"width": int(width), "height": int(height)}})
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def _bidi(self, method: str, params: dict) -> dict:
        """One WebDriver BiDi command on this session (C4741), over its own connection, closed
        after the answer: the command's result, or a raise naming the command and BiDi's
        error. The session asked for BiDi only when it was given a viewport."""
        if not self.bidi_url:
            raise RuntimeError(f"BiDi {method}: the session has no webSocketUrl (it is asked "
                               "for only with a viewport)")
        ws = _WebSocket(self.bidi_url, BIDI_TIMEOUT_S)
        try:
            ws.send(json.dumps({"id": 1, "method": method, "params": params}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == 1:
                    break
        finally:
            ws.close()
        if msg.get("type") != "success":
            raise RuntimeError(f"BiDi {method}: {msg.get('error')}: {msg.get('message')}")
        return msg.get("result") or {}

    def go(self, url: str) -> None:
        self._call("POST", f"/session/{self.session}/url", {"url": url})

    def js(self, script: str, *args):
        return self._call("POST", f"/session/{self.session}/execute/sync",
                          {"script": script, "args": list(args)})

    def wait_for(self, script: str, timeout: float = 10.0, *args, navigating: bool = False):
        """Poll *script* until it returns a truthy value; return it, or raise
        naming the script.

        *navigating*: the poll begins while a navigation started under page_load "none" is
        still replacing the document, so a script error from WebDriver (the script landed on
        the document being torn down) is read as not yet, and polled again until the
        deadline, whose failure names the last such error. C3020: five CI failures over about
        1,200 runs, each this file's first poll after `go`, each Firefox's
        NS_ERROR_OUT_OF_MEMORY from `evalInSandbox` on the document being replaced."""
        deadline = time.time() + timeout
        last_error = ""
        while True:
            try:
                value = self.js(script, *args)
            except urllib.error.HTTPError as exc:
                # C4668 (CI #2948): a script whose answer is an element (`a && b` returns b) is
                # answered stale when a live redraw replaced that element before WebDriver
                # read it back: the element it waits for was there and was redrawn, so it is
                # polled again, never a failure.
                stale = "WebDriver stale element reference" in str(exc)
                if not stale and (not navigating or "WebDriver javascript error" not in str(exc)):
                    raise
                value, last_error = None, str(exc)
            if value:
                return value
            if time.time() > deadline:
                said = f"; its last script error: {last_error}" if last_error else ""
                raise AssertionError(f"not true within {timeout} s: {script}{said}")
            time.sleep(0.1)

    def settled_place(self, bound: float = None) -> float:
        """The reader's place (`window.scrollY`) once it has stopped moving: two equal reads
        PLACE_STEP_S apart. Every test that holds a refresh keeps the reader's place reads
        its place before and after through this one helper (C3397), so neither read is taken
        while the browser is still settling a scroll, and a late move a refresh caused is
        waited for and caught, not missed. A place still moving at *bound* seconds FAILS,
        naming every read; it never returns a value it has not seen settle."""
        bound = PLACE_SETTLE_BOUND_S if bound is None else bound
        reads = [self.js("return window.scrollY")]
        deadline = time.monotonic() + bound
        while True:
            time.sleep(PLACE_STEP_S)
            reads.append(self.js("return window.scrollY"))
            if reads[-1] == reads[-2]:
                return reads[-1]
            if time.monotonic() > deadline:
                raise AssertionError(
                    f"the reader's place did not settle within {bound} s (two equal reads "
                    f"{PLACE_STEP_S} s apart): scrollY read {reads}")

    def click(self, css: str) -> None:
        """A real click through WebDriver: the element must be visible and
        enabled, which is exactly what the first run's button was not."""
        el = self._call("POST", f"/session/{self.session}/element",
                        {"using": "css selector", "value": css})
        key = next(iter(el.values()))
        self._call("POST", f"/session/{self.session}/element/{key}/click", {})

    def type(self, css: str, text: str, pause: float = 0.0) -> None:
        """Real key events into the element, one character at a time, as a person types
        (WebDriver's element send-keys), each *pause* seconds apart. A paste is one event; a
        bug that only typing shows (a redraw stealing focus mid-word) needs this."""
        el = self._call("POST", f"/session/{self.session}/element",
                        {"using": "css selector", "value": css})
        key = next(iter(el.values()))
        for ch in text:
            self._call("POST", f"/session/{self.session}/element/{key}/value", {"text": ch})
            if pause:
                time.sleep(pause)

    def screenshot(self, path: str) -> None:
        import base64

        png = self._call("GET", f"/session/{self.session}/screenshot")
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(png))

    def __exit__(self, *exc):
        try:
            if self.session:
                self._call("DELETE", f"/session/{self.session}", timeout=20)
        finally:
            # The group, not the watcher alone: geckodriver and Firefox get the SIGTERM, the
            # watcher (which ignores it) sees geckodriver end, sweeps the rest and exits.
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            stop_group(self.proc.pid)
            if not remove_folder(self.tmp):
                LEFT_BEHIND.append(self.tmp)
