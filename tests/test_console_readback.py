"""C1593 and C1594: the static kick-start reads back what it typed and verifies the copy that
fetches its bootstrap (modules/nsot/console_kickstart.py: `readback_plan`, `compare_readback`,
`readback_verdict`, `mac_in`, `copy_line`, `verify_copy`). In the 0-survivor blocking set.

The reads' answers are IOS's `show running-config` in its documented normalisation
(tests/console_ios.py), and the MAC read is s1's real `show interfaces Vlan10`
(tests/fixtures/console/vios_l2_show_interfaces_vlan10.txt). The copy's wording is IOS's
documented one, NOT yet captured on vIOS-L2 (no copy has run on s5): its first run is the
measurement."""

import pytest

from modules import readonly_commands
from modules.nsot import console_kickstart as K
from modules.nsot import console_profiles as P
from modules.nsot import console_survey as V
from tests.console_ios import FIXTURE_MAC, copy_answers, read_answer, readback_answers, running

SWITCH = P.load("cisco_ios_switch")
ROUTER = P.load("cisco_ios_router")
PARAMS = {"hostname": "s5", "interface": "GigabitEthernet0/1", "vlan": 1,
          "address": "192.0.2.14", "mask": "255.255.255.252", "gateway": "192.0.2.13"}
LINES = V.render_kickstart(SWITCH, PARAMS)
PLAN = K.readback_plan(LINES)
READ_UPLINK = "show running-config interface GigabitEthernet0/1"
READ_SVI = "show running-config interface Vlan1"
READ_CON = "show running-config | section line con 0"
READ_GLOBAL = "show running-config | include ^hostname|^ip default-gateway|^ip route"
ROUTE = "ip route 0.0.0.0 0.0.0.0 192.0.2.13"
READ_MAC = "show interfaces Vlan1"
#: The VLAN typed, read where the switch keeps it (C1646): first, as the line is typed first.
READ_VLAN = "show vlan id 1"


def answers(config=None, **over) -> dict:
    """Each read's text as the session receives it (echo, answer, prompt), from *config*
    (`running`'s: a device that took every line by default); *over* replaces one read's."""
    config = config or running(LINES)
    out = {cmd: read_answer(cmd, config, "s5#").decode() for cmd in PLAN["reads"]}
    out.update({k.replace("_", " "): v for k, v in over.items()})
    return out


def with_lines(header: str, body: list, config=None) -> dict:
    config = config or running(LINES)
    config["sections"][header] = list(body)
    return config


# ── The plan ──────────────────────────────────────────────────────────────────────────────

def test_the_switch_reads_each_section_typed_then_the_globals_then_the_mac():
    """C1646: the VLAN typed is read too, from the VLAN database, so no typed line goes
    unread (it was "not read back" while the read was `show running-config`)."""
    assert PLAN["reads"] == (READ_VLAN, READ_UPLINK, READ_SVI, READ_CON, READ_GLOBAL, READ_MAC)
    assert PLAN["mac_read"] == READ_MAC
    assert PLAN["not_read"] == ()


def test_every_read_is_a_read():
    for cmd in PLAN["reads"] + K.readback_plan(V.render_kickstart(
            ROUTER, {"hostname": "r9", "interface": "Gi1"}))["reads"]:
        assert readonly_commands.refusal(cmd) == "", cmd


def test_each_typed_setting_has_its_exact_expectation():
    got = [(e.typed, e.read, e.section, e.key, e.want) for e in PLAN["expect"]]
    up, svi, con = "interface GigabitEthernet0/1", "interface Vlan1", "line con 0"
    assert [e.kind for e in PLAN["expect"]] == ["vlan"] + ["lines"] * 10
    assert got == [
        ("vlan 1", READ_VLAN, "", "vlan", (("vlan 1",),)),
        ("switchport mode access", READ_UPLINK, up, "switchport mode",
         (("switchport mode access",),)),
        ("switchport access vlan 1", READ_UPLINK, up, "switchport access vlan",
         (("switchport access vlan 1",), ())),
        ("no shutdown", READ_UPLINK, up, "shutdown", ((),)),
        ("ip address 192.0.2.14 255.255.255.252", READ_SVI, svi, "ip address",
         (("ip address 192.0.2.14 255.255.255.252",),)),
        ("ip address 192.0.2.14 255.255.255.252", READ_SVI, svi, "no ip address", ((),)),
        ("no shutdown", READ_SVI, svi, "shutdown", ((),)),
        ("exec-timeout 15 0", READ_CON, con, "exec-timeout", (("exec-timeout 15 0",),)),
        ("hostname s5", READ_GLOBAL, "", "hostname", (("hostname s5",),)),
        ("ip default-gateway 192.0.2.13", READ_GLOBAL, "", "ip default-gateway",
         (("ip default-gateway 192.0.2.13",),)),
        (ROUTE, READ_GLOBAL, "", "ip route", ((ROUTE,),)),
    ]


