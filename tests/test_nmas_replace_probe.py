"""The configure-replace probe (scripts/nmas-replace-probe; docs/RESTORE_OR_KEEP_DESIGN.md, item 2,
Restore intent's unknowns; C4463).

The probe MEASURES what IOS and IOS-XE do with ``configure replace``, so its tests hold its
reading, deciding, refusing and restoring, never a claim about the devices. The device is faked
at the probe's seams (``_session``, ``_host_key`` and ``modules.commands.run_device_command``), as
tests/test_nmas_revert_probe.py fakes it. The fake's answers are INPUTS to the probe, modelled on
the command reference (a replace with ``time`` and no archive answers a ``%`` line; the rollback
timer clears as the rollback starts, and the rollback takes time); the probe exists to measure
the real ones. The running configuration, the two ``show file systems`` answers and the ``dir``
listing are real captures (tests/fixtures/).
"""

import calendar
import importlib.util
import os
import re
import types
from importlib.machinery import SourceFileLoader

import pytest

from modules.nsot import device_ops as D

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "scripts", "nmas-replace-probe")


def _load():
    loader = SourceFileLoader("replaceprobe", PATH)
    spec = importlib.util.spec_from_file_location("replaceprobe", PATH, loader=loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


_MODULE = []


def _module():
    if not _MODULE:
        _MODULE.append(_load())
    return _MODULE[0]


class _Probe:
    """The probe, loaded on its first use in a test's body, never at collection: where the script
    is absent this file still collects and each test fails in its own body (red-green reads a
    test red only so). Reads, sets and deletes go to the loaded module (monkeypatch's too)."""

    def __getattr__(self, name):
        return getattr(_module(), name)

    def __setattr__(self, name, value):
        setattr(_module(), name, value)

    def __delattr__(self, name):
        delattr(_module(), name)


P = _Probe()


def _cap(*parts):
    with open(os.path.join(ROOT, "tests", "fixtures", *parts), encoding="utf-8") as fh:
        return fh.read()


R3 = _cap("configs", "fleet", "r3.cfg")
FS_XE = _cap("operational", "r1__show_file_systems.txt")
FS_IOS = _cap("operational", "s1__show_file_systems.txt")
DIR_NVRAM = _cap("console", "s5-session-enable-dir-nvram.txt")
SAVE = re.compile(r"^\s*(?:do\s+)?(?:wr|write|copy\s+\S*run\S*\s+(?:startup|nvram))", re.I)
T0 = calendar.timegm((2026, 12, 6, 1, 0, 0, 0, 0, 0))          # 18:00 Denver: no backup
KEY = "SHA256:fakefingerprintofapublickey"
#: r3's local account line (the capture's), which a repair resends when a replace drops it.
ACCOUNT = next(ln for ln in R3.splitlines() if ln.startswith("username "))


class Clock:
    def __init__(self, now=T0):
        self.now = float(now)

    def time(self):
        return self.now

    def sleep(self, s):
        self.now += s


class FakeIOS:
    """One device shared by every session the probe opens: its running configuration (the
    capture and the top-level lines added to it), its files, its rollback timer.

    ``archive`` False answers a replace with ``time`` with a ``%`` line; ``time_ignored`` answers
    it with a syslog-form line and does nothing; ``revert_delay`` is how long the device's own
    rollback takes once its timer has cleared (the running configuration unchanged until then);
    ``replace_drops`` is a line of the capture a replace also removes; ``unreachable`` are
    ``(from, to)`` seconds after T0 when no session opens; ``key_refused`` refuses every session
    once a replace has run, with Mercury's host-key refusal; ``quiet`` answers the copy with no
    filename prompt; ``prompt`` is the copy's prompt instead of the filename's; ``copy_lost``
    answers the filename and says bytes copied, and writes no file; ``copy_undecided`` answers
    the filename with neither bytes copied nor a refusal; ``confirm_lies`` answers ``configure confirm`` and
    rolls back anyway, ``revert_delay`` after the timer's end; ``confirm_fails`` answers it and
    keeps the timer; ``copy_silent`` answers the copy with nothing yet (a late prompt);
    ``stale_prompt`` leaves a prompt in each session's channel, which ends a read that neither
    empties the channel nor waits for its line's echo (C4466: the switch's timed replaces read
    only a prompt in 0.1 s); ``xe_dns`` answers ``ipv6 host`` as IOS XE 17.6 does, a warning,
    the line not taken (C4465, measured on the router 2026-12-06)."""

    def __init__(self, clock, *, archive=True, fs=FS_XE, replace_drops="", unreachable=(),
                 quiet=False, prompt="", files=(), pending=False, revert_delay=30.0,
                 time_ignored=False, copy_lost=False, key_refused=False, confirm_lies=False,
                 confirm_fails=False, copy_silent=False, stale_prompt=False, xe_dns=False,
                 copy_undecided=False):
        self.clock, self.archive, self.fs_text = clock, archive, fs
        self.fs = P.file_system(fs)
        self.replace_drops, self.unreachable, self.quiet, self.prompt = \
            replace_drops, unreachable, quiet, prompt
        self.revert_delay, self.time_ignored, self.copy_lost, self.key_refused = \
            revert_delay, time_ignored, copy_lost, key_refused
        self.base = [ln for ln in R3.splitlines() if ln.strip() != "end"]
        self.dropped, self.added = set(), []
        self.files = {f: [] for f in files}
        self.pending = {"expires": clock.now + 600, "to": ([], set())} if pending else None
        self.reverting = None
        self.sent, self.saves, self.opened, self.awaiting = [], [], 0, ""
        self.ctrl_c, self.archives, self.replaced = 0, 0, False
        self.confirm_lies, self.confirm_fails, self.copy_silent = \
            confirm_lies, confirm_fails, copy_silent
        self.stale_prompt, self.xe_dns, self.copy_undecided = stale_prompt, xe_dns, copy_undecided

    # ------------------------------------------------------------- state
    def tick(self):
        if self.pending and self.clock.now >= self.pending["expires"]:
            # The timer clears as the rollback STARTS; the rollback itself takes revert_delay.
            self.reverting = {"at": self.pending["expires"] + self.revert_delay,
                              "to": self.pending["to"]}
            self.pending = None
        if self.reverting and self.clock.now >= self.reverting["at"]:
            self.added, self.dropped = (list(self.reverting["to"][0]),
                                        set(self.reverting["to"][1]))
            self.reverting = None

    def state(self):
        return list(self.added), set(self.dropped)

    def running(self):
        lines = [ln for ln in self.base if ln not in self.dropped]
        return "\n".join(lines + self.added + ["end"]) + "\n"

    def open(self):
        self.tick()
        t = self.clock.now - T0
        if any(a <= t < b for a, b in self.unreachable):
            raise OSError("TCP connection to device failed")
        if self.key_refused and self.replaced:
            from modules.host_keys import HostKeyRefused
            raise HostKeyRefused("192.0.2.3 presented a key Mercury does not hold")
        self.opened += 1
        return Conn(self)

    def show(self, cmd):
        self.tick()
        if cmd == "show running-config":
            return self.running()
        if cmd == "show file systems":
            return self.fs_text
        if cmd == f"dir {self.fs}":
            names = "".join(f"   12  -rw-   4012   Dec 6 2026 01:00:00 +00:00  {f}\n"
                            for f in self.files)
            return (f"Directory of {self.fs}/\n\n{names}\n"
                    "5183766528 bytes total (4012085248 bytes free)\n")
        if cmd == "show archive":
            return ("The maximum archive configurations allowed is 10.\nThere are currently 0 "
                    "archive configurations saved.\n" if self.archive else
                    "Archive feature not enabled\n")
        if cmd == P.ROLLBACK_READ:
            if not self.pending:
                return "%No Rollback Confirmed Change pending\n"
            return "Timer type     : absolute\nTimer value    : 1 minutes\n"
        return "% Invalid input detected at '^' marker.\n"

    def replace(self, line):
        """``configure replace <file> list force [time <n>]``."""
        self.tick()
        self.sent.append(line)
        self.replaced = True
        parts = line.split()
        name = parts[2][len(self.fs):]
        if name not in self.files:
            return f"%Error opening {parts[2]} (File not found)\nr3#"
        timer = int(parts[parts.index("time") + 1]) if "time" in parts else 0
        if timer and self.time_ignored:
            return ("*Dec  6 01:00:00.000: %ARCHIVE_ISSUE-3-NOARCHIVE: archive is not "
                    "configured\nr3#")
        if timer and not self.archive:
            return "% Rollback Confirmed Change requires the archive to be configured\nr3#"
        if timer:
            self.pending = {"expires": self.clock.now + timer * 60, "to": self.state()}
            self.archives += 1
            self.files[f"archive-Dec--6-01-00-00.000-{self.archives}"] = None
        before = set(self.added)
        self.added, self.dropped = list(self.files[name][0]), set(self.files[name][1])
        if self.replace_drops:
            self.dropped.add(self.replace_drops)
        gone = "".join(f"no {x}\n" for x in before - set(self.added))
        return (f"!List of Commands:\n{gone}end\n!Pass 1\nTotal number of passes: 1\n"
                "Rollback Done\nr3#")

    def batch(self, text):
        self.tick()
        out = []
        for line in text.split("\n"):
            self.sent.append(line)
            s = line.strip()
            if SAVE.match(s):
                self.saves.append(s)
            if self.awaiting and s == "":
                if self.copy_undecided:
                    self.awaiting = ""
                    return "Building configuration...\nr3#"
                if self.copy_lost:
                    self.awaiting = ""
                    return "4012 bytes copied in 0.120 secs\nr3#"
                self.files[self.awaiting] = self.state()
                self.awaiting = ""
                out.append("4012 bytes copied in 0.120 secs")
            elif s.startswith("copy running-config "):
                name = s.split()[2][len(self.fs):]
                if self.prompt:
                    out.append(self.prompt)
                    return "\n".join(out)
                if self.copy_silent:
                    self.awaiting = name
                    return ""
                if self.quiet:
                    self.files[name] = self.state()
                    out.append("4012 bytes copied in 0.120 secs")
                else:
                    self.awaiting = name
                    return f"Destination filename [{name}]? "
            elif s in ("configure terminal", "end", ""):
                pass
            elif s == "configure confirm":
                if not self.pending:
                    out.append("%No Rollback Confirmed Change pending")
                elif self.confirm_lies:
                    # The timer read clears, and the rollback still runs at the timer's end.
                    self.reverting = {"at": self.pending["expires"] + self.revert_delay,
                                      "to": self.pending["to"]}
                if not self.confirm_fails:
                    self.pending = None
            elif s.startswith("no ") and s[3:] in self.added:
                self.added.remove(s[3:])
            elif s.startswith("ipv6 host ") and self.xe_dns:
                out.append("% Warning: This DNS CLI is no more supported, Please refer to "
                           "config guide for more information")
            elif s.startswith(("ip host ", "ipv6 host ")):
                self.added.append(s)
            elif s in self.dropped:
                self.dropped.discard(s)
            else:
                out.append("% Invalid input detected at '^' marker.")
        return "\n".join(out + ["r3#"])

    def delete(self, line):
        self.sent.append(line)
        self.files.pop(line.split()[-1][len(self.fs):], None)
        return "r3#"


class Conn:
    def __init__(self, dev):
        self.device = dev
        self.buffer = "r3#" if dev.stale_prompt else ""
        self.chunks = []

    def clear_buffer(self):
        self.buffer = ""

    def enable(self):
        pass

    def find_prompt(self):
        return "r3#"

    def send_command(self, line, **kw):
        assert kw.get("expect_string") == re.escape("r3#")
        if line.startswith("configure replace "):
            if self.buffer and not kw.get("cmd_verify"):
                # The stale prompt ends the read; the device runs the replace all the same.
                self.device.replace(line)
                stale, self.buffer = self.buffer, ""
                return stale
            return self.device.replace(line)
        if line.startswith("delete /force "):
            return self.device.delete(line)
        raise AssertionError(f"unexpected send_command: {line}")

    def send_command_timing(self, text, **kw):
        return self.device.batch(text)

    def write_channel(self, text):
        if text == "\n":
            # C4473: a copy's filename answered; its answer comes by channel reads, read
            # until the prompt returns (or a prompt never answered), as the device prints it.
            self.chunks.append(self.device.batch(text))
            return
        assert text == "\x03"
        self.device.ctrl_c += 1

    def read_channel(self):
        return self.chunks.pop(0) if self.chunks else ""

    def disconnect(self):
        pass


@pytest.fixture(autouse=True)
def no_hold_survives_a_test():
    yield
    with D._mu:
        stale = list(D._held.items())
        D._held.clear()
    for _key, info in stale:
        if info["fd"] is not None:
            os.close(info["fd"])


@pytest.fixture
def lab(monkeypatch, tmp_path):
    clock = Clock()
    # The planned window is recorded in this test's own folder (C1864).
    monkeypatch.setattr("modules.restarts._data", lambda name: str(tmp_path / name))
    # The run's record in Mercury's operations' record (C4521) is in the test's own list
    # folder (tests/test_saved_plans.py's `store`).
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "list"))
    monkeypatch.setattr("modules.config.list_data_path", lambda name: str(tmp_path / "list"))
    monkeypatch.setattr("modules.commands.run_device_command",
                        lambda conn, cmd, **kw: conn.device.show(cmd))
    state = types.SimpleNamespace(clock=clock, dev=None, asked=[])

    def host_key(ip):
        state.asked.append(ip)
        return KEY

    def make(**kw):
        # The probe's seams are set here, in the test's body, never in the fixture's setup
        # (where the script is absent, a test is then red, not an error).
        monkeypatch.setattr(P, "CLOCK", clock.time)
        monkeypatch.setattr(P, "SLEEP", clock.sleep)
        monkeypatch.setattr(P, "_host_key", host_key)
        state.dev = FakeIOS(clock, **kw)
        monkeypatch.setattr(P, "_session", lambda device: state.dev.open())
        return state.dev

    state.make = make
    return state


