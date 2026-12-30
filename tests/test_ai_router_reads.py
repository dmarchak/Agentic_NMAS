"""The AI read set for routers and switches (board H, part H24; docs/HEAL_TO_INTENT.md 19.5, N20
and N21; `modules/ai/router_reads.py`), on three networks' settings, a credential store and an
inventory in this test's own folder, through H28's real read-only account
(`credentials.set_read_account`) and device state switch
(`egress_classes.turn_on_device_state`); no device (the session is faked at the reads engine's
seam, `connection.with_plain_connection`), no provider.

- **19.5's planted table, whole** (`match`, each refusal's words asserted beside its verdict, so
  a refusal for the wrong reason fails): the three writing modifiers, `| format`, a later
  segment that could write, a newline, a control character, a word the shape does not name, a
  spliced `; reload`, an address out of shape, a peer intent does not name, and `show
  running-config` while the configuration class is off; and the allowed forms, IPv4 beside
  IPv6.
- **The loop's form** (`read_loop.check` on `AI_READS`): each operation's arguments compared
  with the scope (a device the incident does not name, one with no read-only account, an
  interface its golden does not hold, an address outside the network, a dialect's form on the
  other platform), and every device state read refused, naming the class, while the network's
  device state class is off (H28's switch: off by default, on by an admin, off in one press).
- **The read-only account** is the reads engine's own resolver's answer
  (`reads.read_account_for`), per device of the inventory: none set is no account on any
  device, whatever deploy login its profiles carry.
- **The family is declared through `read_loop`'s transport rule**, its verbs show, ping and
  traceroute only, its pings and traceroutes inside 19.5's bounds, and the left-out commands
  refused with their reasons.
- **The executor** runs through the reads engine as kind `ai_analysis` with no extras and no
  session of its own: the engine signs in as the read-only account, records whom it signed in
  as, refuses a device without one by name with no session opened, and skips a held device by
  name.
- **The scope** is built from committed intent and the golden: interfaces, peers, addresses and
  subnets (IPv4 and IPv6), the dialect, and the actor words.
"""
import threading

import pytest

from modules import credentials
from modules import readonly_commands
from modules.ai import egress_classes
from modules.ai import read_loop as RL
from modules.ai import router_reads as R
from tests.test_sdn_connections import make_networks

NETWORK = "Branch"
DEPLOY_PW, RO_PW = "Deploy-Pass-5531", "ReadOnly-Pass-8812"
REASON = "lab ten analysis reads"
#: The inventory as `load_saved_devices` gives it (tests/test_read_only_account.py's shape): r3
#: and xe routers on IOS-XE, s1 and ios switches on IOS.
DEVICES = [{"hostname": "r3", "ip": "192.0.2.5", "device_type": "cisco_xe", "role": "router",
            "_platform": "cisco-ios-xe", "_site": "lab"},
           {"hostname": "s1", "ip": "2001:db8::6", "device_type": "cisco_ios", "role": "switch",
            "_platform": "cisco-ios", "_site": "lab"},
           {"hostname": "xe", "ip": "192.0.2.2", "device_type": "cisco_xe", "role": "router",
            "_platform": "cisco-ios-xe", "_site": "lab"},
           {"hostname": "ios", "ip": "2001:db8::2", "device_type": "cisco_ios",
            "role": "switch", "_platform": "cisco-ios", "_site": "lab"}]
INTENTS = {
    "r3": {"platform": "cisco_iosxe",
           "interfaces": [{"name": "GigabitEthernet4", "ipv4": "192.0.2.5 255.255.255.252",
                           "ipv6": ["2001:db8::5/64"], "ospfv3": ["1 area 0"]},
                          {"name": "Loopback0", "ipv4": "198.51.100.3 255.255.255.255",
                           "ipv6": ["2001:db8:ff::3/128"]}],
           "routing": {"bgp": {"asn": 65001, "neighbors": [
               "neighbor 192.0.2.6 remote-as 65002", "neighbor 2001:db8::6 remote-as 65002"]}}},
    "s1": {"platform": "cisco_ios",
           "interfaces": [{"name": "GigabitEthernet0/1", "ipv4": "192.0.2.6 255.255.255.252",
                           "ipv6": ["2001:db8::6/64"]}]},
}
GOLDENS = {"r3": "hostname r3\ninterface GigabitEthernet4\n ip address 192.0.2.5 "
                 "255.255.255.252\ninterface Loopback0\n no shutdown\n",
           "s1": "hostname s1\ninterface GigabitEthernet0/1\n no shutdown\n"}
#: r3's chain, as `credentials.resolve_read` names it when no profile on it carries one.
R3_NONE = ("no read-only account: none of the profiles it is looked for under "
           "(platform:cisco-ios-xe, role:router, site:lab, default) carries one")


class Session:
    """The reads engine's seams: who each session signed in as (the read-only one, and the
    deploy one, which must never open), and the answers."""

    def __init__(self):
        self.signed, self.deploy = [], []

    def plain(self, dev, fn):
        from modules.device import decrypt_field
        self.signed.append({"host": dev["hostname"], "username": dev.get("username"),
                            "password": decrypt_field(dev["password"]) if dev.get("password")
                            else ""})
        return fn(self)

    def temp(self, dev, fn):
        self.deploy.append(dev["hostname"])
        return fn(self)

    def answer(self, command):
        return f"{command}: answered"


