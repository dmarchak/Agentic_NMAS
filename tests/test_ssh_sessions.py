"""C97: the tool counts, attributes, bounds and closes its own SSH sessions.

It locked itself out of r2 (2026-09-27): all five vty lines held by its own
idle sessions, SSH refused, the device reading offline while nothing was
wrong with it. Every deploy and restore left its pipeline pool open, the
capture reader left one per read, and nothing counted them. A dropped
Netmiko reference is not a closed session: paramiko's thread keeps it
until the device's `exec-timeout` (10 minutes, measured on a C8000v and a
vIOS).

Netmiko is faked at its own boundary, so `open_ssh()` and every caller run
for real.
"""

import ast
import logging
import os
import threading

import pytest

from modules import connection as C
from tests import source_index
from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IP = "192.0.2.12"


class FakeConn:
    opened = []

    def __init__(self, **params):
        self.params = params
        self.disconnected = False
        FakeConn.opened.append(self)

    def enable(self):
        if FakeConn.fail_enable:
            raise RuntimeError("enable refused")

    def find_prompt(self):
        return "r2#"

    def send_command(self, cmd, **kw):
        return "hostname r2\nend\n"

    def is_alive(self):
        return not self.disconnected

    def disconnect(self):
        self.disconnected = True


FakeConn.fail_enable = False


@pytest.fixture(autouse=True)
def fake_netmiko(monkeypatch):
    import netmiko

    FakeConn.opened = []
    FakeConn.fail_enable = False
    monkeypatch.setattr(netmiko, "ConnectHandler", FakeConn)
    monkeypatch.setattr(C, "vty_lines", lambda ip: (5, "the test's device"))
    C._sessions.clear()
    yield
    C._sessions.clear()
    # Clearing the count leaves the sessions' cross-process slot locks held; released here, the
    # tests' own (tests/ssh_slot_guard.py fails a test that leaves one).
    from tests import ssh_slot_guard
    ssh_slot_guard.release()


def _params(ip=IP):
    return {"device_type": "cisco_xe", "ip": ip, "username": "u", "password": "p",
            "secret": "p", "port": 22, "fast_cli": False}


def _device(ip=IP):
    from modules import device

    enc = device.fernet.encrypt(b"pw").decode()
    return {"hostname": "r2", "ip": ip, "device_type": "cisco_xe", "username": "u",
            "password": enc, "secret": enc}


class TestEverySessionIsCounted:
    def test_open_counts_and_disconnect_releases(self):
        conn = C.open_ssh(_params(), owner="test:one")
        assert C.held_sessions()[IP]["held"] == 1
        assert C.held_sessions()[IP]["sessions"][0]["owner"] == "test:one"
        conn.disconnect()
        assert IP not in C.held_sessions()

    def test_open_and_close_name_the_device_and_the_owner(self, caplog):
        caplog.set_level(logging.INFO, logger="modules.connection")
        C.open_ssh(_params(), owner="test:named").disconnect()
        text = caplog.text
        assert f"ssh: opened {IP} for test:named" in text
        assert f"ssh: closed {IP} for test:named" in text

    @pytest.mark.parametrize("ip", [IP, "2001:db8::12"])
    def test_a_failed_connect_frees_its_slot_and_the_log_says_why(self, ip, monkeypatch,
                                                                  caplog):
        """A connect that fails gives its slot back, and the log line a person reads names
        the reason, the device and the owner (open_ssh mutants 79, 83, 84: the reason None,
        or its words changed)."""
        import netmiko

        def refused(**params):
            raise OSError("TCP connection to device failed.")
        monkeypatch.setattr(netmiko, "ConnectHandler", refused)
        caplog.set_level(logging.INFO, logger="modules.connection")
        with pytest.raises(OSError):
            C.open_ssh(_params(ip), owner="test:failing")
        assert f"ssh: connect failed {ip} for test:failing" in caplog.text, caplog.text
        assert not C._sessions.get(ip), "the slot is given back"

    def test_the_close_passes_its_arguments_to_the_driver_unchanged(self, monkeypatch):
        """The counted close wraps the driver's own `disconnect`, passing what it is given
        through as given (open_ssh mutants 97, 98: the positional or the keyword arguments
        dropped)."""
        import netmiko

        got = []

        class Recording(FakeConn):
            def disconnect(self, *args, **kwargs):
                got.append((args, kwargs))

        monkeypatch.setattr(netmiko, "ConnectHandler", Recording)
        conn = C.open_ssh(_params(), owner="test:closing")
        conn.disconnect("now", wait=0)
        assert got == [(("now",), {"wait": 0})]
        assert IP not in C.held_sessions()

    def test_an_owner_is_attributed_when_the_caller_names_none(self):
        """The owner is the first frame outside modules.connection: here, this test.

        Under the weekly mutation measurement every function of the module is called through
        the tool's own wrapper, so THAT is the first frame outside the module, whoever asked
        (scheduled run 71, 2026-11-08, ended on this test before any mutant ran: C2895). There
        the owner is held to be the wrapper's frame: still named, still never a frame of
        modules.connection itself, so a mutant that stops walking out of the module fails."""
        C.open_ssh(_params())
        owner = C.held_sessions()[IP]["sessions"][0]["owner"]
        if any("__mutmut_" in name for name in vars(C)):
            module, _, function = owner.partition(":")
            assert module.split(".")[0] == "mutmut" and function, owner
        else:
            assert owner.endswith("test_ssh_sessions:"
                                  "test_an_owner_is_attributed_when_the_caller_names_none"), owner


