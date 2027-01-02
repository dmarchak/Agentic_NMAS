"""Shared test setup.

`redact.known_secret_values()` caches for 30 seconds so a burst of log records
does not decrypt the credential store once per line. In a test suite that TTL
is cross-contamination: a test that monkeypatches the store inherits whatever
the previous test built, and the failure looks like a redaction bug rather than
a fixture one.

Cleared before and after every test — cheap, and it makes each test's view of
the store its own.
"""

import json
import os
import shutil
import sys
import tempfile

import pytest

# A gate's worker ceiling (scripts/nmas-workers CEILING_ENV, set by whoever starts a gate on a
# machine that has not measured more workers: 2026-11-12) sizes THAT gate. The suite the gate
# runs inherits the gate's environment, and a test of the sizing (the formula, CI's ceiling) is
# a test of the rule, never of this machine's ceiling: no test runs under it.
os.environ.pop("NMAS_GATE_CEILING", None)

# ---------------------------------------------------------------------------
# THE SUITE NEVER TOUCHES THE LIVE STORE (2026-09-26)
# ---------------------------------------------------------------------------
# Run from a checkout, the suite wrote fixture lists into `data/`, and the
# per-test guard below looked only for NEW paths, so paths that already
# existed made it blind: the suite passed here because of this checkout's
# residue and its settings file, and 19 tests errored in a pristine one.
#
# So the whole store moves, before anything imports `modules.config`: this
# file is imported by pytest ahead of every test module. It is ALWAYS a fresh
# directory, never an inherited NMAS_DATA_DIR, which could name a real store.
_CHECKOUT_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
#
# ONCE PER PROCESS. A test that imports `tests.conftest` for a constant
# executes this file a second time under another module name, and the first
# version then moved NMAS_DATA_DIR mid-session (measured 2026-09-26). The
# owner pid makes the second execution adopt the store instead; a subprocess
# has its own pid and never runs this file anyway.
def _store_already_ours() -> bool:
    """This process already runs on a test store an earlier SESSION made (a tool that calls
    pytest.main more than once, or forks a worker after one, as mutmut does, 2026-10-14): the
    store's owner is set and `modules.config` was imported with exactly that store. Never true
    in a fresh process, so the guard below still stops a config imported before this file."""
    cfg = sys.modules.get("modules.config")
    return bool(os.environ.get("NMAS_TEST_STORE_OWNER") and cfg is not None
                and os.environ.get("NMAS_DATA_DIR")
                and os.path.realpath(getattr(cfg, "DATA_DIR", "")) ==
                os.path.realpath(os.environ["NMAS_DATA_DIR"]))


def _for_this_process(folder: str) -> str:
    """C780: the store and the spawn guard's folder live as long as the PROCESS, not a session.
    The program loads the store's key once per process (`modules.device`, on its first use), so when a session's
    end removed the store, the next session in the same process (mutmut's statistics run, then
    its clean run) sealed values with a key no file held, and a child process refused the store.
    The folder is marked as this process's (`.owner`), removed when this process exits (never by
    a forked child, which inherits the handler), and, when a killed run never exits, by the next
    run's start (tests/tmp_roots.py)."""
    import atexit
    from tests import tmp_roots
    owner = os.getpid()
    tmp_roots.own(folder)
    atexit.register(lambda: os.getpid() == owner and shutil.rmtree(folder, ignore_errors=True))
    return folder


if os.environ.get("NMAS_TEST_STORE_OWNER") == str(os.getpid()) or _store_already_ours():
    _TEST_DATA_DIR = os.environ["NMAS_DATA_DIR"]
    os.makedirs(_TEST_DATA_DIR, exist_ok=True)
else:
    _TEST_DATA_DIR = _for_this_process(tempfile.mkdtemp(prefix="nmas-test-data-"))
    os.environ["NMAS_DATA_DIR"] = _TEST_DATA_DIR
    os.environ["NMAS_TEST_STORE_OWNER"] = str(os.getpid())
    # C1763: the app's log folder too, before anything imports `app`, whose handler would open
    # the checkout's logs/device_manager.log at import (`app_log.path`).
    os.environ["NMAS_LOGS_DIR"] = _for_this_process(tempfile.mkdtemp(prefix="nmas-test-logs-"))


from tests.store_guard import data_tree, tree_changes  # noqa: E402
from tests import store_guard  # noqa: E402
from tests import home_guard  # noqa: E402

# Every write the test process makes under the checkout's data/ is SEEN (an
# audit hook), so a change there can be attributed rather than assumed.
if getattr(store_guard, "_watch", None) is None:
    store_guard._watch = store_guard.install_write_watch(_CHECKOUT_DATA_DIR)
# And under its logs/ (C1763): the app's log is the suite's own folder, so a test process
# that opens the checkout's log for writing, at import or in a test, fails the run.
_CHECKOUT_LOGS_DIR = os.path.join(os.path.dirname(_CHECKOUT_DATA_DIR), "logs")
if getattr(store_guard, "_logs_watch", None) is None:
    store_guard._logs_watch = store_guard.install_write_watch(_CHECKOUT_LOGS_DIR)

# ---------------------------------------------------------------------------
# NO TEST TOUCHES A NETWORK, and a run says whether that covers what it starts
# ---------------------------------------------------------------------------
# Installed at import, before anything imports the program. See
# tests/network_guard.py for the two layers and why each exists (C46).
from tests import network_guard  # noqa: E402

network_guard.install()
_NETWORK_STATE = network_guard.confinement()
# Every process a test starts, by construction, on every machine (C46): see
# network_guard.SpawnGuard. Its own directory, never inside the test store,
# which some tests delete and restore mid-session.
if network_guard.spawn_guard() is None or not os.path.isdir(network_guard.spawn_guard().root):
    # Its folder holds the refusing shims a child finds first on its PATH: for the process's
    # life (C780), never removed between two sessions of one process.
    network_guard.install_spawn_guard(
        _for_this_process(tempfile.mkdtemp(prefix="nmas-test-spawn-")))


@pytest.fixture(scope="session", autouse=True)
def _fakes_live_under_pytests_temporary_tree(tmp_path_factory):
    network_guard.spawn_guard().fakes_under = os.path.realpath(str(tmp_path_factory.getbasetemp()))
    network_guard.spawn_guard().checkout_data = os.path.realpath(_CHECKOUT_DATA_DIR)
    yield


@pytest.fixture(autouse=True)
def _no_test_writes_into_the_checkout_data(request):
    """A write the test process made into the checkout's data/ fails the test
    that made it, by name (seen by an audit hook, not inferred from a
    directory that the running app also writes)."""
    watch, logs = store_guard._watch, store_guard._logs_watch
    watch.current = logs.current = request.node.nodeid
    start, logs_start = len(watch.writes), len(logs.writes)
    yield
    watch.current = logs.current = ""
    mine = watch.writes[start:]
    if mine:
        pytest.fail(f"this test wrote into the checkout's data/: {[(e, p) for _t, e, p in mine][:5]}",
                    pytrace=False)
    mine = logs.writes[logs_start:]
    if mine:
        pytest.fail(f"this test wrote into the checkout's logs/ (C1763): "
                    f"{[(e, p) for _t, e, p in mine][:5]}", pytrace=False)


#: What Flask-SocketIO's test client replaces on the APP'S OWN server and never puts back
#: (flask_socketio/test_client.py, 5.3.6: `socketio.server._send_packet = _mock_send_packet`).
SOCKETIO_PATCHED = ("_send_packet", "_send_eio_packet")


@pytest.fixture(autouse=True, scope="session")
def _needs_attention_computed_per_request():
    """Needs attention computed for every read in a test session (`attention_store.
    COMPUTE_ON_READ`), as before C3166: a test patches a source and reads the page again with
    no background worker running, which the held value would serve unchanged. For the whole
    session, so module-scoped fixtures (the v2 walk's providers) read fresh too; the store's
    own tests and every check that a page waits on nothing set it back
    (tests/test_attention_store.py, tests/test_no_page_waits.py). Production never computes
    on a read."""
    from modules import attention_store
    attention_store.COMPUTE_ON_READ = True
    yield


