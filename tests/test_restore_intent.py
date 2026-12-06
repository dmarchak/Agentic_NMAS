"""Restore intent's preview (docs/RESTORE_OR_KEEP_DESIGN.md item 2, slice 1; board
restore-or-keep E): `restore_intent.judge` on test_capture's lab (r2's REAL configuration and
committed intent), with the device's reads from real captures (`show file systems` from the
operational fixtures, `show archive` from the replace probe's records, C4463).

- the reads' parsing: the default file system and its free bytes on both dialects, the archive
  on and off as each device printed it, and an answer neither form names read as unknown;
- a device at intent: every gate passes but the archive's (r2 has none: an acknowledgement),
  the difference "match", the file masked, the steps naming the file system, a fingerprint;
- a departure drawn as the deploy plan compares it, with its lines;
- each refusal naming both operands: an account changed or removed, the management address on
  no interface or taken out of the file, the account Mercury signs in with missing, a device
  managed over IPv6, no file system or no room, another hold, observe-only, no committed intent;
- the fingerprint binds the file, the running read and intent's version, and `moved` names the
  part that moved with both values;
- `plan` reads on one session and sends only reads.
"""

import re

import pytest

from modules.nsot import restore_intent as RI
from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)


def _cap(name: str) -> str:
    import os
    here = os.path.join(os.path.dirname(__file__), "fixtures", "operational", name)
    with open(here, encoding="utf-8") as f:
        return f.read()


FS_XE = _cap("r1__show_file_systems.txt")
FS_IOS = _cap("s1__show_file_systems.txt")
ARCHIVE_OFF = _cap("r2__show_archive.txt")
ARCHIVE_ON = _cap("s1__show_archive.txt")
#: The inventory's row; its address and account are the capture's own (`_device`): its
#: management interface's IPv4 address and its one account.
DEVICE = {"hostname": "r2", "device_type": "cisco_xe", "platform": "cisco_iosxe"}


def _mgmt(captured: str, family: str = "ip") -> str:
    """GigabitEthernet1's address in *family* (``ip`` or ``ipv6``), as the capture holds it."""
    m = re.search(rf"^interface GigabitEthernet1\n(?: .*\n)*? {family} address (\S+)",
                  captured, re.M)
    return m.group(1).split("/")[0]


def _device(lab, **over):  # noqa: F811
    user = re.search(r"^username (\S+)", lab["captured"], re.M).group(1)
    return {**DEVICE, "ip": _mgmt(lab["captured"]), "username": user, **over}


def _reads(lab, **over):  # noqa: F811
    reads = {"running": lab["captured"], "file_systems": FS_XE, "archive": ARCHIVE_OFF}
    reads.update(over)
    return reads


def _judge(lab, device=None, **over):  # noqa: F811
    return RI.judge("Lab", "r2", dict(device or _device(lab)), _reads(lab, **over))


def _gate(j, key):
    return next(g for g in j["gates"] if g["key"] == key)


class TestTheReads:
    def test_the_default_file_system_and_its_free_bytes_each_dialect(self):
        assert RI.file_system(FS_XE) == "bootflash:"
        assert RI.file_system(FS_IOS) == "flash0:"
        assert RI.bytes_free(FS_XE) == 4009889792
        assert isinstance(RI.bytes_free(FS_IOS), int) and RI.bytes_free(FS_IOS) > 0
        assert RI.file_system("") == "" and RI.bytes_free("") is None

    def test_the_archive_as_each_device_printed_it(self):
        assert RI.archive_state(ARCHIVE_OFF) == "off"
        assert RI.archive_state(ARCHIVE_ON) == "on"
        assert RI.archive_state("% Invalid input detected at '^' marker.") == "unknown"
        assert RI.archive_state("") == "unknown"


class TestAtIntent:
    def test_a_device_at_intent_passes_every_gate_but_its_archive(self, lab):  # noqa: F811
        j = _judge(lab)
        assert j["ok"], j
        states = {g["key"]: g["state"] for g in j["gates"]}
        assert states == {"management": "pass", "mask": "pass", "path": "pass",
                          "accounts": "pass", "transfer": "pass", "storage": "pass",
                          "archive": "ack", "busy": "at_apply"}, \
            [(g["key"], g["detail"]) for g in j["gates"] if g["state"] == "fail"]
        assert j["failing"] == []
        assert j["at_intent"] and j["difference"]["state"] == "match"
        assert "no timer rolls the replace back" in _gate(j, "archive")["detail"]
        assert j["timed"] is False
        assert re.fullmatch(r"[0-9a-f]{16}", j["fingerprint"])
        assert j["file_name"] == f"bootflash:mercury-intent-{j['fingerprint']}.cfg"

    def test_an_archive_runs_it_on_the_device_s_own_timer(self, lab):  # noqa: F811
        j = _judge(lab, archive=ARCHIVE_ON)
        assert _gate(j, "archive")["state"] == "pass" and j["timed"] is True

    def test_an_archive_answer_not_read_fails(self, lab):  # noqa: F811
        g = _gate(_judge(lab, archive="something else"), "archive")
        assert g["state"] == "fail" and "not known" in g["detail"]

    def test_the_file_is_masked_and_the_steps_name_its_file_system(self, lab):  # noqa: F811
        from modules.nsot.render_artifact import credential_lines
        j = _judge(lab)
        assert "hostname r2" in j["file"]
        for line in credential_lines(j["file"]).values():
            assert "<redacted" in line, "an account line reached the preview unmasked"
        assert any(s.startswith("copy running-config bootflash:mercury-before-") for s in j["steps"])
        assert any(s.startswith(f"configure replace {j['file_name']} list force")
                   for s in j["steps"])