class TestTheBudgetKeepsALineForAPerson:
    def test_a_five_line_device_allows_four_and_refuses_the_fifth_by_name(self):
        held = [C.open_ssh(_params(), owner=f"op{i}") for i in range(4)]
        with pytest.raises(C.SessionBudgetExceeded) as exc:
            C.open_ssh(_params(), owner="op5")
        msg = str(exc.value)
        assert "holds 4 (op0, op1, op2, op3)" in msg
        assert "keeping 1 free for a person" in msg and "5 vty line(s)" in msg
        held[0].disconnect()
        C.open_ssh(_params(), owner="op5")          # a line freed, so allowed again
        assert len(FakeConn.opened) == 5, "the refused open never reached the device"

    def test_the_vty_count_is_read_from_real_configs(self):
        fleet = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")
        read = lambda h: open(os.path.join(fleet, f"{h}.cfg"), encoding="utf-8").read()
        assert C._count_vty_lines(read("r2")) == 5        # line vty 0 / 1 / 2 4
        assert C._count_vty_lines(read("s1")) == 16       # line vty 0 4 / 5 15
        assert C._count_vty_lines("hostname x\n") == 0    # unknown, never generous


def test_counting_a_device_s_vty_lines_writes_nothing_and_imports_no_agent():
    """C97's budget read the golden through the agent's lookup, whose import
    creates directories: every session from a read-only CLI touched the
    store, and `nmas-capture-output`'s audit hook caught it on the host. Run
    in a child with an audit hook, so the harness's own imports cannot hide
    it."""
    import subprocess
    import sys

    code = ("import sys, os\n"
            f"sys.path.insert(0, {ROOT!r})\n"
            "writes = []\n"
            "def hook(event, args):\n"
            "    if event in ('os.mkdir', 'os.rename', 'os.remove') or (\n"
            "        event == 'open' and len(args) > 1 and args[1] and any(c in str(args[1]) for c in 'wax+')):\n"
            "        writes.append((event, str(args[0])))\n"
            "from modules import connection as C\n"
            "sys.addaudithook(hook)\n"
            "print(C.vty_lines('192.0.2.77'))\n"
            "print('agent imported:', 'modules.ai_assistant' in sys.modules)\n"
            "print('writes:', [w for w in writes if '/data' in w[1] or 'nmas-test-data' in w[1]])\n")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env=dict(os.environ), timeout=60).stdout
    assert "(5, 'IOS default: the saved config does not say')" in out, out
    assert "agent imported: False" in out, out
    assert "writes: []" in out, out