def _args(**kw):
    base = {"list_name": "Lab", "device": "r3", "actor": "op@example.invalid", "apply": True,
            "timer": 1, "leg": list(P.LEGS), "out": "/nonexistent", "accept_no_timer": False}
    return types.SimpleNamespace(**{**base, **kw})


DEVICE = {"hostname": "r3", "ip": "192.0.2.3", "device_type": "cisco_xe"}
DEVICE_V6 = {"hostname": "r3", "ip": "2001:DB8::3", "device_type": "cisco_xe"}


def _run(lab, device=DEVICE, **kw):
    return P.run(_args(**kw), dict(device), {})


def _results(rec):
    return {k: rec["legs"][k]["result"] for k in P.LEGS if k in rec["legs"]}


# ---------------------------------------------------------------------------- the program

class TestDryRun:
    def test_it_connects_to_nothing_and_prints_every_line_it_may_send(self, monkeypatch, capsys):
        monkeypatch.setattr(P, "_session", lambda d: pytest.fail("a dry run connected"))
        assert P.main(["--timer", "2"]) == 0
        out = capsys.readouterr().out
        assert out.startswith("DRY RUN: nothing connects and nothing is sent")
        for line in P.program("<fs>:", 2):
            assert f"  {line}\n" in out
        assert "  configure replace <fs>:mercury-replace-probe.cfg list force time 2\n" in out
        assert "  delete /force <fs>:mercury-replace-probe.cfg\n" in out

    def test_the_program_never_saves(self):
        prog = P.program("flash0:", 1)
        assert not [ln for ln in prog if SAVE.match(ln)]
        assert [ln for ln in prog if ln.startswith("copy ")] == [
            "copy running-config flash0:mercury-replace-probe.cfg"]

    def test_the_timed_legs_come_first(self):
        assert P.LEGS == ("confirm", "revert", "replace")
        replaces = [ln for ln in P.program("flash0:", 1) if ln.startswith("configure replace")]
        assert [ln.endswith("time 1") for ln in replaces] == [True, True, False]

    def test_the_plant_is_one_ipv4_and_one_ipv6_documentation_address(self):
        import ipaddress
        addrs = [ipaddress.ip_address(ln.split()[-1]) for ln in P.PLANT]
        assert sorted(a.version for a in addrs) == [4, 6]
        assert all(a in ipaddress.ip_network("192.0.2.0/24") or
                   a in ipaddress.ip_network("2001:db8::/32") for a in addrs)
        assert P.teardown() == [f"no {ln}" for ln in P.PLANT]

    @pytest.mark.parametrize("platform,v6_line", [
        ("cisco_ios", "ipv6 host mercury-replace-probe6 2001:DB8::1"),
        ("cisco_iosxe", "ip host mercury-replace-probe6 2001:DB8::1"),
    ])
    def test_each_dialect_s_plant_takes_an_ipv6_entry_its_own_way(self, platform, v6_line):
        """C4465: IOS XE 17.6 answers `ipv6 host` with a warning and does not take it (the
        router's first run, 2026-12-06), so IOS-XE's IPv6 entry is an `ip host` one."""
        import ipaddress
        lines = P.plant_lines(platform)
        assert v6_line in lines
        addrs = [ipaddress.ip_address(ln.split()[-1]) for ln in lines]
        assert sorted(a.version for a in addrs) == [4, 6]
        assert P.teardown(lines) == [f"no {ln}" for ln in lines]
        assert all(ln in P.program("flash0:", 1, lines) for ln in lines)


