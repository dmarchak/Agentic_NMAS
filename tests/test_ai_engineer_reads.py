"""The AI reads as a senior engineer using Mercury (the operator's change of approach, 2026-11-14;
C3661, C3663; `modules/ai/router_reads.py` `COMMAND_OPS` and `command_refusal`,
`modules/nsot/reads.py` `ai_reads_as`, `modules/ai/fixit_reads.py` `FAMILY`,
`modules/ai/missing.py`), on tests/test_ai_router_reads.py's world: three networks' settings, a
credential store and an inventory in this test's own folder, the reads engine's session seams
faked (`connection.with_temp_connection`, Show commands' own, and
`connection.with_plain_connection`, the read-only account's); no device, no provider.

- **Whom the reads sign in as** is one answer (`reads.ai_reads_as`): by default Mercury's
  account, exactly as Show commands signs in (the inventory's login, its session path), with no
  read-only account needed at the check; under the read-only choice the device's read-only
  account, refused by name without it; a hand-edited value reads as the read-only account. Each
  read records whom it signed in as.
- **The setting** is offered on Settings › AI only while every device holds the read-only
  account with a passed probe, and its Save refuses otherwise, naming the devices.
- **A read is any command Mercury's allowlist holds whole**, each address of the network and
  each interface one the golden holds (IPv4 beside IPv6); a configuration form is
  `show_config`'s alone, under the configuration class; what Mercury leaves out is refused with
  its reason; `show telemetry internal connection` is on the allowlist.
- **Mercury's own reads** (intent, golden, neighbours, history, logs, metrics) are of a device in
  scope, the golden under the configuration class.
- **A missing capability** (a read Mercury lacks, a gap) is recorded for review and listed on
  History; a read refused for its scope is not one.
- **An err-disabled port's reads** (C3797): `show interfaces status err-disabled`, `show
  errdisable recovery` and `show port-security interface <if>` are the AI's and a person's
  Show commands' both, held to the scope and the golden, each answering with its capture.
"""
import os

import pytest

from modules import credentials, readonly_commands
from modules.ai import read_loop as RL
from modules.ai import router_reads as R
from tests.test_ai_router_reads import (  # noqa: F401 (the fixture)
    GOLDENS, INTENTS, NETWORK, RO_PW, _account, _reads_as_read_only, _state_on, lab, scope)

DEPLOY_PW = "Deploy-Pass-5531"


def ask(op, device="r3", **args):
    return {"op": op, "args": dict({"device": device}, **args), "why": "to see",
            "hypothesis": "it is down"}


def judged(*requests, **over):
    from modules.ai import fixit_reads as FR
    return RL.check(FR.FAMILY, list(requests), network=NETWORK, scope=scope(**over))


# ── Whom the reads sign in as (C3661) ─────────────────────────────────────────────────────────

def test_by_default_the_reads_sign_in_as_mercurys_account_as_show_commands_does(lab):
    """No read-only account anywhere: r3 is allowed at the check, and the engine signs it in
    through Show commands' own session (`with_temp_connection`, the inventory's login), never
    the read-only account's, recording whom it signed in as."""
    from modules.nsot import reads

    assert reads.ai_reads_as() == "mercury"
    sc = scope()
    assert sc["reads_as"] == "mercury" and sc["devices"]["r3"]["read_account"] is False
    got = R.match("show interfaces GigabitEthernet4", "r3", sc, network=NETWORK)
    assert got["verdict"] == "refused" and "device state class is off" in got["reason"]
    _state_on()
    assert R.match("show interfaces GigabitEthernet4", "r3", scope(),
                   network=NETWORK)["verdict"] == "allowed"
    answer = R.run("show", {"device": "r3", "words": "interfaces GigabitEthernet4"},
                   ["show interfaces GigabitEthernet4"], scope())
    assert lab.deploy == ["r3"] and lab.signed == [], "Show commands' path, never the plain one"
    # The inventory row names no login here, so the name is empty and its source the inventory.
    assert answer.signed_in_as == {"username": "", "source": "mercury-account:the inventory"}
    (record,) = reads.runs(NETWORK)["runs"]
    assert record["by"] == "ai_analysis" and record["signs_in_as"] == "mercury"
    assert record["results"]["r3"]["signed_in_as"]["source"].startswith("mercury-account:")
    assert reads.actor_words(record).endswith("as Mercury's account")
    assert DEPLOY_PW not in repr(record)


def test_under_the_read_only_choice_the_reads_sign_in_as_the_read_only_account(lab):
    from modules.nsot import reads

    _reads_as_read_only()
    _account()
    assert reads.ai_reads_as() == "read_only" and scope()["reads_as"] == "read_only"
    R.run("show", {"device": "r3", "words": "interfaces GigabitEthernet4"},
          ["show interfaces GigabitEthernet4"], scope())
    assert lab.signed == [{"host": "r3", "username": "mercury-ro", "password": RO_PW}]
    assert lab.deploy == []
    (record,) = reads.runs(NETWORK)["runs"]
    assert record["signs_in_as"] == "read_only"
    assert reads.actor_words(record).endswith("as the read-only account")


def test_a_hand_edited_value_reads_as_the_read_only_account_the_narrower(lab, monkeypatch):
    from modules.nsot import reads

    monkeypatch.setattr("modules.settings_schema.get_setting",
                        lambda key, default=None: "anything" if key == reads.AI_READS_AS_KEY
                        else default)
    assert reads.ai_reads_as() == "read_only"

    def broken(key, default=None):
        raise OSError("unreadable")

    monkeypatch.setattr("modules.settings_schema.get_setting", broken)
    assert reads.ai_reads_as() == "read_only"


def test_a_scope_built_without_the_answer_asks_the_read_only_account():
    """The closed side: a scope that names no `reads_as` (a hand-built one, a caller from before
    C3661) is read as the read-only choice, so a device without the account is refused."""
    sc = {"network": NETWORK, "devices": {"r3": {"read_account": False,
                                                 "read_account_why": "none set"}}}
    assert R._device_named("r3", sc) == "no read-only account for r3: none set"
    assert R._device_named("r3", dict(sc, reads_as="mercury")) == ""
    assert R._device_named("r3", dict(sc, reads_as="read_only")).startswith(
        "no read-only account for r3")


def test_the_telemetry_connections_read_is_ios_xe_s_alone(lab):
    """`show telemetry internal connection` is IOS-XE 17's form: on IOS (s1) it is another
    platform's form, refused by name and never asked (the review of 2026-11-14)."""
    _state_on()
    (xe,) = judged(ask("show", words="telemetry internal connection"))
    assert xe["verdict"] == "allowed"
    (ios,) = judged(ask("show", device="s1", words="telemetry internal connection"))
    assert ios["verdict"] == "refused" and ios["requests"] == []
    assert "s1's platform is cisco_ios, and this form is cisco_iosxe's" in ios["reason"]


def test_a_record_from_before_names_the_read_only_account():
    from modules.nsot import reads
    assert reads.actor_words({"by": "ai_analysis", "actor": "a"}).endswith(
        "as the read-only account")


