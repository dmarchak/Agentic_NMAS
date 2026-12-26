"""The AI's `show` judged by the device's own grammar (C4382; the operator's decision of
2026-11-29, "Agree with your recommendation 1": every word a keyword the device offers at its
place or a typed value, safe pipes only, a short exclusion list): `router_reads.show_refusal`,
`grammar_refusal` and `grammar_of`, `cli_grammar.shipped`, on tests/test_ai_router_reads.py's
world (its `lab` and `scope`).

**The grammar here is HAND-MADE, not a capture**:
tests/fixtures/cli_grammar_handmade/cisco_iosxe__17.6.json is the probe's own walk
(`modules/cli_grammar_probe.walk`) over help written by hand in IOS's format, through
tests/test_cli_grammar_probe.py's stand-in device (its ``handmade`` field says so). The real
grammars (IOS-XE 17.6 on a C8000v, IOS 15.2 on a vIOS-L2) come from the probe's run on a lab
device and replace it; the product's folder (`cli_grammar.DIR`) is pointed at this fixture's for
each test.

r3 is an IOS-XE router whose golden names ``version 17.6`` (so the hand-made grammar is its);
s1 an IOS switch whose golden names ``version 15.2``, for which no grammar is kept (the
hand-kept families decide, the closed side). IPv6 beside IPv4 in every address case.
"""
import json
import os
import re

import pytest

from modules.ai import cli_grammar  # noqa: F401 (the module every test here reads, at import)
from modules.ai import router_reads as R
from tests.test_ai_router_reads import INTENTS, lab, scope  # noqa: F401 (the fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HANDMADE = os.path.join(ROOT, "tests", "fixtures", "cli_grammar_handmade")
GOLDENS = {"r3": "version 17.6\nhostname r3\ninterface GigabitEthernet1\ninterface "
                 "GigabitEthernet3\ninterface Loopback0\ninterface Tunnel0\n",
           "s1": "version 15.2\nhostname s1\ninterface GigabitEthernet0/1\n"}


@pytest.fixture
def grammars(monkeypatch):
    """The product's grammar folder pointed at the hand-made fixture's."""
    monkeypatch.setattr("modules.ai.cli_grammar.DIR", HANDMADE)
    return HANDMADE


def refusal(command, device="r3", **over):
    return R.command_refusal(command, device, scope(**dict({"goldens": GOLDENS}, **over)))


def test_the_fixture_says_it_is_hand_made():
    with open(os.path.join(HANDMADE, "cisco_iosxe__17.6.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    assert doc["handmade"].startswith("HAND-MADE FOR TESTS, NOT A CAPTURE")


# ── The grammar is found by platform and train ────────────────────────────────────────────────

def test_the_scope_carries_the_train_its_golden_names_and_finds_its_grammar(lab, grammars):
    sc = scope(goldens=GOLDENS)
    assert sc["devices"]["r3"]["image"] == "17.6" and sc["devices"]["s1"]["image"] == "15.2"
    assert R.grammar_of("r3", sc)["platform"] == "cisco_iosxe"
    assert R.grammar_of("s1", sc) is None, "no grammar is kept for IOS 15.2 here"


@pytest.mark.parametrize("platform,train", [("cisco_iosxe", "17.6x"), ("../x", "17.6"),
                                            ("", "17.6"), ("cisco_iosxe", "")])
def test_a_name_that_is_not_one_token_each_finds_nothing(grammars, platform, train):
    from modules.ai import cli_grammar
    assert cli_grammar.shipped(platform, train) is None


def test_a_file_of_another_format_is_not_read(tmp_path):
    from modules.ai import cli_grammar
    (tmp_path / "cisco_iosxe__17.6.json").write_text(json.dumps({"format": 99, "tree": {}}))
    assert cli_grammar.shipped("cisco_iosxe", "17.6", folder=str(tmp_path)) is None
    (tmp_path / "cisco_iosxe__17.6.json").write_text("{not json")
    assert cli_grammar.shipped("cisco_iosxe", "17.6", folder=str(tmp_path)) is None


# ── What the grammar allows ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("command", [
    # C4382's own form, as two models asked it on the walk of 2026-11-29.
    "show interfaces GigabitEthernet3 description",
    "show interfaces GigabitEthernet3 switchport",
    # IOS's abbreviations of the families' own words; the grammar's own word whole (the
    # review of 2026-11-29, MEDIUM-1: `desc` is refused below).
    "show int gi3 description",
    "show interfaces Gi1 counters | include errors",       # a safe modifier after it
    "show interfaces status",
    "show cdp neighbors GigabitEthernet1 detail",
    # An address or prefix of the network, as the families compare them (LOW-2), IPv4 ...
    # (`show ip route 198.51.100.3 longer-prefixes` stood here until the third review: where
    # the device takes a mask after an IPv4 address, a bare address is its classful network,
    # and narrows nothing without the mask; tests the real grammars' PLANTED below)
    "show ip bgp neighbors 192.0.2.6 received-routes",
    "show ip route 192.0.2.4 255.255.255.252",
    "show ipv6 route 2001:db8::7",                         # ... and IPv6
    "show ipv6 route 2001:db8::/48",
    "show bgp ipv6 unicast neighbors 2001:db8::6 advertised-routes",
    "show ip bgp neighbors 192.0.2.6 advertised-routes",
    "show bgp ipv6 unicast neighbors 2001:db8::9 routes",
    "show ip route vrf blue",
    "show vlan id 10",
    "show mac address-table address 0000.5e00.5301",
    "show version",
    "show platform",                                       # a top keyword, whole
])
def test_a_form_the_device_offers_is_allowed(lab, grammars, command):
    assert refusal(command) == "", command


@pytest.mark.parametrize("command", [
    "show interfaces GigabitEthernet3 description",
    "show ip route 198.51.100.3 longer-prefixes",
    "show bgp ipv6 unicast neighbors 2001:db8::6 dampened-routes",  # no family lists it
])
def test_without_a_grammar_the_hand_kept_families_still_decide(lab, grammars, command):
    """r3's golden names no train: no grammar, so the families refuse what they do not list."""
    why = refusal(command, goldens=dict(GOLDENS, r3=GOLDENS["r3"].split("\n", 1)[1]))
    assert why, command


