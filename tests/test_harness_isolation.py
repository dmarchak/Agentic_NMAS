"""Register C32 and C36: the suite never touches the live store, and importing
the program starts nothing.

Found 2026-09-26 by running the suite from a pristine checkout for the first
time: 5 failed and 19 errored, all passing here, because this checkout's
`data/` residue and settings file were doing work the tests should have done.
"3,950 passed" had been partly a statement about one checkout.
"""

import ast
import os
import subprocess
import stat
import sys
import types

import pytest

from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


#: The filesystems the store guard must hold on: this machine's own, and ext4
#: as the host has it (kernel 6.8: a 1 ms tick, measured 2026-09-26), and ext4
#: on a 1 s tick.
CLOCKS = (None, 1_000_000, 1_000_000_000)
CLOCK_IDS = ("native", "ext4-1ms", "ext4-1s")
#: A moment long before any session: where the store's last change sits.
LONG_AGO_NS = 1_000_000_000 * 1_000_000_000
EXT4_DIR_SIZE = 4096


def _clock(tick):
    """An lstat that answers as ext4 on a *tick* (ns) clock, or the real one.

    BOTH halves are needed. On tmpfs, which is the laptop's /tmp, a
    directory's SIZE grows with its entries, so a create shows up there
    whatever the clock does; on ext4 a directory is 4096 bytes regardless,
    and its mtime is the only evidence. The first version of this simulation
    coarsened the clock alone, ran on tmpfs, and passed with the backdating
    removed: a fixture that could not exhibit the host's case (2026-09-26).
    """
    if tick is None:
        return os.lstat

    def lstat(path):
        st = os.lstat(path)
        size = EXT4_DIR_SIZE if stat.S_ISDIR(st.st_mode) else st.st_size
        return types.SimpleNamespace(st_size=size, st_mode=st.st_mode,
                                     st_mtime_ns=st.st_mtime_ns // tick * tick)
    return lstat


def _predates_the_session(*paths):
    for path in paths:
        os.utime(path, ns=(LONG_AGO_NS, LONG_AGO_NS))


class TestTheStoreIsElsewhere:
    def test_the_suite_runs_on_a_temporary_store(self):
        from modules import config
        checkout = os.path.realpath(os.path.join(ROOT, "data"))
        assert os.path.realpath(config.DATA_DIR) != checkout
        assert os.path.realpath(config.DATA_DIR) == os.path.realpath(os.environ["NMAS_DATA_DIR"])

    def test_c1763_the_app_s_log_is_the_suite_s_own_and_the_import_opened_no_checkout_log(
            self, monkeypatch):
        """C1763: the app's log folder is the suite's own (`NMAS_LOGS_DIR`, set before anything
        imports `app`), so importing `app` opened no file under the checkout's logs/ (the
        watch saw none outside a test); and `app_log.path()` (read from its source, since the
        harness patches it to the test store) names that folder when it is set and the
        checkout's logs/ when it is not."""
        import importlib.util

        from tests import store_guard
        logs = os.path.realpath(os.environ["NMAS_LOGS_DIR"])
        assert not logs.startswith(os.path.realpath(ROOT) + os.sep), logs
        assert [w for w in store_guard._logs_watch.writes if not w[0]] == []
        spec = importlib.util.spec_from_file_location(
            "app_log_as_written", os.path.join(ROOT, "modules", "app_log.py"))
        real = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(real)
        assert real.path() == os.path.join(os.environ["NMAS_LOGS_DIR"], "device_manager.log")
        monkeypatch.delenv("NMAS_LOGS_DIR")
        from modules.config import BASE_DIR
        assert real.path() == os.path.join(BASE_DIR, "logs", "device_manager.log")

    def test_c1763_a_write_into_the_checkout_s_logs_is_seen(self, tmp_path):
        """The watch the harness keeps on the checkout's logs/ is the data/ one's
        (`store_guard.WriteWatch`): a planted folder's log opened for appending is seen."""
        from tests import store_guard
        watch = store_guard.WriteWatch(str(tmp_path))
        watch.current = "planted"
        watch.hook("open", (str(tmp_path / "device_manager.log"), "a", os.O_WRONLY))
        assert watch.writes == [("planted", "open",
                                  os.path.realpath(str(tmp_path / "device_manager.log")))]

    def test_derived_paths_follow_it(self):
        """The paths the modules used to compute for themselves (most of them the AI
        family's, which left with it, D15; the drift interval's store is the one that
        stayed)."""
        from modules import config, drift_interval
        root = os.path.realpath(config.DATA_DIR)
        for path in (drift_interval._path(),):
            assert os.path.realpath(path).startswith(root + os.sep), path

    @pytest.mark.parametrize("tick", CLOCKS, ids=CLOCK_IDS)
    def test_the_session_guard_sees_a_change(self, tmp_path, tick):
        """Positive control for `pytest_sessionfinish`'s comparison, on every
        clock. The store's last change predates the session, so the control
        backdates it: made and written within microseconds, as the first
        version was, the directory's mtime did not move on the host's 1 ms
        tick, and the control failed there while passing in CI (2026-09-26)."""
        from tests.store_guard import data_tree, tree_changes
        (tmp_path / "lists").mkdir()
        _predates_the_session(tmp_path, tmp_path / "lists")
        before = data_tree(str(tmp_path), lstat=_clock(tick))
        (tmp_path / "lists" / "x.json").write_text("{}")
        # the new file, and its directory's mtime: both are writes
        assert tree_changes(before, data_tree(str(tmp_path), lstat=_clock(tick))) == \
            ["lists", os.path.join("lists", "x.json")]
        assert tree_changes(before, before) == []

    @pytest.mark.parametrize("tick", CLOCKS, ids=CLOCK_IDS)
    def test_a_write_tidied_away_is_still_seen(self, tmp_path, tick):
        """The case the root's own entry exists for: a file created and removed
        leaves nothing below the root, and moves the root's mtime."""
        from tests.store_guard import data_tree, tree_changes
        _predates_the_session(tmp_path)
        before = data_tree(str(tmp_path), lstat=_clock(tick))
        (tmp_path / "gone.json").write_text("{}")
        (tmp_path / "gone.json").unlink()
        assert tree_changes(before, data_tree(str(tmp_path), lstat=_clock(tick))) == ["."]


def _data_literal_joins(path):
    """Calls that join a literal "data" path component."""
    from tests import source_index
    tree = source_index.tree(path)              # one parse a process (C3594)
    return [n.lineno for n in ast.walk(tree)
            if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "join"
            and any(isinstance(a, ast.Constant) and a.value == "data" for a in n.args)]


def _python_sources():
    out = [os.path.join(ROOT, "app.py")]
    out += tracked("modules", "routes", suffix=".py")
    return out


class TestOneOwnerOfTheDataPath:
    def test_the_scan_finds_the_owner(self):
        """Floor and anchor: config.py IS the one join, so the scan can see it."""
        files = _python_sources()
        assert len(files) >= 60, len(files)
        assert _data_literal_joins(os.path.join(ROOT, "modules", "config.py"))

    def test_no_other_module_computes_it(self):
        bad = {os.path.relpath(p, ROOT): lines for p in _python_sources()
               if not p.endswith(os.path.join("modules", "config.py"))
               for lines in [_data_literal_joins(p)] if lines}
        assert bad == {}, bad


class TestImportingStartsNothing:
    """Importing `app` started six threads, including UDP listeners on 1162
    and 9996, so the suite and every script that imports `app` ran a second
    copy of the services."""

    def test_no_thread_is_started_by_an_import(self, tmp_path):
        code = ("import logging, threading, time\n"
                "logging.disable(50)\n"
                "before = {t.name for t in threading.enumerate()}\n"
                "import app\n"
                "time.sleep(0.3)\n"
                "print(sorted(t.name for t in threading.enumerate() if t.name not in before))\n")
        env = dict(os.environ, NMAS_DATA_DIR=str(tmp_path))
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, out.stderr[-2000:]
        assert out.stdout.strip().splitlines()[-1] == "[]", out.stdout

    def test_c2615_importing_the_device_chain_opens_no_application_key(self, tmp_path):
        """C2615: `modules.device` built its Fernet at import, so importing it read the
        application key, or created one in a store that held none. An audit hook in a child on a
        scratch store that holds a key sees no open of it through the import (`app` included),
        and sees one at the first encrypt, which also round-trips (the control: the hook sees
        an open)."""
        from cryptography.fernet import Fernet

        key = tmp_path / "key.key"
        key.write_bytes(Fernet.generate_key())
        key.chmod(0o600)
        code = ("import logging, os, sys\n"
                "logging.disable(50)\n"
                "KEY = os.path.realpath(os.path.join(os.environ['NMAS_DATA_DIR'], 'key.key'))\n"
                "opened = []\n"
                "def hook(event, args):\n"
                "    if event == 'open' and isinstance(args[0], str) \\\n"
                "            and os.path.realpath(args[0]) == KEY:\n"
                "        opened.append(event)\n"
                "sys.addaudithook(hook)\n"
                "import modules.device as d\n"
                "import app\n"
                "print('import', len(opened))\n"
                "token = d.fernet.encrypt(b'c2615').decode()\n"
                "print('use', len(opened) > 0, d.decrypt_field(token))\n")
        env = dict(os.environ, NMAS_DATA_DIR=str(tmp_path))
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, out.stderr[-2000:]
        assert out.stdout.strip().splitlines()[-2:] == ["import 0", "use True c2615"], out.stdout

    def test_c2615_importing_config_reads_no_bind_setting(self, tmp_path):
        """C2615: `config.FLASK_HOST` and `FLASK_PORT` were read at import, so importing
        `modules.config` opened the store's settings file. An audit hook in a child on a scratch
        store whose settings name a port sees no open of that file through importing
        `modules.config`, and the first read of `config.FLASK_PORT` opens it and answers the
        stored port (the control: the hook sees an open, and the setting still decides)."""
        import json

        (tmp_path / "user_settings.json").write_text(json.dumps({"flask_port": 5123}))
        code = ("import logging, os, sys\n"
                "logging.disable(50)\n"
                "SETTINGS = os.path.realpath(os.path.join(os.environ['NMAS_DATA_DIR'],\n"
                "                                         'user_settings.json'))\n"
                "opened = []\n"
                "def hook(event, args):\n"
                "    if event == 'open' and isinstance(args[0], str) \\\n"
                "            and os.path.realpath(args[0]) == SETTINGS:\n"
                "        opened.append(event)\n"
                "sys.addaudithook(hook)\n"
                "from modules import config\n"
                "print('import', len(opened))\n"
                "port = config.FLASK_PORT\n"
                "print('use', len(opened) > 0, port, config.FLASK_PORT)\n")
        env = dict(os.environ, NMAS_DATA_DIR=str(tmp_path))
        env.pop("NMAS_HOST", None)
        env.pop("NMAS_PORT", None)
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, out.stderr[-2000:]
        assert out.stdout.strip().splitlines()[-2:] == ["import 0", "use True 5123 5123"], \
            out.stdout

    def test_running_the_program_still_starts_them(self):
        """The other direction, structurally: the one call is inside the
        `__main__` block, before the server starts."""
        with open(os.path.join(ROOT, "app.py"), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        module_calls = [n for n in tree.body if isinstance(n, ast.Expr)
                        and isinstance(n.value, ast.Call)
                        and getattr(n.value.func, "id", "") in
                        ("_start_background_daemons", "session_reaper")]
        assert module_calls == []
        main = next(n for n in tree.body if isinstance(n, ast.If)
                    and "__main__" in ast.unparse(n.test))
        called = [getattr(n.func, "id", "") for n in ast.walk(main) if isinstance(n, ast.Call)]
        assert "_start_background_daemons" in called


class TestTheStoreIsInitialisedBeforeAnyTest:
    """C43: a result must not depend on which test ran first."""

    def test_the_file_that_errored_alone_passes_alone(self):
        done = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "tests/test_golden_migration.py::TestDuplicateDetection::test_newest_content_wins"],
            capture_output=True, text=True, cwd=ROOT, timeout=120,
            env={k: v for k, v in os.environ.items() if k != "NMAS_TEST_STORE_OWNER"})
        assert done.returncode == 0, done.stdout[-800:]

    def test_the_default_list_exists_before_this_test(self):
        from modules import config
        assert os.path.isdir(os.path.join(config.DATA_DIR, "lists", "default"))