class TestOperationsCloseWhatTheyOpen:
    def test_the_capture_reader_closes_its_session(self):
        import routes.golden as rg

        text, error = rg._read_running(_device())
        assert error == "" and text
        assert FakeConn.opened and all(c.disconnected for c in FakeConn.opened)
        assert C.held_sessions() == {}

    def test_verify_device_connection_closes_when_enable_raises(self):
        FakeConn.fail_enable = True
        with pytest.raises(RuntimeError):
            C.verify_device_connection(IP, "u", "p", "p", "cisco_ios")
        assert FakeConn.opened[0].disconnected and C.held_sessions() == {}

    @pytest.mark.parametrize("raises", [False, True], ids=["completes", "raises"])
    def test_a_pipeline_run_closes_its_pool(self, monkeypatch, raises):
        """The pipeline's pool is the run's own: closed when the run ends,
        whether it completes or raises. Each deploy and restore left one."""
        import routes.deploy as rd
        from modules import pipeline

        monkeypatch.setattr("modules.nsot.deploy.prepare_for_deploy",
                            lambda a: {"config": "hostname r2\n"})
        monkeypatch.setattr("modules.nsot.deploy.merge_commands",
                            lambda intended, captured: ["hostname r2"])
        monkeypatch.setattr("modules.nsot.deploy.assert_merge_only", lambda c, i: None)

        def run(self):
            C.get_persistent_connection(_device(), self.ctx.connections_pool,
                                        self.ctx.pool_lock)
            assert C.held_sessions()[IP]["held"] == 1
            if raises:
                raise RuntimeError("the pipeline broke")
            self.ctx.final_status = "success"
            return self.ctx
        monkeypatch.setattr(pipeline.PipelineRunner, "run", run)

        class Artifact:
            device = "r2"
        rd._deploy_one({"artifact": Artifact(), "fresh": "hostname x\n"}, "Lab",
                       {"r2": _device()})
        assert C.held_sessions() == {}, C.held_sessions()
        assert FakeConn.opened and FakeConn.opened[0].disconnected


class TestIdlePooledSessionsAreClosedByTheTool:
    def test_an_idle_pooled_session_is_closed_and_leaves_its_pool(self):
        pool, lock = {}, threading.Lock()
        C.get_persistent_connection(_device(), pool, lock)
        for info in C._sessions[IP].values():
            info["last_used"] -= C.IDLE_REAP_SECONDS + 1
        assert C.reap_idle() == 1
        assert IP not in pool and C.held_sessions() == {}

    def test_a_used_session_is_not_idle(self):
        pool, lock = {}, threading.Lock()
        conn = C.get_persistent_connection(_device(), pool, lock)
        for info in C._sessions[IP].values():
            info["last_used"] -= C.IDLE_REAP_SECONDS + 1
        conn.send_command("show clock")              # through the lock: touched
        assert C.reap_idle() == 0 and IP in pool

    def test_a_session_in_use_is_skipped_never_waited_for(self):
        pool, lock = {}, threading.Lock()
        C.get_persistent_connection(_device(), pool, lock)
        for info in C._sessions[IP].values():
            info["last_used"] -= C.IDLE_REAP_SECONDS + 1
        held = threading.Event()
        release = threading.Event()

        def hold():
            with C.get_device_send_lock(IP):
                held.set()
                release.wait(5)
        t = threading.Thread(target=hold)
        t.start()
        held.wait(5)
        try:
            assert C.reap_idle() == 0 and IP in pool
        finally:
            release.set()
            t.join()

    @pytest.mark.parametrize("ip", [IP, "2001:db8::12"])
    def test_a_session_whose_pool_is_busy_is_skipped_never_waited_for(self, ip):
        """The pool's lock reaches the session's record, so the reaper skips a pool someone
        holds rather than taking a session out of it under them (open_ssh mutants 25, 29: the
        lock dropped at the claim, and the busy pool's session was reaped)."""
        pool, lock = {}, threading.Lock()
        C.get_persistent_connection(_device(ip), pool, lock)
        for info in C._sessions[ip].values():
            info["last_used"] -= C.IDLE_REAP_SECONDS + 1
        with lock:                                   # the pool busy: a caller holds it
            assert C.reap_idle() == 0
        assert ip in pool and C.held_sessions()[ip]["held"] == 1
        assert C.reap_idle() == 1, "once the pool is free, the idle session is closed"

    def test_an_operation_s_own_session_is_never_reaped(self):
        C.open_ssh(_params(), owner="op")
        for info in C._sessions[IP].values():
            info["last_used"] -= 10 * C.IDLE_REAP_SECONDS
        assert C.reap_idle() == 0 and C.held_sessions()[IP]["held"] == 1