def test_a_persons_read_is_unchanged_by_the_setting(lab):
    from modules.nsot import reads

    _reads_as_read_only()
    _account()
    rec = reads.run(NETWORK, ["r3"], ["show version"], "admin@example.invalid", by="person")
    assert lab.deploy == ["r3"] and lab.signed == []
    assert "signed_in_as" not in rec["results"]["r3"] and "signs_in_as" not in rec


# ── The setting on Settings › AI (C3661) ──────────────────────────────────────────────────────

def _coverage(*rows, errors=None):
    return {"devices": [dict({"network": NETWORK}, **r) for r in rows],
            "networks": {"n": {"name": NETWORK, "error": errors or ""}}}


def test_the_choice_is_refused_naming_each_device_that_does_not_hold_it_and_pass():
    from modules.nsot import read_account as RA

    value = _coverage({"device": "r3", "state": "holds", "probe": {"result": "PASS"}},
                      {"device": "r7", "state": "holds", "probe": {"result": "FAIL"}},
                      {"device": "s1", "state": "not_yet", "probe": None},
                      {"device": "r6", "state": "holds", "probe": None})
    why = RA.reads_as_refusal(value)
    assert why.startswith("the read-only account is offered only when every device holds it "
                          "and its probe passed, and 3 do not: ")
    assert f"{NETWORK} r7: its newest probe was FAIL" in why
    assert f"{NETWORK} s1: not yet" in why and f"{NETWORK} r6: its newest probe has not run" \
        in why and "r3" not in why
    assert RA.reads_as_refusal(_coverage(
        {"device": "r3", "state": "holds", "probe": {"result": "PASS"}})) == ""
    assert "could not be read" in RA.reads_as_refusal(_coverage(
        {"device": "r3", "state": "holds", "probe": {"result": "PASS"}}, errors="git failed"))
    assert "names none" in RA.reads_as_refusal({"devices": [], "networks": {}})


def test_the_card_offers_it_only_when_ready_and_its_save_refuses_otherwise(lab, monkeypatch):
    from modules import installation_settings as I
    from modules.nsot import read_account as RA
    from modules.settings_schema import DEFAULTS, get_setting

    assert DEFAULTS["ai_device_reads_as"] == "mercury"
    not_ready = _coverage({"device": "r7", "state": "holds", "probe": {"result": "FAIL"}})
    monkeypatch.setattr(RA, "held", lambda: {"value": not_ready, "at": "", "why": ""})
    monkeypatch.setattr(RA, "read_coverage", lambda previous=None: not_ready)
    card = I.card("fixit")
    (f,) = [f for f in card["fields"] if f["key"] == "ai_device_reads_as"]
    assert f["choices"] == ("mercury",)
    assert "Not offered now: Branch r7: its newest probe was FAIL" in f["note"]
    loaded = card["loaded"]
    form = {k: loaded[k] for k in loaded}
    form["ai_device_reads_as"] = "read_only"
    with pytest.raises(I.Refused) as e:
        I.save_card("fixit", form, "op@example.com", "access", loaded=loaded)
    assert str(e.value).startswith("AI device reads sign in as stays Mercury's account: the "
                                   "read-only account is offered only when every device holds")
    assert "Branch r7: its newest probe was FAIL" in str(e.value)
    assert get_setting("ai_device_reads_as") == "mercury"
    ready = _coverage({"device": "r7", "state": "holds", "probe": {"result": "PASS"}})
    monkeypatch.setattr(RA, "held", lambda: {"value": ready, "at": "", "why": ""})
    monkeypatch.setattr(RA, "read_coverage", lambda previous=None: ready)
    (f,) = [f for f in I.card("fixit")["fields"] if f["key"] == "ai_device_reads_as"]
    assert f["choices"] == ("mercury", "read_only") and "Not offered" not in f["note"]
    got = I.save_card("fixit", form, "op@example.com", "access", loaded=loaded)
    assert got["ok"] and got["written"] == ["ai_device_reads_as"]
    assert get_setting("ai_device_reads_as") == "read_only"
    assert got["change_words"] == ["AI device reads sign in as Mercury's account → The "
                                   "read-only account (hardened)"]


# ── Any read Mercury's allowlist holds (C3661) ────────────────────────────────────────────────

def test_the_allowlist_holds_the_telemetry_connections_read():
    assert readonly_commands.refusal("show telemetry internal connection") == ""


@pytest.mark.parametrize("request_,sent", [
    (ask("show", words="interfaces GigabitEthernet4"), "show interfaces GigabitEthernet4"),
    (ask("show", words="interfaces Gi4"), "show interfaces Gi4"),
    (ask("show", words="telemetry internal connection"), "show telemetry internal connection"),
    (ask("show", words="ip route 192.0.2.6"), "show ip route 192.0.2.6"),
    (ask("show", words="ipv6 route 2001:db8::6"), "show ipv6 route 2001:db8::6"),
    (ask("show", words="ip route 192.0.2.4 255.255.255.252"),
     "show ip route 192.0.2.4 255.255.255.252"),
    (ask("show", words="ip bgp summary | include 192.0.2"),
     "show ip bgp summary | include 192.0.2"),
    (ask("show", words="ip ospf neighbor"), "show ip ospf neighbor"),
    (ask("ping", words="192.0.2.6"), "ping 192.0.2.6"),
    (ask("ping", words="ipv6 2001:db8::6"), "ping ipv6 2001:db8::6"),
    (ask("traceroute", words="2001:db8::6 numeric timeout 2 probe 1 ttl 1 16"),
     "traceroute 2001:db8::6 numeric timeout 2 probe 1 ttl 1 16"),
    (ask("traceroute", words="ipv6 2001:db8::6 numeric timeout 2 probe 1 ttl 1 16"),
     "traceroute ipv6 2001:db8::6 numeric timeout 2 probe 1 ttl 1 16"),
    # The families' own forms (the review's decision, 2026-11-14): abbreviated words, a unique
    # prefix of an interface's type, the brief forms of first-hop redundancy.
    (ask("show", words="ip int br"), "show ip int br"),
    (ask("show", words="interfaces Gig4"), "show interfaces Gig4"),
    (ask("show", words="standby brief"), "show standby brief"),
    (ask("show", words="vrrp brief"), "show vrrp brief"),
    (ask("show", words="ip cef 192.0.2.6 detail"), "show ip cef 192.0.2.6 detail"),
    (ask("show", words="bgp ipv6 unicast neighbors 2001:db8::6"),
     "show bgp ipv6 unicast neighbors 2001:db8::6"),
    (ask("show", words="version"), "show version"),
    (ask("show", words="processes cpu sorted"), "show processes cpu sorted"),
    (ask("show", words="ntp associations"), "show ntp associations"),
    (ask("ping", words="192.0.2.6 source GigabitEthernet4"),
     "ping 192.0.2.6 source GigabitEthernet4"),
])
def test_a_read_the_allowlist_holds_whole_runs_as_asked(lab, request_, sent):
    _state_on()
    (got,) = judged(request_)
    assert got["verdict"] == "allowed", got
    assert got["requests"] == [sent]