class TestAChangeIsAttributedNotAssumed:
    """On the deployment host the app runs from the checkout the suite runs
    in, and its approval queue wrote while the suite ran; the guard reported
    that as the suite's write and asserted the app does not run there
    (2026-09-26). The guard now attributes."""

    _watches = {}

    @classmethod
    def _extra_watch(cls, root):
        """One extra audit hook per ROOT (hooks cannot be removed), on a directory of its
        own, never the checkout's data/. Per root, not per process (C787): mutmut runs several
        pytest sessions in one process, each with its own temporary root, and a watch kept from
        the first session watched a folder the second never wrote to."""
        from tests import store_guard
        if root not in cls._watches:
            cls._watches[root] = store_guard.install_write_watch(root)
        return cls._watches[root]

    def test_the_test_processs_own_writes_are_seen(self, tmp_path_factory):
        import shutil
        root = tmp_path_factory.getbasetemp() / "attribution-root"
        root.mkdir(exist_ok=True)
        watch = self._extra_watch(str(root))
        watch.current, start = "this-test", len(watch.writes)
        (root / "a.json").write_text("{}")                   # open for writing
        os.mkdir(root / "d")
        os.replace(root / "a.json", root / "d" / "b.json")   # rename
        shutil.rmtree(root / "d")
        (tmp_path_factory.getbasetemp() / "outside.json").write_text("{}")  # not under root
        seen = [(e, os.path.basename(p)) for _t, e, p in watch.writes[start:]]
        watch.current = ""
        assert ("open", "a.json") in seen and ("os.mkdir", "d") in seen
        assert ("os.rename", "b.json") in seen and ("shutil.rmtree", "d") in seen
        assert not any(p == "outside.json" for _e, p in seen)

    def test_a_read_is_not_a_write(self, tmp_path_factory):
        root = tmp_path_factory.getbasetemp() / "attribution-root"
        root.mkdir(exist_ok=True)
        (root / "r.json").write_text("{}")
        watch = self._extra_watch(str(root))
        start = len(watch.writes)
        (root / "r.json").read_text()
        os.stat(root / "r.json")
        assert watch.writes[start:] == []

    def test_a_second_session_in_one_process_still_sees_its_writes(self, tmp_path):
        """C787 (mutation night #5, 2026-10-14): mutmut runs several pytest sessions in one
        process, and this class's watch, kept from the first session, watched a folder the
        second never wrote to, so mutmut's clean run failed and the night with it. Run here as
        mutmut runs it: the class twice, in one child process."""
        script = tmp_path / "two.py"
        script.write_text(
            "import sys, pytest\n"
            "t = 'tests/test_harness_isolation.py::TestAChangeIsAttributedNotAssumed::'\n"
            "names = ['test_the_test_processs_own_writes_are_seen', 'test_a_read_is_not_a_write']\n"
            "codes = [int(pytest.main(['-q', '-p', 'no:cacheprovider', '-p', 'no:randomly',\n"
            "                          *[t + n for n in names]])) for _ in range(2)]\n"
            "print('CODES', codes)\n")
        env = dict(os.environ)
        env.pop("PYTEST_XDIST_WORKER", None)
        out = subprocess.run([sys.executable, str(script)], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=300)
        assert "CODES [0, 0]" in out.stdout, out.stdout[-1500:] + out.stderr[-500:]

    def test_the_app_is_found_by_its_argv_in_proc(self, tmp_path):
        from tests import store_guard
        checkout = tmp_path / "checkout"
        checkout.mkdir()
        (checkout / "app.py").write_text("")
        proc = tmp_path / "proc"
        for pid, argv, cwd in (("4242", [b"/usr/bin/python3", str(checkout / "app.py").encode()], "/"),
                               ("4343", [b"python3", b"app.py"], str(checkout)),
                               ("4444", [b"python3", b"-m", b"pytest"], str(checkout)),
                               ("4545", [b"python3", b"app.py"], str(tmp_path))):
            (proc / pid).mkdir(parents=True)
            (proc / pid / "cmdline").write_bytes(b"\0".join(argv) + b"\0")
            os.symlink(cwd, proc / pid / "cwd")
        found = sorted(pid for pid, _argv in store_guard.processes_running_from(str(checkout), str(proc)))
        assert found == [4242, 4343], found
        assert store_guard.processes_running_from(str(checkout), str(tmp_path / "no-proc")) == []

    def _judge(self, changed, writes, apps=None):
        from tests import store_guard

        def find_apps():
            if apps is None:
                raise AssertionError("asked for the app when nothing needed explaining")
            return apps
        return store_guard.judge(changed, writes, "/c/data", find_apps)

    def test_a_write_by_a_test_fails_naming_the_test(self):
        fail, msg = self._judge(["lists", "lists/x.json"],
                                [("tests/test_x.py::t", "open", "/c/data/lists/x.json")])
        assert fail and "tests/test_x.py::t" in msg

    def test_the_apps_write_is_a_note_naming_the_app(self):
        fail, msg = self._judge(["lists/default/approval_queue.json"], [],
                                apps=[(361070, "/usr/bin/python3 /c/app.py")])
        assert not fail and msg.startswith("note:") and "361070" in msg

    def test_an_unexplained_change_still_fails(self):
        fail, msg = self._judge(["lists/default/approval_queue.json"], [], apps=[])
        assert fail and "no app process is running" in msg

    def test_nothing_changed_is_silent(self):
        assert self._judge([], []) == (False, "")


