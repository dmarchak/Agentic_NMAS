"""Verify scaled to what the program touches (the operator, 2026-10-01).

The vty standardisation sent five lines under `line vty 0 4` to r1 to r4,
and r3 and r4 each took three to four minutes: verify waited out BGP's hold
time (C178) after a change that cannot break a BGP session. A program whose
every section is management (terminal lines, logging, SNMP, NTP, banners,
users) gets a QUICK verify: a new login, every check read once, each new line
read back, and no hold-time wait. Anything else, or unrecognised, is FULL.

On r3's REAL config and session table (test_bgp_hold_watch's world), with the
real vty program and minimal edits of it."""

import re

import pytest

from modules import pipeline
from modules.nsot import verify_scope as V
from tests.test_bgp_hold_watch import R3, _summary, world  # noqa: F401  (the fixture)
from tests import deploy_core

VTY = ["line vty 0 4", " logging synchronous", " login local", " length 0",
       " transport input all", "exit"]
MERGED = re.sub(r"(?ms)^line vty 0\n.*?^line vty 2 4\n(?: [^\n]*\n)*",
                "line vty 0 4\n logging synchronous\n login local\n length 0\n"
                " transport input all\n", R3)


def test_the_floor_r3_holds_split_vty_stanzas_and_the_merge_replaces_them():
    assert "line vty 2 4\n" in R3 and "line vty 2 4\n" not in MERGED
    assert "line vty 0 4\n" not in R3 and "line vty 0 4\n" in MERGED


class TestTheClassification:
    def test_the_vty_standard_is_quick(self):
        v = V.classify(VTY)
        assert v["scope"] == "quick" and v["sections"] == ["line vty 0 4"]
        assert "terminal lines" in v["why"] and "hold time is not waited out" in v["why"]

    def test_the_monitoring_profile_s_families_are_quick(self):
        v = V.classify(["snmp-server community <redacted> RO", "logging host 192.0.2.10",
                        "logging trap notifications", "ntp server 192.0.2.10",
                        "username ops privilege 15 secret 0 <redacted>",
                        "banner motd ^Cauthorised use only^C"])
        assert v["scope"] == "quick"
        assert "SNMP" in v["why"] and "NTP" in v["why"] and "users" in v["why"]

    def test_c3514_command_privileges_are_quick(self):
        """C3514: `privilege exec` lines touch no routing, so they wait out no hold time; one
        beside a routing line still makes the program FULL, naming only that line."""
        v = V.classify(["privilege exec level 3 show running-config",
                        "no privilege exec level 3 show ip bgp"])
        assert v["scope"] == "quick" and "command privileges" in v["why"], v
        v = V.classify(["privilege exec level 3 show ip route",
                        "router ospf 1", " passive-interface Gi2", "exit"])
        assert v["scope"] == "full" and v["forwarding"] == ["router ospf 1"], v

    def test_a_mode_b_removal_of_a_logging_line_is_quick(self):
        assert V.classify(["no logging buffered"])["scope"] == "quick"

    @pytest.mark.parametrize("program, named", [
        (["interface GigabitEthernet2", " ip address 192.0.2.1 255.255.255.0", "exit"],
         "interface GigabitEthernet2"),
        (["router bgp 65001", " neighbor 192.0.2.9 remote-as 65002", "exit"], "router bgp 65001"),
        (["ip route 192.0.2.0 255.255.255.0 198.51.100.1"], "ip route 192.0.2.0"),
        (["ip access-list extended MGMT", " permit ip any any", "exit"], "ip access-list"),
        (["route-map RM permit 10", " set metric 10", "exit"], "route-map RM permit 10"),
        (["ip prefix-list P seq 5 permit 192.0.2.0/24"], "ip prefix-list"),
        (["vrf definition BLUE", " rd 65001:1", "exit"], "vrf definition BLUE"),
        (["no ip sla 1", "ip sla 1", " icmp-echo 192.0.2.1", "exit"], "ip sla 1"),
        (["lldp run"], "lldp run"),
    ])
    def test_anything_that_can_affect_forwarding_or_is_unnamed_is_full(self, program, named):
        v = V.classify(program)
        assert v["scope"] == "full" and any(named in f for f in v["forwarding"])

    def test_one_forwarding_line_makes_a_management_program_full_naming_only_it(self):
        v = V.classify(VTY + ["interface Loopback9", " description x", "exit"])
        assert v["scope"] == "full" and v["forwarding"] == ["interface Loopback9"]
        assert "`interface Loopback9`" in v["why"]

    def test_a_logging_line_under_an_interface_is_the_interface_s(self):
        assert V.classify(["interface GigabitEthernet2", " logging event link-status",
                           "exit"])["scope"] == "full"

    def test_nothing_sent_is_full_with_nothing_to_classify(self):
        assert V.classify([]) == {"scope": "full", "sections": [], "forwarding": [],
                                  "why": "nothing is sent, so there is nothing to classify"}