@pytest.fixture(autouse=True, scope="session")
def _shipped_history_is_read_in_the_copied_checkout():
    """In mutmut's copy of the checkout (`NMAS_COPY_OF` names the checkout it copies, set by
    scripts/nmas-mutation), the shipped templates' git history is read at the path git
    tracks (C1651; tests/copy_history.py): ONLY that lookup, `templates_repo._history` for
    the application's own checkout; every template's content is still read from the copy.
    Without it a test built on that history (tests/test_confirm_buttons_drawn.py's bring
    case) failed the clean run of the weekly mutation runs #46 and #68. Outside a copy,
    nothing changes."""
    from modules.nsot import templates_repo
    from tests.copy_history import copy_prefix, history_in_copy
    prefix = copy_prefix(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         os.environ.get("NMAS_COPY_OF", ""))
    if not prefix:
        yield
        return
    mp = pytest.MonkeyPatch()
    mp.setattr(templates_repo, "_history", history_in_copy(templates_repo._history, prefix))
    yield
    mp.undo()


@pytest.fixture(autouse=True)
def _needs_attention_shared_value_cleared():
    """No test is served another test's held Needs attention value (C1262, C3166), nor its
    History's held reads (the timeline index, `history_index`: a process that never imported
    it holds none, so it is cleared only once imported)."""
    from modules import attention_store
    attention_store.clear()
    _clear_imported("modules.history_index")
    yield
    attention_store.clear()
    _clear_imported("modules.history_index")


def _clear_imported(name: str) -> None:
    module = sys.modules.get(name)
    if module is not None:
        module.clear()


@pytest.fixture(autouse=True)
def _no_time_zone_kept_by_another_test():
    """No test reads a time zone another test kept (C3394). A real browser's first visit keeps
    its zone for the verified test person (modules/time_zones.py, the store in the session's
    data folder), CI's Firefox reading UTC and the laptop's America/Denver, so a later test in
    the same process drawing "the host's zone" drew the browser's instead (CI runs #1656 and
    #1657). The store is removed before and after each test; a test that keeps a zone keeps it
    for itself."""
    from modules import time_zones

    def clear():
        try:
            os.remove(time_zones._path())
        except FileNotFoundError:
            pass

    clear()
    yield
    clear()


@pytest.fixture(autouse=True)
def _socketio_server_sends_to_real_clients():
    """After each test, the app's Socket.IO server sends through its own methods again.

    A test that makes `socketio.test_client(app)` diverts every packet the server sends,
    for the rest of the process, into that client's mock: a real browser's page in a later
    test then never hears its connect, and its live channel never connects. That was CI's
    red from ca52963 to 64d4377 (test_attention_badge's three live tests, run in a worker
    after test_announce); the local gate never ran a browser test in the same process as
    a test client. Restored for every test, so no list of offending files is kept."""
    yield
    app = sys.modules.get("app")
    server = getattr(getattr(app, "socketio", None), "server", None)
    if server is not None:
        for name in SOCKETIO_PATCHED:
            server.__dict__.pop(name, None)


# No SSH session slot lock outlives the test that took it (the operator, 2026-11-05): a leak
# fails the test that leaked, by name, never a later one (tests/ssh_slot_guard.py).
from tests.ssh_slot_guard import _no_ssh_slot_lock_outlives_its_test  # noqa: E402,F401


@pytest.fixture(autouse=True)
def _no_operation_outlives_its_test():
    """After each test, no operation it started is still listed as running.

    `modules.op_progress` keeps the operations without a device (a NetBox import's preview) in
    a process-wide dict. A test that started one and never finished it left it running for every
    later test in the process: night #7's clean run (2026-10-15, mutmut's second pytest session
    in one process) failed test_in_flight_reads_every_network on "NetBox (Lab): previewed for
    import", left by test_one_stepper. Cleared for every test, so no list of offending files is
    kept.

    The same for `modules.nsot.capture_job`'s jobs (C537): a device's page reopens the card of
    a job it started, running or finished and not opened, so a rotation one test ran on r2
    would otherwise reopen on every later test's r2 page in the process."""
    yield
    progress = sys.modules.get("modules.op_progress")
    if progress is not None:
        progress._ops.clear()
    jobs = sys.modules.get("modules.nsot.capture_job")
    if jobs is not None:
        with jobs._lock:
            jobs._jobs.clear()


@pytest.fixture(autouse=True)
def _no_spawned_process_reaches_a_network(request, _fakes_live_under_pytests_temporary_tree):
    """A child that tried to reach a real endpoint fails the test that
    started it, by name: the child's own error is often swallowed by the
    code under test, which is how C46's request went unseen."""
    guard = network_guard.spawn_guard()
    guard.current = request.node.nodeid
    guard.offset, _ = guard.attempts(0)
    yield
    _, tried = guard.attempts(guard.offset)
    guard.current = ""
    if tried:
        pytest.fail("a process this test started did something no test may do (a "
                    "network, C46; or a write into the checkout's data/), and the harness "
                    f"recorded it: {tried[:5]}", pytrace=False)


@pytest.fixture(autouse=True)
def _test_tier(request):
    """The test tiers (docs/TESTING.md, "The tiers"), by what a test DID, never by what its file
    imports: **browser**, it called a browser session (tests/browser.py counts the calls);
    **spawns**, it started a process (the spawn guard counts them); **unit**, neither: in-process
    and offline, the Flask-client tests among them. Written only when `NMAS_TEST_TIERS` names a
    folder (the coverage run, scripts/nmas_coverage.py), one JSON line per test."""
    out = os.environ.get("NMAS_TEST_TIERS")
    if not out:
        yield
        return
    from tests.browser import Browser
    guard = network_guard.spawn_guard()
    spawned, calls = guard.spawned_ours, Browser.calls
    yield
    tier = ("browser" if Browser.calls > calls else
            "spawns" if guard.spawned_ours > spawned else "unit")
    worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
    # `children`: how many processes running our code it started (the nightly mutation run
    # measures each one's children and compares, C796).
    with open(os.path.join(out, f"tiers-{worker}-{os.getpid()}.jsonl"), "a",
              encoding="utf-8") as fh:
        fh.write(json.dumps({"test": request.node.nodeid, "tier": tier,
                             "children": guard.spawned_ours - spawned}) + "\n")


#: The folders that hold data, never Mercury's own tests: tests/data_folders.py's one
#: declaration (C2633), which scripts/nmas-red-green, scripts/nmas-test-weakening-check and
#: scripts/nmas-fast-checks read too; relative to this folder, as `collect_ignore` takes them.
from tests.data_folders import DATA_FOLDERS  # noqa: E402

collect_ignore = [f.removeprefix("tests/").rstrip("/") for f in DATA_FOLDERS]

def _named_files(config):
    """``(files, folders)`` as real paths when every argument of this run names a Python file
    (a CI shard's 170 of them, `scripts/nmas-shards`), else None; read once, kept on the run's
    config. A node id's file is its part before ``::``. A folder, a glob or anything else among
    the arguments names no file list, and nothing is ignored."""
    if not hasattr(config, "_nmas_named"):
        base = str(config.invocation_params.dir)
        files = set()
        for arg in config.args:
            path = os.path.realpath(os.path.join(base, str(arg).split("::", 1)[0]))
            if not (path.endswith(".py") and os.path.isfile(path)):
                files = None
                break
            files.add(path)
        folders = None
        if files:
            folders = set()
            for path in files:
                folder = os.path.dirname(path)
                while folder not in folders and folder != os.path.dirname(folder):
                    folders.add(folder)
                    folder = os.path.dirname(folder)
        config._nmas_named = (files, folders) if files else None
    return config._nmas_named