class TestOneSlowDeviceHoldsNoOtherInThePool:
    """C202: the pool lock guarded every open, so one slow device's open held every other
    device's open in the same pool (the drift check reads its devices at once through one)."""

    WAIT_S = 5          # each wait here ends in milliseconds; it bounds a failure only

    def _slow(self, monkeypatch, slow_ip):
        entered, release = threading.Event(), threading.Event()
        wait_s = 3 * self.WAIT_S

        class Slow(FakeConn):
            def __init__(self, **params):
                if params.get("ip") == slow_ip:
                    entered.set()
                    release.wait(wait_s)
                super().__init__(**params)
        import netmiko
        monkeypatch.setattr(netmiko, "ConnectHandler", Slow)
        return entered, release

    def _in_thread(self, fn, *args):
        out = {}

        def run():
            try:
                out["got"] = fn(*args)
            except Exception as exc:                 # noqa: BLE001 (the test reads it)
                out["raised"] = exc
        t = threading.Thread(target=run, daemon=True)
        t.start()
        return t, out

    @pytest.mark.parametrize("slow_ip,other_ip", [(IP, "192.0.2.13"),
                                                  ("2001:db8::12", "2001:db8::13")])
    def test_c202_a_slow_open_holds_no_other_device_s_open(self, monkeypatch, slow_ip,
                                                            other_ip):
        pool, lock = {}, threading.Lock()
        entered, release = self._slow(monkeypatch, slow_ip)
        slow, _ = self._in_thread(C.get_persistent_connection, _device(slow_ip), pool, lock)
        try:
            assert entered.wait(self.WAIT_S), "the slow open never started"
            other, got = self._in_thread(C.get_persistent_connection, _device(other_ip), pool,
                                         lock)
            other.join(self.WAIT_S)
            assert not other.is_alive(), "the other device's open waited on the slow one"
            assert "raised" not in got and other_ip in pool and slow_ip not in pool
        finally:
            release.set()
            slow.join(self.WAIT_S)
        assert set(pool) == {slow_ip, other_ip}

    def test_c202_a_close_waiting_on_a_send_holds_no_other_device(self):
        """A close waits for its device's send to end before it disconnects; the pool is not
        held while it waits."""
        pool, lock = {}, threading.Lock()
        C.get_persistent_connection(_device(IP), pool, lock)
        sending, release = threading.Event(), threading.Event()

        def send():
            with C.get_device_send_lock(IP):
                sending.set()
                release.wait(3 * self.WAIT_S)
        sender, _ = self._in_thread(send)
        try:
            assert sending.wait(self.WAIT_S)
            closer, _ = self._in_thread(C.close_persistent_connection, IP, pool, lock)
            other, got = self._in_thread(C.get_persistent_connection, _device("192.0.2.13"),
                                         pool, lock)
            other.join(self.WAIT_S)
            assert not other.is_alive(), "a close waiting on a send held the pool"
            assert "raised" not in got
        finally:
            release.set()
            sender.join(self.WAIT_S)
        closer.join(self.WAIT_S)
        assert not closer.is_alive() and set(pool) == {"192.0.2.13"}
        assert FakeConn.opened[0].disconnected, "the closed session was disconnected"

    def test_c202_a_dead_session_whose_reopen_fails_leaves_the_pool(self):
        pool, lock = {}, threading.Lock()
        C.get_persistent_connection(_device(), pool, lock)
        FakeConn.opened[0].disconnect()                     # the session died
        FakeConn.fail_enable = True
        with pytest.raises(RuntimeError, match="enable refused"):
            C.get_persistent_connection(_device(), pool, lock)
        assert IP not in pool, "a dead session stayed in the pool after its reopen failed"

    def test_a_live_session_is_reused_not_reopened(self):
        pool, lock = {}, threading.Lock()
        first = C.get_persistent_connection(_device(), pool, lock)
        assert C.get_persistent_connection(_device(), pool, lock) is first
        assert len(FakeConn.opened) == 1


