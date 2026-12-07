"""Restore intent's file served by the ZTP responder (docs/RESTORE_OR_KEEP_DESIGN.md item 2,
"Slice 2's serving rule"; C4469): `ztp_responder.restore_gate`, its route in `decide`, and the
serving record `restore_intent` writes.

The file carries the network's real secrets to the device and nobody watches this path, so
every case asserts the WHOLE result (serve, config bytes, device, list, reason, what), as
test_ztp_responder_decides does: served only when the name is a Restore file, the peer IPv4
and listed, exactly one record names the fingerprint, the device is held by Restore intent with
that fingerprint, and the file rendered now hashes to the confirmed hash; each refusal serves
no bytes and names what it compared. A Restore file name never reaches the reservation path,
and a bootstrap name never reaches this gate. The record is owner-only, holds no secret, and
is gone once closed. The device's addresses are read from r2's real capture, IPv4 only.
Documentation addresses (RFC 5737) for the peers."""

import os
import stat

import pytest

from modules.nsot import restore_intent as RI
from modules.nsot import ztp_responder as r

KEY = "0123456789abcdef"
NAME = f"mercury-intent-{KEY}.cfg"
TEXT = "hostname r2\n!\nend\n"
PEER = "192.0.2.12"
PEERS = ["192.0.2.12", "198.51.100.12"]
_TRANSCRIPTS = os.path.join(os.path.dirname(__file__), "fixtures", "transcripts")
#: Real `show ip interface brief` captures: the switch's (its management port by DHCP) and the
#: router's.
BRIEF_S1 = os.path.join(_TRANSCRIPTS, "s1", "show_ip_interface_brief.txt")
BRIEF_R1 = os.path.join(_TRANSCRIPTS, "r1", "show_ip_interface_brief.txt")


def _record(**over) -> dict:
    """The serving record the apply writes for r2 (built at the call, so the file collects on
    a tree without the serving record's functions)."""
    return {"list": "Lab", "device": "r2", "fingerprint": KEY, "sha256": RI.file_hash(TEXT),
            "peers": list(PEERS), "version": "", "forms": {}, **over}


def _held(operation="restore intent", detail=None):
    detail = RI.hold_detail(KEY) if detail is None else detail
    return lambda list_name, hostname: {"operation": operation, "detail": detail,
                                        "device": hostname} if operation else None


def _gate(peer=PEER, filename=NAME, *, records=None, holder=None, text=TEXT, calls=None):
    calls = [] if calls is None else calls

    def render(list_name, hostname, version=""):
        calls.append((list_name, hostname, version))
        return {"text": text, "why": "" if text else "no committed intent"}

    return r.restore_gate(peer, filename,
                          records=(lambda: [_record()]) if records is None else records,
                          holder=holder or _held(), render=render)


def _refused(reason, device="r2", list_name="Lab"):
    return {"serve": False, "config": b"", "device": device, "list": list_name,
            "reason": reason, "what": "restore_file"}


