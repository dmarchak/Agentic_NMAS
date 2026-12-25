"""Heal to intent's decision (`modules/heal/kinds.py`, `guards.py`, `decide.py`,
`decisions.py`, and `attention.heal_source`; board H, part H3, docs/HEAL_TO_INTENT.md sections
2, 4 to 7 and 11, N4, N5, N9, N12 and N13), no network, no device, a fake clock.

- **The intersection rule:** a line is healed only if it departed from both the golden and
  intent; an intent edit not deployed, a golden behind, and a golden that departs from intent
  are each left out and counted.
- **Units (N13):** one feature on one section, by the parser's grouping (R3's two lines one
  unit); a departed stanza one unit; a single-valued setting changed one unit.
- **Kinds and tiers:** every row of section 5 with a planted case (N4: every ACL Tier 4; N9: a
  secret added back Tier 2, a routing key removed Tier 1, masked); the strictest unit's tier is
  the incident's; an unmeasured removal blocked naming the probe; IPv4 and IPv6 routes.
- **The guards, in order,** each shown applying with both operands; a halt in force; a halt
  only in AUTO; lifted only by a person with a reason.
- **The outcomes:** heal (AUTO, a kind allowed), would heal (dry run, or a kind not allowed),
  propose (Tier 2), can't fix (Tiers 3 and 4, blocked, a program that would cut Mercury's
  path), nothing to heal; the person named (N12).
- **The program, one computation,** its hash recomputable by H4 and moving with the device.
- **The record:** masked lines only, never a secret; Right / Wrong by a verified person, counted
  per kind; the seams H4 and H5 take, each once.
- **The drift row carries the dry-run record** (`attach_to`), keeping its own action.
"""
import json

import pytest

from tests.test_heal_policy import T0, auto, confirm, iso, mark
from tests.test_sdn_connections import networks  # the fixture, named by each test below
from tests.test_heal_triggers import _Lazy

K, GD, DC, DS, I = (_Lazy("kinds"), _Lazy("guards"), _Lazy("decide"), _Lazy("decisions"),
                    _Lazy("incidents"))
PLATFORM = "cisco_iosxe"
PERSON = {"by": "op@example.com", "actor_verified": "access", "person": True}

GOLDEN = """hostname edge-b
interface GigabitEthernet1
 description management
 ip address 192.0.2.6 255.255.255.252
interface GigabitEthernet2
 description to leaf
 ip address 192.0.2.13 255.255.255.252
interface GigabitEthernet4
 description to core
 ip address 192.0.2.9 255.255.255.252
 ip ospf cost 10
router ospf 1
 router-id 192.0.2.6
 network 192.0.2.8 0.0.0.3 area 0
event manager applet HB
 event timer watchdog time 60
 action 1 syslog msg heartbeat
logging host 192.0.2.50
"""


def changed(*pairs, base=GOLDEN):
    out = base
    for old, new in pairs:
        assert old in out, old
        out = out.replace(old, new)
    return out


ROUTE4 = "ip route 192.0.2.128 255.255.255.128 192.0.2.10\n"
ROUTE6 = "ipv6 route 2001:db8:9::/48 2001:db8:0:7::2\n"


def classify(running, golden=GOLDEN, intended=GOLDEN, **kw):
    return K.classify(golden, running, intended, platform=PLATFORM, mgmt_ip="192.0.2.6", **kw)


@pytest.fixture(autouse=True)
def no_host_addresses(monkeypatch):
    """This host's addresses, for the manager's routes: outside every test route."""
    monkeypatch.setattr("modules.nsot.removal.host_addresses", lambda: ["192.0.2.60"])


# ── The intersection rule ───────────────────────────────────────────────────────────────────

class TestTheIntersection:
    def test_a_missing_line_both_hold_is_healed(self):
        got = classify(changed(("logging host 192.0.2.50\n", "")))
        (u,) = got["units"]
        assert (u["op"], u["kind"], u["tier"]) == ("add", "missing_line", 1)

    def test_an_intent_edit_not_deployed_is_never_healed(self):
        got = classify(GOLDEN, intended=GOLDEN + "ntp server 192.0.2.51\n")
        assert got["units"] == [] and got["left_out"]["intent_only"] == 1

    def test_a_line_the_device_and_intent_hold_and_the_golden_lacks_is_left(self):
        got = classify(GOLDEN + "ntp server 192.0.2.51\n",
                       intended=GOLDEN + "ntp server 192.0.2.51\n")
        assert got["units"] == [] and got["left_out"]["golden_behind"] == 1

    def test_a_line_the_golden_holds_and_intent_lacks_is_not_put_back(self):
        got = classify(changed(("logging host 192.0.2.50\n", "")),
                       intended=changed(("logging host 192.0.2.50\n", "")))
        assert got["units"] == [] and got["left_out"]["golden_not_intent"] == 1

    def test_a_raw_read_is_compared_in_the_golden_s_stored_form(self):
        raw = "! NVRAM config last updated at 10:00:00 UTC Mon Nov 2 2026\n" + GOLDEN
        assert classify(raw)["units"] == []


# ── Units (N13) ─────────────────────────────────────────────────────────────────────────────

class TestUnits:
    def test_the_parser_groups_one_feature_on_one_interface(self):
        """R3: the authentication mode and its key are one unit, removed together."""
        got = classify(changed((" ip ospf cost 10\n", " ip ospf cost 10\n ip ospf "
                                "authentication message-digest\n ip ospf message-digest-key 1 "
                                "md5 S3cretKey\n")))
        (u,) = got["units"]
        assert u["op"] == "remove" and len(u["remove"]) == 2
        # C2839 (the operator, 2026-11-09): routing authentication added outside intent is a
        # security control, so removing it is Tier 2, a person's; it was Tier 1 by N9.
        assert (u["kind"], u["tier"]) == ("security_control", 2), u

    def test_two_features_on_one_interface_are_two_units(self):
        got = classify(changed((" ip ospf cost 10\n", " ip ospf cost 10\n load-interval 30\n"
                                " ip ospf authentication message-digest\n")))
        assert len(got["units"]) == 2

    def test_outside_an_interface_each_multi_valued_line_is_its_own_unit(self):
        got = classify(GOLDEN + ROUTE4 + ROUTE6)
        assert len(got["units"]) == 2
        got = classify(changed((" network 192.0.2.8 0.0.0.3 area 0\n",
                                " network 192.0.2.8 0.0.0.3 area 0\n network 192.0.2.16 0.0.0.3 "
                                "area 0\n network 192.0.2.20 0.0.0.3 area 0\n")))
        assert len(got["units"]) == 2

    def test_a_departed_stanza_is_one_unit_with_its_lines(self):
        got = classify(changed(("event manager applet HB\n event timer watchdog time 60\n"
                                " action 1 syslog msg heartbeat\n", "")))
        (u,) = got["units"]
        assert u["stanza"] and u["op"] == "add" and len(u["add"]) == 3

    def test_a_single_valued_setting_changed_is_one_changed_unit(self):
        got = classify(changed((" ip ospf cost 10\n", " ip ospf cost 50\n")))
        (u,) = got["units"]
        assert (u["op"], u["kind"]) == ("change", "changed_line")
        assert [l for _c, l in u["add"]] == [" ip ospf cost 10"]

    def test_feature_of_reads_the_parse_not_the_text(self):
        a = K.feature_of(PLATFORM, ("interface GigabitEthernet4",),
                         " ip ospf authentication message-digest")
        b = K.feature_of(PLATFORM, ("interface GigabitEthernet4",),
                         " ip ospf message-digest-key 1 md5 x")
        c = K.feature_of(PLATFORM, ("interface GigabitEthernet4",), " description x")
        assert a["feature"] == b["feature"] and not a["single"]
        assert c["single"] and c["feature"] != a["feature"]