class TestTheReadBack:
    #: r1's capture after the deploy of 2026-12-01 (C4426), the ACL as the device printed it
    #: (read masked from its golden): IOS-XE numbers each IPv6 entry `sequence <n>`.
    R1_V6_ACL = ("ipv6 access-list PBR-WEB6-RET\n"
                 " sequence 10 permit ipv6 host 2001:4860:4860::8888 2001:DB8:10::/64\n"
                 " sequence 20 permit ipv6 host 2001:4860:4860::8888 2001:DB8:20::/64\n"
                 "ip access-list extended PBR-WEB-RET\n"
                 " permit ip host 192.0.2.8 10.10.10.0 0.0.0.255\n")

    def test_an_ipv6_acl_entry_the_device_numbered_reads_back_ipv4_unchanged(self):
        sent = ["ipv6 access-list PBR-WEB6-RET",
                " permit ipv6 host 2001:4860:4860::8888 2001:DB8:10::/64",
                " sequence 20 permit ipv6 host 2001:4860:4860::8888 2001:DB8:20::/64",
                "ip access-list extended PBR-WEB-RET",
                " permit ip host 192.0.2.8 10.10.10.0 0.0.0.255"]
        rb = V.read_back(sent, self.R1_V6_ACL)
        assert rb["missing"] == [], rb
        # The control: an entry the device does not hold is still missing, IPv4 and IPv6 (an
        # IPv4 entry's number is the device's too since C4429).
        absent = ["ipv6 access-list PBR-WEB6-RET",
                  " permit ipv6 host 2001:4860:4860::8888 2001:DB8:30::/64",
                  "ip access-list extended PBR-WEB-RET",
                  " 5 deny ip host 192.0.2.99 any"]
        rb = V.read_back(absent, self.R1_V6_ACL)
        assert rb["missing"] == [
            "ipv6 access-list PBR-WEB6-RET > permit ipv6 host 2001:4860:4860::8888 "
            "2001:DB8:30::/64",
            "ip access-list extended PBR-WEB-RET > 5 deny ip host 192.0.2.99 any"], rb

    def test_a_numbered_ipv4_entry_the_device_printed_bare_reads_back(self):
        """C4429 (the operator's screenshot, 2026-12-01, s1's capture read masked): a switch
        printed `permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8` for the sent `10 permit ...`."""
        printed = ("ip access-list extended PBR-WEB-OUT\n"
                   " permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8\n"
                   " permit ip 10.10.20.0 0.0.0.255 host 8.8.8.8\n")
        sent = ["ip access-list extended PBR-WEB-OUT",
                " 10 permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8",
                " 20 permit ip 10.10.20.0 0.0.0.255 host 8.8.8.8"]
        assert V.read_back(sent, printed)["missing"] == []
        assert V.read_back(sent + [" 30 deny ip any host 8.8.8.8"], printed)["missing"] == [
            "ip access-list extended PBR-WEB-OUT > 30 deny ip any host 8.8.8.8"]

    def test_the_plan_sends_no_entry_the_device_holds_numbered_otherwise_and_intent_matches(
            self):
        """C4429: the deploy's plan sends nothing for an entry the device holds under its own
        number (IPv4 bare, IPv6 `sequence`), and the Intent check's comparison counts it held."""
        from modules.nsot import roundtrip
        from modules.nsot.deploy import classify_diff
        running = ("ip access-list extended PBR-WEB-OUT\n"
                   " permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8\n"
                   "ipv6 access-list PBR-WEB6-OUT\n"
                   " sequence 10 permit ipv6 2001:DB8:10::/64 host 2001:4860:4860::8888\n")
        intent = ("ip access-list extended PBR-WEB-OUT\n"
                  " 10 permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8\n"
                  "ipv6 access-list PBR-WEB6-OUT\n"
                  " permit ipv6 2001:DB8:10::/64 host 2001:4860:4860::8888\n")
        got = classify_diff(intent, running)
        assert got["add"] == [] and got["replace"] == [] and got["residue"] == [], got
        assert (roundtrip._sections(intent, entries_unnumbered=True)
                == roundtrip._sections(running, entries_unnumbered=True))

    def test_the_program_sends_no_entry_the_device_holds_numbered_otherwise(self):
        """C4549: C4429's rule reached the plan's preview (`classify_diff`) but not its program:
        `merge_commands` sent `10 permit …` and `permit ipv6 …` again on every deploy (read on
        the NMAS host, 2026-12-16: six of twelve devices). A new entry is still sent."""
        from modules.nsot.deploy import merge_commands
        running = ("ip access-list extended PBR-WEB-OUT\n"
                   " permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8\n"
                   "ipv6 access-list PBR-WEB6-OUT\n"
                   " sequence 10 permit ipv6 2001:DB8:10::/64 host 2001:4860:4860::8888\n")
        intent = ("ip access-list extended PBR-WEB-OUT\n"
                  " 10 permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8\n"
                  "ipv6 access-list PBR-WEB6-OUT\n"
                  " permit ipv6 2001:DB8:10::/64 host 2001:4860:4860::8888\n")
        assert merge_commands(intent, running) == []
        more = intent.replace(" 10 permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8\n",
                              " 10 permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8\n"
                              " 20 permit ip 10.10.20.0 0.0.0.255 host 8.8.4.4\n").replace(
            " permit ipv6 2001:DB8:10::/64 host 2001:4860:4860::8888\n",
            " permit ipv6 2001:DB8:10::/64 host 2001:4860:4860::8888\n"
            " permit ipv6 2001:DB8:20::/64 host 2001:4860:4860::8844\n")
        sent = [c.strip() for c in merge_commands(more, running)]
        assert sent == ["ip access-list extended PBR-WEB-OUT",
                        "20 permit ip 10.10.20.0 0.0.0.255 host 8.8.4.4", "exit",
                        "ipv6 access-list PBR-WEB6-OUT",
                        "permit ipv6 2001:DB8:20::/64 host 2001:4860:4860::8844", "exit"], sent

    #: A router's saved config, read 2026-12-16 (C4551): a standard list's `deny` padded to
    #: the width of `permit`, three spaces (its addresses replaced by documentation ones).
    PADDED = ("ip access-list standard NAT-PRIVATE\n"
              " 5 deny   192.0.2.0 0.0.0.255\n"
              " 6 deny   198.51.100.0 0.0.0.255\n"
              " 10 permit 192.0.2.128 0.0.0.127\n")

    def test_a_padded_deny_is_held_sent_never_and_reads_back(self):
        """C4551: the device prints `deny   …` and intent renders `deny …`; the entry is one,
        so the program sends nothing, the read-back finds what a deploy sent, and the plan
        leaves nothing behind. A new deny is still sent; a remark keeps its own spacing."""
        from modules.nsot.deploy import acl_entry_form, merge_commands, merge_diff
        intent = self.PADDED.replace("deny   ", "deny ")
        assert intent != self.PADDED, "floor: the two differ only in the padding"
        assert merge_commands(intent, self.PADDED) == []
        assert merge_diff(intent, self.PADDED)["removal_warnings"] == []
        sent = ["ip access-list standard NAT-PRIVATE", " 5 deny 192.0.2.0 0.0.0.255", "exit"]
        assert V.read_back(sent, self.PADDED)["missing"] == []
        more = intent.replace(" 6 deny", " 7 deny 203.0.113.0 0.0.0.255\n 6 deny")
        assert [c.strip() for c in merge_commands(more, self.PADDED)] == [
            "ip access-list standard NAT-PRIVATE", "7 deny 203.0.113.0 0.0.0.255", "exit"]
        header = ("ip access-list standard NAT-PRIVATE",)
        assert (acl_entry_form(header, " remark two  spaces")
                != acl_entry_form(header, " remark two spaces"))

    def test_every_new_vty_line_reads_back_from_the_merged_config(self):
        rb = V.read_back(VTY, MERGED)
        assert rb == {"missing": [], "skipped": [], "checked": 4, "unread": []}

    def test_a_line_the_device_does_not_show_is_named_under_its_section(self):
        # r3 prints the range split (`line vty 0`, `line vty 1`, `line vty 2 4`): three of
        # the four lines are under every member, and `length 0` only under vty 1 (C1541; this
        # test expected all four missing until then, which was the defect).
        rb = V.read_back(VTY, R3)
        assert rb["checked"] == 4
        assert rb["missing"] == ["line vty 0 4 > length 0 (missing on vty 0, 2, 3, 4)"]

    def test_secrets_and_banners_are_skipped_with_why_and_a_negation_is_read(self):
        """A secret and a banner are skipped, each with its reason; a `no` line is read as
        the absence it claims (C1415): r3 prints no `logging console`, so it is held."""
        assert "\nlogging console" not in R3, "floor"
        # A secret in a position no account holds (C2291 checks an account's line, so the
        # skipped example is a community's).
        rb = V.read_back(["no logging console", "snmp-server community Zq7value RO",
                          "banner motd ^Cx^C"], R3)
        assert rb["checked"] == 1 and rb["missing"] == []
        assert [s["why"] for s in rb["skipped"]] == [
            "a secret the device stores in another form",
            "a banner reads back in the device's own delimiter"]
        assert "Zq7value" not in str(rb)

    def test_an_account_line_is_checked_for_what_can_be_read(self):
        """C2291 (the operator's finding 3, 2026-11-01: the lab account's four deploys
        verified "0 of 1"): an account's line is checked for what can be read, the account
        there with its privilege and a secret of the kind the device makes; never its value.
        r3's capture holds `username admin privilege 15 password 0 …`."""
        held = V.read_back(["username admin privilege 15 password 0 Zq7value"], R3)
        assert held["checked"] == 1 and held["missing"] == [] and held["skipped"] == []
        cases = {
            "username ops privilege 15 secret 0 Zq7value": "the device prints no `username ops`",
            "username admin privilege 1 password 0 Zq7value":
                "account admin is there with privilege 15, not 1",
            "username admin privilege 15 secret 0 Zq7value":
                "account admin is there with password type 0, not a secret the device makes "
                "(type 5 or 8 or 9)",
        }
        for line, why in cases.items():
            rb = V.read_back([line], R3)
            assert rb["checked"] == 1 and len(rb["missing"]) == 1, rb
            assert rb["missing"][0].endswith(f"({why})"), rb["missing"]
            assert "Zq7value" not in str(rb)