class TestTheGate:
    def test_served_when_every_part_holds(self):
        calls = []
        got = _gate(calls=calls)
        assert got == {"serve": True, "config": TEXT.encode("ascii"), "device": "r2",
                       "list": "Lab", "reason": "", "what": "restore_file"}
        assert calls == [("Lab", "r2", "")]

    def test_the_render_is_led_by_the_record_s_version_line(self):
        """C4475: the file is led by the device's own version line, carried by the serving
        record, so the responder renders the bytes the person confirmed."""
        calls = []
        got = _gate(calls=calls, records=lambda: [_record(version="version 15.2")])
        assert got["serve"] is True and calls == [("Lab", "r2", "version 15.2")]

    def test_the_render_takes_the_record_s_device_forms(self):
        """C4477: the record carries the device's forms the confirm bound (its version line,
        markers and access-list entries), and the responder renders in them."""
        forms = {"version": "version 15.2", "markers": ["boot-start-marker"],
                 "entries": {"ip access-list standard A": [" permit 192.0.2.1"]}}
        calls = []
        got = _gate(calls=calls, records=lambda: [_record(version="version 15.2",
                                                          forms=forms)])
        assert got["serve"] is True and calls == [("Lab", "r2", forms)]

    def test_the_record_written_carries_the_forms_and_its_version(self, tmp_path,
                                                                    monkeypatch):
        """Expand, then contract: the record keeps ``version`` beside ``forms``."""
        import json
        monkeypatch.setattr(RI, "_serving_dir", lambda: str(tmp_path))
        forms = RI.device_forms("version 15.2\nhostname s1\nboot-end-marker\nend\n")
        path = RI.open_serving("Lab", "s1", KEY, "0" * 64, ["192.0.2.9"], forms)
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
        assert rec["version"] == "version 15.2" and rec["forms"] == forms
        assert RI.as_forms(rec["forms"]) == forms

    def test_a_data_interface_s_address_is_served_too(self):
        assert _gate(peer="198.51.100.12")["serve"] is True

    def test_an_unlisted_peer_is_refused_naming_both(self):
        got = _gate(peer="192.0.2.99")
        assert got == _refused("192.0.2.99 asked for r2's file; it is served only to r2's "
                               "addresses as its running configuration held them: "
                               "192.0.2.12, 198.51.100.12")

    def test_an_ipv6_peer_is_refused_by_name(self):
        got = _gate(peer="2001:db8::12")
        assert got == _refused("2001:db8::12 is an IPv6 address: Restore intent's file is "
                               "fetched over IPv4 only (C1245)", device="", list_name="")

    def test_no_record_for_the_fingerprint_is_refused(self):
        got = _gate(records=lambda: [_record(fingerprint="f" * 16)])
        assert got == _refused(f"no Restore intent is serving fingerprint {KEY}",
                               device="", list_name="")

    def test_an_unreadable_record_is_named_beside_no_record(self):
        got = _gate(records=lambda: [{"_unread": "x.json could not be read: bad"}])
        assert got["serve"] is False and got["config"] == b""
        assert got["reason"] == (f"no Restore intent is serving fingerprint {KEY}; these "
                                 "records could not be read: x.json could not be read: bad")

    def test_two_records_naming_the_fingerprint_are_refused(self):
        got = _gate(records=lambda: [_record(), _record(device="r3")])
        assert got == _refused(f"2 serving records name fingerprint {KEY}", device="",
                               list_name="")

    def test_a_record_naming_no_device_is_refused(self):
        got = _gate(records=lambda: [_record(device="")])
        assert got == _refused(f"the serving record for fingerprint {KEY} names no device or "
                               "no list", device="", list_name="")

    def test_not_held_or_held_by_another_operation_or_fingerprint_is_refused(self):
        want = f"its file is served only while 'restore intent' holds it (fingerprint {KEY})"
        got = _gate(holder=_held(operation=None))
        assert got == _refused(f"r2 is held by 'nothing' (no detail); {want}")
        got = _gate(holder=_held(operation="deploy", detail="x"))
        assert got == _refused(f"r2 is held by 'deploy' (x); {want}")
        got = _gate(holder=_held(detail=RI.hold_detail("f" * 16)))
        assert got == _refused(f"r2 is held by 'restore intent' (fingerprint {'f' * 16}); {want}")
        # The right fingerprint under another operation is still refused: the operation counts.
        got = _gate(holder=_held(operation="deploy"))
        assert got == _refused(f"r2 is held by 'deploy' (fingerprint {KEY}); {want}")

    def test_records_that_cannot_be_listed_are_refused_naming_why(self):
        """C4469's hand check: a records folder that cannot be listed refuses in its own words,
        never as "no record"."""
        def unlistable():
            raise PermissionError(13, "Permission denied")

        got = _gate(records=unlistable)
        assert got == _refused("the serving records could not be read: [Errno 13] Permission "
                               "denied", device="", list_name="")

    def test_a_hold_that_cannot_be_read_is_refused(self):
        from modules.nsot.device_ops import HoldsUnreadable

        def unreadable(list_name, hostname):
            raise HoldsUnreadable("/holds/lab", PermissionError(13, "Permission denied"))

        got = _gate(holder=unreadable)
        assert got == _refused("whether r2 is held could not be read: /holds/lab: Permission "
                               "denied")

    def test_intent_moved_since_the_confirm_is_refused_naming_both_hashes(self):
        moved = "hostname r2\nip host moved 192.0.2.8\n!\nend\n"
        got = _gate(text=moved)
        assert got == _refused(f"r2's file rendered now hashes to {RI.file_hash(moved)[:16]}, "
                               f"and the file confirmed to {RI.file_hash(TEXT)[:16]}: its "
                               "intent moved since the confirm")

    def test_a_file_a_cli_cannot_take_is_refused_naming_its_line_never_raised(self):
        dash = chr(0x2014)
        dashed = f"hostname r2\ninterface Loopback0\n description core {dash} west\n!\nend\n"
        got = _gate(text=dashed, records=lambda: [_record(sha256=RI.file_hash(dashed))])
        assert got == _refused("r2's file holds what a device's CLI cannot take: line 3: "
                               f"{dash!r} (U+2014) at column 19")

    def test_a_banner_s_own_delimiter_byte_is_served(self):
        """C4477: a kept banner's delimiter is IOS's own 0x03 (`RI.BANNER_DELIMITER`), served
        as that byte; any other control byte is refused as before."""
        etx = RI.BANNER_DELIMITER
        banner = f"hostname r2\nbanner motd {etx}\nLab\n{etx}\nend\n"
        got = _gate(text=banner, records=lambda: [_record(sha256=RI.file_hash(banner))])
        assert got["serve"] is True and got["config"] == banner.encode("ascii"), got
        bell = "hostname r2\nsnmp-server location a\x07b\nend\n"
        got = _gate(text=bell, records=lambda: [_record(sha256=RI.file_hash(bell))])
        assert got["serve"] is False and "line 2" in got["reason"], got

    def test_a_file_that_does_not_render_is_refused(self):
        got = _gate(text=None)
        assert got == _refused("the file could not be rendered: no committed intent")

    def test_a_name_not_of_the_restore_form_is_refused(self):
        for name in ("mercury-intent-0123.cfg", f"mercury-intent-{KEY}.cfg.bak",
                     f"../mercury-intent-{KEY}.cfg", "r2.cfg"):
            got = _gate(filename=name)
            assert got["serve"] is False and "is not a Restore intent file name" in got["reason"]


