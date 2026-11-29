"""`nmas-capture-output`: the probe, kept as a tool (the operator, 2026-09-27).

What it must guarantee: a refused command connects to nothing; captures
never land in the store; a capture that redaction changed says so, because
it is not byte for byte what the device printed; and its file names are the
ones the parser tests read.
"""

import importlib.machinery
import importlib.util
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _script():
    path = os.path.join(ROOT, "scripts", "nmas-capture-output")
    loader = importlib.machinery.SourceFileLoader("nmas_capture_output", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


@pytest.fixture
def no_connection(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("a connection was opened")
    monkeypatch.setattr("modules.connection.with_temp_connection", refuse)


class TestNothingConnectsWhenRefused:
    @pytest.mark.parametrize("cmd", ["show running-config | redirect tftp://192.0.2.9/x",
                                     "configure terminal", "clear ip ospf process"])
    def test_a_refused_command(self, cmd, no_connection, capsys):
        assert _script().main(["--device", "r3", "--command", "show clock",
                               "--command", cmd]) == 1
        out = capsys.readouterr().out
        assert "REFUSED" in out and "Nothing connected" in out

    def test_an_out_directory_inside_the_store(self, no_connection, capsys):
        from modules import config
        target = os.path.join(config.DATA_DIR, "captures")
        assert _script().main(["--device", "r3", "--command", "show clock",
                               "--out", target]) == 1
        assert "inside the store" in capsys.readouterr().out

    def test_a_device_not_in_the_inventory(self, no_connection, capsys):
        assert _script().main(["--device", "no-such-device", "--command", "show clock"]) == 1
        assert "not in the inventory" in capsys.readouterr().out


class TestACaptureSaysWhenItIsNotFaithful:
    def _capture(self, raw):
        mod = _script()
        monkey = {"show run | include snmp": raw}

        def connect(_dev, work):
            class Conn:
                pass
            return work(Conn())

        import modules.commands as commands
        original = commands.run_device_command
        commands.run_device_command = lambda _c, cmd, **_k: monkey[cmd]
        try:
            return mod.capture({}, ["show run | include snmp"], connect=connect)
        finally:
            commands.run_device_command = original

    def test_redaction_changed_it(self):
        got = self._capture("snmp-server community Sup3rS3cretValue RO\n")
        r = got["show run | include snmp"]
        assert r["masked"] is True and "Sup3rS3cretValue" not in r["text"]

    def test_the_control_nothing_to_mask(self):
        got = self._capture("snmp-server location lab\n")
        assert got["show run | include snmp"]["masked"] is False

    def test_a_failures_words_are_masked_too(self):
        """C4368: the agent's hook lets this tool's output on unread, so a driver's error that
        carries the device's output (Netmiko's "Pattern not detected … in output") is printed
        masked like a capture; the host and the error's kind stay readable."""
        exc = TimeoutError("Pattern not detected in output:\n"
                           "snmp-server community Sup3rS3cretValue RO\nr2#")
        line = _script().failure_line("r2", exc)
        assert "Sup3rS3cretValue" not in line, line
        assert line.startswith("== r2: could not capture: TimeoutError: Pattern not detected")


class TestItsFilesAreTheFixtures:
    def test_the_slug_names_an_existing_fixture(self):
        name = _script().slug("show ip bgp summary")
        assert os.path.exists(os.path.join(ROOT, "tests", "fixtures", "operational",
                                           f"r3__{name}.txt"))

    def test_bytecode_is_off_before_any_import(self):
        src = open(os.path.join(ROOT, "scripts", "nmas-capture-output"), encoding="utf-8").read()
        body = src.split('"""', 2)[2]
        assert body.index("sys.dont_write_bytecode = True") < body.index("import argparse")


class TestTheStoreIsWatched:
    """The harness's method, in the tool: its own writes are SEEN, and a
    change it did not make is attributed only on evidence."""

    STORE = "/srv/nmas/data"

    def test_an_open_for_writing_under_the_store_is_seen(self):
        mod = _script()
        path = self.STORE + "/lists/x.json"
        assert mod.store_write("open", (path, "w", 0), self.STORE)
        assert mod.store_write("open", (path, None, os.O_WRONLY | os.O_CREAT), self.STORE)
        assert mod.store_write("os.replace", (path + ".tmp", path), self.STORE)

    def test_a_read_or_a_write_elsewhere_is_not(self):
        """The control."""
        mod = _script()
        assert not mod.store_write("open", (self.STORE + "/lists/x.json", "r", 0), self.STORE)
        assert not mod.store_write("open", ("/tmp/captures/r3.txt", "w", 0), self.STORE)
        assert not mod.store_write("open", (self.STORE + "-other/x", "w", 0), self.STORE)

    def test_its_own_write_is_a_defect_whatever_else_happened(self):
        x = "/srv/nmas/data/x"
        code, lines = _script().store_report({x: (1, 1)}, {x: (2, 9)}, [x], [4242])
        assert code == 3 and "DEFECT" in lines[0]
        # A file it created is a write too.
        code, _ = _script().store_report({}, {x: (2, 9)}, [x], [])
        assert code == 3

    def test_an_open_that_changed_nothing_is_not_a_defect(self):
        """C674: `read_or_create_key`'s create-once open of an existing key.key (R30) is an
        open with O_CREAT, and writes nothing: every capture exited 3 and said DEFECT."""
        key = "/srv/nmas/data/key.key"
        code, lines = _script().store_report({key: (1, 44)}, {key: (1, 44)}, [key], [])
        assert code == 0 and "DEFECT" not in " ".join(lines)

    def test_the_before_and_after_leaves_the_session_slots_out(self, tmp_path):
        """Measured on the host after C674's first fix: the capture's own slot lock appeared in
        "changed during the run", attributed to the app."""
        (tmp_path / "ssh_slots" / "192.0.2.1").mkdir(parents=True)
        (tmp_path / "ssh_slots" / "192.0.2.1" / "0.lock").write_text("")
        (tmp_path / "lists").mkdir()
        (tmp_path / "lists" / "x.json").write_text("{}")
        state = _script().store_state(str(tmp_path))
        assert list(state) == [str(tmp_path / "lists" / "x.json")], state

    def test_the_session_slots_are_a_lock_not_the_store(self):
        """C674: every SSH session takes a slot, a flock on ssh_slots/<address>/<n>.lock."""
        mod = _script()
        lock = self.STORE + "/ssh_slots/10.255.1.13/0.lock"
        assert not mod.store_write("open", (lock, None, os.O_RDWR | os.O_CREAT), self.STORE)
        # The control: the same open anywhere else under the store is seen.
        assert mod.store_write("open", (self.STORE + "/ssh_slotsX/0.lock", None,
                                        os.O_RDWR | os.O_CREAT), self.STORE)

    def test_a_change_with_the_app_running_is_named_as_the_apps(self):
        code, lines = _script().store_report({"f": (1, 1)}, {"f": (2, 1)}, [], [4242])
        assert code == 0 and "NONE by this process" in lines[0] and "4242" in lines[0]

    def test_a_change_with_no_app_is_unexplained(self):
        code, lines = _script().store_report({"f": (1, 1)}, {"f": (2, 1)}, [], [])
        assert "UNEXPLAINED" in lines[0]

    def test_nothing_changed_says_so(self):
        code, lines = _script().store_report({"f": (1, 1)}, {"f": (1, 1)}, [], [])
        assert code == 0 and "unchanged" in lines[0]