class TestReading:
    def test_the_default_file_system_each_dialect(self):
        assert P.file_system(FS_XE) == "bootflash:"
        assert P.file_system(FS_IOS) == "flash0:"

    def test_no_default_file_system_is_empty(self):
        assert P.file_system(FS_XE.replace("*", " ")) == ""

    def test_bytes_free(self):
        assert P.bytes_free("5183766528 bytes total (4012085248 bytes free)") == 4012085248
        assert P.bytes_free("nothing") is None

    def test_a_dir_listing_s_names_and_no_listing_is_none(self):
        assert P.dir_names(DIR_NVRAM) == ["persistent-data", "private-config", "startup-config",
                                          "udi"]
        assert P.dir_names("% Invalid input detected at '^' marker.\n") is None


# ---------------------------------------------------------------------------- refusals

class TestRefusedBeforeSending:
    @pytest.mark.parametrize("kw, words", [
        ({"timer": 0}, "is not a whole number of minutes from 1 to 10"),
        ({"timer": 11}, "is not a whole number of minutes from 1 to 10"),
        ({"leg": ["sideways"]}, "--leg sideways is not one of confirm, revert, replace"),
        ({"actor": ""}, "--apply needs --list, --device, --actor"),
        ({"device": "r3; reload"}, "is not one device name"),
    ])
    def test_an_argument_out_of_shape(self, kw, words):
        assert words in P.refusal(_args(**kw), now=T0)

    def test_the_lab_declares_s3_never_probed(self):
        assert "declared never-probe" in P.refusal(_args(device="s3"), now=T0)

    @pytest.mark.parametrize("h, m, refused", [(8, 51, False), (8, 52, True), (9, 45, True),
                                               (10, 31, False)])
    def test_the_backup_window_over_the_whole_run(self, h, m, refused):
        # 2026-12-06 is under MST: the window is 09:30 to 10:30 UTC; the run's planned length at
        # a 1-minute timer is 2,296 s (two timers and settles, the revert's watch, three
        # replaces at their bound, the slack), so a start at 08:52 reaches it and 08:51 does not.
        assert P.run_seconds(1) == 2296
        now = calendar.timegm((2026, 12, 6, h, m, 0, 0, 0, 0))
        got = P.refusal(_args(), now=now)
        assert bool(got) is refused, got
        if refused:
            assert "overlaps the hypervisor's nightly backup window" in got

    def test_main_refuses_a_device_not_in_the_list_before_connecting(self, monkeypatch, capsys):
        monkeypatch.setattr(P, "CLOCK", lambda: T0)
        monkeypatch.setattr(P, "_device", lambda l, h: None)
        monkeypatch.setattr(P, "_session", lambda d: pytest.fail("connected"))
        assert P.main(["--list", "Lab", "--device", "r3", "--actor", "op", "--out", "/x",
                       "--apply"]) == 1
        assert "REFUSED: --device r3 is not in list Lab" in capsys.readouterr().out

    def test_a_file_already_there_is_refused_and_nothing_sent(self, lab):
        dev = lab.make(files=[P.FILE])
        rec = _run(lab)
        assert "is already on r3" in rec["refused"]
        assert dev.sent == []

    def test_a_rollback_already_pending_is_refused_and_nothing_sent(self, lab):
        dev = lab.make(pending=True)
        rec = _run(lab)
        assert "a configuration rollback is already pending" in rec["refused"]
        assert dev.sent == []

    def test_no_default_file_system_is_refused(self, lab):
        dev = lab.make(fs=FS_XE.replace("*", " "))
        rec = _run(lab)
        assert "named no default file system" in rec["refused"]
        assert dev.sent == []

    def test_a_window_that_cannot_be_recorded_sends_nothing(self, lab, monkeypatch):
        dev = lab.make()
        monkeypatch.setattr("modules.restarts.record_planned",
                            lambda *a, **k: {"ok": False, "error": "no person"})
        rec = _run(lab)
        assert rec["refused"].startswith("REFUSED: the planned window could not be recorded "
                                         "(no person)")
        assert dev.sent == []