@pytest.mark.parametrize("request_,said", [
    (ask("show", words="running-config | redirect flash:x"),
     "Mercury's read-only allowlist refuses"),
    (ask("show", words="version\nreload"), "line break or control character"),
    (ask("show", words="clock ; reload"), "a ';' is never part of a read"),
    (ask("show", words="running-config"), "prints the device's configuration: it is "
                                          "show_config's"),
    (ask("show", words="run"), "prints the device's configuration: it is show_config's"),
    (ask("show", words="snmp community"), "left out of the AI's reads on purpose: it prints a "
                                          "secret's position"),
    (ask("show", words="logging"), "left out of the AI's reads on purpose"),
    (ask("show", words="tech-support"), "left out of the AI's reads on purpose"),
    (ask("show_config", words="running-config"), "the configuration class is off"),
    (ask("show", words="ip route 203.0.113.9"), "203.0.113.9 is not an address of Branch"),
    (ask("show", words="ipv6 route 2001:db8:9::9"), "2001:db8:9::9 is not an address of Branch"),
    (ask("show", words="ip route 203.0.113.0/24"), "203.0.113.0/24 is not a prefix of Branch"),
    (ask("show", words="interfaces GigabitEthernet9"), "GigabitEthernet9 is not an interface "
                                                       "r3's golden holds"),
    (ask("show", words="interfaces GigabitEthernet 4"), "write the interface as one word, "
                                                        "`GigabitEthernet4`"),
    (ask("show", words="spanning-tree"), "this form is a switch's"),
    (ask("show", words="telemetry ietf subscription 999 receiver"),
     "subscription 999 is not one r3's intent declares"),
    (ask("ping", words="edge1"), "a ping's target is one address of the network"),
    (ask("traceroute", words="192.0.2.6"), "its worst case is 270 s, over the 40 s an AI "
                                           "traceroute may hold the device"),
    (ask("ping", words="192.0.2.6 repeat 10 timeout 5"), "its worst case is 50 s, over the 40 s "
                                                         "an AI ping"),
    (ask("ping", words="192.0.2.6 repeat 100 timeout 10"), "past the 300 s a read may hold"),
    (ask("show", device="r9", words="version"), "r9 is not a device the incident names"),
    (ask("show", words="version", interface="Gi4"), "show takes no argument 'interface'"),
    (ask("configure", words="terminal"), "is not an operation of the fixit read family"),
    # BLOCKER 1 (Tier 1's review, 2026-11-14): with Mercury's account a show can print a
    # secret's position no left-out list named; the AI's show is a positive list of families.
    (ask("show", words="crypto isakmp key"), "left out of the AI's reads on purpose: it prints "
                                             "keys"),
    (ask("show", words="vtp password"), "left out of the AI's reads on purpose"),
    (ask("show", words="standby"), "is not one of the AI's read families' forms (show "
                                   "standby takes: `show standby brief`)"),
    (ask("show", words="standby GigabitEthernet4"), "is not one of the AI's read families' forms"),
    (ask("show", words="vrrp"), "is not one of the AI's read families' forms"),
    (ask("show", words="glbp"), "is not one of the AI's read families:"),
    (ask("show", words="sdwan running-config"), "is not one of the AI's read families:"),
    # SHOULD 4: configuration fragments under the device state class; a policy-map is a
    # configuration form since C4435, so `show` names show_config's, the configuration class's.
    (ask("show", words="policy-map"), "prints the device's configuration: it is "
                                      "show_config's"),
    (ask("show", words="parser macro"), "is not one of the AI's read families:"),
    (ask("show", words="alias"), "is not one of the AI's read families:"),
    (ask("show", words="event manager policy registered detail"),
     "is not one of the AI's read families:"),
    # SHOULD 3: an interface spelled otherwise resolves by its type to one the golden holds.
    (ask("show", words="interfaces Gig9"), "Gig9 is not an interface r3's golden holds"),
    (ask("show", words="interfaces G9"), "G9 is not an interface r3's golden holds"),
    (ask("show", words="interfaces Gigabit9"), "Gigabit9 is not an interface r3's golden holds"),
    (ask("show", words="interfaces Gig 9"), "write the interface as one word, `Gig9`"),
    (ask("show", words="interfaces Loop9"), "Loop9 is not an interface r3's golden holds"),
    (ask("show", words="interfaces Null0"), "'Null0' is not an interface Mercury can name"),
    (ask("show", words="interfaces Dialer1"), "'Dialer1' is not an interface Mercury can name"),
    (ask("show", words="interfaces nve1"), "'nve1' is not an interface Mercury can name"),
    (ask("show", words="interfaces T1"), "'T1' is not an interface Mercury can name"),
    (ask("ping", words="192.0.2.6 source Gig9"), "its source: Gig9 is not an interface r3's"),
    (ask("ping", words="192.0.2.6 source 203.0.113.9"), "its source: 203.0.113.9 is not an "
                                                         "address of Branch"),
    # NOTE 5: a netmask-shaped address is an address, a mask only right after one.
    (ask("show", words="ip route 128.0.0.0"), "128.0.0.0 is not an address of Branch"),
    (ask("show", words="ip route 255.255.255.0"), "255.255.255.0 is not an address of Branch"),
    (ask("show", words="ip route 192.0.2.4 255.0.255.0"), "'255.0.255.0' is not an IPv4 "
                                                          "netmask"),
])
def test_each_planted_read_is_refused_for_its_own_reason(lab, request_, said):
    _state_on()
    (got,) = judged(request_)
    assert got["verdict"] == "refused" and got["requests"] == [], got
    assert said in got["reason"], got["reason"]


def test_a_switchs_vlan_forms_are_read_of_a_known_switch(lab):
    """NOTE 8 (Tier 1's review): `show spanning-tree vlan 10` and `show mac address-table vlan
    10` are allowed of a device known to be a switch; spanning tree stays refused elsewhere."""
    sc = scope(capabilities={"s1": (True, "declared (a test's own words)"),
                             "r3": (False, "declared")})
    assert R.command_refusal("show spanning-tree vlan 10", "s1", sc) == ""
    assert R.command_refusal("show mac address-table vlan 10", "s1", sc) == ""
    assert "is not a VLAN" in R.command_refusal("show spanning-tree vlan 5000", "s1", sc)
    assert "this form is a switch's" in R.command_refusal("show spanning-tree vlan 10", "r3", sc)