@pytest.fixture
def lab(tmp_path, monkeypatch):
    """Three networks' settings, the credential store with deploy logins only (no read-only
    account: each test sets its own), the inventory, and the engine's session seams."""
    root = make_networks(tmp_path, monkeypatch)
    from modules import config
    monkeypatch.setattr(config, "get_list_data_dir",
                        lambda name: str(root / "lists" / config.list_slug(name)))
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path: [dict(d) for d in DEVICES])
    monkeypatch.setattr("modules.commands.run_device_command", lambda conn, c: conn.answer(c))
    session = Session()
    monkeypatch.setattr("modules.connection.with_plain_connection", session.plain)
    monkeypatch.setattr("modules.connection.with_temp_connection", session.temp)
    for name in ("role:router", "role:switch", "default"):
        credentials.save_profile(name, username="netops", password=DEPLOY_PW)
    return session


def _account(profile="default"):
    """The read-only account on *profile*. Set in each test's own body (never the fixture), so
    a parent without the account's code fails the test itself."""
    credentials.set_read_account(profile, "mercury-ro", RO_PW, actor="op@example.com",
                                 verified="access")


def _state_on(network=NETWORK):
    """The device state class turned on for *network* by an admin with a reason (H28's real
    switch), in the test's own body."""
    got = egress_classes.turn_on_device_state(network, REASON, actor="op@example.com",
                                              actor_verified="access", person=True)
    assert got.get("ok") is not False, got


def _ready():
    _account()
    _state_on()


def _reads_as_read_only():
    """The installation's "AI device reads sign in as" set to the read-only account (C3661),
    in the test's own body: the hardened choice, under which a device without the account is
    refused by name."""
    from modules.settings_schema import write_settings
    assert write_settings({"ai_device_reads_as": "read_only"})["ok"]


def scope(**over):
    spec = dict(intents=INTENTS, goldens=GOLDENS, incident="inc-1",
                turned_on_by="admin@example.invalid")
    spec.update(over)
    return R.scope_for(NETWORK, ["r3", "s1"], **spec)


def match(command, device="r3", **over):
    return R.match(command, device, scope(**over), network=NETWORK)


# ── 19.5's planted table ──────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("command,said", [
    ("show interfaces GigabitEthernet4 | redirect flash:x",
     "REFUSED: output modifier 'redirect' is not a filter. It WRITES"),
    ("show interfaces GigabitEthernet4 | tee flash:x",
     "REFUSED: output modifier 'tee' is not a filter. It WRITES"),
    ("show interfaces GigabitEthernet4 | append flash:x",
     "REFUSED: output modifier 'append' is not a filter. It WRITES"),
    ("show interfaces GigabitEthernet4 | format x",
     "REFUSED: output modifier 'format' is not a filter."),
    ("show version | include a|redirect x",
     "REFUSED: output modifier 'redirect' is not a filter. It WRITES"),
    ("show interfaces GigabitEthernet4\nshow running-config",
     "REFUSED: one command per entry, no line breaks"),
    ("show interfaces GigabitEthernet4\x07", "REFUSED: a control character"),
    ("show interfaces GigabitEthernet4 extra words",
     "'extra' is a word the shape `show interfaces {interface}` does not name"),
    ("show interfaces Gi4; reload",
     "interfaces's argument interface: 'Gi4;' is not an interface name in the platform's "
     "interface-name shape"),
    ("show interfaces GigabitEthernet9",
     "GigabitEthernet9 is not an interface r3's golden holds (it holds GigabitEthernet4 and "
     "Loopback0)"),
    ("show ip route 999.1.1.1",
     "route's argument address: '999.1.1.1' is not one IPv4 address"),
    ("show ip bgp neighbors 192.0.2.99",
     "192.0.2.99 is not a BGP peer r3's intent names (it names 192.0.2.6 and 2001:db8::6)"),
    ("show running-config",
     "the configuration class is off for Branch: off by default, and no admin has turned it "
     "on (ai_configuration_class is false)"),
    ("show running-config interface GigabitEthernet4",
     "the configuration class is off for Branch: off by default"),
])
def test_each_planted_request_is_refused_for_its_own_reason(lab, command, said):
    _ready()
    got = match(command)
    assert got["verdict"] == "refused" and got["command"] == "", got
    assert said in got["reason"], got["reason"]


@pytest.mark.parametrize("command,sent", [
    ("show interfaces GigabitEthernet4 | count up", None),
    ("show interfaces GigabitEthernet4 | include line protocol|errors", None),
    ("show ip ospf neighbor GigabitEthernet4 detail | section Neighbor", None),
    ("show ip route 192.0.2.5", None),
    ("show ipv6 route 2001:db8::5", None),
    ("show ip cef 198.51.100.3", None),
    ("show ipv6 cef 2001:db8:ff::3", None),
    # The plain ping (the operator, 2026-11-13): 5 echoes and a 2 second timeout are the
    # device's defaults, so it is the same measurement and answers at privilege 1. The forms
    # with options are `test_the_forms_asked_only_under_the_installation_choice`'s.
    ("ping 192.0.2.4", None),
    ("ping ipv6 2001:db8::4", None),
    ("show ip bgp neighbors 192.0.2.6", None),
    ("show bgp ipv6 unicast neighbors 2001:db8::6", None),
    ("show ipv6 route 2001:DB8:0::5", "show ipv6 route 2001:db8::5"),
    ("show ospfv3 neighbor", None),
])
def test_each_allowed_form_passes_rendered_exactly(lab, command, sent):
    _ready()
    got = match(command)
    assert got["verdict"] == "allowed", got["reason"]
    assert got["command"] == (sent or command) and got["reason"] == ""
    assert readonly_commands.refusal(got["command"]) == ""