class TestTheDifference:
    def test_a_line_only_the_device_holds_is_what_the_replace_removes(self, lab):  # noqa: F811
        running = lab["captured"].replace("hostname r2\n",
                                          "hostname r2\nip host restore-test 192.0.2.9\n")
        j = _judge(lab, running=running)
        d = j["difference"]
        assert d["state"] == "differs" and d["removes"] == 1 and not j["at_intent"]
        assert any("ip host restore-test 192.0.2.9" in l for l in d["lines"]), d["lines"]

    def test_the_printed_defaults_are_named_as_left_out(self, lab):  # noqa: F811
        """r2's real capture prints the C8000v's defaults (platform_defaults.PRINTED): each is
        named, an interface's under its interface, and none for another dialect."""
        left = RI.printed_left_out(lab["captured"], "cisco_iosxe")
        assert "mgcp profile default" in left and "spanning-tree extend system-id" in left
        assert "no mop enabled" in left
        assert RI.printed_left_out(lab["captured"], "cisco_ios") == []
        assert _judge(lab)["difference"]["printed_left_out"] == len(left)


class TestTheRefusals:
    def test_an_account_the_file_would_remove_fails_naming_it(self, lab):  # noqa: F811
        running = lab["captured"].replace(
            "hostname r2\n", "hostname r2\nusername restore-extra privilege 1 secret 9 $9$x$y\n")
        g = _gate(_judge(lab, running=running), "accounts")
        assert g["state"] == "fail" and "username:restore-extra" in g["detail"]
        assert "$9$x$y" not in g["detail"]

    def test_an_account_the_file_would_change_fails_without_its_value(self, lab):  # noqa: F811
        from modules.nsot.render_artifact import credential_lines
        held = credential_lines(lab["captured"])
        key, line = next(iter(sorted(held.items())))
        running = lab["captured"].replace(line, line.rsplit(" ", 1)[0] + " $9$changed$value")
        g = _gate(_judge(lab, running=running), "accounts")
        assert g["state"] == "fail" and key in g["detail"]
        assert "$9$changed$value" not in g["detail"]

    def test_the_management_address_on_no_interface_fails(self, lab):  # noqa: F811
        g = _gate(_judge(lab, device=_device(lab, ip="192.0.2.250")), "path")
        assert g["state"] == "fail" and "192.0.2.250" in g["detail"]

    def test_the_management_interface_taken_out_of_the_file_fails_naming_both(  # noqa: F811
            self, lab, monkeypatch):
        """The file's GigabitEthernet1 holds another address: the interface named, running's
        address and the file's."""
        from modules.nsot import intent_match
        real = intent_match.intended_config
        ip = _mgmt(lab["captured"])

        def moved(*a, **k):
            got = real(*a, **k)
            return dict(got, text=got["text"].replace(f" ip address {ip} ", " ip address 192.0.2.99 "))

        monkeypatch.setattr(intent_match, "intended_config", moved)
        g = _gate(_judge(lab), "path")
        assert g["state"] == "fail", g
        assert "interface GigabitEthernet1" in g["detail"] and ip in g["detail"]
        assert "not in the file" in g["detail"]

    def test_the_account_mercury_signs_in_with_missing_from_the_file_fails(self, lab):  # noqa: F811
        g = _gate(_judge(lab, device=_device(lab, username="not-in-the-file")), "path")
        assert g["state"] == "fail" and "username not-in-the-file" in g["detail"]

    def test_a_device_managed_over_ipv6_fails_the_transfer_by_name_and_its_path_passes(
            self, lab):  # noqa: F811
        """IPv6 parity: the path is judged by its IPv6 address alike; the transfer, IPv4 only,
        says so by name (C1245)."""
        ip6 = _mgmt(lab["captured"], "ipv6")
        j = _judge(lab, device=_device(lab, ip=ip6))
        g = _gate(j, "transfer")
        assert g["state"] == "fail" and "IPv6" in g["detail"] and "C1245" in g["detail"]
        assert _gate(j, "path")["state"] == "pass", _gate(j, "path")

    def test_an_ipv4_device_s_transfer_passes(self, lab):  # noqa: F811
        g = _gate(_judge(lab), "transfer")
        assert g["state"] == "pass" and _mgmt(lab["captured"]) in g["detail"]

    def test_no_file_system_or_no_room_fails_naming_both(self, lab):  # noqa: F811
        g = _gate(_judge(lab, file_systems=""), "storage")
        assert g["state"] == "fail" and "no default file system" in g["detail"]
        tight = FS_XE.replace("4009889792", "1000")
        g = _gate(_judge(lab, file_systems=tight), "storage")
        assert g["state"] == "fail" and "1000 bytes free" in g["detail"]
        assert re.search(r"need \d+", g["detail"])

    def test_another_hold_fails(self, lab, monkeypatch):  # noqa: F811
        monkeypatch.setattr("modules.nsot.device_ops.busy_text",
                            lambda l, h: "r2 is held by a deploy")
        g = _gate(_judge(lab), "busy")
        assert g["state"] == "fail" and "held by a deploy" in g["detail"]

    def test_an_observe_device_fails(self, lab, monkeypatch):  # noqa: F811
        from modules import inventory
        row = {"hostname": "r2", "ip": _mgmt(lab["captured"]), "_management": "observe",
               "_management_from": "the device's local config context"}
        monkeypatch.setattr(inventory, "cached_row",
                            lambda name, host: row if (name, host) == ("Lab", "r2") else None)
        assert _gate(_judge(lab), "management")["state"] == "fail"

    def test_no_committed_intent_is_refused_with_nothing_sent(self, lab, monkeypatch):  # noqa: F811
        monkeypatch.setattr("modules.nsot.intent_match.intended_config",
                            lambda *a, **k: {"text": None, "platform": "",
                                             "why": "no committed intent: nothing says what "
                                                    "this device should be"})
        j = _judge(lab)
        assert not j["ok"] and "no committed intent" in j["error"]
        assert j["error"].startswith("Not restored:") and j["error"].endswith("Nothing was sent.")


