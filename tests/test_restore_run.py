"""Restore intent's run (docs/RESTORE_OR_KEEP_DESIGN.md item 2, slice 2; C4469):
`restore_intent.apply` on test_capture's lab (r2's REAL configuration and committed intent).

The device is faked at the run's seams (the opener, `with_temp_connection` for the reads, and
`commands.run_device_command`), one device every session shares: its running configuration, its
files, its rollback timer, and each session's number. Its answers are INPUTS, modelled on what
the replace probe measured (C4463, C4465, C4466): a replace answers its listing and "Rollback
Done"; a timed one leaves a timer pending until ``configure confirm``; a copy asks its
destination filename. Its TFTP fetch asks Mercury's responder's REAL gate
(`ztp_responder.restore_gate`) from the device's management address, so the file reaches the
device only if the run's serving record and hold let it. The device keeps an archive unless a
test says not (without one Restore is refused, the independent review's H3).

- a departed device: the rollback file, the fetch (served by the gate, its size checked), the
  timed replace, verify and its confirm on a NEW session, recorded (a receipt, a saved config),
  both files deleted, the serving record gone, no configuration text in the answer;
- refused with nothing sent: a fingerprint not the confirmed one, a device without an archive,
  a failing check (B unreadable), another hold;
- a fetch the gate refuses, or one short of the file: nothing replaced, the rollback file
  deleted, recorded as not sent;
- not at intent after the replace: rolled back by replacing the rollback file, read back, the
  timer confirmed only then;
- a rollback the device refuses while its timer is pending: never confirmed (the review's H1),
  the rollback file kept (H2);
- too near the timer's end to confirm: left to the timer, rolled back (M5);
- no session after the replace: NOT rolled back, said, the rollback file kept;
- the hold outlasts the device's timer (L2): a timer not read gone after a confirm waited
  out under the hold, the device read once after it and what the timer did recorded (put
  back, landed elsewhere, or unread); a timer read gone is never waited for;
- a stop after a write (observe-only mid-run, a failed read while tidying): recorded, never
  "nothing was sent" (M1, M2).
"""

import re

import pytest

from modules.nsot import restore_intent as RI
from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)
from tests.test_restore_intent import (ARCHIVE_OFF, ARCHIVE_ON, BRIEF_IOS, BRIEF_XE, FS_XE,
                                       PING, SERVER, _device)

ACTOR = "operator@example.com"
#: A line r2's intent does not hold: the departure a restore removes.
DEPARTURE = "ip host departed-host 192.0.2.99"
PROMPT = "r2#"
T0 = 1_796_000_000.0


def _with(captured: str, line: str) -> str:
    """*captured* with *line* added before its closing ``end``, as the device prints it."""
    head, end, tail = captured.rpartition("\nend")
    assert end, "the capture ends with `end`"
    return f"{head}\n{line}{end}{tail}"


class Clock:
    def __init__(self):
        self.now = T0
        self.slept = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