def test_an_access_vlan_other_than_the_default_must_be_printed():
    plan = K.readback_plan(V.render_kickstart(SWITCH, dict(PARAMS, vlan=10)))
    e = next(e for e in plan["expect"] if e.key == "switchport access vlan")
    assert e.want == (("switchport access vlan 10",),)
    assert plan["mac_read"] == "show interfaces Vlan10"


def test_the_router_s_dhcp_line_is_read_back_as_typed():
    plan = K.readback_plan(V.render_kickstart(ROUTER, {"hostname": "r9", "interface": "Gi1"}))
    assert plan["reads"] == ("show running-config interface Gi1", READ_CON,
                             "show running-config | include ^hostname", "show interfaces Gi1")
    e = next(e for e in plan["expect"] if e.key == "ip address")
    assert e.want == (("ip address dhcp",),)


@pytest.mark.parametrize("lines,words", [
    (["configure terminal", "interface Vlan1", " description x", "end"],
     "no read-back is defined for 'description x' under 'interface Vlan1'"),
    (["configure terminal", "vlan 5", " name mgmt", "end"],
     "no read-back is defined for 'name mgmt' under 'vlan'"),
    (["configure terminal", " ip address dhcp", "end"],
     "no read-back is defined for 'ip address dhcp' under 'no section'"),
    (["configure terminal", "line con 0", " logging synchronous", "end"],
     "no read-back is defined for 'logging synchronous' under 'line con 0'"),
    (["configure terminal", "ip routing", "end"],
     "no read-back is defined for 'ip routing': the kick-start types only what it can read "
     "back"),
    (["configure terminal", "interface Vlan1", "ip domain-name x", "end"],
     "no read-back is defined for 'ip domain-name x'"),
    # The hand mutation of 2026-10-23: each shape below was taken by a mutant.
    (["configure terminal", "interface range Gi0/1 - 2", "end"],
     "no read-back is defined for 'interface range Gi0/1 - 2'"),
    (["configure terminal", "line vty 0 4", "end"],
     "no read-back is defined for 'line vty 0 4'"),
    (["configure terminal", "vlan 5", " exec-timeout 1 0", "end"],
     "no read-back is defined for 'exec-timeout 1 0' under 'vlan'"),
    (["configure terminal", "ip default-gatewayx 192.0.2.1", "end"],
     "no read-back is defined for 'ip default-gatewayx 192.0.2.1'"),
    (["configure terminal", "hostnamex", "end"], "no read-back is defined for 'hostnamex'"),
    (["configure terminal", "interface Vlan1", " shutdown", "end"],
     "no read-back is defined for 'shutdown' under 'interface Vlan1'"),
])
def test_a_line_with_no_read_back_is_refused_naming_it(lines, words):
    with pytest.raises(ValueError, match=words.replace("(", r"\(").replace(")", r"\)")):
        K.readback_plan(lines)


def test_an_indented_line_before_any_section_is_refused_under_no_section():
    """The first line indented, nothing entered before it (mutation run #20: the starting
    section taken as another's survived)."""
    with pytest.raises(ValueError, match="no read-back is defined for 'ip address dhcp' under "
                                         "'no section'"):
        K.readback_plan([" ip address dhcp"])


def test_an_indented_line_after_a_global_is_a_value_error_under_no_section():
    """A global line leaves every section, so an indented line after it is refused as a
    ValueError, the one exception every caller catches as a refusal (console_ztp,
    oob_onboard), naming no section (mutation run #20: the section a global leaves set to
    None, a crash, and to another's name, survived)."""
    with pytest.raises(Exception) as got:                            # noqa: PT011 - its type
        K.readback_plan(["configure terminal", "hostname s5", " exec-timeout 15 0", "end"])
    assert got.type is ValueError, got.type
    assert str(got.value).startswith("no read-back is defined for 'exec-timeout 15 0' under "
                                     "'no section'"), str(got.value)