# ── Kinds and tiers (section 5) ─────────────────────────────────────────────────────────────

GI2 = " description to leaf\n ip address 192.0.2.13 255.255.255.252\n"


class TestKinds:
    @pytest.mark.parametrize("route", [ROUTE4, ROUTE6])
    def test_an_added_static_route_is_tier_1_and_its_measured_removal_named(self, route):
        got = classify(GOLDEN + route)
        (u,) = got["units"]
        assert (u["kind"], u["tier"], u["blocked"]) == ("added_line", 1, "")
        assert got["removal_ids"] == u["removal_ids"] != []

    def test_admin_down_where_intent_says_up(self):
        got = classify(changed((GI2, GI2 + " shutdown\n")))
        assert got["units"][0]["kind"] == "admin_down"

    @pytest.mark.parametrize("added", [
        "ip access-list extended EDGE\n 10 permit tcp any any\n",
        "access-list 101 permit ip any any\n"])
    def test_every_acl_is_security_acl_tier_2_c2839(self, added):
        # C2839 (the operator, 2026-11-09): every ACL is still its own kind (N4), now Tier 2,
        # a proposal; it was Tier 4.
        got = classify(GOLDEN + added)
        assert (got["kind"], got["tier"]) == ("security_acl", 2)

    def test_an_acl_binding_is_security_acl_tier_2(self):
        got = classify(changed((GI2, GI2 + " ip access-group 101 in\n")))
        assert (got["kind"], got["tier"]) == ("security_acl", 2)

    @pytest.mark.parametrize("added", ["username audit privilege 15 secret 9 $9$abc\n",
                                       "snmp-server community Pub1ic RO\n",
                                       "aaa new-model\n"])
    def test_credentials_and_aaa_are_tier_4(self, added):
        assert classify(GOLDEN + added)["kind"] == "credentials"

    def test_the_management_interface_is_tier_4(self):
        got = classify(changed((" description management\n", " description mgmt\n")))
        assert (got["kind"], got["tier"]) == ("management_path", 4)

    def test_a_route_that_may_be_the_managers_is_tier_4(self, monkeypatch):
        monkeypatch.setattr("modules.nsot.removal.host_addresses", lambda: ["192.0.2.130"])
        got = classify(GOLDEN + ROUTE4)
        assert got["kind"] == "management_path", got["units"]

    def test_a_qos_policy_is_tier_2(self):
        got = classify(changed((GI2, GI2 + " service-policy output SHAPE\n")))
        assert (got["kind"], got["tier"]) == ("qos_policy", 2)

    def test_a_router_id_changed_is_a_process_reset(self):
        got = classify(changed((" router-id 192.0.2.6\n", " router-id 192.0.2.99\n")))
        assert (got["kind"], got["tier"]) == ("process_reset", 2)

    def test_c2447_an_ospfv3_router_id_changed_is_one_process_reset(self):
        """`router ospfv3`, which the parser leaves unmodelled: its router-id is one setting,
        changed as one unit, never a missing line and an added one."""
        golden = GOLDEN + "router ospfv3 1\n router-id 192.0.2.7\n!\n"
        got = classify(golden.replace(" router-id 192.0.2.7", " router-id 192.0.2.98"),
                       golden=golden, intended=golden)
        assert (got["kind"], got["tier"]) == ("process_reset", 2)
        assert [(u["op"], u["chain"], u["lines"]) for u in got["units"]] == [
            ("change", ["router ospfv3 1"], [" router-id 192.0.2.7", " router-id 192.0.2.98"])]

    def test_a_secret_added_back_is_tier_2_n9(self):
        golden = changed((" ip ospf cost 10\n", " ip ospf cost 10\n ip ospf message-digest-key "
                          "1 md5 S3cretKey\n"))
        got = classify(GOLDEN, golden=golden, intended=golden)
        assert (got["kind"], got["tier"]) == ("secret_added_back", 2)

    def test_a_cause_spanning_devices_is_tier_4(self):
        assert classify(GOLDEN + ROUTE4, related=True)["kind"] == "multi_device"

    def test_an_unmeasured_removal_is_blocked_naming_the_probe(self):
        # A line no measured shape covers (the OSPF authentication shapes, this test's example
        # until 2026-11-07, are measured exact now: C2373).
        got = classify(changed((" ip ospf cost 10\n", " ip ospf cost 10\n ip ospf "
                                "hello-interval 5\n")))
        assert got["blocked"]["why"].startswith("no measured shape covers this line")
        assert "nmas-removal-probe" not in got["blocked"]["why"], "C3506: no host command"

    def test_the_strictest_unit_is_the_incidents_tier(self):
        # An account is Tier 4 (an ACL, this test's example until C2839, is Tier 2 now).
        got = classify(GOLDEN + ROUTE4 + "username audit privilege 15 secret 9 $9$abc\n")
        assert (got["tier"], got["kind"]) == (4, "credentials")
        got = classify(GOLDEN + ROUTE4 + "access-list 101 permit ip any any\n")
        assert (got["tier"], got["kind"]) == (2, "security_acl")

    def test_the_tiers_are_a_ceiling_in_code_matching_the_policy(self):
        from modules.heal.actions import LAB_ONLY_AUTO, NOT_BUILT, tier_of
        from modules.heal.policy import SECURITY_KINDS, TIER1_KINDS, TIER2_KINDS

        # An action kind (19.4, H19) is in the tier table before its operation is built, and
        # no policy may name it until then; once built it must be in the policy's lists. A kind
        # Auto only on a network marked lab (N16, H21: the session clear) is Tier 2 elsewhere,
        # so it is in both. C2839's security kinds are Tier 2 and always proposed, never a
        # setting, so they are in no policy list.
        built = {k: t for k, t in K.TIER.items() if k not in NOT_BUILT}
        assert {k for k, t in built.items() if t == 1} == set(TIER1_KINDS)
        assert {k for k, t in built.items() if t == 2} | set(LAB_ONLY_AUTO) == \
            set(TIER2_KINDS) | set(SECURITY_KINDS)
        assert not set(SECURITY_KINDS) & set(TIER2_KINDS + TIER1_KINDS)
        assert all(K.TIER[k] == 2 for k in SECURITY_KINDS)
        assert all(tier_of(k, False) == 2 for k in LAB_ONLY_AUTO)
        assert set(NOT_BUILT) <= set(K.TIER)
        assert not set(NOT_BUILT) & set(TIER1_KINDS + TIER2_KINDS)

    def test_a_record_holds_masked_lines_only(self):
        got = classify(changed((" ip ospf cost 10\n", " ip ospf cost 10\n ip ospf "
                                "authentication message-digest\n ip ospf message-digest-key 1 "
                                "md5 S3cretKey\n")))
        assert "S3cretKey" not in json.dumps([K.masked_unit(u) for u in got["units"]])