# ---------------------------------------------------------------------------- the run

class TestTheWindow:
    def test_recorded_before_anything_is_sent_with_no_restart_planned(self, lab, monkeypatch):
        dev = lab.make()
        seen = {}
        real = P.declare_window

        def spy(args, now):
            seen["sent_by_then"] = list(dev.sent)
            return real(args, now)

        monkeypatch.setattr(P, "declare_window", spy)
        rec = _run(lab)
        assert seen["sent_by_then"] == []
        win = rec["planned_window"]
        assert win["ok"], win
        from modules import restarts
        row = restarts.planned()["rows"][-1]
        assert row["devices"] == ["r3"] and row["list"] == "Lab"
        assert row["restarts"] is False and row["via"] == "nmas-replace-probe"
        assert row["by"] == "op@example.invalid" and "configure replace on r3" in row["why"]
        assert restarts._epoch(row["until"]) - restarts._epoch(row["from"]) == \
            P.run_seconds(1)


class TestItsRunIsMercurys:
    """C4521: the probe held the device and sent configuration with no run in Mercury's
    operations' record, so its lines read as changes from outside Mercury once the hold
    ended (the removal probe's C4520). Its run is now recorded for the whole hold
    (`privileged.probe_run`), judged by `judged`."""

    def _runs(self):
        from modules.nsot import privileged

        return privileged.runs("Lab", device="r3")["runs"]

    def test_a_run_is_recorded_as_a_configuration_change_and_ends_measured(self, lab):
        lab.make(fs=FS_IOS)
        rec = _run(lab)
        assert P.restored(rec)
        (run,) = self._runs()
        assert (run["key"], run["state"], run["outcome"], run["config_change"]) == \
            ("replace-probe", "done", "measured", True), run
        assert (run["actor"], run["legs"]) == ("op@example.invalid", list(P.LEGS))
        assert run["finished_at"] >= run["started_at"]

    def test_a_refused_run_ends_refused_claiming_no_line(self, lab):
        dev = lab.make(pending=True)
        rec = _run(lab)
        assert dev.sent == []
        (run,) = self._runs()
        assert (run["state"], run["outcome"], run["config_change"], run["why"]) == \
            ("refused", "refused", False, rec["refused"]), run

    def test_an_end_not_at_before_is_judged_not_restored(self):
        assert P.judged({"final": {"read": True, "equal": True}}) == ("done", "")
        for final in ({"read": True, "equal": False}, {"read": False},
                      {"read": True, "equal": True, "pending": True}):
            assert P.judged({"final": final})[0] == "failed", final