def test_a_section_entered_twice_is_read_once_and_two_addressed_interfaces_read_no_mac():
    plan = K.readback_plan(["configure terminal", "interface Vlan1", " ip address 192.0.2.1 "
                            "255.255.255.0", "interface Gi0/2", " ip address 192.0.2.5 "
                            "255.255.255.252", "interface Vlan1", " no shutdown", "end"])
    assert plan["reads"] == ("show running-config interface Vlan1",
                             "show running-config interface Gi0/2")
    assert plan["mac_read"] == ""


def test_a_global_typed_twice_is_one_key_in_the_include():
    plan = K.readback_plan(["configure terminal", "hostname a", "hostname b", "end"])
    assert plan["reads"] == ("show running-config | include ^hostname",)


# ── The comparison ────────────────────────────────────────────────────────────────────────

def test_a_device_that_took_every_line_matches_and_its_mac_is_read():
    v = K.readback_verdict(PLAN, answers())
    assert v == {"ok": True, "differs": [], "mac": "0c:00:6c:e9:80:0a",
                 "mac_why": f"the MAC in use, from {FIXTURE_MAC}"}


def test_ios_printing_the_default_access_vlan_also_matches():
    config = with_lines("interface GigabitEthernet0/1",
                        [" switchport access vlan 1", " switchport mode access"])
    assert K.compare_readback(PLAN, answers(config)) == []


def _differs(config=None, **over):
    return K.compare_readback(PLAN, answers(config, **over))


@pytest.mark.parametrize("body,typed,found", [
    ([" ip address dhcp"], "ip address 192.0.2.14 255.255.255.252", ("ip address dhcp",)),
    ([" ip address 192.0.2.15 255.255.255.252"], "ip address 192.0.2.14 255.255.255.252",
     ("ip address 192.0.2.15 255.255.255.252",)),
    ([], "ip address 192.0.2.14 255.255.255.252", ()),
    ([" ip address 192.0.2.14 255.255.255.252", " ip address 192.0.2.1 255.255.255.0 "
      "secondary"], "ip address 192.0.2.14 255.255.255.252",
     ("ip address 192.0.2.14 255.255.255.252", "ip address 192.0.2.1 255.255.255.0 secondary")),
    ([" ip address 192.0.2.14 255.255.255.252", " no ip address"],
     "ip address 192.0.2.14 255.255.255.252", ("no ip address",)),
    ([" ip address 192.0.2.14 255.255.255.252", " shutdown"], "no shutdown", ("shutdown",)),
])
def test_each_kind_of_svi_difference_names_typed_and_read(body, typed, found):
    got = _differs(with_lines("interface Vlan1", body))
    assert [(d["typed"], d["read"], d["found"]) for d in got] == [(typed, READ_SVI, found)]
    words = ", ".join(repr(x) for x in found) if found else "nothing for it"
    assert got[0]["why"].startswith(f"typed {typed!r}; {READ_SVI!r} shows {words} (it must "
                                    "show ")


def test_no_ip_address_alone_is_two_differences():
    got = _differs(with_lines("interface Vlan1", [" no ip address"]))
    assert [(d["typed"], d["found"]) for d in got] == [
        ("ip address 192.0.2.14 255.255.255.252", ()),
        ("ip address 192.0.2.14 255.255.255.252", ("no ip address",))]


def test_the_why_names_every_acceptable_answer():
    got = _differs(with_lines("interface GigabitEthernet0/1",
                              [" switchport access vlan 2", " switchport mode access"]))
    assert got == [{"typed": "switchport access vlan 1", "read": READ_UPLINK,
                    "found": ("switchport access vlan 2",),
                    "why": f"typed 'switchport access vlan 1'; {READ_UPLINK!r} shows "
                           "'switchport access vlan 2' (it must show 'switchport access vlan "
                           "1' or nothing for it)"}]


@pytest.mark.parametrize("body,typed", [
    ([" switchport mode trunk"], "switchport mode access"),
    ([], "switchport mode access"),
    ([" switchport mode access", " switchport mode access"], "switchport mode access"),
    ([" switchport mode access", " shutdown"], "no shutdown"),
])
def test_each_kind_of_uplink_difference(body, typed):
    got = _differs(with_lines("interface GigabitEthernet0/1", body))
    assert [d["typed"] for d in got] == [typed]