class TestAChildIsGivenTheTestStore:
    def test_an_explicit_env_still_gets_the_test_store(self):
        from modules import config
        out = subprocess.run([sys.executable, "-c", "import os; print(os.environ.get('NMAS_DATA_DIR'))"],
                             capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, timeout=30)
        assert os.path.realpath(out.stdout.strip()) == os.path.realpath(config.DATA_DIR)

    def test_a_child_that_writes_into_the_forbidden_data_is_recorded(self, tmp_path, monkeypatch):
        from tests import network_guard
        guard = network_guard.spawn_guard()
        forbidden = tmp_path / "checkout-data"
        forbidden.mkdir()
        monkeypatch.setattr(guard, "checkout_data", str(forbidden))
        subprocess.run([sys.executable, "-c", f"open({str(forbidden / 'x.json')!r}, 'w').write('{{}}')"],
                       env={"PATH": "/usr/bin:/bin"}, timeout=30)
        tried = guard.take()
        assert len(tried) == 1 and "write open" in tried[0] and "x.json" in tried[0], tried


class TestADirFdPathIsResolvedThroughItsDirectory:
    """`shutil.rmtree` removes entries as `os.rmdir(name, dir_fd=...)`. Resolved
    against the cwd (the checkout root), a temp directory's own `data`
    subdirectory was reported as the checkout's data/ (2026-09-26)."""

    def test_a_directory_named_data_elsewhere_is_not_the_checkouts(self, tmp_path):
        import shutil
        from tests import store_guard
        victim = tmp_path / "scratch" / "data" / "inner"
        victim.mkdir(parents=True)
        start = len(store_guard._watch.writes)
        shutil.rmtree(tmp_path / "scratch")
        assert store_guard._watch.writes[start:] == []

    def test_the_resolution_itself(self, tmp_path):
        from tests import store_guard
        fd = os.open(str(tmp_path), os.O_RDONLY)
        try:
            assert store_guard.resolve("data", fd) == os.path.realpath(str(tmp_path / "data"))
        finally:
            os.close(fd)
        assert store_guard.resolve("data", None) == os.path.realpath("data")
        assert store_guard.resolve(5, None) is None

    def test_a_child_removing_a_tree_elsewhere_records_nothing(self, tmp_path):
        from tests import network_guard
        (tmp_path / "t" / "data" / "x").mkdir(parents=True)
        subprocess.run([sys.executable, "-c", f"import shutil; shutil.rmtree({str(tmp_path / 't')!r})"],
                       cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), timeout=30)
        assert network_guard.spawn_guard().take() == []