def pytest_ignore_collect(collection_path, config):
    """C2517: given a list of test files, pytest 9 still made a Module for every file in each
    one's folder, once per argument (browser1's 170 arguments: 146,896 Modules, 16 of its 38
    collection seconds in `relative_to`, and every xdist worker repeats it). With every
    argument a file, a test module that is not one of them, and a folder holding none of
    them, is ignored, so only the named files are collected; a package's ``__init__.py`` and a
    ``conftest.py`` are never ignored. None leaves the choice to pytest's own rules."""
    named = _named_files(config)
    if named is None:
        return None
    files, folders = named
    path = os.path.realpath(str(collection_path))
    if os.path.isdir(path):
        return None if path in folders else True
    name = os.path.basename(path)
    if path.endswith(".py") and name not in ("__init__.py", "conftest.py") and path not in files:
        return True
    return None


def pytest_configure(config):
    # This session's own id (C395), decided from the config, before xdist starts the workers
    # that inherit it: a pytest a test starts is a session of its own, never a worker.
    home_guard.start_run(is_worker=hasattr(config, "workerinput"))
    # C773: CI's tests step measures each test's run phase by tier (tests/coverage_tiers.py).
    if os.environ.get("NMAS_COVERAGE_TIERS") == "1":
        from tests import coverage_tiers
        if not config.pluginmanager.is_registered(coverage_tiers):
            config.pluginmanager.register(coverage_tiers, "nmas_coverage_tiers")


def root_files_read_as_another_uid() -> bool:
    """Inside the confined runner (a user namespace) root's files read as another uid."""
    return os.stat("/usr").st_uid != 0


def pytest_collection_modifyitems(config, items):
    # C2455: a test of root's REAL files (`real_root_files`) cannot run where they read as
    # another uid, and a skip there ran it nowhere automated. It is deselected there, said in
    # the run's summary, and the gate's step 4c runs it unconfined on every gate, where a
    # test that cannot read them fails.
    if not root_files_read_as_another_uid():
        return
    held = [i for i in items if i.get_closest_marker("real_root_files")]
    if held:
        items[:] = [i for i in items if not i.get_closest_marker("real_root_files")]
        config.hook.pytest_deselected(items=held)


def pytest_report_header(config):
    return network_guard.report_line(_NETWORK_STATE)


def pytest_sessionstart(session):
    if os.environ.get(network_guard.REQUIRE_ENV) == "1" and _NETWORK_STATE[0] is not True:
        pytest.exit(f"{network_guard.REQUIRE_ENV}=1 and this run is not confined: "
                    f"{network_guard.report_line(_NETWORK_STATE)}", returncode=2)
    session.nmas_checkout_data_before = data_tree(_CHECKOUT_DATA_DIR)
    # C162: the whole checkout, judged by the outermost session alone (its xdist workers and any
    # pytest a test starts inherit the mark), so a child run never reads another's write.
    outer = (os.environ.get(store_guard.OUTER_ENV) != "1"
             and not hasattr(session.config, "workerinput"))
    os.environ[store_guard.OUTER_ENV] = "1"
    session.nmas_checkout_untracked = (store_guard.untracked(os.path.dirname(_CHECKOUT_DATA_DIR))
                                       if outer else False)
    session.nmas_home_before = home_guard.snapshot()
    _register_stack_dump(session)
    session.config._nmas_t0 = __import__("time").time()
    # C776: the roots of earlier runs that were killed (their lock's owner gone) are removed,
    # by the session that owns the workers, never by a worker.
    factory = getattr(session.config, "_tmp_path_factory", None)
    if factory is not None and not hasattr(session.config, "workerinput"):
        from tests import tmp_roots
        base = str(factory.getbasetemp())
        tmp_roots.prune_dead_roots(os.path.dirname(base), current=base)
        # C780: the stores and spawn folders of processes that were killed before their exit.
        tmp_roots.prune_dead_process_folders(tempfile.gettempdir())
    if factory is not None and hasattr(session.config, "workerinput"):
        # C4184: the folder this run's xdist workers share (each worker's basetemp is beneath
        # it, and it goes with the run), where tests/v2_context.py's walk is shared.
        os.environ["NMAS_TEST_SHARED_TMP"] = os.path.dirname(str(factory.getbasetemp()))


def pytest_sessionfinish(session, exitstatus):
    """The checkout's data/ must hold nothing a TEST wrote. A change no test
    made is judged against a measured fact, not an assumption: on the
    deployment host the app runs from this checkout and writes its own data/
    while the suite runs (its approval queue, measured 2026-09-26), and the
    suite reads only its own store, so that change is reported and does not
    fail the run. With no app process running from here, an unexplained
    change still fails it."""
    import sys
    changed = tree_changes(getattr(session, "nmas_checkout_data_before", {}),
                           data_tree(_CHECKOUT_DATA_DIR))
    # The store and the spawn guard's folder are the process's, removed when it exits (C780).
    fail, message = store_guard.judge(
        changed, store_guard._watch.writes, _CHECKOUT_DATA_DIR,
        lambda: store_guard.processes_running_from(os.path.dirname(_CHECKOUT_DATA_DIR)))
    if message:
        sys.stderr.write("\n" + message + "\n")
        if fail:
            _ci_annotate("error", "the session guard failed the run", message)
    if fail:
        session.exitstatus = 1
    # C162: a file the run left in the checkout that git would see fails it, naming it.
    before = getattr(session, "nmas_checkout_untracked", False)
    if before is not False:
        root = os.path.dirname(_CHECKOUT_DATA_DIR)
        fail, message = store_guard.judge_checkout(before, store_guard.untracked(root), root,
                                                   own=store_guard.own_reports(session.config,
                                                                               root))
        if message:
            sys.stderr.write("\n" + message + "\n")
        if fail:
            _ci_annotate("error", "the session guard failed the run", message)
            session.exitstatus = 1
    # C1763: the checkout's log, opened for writing by this process outside any test (the
    # app's import, a session fixture): the run fails, naming it.
    outside = [p for t, _e, p in store_guard._logs_watch.writes if not t]
    if outside:
        message = (f"the test process opened the checkout's logs/ for writing outside a test "
                   f"(C1763): {sorted(set(outside))[:5]}")
        sys.stderr.write("\n" + message + "\n")
        _ci_annotate("error", "the session guard failed the run", message)
        session.exitstatus = 1
    # The person's home (C391, C392): judged by the process that ran the whole session, so a
    # session still open in another xdist worker is not one left behind; each worker names
    # the folders its own sessions could not remove.
    browser_mod = sys.modules.get("tests.browser")
    left = list(getattr(browser_mod, "LEFT_BEHIND", []) or [])
    worker = hasattr(session.config, "workerinput")
    home = (home_guard.judge({}, {}, left) if worker else
            home_guard.judge(getattr(session, "nmas_home_before", {}), home_guard.snapshot(), left))
    if home:
        sys.stderr.write("\n" + home + "\n")
        _ci_annotate("error", "the run touched the home", home)
        session.exitstatus = 1
    note = "" if worker else home_guard.noted(getattr(session, "nmas_home_before", {}),
                                              home_guard.snapshot())
    if note:
        sys.stderr.write("\n" + note + "\n")
    leaked = leaked_threads()
    if leaked:
        message = ("the session ended with NON-DAEMON threads still alive, which keep this "
                   "process from exiting (the operator, 2026-10-01: CI run #241 timed out at "
                   "the session's end with a live server's threads in a worker): "
                   + "; ".join(leaked))
        sys.stderr.write("\n" + message + "\n")
        _ci_annotate("error", "threads left alive at the session's end", message)
        session.exitstatus = 1


#: How long the session end waits for a non-daemon thread to finish on its own
#: before naming it: a thread finishing its last second of work is not a leak.
LEAK_GRACE_SECONDS = 5