class Device:
    """r2, shared by every session: *running*, its files, its timer. *after* is what a replace
    onto the intent file leaves (the intent's own capture by default); *peer* the address its
    TFTP fetch comes from; *short* a fetch printing a byte under the file; *refuse_pending* a
    replace refused while a timer is pending; *lost_after_replace* no session after the
    replace; *dir_fails_after_replace* a ``dir`` that fails once a replace ran; *replace_takes*
    the seconds a replace onto the intent file moves *clock* on. A timed replace's timer FIRES
    once *clock* passes its minutes (C4469's L2), the running configuration put back to what it
    was at the replace (*timer_lands* in its place), unless *timer_reverts* is False;
    *confirm_ignored* a confirm that leaves the timer pending; *lost_until* the time sessions
    open again after a replace. *refuse_file* is a replace onto the intent file the device
    answers with an error (C4474, the switch's answer 2026-12-06): ``"clean"`` changing nothing
    and arming no timer, ``"clean_pending"`` changing nothing with its timer armed,
    ``"reorder"`` swapping two top-level lines, ``"partway"`` leaving *after* and its timer
    pending, ``"note"`` landing whole beside an informational ``%`` line;
    *unreadable_after_refusal* the read on the replace's own session failing once."""

    def __init__(self, lab, clock, *, archive=True, after=None, peer=None,  # noqa: F811
                 lost_after_replace=False, short=False, refuse_pending=False,
                 dir_fails_after_replace=False, replace_takes=30.0, timer_reverts=True,
                 timer_lands=None, confirm_ignored=False, lost_until=None, brief=BRIEF_XE,
                 quiet_copy=False, copy_hangs=False, refuse_file=None,
                 unreadable_after_refusal=False):
        self.clock = clock
        self.refuse_file, self.unreadable_after_refusal = refuse_file, unreadable_after_refusal
        # *quiet_copy*: the switch's flash write, silent past a 2 s quiet read after the
        # filename's answer (C4473, measured on s1 2026-12-06); *copy_hangs*: no prompt back.
        self.quiet_copy, self.copy_hangs = quiet_copy, copy_hangs
        self.brief = brief
        self.timer_reverts, self.timer_lands = timer_reverts, timer_lands
        self.confirm_ignored, self.lost_until = confirm_ignored, lost_until
        self.timer_end, self.timer_back = None, None
        self.running = _with(lab["captured"], DEPARTURE)
        self.after = after if after is not None else lab["captured"]
        self.archive, self.peer, self.short = archive, peer, short
        self.lost_after_replace, self.refuse_pending = lost_after_replace, refuse_pending
        self.dir_fails_after_replace, self.replace_takes = dir_fails_after_replace, replace_takes
        self.files, self.pending, self.sent, self.awaiting = {}, False, [], None
        self.served, self.log, self.sessions = [], [], 0

    def replaced(self):
        return any(s.startswith("configure replace") for s in self.sent)

    def tick(self):
        """The device's own timer, at *clock*'s now."""
        if self.pending and self.timer_reverts and self.clock.now >= self.timer_end:
            self.running = self.timer_lands or self.timer_back
            self.pending = False

    def reads(self, cmd):
        return {"show file systems": FS_XE, "show archive": ARCHIVE_ON if self.archive
                else ARCHIVE_OFF, f"ping {SERVER}": PING, "show ip interface brief": self.brief,
                "show archive config rollback timer": (
                    "Timer value: 4 min\n" if self.pending else "% No Rollback Confirmed Change "
                    "pending")}.get(cmd)

    # ---- the device's own commands
    def command(self, n, cmd):
        self.tick()
        self.sent.append(cmd)
        self.log.append((n, cmd))
        if cmd == "show running-config":
            if self.unreadable_after_refusal and self.replaced() and n == self.sessions:
                # The read after the refusal, on the replace's own session, fails (H1).
                self.unreadable_after_refusal = False
                raise OSError("Socket is closed")
            return self.running
        if cmd.startswith("dir "):
            if self.dir_fails_after_replace and self.replaced():
                raise OSError("Socket is closed")
            return ("Directory of bootflash:/\n\n"
                    + "".join(f"   {i + 11}  -rw-   {len(t)}  Dec 6 2026 07:00:00 +00:00  {n}\n"
                              for i, (n, t) in enumerate(self.files.items()))
                    + "\n4009889792 bytes total (4009889792 bytes free)\n")
        m = re.fullmatch(r"configure replace bootflash:(\S+) list force(?: time (\d+))?", cmd)
        if m:
            name, timer = m.group(1), m.group(2)
            if timer and not self.archive:
                return "%Turn config archive on before using Rollback Confirmed Change"
            if self.pending and self.refuse_pending:
                return ("%Rollback Confirmed Change is pending: configure confirm or "
                        "configure revert first\n" + PROMPT)
            was = self.running
            if name.startswith("mercury-intent-") and self.refuse_file in (
                    "clean", "clean_pending", "reorder"):
                if self.refuse_file == "clean_pending" and timer:
                    self.timer_end, self.timer_back = self.clock.now + int(timer) * 60, was
                    self.pending = True
                if self.refuse_file == "reorder":
                    lines = self.running.split("\n")
                    top = lambda x: x and not x.startswith((" ", "!"))  # noqa: E731
                    i = next(n for n in range(len(lines) - 1)
                             if top(lines[n]) and top(lines[n + 1]) and lines[n] != lines[n + 1]
                             and not lines[n].startswith(("version", "Building", "Current")))
                    lines[i], lines[i + 1] = lines[i + 1], lines[i]
                    self.running = "\n".join(lines)
                return (f"Rollback Confirmed Change: Backing up current running config to "
                        f"bootflash:mercury-arch-Dec--6-22-10-29.1-UTC-0\n\n"
                        f"%The input file is not a valid config file.\n\n{PROMPT}")
            if name.startswith("mercury-intent-"):
                self.running = self.after
                self.clock.now += self.replace_takes
            else:
                self.running = self.files[name]
            if timer and not self.pending:
                self.timer_end, self.timer_back = self.clock.now + int(timer) * 60, was
            self.pending = self.pending or bool(timer)
            if name.startswith("mercury-intent-") and self.refuse_file == "partway":
                return "%The input file is not a valid config file.\n" + PROMPT
            if name.startswith("mercury-intent-") and self.refuse_file == "aborted":
                # C4476: the switch's own answer, its passes not converging (2026-12-06).
                self.running = was
                return ("Rollback Confirmed Change: Backing up current running config to "
                        "bootflash:mercury-arch-Dec--5-21-50-35.091-UTC-4\n\n!Pass 1\n!List of "
                        "Rollback Commands:\nno boot-start-marker\nend\n\n!Pass 5\n!List of "
                        "Rollback Commands:\nno boot-start-marker\nend\n\nThe rollback configlet "
                        "from the last pass is listed below:\n********\nno boot-start-marker\n"
                        "end\n********\n\n\nRollback aborted after 5 passes\n" + PROMPT)
            if name.startswith("mercury-intent-") and self.refuse_file == "note":
                return ("% Applying VLAN changes may take few minutes. Please do not "
                        "interrupt CLI session.\nTotal number of passes: 1\nRollback Done\n"
                        + PROMPT)
            return "Total number of passes: 1\nRollback Done\n" + PROMPT
        m = re.fullmatch(r"delete /force bootflash:(\S+)", cmd)
        if m:
            self.files.pop(m.group(1), None)
            return PROMPT
        got = self.reads(cmd)
        assert got is not None, f"the fake has no answer for {cmd!r}"
        return got

    def copy(self, n, cmd):
        self.tick()
        self.sent.append(cmd)
        self.log.append((n, cmd))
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
            self.pending = self.pending and self.confirm_ignored
            return PROMPT
        raise AssertionError(f"the fake has no timed answer for {cmd!r}")