#: Files that may call ConnectHandler themselves, each with its reason.
DIRECT_OPENERS = {
    "modules/connection.py": "open_ssh() itself, the one opener",
    "scripts/netmiko_timing_probe.py": "a standalone probe measuring Netmiko's own "
                                        "timing, run by hand outside the app",
}


class TestThereIsOneOpener:
    def _calls(self):
        found = {}
        for base in ("modules", "routes", "scripts"):
            for path in tracked(base):
                if not (path.endswith(".py") or base == "scripts"):
                    continue
                try:
                    tree = source_index.tree(path)     # one parse a process (C3594)
                except (SyntaxError, UnicodeDecodeError):
                    continue
                rel = os.path.relpath(path, ROOT)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call):
                        f = node.func
                        name_ = getattr(f, "id", getattr(f, "attr", ""))
                        if name_ in ("ConnectHandler", "open_ssh"):
                            found.setdefault(name_, []).append(rel)
        app = source_index.tree(os.path.join(ROOT, "app.py"))
        for node in ast.walk(app):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "ConnectHandler":
                found.setdefault("ConnectHandler", []).append("app.py")
        return found

    def test_no_session_is_opened_outside_open_ssh(self):
        direct = sorted(set(self._calls().get("ConnectHandler", [])))
        assert set(direct) - set(DIRECT_OPENERS) == set(), direct
        assert "modules/connection.py" in direct, "the anchor: open_ssh's own call"

    def test_the_callers_go_through_it(self):
        callers = self._calls().get("open_ssh", [])
        assert len(callers) >= 9, callers
        for expected in ("modules/nsot/credential_rotation.py", "modules/nsot/onboard.py"):
            assert expected in callers


class TestJobHealthCountsThem:
    def _held(self, held, budget=4, sessions=None):
        return {IP: {"held": held, "budget": budget, "lines": budget + 1,
                     "sessions": sessions or [{"owner": "pipeline", "age_s": 30,
                                               "idle_s": 30, "pooled": False}] * held}}

    def test_a_device_at_its_budget_is_named(self):
        from modules import job_health as J

        rows = J.ssh_session_rows(self._held(4))
        assert rows[0]["state"] == "at_budget" and "The next operation on it is refused" \
            in rows[0]["detail"]

    def test_an_operation_s_session_past_ten_minutes_is_a_leak(self):
        from modules import job_health as J

        rows = J.ssh_session_rows(self._held(1, sessions=[
            {"owner": "rotation:x", "age_s": 700, "idle_s": 700, "pooled": False}]))
        assert [r["state"] for r in rows] == ["leaked"]

    def test_none_held_is_a_statement(self):
        from modules import job_health as J

        rows = J.ssh_session_rows({})
        assert rows == [{"unit": "ssh-sessions", "what": rows[0]["what"], "state": "ok",
                         "max_age_minutes": 0, "detail": "holds no SSH session now"}]


# C101's flash listing (`show file systems`, parsed, in place of `dir ?`) left at 7.8 with today's
# device page, its one reader (P7-22, 2026-10-17); its captures stay, tests/test_command_tiers.py's.