@pytest.mark.parametrize("include,typed", [
    (["hostname Switch", "ip default-gateway 192.0.2.13", ROUTE], "hostname s5"),
    (["ip default-gateway 192.0.2.13", ROUTE], "hostname s5"),
    (["hostname s5", ROUTE], "ip default-gateway 192.0.2.13"),
    (["hostname s5", "ip default-gateway 192.0.2.1", ROUTE], "ip default-gateway 192.0.2.13"),
    (["hostname s5", "hostname s5", "ip default-gateway 192.0.2.13", ROUTE], "hostname s5"),
    # The route (C1606): absent, to another next hop, or beside another static route (the read
    # shows every `ip route` line, and only the typed one may be there).
    (["hostname s5", "ip default-gateway 192.0.2.13"], ROUTE),
    (["hostname s5", "ip default-gateway 192.0.2.13", "ip route 0.0.0.0 0.0.0.0 192.0.2.1"],
     ROUTE),
    (["hostname s5", "ip default-gateway 192.0.2.13", ROUTE, "ip route 198.51.100.0 "
      "255.255.255.0 192.0.2.13"], ROUTE),
])
def test_each_kind_of_global_difference(include, typed):
    text = f"{READ_GLOBAL}\r\n" + "".join(f"{x}\r\n" for x in include) + "s5#"
    got = _differs(**{READ_GLOBAL.replace(" ", "_"): text.replace("\r\n", "\n")})
    assert [d["typed"] for d in got] == [typed]


@pytest.mark.parametrize("body", [[" exec-timeout 0 0"], [], [" exec-timeout 15 0",
                                                             " exec-timeout 10 0"]])
def test_the_console_timeout_differences(body):
    got = _differs(with_lines("line con 0", body))
    assert [d["typed"] for d in got] == ["exec-timeout 15 0"]


def test_a_missing_section_fails_every_setting_under_it_naming_the_count():
    config = running(LINES)
    del config["sections"]["interface Vlan1"]
    got = _differs(config)
    assert [(d["typed"], d["found"]) for d in got] == [
        ("ip address 192.0.2.14 255.255.255.252", None),
        ("ip address 192.0.2.14 255.255.255.252", None), ("no shutdown", None)]
    assert got[0]["why"] == (f"typed 'ip address 192.0.2.14 255.255.255.252'; {READ_SVI!r} "
                             "shows 'interface Vlan1' 0 times (it must show it once)")


def test_a_section_shown_twice_is_a_difference():
    text = (f"{READ_SVI}\ninterface Vlan1\n ip address 192.0.2.14 255.255.255.252\n"
            "interface Vlan1\nend\ns5#")
    got = _differs(**{READ_SVI.replace(" ", "_"): text})
    assert got and all("shows 'interface Vlan1' 2 times" in d["why"] for d in got)


def test_a_read_that_answered_nothing_is_read_and_shows_no_section():
    """An empty answer was read (it is not "not read"): its section is shown 0 times (the hand
    mutation of 2026-10-23: an empty answer taken as not read survived)."""
    got = _differs(**{READ_SVI.replace(" ", "_"): ""})
    assert got and all(d["why"].endswith("shows 'interface Vlan1' 0 times (it must show it "
                                         "once)") for d in got)


def test_a_setting_s_words_are_whole_words():
    """A line beginning with the key's words run on is another setting (the hand mutation of
    2026-10-23: the key matched without its following space survived)."""
    config = with_lines("interface Vlan1", [" ip address 192.0.2.14 255.255.255.252",
                                            " ip addressing x", " shutdownable y"])
    assert _differs(config) == []


def test_a_read_that_did_not_happen_is_a_difference():
    got = K.compare_readback(PLAN, {k: v for k, v in answers().items() if k != READ_GLOBAL})
    assert [d["why"] for d in got] == [
        f"typed 'hostname s5'; {READ_GLOBAL!r} was not read",
        f"typed 'ip default-gateway 192.0.2.13'; {READ_GLOBAL!r} was not read",
        f"typed {ROUTE!r}; {READ_GLOBAL!r} was not read"]


def test_a_read_that_did_not_happen_names_typed_read_and_no_found_in_the_verdict():
    """`readback_verdict`'s differences carry `compare_readback`'s documented shape whole, a
    read that did not happen too (`found` None: no read shows anything); console_ztp's record
    takes each difference's `typed` and `read` (mutation run #20: each key renamed in this
    branch survived)."""
    v = K.readback_verdict(PLAN, {k: v for k, v in answers().items() if k != READ_GLOBAL})
    assert v["differs"] == [
        {"typed": "hostname s5", "read": READ_GLOBAL, "found": None,
         "why": f"typed 'hostname s5'; {READ_GLOBAL!r} was not read"},
        {"typed": "ip default-gateway 192.0.2.13", "read": READ_GLOBAL, "found": None,
         "why": f"typed 'ip default-gateway 192.0.2.13'; {READ_GLOBAL!r} was not read"},
        {"typed": ROUTE, "read": READ_GLOBAL, "found": None,
         "why": f"typed {ROUTE!r}; {READ_GLOBAL!r} was not read"}]