def _r2():
    with open("tests/fixtures/configs/fleet/r2.cfg", encoding="utf-8") as fh:
        return fh.read()


class TestTheReadBackRecordsEachLineWhole:
    """Mutation run #48's survivors in `read_back` (C1415's run, at 7b161dcf): each skipped
    record whole, the lines after a VLAN still read, the count, a printed terminal-line stanza
    with nothing under it, and a range's own members only."""

    @pytest.mark.parametrize("name", ["r1", "r2", "r3", "r4", "r5", "s1", "s2", "s3", "s4"])
    def test_every_printed_line_stanza_is_indexed_and_its_lines_read_back(self, name):
        """`read_back` indexes each leaf's terminal-line stanza directly (the operator,
        2026-10-24: no default), so every stanza a real capture prints must be one
        `_pre_line_stanzas` lists: each capture's own `line` stanzas read back held."""
        from modules.nsot.deploy import _line_range
        with open(f"tests/fixtures/configs/fleet/{name}.cfg", encoding="utf-8") as fh:
            running = fh.read()
        program, header = [], None
        for ln in running.splitlines():
            if not ln[:1].isspace():
                header = ln.rstrip() if _line_range(ln.rstrip()) else None
                if header:
                    program.append(header)
            elif header and ln.strip() and not ln.strip().startswith(("password", "secret")):
                program.append(ln.rstrip())
        assert program and any(not p[:1].isspace() for p in program), "floor: a line stanza"
        rb = V.read_back(program, running)
        assert rb["missing"] == [] and rb["unread"] == [], rb

    def test_each_skipped_line_is_recorded_with_its_line_and_its_reason(self):
        from modules.redact import redact_positional
        from tests.test_verify_read_back_line_ranges import R7_LINES
        # A secret in a position no account holds: an account's line is checked (C2291).
        secret = "snmp-server community Zq7value RO"
        rb = V.read_back(["line vty 0 4", " no exec-timeout", "exit", "vlan 10", " no name",
                          "exit", secret, "banner motd ^Cx^C"], R7_LINES, {})
        assert rb["skipped"] == [
            {"line": "line vty 0 4 > no exec-timeout",
             "why": "a `no` line under a terminal-line range is not read back"},
            {"line": "vlan 10 > no name",
             "why": "a `no` line under a VLAN is the VLAN database's, not read back"},
            {"line": redact_positional(secret), "why": "a secret the device stores in another form"},
            {"line": "banner motd ^Cx^C",
             "why": "a banner reads back in the device's own delimiter"}], rb["skipped"]
        assert "Zq7value" not in str(rb)

    def test_the_lines_after_a_vlan_are_still_read_and_each_is_counted(self):
        from tests.test_vlan_read import SERVER, capture
        rb = V.read_back(["vlan 10", " name VLAN10", "exit", "vlan 1", " name default", "exit",
                          "vlan 20", "exit", "logging host 192.0.2.99"], _r2(),
                         {"10": capture(SERVER, "show_vlan_id_10"),
                          "1": capture(SERVER, "show_vlan_id_1")})
        assert [u["line"] for u in rb["unread"]] == ["vlan 20"], rb
        assert rb["missing"] == ["logging host 192.0.2.99"], rb
        # Two names judged by the VLAN database, then the logging line.
        assert rb["checked"] == 3, rb

    def test_a_terminal_line_stanza_printed_with_nothing_under_it_is_its_own_stanza(self):
        from tests.test_verify_read_back_line_ranges import R7_LINES
        rb = V.read_back(["line vty 5 15", " login local", "exit"], R7_LINES + "line vty 5 15\n")
        assert rb["missing"] == ["line vty 5 15 > login local"], rb

    def test_a_range_is_read_for_its_own_members_only(self):
        from tests.test_verify_read_back_line_ranges import R7_LINES
        rb = V.read_back(["line vty 2 3", " length 0", "exit"], R7_LINES)
        assert rb["missing"] == ["line vty 2 3 > length 0 (missing on vty 2, 3)"], rb