class TestTheBinding:
    def test_the_fingerprint_binds_the_file_the_running_read_and_intent(self):
        base = RI.fingerprint("file", "running", "blob1")
        assert base != RI.fingerprint("file2", "running", "blob1")
        assert base != RI.fingerprint("file", "running2", "blob1")
        assert base != RI.fingerprint("file", "running", "blob2")
        assert base == RI.fingerprint("file", "running", "blob1")

    def test_moved_names_the_part_and_both_values(self, lab):  # noqa: F811
        before = _judge(lab)["bound"]
        running = lab["captured"].replace("hostname r2\n", "hostname r2\nip host moved 192.0.2.8\n")
        after = _judge(lab, running=running)["bound"]
        said = RI.moved(before, after)
        assert len(said) == 1 and said[0].startswith("what it runs (")
        assert before["running"] in said[0] and after["running"] in said[0]
        assert RI.moved(before, before) == []


class TestThePlan:
    def test_plan_reads_on_one_session_and_sends_only_reads(self, lab, monkeypatch):  # noqa: F811
        sent = []

        class Conn:
            def send_command(self, cmd, **kw):
                sent.append(cmd)
                return {"show running-config": lab["captured"], "show file systems": FS_XE,
                        "show archive": ARCHIVE_OFF}[cmd]

        sessions = []

        def with_temp(dev, func):
            sessions.append(dev["hostname"])
            return func(Conn())

        monkeypatch.setattr("modules.connection.with_temp_connection", with_temp)
        monkeypatch.setattr("modules.commands._usable_prompt", lambda conn: None)
        # The list's inventory, as the lab's (its row's address and account the capture's own).
        monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [_device(lab)])
        j = RI.plan("Lab", "r2")
        assert j["ok"], j
        assert j["failing"] == [], j["failing"]
        assert sessions == ["r2"]
        assert sent == ["show running-config", "show file systems", "show archive"]
        from modules.readonly_commands import refusal
        assert [refusal(c) for c in sent] == ["", "", ""]

    def test_a_device_not_in_the_list_is_refused(self, lab):  # noqa: F811
        j = RI.plan("Lab", "nope")
        assert not j["ok"] and "not in Lab's inventory" in j["error"]

    def test_a_read_that_fails_is_refused_naming_why(self, lab, monkeypatch):  # noqa: F811
        def boom(dev, func):
            raise TimeoutError("no answer")

        monkeypatch.setattr("modules.connection.with_temp_connection", boom)
        j = RI.plan("Lab", "r2")
        assert not j["ok"] and "TimeoutError: no answer" in j["error"]