class TestTheTierDecidesWithoutAPerson:
    """`decide._tier` (C2900: mutation-nightly #72's five survivors, the operator's "review and
    kill its survivors ... because _tier decides what Mercury does without a person"): the tier
    each unit's kind takes, read where a Tier 2 incident becomes a proposal or a can't-fix."""

    def test_each_kind_takes_its_table_tier_and_an_unknown_kind_the_strictest(self):
        assert all(DC._tier(k) == t for k, t in K.TIER.items())
        # A kind the table does not hold is Tier 4, never Tier 2 or below: an unknown kind is
        # never fixed or proposed without a person (kills `TIER.get(kind, None)`, `(kind, )`
        # and `(kind, 5)`).
        assert DC._tier("a_kind_no_table_holds") == 4
        assert max(K.TIER.values()) == 4, "4 is the strictest tier there is"

    def test_a_tier_2_kind_the_policy_does_not_propose_is_a_can_t_fix_naming_it(self):
        # A router-id changed: a fix that takes effect only through a process reset (Tier 2).
        c = classify(changed((" router-id 192.0.2.6\n", " router-id 192.0.2.7\n")))
        assert (c["tier"], c["kind"]) == (2, "process_reset")
        outcome, words = DC._outcome({"mode": "auto"}, c, [], [])
        assert outcome == "cant_fix", words
        assert K.KIND_WORDS["process_reset"] in words, "the kind not proposed is named"
        # Proposed by the policy, the same incident is a proposal: a person decides by hash.
        outcome, _words = DC._outcome({"mode": "auto"}, c, [], ["process_reset"])
        assert outcome == "propose"

    def test_a_kind_the_table_does_not_hold_is_not_counted_a_missing_tier_2_kind(self):
        c = classify(changed((" router-id 192.0.2.6\n", " router-id 192.0.2.7\n")))
        c = dict(c, units=[dict(u, kind="a_kind_no_table_holds") for u in c["units"]])
        outcome, _words = DC._outcome({"mode": "auto"}, c, [], [])
        assert outcome == "propose", ("an unknown kind is Tier 4 by `_tier`, so it is not a "
                                      "Tier 2 kind missing from the policy here; the incident's "
                                      "own tier (2, from the classifier) decides")


# ── The decision, through decide_one with its sources faked ────────────────────────────────

#: The removal shapes of an ACL and its application, measured exact since 2026-12-12 (C2870).
ACL_SHAPES = ("interface.ip-access-group", "interface.ipv6-traffic-filter", "global.named-acl")


def acl_unmeasured():
    """A context in which the removal record holds the ACL shapes not yet measured: the state
    the planted can't-fix cases (an `ip access-group` with no intent) were written for. Measured,
    the same ACL is a Tier 2 proposal; unmeasured, Mercury still cannot fix it, which is what
    those cases test (the incident page, its notice, its analysis)."""
    import contextlib

    from modules.nsot import removal as RM

    @contextlib.contextmanager
    def pinned():
        real = RM.measured()
        rows = {d: {k: v for k, v in shapes.items() if k not in ACL_SHAPES}
                for d, shapes in real["by_dialect"].items()}
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(RM, "measured", lambda: dict(real, by_dialect=rows))
            yield
    return pinned()


class Fake:
    """The decision's sources: the golden at intent, the device read as *running*."""

    def __init__(self, running, golden=GOLDEN, intended=GOLDEN, state="at_intent", held=None,
                 read_error=""):
        self.running, self.golden_text, self.intended_text = running, golden, intended
        self.state, self.held, self.read_error, self.reads = state, held, read_error, 0

    def device(self, device):
        return {"hostname": device, "ip": "192.0.2.6", "platform": PLATFORM}

    def golden(self, device, dev):
        return {"text": self.golden_text, "commit": "c0ffee", "state": self.state,
                "words": "at intent" if self.state == "at_intent" else "departs (+1)"}

    def intended(self, device, platform):
        return {"text": self.intended_text, "platform": platform, "why": ""}

    def platform(self, device, dev):
        return PLATFORM

    def read(self, dev):
        self.reads += 1
        return (None, self.read_error) if self.read_error else (self.running, "")

    def intents(self):
        return {}

    def host_networks(self):
        return ["192.0.2.4/30"]

    def topology(self, device, now):
        return self.held or {"held": False, "words": "not held"}


def settle(running, golden=GOLDEN, how="persisted", device="edge-b", triggers=None,
           network="Default", related=None, claim=True):
    """An incident for *device*, settled with *running*'s departure: claimed (as the decision
    takes it), or left ready (*claim* False) for the decision's job."""
    from modules.drift_check import departure, drift_diff

    t = triggers if triggers is not None else [{
        "kind": "config_change", "key": "cfg:1", "epoch": T0 - 1000, "at": iso(T0 - 1000),
        "attribution": {"by": "outside"},
        "person": {"user": "alice", "words": "the line names the account alice on vty0"},
        "words": "CONFIG_I"}]
    first = I.sight(network, device, t[0], now=T0 - 1000)
    for extra in t[1:]:
        I.sight(network, device, extra, now=T0 - 1000)
    inc_id = first["incident"]
    if related:
        def add(doc):
            next(i for i in doc["incidents"] if i["id"] == inc_id)["related"] = related
        I._mutate(network, add)
    dep = departure(drift_diff(golden, running, device))
    I.settle(network, inc_id, {"state": how, "words": "settled", "first": 0, "second": 1,
                               "operands": {"departure": dep}}, T0 - 10)
    if not claim:
        return I.ready(network)[-1]
    return I.claim(network, inc_id, by="test", now=T0 - 5)