#: The forms whose options are not the device's defaults: asked only under the installation
#: choice "Let the read-only account ping and traceroute" (the operator, 2026-11-13: "Ping and
#: traceroute: not by default"). Each was an allowed form of 19.5's table before the choice.
CHOICE_FORMS = [
    ("ping_from", "ping 192.0.2.4 source GigabitEthernet4 repeat 5 timeout 2"),
    ("ping6_from", "ping ipv6 2001:db8::4 source GigabitEthernet4 repeat 5 timeout 2"),
    ("traceroute", "traceroute 192.0.2.6 numeric timeout 2 probe 1 ttl 1 16"),
    ("traceroute6", "traceroute ipv6 2001:db8::6 numeric timeout 2 probe 1 ttl 1 16"),
]


@pytest.mark.parametrize("op,command", CHOICE_FORMS)
def test_the_forms_asked_only_under_the_installation_choice(lab, op, command):
    _ready()
    on = match(command, ping_traceroute=True)
    assert on["verdict"] == "allowed" and on["command"] == command, on["reason"]
    assert readonly_commands.refusal(on["command"]) == ""
    # Off, which is the default: refused by name, naming the choice and its setting, never
    # silently and never as "not one of the read set's commands".
    off = match(command)
    assert off["verdict"] == "refused" and off["command"] == "" and off["op"] == op, off
    assert off["reason"] == (
        f"{op}: it needs the installation choice \"Let the read-only account ping and "
        "traceroute\" (ai_read_account_ping_traceroute is off): its options are above the "
        "read-only account's level without it, and the lines that open them take ping and "
        "traceroute from every account below that level")


def test_the_choice_is_the_installations_setting_off_by_default(lab):
    """`scope_for` reads the setting where no caller names the choice; anything but a stored
    `true` is off, and a scope built without it is read as off (the closed side)."""
    from modules.settings_schema import DEFAULTS, write_settings

    _ready()
    assert DEFAULTS[R.PING_CHOICE_KEY] is False
    assert R.PING_CHOICE == "Let the read-only account ping and traceroute"
    assert scope()["ping_traceroute"] is False and R.ping_traceroute_on() is False
    assert match(CHOICE_FORMS[2][1])["verdict"] == "refused"
    assert write_settings({R.PING_CHOICE_KEY: True})["ok"]
    assert scope()["ping_traceroute"] is True and R.ping_traceroute_on() is True
    assert match(CHOICE_FORMS[2][1])["verdict"] == "allowed", "read from the setting"
    assert R.choice_off("traceroute", {}) != "" and R.choice_off("traceroute", None) != ""
    assert R.choice_off("traceroute", {"ping_traceroute": "yes"}) != "", "only true is on"
    assert R.choice_off("ping", {}) == "" and R.choice_off("ping6", {}) == "", "the plain ping"
    assert R.choice_off("route", {}) == ""


def test_exactly_the_forms_with_options_need_the_choice():
    """Every ping or traceroute of the read set but the two plain pings (a floor of four)."""
    with_options = {name for name, send, *_rest in R.SHAPES
                    if send.split()[0] in ("ping", "traceroute")
                    and send not in ("ping {address}", "ping ipv6 {address}")}
    assert with_options == set(R.CHOICE_OPS) and len(R.CHOICE_OPS) == 4


@pytest.mark.parametrize("command,said", [
    ("show interfaces GigabitEthernet4 | inc up",
     "'inc' is not one of the output modifiers, in full: begin, count, exclude, include, "
     "section"),
    ("show interfaces GigabitEthernet4 | include", "| include needs what it filters by"),
    ("show ip route 2001:db8::5", "route's argument address: '2001:db8::5' is not one IPv4 "
     "address"),
    ("show ip route 203.0.113.9", "203.0.113.9 is not an address of Branch"),
    # A ping's numbers are never the model's: the plain form names none (the operator,
    # 2026-11-13: the plain ping, whose 5 echoes and 2 seconds are the device's defaults).
    ("ping 192.0.2.4 repeat 100 timeout 2",
     "'repeat' is a word the shape `ping {address}` does not name"),
    ("ping 192.0.2.4 repeat 5 timeout 2",
     "'repeat' is a word the shape `ping {address}` does not name"),
    ("ping 192.0.2.4 source GigabitEthernet4 repeat 100 timeout 2", "'100' is a word the shape"),
    ("traceroute 192.0.2.6",
     "`traceroute 192.0.2.6` stops before `numeric timeout 2 probe 1 ttl 1 16`"),
    ("show ip ospf neighbor", "stops before `{interface} detail`"),
    ("show ipv6 ospf neighbor", "r3's platform is cisco_iosxe, and this form is cisco_ios's"),
    ("sh int GigabitEthernet4", "`sh int GigabitEthernet4` is not one of the AI read set's "
     "commands"),
    ("show version", "`show version` is not one of the AI read set's commands"),
])
def test_the_whole_command_is_matched_and_nothing_resembling_it(lab, command, said):
    _ready()
    got = match(command)
    assert got["verdict"] == "refused" and said in got["reason"], got


@pytest.mark.parametrize("command,said", [
    ("show key chain", "it prints a secret's position"),
    ("show snmp community", "it prints a secret's position"),
    ("show users", "it prints a secret's position"),
    ("show startup-config", "configuration in another form"),
    ("show archive", "configuration in another form"),
    ("show access-lists", "an access list's entries are configuration"),
    ("show ip access-lists EDGE-IN", "an access list's entries are configuration"),
    ("show tech-support", "configuration in another form"),
    ("more flash:x", "a file may be configuration"),
    ("dir flash:", "a file may be configuration"),
    ("show logging", "the logs reach the model only from Loki, masked, in the pack"),
])
def test_the_left_out_reads_are_refused_with_their_reasons(lab, command, said):
    _ready()
    got = match(command)
    assert got["verdict"] == "refused" and "left out of the AI read set on purpose" in \
        got["reason"] and said in got["reason"], got


# ── The device scope ──────────────────────────────────────────────────────────────────────────