class Conn:
    """One session on the device, numbered in the order the sessions opened."""

    def __init__(self, dev):
        dev.sessions += 1
        self.dev, self.n = dev, dev.sessions
        #: What the device prints after the filename's answer, one piece per channel read.
        self.chunks = []

    def find_prompt(self):
        return PROMPT

    def clear_buffer(self):
        return ""

    def send_command(self, cmd, **kw):
        return self.dev.command(self.n, cmd)

    def send_command_timing(self, cmd, **kw):
        return self.dev.copy(self.n, cmd)

    def write_channel(self, text):
        if text == "\n" and self.dev.awaiting:
            # C4473: the filename answered; what the device prints comes by channel reads.
            if self.dev.copy_hangs:
                # The copy starts and never returns to the prompt.
                self.dev.sent.append(text)
                name = self.dev.awaiting[2] or "running-config"
                self.chunks = [f"Accessing tftp://{SERVER}/{name}...\n"]
                return
            answer = self.dev.copy(self.n, text)
            # *quiet_copy*: the switch writes its flash in silence for 5 s first (a 2 s
            # quiet read saw nothing, C4473).
            self.chunks = [""] * (10 if self.dev.quiet_copy else 0) + [answer]
            return
        self.dev.sent.append(repr(text))

    def read_channel(self):
        return self.chunks.pop(0) if self.chunks else ""

    def disconnect(self):
        pass


@pytest.fixture
def run(lab, monkeypatch):  # noqa: F811
    """The run's world: r2 in Lab's inventory, the responder at SERVER, B's set naming none
    (a network whose devices are not NetBox's: tests/test_restore_intent.py holds B's own
    cases), the device faked, the run's clock the fake's."""
    state = {"clock": Clock(), "opened": []}

    def make(**kw):
        dev = Device(lab, state["clock"], **kw)
        if dev.peer is None:
            from tests.test_restore_intent import _mgmt
            dev.peer = _mgmt(lab["captured"])
        state["dev"] = dev
        return dev

    def opener(device):
        from modules.nsot import device_ops
        dev = state["dev"]
        # Each session's time and whether the run still held r2 then (L2: the hold outlasts
        # the device's timer).
        state["opened"].append((dev.clock.now, device_ops.holder("Lab", "r2") is not None))
        if dev.lost_after_replace and dev.replaced() and (
                dev.lost_until is None or dev.clock.now < dev.lost_until):
            raise OSError("No route to host")
        return Conn(dev)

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

    def go(confirmed=None):
        if confirmed is None:
            j = RI.plan("Lab", "r2")
            assert j["ok"] and not j["failing"], j
            confirmed = j["fingerprint"]
        state["dev"].sent.clear()
        state["dev"].log.clear()
        return RI.apply("Lab", "r2", confirmed, ACTOR, opener=opener,
                        clock=state["clock"].time, sleep=state["clock"].sleep)

    go.state = state
    return make, go


def _writes(dev):
    """What the run sent that is not a read."""
    from modules.readonly_commands import refusal
    return [s for s in dev.sent if refusal(s) or s == "\n"]


def _replace(fp, timed=True):
    return (f"configure replace bootflash:mercury-intent-{fp}.cfg list force"
            + (f" time {RI.TIMER_MINUTES}" if timed else ""))


class TestRestored:
    def test_a_departed_device_is_restored_verified_recorded_and_tidied(self, run):
        make, go = run
        dev = make()
        out = go()
        assert out["result"] == "restored" and out["ok"], out["words"]
        fp = out["fingerprint"]
        assert _writes(dev) == [
            f"copy running-config bootflash:mercury-before-{fp}.cfg", "\n",
            f"copy tftp://{SERVER}/mercury-intent-{fp}.cfg bootflash:mercury-intent-{fp}.cfg",
            "\n", _replace(fp), "configure confirm",
            f"delete /force bootflash:mercury-before-{fp}.cfg",
            f"delete /force bootflash:mercury-intent-{fp}.cfg"]
        assert DEPARTURE not in dev.running and dev.pending is False
        # The responder served it: the run's record and hold let the gate say yes, the size
        # the copy printed the file's own.
        assert [s["serve"] for s in dev.served] == [True], dev.served
        assert out["fetch"]["bytes"] == out["fetch"]["size"] > 0
        assert out["verify"]["state"] == "match" and out["verify"]["confirmed"] is True
        assert dev.files == {} and [f["gone"] for f in out["files"]] == [True, True]
        assert RI.serving_records() == []
        assert out["receipt"]["written"] and out["receipt"]["id"]
        assert out["golden"]["ok"], out["golden"]
        # The review's H4: the answer holds no configuration text.
        assert "running" not in out["verify"] and "kept" not in out

    def test_the_confirm_is_sent_on_a_new_session_after_the_replace_s(self, run):
        make, go = run
        dev = make()
        out = go()
        fp = out["fingerprint"]
        on = {cmd: n for n, cmd in dev.log}
        assert on["configure confirm"] > on[_replace(fp)]

    def test_the_receipt_names_the_confirmed_fingerprint_and_the_replace(self, run):
        from modules.nsot import receipts
        make, go = run
        make()
        out = go()
        rows = receipts.read("Lab", "r2")["rows"]
        row = next(r for r in rows if r["id"] == out["receipt"]["id"])
        assert row["action"] == "restore intent" and row["outcome"] == "deployed"
        assert row["confirmed_hash"] == out["fingerprint"] and row["matches_confirmed"]
        assert row["program"] == out["program"] and row["sent"]

    def test_a_restored_run_s_receipt_stopped_nowhere_and_raises_no_row(self, run):
        """C4484: s1's restored run (2026-12-07 02:21 UTC) recorded its last stage, "verify",
        where a receipt's stage is the one a run stopped at, and a verify with no `ok`, so its
        checks read as not passed; Needs attention drew it CRITICAL: "done, and its verify did
        not pass ... stopped at verify"."""
        from modules import attention as A
        from modules.nsot import receipts
        make, go = run
        make()
        out = go()
        assert out["result"] == "restored", out["words"]
        row = next(r for r in receipts.read("Lab", "r2")["rows"]
                   if r["id"] == out["receipt"]["id"])
        assert row["stage"] == ""
        assert row["checks"]["ran"] and row["checks"]["ok"] is True, row["checks"]
        drawn = A.deploy_source(read=lambda: {"state": "ok", "rows": [row]})["rows"]
        assert [r for r in drawn if r.get("kind") == "failed"] == [], [
            (r.get("what"), r.get("cause")) for r in drawn]