class TestTheRoute:
    def test_a_restore_name_is_decided_by_its_gate_alone(self):
        seen = []

        def restore(peer, filename):
            seen.append((peer, filename))
            return {"serve": False, "config": b"", "device": "", "list": "", "reason": "x",
                    "what": "restore_file"}

        def never(*a, **k):
            raise AssertionError("the reservation path was read for a Restore file")

        got = r.decide(PEER, NAME, fragment=never, pending=never, artifact=never,
                       holder=never, restore=restore)
        assert seen == [(PEER, NAME)] and got["reason"] == "x"

    def test_a_bootstrap_name_never_reaches_the_restore_gate(self):
        def restore(peer, filename):
            raise AssertionError("a bootstrap name reached the Restore gate")

        got = r.decide(PEER, "r2.cfg", fragment=lambda: [], pending=lambda: [],
                       artifact=lambda *a: {"ok": False}, holder=lambda *a: None,
                       restore=restore)
        assert got["serve"] is False

    def test_the_audit_row_names_a_restore_file_and_its_hash(self):
        rows = []
        r.record(PEER, NAME, _gate(), audit=lambda **kw: rows.append(kw) or kw)
        r.record(PEER, NAME, _gate(peer="192.0.2.99"), audit=lambda **kw: rows.append(kw) or kw)
        assert rows[0]["what"] == "restore_file" and rows[0]["target"] == "r2"
        assert rows[0]["extra"]["sha256"] == RI.file_hash(TEXT)
        assert rows[1]["what"] == "restore_file_refused" and "sha256" not in rows[1]["extra"]
        assert TEXT not in repr(rows)


class TestTheRecord:
    def test_written_owner_only_read_back_and_gone_once_closed(self, tmp_path, monkeypatch):
        from modules import config
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        path = RI.open_serving("Lab", "r2", KEY, RI.file_hash(TEXT), ["198.51.100.12", PEER])
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        assert stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode) == 0o700
        assert RI.serving_records() == [_record(peers=sorted(PEERS))]
        RI.close_serving("Lab", "r2")
        assert RI.serving_records() == []
        RI.close_serving("Lab", "r2")              # closing twice is no error

    def test_an_unreadable_record_is_named(self, tmp_path, monkeypatch):
        from modules import config
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        folder = tmp_path / "restore-serving"
        folder.mkdir()
        (folder / "lab__r2.json").write_text("{not json")
        got = RI.serving_records()
        assert len(got) == 1 and got[0]["_unread"].startswith("lab__r2.json could not be read")

    def test_no_folder_is_no_record(self, tmp_path, monkeypatch):
        from modules import config
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        assert RI.serving_records() == []
        assert not (tmp_path / "restore-serving").exists(), "a read created the folder"