def leaked_threads(grace: float = LEAK_GRACE_SECONDS) -> list:
    """Every NON-DAEMON thread but this one still alive after *grace* seconds,
    named with where it started. A daemon thread cannot hold the process open,
    so it is not one; a non-daemon one can, and is named instead of becoming
    a 300 s timeout with nothing in progress."""
    import threading
    import time

    me = threading.current_thread()
    deadline = time.monotonic() + grace
    alive = []
    for t in threading.enumerate():
        if t is me or t.daemon or t is threading.main_thread():
            continue
        t.join(timeout=max(0.0, deadline - time.monotonic()))
        if t.is_alive():
            target = getattr(t, "_target", None)
            alive.append(f"{t.name} (target {getattr(target, '__qualname__', target)!s})")
    return alive


def _ci_annotate(level: str, title: str, message: str) -> None:
    """A GitHub Actions workflow command, so a failure is readable from the
    public API. The job log needs authentication and the annotations do not:
    a red run whose reason only the log holds cannot be diagnosed from here
    (232d001, 2026-09-27: 'Process completed with exit code 1', nothing
    else). Inert outside Actions."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    esc = lambda t: str(t).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::{level} title={esc(title).replace(',', '%2C').replace(':', '%3A')}::"
          f"{esc(message)[:4000]}", flush=True)


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """One annotation per failed or erroring test (GitHub keeps ten per
    step, so the first ten), naming the test and its first error line. Runs
    in the controller under xdist, which receives every worker's reports."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    bad = (terminalreporter.stats.get("failed", []) + terminalreporter.stats.get("error", []))
    for report in bad[:10]:
        text = str(getattr(report, "longreprtext", "") or report.longrepr or "")
        first = next((l for l in text.splitlines() if l.startswith("E ")), text[-600:])
        _ci_annotate("error", report.nodeid, first)
    if len(bad) > 10:
        _ci_annotate("error", "more failures", f"{len(bad) - 10} more not annotated")


@pytest.fixture(scope="session", autouse=True)
def _the_store_is_the_test_store():
    """Stop at once if the redirect did not take: every later assertion
    about isolation would be about the wrong directory."""
    from modules import config

    if os.path.realpath(config.DATA_DIR) != os.path.realpath(_TEST_DATA_DIR):
        pytest.exit(f"modules.config.DATA_DIR is {config.DATA_DIR}, not the test "
                    f"store {_TEST_DATA_DIR}: something imported it before "
                    "conftest set NMAS_DATA_DIR", returncode=2)
    yield


@pytest.fixture(scope="session", autouse=True)
def _import_the_application_first(_the_store_is_the_test_store):
    """Import the whole program before any test can patch it (register C20).

    Several modules bind a function by NAME at import
    (`from modules.settings_schema import get_setting`), so a module imported
    for the FIRST time while a test has that function monkeypatched keeps
    the test's stub for the rest of the process. Measured: `test_onboard_plan`'s
    `lab` fixture replaces `settings_schema.get_setting` with a lambda
    answering unlisted keys with the schema default, and when it ran before
    anything had imported `app`, `modules.integrations.base` was first
    imported inside that fixture. Every later `get_config()` then read settings
    through the lambda, and the Kea route echoed `kea_username` as `''`
    after writing it correctly. The full suite never showed it, because an
    earlier test always imported `app` first. A subset in another order
    failed every time.

    The program imports everything at start-up, so the harness does too.

    **And it takes the app's log file back off.** Importing `app` attaches a
    RotatingFileHandler for `logs/device_manager.log` to the ROOT logger, in
    whatever checkout the suite runs in. Measured on the host 2026-09-26: a
    suite run there on 2026-09-23 wrote fixture lines into the live app log,
    24 of them ERRORs from `save_golden` refusing devices called `BRAND-NEW`
    and `never-seen` on a list called `Lab`. That log is the channel
    `nmas-netbox-modified` counts recorder failures from (C5), so a test run
    would read as failures of the running app.
    """
    import importlib
    import logging
    import os as _os
    import pkgutil

    # A PROBE run (tests/test_suite_bound.py drives the real runner over a one-test file
    # with a 5 s bound) skips the whole-program import: its start would otherwise grow with
    # the program, and on CI's cold, two-core runner it passed the bound (run #312,
    # 2026-10-02, two modules after the last pass). The isolation this import buys is for
    # the real suite; a probe's one trivial test patches nothing.
    if _os.environ.get("NMAS_PROBE_RUN") == "1":
        return

    import app  # noqa: F401
    import modules
    import routes

    # **"The program imports everything at start-up" is false for LAZY
    # imports** (2026-09-28, the laptop's first 24-worker run). `app` loads
    # `modules.agent_timers` only inside the functions that use it, so the
    # first importer on an xdist worker could be a fixture that had just
    # patched `config.DATA_DIR` (`test_drift_routes`'s client: DATA_DIR, then
    # `monkeypatch.setattr("modules.agent_timers.save", ...)`, which imports
    # the module to patch it). The module then bound `_TIMERS_FILE` inside
    # that test's tmp_path for the rest of the worker, and
    # `test_derived_paths_follow_it` failed on whichever worker drew both.
    # Serial runs and 4 workers had always imported it earlier by chance.
    # So every module and route is imported here, before any test: 117,
    # measured to start no thread.
    for pkg in (modules, routes):
        for info in pkgutil.walk_packages(pkg.__path__, pkg.__name__ + "."):
            importlib.import_module(info.name)

    # **And it initialises the store, as the first page load does** (C43,
    # C45). The first read of the device-list config creates the default
    # list, so whichever test happened to run first was charged with it by
    # the per-test store guard: `test_newest_content_wins` errored when its
    # file ran alone and passed in the full suite, and under 4 xdist workers
    # 83 and 107 tests were charged with it (2026-09-26). A real install is
    # initialised before anybody uses it; so is the harness, once.
    from modules import device
    device._load_device_lists_config()

    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "baseFilename", "").endswith("device_manager.log"):
            root.removeHandler(handler)
            handler.close()

    # **And the app's log is read from the store, never the checkout** (C1763): Settings ›
    # Installation's log page drew the checkout's real `logs/device_manager.log`, so its
    # verdict in tests/test_display_names_drawn.py, test_v2_brand.py and the v2 walk
    # depended on where the checkout lives and what last wrote there (on 2026-11-24 its last
    # 500 lines held 1,568 earlier runs' `actor=test-person` request lines). The path is the
    # current store's `logs/` (read at each call, so a test's own store is its own), absent
    # until a test writes one, as on a fresh install; a test planting a log still patches it.
    from modules import app_log, config
    app_log.path = lambda: _os.path.join(config.DATA_DIR, "logs", "device_manager.log")


#: The person every test is, unless it asks for the real identity layer.
TEST_PERSON = "test-person@example.invalid"


def active_list() -> str:
    """The network the test's fixture made the installation's active list: what a test's
    pipeline context carries as its caller's network where the test names none of its own
    (C1140: the pipeline refuses a run naming no network, as every production caller names
    one)."""
    from modules import config

    return config.get_current_list_name()


@pytest.fixture(autouse=True)
def _a_verified_person_by_default(request, monkeypatch):
    """Every request in a test comes from a verified PERSON, by default.

    P.3 put one identity gate in front of every mutating route
    (`modules/route_gates.py`). Before it, most of the suite POSTed to routes
    with no identity at all and passed only because those routes had no gate,
    which is register B12 seen from the test side. So the harness now says
    who is asking, and a test that is ABOUT identity opts out with
    ``@pytest.mark.real_identity`` and meets the real ``identify()``.

    This patches ``identify`` and nothing below it, so ``may()``, the service
    rules and the refusal shapes still run for real on every gated request.
    """
    if request.node.get_closest_marker("real_identity"):
        yield
        return
    from modules import identity

    person = identity.Identity(actor=TEST_PERSON, email=TEST_PERSON,
                               kind="person", verified=True, outcome="ok",
                               peer="198.51.100.7", peer_trusted=True,
                               header_present=True, verification="access")
    monkeypatch.setattr(identity, "identify", lambda _request: person)
    yield