class TestRefusedWithNothingSent:
    def test_a_fingerprint_not_the_confirmed_one(self, run):
        make, go = run
        dev = make()
        out = go("0" * 16)
        assert not out["ok"] and "is not what is there now" in out["error"]
        assert "0000000000000000" in out["error"]
        assert _writes(dev) == []

    def test_a_device_without_an_archive(self, run):
        make, go = run
        dev = make(archive=False)
        j = RI.plan("Lab", "r2")
        out = go(j["fingerprint"])
        assert not out["ok"] and "Its own timer: " in out["error"]
        assert "Restore waits for them on a device without an archive" in out["error"]
        assert _writes(dev) == []

    def test_a_no_change_window_at_the_run_s_clock(self, run, monkeypatch):
        """C4469: the run judges the window again at its own clock, under its hold: one that
        holds now refuses with nothing sent, though the preview passed outside it."""
        import time
        from modules import settings_schema
        make, go = run
        dev = make()
        j = RI.plan("Lab", "r2")
        assert next(g for g in j["gates"] if g["key"] == "window")["state"] == "pass", \
            "floor: the preview had none"
        t = time.gmtime(T0)
        start = f"{t.tm_hour:02d}:{t.tm_min:02d}"
        end = f"{(t.tm_hour + 1) % 24:02d}:{t.tm_min:02d}"
        base = settings_schema.get_setting
        monkeypatch.setattr("modules.settings_schema.get_setting", lambda key, default=None: (
            [{"start": start, "end": end, "reason": "a freeze"}]
            if key == "no_change_windows" else base(key, default)))
        out = go(j["fingerprint"])
        assert not out["ok"] and "No no-change window holds it: " in out["error"], out
        assert "(a freeze) holds every change now" in out["error"]
        assert _writes(dev) == []

    def test_a_failing_check_names_it(self, run, monkeypatch):
        make, go = run
        dev = make()
        j = RI.plan("Lab", "r2")
        monkeypatch.setattr("modules.protected.for_network", lambda network: {
            "state": "unreadable", "error": "NetBox could not be read now"})
        out = go(j["fingerprint"])
        assert not out["ok"] and "Nothing protected changes: " in out["error"]
        assert _writes(dev) == []

    def test_another_hold(self, run):
        import threading
        from modules.nsot import device_ops
        make, go = run
        dev = make()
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
            out = go(j["fingerprint"])
        finally:
            done.set()
            t.join(30)
        assert not out["ok"] and "could not be held" in out["error"], out
        assert _writes(dev) == []


class TestTheCopies:
    def test_a_switch_writing_its_flash_in_silence_is_read_to_its_prompt(self, run):
        """C4473: Restore's first live run on the switch stopped at the rollback file: after
        the filename's answer it printed nothing within a 2 s quiet read, its flash still being
        written. The answer is read until the prompt returns."""
        make, go = run
        dev = make(quiet_copy=True)
        out = go()
        assert out["result"] == "restored", out["words"]
        assert all(c["error"] == "" and c["bytes"] for c in out["copies"]), out["copies"]
        # Each copy's own time is kept, the silence counted (the bound's measurement).
        assert [c["seconds"] for c in out["copies"]] == [RI.COPY_POLL_S * 10] * 2

    def test_each_copy_s_answer_is_kept_with_the_run_masked(self, run):
        make, go = run
        make()
        out = go()
        fp = out["fingerprint"]
        assert [c["file"] for c in out["copies"]] == [f"mercury-before-{fp}.cfg",
                                                      f"mercury-intent-{fp}.cfg"]
        assert all("bytes copied" in c["answer"] for c in out["copies"])

    def test_no_prompt_within_the_bound_is_said_with_a_ctrl_c_and_nothing_replaced(self, run):
        make, go = run
        dev = make(copy_hangs=True)
        out = go()
        assert out["result"] == "not restored" and not out["sent"], out["words"]
        assert f"no answer within {RI.COPY_READ_S} s after the filename's answer" in \
            out["words"]
        assert repr("\x03") in dev.sent
        assert not any(s.startswith("configure replace") for s in dev.sent)

    def test_a_copy_past_its_bound_keeps_what_it_printed_and_its_file_is_left(self, run):
        """The review's M1: a copy past its bound may still be writing (Ctrl-C need not stop
        it), so what it printed is kept and its file is never deleted under it; the run says
        the file is left on the device."""
        make, go = run
        dev = make(copy_hangs=True)
        out = go()
        fp = out["fingerprint"]
        before = f"mercury-before-{fp}.cfg"
        assert "Accessing" in out["copies"][0]["answer"], out["copies"]
        assert out["copies"][0]["seconds"] >= RI.COPY_READ_S
        assert not any(s.startswith("delete") and before in s for s in dev.sent), dev.sent
        assert out["files"] == [] and out["left"] == [before]
        assert f"bootflash:{before} is left on r2" in out["words"], out["words"]