class TestADeviceWithAnArchive:
    def test_every_leg_measured_and_the_device_back_at_before(self, lab):
        dev = lab.make(fs=FS_IOS)
        start = dev.running()
        rec = _run(lab)
        legs = rec["legs"]
        assert rec.get("stopped") is None, rec["stopped"]
        assert _results(rec) == {"confirm": "confirmed", "revert": "reverted",
                                 "replace": "exact"}, legs
        for name in P.LEGS:
            assert legs[name]["landed"] and all("mercury-replace-probe" in x
                                                for x in legs[name]["landed"])
        assert legs["confirm"]["new_session"] is True and legs["confirm"]["host_key_kept"]
        assert legs["confirm"]["after_replace"]["pending"] is True
        assert legs["confirm"]["after_replace"]["equal"] is True
        assert "replace_no_safety_net" not in rec
        assert rec["reads"]["file_system"] == "flash0:"
        assert rec["delete"]["gone"] is True and P.FILE not in dev.files
        # The device's own archive files from the two timed replaces are listed, never deleted.
        assert rec["new_files"] == ["archive-Dec--6-01-00-00.000-1",
                                    "archive-Dec--6-01-00-00.000-2"]
        assert all(f in dev.files for f in rec["new_files"])
        assert P.restored(rec)
        assert dev.running() == start
        assert dev.saves == []
        assert "configure replace flash0:mercury-replace-probe.cfg list force" in dev.sent
        assert "configure replace flash0:mercury-replace-probe.cfg list force time 1" in dev.sent

    def test_a_prompt_already_in_the_channel_never_ends_a_replace_s_read(self, lab):
        """C4466: on the switch's first run both timed replaces answered only "s1#" in 0.1 s
        while the untimed one answered its listing and "Rollback Done" in 21.7 s. The channel
        is emptied before the line and the read starts after its echo, so every replace's
        answer is the device's own."""
        lab.make(fs=FS_IOS, stale_prompt=True)
        rec = _run(lab)
        assert _results(rec) == {"confirm": "confirmed", "revert": "reverted",
                                 "replace": "exact"}, rec["legs"]
        for name in P.LEGS:
            assert "Rollback Done" in rec["legs"][name]["answer"], (name,
                                                                    rec["legs"][name]["answer"])

    @pytest.mark.parametrize("delay", [30.0, 60.0, 150.0, 250.0])
    def test_a_rollback_that_takes_time_is_waited_for_and_the_plant_never_stays(self, lab,
                                                                                delay):
        # The timer clears as the rollback starts and the plant comes back only when it ends:
        # the probe reads the revert only at the planted state, and repairs and ends after it.
        dev = lab.make(revert_delay=delay)
        start = dev.running()
        rec = _run(lab)
        rv = rec["legs"]["revert"]
        assert rv["result"] == "reverted", rv
        assert rv["reverted_after_s"] >= 60 + delay
        assert any(a.get("at_planted") is False for a in rv["attempts"])
        assert P.restored(rec) and dev.reverting is None
        assert dev.running() == start
        assert "mercury-replace-probe" not in dev.running()

    def test_a_rollback_that_runs_despite_the_confirm_is_read_after_it_settles(self, lab):
        # A device that answers the confirm and clears its timer read, and rolls back anyway 60 s
        # after the timer's end: read past the timer only once it and SETTLE_BOUND_S have
        # passed, the confirm leg sees the plant back and never says confirmed.
        dev = lab.make(confirm_lies=True, revert_delay=60.0)
        start = dev.running()
        rec = _run(lab, leg=["confirm"])
        confirm = rec["legs"]["confirm"]
        assert confirm["result"] == "different", confirm
        assert confirm["past_timer"]["equal"] is False
        assert any("mercury-replace-probe" in x for x in confirm["past_timer"]["only_now"])
        assert P.restored(rec) and dev.running() == start

    def test_a_confirm_that_failed_waits_out_a_slow_rollback_before_the_repair(self, lab):
        # The confirm answers and the timer stays; the rollback starts at the timer's end and
        # takes 150 s, past the settle bound: the repair runs only once the plant is back, so
        # nothing lands after the run called the device restored.
        dev = lab.make(confirm_fails=True, revert_delay=150.0)
        start = dev.running()
        rec = _run(lab, leg=["confirm"])
        confirm = rec["legs"]["confirm"]
        assert confirm["result"] == "different", confirm
        assert confirm["pending_after_confirm"] is True
        assert confirm["rollback_watch"]["result"] == "reverted"
        assert confirm["rollback_watch"]["reverted_after_s"] >= 60 + 150
        assert P.restored(rec)
        lab.clock.now += 3600
        dev.tick()
        assert dev.running() == start and dev.pending is None and dev.reverting is None

    def test_a_ctrl_c_mid_leg_still_repairs_deletes_and_records(self, lab, monkeypatch):
        dev = lab.make()
        start = dev.running()
        real = P.Run.leg

        def leg(self, name):
            if name == "revert":
                raise KeyboardInterrupt
            return real(self, name)

        monkeypatch.setattr(P.Run, "leg", leg)
        try:
            rec = _run(lab)
        except KeyboardInterrupt:
            pytest.fail("the Ctrl-C reached the run's caller: the leg's repair and the record "
                        "were skipped")
        assert rec["interrupted"] is True and rec["stopped"] == "leg revert: interrupted (Ctrl-C)"
        assert rec["legs"]["confirm"]["result"] == "confirmed"
        assert "replace" not in rec["legs"]
        assert rec["delete"]["gone"] is True and P.restored(rec)
        assert dev.running() == start

    def test_no_decisive_answer_to_the_copy_types_nothing_more(self, lab):
        dev = lab.make(copy_silent=True)
        rec = _run(lab)
        assert dev.ctrl_c == 1
        assert rec["stopped"].endswith("no decisive answer to the copy (neither its filename "
                                       "prompt nor bytes copied)")
        assert rec["legs"] == {}
        copy_at = dev.sent.index("copy running-config bootflash:mercury-replace-probe.cfg")
        assert not [s for s in dev.sent[copy_at + 1:] if s.startswith(("ip host", "configure"))]

    def test_the_copy_s_filename_prompt_is_answered_and_a_quiet_one_needs_none(self, lab):
        for quiet in (False, True):
            dev = lab.make(quiet=quiet)
            rec = _run(lab)
            assert rec["copy"]["error"] == ""
            assert _results(rec)["confirm"] == "confirmed"
            assert ("" in dev.sent) is not quiet

    def test_an_unexpected_prompt_at_the_copy_is_never_answered(self, lab):
        dev = lab.make(prompt="Do you want to over write? [confirm]")
        rec = _run(lab)
        assert dev.ctrl_c == 1
        assert rec["stopped"].startswith("the copy to bootflash:mercury-replace-probe.cfg")
        assert rec["legs"] == {}
        assert not [s for s in dev.sent if s.startswith(("ip host", "configure replace"))]

    def test_a_copy_that_wrote_no_file_stops_before_any_leg(self, lab):
        dev = lab.make(copy_lost=True)
        rec = _run(lab)
        assert rec["stopped"] == ("the copy to bootflash:mercury-replace-probe.cfg: "
                                  "mercury-replace-probe.cfg is not on bootflash: after the copy "
                                  "(dir lists it not)")
        assert rec["legs"] == {}
        assert not [s for s in dev.sent if s.startswith(("ip host", "configure replace"))]

    def test_a_filename_answer_with_neither_bytes_nor_a_refusal_stops_the_copy(self, lab):
        """C4469's review, L3: a copy whose filename answer printed neither a byte count nor a
        refusal is never read as written; it stops with Ctrl-C before any leg."""
        dev = lab.make(copy_undecided=True)
        rec = _run(lab)
        assert dev.ctrl_c == 1
        assert rec["stopped"] == ("the copy to bootflash:mercury-replace-probe.cfg: no decisive "
                                  "answer after the filename's answer (neither bytes copied nor "
                                  "a refusal)")
        assert rec["legs"] == {}
        assert not [s for s in dev.sent if s.startswith(("ip host", "configure replace"))]

    @pytest.mark.parametrize("device", [DEVICE, DEVICE_V6], ids=["ipv4", "ipv6"])
    def test_the_host_key_is_read_by_the_management_address(self, lab, device):
        dev = lab.make()
        rec = _run(lab, device=device)
        assert _results(rec) == {"confirm": "confirmed", "revert": "reverted",
                                 "replace": "exact"}
        assert set(lab.asked) == {device["ip"]}
        assert rec["host_key"]["before"] == KEY
        assert P.restored(rec) and dev.saves == []