def test_every_read_set_shape_and_runbook_command_is_one_of_the_families(lab):
    """The families' floor: every command the AI read set's shapes send (the device state
    ones) and every command the heal runbooks render, on both dialects, is a read of one of
    the AI's families, but those named here with why."""
    from tests.test_heal_diagnose import every_command

    hv = {"interfaces": [{"name": "GigabitEthernet0/1", "ipv4": "192.0.2.2 255.255.255.0",
                          "ipv6": ["2001:db8::2/64"]}],
          "telemetry": [{"subscription": "101", "settings": []}],
          "routing": {"bgp": {"neighbors": ["neighbor 192.0.2.1 remote-as 65002",
                                            "neighbor 2001:db8::1 remote-as 65002"]}}}
    intents = {"xe": dict(hv, platform="cisco_iosxe"), "ios": dict(hv, platform="cisco_ios")}
    golden = "interface GigabitEthernet0/1\ninterface Loopback0\n"
    sc = R.scope_for(NETWORK, ["xe", "ios"], intents=intents,
                     goldens={"xe": golden, "ios": golden}, ping_traceroute=True,
                     capabilities={h: (True, "measured (a test's own words)")
                                   for h in ("xe", "ios")})
    named = {
        # A configuration form: show_config's, under the configuration class.
        "acl_counters": "prints the device's configuration: it is show_config's",
        "acl_counters6": "prints the device's configuration: it is show_config's",
        # Each dialect's own form, refused on the other: another platform's.
        "telemetry_connection": "this form is cisco_iosxe's",
    }
    devices = {"cisco_iosxe": "xe", "cisco_ios": "ios"}
    seen, refused = 0, {}
    for kind, dialect, command in every_command():
        why = R.command_refusal(command, devices[dialect], sc)
        seen += 1
        if why:
            refused.setdefault(kind, set()).add(why)
    unexplained = {k: w for k, w in refused.items()
                   if k not in named or not all(named[k] in x for x in w)}
    assert unexplained == {}, unexplained
    assert seen >= 70, seen
    args = {"interface": "GigabitEthernet0/1", "address": "192.0.2.1", "peer": "192.0.2.1",
            "mac": "aabb.cc00.0100", "subscription": "101"}
    shapes = 0
    for name, send, _a, _against, cls, _w in R.SHAPES:
        if cls == "configuration":
            continue
        values = dict(args)
        if "6" in name or "ipv6" in send:
            values.update(address="2001:db8::1", peer="2001:db8::1")
        command = send.format(**values)
        host = "ios" if name in ("ipv6_ospf_neighbor",) else "xe"
        assert R.command_refusal(command, host, sc) == "", (name, command)
        shapes += 1
    assert shapes >= 30, shapes


def test_the_egress_mask_withholds_the_planted_secret_lines():
    """Defence in depth under the families (Tier 1's review): the planted outputs' secret
    positions are masked on the way to the model (`redact.redact_egress`)."""
    from modules import redact

    planted = {
        "isakmp": ("Keyring      Hostname/Address                            Preshared Key\n"
                   "default      192.0.2.9                                   Isakmp-Key-7731\n"
                   "default      2001:db8::9                                 Isakmp-Key-7732"),
        "vtp": "VTP Password: Vtp-Secret-5521",
        "hsrp": "  Authentication text, string \"Hsrp-Auth-4410\"",
        "hsrp md5": "  Authentication MD5, key-string \"Hsrp-Md5-4411\"",
        "vrrp": "  Authentication text \"Vrrp-Auth-4412\"",
        "glbp": "  Authentication text, string \"Glbp-Auth-4413\"",
        "pair": "Username: admin    Password: Pair-Pass-6610",
        "preshared": "Preshared key = Psk-Value-9901",
    }
    for label, text in planted.items():
        out = redact.redact_egress(text)
        for secret in ("Isakmp-Key-7731", "Isakmp-Key-7732", "Vtp-Secret-5521", "Hsrp-Auth-4410",
                       "Hsrp-Md5-4411", "Vrrp-Auth-4412", "Glbp-Auth-4413", "Pair-Pass-6610",
                       "Psk-Value-9901"):
            assert secret not in out, (label, out)
    kept = "Internet  192.0.2.6   5   aabb.cc00.0100  ARPA   GigabitEthernet4"
    assert redact.redact_egress(kept) == kept, "an ARP row is no key row"
    assert "admin" in redact.redact_egress(planted["pair"]), "the username stays"


# ── An err-disabled port's reads (the operator, 2026-11-15, C3797) ───────────────────────────
#
# "Add the err-disable reads to its read families (show interfaces status err-disabled, show
# errdisable recovery, show port-security interface <if>), measured first; they're
# Show-command families a person can run too." Each answer below is a capture read through
# Mercury's reads engine on 2026-11-15 (tests/fixtures/errdisable/README.md, its run ids).

ERRDISABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "errdisable")
#: s1's golden here: its uplink, the captured BPDU-guard port (GigabitEthernet1/0) and the
#: captured port-security port (GigabitEthernet0/3, s5's), so each form names a held port.
PORT_GOLDENS = dict(GOLDENS, s1="hostname s1\ninterface GigabitEthernet0/1\n no shutdown\n"
                                "interface GigabitEthernet0/3\n switchport port-security\n"
                                "interface GigabitEthernet1/0\n spanning-tree bpduguard enable\n")


def capture(name: str) -> str:
    with open(os.path.join(ERRDISABLE, name), encoding="utf-8", newline="") as fh:
        return fh.read()


#: (the words the AI asks, the command sent, the capture the device answers with).
ERRDISABLE_READS = [
    ("interfaces status err-disabled", "show interfaces status err-disabled",
     "s2_status_errdisabled.txt"),
    ("interfaces status err-disabled", "show interfaces status err-disabled",
     "s5_status_errdisabled.txt"),
    ("errdisable recovery", "show errdisable recovery", "s1_errdisable_recovery.txt"),
    ("port-security interface GigabitEthernet1/0",
     "show port-security interface GigabitEthernet1/0", "s1_port_security_gi10.txt"),
    ("port-security interface Gi0/3", "show port-security interface Gi0/3",
     "s5_port_security_gi03.txt"),
]


@pytest.mark.parametrize("words,sent,_capture", ERRDISABLE_READS)
def test_an_err_disabled_ports_reads_are_the_ais_and_a_persons(lab, words, sent, _capture):
    """One catalogue, two uses: the AI's check (`read_loop.check` with AI troubleshooting's
    family) allows each form on the incident's switch, its interface one the golden holds, and
    a person's Show commands (`reads_page.check`, the reads engine's person rule) takes the same
    command."""
    from modules import reads_page

    _state_on()
    (got,) = judged(ask("show", device="s1", words=words), goldens=PORT_GOLDENS)
    assert got["verdict"] == "allowed", got
    assert got["requests"] == [sent]
    assert readonly_commands.refusal(sent) == ""
    assert reads_page.check(sent)["ok"] is True, reads_page.check(sent)