class TestTheLiveAddresses:
    def test_a_fetch_from_an_address_taken_by_dhcp_is_served(self, run):
        """C4469's L1: the device fetches from an `ip address dhcp` interface's lease, an
        address no configuration holds; the run's live `show ip interface brief` (the switch's
        real capture, its management port by DHCP) names it, so the responder serves it."""
        make, go = run
        dev = make(peer="192.0.2.18", brief=BRIEF_IOS)
        assert "192.0.2.18" not in dev.running
        out = go()
        assert [s["serve"] for s in dev.served] == [True], dev.served
        assert out["result"] == "restored", out["words"]


class TestStopped:
    def test_a_fetch_the_responder_refuses_replaces_nothing_and_tidies(self, run):
        make, go = run
        dev = make(peer="192.0.2.200")
        out = go()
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
        out = go()
        assert [s["serve"] for s in dev.served] == [True]
        assert out["result"] == "not restored" and not out["sent"]
        size = out["fetch"]["size"]
        assert out["words"] == (f"the file was not fetched whole (the copy printed {size - 1} "
                                f"bytes, the file is {size}): nothing was replaced")
        assert not any(s.startswith("configure replace") for s in dev.sent)
        assert dev.files == {}

    def test_observe_only_mid_run_is_recorded_never_nothing_sent(self, run, monkeypatch):
        """The review's M2: the hold, asked again at each send, refuses mid-run (NetBox marked
        the device observe-only after the rollback file was written)."""
        from modules.nsot import device_ops
        make, go = run
        dev = make()
        j = RI.plan("Lab", "r2")
        real, calls = device_ops.acquire, []

        def acquire(*a, **k):
            calls.append(a)
            if any(s.startswith("copy tftp://") for s in dev.sent) or (
                    len(calls) > 2 and dev.files):
                raise device_ops.NotManaged("r2", "r2 is observe-only in NetBox now")
            return real(*a, **k)

        monkeypatch.setattr(device_ops, "acquire", acquire)
        out = go(j["fingerprint"])
        assert "error" not in out and out["result"] == "not restored" and not out["sent"]
        assert "stopped at the fetch: NotManaged" in out["words"]
        assert "Nothing was sent" not in out["words"]
        assert out["receipt"]["written"]
        assert RI.serving_records() == []
        assert not any(s.startswith("configure replace") for s in dev.sent)


class TestTheVersionLine:
    def test_the_file_served_is_led_by_the_device_s_version_line_and_restored(
            self, run, lab, monkeypatch):  # noqa: F811
        """C4475: the preview, the run's re-render and the responder give the same bytes, led
        by the version line the device prints; the replace onto them restores it."""
        from modules.nsot import ztp_responder
        make, go = run
        lead = "hostname r2\n"
        dev = make(after=lab["captured"].replace(lead, "version 17.6\n" + lead, 1))
        dev.running = dev.running.replace(lead, "version 17.6\n" + lead, 1)
        served, real = [], ztp_responder.restore_gate

        def gate(peer, filename, **kw):
            got = real(peer, filename, **kw)
            served.append(got["config"].decode("utf-8"))
            return got

        monkeypatch.setattr(ztp_responder, "restore_gate", gate)
        out = go()
        assert out["result"] == "restored" and out["ok"], out["words"]
        assert len(served) == 1 and served[0].startswith("version 17.6\nservice "), \
            served[0][:60]

    def test_the_file_served_carries_the_device_s_markers_and_restores(
            self, run, lab, monkeypatch):  # noqa: F811
        """C4477: the run's re-render and the responder give the plan's file in the device's
        forms (its markers here), the bytes the confirm bound; the replace onto it restores."""
        from modules.nsot import ztp_responder
        make, go = run
        marked = "hostname r2\nboot-start-marker\nboot-end-marker\n"
        assert "\nboot-start-marker\nboot-end-marker\n" in lab["captured"], \
            "floor: the router's capture prints its markers"
        dev = make()
        served, real = [], ztp_responder.restore_gate

        def gate(peer, filename, **kw):
            got = real(peer, filename, **kw)
            served.append(got["config"].decode("utf-8"))
            return got

        monkeypatch.setattr(ztp_responder, "restore_gate", gate)
        out = go()
        assert out["result"] == "restored" and out["ok"], out["words"]
        assert len(served) == 1 and served[0].count(marked) == 1, served[0][:200]

    def test_the_file_served_keeps_what_intent_cannot_hold(self, run, lab, monkeypatch):  # noqa: F811
        """C4478: the router's own trustpoint, certificate chains and licence UDI are in the
        file served, as it holds them, so the replace removes none of them."""
        from modules.nsot import normalize, ztp_responder
        make, go = run
        names = normalize.excluded_unrenderable(lab["captured"])
        assert len(names) >= 3, f"floor: the router's own blocks: {names}"
        make()
        served, real = [], ztp_responder.restore_gate

        def gate(peer, filename, **kw):
            got = real(peer, filename, **kw)
            served.append(got["config"].decode("utf-8"))
            return got

        monkeypatch.setattr(ztp_responder, "restore_gate", gate)
        out = go()
        assert out["result"] == "restored" and out["ok"], out["words"]
        assert len(served) == 1 and all(n in served[0] for n in names), names


