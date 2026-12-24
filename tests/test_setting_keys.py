"""C193: which lines set the SAME setting, across a negation, on real configs.

`_command_keys` dropped a line's last word as its "value", so a `no` form's
own second word was taken for one: `no logging buffered` and `no logging
console` both keyed as `logging`, and any two such lines under one parent
were "the same setting". Measured on s4's real config (2026-09-28): with `no
logging buffered` added beside s4's own `no logging console`, `classify_diff`
reported NOTHING. Consumers: Mode B's removable list (could not offer it),
the previews' "will NOT be removed" (omitted it), and the rollback's
previous-value lookup (could re-send the sibling).

The fix: a `no` form takes no value, so its key is its whole remainder, and a
`no` line pairs with a positive one by PREFIX (IOS names the setting by its
leading words). Positive-to-positive keys are unchanged: measured over the
nine fleet configs, re-keying positives would have split 119 line shapes,
including single-instance settings whose replacement pairing matters
(`logging trap`), where this change moves only what C193 names.
"""

import os

import pytest

from tests.source_index import tracked

from modules.nsot.deploy import (RollbackNotInverse, assert_rollback_provenance,
                                 classify_diff, landed_between, rollback_commands)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLEET = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")
S4 = open(os.path.join(FLEET, "s4.cfg"), encoding="utf-8").read()


def _with(config: str, *lines: str) -> str:
    return config.rstrip("\n") + "\n" + "\n".join(lines) + "\n"


class TestTheFixtureCanExhibitTheCase:
    def test_s4_carries_the_sibling_that_collided(self):
        assert "\nno logging console\n" in S4
        assert "no logging buffered" not in S4


class TestTwoNegationsAreTwoSettings:
    def test_a_leftover_no_line_beside_s4s_own_is_residue(self):
        d = classify_diff(S4, _with(S4, "no logging buffered"))
        assert d["residue"] == ["no logging buffered"], d
        assert d["add"] == [] and d["replace"] == []

    def test_the_reverse_is_an_add_not_a_replacement_of_the_sibling(self):
        d = classify_diff(_with(S4, "no logging buffered"), S4)
        assert d["add"] == ["no logging buffered"], d
        assert d["replace"] == []


class TestANegationPairsWithWhatItNegates:
    def test_a_no_form_and_the_positive_with_a_value(self):
        d = classify_diff(_with(S4, "logging buffered 8192 debugging"),
                          _with(S4, "no logging buffered"))
        assert d["replace"] == [{"line": "logging buffered 8192 debugging",
                                 "old": "no logging buffered",
                                 "new": "logging buffered 8192 debugging"}], d
        assert d["residue"] == [] and d["add"] == []

    def test_a_no_form_and_its_valueless_positive(self):
        base = "hostname x\n"
        d = classify_diff(_with(base, "ip http server"), _with(base, "no ip http server"))
        assert [r["old"] for r in d["replace"]] == ["no ip http server"], d
        assert d["residue"] == []

    def test_never_across_different_words(self):
        """`no ip http server` and `ip http secure-server` shared the key `ip
        http` before; they are two settings."""
        base = "hostname x\nip http secure-server\n"
        d = classify_diff(base, _with(base, "no ip http server"))
        assert d["residue"] == ["no ip http server"], d

    def test_passive_interface_by_its_interface(self):
        target = "router ospf 1\n passive-interface Loopback0\n"
        running = "router ospf 1\n passive-interface Loopback0\n no passive-interface Vlan99\n"
        d = classify_diff(target, running)
        assert d["residue"] == [" no passive-interface Vlan99"], d

    def test_an_ambiguous_positive_pairs_with_nothing(self):
        """`no ip address` against TWO addresses is not a pairing."""
        target = ("interface Vlan10\n ip address 192.0.2.1 255.255.255.0\n"
                  " ip address 192.0.2.2 255.255.255.0 secondary\n")
        running = "interface Vlan10\n no ip address\n"
        d = classify_diff(target, running)
        assert d["residue"] == [" no ip address"], d