@pytest.mark.parametrize("request_,said", [
    (ask("show", device="s9", words="errdisable recovery"),
     "s9 is not a device the incident names"),
    (ask("show", device="s1", words="port-security interface GigabitEthernet1/1"),
     "GigabitEthernet1/1 is not an interface s1's golden holds"),
    (ask("show", device="s1", words="port-security interface Gi9/9"),
     "Gi9/9 is not an interface s1's golden holds"),
    (ask("show", device="s1", words="port-security"),
     "show port-security takes: `show port-security interface {if}`"),
    (ask("show", device="s1", words="errdisable detect"),
     "is not one of the AI's read families"),
])
def test_an_err_disabled_ports_reads_are_held_to_the_scope_and_the_golden(lab, request_, said):
    _state_on()
    (got,) = judged(request_, goldens=PORT_GOLDENS)
    assert got["verdict"] == "refused" and got["requests"] == [], got
    assert said in got["reason"], got["reason"]


@pytest.mark.parametrize("words,sent,capture_", ERRDISABLE_READS)
def test_each_capture_is_what_the_read_returns(lab, monkeypatch, words, sent, capture_):
    """Through the family's executor and THE reads engine (recorded on History › Reads): the
    device answers with the capture and the read returns it byte for byte, s5's empty answer
    (no port err-disabled) an empty read, never a failure."""
    from modules.nsot import reads

    answers = {sent: capture(capture_)}
    monkeypatch.setattr("modules.commands.run_device_command", lambda conn, c: answers[c])
    _state_on()
    sc = scope(goldens=PORT_GOLDENS)
    (got,) = judged(ask("show", device="s1", words=words), goldens=PORT_GOLDENS)
    assert got["requests"] == [sent], got
    answer = R.run("show", {"device": "s1", "words": words}, got["requests"], sc)
    assert answer.answer == capture(capture_)
    (record,) = reads.runs(NETWORK)["runs"]
    assert record["by"] == "ai_analysis"
    assert record["results"]["s1"]["answers"][0]["command"] == sent


def test_show_config_takes_only_a_configuration_form(lab):
    """The configuration class is off on every network (C1720), so this is the operation's own
    comparison, asked whole: a configuration form is show_config's alone, both ways."""
    sc = scope()
    assert R.command_refusal("show running-config", "r3", sc, config=True) == ""
    assert R.command_refusal("show startup-config", "r3", sc, config=True) == ""
    assert "is not a configuration form" in R.command_refusal("show version", "r3", sc,
                                                              config=True)
    assert "it is show_config's" in R.command_refusal("sh run", "r3", sc)
    assert R.command_refusal("show version", "r3", sc) == ""


def test_a_pings_options_need_the_choice_only_under_the_read_only_account(lab):
    _state_on()
    (got,) = judged(ask("ping", words="192.0.2.6 repeat 5"))
    assert got["verdict"] == "allowed", "Mercury's account holds ping's options"
    _reads_as_read_only()
    _account()
    (got,) = judged(ask("ping", words="192.0.2.6 repeat 5"))
    assert got["verdict"] == "refused" and "installation choice" in got["reason"]
    (got,) = judged(ask("ping", words="192.0.2.6 repeat 5"), ping_traceroute=True)
    assert got["verdict"] == "allowed"


def test_the_family_is_the_allowlists_verbs_and_mercurys_own_reads():
    from modules.ai import fixit_reads as FR

    names = [op.name for op in FR.FAMILY.operations]
    assert names == ["show", "show_config", "ping", "traceroute", "intent", "golden",
                     "neighbours", "history", "logs", "metrics", "collector_sessions",
                     "stream_series"]
    assert {FR.FAMILY.transport_of(FR.FAMILY.operation(n)) for n in names[:4]} == {"cli"}
    assert FR.FAMILY.class_of(FR.FAMILY.operation("show_config")) == "configuration"
    assert FR.FAMILY.class_of(FR.FAMILY.operation("golden")) == "configuration"
    assert FR.FAMILY.class_of(FR.FAMILY.operation("show")) == "device_state"
    # No fixed shape is AI troubleshooting's any more; the shapes stay the probe's.
    assert not {"interfaces", "telemetry_brief", "telemetry_connection"} & set(names)
    assert "telemetry_connection" in {op.name for op in FR.SHAPES_FAMILY.operations}
    assert "telemetry_connection" not in {op.name for op in FR.FAMILY_V4.operations}
    assert FR.FAMILY.limit == RL.MAX_READS == 3, "the read budget: three a pass"


def test_mercurys_own_reads_are_of_a_device_in_scope_the_golden_under_its_class(lab):
    _state_on()
    got = judged(ask("intent"), ask("neighbours", device="s1"),
                 ask("history", device="r9")) + judged(ask("golden"))
    assert [g["verdict"] for g in got] == ["allowed", "allowed", "refused", "refused"]
    assert got[0]["requests"] == ["local intent r3"]
    assert "r9 is not a device in this investigation's scope" in got[2]["reason"]
    assert "the configuration class is off" in got[3]["reason"]


def test_mercurys_own_reads_run_through_the_evidence_packs_builders(lab, monkeypatch):
    from modules import evidence_pack as EP
    from modules.ai import fixit_reads as FR

    seen = []
    monkeypatch.setattr(EP, "history_section",
                        lambda ref, host, onset=None: seen.append(("history", ref.name, host))
                        or {"ok": 1})
    monkeypatch.setattr(EP, "logs_section",
                        lambda ref, host, onset, now: seen.append(("logs", host)) or {"ok": 2})
    sc = scope()
    assert FR.run("history", {"device": "r3"}, ["local history r3"], sc) == {"ok": 1}
    assert FR.run("logs", {"device": "s1"}, ["local logs s1"], sc) == {"ok": 2}
    assert seen == [("history", NETWORK, "r3"), ("logs", "s1")]
    got = FR.run("golden", {"device": "r3"}, ["local golden r3"],
                 dict(sc, network=NETWORK))
    assert got["device"] == "r3"


# ── A missing capability (C3663) ──────────────────────────────────────────────────────────────

def test_a_read_mercury_lacks_and_a_gap_are_recorded_for_review_and_listed(lab):
    from modules import history_sources as HS
    from modules.ai import missing

    _state_on()
    records = judged(ask("show", words="running-config | redirect flash:x"),
                     ask("show", words="ip route 203.0.113.9"),
                     ask("configure", words="terminal")) + judged(
                         ask("show", words="snmp community"))

    class Gap:
        what = "close the collector's half-open session"
        evidence_refs = ["read:1"]

    class Answer:
        gap = Gap()

    rows = missing.wanted(Answer(), records, feature="fixit_troubleshoot", network=NETWORK,
                          about=("incident", "inc-1"))
    # the out-of-scope address is the check working, never a missing capability
    assert [(r["kind"], r["what"]) for r in rows] == [
        ("read", "show running-config | redirect flash:x"), ("read", "a read"),
        ("read", "show snmp community"),
        ("operation", "close the collector's half-open session")]
    assert all(r["about"] == {"kind": "incident", "id": "inc-1"} for r in rows)
    assert missing.record(rows)["recorded"] == 4
    got = missing.rows()
    assert got["state"] == "ok" and len(got["rows"]) == 4
    assert got["rows"][0]["kind"] == "operation", "newest first"
    events = HS.ai_missing({"ref": type("Ref", (), {"name": NETWORK})(), "device": "",
                            "limit": 50, "since": None, "until": None,
                            "members": None})["events"]
    assert len(events) == 4 and {e["kind"] for e in events} == {"ai_missing"}
    assert events[0]["what"].startswith("AI wanted an operation Mercury lacks: close the "
                                        "collector's half-open session, for incident inc-1")
    # C4563: who is the AI for the feature in its words, never the task key.
    from modules.ai import spend_view
    assert events[0]["who"] == f"the AI, for {spend_view.feature_words('fixit_troubleshoot')}"
    assert "fixit_troubleshoot" not in events[0]["who"], events[0]["who"]
    # C4362: an evaluation's rows are filed as an evaluation's (`filter_kind`), counted apart.
    assert HS.SOURCE_KINDS["ai_missing"] == ("ai_missing", HS.EVALUATION_KIND)
    assert "ai_missing" in HS.KIND_FILTERS["ai_missing"]