class TestNoOperationOutlivesItsTest:
    """Night #7 (2026-10-15): an operation one test started and never finished was still
    `op_progress.running()` in a later test of the same process. conftest clears the registry
    after every test; the two tests below run in this order in one process (serially, as
    mutmut's sessions do): the first leaves one running, the second must not see it."""

    PID = "c792-left-running-0001"

    def test_1_a_test_leaves_an_operation_running(self):
        from modules import op_progress
        assert op_progress.start(self.PID, "previewed for import", "NetBox (Left)")
        assert [r["device"] for r in op_progress.running()] == ["NetBox (Left)"]

    def test_2_the_next_test_sees_none_of_it(self):
        from modules import op_progress
        assert op_progress.get(self.PID) is None and op_progress.running() == []


class TestNoServedRequestOutlivesItsTest:
    """CI #850: a browser test's page sent `GET /templates` (the template editor's load) and
    the test ended; the request, still running in the module's shared server, resolved the
    network's folder after the test's patches were undone, and initialised and committed a
    repository in the SHARED store, which the next test's store guard reported as its own.
    Every served page's teardown runs `browser.close_socketio_sessions()` once the page is
    left; it now waits for each request the served apps are still handling."""

    @staticmethod
    def _served(app):
        from tests import browser
        return browser.Served(app)

    @staticmethod
    def _get(url, got):
        import urllib.request
        with urllib.request.urlopen(url, timeout=30) as r:
            got.append(r.read())

    def test_the_teardown_returns_after_the_request_it_found_running(self):
        import threading
        import time

        from tests import browser

        started, finished = threading.Event(), []

        def app(environ, start_response):
            started.set()
            time.sleep(0.5)                       # the work the request does
            finished.append(environ["PATH_INFO"])
            start_response("200 OK", [("Content-Type", "text/plain")])
            return [b"ok"]

        got = []
        with self._served(app) as srv:
            t = threading.Thread(target=self._get, args=(srv.url("/templates"), got))
            t.start()
            assert started.wait(10)
            assert srv.in_flight() == ["GET /templates"]
            browser.close_socketio_sessions()
            assert finished == ["/templates"], "the teardown returned while the work ran"
            assert srv.in_flight() == []
            t.join(10)
        assert got == [b"ok"]

    def test_a_request_still_running_at_the_bound_is_named(self, monkeypatch):
        import threading

        from tests import browser

        monkeypatch.setattr(browser, "REQUESTS_SECONDS", 0.5)
        started, release = threading.Event(), threading.Event()

        def app(environ, start_response):
            started.set()
            release.wait(10)
            start_response("200 OK", [("Content-Type", "text/plain")])
            return [b"ok"]

        got = []
        with self._served(app) as srv:
            t = threading.Thread(target=self._get, args=(srv.url("/stuck"), got))
            t.start()
            try:
                assert started.wait(10)
                with pytest.raises(AssertionError, match=r"GET /stuck"):
                    browser.wait_for_requests()
            finally:
                release.set()
                t.join(10)