@pytest.fixture
def lab(networks, monkeypatch):
    """Default marked lab, dry run; no planned work, hold or window."""
    monkeypatch.setattr("modules.restarts.explained_by", lambda d, n, now, **kw: None)
    monkeypatch.setattr("modules.nsot.device_ops.holder", lambda n, d: None)
    monkeypatch.setattr("modules.change_windows.holding", lambda now=None, given=None: None)
    monkeypatch.setattr("modules.heal.detect.wake", lambda: None)
    mark("Default")
    confirm("Default", heal_mode="dry_run")
    return networks


def one(running, src=None, **kw):
    inc = settle(running, **kw)
    return DC.decide_one("Default", inc, now=T0, sources=src or Fake(running))


class TestOutcomes:
    def test_dry_run_would_heal_with_its_program_and_hash(self, lab):
        d = one(GOLDEN + ROUTE4)
        assert d["outcome"] == "would_heal" and "watching only, in dry run" in d["words"]
        assert d["program"] == ["no ip route 192.0.2.128 255.255.255.128 192.0.2.10"]
        assert len(d["program_hash"]) >= 16 and d["removal_ids"]

    def test_auto_heals_a_kind_it_allows(self, lab):
        auto("Default", now=T0 - 60, kinds=("added_line",))
        d = one(GOLDEN + ROUTE6)
        assert d["outcome"] == "heal", d["words"]
        assert d["program"] == ["no ipv6 route 2001:db8:9::/48 2001:db8:0:7::2"]

    def test_auto_keeps_a_kind_it_does_not_allow_in_dry_run(self, lab):
        auto("Default", now=T0 - 60, kinds=("added_line",))
        d = one(changed(("logging host 192.0.2.50\n", "")))
        assert d["outcome"] == "would_heal" and \
            "a missing line is not allowed to be fixed by itself" in d["words"]

    def test_a_tier_2_kind_the_policy_proposes_is_proposed(self, lab):
        d = one(changed((" router-id 192.0.2.6\n", " router-id 192.0.2.99\n")))
        assert (d["outcome"], d["kind"]) == ("propose", "process_reset")

    def test_tier_4_is_never_automatic_n4(self, lab):
        # An account (an ACL, this test's example until C2839, is a proposal now).
        d = one(GOLDEN + "username audit privilege 15 secret 9 $9$abc\n")
        assert d["outcome"] == "cant_fix" and \
            "Mercury does not fix credentials or AAA by itself" in d["words"]
        assert d["program"] == [], "nothing is computed for a fix that is never sent"

    def test_a_blocked_unit_cannot_be_fixed_yet(self, lab):
        # A line no measured shape covers (C2373 measured the OSPF authentication shapes).
        d = one(changed((" ip ospf cost 10\n", " ip ospf cost 10\n ip ospf hello-interval "
                         "5\n")))
        assert d["outcome"] == "cant_fix" and "no measured shape covers this line" in d["words"]
        assert "nmas-removal-probe" not in d["words"], "C3506: no host command"

    def test_a_program_that_would_cut_mercurys_path_is_tier_4(self, lab, monkeypatch):
        monkeypatch.setattr("modules.nsot.expected_effects.for_device",
                            lambda *a, **k: {"reach_lost": {"state": "known",
                                                            "cut": ["leaf-c"]}})
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["kind"]) == ("cant_fix", "management_path")
        assert "leaf-c" in d["words"]

    def test_the_person_is_named_n12(self, lab):
        d = one(GOLDEN + ROUTE4)
        assert "the account alice" in d["words"] and d["person"]["user"] == "alice"

    def test_at_its_golden_with_a_link_down_is_physical(self, lab):
        trig = [{"kind": "alert", "key": "alert:1", "epoch": T0 - 900, "at": iso(T0 - 900),
                 "interface": "GigabitEthernet4", "words": "Interface down"}]
        d = one(GOLDEN, how="at_golden", triggers=trig)
        assert (d["outcome"], d["kind"], d["tier"]) == ("cant_fix", "physical", 3)

    def test_a_symptom_that_cleared_by_itself_is_nothing_to_heal(self, lab):
        # C2750: r3's incident (hi-c027626de88f), held four hours by guard 5, was judged at
        # 22:03 a link down while administratively up when the link had been up since 18:08.
        trig = [{"kind": "adjacency", "key": "adj:1", "epoch": T0 - 900, "at": iso(T0 - 900),
                 "source": "adjacencies", "protocol": "OSPFv3", "related": ["edge-c"],
                 "words": "the OSPFv3 adjacency edge-b – edge-c is down"}]
        src = Fake(GOLDEN)
        src.symptom_now = lambda device, triggers: "gone"
        d = one(GOLDEN, src=src, how="at_golden", triggers=trig)
        assert d["outcome"] == "nothing", d
        assert "has cleared by itself" in d["words"], d["words"]

    def test_a_symptom_gone_inside_the_flap_window_is_still_physical(self, lab):
        # A link still flapping (I5) can read up at the moment it is read: gone counts only
        # once the incident's last trigger is the flap window old (10 minutes by default).
        trig = [{"kind": "adjacency", "key": "adj:1", "epoch": T0 - 120, "at": iso(T0 - 120),
                 "source": "adjacencies", "words": "the adjacency is down"}]
        # The flap window's deferral is gone (106c117d, the operator, 2026-11-16: "an incident
        # whose device read finds no problem closes at once on that read, never on a quiet
        # timer"): read gone inside the window is nothing to heal at once, never deferred and
        # never a can't-fix (no Critical row, no "could not fix" for what Mercury reads gone),
        # whether or not it was deferred so before; a link that keeps flapping opens again.
        src = Fake(GOLDEN)
        src.symptom_now = lambda device, triggers: "gone"
        d = one(GOLDEN, src=src, how="at_golden", triggers=trig)
        assert (d["outcome"], d["until"]) == ("nothing", None), d
        assert "has cleared by itself" in d["words"], d["words"]
        inc = settle(GOLDEN, how="at_golden", triggers=trig, device="edge-c")
        I._mutate("Default", lambda doc: next(i for i in doc["incidents"]
                                              if i["id"] == inc["id"]).update(
            quiet_deferred=True))
        inc = dict(inc, quiet_deferred=True)
        d = DC.decide_one("Default", inc, now=T0, sources=src)
        assert (d["outcome"], d["until"]) == ("nothing", None), d

    @pytest.mark.parametrize("state", ["present", "stale", "unreadable"])
    def test_a_symptom_not_read_gone_is_still_physical(self, lab, state):
        trig = [{"kind": "adjacency", "key": "adj:1", "epoch": T0 - 900, "at": iso(T0 - 900),
                 "source": "adjacencies", "words": "the adjacency is down"}]
        src = Fake(GOLDEN)
        src.symptom_now = lambda device, triggers: state
        d = one(GOLDEN, src=src, how="at_golden", triggers=trig)
        assert (d["outcome"], d["kind"], d["tier"]) == ("cant_fix", "physical", 3), d

    @pytest.mark.parametrize("row, want", [
        ({"device_type": "cisco_xe"}, "cisco_iosxe"),
        ({"_platform": "cisco-ios-xe", "device_type": "cisco_xe"}, "cisco_iosxe"),
        ({"platform": "cisco-ios"}, "cisco_ios"),
    ])
    def test_the_decision_s_platform_is_the_apply_s(self, monkeypatch, tmp_path, row, want):
        """C2430: a device the manifest does not name is given the dialect the deploy's apply
        resolves (`platform_for_device`), never its raw driver or slug, so the heal's program
        and the apply's are made for one platform; the manifest's own wins where it names
        one."""
        from modules.nsot import manifest
        from modules.nsot.platform import platform_for_device

        src = DC.Sources("Default")
        monkeypatch.setattr(src, "ref", lambda: type("R", (), {"repo_dir": str(tmp_path)}))
        monkeypatch.setattr(manifest, "find_by_name", lambda repo, name: (None, None))
        assert src.platform("edge-b", row) == want == platform_for_device(row)
        monkeypatch.setattr(manifest, "find_by_name",
                            lambda repo, name: ("edge-b", {"platform": "cisco_ios"}))
        assert src.platform("edge-b", row) == "cisco_ios"

    def test_the_real_sources_read_the_symptom_by_verifys_rule(self, monkeypatch):
        from modules import reader_job
        trig = [{"kind": "adjacency", "epoch": 100.0, "source": "adjacencies",
                 "protocol": "OSPF", "related": ["edge-c"], "words": "down"}]
        docs = {"before": {"last_good": {"read_started": 50.0, "value": {}}},
                "after_up": {"last_good": {"read_started": 200.0, "value": {"adjacencies": {}}}}}
        for name, doc in docs.items():
            monkeypatch.setattr(reader_job, "read_cached",
                                lambda store, doc=doc: {"state": "ok", "doc": doc})
            want = "stale" if name == "before" else "gone"
            assert DC.Sources("Default").symptom_now("edge-b", trig) == want, name
        monkeypatch.setattr(reader_job, "read_cached", lambda store: {"state": "error"})
        assert DC.Sources("Default").symptom_now("edge-b", trig) == "unreadable"
        assert DC.Sources("Default").symptom_now("edge-b", [{"kind": "config_change"}]) == "none"

    def test_at_its_golden_with_no_symptom_is_nothing_to_heal(self, lab):
        assert one(GOLDEN, how="at_golden")["outcome"] == "nothing"

    def test_only_an_intent_edit_is_nothing_to_heal(self, lab):
        src = Fake(GOLDEN, intended=GOLDEN + "ntp server 192.0.2.51\n")
        d = one(GOLDEN + "ntp server 192.0.2.52\n", src=Fake(
            GOLDEN + "ntp server 192.0.2.52\n", intended=GOLDEN + "ntp server 192.0.2.52\n"))
        assert d["outcome"] == "nothing" and src.reads == 0

    def test_a_device_moved_since_it_settled_is_checked_again(self, lab):
        """No grace (70e89a47, the operator, 2026-11-17: the decision is made on its own read,
        never deferred because the device moved since a grace settled): a device that moved
        is decided on what it holds now, its program the read's."""
        inc = settle(GOLDEN + ROUTE4)
        d = DC.decide_one("Default", inc, now=T0, sources=Fake(GOLDEN + ROUTE6))
        assert d["outcome"] == "would_heal", d["words"]
        assert "changed since its grace period" not in d["words"]
        assert d["program"] == ["no ipv6 route 2001:db8:9::/48 2001:db8:0:7::2"]

    def test_a_read_that_fails_is_checked_again(self, lab):
        d = one(GOLDEN + ROUTE4, src=Fake(GOLDEN + ROUTE4, read_error="timed out"))
        assert d["outcome"] == "deferred" and "timed out" in d["words"]