@pytest.fixture(autouse=True)
def _no_retry_thread_by_default(request, monkeypatch):
    """No test starts the heal retry's own thread, by default (C4464).

    Turning a network's self-healing to Auto starts `heal.retry.run_soon`, a daemon thread
    that runs the retry pass after the switch answers. In a test that thread outlived the test
    and wrote ``heal/incidents.json`` into the NEXT test's store on the same worker, so that
    test failed at teardown for a write it never made: C4252 (CI #2208, tests/test_heal_tab_v2.py)
    and again C4464 (CI #2487, tests/test_heal_batch.py's strip test, the next test failing).
    Eight files each stood it in for themselves; a file that forgot leaked. So it is stood in
    here for every test, a no-op; a test about the thread itself opts out with
    ``@pytest.mark.real_retry_thread`` and joins what it starts. A test that patches
    `run_soon` itself (to record the starts) replaces this stand-in as before."""
    if request.node.get_closest_marker("real_retry_thread"):
        yield
        return
    from modules.heal import retry

    monkeypatch.setattr(retry, "run_soon", lambda *a, **k: None)
    yield


@pytest.fixture(autouse=True)
def _a_typical_provider_token_count(monkeypatch):
    """The gateway asks the provider's token count before every call (C1898,
    `anthropic_adapter.count_tokens`); no test reaches a provider, so by default the count is
    answered here as the provider would answer it for a typical request: its characters over
    `TYPICAL_CHARS_PER_TOKEN` (the median of the 10,395 recorded calls' real input,
    2.585 characters a token, the calibration of 2026-10-28). A test about the count hands the
    gateway its own (``count=``) or replaces this; a call with a fake *session* (the adapter's
    own tests) runs the real function against that session."""
    import json as _json

    from modules.ai import anthropic_adapter as A

    real = A.count_tokens

    def typical(body, api_key, *, session=None, **kw):
        if session is not None:
            return real(body, api_key, session=session, **kw)
        chars = len(_json.dumps(A.count_body(body), ensure_ascii=False))
        return A.Count(tokens=int(chars / TYPICAL_CHARS_PER_TOKEN) + 1, latency_s=0.01)
    monkeypatch.setattr(A, "count_tokens", typical)
    yield


#: The default fake count's characters a token (`_a_typical_provider_token_count`).
TYPICAL_CHARS_PER_TOKEN = 2.585


@pytest.fixture(autouse=True)
def _device_cards_are_singular(request, monkeypatch):
    """C408 (the operator, 2026-10-04): a device page's card names its one device, never the
    fleet's "N of N device(s)", "devices you tick" or "for each". Every card
    `routes/device_v2.py` answers, in any test, is read for those words (`tests/singular_cards`),
    and the test fails naming each phrase in its sentence. A test about the guard itself opts out
    with ``@pytest.mark.fleet_words_allowed``."""
    if request.node.get_closest_marker("fleet_words_allowed"):
        yield
        return
    import routes.device_v2 as dv
    from tests.singular_cards import fleet_words

    found, real = [], dv._strict

    def strict(resp, code=200):
        if isinstance(resp, str):
            found.extend(fleet_words(resp))
        return real(resp, code)
    monkeypatch.setattr(dv, "_strict", strict)
    yield
    assert not found, ("a device card speaks of the fleet (C408): "
                       + "; ".join(f"{w!r} in “{ctx}”" for w, ctx in dict.fromkeys(found)))


@pytest.fixture(autouse=True)
def _no_background_arrival_watch(monkeypatch):
    """C420 (the operator, 2026-10-04): a test that runs a combined deploy started the arrival
    watch's 15-minute loop, a daemon thread that outlived the test and ran in the worker beside
    every later test, the browser tests' served app included. In the suite the watch is kept
    and its loop never starts (every arrival-watch test drives `observe` itself, with
    `thread=False`), and the watches end with the test."""
    from modules import arrival_watch

    real = arrival_watch.start
    monkeypatch.setattr(arrival_watch, "start",
                        lambda job_id, sent, **kw: real(job_id, sent, **dict(kw, thread=False)))
    yield
    with arrival_watch._lock:
        arrival_watch._watches.clear()


@pytest.fixture(autouse=True)
def _host_step_loki_answers_start_empty():
    """`host_steps._loki_first` keeps Loki's answers for the process (C1246); each test starts
    with none kept, so one test's Loki is never another's answer."""
    from modules import host_steps

    host_steps._LOKI_MEMO.clear()
    yield
    host_steps._LOKI_MEMO.clear()


@pytest.fixture(autouse=True)
def _prometheus_bounds_start_unread():
    """`history_promq` remembers Prometheus's bounds for the process, and a live store's
    retention is read from them (C829, `kept_seconds`); each test starts with none read, so
    one test's Prometheus never sets another's retention."""
    from modules import history_promq

    history_promq.forget()
    yield
    history_promq.forget()


@pytest.fixture(autouse=True)
def _deploy_receipts_go_to_a_temp_file(request, monkeypatch, tmp_path):
    """Every deploy and restore apply appends a receipt per device (C60), into
    the list's directory. In the suite that is the shared test store, so each
    test that drives an apply would leave a file there, which the store guard
    rightly refuses. The receipt goes to THIS test's own directory instead,
    where a test can read it back (`receipts.read`). The rotation record's
    fixture below is the precedent. A test about the real path opts out with
    ``@pytest.mark.real_receipts_path``."""
    if request.node.get_closest_marker("real_receipts_path"):
        yield
        return
    from modules.nsot import receipts

    monkeypatch.setattr(receipts, "path_for",
                        lambda list_name: str(tmp_path / f"{list_name}__deploy_receipts.jsonl"))
    yield


@pytest.fixture(autouse=True)
def _rotation_record_goes_to_a_temp_file(monkeypatch, tmp_path):
    """Every rotate() and persist() appends to the rotation record (P.3 step
    12), and in the suite DATA_DIR is this checkout's data/: a test run would
    write fixture rotations where a person reads real ones (C26's rule)."""
    from modules.nsot import credential_rotation
    monkeypatch.setattr(credential_rotation, "_rotation_record_path",
                        lambda: str(tmp_path / "rotation_audit.jsonl"))
    yield


@pytest.fixture(autouse=True)
def _fresh_device_label_measurement(monkeypatch):
    """When Loki's `device` label began (C722) is measured once an hour per process; a fake Loki
    answering every query with lines would otherwise leave its answer to the next test."""
    from modules import device_logs

    monkeypatch.setattr(device_logs, "_LABEL", {"since": None, "asked": None})


#: The syslog job the suite's Loki fixtures hold: every capture under tests/fixtures/loki was
#: read from the lab's Loki, whose one syslog job this is. The product MEASURES the job from
#: Loki (C820, `device_logs.syslog_jobs`, once an hour per Loki); a fake Loki answering every
#: query with its captured lines cannot answer that count, so every test is given the
#: captures' job, and a test of the measurement takes `syslog_job_measured`.
CAPTURED_SYSLOG_JOB = "network_syslog"
_REAL = {}


@pytest.fixture(autouse=True)
def _syslog_job_of_the_captures(monkeypatch):
    from modules import device_logs

    _REAL.setdefault("syslog_jobs", device_logs.syslog_jobs)
    monkeypatch.setattr(device_logs, "_JOBS", {})
    monkeypatch.setattr(device_logs, "syslog_jobs",
                        lambda client=None, now=None: [CAPTURED_SYSLOG_JOB])