class TestNoSocketIOHandlerOutlivesItsTest:
    """C952: with `async_handlers` each Socket.IO event handler runs on a thread of its own,
    after the request that carried it ended; the teardown's request wait now waits for them
    too, and names one still running at the bound."""

    class _Server:
        """Socket.IO's server's dispatch, as `socketio.Server` calls it on a handler's
        thread: `_handle_event_internal(server, sid, eio_sid, data, namespace, id)`."""

        def __init__(self, work):
            self.work, self.ran = work, []

        def _handle_event_internal(self, server, sid, eio_sid, data, namespace, id):  # noqa: A002
            self.work()
            self.ran.append(data[0])

    def _start(self, server, event):
        import threading
        t = threading.Thread(target=server._handle_event_internal,
                             args=(server, "sid", "eio", [event], "/", None))
        t.start()
        return t

    def test_the_teardown_returns_after_the_handler_it_found_running(self):
        import threading
        import time

        from tests import browser

        started = threading.Event()

        def work():
            started.set()
            time.sleep(0.5)                      # the work the handler does

        srv = self._Server(work)
        browser.count_socketio_handlers(srv)
        t = self._start(srv, "join_network")
        assert started.wait(10)
        browser.wait_for_requests()
        assert srv.ran == ["join_network"], "the teardown returned while the handler ran"
        t.join(10)

    def test_a_handler_still_running_at_the_bound_is_named(self, monkeypatch):
        import threading

        from tests import browser

        monkeypatch.setattr(browser, "REQUESTS_SECONDS", 0.5)
        started, release = threading.Event(), threading.Event()

        def work():
            started.set()
            release.wait(10)

        srv = self._Server(work)
        browser.count_socketio_handlers(srv)
        t = self._start(srv, "stuck_event")
        try:
            assert started.wait(10)
            with pytest.raises(AssertionError, match=r"stuck_event"):
                browser.wait_for_requests()
        finally:
            release.set()
            t.join(10)
        browser.wait_for_requests()              # ended: nothing left running

    def test_a_served_app_counts_the_app_s_own_server(self, monkeypatch):
        """Serving wraps the app's Socket.IO server, the one `async_handlers` runs, as each
        browser test's page is served."""
        import app as A

        from tests import browser
        srv = A.socketio.server
        for name in ("_handle_event_internal", "_nmas_handlers_counted"):
            if name in vars(srv):                # a wrap an earlier test made: undone here
                monkeypatch.delitem(vars(srv), name)

        def page(environ, start_response):
            start_response("200 OK", [("Content-Type", "text/plain")])
            return [b"ok"]

        with browser.Served(page):
            assert vars(srv).get("_nmas_handlers_counted") is True
            assert "_handle_event_internal" in vars(srv)