def test_the_echo_is_never_read_as_the_answer():
    """The global read's echo names `hostname` and `ip default-gateway` itself: read as an
    answer it would count twice."""
    assert K.answer_lines("show x", "show x\na\nb\ns5#") == ["a", "b"]
    assert K.answer_lines("show x", "\nshow x\na\ns5#") == ["", "a"]
    assert K.answer_lines("show x", "a\nshow x\ns5#") == ["a", "show x"], "only a first line"
    assert K.answer_lines("show x", "show x  \r\nb  \ns5#") == ["b"], "trailing space dropped"


def test_the_last_line_is_the_prompt_and_is_never_read():
    text = f"{READ_GLOBAL}\nhostname s5\nip default-gateway 192.0.2.13\n{ROUTE}"
    got = _differs(**{READ_GLOBAL.replace(" ", "_"): text})
    assert [d["typed"] for d in got] == [ROUTE]


def test_a_section_s_body_ends_at_its_first_unindented_line():
    lines = ["interface Vlan1", " ip address a b", "!", " shutdown", "interface Vlan2"]
    assert K.section_body(lines, "interface Vlan1") == (["ip address a b"], 1)
    assert K.section_body(lines, "interface Vlan9") == (None, 0)
    assert K.section_body([" interface Vlan1"], "interface Vlan1") == (None, 0), \
        "an indented line is never a header"
    assert K.section_body(["interface Vlan1", " ip address a b", "interface Vlan2",
                           " shutdown"], "interface Vlan1") == (["ip address a b"], 1), \
        "the next section's header ends it, not only a `!`"


@pytest.mark.parametrize("line,header,same", [
    ("interface GigabitEthernet0/1", "interface Gi0/1", True),
    ("interface Gi0/1", "interface GigabitEthernet0/1", True),
    ("interface GigabitEthernet0/2", "interface Gi0/1", False),
    ("interface Vlan1 extra", "interface Vlan1", False),
    ("line con 0", "line con 0", True), ("line vty 0 4", "line con 0", False),
    ("line con 1", "line con 0", False), ("lines con 0", "line con 0", False),
    ("description GigabitEthernet0/1", "interface Gi0/1", False),
])
def test_a_header_is_its_section_by_canonical_name(line, header, same):
    assert K._same_header(line, header) is same                    # noqa: SLF001


# ── The VLAN, read where the switch keeps it (C1646) ──────────────────────────────────────

def test_a_vlan_the_switch_keeps_only_in_its_database_matches():
    """A VTP-server switch prints no `vlan` line in its running configuration (the fake's
    `running` prints none); the VLAN's own read shows it, so the read-back matches."""
    config = running(LINES)
    assert not any(g.startswith("vlan") for g in config["globals"]), "floor"
    assert "VLAN Name" in answers(config)[READ_VLAN], "floor: the real capture answers"
    assert K.compare_readback(PLAN, answers(config)) == []


def test_a_vlan_absent_from_the_database_is_a_difference_naming_ios_s_line():
    config = dict(running(LINES), vlans=[])
    got = K.compare_readback(PLAN, answers(config))
    assert got == [{"typed": "vlan 1", "read": READ_VLAN,
                    "found": ("VLAN id 1 not found in current VLAN database",),
                    "why": "typed 'vlan 1'; 'show vlan id 1' shows VLAN 1 is not in the "
                           "device's VLAN database (it must show VLAN 1 in the VLAN database)"}]


@pytest.mark.parametrize("answer,why", [
    ("show vlan id 1\r\n                 ^\r\n% Invalid input detected at '^' marker.\r\ns5#",
     "the answer has no VLAN table ('^')"),
    ("show vlan id 1\r\ns5#", "the answer is empty"),
], ids=["refused", "empty"])
def test_an_unreadable_vlan_read_is_a_difference_with_nothing_found(answer, why):
    got = K.compare_readback(PLAN, answers(show_vlan_id_1=answer))
    assert [(d["typed"], d["found"]) for d in got] == [("vlan 1", None)], got
    assert why in got[0]["why"], got[0]["why"]