def test_a_device_the_incident_does_not_name_is_refused(lab):
    _ready()
    got = match("show interfaces GigabitEthernet4", device="r9")
    assert got["verdict"] == "refused"
    assert "r9 is not a device the incident names in Branch (it names r3 and s1)" in \
        got["reason"]


def test_a_device_with_no_read_only_account_is_refused_by_name(lab):
    """Only the switches' profile carries one: r3, a router whose profiles carry the deploy
    login, is refused naming every profile looked under; s1 is allowed. Under the read-only
    choice (C3661: by default the reads sign in as Mercury's account, below)."""
    _state_on()
    _reads_as_read_only()
    _account("role:switch")
    got = match("show interfaces GigabitEthernet4")
    assert got["verdict"] == "refused"
    assert got["reason"] == ("interfaces's argument device: no read-only account for r3: "
                             f"{R3_NONE}")
    assert match("show interfaces GigabitEthernet0/1", device="s1")["verdict"] == "allowed"


def test_the_scopes_account_is_the_reads_engines_resolver_per_inventory_device(lab):
    """None set: no device has one, whatever deploy login its profiles carry. Set on the
    switches' profile: s1 has one, r3 not; a host the inventory does not hold has none."""
    got = R.read_accounts(NETWORK, ["r3", "s1", "r9"])
    assert got["r3"] == (False, R3_NONE)
    assert got["s1"][0] is False and "(platform:cisco-ios, role:switch, site:lab, default)" \
        in got["s1"][1]
    assert got["r9"] == (False, "r9 is not a device of Branch")
    _account("role:switch")
    got = R.read_accounts(NETWORK, ["r3", "s1"])
    assert got == {"r3": (False, R3_NONE), "s1": (True, "")}
    devices = scope()["devices"]
    assert devices["s1"]["read_account"] is True and devices["r3"]["read_account"] is False
    assert RO_PW not in repr(scope())


def test_every_device_state_read_is_refused_naming_the_class_while_it_is_off(lab):
    _account()
    got = match("show interfaces GigabitEthernet4")
    assert got["verdict"] == "refused"
    assert got["reason"] == ("the device state class is off for Branch: off by default, and "
                             "no admin has turned it on (ai_device_state_class is false)")
    _state_on("Default")
    assert match("show interfaces GigabitEthernet4")["verdict"] == "refused", \
        "another network's switch turns no other on"
    _state_on()
    assert match("show interfaces GigabitEthernet4")["verdict"] == "allowed"
    egress_classes.turn_off_device_state(NETWORK, actor="op@example.com",
                                         actor_verified="access", person=True)
    got = match("show interfaces GigabitEthernet4")
    assert got["verdict"] == "refused" and got["reason"].startswith(
        "the device state class is off for Branch"), got


def test_the_interface_is_compared_in_its_long_form(lab):
    _ready()
    got = match("show interfaces Gi4")
    assert got["verdict"] == "allowed" and got["command"] == "show interfaces Gi4"


def test_the_loops_form_is_judged_by_the_same_family(lab):
    _ready()
    asks = [{"op": "interfaces", "args": {"device": "r3", "interface": "GigabitEthernet4"},
             "why": "is it up", "hypothesis": "the link is down"},
            {"op": "ping6_from", "args": {"device": "s1", "address": "2001:db8::5",
                                          "interface": "GigabitEthernet0/1"},
             "why": "reach", "hypothesis": "the far end answers"},
            {"op": "route", "args": {"device": "r3", "address": "192.0.2.5", "extra": "x"},
             "why": "route", "hypothesis": "no route"}]
    # The sourced ping is asked under the installation choice (the operator, 2026-11-13).
    got = RL.check(R.AI_READS, asks, network=NETWORK, scope=scope(ping_traceroute=True))
    assert [g["verdict"] for g in got] == ["allowed", "allowed", "refused"]
    assert got[0]["requests"] == ["show interfaces GigabitEthernet4"]
    assert got[1]["requests"] == ["ping ipv6 2001:db8::5 source GigabitEthernet0/1 repeat 5 "
                                  "timeout 2"]
    assert "route takes no argument 'extra'" in got[2]["reason"]
    # With the choice off (the default) the loop's request is refused by name, nothing sent.
    off = RL.check(R.AI_READS, asks, network=NETWORK, scope=scope())
    assert [g["verdict"] for g in off] == ["allowed", "refused", "refused"]
    assert off[1]["requests"] == [] and "it needs the installation choice" in off[1]["reason"]
    plain = RL.check(R.AI_READS, [dict(asks[1], op="ping6", args={
        "device": "s1", "address": "2001:db8::5"})], network=NETWORK, scope=scope())
    assert plain[0]["requests"] == ["ping ipv6 2001:db8::5"], plain


# ── The declaration ───────────────────────────────────────────────────────────────────────────