class TestANegationIsReadAsTheAbsenceItClaims:
    """C1415 (2026-10-20): verify skipped every `no` line, so a ` no shutdown` that left an
    interface printing ` shutdown`, or a Mode B removal whose route stayed, verified with
    nothing missing. On r2's real configuration, each with one minimal edit."""

    def test_no_shutdown_meeting_shutdown_is_missing_naming_it(self):
        running = _r2().replace("interface GigabitEthernet2\n",
                                "interface GigabitEthernet2\n shutdown\n", 1)
        assert running != _r2(), "floor"
        rb = V.read_back(["interface GigabitEthernet2", " no shutdown", "exit"], running)
        assert rb["missing"] == ["interface GigabitEthernet2 > no shutdown (the device still "
                                 "prints `shutdown`)"], rb
        rb = V.read_back(["interface GigabitEthernet2", " no shutdown", "exit"], _r2())
        assert rb["missing"] == [] and rb["checked"] == 1, rb

    @pytest.mark.parametrize("route", ["ip route 192.0.2.0 255.255.255.0 10.255.3.1",
                                       "ipv6 route 2001:DB8:99::/64 2001:DB8:51::1"],
                             ids=["ipv4", "ipv6"])
    def test_a_removed_route_that_stays_is_missing_and_one_gone_is_held(self, route):
        running = _r2().replace("\nline con 0", f"\n{route} name kept\nline con 0", 1)
        assert running != _r2(), "floor"
        rb = V.read_back([f"no {route}"], running)
        assert rb["missing"] == [f"no {route} (the device still prints `{route} name kept`)"]
        assert V.read_back([f"no {route}"], _r2())["missing"] == []

    def test_a_match_is_by_whole_words(self):
        running = _r2().replace("\nline con 0", "\nlogging host 192.0.2.10\nline con 0", 1)
        rb = V.read_back(["no logging host 192.0.2.1"], running)
        assert rb["missing"] == [] and rb["checked"] == 1, rb

    def test_a_negation_the_device_prints_itself_is_held(self):
        """IOS prints `no ip domain lookup` beside `ip domain lookup source-interface …`, a
        line the negated words begin: the printed negation is the answer."""
        assert "\nno ip http server" in _r2(), "floor: r2 prints its negations"
        running = _r2().replace("\nline con 0", "\nno ip domain lookup\n"
                                "ip domain lookup source-interface Loopback0\nline con 0", 1)
        rb = V.read_back(["no ip domain lookup", "no ip http server"], running)
        assert rb["missing"] == [] and rb["checked"] == 2, rb

    def test_a_removed_stanza_still_printed_is_missing_naming_it(self):
        rb = V.read_back(["no interface Loopback0"], _r2())
        assert rb["missing"] == ["no interface Loopback0 (the device still prints "
                                 "`interface Loopback0`)"], rb

    def test_a_removed_stanza_printed_with_more_words_is_missing_naming_the_stanza(self):
        """`no router ospf 1` against a device printing `router ospf 1 vrf <name>`: the same
        process still stands, under a header the negated words begin (r2's capture with one
        minimal edit), and the message names that header whole."""
        running = _r2().replace("\nrouter ospf 1\n", "\nrouter ospf 1 vrf clab-mgmt\n", 1)
        assert running != _r2(), "floor"
        rb = V.read_back(["no router ospf 1"], running)
        assert rb["missing"] == ["no router ospf 1 (the device still prints "
                                 "`router ospf 1 vrf clab-mgmt`)"], rb