@pytest.fixture
def syslog_job_measured(monkeypatch):
    """The real measurement of the syslog job (C820), its memory empty."""
    from modules import device_logs

    monkeypatch.setattr(device_logs, "syslog_jobs", _REAL["syslog_jobs"])
    monkeypatch.setattr(device_logs, "_JOBS", {})


#: The label key every test's process holds (C3458), as an installed one is held once read:
#: the product makes its key only at Mercury's start (`display_names.install_label_key`), never
#: on a read, so a test that builds an AI request naming a person has one without any test's
#: run writing the store. A test of the key itself takes it away (`monkeypatch.delitem`).
PLANTED_LABEL_KEY = b"test-installation-label-key-c3458"


@pytest.fixture(autouse=True)
def _a_label_key_installed(monkeypatch):
    """Each test holds `PLANTED_LABEL_KEY` in `display_names._LABEL_KEY` (put back as it was
    after), so no test's labels depend on which test asked for the key first, and none writes
    the store to make one (C3458)."""
    from modules import display_names

    monkeypatch.setitem(display_names._LABEL_KEY, "key", PLANTED_LABEL_KEY)


@pytest.fixture(autouse=True)
def _fresh_redaction_cache():
    from modules import redact

    redact.invalidate_cache()
    redact.reset_health()
    yield
    redact.invalidate_cache()
    redact.reset_health()


#: Tests allowed to create paths in the store, each with the finding that
#: makes it so. Capped, and each one must still create something (no ghosts):
#: an exemption that outlives its reason is the check switched off quietly.
#: Empty since 2026-10-17 (P7-23): `GET /templates`, the last GET that wrote to the store,
#: left with today's template editor, so the test that calls every argument-free GET creates
#: nothing (C33 closed).
STORE_WRITERS_EXEMPT: dict = {}
assert len(STORE_WRITERS_EXEMPT) <= 3

#: Tests allowed to REWRITE or delete a file already in the store (C571), each with its reason;
#: none today (measured 2026-10-08: 0 of 9,490). Capped as the writers are.
STORE_REWRITERS_EXEMPT: dict = {}
assert len(STORE_REWRITERS_EXEMPT) <= 3

#: Test modules whose fixtures share a reader's stored value across tests ON PURPOSE (module or
#: session scope), each with the stores it shares and why (C1522). Only these may leave a
#: reader store for the next test, and only of the module; every other test that leaves one
#: fails. Shrinks only, and each entry must still leave something (no ghosts).
READER_STORES_SHARED: dict = {}
assert len(READER_STORES_SHARED) <= 3


#: The threads that store a reader's value after the call that started them returns: the
#: post-commit hooks (`remote-publication` re-reads after every commit), runs on request
#: (`reader_job.request_run`, the update check's `app-pushed`), wakes that wait for a run in
#: flight, and the Remote card's re-read. By the names their starters give them.
LATE_STORE_WRITERS = ("nsot-post-commit", "nsot-hook-", "request:", "wake-after:",
                      "remote-publication-reread")


@pytest.fixture
def reader_stores_in_tmp(tmp_path, monkeypatch):
    """Every reader's stored value under this test's own folder (C1522): `reader_job` reads and
    writes through `store_path`, looked up at call time, so a value the test writes, or a
    reader the code under test wakes, never reaches the session's store. A module whose tests
    write stores, or wake readers that do, uses it (`pytestmark`).

    Its teardown first joins every late store writer the test started, while the path is still
    patched (C1522's CI run 1057: `test_update_button` left `app-pushed`, `test_ztp_onboarding`
    and `test_dhcp_leases` left `remote-publication`, each written by a thread that ended after
    the test, on CI's slower runners, and passed in the local gate). The bound is the
    post-commit hooks' own exit join (`hooks._EXIT_JOIN_SECONDS`); a writer still running
    after it fails the test naming it, rather than writing into a later test's store."""
    import threading

    from modules import reader_job
    from modules.nsot import hooks

    before = set(threading.enumerate())
    root = tmp_path / "readers"
    monkeypatch.setattr(reader_job, "store_path", lambda name: str(root / f"{name}.json"))
    yield root
    import time

    deadline = time.monotonic() + hooks._EXIT_JOIN_SECONDS
    writers = [t for t in threading.enumerate()
               if t not in before and t.name.startswith(LATE_STORE_WRITERS)]
    for t in writers:
        t.join(max(0.0, deadline - time.monotonic()))
    running = [t.name for t in writers if t.is_alive()]
    assert not running, (
        f"still storing after {hooks._EXIT_JOIN_SECONDS} s: {', '.join(running)}; a test using "
        "reader_stores_in_tmp waits for the writers it started before its path is put back "
        "(C1522)")


@pytest.fixture(autouse=True)
def _no_test_leaves_a_reader_store(request):
    """No test may leave a reader's stored value behind (C1522, the operator, 2026-10-21).

    A reader stores its last value in `<DATA_DIR>/readers/<name>.json`, and the test session's
    data directory lives for the whole session, so a value one test writes is read by every
    later test in its worker: `test_v2_brand` failed in a gate because an earlier test's
    `topology-graph` drew Mercury's own map node, and its `<title>`, into a fragment that
    otherwise has none. The lists guard above watches only the lists folder.

    Like that guard: every file under the readers folder is snapshotted with its bytes, and
    after the test anything created, rewritten or deleted is PUT BACK first (one offender must
    not become the next test's failure), then the test fails naming each store. A silent reset
    would hide the next leaker. Patch the store's path, or remove what the test wrote in its
    teardown."""
    import os

    from modules import config
    from tests import store_contents

    root = os.path.join(config.DATA_DIR, "readers")
    kept = store_contents.contents(root) if os.path.isdir(root) else {}
    yield
    now = store_contents.contents(root) if os.path.isdir(root) else {}
    created = sorted(set(now) - set(kept))
    changed = store_contents.changes(kept)
    store_contents.restore(kept, changed)
    for path in created:
        try:
            os.remove(path)
        except OSError:
            pass
    left = sorted({os.path.relpath(p, root) for p in created}
                  | {os.path.relpath(p, root) for p, _kind in changed})
    module = request.node.nodeid.split("::", 1)[0]
    shared = READER_STORES_SHARED.get(module)
    if shared:
        left = [n for n in left if n not in shared["stores"]]
    assert not left, (
        f"{request.node.nodeid} left reader store(s) behind in {root}: {', '.join(left)}. "
        "They are put back; remove what the test wrote in its teardown, or patch "
        "`modules.reader_job.store_path` (C1522).")


@pytest.fixture(autouse=True, scope="module")
def _no_module_leaves_a_reader_store(request):
    """The same rule for a module (C1522): a module-scoped fixture writes its store before any
    test's snapshot, so only the module's own start and end can see it left behind. A module
    in READER_STORES_SHARED shares its stores between its tests; it must still leave none."""
    import os

    from modules import config
    from tests import store_contents

    root = os.path.join(config.DATA_DIR, "readers")
    kept = store_contents.contents(root) if os.path.isdir(root) else {}
    yield
    now = store_contents.contents(root) if os.path.isdir(root) else {}
    created = sorted(set(now) - set(kept))
    changed = store_contents.changes(kept)
    store_contents.restore(kept, changed)
    for path in created:
        try:
            os.remove(path)
        except OSError:
            pass
    left = sorted({os.path.relpath(p, root) for p in created}
                  | {os.path.relpath(p, root) for p, _kind in changed})
    assert not left, (
        f"{request.node.nodeid} left reader store(s) behind after its last test, in {root}: "
        f"{', '.join(left)}. They are put back; a module fixture removes what it wrote (C1522).")