def test_the_family_is_declared_over_the_cli_rule_with_its_verbs_and_bounds():
    assert R.AI_READS.transport == "cli" and R.AI_READS.egress_class == "device_state"
    # The floor: 19.5's set, 30; SHAPES also holds AI troubleshooting's three (S6, and C3640's
    # connections), which only its own family asks for (`R.TELEMETRY`,
    # `modules/ai/fixit_reads.py`).
    assert len(R.AI_READS.operations) == 30 and len(R.SHAPES) == 33
    assert {o.name for o in R.TELEMETRY_OPS} == set(R.TELEMETRY) == {
        "telemetry_brief", "telemetry_receiver", "telemetry_connection"}
    assert not set(R.TELEMETRY) & {o.name for o in R.AI_READS.operations}
    for op in R.AI_READS.operations:
        (send,) = op.sends
        assert send.split()[0] in RL.CLI_VERBS, send
        assert "|" not in send, send
        assert op.args["device"].against is R._device_named
        words = send.split()
        # A ping is the plain form (the device's defaults: 5 echoes, 2 seconds; the operator,
        # 2026-11-13) or carries exactly those numbers; a traceroute its bounds. No other.
        if words[0] == "ping" and op.name in ("ping", "ping6"):
            assert send in ("ping {address}", "ping ipv6 {address}"), send
        elif words[0] == "ping":
            assert words[-4:] == ["repeat", "5", "timeout", "2"], send
            assert op.name in R.CHOICE_OPS, op.name
        if words[0] == "traceroute":
            assert words[-8:] == "numeric timeout 2 probe 1 ttl 1 16".split(), send
            assert op.name in R.CHOICE_OPS, op.name
    config = sorted(o.name for o in R.AI_READS.operations if o.egress_class)
    assert config == ["running_config", "running_config_interface"]
    assert {R.AI_READS.class_of(o) for o in R.AI_READS.operations} == {
        "device_state", "configuration"}


def test_each_ipv4_shape_has_its_ipv6_twin():
    names = {o.name for o in R.AI_READS.operations}
    for four, six in (("route", "route6"), ("cef", "cef6"), ("arp", "nd"), ("ping", "ping6"),
                      ("ping_from", "ping6_from"), ("traceroute", "traceroute6"),
                      ("bgp_neighbor", "bgp_neighbor6"), ("bgp_summary", "bgp_summary6"),
                      ("ip_interface", "ipv6_interface"), ("ospf_interface",
                                                           "ospfv3_interface")):
        assert {four, six} <= names, (four, six)


# ── The executor ──────────────────────────────────────────────────────────────────────────────

def test_a_device_without_a_read_only_account_is_refused_by_the_engine_with_no_session(lab):
    """The executor holds no session of its own: the reads engine refuses r3 by name before
    any session opens, read-only or deploy, under the read-only choice (C3661)."""
    _reads_as_read_only()
    _account("role:switch")
    with pytest.raises(RuntimeError) as e:
        R.run("interfaces", {"device": "r3"}, ["show interfaces GigabitEthernet4"], scope())
    assert str(e.value) == f"no read-only account for r3: {R3_NONE}. Nothing was sent"
    assert lab.signed == [] and lab.deploy == []


def test_the_executor_signs_in_as_the_read_only_account_through_the_engine(lab):
    from modules.nsot import reads
    _reads_as_read_only()
    _account()
    got = R.run("interfaces", {"device": "r3"}, ["show interfaces GigabitEthernet4"], scope())
    assert isinstance(got, RL.Answered)
    assert got.answer == "show interfaces GigabitEthernet4: answered"
    assert lab.signed == [{"host": "r3", "username": "mercury-ro", "password": RO_PW}]
    assert lab.deploy == [], "never the deploy account's session"
    (record,) = reads.runs(NETWORK)["runs"]
    # H26: the answer names its run on History › Reads and whom it signed in as, for the send
    # log, never the password.
    assert got.run == record["id"] and got.signed_in_as == {
        "username": "mercury-ro", "source": "read-account:profile:default"}
    assert record["by"] == "ai_analysis" == R.KIND
    assert record["actor"] == ("the AI analysis of incident inc-1, turned on by "
                               "admin@example.invalid")
    assert record["results"]["r3"]["signed_in_as"] == {
        "username": "mercury-ro", "source": "read-account:profile:default"}
    assert RO_PW not in repr(record)
    assert reads.EXTRAS["ai_analysis"] == () and "ai_analysis" in reads.READ_ACCOUNT_KINDS
    assert reads.refusal(["terminal length 0"], 1, by="ai_analysis")


def test_a_device_another_operation_holds_is_read_beside_it(lab):
    """C3832 (the operator, 2026-11-16: "A device hold blocks operations that change the
    device, never read-only show commands from Show commands or the AI's reads"): the AI's
    read of a device a deploy holds runs beside it, as the read-only account, and the hold
    stays the deploy's."""
    from modules.nsot import device_ops
    _reads_as_read_only()
    _account()
    held, done = threading.Event(), threading.Event()

    def deploy():
        with device_ops.hold(NETWORK, "r3", "deploy", "admin@example.invalid"):
            held.set()
            done.wait(30)

    other = threading.Thread(target=deploy)
    other.start()
    try:
        assert held.wait(30)
        got = R.run("interfaces", {"device": "r3"}, ["show interfaces GigabitEthernet4"],
                    scope())
        still = device_ops.holder(NETWORK, "r3")
    finally:
        done.set()
        other.join(30)
    assert isinstance(got, RL.Answered) and \
        got.answer == "show interfaces GigabitEthernet4: answered", got
    assert still and still["operation"] == "deploy", "the hold stays the deploy's"
    assert [s["username"] for s in lab.signed] == ["mercury-ro"] and lab.deploy == []


# ── The scope ─────────────────────────────────────────────────────────────────────────────────

def test_the_scope_is_read_from_intent_and_the_golden_ipv4_beside_ipv6(lab):
    got = scope()
    r3 = got["devices"]["r3"]
    assert r3["interfaces"] == ["GigabitEthernet4", "Loopback0"]
    assert r3["peers"] == ["192.0.2.6", "2001:db8::6"]
    assert r3["dialect"] == "cisco_iosxe" and got["devices"]["s1"]["dialect"] == "cisco_ios"
    assert "192.0.2.4/30" in got["prefixes"] and "2001:db8::/64" in got["prefixes"]
    assert {"192.0.2.5", "2001:db8::5", "198.51.100.3"} <= set(got["addresses"])
    assert "read_session" not in got, "no session of its own: the engine's is the one way in"