class TestThePipelineRunsTheScopedVerify:
    def test_a_quick_program_does_not_wait_out_bgp_s_hold_time(self, world):
        ctx, clock = world(_summary(), config=MERGED)
        ctx.rendered_commands = {"x": VTY}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert clock.slept == [] and v["bgp_watch"] is None
        assert v["verify_scope"]["scope"] == "quick" and v["ok"] is True
        assert v["read_back"] == {"missing": [], "skipped": [], "checked": 4, "unread": []}

    def test_a_full_program_still_watches_bgp_to_its_hold_time(self, world):
        ctx, clock = world(_summary(), config=MERGED)
        # A line that can reach a BGP session: a description cannot (R3, the operator,
        # 2026-11-14), and `test_a_cosmetic_full_program_skips_the_hold_and_says_why` holds it.
        ctx.rendered_commands = {"x": ["interface Loopback9", " bandwidth 1000", "exit"]}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert clock.slept == [170.0] and v["bgp_watch"]["state"] == "converged"
        # C732: a full program's new lines are read back too, from the same read.
        assert v["verify_scope"]["scope"] == "full"
        assert v["read_back"]["checked"] == 1, v["read_back"]   # the one leaf, bandwidth 1000
        assert "BGP is read again after its hold time" in v["verify_scope"]["why"]

    @pytest.mark.parametrize("program, what", [
        (["interface Loopback9", " description x", "exit"], "descriptions"),
        (["interface GigabitEthernet2", " no description", "exit"], "descriptions"),
        (["interface Loopback9", " description x", "exit", "logging host 192.0.2.10",
          "alias exec sib show ip bgp summary"], "descriptions, logging, aliases"),
        (["interface Loopback9", " description x", "exit", "logging host 2001:db8::10"],
         "descriptions, logging"),
    ])
    def test_a_cosmetic_full_program_skips_the_hold_and_says_why(self, world, program, what):
        """R3 (the operator, 2026-11-14): a description, an alias, the logging buffer, SNMP's
        location and contact and a banner are a read-back only; with every other line a
        management family's, no line can reach a BGP session, so the hold is not waited and
        the record says why. The read-back still runs."""
        ctx, clock = world(_summary("Idle"), config=MERGED)
        ctx.rendered_commands = {"x": program}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert clock.slept == [], f"waited {clock.slept}"
        assert v["bgp_watch"]["state"] == "skipped"
        assert v["bgp_watch"]["why"] == (f"every line is {what}: no line here can reach a BGP "
                                         "session")
        assert v["verify_scope"]["scope"] == "full"
        assert "BGP's hold time is not waited out (every line is" in v["verify_scope"]["why"]
        assert v["read_back"]["checked"] >= 1, "the read-back still runs"

    @pytest.mark.parametrize("program, line", [
        (["interface Loopback9", " description x", " ip address 192.0.2.9 255.255.255.255",
          "exit"], "interface Loopback9 > ip address 192.0.2.9 255.255.255.255"),
        (["interface Loopback9", " description x", " ipv6 address 2001:db8::9/128", "exit"],
         "interface Loopback9 > ipv6 address 2001:db8::9/128"),
        (["router bgp 65001", " neighbor 192.0.2.9 description x", "exit"],
         "router bgp 65001 > neighbor 192.0.2.9 description x"),
        (["interface Loopback9", "exit"], "interface Loopback9"),
        (["hostname r3-new"], "hostname r3-new"),
    ])
    def test_one_line_that_may_reach_bgp_keeps_the_whole_hold(self, world, program, line):
        """Anything not named cosmetic, or a header alone (it creates an interface), keeps
        today's wait: safe by default, naming the line that kept it."""
        ctx, clock = world(_summary(), config=MERGED)
        ctx.rendered_commands = {"x": program}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert clock.slept == [170.0] and v["bgp_watch"]["state"] == "converged"
        assert V.bgp_reach(program) == {
            "reaches": True, "lines": [],
            "why": f"`{line}` is not a management or cosmetic line, so it may reach a BGP "
                   "session: its hold time is waited out"}

    def test_a_full_line_that_did_not_read_back_fails_verify_and_rolls_nothing_back(self, world):
        """C732 (the operator's B9, 2026-10-13): a full program's line the device does not
        show did not land as sent; verify does not pass and names it, and nothing is rolled
        back for it, the quick rule."""
        ctx, clock = world(_summary(), config=MERGED)
        ctx.rendered_commands = {"x": ["interface Loopback9", " description not-there",
                                       "exit"]}
        pipeline._stage_verify(ctx)                      # no PipelineStageError: no rollback
        v = ctx.verify_result["x"]
        assert v["verify_scope"]["scope"] == "full" and v["ok"] is False and v["issues"] == []
        assert v["read_back"]["missing"] == ["interface Loopback9 > description not-there"]

    def test_a_quick_line_that_did_not_read_back_fails_verify_and_rolls_nothing_back(self, world):
        ctx, clock = world(_summary(), config=R3)
        ctx.rendered_commands = {"x": VTY}
        pipeline._stage_verify(ctx)                      # no PipelineStageError: no rollback
        v = ctx.verify_result["x"]
        assert v["ok"] is False and v["issues"] == []
        assert v["read_back"]["missing"] == [
            "line vty 0 4 > length 0 (missing on vty 0, 2, 3, 4)"]

    def test_the_combined_deploy_fails_verify_on_a_line_not_read_back_so_it_rolls_back(
            self, world):
        """Coverage's combined deploy (A2), `read_back_all`: the same quick line not read back
        is a verify FAILURE (raised, so the pipeline rolls the program back as one)."""
        ctx, clock = world(_summary(), config=R3)
        ctx.rendered_commands = {"x": VTY}
        ctx.read_back_all = True
        with pytest.raises(pipeline.PipelineStageError):
            pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["ok"] is False and v["read_back"]["missing"] == [
            "line vty 0 4 > length 0 (missing on vty 0, 2, 3, 4)"]
        assert any(re.match(r"\d+ sent line\(s\) did not read back: .*line vty 0 4 > length 0", i)
                   for i in v["issues"]), v["issues"]

    def test_the_combined_deploy_reads_a_full_program_back_too(self, world):
        """A full program has no read-back of its own; the combined deploy reads it, and a
        line the device does not show fails verify."""
        ctx, clock = world(_summary(), config=MERGED)
        ctx.rendered_commands = {"x": ["interface Loopback9", " description x", "exit"]}
        ctx.read_back_all = True
        with pytest.raises(pipeline.PipelineStageError):
            pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["verify_scope"]["scope"] == "full" and v["read_back"]["checked"] >= 1
        assert "interface Loopback9 > description x" in v["read_back"]["missing"]

    # C713: s2's case. Its probe was sent with ` frequency 60` and the device printed no
    # frequency line (the receipt and the golden on the NMAS host, 2026-10-12); the deploy
    # read "deployed". A scoped deploy that sends IP SLA lines now compares the device's
    # operations with its rendered intent's, both ways.
    SLA_AS_PRINTED = ("ip sla 9\n icmp-echo 192.0.2.9 source-interface Loopback0\n"
                      "ip sla schedule 9 life forever start-time now\n")
    SLA_SENT = ["ip sla 9", " icmp-echo 192.0.2.9 source-interface Loopback0", " frequency 60",
                "exit", "ip sla schedule 9 life forever start-time now"]

    def test_an_ip_sla_deploy_fails_verify_when_the_device_is_not_its_rendered_intent(
            self, world):
        """A frequency NOT at the default (30 s) that the device does not show did not land:
        no hidden default excuses it (C14 leaves out only the default's own line)."""
        sent = [l.replace("frequency 60", "frequency 30") for l in self.SLA_SENT]
        ctx, clock = world(_summary(), config=R3 + "\n" + self.SLA_AS_PRINTED)
        ctx.rendered_commands = {"x": sent}
        ctx.expect_ip_sla = {"x": R3 + "\n" + "\n".join(l for l in sent if l != "exit") + "\n"}
        with pytest.raises(pipeline.PipelineStageError):
            pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["ok"] is False
        assert v["ip_sla_against_intent"] == {"missing": ["ip sla 9 > frequency 30"],
                                              "extra": []}
        assert ("IP SLA: intent's `ip sla 9 > frequency 30` is not on the device after the "
                "push") in v["issues"]
        assert v["read_back"]["missing"] == ["ip sla 9 > frequency 30"]

    def test_the_default_frequency_sent_and_not_printed_passes(self, world):
        """C14: s2's own case (C713). ` frequency 60` sent, the device prints no frequency
        line: that IS its default, so the IP SLA comparison and the read-back agree it landed,
        the read-back naming why it skipped the line."""
        ctx, clock = world(_summary(), config=R3 + "\n" + self.SLA_AS_PRINTED)
        ctx.rendered_commands = {"x": self.SLA_SENT}
        ctx.expect_ip_sla = {"x": R3 + "\n" + "\n".join(l for l in self.SLA_SENT
                                                        if l != "exit") + "\n"}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["ok"] is True and v["ip_sla_against_intent"] == {"missing": [], "extra": []}
        assert [s["line"] for s in v["read_back"]["skipped"]] == ["ip sla 9 > frequency 60"]
        assert "default" in v["read_back"]["skipped"][0]["why"]

    def test_an_ip_sla_deploy_whose_device_is_its_rendered_intent_passes(self, world):
        ctx, clock = world(_summary(), config=R3 + "\n" + self.SLA_AS_PRINTED)
        ctx.rendered_commands = {"x": [l for l in self.SLA_SENT if "frequency" not in l]}
        ctx.expect_ip_sla = {"x": R3 + "\n" + self.SLA_AS_PRINTED}
        pipeline._stage_verify(ctx)
        v = ctx.verify_result["x"]
        assert v["ok"] is True and v["ip_sla_against_intent"] == {"missing": [], "extra": []}

    def test_a_deploy_that_checks_no_ip_sla_records_none(self, world):
        ctx, clock = world(_summary(), config=MERGED)
        ctx.rendered_commands = {"x": VTY}
        pipeline._stage_verify(ctx)
        assert ctx.verify_result["x"]["ip_sla_against_intent"] is None

    def test_a_quick_verify_still_catches_a_neighbour_lost(self, world, monkeypatch):
        ctx, clock = world(_summary("Idle"), config=MERGED)
        ctx.rendered_commands = {"x": VTY}
        lost = pipeline._detect_routing_neighbors(None)
        ctx.post_snapshots["x"]["routing_neighbors"] = lost
        with pytest.raises(pipeline.PipelineStageError):
            pipeline._stage_verify(ctx)


