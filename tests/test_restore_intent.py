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

import os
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
PING = _cap("r2__ping_responder.txt")
#: `show ip interface brief`, the router's and the switch's real captures (the switch's
#: management port by DHCP, C4469's L1).
_T = os.path.join(os.path.dirname(__file__), "fixtures", "transcripts")
with open(os.path.join(_T, "r1", "show_ip_interface_brief.txt"), encoding="utf-8") as _f:
    BRIEF_XE = _f.read()
with open(os.path.join(_T, "s1", "show_ip_interface_brief.txt"), encoding="utf-8") as _f:
    BRIEF_IOS = _f.read()
#: Mercury's responder address, as the ping fixture names it.
SERVER = "192.0.2.10"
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
    reads = {"running": lab["captured"], "file_systems": FS_XE, "archive": ARCHIVE_OFF,
             "ping": PING}
    reads.update(over)
    return reads


def _judge(lab, device=None, address=SERVER, address_why="", **over):  # noqa: F811
    return RI.judge("Lab", "r2", dict(device or _device(lab)), _reads(lab, **over),
                    address=address, address_why=address_why)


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
                          "accounts": "pass", "protected": "pass", "transfer": "pass",
                          "storage": "pass",
                          "archive": "fail", "busy": "at_apply"}, \
            [(g["key"], g["detail"]) for g in j["gates"] if g["state"] == "fail"]
        # r2 has no archive: refused until the route and repair-route checks exist (the
        # independent review's H3, 2026-12-06).
        assert j["failing"] == [_gate(j, "archive")]
        assert j["at_intent"] and j["difference"]["state"] == "match"
        assert "no timer rolls the replace back on its own" in _gate(j, "archive")["detail"]
        assert "Restore waits for them on a device without an archive" in \
            _gate(j, "archive")["detail"]
        assert j["timed"] is False
        assert re.fullmatch(r"[0-9a-f]{16}", j["fingerprint"])
        assert j["file_name"] == f"bootflash:mercury-intent-{j['fingerprint']}.cfg"

    def test_an_archive_runs_it_on_the_device_s_own_timer(self, lab):  # noqa: F811
        j = _judge(lab, archive=ARCHIVE_ON)
        assert _gate(j, "archive")["state"] == "pass" and j["timed"] is True

    def test_an_archive_answer_not_read_fails(self, lab):  # noqa: F811
        g = _gate(_judge(lab, archive="something else"), "archive")
        assert g["state"] == "fail" and "not known" in g["detail"]

    def test_the_file_is_led_by_the_device_s_own_version_line(self, lab):  # noqa: F811
        """C4475: the switch refused the render alone as "not a valid config file"; the file
        is led by the version line the device's running configuration prints."""
        running = lab["captured"].replace("hostname r2\n", "version 17.6\nhostname r2\n", 1)
        j = _judge(lab, running=running)
        assert RI.version_line(running) == "version 17.6"
        assert j["file"].startswith("version 17.6\n"), j["file"][:80]
        assert j["file"].count("version 17.6") == 1
        moved = _judge(lab, running=running.replace("version 17.6", "version 17.9"))
        assert moved["fingerprint"] != j["fingerprint"], "the version line is bound"

    def test_the_version_line_is_added_once_and_only_where_the_device_prints_one(self):
        assert RI.with_version("hostname r2\nend\n", "version 15.2") == \
            "version 15.2\nhostname r2\nend\n"
        assert RI.with_version("version 15.2\nhostname r2\n", "version 15.2") == \
            "version 15.2\nhostname r2\n"
        assert RI.with_version("hostname r2\n", "") == "hostname r2\n"
        assert RI.version_line("!\nversion 15.2\nhostname s1\n") == "version 15.2"
        assert RI.version_line("hostname s1\n") == ""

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

    def test_a_file_a_cli_cannot_take_fails_naming_the_line(self, lab, monkeypatch):  # noqa: F811
        """A character outside printable ASCII in the rendered file (an em dash in a
        description): the line and the column named, as the deploy's render names them."""
        from modules.nsot import intent_match
        real = intent_match.intended_config
        dash = chr(0x2014)

        def dashed(*a, **k):
            got = real(*a, **k)
            return dict(got, text=got["text"].replace("hostname r2\n",
                                                      f"hostname r2\nbanner motd x{dash}x\n", 1))

        monkeypatch.setattr(intent_match, "intended_config", dashed)
        j = _judge(lab)
        g = _gate(j, "mask")
        assert g["state"] == "fail" and g in j["failing"], g
        assert g["detail"].startswith("the file holds what a device's CLI cannot take, so it is "
                                      "never served: line ")
        assert f"{dash!r} (U+2014) at column 14" in g["detail"]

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
        """It reaches Mercury's responder: the measured `ping` answer, 5 of 5."""
        g = _gate(_judge(lab), "transfer")
        assert g["state"] == "pass" and SERVER in g["detail"] and "5 of 5" in g["detail"]

    def test_a_device_that_does_not_reach_the_responder_fails_naming_both(self, lab):  # noqa: F811
        lost = PING.replace("!!!!!", ".....").replace(
            "Success rate is 100 percent (5/5), round-trip min/avg/max = 12/21/52 ms",
            "Success rate is 0 percent (0/5)")
        g = _gate(_judge(lab, ping=lost), "transfer")
        assert g["state"] == "fail" and SERVER in g["detail"] and "0 of 5" in g["detail"]
        g = _gate(_judge(lab, ping="% Unrecognized host or address."), "transfer")
        assert g["state"] == "fail" and "no success rate" in g["detail"]

    def test_no_responder_address_fails_naming_why(self, lab):  # noqa: F811
        g = _gate(_judge(lab, address="", address_why="the unit names no BindToDevice"),
                  "transfer")
        assert g == {"key": "transfer", "name": "The file can reach it", "state": "fail",
                     "detail": "the unit names no BindToDevice"}

    def test_the_steps_name_the_responder(self, lab):  # noqa: F811
        j = _judge(lab)
        assert any(s.startswith(f"copy tftp://{SERVER}/mercury-intent-{j['fingerprint']}.cfg "
                                f"bootflash:mercury-intent-") for s in j["steps"]), j["steps"]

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