@pytest.mark.parametrize("vlan", ["0", "4095", "01", "abc", "10,20", "-1"])
def test_a_vlan_id_of_the_wrong_shape_is_refused_before_any_read_is_built(vlan):
    with pytest.raises(ValueError, match="is not an integer from 1 to 4094"):
        K.readback_plan(["configure terminal", f"vlan {vlan}", "end"])


def test_the_highest_vlan_is_read():
    plan = K.readback_plan(["configure terminal", "vlan 4094", "end"])
    assert plan["reads"] == ("show vlan id 4094",)


# ── The MAC in use ────────────────────────────────────────────────────────────────────────

def test_an_unreadable_mac_fails_the_read_back_saying_so():
    over = {READ_MAC.replace(" ", "_"): f"{READ_MAC}\n% Invalid input\ns5#"}
    v = K.readback_verdict(PLAN, answers(**over))
    assert v["ok"] is False and v["differs"] == [] and v["mac"] is None
    assert v["mac_why"] == ("the interface's read shows 0 'Hardware is ..., address is' lines "
                            "(it must show one), so the MAC in use is not known")


def test_a_mac_read_that_did_not_happen_fails_it():
    got = {k: v for k, v in answers().items() if k != READ_MAC}
    v = K.readback_verdict(PLAN, got)
    assert (v["ok"], v["mac"], v["mac_why"]) == (False, None, f"{READ_MAC!r} was not read")


def test_a_difference_fails_it_with_the_mac_still_read():
    v = K.readback_verdict(PLAN, answers(with_lines("interface Vlan1", [])))
    assert v["ok"] is False and v["mac"] == "0c:00:6c:e9:80:0a" and len(v["differs"]) == 1


def test_a_plan_with_no_mac_read_is_ok_without_one():
    plan = dict(PLAN, mac_read="")
    v = K.readback_verdict(plan, answers())
    assert v == {"ok": True, "differs": [], "mac": None,
                 "mac_why": "no interface was given an address, so no MAC is read"}


@pytest.mark.parametrize("text,mac", [
    ("  Hardware is Ethernet SVI, address is 0C00.0875.8001 (bia 0c00.0875.8001)",
     "0c:00:08:75:80:01"),
    ("Hardware is iGbE, address is 5254.0012.3456 (bia 5254.0012.3456)", "52:54:00:12:34:56"),
])
def test_the_mac_is_read_from_its_one_hardware_line(text, mac):
    assert K.mac_in(f"x\n{text}\ny")[0] == mac


@pytest.mark.parametrize("text", [
    "Hardware is Ethernet SVI", "address is 0c00.0875.8001",
    "  Hardware is Ethernet SVI, address is 0c00.0875.80 (bia x)",
    "Hardware is A, address is 0c00.0875.8001\nHardware is B, address is 0c00.0875.8002",
    "x Hardware is Ethernet SVI, address is 0c00.0875.8001",
])
def test_no_single_hardware_line_is_no_mac(text):
    assert K.mac_in(text)[0] is None


# ── The copy (C1594) ──────────────────────────────────────────────────────────────────────

def test_the_copy_line_is_exactly_ios_s():
    assert K.copy_line("192.0.2.10", "s5.cfg") == "copy tftp://192.0.2.10/s5.cfg running-config"
    assert K.copy_steps("x") == [[P.PRIV_EXEC, "x"], [P.COPY_DESTINATION, ""]]


@pytest.mark.parametrize("server,why", [
    ("2001:db8::10", "the config server 2001:db8::10 is IPv6: out-of-band ZTP reserves and "
                     "serves IPv4 (DHCPv4) addresses only"),
    ("[2001:db8::10]", "is IPv6"),
    ("server.example", "the config server 'server.example' is not an IPv4 address"),
    ("", "the config server '' is not an IPv4 address"),
    (None, "the config server None is not an IPv4 address"),
    ("192.0.2.300", "is not an IPv4 address"),
])
def test_a_server_that_is_not_ipv4_is_refused_by_name(server, why):
    with pytest.raises(ValueError, match=why.replace("(", r"\(").replace(")", r"\)")
                       .replace("[", r"\[").replace(".", r"\.")):
        K.copy_line(server, "s5.cfg")


@pytest.mark.parametrize("name", ["", None, "a/b.cfg", "../s5.cfg", "-x.cfg", "s5 .cfg",
                                  "s5.cfg running-config", "a" * 129])
def test_a_boot_file_that_is_not_a_file_name_is_refused(name):
    with pytest.raises(ValueError, match="is not a file name"):
        K.copy_line("192.0.2.10", name)


