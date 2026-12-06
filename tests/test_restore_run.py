"""Restore intent's run (docs/RESTORE_OR_KEEP_DESIGN.md item 2, slice 2; C4469):
`restore_intent.apply` on test_capture's lab (r2's REAL configuration and committed intent).

The device is faked at the run's seams (the opener, `with_temp_connection` for the reads, and
`commands.run_device_command`), one device every session shares: its running configuration, its
files and its rollback timer. Its answers are INPUTS, modelled on what the replace probe
measured (C4463, C4465, C4466): a replace answers its listing and "Rollback Done"; a timed one
leaves a timer pending until ``configure confirm``; a copy asks its destination filename. Its
TFTP fetch asks Mercury's responder's REAL gate (`ztp_responder.restore_gate`) from the
device's management address, so the file reaches the device only if the run's serving record
and hold let it.

- a departed device: the rollback file, the fetch (served by the gate, its size checked), the
  replace, verify on a new session, recorded (a receipt, a saved config), both files deleted,
  the serving record gone;
- refused with nothing sent: a fingerprint not the confirmed one, an acknowledgement not given,
  a failing check (B unreadable), another hold;
- a fetch the gate refuses: nothing replaced, the rollback file deleted, recorded as not sent;
- not at intent after the replace: rolled back by replacing the rollback file, read back;
- timed where the device keeps an archive: the timer in the replace, confirmed on the new
  session;
- no session after an untimed replace: unverified, said.
"""

import re

import pytest

from modules.nsot import restore_intent as RI
from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)
from tests.test_restore_intent import (ARCHIVE_OFF, ARCHIVE_ON, FS_XE, PING, SERVER,
                                       _device)

ACTOR = "operator@example.com"
#: A line r2's intent does not hold: the departure a restore removes.
DEPARTURE = "ip host departed-host 192.0.2.99"
PROMPT = "r2#"


def _with(captured: str, line: str) -> str:
    """*captured* with *line* added before its closing ``end``, as the device prints it."""
    head, end, tail = captured.rpartition("\nend")
    assert end, "the capture ends with `end`"
    return f"{head}\n{line}{end}{tail}"


class Device:
    """r2, shared by every session: *running*, its files, its timer. *after* is what a replace
    onto the intent file leaves (the intent's own capture by default); *peer* the address its
    TFTP fetch comes from."""

    def __init__(self, lab, *, archive=False, after=None, peer=None, lost_after_replace=False,  # noqa: F811
                 short=False):
        self.running = _with(lab["captured"], DEPARTURE)
        self.after = after if after is not None else lab["captured"]
        self.archive, self.peer = archive, peer
        self.lost_after_replace, self.short = lost_after_replace, short
        self.files, self.pending, self.sent, self.awaiting = {}, False, [], None
        self.served = []

    def reads(self, cmd):
        return {"show file systems": FS_XE, "show archive": ARCHIVE_ON if self.archive
                else ARCHIVE_OFF, f"ping {SERVER}": PING,
                "show archive config rollback timer": (
                    "Timer value: 4 min\n" if self.pending else "% No Rollback Confirmed Change "
                    "pending")}.get(cmd)

    # ---- the device's own commands
    def command(self, cmd):
        self.sent.append(cmd)
        if cmd == "show running-config":
            return self.running
        if cmd.startswith("dir "):
            return ("Directory of bootflash:/\n\n"
                    + "".join(f"   {i + 11}  -rw-   {len(t)}  Dec 6 2026 07:00:00 +00:00  {n}\n"
                              for i, (n, t) in enumerate(self.files.items()))
                    + "\n4009889792 bytes total (4009889792 bytes free)\n")
        m = re.fullmatch(r"configure replace bootflash:(\S+) list force(?: time (\d+))?", cmd)
        if m:
            name, timer = m.group(1), m.group(2)
            if timer and not self.archive:
                return "%Turn config archive on before using Rollback Confirmed Change"
            self.running = (self.after if name.startswith("mercury-intent-")
                            else self.files[name])
            self.pending = bool(timer)
            return "Total number of passes: 1\nRollback Done\n" + PROMPT
        m = re.fullmatch(r"delete /force bootflash:(\S+)", cmd)
        if m:
            self.files.pop(m.group(1), None)
            return PROMPT
        if cmd == "configure confirm":
            self.pending = False
            return PROMPT
        got = self.reads(cmd)
        assert got is not None, f"the fake has no answer for {cmd!r}"
        return got

    def copy(self, cmd):
        self.sent.append(cmd)
        m = re.fullmatch(r"copy (running-config|tftp://(\S+?)/(\S+)) bootflash:(\S+)", cmd)
        if m:
            self.awaiting = m.groups()
            return f"Destination filename [{m.group(4)}]? "
        if cmd == "\n" and self.awaiting:
            source, _server, filename, name = self.awaiting
            self.awaiting = None
            if source == "running-config":
                self.files[name] = self.running
                return f"\n{len(self.running)} bytes copied in 0.1 secs (1 bytes/sec)\n{PROMPT}"
            from modules.nsot import ztp_responder
            got = ztp_responder.restore_gate(self.peer, filename)
            self.served.append(got)
            if not got["serve"]:
                return (f"Accessing tftp://{SERVER}/{filename}...\n%Error opening "
                        f"tftp://{SERVER}/{filename} (Timed out)\n{PROMPT}")
            # The gate answers the bytes the responder sends.
            self.files[name] = got["config"].decode("utf-8")
            # *short*: a transfer that ended early, its count one byte under the file.
            size = len(got["config"]) - (1 if self.short else 0)
            return (f"Accessing tftp://{SERVER}/{filename}...\nLoading {filename} from "
                    f"{SERVER} (via GigabitEthernet1): !\n[OK - {size} bytes]\n\n{size} bytes "
                    f"copied in 0.1 secs\n{PROMPT}")
        if cmd == "configure confirm":
            self.pending = False
            return PROMPT
        raise AssertionError(f"the fake has no timed answer for {cmd!r}")