@pytest.fixture(autouse=True, scope="module")
def _no_module_leaves_device_holds():
    """The device holds' store (`device_ops`' lock files and their kept record of interrupted
    operations, under the session's `device_ops/`) put back as each module found it (C4222).
    Tests that hold a device in a child process and let it end holding (test_device_ops,
    test_device_holds_index, test_interrupted_operations, test_device_hold_key_and_probe,
    test_intent_match, measured 2026-11-24) left each record there, and every Needs attention
    page a later module computed in the same process drew it as "A deploy on r1 did not
    finish: the process ended while it held the device": 22 such rows moved a row's Open link
    in test_no_control_moves in the serial suite. A module may share its holds between its
    own tests; none outlives it. Put back, not failed: a hold a child leaves is often the
    test's own case."""
    import os

    from modules import config
    from tests import store_contents

    root = os.path.join(config.DATA_DIR, "device_ops")
    kept = store_contents.contents(root) if os.path.isdir(root) else {}
    yield
    now = store_contents.contents(root) if os.path.isdir(root) else {}
    store_contents.restore(kept, store_contents.changes(kept))
    for path in sorted(set(now) - set(kept)):
        try:
            os.remove(path)
        except OSError:
            pass


def _restart_record():
    """``{path: bytes or None}``: each of the restart record's files (`restarts.LINE_STORES`,
    the owner's own table) in the session's store, None when absent."""
    from modules import restarts

    out = {}
    for name in restarts.LINE_STORES:
        path = os.path.join(_TEST_DATA_DIR, name)
        try:
            with open(path, "rb") as fh:
                out[path] = fh.read()
        except FileNotFoundError:
            out[path] = None
    return out


def _put_back_the_restart_record(kept: dict, who: str) -> None:
    """Put each restart-record file back as *kept* holds it, then fail *who* naming each one
    that moved (C1864): put back first, so one leaker never becomes the next test's failure."""
    moved = []
    for path, data in kept.items():
        try:
            with open(path, "rb") as fh:
                now = fh.read()
        except FileNotFoundError:
            now = None
        if now == data:
            continue
        moved.append(os.path.basename(path))
        if data is None:
            os.remove(path)
        else:
            with open(path, "wb") as fh:
                fh.write(data)
    assert not moved, (
        f"{who} left the restart record changed in the session's store: {', '.join(moved)}. "
        "It is put back; a test that declares a window or records a restart points "
        "`modules.config.DATA_DIR` (or `modules.restarts._data`) at its own folder (C1864).")


@pytest.fixture(autouse=True)
def _no_test_leaves_a_restart_record(request):
    """No test may leave a planned-restart window, a window's end or a restart in the session's
    store (C1864). The store is one directory for the whole session, and a window is read by
    everything after it: Needs attention quiets a device's alert while a window covers it, and
    a device's History draws it. `test_history_one_timeline`'s `planted` declared two windows
    over the list Lab there, and `test_evidence_pack`'s r1 and r2, in a list also named Lab,
    then drew those windows in r1's History and lost r2's alert row, only when the paging
    tests (which use `planted`) ran first in the same process."""
    kept = _restart_record()
    yield
    _put_back_the_restart_record(kept, request.node.nodeid)


@pytest.fixture(autouse=True, scope="module")
def _no_module_leaves_a_restart_record(request):
    """The same rule for a module (C1864): a module-scoped fixture writes before any test's
    snapshot, so only the module's own start and end can see it."""
    kept = _restart_record()
    yield
    _put_back_the_restart_record(kept, f"{request.node.nodeid} (after its last test)")


def _outside_the_lists() -> tuple:
    """``({path: bytes}, {folder})``: every file and folder of the session's store outside
    LISTS_DIR (the store guard's, C571), the readers folder (C1522's), the restart record's
    files (C1864's) and the keys (C780), `.git` left out (C3783)."""
    from modules import restarts
    from modules.config import LISTS_DIR

    from modules import config

    # Left to their own guards, which fail a leaker and must see it first: the restart record
    # (C1864) and the readers' stored values (C1522); and the store's keys, which the program
    # loads once per process (C780), so removing one made on first use loses the key it holds.
    skip = {os.path.join(_TEST_DATA_DIR, name) for name in restarts.LINE_STORES} | {
        os.path.join(_TEST_DATA_DIR, os.path.basename(path))
        for path in (config.KEY_FILE, config.SECRET_KEY_FILE)}
    # The session's own lists folder, and LISTS_DIR as it reads now: a test's monkeypatch of
    # LISTS_DIR is undone AFTER this fixture's teardown (an earlier autouse fixture takes
    # `monkeypatch`), so the real folder is named here, never only by the patched name.
    lists = {os.path.join(_TEST_DATA_DIR, "lists"), LISTS_DIR,
             os.path.join(_TEST_DATA_DIR, "readers")}
    files, folders = {}, set()
    for folder, dirs, names in os.walk(_TEST_DATA_DIR):
        dirs[:] = [d for d in dirs if d != ".git" and os.path.join(folder, d) not in lists]
        folders.update(os.path.join(folder, d) for d in dirs)
        for name in names:
            path = os.path.join(folder, name)
            if path in skip:
                continue
            try:
                with open(path, "rb") as fh:
                    files[path] = fh.read()
            except OSError:
                continue
    return files, folders