def test_c4362_an_evaluations_missing_capability_is_counted_apart_from_peoples(lab):
    """C4362: the press's one write (`assistant_turns.record_outcome`) keeps whose question an
    answer's "Mercury has no tool for this" was, and History files an evaluation run's row as
    an evaluation's (hidden from the Timeline with no kind chosen, shown under the evaluation
    filter, its run in the record), a person's as before."""
    from modules import history_sources as HS
    from modules.ai import assistant_turns, cases, missing

    _state_on()
    for actor, call in (("op@example.com", "c-person"), (cases.EVALUATION + "run-7", "c-eval")):
        got = {"call_id": call, "state": "answered",
               "no_tool": {"wanted": f"a site-wide reload ({call})", "why": "asked for it"}}
        assistant_turns.record_outcome(got, "reload the site", "home", {"network": NETWORK},
                                       actor)
    rows = {r["about"]["id"]: r for r in missing.rows()["rows"]}
    assert rows["c-eval"]["actor"] == cases.EVALUATION + "run-7"
    assert rows["c-person"]["actor"] == "op@example.com"
    events = HS.ai_missing({"ref": type("Ref", (), {"name": NETWORK})(), "device": "",
                            "limit": 50, "since": None, "until": None,
                            "members": None})["events"]
    by = {("c-eval" in e["what"]): e for e in events}
    assert len(events) == 2 and HS.filter_kind(by[True]) == HS.EVALUATION_KIND
    assert ("Evaluation run", "run-7") in by[True]["record"]
    assert HS.filter_kind(by[False]) == "ai_missing" and not by[False].get("evaluation")
    assert HS.EVALUATION_KIND in HS.HIDDEN_UNLESS_ASKED


def test_the_investigation_records_what_it_lacked(lab, monkeypatch):
    from modules.ai import fixit_troubleshoot as FT
    from modules.ai import missing

    _state_on()
    records = judged(ask("show", words="running-config | redirect flash:x"))

    class Incident:
        id = "inc-9"

    got = FT.record_missing({"answer": None, "reads": records}, Incident(), NETWORK)
    assert got == {"ok": True, "recorded": 1, "error": ""}
    (row,) = missing.rows()["rows"]
    assert row["feature"] == "fixit_troubleshoot" and row["about"]["id"] == "inc-9"
    assert row["network"] == NETWORK


def test_nothing_reads_a_missing_capability_to_act_on_it():
    """Only the store itself, the two answers that write it (AI troubleshooting's
    investigation, and the toolbar assistant's "Mercury has no tool for this", 2026-11-28) and
    History's listing name the module: no route, job or AI feature reads a row to do anything
    (C3663: never acted on). Each writer names only the module's writing half (`wanted`,
    `record`, a kind), never a read of its rows. One exception, the operator's (C3733,
    2026-11-15: "An incident that ended in 'missing capability' restarts automatically when the
    missing operation is deployed ... once, within its cap"): `fixit.auto` reads an incident's
    rows and asks whether the step each wanted now exists, and nothing else of the module, so a
    row's own words never become an action."""
    import ast
    import os
    import re

    from tests.source_index import ROOT, tracked

    users = []
    for path in tracked("modules", "routes", suffix=".py"):
        with open(path, encoding="utf-8") as fh:
            if re.search(r"\bfrom modules\.ai import missing\b|modules\.ai\.missing\b",
                         fh.read()):
                users.append(os.path.relpath(path, ROOT))
    users.sort()
    assert users == ["modules/ai/assistant.py", "modules/ai/fixit_troubleshoot.py",
                     "modules/fixit/auto.py", "modules/history_sources.py"], users

    def named_in(*rel):
        with open(os.path.join(ROOT, *rel), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        return {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name) and node.value.id == "missing"}
    assert named_in("modules", "fixit", "auto.py") == {"for_incident", "available"}
    for writer in (("modules", "ai", "fixit_troubleshoot.py"), ("modules", "ai", "assistant.py")):
        named = named_in(*writer)
        assert named and named <= {"wanted", "record", "KIND_OPERATION", "KIND_READ"}, (
            writer, sorted(named))


@pytest.mark.parametrize("words", ["ip route 8.8.8.8", "ip cef 203.0.113.9",
                                   "ipv6 route 2001:4860:4860::8888", "ip bgp 203.0.113.9"])
def test_the_assistant_looks_up_an_outside_destination_and_no_other_family_does(lab, words):
    """C4427 (the operator, 2026-12-01: the assistant's `show ip route 8.8.8.8` was refused as
    "not an address of the network", so it planned traffic to 8.8.8.8 without reading the
    route): a scope that says `lookups_beyond` (the toolbar assistant's) looks up any unicast
    address, IPv4 and IPv6; every other family's scope keeps the network's own (the control)."""
    host = "r3"
    beyond = dict(scope(), lookups_beyond=True)
    assert R.command_refusal(f"show {words}", host, beyond) == ""
    assert "is not an address of" in R.command_refusal(f"show {words}", host, scope())


@pytest.mark.parametrize("command", [
    "traceroute 8.8.8.8 numeric timeout 2 probe 1 ttl 1 16",
    "traceroute ipv6 2001:4860:4860::8888 numeric timeout 2 probe 1 ttl 1 16",
    "ping 8.8.8.8", "ping ipv6 2001:4860:4860::8888"])
def test_the_assistant_traces_toward_an_outside_destination_and_no_other_scope_does(
        lab, command):
    """C4433 (the operator's "Verify that the plan is working as intended", 2026-12-02: both
    of s1's traceroutes toward 8.8.8.8 and 2001:4860:4860::8888 were refused as "not an
    address of Default", the reads that verify an outbound path): a `lookups_beyond` scope
    traces and pings any unicast address, IPv4 and IPv6; every other scope keeps the
    network's own (the control)."""
    _state_on()
    beyond = dict(scope(), lookups_beyond=True)
    verb = command.split()[0]
    words = command.split(" ", 1)[1]
    assert R.command_refusal(f"{verb} {words}", "r3", beyond) == "", command
    assert "is not an address of" in R.command_refusal(f"{verb} {words}", "r3", scope())