class TestOnlyMercuryFiles:
    """The replace session writes and deletes only Mercury's own files on a device, never
    startup's: refused before anything is sent (no hold taken, nothing typed)."""

    def _session(self):
        return RI.ReplaceSession("Lab", {"hostname": "r2", "ip": "192.0.2.12"}, "", "t", {},
                                 operation=RI.KIND, detail=RI.hold_detail(KEY),
                                 label="restore intent", opener=lambda d: None)

    class _Conn:
        def __getattr__(self, name):
            raise AssertionError(f"the session was used ({name}) for a refused file")

    @pytest.mark.parametrize("name", ["startup-config", "mercury-intent.cfg.bak",
                                      "../mercury-intent-0123456789abcdef.cfg", "vlan.dat",
                                      "mercury-startup.cfg"])
    def test_a_name_not_mercury_s_is_refused_before_anything_is_sent(self, name):
        from modules.heal.bounce import SaveRefused
        s = self._session()
        with pytest.raises(SaveRefused):
            s.copy_running(self._Conn(), "flash0:", name)
        if "startup" not in name:
            with pytest.raises(SaveRefused):
                s.delete_file(self._Conn(), "flash0:", name)
        assert s.rec["sent"] == []

    @pytest.mark.parametrize("name", [f"mercury-intent-{KEY}.cfg", f"mercury-before-{KEY}.cfg",
                                      "mercury-replace-probe.cfg"])
    def test_mercury_s_own_names_are_allowed(self, name):
        assert RI.MERCURY_FILE.fullmatch(name)


class TestTheAddresses:
    def test_every_interface_ipv4_address_of_the_real_capture(self):
        from tests.test_intent_match import R2
        with open(R2, encoding="utf-8") as fh:
            captured = fh.read()
        got = RI.addresses(captured)
        assert len(got) == 4, got                   # Loopback0, Gi1, Gi2, Gi3
        assert all(":" not in a for a in got), "an IPv6 address is not a TFTP peer (C1245)"

    def test_a_secondary_counts_and_a_global_line_does_not(self):
        text = ("ip address 192.0.2.250 255.255.255.0\n"
                "interface Vlan10\n ip address 192.0.2.21 255.255.255.0\n"
                " ip address 198.51.100.21 255.255.255.0 secondary\n"
                " ipv6 address 2001:db8::21/64\n"
                "router ospf 1\n ip address 203.0.113.1 255.255.255.0\n")
        assert RI.addresses(text) == ["192.0.2.21", "198.51.100.21"]

    @pytest.mark.parametrize("line", [" ip address dhcp", " no ip address"])
    def test_an_interface_with_no_static_address_gives_none(self, line):
        assert RI.addresses(f"interface Gi1\n{line}\n") == []

    def test_an_address_taken_by_dhcp_counts_from_the_live_read(self):
        """C4469's L1: an `ip address dhcp` interface holds no address in running; the
        device's live `show ip interface brief` (the switch's real capture: its management
        port by DHCP) names it, and the device may fetch from it."""
        with open(BRIEF_S1, encoding="utf-8") as fh:
            brief = fh.read()
        got = RI.addresses("interface GigabitEthernet0/0\n ip address dhcp\n", brief)
        assert "192.0.2.18" in got, got
        # Every assigned address of the capture, none of its `unassigned` rows.
        assert got == ["10.10.10.2", "10.10.20.2", "10.255.1.21", "10.255.2.11",
                       "192.0.2.18"]

    def test_the_live_read_adds_to_running_never_replaces_it(self):
        text = "interface Vlan10\n ip address 192.0.2.21 255.255.255.0\n"
        with open(BRIEF_R1, encoding="utf-8") as fh:
            brief = fh.read()                       # the router's real capture
        assert RI.addresses(text, brief) == ["10.255.1.11", "10.255.2.10", "10.255.3.11",
                                             "192.0.2.15", "192.0.2.21"]
        assert RI.addresses(text, "") == ["192.0.2.21"]


class TestTheRender:
    def test_the_file_is_rendered_for_the_platform_the_inventory_gives(self, monkeypatch,
                                                                       tmp_path):
        """C4469's hand check: the served file is the one render, asked for the inventory's
        platform for the device, as the preview renders it."""
        from modules import config
        from modules.nsot import intent_match, restore
        asked = []
        monkeypatch.setattr(restore, "_devices_of", lambda list_name: [
            {"hostname": "r2", "platform": "cisco_iosxe"}])
        monkeypatch.setattr(config, "get_list_data_dir", lambda list_name: str(tmp_path))
        monkeypatch.setattr(intent_match, "intended_config", lambda *a: asked.append(a) or {
            "text": "hostname r2\nend\n", "why": ""})
        assert RI.render_for_serving("Lab", "r2") == {"text": "hostname r2\nend\n", "why": ""}
        assert asked == [(str(tmp_path / "config_repo"), "Lab", "r2", "cisco_iosxe")]