class TestTheRollback:
    def test_a_pushed_no_line_is_undone_with_the_value_the_device_held(self):
        pre = _with(S4, "logging buffered 8192 debugging")
        pushed = ["no logging buffered"]
        rb = rollback_commands(pushed, pre)
        assert rb == ["logging buffered 8192 debugging"], rb
        assert_rollback_provenance(rb, pushed, pre)

    def test_never_by_re_sending_the_sibling(self):
        """Consumer 4: with only `no logging console` on the device, undoing a
        pushed `logging buffered 8192` negates it; it does not re-send the
        sibling the old key paired it with."""
        pushed = ["logging buffered 8192"]
        rb = rollback_commands(pushed, S4)
        assert rb == ["no logging buffered 8192"], rb
        assert "no logging console" not in rb

    def test_provenance_still_refuses_what_the_push_did_not_touch(self):
        with pytest.raises(RollbackNotInverse):
            assert_rollback_provenance(["logging console critical"],
                                       ["no logging buffered"], S4)


R2 = open(os.path.join(FLEET, "r2.cfg"), encoding="utf-8").read()


class TestAPushedNoLineWithNothingToPair:
    """C200, on r2's REAL config (it holds no `logging console` line in either
    form): undoing a pushed `no X` the device held nothing for sent `no no X`,
    which IOS refuses. The undo is X, the setting back at its default, and only
    when the `no` line is known to have landed."""

    def test_the_fixture_can_exhibit_the_case(self):
        lines = [line.strip() for line in R2.splitlines()]
        assert not any(line.endswith("logging console") for line in lines)
        assert "interface GigabitEthernet2" in lines

    def test_a_landed_no_line_is_undone_by_its_positive(self):
        pushed = ["no logging console"]
        rb = rollback_commands(pushed, R2, landed=landed_between(R2, R2 + "no logging console\n"))
        assert rb == ["logging console"], rb
        assert not any(line.strip().startswith("no no") for line in rb)
        assert_rollback_provenance(rb, pushed, R2)

    def test_with_nothing_read_it_is_left_alone_never_negated(self):
        """landed None (the capture could not read the device): everything
        pushed is treated as applied, and a `no` line cannot be decided, since
        IOS never prints some `no` forms. Neither `no no X` nor X is sent."""
        rb = rollback_commands(["no logging console"], R2, landed=None)
        assert rb == [], rb

    def test_no_shutdown_on_an_up_interface_is_never_undone_as_shutdown(self):
        """The trap in the naive fix: IOS omits `no shutdown` from an up
        interface, so it never lands, and re-sending `shutdown` would take an
        interface down that was up before the deploy."""
        pushed = ["interface GigabitEthernet2", " no shutdown", "exit"]
        for landed in ([], None):
            rb = rollback_commands(pushed, R2, landed=landed)
            assert not any(line.strip() == "shutdown" for line in rb), (landed, rb)

    def test_a_positive_line_is_still_negated_the_control(self):
        rb = rollback_commands(["logging console critical"], R2,
                               landed=landed_between(R2, R2 + "logging console critical\n"))
        assert rb == ["no logging console critical"], rb


S1 = open(os.path.join(FLEET, "s1.cfg"), encoding="utf-8").read()


class TestASharedKeyIsNamedNotHidden:
    """C201, the operator's option (b), on s1's REAL config (it holds both
    `ipv6 cef` and `ipv6 unicast-routing`, which share the key `ipv6`): with
    intent lacking `ipv6 cef`, the line was neither residue nor a replacement,
    because its key-mate is kept. So nothing removed it and nothing said so.
    It is named now, with the line it collides with, and not offered."""

    def _intent_without_cef(self):
        return "\n".join(l for l in S1.splitlines() if l.strip() != "ipv6 cef") + "\n"

    def test_the_fixture_can_exhibit_the_case(self):
        lines = {l.strip() for l in S1.splitlines()}
        assert {"ipv6 cef", "ipv6 unicast-routing"} <= lines

    def test_the_hidden_line_is_named_with_its_mate(self):
        out = classify_diff(self._intent_without_cef(), S1)
        assert "ipv6 cef" not in [l.strip() for l in out["residue"]]
        assert [(s["line"].strip(), s["with"].strip()) for s in out["shares_key"]] == [
            ("ipv6 cef", "ipv6 unicast-routing")], out["shares_key"]

    def test_a_real_replacement_is_not_a_collision_the_control(self):
        """`logging trap critical` against intent's `notifications` is a
        replacement: the intent line is NOT on the device, so it replaces."""
        running = _with(S1, "logging trap critical")
        intent = _with(S1, "logging trap notifications")
        out = classify_diff(intent, running)
        assert not any(s["line"].strip().startswith("logging trap")
                       for s in out["shares_key"]), out["shares_key"]
        assert any(r["old"].strip() == "logging trap critical" for r in out["replace"])

    def test_the_deploy_preview_draws_it(self):
        from modules.preview_confirm import deploy_preview

        d = {"hostname": "s1", "deployable": True, "commands": [], "dangerous": [],
             "shares_key": classify_diff(self._intent_without_cef(), S1)["shares_key"]}
        p = deploy_preview([d], request=None)
        item = next(i for i in p["what_not"]["items"] if i["kind"] == "shares_key")
        assert "cannot tell the two apart, so this line will NOT be removed" in item["text"]
        assert item["lines"] == ["ipv6 cef   (shares a setting key with `ipv6 unicast-routing`)"]

    def test_c1359_the_device_card_names_the_line_and_sends_nobody_outside_mercury(self):
        from modules import device_actions
        from modules.preview_confirm import deploy_preview

        # The preview names a device by its plan's ``device`` (`deploy_preview`).
        d = {"device": "s1", "deployable": True, "commands": [], "dangerous": [],
             "shares_key": classify_diff(self._intent_without_cef(), S1)["shares_key"]}
        t = device_actions._one_target(deploy_preview([d], request=None), "s1",
                                       {"may": True, "actor": "a@example.test"})
        said = [w for w in t["what_not"] if "cannot tell the two apart" in w]
        assert len(said) == 1, t["what_not"]
        assert said[0].endswith(
            ": ipv6 cef   (shares a setting key with `ipv6 unicast-routing`)"), said[0]
        assert "by hand" not in said[0] and "no operation that removes it" in said[0]