def _put_back_outside_the_lists(kept: tuple) -> list:
    """Put the store outside the lists back as *kept* holds it (C3783): a file the test made is
    removed, one it changed or removed is written back as it was, a folder it made is removed.
    ``[(path, how)]`` what moved, for the guard's own test."""
    import shutil

    files, folders = kept
    now_files, now_folders = _outside_the_lists()
    moved = []
    for path in now_files:
        if path not in files:
            moved.append((path, "created"))
            try:
                os.remove(path)
            except OSError:
                pass
    for path, data in files.items():
        if now_files.get(path) != data:
            moved.append((path, "changed" if path in now_files else "deleted"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data)
    for folder in sorted(now_folders - folders, key=len, reverse=True):
        shutil.rmtree(folder, ignore_errors=True)
    return moved


@pytest.fixture(autouse=True)
def _no_test_leaves_a_record_for_the_next(request):
    """No record a test writes in the session's store outlives it (C3783). The store is one
    folder for the whole session on each worker, so a record one test leaves at its root (a
    credential profile, a held attention row, a drift run, an AI call, an acknowledgement, the
    settings; 1,084 tests left one, surveyed 2026-12-09) was read by every later test on that
    worker, and a test passed or failed by the order xdist gave it (CI #1740 after #1739). It
    is put back by content after each test, as C571 does the lists, without failing the test:
    a test's own records are its own to write, only never the next test's to read."""
    kept = _outside_the_lists()
    yield
    _put_back_outside_the_lists(kept)


@pytest.fixture(autouse=True)
def _no_test_writes_into_live_data(request):
    """No test may create a path in the store, except a named exemption.

    **Since 2026-09-26 the store is a temporary directory** (NMAS_DATA_DIR,
    set at the top of this file), and the live `data/` is guarded for the
    whole session by `pytest_sessionfinish`. What this per-test check now
    catches is a test, or the product path it drives, WRITING where it should
    only read. That is how it found `/deploy/plan` and the onboarding plan
    creating directories, the moment the store stopped being pre-populated
    with the residue that hid them.

    History, from when it watched the live store:

    Found while building the intent editor. A fixture called
    ``save_golden("lab", ...)`` **before** monkeypatching
    ``get_list_data_dir``, so the call resolved its own path and wrote
    ``data/lists/lab/config_repo/golden/s4.cfg`` into the working checkout.
    The list name was arbitrary — had it been ``default`` it would have
    written into the live list, whose goldens are the record of a real
    network.

    ``data/`` is gitignored, so nothing would have reached a commit and
    nothing would have said a word.

    This is the same rule as "no test touches a live network", applied to the
    other thing a test can reach.

    It compares the set of FILES, not of list directories. A first version
    compared directory names and did not catch the very bug it was written
    for: `lab` already existed, so writing a new golden into it changed no
    name. Verified by reintroducing the bug and watching the guard pass —
    which is the only way to know a guard guards anything.
    """
    import os

    from modules.config import LISTS_DIR

    def _snapshot():
        """Directories AND files.

        The first version compared directory names and missed a golden
        written into a list that already existed. The second compared files
        and missed a list directory created with nothing in it —
        `get_list_data_dir()` calls `os.makedirs()`, so merely *resolving* a
        path for an unknown list leaves one behind.

        Each version caught what the other missed, which is the argument for
        the union rather than for choosing between them.
        """
        found = set()
        for root, dirs, files in os.walk(LISTS_DIR):
            # `.git` inside a config_repo churns on any read (gc, logs, index
            # refreshes) and is not what a test polluting live data leaves.
            if os.sep + ".git" in root:
                continue
            for name in dirs:
                if name != ".git":
                    found.add(os.path.join(root, name) + os.sep)
            for name in files:
                found.add(os.path.join(root, name))
        return found

    from tests import store_contents

    before = _snapshot()
    # C571: the bytes of every file already there, so a rewrite or a deletion is seen too.
    kept = store_contents.contents(LISTS_DIR)
    yield
    created = sorted(_snapshot() - before)
    changed = store_contents.changes(kept)
    # Put them back first: one offender must never become the next test's failure (CI #516).
    store_contents.restore(kept, changed)
    rewrote = ""
    if request.node.nodeid in STORE_REWRITERS_EXEMPT:
        rewrote = ("" if changed else f"{request.node.nodeid} is exempt from the store's content "
                   "check and changed nothing: remove the exemption")
    elif changed:
        rewrote = (f"this test changed what was already in the store: "
                   + "; ".join(f"{os.path.relpath(p, LISTS_DIR)} {kind}"
                               for p, kind in changed[:5])
                   + ". It is put back; patch `modules.config.get_list_data_dir` (or the "
                   "store's path) before writing (C571).")

    # Clean up what THIS test created, then report it.
    #
    # Without the cleanup only the first offender in a run is visible: every
    # later one finds the directory already there and the guard says nothing.
    # Removing it makes one pass name them all, and it removes only paths
    # that did not exist when this test started.
    import shutil

    for path in sorted(created, key=len, reverse=True):
        try:
            if path.endswith(os.sep):
                shutil.rmtree(path.rstrip(os.sep), ignore_errors=True)
            elif os.path.exists(path):
                os.remove(path)
        except OSError:
            pass

    exempt = STORE_WRITERS_EXEMPT.get(request.node.nodeid)
    if exempt:
        assert created, (f"{request.node.nodeid} is exempt from the store guard "
                         f"({exempt}) and created nothing: remove the exemption")
        assert not rewrote, rewrote
        return
    assert not created, (
        f"this test created {created[:5]} in the store "
        f"({LISTS_DIR}). Patch `modules.config.get_list_data_dir` BEFORE "
        f"anything that resolves a path through it — `get_list_data_dir()` "
        f"calls os.makedirs(), so merely resolving a path is enough.")
    assert not rewrote, rewrote


@pytest.fixture
def intent_matches(monkeypatch):
    """Every capture reads as MATCHING its committed intent, for tests about
    baseline MECHANICS (tags, hooks, coverage, messages).

    Since 2026-09-27 a baseline needs every capture to match committed intent
    (register C89 (c)), and a fixture device with no committed intent is
    `unknown`, which correctly earns nothing. The comparison itself is tested
    against real renders in `test_intent_match.py`. A test that uses this AND
    asserts a denial on intent grounds would be testing nothing, so none does."""
    from modules.nsot import intent_match as im

    monkeypatch.setattr(im, "intent_match",
                        lambda repo, list_name, hostname, config_text, platform="", **_kw: {
                            "state": "match", "adds": 0, "removes": 0, "reordered": 0,
                            "lines": [], "why": ""})


# ---------------------------------------------------------------------------
# What was running when a bound fired (scripts/nmas-test)
# ---------------------------------------------------------------------------
#
# A timeout that fires should say WHERE it hung (the operator, 2026-09-28):
# the difference between a five-minute diagnosis and an hour. nmas-test sets
# NMAS_TEST_INFLIGHT to a directory; each test process (the main one, or each
# xdist worker) keeps the test it has started in `running-<process>` and
# clears it when that test finishes, and dumps every thread's stack into
# `stack-<process>` when the bound's SIGTERM arrives. A plain `pytest` run
# sets nothing and this is inert.
#
# The per-TEST bound is pytest.ini's `faulthandler_timeout`, which dumps the
# stack of a single test that runs too long without stopping the run.

def _inflight_file(kind):
    d = os.environ.get("NMAS_TEST_INFLIGHT", "")
    if not d or not os.path.isdir(d):
        return ""
    return os.path.join(d, f"{kind}-{os.environ.get('PYTEST_XDIST_WORKER', 'main')}")


def _register_stack_dump(session):
    """Called from pytest_sessionstart above: a second hook of the same name
    in this file would silently replace the first (C90's shape, a name for a
    key), and with it the confinement check."""
    path = _inflight_file("stack")
    if path:
        import faulthandler
        import signal

        # Kept open for the process's life: faulthandler writes from the
        # signal handler to this descriptor. To a FILE, because pytest's fd
        # capture owns stderr while a test runs, and a dump into the capture
        # is lost with the process. chain=True: the SIGTERM still ends it.
        fh = open(path, "w", encoding="utf-8")
        session.config._nmas_stack_file = fh
        faulthandler.register(signal.SIGTERM, file=fh, all_threads=True, chain=True)


def pytest_runtest_logstart(nodeid, location):
    from tests import run_history

    run_history.record(nodeid)
    path = _inflight_file("running")
    if path:
        import time

        # A test outside the rootdir has a nodeid with no file ("::name"); the
        # location's path names it, so the report never loses the file.
        name = f"{location[0]}{nodeid}" if nodeid.startswith("::") else nodeid
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"{name}\t{time.time():.0f}\n")


def pytest_runtest_logreport(report):
    """WHEN the tests finished, recorded by the process that sees every report
    (the controller under xdist, else the one process): the number done and the
    time of the last, rewritten as each finishes. A timeout with no test in
    progress then says whether the tests had finished and how long ago, so
    the time spent at the session's end is a number, not a guess (the
    operator, 2026-10-01, run #241)."""
    import time

    if report.when != "teardown" or _is_worker():
        return
    _PROGRESS["done"] += 1
    _PROGRESS["last"] = time.time()
    path = _inflight_file("progress")
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"{_PROGRESS['done']}\t{_PROGRESS['last']:.1f}\n")


_PROGRESS = {"done": 0, "last": None}


def _is_worker() -> bool:
    return bool(os.environ.get("PYTEST_XDIST_WORKER"))


def pytest_unconfigure(config):
    """The run's two numbers, said last (and annotated in CI, where the log
    needs authentication and annotations do not): when the last test finished
    after the start, and how long the session took to END after it
    (coverage's report, fixture teardown, worker shutdown). The bound is
    judged against both (the operator: "so we know how close it sits to the
    limit")."""
    import time

    t0 = getattr(config, "_nmas_t0", None)
    if _is_worker() or t0 is None or _PROGRESS["last"] is None:
        return
    now = time.time()
    line = (f"nmas-test timing: {_PROGRESS['done']} test(s); the last finished "
            f"{_PROGRESS['last'] - t0:.0f} s after the session started, and the session "
            f"ended {now - _PROGRESS['last']:.0f} s after that ({now - t0:.0f} s in all; "
            f"the bound is {os.environ.get('NMAS_TEST_TIMEOUT', '300')} s)")
    import sys
    sys.stderr.write(line + "\n")
    _ci_annotate("notice", "suite timing", line)


def pytest_runtest_logfinish(nodeid, location):
    path = _inflight_file("running")
    if path:
        open(path, "w", encoding="utf-8").close()