class Conn:
    def __init__(self, dev):
        self.dev = dev

    def find_prompt(self):
        return PROMPT

    def clear_buffer(self):
        return ""

    def send_command(self, cmd, **kw):
        return self.dev.command(cmd)

    def send_command_timing(self, cmd, **kw):
        return self.dev.copy(cmd)

    def write_channel(self, text):
        self.dev.sent.append(repr(text))

    def disconnect(self):
        pass


@pytest.fixture
def run(lab, monkeypatch):  # noqa: F811
    """The run's world: r2 in Lab's inventory, the responder at SERVER, B's set naming none
    (a network whose devices are not NetBox's: tests/test_restore_intent.py holds B's own
    cases), the device faked."""
    state = {}

    def make(**kw):
        dev = Device(lab, **kw)
        if dev.peer is None:
            from tests.test_restore_intent import _mgmt
            dev.peer = _mgmt(lab["captured"])
        state["dev"] = dev
        return dev

    def opener(device):
        if state["dev"].lost_after_replace and any(
                s.startswith("configure replace") for s in state["dev"].sent):
            raise OSError("No route to host")
        return Conn(state["dev"])

    monkeypatch.setattr("modules.connection.with_temp_connection",
                        lambda dev, func: func(Conn(state["dev"])))
    monkeypatch.setattr("modules.commands._usable_prompt", lambda conn: None)
    monkeypatch.setattr("modules.commands.run_device_command",
                        lambda conn, cmd, **kw: conn.send_command(cmd))
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [_device(lab)])
    monkeypatch.setattr("modules.nsot.features.dhcp.ztp_server", lambda: SERVER)
    monkeypatch.setattr("modules.protected.for_network", lambda network: {
        "state": "none", "source": "Lab's devices come from 'local', not NetBox",
        "objects": {}, "error": ""})

    def go(confirmed=None, **kw):
        if confirmed is None:
            j = RI.plan("Lab", "r2")
            assert j["ok"] and not j["failing"], j
            confirmed = j["fingerprint"]
        state["dev"].sent.clear()
        return RI.apply("Lab", "r2", confirmed, ACTOR, opener=opener, **kw)

    return make, go


def _writes(dev):
    """What the run sent that is not a read."""
    from modules.readonly_commands import refusal
    return [s for s in dev.sent if refusal(s) or s == "\n"]


class TestRestored:
    def test_a_departed_device_is_restored_verified_recorded_and_tidied(self, run):
        make, go = run
        dev = make()
        out = go(acknowledged=True)
        assert out["result"] == "restored" and out["ok"], out["words"]
        fp = out["fingerprint"]
        assert _writes(dev) == [
            f"copy running-config bootflash:mercury-before-{fp}.cfg", "\n",
            f"copy tftp://{SERVER}/mercury-intent-{fp}.cfg bootflash:mercury-intent-{fp}.cfg",
            "\n",
            f"configure replace bootflash:mercury-intent-{fp}.cfg list force",
            f"delete /force bootflash:mercury-before-{fp}.cfg",
            f"delete /force bootflash:mercury-intent-{fp}.cfg"]
        assert DEPARTURE not in dev.running
        # The responder served it: the run's record and hold let the gate say yes, the size
        # the copy printed the file's own.
        assert [s["serve"] for s in dev.served] == [True], dev.served
        assert out["fetch"]["bytes"] == out["fetch"]["size"] > 0
        assert out["verify"]["state"] == "match"
        assert dev.files == {} and [f["gone"] for f in out["files"]] == [True, True]
        assert RI.serving_records() == []
        assert out["receipt"]["written"] and out["receipt"]["id"]
        assert out["golden"]["ok"], out["golden"]

    def test_the_receipt_names_the_confirmed_fingerprint_and_the_replace(self, run):
        from modules.nsot import receipts
        make, go = run
        make()
        out = go(acknowledged=True)
        rows = receipts.read("Lab", "r2")["rows"]
        row = next(r for r in rows if r["id"] == out["receipt"]["id"])
        assert row["action"] == "restore intent" and row["outcome"] == "deployed"
        assert row["confirmed_hash"] == out["fingerprint"] and row["matches_confirmed"]
        assert row["program"] == out["program"] and row["sent"]