class TestTheFleet:
    CONFIGS = tracked(FLEET, suffix=".cfg", recursive=False)

    def test_the_scan_finds_the_fleet(self):
        assert len(self.CONFIGS) >= 9

    @pytest.mark.parametrize("path", tracked(FLEET, suffix=".cfg", recursive=False),
                             ids=os.path.basename)
    def test_every_device_is_equal_to_itself(self, path):
        text = open(path, encoding="utf-8").read()
        assert classify_diff(text, text) == {"add": [], "replace": [], "residue": [],
                                             "residue_keyed": [], "shares_key": []}

    def test_the_settings_the_old_key_merged_are_apart(self):
        """From the measurement over the nine configs: each pair shared a key
        before, and each is two settings."""
        for kept, extra in (("ip http secure-server", "no ip http server"),
                            ("ipv6 cef", "no ipv6 unicast-routing"),
                            ("service compress-config", "no service password-encryption")):
            base = f"hostname x\n{kept}\n"
            d = classify_diff(base, _with(base, extra))
            assert d["residue"] == [extra], (kept, extra, d)


def _on_gi2(*lines: str) -> str:
    """r2's real config with *lines* under its GigabitEthernet2 (a minimal edit)."""
    head = "interface GigabitEthernet2\n"
    at = R2.index(head) + len(head)
    return R2[:at] + "".join(f" {x}\n" for x in lines) + R2[at:]


class TestADirectionIsTheSetting:
    """C4516: an interface holds one access group and one IPv6 traffic filter in each
    direction, and applying another replaces the one held; keyed by every word but the
    direction, the held one and the pushed one were two settings."""

    PUSH_B = ["interface GigabitEthernet2", " ip access-group B in", "exit"]

    def test_the_fixture_can_exhibit_the_case(self):
        assert "access-group" not in R2 and "traffic-filter" not in R2
        assert "ip access-group A in" in _on_gi2("ip access-group A in")

    @pytest.mark.parametrize("held, pushed", [
        ("ip access-group A in", "ip access-group B in"),
        ("ip access-group O out", "ip access-group P out"),
        ("ipv6 traffic-filter V6A in", "ipv6 traffic-filter V6B in"),
        ("ipv6 traffic-filter V6O out", "ipv6 traffic-filter V6P out")])
    def test_a_rollback_puts_back_the_one_it_replaced(self, held, pushed):
        pre = _on_gi2(held)
        program = ["interface GigabitEthernet2", f" {pushed}", "exit"]
        rb = rollback_commands(program, pre)
        assert rb == ["interface GigabitEthernet2", f" {held}", "exit"], rb
        assert_rollback_provenance(rb, program, pre)

    def test_the_other_direction_is_another_setting(self):
        """A held outbound group is not what an inbound one replaced: with only `out` held,
        the pushed `in` is negated, and the outbound group is never re-sent."""
        rb = rollback_commands(self.PUSH_B, _on_gi2("ip access-group O out"))
        assert rb == ["interface GigabitEthernet2", " no ip access-group B in", "exit"], rb

    def test_with_nothing_held_the_pushed_group_is_negated_the_control(self):
        rb = rollback_commands(self.PUSH_B, R2)
        assert rb == ["interface GigabitEthernet2", " no ip access-group B in", "exit"], rb

    def test_a_deploy_previews_it_as_replacing_the_held_one(self):
        out = classify_diff(_on_gi2("ip access-group B in"), _on_gi2("ip access-group A in"))
        assert any(r["old"].strip() == "ip access-group A in" and
                   r["new"].strip() == "ip access-group B in" for r in out["replace"]), out
        assert "ip access-group A in" not in [x.strip() for x in out["residue"]], out

    def test_only_under_an_interface(self):
        """A class map's `match access-group name X` and anything outside an interface keep
        the old key: the rule is the interface's command, read by its section."""
        from modules.nsot.deploy import Leaf, _command_keys
        assert _command_keys(Leaf(" ip access-group B in", ("interface Gi2",)))[0] == \
            "ip access-group in"
        assert _command_keys(Leaf(" ip access-group B in", ("line vty 0 4",)))[0] == \
            "ip access-group B"
        assert _command_keys(Leaf(" ip access-group B in", ()))[0] == "ip access-group B"