# ── The guards, in order ────────────────────────────────────────────────────────────────────

class TestGuards:
    def test_1_the_kill_switch(self, lab):
        from modules.heal import policy

        policy.stop(actor="op@example.com", why="a drill")
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"]["guard"]) == ("off", 1)

    def test_2_the_mode_off(self, lab):
        from modules.heal import policy

        inc = settle(GOLDEN + ROUTE4)
        policy.turn_off("Default", actor="op@example.com")
        d = DC.decide_one("Default", inc, now=T0, sources=Fake(GOLDEN + ROUTE4))
        assert (d["outcome"], d["guard"]["guard"]) == ("off", 2)

    def test_2_a_halt_in_force_until_a_person_lifts_it(self, lab):
        """A halt holds nothing now (70e89a47, the operator, 2026-11-17, round 2: guard 2's
        halt branch removed; Off and Stop everywhere are the stops): with a halt recorded the
        decision goes on. Lifting a halt stays a verified person's, with a reason."""
        h = DS.halt("Default", guard=10, name="rate: per network", words="six heals",
                    operands={})
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"]) == ("would_heal", None), d["words"]
        with pytest.raises(DS.Refused):
            DS.lift("Default", h["id"], by="op@example.com", actor_verified="none",
                    person=False, reason="x")
        with pytest.raises(DS.Refused):
            DS.lift("Default", h["id"], reason=" ", **PERSON_LIFT)
        DS.lift("Default", h["id"], reason="the rollout ended", **PERSON_LIFT)
        assert DS.halted("Default") == {}

    def test_3_planned_work_is_held_until_its_end_and_settle(self, lab, monkeypatch):
        from modules import restarts

        monkeypatch.setattr("modules.restarts.explained_by", lambda d, n, now, **kw: {
            "end": T0 + 300, "words": "edge-b is restarting as planned"})
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"]["guard"]) == ("held", 3)
        assert d["until"] == T0 + 300 + restarts.SETTLE_SECONDS

    def test_3_another_operation_holding_the_device(self, lab, monkeypatch):
        """Another operation holding the device is the act's wait (`act.hold_device`), never a
        hold of the decision (C3909 and 70e89a47, the operator, 2026-11-17: one operation per
        device is "a wait, never a refusal or hold")."""
        monkeypatch.setattr("modules.nsot.device_ops.holder",
                            lambda n, d: {"operation": "deploy", "actor": "op@example.com"})
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"]) == ("would_heal", None), d["words"]

    def test_4_a_golden_that_departs_from_intent_n5(self, lab):
        """C3909 (the operator, 2026-11-17: "remove the hold, but don't restore a golden that
        departs from intent"): guard 4 holds nothing for it; its Tier 1 departure is a
        can't-fix of Mercury's own (Tier 3), the AI's to investigate, never a send of lines no
        kind judged."""
        d = one(GOLDEN + ROUTE4, src=Fake(GOLDEN + ROUTE4, state="departs"))
        assert (d["outcome"], d["guard"], d["until"], d["tier"]) == ("cant_fix", None, None, 3)
        assert "saved config differs from its committed intent" in d["words"], d["words"]
        assert d["program"] == []

    @pytest.mark.parametrize("mark,words", [
        ({"_management": "observe", "_management_from": "the device's local config context"},
         "mercury.management to observe (the device's local config context)"),
        ({"role": "host"}, "mercury_kind is host")], ids=("observe", "host"))
    def test_4_an_observe_device_or_a_host_has_no_state_to_heal_to(self, lab, mark, words):
        """C2606, C2608: held under guard 4 before its golden is read, naming the mark; the
        device is never read."""
        class Marked(Fake):
            def device(self, device):
                return dict(super().device(device), **mark)
        src = Marked(GOLDEN + ROUTE4)
        d = one(GOLDEN + ROUTE4, src=src)
        assert (d["outcome"], d["guard"]["guard"]) == ("held", 4)
        assert words in d["words"] and src.reads == 0
        # Its guard's name says what it holds (C4029, the operator, 2026-11-18: "Remove the
        # retired behaviour from guard names"), never the golden that departs from intent,
        # which holds nothing since C3909: Needs attention's held row reads it.
        assert d["guard"]["name"] == (
            "heal off for this device (an observe-only device or a host)"), d["guard"]

    def test_5_the_topology_hold(self, lab):
        held = {"held": True, "until": iso(T0 + 600), "words": "held until then",
                "minutes": 60, "changes": []}
        d = one(GOLDEN + ROUTE4, src=Fake(GOLDEN + ROUTE4, held=held))
        # Guard 5 is gone (106c117d, the operator, 2026-11-16: no time-based holds): a
        # topology hold in force holds nothing; verify and rollback are the safety.
        assert (d["outcome"], d["guard"], d["until"]) == ("would_heal", None, None), d["words"]

    def test_6_many_devices_at_once(self, lab):
        """C3909 (the operator, 2026-11-17: "remove guard 4 and guard 6 holds entirely (mass
        change, etc.)"): four devices departed at once hold nothing; each is decided on its
        own."""
        for n in ("a-1", "a-2", "a-3", "a-4"):
            I.sight("Default", n, {"kind": "drift", "key": f"d:{n}", "epoch": T0 - 30},
                    now=T0 - 30)
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"]) == ("would_heal", None), d["words"]

    def test_7_a_person_working(self, lab):
        """Guard 7 is retired (C3879, 106c117d: no time-based holds): three changes by a
        person in minutes hold nothing and defer nothing."""
        trig = [{"kind": "config_change", "key": f"cfg:{n}", "epoch": T0 - 60 * n,
                 "at": iso(T0 - 60 * n), "attribution": {"by": "outside"},
                 "person": {"words": "the line names the account alice"}, "words": "x"}
                for n in (1, 2, 3)]
        d = one(GOLDEN + ROUTE4, triggers=trig)
        assert (d["outcome"], d["guard"], d["until"]) == ("would_heal", None, None), d["words"]
        assert "a person appears to be working" not in d["words"]

    def test_8_a_device_that_could_not_be_judged(self, lab):
        d = one(GOLDEN + ROUTE4, how="unreadable")
        assert (d["outcome"], d["guard"]["guard"]) == ("cant_fix", 8)

    def _heals(self, n, device="edge-b", outcome="heal", departure="x"):
        for _ in range(n):
            DS.record("Default", {"outcome": outcome, "device": device, "departure": departure},
                      T0 - 100)

    def test_9_the_rate_per_device(self, lab):
        """Guard 9 is retired (C3879, 106c117d: no time-based holds; the recurrence finding
        says a problem that keeps coming back): a device healed in the last hour is healed
        again."""
        auto("Default", now=T0 - 60)
        self._heals(1)
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"]) == ("heal", None), d["words"]
        assert "in the last hour, the most" not in d["words"]

    def test_9_in_dry_run_never_says_a_heal_ran(self, lab):
        """C2814 (the operator, H11 W2) with guard 9 retired (C3879): in dry run a would-heal
        decision before holds nothing, and the words never say a heal ran."""
        self._heals(1, outcome="would_heal")
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"], d["mode"]) == ("would_heal", None, "dry_run")
        assert "was healed" not in d["words"], d["words"]

    def test_10_the_rate_per_network_halts_in_auto_only(self, lab):
        """Guard 10's rate is removed and nothing halts a network (70e89a47, the operator,
        2026-11-17, round 2): six heals in the hour on other devices, and this one heals in
        Auto, no halt written."""
        auto("Default", now=T0 - 60)
        for n in range(6):
            self._heals(1, device=f"o-{n}")
        inc = settle(GOLDEN + ROUTE4)
        d = DS.record("Default", DC.decide_one("Default", inc, now=T0,
                                               sources=Fake(GOLDEN + ROUTE4)), T0)
        assert (d["outcome"], d["guard"]) == ("heal", None), d["words"]
        DC._act("Default", inc, d, T0)
        assert DS.halted("Default") == {}

    def test_10_in_dry_run_records_and_halts_nothing(self, lab):
        """As above in dry run (70e89a47): six would-heal decisions in the hour, and this one is
        a would-heal, nothing halted and no rate in its words."""
        for n in range(6):
            self._heals(1, device=f"o-{n}", outcome="would_heal")
        inc = settle(GOLDEN + ROUTE4)
        d = DS.record("Default", DC.decide_one("Default", inc, now=T0,
                                               sources=Fake(GOLDEN + ROUTE4)), T0)
        DC._act("Default", inc, d, T0)
        assert (d["outcome"], d["guard"]) == ("would_heal", None) and DS.halted("Default") == {}
        assert "would-heal decision(s)" not in d["words"], d["words"]

    def test_11_the_same_deviation_twice(self, lab):
        """Guard 11's repeat is retired (C3879, 106c117d; the recurrence finding names it): the
        same departure decided two hours ago is decided again, held by nothing."""
        from modules.drift_check import departure, drift_diff

        dep = departure(drift_diff(GOLDEN, GOLDEN + ROUTE4, "edge-b"))
        DS.record("Default", {"outcome": "would_heal", "device": "edge-b", "departure": dep},
                  T0 - 7200)
        d = one(GOLDEN + ROUTE4)
        assert (d["outcome"], d["guard"], d["departure"]) == ("would_heal", None, dep)

    def test_12_more_than_one_removal_unit(self, lab):
        """Guard 12 is retired (70e89a47: a program's size refuses nothing; verify and rollback
        are the safety): two removal units are one program, both removals in it."""
        d = one(GOLDEN + ROUTE4 + ROUTE6)
        assert (d["outcome"], d["guard"]) == ("would_heal", None), d["words"]
        assert sorted(d["program"]) == ["no ip route 192.0.2.128 255.255.255.128 192.0.2.10",
                                        "no ipv6 route 2001:db8:9::/48 2001:db8:0:7::2"]

    def test_14_a_rolled_back_heal_halts(self, lab):
        """Guard 14 is retired (70e89a47, the operator, 2026-11-17, round 2), and the halt
        `decisions.applied` still wrote for a rolled-back heal is gone too (C3965, the
        operator's decision 5, 2026-11-18): the rollback is recorded, and no halt. The name is
        kept: a test renamed and edited counts as deleted."""
        auto("Default", now=T0 - 60)
        rec = DS.record("Default", {"outcome": "heal", "device": "edge-b"}, T0 - 7200)
        DS.applied("Default", rec["id"], "rolled_back", by="the apply",
                   words="an adjacency dropped", now=T0 - 7000)
        assert DS.halted("Default") == {}
        assert DS.find("Default", rec["id"])["applied"]["outcome"] == "rolled_back"

    def test_the_first_that_applies_is_named(self, lab, monkeypatch):
        """3 before 4: planned work and a departing golden, and 3 is named."""
        monkeypatch.setattr("modules.restarts.explained_by", lambda d, n, now, **kw: {
            "end": T0 + 60, "words": "restarting"})
        d = one(GOLDEN + ROUTE4, src=Fake(GOLDEN + ROUTE4, state="departs"))
        assert d["guard"]["guard"] == 3