@pytest.mark.parametrize("words,said", [
    ("ip route 224.0.0.5", "is not one unicast address"),
    ("ipv6 route ff02::1", "is not one unicast address"),
    ("ip route 0.0.0.0", "is not one unicast address"),
])
def test_even_the_assistant_looks_up_no_multicast_or_unspecified_address(lab, words, said):
    beyond = dict(scope(), lookups_beyond=True)
    assert said in R.command_refusal(f"show {words}", "r3", beyond)


# ── Traceroute's plain form, where a device takes no options (C4436) ─────────────────────────

TRACEROUTE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "traceroute")


def trace_capture(name: str) -> str:
    with open(os.path.join(TRACEROUTE, name), encoding="utf-8", newline="") as fh:
        return fh.read()


@pytest.mark.parametrize("command,plain", [
    ("traceroute 8.8.8.8 source Vlan10 numeric timeout 2 probe 1 ttl 1 16", "traceroute 8.8.8.8"),
    ("traceroute ip 8.8.8.8 numeric", "traceroute ip 8.8.8.8"),
    ("traceroute ipv6 2001:4860:4860::8888 source Vlan10 numeric timeout 2 probe 1 ttl 1 16",
     "traceroute ipv6 2001:4860:4860::8888"),
    ("traceroute vrf MGMT 192.0.2.6 numeric", "traceroute vrf MGMT 192.0.2.6"),
    ("traceroute 8.8.8.8", ""),
    ("traceroute ipv6 2001:db8::6", ""),
    ("ping 8.8.8.8 repeat 5", ""),
    ("show ip route", ""),
])
def test_a_traceroutes_plain_form_is_its_destination_alone(command, plain):
    assert R.plain_trace(command) == plain


@pytest.mark.parametrize("asked,refused,plain,answered", [
    ("traceroute 8.8.8.8 source Vlan10 numeric timeout 2 probe 1 ttl 1 16",
     "s1_trace_options_refused.txt", "traceroute 8.8.8.8", "s1_trace_plain.txt"),
    ("traceroute ipv6 2001:4860:4860::8888 source Vlan10 numeric timeout 2 probe 1 ttl 1 16",
     "s1_trace6_options_refused.txt", "traceroute ipv6 2001:4860:4860::8888",
     "s1_trace6_plain.txt"),
])
def test_a_device_that_refuses_a_traceroutes_options_is_asked_its_plain_form(
        lab, monkeypatch, asked, refused, plain, answered):
    """C4436 (the operator's "Verify that the plan is working as intended", 2026-12-02: each of
    the assistant's three traceroutes on the switches came back `% Invalid input`, so the plan
    went unverified hop by hop): s1 answers the options with the refusal (its capture), and
    Mercury asks the plain form once, in its own recorded run, the answer led by what it did;
    r3, whose traceroute takes the options (r2's capture, IOS-XE), is asked once, its answer
    as the device gave it (the control). IPv4 beside IPv6."""
    from modules.nsot import reads

    answers = {asked: trace_capture(refused), plain: trace_capture(answered),
               "traceroute 8.8.8.8 source Loopback0 numeric timeout 2 probe 1 ttl 1 16":
               trace_capture("r2_trace_options.txt")}
    sent = []

    def device(conn, command, **_kw):
        sent.append(command)
        return answers[command]

    monkeypatch.setattr("modules.commands.run_device_command", device)
    _state_on()
    assistant = dict(scope(), engine_bounds=True)
    got = R.run("traceroute", {"device": "s1", "words": asked.split(" ", 1)[1]}, [asked],
                assistant)
    assert sent == [asked, plain]
    assert got.answer.endswith(trace_capture(answered)), got.answer
    assert got.answer.startswith(f"(Mercury: s1 answered `{asked}` with % Invalid input"), \
        got.answer
    assert f"asked the plain form `{plain}`" in got.answer
    runs = reads.runs(NETWORK)["runs"]
    assert sorted(r["results"]["s1"]["answers"][0]["command"] for r in runs) == \
        sorted([asked, plain])
    plain_run = next(r for r in runs if r["results"]["s1"]["answers"][0]["command"] == plain)
    assert f"run {plain_run['id']}" in got.answer
    # The control: a device that takes the options is asked once, its answer untouched.
    sent.clear()
    xe = "traceroute 8.8.8.8 source Loopback0 numeric timeout 2 probe 1 ttl 1 16"
    got = R.run("traceroute", {"device": "r3", "words": xe.split(" ", 1)[1]}, [xe], assistant)
    assert sent == [xe] and got.answer == trace_capture("r2_trace_options.txt")
    # The other control (the independent review of 2026-12-02): a scope held to 40 s (heal
    # analysis, AI troubleshooting) never re-asks the plain form, 270 s at worst; the
    # device's own refusal is its answer.
    sent.clear()
    got = R.run("traceroute", {"device": "s1", "words": asked.split(" ", 1)[1]}, [asked],
                scope())
    assert sent == [asked] and got.answer == trace_capture(refused)


def test_several_reads_in_one_run_fall_back_only_where_the_device_refused(lab, monkeypatch):
    """C4436 through `run_many` (one device's several reads in one session): the refused
    traceroute is answered by its plain form; the show beside it keeps its own answer."""
    asked = "traceroute 8.8.8.8 source Vlan10 numeric timeout 2 probe 1 ttl 1 16"
    answers = {asked: trace_capture("s1_trace_options_refused.txt"),
               "traceroute 8.8.8.8": trace_capture("s1_trace_plain.txt"),
               "show version": "Cisco IOS Software, vios_l2 Software, Version 15.2\n"}
    monkeypatch.setattr("modules.commands.run_device_command", lambda conn, c, **_kw: answers[c])
    _state_on()
    items = [("traceroute", {"device": "s1", "words": asked.split(" ", 1)[1]}, [asked]),
             ("show", {"device": "s1", "words": "version"}, ["show version"])]
    trace, show = R.run_many(items, dict(scope(), engine_bounds=True))
    assert trace.answer.endswith(trace_capture("s1_trace_plain.txt"))
    assert "asked the plain form `traceroute 8.8.8.8`" in trace.answer
    assert show.answer == answers["show version"]


# ── An IPv6 neighbour by its address, where a device takes no address (C2681) ────────────────

DIAGNOSE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "diagnose")


def diagnose_capture(name: str) -> str:
    with open(os.path.join(DIAGNOSE, name), encoding="utf-8", newline="") as fh:
        return fh.read()


@pytest.mark.parametrize("command,address", [
    ("show ipv6 neighbors FE80::A8C1:ABFF:FE93:3623", "fe80::a8c1:abff:fe93:3623"),
    ("show ipv6 neighbors 2001:db8::1", "2001:db8::1"),
    ("show ipv6 neighbors", ""), ("show ipv6 neighbors GigabitEthernet0/2", ""),
    ("show ip arp 192.0.2.1", ""), ("show ipv6 neighbors 192.0.2.1", ""),
])
def test_a_neighbour_asked_by_address_is_told_from_the_table(command, address):
    assert R.nd_address(command) == address