def _on_console(*lines: str) -> str:
    """r2's real config with *lines* under its `line con 0` (a minimal edit)."""
    head = "line con 0\n"
    at = R2.index(head) + len(head)
    return R2[:at] + "".join(f" {x}\n" for x in lines) + R2[at:]


class TestALineTimeoutIsOneSetting:
    """C4548: `exec-timeout <minutes> <seconds>` under a terminal line holds one value, every
    word after the command (measured: merge deploys of `exec-timeout 15 0` replaced a held
    `exec-timeout 0 0` on two routers, 2026-10-22); keyed by all but its last word, the held
    and the sent were two settings."""

    def test_the_fixture_can_exhibit_the_case(self):
        assert "exec-timeout" not in R2 and "line con 0\n" in R2
        assert " exec-timeout 0 0\n" in _on_console("exec-timeout 0 0")

    def test_a_deploy_previews_it_as_replacing_the_held_one(self):
        out = classify_diff(_on_console("exec-timeout 15 0"), _on_console("exec-timeout 0 0"))
        assert any(r["old"].strip() == "exec-timeout 0 0" and
                   r["new"].strip() == "exec-timeout 15 0" for r in out["replace"]), out
        assert "exec-timeout 0 0" not in [x.strip() for x in out["residue"]], out

    def test_the_plan_leaves_nothing_behind_and_sends_the_new_value(self):
        from modules.nsot.deploy import merge_commands, merge_diff
        intent, held = _on_console("exec-timeout 15 0"), _on_console("exec-timeout 0 0")
        assert merge_diff(intent, held)["removal_warnings"] == []
        assert [c.strip() for c in merge_commands(intent, held)] == [
            "line con 0", "exec-timeout 15 0", "exit"]

    def test_a_rollback_puts_back_the_one_it_replaced(self):
        pre = _on_console("exec-timeout 0 0")
        program = ["line con 0", " exec-timeout 15 0", "exit"]
        rb = rollback_commands(program, pre)
        # A terminal line's rollback re-sends the section's held lines after negating what
        # was sent (the device's own lines, unchanged); the held timeout is among them, last.
        assert rb[0] == "line con 0" and rb[-1] == "exit", rb
        assert " exec-timeout 0 0" in rb, rb
        if " no exec-timeout 15 0" in rb:
            assert rb.index(" no exec-timeout 15 0") < rb.index(" exec-timeout 0 0"), rb
        assert_rollback_provenance(rb, program, pre)

    def test_only_under_a_terminal_line(self):
        from modules.nsot.deploy import Leaf, _command_keys
        assert _command_keys(Leaf(" exec-timeout 15 0", ("line con 0",)))[0] == "exec-timeout"
        assert _command_keys(Leaf(" exec-timeout 15 0", ("interface Gi2",)))[0] == \
            "exec-timeout 15"

    def test_the_measured_settings_are_line_settings(self):
        from modules.nsot.deploy import LINE_TIMEOUTS
        from modules.nsot.removal import LINE_ONE_SETTING
        assert set(LINE_TIMEOUTS) <= set(LINE_ONE_SETTING)