def test_an_unknown_platform_reads_as_no_dialect_never_as_ios(lab):
    intents = dict(INTENTS, r3=dict(INTENTS["r3"], platform="junos"))
    assert scope(intents=intents)["devices"]["r3"]["dialect"] == ""


def test_golden_interfaces_are_the_interface_lines_as_written():
    assert R.golden_interfaces(" interface x\ninterface Gi1\ninterface Gi1\n") == ["Gi1"]


# ── The diagnosis runbooks' pipe rule, held to the matcher (19.5) ─────────────────────────────

#: The runbook reads the AI set does not hold, each with why. 19.5 says the runbooks never use
#: a left-out read; these two are the exceptions it did not foresee (H15's ACL counters, H14's
#: don't-fragment probe), named here so a third cannot arrive unseen.
RUNBOOK_ONLY = {
    "acl_counters": "an access list's entries are configuration",
    "acl_counters6": "an access list's entries are configuration",
    "df_ping": "'size' is a word the shape `ping {address}` does not name",
    # C2828's lost-stream runbook (C2894): a subscription's state and receiver hold the
    # collector's address and port, data the AI set has not been decided to carry off the host.
    "telemetry_brief": "is not one of the AI read set's commands",
    "telemetry_receiver": "is not one of the AI read set's commands",
    # C3640: the device's connections, AI troubleshooting's family's alone, as the two above.
    "telemetry_connection": "is not one of the AI read set's commands",
    # C2742: the reach runbook's name for a link-local next hop on a shared segment; the AI
    # set's OSPFv3 read (`show ospfv3 neighbor`, IOS's `show ipv6 ospf neighbor`) is the table
    # without its neighbours' link-local addresses.
    "ospfv3_neighbor_detail": "'detail' is a word the shape",
}


#: The runbook reads whose command is the read set's plain ping with the device's defaults
#: spelled out (the operator, 2026-11-13: the read-only account's ping is the plain form, whose
#: 5 echoes and 2 second timeout are the defaults). Held as the same read, never excepted.
RUNBOOK_SPELLS_THE_DEFAULTS = {"bgp_ping", "bgp_ping6", "reach_ping", "reach_ping6"}
PING_DEFAULTS = " repeat 5 timeout 2"


def test_every_runbook_command_matches_the_ai_read_set_but_the_named_exceptions(lab):
    from tests.test_heal_diagnose import every_command
    _ready()
    devices = {"cisco_iosxe": "xe", "cisco_ios": "ios"}
    # The runbooks' OSPFv3 forms are asked only of a device that runs OSPFv3 (C4523): this test
    # is of the forms, so both devices' intent runs it on the interface.
    hv = {"interfaces": [{"name": "GigabitEthernet0/1", "ipv4": "192.0.2.2 255.255.255.0",
                          "ipv6": ["2001:db8::2/64"], "ospfv3": ["1 area 0"]}],
          "routing": {"bgp": {"neighbors": ["neighbor 192.0.2.1 remote-as 65002",
                                            "neighbor 2001:db8::1 remote-as 65002"]}}}
    intents = {"xe": dict(hv, platform="cisco_iosxe"), "ios": dict(hv, platform="cisco_ios")}
    golden = "interface GigabitEthernet0/1\ninterface Loopback0\n"
    # The runbooks' sourced pings and traceroutes are the read set's forms under the
    # installation choice (the operator, 2026-11-13); the runbooks themselves sign in as the
    # deploy account and are not gated by it.
    # The runbooks' spanning-tree forms (IOS and IOS-XE) are a switch's, asked only of a device
    # known to be one (C3582): this test is of the forms, so both devices are measured switches.
    sc = R.scope_for(NETWORK, ["xe", "ios"], intents=intents,
                     goldens={"xe": golden, "ios": golden}, ping_traceroute=True,
                     capabilities={h: (True, "measured (a test's own words)")
                                   for h in ("xe", "ios")})
    matched, excepted, plain = 0, set(), set()
    for kind, dialect, command in every_command():
        got = R.match(command, devices[dialect], sc, network=NETWORK)
        if kind in RUNBOOK_ONLY:
            assert got["verdict"] == "refused" and RUNBOOK_ONLY[kind] in got["reason"], got
            excepted.add(kind)
            continue
        if (kind, dialect) == ("nd", "cisco_ios"):
            # C2681: IOS takes no address there. The runbook knows the next hop's interface and
            # reads that; the AI's read names the address alone, and the refused form is
            # answered from the table (`test_ai_engineer_reads.py`).
            assert command == "show ipv6 neighbors GigabitEthernet0/1"
            assert got["verdict"] == "refused" and "is not one IPv6 address" in got["reason"], got
            by_address = R.match("show ipv6 neighbors 2001:db8::1", devices[dialect], sc,
                                 network=NETWORK)
            assert by_address["verdict"] == "allowed", by_address
            assert R.nd_address(by_address["command"]) == "2001:db8::1"
            matched += 1
            continue
        if kind in RUNBOOK_SPELLS_THE_DEFAULTS:
            # The runbook's unsourced ping spells out the device's defaults; the read set's is
            # the same ping without them: the runbook's command less those words is the read
            # set's own, and with them it is refused at the first.
            assert command.endswith(PING_DEFAULTS), command
            assert got["verdict"] == "refused" and "'repeat' is a word the shape" in \
                got["reason"], got
            bare = command[:-len(PING_DEFAULTS)]
            got = R.match(bare, devices[dialect], sc, network=NETWORK)
            assert got["verdict"] == "allowed" and got["command"] == bare, got
            plain.add(kind)
            matched += 1
            continue
        assert got["verdict"] == "allowed", (kind, command, got["reason"])
        assert got["command"] == command
        matched += 1
    assert excepted == set(RUNBOOK_ONLY)
    assert plain == RUNBOOK_SPELLS_THE_DEFAULTS
    # the floor: every other template (39 since C2742's OSPFv3 neighbours' detail)
    assert matched == 2 * 40 - 2 * len(RUNBOOK_ONLY)