class TestNoRecordOutlivesItsTest:
    """C3783: the session's store outside the lists is put back after each test, by content,
    so a record one test writes is never read by the next on its worker; the lists and the
    restart record are left to their own guards, which fail a leaker (C571, C1864)."""

    def test_what_a_test_made_changed_or_removed_is_put_back(self):
        from modules import config, restarts
        from tests import conftest as C

        root = C._TEST_DATA_DIR
        kept_path = os.path.join(root, "c3783-kept.json")
        with open(kept_path, "w", encoding="utf-8") as fh:
            fh.write('{"kept": true}')
        gone_path = os.path.join(root, "c3783-gone.json")
        with open(gone_path, "w", encoding="utf-8") as fh:
            fh.write("[]")
        restart = os.path.join(root, sorted(restarts.LINE_STORES)[0])
        assert not os.path.exists(restart)
        with open(restart, "w", encoding="utf-8") as fh:
            fh.write("")
        os.makedirs(os.path.join(root, "readers"), exist_ok=True)   # so its absence is seen
        try:
            kept = C._outside_the_lists()
            with open(kept_path, "w", encoding="utf-8") as fh:
                fh.write('{"kept": false}')
            os.remove(gone_path)
            made = os.path.join(root, "c3783-made", "record.jsonl")
            os.makedirs(os.path.dirname(made))
            with open(made, "w", encoding="utf-8") as fh:
                fh.write("{}\n")
            listed = os.path.join(config.LISTS_DIR, "c3783-list-file")
            os.makedirs(config.LISTS_DIR, exist_ok=True)
            with open(listed, "w", encoding="utf-8") as fh:
                fh.write("the store guard's")
            moved = C._put_back_outside_the_lists(kept)
            assert sorted((os.path.relpath(p, root), how) for p, how in moved) == [
                ("c3783-gone.json", "deleted"), ("c3783-kept.json", "changed"),
                (os.path.join("c3783-made", "record.jsonl"), "created")]
            with open(kept_path, encoding="utf-8") as fh:
                assert fh.read() == '{"kept": true}'
            assert os.path.exists(gone_path) and not os.path.exists(os.path.dirname(made))
            assert os.path.exists(listed), "the lists are the store guard's, never put back here"
            assert restart not in kept[0], \
                "the restart record is C1864's guard's, which must see a leaker first"
            assert os.path.join(root, os.path.basename(config.KEY_FILE)) not in kept[0], \
                "the key is loaded once per process (C780): never removed under it"
            assert os.path.join(root, "readers") not in kept[1], "C1522's guard's own folder"
        finally:
            listed = os.path.join(config.LISTS_DIR, "c3783-list-file")
            for path in (kept_path, gone_path, restart, listed):
                if os.path.exists(path):
                    os.remove(path)