def _pset(monkeypatch, **got):
    """The protected set `protected.for_network` answers, *got* over a readable one naming
    r2's management interface, as `device_objects` derives it (its primary address)."""
    pset = {"state": "ok", "source": "the committed NSOT export 0123456789ab",
            "objects": {"r2": {"interfaces": {
                "GigabitEthernet1": "it holds r2's primary IPv4 address"},
                "vlans": {}}}, "error": ""}
    pset.update(got)
    seen = []
    monkeypatch.setattr("modules.protected.for_network",
                        lambda network: seen.append(network) or pset)
    return seen


class TestTheProtectedSet:
    """B asked of a whole replace: every protected interface and VLAN has the same section in
    the file as in running, or the restore fails naming it and why it is protected."""

    def test_a_protected_interface_the_file_keeps_passes_and_b_is_asked_for_the_list(
            self, lab, monkeypatch):  # noqa: F811
        seen = _pset(monkeypatch)
        g = _gate(_judge(lab), "protected")
        assert g["state"] == "pass", g["detail"]
        assert seen == ["Lab"]
        assert "1 protected interface(s) and 0 VLAN(s) on r2" in g["detail"]
        assert "the committed NSOT export 0123456789ab" in g["detail"]

    def test_a_protected_interface_the_replace_would_change_fails_naming_it_and_why(
            self, lab, monkeypatch):  # noqa: F811
        _pset(monkeypatch)
        running = lab["captured"].replace("interface GigabitEthernet1\n",
                                          "interface GigabitEthernet1\n description kept\n", 1)
        assert running != lab["captured"]
        j = _judge(lab, running=running)
        g = _gate(j, "protected")
        assert g["state"] == "fail" and g in j["failing"]
        assert g["detail"].startswith(
            "interface GigabitEthernet1 (it holds r2's primary IPv4 address) differs: "
            "1 line(s) only in running, 0 only in the file"), g["detail"]

    def test_a_printed_default_in_its_section_is_no_difference(self, lab, monkeypatch):  # noqa: F811
        _pset(monkeypatch)
        running = lab["captured"].replace("interface GigabitEthernet1\n",
                                          "interface GigabitEthernet1\n no mop enabled\n", 1)
        assert _gate(_judge(lab, running=running), "protected")["state"] == "pass"

    def test_a_protected_vlan_only_running_holds_fails_naming_where(self, lab, monkeypatch):  # noqa: F811
        _pset(monkeypatch, objects={"r2": {"interfaces": {},
                                           "vlans": {"100": "VLAN 100 is tagged mercury-protected"}}})
        assert _gate(_judge(lab), "protected")["state"] == "pass"
        running = lab["captured"] + "vlan 100\n name management\n"
        g = _gate(_judge(lab, running=running), "protected")
        assert g["state"] == "fail"
        assert ("vlan 100 (VLAN 100 is tagged mercury-protected) is in running and not in the "
                "file") in g["detail"]

    def test_an_unreadable_set_refuses_naming_why(self, lab, monkeypatch):  # noqa: F811
        _pset(monkeypatch, state="unreadable", error="NetBox could not be read now")
        g = _gate(_judge(lab), "protected")
        assert g["state"] == "fail"
        assert "could not be read (NetBox could not be read now)" in g["detail"]

    def test_a_device_the_set_does_not_name_fails(self, lab, monkeypatch):  # noqa: F811
        _pset(monkeypatch, objects={"r1": {"interfaces": {}, "vlans": {}}})
        g = _gate(_judge(lab), "protected")
        assert g["state"] == "fail" and "r2 is not among the protected set's devices" in g["detail"]

    def test_a_network_not_netbox_s_passes_saying_so(self, lab, monkeypatch):  # noqa: F811
        _pset(monkeypatch, state="none", source="Lab's devices come from 'local', not NetBox")
        g = _gate(_judge(lab), "protected")
        assert g["state"] == "pass"
        assert g["detail"].startswith("Lab's devices come from 'local', not NetBox")