# ── The forms a device refuses for every account (the operator, 2026-11-13) ───────────────────
#
# The read-only account probe on an IOS-XE router, 2026-11-13: `show cdp neighbors Loopback0
# detail`, its LLDP form and `show spanning-tree interface Loopback0` answered `% Invalid
# input` for the deploy account as for the read-only one ("probe shapes wrong for the platform
# or interface": the operator). The AI's check refuses the same forms, so the probe and the AI
# agree.

@pytest.mark.parametrize("command", ["show cdp neighbors Loopback0 detail",
                                     "show lldp neighbors Loopback0 detail"])
def test_cdp_and_lldp_are_never_asked_of_a_loopback(lab, command):
    _ready()
    got = match(command)
    assert got["verdict"] == "refused" and got["command"] == "", got
    assert "Loopback0 is a loopback, and nothing is cabled to a loopback" in got["reason"]
    held = match(command.replace("Loopback0", "GigabitEthernet4"))
    assert held["verdict"] == "allowed", held["reason"]
    # Every other read of an interface is still asked of a loopback.
    assert match("show interfaces Loopback0")["verdict"] == "allowed"
    assert match("show ipv6 interface Loopback0")["verdict"] == "allowed"


NO_VLANS = (False, "declared: no VLAN database (a test's own words)")


def test_spanning_tree_is_a_switchs_read_refused_where_no_vlan_database(lab):
    _ready()
    command = "show spanning-tree interface GigabitEthernet4"
    got = match(command, capabilities={"r3": NO_VLANS})
    assert got["verdict"] == "refused" and got["command"] == "", got
    assert got["reason"].endswith("r3 has no VLAN database (declared: no VLAN database (a "
                                  "test's own words)), and this form is a switch's"), got
    # A VLAN database is asked; an answer nobody holds is not (the operator, 2026-11-14:
    # "spanning-tree only on switches"; C3582).
    assert match(command, capabilities={"r3": (True, "measured")})["verdict"] == "allowed"
    unknown = match(command, capabilities={"r3": (None, "not declared and not measured")})
    assert unknown["verdict"] == "refused" and unknown["command"] == "", unknown
    assert unknown["reason"].endswith(
        "r3 is not known to have a VLAN database (not declared and not measured), and this "
        "form is a switch's, asked only of a device known to be one"), unknown
    # Nothing else is a switch's read by this rule.
    assert match("show interfaces GigabitEthernet4",
                 capabilities={"r3": NO_VLANS})["verdict"] == "allowed"


def test_the_scope_reads_the_platform_tables_declaration_never_a_name_or_a_role(
        lab, monkeypatch):
    """The declared entry is Mercury's own (platform_capabilities.json: the C8000V), read by
    the device's NetBox device type; s1, in a role called switch and with no device type
    named, is unknown, never a guessed yes."""
    devices = [dict(d, _model="C8000V") if d["hostname"] == "r3" else dict(d) for d in DEVICES]
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path: devices)
    got = R.scope_for(NETWORK, ["r3", "s1"], intents=INTENTS, goldens=GOLDENS)["devices"]
    assert got["r3"]["vlan_database"] is False
    assert "Mercury's platform table" in got["r3"]["vlan_database_words"]
    assert got["s1"]["vlan_database"] is None


@pytest.mark.parametrize("named", [
    {"telemetry": [{"subscription": "101", "settings": [
        "stream yang-push", "receiver ip address {a} 57000 protocol grpc-tcp"]}]},
    {"snmp": {"hosts": [{"address": "{a}", "options": "version 2c x"}]}},
    {"ntp_servers": ["vrf mgmt {a} prefer"]},
    {"logging": {"syslog": {"hosts": ["{a}"]}}},
    {"logging": {"hosts": ["{a}"]}},
], ids=["telemetry", "traps", "time", "syslog", "logs"])
@pytest.mark.parametrize("command,address", [
    ("ping {a}", "203.0.113.10"), ("ping ipv6 {a}", "2001:db8:c::10"),
    ("show ip route {a}", "203.0.113.10"), ("show ipv6 route {a}", "2001:db8:c::10")])
def test_the_hosts_the_devices_send_to_are_addresses_of_the_network(lab, named, command,
                                                                    address):
    """C3900: a router's telemetry stopped, and both AI investigations of it asked to ping and
    trace to the collector its intent names; each was refused "not an address of" the network,
    so neither read anything. On another host's intent too: the far end is everyone's."""
    import json
    _ready()
    command = command.format(a=address)
    intents = dict(INTENTS, s1=dict(INTENTS["s1"],
                                    **json.loads(json.dumps(named).replace("{a}", address))))
    got = match(command, intents=intents)
    assert got["verdict"] == "allowed", got
    # With no intent naming it, and beside one that is named, it is still refused.
    near = address + "1"
    for refused in (match(command), match(command.replace(address, near), intents=intents)):
        assert refused["verdict"] == "refused", refused
        assert "is not an address of Branch" in refused["reason"], refused
        assert "(logs, traps, telemetry, time)" in refused["reason"], refused