def test_a_place_the_walk_did_not_reach_keeps_the_hand_kept_forms(lab, grammars):
    """The hand-made walk read `show ip ?` but not below `ospf`: the families' own forms stand,
    and a form neither holds is refused naming the grammar's gap (a read Mercury lacks)."""
    from modules.ai import missing

    assert refusal("show ip ospf neighbor") == ""
    why = refusal("show ip ospf database router")
    assert "Mercury's grammar for cisco_iosxe 17.6 does not hold what follows `show ip ospf`" \
        in why and "outside the walk's roots" in why
    assert missing.lacking(why), "recorded as a read Mercury lacks"


# ── What it refuses, and how it says so ───────────────────────────────────────────────────────

def test_a_word_the_device_does_not_offer_is_refused_naming_its_place_and_the_offers(
        lab, grammars):
    from modules.ai import missing

    why = refusal("show interfaces GigabitEthernet3 descriptoin")
    assert ("`descriptoin` (word 3 after `show`, after `show interfaces GigabitEthernet3`) is "
            "not one cisco_iosxe 17.6 offers there: it offers counters, description, "
            "switchport, status") in why, why
    assert "<cr> (the command ends here)" in why
    assert not missing.lacking(why), "the model's word, not a read Mercury lacks"


def test_an_ambiguous_abbreviation_is_refused_naming_the_words_it_begins(lab, tmp_path,
                                                                         monkeypatch):
    """Inside a family the grammar fills (since the review's HIGH-1, a word outside one is the
    families' to judge): `xe` begins both planted `xe-alpha` and `xe-beta` under `interfaces`
    (no family form begins `xe`, so the grammar's refusal is the one said)."""
    with open(os.path.join(HANDMADE, "cisco_iosxe__17.6.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    under = doc["tree"]["keywords"]["interfaces"]["node"]["keywords"]
    for word in ("xe-alpha", "xe-beta"):
        under[word] = {"help": word, "node": {"walked": True, "keywords": {}, "types": {},
                                              "slots": [], "cr": True, "pipe": True}}
    with open(tmp_path / "cisco_iosxe__17.6.json", "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    monkeypatch.setattr("modules.ai.cli_grammar.DIR", str(tmp_path))
    why = refusal("show interfaces xe")
    assert "`xe` after `show interfaces` is ambiguous" in why and "xe-alpha" in why \
        and "xe-beta" in why, why


def test_an_interface_the_golden_does_not_hold_is_refused(lab, grammars):
    why = refusal("show interfaces GigabitEthernet2 description")
    assert "GigabitEthernet2 is not an interface r3's golden holds" in why, why


def test_an_interface_of_a_type_the_place_does_not_offer_is_refused_by_the_grammar(
        lab, grammars):
    """The grammar refuses a type its place does not offer; the hand-kept families beside it
    still hold `show cdp neighbors {if}` for any interface the golden holds, so the read as a
    whole stands (the families are never narrowed by a grammar)."""
    sc = scope(goldens=GOLDENS)
    why = R.grammar_refusal(R.grammar_of("r3", sc), ["cdp", "neighbors", "Tunnel0"], "r3", sc)
    assert "Tunnel0 is an interface of a type cisco_iosxe 17.6 does not offer" in why, why
    assert R.command_refusal("show cdp neighbors Tunnel0", "r3", sc) == ""


def test_an_interface_in_two_words_is_asked_as_one(lab, grammars):
    why = refusal("show interfaces GigabitEthernet 3 description")
    assert "write the interface as one word, `GigabitEthernet3`" in why, why


@pytest.mark.parametrize("command,said", [
    ("show vlan id 5000", "5000 is outside <1-4094>"),
    ("show ip bgp neighbors 2001:db8::9", "is not one cisco_iosxe 17.6 offers there"),
    ("show bgp ipv6 unicast neighbors 192.0.2.9", "is not one cisco_iosxe 17.6 offers there"),
    ("show ipv6 route fe80::1%Gi1", "is not one cisco_iosxe 17.6 offers there"),
    ("show ip route vrf a/b", "is not one cisco_iosxe 17.6 offers there"),
    # Since the third review `regexp` itself is refused first (a word only the grammar allows,
    # nothing narrowing it); its LINE is refused wherever it stands (the test below).
    ("show ip bgp regexp _65001_", "`regexp` after `show ip bgp` is a word only cisco_iosxe"),
    ("show ip route vrf", "`show ip route vrf` is not a whole command on cisco_iosxe 17.6"),
])
def test_a_value_outside_its_slot_is_refused_ipv6_beside_ipv4(lab, grammars, command, said):
    why = refusal(command)
    assert why and said in why, (command, why)


def test_a_lines_free_text_never_fills_its_slot():
    """A LINE slot (`show ip bgp regexp LINE`) takes no value, whatever came before it."""
    fits, why, narrows = R._fills({"kind": "line", "text": "LINE"}, "_65001_")
    assert fits and "free text to the line's end, which Mercury never sends" in why, why
    assert not narrows


@pytest.mark.parametrize("command,said", [
    ("show memory statistics", "left out of the AI's reads on purpose: it prints every block"),
    ("show tech-support", "left out of the AI's reads on purpose"),
    ("show running-config", "it is show_config's"),
])
def test_what_mercury_leaves_out_stays_out_whatever_the_grammar(lab, grammars, command, said):
    assert said in refusal(command)


def _offering(*words):
    """A grammar node offering each of *words* as a whole command (and ``brief`` after it)."""
    leaf = {"walked": True, "keywords": {}, "types": {}, "slots": [], "cr": True, "pipe": True}
    return {"walked": True, "types": {}, "slots": [], "cr": False, "pipe": False,
            "keywords": {w: {"help": "", "node": dict(leaf, keywords={
                "brief": {"help": "", "node": dict(leaf)}})} for w in words}}


@pytest.mark.parametrize("words,said", [
    ("standby", "show standby takes: `show standby brief`"),
    ("standby GigabitEthernet3", "is not one of the AI's read families' forms"),
    ("vrrp", "is not one of the AI's read families' forms"),
    ("glbp", "is not one of the AI's read families:"),
    ("sdwan running-config", "is not one of the AI's read families:"),
    ("policy-map", "prints the device's configuration: it is show_config's"),
    ("parser macro", "is not one of the AI's read families:"),
    ("alias", "is not one of the AI's read families:"),
    ("event manager policy registered detail", "is not one of the AI's read families:"),
    ("aaa servers", "is not one of the AI's read families:"),
])
def test_tier_1s_planted_secrets_stay_refused_whatever_the_grammar_offers(
        lab, tmp_path, monkeypatch, words, said):
    """Tier 1's review (2026-11-14) planted each: with Mercury's account they print a secret's
    position or configuration. A grammar offering every one of them as a whole command opens
    none (`GRAMMAR_LEFT_OUT`): they are read only as the hand-kept families list them."""
    tree = _offering("standby", "vrrp", "glbp", "sdwan", "policy-map", "parser", "alias",
                     "event", "aaa")
    for w in ("sdwan", "parser", "event", "aaa"):
        tree["keywords"][w]["node"]["keywords"] = {
            k: {"help": "", "node": _offering("policy")["keywords"]["policy"]["node"]}
            for k in ("running-config", "macro", "manager", "servers")}
    (tmp_path / "cisco_iosxe__17.6.json").write_text(json.dumps(
        {"format": 1, "platform": "cisco_iosxe", "train": "17.6", "tree": tree}))
    monkeypatch.setattr("modules.ai.cli_grammar.DIR", str(tmp_path))
    why = refusal(f"show {words}")
    assert said in why, why
    if words == "policy-map":
        # A configuration form since C4435: refused before the grammar is asked, as
        # show_config's alone, under the configuration class.
        assert why.startswith("`show policy-map` prints the device's configuration"), why
    else:
        assert "is read only in the AI's listed forms" in why, why
    assert refusal("show standby brief") == "", "the listed form stands"


def test_a_switchs_form_is_still_asked_only_of_a_switch(lab, grammars):
    why = refusal("show spanning-tree summary", capabilities={"r3": (False, "declared"),
                                                              "s1": (True, "declared")})
    assert "this form is a switch's" in why, why


def test_a_devices_own_configured_names_never_ship_in_a_grammar():
    """C4389: the first captures held a VRF's name as a keyword (`show ip route vrf ?` lists
    the VRFs the device holds, each its own help). A keyword whose help is its own name and
    that the device's configuration names is left out; a real keyword whose help repeats its
    name but no configuration names (`chunk`) is kept; the paths left out are returned."""
    from modules.ai import cli_grammar as G
    tree = {"walked": True, "keywords": {
        "ip": {"help": "IP information", "node": {"walked": True, "keywords": {
            "route": {"help": "IP routing table", "node": {"walked": True, "keywords": {
                "vrf": {"help": "Display routes from a VPN Routing/Forwarding instance",
                        "node": {"walked": True, "keywords": {
                            "blue-mgmt": _leaf("blue-mgmt"), "*": _leaf("All VRFs")},
                            "types": {}, "slots": []}}}, "types": {}, "slots": []}}},
            "types": {}, "slots": []}},
        "chunk": _leaf("chunk")}, "types": {}, "slots": []}
    golden = "hostname edge1\nvrf definition blue-mgmt\n address-family ipv4\n"
    gone = G.without_configured_names(tree, golden)
    assert gone == ["ip route vrf blue-mgmt"], gone
    vrf = tree["keywords"]["ip"]["node"]["keywords"]["route"]["node"]["keywords"]["vrf"]["node"]
    assert sorted(vrf["keywords"]) == ["*"] and "chunk" in tree["keywords"]


def test_a_shipped_grammar_keeps_only_the_families_paths():
    """C4389: a VRF's name sat under `show vrf ?` (its help "VRF Name"), a place no grammar
    family runs through; a shipped grammar keeps only the families' paths, every other
    top-level keyword its own entry and nothing under it, said as not walked."""
    from modules.ai import cli_grammar as G
    tree = {"walked": True, "keywords": {
        "vrf": {"help": "VPN Routing/Forwarding instance information", "node": {
            "walked": True, "keywords": {"blue-mgmt": _leaf("VRF Name")}, "types": {},
            "slots": []}},
        "ip": {"help": "IP information", "node": {"walked": True, "keywords": {
            "route": {"help": "IP routing table", "node": {"walked": True, "keywords": {
                "summary": _leaf("Summary of all routes")}, "types": {}, "slots": []}},
            "nat": {"help": "IP NAT", "node": {"walked": True, "keywords": {
                "translations": _leaf("Translation entries")}, "types": {}, "slots": []}}},
            "types": {}, "slots": []}}}, "types": {}, "slots": []}
    gone = G.only_families(tree, R.GRAMMAR_FAMILIES)
    assert gone == 2, gone
    vrf = tree["keywords"]["vrf"]
    assert vrf["help"] and vrf["node"]["keywords"] == {} and vrf["node"]["walked"] is False
    ip = tree["keywords"]["ip"]["node"]["keywords"]
    assert "summary" in ip["route"]["node"]["keywords"], "a family's own path is kept whole"
    assert ip["nat"]["node"]["keywords"] == {}, "a place beside a family's path is not"


def test_the_shipped_grammars_hold_no_place_outside_the_families():
    """The property on the two committed captures (no device value can ride outside them)."""
    from modules.ai import cli_grammar as G
    for name in sorted(os.listdir(G.DIR)):
        with open(os.path.join(G.DIR, name), encoding="utf-8") as fh:
            tree = json.load(fh)["tree"]
        assert G.only_families(tree, R.GRAMMAR_FAMILIES) == 0, name


def _leaf(help_words):
    return {"help": help_words, "node": {"walked": True, "keywords": {}, "types": {},
                                         "slots": [], "cr": True, "pipe": True}}


@pytest.fixture
def wider(tmp_path, monkeypatch):
    """The hand-made grammar with what a real device's walk offers beyond the families: a
    top-level `route-map` (configuration) and `platform software trace` (process logs)."""
    with open(os.path.join(HANDMADE, "cisco_iosxe__17.6.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    top = doc["tree"]["keywords"]
    top["route-map"] = _leaf("route-map information")
    trace = {"walked": True, "keywords": {"trace": _leaf("trace")}, "types": {}, "slots": [],
             "cr": False, "pipe": False}
    soft = {"walked": True, "keywords": {"software": {"help": "software", "node": trace}},
            "types": {}, "slots": [], "cr": True, "pipe": True}
    top["platform"] = {"help": "platform", "node": soft}
    with open(tmp_path / "cisco_iosxe__17.6.json", "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    monkeypatch.setattr("modules.ai.cli_grammar.DIR", str(tmp_path))
    return tmp_path


@pytest.mark.parametrize("command", ["show route-map", "show platform software trace"])
def test_a_grammar_never_opens_a_keyword_the_families_do_not_fill(lab, wider, command):
    """The independent review of 2026-11-29 (HIGH-1): a grammar fills only `GRAMMAR_FAMILIES`'
    forms; a top-level keyword the device offers beyond them, or a family listed whole
    (`platform`), keeps the listed forms alone."""
    assert refusal(command), command


def test_a_family_the_grammar_fills_still_gets_its_forms(lab, wider):
    """The property's control: C4382's own form passes through the same wider grammar."""
    assert refusal("show interfaces GigabitEthernet3 description") == ""
    assert refusal("show platform") == "", "the family's listed form"


# ── The second review (2026-11-29, NOT SAFE): on the REAL shipped grammars ────────────────
# No `grammars` fixture below: `cli_grammar.DIR` is the product's own folder, so r3 (golden
# `version 17.6`) is judged by the IOS-XE 17.6 capture and s1 (`version 15.2`) by IOS 15.2's.

@pytest.mark.parametrize("device,command", [
    # HIGH-1: configuration the IOS 15.2 capture offered under `show`.
    ("s1", "show ip bgp template peer-session"),
    ("s1", "show ip bgp template peer-session BLUE"),     # a peer-session may hold a password
    ("s1", "show ip bgp template peer-policy"),
    ("s1", "show ip bg temp peer-s"),
    # (`show ip bgp dampening flap-statistics template` stood here: since the third review it
    # is refused at `dampening`, nothing narrowing it, PLANTED below; after a narrowing
    # neighbor the deep word is still refused as configuration)
    ("s1", "show ip bgp neighbors 192.0.2.5 template"),
    ("s1", "show ip bgp neighbors 192.0.2.5 policy"),      # IPv4 ...
    ("s1", "show ip bgp neighbors 2001:db8::5 policy"),    # ... and IPv6
    ("s1", "show bgp ipv6 unicast neighbors 2001:db8::5 policy"),
    ("s1", "show vlan access-map"),
    ("s1", "show vlan access-map BLUE"),
    ("s1", "show vlan filter"),
    ("s1", "show vlan access-log config"),
    ("s1", "show ip bgp community-list 1"),
    ("s1", "show interfaces history"),                     # not after an interface
    ("s1", "show interfaces GigabitEthernet0/1 users"),
    ("r3", "show interfaces GigabitEthernet1 controller"),  # "status, configuration and ..."
])
def test_configuration_the_real_grammars_offer_is_refused(lab, device, command):
    why = refusal(command, device)
    assert "is never read through a grammar" in why, (command, why)


@pytest.mark.parametrize("device,command", [
    ("s1", "show interfaces GigabitEthernet0/1 history"),  # the interface's rate history
    ("s1", "show interfaces GigabitEthernet0/1 history 60sec"),
    ("r3", "show interfaces GigabitEthernet1 history"),
    # `show ip bgp peer-group` stood here until the third review (2026-11-29): a word only the
    # grammar allows, with nothing before it narrowing the answer, is refused since (PLANTED
    # below); after a neighbor of the network such a word stands, IPv6 beside IPv4.
    ("s1", "show ip bgp neighbors 192.0.2.6 received-routes"),
    ("s1", "show ip bgp neighbors 2001:db8::6 received-routes"),
    ("s1", "show interfaces GigabitEthernet0/1 description"),
])
def test_a_read_beside_them_still_passes_on_the_real_grammars(lab, device, command):
    """The control: the same grammars still open reads that print no configuration."""
    assert refusal(command, device) == "", command


@pytest.mark.parametrize("command,whole", [
    ("show int gi3 desc", "description"),
    ("show interfaces GigabitEthernet3 sw", None),          # a family's own word: IOS's form
    ("show bgp ipv6 unicast neighbors 2001:db8::6 adv", None),  # a family takes it (C4440)
    ("show ip bgp neighbors 192.0.2.6 adv", None),          # a family takes it there
    ("show ip route 198.51.100.3 lon", "longer-prefixes"),
])
def test_a_word_only_the_grammar_allows_is_written_whole_ipv6_beside_ipv4(lab, grammars,
                                                                          command, whole):
    """The review's MEDIUM-1: a grammar is applied by platform and train, so a prefix unique on
    the image measured may name another command on another image. A word a family takes at that
    place keeps IOS's abbreviation (the families judge it as before)."""
    why = refusal(command)
    if whole is None:
        assert why == "", (command, why)
    else:
        assert "such a word is written whole" in why and f"write `{whole}`" in why, why


@pytest.mark.parametrize("command,said", [
    ("show ip route 198.51.100.7 longer-prefixes", "198.51.100.7 is not an address of"),
    ("show ip route 198.51.100.7", "198.51.100.7 is not an address of"),
    ("show ip bgp neighbors 192.0.2.9 received-routes", "192.0.2.9 is not an address of"),
    ("show ipv6 route 2001:db8:99::1", "2001:db8:99::1 is not an address of"),
    # Since the third review the grammar's own comparison is the one said (a grammar's prefix
    # lies inside a subnet of the network; the family's supernet is refused too).
    ("show ipv6 route 2001:db8:99::/48", "`2001:db8:99::/48` does not lie inside a subnet"),
    ("show bgp ipv6 unicast neighbors 2001:db8:99::9 advertised-routes",
     "2001:db8:99::9 is not an address of"),
])
def test_a_grammars_address_is_compared_with_the_network_ipv6_beside_ipv4(lab, grammars,
                                                                          command, said):
    """The review's LOW-2: a grammar's address and prefix slots make the families' comparison
    (`_of_network`, `_prefix_of_network`)."""
    why = refusal(command)
    assert said in why, (command, why)


@pytest.mark.parametrize("area", ["0.0.0.0", "198.51.100.250"])
def test_c4392_an_area_or_router_id_fills_its_slot_by_its_shape(lab, area):
    """C4392: on the real IOS-XE grammar, a slot whose help names an OSPF area ID or a router
    ID ("OSPFv3 area ID in IP address format", "neighbor router ID") takes any IPv4 address's
    shape, and narrows the answer to that area or neighbour: area 0.0.0.0 (the backbone) and
    an area or router ID no subnet of the network holds were refused as not an address of the
    network. The capture walked nothing below the area, so a command through it is now refused
    past the area, where the walk stopped, and the slots are filled by themselves as captured.
    An address slot beside them still makes the network's comparison."""
    why = refusal(f"show ospfv3 1 {area} neighbor")
    assert f"does not hold what follows `show ospfv3 1 {area} neighbor`" in why, why
    assert "198.51.100.250 is not an address of" in refusal(
        "show ip bgp neighbors 198.51.100.250 advertised-routes")
    with open(os.path.join(ROOT, "modules", "ai", "cli_grammars", "cisco_iosxe__17.6.json"),
              encoding="utf-8") as fh:
        ospfv3 = json.load(fh)["tree"]["keywords"]["ospfv3"]["node"]
    process = next(s for s in ospfv3["slots"] if s["text"] == "<1-65535>")["node"]
    area_slot = next(s for s in process["slots"] if s["kind"] == "ipv4")
    rid = next(s for s in ospfv3["keywords"]["request-list"]["node"]["slots"]
               if s["kind"] == "ipv4")
    assert (area_slot["help"], rid["help"]) == ("OSPFv3 area ID in IP address format",
                                                "neighbor router ID")
    for slot in (area_slot, rid):
        assert R._fills(slot, area, {}) == (True, "", True), slot["help"]


@pytest.mark.parametrize("command", [
    "show ip bgp", "show ip b", "show ip bgp all", "show ip bgp ipv4 unicast",
    "show ip bgp ipv6 unicast", "show bgp ipv6 unicast", "show ip bgp | include 65001",
    "show ip cef internal", "show ipv6 cef internal", "show ip ospf rib", "show ipv6 ospf rib",
    "show ospfv3 rib",
])
def test_the_heavy_forms_a_grammar_offers_are_left_out(lab, command):
    """The review's LOW-1, on the real grammars (r3's IOS-XE 17.6 offers each)."""
    assert "left out of the AI's reads on purpose" in refusal(command), command


@pytest.mark.parametrize("command", ["show ip bgp summary", "show bgp ipv6 unicast summary",
                                     "show ip cef summary", "show ip ospf neighbor"])
def test_a_narrower_read_of_them_stands(lab, command):
    assert refusal(command) == "", command


#: The review's deep words (HIGH-1, and the third review's `monitor`, a read that never ends),
#: kept here apart from the module's own lists: never in an allowed form at any place.
REVIEW_DEEP = {"template", "policy", "access-map", "filter", "access-log", "config",
               "configuration", "running-config", "startup-config", "password", "key", "secret",
               "community", "crypto", "monitor"}
#: The allowed paths of each shipped grammar, walked as the review's walk3.py does (depth 9;
#: an interface the golden's first, an address and a prefix of the network, a mask of /30).
#: Measured 2026-11-29: before the second review's fixes 532 (IOS-XE 17.6) and 1,965 (IOS
#: 15.2); after them 494 and 1,724; after the third review's shape (a word only the grammar
#: allows needs an object narrowing the answer before it, and a command beyond the families'
#: forms holds one) the counts below.
ALLOWED_PATHS = {"cisco_iosxe__17.6.json": 105, "cisco_ios__15.2.json": 264}
SAMPLE = {"ipv4": "192.0.2.5", "ipv6": "2001:db8::5", "prefix4": "192.0.2.4/30",
          "prefix6": "2001:db8::/64", "mac": "0011.2233.4455", "word": "BLUE"}
#: The sample in a slot whose help names a mask: with 192.0.2.5, the network's own /30.
SAMPLE_MASK = "255.255.255.252"
#: The kinds of value that narrow an answer in the walk (each sample above is of the network
#: and no wider than /30): an interface, an address, a prefix.
NARROWING = {"interface", "ipv4", "ipv6", "prefix4", "prefix6"}


#: C4393: every IPv4 slot's help in the shipped grammars, classified BY HAND (read 2026-12-25),
#: apart from the module's rule (`router_reads._a_mask_slot`, "help names a mask"), each by its
#: words without the device's own example (`_help_key`): a netmask after an address ...
NETMASK_HELPS = {"Network mask", "prefix mask"}
#: ... and an address, an id or a wildcard, never a netmask, whatever its words say ("IP prefix
#: <network> <mask>" is the network's own slot; a tag's wildcard is not a mask of the network).
NOT_NETMASK_HELPS = {
    "Advertising Router (as an IP address)", "Destination IPv4 address", "Destination address",
    "Destination address of session", "IP address", "IP address or hostname of ARP entry",
    "IP address or hostname of ARP track entry", "IP address to display route information",
    "IP prefix <network> <mask>", "IPv4 prefix",
    "Link state ID (as an IP address)", "Neighbor ID", "Neighbor IPv4 address",
    "Neighbor address", "Neighbor to display information about",
    "Network in the BGP routing table to display", "Network prefix",
    "Network to display information about or hostname", "Next-hop ip address",
    "OSPF area ID in IP address format", "OSPFv3 area ID in IP address format",
    "Port channel neighbor IPv4 address", "Show events relating to this prefix",
    "Source IPv4 address", "Source address", "Source address of session",
    "Source wildcard bits", "Specific local EID prefix/address",
    "Specific remote EID prefix/address", "Specify nexthop",
    "Tag Wildcard mask", "Tag in Dotted Decimal",
    "neighbor router ID", "prefix of entries to show", "update-group member address"}


def _help_key(slot) -> str:
    """A slot's help without the example the device prints after it ("eg, ...", "e.g., ..."):
    the words that say what the slot takes."""
    return re.split(r",? e\.?g\.?,", str(slot.get("help") or ""))[0].strip()


def _a_mask_slot(slot) -> bool:
    """The walk's own classification (C4393): the hand's, never the module's rule."""
    return slot.get("kind") == "ipv4" and _help_key(slot) in NETMASK_HELPS


def _ipv4_slots(node, out, depth=0):
    """Every IPv4 slot under *node*, walked as `_paths` walks."""
    if not isinstance(node, dict) or not node.get("walked") or node.get("error") or depth > 9:
        return
    for e in (node.get("keywords") or {}).values():
        _ipv4_slots((e or {}).get("node") or {}, out, depth + 1)
    if node.get("types") and node.get("after_interface"):
        _ipv4_slots(node["after_interface"], out, depth + 1)
    for s in node.get("slots") or ():
        if s.get("kind") == "ipv4":
            out.append(s)
        _ipv4_slots(s.get("node") or {}, out, depth + 1)


def test_c4393_every_ipv4_slot_is_classified_by_hand_and_the_module_errs_only_safe():
    """C4393: a slot the module's rule misclassified passed both the walk and the module, the
    walk asking the same rule. Every IPv4 slot of every shipped grammar is classified by hand
    above (a new help fails here until it is read), and where the module's rule differs it
    only treats an address slot as a netmask, refusing an address there, never the other way
    (a netmask slot read as an address would count as narrowing the answer)."""
    from modules.ai import cli_grammar as G
    from modules.ai import router_reads as RR
    slots = []
    for name in sorted(os.listdir(G.DIR)):
        with open(os.path.join(G.DIR, name), encoding="utf-8") as fh:
            _ipv4_slots(json.load(fh)["tree"], slots)
    assert len(slots) >= 300, len(slots)              # a floor: the walk reached the grammars
    helps = {_help_key(s) for s in slots}
    unread = helps - NETMASK_HELPS - NOT_NETMASK_HELPS
    assert not unread, f"classify each by hand: {sorted(unread)}"
    assert not NETMASK_HELPS & NOT_NETMASK_HELPS
    unsafe = sorted({_help_key(s) for s in slots
                     if _a_mask_slot(s) and not RR._a_mask_slot(s)})
    assert unsafe == [], f"the module reads a netmask slot as an address: {unsafe}"
    # The module's safe-side differences, as read today: a tag's wildcard and the opaque
    # LSAs' prefix slot, each refused an address by the module.
    stricter = sorted({_help_key(s) for s in slots
                       if RR._a_mask_slot(s) and not _a_mask_slot(s)})
    assert stricter == ["IP prefix <network> <mask>", "Tag Wildcard mask"], stricter


def _paths(node, words, out, depth=0):
    """Every whole command under *node*: ``[(word, help, kind, after an interface)]``, kind
    ``keyword``, ``interface`` or the slot's kind (``mask`` for a slot whose help names one)."""
    if not isinstance(node, dict) or not node.get("walked") or node.get("error") or depth > 9:
        return
    if node.get("cr"):
        out.append(list(words))
    after = bool(words) and words[-1][2] == "interface"
    for k, e in (node.get("keywords") or {}).items():
        _paths((e or {}).get("node") or {},
               words + [(k, (e or {}).get("help") or "", "keyword", after)], out, depth + 1)
    if node.get("types") and node.get("after_interface"):
        _paths(node["after_interface"], words + [("<IF>", "", "interface", after)], out,
               depth + 1)
    for s in node.get("slots") or ():
        kind = "mask" if _a_mask_slot(s) else s.get("kind")
        v = (str(s.get("low", 1)) if kind == "range" else SAMPLE_MASK if kind == "mask"
             else SAMPLE.get(kind))
        if v is not None:
            _paths(s.get("node") or {"walked": True, "cr": True},
                   words + [(v, "", kind, after)], out, depth + 1)


def _family_matches(pat, before) -> bool:
    return all((p[0] == "{") == (k != "keyword") and (p[0] == "{" or p == w)
               for p, (w, _h, k, _a) in zip(pat, before))


def _a_family_word(before, word) -> bool:
    """Whether a hand-kept family's form holds *word* right after *before*, compared here."""
    for family, tails in R.SHOW_FAMILIES:
        for tail in tails:
            pat = f"{family} {tail}".split()
            if len(pat) > len(before) and pat[len(before)] == word \
                    and _family_matches(pat, before):
                return True
    return False


def _narrowed(before) -> bool:
    return any(k in NARROWING for _w, _h, k, _a in before)


def test_every_word_only_a_shipped_grammar_allows_comes_after_an_object_narrowing_it(lab):
    """The third review's shape (2026-11-29, NOT SAFE: word lists kept leaving classes open),
    on every shipped grammar: every whole command its tree holds is asked of the device whose
    train it is, and every one allowed beyond the hand-kept families' forms holds an
    interface, an address or a prefix of the network, before each keyword no family takes at
    its place (judged here by the walk's own kinds, apart from the module). No review deep word
    is in any. Each grammar's allowed count is stated (the floor: a walk that reached nothing
    would pass)."""
    from modules.ai import cli_grammar as G
    sc = scope(goldens=GOLDENS)
    devices = {"cisco_iosxe": "r3", "cisco_ios": "s1"}
    counts, found = {}, []
    for name in sorted(os.listdir(G.DIR)):
        with open(os.path.join(G.DIR, name), encoding="utf-8") as fh:
            doc = json.load(fh)
        host = devices[doc["platform"]]
        assert R.grammar_of(host, sc)["train"] == doc["train"], name
        ifname = sc["devices"][host]["interfaces"][0]
        paths = []
        _paths(doc["tree"], [], paths)
        allowed = 0
        for p in paths:
            command = "show " + " ".join(ifname if w == "<IF>" else w for w, _h, _k, _a in p)
            if R.command_refusal(command, host, sc):
                continue
            allowed += 1
            for w, _h, k, _a in p:
                if k == "keyword" and w.lower() in REVIEW_DEEP:
                    found.append(f"{name}: {command} (`{w}`, a deep word)")
            if not R.family_refusal(command.split()[1:], host, sc):
                continue                                       # a hand-kept family's form
            for i, (w, _h, k, _a) in enumerate(p):
                if k == "keyword" and not _a_family_word(p[:i], w) and not _narrowed(p[:i]):
                    found.append(f"{name}: {command} (`{w}` with nothing narrowing it)")
                    break
            else:
                if not _narrowed(p):
                    found.append(f"{name}: {command} (not a family's form, and nothing "
                                 "narrows it)")
        counts[name] = allowed
        assert allowed > 100, (name, allowed)
    assert found == [], found[:20]
    assert counts == ALLOWED_PATHS, counts


#: What each planted refusal says (`router_reads.grammar_refusal`'s own words).
NOT_NARROWED = "is read only after an object narrowing the answer"
NEVER = "is never read through a grammar"
WIDE = "prefix a grammar's place takes"
OUTSIDE = "does not lie inside a subnet"
LEFT_OUT = "left out of the AI's reads on purpose"


@pytest.mark.parametrize("device,command,said", [
    # Packets' bytes (help "Packets received with a bad checksum"), IOS-XE 17.6 ...
    ("r3", "show ospfv3 bad-checksum", NEVER),
    ("r3", "show ipv6 ospf bad-checksum", NEVER),
    # ... and after an interface, which narrows it: help naming packets stays out.
    ("r3", "show interfaces GigabitEthernet1 stats", NEVER),
    ("s1", "show interfaces GigabitEthernet0/1 stats", NEVER),
    # A read that never ends ("Show interface continuously"), even after its interface.
    ("r3", "show interfaces GigabitEthernet1 monitor", NEVER),
    # A device's log buffer outside Loki ("Log Buffer", "Event log").
    ("s1", "show ip arp inspection log", NOT_NARROWED),
    ("r3", "show ospfv3 events", NEVER),
    ("s1", "show ipv6 cef events summary", NOT_NARROWED),
    # Whole tables: a word only the grammar allows, with nothing narrowing it.
    ("r3", "show ip bgp detail", NOT_NARROWED),
    ("s1", "show ip bgp detail", NOT_NARROWED),
    ("r3", "show ip bgp paths", NOT_NARROWED),
    ("s1", "show ip bgp version 1", NOT_NARROWED),
    ("s1", "show ip bgp version recent 1", NOT_NARROWED),
    ("s1", "show ip bgp vpnv4 all", NOT_NARROWED),
    ("s1", "show ip bgp vpnv4 all 192.0.2.5", NOT_NARROWED),  # narrowed only after the word
    ("s1", "show ip bgp l2vpn evpn", NOT_NARROWED),
    ("s1", "show ip bgp all detail", NOT_NARROWED),
    ("s1", "show ip bgp all", LEFT_OUT),
    ("r3", "show ip bgp cidr-only", NOT_NARROWED),
    ("r3", "show ip bgp labels", NOT_NARROWED),
    ("s1", "show ip bgp rpki table", NOT_NARROWED),
    ("s1", "show ip bgp peer-group", NOT_NARROWED),
    ("s1", "show ip bgp dampening flap-statistics template", NOT_NARROWED),
    ("r3", "show ip cef detail", NOT_NARROWED),
    ("r3", "show ip cef platform", NOT_NARROWED),
    ("s1", "show ip cef non-recursive internal", NOT_NARROWED),
    # A command ending where no family's form ends, its words all families' words.
    ("s1", "show mac address-table", NOT_NARROWED),
    # An IPv4 address where the device takes a mask after it: without the mask the device
    # reads the address's classful network (a class A address's is a /8).
    ("s1", "show ip route 192.0.2.5 longer-prefixes", NOT_NARROWED),
    ("s1", "show ip bgp 192.0.2.5 bestpath", NOT_NARROWED),
    ("s1", "show ip cef 192.0.2.5 platform", NOT_NARROWED),
    # A value where a family takes another kind (`vlan id {vlan}`; the grammar's slot is a
    # name, "ISL VLAN IDs 1-4094"): every VLAN.
    ("s1", "show vlan id 1-4094", NOT_NARROWED),
    # A `/0` prefix, a prefix wider than /16 or /48, a 0.0.0.0 mask: never a grammar's value.
    ("s1", "show ip bgp 0.0.0.0/0 longer-prefixes", WIDE),
    ("r3", "show ip bgp 0.0.0.0/0 longer-prefixes", WIDE),
    ("s1", "show bgp ipv6 unicast ::/0 longer-prefixes", WIDE),
    ("s1", "show ipv6 route ::/0 longer-prefixes", WIDE),
    ("r3", "show ipv6 route ::/0 longer-prefixes", WIDE),
    ("s1", "show ip route 192.0.2.5 0.0.0.0 longer-prefixes", WIDE),
    ("s1", "show ip bgp 192.0.2.5 0.0.0.0 longer-prefixes", WIDE),
    ("s1", "show ip route 192.0.2.5 255.0.0.0 longer-prefixes", WIDE),
    ("s1", "show ip bgp 192.0.0.0/8 longer-prefixes", WIDE),
    ("s1", "show bgp ipv6 unicast 2001:db8::/32 longer-prefixes", WIDE),
    # A supernet of a held prefix inside the bounds: not a prefix of the network here.
    ("s1", "show ip bgp 192.0.2.0/24 longer-prefixes", OUTSIDE),
    ("s1", "show ip route 192.0.2.5 255.255.0.0 longer-prefixes", OUTSIDE),
    ("s1", "show bgp ipv6 unicast 2001:db8::/48 longer-prefixes", OUTSIDE),
    ("s1", "show ipv6 route 2001:db8::/48 longer-prefixes", OUTSIDE),
])
def test_the_third_reviews_planted_reads_are_refused_ipv6_beside_ipv4(lab, device, command,
                                                                      said):
    """The second re-review's planted commands, on the real shipped grammars, each refused for
    its own reason."""
    why = refusal(command, device)
    assert said in why, (command, why)


@pytest.mark.parametrize("device,command", [
    ("r3", "show interfaces GigabitEthernet3 description"),   # C4382's own form, both grammars
    ("s1", "show interfaces GigabitEthernet0/1 description"),
    ("s1", "show ip route 192.0.2.5 255.255.255.252 longer-prefixes"),
    ("s1", "show ip bgp 192.0.2.4/30 longer-prefixes"),
    ("s1", "show ip bgp 192.0.2.5/32 longer-prefixes"),        # an exact host address counts
    ("s1", "show bgp ipv6 unicast 2001:db8::/64 longer-prefixes"),
    ("s1", "show bgp ipv6 unicast 2001:db8::5/128 longer-prefixes"),
    ("s1", "show ipv6 route 2001:db8::/64 longer-prefixes"),
    ("s1", "show ip bgp neighbors 192.0.2.6 received-routes"),
    ("s1", "show ip bgp neighbors 2001:db8::6 received-routes"),
    # The families' own forms are the families' to judge, as before (a /0 there is the one
    # entry for the default route, never the routes under it).
    ("s1", "show ip bgp 0.0.0.0/0"),
    ("s1", "show ip route 192.0.2.5 0.0.0.0"),
    ("s1", "show ipv6 route 2001:db8::/48"),
])
def test_a_narrowed_read_still_passes_on_the_real_grammars_ipv6_beside_ipv4(lab, device,
                                                                           command):
    """The planted table's control: the same grammars still open each narrowed read."""
    assert refusal(command, device) == "", (command, refusal(command, device))


#: Every `SHOW_FAMILIES` form gave this verdict on main (d8220c83e, the review's 429 cases,
#: 2026-11-29): allowed, whole and abbreviated, on each grammar and on a device with none, but
#: the IOS-XE telemetry form asked of an IOS device.
_FAMILY_IFS = {"cisco_iosxe": ["GigabitEthernet1", "GigabitEthernet3", "Loopback0", "Tunnel0"],
               "cisco_ios": ["GigabitEthernet0/1", "Vlan10", "Loopback0", "Port-channel1"]}
_FAMILY_VALUES = {"a4": "192.0.2.6", "a6": "2001:db8::6", "p4": "192.0.2.0/24",
                  "p6": "2001:db8::/48", "mask": "255.255.255.0", "vlan": "10", "n": "1",
                  "sub": "101", "mac": "0011.2233.4455", "name": "BLUE"}
_MAINS_REFUSALS = {("cisco_ios", "15.2", "show telemetry internal connection"),
                   ("cisco_ios", "15.2", "show tele inte conn")}


def _family_cases():
    for platform, train in (("cisco_iosxe", "17.6"), ("cisco_ios", "15.2"), ("cisco_iosxe", "")):
        for family, tails in R.SHOW_FAMILIES:
            for tail in tails:
                words = [(_FAMILY_IFS[platform][0] if w == "{if}" else _FAMILY_VALUES[w[1:-1]])
                         if w.startswith("{") else w for w in f"{family} {tail}".split()]
                whole = "show " + " ".join(words)
                short = "show " + " ".join(w[:4] if w.isalpha() and len(w) > 4 else w
                                           for w in words)
                for command in (whole, short):
                    yield platform, train, command


def test_every_family_form_keeps_mains_verdict_whole_and_abbreviated(lab):
    """The shape narrows only what a grammar alone allows: each hand-kept form, whole and with
    its words cut to four letters, is judged as on main, on both shipped grammars and on a
    device with none."""
    got = {}
    for platform, train, command in _family_cases():
        sc = {"devices": {"d": {"dialect": platform, "image": train,
                                "interfaces": _FAMILY_IFS[platform],
                                "peers": ["192.0.2.6", "2001:db8::6"], "subscriptions": ["101"],
                                "switch": True, "vlan_database": True}},
              "prefixes": ["192.0.2.0/24", "2001:db8::/32"], "network": "n"}
        got[(platform, train, command)] = R.command_refusal(command, "d", sc)
    assert len(got) >= 400, len(got)
    refused = {k for k, why in got.items() if why}
    assert refused == _MAINS_REFUSALS, sorted(refused - _MAINS_REFUSALS)[:10]


@pytest.mark.parametrize("command", ["show ip bgp", "show bgp ipv6 unicast",
                                     "show ip bgp ipv4 unicast", "show ip bgp all"])
def test_the_assistant_reads_a_whole_bgp_table_and_no_other_scope_does(lab, command):
    """C4440 (the operator's "verify the plan", 2026-12-02 22:24 Denver: r3's and r4's `show
    bgp ipv6 unicast` refused as heavy, the operator's "Don't limit number of reads, tokens"):
    a scope that says `engine_bounds` (the toolbar assistant's) reads the whole table, on the
    real grammar, cut to the model's room by the read loop; every other scope keeps it left
    out (the control, `test_the_heavy_forms_a_grammar_offers_are_left_out`'s)."""
    assistant = dict(scope(goldens=GOLDENS), engine_bounds=True)
    assert R.command_refusal(command, "r3", assistant) == "", command
    assert "left out of the AI's reads on purpose" in refusal(command), command


@pytest.mark.parametrize("command", [
    "show bgp ipv6 unicast neighbors 2001:db8::6 advertised-routes",
    "show bgp ipv6 unicast neighbors 2001:db8::6 received-routes",
    "show ip bgp neighbors 192.0.2.6 advertised-routes",
    "show ip bgp neighbors 192.0.2.6 received-routes",
])
def test_a_neighbours_advertised_and_received_routes_are_read_past_the_stalled_walk(
        lab, command):
    """C4440 (read:26 and read:27 of that turn: `... neighbors <a6> advertised-routes`
    refused because r3's shipped IOS-XE 17.6 grammar holds nothing past `show bgp ipv6 unicast
    neighbors`, its walk having stalled, C4434): the hand-kept family lists each, so the real
    grammar's gap no longer refuses it. IPv6 beside IPv4."""
    assert refusal(command) == "", command


@pytest.mark.parametrize("command,config", [
    ("show i b", False),                       # an abbreviation: allowing by resemblance is not
    ("show b i u", False),
    ("show ip bgp", True),                     # as show_config's: not a configuration form
    ("show bgp ipv6 unicast", True),
])
def test_the_whole_table_is_its_whole_words_and_never_a_configuration_read(lab, command,
                                                                            config):
    """The independent review of 2026-12-02 (C4446): C4440's early return allowed a whole
    table by any abbreviation, past the family and the grammar, and as `show_config`'s, so
    device state's table went out under the configuration class while device state was off.
    Only the whole words, and only as `show`'s."""
    assistant = dict(scope(goldens=GOLDENS), engine_bounds=True)
    assert R.command_refusal(command, "r3", assistant, config=config) != "", command