class TestTheRecordAndTheScreens:
    def test_the_receipt_keeps_the_scope_and_the_read_back(self):
        from modules.nsot.receipts import _checks
        checks = _checks({"commands": VTY, "verify": {
            "ok": True, "pre": {}, "post": {},
            "verify_scope": {"scope": "quick", "why": "w"},
            "read_back": {"missing": [], "skipped": [], "checked": 4}}})
        assert checks["verify_scope"] == {"scope": "quick", "why": "w"}
        assert checks["read_back"]["checked"] == 4

    def test_the_deploy_preview_says_which_verify_runs(self):
        from modules.preview_confirm import verify_note
        n = verify_note(VTY)
        assert n["title"].startswith("Verify after the push: QUICK, because every line is "
                                     "management (terminal lines)")
        assert n["lines"] == ["line vty 0 4"]
        f = verify_note(["interface GigabitEthernet2", " shutdown", "exit"])
        assert f["title"].startswith("Verify after the push: FULL") and \
            f["lines"] == ["interface GigabitEthernet2"]
        assert verify_note([]) is None


class TestTheShippedScreensDrawIt:
    # Today's renderer drew the result's verify scope and read-back count, each line not read
    # back with "nothing was rolled back for it", and the preview's verify note
    # (`static/js/nmas_preview_confirm.js`); it left with today's index at 7.8 (2026-10-17,
    # P7-27; its last caller of a deploy, today's deploy wizard, left at P7-25). v2's deploy
    # result cards (the device page's Deploy… and the batch's card) and the device's Deploy…
    # preview draw none of the three, measured the same day: the register row named in the
    # P7-27 commit. The record carries them (TestTheRecordAndTheScreens above) and so does THE
    # plan (below).

    def test_the_real_deploy_plan_carries_it(self, tmp_path, monkeypatch):
        """Through THE plan (/deploy/plan until 7.8) on r2's real config (the capture lab):
        an intent edit to the vty lines plans a quick verify."""
        from modules.nsot import hostvars
        from modules.nsot.parsers import get_parser
        from modules.nsot.repo import save_host_vars
        from tests.test_capture import build_capture_lab
        from modules.nsot import approval
        cap = build_capture_lab(monkeypatch, tmp_path)
        monkeypatch.setattr(approval, "is_approved", lambda repo, t: True)
        hv = get_parser("cisco_iosxe").parse(cap["captured"].replace(
            "line vty 2 4\n", "line vty 2 4\n exec-timeout 30 0\n", 1))
        hostvars.write_committed(cap["repo"], hv)
        assert save_host_vars("Lab", ["r2"], actor="t", source="extraction")["ok"]
        r = deploy_core.post_plan(json={"devices": ["r2"], "list_name": "Lab"})
        assert r.status_code == 200, r.get_data(as_text=True)[:400]
        t = r.get_json()["preview"]["targets"][0]
        assert "exec-timeout 30 0" in "\n".join(t["program"]["lines"]), (t["program"]["none"],
                                                                    t.get("gates"))
        assert t["program"]["verify"]["title"].startswith("Verify after the push: QUICK")