class TestRefusedWithNothingSent:
    def test_a_fingerprint_not_the_confirmed_one(self, run):
        make, go = run
        dev = make()
        out = go("0" * 16, acknowledged=True)
        assert not out["ok"] and "is not what is there now" in out["error"]
        assert "0000000000000000" in out["error"]
        assert _writes(dev) == []

    def test_an_acknowledgement_not_given(self, run):
        make, go = run
        dev = make()
        out = go()
        assert not out["ok"] and out["error"].startswith("Not restored: not acknowledged: ")
        assert _writes(dev) == []

    def test_a_failing_check_names_it(self, run, monkeypatch):
        make, go = run
        dev = make()
        j = RI.plan("Lab", "r2")
        monkeypatch.setattr("modules.protected.for_network", lambda network: {
            "state": "unreadable", "error": "NetBox could not be read now"})
        out = go(j["fingerprint"], acknowledged=True)
        assert not out["ok"] and "Nothing protected changes: " in out["error"]
        assert _writes(dev) == []

    def test_another_hold(self, run):
        from modules.nsot import device_ops
        make, go = run
        dev = make()
        import threading
        j = RI.plan("Lab", "r2")
        held, done = threading.Event(), threading.Event()

        def other():
            # Another request's thread: a hold is re-entrant only in the thread holding it.
            with device_ops.hold("Lab", "r2", "deploy", "someone@example.com"):
                held.set()
                done.wait(30)

        t = threading.Thread(target=other)
        t.start()
        try:
            assert held.wait(30)
            out = go(j["fingerprint"], acknowledged=True)
        finally:
            done.set()
            t.join(30)
        assert not out["ok"] and "could not be held" in out["error"], out
        assert _writes(dev) == []


class TestStopped:
    def test_a_fetch_the_responder_refuses_replaces_nothing_and_tidies(self, run):
        make, go = run
        dev = make(peer="192.0.2.200")
        out = go(acknowledged=True)
        assert out["result"] == "not restored" and not out["sent"]
        assert [s["serve"] for s in dev.served] == [False]
        assert "192.0.2.200" in dev.served[0]["reason"]
        assert "nothing was replaced" in out["words"]
        assert not any(s.startswith("configure replace") for s in dev.sent)
        assert DEPARTURE in dev.running and dev.files == {}
        assert RI.serving_records() == []
        assert out["receipt"]["written"]

    def test_a_fetch_short_of_the_file_replaces_nothing_naming_both_sizes(self, run):
        make, go = run
        dev = make(short=True)
        out = go(acknowledged=True)
        assert [s["serve"] for s in dev.served] == [True]
        assert out["result"] == "not restored" and not out["sent"]
        size = out["fetch"]["size"]
        assert out["words"] == (f"the file was not fetched whole (the copy printed {size - 1} "
                                f"bytes, the file is {size}): nothing was replaced")
        assert not any(s.startswith("configure replace") for s in dev.sent)
        assert dev.files == {}


class TestRolledBack:
    def test_not_at_intent_after_the_replace_is_rolled_back_and_read_back(self, run, lab):  # noqa: F811
        make, go = run
        dev = make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"))
        before = dev.running
        out = go(acknowledged=True)
        assert out["result"] == "rolled back", out["words"]
        fp = out["fingerprint"]
        assert f"configure replace bootflash:mercury-before-{fp}.cfg list force" in dev.sent
        assert out["rollback"]["state"] == "restored"
        assert out["rollback"]["detail"] == "equal to the configuration before"
        assert dev.running == before and dev.files == {}
        assert out["golden"] == {}


class TestTimed:
    def test_an_archive_times_the_replace_and_the_new_session_confirms(self, run):
        make, go = run
        dev = make(archive=True)
        out = go()
        assert out["result"] == "restored", out["words"]
        fp = out["fingerprint"]
        assert (f"configure replace bootflash:mercury-intent-{fp}.cfg list force "
                f"time {RI.TIMER_MINUTES}") in dev.sent
        i = dev.sent.index("configure confirm")
        assert i > dev.sent.index(next(s for s in dev.sent if s.startswith("configure replace")))
        assert dev.pending is False and out["verify"]["confirmed"] is True


class TestUnverified:
    def test_no_session_after_an_untimed_replace_is_said(self, run):
        make, go = run
        dev = make(lost_after_replace=True)
        out = go(acknowledged=True)
        assert out["result"] == "unverified" and not out["ok"]
        assert "No route to host" in out["words"]
        assert out["sent"] and out["receipt"]["written"]
        # Nothing could delete them: said per file, never claimed gone.
        assert [f["gone"] for f in out["files"]] == [None, None]
        assert dev.files != {}