# ── C1432: a second instance of a multi-instance command is an add, never a replace ────────

R1 = open(os.path.join(ROOT, "tests", "fixtures", "configs", "r1_c8000v.cfg"),
          encoding="utf-8").read()


def _held(prefix: str) -> str:
    """The capture's one line starting with *prefix* (its value never typed here)."""
    (line,) = [l for l in R1.splitlines() if l.startswith(prefix)]
    return line


def _swap(config: str, old: str, new: str) -> str:
    assert config.count(old + "\n") == 1, old
    return config.replace(old + "\n", new + "\n")


class TestASecondInstanceIsAnAdd:
    """C1432: `ntp server`, `ip route` and the other commands a device holds several of with a
    value each (`REPEATABLE_COMMANDS`) are matched by their instance. Intent naming another
    NTP server, or a route to another next hop, ADDS it: the device keeps the one intent no
    longer names (IOS keeps both), so the plan leaves it on the device and Mode B can offer
    it. Keyed by every word but the last, the two read as a replace and the old one was
    never named."""

    def test_another_ntp_server_is_an_add_and_the_held_one_stays(self):
        held = _held("ntp server ")
        new = "ntp server 192.0.2.123"
        assert new != held
        d = classify_diff(_swap(R1, held, new), R1)
        assert d["add"] == [new] and d["replace"] == []
        assert held in d["residue"]

    def test_a_route_to_another_next_hop_is_an_add_and_the_held_one_stays(self):
        held = _held("ip route ")
        words = held.split()
        new = " ".join(words[:4] + ["192.0.2.254"])
        assert new != held
        d = classify_diff(_swap(R1, held, new), R1)
        assert d["add"] == [new] and d["replace"] == []
        assert held in d["residue"]

    @pytest.mark.parametrize("old,new", [
        (" ip helper-address 192.0.2.7", " ip helper-address 192.0.2.8"),
        (" ipv6 address 2001:db8:9::1/64", " ipv6 address 2001:db8:9::2/64")])
    def test_an_interface_s_second_helper_or_ipv6_address_is_an_add(self, old, new):
        running = _with(R1, "interface Loopback9", old)
        d = classify_diff(_with(R1, "interface Loopback9", new), running)
        assert d["add"] == [new] and d["replace"] == []
        assert old in d["residue"]

    def test_the_program_still_sends_only_the_new_line(self):
        from modules.nsot.deploy import merge_diff
        held = _held("ntp server ")
        new = "ntp server 192.0.2.123"
        d = merge_diff(_swap(R1, held, new), R1)
        assert d["to_add"] == [new] and held in d["removal_warnings"]

    def test_the_same_instance_with_other_options_is_still_a_replace_the_control(self):
        held = _held("ntp server ")
        new = held + " prefer"
        d = classify_diff(_swap(R1, held, new), R1)
        assert d["add"] == [] and d["residue"] == []
        assert d["replace"] == [{"line": new, "old": held, "new": new}]

    def test_a_syslog_host_at_another_port_is_an_add_and_the_held_one_stays(self):
        """Measured (C2215): the device keeps both, so the plan names the old one as left on
        the device, never as replaced."""
        held, new = "logging host 192.0.2.10", "logging host 192.0.2.10 transport udp port 5140"
        d = classify_diff(R1.rstrip("\n") + f"\n{new}\n", R1.rstrip("\n") + f"\n{held}\n")
        assert d["add"] == [new] and d["replace"] == [] and held in d["residue"]

    def test_its_no_form_still_pairs_with_it(self):
        held = _held("ntp server ")
        d = classify_diff(_swap(R1, held, "no " + held), R1)
        assert held not in d["residue"]
        assert [r["old"] for r in d["replace"]] == [held]

    def test_a_one_word_flag_keeps_its_shared_key(self):
        """`ip cef`-shaped rows (a fixed word count) are not instances: C201's named shared
        key still decides them (`TestASharedKeyIsNamedNotHidden`)."""
        from modules.nsot.deploy import _multi_instance
        assert _multi_instance((), "ipv6 cef") is None
        assert _multi_instance((), "ntp server 192.0.2.1") == ("ntp", "server", "192.0.2.1")
        assert _multi_instance(("interface Gi1",), " ipv6 address 2001:db8::1/64") == (
            "ipv6", "address", "2001:db8::1/64")