PERSON_LIFT = {"by": "op@example.com", "actor_verified": "access", "person": True}


# ── The program, one computation ────────────────────────────────────────────────────────────

class TestTheProgram:
    def units(self, running):
        c = classify(running)
        return c["units"], c["removal_ids"]

    def test_the_same_read_gives_the_same_hash_and_a_moved_one_another(self):
        running = changed(("logging host 192.0.2.50\n", "")) + ROUTE4
        units, ids = self.units(changed(("logging host 192.0.2.50\n", "")))
        a = DC.program(GOLDEN, changed(("logging host 192.0.2.50\n", "")), units, ids,
                       mgmt_ip="192.0.2.6", platform=PLATFORM)
        b = DC.program(GOLDEN, changed(("logging host 192.0.2.50\n", "")), units, ids,
                       mgmt_ip="192.0.2.6", platform=PLATFORM)
        assert a["hash"] == b["hash"] and a["commands"] == ["logging host 192.0.2.50"]
        # The device moved after the decision: the line is back, so H4's program differs.
        moved = DC.program(GOLDEN, GOLDEN, units, ids, mgmt_ip="192.0.2.6", platform=PLATFORM)
        assert moved["commands"] == [] and moved["hash"] != a["hash"]
        assert running != GOLDEN

    def test_a_missing_stanza_is_sent_from_the_golden_whole(self):
        running = changed(("event manager applet HB\n event timer watchdog time 60\n"
                           " action 1 syslog msg heartbeat\n", ""))
        units, ids = self.units(running)
        got = DC.program(GOLDEN, running, units, ids, mgmt_ip="192.0.2.6", platform=PLATFORM)
        assert got["commands"][:3] == ["event manager applet HB",
                                       " event timer watchdog time 60",
                                       " action 1 syslog msg heartbeat"]

    def test_an_intent_edit_is_never_in_the_program(self):
        running = changed(("logging host 192.0.2.50\n", ""))
        c = K.classify(GOLDEN, running, GOLDEN + "ntp server 192.0.2.51\n", platform=PLATFORM,
                       mgmt_ip="192.0.2.6")
        got = DC.program(GOLDEN, running, c["units"], c["removal_ids"], mgmt_ip="192.0.2.6",
                         platform=PLATFORM)
        assert not any("ntp" in x for x in got["commands"])