class TestRefusedByTheDevice:
    """C4474: the switch answered the replace `%The input file is not a valid config file.`
    and the run went on to verify, confirm and roll back a change that never landed."""

    def test_a_replace_refused_with_nothing_changed_is_never_rolled_back(self, run):
        make, go = run
        dev = make(refuse_file="clean")
        before = dev.running
        out = go()
        assert out["result"] == "not restored" and not out["ok"], out["words"]
        assert "r2 refused the replace (%The input file is not a valid config file" in \
            out["words"]
        assert "nothing was replaced and nothing was rolled back" in out["words"]
        assert [s for s in dev.sent if s.startswith("configure replace")] == [
            _replace(out["fingerprint"])], "one replace, the refused one: no rollback sent"
        assert "configure confirm" not in dev.sent
        assert out["rollback"]["performed"] is False and not out.get("timer")
        assert "verify on a new session" not in [x["step"] for x in out["steps"]]
        assert dev.running == before and dev.files == {} and out["receipt"]["written"]

    def test_a_replace_aborted_after_its_passes_is_read_as_refused(self, run):
        """C4476: "Rollback aborted after 5 passes" carries no `%`; it is the replace's
        failure, read as the device refusing it, nothing confirmed and nothing rolled back."""
        make, go = run
        dev = make(refuse_file="aborted")
        before = dev.running
        out = go()
        assert out["result"] == "not restored", out["words"]
        assert out["replace"]["errors"] == ["Rollback aborted after 5 passes"]
        assert "r2 refused the replace (Rollback aborted after 5 passes)" in out["words"]
        assert "configure confirm" not in dev.sent
        assert [s for s in dev.sent if s.startswith("configure replace")] == [
            _replace(out["fingerprint"])]
        assert dev.running == before

    def test_a_replace_that_moved_the_device_with_an_error_is_verified_then_rolled_back(
            self, run, lab):  # noqa: F811
        """Its review's M1: moved, it is verified as any replace (a `%` line is not always a
        refusal); not at intent it is rolled back, the device's own words kept."""
        make, go = run
        dev = make(refuse_file="partway",
                   after=_with(lab["captured"], "ip host another-host 192.0.2.98"))
        before = dev.running
        out = go()
        fp = out["fingerprint"]
        back = f"configure replace bootflash:mercury-before-{fp}.cfg list force"
        assert out["result"] == "rolled back", out["words"]
        assert out["words"].startswith(
            "r2 answered the replace with %The input file is not a valid config file.; not at "
            "intent after the replace (-1 against intent); rolled back: equal to the "
            "configuration before"), out["words"]
        assert back in dev.sent and dev.sent.index("configure confirm") > dev.sent.index(back)
        assert dev.running == before and dev.pending is False
        # C4484: its receipt keeps the stage it stopped at and a verify that did not pass.
        from modules.nsot import receipts
        row = next(r for r in receipts.read("Lab", "r2")["rows"]
                   if r["id"] == out["receipt"]["id"])
        assert row["stage"] == "rollback" and row["checks"]["ok"] is False
        assert row["checks"]["issues"], row["checks"]

    def test_a_replace_that_lands_whole_printing_a_note_is_restored(self, run):
        """Its review's M1: an informational `%` line beside a replace that landed whole
        never rolls a good restore back."""
        make, go = run
        dev = make(refuse_file="note")
        out = go()
        assert out["result"] == "restored" and out["ok"], out["words"]
        assert "; the replace printed % Applying VLAN changes may take few minutes" in \
            out["words"]
        assert not any(s.startswith("configure replace bootflash:mercury-before-")
                       for s in dev.sent)

    def test_a_read_that_fails_after_the_error_still_verifies_and_rolls_back(self, run, lab):  # noqa: F811,E501
        """Its review's H1: the read after an error raising never skips the rollback."""
        make, go = run
        dev = make(refuse_file="partway", unreadable_after_refusal=True,
                   after=_with(lab["captured"], "ip host another-host 192.0.2.98"))
        before = dev.running
        out = go()
        assert out["result"] == "rolled back", out["words"]
        assert "(the read after it failed: " in out["words"]
        assert dev.running == before

    def test_an_order_only_change_is_never_called_nothing_replaced(self, run):
        """Its review's L1: equivalent is not unchanged; reordered lines are verified."""
        make, go = run
        dev = make(refuse_file="reorder")
        out = go()
        assert "nothing was replaced" not in out["words"], out["words"]
        assert "verify on a new session" in [x["step"] for x in out["steps"]]

    def test_a_refusal_with_its_timer_pending_is_waited_out_sending_nothing(self, run):
        """Its review's L2: nothing changed, a timer pending: no rollback replace is sent, and
        the timer is waited out under the hold."""
        make, go = run
        dev = make(refuse_file="clean_pending")
        out = go()
        assert out["result"] == "not restored", out["words"]
        assert "its rollback timer is pending, so it is waited out under the hold" in \
            out["words"]
        assert [s for s in dev.sent if s.startswith("configure replace")] == [
            _replace(out["fingerprint"])]
        assert "configure confirm" not in dev.sent
        assert out["timer"]["state"] == "before", out["timer"]

    def test_a_refusal_its_timer_then_moved_is_never_called_not_restored(self, run, lab):  # noqa: F811,E501
        """Its review's L2: where the pending timer leaves the device elsewhere, the result
        never says nothing changed."""
        make, go = run
        make(refuse_file="clean_pending",
             timer_lands=_with(lab["captured"], "ip host timer-landed 192.0.2.97"))
        out = go()
        assert out["result"] == "NOT rolled back", out["words"]
        assert out["timer"]["state"] == "moved", out["timer"]