class TestC162TheCheckoutIsWatched:
    """C162: the session guard read data/ alone (gitignored), so a fixture's relative path that
    put `lab.csv.lock` in the checkout root on every run passed unseen. The outermost session
    now lists the checkout's untracked files git would see, before and after, and fails on a
    new one, naming it; on a temporary repository here."""

    @staticmethod
    def _repo(tmp_path):
        root = tmp_path / "checkout"
        root.mkdir()
        subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
        (root / ".gitignore").write_text("data/\n*.pyc\n")
        (root / "kept.txt").write_text("a person's own untracked file\n")
        return str(root)

    def test_c162_a_file_left_in_the_root_fails_naming_it(self, tmp_path):
        from tests import store_guard
        root = self._repo(tmp_path)
        before = store_guard.untracked(root)
        assert before == {".gitignore", "kept.txt"}, before
        # The planted case: C162's own, a lock beside a relative path, and one in a folder.
        (tmp_path / "checkout" / "lab.csv.lock").write_text("")
        (tmp_path / "checkout" / "sub").mkdir()
        (tmp_path / "checkout" / "sub" / "left.json").write_text("{}")
        fail, words = store_guard.judge_checkout(before, store_guard.untracked(root), root)
        assert fail and "2 untracked path(s)" in words
        assert "'lab.csv.lock'" in words and "'sub/left.json'" in words, words

    def test_c162_what_was_there_and_what_git_ignores_are_not_the_runs(self, tmp_path):
        from tests import store_guard
        root = self._repo(tmp_path)
        before = store_guard.untracked(root)
        (tmp_path / "checkout" / "data").mkdir()
        (tmp_path / "checkout" / "data" / "store.json").write_text("{}")
        (tmp_path / "checkout" / "x.pyc").write_text("")
        assert store_guard.judge_checkout(before, store_guard.untracked(root), root) == (
            False, "")

    def test_c162_the_runs_own_junit_report_is_not_a_tests_write(self, tmp_path, monkeypatch):
        """CI #2923 (62e25d44): every test shard failed on `junit-<shard>.xml`, the report CI's
        `--junitxml` writes into the checkout; the run's own report is not a test's write, and
        a file beside it still fails the run."""
        import types
        from tests import store_guard
        root = self._repo(tmp_path)
        before = store_guard.untracked(root)
        (tmp_path / "checkout" / "junit-a.xml").write_text("<testsuites/>")
        monkeypatch.chdir(root)
        config = types.SimpleNamespace(option=types.SimpleNamespace(xmlpath="junit-a.xml"))
        own = store_guard.own_reports(config, root)
        assert own == {"junit-a.xml"}, own
        after = store_guard.untracked(root)
        assert store_guard.judge_checkout(before, after, root)[0], "the floor: it is seen"
        assert store_guard.judge_checkout(before, after, root, own=own) == (False, "")
        (tmp_path / "checkout" / "lab.csv.lock").write_text("")
        fail, words = store_guard.judge_checkout(before, store_guard.untracked(root), root,
                                                 own=own)
        assert fail and "'lab.csv.lock'" in words and "'junit-a.xml'" not in words, words
        # A report asked for outside the checkout, or none, names nothing here.
        assert store_guard.own_reports(types.SimpleNamespace(option=types.SimpleNamespace(
            xmlpath=str(tmp_path / "elsewhere.xml"))), root) == set()
        assert store_guard.own_reports(types.SimpleNamespace(option=types.SimpleNamespace(
            xmlpath=None)), root) == set()

    def test_c162_a_folder_git_cannot_read_is_said_never_judged(self, tmp_path):
        from tests import store_guard
        assert store_guard.untracked(str(tmp_path / "no-repo")) is None
        fail, words = store_guard.judge_checkout(None, set(), str(tmp_path))
        assert not fail and "was not judged" in words

    def test_c162_this_session_marks_itself_so_a_child_run_does_not_judge(self, request):
        from tests import store_guard
        assert os.environ.get(store_guard.OUTER_ENV) == "1"
        mark = request.session.nmas_checkout_untracked
        worker = hasattr(request.config, "workerinput")
        assert mark is False if worker else isinstance(mark, (set, type(None))), mark