@pytest.mark.parametrize("asked,row,said", [
    ("fe80::a8c1:abff:fe93:3623", "FE80::A8C1:ABFF:FE93:3623", ""),
    ("fe80::1", "", "(no entry for fe80::1 among the 2 the table holds)"),
])
def test_a_switch_that_takes_no_address_is_read_by_its_table(lab, monkeypatch, asked, row, said):
    """The switch's own refusal of the address form, then its table: the answer is that
    neighbour's row alone, or that it has none, never the switch's other neighbours."""
    other = "2001:DB8:3::99                              0 aac1.ab93.3699  REACH Gi0/3"
    command = f"show ipv6 neighbors {asked}"
    refusal = diagnose_capture("s1__show_ipv6_neighbors_FE80_A8C1_ABFF_FE93_3623.txt")
    answers = {command: refusal, "show ipv6 neighbors": diagnose_capture(
        "s1__show_ipv6_neighbors_GigabitEthernet0_2.txt").rstrip("\r\n") + "\n" + other + "\n"}
    sent = []

    def device(conn, c, **_kw):
        sent.append(c)
        return answers[c]
    monkeypatch.setattr("modules.commands.run_device_command", device)
    _state_on()
    got = R.run("nd", {"device": "s1", "address": asked}, [command], scope())
    assert sent == [command, "show ipv6 neighbors"]
    assert got.answer.startswith(f"(Mercury: s1 answered `{command}` with % Invalid input"), \
        got.answer
    # The other neighbour's row, by its address and its link-layer address: the answer also
    # carries a record id stamped to the microsecond, which may hold any four digits (C4650).
    assert (row or said) in got.answer
    assert "2001:DB8:3::99" not in got.answer and "aac1.ab93.3699" not in got.answer
    assert "Link-layer Addr" in got.answer and INVALID not in got.answer.split("\n", 1)[1]
    # The controls: a device that takes the address is asked once, and one that refuses the
    # table too answers with its refusal.
    sent.clear()
    xe = diagnose_capture("r2__show_ipv6_neighbors_FE80_A8C1_ABFF_FE7B_A0DB.txt")
    answers["show ipv6 neighbors fe80::a8c1:abff:fe7b:a0db"] = xe
    got = R.run("nd", {"device": "r3", "address": "fe80::a8c1:abff:fe7b:a0db"},
                ["show ipv6 neighbors fe80::a8c1:abff:fe7b:a0db"], scope())
    assert len(sent) == 1 and got.answer == xe
    answers["show ipv6 neighbors"] = refusal
    assert R.run("nd", {"device": "s1", "address": asked}, [command], scope()).answer == refusal


INVALID = "% Invalid input"


# ── A policy's configuration and counters: show_config's (C4435) ──────────────────────────────

@pytest.mark.parametrize("words", [
    "route-map", "route-map PBR-WEB-OUT", "ip policy", "ipv6 policy", "policy-map",
    "policy-map SHAPE-WAN", "policy-map interface", "policy-map interface GigabitEthernet4",
    "policy-map interface GigabitEthernet4 output", "class-map", "class-map WEB"])
def test_a_policys_reads_are_show_configs_under_the_configuration_class(lab, words):
    """C4435 (the same turn: `show route-map PBR-WEB-OUT` and `show ip policy` were refused as
    no family's, so the policy's match counters went unread): each is a configuration form,
    show_config's, and `show` names it so; both refused while the configuration class is off."""
    from modules.ai import egress_classes as EC

    sc = scope()
    assert R.command_refusal(f"show {words}", "r3", sc, config=True) == "", words
    assert "it is show_config's" in R.command_refusal(f"show {words}", "r3", sc)
    _state_on()
    (got,) = judged(ask("show_config", words=words))
    assert got["verdict"] == "refused" and "configuration class is off" in got["reason"], got
    EC.turn_on(NETWORK, "verify the policy routing", actor="admin@example.com",
               actor_verified="test", person=True, cls="configuration")
    (got,) = judged(ask("show_config", words=words))
    assert got["verdict"] == "allowed" and got["requests"] == [f"show {words}"], got


def test_a_policy_map_on_an_interface_the_golden_lacks_is_refused(lab):
    sc = scope()
    assert "GigabitEthernet9 is not an interface r3's golden holds" in R.command_refusal(
        "show policy-map interface GigabitEthernet9", "r3", sc, config=True)


# ── The assistant's ping and traceroute bound: the reads engine's own (C4439) ────────────────

@pytest.mark.parametrize("words", ["8.8.8.8", "ipv6 2001:4860:4860::8888", "192.0.2.6"])
def test_the_assistant_may_ask_a_plain_traceroute_and_no_other_scope_may(lab, words):
    """C4439 (the operator's "verify the plan", 2026-12-02 22:13 Denver: both of s1's plain
    traceroutes were refused, "could hold the device for up to 270 s", the one form the switch
    answers, C4436): a scope that says `engine_bounds` (the toolbar assistant's, which has no
    wall time) holds a ping or traceroute to the reads engine's own bound, a person's Show
    commands' 270 s; every other scope keeps 40 s (the control). IPv4 beside IPv6."""
    _state_on()
    assistant = dict(scope(), lookups_beyond=True, engine_bounds=True)
    assert R.target_bound(assistant) == 270
    assert R.command_refusal(f"traceroute {words}", "s1", assistant) == ""
    others = dict(scope(), lookups_beyond=True)
    assert R.target_bound(others) == R.AI_TARGET_SECONDS == 40
    assert "its worst case is 270 s, over the 40 s" in R.command_refusal(
        f"traceroute {words}", "s1", others)


def test_past_the_engines_bound_even_the_assistant_is_refused(lab):
    _state_on()
    assistant = dict(scope(), lookups_beyond=True, engine_bounds=True)
    assert "past the 300 s a read may hold the device" in R.command_refusal(
        "ping 192.0.2.6 repeat 100 timeout 10", "s1", assistant)


def test_the_assistants_scope_says_engine_bounds():
    """Parsed, never matched as text: `assistant.scope_of` assigns ``scope["engine_bounds"] =
    True``, and no other module sets it."""
    import ast

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def setters(rel):
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        out = []
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef):
                continue
            for node in ast.walk(fn):
                if (isinstance(node, ast.Assign) and len(node.targets) == 1
                        and isinstance(node.targets[0], ast.Subscript)
                        and isinstance(node.targets[0].slice, ast.Constant)
                        and node.targets[0].slice.value == "engine_bounds"):
                    out.append((fn.name, getattr(node.value, "value", None)))
        return out

    assert setters(os.path.join("modules", "ai", "assistant.py")) == [("scope_of", True)]
    for rel in (("modules", "ai", "fixit_reads.py"), ("modules", "ai", "fixit_troubleshoot.py"),
                ("modules", "ai", "router_reads.py")):
        assert setters(os.path.join(*rel)) == [], rel