class TestRolledBack:
    def test_not_at_intent_after_the_replace_is_rolled_back_read_back_then_confirmed(
            self, run, lab):  # noqa: F811
        make, go = run
        dev = make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"))
        before = dev.running
        out = go()
        assert out["result"] == "rolled back", out["words"]
        fp = out["fingerprint"]
        back = f"configure replace bootflash:mercury-before-{fp}.cfg list force"
        assert back in dev.sent
        # Confirmed only after the read-back equalled BEFORE (the review's H1).
        assert dev.sent.index("configure confirm") > dev.sent.index(back)
        assert out["rollback"]["state"] == "restored"
        assert out["rollback"]["detail"] == "equal to the configuration before"
        assert dev.running == before and dev.files == {} and dev.pending is False
        assert out["golden"] == {}

    def test_a_rollback_refused_under_the_timer_is_never_confirmed_and_kept(
            self, run, lab):  # noqa: F811
        """The review's H1 and H2: the device refuses the rollback's replace while its own
        timer is pending; Mercury confirms nothing (the timer is left to put it back) and,
        while the device is not back where it was (here its timer does not put it back
        either: L2's wait reads it moved), keeps the rollback file. A timer that does put it
        back: TestTheTimer."""
        make, go = run
        dev = make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"),
                   refuse_pending=True, timer_reverts=False)
        out = go()
        fp = out["fingerprint"]
        assert out["result"] == "NOT rolled back", out["words"]
        assert "configure confirm" not in dev.sent and dev.pending is True
        assert "the device's own timer is still pending and is left to put it back" in \
            out["words"]
        assert out["kept"] == f"bootflash:mercury-before-{fp}.cfg"
        assert f"mercury-before-{fp}.cfg" in dev.files
        assert f"delete /force bootflash:mercury-before-{fp}.cfg" not in dev.sent
        assert f"kept on r2 as bootflash:mercury-before-{fp}.cfg" in out["words"]

    def test_too_near_the_timer_s_end_is_left_to_the_timer_and_rolled_back(self, run):
        """The review's M5: the verify comes past the timer's end less its margin, so no
        confirm is sent there."""
        make, go = run
        dev = make(replace_takes=RI.TIMER_MINUTES * 60 - RI.CONFIRM_MARGIN_S + 5)
        out = go()
        fp = out["fingerprint"]
        assert out["result"] == "rolled back", out["words"]
        assert "too near the timer's end to confirm" in out["words"]
        back = f"configure replace bootflash:mercury-before-{fp}.cfg list force"
        assert dev.sent.index(back) < dev.sent.index("configure confirm")
        assert dev.sent.count("configure confirm") == 1


class TestLost:
    def test_no_session_after_the_replace_is_said_and_the_rollback_file_kept(self, run):
        make, go = run
        dev = make(lost_after_replace=True)
        out = go()
        fp = out["fingerprint"]
        assert out["result"] == "NOT rolled back" and not out["ok"]
        assert "No route to host" in out["words"]
        assert f"the device's own timer puts it back {RI.TIMER_MINUTES} minute(s)" in \
            out["words"]
        assert out["sent"] and out["receipt"]["written"]
        # Nothing could delete the fetched file, said, never claimed; the rollback file kept.
        assert [(f["file"], f["gone"]) for f in out["files"]] == [
            (f"mercury-intent-{fp}.cfg", None)]
        assert out["kept"] == f"bootflash:mercury-before-{fp}.cfg"
        assert len(dev.files) == 2

    def test_a_read_that_fails_while_tidying_is_said_and_the_run_recorded(self, run):
        """The review's M1: the `dir` after each delete fails; the run still ends restored,
        recorded, each file's deletion said as not known."""
        make, go = run
        dev = make(dir_fails_after_replace=True)
        out = go()
        assert out["result"] == "restored", out["words"]
        assert out["receipt"]["written"] and out["golden"]["ok"]
        assert [f["gone"] for f in out["files"]] == [None, None]
        assert all("Socket is closed" in f["lost"] for f in out["files"])
        assert dev.files == {}


