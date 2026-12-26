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


def _judge(lab, device=None, address=SERVER, address_why="", now=None, **over):  # noqa: F811
    return RI.judge("Lab", "r2", dict(device or _device(lab)), _reads(lab, **over),
                    address=address, address_why=address_why, now=now)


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
                          "archive": "fail", "window": "pass", "busy": "at_apply"}, \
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

    def test_the_file_carries_the_device_s_markers_after_its_hostname(self, lab):  # noqa: F811
        """C4477: the switch printed `no boot-start-marker` and `no boot-end-marker` in each of
        five passes, the file lacking lines the device cannot remove; the plan's file carries
        them, and the difference the preview draws is the same."""
        assert "\nboot-start-marker\nboot-end-marker\n" in lab["captured"], \
            "floor: the router's capture prints its markers"
        plain = _judge(lab, running=lab["captured"].replace(
            "\nboot-start-marker\nboot-end-marker\n", "\n", 1))
        j = _judge(lab)
        at = j["file"].split("\n")
        i = at.index("hostname r2")
        assert at[i + 1:i + 3] == ["boot-start-marker", "boot-end-marker"], at[i:i + 4]
        assert j["file"].count("boot-start-marker") == 1
        assert "boot-start-marker" not in plain["file"], "only where the device prints them"
        same = ("state", "adds", "removes", "lines")
        assert {k: j["difference"][k] for k in same} == \
            {k: plain["difference"][k] for k in same}

    def test_the_version_line_is_added_once_and_only_where_the_device_prints_one(self):
        assert RI.with_version("hostname r2\nend\n", "version 15.2") == \
            "version 15.2\nhostname r2\nend\n"
        assert RI.with_version("version 15.2\nhostname r2\n", "version 15.2") == \
            "version 15.2\nhostname r2\n"
        assert RI.with_version("hostname r2\n", "") == "hostname r2\n"
        assert RI.version_line("!\nversion 15.2\nhostname s1\n") == "version 15.2"
        assert RI.version_line("hostname s1\n") == ""

    #: The switch's access list as it printed it (C4477's third live run, its addresses
    #: replaced by documentation ones), and the entries intent renders for it, numbered.
    SWITCH_RUNNING = ("version 15.2\nhostname s1\n!\nboot-start-marker\nboot-end-marker\n!\n"
                      "ip access-list extended PBR-WEB-OUT\n"
                      " permit ip 192.0.2.0 0.0.0.255 host 198.51.100.8\n"
                      " permit ip 192.0.2.128 0.0.0.127 host 198.51.100.8\n!\nend\n")
    SWITCH_INTENT = ("hostname s1\n!\nip access-list extended PBR-WEB-OUT\n"
                     " 10 permit ip 192.0.2.0 0.0.0.255 host 198.51.100.8\n"
                     " 20 permit ip 192.0.2.128 0.0.0.127 host 198.51.100.8\n"
                     " 30 permit ip 203.0.113.0 0.0.0.255 host 198.51.100.8\n!\nend\n")

    def test_an_access_list_s_entries_take_the_switch_s_printed_form(self):
        """C4477: the switch printed its entries unnumbered, the file gave them numbered, and
        each of five passes removed and re-added them. Entries the device holds take its
        form; one it does not is unnumbered, as it prints every entry of that list."""
        got = RI.in_device_forms(self.SWITCH_INTENT, RI.device_forms(self.SWITCH_RUNNING))
        assert got == ("version 15.2\nhostname s1\nboot-start-marker\nboot-end-marker\n!\n"
                       "ip access-list extended PBR-WEB-OUT\n"
                       " permit ip 192.0.2.0 0.0.0.255 host 198.51.100.8\n"
                       " permit ip 192.0.2.128 0.0.0.127 host 198.51.100.8\n"
                       " permit ip 203.0.113.0 0.0.0.255 host 198.51.100.8\n!\nend\n"), got

    @staticmethod
    def _evaluated(text):
        """Each access list's entries in the order the device evaluates them, by the property,
        not by the code under test: where every entry is numbered, by number (no number
        twice); where every rule is numbered and a remark is not, each remark with the rule
        after it; else in the file's order. A line that is no entry is the list's, not one."""
        lists, header = {}, None
        for ln in text.split("\n"):
            if ln and not ln[0].isspace():
                header = ln if " access-list " in f" {ln}" else None
                if header:
                    lists[header] = []
            elif header and ln.strip() and RI._ENTRY.match(ln.strip()):
                m = RI._ENTRY_NUMBER.match(ln.strip())
                body = ln.strip()[m.end():] if m else ln.strip()
                lists[header].append((int(m.group(2)) if m else None, body.startswith("remark"),
                                      body))
        out = {}
        for h, got in lists.items():
            nums = [n for n, _r, _e in got if n is not None]
            assert len(nums) == len(set(nums)), f"a number repeats in {h}: {got}"
            assert all(0 < n <= 2147483647 for n in nums), f"out of range in {h}: {got}"
            if got and all(n is not None for n, _r, _e in got):
                got = sorted(got, key=lambda x: x[0])
            elif got and all(n is not None for n, r, _e in got if not r):
                groups, group = [], []
                for g in got:
                    group.append(g)
                    if not g[1]:
                        groups.append(group)
                        group = []
                got = [g for grp in sorted(groups, key=lambda x: x[-1][0]) for g in grp] + group
            out[h] = [e for _n, _r, e in got]
        return out

    #: (the device's list, intent's list) pairs on numbering devices. The first review's H1
    #: cases (a reordered list, a repeated number, an entry before the first the device
    #: holds); the second review's (intent's own numbers falling, H-a; remarks held and new,
    #: M-a; a line that is no entry, M-b; a number past IOS's range, L-a); and the ordinary
    #: ones (the same list, one entry between two the device holds, a new list).
    NUMBERED_CASES = (
        ("ip access-list extended VTY\n 10 deny ip any any\n"
         " 20 permit ip host 192.0.2.5 any\n",
         "ip access-list extended VTY\n 10 permit ip host 192.0.2.5 any\n"
         " 20 deny ip any any\n"),
        ("ip access-list extended A\n 20 permit ip host 192.0.2.1 any\n 10 deny ip any any\n",
         "ip access-list extended A\n 10 permit ip host 192.0.2.1 any\n"
         " 20 permit ip host 192.0.2.2 any\n"),
        ("ipv6 access-list V6\n sequence 10 permit ipv6 2001:db8::/48 any\n",
         "ipv6 access-list V6\n deny ipv6 2001:db8:0:1::/64 any\n"
         " permit ipv6 2001:db8::/48 any\n"),
        ("ip access-list extended B\n 10 permit ip host 192.0.2.1 any\n"
         " 20 permit ip host 192.0.2.3 any\n",
         "ip access-list extended B\n permit ip host 192.0.2.1 any\n"
         " permit ip host 192.0.2.2 any\n permit ip host 192.0.2.3 any\n"),
        ("ip access-list extended B\n 10 permit ip host 192.0.2.1 any\n",
         "ip access-list extended B\n permit ip host 192.0.2.1 any\n"
         "ip access-list extended NEW\n permit ip host 192.0.2.9 any\n"
         " deny ip any any\n"),
        ("ip access-list standard S\n 10 deny 192.0.2.1\n 20 permit any\n",
         "ip access-list standard S\n 20 permit any\n 10 deny 192.0.2.1\n"),
        ("ip access-list extended R\n 10 remark x\n 20 permit ip any any\n",
         "ip access-list extended R\n permit tcp any any eq 22\n remark x\n"
         " permit ip any any\n"),
        ("ip access-list extended R\n 10 remark x\n 20 permit ip any any\n",
         "ip access-list extended R\n permit ip any any\n remark x\n"),
        ("ip access-list extended R\n 10 permit tcp any any eq 22\n 20 permit ip any any\n",
         "ip access-list extended R\n permit tcp any any eq 22\n remark web\n"
         " permit ip any any\n"),
        ("ip access-list extended T\n 10 permit ip any any\n",
         "ip access-list extended T\n statistics per-entry\n permit tcp any any eq 22\n"
         " 10 dynamic d permit ip any any\n"),
        ("ip access-list extended H\n 2147483640 permit ip host 192.0.2.1 any\n",
         "ip access-list extended H\n permit ip host 192.0.2.1 any\n deny ip any any\n"),
    )

    def test_a_numbering_device_evaluates_every_list_in_intent_s_order(self):
        """The first review's H1 and the second's H-a, M-a, M-b and L-a: on a device that
        numbers its entries, every entry is numbered, rising in the order intent asks
        (intent's own numbers where it numbers every rule), no number twice or out of range;
        a line that is no entry is never numbered."""
        for running, intent in self.NUMBERED_CASES:
            got = RI.in_device_forms(f"hostname r2\n{intent}end\n",
                                     RI.device_forms(f"hostname r2\n{running}end\n"))
            assert self._evaluated(got) == self._evaluated(f"{intent}"), (running, got)
            for ln in got.split("\n"):
                if ln[:1].isspace() and RI._ENTRY.match(ln.strip()):
                    assert RI._ENTRY_NUMBER.match(ln.strip()), f"unnumbered: {ln!r} in {got}"
                elif ln[:1].isspace():
                    assert ln.strip() == "statistics per-entry", f"numbered: {ln!r} in {got}"

    def test_intent_s_falling_numbers_reorder_the_switch_s_list(self):
        """The second review's H-a on the switch: intent numbering a list against its text
        order (a standard list's hosts printed first) is sent unnumbered in number order."""
        running = "hostname s1\nip access-list standard S\n permit any\nend\n"
        intent = "hostname s1\nip access-list standard S\n 20 permit any\n 10 deny 192.0.2.1\nend\n"
        got = RI.in_device_forms(intent, RI.device_forms(running))
        assert "ip access-list standard S\n deny 192.0.2.1\n permit any\n" in got, got

    def test_a_held_list_keeps_its_own_style(self):
        """The second review's L-b: a list the device prints unnumbered stays so beside a
        numbered one of its family; a list it lacks takes the family's numbered form."""
        running = ("hostname r2\nip access-list standard S\n permit 192.0.2.1\n"
                   "ip access-list extended E\n 10 permit ip any any\nend\n")
        intent = ("hostname r2\nip access-list standard S\n permit 192.0.2.1\n deny any\n"
                  "ip access-list extended N\n permit ip any any\nend\n")
        got = RI.in_device_forms(intent, RI.device_forms(running))
        assert "ip access-list standard S\n permit 192.0.2.1\n deny any\n" in got, got
        assert "ip access-list extended N\n 10 permit ip any any\n" in got, got

    def test_numbers_the_device_holds_are_kept_while_they_rise(self):
        """No churn where none is needed: an entry the device holds keeps its line, and one
        between two it holds is numbered inside the gap, in the device's style."""
        running = ("hostname r2\nipv6 access-list V6\n sequence 10 permit ipv6 2001:db8::/48 any\n"
                   " sequence 20 permit ipv6 2001:db8:2::/48 any\nend\n")
        intent = ("hostname r2\nipv6 access-list V6\n permit ipv6 2001:db8::/48 any\n"
                  " permit ipv6 2001:db8:1::/48 any\n permit ipv6 2001:db8:2::/48 any\n"
                  " deny ipv6 any any\nend\n")
        got = RI.in_device_forms(intent, RI.device_forms(running))
        assert got == ("hostname r2\nipv6 access-list V6\n"
                       " sequence 10 permit ipv6 2001:db8::/48 any\n"
                       " sequence 15 permit ipv6 2001:db8:1::/48 any\n"
                       " sequence 20 permit ipv6 2001:db8:2::/48 any\n"
                       " sequence 30 deny ipv6 any any\nend\n"), got
        swapped = ("hostname r2\nipv6 access-list V6\n permit ipv6 2001:db8:2::/48 any\n"
                   " permit ipv6 2001:db8::/48 any\nend\n")
        assert RI.in_device_forms(swapped, RI.device_forms(running)) == (
            "hostname r2\nipv6 access-list V6\n"
            " sequence 10 permit ipv6 2001:db8:2::/48 any\n"
            " sequence 20 permit ipv6 2001:db8::/48 any\nend\n"), "fallen numbers: renumbered"

    def test_a_list_the_switch_lacks_is_unnumbered_too(self):
        """The review's M1: a list intent adds, which the switch does not hold, takes the
        family's form the switch prints, or its numbered entries never converge."""
        intent = self.SWITCH_INTENT.replace("PBR-WEB-OUT", "NEW-LIST")
        got = RI.in_device_forms(intent, RI.device_forms(self.SWITCH_RUNNING))
        assert "ip access-list extended NEW-LIST\n permit ip 192.0.2.0" in got, got
        assert not [ln for ln in got.split("\n") if RI._ENTRY_NUMBER.match(ln.strip())], got

    def test_nothing_intent_asks_for_is_added_dropped_or_reordered(self):
        """Only forms move: each list the device evaluates in intent's order, by the deploy's
        own entry rule, and the top-level lines are intent's plus the device's own."""
        forms = RI.device_forms(self.SWITCH_RUNNING)
        got = RI.in_device_forms(self.SWITCH_INTENT, forms)
        assert self._evaluated(got) == self._evaluated(self.SWITCH_INTENT)
        top = [ln for ln in got.split("\n") if ln and not ln[0].isspace()]
        extra = ["version 15.2", "boot-start-marker", "boot-end-marker"]
        assert sorted(top) == sorted([ln for ln in self.SWITCH_INTENT.split("\n")
                                      if ln and not ln[0].isspace()] + extra)
        # A family the device holds no list of is never touched.
        v6 = "ipv6 access-list X\n sequence 10 permit ipv6 any any\n"
        assert v6 in RI.in_device_forms(self.SWITCH_INTENT + v6, forms)

    def test_a_marker_goes_beside_its_pair(self):
        """The review's L1: a render holding one marker gets the other beside it, in order."""
        forms = RI.device_forms(self.SWITCH_RUNNING)
        got = RI.in_device_forms("hostname s1\n!\nboot-start-marker\n!\nend\n", forms)
        assert "boot-start-marker\nboot-end-marker\n" in got, got
        got = RI.in_device_forms("hostname s1\n!\nboot-end-marker\n!\nend\n", forms)
        assert "boot-start-marker\nboot-end-marker\n" in got, got
        assert got.count("boot-start-marker") == 1

    def test_a_crlf_render_comes_out_in_one_line_ending(self):
        """The review's L3: no file mixes line endings."""
        got = RI.in_device_forms(self.SWITCH_INTENT.replace("\n", "\r\n"),
                                 RI.device_forms(self.SWITCH_RUNNING))
        assert "\r" not in got
        assert got == RI.in_device_forms(self.SWITCH_INTENT, RI.device_forms(self.SWITCH_RUNNING))

    #: The switch's banners as it prints them (C4478: pass 1 of its third run removed all
    #: three), between the lines it printed before and after them.
    BANNERS = ("hostname s1\n!\nboot-start-marker\nboot-end-marker\n!\n"
               "ip access-list extended PBR-WEB-OUT\n permit ip 192.0.2.0 0.0.0.255 any\n!\n"
               "banner exec ^C\nAuthorized access only\n^C\n"
               "banner incoming ^C\nAuthorized access only\n^C\n"
               "banner login ^C\nLab device\n^C\n!\nline con 0\n logging synchronous\n!\nend\n")

    def test_what_intent_cannot_hold_is_kept_as_the_device_holds_it(self):
        """C4478: the replace removed the switch's banners, which the Intent check never sees;
        the file keeps them, verbatim, after the block they followed on the device."""
        intent = ("hostname s1\n!\nip access-list extended PBR-WEB-OUT\n"
                  " 10 permit ip 192.0.2.0 0.0.0.255 any\n!\nline con 0\n logging synchronous\n"
                  "!\nend\n")
        got = RI.in_device_forms(intent, RI.device_forms(self.BANNERS))
        assert ("ip access-list extended PBR-WEB-OUT\n permit ip 192.0.2.0 0.0.0.255 any\n"
                "banner exec ^C\nAuthorized access only\n^C\n"
                "banner incoming ^C\nAuthorized access only\n^C\n"
                "banner login ^C\nLab device\n^C\n!\nline con 0\n") in RI.printed(got), got
        assert got.count("banner login") == 1
        again = RI.in_device_forms(got, RI.device_forms(self.BANNERS))
        assert again == got, "a file already holding them is given them once"

    def test_a_banner_s_delimiter_is_the_device_s_own_byte(self, lab):  # noqa: F811
        """C4477, the switch's fourth run: from a file giving the printed `^C`, IOS listed the
        banners in every pass, their text "failed to apply"; its own archive copy holds 0x03
        for each delimiter and no `^C`. The file gives each kept banner's delimiters as that
        byte, the preview draws them as `^C`, and the file is still whole."""
        got = RI.in_device_forms("hostname s1\nend\n", RI.device_forms(self.BANNERS))
        assert got.count(RI.BANNER_DELIMITER) == 6 and "^C" not in got, repr(got)
        assert "banner exec \x03\nAuthorized access only\n\x03\n" in got, repr(got)
        assert RI.printed(got).count("^C") == 6
        running = lab["captured"].replace("\nend", "\nbanner motd ^C\nLab\n^C\nend", 1)
        j = _judge(lab, running=running)
        assert "banner motd ^C\nLab\n^C" in j["file"], "the preview draws the printed form"
        assert _gate(j, "mask")["state"] == "pass", _gate(j, "mask")["detail"]
        # The switch's own shape (its goldens, read masked 2026-12-07): each banner closes at
        # the end of its last text line, never on a line of its own.
        real = ("hostname s1\n!\nbanner exec ^C\n*****\nAuthorized access only\n*****^C\n"
                "banner login ^C\n*****\nLab\n*****^C\n!\nline con 0\n logging synchronous\n!\nend\n")
        got = RI.in_device_forms("hostname s1\n!\nline con 0\n logging synchronous\n!\nend\n",
                                 RI.device_forms(real))
        assert "\nbanner exec \x03\n*****\nAuthorized access only\n*****\x03\nbanner login \x03\n" \
            "*****\nLab\n*****\x03\n" in got and got.count("\x03") == 4, repr(got)
        assert RI.printed(got).count("line con 0") == 1
        # Its review's MEDIUM: the preview still names the banner it keeps.
        assert any(k.startswith("banner motd") for k in j["difference"]["kept"]), \
            j["difference"]["kept"]

    def test_the_router_s_own_certificates_and_licence_are_kept(self, lab):  # noqa: F811
        """The router's own trustpoint, its certificate chains and its licence UDI (C397's
        device-owned blocks) are in the file as the router holds them, the trustpoint before
        its chain; the preview names each."""
        from modules.nsot import normalize
        names = normalize.excluded_unrenderable(lab["captured"])
        assert len(names) >= 3, f"floor: the router's capture holds its own blocks: {names}"
        j = _judge(lab)
        for name in names:
            assert name in j["file"], name
        tp = [n for n in names if n.startswith("crypto pki trustpoint")]
        if tp:
            chain = tp[0].replace("trustpoint", "certificate chain")
            assert j["file"].index(tp[0]) < j["file"].index(chain)
        assert j["difference"]["kept"] == names
        assert j["difference"]["state"] == "match", "keeping them changes no difference"
        # A certificate's `quit` is printed indented by a tab; the file is still whole.
        assert "\tquit" in lab["captured"], "floor: the router prints a tab before quit"
        assert "\t" not in j["file"] and _gate(j, "mask")["state"] == "pass", \
            _gate(j, "mask")["detail"]

    def test_a_child_is_kept_inside_its_section_and_goes_with_it(self):
        """IOS-XE's own BGP logging is kept under `router bgp`; where intent holds no
        `router bgp`, it is not added on its own."""
        running = ("hostname r2\nrouter bgp 65001\n bgp log-neighbor-changes\n"
                   " neighbor 192.0.2.2 remote-as 65002\n!\nend\n")
        forms = RI.device_forms(running)
        assert forms["kept"]["children"] == [{"in": "router bgp 65001",
                                              "after": "router bgp 65001",
                                              "line": " bgp log-neighbor-changes"}]
        got = RI.in_device_forms("hostname r2\nrouter bgp 65001\n"
                                 " neighbor 192.0.2.2 remote-as 65002\nend\n", forms)
        assert "router bgp 65001\n bgp log-neighbor-changes\n neighbor" in got, got
        assert "bgp log-neighbor-changes" not in RI.in_device_forms("hostname r2\nend\n", forms)

    def test_a_kept_block_whose_place_is_gone_goes_before_end(self):
        forms = RI.device_forms("hostname s1\nsnmp-server location here\n"
                                "banner motd ^C hi ^C\nend\n")
        got = RI.printed(RI.in_device_forms("hostname s1\nntp server 192.0.2.1\nend\n", forms))
        assert got == "hostname s1\nntp server 192.0.2.1\nbanner motd ^C hi ^C\nend\n", got

    def test_a_banner_ends_only_at_its_delimiter(self):
        """C4478's review, HIGH: a banner whose text holds a bare `!` line was cut there, and
        the file's banner had no `^C`, so the device would read every line after it as banner
        text. Its text is kept whole and verbatim, trailing spaces too."""
        running = ("hostname s1\ncontrol-plane\n!\nbanner motd ^C\nline one   \n!\nmore text\n^C\n"
                   "!\nline con 0\n logging synchronous\nend\n")
        got = RI.printed(RI.in_device_forms("hostname s1\ncontrol-plane\n!\nline con 0\n"
                                            " logging synchronous\nend\n",
                                            RI.device_forms(running)))
        assert "banner motd ^C\nline one   \n!\nmore text\n^C\n" in got, got
        assert got.index("^C\n", got.index("more text")) < got.index("line con 0"), got

    def test_a_banner_never_closed_is_never_served(self, lab):  # noqa: F811
        """A banner its running configuration never closes fails The file is whole."""
        running = lab["captured"].replace("\nend", "\nbanner motd ^C\nno delimiter follows\nend", 1)
        assert running != lab["captured"], "floor: the capture ends with `end`"
        g = _gate(_judge(lab, running=running), "mask")
        assert g["state"] == "fail" and "never closes" in g["detail"], g

    def test_a_child_goes_after_the_line_it_followed(self):
        """The review's LOW: IOS-XE's own BGP logging goes back after the line it followed
        (`bgp router-id`), not first under the header."""
        running = ("hostname r2\nrouter bgp 65001\n bgp router-id 192.0.2.1\n"
                   " bgp log-neighbor-changes\n neighbor 192.0.2.2 remote-as 65002\nend\n")
        got = RI.in_device_forms("hostname r2\nrouter bgp 65001\n bgp router-id 192.0.2.1\n"
                                 " neighbor 192.0.2.2 remote-as 65002\nend\n",
                                 RI.device_forms(running))
        assert (" bgp router-id 192.0.2.1\n bgp log-neighbor-changes\n neighbor") in got, got

    def test_the_preview_names_only_what_the_file_holds(self):
        """The review's LOW: a section intent does not hold takes its kept child with it, so
        the preview does not name it as kept."""
        text = "hostname r2\ninterface Gi1\n ip address dhcp\nbanner motd ^C hi ^C\nend\n"
        assert RI._holds(text, "banner motd ^C hi ^C")
        assert not RI._holds(text, "router bgp 65001: bgp log-neighbor-changes")
        assert not RI._holds(text, "interface Gi1: ip dhcp client client-id ascii x")
        assert RI._holds(text.replace(" ip address dhcp\n", " ip address dhcp\n"
                                      " ip dhcp client client-id ascii x\n"),
                         "interface Gi1: ip dhcp client client-id ascii x")

    def test_a_section_intent_drops_is_not_named_as_kept(self, lab):  # noqa: F811
        running = lab["captured"].replace(
            "\nend", "\nrouter bgp 64999\n bgp log-neighbor-changes\nend", 1)
        name = "router bgp 64999: bgp log-neighbor-changes"
        from modules.nsot import normalize
        assert name in normalize.excluded_unrenderable(running), "floor: the check names it"
        j = _judge(lab, running=running)
        assert name not in j["difference"]["kept"], j["difference"]["kept"]
        assert "bgp log-neighbor-changes" not in j["file"]

    def test_the_forms_hold_no_more_than_their_four_parts(self):
        got = RI.device_forms(self.SWITCH_RUNNING)
        assert got == {"version": "version 15.2",
                       "markers": ["boot-start-marker", "boot-end-marker"],
                       "entries": {"ip access-list extended PBR-WEB-OUT": [
                           " permit ip 192.0.2.0 0.0.0.255 host 198.51.100.8",
                           " permit ip 192.0.2.128 0.0.0.127 host 198.51.100.8"]},
                       "numbering": {"ip": "unnumbered"},
                       "kept": {"blocks": [], "children": []}}
        assert RI.device_forms(" x\nipv6 access-list V\n sequence 10 permit ipv6 any any\n"
                               "ip access-list standard S\n 10 permit 192.0.2.1\n"
                               )["numbering"] == {"ipv6": "sequence", "ip": "numbered"}
        assert RI.as_forms("version 15.2") == {"version": "version 15.2"}
        assert RI.as_forms("") == {} and RI.as_forms(None) == {}
        assert RI.in_device_forms("hostname s1\n", None) == "hostname s1\n"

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

    #: By family: the device's address and Mercury's off its subnet, an uplink's line, a route
    #: to Mercury by its destination, the default, the next hop's own route, a look-alike.
    WAYS = {
        "ip": {"mgmt": "203.0.113.9", "mercury": "198.51.100.10",
               "ifaces": ("interface Loopback0\n ip address 203.0.113.9 255.255.255.255\n"
                          "interface Gi1\n ip address 192.0.2.2 255.255.255.252\n"),
               "route": "ip route 198.51.100.0 255.255.255.0 192.0.2.1",
               "default": "ip route 0.0.0.0 0.0.0.0 192.0.2.1",
               "far": "ip route 0.0.0.0 0.0.0.0 192.0.2.65",
               "hop": "ip route 192.0.2.64 255.255.255.192 192.0.2.1",
               "dead": "ip route 198.51.100.0 255.255.255.0 203.0.113.200",
               "other": "ip route 203.0.113.64 255.255.255.192 192.0.2.1"},
        "ipv6": {"mgmt": "2001:db8:9::9", "mercury": "2001:db8:51::10",
                 "ifaces": ("interface Loopback0\n ipv6 address 2001:db8:9::9/128\n"
                            "interface Gi1\n ipv6 address 2001:db8:1::2/64\n"),
                 "route": "ipv6 route 2001:db8:51::/48 2001:db8:1::1",
                 "default": "ipv6 route ::/0 2001:db8:1::1",
                 "far": "ipv6 route ::/0 2001:db8:2::1",
                 "hop": "ipv6 route 2001:db8:2::/64 2001:db8:1::1",
                 "dead": "ipv6 route 2001:db8:51::/48 2001:db8:77::1",
                 "other": "ipv6 route 2001:db8:99::/48 2001:db8:1::1"}}

    def _way(self, monkeypatch, family, running, file, mercury=None, also="", file_also=None):
        """`_route_to_mercury` for a device with *family*'s interfaces and the named lines."""
        from modules.heal import bounce
        w = self.WAYS[family]
        monkeypatch.setattr(bounce, "manager_toward",
                            lambda address: (mercury or w["mercury"], ""))
        def text(names, more):                                              # noqa: E306
            return ("hostname edge1\n" + w["ifaces"] + more
                    + "".join(f"{w.get(n, n)}\n" for n in names) + "end\n")
        return RI._route_to_mercury("edge1", text(file, also if file_also is None
                                                  else file_also),
                                    text(running, also), w["mgmt"])

    @pytest.mark.parametrize("family", ["ip", "ipv6"])
    @pytest.mark.parametrize("running,file", [
        (["route", "other"], ["other"]), (["default"], []),
        (["far", "hop"], ["far"])], ids=["its route", "the default", "the next hop's route"])
    def test_a_file_nothing_carries_back_to_mercury_fails_naming_it(self, monkeypatch, family,
                                                                    running, file):
        problem, words = self._way(monkeypatch, family, running, file)
        w = self.WAYS[family]
        assert "cut Mercury off" in problem and not words, (problem, words)
        assert f"`{w[running[0]]}`" in problem and w["mercury"] in problem
        assert ("reaches by nothing" in problem) is (file == ["far"])

    @pytest.mark.parametrize("family", ["ip", "ipv6"])
    def test_the_other_familys_route_kept_is_no_way_back(self, monkeypatch, family):
        other = self.WAYS["ipv6" if family == "ip" else "ip"]["default"]
        problem, _w = self._way(monkeypatch, family, ["default", other], [other])
        assert "cut Mercury off" in problem and other not in problem

    @pytest.mark.parametrize("family", ["ip", "ipv6"])
    @pytest.mark.parametrize("running,file,names", [
        (["default", "route"], ["route"], "route"), (["route"], ["default"], "default"),
        (["far", "hop"], ["default"], "default"), (["default"], ["dead", "default"], "default")],
        ids=["one of two", "by another line", "a nearer next hop", "a longer one to nowhere"])
    def test_a_file_with_another_way_back_passes_and_names_it(self, monkeypatch, family,
                                                              running, file, names):
        problem, words = self._way(monkeypatch, family, running, file)
        assert problem == "" and f"`{self.WAYS[family][names]}`" in words, (problem, words)

    @pytest.mark.parametrize("family,near", [("ip", "192.0.2.1"), ("ipv6", "2001:db8:1::77")])
    def test_mercury_on_the_devices_own_network_needs_no_route(self, monkeypatch, family, near):
        """A default nobody's intent holds is what a restore takes away, and cuts nothing."""
        problem, words = self._way(monkeypatch, family, ["default"], [], mercury=near)
        assert problem == "" and "a network the file's interfaces hold" in words

    @pytest.mark.parametrize("family", ["ip", "ipv6"])
    def test_a_routing_protocol_may_carry_it_and_is_said_not_judged(self, monkeypatch, family):
        ospf = "router ospf 1\n router-id 203.0.113.9\n"
        problem, words = self._way(monkeypatch, family, ["default"], [], also=ospf)
        assert problem == "" and "does not judge" in words
        assert f"`{self.WAYS[family]['default']}`, which the file takes away" in words
        problem, words = self._way(monkeypatch, family, [], [], also=ospf)
        assert problem == "" and "writes no way of its own to Mercury" in words
        problem, _w = self._way(monkeypatch, family, ["default"], [], also=ospf, file_also="")
        assert "cut Mercury off" in problem, "the file took the protocol away with the route"

    def test_a_switchs_default_gateway_is_its_way_back(self, monkeypatch):
        gw, off = "ip default-gateway 192.0.2.1", "no ip routing\n"
        assert "cut Mercury off" in self._way(monkeypatch, "ip", [gw], [], also=off)[0]
        assert f"`{gw}`" in self._way(monkeypatch, "ip", [gw], [gw], also=off)[1]
        problem, _w = self._way(monkeypatch, "ip", [gw], ["default"], also=off)
        assert "cut Mercury off" in problem, "a route a switch that does not route never uses"

    def test_mercurys_address_unread_is_never_a_pass(self, monkeypatch):
        from modules.heal import bounce
        monkeypatch.setattr(bounce, "manager_toward", lambda address: ("", "OSError: none"))
        problem, words = RI._route_to_mercury("edge1", "end\n", "end\n", "203.0.113.9")
        assert "could not be read (OSError: none)" in problem and not words

    def test_a_management_vrf_is_said_not_judged(self, monkeypatch):
        vrf = "interface Gi9\n vrf forwarding MGMT\n ip address 203.0.113.9 255.255.255.0\n"
        problem, words = RI._route_to_mercury("edge1", "end\n", vrf + "end\n", "203.0.113.9")
        assert problem == "" and "VRF MGMT" in words

    def test_the_path_check_asks_it_of_the_file_and_the_running(self, lab, monkeypatch):  # noqa: F811
        asked = []
        monkeypatch.setattr(RI, "_route_to_mercury", lambda host, text, running, ip: asked.append(
            (host, text != running, ip)) or ("the route is gone", ""))
        g = _gate(_judge(lab), "path")
        assert g["state"] == "fail" and "the route is gone" in g["detail"]
        assert asked == [("r2", True, _device(lab)["ip"])]

    def test_a_device_managed_over_ipv6_fails_the_transfer_by_name_and_its_path_passes(
            self, lab):  # noqa: F811
        """IPv6 parity: the path is judged by its IPv6 address alike; the transfer, IPv4 only,
        says so by name (C1245)."""
        ip6 = _mgmt(lab["captured"], "ipv6")
        j = _judge(lab, device=_device(lab, ip=ip6))
        g = _gate(j, "transfer")
        assert g["state"] == "fail" and "IPv6" in g["detail"] and "over IPv4 only" in g["detail"]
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

    def test_a_no_change_window_now_or_within_the_run_fails(self, lab, monkeypatch):  # noqa: F811,E501
        """C4469: a configured no-change window (the installation's one source) holds the
        replace; the run holds the device up to about 9 minutes, so a window beginning within
        `RUN_SPAN_S` holds it too. None set, or one later, passes."""
        import calendar
        from modules import settings_schema
        base = settings_schema.get_setting
        win = {"start": "09:30", "end": "10:30", "reason": "a nightly backup"}

        def windows(*set_):
            monkeypatch.setattr("modules.settings_schema.get_setting",
                                lambda key, default=None: list(set_) if key ==
                                "no_change_windows" else base(key, default))

        at = calendar.timegm((2026, 12, 19, 9, 45, 0, 0, 0, 0))
        g = _gate(_judge(lab, now=at), "window")
        assert g["state"] == "pass" and g["detail"] == "no no-change window is set", g
        windows(win)
        g = _gate(_judge(lab, now=at), "window")
        assert g["state"] == "fail", g
        assert "2026-12-19T09:30:00Z to 2026-12-19T10:30:00Z (a nightly backup)" in g["detail"]
        assert "holds every change now" in g["detail"] and "about 10 minutes" in g["detail"]
        g = _gate(_judge(lab, now=at - 21 * 60), "window")          # 09:24: begins at 09:30
        assert g["state"] == "fail" and "begins within the run's 10 minutes" in g["detail"], g
        j = _judge(lab, now=at - 21 * 60)
        assert _gate(j, "window") in j["failing"]
        g = _gate(_judge(lab, now=at - 26 * 60), "window")          # 09:19: ends 09:29
        assert g["state"] == "pass" and "none of the 1 no-change window(s)" in g["detail"], g
        g = _gate(_judge(lab, now=at + 46 * 60), "window")          # 10:31: past it
        assert g["state"] == "pass", g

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


def test_c4480_a_banner_ends_at_its_close_even_on_a_line_beginning_with_a_banner_keyword():
    """C4480: `_delimited` stayed in a banner past its end when a body line began with a banner
    keyword and held its closing `^C`, so a later line's printed `^C` was taken as a delimiter.
    Inside a banner only its close ends it; the line after is a line as it is."""
    block = ["banner motd ^C", "banner exec is named here^C", "alias exec x echo ^C"]
    got = RI._delimited(block)
    assert got[:2] == ["banner motd \x03", "banner exec is named here\x03"], got
    assert got[2] == "alias exec x echo ^C", got
    # A banner opened and closed on one line, and one opened over several, as before.
    assert RI._delimited(["banner login ^Chi^C", "hostname r"]) == ["banner login \x03hi\x03",
                                                                   "hostname r"]
    assert RI._delimited(["banner motd ^C", "text", "more^C", "x ^C"]) == [
        "banner motd \x03", "text", "more\x03", "x ^C"]