class TestADeviceWithoutAnArchive:
    def test_the_timer_refused_and_no_replace_without_a_way_back(self, lab):
        dev = lab.make(archive=False)
        start = dev.running()
        rec = _run(lab)
        assert rec["legs"]["confirm"]["result"] == "refused"
        assert "requires the archive" in rec["legs"]["confirm"]["detail"]
        assert rec["legs"]["revert"]["result"] == "not measured"
        assert rec["legs"]["revert"]["detail"].startswith("the confirm leg read refused")
        assert rec["legs"]["replace"]["result"] == "not measured"
        assert "--accept-no-timer" in rec["legs"]["replace"]["detail"]
        assert not [s for s in dev.sent if s.endswith(" list force")]
        assert "Archive feature not enabled" in rec["reads"]["archive"]
        assert dev.running() == start and P.restored(rec)
        assert dev.files == {}

    def test_accepted_the_replace_runs_and_the_decision_is_recorded(self, lab):
        dev = lab.make(archive=False)
        start = dev.running()
        rec = _run(lab, accept_no_timer=True)
        assert rec["legs"]["replace"]["result"] == "exact"
        assert rec["replace_no_safety_net"]["decided_by"] == "op@example.invalid"
        assert dev.running() == start and P.restored(rec)

    def test_an_ios_xe_device_that_refuses_ipv6_host_is_planted_and_measured(self, lab):
        """C4465: on the router (IOS XE 17.6, no archive) the plant's `ipv6 host` drew "% Warning:
        This DNS CLI is no more supported" and did not land, so every leg read not measured.
        IOS-XE's plant puts both entries in `ip host`."""
        dev = lab.make(archive=False, xe_dns=True)
        start = dev.running()
        rec = _run(lab, accept_no_timer=True)
        replace = rec["legs"]["replace"]
        assert replace["result"] == "exact", replace
        assert sorted(x.split()[-2] for x in replace["landed"]) == [
            "mercury-replace-probe", "mercury-replace-probe6"]
        assert not [s for s in dev.sent if s.startswith("ipv6 host")]
        assert rec["plant"] == P.PLANT_IOSXE
        assert dev.running() == start and P.restored(rec)

    def test_a_timed_replace_ignored_with_no_error_is_not_replaced_never_reverted(self, lab):
        dev = lab.make(time_ignored=True)
        start = dev.running()
        rec = _run(lab)
        confirm = rec["legs"]["confirm"]
        assert confirm["result"] == "not replaced", confirm
        assert confirm["errors"] == []
        assert confirm["after_replace"]["equal"] is False
        assert rec["legs"]["revert"]["result"] == "not measured"
        assert rec["legs"]["replace"]["result"] == "not measured"
        assert dev.running() == start and P.restored(rec)