class TestATransportThatNeverCameUpIsTriedOnce:
    """C698 (measured 2026-10-12): a connect fails about once a day before anything is sent,
    "Error reading SSH protocol banner" or "No existing session", all but one on s3, and the
    same read a minute later answers. The one opener tries once more for those two only;
    never for an authentication failure, and never twice. The words are the real exceptions'
    (the host's journal, nmas-startup-check)."""

    BANNER = ("A paramiko SSHException occurred during connection creation:\n\n"
              "Error reading SSH protocol banner")
    NO_SESSION = ("Paramiko: 'No existing session' error: try increasing 'conn_timeout' to 15 "
                  "seconds or larger.")

    def _logins(self, monkeypatch, *outcomes):
        """Each connect's login raises the next outcome (None: it logs in)."""
        import netmiko

        left = list(outcomes)

        class Scripted(FakeConn):
            def _open(self):
                out = left.pop(0)
                if out is not None:
                    raise out

        monkeypatch.setattr(netmiko, "ConnectHandler", Scripted)
        monkeypatch.setattr(C, "CONNECT_RETRY_PAUSE_S", 0)
        return left

    def test_a_banner_that_never_came_is_tried_once_more(self, monkeypatch, caplog):
        from netmiko.exceptions import NetmikoTimeoutException
        self._logins(monkeypatch, NetmikoTimeoutException(self.BANNER), None)
        with caplog.at_level(logging.WARNING, logger="modules.connection"):
            conn = C.open_ssh(_params(), owner="test")
        assert len(FakeConn.opened) == 2 and FakeConn.opened[0].disconnected
        assert "before anything was sent" in caplog.text and "C698" in caplog.text
        assert len(C._sessions[IP]) == 1, "the retry holds the one slot, never a second"
        conn.disconnect()
        assert not C._sessions.get(IP)

    def test_no_existing_session_is_tried_once_more(self, monkeypatch):
        from netmiko.exceptions import NetmikoTimeoutException
        self._logins(monkeypatch, NetmikoTimeoutException(self.NO_SESSION), None)
        C.open_ssh(_params(), owner="test").disconnect()
        assert len(FakeConn.opened) == 2

    def test_twice_is_the_limit(self, monkeypatch):
        from netmiko.exceptions import NetmikoTimeoutException
        self._logins(monkeypatch, NetmikoTimeoutException(self.BANNER),
                     NetmikoTimeoutException(self.BANNER), None)
        with pytest.raises(NetmikoTimeoutException):
            C.open_ssh(_params(), owner="test")
        assert len(FakeConn.opened) == 2 and not C._sessions.get(IP)

    def test_an_authentication_failure_is_never_retried(self, monkeypatch):
        """Even one whose words resemble the transport's: a retry could lock the account."""
        from netmiko.exceptions import NetmikoAuthenticationException
        self._logins(monkeypatch, NetmikoAuthenticationException(self.NO_SESSION), None)
        with pytest.raises(NetmikoAuthenticationException):
            C.open_ssh(_params(), owner="test")
        assert len(FakeConn.opened) == 1

    def test_any_other_failure_is_never_retried(self, monkeypatch):
        from netmiko.exceptions import NetmikoTimeoutException
        self._logins(monkeypatch, NetmikoTimeoutException("TCP connection to device failed."),
                     None)
        with pytest.raises(NetmikoTimeoutException):
            C.open_ssh(_params(), owner="test")
        assert len(FakeConn.opened) == 1

    def test_a_cause_raised_from_is_read_too(self):
        try:
            try:
                raise OSError(self.BANNER)
            except OSError as inner:
                raise RuntimeError("connect failed") from inner
        except RuntimeError as outer:
            assert C.transport_unready(outer)
        assert not C.transport_unready(RuntimeError("Authentication to device failed."))