def test_a_boot_file_up_to_its_length_is_taken():
    assert K.copy_line("192.0.2.10", "a" * 128).endswith("/" + "a" * 128 + " running-config")


def _transfer(**kw) -> str:
    return copy_answers("copy tftp://192.0.2.10/s5.cfg running-config", "s5#", **kw)[1].decode()


def test_a_copy_that_moved_bytes_is_verified():
    assert K.verify_copy(_transfer(size=1203), SWITCH) == {
        "ok": True, "bytes": 1203, "refused": "", "why": "the copy printed '[OK - 1203 bytes]'"}


def test_the_key_generation_s_lines_in_the_copy_are_not_refusals():
    """The bootstrap generates the SSH key as it is applied (measured 39.5 s on vIOS-L2, C712):
    IOS's informational `%` lines then are messages, never a refusal."""
    keys = ("The name for the keys will be: s5.example.net\r\n% The key modulus size is 2048 "
            "bits\r\n% Generating 2048 bit RSA keys, keys will be non-exportable...\r\n[OK] "
            "(elapsed time was 39 seconds)\r\n")
    text = _transfer().replace("1203 bytes copied", keys + "1203 bytes copied")
    assert K.verify_copy(text, SWITCH)["ok"] is True


@pytest.mark.parametrize("size,why", [
    (0, "the copy printed '[OK - 0 bytes]': it must move more than 0 bytes"),
])
def test_a_copy_of_nothing_fails(size, why):
    v = K.verify_copy(_transfer(size=size), SWITCH)
    assert v == {"ok": False, "bytes": 0, "refused": "", "why": why}


def test_a_copy_of_one_byte_is_more_than_nothing():
    assert K.verify_copy(_transfer(size=1), SWITCH)["ok"] is True


def test_an_error_fails_it_naming_ios_s_words():
    err = "%Error opening tftp://192.0.2.10/s5.cfg (Timed out)"
    v = K.verify_copy(_transfer(transfer="Accessing tftp://192.0.2.10/s5.cfg...\r\n"
                                          f"{err}\r\n"), SWITCH)
    assert v == {"ok": False, "bytes": None, "refused": err,
                 "why": f"the copy's answer holds a refusal: {err!r} (after 'Accessing "
                        "tftp://192.0.2.10/s5.cfg...')"}


def test_a_refusal_inside_the_copied_file_fails_it_even_after_ok():
    text = _transfer().replace("[OK - 1203 bytes]", "[OK - 1203 bytes]\r\nip foo\r\n    ^\r\n"
                               "% Invalid input detected at '^' marker.")
    v = K.verify_copy(text, SWITCH)
    assert v["ok"] is False and v["refused"] == "% Invalid input detected at '^' marker."
    assert v["why"].endswith("(after 'ip foo')")


@pytest.mark.parametrize("text,count", [
    ("Accessing tftp://192.0.2.10/s5.cfg...\r\ns5#", 0),
    ("[OK - 5 bytes]\r\n[OK - 5 bytes]\r\ns5#", 2),
    ("[OK - 5 bytes] trailing\r\ns5#", 0),
    ("[OK - -5 bytes]\r\ns5#", 0),
    ("[OK]\r\ns5#", 0),
])
def test_anything_but_one_ok_line_fails_it(text, count):
    v = K.verify_copy(text, SWITCH)
    assert v["ok"] is False and v["bytes"] is None and v["refused"] == ""
    assert v["why"].endswith(f"it must print one '[OK - N bytes]' line, and printed {count}")


TARGET = {"state": "read", "server": "192.0.2.10", "boot_file": "s5.cfg"}


def test_the_builder_copies_only_for_a_static_profile_with_a_read_onboarding():
    """`console_ztp.build_kickstart`, the one builder (the hand mutation of 2026-10-23: a copy
    for any read onboarding survived; the preview refuses that pairing before a run)."""
    from modules.nsot import console_ztp as Z
    built = Z.build_kickstart(SWITCH, PARAMS, TARGET)
    assert built["copy"] == "copy tftp://192.0.2.10/s5.cfg running-config"
    assert built["lines"] == LINES and built["readback"] == PLAN
    assert built["program"]["copy"] == [[P.PRIV_EXEC, built["copy"] + "\r"],
                                        [P.COPY_DESTINATION, "\r"]]
    router = Z.build_kickstart(ROUTER, {"hostname": "r9", "interface": "Gi1"}, TARGET)
    assert router["copy"] == "" and router["program"]["copy"] == []
    assert Z.build_kickstart(SWITCH, PARAMS, dict(TARGET, state="absent"))["copy"] == ""
    assert Z.build_kickstart(SWITCH, PARAMS, None)["copy"] == ""