class TestTheBinding:
    def test_the_fingerprint_binds_the_file_the_running_read_and_intent(self):
        base = RI.fingerprint("file", "running", "blob1")
        assert base != RI.fingerprint("file2", "running", "blob1")
        assert base != RI.fingerprint("file", "running2", "blob1")
        assert base != RI.fingerprint("file", "running", "blob2")
        assert base == RI.fingerprint("file", "running", "blob1")
        # How the file travels is bound too (the independent review's M3): a file system, a
        # responder or a timer that moved changes what is sent.
        moved = [RI.transfer_of("bootflash:", "192.0.2.10", True),
                 RI.transfer_of("flash:", "192.0.2.10", True),
                 RI.transfer_of("bootflash:", "192.0.2.11", True),
                 RI.transfer_of("bootflash:", "192.0.2.10", False)]
        prints = {RI.fingerprint("file", "running", "blob1", t) for t in moved}
        assert len(prints) == 4 and base not in prints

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
                        "show archive": ARCHIVE_ON, "show ip interface brief": BRIEF_XE,
                        f"ping {SERVER}": PING}[cmd]

        sessions = []

        def with_temp(dev, func):
            sessions.append(dev["hostname"])
            return func(Conn())

        monkeypatch.setattr("modules.connection.with_temp_connection", with_temp)
        monkeypatch.setattr("modules.commands._usable_prompt", lambda conn: None)
        # The list's inventory, as the lab's (its row's address and account the capture's own).
        monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [_device(lab)])
        # The responder's address, as the ZTP pool's option 150 derives it.
        monkeypatch.setattr("modules.nsot.features.dhcp.ztp_server", lambda: SERVER)
        j = RI.plan("Lab", "r2")
        assert j["ok"], j
        assert j["failing"] == [], j["failing"]
        assert sessions == ["r2"]
        assert sent == ["show running-config", "show file systems", "show archive",
                        "show ip interface brief", f"ping {SERVER}"]
        from modules.readonly_commands import refusal
        assert [refusal(c) for c in sent] == ["", "", "", "", ""]

    def test_the_preview_names_the_live_addresses_it_serves_a_dhcp_lease_among_them(
            self, lab, monkeypatch):  # noqa: F811
        """C4469's L1: the transfer check names every address the file is served to, read
        live, so an `ip address dhcp` lease (the switch's real capture) is on the preview."""
        class Conn:
            def send_command(self, cmd, **kw):
                return {"show running-config": lab["captured"], "show file systems": FS_XE,
                        "show archive": ARCHIVE_ON, "show ip interface brief": BRIEF_IOS,
                        f"ping {SERVER}": PING}[cmd]

        monkeypatch.setattr("modules.connection.with_temp_connection",
                            lambda dev, func: func(Conn()))
        monkeypatch.setattr("modules.commands._usable_prompt", lambda conn: None)
        monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [_device(lab)])
        monkeypatch.setattr("modules.nsot.features.dhcp.ztp_server", lambda: SERVER)
        g = _gate(RI.plan("Lab", "r2"), "transfer")
        assert g["state"] == "pass", g
        assert "192.0.2.18" in g["detail"] and "read live" in g["detail"], g["detail"]

    def test_no_responder_address_sends_no_ping_and_says_why(self, lab, monkeypatch):  # noqa: F811
        from modules.nsot.features import FeatureIntentInvalid
        sent = []

        class Conn:
            def send_command(self, cmd, **kw):
                sent.append(cmd)
                return {"show running-config": lab["captured"], "show file systems": FS_XE,
                        "show archive": ARCHIVE_OFF, "show ip interface brief": BRIEF_XE}[cmd]

        def none():
            raise FeatureIntentInvalid("a pool with ztp: true needs Mercury's ZTP server "
                                       "address, and the unit names none")

        monkeypatch.setattr("modules.connection.with_temp_connection",
                            lambda dev, func: func(Conn()))
        monkeypatch.setattr("modules.commands._usable_prompt", lambda conn: None)
        monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [_device(lab)])
        monkeypatch.setattr("modules.nsot.features.dhcp.ztp_server", none)
        j = RI.plan("Lab", "r2")
        assert sent == ["show running-config", "show file systems", "show archive",
                        "show ip interface brief"]
        g = _gate(j, "transfer")
        assert g["state"] == "fail" and g["detail"] == (
            "Restore intent needs Mercury's ZTP server address, and the unit names none")

    def test_a_device_not_in_the_list_is_refused(self, lab):  # noqa: F811
        j = RI.plan("Lab", "nope")
        assert not j["ok"] and "not in Lab's inventory" in j["error"]

    def test_a_read_that_fails_is_refused_naming_why(self, lab, monkeypatch):  # noqa: F811
        def boom(dev, func):
            raise TimeoutError("no answer")

        monkeypatch.setattr("modules.connection.with_temp_connection", boom)
        j = RI.plan("Lab", "r2")
        assert not j["ok"] and "TimeoutError: no answer" in j["error"]