class TestWhatIsWrongIsSaid:
    def test_a_replace_that_removes_more_is_different_and_the_loss_put_back(self, lab):
        line = next(ln for ln in R3.splitlines() if ln.startswith("ip domain") or
                    ln.startswith("service "))
        dev = lab.make(replace_drops=line, archive=False)
        rec = _run(lab, leg=["replace"], accept_no_timer=True)
        leg = rec["legs"]["replace"]
        assert leg["result"] == "different"
        assert any(line.strip() in x for x in leg["against_before"]["only_before"])
        steps = [s["step"] for s in leg["restore"]["steps"]]
        assert "lost lines put back" in steps
        assert P.restored(rec) and line not in dev.dropped

    def test_a_credential_line_put_back_is_masked_in_the_record(self, lab):
        dev = lab.make(replace_drops=ACCOUNT, archive=False)
        rec = _run(lab, leg=["replace"], accept_no_timer=True)
        assert P.restored(rec) and ACCOUNT in dev.sent
        secret = ACCOUNT.split()[-1]
        sent = [ln for s in rec["sent"] for ln in s["lines"]]
        assert any(ln.startswith("username ") and "<redacted" in ln for ln in sent), sent
        assert not [ln for ln in sent if ln.startswith("username ") and ln.endswith(secret)]
        import json
        assert f"password 0 {secret}" not in json.dumps(rec)

    def test_a_host_key_refused_after_the_replace_is_said(self, lab):
        lab.make(key_refused=True)
        rec = _run(lab)
        confirm = rec["legs"]["confirm"]
        assert confirm["result"] == "session lost"
        assert confirm["host_key_kept"] is False and "HostKeyRefused" in confirm["detail"]
        assert "replace" not in rec["legs"] and not P.restored(rec)

    def test_a_session_that_never_returns_says_not_restored_first(self, lab, monkeypatch,
                                                                  capsys, tmp_path):
        dev = lab.make(unreachable=((1, 10 ** 6),))
        monkeypatch.setattr(P, "_device", lambda l, h: dict(DEVICE))
        # The first session (reads, the copy) opens at T0; every later one fails.
        real_open = dev.open

        def open_once():
            if dev.opened:
                dev.clock.now = max(dev.clock.now, T0 + 1)
            return real_open()

        monkeypatch.setattr(P, "_session", lambda d: open_once())
        assert P.main(["--list", "Lab", "--device", "r3", "--actor", "op",
                       "--out", str(tmp_path), "--apply"]) == 2
        out = capsys.readouterr().out
        assert out.startswith("NOT RESTORED: r3")
        assert "the end was not read" in out