class _Bound:
    """A console whose next read-back read ends at the run's bound (no answer, no refusal)."""
    values = {}
    attach_state = "user_exec"

    class session:                                                   # noqa: N801
        refused = None

    def then(self, steps, final, step_timeout_s=None):
        from modules.nsot.console_transport import RunResult
        return RunResult(outcome="bound", reason="the run's bound passed", state="waiting",
                         attach_state=None, sent=b"", bytes_written=0, transcript="")

    def sent(self):
        return b""

    def bytes_written(self):
        return 0

    def transcript(self):
        return ""


def test_a_read_back_read_that_ends_any_way_but_done_stops_the_run():
    """The hand mutation of 2026-10-23: only an aborted read stopping it survived; a read that
    ended at the run's bound must stop it too, with that outcome, never read on."""
    from modules.nsot import console_ztp as Z
    program = Z.build_kickstart(SWITCH, PARAMS, TARGET)["program"]
    rec = {}
    assert Z._readback(_Bound(), program, rec) is False          # noqa: SLF001
    assert rec["outcome"] == "bound" and rec["reason"] == "read-back: the run's bound passed"
    assert "readback_differs" not in rec


class _Answers(_Bound):
    """A console whose every read-back read ends at the prompt, answering from *config*
    (`running`'s) as IOS prints it."""

    def __init__(self, config):
        self.config, self.last = config, ""

    def then(self, steps, final, step_timeout_s=None):
        from modules.nsot.console_transport import RunResult
        self.last = steps[0][1].rstrip("\r\n")
        return RunResult(outcome="done", reason="", state="privileged", attach_state=None,
                         sent=b"", bytes_written=0, transcript="")

    def output(self):
        return read_answer(self.last, self.config, "s5#").decode()


def test_a_missing_section_s_differences_reach_the_record_by_typed_read_and_why():
    """console_ztp's record takes each difference's `typed`, `read` and `why`: a section the
    read shows 0 times reaches it whole, every setting under it (mutation run #20: `read`
    renamed in this branch survived)."""
    from modules.nsot import console_ztp as Z
    config = running(LINES)
    del config["sections"]["interface Vlan1"]
    program = Z.build_kickstart(SWITCH, PARAMS, TARGET)["program"]
    rec = {}
    assert Z._readback(_Answers(config), program, rec) is False   # noqa: SLF001
    why = f"{READ_SVI!r} shows 'interface Vlan1' 0 times (it must show it once)"
    assert rec["readback_differs"] == [
        {"typed": "ip address 192.0.2.14 255.255.255.252", "read": READ_SVI,
         "why": f"typed 'ip address 192.0.2.14 255.255.255.252'; {why}"},
        {"typed": "ip address 192.0.2.14 255.255.255.252", "read": READ_SVI,
         "why": f"typed 'ip address 192.0.2.14 255.255.255.252'; {why}"},
        {"typed": "no shutdown", "read": READ_SVI, "why": f"typed 'no shutdown'; {why}"}]
    assert rec["outcome"] == "readback_differs"


def test_c1618_a_vlan_read_back_says_the_device_s_answer_never_its_own_echo():
    """A `vlan N` line is read back by `show vlan id N` (C1646), not a running-config read, so
    the echo `compare_readback` strips is no longer inert: left in, an answer with no VLAN
    table was explained by quoting the read itself (C1618: the invariant an accepted mutation
    equivalent rested on, broken by C1646)."""
    plan = K.readback_plan(["vlan 10"])
    read = plan["reads"][0]
    assert read == "show vlan id 10"
    got = K.compare_readback(plan, {read: f"{read}\r\n% Invalid input detected at '^' "
                                          "marker.\r\n\r\nsw1#"})
    assert len(got) == 1 and got[0]["found"] is None, got
    assert "% Invalid input detected" in got[0]["why"], got
    assert f"({read!r})" not in got[0]["why"], got


def test_the_why_shows_the_copy_s_last_three_lines():
    v = K.verify_copy("a\r\nb\r\n\r\nc\r\nd\r\n", SWITCH)
    assert v["why"].startswith("the copy answered 'b / c / d': ")
    assert K.verify_copy("", SWITCH)["why"].startswith("the copy answered 'nothing': ")