# ── The record and the seams ────────────────────────────────────────────────────────────────

class TestTheRecordAndTheSeams:
    def run(self, running, src=None):
        settle(running, claim=False)
        return DC.run("Default", now=T0, sources=src or Fake(running))

    def test_a_decision_is_recorded_and_its_incident_closed(self, lab):
        # C2813: a decision that ends the cause (nothing to heal) closes its incident; one that
        # leaves it standing (a would-heal) keeps it open (tests/test_heal_standing.py).
        got = self.run(GOLDEN)
        (d,) = got["decided"]
        assert d["outcome"] == "nothing"
        (inc,) = I.read("Default")["incidents"]
        assert inc["state"] == "closed" and d["decision"] in inc["closed_why"]

    def test_a_heal_stays_claimed_for_h4_who_takes_it_once(self, lab):
        """The pass takes the heal it decides at once and starts its act (e400a31f item 4,
        C3865: `act.start_decided`): taken once, so none is left to apply and a second take
        is refused; its incident stays claimed until the act's outcome is recorded."""
        from tests.test_heal_act import FakeAct, acts_with

        auto("Default", now=T0 - 60)
        with acts_with(FakeAct(GOLDEN + ROUTE4), wait_s=None) as jobs, \
                pytest.MonkeyPatch.context() as mp:
            # Its act's job held before it runs, so the claim is read while it waits.
            mp.setattr("modules.heal.act._apply_for", lambda *a, **kw: claimed.append(
                I.read("Default")["incidents"][0]["state"]) or {"outcome": "refused"})
            claimed = []
            got = self.run(GOLDEN + ROUTE4)
            from modules.nsot import capture_job
            assert capture_job.wait(jobs[0], 30)
        (d,) = got["decided"]
        assert claimed == ["claimed"], claimed
        assert DS.to_apply("Default") == []
        with pytest.raises(DS.Refused):
            DS.take("Default", d["decision"], by="the apply")

    def test_a_proposal_is_h5s(self, lab):
        self.run(changed((" router-id 192.0.2.6\n", " router-id 192.0.2.99\n")))
        assert [d["kind"] for d in DS.proposals("Default")] == ["process_reset"]

    def test_held_with_a_time_sends_the_incident_back_to_watching(self, lab, monkeypatch):
        monkeypatch.setattr("modules.restarts.explained_by", lambda d, n, now, **kw: {
            "end": T0 + 60, "words": "restarting"})
        self.run(GOLDEN + ROUTE4)
        (inc,) = I.read("Default")["incidents"]
        assert inc["state"] == "watching" and inc["defer_until"] > T0

    def test_a_deferred_incident_is_not_read_before_its_time_and_restarts_after(self, lab,
                                                                                 monkeypatch):
        from modules.heal import detect

        monkeypatch.setattr("modules.restarts.explained_by", lambda d, n, now, **kw: {
            "end": T0 + 60, "words": "restarting"})
        self.run(GOLDEN + ROUTE4)
        (inc,) = I.read("Default")["incidents"]
        reads = []

        def check(network, device, by):
            reads.append(device)
            return {"state": "drifted", "departure": "d1", "changed_lines": 1,
                    "read_at": None, "skipped": False}

        early = detect.run("Default", now=inc["defer_until"] - 1, check=check,
                           clock=lambda: inc["defer_until"] - 1)
        assert reads == [] and early["waiting"][0]["state"] == "deferred"
        later = detect.run("Default", now=inc["defer_until"] + 1, check=check,
                           clock=lambda: inc["defer_until"] + 1)
        # No grace (70e89a47, the operator, 2026-11-17, round 2: "a drifted read settles the
        # incident at once, on its first read"): read once after its deferral, it is ready.
        assert reads == ["edge-b"] and later["waiting"] == [], later
        assert [r["incident"] for r in later["ready"]] == [inc["id"]], later

    def test_a_decision_that_fails_defers_its_incident(self, lab):
        class Broken(Fake):
            def golden(self, device, dev):
                raise RuntimeError("the repository is locked")

        got = self.run(GOLDEN + ROUTE4, src=Broken(GOLDEN + ROUTE4))
        assert "locked" in got["failed"][0]
        assert I.read("Default")["incidents"][0]["state"] == "watching"

    def test_a_pass_in_progress_refuses_a_second(self, lab):
        settle(GOLDEN + ROUTE4, claim=False)
        with I.HealLock("Default", actor="Mercury", trigger="a pass elsewhere"):
            got = DC.run("Default", now=T0, sources=Fake(GOLDEN + ROUTE4))
        assert "a pass elsewhere" in got["busy"]

    def test_no_secret_reaches_the_record(self, lab):
        running = changed((" ip ospf cost 10\n", " ip ospf cost 10\n ip ospf authentication "
                           "message-digest\n ip ospf message-digest-key 1 md5 S3cretKey\n"))
        self.run(running)
        with open(DS.path("Default"), encoding="utf-8") as fh:
            assert "S3cretKey" not in fh.read()