def whole_clock_patches(source: str) -> list:
    """Lines of *source* setting ``time`` on the shared ``time`` module: a ``setattr`` of
    ``"<module>.time.time"``, or of ``(<anything>.time, "time")`` or ``(time, "time")``."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setattr" and node.args):
            continue
        first, rest = node.args[0], node.args[1:]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            if first.value == "time.time" or first.value.endswith(".time.time"):
                found.append(node.lineno)
        elif rest and isinstance(rest[0], ast.Constant) and rest[0].value == "time" and (
                (isinstance(first, ast.Name) and first.id == "time")
                or (isinstance(first, ast.Attribute) and first.attr == "time")):
            found.append(node.lineno)
    return found


class TestC822NoTestFakesTheProcesssClock:
    """C822: a test that set ``"<module>.time.time"`` set it on the one shared ``time`` module,
    so every bound in the process read the fake clock and a hang inside the test was stopped
    only by a real-time timer outside it. A test fakes one module's clock through
    `tests.fake_clock.patch_clock`, which gives that module its own ``time``."""

    def test_no_test_sets_time_on_the_shared_time_module(self):
        files = tracked("tests", suffix=".py")
        assert len(files) > 500, len(files)
        calls, found = 0, []
        for path in files:
            with open(path, encoding="utf-8") as fh:
                source = fh.read()
            calls += source.count(".setattr(")
            found += [f"{os.path.relpath(path, ROOT)}:{n}" for n in whole_clock_patches(source)]
        assert calls > 1000, calls
        assert found == [], found

    def test_each_shape_of_it_is_found_and_a_module_s_own_clock_is_not(self):
        planted = (
            "def t(monkeypatch, mp, M):\n"
            "    monkeypatch.setattr('modules.x.time.time', lambda: 1.0)\n"
            "    monkeypatch.setattr(M.time, 'time', lambda: 1.0)\n"
            "    import time\n"
            "    mp.setattr(time, 'time', lambda: 1.0)\n"
            "    monkeypatch.setattr(M, 'time', object())\n"
            "    monkeypatch.setattr('modules.x.time', object())\n")
        assert whole_clock_patches(planted) == [2, 3, 5]

    def test_a_module_s_own_clock_leaves_the_process_s_alone(self, monkeypatch):
        import time
        from modules import in_flight
        from tests.fake_clock import ModuleClock, patch_clock
        clock = patch_clock(monkeypatch, "modules.in_flight", now=1000.0)
        assert in_flight.time is clock and isinstance(clock, ModuleClock)
        assert in_flight.time.time() == 1000.0
        assert time.time() > 1_700_000_000, "the process's clock is the real one"
        assert in_flight.time.monotonic is time.monotonic

    def test_the_product_s_clock_is_every_product_module_s_and_no_other(self, monkeypatch):
        import time
        import threading
        from modules import in_flight, attention
        from tests.fake_clock import patch_product_clock
        patch_product_clock(monkeypatch, now=1000.0)
        assert in_flight.time.time() == 1000.0 and attention.time.time() == 1000.0
        assert time.time() > 1_700_000_000 and threading._time is time.monotonic