def test_another_platforms_form_is_named_by_one_function(lab):
    """`other_platform`: what the probe leaves out and the check refuses, one comparison."""
    _ready()
    sc = scope(capabilities={"r3": NO_VLANS, "s1": (True, "measured")})
    assert "this form is cisco_ios's" in R.other_platform("ipv6_ospf_neighbor", "r3", sc)
    assert R.other_platform("ospfv3_neighbor", "r3", sc) == ""
    assert "this form is a switch's" in R.other_platform("stp", "r3", sc)
    assert R.other_platform("stp", "s1", sc) == ""
    assert R.other_platform("interfaces", "r3", sc) == "", "no platform form"
    # A platform nobody knows is not "another platform": the check refuses it in its own words.
    unknown = scope(dialects={"r3": "", "s1": "cisco_ios"})
    assert R.other_platform("ipv6_ospf_neighbor", "r3", unknown) == ""
    assert "not known" in match("show ipv6 ospf neighbor", dialects={"r3": ""})["reason"]


def test_c4523_spanning_tree_of_a_loopback_and_ios_telemetry_are_never_asked(lab):
    """C4523: s1 (IOSvL2 15.2) refused `show spanning-tree interface Loopback0` and `show
    telemetry ietf subscription all` for every account (2026-12-12), and the read set still
    offered both, so the AI spent a read on each refusal. Spanning tree is refused of a
    loopback by name before it is asked, a port still asked; the IETF telemetry brief is
    IOS-XE's form (`other_platform`, what the probe leaves out and the fix-it reads refuse),
    never offered on IOS, still offered on IOS-XE."""
    _ready()
    switch = {"r3": (True, "measured")}
    got = match("show spanning-tree interface Loopback0", capabilities=switch)
    assert got["verdict"] == "refused" and got["command"] == "", got
    assert ("Loopback0 is a loopback, and spanning tree runs on a switch's ports: this read "
            "is of a port") in got["reason"], got
    port = match("show spanning-tree interface GigabitEthernet4", capabilities=switch)
    assert port["verdict"] == "allowed", port["reason"]
    sc = scope()
    assert "this form is cisco_iosxe's" in R.other_platform("telemetry_brief", "s1", sc)
    assert R.other_platform("telemetry_brief", "r3", sc) == ""


def test_c4523_an_ospfv3_read_is_asked_only_of_a_device_that_runs_it(lab):
    """C4523: s1 (IOSvL2 15.2) refused both IPv6 OSPF forms for every account (2026-12-12),
    and an IOS router runs them, so no platform rule separates them: an OSPFv3 read is asked
    only of a device whose intent or saved configuration runs OSPFv3. r3's intent runs it on
    GigabitEthernet4; s1's runs none."""
    _ready()
    for command in ("show ipv6 ospf neighbor", "show ipv6 ospf interface GigabitEthernet0/1"):
        got = R.match(command, "s1", scope(), network=NETWORK)
        assert got["verdict"] == "refused", (command, got)
        assert "s1 runs no OSPFv3: neither its intent nor its saved configuration" in \
            got["reason"], got
    assert match("show ospfv3 neighbor")["verdict"] == "allowed"
    assert match("show ipv6 ospf interface GigabitEthernet4")["verdict"] == "allowed"
    # The platform comparison still comes first, and the probe's other_platform still says it.
    assert "this form is cisco_ios's" in match("show ipv6 ospf neighbor")["reason"]
    assert "this form is cisco_iosxe's" in R.other_platform("ospfv3_neighbor", "s1", scope())


def test_c4523_a_saved_configuration_running_ospfv3_is_read(lab):
    """A device configured past its intent is still read: s1's saved configuration with an
    OSPFv3 process (IOS's form) and r3's with only IOS-XE's (intent without it)."""
    _ready()
    goldens = dict(GOLDENS, s1=GOLDENS["s1"] + "ipv6 router ospf 1\n router-id 192.0.2.6\n")
    got = R.match("show ipv6 ospf neighbor", "s1", scope(goldens=goldens), network=NETWORK)
    assert got["verdict"] == "allowed", got["reason"]
    bare = {**INTENTS, "r3": {**INTENTS["r3"], "interfaces": [
        {k: v for k, v in i.items() if k != "ospfv3"} for i in INTENTS["r3"]["interfaces"]]}}
    assert match("show ospfv3 neighbor", intents=bare)["verdict"] == "refused"
    xe = dict(GOLDENS, r3=GOLDENS["r3"].replace(
        " ip address 192.0.2.5 255.255.255.252\n",
        " ip address 192.0.2.5 255.255.255.252\n ospfv3 1 ipv6 area 0\n"))
    assert match("show ospfv3 neighbor", intents=bare, goldens=xe)["verdict"] == "allowed"


@pytest.mark.parametrize("op,address", [("ping", "198.51.100.7"),
                                        ("ping6", "2001:db8:ffff::7"),
                                        ("traceroute", "198.51.100.7"),
                                        ("traceroute6", "2001:db8:ffff::7")])
def test_c4441_a_shapes_ping_or_traceroute_takes_the_target_rule_of_its_scope(lab, op, address):
    """C4441: the shapes' ping and traceroute point at `_target_of` (C4433), and no scope that
    asked them carried `lookups_beyond`, so their control survived as an equivalent. Kept, and
    held: the shape takes its scope's target rule, an address beyond the network only for a
    scope that says `lookups_beyond`, the network's own for every other. IPv4 beside IPv6."""
    _ready()
    ask = [{"op": op, "args": {"device": "s1", "address": address}, "why": "reach",
            "hypothesis": "the far end answers"}]
    beyond = dict(scope(ping_traceroute=True), lookups_beyond=True)
    (got,) = RL.check(R.AI_READS, ask, network=NETWORK, scope=beyond)
    assert got["verdict"] == "allowed" and address in got["requests"][0], got
    (own,) = RL.check(R.AI_READS, ask, network=NETWORK, scope=scope(ping_traceroute=True))
    assert own["verdict"] == "refused" and "is not an address of" in own["reason"], own