class TestTheTimer:
    """C4469's L2: the hold outlasts the device's own timer. A timed replace whose timer is not
    read gone after a confirm is waited out under the hold (`ReplaceSession.settle`: the
    timer's end and the bounce's settle bound, then until nothing is pending), the device
    read ONCE on a new session, and what the timer did recorded; a timer read gone after a
    confirm is never waited for."""

    def _bound(self):
        from modules.heal.bounce import SETTLE_BOUND_S
        return RI.TIMER_MINUTES * 60 + SETTLE_BOUND_S

    def test_a_timer_left_pending_is_waited_out_held_and_what_it_did_recorded(
            self, run, lab):  # noqa: F811
        make, go = run
        dev = make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"),
                   refuse_pending=True)
        before = dev.running
        out = go()
        sent_at = dev.timer_end - RI.TIMER_MINUTES * 60 - dev.replace_takes
        assert out["result"] == "rolled back", out["words"]
        assert "the device's own timer put r2 back: equal to the configuration before" in \
            out["words"]
        # Never confirmed (the review's H1 still): the device's timer put it back.
        assert "configure confirm" not in dev.sent and dev.running == before
        assert out["timer"]["state"] == "before"
        assert out["timer"]["settle"]["pending"] is False
        assert out["rollback"]["state"] == "restored" and out["rollback"]["performed"]
        # The hold outlasts the timer: a session opened past its end and the settle bound,
        # every session while r2 was held, and the hold released only after.
        opened = go.state["opened"]
        assert max(t for t, _h in opened) >= sent_at + self._bound()
        assert all(h for _t, h in opened), opened
        from modules.nsot import device_ops
        assert device_ops.holder("Lab", "r2") is None
        assert any(s["step"] == "wait out the device's timer" for s in out["steps"])
        # Back where it was: nothing kept, both files tidied.
        assert "kept" not in out and dev.files == {}
        # The receipt is written after the correction (the review of L2's L5).
        from modules.nsot import receipts
        row = next(r for r in receipts.read("Lab", "r2")["rows"]
                   if r["id"] == out["receipt"]["id"])
        assert row["rollback"]["performed"] and row["rollback"]["state"] == "restored"
        assert "put back by the device's own timer" in row["rollback"]["detail"]

    def test_the_wait_counts_from_the_replace_s_end(self, run, lab):  # noqa: F811
        """The review of L2's M2: the device counts its minutes from the replace's end; a
        replace taking longer than the settle bound is still waited out from there."""
        from modules.heal.bounce import SETTLE_BOUND_S, utc
        make, go = run
        dev = make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"),
                   refuse_pending=True, replace_takes=SETTLE_BOUND_S + 50)
        out = go()
        assert out["result"] == "rolled back", out["words"]
        assert out["timer"]["settle"]["waited_until"] >= utc(dev.timer_end + SETTLE_BOUND_S)

    def test_a_rollback_confirm_past_the_margin_is_never_read_as_the_timer_gone(
            self, run, lab):  # noqa: F811
        """The review of L2's M1: the rollback's confirm comes past the timer's end less its
        margin, so the device's own revert may be running: it is waited out, never trusted."""
        make, go = run
        make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"),
             replace_takes=RI.TIMER_MINUTES * 60 - RI.CONFIRM_MARGIN_S + 5)
        out = go()
        assert out["result"] == "rolled back", out["words"]
        assert go.state["clock"].slept and out["timer"]["state"] == "before"

    def test_a_confirmed_timer_is_never_waited_for(self, run):
        make, go = run
        make()
        out = go()
        assert out["result"] == "restored", out["words"]
        assert go.state["clock"].slept == [] and "timer" not in out

    def test_a_rollback_confirmed_and_read_gone_is_never_waited_for(self, run, lab):  # noqa: F811
        make, go = run
        make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"))
        out = go()
        assert out["result"] == "rolled back", out["words"]
        assert go.state["clock"].slept == [] and "timer" not in out

    def test_sessions_back_after_the_timer_read_it_put_back(self, run):
        make, go = run
        dev = make(lost_after_replace=True, lost_until=T0 + 200)
        before = dev.running
        out = go()
        assert out["result"] == "rolled back", out["words"]
        assert "No route to host" in out["words"]
        assert "the device's own timer put r2 back" in out["words"]
        assert dev.running == before and dev.files == {} and "kept" not in out

    def test_a_timer_that_lands_elsewhere_is_never_called_rolled_back(
            self, run, lab):  # noqa: F811
        make, go = run
        dev = make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"),
                   confirm_ignored=True,
                   timer_lands=_with(lab["captured"], "ip host stray-host 192.0.2.97"))
        out = go()
        fp = out["fingerprint"]
        assert out["result"] == "NOT rolled back", out["words"]
        assert out["timer"]["state"] == "moved"
        assert "after the timer's end 1 line(s) of the configuration before missing, 1 added" \
            in out["words"]
        assert out["rollback"]["state"] == "partial"
        assert out["kept"] == f"bootflash:mercury-before-{fp}.cfg"
        assert f"mercury-before-{fp}.cfg" in dev.files

    def test_a_device_unread_after_the_timer_is_said_never_guessed(self, run):
        make, go = run
        make(lost_after_replace=True)
        out = go()
        assert out["result"] == "NOT rolled back", out["words"]
        assert out["timer"]["state"] == "unread"
        assert out["timer"]["settle"]["pending"] is None
        assert "after the timer's end r2 could not be read: OSError: No route to host" in \
            out["words"]

    def test_a_rollback_still_pending_after_the_watch_is_said(self, run, lab):  # noqa: F811
        """The review of L2's L3: a wait that never reads the timer gone says so."""
        make, go = run
        make(after=_with(lab["captured"], "ip host another-host 192.0.2.98"),
             refuse_pending=True, timer_reverts=False)
        out = go()
        assert out["timer"]["settle"]["pending"] is True
        assert "a rollback still pending on r2 at " in out["words"]
        assert "after the watch past its timer's end" in out["words"]