class TestV2sCardsDrawWhatVerifyRead:
    """C1270: v2's batch Apply card draws verify's scope, how many new lines it read back and
    each line it did not, from the receipt as the batch writes it (today's renderer drew them;
    the device card's are held by tests/test_device_deploy_v2.py)."""

    def _html(self, verify):
        import app as APP
        from flask import render_template
        from modules import deploy_job
        from modules.preview_confirm import operation_result
        from tests.test_deploy_result_says_saved import _row

        result = operation_result([_row(outcome="failed", stage="verify", verify=verify)],
                                  {}, {"ok": True, "written": 1}, "deploy")
        j = {"job": "job1", "state": "done", "payload": {"result": result}}
        with APP.app.test_request_context("/v2/"):
            html = render_template("v2/_apply_job.html", j=j, job="job1", arrivals=None,
                                   run=deploy_job.run_card(j, "Lab"))
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))

    def test_the_batch_card_draws_the_scope_the_count_and_each_line_not_read_back(self):
        text = self._html({"ok": False, "checked_protocols": [],
                           "verify_scope": {"scope": "quick", "why": "terminal lines only"},
                           "read_back": {"checked": 3, "missing": ["length 0"],
                                         "skipped": [{"line": "password 7 x",
                                                      "why": "the device prints it hashed"}]}})
        assert "Verify was quick: terminal lines only" in text, text
        assert "3 new line(s) looked for, 2 read back" in text, text
        assert "Not read back: length 0" in text, text
        assert "Not looked for: password 7 x (the device prints it hashed)" in text, text

    def test_c1848_a_removed_line_is_said_confirmed_absent_never_read_back(self):
        """C1848 (the operator's Mode B re-walk on s1, `no load-interval 30`): a removal's
        `no` line is counted as a removed line confirmed absent, the new lines apart; one the
        device still prints is not confirmed. A receipt from before (no `absences`) keeps its
        words."""
        running = _r2().replace("interface GigabitEthernet2\n",
                                "interface GigabitEthernet2\n shutdown\n", 1)
        rb = V.read_back(["interface GigabitEthernet2", " no shutdown", " description up",
                          "exit", "no logging console"], running)
        assert rb["absences"] == {"checked": 2, "missing": 1}, rb
        text = self._html({"ok": False, "checked_protocols": [], "read_back": rb})
        assert "1 new line(s) looked for, 0 read back" in text, text
        assert "2 removed line(s) looked for, 1 confirmed absent" in text, text
        only = V.read_back(["no logging console"], _r2())
        text = self._html({"ok": True, "checked_protocols": [], "read_back": only})
        assert "1 removed line(s) looked for, 1 confirmed absent" in text, text
        assert "new line(s)" not in text, text
        assert "absences" not in V.read_back(["logging console"], _r2()), "none checked"

    def test_a_verify_that_recorded_neither_draws_none_of_it(self):
        text = self._html({"ok": True, "checked_protocols": ["ospf"]})
        assert "Verify was" not in text and "read back" not in text, text