class TestTheConnectBoundIsChosen:
    """C205: the SSH connect bound was Netmiko's default 10 s, set by nothing,
    while s3's connect measured 13.7 s, so a Save All gave up on a device that
    was answering (the operator: "s3 was never failing, the tool gave up on
    it"). It is chosen now, in the one opener, from the measurement."""

    def test_every_session_carries_the_bound(self):
        conn = C.open_ssh(_params(), owner="test")
        assert conn.params["conn_timeout"] == C.CONNECT_TIMEOUT_S == 35
        conn.disconnect()

    def test_it_is_derived_from_the_slowest_measured_connect(self):
        slowest_measured_s = 13.7        # s3, the 2026-09-29 Save All preview
        assert C.CONNECT_TIMEOUT_S >= 2.5 * slowest_measured_s
        assert C.CONNECT_TIMEOUT_S > 10, "not the library default nobody chose"

    def test_a_callers_own_value_wins(self):
        conn = C.open_ssh({**_params(), "conn_timeout": 5}, owner="test")
        assert conn.params["conn_timeout"] == 5
        conn.disconnect()


@pytest.fixture
def enables(monkeypatch):
    """Each `enable()` a session receives, by its driver."""
    got = []
    monkeypatch.setattr(FakeConn, "enable",
                        lambda self: got.append(self.params.get("device_type")))
    return got


def _host(driver, ip=IP):
    return {**_device(ip), "hostname": "controller", "device_type": driver}


class TestAPlainAccountHostIsNeverElevated:
    """C2625 (the operator's condition, 2026-11-06): no Mercury path calls `enable()`, config
    mode or any escalation on a `linux` or `ovs_linux` session (netmiko's LinuxSSH `enable()`
    runs sudo, which the dedicated account's sudoers refuses); reads run as the plain account;
    a write is one explicit `sudo -n <command>`. `open_ssh` refuses such a session before it
    connects unless the caller declares it plain."""

    @pytest.mark.parametrize("driver", sorted(C.UNPRIVILEGED_DRIVERS))
    def test_an_undeclared_caller_is_refused_before_it_connects(self, driver):
        with pytest.raises(C.Unprivileged, match="refused before connecting"):
            C.open_ssh({**_params(), "device_type": driver}, owner="pipeline:deploy")
        assert FakeConn.opened == [] and C.held_sessions() == {}, "nothing claimed or opened"

    def test_the_refusal_says_how_such_a_host_is_written(self):
        """The refusal tells the caller's author the one way a write reaches such a host
        (open_ssh mutants 19, 20: those words changed)."""
        with pytest.raises(C.Unprivileged) as exc:
            C.open_ssh({**_params(), "device_type": "linux"}, owner="pipeline:deploy")
        assert str(exc.value).endswith(
            "a write to such a host is one explicit `sudo -n <command>`"), str(exc.value)

    def test_a_declared_plain_caller_connects(self):
        conn = C.open_ssh({**_params(), "device_type": "linux"}, owner="test", plain=True)
        assert len(FakeConn.opened) == 1
        conn.disconnect()

    @pytest.mark.parametrize("driver", sorted(C.UNPRIVILEGED_DRIVERS))
    def test_the_generic_paths_sign_in_only(self, driver, enables):
        assert C.with_temp_connection(_host(driver), lambda conn: conn.find_prompt()) == "r2#"
        assert C.verify_device_connection(IP, "u", "p", "", driver) == "r2"
        pool, lock = {}, threading.Lock()
        C.get_persistent_connection(_host(driver), pool, lock)
        C.close_persistent_connection(IP, pool, lock)
        assert enables == [], enables

    def test_a_network_device_is_still_elevated(self, enables):
        C.with_temp_connection(_device(), lambda conn: None)
        C.verify_device_connection(IP, "u", "p", "", "cisco_xe")
        assert enables == ["cisco_xe", "cisco_xe"]

    def test_a_planted_path_that_would_elevate_a_host_is_refused_before_it_connects(self):
        """A path shaped like the deploy's: open, then `enable()` and a config set."""
        def deploy_like(dev):
            conn = C.open_ssh(C.stored_connection_params(dev), owner="planted:deploy")
            conn.enable()
            conn.send_config_set(["x"])

        with pytest.raises(C.Unprivileged):
            deploy_like(_host("linux"))
        assert FakeConn.opened == [], "no connection was made"