class TestRightOrWrong:
    def test_marked_by_a_verified_person_and_counted_per_kind(self, lab):
        a = DS.record("Default", {"outcome": "would_heal", "kind": "added_line"}, T0)
        b = DS.record("Default", {"outcome": "would_heal", "kind": "added_line"}, T0)
        DS.record("Default", {"outcome": "would_heal", "kind": "missing_line"}, T0)
        with pytest.raises(DS.Refused):
            DS.mark("Default", a["id"], True, by="svc", actor_verified="none", person=False)
        with pytest.raises(DS.Refused):
            DS.mark("Default", a["id"], False, **PERSON)
        DS.mark("Default", a["id"], True, **PERSON)
        DS.mark("Default", b["id"], False, why="the route was a planned change", **PERSON)
        got = DS.dry_run_counts("Default")
        assert got["added_line"] == {"records": 2, "right": 1, "wrong": 1, "unmarked": 0,
                                     "false_positive": 0.5}
        assert got["missing_line"]["false_positive"] is None

    def test_only_a_dry_run_record_is_marked(self, lab):
        h = DS.record("Default", {"outcome": "heal"}, T0)
        with pytest.raises(DS.Refused):
            DS.mark("Default", h["id"], True, **PERSON)


# ── The drift row carries the dry-run record ────────────────────────────────────────────────

class TestTheDriftRow:
    def rows(self, monkeypatch, now=T0):
        from modules import attention as A

        monkeypatch.setattr(A, "_page_network", lambda: "Default")
        return A.heal_source(now=now)["rows"]

    def test_a_dry_run_record_attaches_to_the_devices_drift_row(self, lab, monkeypatch):
        from modules import attention as A

        d = DS.record("Default", {"outcome": "would_heal", "device": "edge-b", "kind":
                                  "added_line", "words": "would heal", "program_hash": "abc",
                                  "units": [{"words": "an added line (Tier 1)"}]}, T0)
        (r,) = self.rows(monkeypatch)
        assert r["attach_to"] == "drift:Default:drifted:edge-b" and r["attach_action"] is False
        assert "dry run on Default" in r["what"] and r["operands"]["decision"] == d["id"]
        drift = A.row(source="drift", kind="drifted", key="Default:drifted:edge-b",
                      what="edge-b differs", cause="c", action={"label": "Capture or revert"},
                      level="warning")
        r["incident_page"] = {"id": "hi-0123456789ab", "list": "Default"}
        (kept,) = A._attach([drift, r])
        assert kept["action"]["label"] == "Capture or revert", "the drift row keeps its action"
        assert kept["attached"][0]["kind"] == "would_heal"
        # C3184: its incident's page is linked on its Also: line, not reached from History alone.
        import app as APP
        from flask import get_template_attribute, url_for
        with APP.app.test_request_context():
            line = str(get_template_attribute("v2/_attention_also.html", "also_line")(
                kept["attached"][0]))
            want = url_for("incident_v2.incident", incident_id="hi-0123456789ab", list="Default")
        assert line.startswith('<p class="att-also">Also: ') and "dry run on Default" in line
        assert f'<a href="{want}" data-incident="hi-0123456789ab"' in line, line
        assert ">Open the incident</a>" in line, line

    def test_marked_or_old_it_goes(self, lab, monkeypatch):
        d = DS.record("Default", {"outcome": "would_heal", "device": "edge-b"}, T0)
        assert self.rows(monkeypatch, now=T0 + DS.MARK_DAYS * 86400 + 1) == []
        DS.mark("Default", d["id"], True, **PERSON)
        assert self.rows(monkeypatch) == []

    def test_an_unreadable_record_is_its_own_row(self, lab, monkeypatch):
        from modules import attention as A

        DS.record("Default", {"outcome": "would_heal", "device": "edge-b"}, T0)
        with open(DS.path("Default"), "a", encoding="utf-8") as fh:
            fh.write("{torn\n")
        monkeypatch.setattr(A, "_page_network", lambda: "Default")
        got = A.heal_source(now=T0)
        assert got["state"] == "unreadable" and "could not be read" in got["rows"][0]["cause"]


class TestNothingSends:
    def test_no_h3_module_sends_to_a_device(self):
        """H3 decides and records; H4 applies. Only the decision's read reaches a device."""
        import ast
        import inspect

        from modules.heal import decide, decisions, guards, kinds

        sent = {"send_config_set", "send_command", "apply_batch", "run_device_command",
                "PipelineRunner", "open_ssh", "ConnectHandler", "_deploy_one"}
        for mod in (decide, decisions, guards, kinds):
            names = {n.attr if isinstance(n, ast.Attribute) else n.id
                     for n in ast.walk(ast.parse(inspect.getsource(mod)))
                     if isinstance(n, (ast.Attribute, ast.Name))}
            assert not names & sent, (mod.__name__, names & sent)