def elevations_unguarded(source) -> list:
    """Each function that opens a session declared plain (`open_ssh(..., plain=...)`) and
    calls `.enable()` outside an `if` whose test names `plain`: `(function, line)`. *source*
    is a module's text or its parsed tree."""
    out = []
    for fn in ast.walk(source if isinstance(source, ast.AST) else ast.parse(source)):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        declares = any(isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", ""))
                       == "open_ssh" and any(k.arg == "plain" for k in n.keywords)
                       for n in ast.walk(fn))
        if not declares:
            continue
        guarded = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.If) and "plain" in ast.unparse(node.test):
                guarded.update(id(n) for n in ast.walk(node))
        for node in ast.walk(fn):
            if (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "enable"
                    and id(node) not in guarded):
                out.append((fn.name, node.lineno))
    return out


class TestEveryPlainDeclarationGuardsItsEnable:
    def test_no_function_declaring_plain_elevates_unguarded(self):
        """The population: every tracked Python file under modules/ and routes/ and every
        Python script under scripts/; a floor on the functions that declare plain."""
        declaring, bad = 0, []
        for path in tracked("modules", suffix=".py") + tracked("routes", suffix=".py"):
            with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
                source = fh.read()
            declaring += source.count("plain=plain")
            bad += [(path, *b) for b in elevations_unguarded(
                source_index.tree(os.path.join(ROOT, path)))]     # one parse a process (C3594)
        assert declaring >= 3, "the three generic paths declare plain"
        assert bad == [], bad

    def test_the_scan_finds_a_planted_unguarded_elevation(self):
        planted = ("def f(dev):\n"
                   "    conn = open_ssh(params(dev), plain=is_plain(dev['device_type']))\n"
                   "    conn.enable()\n")
        assert elevations_unguarded(planted) == [("f", 3)]
        guarded = planted.replace("    conn.enable()\n", "    if not plain:\n        conn.enable()\n")
        assert elevations_unguarded(guarded) == []


class TestTheLegacyOffersStay:
    """C2591: older switches (an IOS 12.2(58)SE2 and a K.16.02, their `show ip ssh` captured
    2026-11-05) negotiate only with SHA-1 key exchange, `ssh-rsa` host keys, CBC ciphers and
    `hmac-sha1`, which Mercury offers only because paramiko's defaults still do and nothing
    Mercury builds disables them. A lock upgrade, or a `disabled_algorithms` added to the one
    place sessions are assembled, that drops one would fail those switches at connect; this
    says so at the change, before any switch does."""

    #: Each kind's legacy names the captured switches need (one of each is enough to connect).
    NEEDED = {"kex": ("diffie-hellman-group14-sha1", "diffie-hellman-group1-sha1"),
              "keys": ("ssh-rsa",),
              "ciphers": ("aes128-cbc", "aes256-cbc", "3des-cbc"),
              "macs": ("hmac-sha1",)}

    def offered(self) -> dict:
        import paramiko
        params = C.connection_params({"device_type": "cisco_ios", "ip": "192.0.2.1",
                                      "username": "u"}, password="p")
        off = params.get("disabled_algorithms") or {}
        t = paramiko.Transport
        return {kind: [a for a in getattr(t, f"_preferred_{kind}")
                       if a not in off.get("pubkeys" if kind == "keys" else kind, ())]
                for kind in self.NEEDED}

    @pytest.mark.parametrize("kind", sorted(NEEDED))
    def test_c2591_every_legacy_algorithm_the_older_switches_need_is_offered(self, kind):
        got = self.offered()[kind]
        missing = [a for a in self.NEEDED[kind] if a not in got]
        assert missing == [], (
            f"Mercury's sessions no longer offer {missing} ({kind}); the older switches "
            f"negotiate only with them. Offered: {got}. Declare them per device before "
            "dropping them (C2591)")

    def test_c2591_a_disabled_legacy_algorithm_is_seen(self, monkeypatch):
        real = C.connection_params

        def dropping(*a, **k):
            return dict(real(*a, **k),
                        disabled_algorithms={"kex": ["diffie-hellman-group14-sha1"]})
        monkeypatch.setattr(C, "connection_params", dropping)
        assert "diffie-hellman-group14-sha1" not in self.offered()["kex"]
